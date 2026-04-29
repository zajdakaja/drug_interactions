import pytest
from unittest.mock import MagicMock
from app.llm_integration import get_drug_recommendations, get_openai_api_key, gpt_enrich_education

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

def test_gpt_enrich_education_success(mocker):
    """Test successful GPT education enrichment."""
    # Mock get_openai_api_key to avoid ValueError
    mocker.patch("app.llm_integration.get_openai_api_key", return_value="test_key")
    
    # Mock openai.ChatCompletion.create
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = '''{
        "mechanism": "NSAIDs inhibit prostaglandin synthesis",
        "clinical_significance": "May increase risk of GI bleeding",
        "patient_advice": "Take with food. Report any stomach pain.",
        "source_url": "https://rxnav.nlm.nih.gov/REST/interaction/list.json?names=aspirin|ibuprofen"
    }'''
    mocker.patch("openai.ChatCompletion.create", return_value=mock_response)
    
    result = gpt_enrich_education(
        drug1="aspirin",
        drug2="ibuprofen",
        severity="moderate",
        description="Increased risk of GI bleeding",
        source="rxnorm"
    )
    
    assert result is not None
    assert result["mechanism"] == "NSAIDs inhibit prostaglandin synthesis"
    assert result["clinical_significance"] == "May increase risk of GI bleeding"
    assert result["patient_advice"] == "Take with food. Report any stomach pain."
    assert "rxnav.nlm.nih.gov" in result["source_url"]

def test_gpt_enrich_education_no_api_key(mocker):
    """Test GPT education enrichment when no API key is configured."""
    mocker.patch("app.llm_integration.get_openai_api_key", side_effect=ValueError("No API Key"))
    
    result = gpt_enrich_education(
        drug1="aspirin",
        drug2="ibuprofen",
        severity="moderate",
        description="Increased risk of GI bleeding",
        source="rxnorm"
    )
    
    assert result is None

def test_gpt_enrich_education_invalid_json(mocker):
    """Test GPT education enrichment when response is not valid JSON."""
    mocker.patch("app.llm_integration.get_openai_api_key", return_value="test_key")
    
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "This is not JSON"
    mocker.patch("openai.ChatCompletion.create", return_value=mock_response)
    
    result = gpt_enrich_education(
        drug1="aspirin",
        drug2="ibuprofen",
        severity="moderate",
        description="Increased risk of GI bleeding",
        source="rxnorm"
    )
    
    assert result is None

def test_gpt_enrich_education_missing_keys(mocker):
    """Test GPT education enrichment when response lacks required keys."""
    mocker.patch("app.llm_integration.get_openai_api_key", return_value="test_key")
    
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = '{"mechanism": "test", "clinical_significance": "test"}'
    mocker.patch("openai.ChatCompletion.create", return_value=mock_response)
    
    result = gpt_enrich_education(
        drug1="aspirin",
        drug2="ibuprofen",
        severity="moderate",
        description="Increased risk of GI bleeding",
        source="rxnorm"
    )
    
    assert result is None
