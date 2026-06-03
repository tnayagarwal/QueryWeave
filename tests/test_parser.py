import pytest
from src.parser import QueryParser

def test_normalization_removes_literals():
    parser = QueryParser()
    
    # Queries with identical structures but different literal constants
    query1 = "SELECT user_id, email FROM accounts WHERE age > 18 AND status = 'active'"
    query2 = "SELECT user_id, email FROM accounts WHERE age > 65 AND status = 'suspended'"
    
    normalized1 = parser.normalize(query1)
    normalized2 = parser.normalize(query2)
    
    # Assert their structures are normalized to be identical
    assert normalized1 == normalized2
    assert "SELECT user_id, email FROM accounts WHERE age > '?' AND status = '?'" in normalized1
    
    # Assert they yield identical MD5 signatures
    sig1 = parser.get_signature(query1)
    sig2 = parser.get_signature(query2)
    assert sig1 == sig2

def test_normalization_handles_syntax_errors():
    parser = QueryParser()
    # Bad SQL
    query = "SELECT FROM users WHERE"
    normalized = parser.normalize(query)
    # Parser should fallback to stripped string gracefully
    assert normalized == query.strip()
