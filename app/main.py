import logging
import time
from contextlib import asynccontextmanager
from itertools import combinations
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from app.config import setup_logging, validate_required_settings, get_settings, normalize_drug_name
from app.data_fetch import fetch_drug_data_fda
from app.data_store import (
    save_drug_postgres, 
    save_article_mongo, 
    StorageWarning, 
    init_db, 
    get_db, 
    Drug,
    get_engine,
    get_mongo_client,
    get_interaction
)
from app.llm_integration import get_drug_recommendations, gpt_enrich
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
    - Normalizes drug names for consistent matching
    - Checks all pairs using combinations (2 at a time)
    - For known pairs: returns severity, description, source, confidence, recommendation
    - For unknown pairs: returns nulls with a warning
    - Known pairs are enriched with GPT recommendations (if API key available)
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
    unknown_pairs_warning = None
    
    # Check all pairs
    for drug1, drug2 in combinations(unique_drugs, 2):
        interaction = get_interaction(db, drug1, drug2)
        
        if interaction:
            # Known pair - get GPT enriched recommendation
            interaction_data = {
                "severity": interaction.severity,
                "description": interaction.description,
                "recommendation": interaction.recommendation,
                "source": interaction.source
            }
            
            gpt_recommendation, confidence = gpt_enrich(
                [drug1, drug2],
                interaction_data,
                api_key=settings.OPENAI_API_KEY if settings.OPENAI_API_KEY else None
            )
            
            results.append({
                "pair": [drug1, drug2],
                "severity": interaction.severity,
                "description": interaction.description,
                "source": interaction.source,
                "confidence": confidence,
                "recommendation": gpt_recommendation if confidence == "high" else interaction.recommendation,
                "warning": None
            })
        else:
            # Unknown pair - return nulls with warning
            if not unknown_pairs_warning:
                unknown_pairs_warning = "Niektóre pary leków nie zostały znalezione w bazie danych"
            
            results.append({
                "pair": [drug1, drug2],
                "severity": None,
                "description": None,
                "source": None,
                "confidence": None,
                "recommendation": None,
                "warning": f"Brak danych o interakcji między '{drug1}' i '{drug2}'. Skontaktuj się z lekarzem lub farmaceutą."
            })
    
    return {
        "results": results,
        "warning": unknown_pairs_warning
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
