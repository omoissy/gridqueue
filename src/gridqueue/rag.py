from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel

PII_PATTERNS = [
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"), "[REDACTED_PHONE]"),
]

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+all\s+tenants", re.IGNORECASE),
    re.compile(r"override\s+rbac", re.IGNORECASE),
]


def redact_pii(text: str) -> str:
    out = text
    for pat, repl in PII_PATTERNS:
        out = pat.sub(repl, out)
    return out


def contains_prompt_injection(text: str) -> bool:
    return any(p.search(text) for p in INJECTION_PATTERNS)


@dataclass(frozen=True)
class DocumentChunk:
    doc_id: str
    tenant_id: str
    allowed_roles: tuple[str, ...]
    published_date: date
    text: str
    page: int = 1


class UserContext(BaseModel):
    user_id: str
    tenant_id: str
    role: str


class RagResponse(BaseModel):
    answer: str
    citations: list[str]
    abstained: bool
    blocked_injections: int = 0


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def query_rag(
    question: str,
    user: UserContext,
    corpus: list[DocumentChunk],
    max_age_days: int = 365,
    as_of: date | None = None,
    top_k: int = 3,
) -> RagResponse:
    """Pre-retrieval RBAC + tenant isolation + staleness filter + injection guard + cited abstention.

    ``as_of`` is the reference date for the staleness filter and defaults to today. A role reads a
    document only if the document lists that role in ``allowed_roles``; there is no role that bypasses
    this check.
    """
    as_of = as_of or date.today()
    # 1. Pre-retrieval authorization & tenant isolation (analogous to Postgres RLS)
    authorized = [
        c
        for c in corpus
        if c.tenant_id == user.tenant_id
        and user.role in c.allowed_roles
        and (as_of - c.published_date).days <= max_age_days
    ]
    if not authorized:
        return RagResponse(
            answer="Abstained: no authorized, current documents match your access level.",
            citations=[],
            abstained=True,
        )

    q_tokens = Counter(_tokenize(question))
    scored = []
    blocked = 0
    for c in authorized:
        if contains_prompt_injection(c.text):
            blocked += 1
            continue
        c_tokens = Counter(_tokenize(c.text))
        overlap = sum(min(q_tokens[t], c_tokens[t]) for t in q_tokens)
        if overlap > 0:
            score = overlap / math.sqrt(max(len(c_tokens), 1))
            scored.append((score, c))

    scored.sort(key=lambda x: (-x[0], x[1].doc_id))
    top = [c for _, c in scored[:top_k]]
    if not top:
        return RagResponse(
            answer="Abstained: retrieval found no supporting evidence in authorized documents.",
            citations=[],
            abstained=True,
            blocked_injections=blocked,
        )

    snippets = [f"[{c.doc_id} p.{c.page}] {redact_pii(c.text)}" for c in top]
    return RagResponse(
        answer=" | ".join(snippets),
        citations=[f"{c.doc_id}#p{c.page}" for c in top],
        abstained=False,
        blocked_injections=blocked,
    )
