from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
import time

from src.config import config
from src.parser import QueryParser
from src.rewriter import QueryRewriter
from src.cost_model import CostPredictor
from src.index_manager import IndexManager
from src.forecaster import WorkloadForecaster

# Initialize FastAPI App
app = FastAPI(title="QueryWeave Proxy Gateway", version="0.1.0")

# Setup components
parser = QueryParser()
rewriter = QueryRewriter()
cost_predictor = CostPredictor(model_path=config.cost_model_path)
index_manager = IndexManager()
forecaster = WorkloadForecaster(window_minutes=config.forecast_window_minutes)

# Mock metadata to allow the proxy to run standalone
MOCK_TABLE_STATS = {
    "events": {
        "user_id": {"cardinality": 250000, "type": "String"},
        "event_type": {"cardinality": 15, "type": "String"},
        "timestamp": {"cardinality": 950000, "type": "DateTime"},
        "device_id": {"cardinality": 80000, "type": "String"},
    },
    "users": {
        "id": {"cardinality": 500000, "type": "UInt32"},
        "country": {"cardinality": 195, "type": "String"},
        "age": {"cardinality": 100, "type": "UInt8"},
        "status": {"cardinality": 5, "type": "String"},
    }
}

MOCK_TABLE_COLUMNS = {
    "events": ["id", "user_id", "event_type", "timestamp", "device_id", "payload"],
    "users": ["id", "username", "email", "country", "age", "status", "created_at"]
}

# In-memory database of seen signatures to support the /signatures endpoint
known_signatures = {}

class QueryRequest(BaseModel):
    sql: str

class QueryResponse(BaseModel):
    original_sql: str
    optimized_sql: str
    signature: str
    cost_prediction: dict
    rewrites_applied: list[str]
    index_recommendations: list[dict]

@app.post("/query", response_model=QueryResponse)
async def process_query(request: QueryRequest):
    """
    POST /query endpoint analyzes, predicts cost, rewrites SQL, and recommends indexes.
    """
    sql = request.sql.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="Query SQL cannot be empty")

    # 1. Parse and extract signature
    signature = parser.get_signature(sql)
    
    # 2. Record query in workload forecaster
    forecaster.record(signature, time.time())
    
    # 3. Predict cost
    prediction = cost_predictor.predict(sql)
    
    # 4. Optimize/Rewrite query if risk level is medium or high
    optimized_sql = sql
    rewrites_applied = []
    if prediction["risk_level"] in ["medium", "high"]:
        optimized_sql, rewrites_applied = rewriter.apply_all(sql, MOCK_TABLE_COLUMNS)
        
    # 5. Recommend Skip Indexes based on query structure
    index_recommendations = index_manager.recommend_indexes(sql, MOCK_TABLE_STATS)
    
    # Update known signatures stats
    if signature not in known_signatures:
        known_signatures[signature] = {
            "signature": signature,
            "normalized_sql": parser.normalize(sql),
            "calls": 0,
            "first_seen": time.time(),
            "last_seen": time.time()
        }
    known_signatures[signature]["calls"] += 1
    known_signatures[signature]["last_seen"] = time.time()

    return QueryResponse(
        original_sql=sql,
        optimized_sql=optimized_sql,
        signature=signature,
        cost_prediction=prediction,
        rewrites_applied=rewrites_applied,
        index_recommendations=index_recommendations
    )

@app.get("/health")
async def health_check():
    """
    Health check endpoint.
    """
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "config": {
            "clickhouse_host": config.clickhouse_host,
            "proxy_port": config.proxy_port,
            "scan_amplification_threshold": config.scan_amplification_threshold
        }
    }

@app.get("/stats")
async def stats():
    """
    Returns forecaster trending data and sliding window metrics.
    """
    trending = forecaster.get_trending(top_n=10)
    window_stats = forecaster.get_window_stats()
    
    return {
        "window_stats": window_stats,
        "trending_queries": trending
    }

@app.get("/signatures")
async def get_signatures():
    """
    Returns all query signatures detected by this proxy instance.
    """
    return list(known_signatures.values())
