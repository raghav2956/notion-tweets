from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Polygon


@dataclass
class TwinData:
    zones: gpd.GeoDataFrame
    corridors: gpd.GeoDataFrame
    timeseries: pd.DataFrame


def _base_zone_specs() -> List[Dict[str, float]]:
    # Approximate GB regional centroids (lon, lat), simplified for demo.
    return [
        {"zone": "Scotland_N", "lon": -4.2, "lat": 57.4},
        {"zone": "Scotland_S", "lon": -3.7, "lat": 56.0},
        {"zone": "North_East", "lon": -1.8, "lat": 55.1},
        {"zone": "North_West", "lon": -2.8, "lat": 54.8},
        {"zone": "Yorkshire", "lon": -1.3, "lat": 53.9},
        {"zone": "Midlands", "lon": -1.4, "lat": 52.8},
        {"zone": "East", "lon": 0.1, "lat": 52.3},
        {"zone": "Wales", "lon": -3.4, "lat": 52.2},
        {"zone": "London", "lon": -0.1, "lat": 51.5},
        {"zone": "South_East", "lon": 0.3, "lat": 51.1},
        {"zone": "South_West", "lon": -3.2, "lat": 50.9},
        {"zone": "East_Midlands", "lon": -1.0, "lat": 52.9},
    ]


def _build_zone_polygons(zone_specs: List[Dict[str, float]]) -> gpd.GeoDataFrame:
    records = []
    half_w = 0.45
    half_h = 0.35
    for idx, spec in enumerate(zone_specs):
        lon = spec["lon"]
        lat = spec["lat"]
        poly = Polygon(
            [
                (lon - half_w, lat - half_h),
                (lon + half_w, lat - half_h),
                (lon + half_w, lat + half_h),
                (lon - half_w, lat + half_h),
            ]
        )
        records.append(
            {
                "zone_id": idx,
                "zone": spec["zone"],
                "lon": lon,
                "lat": lat,
                "base_load_mw": 700 + 300 * (0.5 + np.sin(idx * 0.7)),
                "base_wind_mw": 250 + 220 * (0.5 + np.cos(idx * 0.9)),
                "base_solar_mw": 120 + 140 * (0.5 + np.sin(idx * 1.1 + 1.3)),
                "geometry": poly,
            }
        )
    gdf = gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:4326")
    return gdf


def _corridor_pairs() -> List[tuple[str, str]]:
    return [
        ("Scotland_N", "Scotland_S"),
        ("Scotland_S", "North_East"),
        ("Scotland_S", "North_West"),
        ("North_East", "Yorkshire"),
        ("North_West", "Yorkshire"),
        ("Yorkshire", "Midlands"),
        ("Yorkshire", "East_Midlands"),
        ("East_Midlands", "Midlands"),
        ("Midlands", "East"),
        ("Midlands", "Wales"),
        ("Midlands", "London"),
        ("East", "London"),
        ("East", "South_East"),
        ("London", "South_East"),
        ("London", "South_West"),
        ("Wales", "South_West"),
    ]


def _build_corridors(zones: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    zone_map = zones.set_index("zone")
    rows = []
    for idx, (za, zb) in enumerate(_corridor_pairs()):
        a = zone_map.loc[za]
        b = zone_map.loc[zb]
        length_km = float(np.hypot(a.lon - b.lon, a.lat - b.lat) * 95)
        x_pu = 0.08 + 0.0018 * length_km
        # Lower north-south interfaces to intentionally create congestion in high-wind periods.
        base_limit = 550 + max(0, 400 - 0.7 * length_km)
        if za.startswith("Scotland") or zb.startswith("Scotland"):
            base_limit *= 0.72
        rows.append(
            {
                "corridor_id": f"C{idx:02d}",
                "from_zone": za,
                "to_zone": zb,
                "x_pu": round(x_pu, 4),
                "limit_mw": round(base_limit, 1),
                "length_km": round(length_km, 1),
                "geometry": LineString([(a.lon, a.lat), (b.lon, b.lat)]),
            }
        )
    return gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")


def _hourly_profiles(index: pd.DatetimeIndex) -> pd.DataFrame:
    hr = index.hour.values
    doy = index.dayofyear.values
    load_shape = 0.82 + 0.25 * np.sin(2 * np.pi * (hr - 8) / 24) + 0.06 * np.cos(2 * np.pi * doy / 365)
    load_shape = np.clip(load_shape, 0.6, 1.2)

    wind_shape = 0.55 + 0.35 * np.sin(2 * np.pi * (doy + 40) / 13) + 0.1 * np.cos(2 * np.pi * hr / 24)
    wind_shape = np.clip(wind_shape, 0.05, 1.0)

    day = np.sin(2 * np.pi * (hr - 6) / 24)
    seasonal = 0.55 + 0.45 * np.sin(2 * np.pi * (doy - 81) / 365)
    solar_shape = np.clip(day, 0, None) * np.clip(seasonal, 0.15, 1.0)

    return pd.DataFrame(
        {
            "load_shape": load_shape,
            "wind_shape": wind_shape,
            "solar_shape": solar_shape,
        },
        index=index,
    )


def _build_timeseries(zones: gpd.GeoDataFrame, start: str = "2024-01-01", hours: int = 24 * 90) -> pd.DataFrame:
    index = pd.date_range(start=start, periods=hours, freq="h", tz="UTC")
    shapes = _hourly_profiles(index)
    rng = np.random.default_rng(42)

    ts_rows: List[pd.DataFrame] = []
    for _, zone in zones.iterrows():
        load_noise = 1.0 + 0.03 * rng.normal(size=hours)
        wind_noise = 1.0 + 0.08 * rng.normal(size=hours)
        solar_noise = 1.0 + 0.05 * rng.normal(size=hours)

        zone_df = pd.DataFrame(
            {
                "timestamp": index,
                "zone": zone["zone"],
                "load_mw": zone["base_load_mw"] * shapes["load_shape"].values * np.clip(load_noise, 0.9, 1.12),
                "wind_mw": zone["base_wind_mw"] * shapes["wind_shape"].values * np.clip(wind_noise, 0.75, 1.2),
                "solar_mw": zone["base_solar_mw"] * shapes["solar_shape"].values * np.clip(solar_noise, 0.7, 1.25),
            }
        )
        ts_rows.append(zone_df)

    df = pd.concat(ts_rows, ignore_index=True)
    df["load_mw"] = df["load_mw"].clip(lower=80)
    df["wind_mw"] = df["wind_mw"].clip(lower=0)
    df["solar_mw"] = df["solar_mw"].clip(lower=0)
    return df


def generate_sample_data(data_dir: str | Path = "data") -> TwinData:
    data_path = Path(data_dir)
    data_path.mkdir(parents=True, exist_ok=True)

    zones = _build_zone_polygons(_base_zone_specs())
    corridors = _build_corridors(zones)
    timeseries = _build_timeseries(zones)

    zones.to_file(data_path / "zones.geojson", driver="GeoJSON")
    corridors.to_file(data_path / "corridors.geojson", driver="GeoJSON")
    timeseries.to_csv(data_path / "timeseries.csv", index=False)
    return TwinData(zones=zones, corridors=corridors, timeseries=timeseries)


def load_data(data_dir: str | Path = "data") -> TwinData:
    data_path = Path(data_dir)
    zones_file = data_path / "zones.geojson"
    corridors_file = data_path / "corridors.geojson"
    ts_file = data_path / "timeseries.csv"

    if not (zones_file.exists() and corridors_file.exists() and ts_file.exists()):
        return generate_sample_data(data_path)

    zones = gpd.read_file(zones_file)
    corridors = gpd.read_file(corridors_file)
    timeseries = pd.read_csv(ts_file, parse_dates=["timestamp"])
    return TwinData(zones=zones, corridors=corridors, timeseries=timeseries)


def ensure_data(data_dir: str | Path = "data", refresh: bool = False) -> TwinData:
    data_path = Path(data_dir)
    if refresh:
        return generate_sample_data(data_path)
    return load_data(data_path)
