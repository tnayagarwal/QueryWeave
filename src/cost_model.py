import os
import json
import sqlglot
from sqlglot import exp

try:
    import numpy as np
    import pandas as pd
    import xgboost as xgb
    HAS_ML = True
except ImportError:
    HAS_ML = False

class CostPredictor:
    """
    CostPredictor estimates query execution cost (latency, rows scanned, and risk)
    using either an XGBoost model trained on historical system.query_log data
    or a heuristic fallback model.
    """
    def __init__(self, model_path: str = "models/cost_model.json", dialect="clickhouse"):
        self.model_path = model_path
        self.dialect = dialect
        self.model = None
        self.feature_names = [
            "num_predicates",
            "num_tables",
            "has_group_by",
            "has_order_by",
            "has_join",
            "has_subquery",
            "has_like",
            "has_in_clause",
            "num_columns_selected",
            "estimated_selectivity"
        ]
        self.load_model()

    def extract_features(self, sql_query: str) -> dict:
        """
        Parses SQL and extracts system features for the machine learning cost model.
        """
        features = {
            "num_predicates": 0,
            "num_tables": 0,
            "has_group_by": 0,
            "has_order_by": 0,
            "has_join": 0,
            "has_subquery": 0,
            "has_like": 0,
            "has_in_clause": 0,
            "num_columns_selected": 0,
            "estimated_selectivity": 1.0
        }
        
        try:
            expression = sqlglot.parse_one(sql_query, read=self.dialect)
            
            # Count referenced tables
            tables = set()
            for table_node in expression.find_all(exp.Table):
                tables.add(table_node.name)
            features["num_tables"] = len(tables)

            # Count selected columns
            selects = list(expression.find_all(exp.Select))
            if selects:
                features["num_columns_selected"] = len(selects[0].expressions)

            # Group, Order, Joins, Subqueries
            features["has_group_by"] = 1 if list(expression.find_all(exp.Group)) else 0
            features["has_order_by"] = 1 if list(expression.find_all(exp.Order)) else 0
            features["has_join"] = 1 if list(expression.find_all(exp.Join)) else 0
            features["has_subquery"] = 1 if list(expression.find_all(exp.Subquery)) else 0
            features["has_like"] = 1 if list(expression.find_all(exp.Like)) else 0
            features["has_in_clause"] = 1 if list(expression.find_all(exp.In)) else 0

            # Predicates count and selectivity estimation
            where_node = expression.args.get("where")
            if where_node:
                # Count binary expressions in WHERE (e.g. AND, OR, EQ, GT, etc.)
                predicates = list(where_node.find_all((exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Like, exp.In, exp.Between)))
                features["num_predicates"] = len(predicates)
                
                # Simple selectivity heuristic (smaller is more selective/faster)
                selectivity = 1.0
                for pred in predicates:
                    if isinstance(pred, exp.EQ):
                        selectivity *= 0.1  # High selectivity
                    elif isinstance(pred, (exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Between)):
                        selectivity *= 0.3  # Moderate selectivity
                    elif isinstance(pred, exp.In):
                        selectivity *= 0.2
                    elif isinstance(pred, exp.Like):
                        selectivity *= 0.5  # Scan heavy
                features["estimated_selectivity"] = max(selectivity, 0.0001)
            else:
                features["num_predicates"] = 0
                features["estimated_selectivity"] = 1.0  # Full table scan implied

        except Exception:
            # Fallback values if parsing fails
            features["num_tables"] = 1
            features["num_columns_selected"] = 5
            features["estimated_selectivity"] = 1.0

        return features

    def predict(self, sql_query: str) -> dict:
        """
        Predicts latency (ms), rows scanned, and risk level of a query.
        Falls back to heuristic rules if no ML model is loaded.
        """
        features = self.extract_features(sql_query)
        
        # If ML model is loaded and ML libraries are present
        if self.model and HAS_ML:
            try:
                df = pd.DataFrame([features])[self.feature_names]
                dmatrix = xgb.DMatrix(df)
                pred_latency = float(self.model.predict(dmatrix)[0])
                
                # Rows scanned approximation (heuristic correlated with latency and selectivity)
                base_rows = 1_000_000
                if features["num_predicates"] > 0:
                    estimated_rows = int(base_rows * features["estimated_selectivity"] * (features["num_tables"] + 1))
                else:
                    estimated_rows = base_rows * 10  # Full scan
                
                estimated_rows = max(estimated_rows, 100)
                risk_level = "low" if pred_latency < 100 else ("medium" if pred_latency < 500 else "high")
                
                return {
                    "estimated_latency_ms": round(pred_latency, 2),
                    "estimated_rows_scanned": estimated_rows,
                    "risk_level": risk_level,
                    "model_type": "xgboost"
                }
            except Exception:
                pass  # Fall through to heuristic

        # Heuristic Rule-Based Fallback
        latency = 50.0  # Base latency
        
        # Add latency for different constructs
        if features["has_join"]:
            latency += 200.0
        if features["has_subquery"]:
            latency += 300.0
        if features["has_group_by"]:
            latency += 150.0
        if features["has_like"]:
            latency += 500.0
        if features["num_predicates"] == 0:
            latency += 1000.0  # Full scan penalty
            
        latency += features["num_tables"] * 50.0
        latency += features["num_columns_selected"] * 5.0
        
        # Apply selectivity reduction
        latency = latency * (0.2 + 0.8 * features["estimated_selectivity"])
        
        risk_level = "low" if latency < 100 else ("medium" if latency < 500 else "high")
        estimated_rows = int(10_000_000 * features["estimated_selectivity"])
        if features["num_predicates"] == 0:
            estimated_rows = 10_000_000

        return {
            "estimated_latency_ms": round(latency, 2),
            "estimated_rows_scanned": max(estimated_rows, 10),
            "risk_level": risk_level,
            "model_type": "heuristic"
        }

    def train(self, training_data: list[dict]) -> None:
        """
        Trains an XGBoost model using historical query log records.
        Each record should contain 'sql' and 'latency_ms'.
        """
        if not HAS_ML:
            raise RuntimeError("ML dependencies (xgboost, pandas, numpy) not installed.")

        rows = []
        labels = []
        for record in training_data:
            sql = record.get("sql")
            latency = record.get("latency_ms")
            if sql and latency is not None:
                features = self.extract_features(sql)
                rows.append(features)
                labels.append(latency)

        if not rows:
            raise ValueError("No valid training samples provided.")

        df = pd.DataFrame(rows)[self.feature_names]
        dtrain = xgb.DMatrix(df, label=labels)
        
        # Train model
        params = {
            "max_depth": 5,
            "eta": 0.1,
            "objective": "reg:squarederror",
            "eval_metric": "rmse"
        }
        
        # Create models dir if not exists
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        
        self.model = xgb.train(params, dtrain, num_boost_round=100)
        self.model.save_model(self.model_path)

    def load_model(self) -> None:
        """
        Loads the saved XGBoost model from model_path.
        """
        if HAS_ML and os.path.exists(self.model_path):
            try:
                self.model = xgb.Booster()
                self.model.load_model(self.model_path)
            except Exception:
                self.model = None
