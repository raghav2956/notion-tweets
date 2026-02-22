from __future__ import annotations

import geopandas as gpd
import pandas as pd

from src.simulate import Scenario, run_simulation


def recommend_upgrades_rules(
    zones: gpd.GeoDataFrame,
    corridors: gpd.GeoDataFrame,
    timeseries: pd.DataFrame,
    k: int = 5,
    delta_mw: float = 200.0,
) -> pd.DataFrame:
    base = run_simulation(zones, corridors, timeseries, Scenario())
    base_over = base["summary"]["total_overload_mwh"]
    base_curt = base["summary"]["curtailed_mwh"]

    candidates = []
    for cid in corridors["corridor_id"].tolist():
        old_limit = float(corridors.loc[corridors["corridor_id"] == cid, "limit_mw"].iloc[0])
        sc = Scenario(upgrade_corridor_id=cid, upgrade_limit_mw=old_limit + delta_mw)
        out = run_simulation(zones, corridors, timeseries, sc)

        over_reduction = base_over - out["summary"]["total_overload_mwh"]
        curt_reduction = base_curt - out["summary"]["curtailed_mwh"]
        value = over_reduction + 0.6 * curt_reduction
        score_per_mw = value / max(delta_mw, 1.0)

        candidates.append(
            {
                "corridor_id": cid,
                "old_limit_mw": old_limit,
                "new_limit_mw": old_limit + delta_mw,
                "overload_reduction_mwh": float(over_reduction),
                "curtailment_reduction_mwh": float(curt_reduction),
                "benefit_per_added_mw": float(score_per_mw),
            }
        )

    recs = pd.DataFrame(candidates).sort_values("benefit_per_added_mw", ascending=False).head(k)
    return recs


def apply_upgrade_plan(base_corridors: gpd.GeoDataFrame, plan: pd.DataFrame) -> gpd.GeoDataFrame:
    updated = base_corridors.copy()
    for _, row in plan.iterrows():
        mask = updated["corridor_id"] == row["corridor_id"]
        updated.loc[mask, "limit_mw"] = row["new_limit_mw"]
    return updated
