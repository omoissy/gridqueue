from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field


class InterconnectionStudy(BaseModel):
    queue_id: str
    mw_requested: float = Field(gt=0)
    upgrade_cost_musd: float = Field(ge=0)
    in_service_year: int = Field(ge=2025, le=2040)
    binding_constraint: str
    confidence: Literal["high", "needs_review"]


def extract_study_record(text: str) -> InterconnectionStudy:
    """Deterministic schema-validated parser for public interconnection study excerpts."""
    q = re.search(r"Queue ID:\s*([A-Z0-9-]+)", text)
    mw = re.search(r"Requested Load:\s*([0-9.]+)\s*MW", text)
    cost = re.search(r"Network Upgrade Cost:\s*\$([0-9.]+)M", text)
    yr = re.search(r"Target In-Service:\s*(20\d{2})", text)
    const = re.search(r"Binding Constraint:\s*(.+)", text)

    missing = any(m is None for m in (q, mw, cost, yr, const))
    return InterconnectionStudy(
        queue_id=q.group(1).strip() if q else "UNKNOWN",
        mw_requested=float(mw.group(1)) if mw else 1.0,
        upgrade_cost_musd=float(cost.group(1)) if cost else 0.0,
        in_service_year=int(yr.group(1)) if yr else 2030,
        binding_constraint=const.group(1).strip() if const else "Unspecified",
        confidence="needs_review" if missing else "high",
    )


def evaluate_extraction(samples: list[dict]) -> dict[str, float]:
    exact = 0
    total_fields = 0
    matched_fields = 0
    for item in samples:
        pred = extract_study_record(item["text"])
        truth = item["expected"]
        fields = ["queue_id", "mw_requested", "upgrade_cost_musd", "in_service_year", "binding_constraint"]
        all_ok = True
        for f in fields:
            total_fields += 1
            if getattr(pred, f) == truth[f]:
                matched_fields += 1
            else:
                all_ok = False
        exact += int(all_ok)
    return {
        "n_docs": len(samples),
        "exact_doc_accuracy": round(exact / max(len(samples), 1), 4),
        "field_accuracy": round(matched_fields / max(total_fields, 1), 4),
    }
