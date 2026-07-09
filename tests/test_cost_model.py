import pytest
from src.cost_model import CostPredictor

def test_extract_features():
    predictor = CostPredictor()
    sql = "SELECT username, email FROM users WHERE age > 18 AND status = 'active' GROUP BY username"
    
    features = predictor.extract_features(sql)
    assert features["num_predicates"] == 2
    assert features["num_tables"] == 1
    assert features["has_group_by"] == 1
    assert features["has_join"] == 0
    assert features["num_columns_selected"] == 2
    assert features["estimated_selectivity"] < 1.0

def test_predict_fallback():
    predictor = CostPredictor()
    
    # Fast query (low risk)
    fast_sql = "SELECT id FROM users WHERE id = 42"
    pred_fast = predictor.predict(fast_sql)
    assert pred_fast["risk_level"] == "low"
    assert pred_fast["estimated_latency_ms"] < 100
    
    # Slow query (high risk - contains JOIN and no WHERE clause)
    slow_sql = "SELECT * FROM events JOIN users ON events.user_id = users.id"
    pred_slow = predictor.predict(slow_sql)
    assert pred_slow["risk_level"] == "high"
    assert pred_slow["estimated_latency_ms"] > 500
