import pytest
from fastapi.testclient import TestClient
from src.proxy import app

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_query_processing_low_cost():
    sql = "SELECT id FROM users WHERE id = 42"
    response = client.post("/query", json={"sql": sql})
    assert response.status_code == 200
    
    data = response.json()
    assert data["signature"] is not None
    assert data["cost_prediction"]["risk_level"] == "low"
    assert len(data["rewrites_applied"]) == 0

def test_query_processing_high_cost_optimization():
    # Query with LIKE triggering rewrite and recommendations
    sql = "SELECT * FROM events WHERE user_id = 'usr_123' AND device_id LIKE '%iphone%'"
    response = client.post("/query", json={"sql": sql})
    assert response.status_code == 200
    
    data = response.json()
    assert data["signature"] is not None
    # LIKE '%...%' will trigger high/medium cost
    assert len(data["rewrites_applied"]) > 0 or len(data["index_recommendations"]) > 0
    assert "hasToken" in data["optimized_sql"]

def test_stats_endpoint():
    response = client.get("/stats")
    assert response.status_code == 200
    assert "window_stats" in response.json()
    assert "trending_queries" in response.json()
