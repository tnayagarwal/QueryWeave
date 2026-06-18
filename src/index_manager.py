import sqlglot
from sqlglot import exp

class IndexManager:
    """
    IndexManager recommends and generates ClickHouse skip index DDL statements
    based on table schema statistics and query predicate usage.
    """
    def __init__(self, dialect="clickhouse"):
        self.dialect = dialect

    def analyze_column(self, table: str, column: str, stats: dict) -> dict:
        """
        Determines the most appropriate ClickHouse secondary index based on column metrics.
        - cardinality: number of unique values
        - type: data type (string, numeric, date, etc.)
        """
        cardinality = stats.get("cardinality", 0)
        data_type = stats.get("type", "String").lower()

        # Rule-based skip index determination
        if "date" in data_type or "time" in data_type or any(t in data_type for t in ["int", "float", "decimal"]):
            # For ordered/numeric ranges, minmax index is best
            return {
                "index_type": "minmax",
                "params": "",
                "confidence": 0.85,
                "reason": f"Column '{column}' in '{table}' has numeric/date type '{data_type}', optimal for minmax boundaries."
            }
        elif cardinality > 10000:
            # High cardinality discrete values (e.g. UUID, User IDs)
            return {
                "index_type": "bloom_filter",
                "params": "0.01",  # 1% false positive rate
                "confidence": 0.90,
                "reason": f"Column '{column}' in '{table}' has high cardinality ({cardinality}), optimal for bloom filter checks."
            }
        elif cardinality > 0 and cardinality < 1000:
            # Low cardinality values (e.g. status, country, category)
            return {
                "index_type": "set",
                "params": "1000",  # Max size of set
                "confidence": 0.80,
                "reason": f"Column '{column}' in '{table}' has low cardinality ({cardinality}), optimal for set inclusion."
            }
        
        # Fallback default
        return {
            "index_type": "bloom_filter",
            "params": "0.05",
            "confidence": 0.50,
            "reason": f"Default index selected for column '{column}'."
        }

    def generate_ddl(self, table: str, column: str, index_type: str, params: str) -> str:
        """
        Generates the ALTER TABLE ADD INDEX DDL and corresponding MATERIALIZE query.
        """
        index_name = f"idx_{table}_{column}_{index_type}"
        param_str = f"({params})" if params else ""
        
        ddl = f"ALTER TABLE {table} ADD INDEX {index_name} {column} TYPE {index_type}{param_str} GRANULARITY 1"
        return ddl

    def recommend_indexes(self, sql_query: str, table_stats: dict) -> list[dict]:
        """
        Parses query, identifies filtering columns in WHERE predicates, and returns recommendations.
        `table_stats` format: { "table_name": { "column_name": { "cardinality": int, "type": str } } }
        """
        recommendations = []
        try:
            expression = sqlglot.parse_one(sql_query, read=self.dialect)
            
            # Resolve aliases to build a mapping: alias -> table_name
            alias_to_table = {}
            for table_node in expression.find_all(exp.Table):
                table_name = table_node.name
                alias = table_node.alias_or_name
                alias_to_table[alias] = table_name

            # Find all WHERE components
            where_node = expression.args.get("where")
            if not where_node:
                return []

            # Extract referenced columns in predicates
            seen_columns = set()
            for col_node in where_node.find_all(exp.Column):
                col_name = col_node.name
                table_alias = col_node.text("table") or list(alias_to_table.keys())[0] if alias_to_table else ""
                table_name = alias_to_table.get(table_alias, table_alias)

                if not table_name or not col_name:
                    continue

                seen_key = (table_name, col_name)
                if seen_key in seen_columns:
                    continue
                seen_columns.add(seen_key)

                # Look up stats
                stats = table_stats.get(table_name, {}).get(col_name)
                if stats:
                    analysis = self.analyze_column(table_name, col_name, stats)
                    ddl = self.generate_ddl(table_name, col_name, analysis["index_type"], analysis["params"])
                    
                    recommendations.append({
                        "table": table_name,
                        "column": col_name,
                        "index_type": analysis["index_type"],
                        "ddl": ddl,
                        "confidence": analysis["confidence"],
                        "reason": analysis["reason"]
                    })
        except Exception:
            pass

        return recommendations
