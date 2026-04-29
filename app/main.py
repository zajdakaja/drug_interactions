import logging
import time
from contextlib import asynccontextmanager
from itertools import combinations
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from app.config import setup_logging, validate_required_settings, get_settings, normalize_drug_name
from app.data_fetch import fetch_drug_data_fda, fetch_rxnorm_interactions
from app.data_store import (
    save_drug_postgres, 
    save_article_mongo, 
    StorageWarning, 
    init_db, 
    get_db, 
    Drug,
    get_engine,
    get_mongo_client,
    get_interaction,
    get_cached_interaction,
    is_cache_valid,
    save_rxnorm_result,
    save_no_data_cache,
    InteractionCache
)
from app.llm_integration import get_drug_recommendations, gpt_enrich, gpt_enrich_education
from app.vector_search import search_similar_articles, init_qdrant_collection, get_qdrant_client
from app.seed_interactions import load_seed_if_empty

settings = get_settings()
setup_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting up...")
    validate_required_settings()
    
    # Initialize pools
    app.state.db_engine = get_engine(settings)
    app.state.mongo_client = get_mongo_client(settings)
    app.state.qdrant_client = get_qdrant_client()
    
    init_db(app.state.db_engine)
    
    # Load seed drug interactions if table is empty
    try:
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=app.state.db_engine)
        db = SessionLocal()
        try:
            load_seed_if_empty(db)
        finally:
            db.close()
    except Exception as e:
        logger.warning(f"Could not load seed interactions: {e}")
    
    try:
        init_qdrant_collection()
    except Exception as e:
        logger.warning(f"Could not initialize Qdrant collection: {e}")
    
    yield
    
    # Shutdown
    logger.info("Shutting down...")
    app.state.db_engine.dispose()
    app.state.mongo_client.close()

app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests and responses."""
    start_time = time.time()
    logger.info(f"Request: {request.method} {request.url.path}")
    
    response = await call_next(request)
    
    duration = time.time() - start_time
    logger.info(f"Response: {request.method} {request.url.path} - {response.status_code} ({duration:.3f}s)")
    
    return response


class DrugListRequest(BaseModel):
    drug_list: List[str]


class ArticleRequest(BaseModel):
    article_text: str


class SearchRequest(BaseModel):
    query: str
    limit: Optional[int] = 3


@app.post("/check_interactions")
def check_interactions(request: DrugListRequest, db: Session = Depends(get_db)):
    """
    Endpoint analyzing drug interactions between all pairs of drugs in 'drug_list'.
    
    Algorithm:
    1. Normalize all drug names
    2. For each pair:
       a. Check cache (InteractionCache) for existing data
       b. If cache hit and valid: use cached data
       c. If cache miss: fetch from RxNorm API
       d. If RxNorm has data: save to cache, use result
       e. If no RxNorm data: save no_data cache entry, return warning
    3. For all known interactions (rxnorm or manual_seed source):
       enrich with GPT education fields (mechanism, clinical_significance, patient_advice)
    """
    if not request.drug_list:
        return {
            "results": [],
            "warning": "Brak leków w zapytaniu"
        }
    
    # Normalize all drug names
    normalized_drugs = [normalize_drug_name(d) for d in request.drug_list]
    unique_drugs = list(dict.fromkeys(normalized_drugs))  # preserve order, remove duplicates
    
    if len(unique_drugs) < 2:
        return {
            "results": [],
            "warning": "Potrzeba co najmniej dwóch różnych leków do sprawdzenia interakcji"
        }
    
    results = []
    
    for drug1, drug2 in combinations(unique_drugs, 2):
        # Step 1: Check cache
        cached = get_cached_interaction(db, drug1, drug2)
        
        if cached and is_cache_valid(cached.cached_at, cached.source):
            # Cache hit - use cached data
            source = cached.source
            
            if source in ('rxnorm', 'manual_seed'):
                # Has real interaction data - enrich with GPT education
                education = gpt_enrich_education(
                    drug1, drug2,
                    cached.severity,
                    cached.description,
                    source
                )
                results.append({
                    "pair": [drug1, drug2],
                    "severity": cached.severity,
                    "description": cached.description,
                    "source": source,
                    "confidence": cached.confidence,
                    "education": education,
                    "warning": None
                })
            else:
                # no_data entry
                results.append({
                    "pair": [drug1, drug2],
                    "severity": None,
                    "description": None,
                    "source": source,
                    "confidence": None,
                    "education": None,
                    "warning": f"Brak zweryfikowanych danych o interakcji między '{drug1}' i '{drug2}'. Skontaktuj się z lekarzem lub farmaceutą."
                })
        else:
            # Cache miss - fetch from RxNorm
            rxnorm_data = fetch_rxnorm_interactions(drug1, drug2)
            
            if rxnorm_data and rxnorm_data.get('severity'):
                # RxNorm found interaction data
                severity = rxnorm_data['severity']
                description = rxnorm_data['description']
                
                # Save to cache
                save_rxnorm_result(db, drug1, drug2, severity, description, "medium")
                
                # Enrich with GPT education
                education = gpt_enrich_education(drug1, drug2, severity, description, "rxnorm")
                
                results.append({
                    "pair": [drug1, drug2],
                    "severity": severity,
                    "description": description,
                    "source": "rxnorm",
                    "confidence": "medium",
                    "education": education,
                    "warning": None
                })
            else:
                # No RxNorm data - check if we have manual_seed data
                manual_interaction = get_interaction(db, drug1, drug2)
                
                if manual_interaction:
                    # Use manual seed data
                    education = gpt_enrich_education(
                        drug1, drug2,
                        manual_interaction.severity,
                        manual_interaction.description,
                        "manual_seed"
                    )
                    results.append({
                        "pair": [drug1, drug2],
                        "severity": manual_interaction.severity,
                        "description": manual_interaction.description,
                        "source": "manual_seed",
                        "confidence": "high",
                        "education": education,
                        "warning": None
                    })
                else:
                    # No data available - save no_data cache
                    save_no_data_cache(db, drug1, drug2)
                    results.append({
                        "pair": [drug1, drug2],
                        "severity": None,
                        "description": None,
                        "source": None,
                        "confidence": None,
                        "education": None,
                        "warning": f"Brak zweryfikowanych danych o interakcji między '{drug1}' i '{drug2}'. Skontaktuj się z lekarzem lub farmaceutą."
                    })
    
    return {
        "results": results,
        "warning": None
    }


@app.post("/save_article")
def save_article(req: ArticleRequest, request: Request):
    """
    Endpoint to save an article in MongoDB (collection 'articles').
    """
    article_text = req.article_text.strip()
    if not article_text:
        return {"inserted_id": None, "error": "Blank article text"}

    try:
        inserted_id = save_article_mongo(request.app.state.mongo_client, article_text)
        return {"inserted_id": inserted_id, "error": None}
    except StorageWarning as e:
        logger.warning(f"Storage warning: {e}")
        return {"inserted_id": None, "error": str(e)}


@app.post("/search_articles")
def search_articles(req: SearchRequest):
    """
    Endpoint for vector search (e.g. in Qdrant).
    """
    results = search_similar_articles(req.query, limit=req.limit)
    return results


@app.get("/list_drugs")
def list_drugs(db: Session = Depends(get_db)):
    """
    Endpoint to retrieve all drugs from the 'drugs' table in Postgres.
    """
    try:
        drugs = db.query(Drug).order_by(Drug.id.desc()).all()
        return drugs
    except Exception as e:
        logger.error(f"PostgreSQL error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Wystąpił błąd podczas pobierania listy leków."
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
