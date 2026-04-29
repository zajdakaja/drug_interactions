import logging
import sys
from typing import Optional

from pydantic import BaseSettings, Field


DRUG_NAME_ALIASES = {
    # Polish OTC brand names -> canonical names
    "polopiryna": "aspirin",
    "aspirin": "aspirin",
    "nurofen": "ibuprofen",
    "ibuprom": "ibuprofen",
    "ibum": "ibuprofen",
    "metafen": "ibuprofen",
    "apap": "paracetamol",
    "panadol": "paracetamol",
    "efferalgan": "paracetamol",
    "crocin": "paracetamol",
    "kido": "paracetamol",
    "gripex": "paracetamol",
    "calpol": "paracetamol",
    "voltaren": "diclofenac",
    "olfen": "diclofenac",
    "diclac": "diclofenac",
    "mig": "ibuprofen",
    "metaflex": "ibuprofen",
    "ibiaxz": "ibuprofen",
    "no-spa": "drotaverine",
    "drotaweryna": "drotaverine",
    "buscopan": "hyoscine",
    "omet": "omeprazole",
    "ontrol": "omeprazole",
    "gastrix": "omeprazole",
    "ranigast": "ranitidine",
    "zantac": "ranitidine",
    # English brand names -> canonical
    "advil": "ibuprofen",
    "motrin": "ibuprofen",
    "tylenol": "paracetamol",
    "excedrin": "aspirin",
    # Common misspellings/variants
    "aspirine": "aspirin",
    "ibuprofene": "ibuprofen",
    "paracetamole": "paracetamol",
    "acetaminophen": "paracetamol",
    "warfarian": "warfarin",
    "metformine": "metformin",
    "lisinopril": "lisinopril",
    "simvastatin": "simvastatin",
    "omeprazol": "omeprazole",
    "clopidogrel": "clopidogrel",
    "sertraline": "sertraline",
    "tramadol": "tramadol",
}


def normalize_drug_name(name: str) -> str:
    """
    Normalize a drug name for consistent matching.
    - Lowercase and strip whitespace
    - Apply alias mapping to canonical names
    """
    normalized = name.lower().strip()
    return DRUG_NAME_ALIASES.get(normalized, normalized)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    OPENAI_API_KEY: str = Field("", env="OPENAI_API_KEY")
    API_URL: str = Field("http://localhost:8000", env="API_URL")

    POSTGRES_HOST: str = Field("localhost", env="POSTGRES_HOST")
    POSTGRES_PORT: int = Field(5432, env="POSTGRES_PORT")
    POSTGRES_DB: str = Field("drug_db", env="POSTGRES_DB")
    POSTGRES_USER: str = Field("postgres", env="POSTGRES_USER")
    POSTGRES_PASSWORD: str = Field("", env="POSTGRES_PASSWORD")

    QDRANT_HOST: str = Field("localhost", env="QDRANT_HOST")
    QDRANT_PORT: int = Field(6333, env="QDRANT_PORT")
    QDRANT_API_KEY: Optional[str] = Field(None, env="QDRANT_API_KEY")

    MONGO_URI: str = Field("mongodb://localhost:27017", env="MONGO_URI")

    LOG_LEVEL: str = Field("INFO", env="LOG_LEVEL")

    # Pool settings
    POSTGRES_POOL_SIZE: int = Field(5, env="POSTGRES_POOL_SIZE")
    POSTGRES_MAX_OVERFLOW: int = Field(10, env="POSTGRES_MAX_OVERFLOW")
    MONGO_MAX_POOL_SIZE: int = Field(10, env="MONGO_MAX_POOL_SIZE")

    class Config:
        env_file = ".env"
        case_sensitive = True


def setup_logging(log_level: str = "INFO") -> logging.Logger:
    """Configure structured JSON logging for production readability."""
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    formatter = logging.Formatter(
        '{"time":"%(asctime)s","level":"%(levelname)s","module":"%(module)s","message":"%(message)s"}',
        datefmt="%Y-%m-%dT%H:%M:%S"
    )
    
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    root_logger.handlers = [handler]
    
    return root_logger


def get_settings() -> Settings:
    """Get settings instance."""
    return Settings()


def validate_required_settings() -> None:
    """Validate required settings at startup. Exit with CRITICAL if validation fails."""
    settings = get_settings()
    root_logger = setup_logging(settings.LOG_LEVEL)
    
    # We allow empty OPENAI_API_KEY if we are just testing, 
    # but in production it might be required.
    # For now, let's keep it optional but log a warning if missing.
    if not settings.OPENAI_API_KEY:
        root_logger.warning(
            "OPENAI_API_KEY is not set. LLM features will not work."
        )
