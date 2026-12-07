# GridQueue

Grid interconnection, geospatial siting, study document extraction, and permission-aware RAG for utilities and developers facing data center load queues.

## What Is Built (Phase 1–2 MVP)
- **Geospatial Siting (`src/gridqueue/siting.py`):** Scores candidate sites by substation distance, flood exposure, and LiDAR canopy risk.
- **Document Intelligence (`src/gridqueue/extract.py`):** Pydantic-validated extraction of interconnection study fields (`queue_id`, `mw_requested`, `upgrade_cost_musd`, `in_service_year`, `binding_constraint`) with field-level accuracy evaluation.
- **Permission-Aware Cited RAG (`src/gridqueue/rag.py`):** Enforces pre-retrieval RBAC, tenant isolation, temporal staleness filtering, PII redaction, prompt-injection blocking, and abstention when authorized evidence is absent.
- **Portfolio MILP Optimizer (`src/gridqueue/optimize.py`):** SciPy MILP selecting interconnection requests under upgrade-budget and substation-capacity constraints vs. a First-Come-First-Served (FCFS) baseline.
- **FastAPI Service (`src/gridqueue/api.py`):** Typed REST endpoint with authentication headers and OpenAPI schema (ready for `.NET` client generation).

## Reproduce
```bash
make install
make test
make demo
```

## Planned Next Phases
- PostGIS + Overture/USGS 3DEP LiDAR corridor pipeline
- Generated ASP.NET Core client from OpenAPI spec
- Live latency and token-cost benchmark table
