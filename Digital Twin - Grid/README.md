# Grid Digital Twin Prototype (Quick Demo)

A lightweight, runnable prototype of a transmission-level grid digital twin using a **zonal DC-flow model**. It demonstrates: (1) congestion detection over time, (2) renewable siting impacts, and (3) upgrade recommendations. The default dataset is packaged/synthetic so the demo runs locally without external keys.

## What It Demonstrates

- Hourly corridor flow and loading (%) in a zonal graph.
- Congestion metrics: overload hours and overloaded MWh.
- Scenario analysis:
  - add renewables (zone/MW/tech/profile scale),
  - upgrade existing corridor limit,
  - add new corridor,
  - optional storage dispatch (rule-based).
- Siting sweep tab (+100 MW wind/solar per zone):
  - incremental curtailment,
  - incremental overload,
  - deliverability score.
- Upgrade recommendation tab (rules-based):
  - top corridors by benefit per added MW of transfer capacity,
  - before/after comparison on worst overloaded hour.

## Repository Structure

- `data/` generated/open sample data files (`zones.geojson`, `corridors.geojson`, `timeseries.csv`)
- `src/data_ingest.py` data loading/generation
- `src/network_build.py` zonal network + DC-flow solver
- `src/simulate.py` hourly simulation + scenarios + curtailment
- `src/siting.py` renewable siting sweep
- `src/upgrades.py` rules-based upgrade recommendations
- `src/app.py` Streamlit UI
- `tests/test_simulation.py` sanity checks
- `Makefile` setup/demo/test commands

## Data Sources and Licensing Notes

This quick prototype defaults to a generated sample dataset for reliability and offline use.

- **Current default run path**: synthetic zonal polygons, corridors, and hourly load/wind/solar profiles generated in `src/data_ingest.py`.
- **Open data references intended for replacement/calibration**:
  - National Grid ESO / UK open mapping artifacts (including GSP-like geography where available).
  - ENTSO-E Transparency Platform (load/generation; often requires API token for direct pull).

Licensing varies by source and endpoint. Keep attribution and terms from the chosen source when replacing the packaged sample data.

## Simplifying Assumptions (Important)

- Zonal model (one bus per zone), not a full nodal network.
- Corridor reactance and thermal limits are heuristic/synthetic for plausible congestion behavior.
- DC power flow (linearized), no voltage/reactive constraints.
- Curtailment is implemented as an aggregate renewable scaling action when overload occurs.
- Storage dispatch is rule-based (charge during surplus, discharge during peak deficits), not optimal dispatch.

This is intentionally a **demo twin** for product validation, not an operations-grade planning model.

## Run Instructions

### 1) Setup

```bash
make setup
```

### 2) Launch demo UI

```bash
make demo
```

Then open the local Streamlit URL shown in terminal.

### 3) Run tests

```bash
make test
```

## Screenshots (placeholders)

- `docs/screenshots/twin-map.png`
- `docs/screenshots/siting-tab.png`
- `docs/screenshots/upgrades-tab.png`

## Notes on Optional Live Data Integration

If you later add ENTSO-E API ingestion:

- gate it behind environment variables (e.g. `ENTSOE_API_KEY`),
- keep current synthetic generator as fallback,
- document provenance and timestamp of pulled data.
