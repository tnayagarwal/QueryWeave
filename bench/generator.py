import random

class QueryGenerator:
    """
    QueryGenerator generates realistic, synthetic workloads representing agent SQL queries
    across multiple classes of complexity to run against the database and proxy.
    """
    def __init__(self):
        self.event_types = ["click", "impression", "purchase", "signup", "login", "error", "view"]
        self.statuses = ["active", "suspended", "pending", "deleted", "verified"]
        self.countries = ["US", "IN", "DE", "FR", "GB", "CA", "AU", "JP"]

    def generate_point_lookups(self, n: int) -> list[str]:
        """
        Generates fast key-value lookups.
        """
        queries = []
        for _ in range(n):
            if random.choice([True, False]):
                user_id = f"usr_{random.randint(1000, 99999)}"
                queries.append(f"SELECT * FROM events WHERE user_id = '{user_id}'")
            else:
                user_id = random.randint(1, 500000)
                queries.append(f"SELECT * FROM users WHERE id = {user_id}")
        return queries

    def generate_range_scans(self, n: int) -> list[str]:
        """
        Generates time/numeric range queries.
        """
        queries = []
        for _ in range(n):
            min_age = random.randint(18, 50)
            max_age = min_age + random.randint(5, 20)
            queries.append(f"SELECT * FROM users WHERE age BETWEEN {min_age} AND {max_age}")
        return queries

    def generate_aggregations(self, n: int) -> list[str]:
        """
        Generates slow group-by aggregation queries.
        """
        queries = []
        for _ in range(n):
            threshold = random.randint(5, 50)
            queries.append(
                f"SELECT event_type, count(*) as cnt FROM events GROUP BY event_type HAVING cnt > {threshold}"
            )
        return queries

    def generate_joins(self, n: int) -> list[str]:
        """
        Generates join queries between users and events.
        """
        queries = []
        for _ in range(n):
            status = random.choice(self.statuses)
            queries.append(
                f"SELECT e.id, u.username FROM events e JOIN users u ON e.user_id = u.id WHERE u.status = '{status}'"
            )
        return queries

    def generate_fulltext(self, n: int) -> list[str]:
        """
        Generates substring search queries (LIKE '%term%') for tokenization optimization.
        """
        queries = []
        for _ in range(n):
            term = random.choice(self.event_types)
            queries.append(f"SELECT * FROM events WHERE device_id LIKE '%{term}%'")
        return queries

    def generate_mixed(self, n: int) -> list[str]:
        """
        Generates a balanced query workload containing all types.
        """
        queries = []
        generators = [
            self.generate_point_lookups,
            self.generate_range_scans,
            self.generate_aggregations,
            self.generate_joins,
            self.generate_fulltext
        ]
        
        counts = [n // len(generators)] * len(generators)
        # Add remainder to point lookups
        counts[0] += n - sum(counts)
        
        for gen, count in zip(generators, counts):
            queries.extend(gen(count))
            
        random.shuffle(queries)
        return queries
