import pytest
from app.data_store import save_drug_postgres, Drug, save_article_mongo

def test_save_drug_postgres(db_session, mocker):
    # Mock SessionLocal to use our test db_session
    mocker.patch("app.data_store.SessionLocal", return_value=db_session)
    
    drug_id = save_drug_postgres("Aspirin", "Test interactions")
    assert drug_id is not None
    
    drug = db_session.query(Drug).filter(Drug.drug_name == "Aspirin").first()
    assert drug.interactions == "Test interactions"

def test_save_article_mongo(mock_mongo):
    mock_collection = mock_mongo.__getitem__.return_value.__getitem__.return_value
    mock_collection.insert_one.return_value.inserted_id = "test_id"
    
    result = save_article_mongo("Test article")
    assert result == "test_id"
