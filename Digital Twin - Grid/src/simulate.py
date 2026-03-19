from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString

from src.network_build import ZonalNetwork, build_zonal_network, solve_dc_flows


@dataclass
class Scenario:
    add_renew_zone: Optional[str] = None
    add_renew_mw: float = 0.0
    add_renew_tech: str = "wind"  # wind | solar
    add_renew_scale: float = 1.0

    upgrade_corridor_id: Optional[str] = None
    upgrade_limit_mw: Optional[float] = None

    new_corridor_from: Optional[str] = None
    new_corridor_to: Optional[str] = None
    new_corridor_limit_mw: float = 400.0
    new_corridor_x_pu: float = 0.2

    storage_zone: Optional[str] = None
    storage_mw: float = 0.0
    storage_mwh: float = 0.0

    curtailment_enabled: bool = True


def apply_corridor_scenario(corridors: gpd.GeoDataFrame, zones: gpd.GeoDataFrame, scenario: Scenario) -> gpd.GeoDataFrame:
    out = corridors.copy()
    if scenario.upgrade_corridor_id and scenario.upgrade_limit_mw is not None:
        mask = out["corridor_id"] == scenario.upgrade_corridor_id
        out.loc[mask, "limit_mw"] = float(scenario.upgrade_limit_mw)

    if scenario.new_corridor_from and scenario.new_corridor_to and scenario.new_corridor_from != scenario.new_corridor_to:
        zone_map = zones.set_index("zone")
        if scenario.new_corridor_from in zone_map.index and scenario.new_corridor_to in zone_map.index:
            a = zone_map.loc[scenario.new_corridor_from]
            b = zone_map.loc[scenario.new_corridor_to]
            new_id = f"C{len(out):02d}"
            new_row = {
                "corridor_id": new_id,
                "from_zone": scenario.new_corridor_from,
                "to_zone": scenario.new_corridor_to,
                "x_pu": float(scenario.new_corridor_x_pu),
                "limit_mw": float(scenario.new_corridor_limit_mw),
                "length_km": float(np.hypot(a.lon - b.lon, a.lat - b.lat) * 95),
                "geometry": LineString([(a.lon, a.lat), (b.lon, b.lat)]),
            }
            out = pd.concat([out, gpd.GeoDataFrame([new_row], geometry="geometry", crs=out.crs)], ignore_index=True)
    return out


def _build_profiles(ts: pd.DataFrame) -> pd.DataFrame:
    tmp = ts[["timestamp"]].drop_duplicates().sort_values("timestamp").copy()
    tmp["hour"] = tmp["timestamp"].dt.hour
    tmp["doy"] = tmp["timestamp"].dt.dayofyear

    wind_profile = 0.55 + 0.35 * np.sin(2 * np.pi * (tmp["doy"] + 40) / 13) + 0.1 * np.cos(2 * np.pi * tmp["hour"] / 24)
    wind_profile = np.clip(wind_profile, 0.05, 1.0)

    day = np.sin(2 * np.pi * (tmp["hour"] - 6) / 24)
    season = 0.55 + 0.45 * np.sin(2 * np.pi * (tmp["doy"] - 81) / 365)
    solar_profile = np.clip(day, 0, None) * np.clip(season, 0.15, 1.0)

    tmp["wind_profile"] = wind_profile
    tmp["solar_profile"] = solar_profile
    return tmp[["timestamp", "wind_profile", "solar_profile"]]


def _pivot_zone_series(timeseries: pd.DataFrame, zones: list[str], col: str) -> pd.DataFrame:
    piv = timeseries.pivot(index="timestamp", columns="zone", values=col).reindex(columns=zones)
    return piv.sort_index()


def run_simulation(
    zones: gpd.GeoDataFrame,
    corridors: gpd.GeoDataFrame,
    timeseries: pd.DataFrame,
    scenario: Scenario | None = None,
) -> dict:
    scenario = scenario or Scenario()
    corridors_use = apply_corridor_scenario(corridors, zones, scenario)
    network: ZonalNetwork = build_zonal_network(zones, corridors_use)

    timestamps = sorted(timeseries["timestamp"].drop_duplicates())
    load = _pivot_zone_series(timeseries, network.zones, "load_mw")
    wind = _pivot_zone_series(timeseries, network.zones, "wind_mw")
    solar = _pivot_zone_series(timeseries, network.zones, "solar_mw")

    profiles = _build_profiles(timeseries).set_index("timestamp").reindex(load.index)
    added = pd.DataFrame(0.0, index=load.index, columns=network.zones)

    if scenario.add_renew_zone in network.zones and scenario.add_renew_mw > 0:
        profile_col = "wind_profile" if scenario.add_renew_tech == "wind" else "solar_profile"
        added.loc[:, scenario.add_renew_zone] = scenario.add_renew_mw * scenario.add_renew_scale * profiles[profile_col].values

    storage_dispatch = pd.DataFrame(0.0, index=load.index, columns=network.zones)
    if scenario.storage_zone in network.zones and scenario.storage_mw > 0 and scenario.storage_mwh > 0:
        soc = 0.5 * scenario.storage_mwh
        z = scenario.storage_zone
        net_wo_storage = (wind[z] + solar[z] + added[z]) - load[z]
        peak_threshold = np.quantile(load[z].values, 0.75)
        for t in load.index:
            surplus = max(net_wo_storage.loc[t], 0.0)
            is_peak_deficit = (load.loc[t, z] > peak_threshold) and (net_wo_storage.loc[t] < 0)
            if surplus > 0 and soc < scenario.storage_mwh:
                charge = min(surplus, scenario.storage_mw, scenario.storage_mwh - soc)
                storage_dispatch.loc[t, z] = -charge
                soc += charge
            elif is_peak_deficit and soc > 0:
                discharge = min(abs(net_wo_storage.loc[t]), scenario.storage_mw, soc)
                storage_dispatch.loc[t, z] = discharge
                soc -= discharge

    zone_rows = []
    flow_rows = []
    curtailed_total = 0.0

    for ts in timestamps:
        l = load.loc[ts].to_numpy(dtype=float)
        w = wind.loc[ts].to_numpy(dtype=float)
        s = solar.loc[ts].to_numpy(dtype=float)
        a = added.loc[ts].to_numpy(dtype=float)
        st = storage_dispatch.loc[ts].to_numpy(dtype=float)

        renewable_available = w + s + a
        alpha = 1.0
        injections = renewable_available - l + st
        injections_bal = injections.copy()
        injections_bal[0] -= injections_bal.sum()
        flows, _ = solve_dc_flows(network, injections_bal)
        loading = 100.0 * np.abs(flows) / np.clip(network.limits, 1e-6, None)

        if scenario.curtailment_enabled and renewable_available.sum() > 1e-6 and np.any(loading > 100):
            lo, hi = 0.0, 1.0
            for _ in range(20):
                mid = 0.5 * (lo + hi)
                inj_mid = mid * renewable_available - l + st
                inj_mid_bal = inj_mid.copy()
                inj_mid_bal[0] -= inj_mid_bal.sum()
                f_mid, _ = solve_dc_flows(network, inj_mid_bal)
                load_mid = 100.0 * np.abs(f_mid) / np.clip(network.limits, 1e-6, None)
                if np.any(load_mid > 100):
                    hi = mid
                else:
                    lo = mid
            alpha = lo
            injections = alpha * renewable_available - l + st
            injections_bal = injections.copy()
            injections_bal[0] -= injections_bal.sum()
            flows, _ = solve_dc_flows(network, injections_bal)
            loading = 100.0 * np.abs(flows) / np.clip(network.limits, 1e-6, None)

        curtailed = (1.0 - alpha) * renewable_available
        curtailed_total += float(curtailed.sum())

        for i, z in enumerate(network.zones):
            zone_rows.append(
                {
                    "timestamp": ts,
                    "zone": z,
                    "load_mw": l[i],
                    "wind_mw": w[i],
                    "solar_mw": s[i],
                    "added_renew_mw": a[i],
                    "storage_dispatch_mw": st[i],
                    "curtailed_mw": curtailed[i],
                    "injection_mw": injections_bal[i],
                }
            )

        overload = np.maximum(np.abs(flows) - network.limits, 0.0)
        for e, cid in enumerate(network.edge_names):
            flow_rows.append(
                {
                    "timestamp": ts,
                    "corridor_id": cid,
                    "from_zone": network.zones[network.edge_from[e]],
                    "to_zone": network.zones[network.edge_to[e]],
                    "flow_mw": flows[e],
                    "loading_pct": loading[e],
                    "overload_mw": overload[e],
                    "limit_mw": network.limits[e],
                }
            )

    zones_hourly = pd.DataFrame(zone_rows)
    flows_hourly = pd.DataFrame(flow_rows)

    agg = (
        flows_hourly.groupby("corridor_id", as_index=False)
        .agg(
            mean_loading_pct=("loading_pct", "mean"),
            max_loading_pct=("loading_pct", "max"),
            overload_hours=("overload_mw", lambda s: int((s > 1e-6).sum())),
            overloaded_mwh=("overload_mw", "sum"),
        )
        .sort_values(["overloaded_mwh", "overload_hours"], ascending=False)
    )

    summary = {
        "curtailed_mwh": float(curtailed_total),
        "total_overload_mwh": float(flows_hourly["overload_mw"].sum()),
        "total_overload_hours": int((flows_hourly["overload_mw"] > 1e-6).sum()),
    }

    return {
        "network": network,
        "corridors": corridors_use,
        "zones_hourly": zones_hourly,
        "flows_hourly": flows_hourly,
        "corridor_agg": agg,
        "summary": summary,
    }
