import logging
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import Column, Integer, String, create_engine, text, UniqueConstraint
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


class DrugInteraction(Base):
    """Model for drug-drug interactions."""
    __tablename__ = "drug_interactions"
    id = Column(Integer, primary_key=True, index=True)
    drug1_name = Column(String, index=True)
    drug2_name = Column(String, index=True)
    severity = Column(String)
    description = Column(String)
    recommendation = Column(String)
    source = Column(String, default="manual_seed")
    __table_args__ = (
        UniqueConstraint('drug1_name', 'drug2_name', name='uix_drug_pair'),
    )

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


def get_known_pairs(db: Session) -> List[Tuple[str, str]]:
    """
    Get all known drug interaction pairs from the database.
    Returns list of (drug1_name, drug2_name) tuples.
    """
    try:
        interactions = db.query(DrugInteraction).all()
        return [(i.drug1_name, i.drug2_name) for i in interactions]
    except Exception as e:
        logger.warning(f"Error fetching known pairs: {e}")
        return []


def get_interaction(db: Session, drug1: str, drug2: str) -> Optional[DrugInteraction]:
    """
    Find a drug interaction between drug1 and drug2.
    Checks both orderings since interactions are bidirectional.
    """
    try:
        interaction = db.query(DrugInteraction).filter(
            ((DrugInteraction.drug1_name == drug1) & (DrugInteraction.drug2_name == drug2)) |
            ((DrugInteraction.drug1_name == drug2) & (DrugInteraction.drug2_name == drug1))
        ).first()
        return interaction
    except Exception as e:
        logger.warning(f"Error fetching interaction for {drug1}+{drug2}: {e}")
        return None


def seed_interaction_if_empty(db: Session) -> bool:
    """
    Check if drug_interactions table is empty.
    Returns True if empty (needs seeding), False otherwise.
    """
    try:
        count = db.query(DrugInteraction).count()
        return count == 0
    except Exception as e:
        logger.warning(f"Error checking seed status: {e}")
        return False
