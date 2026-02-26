# CLAUDE.md — Project Prompt for EnergyAnalysis

Read `../PracticalClaude/CLAUDE.md` first for default directives. Then read this file. This file adds to and overrides those defaults for this project.

## What This Project Is

Home energy analysis for the Frazier household in Highland, MD (ZIP 20777). The primary goal is to understand, quantify, and monitor electricity usage — especially HVAC — after switching from propane heating to an electric heat pump in November 2025.

Deliverables should be accessible without a terminal when possible. Users (Tiff and Greg) will want to see/receive data, analysis results and reports via browser and/or discord where possible.

## HVAC System Context

- **Heat pump**: Goodman, installed November 13–14, 2025, replacing propane furnace. This is the **ground floor / basement** system. The upstairs system was not changed.
- **Thermostat**: Daikin smart thermostat (SkyportHome app). Flaky app; no usable API yet.
- **Rated performance**: Efficient to 5°F. Auxiliary (resistive) heat should not engage above 20°F.
- **Known issue**: Undiagnosed performance problem with the system. Contractors are replacing the outdoor unit. All data collected before the replacement serves as a "before" baseline.
- **Implication**: Energy consumption may be higher than expected for this equipment. The analysis should quantify this so improvement (or lack thereof) can be measured after the replacement.

## Data Sources

### Sense Energy Monitor
- Whole-home electricity monitor with ML-based device detection (48 devices identified).
- **API access**: Unofficial Python library `sense_energy` (PyPI). Authentication requires Sense account credentials (Tiff's account). Never store credentials in code or committed files.
- **API quirk**: The trends endpoint returns the month *before* the requested start date. Requesting `start=2026-02-01` returns January data.
- **Rate limits**: Authenticate at most once per 15–20 minutes. Real-time data limited to one call per 30 seconds.
- **Data files**: `data/sense_month_YYYY-MM.json` — monthly dumps with daily kWh totals and per-device breakdowns. The filename month is the *request* month, not the *data* month (data is one month earlier).

### Weather Data
- **Source**: Open-Meteo historical archive API (free, no key required).
- **Location**: 39.18°N, 76.96°W (Highland, MD).
- **Data file**: `data/temps_highland_md.json` — daily min/max/mean temperatures in °F.

### Daikin Energy Reports
- Monthly PNG images showing daily kWh vs. outdoor temperature.
- **Files**: `data/Main Room-DKN_*-{Month}.png`
- Image-only format — no structured data export available. Daikin's temperature data is of uncertain provenance; prefer Open-Meteo for authoritative temperatures.

## Key Dates

- **2025-11-13 to 2025-11-14**: Heat pump installation. Data before this is propane-era.
- **2025-11-15 onward**: Post-install electric heating data. Use this as analysis start date.
- **TBD**: Outdoor unit replacement. Everything before this is "before" baseline.

## Open Questions

- Electric utility rate ($/kWh) — needed for cost analysis. Likely BGE.
- Historical propane usage and cost — needed for before/after cost comparison.
- Daikin API access — the app has an "Open API" feature; worth investigating.

## Code Organization

Follow the conventions in `../PracticalClaude/CLAUDE.md` (src/, scripts/, test/, reports).

### Current structure

- `src/energy/` — Library for loading, merging, and analyzing energy + weather data.
- `scripts/` — Entry-point scripts that orchestrate the library and produce output.
- `test/` — Exploratory code written during Sense API discovery. Not operational.
- `src/*.py` — Legacy scripts from early exploration. Candidates for migration to `scripts/` or `test/`, or deletion once their functionality is in the library.
- `docs/` — Reports and project documentation. Reports follow the naming convention `Report_YYYYMMDD_NN.md` and are read-only historical records.
- `data/house.json` — Structured description of the house, HVAC systems, and major loads. Knowledge base for the physical system.
- `data/` — Data files. Committed to git. If high-frequency or large data sources are added later, they should go elsewhere.
- `results/` — Analysis output (CSV, charts). May or may not be committed.

### Dependencies

- Python 3 (no version-specific features used).
- `sense_energy` — for Sense API access (only needed by data-pulling scripts, not analysis).
- `requests` — for Open-Meteo API calls (same caveat).
- The analysis library (`src/energy/`) has **no external dependencies** — pure Python only.

## Running in Claude Code

When working in this project with Claude Code:

1. The working directory should be the `EnergyAnalysis/` project root.
2. Scripts that call the Sense API require interactive credential input — they cannot be run non-interactively by Claude. Data files must be pre-populated by the user.
3. Analysis scripts that operate on local data files can be run directly.
4. Use `python scripts/analyze_energy.py` from the project root to run the main analysis.
5. The `src/` directory is on the import path via the PYTHONPATH environment variable. `sys.path` manipulation is forbidden. No `setup.py` or `pyproject.toml` exists yet.
