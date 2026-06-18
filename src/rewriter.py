import sqlglot
from sqlglot import exp

class QueryRewriter:
    """
    QueryRewriter applies semantic optimizations to SQL ASTs using sqlglot,
    translating inefficient patterns into ClickHouse-specific or join-optimized forms.
    """
    def __init__(self, dialect="clickhouse"):
        self.dialect = dialect

    def rewrite_like_to_hastoken(self, expression: exp.Expression) -> tuple[exp.Expression, bool]:
        """
        Translates `LIKE '%term%'` into ClickHouse's optimized `hasToken(column, 'term')`
        when the wildcard pattern allows tokenized lookups.
        """
        rewritten = False
        # Find all Like expressions in the AST
        for node in expression.find_all(exp.Like):
            try:
                pattern = node.args.get("expression")
                if isinstance(pattern, exp.Literal) and pattern.is_string:
                    val = pattern.this
                    # Check if it has leading and trailing wildcards (e.g. %term%)
                    if val.startswith("%") and val.endswith("%") and len(val) > 2:
                        term = val[1:-1]
                        # Ensure term doesn't contain further wildcards
                        if "%" not in term and "_" not in term:
                            column = node.this
                            # Construct hasToken(column, 'term')
                            has_token_func = exp.Anonymous(
                                this="hasToken",
                                expressions=[column, exp.Literal.string(term)]
                            )
                            node.replace(has_token_func)
                            rewritten = True
            except Exception:
                continue
        return expression, rewritten

    def rewrite_subquery_to_join(self, expression: exp.Expression) -> tuple[exp.Expression, bool]:
        """
        Rewrites simple `col IN (SELECT col2 FROM table2 WHERE ...)` into a explicit JOIN.
        """
        rewritten = False
        # Find Select expressions that have subqueries in WHERE
        for select_node in expression.find_all(exp.Select):
            where_node = select_node.args.get("where")
            if not where_node:
                continue

            # Look for In nodes inside WHERE
            for in_node in where_node.find_all(exp.In):
                try:
                    query_node = in_node.args.get("query")
                    # If it's a Subquery SELECT
                    if isinstance(query_node, (exp.Select, exp.Subquery)):
                        subselect = query_node.this if isinstance(query_node, exp.Subquery) else query_node
                        
                        # We only optimize simple subqueries with single select column
                        if len(subselect.expressions) == 1:
                            subquery_col = subselect.expressions[0]
                            main_col = in_node.this
                            
                            # Extract table name from subselect
                            from_table = subselect.args.get("from_")
                            if from_table:
                                table_node = from_table.this
                                table_name = table_node.alias_or_name
                                
                                # Perform transformation: Remove IN clause, add JOIN
                                # 1. Remove In node from WHERE
                                in_node.replace(exp.true())
                                
                                # 2. Add JOIN node to SELECT
                                join_cond = exp.EQ(this=main_col, expression=subquery_col)
                                join_node = exp.Join(this=table_node, kind="INNER", on=join_cond)
                                select_node.join(join_node, copy=False)
                                
                                # 3. Append subquery's WHERE clauses to main WHERE if present
                                subquery_where = subselect.args.get("where")
                                if subquery_where:
                                    select_node.where(subquery_where.this, copy=False)
                                
                                rewritten = True
                except Exception:
                    continue
        return expression, rewritten

    def rewrite_star_to_columns(self, expression: exp.Expression, table_columns: dict[str, list[str]]) -> tuple[exp.Expression, bool]:
        """
        Replaces `SELECT *` with an explicit list of columns from table metadata
        to prevent scanning unnecessary column files in ClickHouse.
        """
        rewritten = False
        for select_node in expression.find_all(exp.Select):
            # Check if select list contains a Star
            stars = [node for node in select_node.expressions if isinstance(node, exp.Star)]
            if stars:
                # Find table name
                from_node = select_node.args.get("from_")
                if from_node:
                    table_name = from_node.this.alias_or_name
                    columns = table_columns.get(table_name)
                    if columns:
                        # Replace the Star node with explicit columns
                        new_expressions = []
                        for node in select_node.expressions:
                            if isinstance(node, exp.Star):
                                # Add all explicit columns
                                for col in columns:
                                    new_expressions.append(exp.column(col))
                            else:
                                new_expressions.append(node)
                        select_node.set("expressions", new_expressions)
                        rewritten = True
        return expression, rewritten

    def apply_all(self, sql_query: str, table_columns: dict[str, list[str]] = None) -> tuple[str, list[str]]:
        """
        Parses the SQL, applies all optimization rules, and returns the optimized SQL
        along with a list of rules that were applied.
        """
        applied_rules = []
        try:
            expression = sqlglot.parse_one(sql_query, read=self.dialect)
            
            # Rule 1: LIKE to hasToken
            expression, rewritten_like = self.rewrite_like_to_hastoken(expression)
            if rewritten_like:
                applied_rules.append("rewrite_like_to_hastoken")

            # Rule 2: Subquery to JOIN
            expression, rewritten_join = self.rewrite_subquery_to_join(expression)
            if rewritten_join:
                applied_rules.append("rewrite_subquery_to_join")

            # Rule 3: Star to Columns
            if table_columns:
                expression, rewritten_star = self.rewrite_star_to_columns(expression, table_columns)
                if rewritten_star:
                    applied_rules.append("rewrite_star_to_columns")

            return expression.sql(dialect=self.dialect), applied_rules
        except Exception:
            return sql_query, []
