# GridQueue

Grid interconnection, geospatial siting, study document extraction, and permission-aware RAG for utilities and developers facing data center load queues.

## What Is Built (Phase 1–2 MVP)
- **Geospatial Siting (`src/gridqueue/siting.py`):** Scores candidate sites by substation distance, flood exposure, and LiDAR canopy risk.
- **Document Intelligence (`src/gridqueue/extract.py`):** Pydantic-validated extraction of interconnection study fields (`queue_id`, `mw_requested`, `upgrade_cost_musd`, `in_service_year`, `binding_constraint`) with field-level accuracy evaluation. Fields not found in the text are returned as empty (`None`) and listed in `missing_fields`, and the record is flagged `needs_review`; no default values are filled in.
- **Permission-Aware Cited RAG (`src/gridqueue/rag.py`):** Enforces pre-retrieval RBAC, tenant isolation, temporal staleness filtering, PII redaction, prompt-injection blocking, and abstention when authorized evidence is absent. A role reads a document only if the document lists that role; no role, including `admin`, bypasses the check.
- **Portfolio MILP Optimizer (`src/gridqueue/optimize.py`):** SciPy MILP selecting interconnection requests under upgrade-budget and substation-capacity constraints vs. a First-Come-First-Served (FCFS) baseline.
- **FastAPI Service (`src/gridqueue/api.py`, `src/gridqueue/auth.py`):** Typed REST endpoint and OpenAPI schema (ready for `.NET` client generation). Requests must carry an HS256 JWT in `Authorization: Bearer`, verified with `JWT_SECRET`; the token must include `exp`, and the user id (`sub`), `tenant_id` and `role` are taken from its verified claims only. Missing, expired or badly signed tokens get `401`, unknown roles get `403`, and the service refuses to start if `JWT_SECRET` is unset, a placeholder, or shorter than 32 bytes.

## Reproduce
```bash
make install
make test
make demo
```

## Run the API locally
```bash
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn gridqueue.api:app --host 127.0.0.1 --port 8000
# In another shell with the same JWT_SECRET, mint a short-lived development token:
TOKEN="$(python -m gridqueue.auth --sub u1 --tenant ercot_west --role utility_planner)"
curl -X POST http://127.0.0.1:8000/v1/rag/query \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"question": "Substation West-42 upgrade cost and headroom"}'
```
The API's staleness filter uses the current date, so the two bundled demo documents (published September and October 2026) age out after 365 days. The offline demo (`make demo`) uses a fixed reference date so its output is reproducible.

## Planned Next Phases
- PostGIS + Overture/USGS 3DEP LiDAR corridor pipeline
- Generated ASP.NET Core client from OpenAPI spec
- Live latency and token-cost benchmark table
