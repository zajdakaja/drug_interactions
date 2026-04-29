import pytest
from app.data_fetch import fetch_drug_data_fda

def test_fetch_drug_data_fda_success(mock_fda):
    mock_fda.return_value.status_code = 200
    mock_fda.return_value.json.return_value = {"results": [{"description": ["Test drug"]}]}
    
    result = fetch_drug_data_fda("Aspirin")
    assert result["results"][0]["description"][0] == "Test drug"

def test_fetch_drug_data_fda_failure(mock_fda):
    mock_fda.return_value.raise_for_status.side_effect = Exception("API error")
    
    result = fetch_drug_data_fda("Aspirin")
    assert result == {}
