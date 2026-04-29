import pytest

def test_list_drugs_empty(client):
    response = client.get("/list_drugs")
    assert response.status_code == 200, response.json()
    assert response.json() == []

def test_check_interactions_empty(client):
    response = client.post("/check_interactions", json={"drug_list": []})
    assert response.status_code == 200, response.json()
    data = response.json()
    assert data["recommendations"] == "Brak leków w zapytaniu"

def test_save_article_empty(client):
    response = client.post("/save_article", json={"article_text": ""})
    assert response.status_code == 200
    assert response.json()["error"] == "Blank article text"
