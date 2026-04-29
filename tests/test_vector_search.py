import pytest
from unittest.mock import MagicMock
from app.vector_search import insert_article_qdrant, search_similar_articles

def test_insert_article_qdrant(mock_qdrant, mocker):
    mock_model = mocker.patch("app.vector_search.get_model")
    mock_vector = MagicMock()
    mock_vector.tolist.return_value = [0.1] * 384
    mock_model.return_value.encode.return_value = mock_vector
    
    insert_article_qdrant("test text", 1)
    mock_qdrant.return_value.upsert.assert_called_once()

def test_search_similar_articles(mock_qdrant, mocker):
    mock_model = mocker.patch("app.vector_search.get_model")
    mock_vector = MagicMock()
    mock_vector.tolist.return_value = [0.1] * 384
    mock_model.return_value.encode.return_value = mock_vector
    mock_qdrant.return_value.search.return_value = [{"score": 0.9, "text": "result"}]
    
    results = search_similar_articles("query")
    assert len(results) == 1
    assert results[0]["score"] == 0.9
