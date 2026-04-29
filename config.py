import logging
import os
import sys
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class Settings:
    """Application settings loaded from environment variables."""

    OPENAI_API_KEY: str = ""
    API_URL: str = "http://localhost:8000"

    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "drug_db"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = ""

    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_API_KEY: Optional[str] = None

    MONGO_URI: str = "mongodb://localhost:27017"

    LOG_LEVEL: str = "INFO"

    def __init__(self):
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
        self.API_URL = os.getenv("API_URL", "http://localhost:8000")

        self.POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
        self.POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
        self.POSTGRES_DB = os.getenv("POSTGRES_DB", "drug_db")
        self.POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
        self.POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")

        self.QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
        self.QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
        self.QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

        self.MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")

        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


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


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


def validate_required_settings() -> None:
    """Validate required settings at startup. Exit with CRITICAL if validation fails."""
    settings = get_settings()
    root_logger = setup_logging(settings.LOG_LEVEL)
    
    if not settings.OPENAI_API_KEY:
        root_logger.log(
            logging.CRITICAL,
            "OPENAI_API_KEY is required but not set. Please configure it in .env file."
        )
        sys.exit(1)
