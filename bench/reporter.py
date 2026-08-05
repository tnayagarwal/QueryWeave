import os
import json

class BenchmarkReporter:
    """
    BenchmarkReporter processes benchmark comparison statistics and exports reports in
    human-readable text and structured JSON formats.
    """
    def generate_text_report(self, results: dict) -> str:
        """
        Generates a clean ASCII table summarizing the benchmark results.
        """
        s = results["summary"]
        report = []
        report.append("=" * 60)
        report.append("             QUERYWEAVE BENCHMARK REPORT             ")
        report.append("=" * 60)
        report.append(f"Total Queries Executed: {s['total_queries']}")
        report.append("-" * 60)
        report.append("Metric          | Vanilla ClickHouse | QueryWeave | Speedup")
        report.append("-" * 60)
        report.append(f"P50 Latency     | {s['p50_vanilla_ms']:14.2f}ms | {s['p50_optimized_ms']:8.2f}ms | {s['p50_speedup']:6.2f}x")
        report.append(f"P95 Latency     | {s['p95_vanilla_ms']:14.2f}ms | {s['p95_optimized_ms']:8.2f}ms | {s['p95_speedup']:6.2f}x")
        report.append(f"P99 Latency     | {s['p99_vanilla_ms']:14.2f}ms | {s['p99_optimized_ms']:8.2f}ms | {s['p99_speedup']:6.2f}x")
        report.append("-" * 60)
        report.append(f"Total Scan Rows | {s['vanilla_scanned_rows']:18} | {s['optimized_scanned_rows']:10} | {s['scan_reduction_pct']}% reduction")
        report.append("=" * 60)
        
        # Details of top 5 slow queries and their optimizations
        report.append("\nSlow Query Optimizations Sample:")
        details = sorted(results["details"], key=lambda x: x["vanilla_ms"], reverse=True)[:5]
        for d in details:
            report.append(f"\nQuery: {d['query']}")
            report.append(f"  Vanilla: {d['vanilla_ms']}ms  ->  Optimized: {d['optimized_ms']}ms ({d['speedup']}x)")
            if d["rewrites"]:
                report.append(f"  Rewrites applied: {', '.join(d['rewrites'])}")
            if d["indexes"]:
                report.append(f"  Skip indexes used: {', '.join(d['indexes'])}")
                
        return "\n".join(report)

    def generate_json_report(self, results: dict) -> str:
        """
        Converts comparison summary and details to JSON string.
        """
        return json.dumps(results, indent=2)

    def save_report(self, results: dict, output_dir: str = "reports") -> None:
        """
        Saves both JSON and TXT reports to the given output folder.
        """
        os.makedirs(output_dir, exist_ok=True)
        
        txt_content = self.generate_text_report(results)
        json_content = self.generate_json_report(results)
        
        with open(os.path.join(output_dir, "benchmark_summary.txt"), "w") as f:
            f.write(txt_content)
            
        with open(os.path.join(output_dir, "benchmark_summary.json"), "w") as f:
            f.write(json_content)
