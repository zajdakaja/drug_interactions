import logging
from typing import Any, Dict

from sqlalchemy import Column, Integer, String, create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from pymongo import MongoClient
import pymongo.errors

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

Base = declarative_base()

class Drug(Base):
    __tablename__ = "drugs"
    id = Column(Integer, primary_key=True, index=True)
    drug_name = Column(String, unique=True, index=True)
    interactions = Column(String)

# SQLAlchemy setup
def get_engine(settings):
    POSTGRES_URL = f"postgresql://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    return create_engine(
        POSTGRES_URL,
        pool_size=settings.POSTGRES_POOL_SIZE,
        max_overflow=settings.POSTGRES_MAX_OVERFLOW,
        pool_pre_ping=True,
        poolclass=QueuePool
    )

# MongoDB setup
def get_mongo_client(settings):
    return MongoClient(
        settings.MONGO_URI,
        maxPoolSize=settings.MONGO_MAX_POOL_SIZE,
        serverSelectionTimeoutMS=5000
    )

class StorageWarning(Exception):
    """Custom exception for storage-related warnings that allow graceful degradation."""
    pass

def init_db(engine):
    """Initialize database tables."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables initialized.")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        # In a real app we might want to exit, but let's just log for now

from fastapi import Request

def get_db(request: Request):
    """Dependency for getting DB session."""
    engine = request.app.state.db_engine
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def save_drug_postgres(db: Session, drug_name: str, interactions: str):
    """
    Saves the drug information to the 'drugs' table in PostgreSQL.
    """
    try:
        # Check if drug already exists
        drug = db.query(Drug).filter(Drug.drug_name == drug_name).first()
        if drug:
            drug.interactions = interactions
        else:
            drug = Drug(drug_name=drug_name, interactions=interactions)
            db.add(drug)
        db.commit()
        db.refresh(drug)
        logger.info(f"Saved to PostgreSQL, ID = {drug.id}")
        return drug.id
    except Exception as e:
        logger.warning(f"PostgreSQL error: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania do PostgreSQL: {e}")

def save_article_mongo(mongo_client, article_text: str):
    """
    Saves the article to the 'articles' collection in the 'drug_mongo' database.
    """
    try:
        db = mongo_client["drug_mongo"]
        collection = db["articles"]
        doc = {"content": article_text}
        result = collection.insert_one(doc)
        logger.info(f"The article was saved in MongoDB, ID = {result.inserted_id}")
        return str(result.inserted_id)
    except pymongo.errors.PyMongoError as e:
        logger.warning(f"MongoDB error: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania do MongoDB: {e}")
    except Exception as e:
        logger.warning(f"MongoDB error: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania do MongoDB: {e}")
