import logging
import os

import psycopg2
import pymongo
from dotenv import load_dotenv

from config import get_settings

load_dotenv()

logger = logging.getLogger(__name__)


class StorageWarning(Exception):
    """Custom exception for storage-related warnings that allow graceful degradation."""
    pass


def get_postgres_config():
    """
    Retrieves the PostgreSQL configuration from the .env file or environment variables.
    """
    settings = get_settings()
    
    return {
        'host': settings.POSTGRES_HOST,
        'port': settings.POSTGRES_PORT,
        'dbname': settings.POSTGRES_DB,
        'user': settings.POSTGRES_USER,
        'password': settings.POSTGRES_PASSWORD
    }


def get_mongo_uri():
    """
    Retrieves the MongoDB URI from the .env file or uses the default value.
    """
    settings = get_settings()
    return settings.MONGO_URI


def save_drug_postgres(drug_name: str, interactions: str):
    """
    Saves the drug information to the 'drugs' table in PostgreSQL.
    
    Raises:
        StorageWarning: When PostgreSQL connection or write fails.
    """
    try:
        db_config = get_postgres_config()
        with psycopg2.connect(**db_config) as conn:
            with conn.cursor() as cursor:
                insert_query = """
                INSERT INTO drugs (drug_name, interactions)
                VALUES (%s, %s)
                RETURNING id
                """
                cursor.execute(insert_query, (drug_name, interactions))
                new_id = cursor.fetchone()[0]
                logger.info(f"Saved to PostgreSQL, ID = {new_id}")
    except psycopg2.OperationalError as e:
        logger.warning(f"PostgreSQL connection error: {e}")
        raise StorageWarning(f"Nie można połączyć się z bazą danych PostgreSQL: {e}")
    except psycopg2.IntegrityError as e:
        logger.warning(f"PostgreSQL integrity error: {e}")
        raise StorageWarning(f"Błąd integralności danych w PostgreSQL: {e}")
    except Exception as e:
        logger.warning(f"PostgreSQL error: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania do PostgreSQL: {e}")


def save_article_mongo(article_text: str):
    """
    Saves the article to the 'articles' collection in the 'drug_mongo' database.
    
    Raises:
        StorageWarning: When MongoDB connection or write fails.
    """
    try:
        mongo_uri = get_mongo_uri()
        client = pymongo.MongoClient(mongo_uri)
        db = client["drug_mongo"]
        collection = db["articles"]
        doc = {"content": article_text}
        result = collection.insert_one(doc)
        logger.info(f"The article was saved in MongoDB, ID = {result.inserted_id}")
    except pymongo.errors.ConnectionFailure as e:
        logger.warning(f"MongoDB connection failure: {e}")
        raise StorageWarning(f"Nie można połączyć się z bazą danych MongoDB: {e}")
    except pymongo.errors.PyMongoError as e:
        logger.warning(f"MongoDB error: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania do MongoDB: {e}")
    except Exception as e:
        logger.warning(f"MongoDB error: {e}")
        raise StorageWarning(f"Błąd podczas zapisywania do MongoDB: {e}")


if __name__ == "__main__":
    from config import setup_logging, validate_required_settings
    
    setup_logging()
    validate_required_settings()
    
    try:
        logger.info("Testing the connection to PostgreSQL.....")
        save_drug_postgres("Aspirin", "Possible interactions with Ibuprofen")
        
        logger.info("Testing the connection to MongoDB...")
        save_article_mongo("Test article on drug interactions.")
    except StorageWarning as error:
        logger.error(f"Storage warning encountered: {error}")
