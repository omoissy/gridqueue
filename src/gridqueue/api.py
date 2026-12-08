from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from gridqueue.auth import KNOWN_ROLES, AuthConfigError, AuthError, load_jwt_secret, verify_token
from gridqueue.rag import DocumentChunk, RagResponse, UserContext, query_rag


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Refuse to start without a usable JWT_SECRET.
    load_jwt_secret()
    yield


app = FastAPI(title="GridQueue API", version="0.1.0", lifespan=lifespan)
bearer_scheme = HTTPBearer(auto_error=False)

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


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> UserContext:
    """Authenticate the caller from a verified bearer JWT; identity and role come from its claims."""
    try:
        secret = load_jwt_secret()
    except AuthConfigError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc
    unauthorized = {"WWW-Authenticate": "Bearer"}
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing bearer token", headers=unauthorized)
    try:
        user = verify_token(credentials.credentials, secret)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc), headers=unauthorized) from exc
    if user.role not in KNOWN_ROLES:
        raise HTTPException(status_code=403, detail="Role not permitted")
    return user


def get_as_of() -> date:
    """Reference date for document staleness checks. Overridable in tests."""
    return date.today()


@app.post("/v1/rag/query", response_model=RagResponse)
def rag_endpoint(
    req: QueryRequest,
    user: Annotated[UserContext, Depends(get_current_user)],
    as_of: Annotated[date, Depends(get_as_of)],
) -> RagResponse:
    return query_rag(req.question, user, DEMO_CORPUS, as_of=as_of)
