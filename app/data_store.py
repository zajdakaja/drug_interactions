import logging
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import Column, Integer, String, create_engine, text, UniqueConstraint, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from pymongo import MongoClient
import pymongo.errors
from datetime import datetime, timedelta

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


class InteractionCache(Base):
    """Cache for drug interaction lookups from RxNorm API."""
    __tablename__ = "interaction_cache"
    id = Column(Integer, primary_key=True, index=True)
    drug1_norm = Column(String, index=True)
    drug2_norm = Column(String, index=True)
    severity = Column(String)
    description = Column(String)
    source = Column(String)  # 'rxnorm' | 'manual_seed' | 'no_data'
    confidence = Column(String)
    cached_at = Column(DateTime, nullable=True)  # NULL = never expires (manual_seed/no_data)
    __table_args__ = (
        UniqueConstraint('drug1_norm', 'drug2_norm', name='uix_cache_drug_pair'),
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


def get_sorted_pair(drug1: str, drug2: str) -> Tuple[str, str]:
    """
    Return a sorted tuple of drug names for consistent cache key lookup.
    Ensures (drug1, drug2) where drug1 <= drug2 alphabetically.
    """
    if drug1 <= drug2:
        return (drug1, drug2)
    return (drug2, drug1)


def get_cached_interaction(db: Session, drug1_norm: str, drug2_norm: str) -> Optional[InteractionCache]:
    """
    Get cached interaction for a drug pair.
    Uses sorted pair for consistent lookup regardless of order.
    """
    try:
        drug1_sorted, drug2_sorted = get_sorted_pair(drug1_norm, drug2_norm)
        cached = db.query(InteractionCache).filter(
            (InteractionCache.drug1_norm == drug1_sorted) &
            (InteractionCache.drug2_norm == drug2_sorted)
        ).first()
        return cached
    except Exception as e:
        logger.warning(f"Error fetching cached interaction for {drug1_norm}+{drug2_norm}: {e}")
        return None


def is_cache_valid(cached_at: Optional[datetime], source: str) -> bool:
    """
    Check if cached entry is still valid.
    
    - For 'rxnorm' source: valid for 30 days
    - For 'manual_seed' or 'no_data' source: NULL cached_at means never expires (valid forever)
    
    Args:
        cached_at: The cached_at timestamp from the database
        source: The source of the cached data ('rxnorm', 'manual_seed', 'no_data')
    
    Returns:
        True if cache is valid, False otherwise
    """
    # manual_seed and no_data entries never expire (cached_at is NULL)
    if source in ('manual_seed', 'no_data'):
        return True
    
    # If cached_at is NULL for rxnorm, treat as valid (backwards compatibility)
    if cached_at is None:
        return True
    
    # Check TTL for rxnorm entries
    from app.data_fetch import RXNORM_CACHE_TTL_SECONDS
    ttl = timedelta(seconds=RXNORM_CACHE_TTL_SECONDS)
    age = datetime.utcnow() - cached_at
    return age < ttl


def save_rxnorm_result(
    db: Session,
    drug1_norm: str,
    drug2_norm: str,
    severity: str,
    description: str,
    confidence: str = "medium"
) -> InteractionCache:
    """
    Save or update RxNorm interaction result in the cache.
    """
    try:
        drug1_sorted, drug2_sorted = get_sorted_pair(drug1_norm, drug2_norm)
        
        # Check if already exists
        existing = db.query(InteractionCache).filter(
            (InteractionCache.drug1_norm == drug1_sorted) &
            (InteractionCache.drug2_norm == drug2_sorted)
        ).first()
        
        if existing:
            existing.severity = severity
            existing.description = description
            existing.source = "rxnorm"
            existing.confidence = confidence
            existing.cached_at = datetime.utcnow()
            db.flush()
            return existing
        else:
            cache_entry = InteractionCache(
                drug1_norm=drug1_sorted,
                drug2_norm=drug2_sorted,
                severity=severity,
                description=description,
                source="rxnorm",
                confidence=confidence,
                cached_at=datetime.utcnow()
            )
            db.add(cache_entry)
            db.flush()
            logger.info(f"Saved RxNorm cache for {drug1_norm}+{drug2_norm}")
            return cache_entry
    except Exception as e:
        logger.warning(f"Error saving RxNorm cache for {drug1_norm}+{drug2_norm}: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania cache: {e}")


def save_no_data_cache(
    db: Session,
    drug1_norm: str,
    drug2_norm: str
) -> InteractionCache:
    """
    Save a 'no data' cache entry for a drug pair with no known interactions.
    These entries never expire (cached_at = NULL).
    """
    try:
        drug1_sorted, drug2_sorted = get_sorted_pair(drug1_norm, drug2_norm)
        
        # Check if already exists
        existing = db.query(InteractionCache).filter(
            (InteractionCache.drug1_norm == drug1_sorted) &
            (InteractionCache.drug2_norm == drug2_sorted)
        ).first()
        
        if existing:
            return existing
        else:
            cache_entry = InteractionCache(
                drug1_norm=drug1_sorted,
                drug2_norm=drug2_sorted,
                severity=None,
                description=None,
                source="no_data",
                confidence=None,
                cached_at=None  # Never expires
            )
            db.add(cache_entry)
            db.flush()
            logger.info(f"Saved no_data cache for {drug1_norm}+{drug2_norm}")
            return cache_entry
    except Exception as e:
        logger.warning(f"Error saving no_data cache for {drug1_norm}+{drug2_norm}: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania cache: {e}")
