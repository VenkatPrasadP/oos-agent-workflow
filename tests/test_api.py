import os

from fastapi.testclient import TestClient

os.environ["DATA_SOURCE"] = "local_csv"

from oos_agents.api import app


client = TestClient(app)


def test_health_reports_production_controls():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert "azure_openai" in body
    assert "guardrails" in body
    assert "evaluation" in body


def test_governance_endpoint_documents_controls():
    response = client.get("/governance")
    assert response.status_code == 200
    controls = response.json()["responsible_ai"]["controls"]
    assert "Prompt-injection blocking" in controls


def test_query_endpoint_returns_governance_metadata():
    response = client.post("/query", json={"question": "DOT 1438 active", "top_k": 3})
    assert response.status_code == 200
    body = response.json()
    assert body["correlation_id"]
    assert body["governance"]["decision_type"] == "decision_support_only"
    assert body["evaluation"]["overall_passed"] is True
