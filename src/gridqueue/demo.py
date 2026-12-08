from __future__ import annotations

import json
from datetime import date

import pandas as pd

from gridqueue.extract import evaluate_extraction
from gridqueue.optimize import optimize_portfolio
from gridqueue.rag import DocumentChunk, UserContext, query_rag
from gridqueue.siting import score_sites

# Fixed reference date for the synthetic demo corpus so the staleness filter gives the same result on
# every run. The API uses the current date instead.
DEMO_AS_OF = date(2026, 12, 7)


def run_demo() -> dict:
    sites = pd.DataFrame(
        [
            {"site_id": "S1", "lat": 31.95, "lon": -102.08, "mw_requested": 120, "flood_risk_score": 0.10, "lidar_canopy_risk": 0.15},
            {"site_id": "S2", "lat": 32.10, "lon": -101.90, "mw_requested": 150, "flood_risk_score": 0.65, "lidar_canopy_risk": 0.50},
            {"site_id": "S3", "lat": 31.88, "lon": -102.15, "mw_requested": 90, "flood_risk_score": 0.20, "lidar_canopy_risk": 0.20},
            {"site_id": "S4", "lat": 32.02, "lon": -102.05, "mw_requested": 80, "flood_risk_score": 0.15, "lidar_canopy_risk": 0.10},
        ]
    )
    subs = pd.DataFrame(
        [
            {"substation_id": "SUB-WEST-42", "lat": 31.96, "lon": -102.07, "headroom_mw": 220},
            {"substation_id": "SUB-NORTH-09", "lat": 32.25, "lon": -101.80, "headroom_mw": 140},
        ]
    )
    scored = score_sites(sites, subs)
    portfolio_df = scored.assign(
        queue_id=["Q-101", "Q-102", "Q-103", "Q-104"],
        queue_rank=[2, 4, 1, 3],
        upgrade_cost_musd=[18.0, 12.0, 14.0, 35.0],
    )
    opt = optimize_portfolio(portfolio_df, budget_musd=45.0, capacity_mw=260.0)

    samples = [
        {
            "text": "Queue ID: Q-101\nRequested Load: 120 MW\nNetwork Upgrade Cost: $18.0M\nTarget In-Service: 2028\nBinding Constraint: 345kV Line Thermal Limit",
            "expected": {
                "queue_id": "Q-101",
                "mw_requested": 120.0,
                "upgrade_cost_musd": 18.0,
                "in_service_year": 2028,
                "binding_constraint": "345kV Line Thermal Limit",
            },
        }
    ]
    ext_metrics = evaluate_extraction(samples)

    corpus = [
        DocumentChunk("ISO-2026-01", "ercot_west", ("utility_planner",), date(2026, 9, 15), "Substation West-42 upgrade costs $42M; contact jane@utility.example."),
        DocumentChunk("PUB-2026-02", "ercot_west", ("utility_planner", "external_developer"), date(2026, 10, 1), "Substation West-42 has 180 MW public headroom."),
        DocumentChunk("STALE-2023-01", "ercot_west", ("utility_planner",), date(2023, 1, 1), "Substation West-42 old 2023 headroom estimate was 50 MW."),
    ]
    planner_resp = query_rag("Substation West-42 upgrade cost and headroom", UserContext(user_id="u1", tenant_id="ercot_west", role="utility_planner"), corpus, as_of=DEMO_AS_OF)
    dev_resp = query_rag("Substation West-42 upgrade cost and headroom", UserContext(user_id="u2", tenant_id="ercot_west", role="external_developer"), corpus, as_of=DEMO_AS_OF)

    summary = {
        "top_site": scored.iloc[0]["site_id"],
        "top_siting_score": float(scored.iloc[0]["siting_score"]),
        "extraction": ext_metrics,
        "portfolio": opt,
        "planner_citations": planner_resp.citations,
        "developer_citations": dev_resp.citations,
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    run_demo()
