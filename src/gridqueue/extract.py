from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field


class InterconnectionStudy(BaseModel):
    queue_id: str | None = None
    mw_requested: float | None = Field(default=None, gt=0)
    upgrade_cost_musd: float | None = Field(default=None, ge=0)
    in_service_year: int | None = Field(default=None, ge=2025, le=2040)
    binding_constraint: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    confidence: Literal["high", "needs_review"]


def extract_study_record(text: str) -> InterconnectionStudy:
    """Deterministic schema-validated parser for public interconnection study excerpts.

    A field that cannot be found in the text is returned as ``None`` and listed in ``missing_fields``,
    and the record is marked ``needs_review``. No default values are filled in.
    """
    q = re.search(r"Queue ID:\s*([A-Z0-9-]+)", text)
    mw = re.search(r"Requested Load:\s*([0-9.]+)\s*MW", text)
    cost = re.search(r"Network Upgrade Cost:\s*\$([0-9.]+)M", text)
    yr = re.search(r"Target In-Service:\s*(20\d{2})", text)
    const = re.search(r"Binding Constraint:\s*(.+)", text)

    matches = {
        "queue_id": q,
        "mw_requested": mw,
        "upgrade_cost_musd": cost,
        "in_service_year": yr,
        "binding_constraint": const,
    }
    missing = [name for name, m in matches.items() if m is None]
    return InterconnectionStudy(
        queue_id=q.group(1).strip() if q else None,
        mw_requested=float(mw.group(1)) if mw else None,
        upgrade_cost_musd=float(cost.group(1)) if cost else None,
        in_service_year=int(yr.group(1)) if yr else None,
        binding_constraint=const.group(1).strip() if const else None,
        missing_fields=missing,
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
