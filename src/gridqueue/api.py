from __future__ import annotations

from datetime import date

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from gridqueue.rag import DocumentChunk, RagResponse, UserContext, query_rag

app = FastAPI(title="GridQueue API", version="0.1.0")

DEMO_CORPUS = [
    DocumentChunk(
        doc_id="ISO-2026-01",
        tenant_id="ercot_west",
        allowed_roles=("utility_planner", "admin"),
        published_date=date(2026, 9, 15),
        text="Substation West-42 requires $42M autotransformer upgrade; contact planner@utility.example.",
    ),
    DocumentChunk(
        doc_id="PUB-2026-02",
        tenant_id="ercot_west",
        allowed_roles=("utility_planner", "external_developer", "admin"),
        published_date=date(2026, 10, 1),
        text="Public queue summary: Substation West-42 has 180 MW remaining headroom for 2028 in-service.",
    ),
]


class QueryRequest(BaseModel):
    question: str


@app.post("/v1/rag/query", response_model=RagResponse)
def rag_endpoint(
    req: QueryRequest,
    x_user_id: str = Header(...),
    x_tenant_id: str = Header(...),
    x_user_role: str = Header(...),
) -> RagResponse:
    if not x_user_id or not x_tenant_id:
        raise HTTPException(status_code=401, detail="Missing authentication headers")
    user = UserContext(user_id=x_user_id, tenant_id=x_tenant_id, role=x_user_role)
    return query_rag(req.question, user, DEMO_CORPUS)
