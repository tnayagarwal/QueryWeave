import time
from collections import Counter

class WorkloadForecaster:
    """
    WorkloadForecaster tracks query occurrences in a sliding time window and
    detects surges or trend patterns using exponential moving averages/rate comparison.
    """
    def __init__(self, window_minutes: int = 60):
        self.window_seconds = window_minutes * 60
        self.history = []  # List of tuples (timestamp, signature)

    def prune_old_records(self, now: float) -> None:
        """
        Removes records older than 2x window size to avoid growing memory indefinitely.
        We need 2x window size to compare current window vs previous window.
        """
        cutoff = now - (2 * self.window_seconds)
        self.history = [rec for rec in self.history if rec[0] >= cutoff]

    def record(self, signature: str, timestamp: float = None) -> None:
        """
        Records a query occurrence at the given timestamp (or current time).
        """
        now = timestamp if timestamp is not None else time.time()
        self.history.append((now, signature))
        self.prune_old_records(now)

    def get_trending(self, top_n: int = 10, now: float = None) -> list[dict]:
        """
        Identifies trending query signatures by comparing their rates in the
        current window vs the previous window.
        """
        now = now if now is not None else time.time()
        self.prune_old_records(now)

        current_boundary = now - self.window_seconds
        previous_boundary = now - (2 * self.window_seconds)

        current_counts = Counter()
        previous_counts = Counter()

        for ts, sig in self.history:
            if ts >= current_boundary:
                current_counts[sig] += 1
            elif ts >= previous_boundary:
                previous_counts[sig] += 1

        window_minutes = self.window_seconds / 60.0
        all_signatures = set(current_counts.keys()).union(previous_counts.keys())
        
        trending_list = []
        for sig in all_signatures:
            curr_count = current_counts[sig]
            prev_count = previous_counts[sig]

            curr_rate = curr_count / window_minutes
            prev_rate = prev_count / window_minutes

            # Calculate trend score matching config logic
            trend_score = curr_rate / (prev_rate + 1.0)

            # Classify trend status
            if trend_score > 3.0:
                trend = "surging"
            elif trend_score > 1.5:
                trend = "rising"
            elif trend_score > 0.7:
                trend = "stable"
            else:
                trend = "declining"

            trending_list.append({
                "signature": sig,
                "current_rate": round(curr_rate, 3),
                "previous_rate": round(prev_rate, 3),
                "trend_score": round(trend_score, 3),
                "trend": trend,
                "current_count": curr_count,
                "previous_count": prev_count
            })

        # Sort by trend_score descending
        trending_list.sort(key=lambda x: x["trend_score"], reverse=True)
        return trending_list[:top_n]

    def get_window_stats(self, now: float = None) -> dict:
        """
        Returns high-level statistics for the current window.
        """
        now = now if now is not None else time.time()
        self.prune_old_records(now)
        
        current_boundary = now - self.window_seconds
        current_records = [sig for ts, sig in self.history if ts >= current_boundary]
        
        unique_queries = len(set(current_records))
        total_queries = len(current_records)
        
        return {
            "total_queries": total_queries,
            "unique_signatures": unique_queries,
            "window_size_minutes": self.window_seconds / 60.0
        }
