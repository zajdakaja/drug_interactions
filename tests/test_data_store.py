import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock
from app.data_store import (
    save_drug_postgres, 
    Drug, 
    save_article_mongo,
    get_cached_interaction,
    is_cache_valid,
    save_rxnorm_result,
    save_no_data_cache,
    get_sorted_pair,
    InteractionCache
)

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

def test_get_sorted_pair():
    """Test that get_sorted_pair returns drugs in alphabetical order."""
    # When drug1 <= drug2
    result = get_sorted_pair("aspirin", "ibuprofen")
    assert result == ("aspirin", "ibuprofen")
    
    # When drug1 > drug2
    result = get_sorted_pair("ibuprofen", "aspirin")
    assert result == ("aspirin", "ibuprofen")
    
    # When same drug
    result = get_sorted_pair("aspirin", "aspirin")
    assert result == ("aspirin", "aspirin")

def test_is_cache_valid_rxnorm_fresh():
    """Test that fresh RxNorm cache entries are valid."""
    cached_at = datetime.utcnow() - timedelta(days=5)
    assert is_cache_valid(cached_at, "rxnorm") is True

def test_is_cache_valid_rxnorm_expired():
    """Test that expired RxNorm cache entries are invalid."""
    cached_at = datetime.utcnow() - timedelta(days=31)
    assert is_cache_valid(cached_at, "rxnorm") is False

def test_is_cache_valid_manual_seed():
    """Test that manual_seed entries are always valid (cached_at=None)."""
    assert is_cache_valid(None, "manual_seed") is True

def test_is_cache_valid_no_data():
    """Test that no_data entries are always valid (cached_at=None)."""
    assert is_cache_valid(None, "no_data") is True

def test_get_cached_interaction(db_session):
    """Test fetching cached interactions."""
    # Create a cache entry
    cache_entry = InteractionCache(
        drug1_norm="aspirin",
        drug2_norm="ibuprofen",
        severity="moderate",
        description="Test interaction",
        source="rxnorm",
        confidence="medium",
        cached_at=datetime.utcnow()
    )
    db_session.add(cache_entry)
    db_session.commit()
    
    # Query should find the entry regardless of order
    result1 = get_cached_interaction(db_session, "aspirin", "ibuprofen")
    assert result1 is not None
    assert result1.severity == "moderate"
    
    result2 = get_cached_interaction(db_session, "ibuprofen", "aspirin")
    assert result2 is not None
    assert result2.severity == "moderate"
    
    # Non-existent pair should return None
    result3 = get_cached_interaction(db_session, "metformin", "alcohol")
    assert result3 is None

def test_save_rxnorm_result(db_session):
    """Test saving RxNorm results to cache."""
    cache_entry = save_rxnorm_result(
        db_session,
        drug1_norm="warfarin",
        drug2_norm="aspirin",
        severity="high",
        description="Increased bleeding risk",
        confidence="medium"
    )
    
    assert cache_entry is not None
    assert cache_entry.source == "rxnorm"
    assert cache_entry.severity == "high"
    assert cache_entry.cached_at is not None
    
    # Should be able to retrieve it
    retrieved = get_cached_interaction(db_session, "warfarin", "aspirin")
    assert retrieved is not None
    assert retrieved.severity == "high"

def test_save_rxnorm_result_update(db_session):
    """Test updating existing RxNorm cache entry."""
    # First save
    cache_entry1 = save_rxnorm_result(
        db_session,
        drug1_norm="testdrug1",
        drug2_norm="testdrug2",
        severity="low",
        description="Initial description",
        confidence="low"
    )
    original_cached_at = cache_entry1.cached_at
    
    # Update with new data
    cache_entry2 = save_rxnorm_result(
        db_session,
        drug1_norm="testdrug1",
        drug2_norm="testdrug2",
        severity="high",
        description="Updated description",
        confidence="high"
    )
    
    assert cache_entry2.id == cache_entry1.id
    assert cache_entry2.severity == "high"
    assert cache_entry2.cached_at > original_cached_at

def test_save_no_data_cache(db_session):
    """Test saving no_data cache entries."""
    cache_entry = save_no_data_cache(
        db_session,
        drug1_norm="unknown1",
        drug2_norm="unknown2"
    )
    
    assert cache_entry is not None
    assert cache_entry.source == "no_data"
    assert cache_entry.severity is None
    assert cache_entry.cached_at is None  # Never expires
    
    # Should not create duplicate entries
    cache_entry2 = save_no_data_cache(
        db_session,
        drug1_norm="unknown1",
        drug2_norm="unknown2"
    )
    assert cache_entry2.id == cache_entry.id
