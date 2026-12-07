from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class SitingWeights:
    substation_dist: float = 0.40
    flood_risk: float = 0.35
    vegetation_risk: float = 0.25


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def score_sites(
    sites: pd.DataFrame,
    substations: pd.DataFrame,
    weights: SitingWeights = SitingWeights(),
) -> pd.DataFrame:
    """Score candidate interconnection sites by substation distance, flood exposure, and LiDAR canopy risk."""
    rows = []
    for _, s in sites.iterrows():
        dists = [
            (sub["substation_id"], haversine_km(s["lat"], s["lon"], sub["lat"], sub["lon"]), sub["headroom_mw"])
            for _, sub in substations.iterrows()
        ]
        nearest_id, nearest_km, headroom = min(dists, key=lambda x: x[1])
        dist_penalty = min(nearest_km / 25.0, 1.0)
        flood_penalty = float(s["flood_risk_score"])
        veg_penalty = float(s["lidar_canopy_risk"])
        composite_risk = (
            weights.substation_dist * dist_penalty
            + weights.flood_risk * flood_penalty
            + weights.vegetation_risk * veg_penalty
        )
        rows.append(
            {
                "site_id": s["site_id"],
                "mw_requested": float(s["mw_requested"]),
                "nearest_substation": nearest_id,
                "nearest_substation_km": round(nearest_km, 2),
                "substation_headroom_mw": float(headroom),
                "siting_score": round(1.0 - composite_risk, 4),
            }
        )
    return pd.DataFrame(rows).sort_values("siting_score", ascending=False).reset_index(drop=True)
