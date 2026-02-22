from __future__ import annotations

import geopandas as gpd
import pandas as pd

from src.simulate import Scenario, run_simulation


def evaluate_siting(
    zones: gpd.GeoDataFrame,
    corridors: gpd.GeoDataFrame,
    timeseries: pd.DataFrame,
    add_mw: float = 100.0,
) -> pd.DataFrame:
    base = run_simulation(zones, corridors, timeseries, Scenario())
    base_curtail = base["summary"]["curtailed_mwh"]
    base_over = base["summary"]["total_overload_mwh"]

    rows = []
    for zone in zones["zone"].tolist():
        for tech in ["wind", "solar"]:
            sc = Scenario(add_renew_zone=zone, add_renew_mw=add_mw, add_renew_tech=tech, add_renew_scale=1.0)
            out = run_simulation(zones, corridors, timeseries, sc)

            incr_curtail = out["summary"]["curtailed_mwh"] - base_curtail
            incr_over = out["summary"]["total_overload_mwh"] - base_over
            zh = out["zones_hourly"]
            fh = out["flows_hourly"]

            hours_no_curtail = zh.groupby("timestamp")["curtailed_mw"].sum().eq(0)
            hours_no_over = fh.groupby("timestamp")["overload_mw"].sum().eq(0)
            deliverability = float((hours_no_curtail & hours_no_over).mean())

            rows.append(
                {
                    "zone": zone,
                    "tech": tech,
                    "added_mw": add_mw,
                    "incremental_curtailment_mwh": float(incr_curtail),
                    "incremental_overload_mwh": float(incr_over),
                    "deliverability_score": deliverability,
                    "rank_score": float(incr_curtail + 0.7 * incr_over - 500 * deliverability),
                }
            )

    df = pd.DataFrame(rows)
    return df.sort_values("rank_score")
