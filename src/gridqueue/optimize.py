from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp


def optimize_portfolio(projects: pd.DataFrame, budget_musd: float, capacity_mw: float) -> dict:
    """MILP portfolio selection maximizing MW * siting_score under budget & capacity vs FCFS baseline."""
    n = len(projects)
    value = (projects["mw_requested"] * projects["siting_score"]).to_numpy(dtype=float)
    costs = projects["upgrade_cost_musd"].to_numpy(dtype=float)
    mws = projects["mw_requested"].to_numpy(dtype=float)

    res = milp(
        c=-value,
        integrality=np.ones(n),
        bounds=Bounds(0, 1),
        constraints=[
            LinearConstraint(costs.reshape(1, -1), -np.inf, budget_musd),
            LinearConstraint(mws.reshape(1, -1), -np.inf, capacity_mw),
        ],
    )
    selected_milp = [projects.iloc[i]["queue_id"] for i in range(n) if res.success and res.x[i] > 0.5]
    milp_mw = float(sum(projects.iloc[i]["mw_requested"] for i in range(n) if res.success and res.x[i] > 0.5))

    # Baseline: First-Come-First-Served (queue order)
    rem_b, rem_c = budget_musd, capacity_mw
    selected_fcfs = []
    fcfs_mw = 0.0
    for _, row in projects.sort_values("queue_rank").iterrows():
        if row["upgrade_cost_musd"] <= rem_b and row["mw_requested"] <= rem_c:
            selected_fcfs.append(row["queue_id"])
            rem_b -= float(row["upgrade_cost_musd"])
            rem_c -= float(row["mw_requested"])
            fcfs_mw += float(row["mw_requested"])

    return {
        "milp_selected": selected_milp,
        "milp_mw": round(milp_mw, 1),
        "fcfs_selected": selected_fcfs,
        "fcfs_mw": round(fcfs_mw, 1),
        "mw_gain_vs_fcfs": round(milp_mw - fcfs_mw, 1),
    }
