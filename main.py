import logging
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional

from config import setup_logging, validate_required_settings, get_settings
from data_fetch import fetch_drug_data_fda
from data_store import save_drug_postgres, save_article_mongo, StorageWarning
from llm_integration import get_drug_recommendations
from vector_search import search_similar_articles

setup_logging(get_settings().LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI()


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
def check_interactions(request: DrugListRequest):
    """
    Endpoint analysing drug interactions in 'drug_list'.
    1) Retrieves data from the FDA for the first drug (example).
    2) Saves the description to Postgres.
    3) Calls GPT for recommendations.
    4) Returns JSON with description, recommendations, and optional storage_warning.
    """
    if not request.drug_list:
        return {
            "drug": None,
            "description": "",
            "recommendations": "Brak leków w zapytaniu",
            "storage_warning": None
        }

    drug_name = request.drug_list[0]

    raw_data = fetch_drug_data_fda(drug_name)
    try:
        description = raw_data["results"][0].get("description", [""])[0]
    except (IndexError, KeyError):
        description = ""

    storage_warning = None
    try:
        save_drug_postgres(drug_name, description)
    except StorageWarning as e:
        logger.warning(f"Storage warning (graceful degradation): {e}")
        storage_warning = str(e)

    recommendations = get_drug_recommendations(request.drug_list, description)

    return {
        "drug": drug_name,
        "description": description,
        "recommendations": recommendations,
        "storage_warning": storage_warning
    }


@app.post("/save_article")
def save_article(req: ArticleRequest):
    """
    Endpoint to save an article in MongoDB (collection 'articles').
    Returns the ID of the saved document.
    """
    article_text = req.article_text.strip()
    if not article_text:
        return {"inserted_id": None, "error": "Blank article text"}

    try:
        save_article_mongo(article_text)
        return {"inserted_id": "Saved", "error": None}
    except StorageWarning as e:
        logger.warning(f"Storage warning: {e}")
        return {"inserted_id": None, "error": str(e)}


@app.post("/search_articles")
def search_articles(req: SearchRequest):
    """
    Endpoint for vector search (e.g. in Qdrant).
    Returns a list of articles in order of similarity.
    """
    results = search_similar_articles(req.query, limit=req.limit)
    return results


@app.get("/list_drugs")
def list_drugs():
    """
    Endpoint to retrieve all drugs from the 'drugs' table in Postgres.
    Returns a list of JSON objects.
    """
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from data_store import get_postgres_config

    config = get_postgres_config()
    rows = []
    try:
        with psycopg2.connect(**config) as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT id, drug_name, interactions FROM drugs ORDER BY id DESC")
                rows = cur.fetchall()
        return rows
    except psycopg2.OperationalError as e:
        logger.error(f"PostgreSQL connection error: {e}")
        raise HTTPException(
            status_code=503,
            detail="Usługa bazy danych jest tymczasowo niedostępna."
        )
    except Exception as e:
        logger.error(f"PostgreSQL error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Wystąpił błąd podczas pobierania listy leków."
        )


if __name__ == "__main__":
    import uvicorn
    validate_required_settings()
    uvicorn.run(app, host="0.0.0.0", port=8000)
