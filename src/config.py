import os
from dataclasses import dataclass

@dataclass
class Config:
    """
    Configuration settings for QueryWeave proxy and optimizer.
    """
    clickhouse_host: str = os.getenv("CLICKHOUSE_HOST", "localhost")
    clickhouse_port: int = int(os.getenv("CLICKHOUSE_PORT", "8123"))
    clickhouse_user: str = os.getenv("CLICKHOUSE_USER", "default")
    clickhouse_password: str = os.getenv("CLICKHOUSE_PASSWORD", "")
    clickhouse_database: str = os.getenv("CLICKHOUSE_DATABASE", "default")
    
    proxy_port: int = int(os.getenv("PROXY_PORT", "8088"))
    cost_model_path: str = os.getenv("COST_MODEL_PATH", "models/cost_model.json")
    
    scan_amplification_threshold: float = float(os.getenv("SCAN_AMPLIFICATION_THRESHOLD", "10.0"))
    index_confidence_threshold: float = float(os.getenv("INDEX_CONFIDENCE_THRESHOLD", "0.7"))
    forecast_window_minutes: int = int(os.getenv("FORECAST_WINDOW_MINUTES", "60"))

# Global configuration instance
config = Config()
