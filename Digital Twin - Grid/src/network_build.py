from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import geopandas as gpd
import numpy as np


@dataclass
class ZonalNetwork:
    zones: list[str]
    zone_index: Dict[str, int]
    edge_names: list[str]
    edge_from: np.ndarray
    edge_to: np.ndarray
    x: np.ndarray
    b: np.ndarray
    limits: np.ndarray
    incidence: np.ndarray
    bbus: np.ndarray


def build_zonal_network(zones_gdf: gpd.GeoDataFrame, corridors_gdf: gpd.GeoDataFrame) -> ZonalNetwork:
    zones = zones_gdf["zone"].tolist()
    zone_index = {z: i for i, z in enumerate(zones)}

    edge_from = np.array([zone_index[z] for z in corridors_gdf["from_zone"]], dtype=int)
    edge_to = np.array([zone_index[z] for z in corridors_gdf["to_zone"]], dtype=int)
    x = corridors_gdf["x_pu"].to_numpy(dtype=float)
    b = 1.0 / np.clip(x, 1e-4, None)
    limits = corridors_gdf["limit_mw"].to_numpy(dtype=float)
    edge_names = corridors_gdf["corridor_id"].astype(str).tolist()

    n_edges = len(corridors_gdf)
    n_bus = len(zones)
    incidence = np.zeros((n_edges, n_bus), dtype=float)
    incidence[np.arange(n_edges), edge_from] = 1.0
    incidence[np.arange(n_edges), edge_to] = -1.0

    bdiag = np.diag(b)
    bbus = incidence.T @ bdiag @ incidence
    return ZonalNetwork(
        zones=zones,
        zone_index=zone_index,
        edge_names=edge_names,
        edge_from=edge_from,
        edge_to=edge_to,
        x=x,
        b=b,
        limits=limits,
        incidence=incidence,
        bbus=bbus,
    )


def solve_dc_flows(network: ZonalNetwork, injections: np.ndarray, slack_bus: int = 0) -> Tuple[np.ndarray, np.ndarray]:
    n_bus = len(network.zones)
    if injections.shape[0] != n_bus:
        raise ValueError("Injection vector length must match number of zones")

    # Balance mismatch to slack so system remains solvable.
    p = injections.copy()
    p[slack_bus] -= p.sum()

    keep = [i for i in range(n_bus) if i != slack_bus]
    b_red = network.bbus[np.ix_(keep, keep)]
    p_red = p[keep]

    theta = np.zeros(n_bus, dtype=float)
    theta[keep] = np.linalg.solve(b_red, p_red)

    flows = network.b * (theta[network.edge_from] - theta[network.edge_to])
    return flows, theta
