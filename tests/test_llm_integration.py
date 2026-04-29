import pytest
from unittest.mock import MagicMock
from app.llm_integration import get_drug_recommendations, get_openai_api_key

def test_get_drug_recommendations_success(mocker):
    # Mock get_openai_api_key to avoid ValueError
    mocker.patch("app.llm_integration.get_openai_api_key", return_value="test_key")
    
    # Mock openai.ChatCompletion.create
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Test recommendation"
    mocker.patch("openai.ChatCompletion.create", return_value=mock_response)
    
    result = get_drug_recommendations(["Drug A", "Drug B"], "No interactions")
    assert result == "Test recommendation"

def test_get_drug_recommendations_no_api_key(mocker):
    # Mock get_openai_api_key to raise ValueError
    mocker.patch("app.llm_integration.get_openai_api_key", side_effect=ValueError("No API Key"))
    
    result = get_drug_recommendations(["Drug A", "Drug B"], "No interactions")
    assert "Analiza AI jest niedostępna" in result

def test_get_openai_api_key_missing(mocker):
    # Mock get_settings to return empty API key
    mock_settings = MagicMock()
    mock_settings.OPENAI_API_KEY = ""
    mocker.patch("app.llm_integration.get_settings", return_value=mock_settings)
    
    with pytest.raises(ValueError, match="OPENAI_API_KEY is not configured"):
        get_openai_api_key()

def test_get_openai_api_key_success(mocker):
    # Mock get_settings to return a valid API key
    mock_settings = MagicMock()
    mock_settings.OPENAI_API_KEY = "valid_key"
    mocker.patch("app.llm_integration.get_settings", return_value=mock_settings)
    
    assert get_openai_api_key() == "valid_key"
