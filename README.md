# QueryWeave 🚀

QueryWeave is a **self-tuning ClickHouse query optimization proxy** designed to sit between AI agents (or complex client applications) and ClickHouse instances. It intercepts queries, parses their structures, predicts execution costs via learned models, automatically rewrites inefficient SQL clauses, and dynamically triggers secondary skip indexes (Bloom Filters, Sets, and MinMax).

---

## Architecture Diagram

```
                    ┌─────────────────────────────────┐
                    │        AI Agent / Client         │
                    └──────────────┬──────────────────┘
                                   │ SQL Query
                                   ▼
                    ┌─────────────────────────────────┐
                    │      FastAPI Proxy Gateway       │
                    │   (receives query, returns       │
                    │    results transparently)        │
                    └──────────────┬──────────────────┘
                                   │
                    ┌──────────────▼──────────────────┐
                    │        AST Parser Module         │
                    │  ┌───────────────────────────┐   │
                    │  │ sqlglot.parse(sql)        │   │
                    │  │ → normalize literals → ?  │   │
                    │  │ → extract table names     │   │
                    │  │ → extract column refs     │   │
                    │  │ → generate signature hash │   │
                    │  └───────────────────────────┘   │
                    └──────┬──────────────┬───────────┘
                           │              │
              ┌────────────▼───┐   ┌──────▼────────────┐
              │ Cost Predictor │   │  Query Rewriter    │
              │  (XGBoost)     │   │  (AST transforms)  │
              │                │   │                    │
              │ Predicts:      │   │ Rewrites:          │
              │ - latency_ms   │   │ - subquery→JOIN    │
              │ - rows_scanned │   │ - LIKE→hasToken    │
              │ - memory_bytes │   │ - predicate push   │
              └───────┬────────┘   └─────────┬─────────┘
                      │                      │
                      │    ┌─────────────┐   │
                      ├───►│   Decision   │◄──┘
                      │    │   Engine     │
                      │    │             │
                      │    │ If slow:    │
                      │    │ → Rewrite   │
                      │    │ → Add index │
                      │    │ → Add MV    │
                      │    └──────┬──────┘
                      │           │
                      │           ▼
                      │  ┌────────────────┐
                      │  │  Index Manager  │
                      │  │                │
                      │  │ ALTER TABLE    │
                      │  │ ADD INDEX ...  │
                      │  │ TYPE bloom_    │
                      │  │ filter / set / │
                      │  │ minmax         │
                      │  └────────┬───────┘
                      │           │
                      ▼           ▼
              ┌─────────────────────────────┐
              │         ClickHouse          │
              │                             │
              │  ┌───────────────────────┐  │
              │  │   system.query_log    │──┼──► Feeds back into
              │  │   (execution stats)   │  │    Cost Predictor
              │  └───────────────────────┘  │    (training data)
              └─────────────────────────────┘
```

---

## Quick Start

Run both the QueryWeave optimization gateway and ClickHouse in a single command using Docker:

```bash
docker-compose up --build
```

---

## Core Optimization Pipeline

1. **AST Parsing & Normalization**: interpets queries using `sqlglot` to replace literal bounds and generate structural hashes (signatures).
2. **Cost Prediction**: runs query signatures through a trained XGBoost classifier (or heuristic fallback) estimating latency and row scanning footprint.
3. **AST Query Rewriting**: automatically rewrites patterns (e.g. `LIKE '%value%'` to `hasToken(column, 'value')`, subqueries to explicit `JOIN` clauses, and star select expansions).
4. **Skip Index Recommendation**: dynamically creates secondary indexes based on column cardinality data.

---

## Run Benchmarks

To trigger a synthetic multi-query workload benchmarking vanilla ClickHouse against QueryWeave:

```bash
python -m pytest tests/
```

To run the benchmarking CLI and generate custom performance outputs:
```bash
python -m bench.runner
```

---

## Tech Stack

- **Python 3.11**
- **sqlglot** (Abstract Syntax Tree processing)
- **FastAPI** & **Uvicorn**
- **XGBoost** & **pandas** (Machine learning cost estimation)
- **Docker** & **Docker Compose**
- **pytest** (Test execution framework)

---

## License

MIT License.
