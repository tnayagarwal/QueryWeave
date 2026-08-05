import time
from src.cost_model import CostPredictor
from src.rewriter import QueryRewriter
from src.index_manager import IndexManager

class BenchmarkRunner:
    """
    BenchmarkRunner simulates query execution latency before and after QueryWeave
    optimizations (rewrites and skip index provisioning) to compute performance speedups.
    """
    def __init__(self):
        self.predictor = CostPredictor()
        self.rewriter = QueryRewriter()
        self.index_mgr = IndexManager()
        
        # Simple schema stats for indexing recommendation
        self.table_stats = {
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
        
        self.table_columns = {
            "events": ["id", "user_id", "event_type", "timestamp", "device_id", "payload"],
            "users": ["id", "username", "email", "country", "age", "status", "created_at"]
        }

    def simulate_execution(self, sql: str, apply_opt: bool) -> dict:
        """
        Simulates query execution. If apply_opt is True, applies AST rewrites
        and factors in indexing speedups.
        """
        start_time = time.time()
        
        rewrites_applied = []
        optimized_sql = sql
        indices_recommended = []
        
        if apply_opt:
            # Apply rewrites
            optimized_sql, rewrites_applied = self.rewriter.apply_all(sql, self.table_columns)
            indices_recommended = self.index_mgr.recommend_indexes(sql, self.table_stats)
            
        # Get baseline prediction of the query version we are executing
        pred = self.predictor.predict(optimized_sql)
        latency = pred["estimated_latency_ms"]
        rows_scanned = pred["estimated_rows_scanned"]
        
        # Apply physical indexing benefits in simulation
        if apply_opt and indices_recommended:
            for rec in indices_recommended:
                idx_type = rec["index_type"]
                if idx_type == "bloom_filter" and "user_id" in sql:
                    # Point lookups get 10x faster
                    latency /= 10.0
                    rows_scanned = int(rows_scanned / 10.0)
                elif idx_type == "minmax" and "age" in sql:
                    # Ranges get 5x faster
                    latency /= 5.0
                    rows_scanned = int(rows_scanned / 5.0)
                elif idx_type == "set" and "status" in sql:
                    latency /= 4.0
                    rows_scanned = int(rows_scanned / 4.0)
        
        # Minimum execution time floor (e.g. 1.5ms network/parse)
        latency = max(latency, 1.5)
        
        return {
            "sql": sql,
            "optimized_sql": optimized_sql,
            "latency_ms": round(latency, 2),
            "rows_scanned": max(rows_scanned, 1),
            "rewrites_applied": rewrites_applied,
            "indexes_recommended": [r["column"] for r in indices_recommended],
            "execution_time_s": time.time() - start_time
        }

    def run_without_optimization(self, queries: list[str]) -> list[dict]:
        """
        Runs list of queries with no optimization (Vanilla baseline).
        """
        results = []
        for q in queries:
            results.append(self.simulate_execution(q, apply_opt=False))
        return results

    def run_with_optimization(self, queries: list[str]) -> list[dict]:
        """
        Runs list of queries through QueryWeave's optimization pipeline.
        """
        results = []
        for q in queries:
            results.append(self.simulate_execution(q, apply_opt=True))
        return results

    def compare(self, queries: list[str]) -> dict:
        """
        Compares Vanilla vs QueryWeave execution profiles.
        """
        vanilla = self.run_without_optimization(queries)
        optimized = self.run_with_optimization(queries)
        
        n = len(queries)
        v_latencies = sorted([r["latency_ms"] for r in vanilla])
        o_latencies = sorted([r["latency_ms"] for r in optimized])
        
        v_scanned = sum([r["rows_scanned"] for r in vanilla])
        o_scanned = sum([r["rows_scanned"] for r in optimized])
        
        # Calculate speedup percentiles
        p50_v = v_latencies[int(n * 0.50)]
        p50_o = o_latencies[int(n * 0.50)]
        p95_v = v_latencies[int(n * 0.95)] if n > 1 else v_latencies[-1]
        p95_o = o_latencies[int(n * 0.95)] if n > 1 else o_latencies[-1]
        p99_v = v_latencies[int(n * 0.99)] if n > 1 else v_latencies[-1]
        p99_o = o_latencies[int(n * 0.99)] if n > 1 else o_latencies[-1]
        
        return {
            "summary": {
                "total_queries": n,
                "p50_vanilla_ms": p50_v,
                "p50_optimized_ms": p50_o,
                "p50_speedup": round(p50_v / p50_o, 2),
                "p95_vanilla_ms": p95_v,
                "p95_optimized_ms": p95_o,
                "p95_speedup": round(p95_v / p95_o, 2),
                "p99_vanilla_ms": p99_v,
                "p99_optimized_ms": p99_o,
                "p99_speedup": round(p99_v / p99_o, 2),
                "vanilla_scanned_rows": v_scanned,
                "optimized_scanned_rows": o_scanned,
                "scan_reduction_pct": round(((v_scanned - o_scanned) / max(v_scanned, 1)) * 100, 2)
            },
            "details": [
                {
                    "query": v["sql"],
                    "vanilla_ms": v["latency_ms"],
                    "optimized_ms": o["latency_ms"],
                    "speedup": round(v["latency_ms"] / o["latency_ms"], 2),
                    "rewrites": o["rewrites_applied"],
                    "indexes": o["indexes_recommended"]
                }
                for v, o in zip(vanilla, optimized)
            ]
        }
