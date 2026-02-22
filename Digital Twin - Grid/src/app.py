from __future__ import annotations

import time

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

from src.data_ingest import ensure_data
from src.simulate import Scenario, run_simulation
from src.siting import evaluate_siting
from src.upgrades import apply_upgrade_plan, recommend_upgrades_rules


st.set_page_config(page_title="Grid Digital Twin Prototype", layout="wide")
st.title("Grid Digital Twin Prototype (Zonal, Demo)")


def _color_from_value(v: float, scale: float = 800.0) -> list[int]:
    t = float(np.clip((v + scale) / (2 * scale), 0, 1))
    r = int(255 * (1 - t))
    g = int(180 * t + 30)
    b = int(255 * t)
    return [r, g, b, 180]


def _line_color(loading_pct: float) -> list[int]:
    t = float(np.clip(loading_pct / 130.0, 0, 1))
    return [int(255 * t), int(180 * (1 - t)), 40, 210]


def _poly_coords(geom):
    if geom.geom_type == "Polygon":
        return [list(xy) for xy in geom.exterior.coords]
    return []


@st.cache_data(show_spinner=False)
def load_all_data(refresh: bool = False):
    return ensure_data("data", refresh=refresh)


@st.cache_data(show_spinner=False)
def run_cached_simulation(
    refresh: bool,
    add_zone: str,
    add_mw: float,
    add_tech: str,
    add_scale: float,
    up_id: str,
    up_limit: float,
    new_from: str,
    new_to: str,
    new_limit: float,
    storage_zone: str,
    storage_mw: float,
    storage_mwh: float,
    curtailment_enabled: bool,
):
    data = load_all_data(refresh=refresh)
    scenario = Scenario(
        add_renew_zone=None if add_zone == "None" else add_zone,
        add_renew_mw=add_mw,
        add_renew_tech=add_tech,
        add_renew_scale=add_scale,
        upgrade_corridor_id=None if up_id == "None" else up_id,
        upgrade_limit_mw=up_limit if up_id != "None" else None,
        new_corridor_from=None if new_from == "None" else new_from,
        new_corridor_to=None if new_to == "None" else new_to,
        new_corridor_limit_mw=new_limit,
        storage_zone=None if storage_zone == "None" else storage_zone,
        storage_mw=storage_mw,
        storage_mwh=storage_mwh,
        curtailment_enabled=curtailment_enabled,
    )
    return data, run_simulation(data.zones, data.corridors, data.timeseries, scenario)


def render_map(zones_gdf, corridors_gdf, zh_hour: pd.DataFrame, fh_hour: pd.DataFrame, key: str = "map"):
    zm = zones_gdf.merge(zh_hour[["zone", "injection_mw"]], on="zone", how="left").copy()
    cm = corridors_gdf.merge(fh_hour[["corridor_id", "loading_pct", "flow_mw"]], on="corridor_id", how="left").copy()

    zm["coords"] = zm.geometry.apply(_poly_coords)
    zm["fill_color"] = zm["injection_mw"].fillna(0).apply(_color_from_value)

    cm["line_color"] = cm["loading_pct"].fillna(0).apply(_line_color)
    cm["width"] = 2 + 0.05 * cm["loading_pct"].fillna(0)

    zone_layer = pdk.Layer(
        "PolygonLayer",
        data=zm,
        get_polygon="coords",
        get_fill_color="fill_color",
        get_line_color=[80, 80, 80, 160],
        line_width_min_pixels=1,
        pickable=True,
        auto_highlight=True,
    )
    line_layer = pdk.Layer(
        "LineLayer",
        data=cm,
        get_source_position="geometry.coordinates[0]",
        get_target_position="geometry.coordinates[1]",
        get_color="line_color",
        get_width="width",
        pickable=True,
    )

    view = pdk.ViewState(latitude=54.2, longitude=-2.2, zoom=5.4, pitch=0)
    tooltip = {
        "html": "<b>{zone}</b><br/>Injection: {injection_mw} MW<br/>Corridor: {corridor_id}<br/>Loading: {loading_pct}%",
        "style": {"color": "white"},
    }
    deck = pdk.Deck(layers=[zone_layer, line_layer], initial_view_state=view, tooltip=tooltip, map_style="light")
    st.pydeck_chart(deck, use_container_width=True, key=key)


def twin_tab():
    st.subheader("Twin")
    data = load_all_data(refresh=False)
    zones = data.zones["zone"].tolist()
    cids = data.corridors["corridor_id"].tolist()

    with st.sidebar:
        st.header("Scenario")
        refresh = st.checkbox("Regenerate sample data", value=False)
        curtailment_enabled = st.checkbox("Enable curtailment", value=True)

        st.markdown("**Add renewable plant**")
        add_zone = st.selectbox("Zone", ["None"] + zones, key="add_zone")
        add_mw = st.slider("MW", 0, 1000, 200, step=25, key="add_mw")
        add_tech = st.selectbox("Technology", ["wind", "solar"], key="add_tech")
        add_scale = st.slider("Profile scale", 0.1, 2.0, 1.0, 0.1, key="add_scale")

        st.markdown("**Upgrade corridor**")
        up_id = st.selectbox("Corridor", ["None"] + cids, key="up_id")
        up_limit = st.slider("New limit MW", 200, 1600, 900, 25, key="up_limit")

        st.markdown("**Add new corridor**")
        new_from = st.selectbox("From zone", ["None"] + zones, key="new_from")
        new_to = st.selectbox("To zone", ["None"] + zones, key="new_to")
        new_limit = st.slider("New corridor limit MW", 200, 1200, 500, 25, key="new_limit")

        st.markdown("**Add storage (optional)**")
        storage_zone = st.selectbox("Storage zone", ["None"] + zones, key="storage_zone")
        storage_mw = st.slider("Storage MW", 0, 500, 100, 10, key="storage_mw")
        storage_mwh = st.slider("Storage MWh", 0, 2000, 400, 25, key="storage_mwh")

    data, out = run_cached_simulation(
        refresh,
        add_zone,
        float(add_mw),
        add_tech,
        float(add_scale),
        up_id,
        float(up_limit),
        new_from,
        new_to,
        float(new_limit),
        storage_zone,
        float(storage_mw),
        float(storage_mwh),
        curtailment_enabled,
    )

    flows = out["flows_hourly"]
    zones_hourly = out["zones_hourly"]

    ts_list = sorted(zones_hourly["timestamp"].unique())
    t_idx = st.slider("Hour", 0, len(ts_list) - 1, 0)
    ts = ts_list[t_idx]
    st.caption(f"Timestamp: {pd.Timestamp(ts)}")

    fh = flows[flows["timestamp"] == ts]
    zh = zones_hourly[zones_hourly["timestamp"] == ts]

    c1, c2, c3 = st.columns(3)
    c1.metric("Curtailed Energy (MWh)", f"{out['summary']['curtailed_mwh']:.1f}")
    c2.metric("Total Overload MWh", f"{out['summary']['total_overload_mwh']:.1f}")
    c3.metric("Overload Hours (corridor-hours)", out["summary"]["total_overload_hours"])

    render_map(data.zones, out["corridors"], zh, fh, key="twin_map")

    st.markdown("**Top congested corridors**")
    st.dataframe(out["corridor_agg"].head(10), use_container_width=True)

    st.markdown("**Replay a day**")
    day_options = sorted(pd.to_datetime(zones_hourly["timestamp"]).dt.date.unique())
    replay_day = st.selectbox("Day", day_options)
    if st.button("Replay selected day"):
        map_placeholder = st.empty()
        day_mask = pd.to_datetime(zones_hourly["timestamp"]).dt.date == replay_day
        day_ts = sorted(zones_hourly.loc[day_mask, "timestamp"].unique())
        for i, ts_i in enumerate(day_ts):
            map_placeholder.caption(f"Replay {replay_day} hour {i:02d}")
            fh_i = flows[flows["timestamp"] == ts_i]
            zh_i = zones_hourly[zones_hourly["timestamp"] == ts_i]
            with map_placeholder.container():
                render_map(data.zones, out["corridors"], zh_i, fh_i, key=f"replay_{i}")
            time.sleep(0.05)


def siting_tab():
    st.subheader("Siting")
    data = load_all_data(refresh=False)
    add_mw = st.slider("Candidate plant size MW", 50, 300, 100, 25, key="sit_mw")

    with st.spinner("Running siting sweep..."):
        siting_df = evaluate_siting(data.zones, data.corridors, data.timeseries, add_mw=float(add_mw))

    st.dataframe(siting_df, use_container_width=True)

    best_by_zone = siting_df.sort_values("rank_score").groupby("zone", as_index=False).first()
    map_df = data.zones.merge(best_by_zone[["zone", "deliverability_score"]], on="zone", how="left")
    map_df["coords"] = map_df.geometry.apply(_poly_coords)
    map_df["fill_color"] = map_df["deliverability_score"].fillna(0).apply(lambda x: [int(255 * (1 - x)), int(200 * x), 60, 190])

    layer = pdk.Layer(
        "PolygonLayer",
        data=map_df,
        get_polygon="coords",
        get_fill_color="fill_color",
        get_line_color=[50, 50, 50, 130],
        pickable=True,
    )
    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=pdk.ViewState(latitude=54.2, longitude=-2.2, zoom=5.4),
        tooltip={"html": "<b>{zone}</b><br/>Deliverability: {deliverability_score}"},
        map_style="light",
    )
    st.pydeck_chart(deck, use_container_width=True)


def upgrades_tab():
    st.subheader("Upgrades")
    data = load_all_data(refresh=False)
    k = st.slider("Number of recommendations", 1, 8, 5, 1)
    delta_mw = st.slider("Per-corridor limit increase MW", 50, 400, 200, 25)

    with st.spinner("Evaluating rule-based upgrades..."):
        recs = recommend_upgrades_rules(data.zones, data.corridors, data.timeseries, k=k, delta_mw=float(delta_mw))

    st.markdown("**Mode A (rules-based) recommendations**")
    st.dataframe(recs, use_container_width=True)

    base = run_simulation(data.zones, data.corridors, data.timeseries, Scenario())
    upgraded_corridors = apply_upgrade_plan(data.corridors, recs)
    after = run_simulation(data.zones, upgraded_corridors, data.timeseries, Scenario())

    c1, c2 = st.columns(2)
    c1.metric("Before overload MWh", f"{base['summary']['total_overload_mwh']:.1f}")
    c2.metric("After overload MWh", f"{after['summary']['total_overload_mwh']:.1f}")

    worst_ts = (
        base["flows_hourly"].groupby("timestamp")["overload_mw"].sum().sort_values(ascending=False).index[0]
    )
    st.caption(f"Worst-case hour (before): {pd.Timestamp(worst_ts)}")

    b_flow = base["flows_hourly"][base["flows_hourly"]["timestamp"] == worst_ts]
    a_flow = after["flows_hourly"][after["flows_hourly"]["timestamp"] == worst_ts]
    b_zone = base["zones_hourly"][base["zones_hourly"]["timestamp"] == worst_ts]
    a_zone = after["zones_hourly"][after["zones_hourly"]["timestamp"] == worst_ts]

    left, right = st.columns(2)
    with left:
        st.markdown("Before")
        render_map(data.zones, data.corridors, b_zone, b_flow, key="up_before")
    with right:
        st.markdown("After")
        render_map(data.zones, upgraded_corridors, a_zone, a_flow, key="up_after")

    st.info("Mode B (optimization) placeholder: rule-based approach is fully implemented for this quick prototype.")


def main():
    tabs = st.tabs(["Twin", "Siting", "Upgrades"])
    with tabs[0]:
        twin_tab()
    with tabs[1]:
        siting_tab()
    with tabs[2]:
        upgrades_tab()


if __name__ == "__main__":
    main()
