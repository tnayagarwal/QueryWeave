import pytest
from src.index_manager import IndexManager

def test_analyze_column():
    mgr = IndexManager()
    
    # Date/Time Column -> minmax
    stats1 = {"cardinality": 80000, "type": "DateTime"}
    res1 = mgr.analyze_column("events", "timestamp", stats1)
    assert res1["index_type"] == "minmax"
    
    # High cardinality column -> bloom_filter
    stats2 = {"cardinality": 50000, "type": "String"}
    res2 = mgr.analyze_column("events", "user_id", stats2)
    assert res2["index_type"] == "bloom_filter"
    assert "0.01" in res2["params"]
    
    # Low cardinality column -> set
    stats3 = {"cardinality": 12, "type": "String"}
    res3 = mgr.analyze_column("users", "status", stats3)
    assert res3["index_type"] == "set"
    assert "1000" in res3["params"]

def test_generate_ddl():
    mgr = IndexManager()
    ddl = mgr.generate_ddl("users", "status", "set", "1000")
    assert ddl == "ALTER TABLE users ADD INDEX idx_users_status_set status TYPE set(1000) GRANULARITY 1"

def test_recommend_indexes():
    mgr = IndexManager()
    sql = "SELECT * FROM events WHERE user_id = 'usr_100' AND timestamp > '2026-01-01 00:00:00'"
    
    table_stats = {
        "events": {
            "user_id": {"cardinality": 200000, "type": "String"},
            "timestamp": {"cardinality": 80000, "type": "DateTime"}
        }
    }
    
    recs = mgr.recommend_indexes(sql, table_stats)
    assert len(recs) == 2
    cols = [r["column"] for r in recs]
    assert "user_id" in cols
    assert "timestamp" in cols
