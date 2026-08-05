import pytest
import os
import shutil
from bench.generator import QueryGenerator
from bench.runner import BenchmarkRunner
from bench.reporter import BenchmarkReporter

def test_query_generator():
    gen = QueryGenerator()
    
    lookups = gen.generate_point_lookups(5)
    assert len(lookups) == 5
    assert all("WHERE" in q for q in lookups)
    
    mixed = gen.generate_mixed(20)
    assert len(mixed) == 20

def test_benchmark_runner_and_reporter(tmp_path):
    runner = BenchmarkRunner()
    reporter = BenchmarkReporter()
    
    queries = [
        "SELECT * FROM users WHERE id = 123",
        "SELECT * FROM events WHERE device_id LIKE '%iphone%'",
        "SELECT event_type, count(*) FROM events GROUP BY event_type"
    ]
    
    comparison = runner.compare(queries)
    assert "summary" in comparison
    assert "details" in comparison
    assert comparison["summary"]["total_queries"] == 3
    
    text_report = reporter.generate_text_report(comparison)
    assert "QUERYWEAVE BENCHMARK REPORT" in text_report
    
    json_report = reporter.generate_json_report(comparison)
    assert '"total_queries": 3' in json_report
    
    # Test saving report
    out_dir = str(tmp_path / "reports")
    reporter.save_report(comparison, out_dir)
    assert os.path.exists(os.path.join(out_dir, "benchmark_summary.txt"))
    assert os.path.exists(os.path.join(out_dir, "benchmark_summary.json"))
