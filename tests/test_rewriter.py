import pytest
from src.rewriter import QueryRewriter

def test_rewrite_like_to_hastoken():
    rewriter = QueryRewriter()
    
    # Simple LIKE with leading/trailing wildcard
    sql = "SELECT * FROM events WHERE device_id LIKE '%iphone%'"
    opt_sql, rules = rewriter.apply_all(sql)
    
    assert "rewrite_like_to_hastoken" in rules
    assert "hasToken" in opt_sql
    assert "device_id" in opt_sql
    assert "iphone" in opt_sql

def test_rewrite_subquery_to_join():
    rewriter = QueryRewriter()
    
    # Subquery IN clause
    sql = "SELECT * FROM users WHERE id IN (SELECT user_id FROM events WHERE event_type = 'purchase')"
    opt_sql, rules = rewriter.apply_all(sql)
    
    assert "rewrite_subquery_to_join" in rules
    assert "JOIN" in opt_sql
    assert "on id = user_id" in opt_sql.lower()

def test_rewrite_star_to_columns():
    rewriter = QueryRewriter()
    table_columns = {
        "users": ["id", "username", "email"]
    }
    
    # Star expansion
    sql = "SELECT * FROM users"
    opt_sql, rules = rewriter.apply_all(sql, table_columns=table_columns)
    
    assert "rewrite_star_to_columns" in rules
    assert "id" in opt_sql
    assert "username" in opt_sql
    assert "email" in opt_sql
    assert "*" not in opt_sql
