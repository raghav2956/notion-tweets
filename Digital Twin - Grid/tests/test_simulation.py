from __future__ import annotations

import numpy as np

from src.data_ingest import ensure_data
from src.network_build import build_zonal_network, solve_dc_flows
from src.simulate import Scenario, run_simulation


def test_power_balance_holds_each_hour():
    data = ensure_data("data", refresh=True)
    out = run_simulation(data.zones, data.corridors, data.timeseries, Scenario())
    hourly = out["zones_hourly"].groupby("timestamp")["injection_mw"].sum().abs()
    assert float(hourly.max()) < 1e-6


def test_flows_change_when_injection_changes():
    data = ensure_data("data", refresh=True)
    base = run_simulation(data.zones, data.corridors, data.timeseries, Scenario())
    changed = run_simulation(
        data.zones,
        data.corridors,
        data.timeseries,
        Scenario(add_renew_zone=data.zones.iloc[0]["zone"], add_renew_mw=400, add_renew_tech="wind"),
    )
    mean_abs_base = base["flows_hourly"]["flow_mw"].abs().mean()
    mean_abs_changed = changed["flows_hourly"]["flow_mw"].abs().mean()
    assert abs(mean_abs_changed - mean_abs_base) > 1.0


def test_overload_detection_toy_case():
    data = ensure_data("data", refresh=True)
    toy_corridors = data.corridors.iloc[[0]].copy()
    toy_corridors.loc[:, "limit_mw"] = 10.0

    network = build_zonal_network(data.zones.iloc[:2], toy_corridors.assign(
        from_zone=data.zones.iloc[0]["zone"], to_zone=data.zones.iloc[1]["zone"]
    ))

    inj = np.zeros(len(network.zones))
    inj[0] = 50.0
    inj[1] = -50.0
    flows, _ = solve_dc_flows(network, inj)
    assert abs(flows[0]) > 10.0
