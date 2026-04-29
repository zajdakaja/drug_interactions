import pytest
from app.data_store import save_drug_postgres, Drug, save_article_mongo

def test_save_drug_postgres(db_session):
    drug_id = save_drug_postgres(db_session, "Aspirin", "Test interactions")
    assert drug_id is not None
    
    drug = db_session.query(Drug).filter(Drug.drug_name == "Aspirin").first()
    assert drug.interactions == "Test interactions"

def test_save_article_mongo():
    from unittest.mock import MagicMock
    mock_client = MagicMock()
    mock_collection = mock_client["drug_mongo"]["articles"]
    mock_collection.insert_one.return_value.inserted_id = "test_id"
    
    result = save_article_mongo(mock_client, "Test article")
    assert result == "test_id"
