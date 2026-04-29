import logging
from typing import List

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from sentence_transformers import SentenceTransformer

from config import get_settings

logger = logging.getLogger(__name__)

model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')


def get_qdrant_client() -> QdrantClient:
    """Create and return a Qdrant client."""
    settings = get_settings()
    client = QdrantClient(
        host=settings.QDRANT_HOST,
        port=settings.QDRANT_PORT,
        api_key=settings.QDRANT_API_KEY
    )
    return client


def init_qdrant_collection(collection_name: str = "articles_collection") -> QdrantClient:
    """
    Creates or cleans a collection in Qdrant.
    
    Raises:
        HTTPException(503): When Qdrant is unavailable.
    """
    from fastapi import HTTPException
    
    try:
        client = get_qdrant_client()
        client.recreate_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=384, distance=Distance.COSINE)
        )
        return client
    except Exception as e:
        logger.error(f"Qdrant collection initialization error: {e}")
        raise HTTPException(
            status_code=503,
            detail="Usługa wyszukiwania wektorowego jest tymczasowo niedostępna."
        )


def insert_article_qdrant(article_text: str, article_id: int, collection_name: str = "articles_collection"):
    """
    Embeds the article in Qdrant by calculating the vector using SentenceTransformer.
    
    Raises:
        HTTPException(503): When Qdrant is unavailable.
    """
    from fastapi import HTTPException
    
    try:
        client = get_qdrant_client()
        vector = model.encode(article_text).tolist()
        client.upsert(
            collection_name=collection_name,
            points=[{
                "id": article_id,
                "vector": vector,
                "payload": {"text": article_text}
            }]
        )
        logger.info(f"An article {article_id} saved in Qdrant!")
    except Exception as e:
        logger.error(f"Qdrant insert error: {e}")
        raise HTTPException(
            status_code=503,
            detail="Usługa wyszukiwania wektorowego jest tymczasowo niedostępna."
        )


def search_similar_articles(query: str, collection_name: str = "articles_collection", limit: int = 3) -> List:
    """
    Searches for articles that are most semantically similar to the query.
    
    Raises:
        HTTPException(503): When Qdrant is unavailable.
    """
    from fastapi import HTTPException
    
    try:
        client = get_qdrant_client()
        query_vector = model.encode(query).tolist()
        res = client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit
        )
        return res
    except Exception as e:
        logger.error(f"Qdrant search error: {e}")
        raise HTTPException(
            status_code=503,
            detail="Wyszukiwanie wektorowe jest tymczasowo niedostępne. Spróbuj ponownie później."
        )
