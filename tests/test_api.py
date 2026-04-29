import pytest

def test_list_drugs_empty(client):
    response = client.get("/list_drugs")
    assert response.status_code == 200, response.json()
    assert response.json() == []

def test_check_interactions_empty(client):
    response = client.post("/check_interactions", json={"drug_list": []})
    assert response.status_code == 200, response.json()
    data = response.json()
    assert data["warning"] == "Brak leków w zapytaniu"
    assert data["results"] == []

def test_check_interactions_single_drug(client):
    """Test that single drug returns appropriate warning."""
    response = client.post("/check_interactions", json={"drug_list": ["Aspirin"]})
    assert response.status_code == 200, response.json()
    data = response.json()
    assert "co najmniej dwóch różnych leków" in data["warning"]

def test_check_interactions_unknown_pair(client, mocker):
    """Test interaction check for unknown drug pair."""
    # Mock RxNorm to return no data
    mocker.patch("app.main.fetch_rxnorm_interactions", return_value=None)
    # Mock get_interaction to return None
    mocker.patch("app.data_store.get_interaction", return_value=None)
    # Mock GPT education to return None (no API key)
    mocker.patch("app.llm_integration.gpt_enrich_education", return_value=None)
    
    response = client.post("/check_interactions", json={"drug_list": ["UnknownDrug1", "UnknownDrug2"]})
    assert response.status_code == 200, response.json()
    data = response.json()
    assert len(data["results"]) == 1
    result = data["results"][0]
    assert result["pair"] == ["unknowndrug1", "unknowndrug2"]
    assert result["severity"] is None
    assert result["source"] is None
    assert result["warning"] is not None
    assert "Brak zweryfikowanych danych" in result["warning"]

def test_save_article_empty(client):
    response = client.post("/save_article", json={"article_text": ""})
    assert response.status_code == 200
    assert response.json()["error"] == "Blank article text"
