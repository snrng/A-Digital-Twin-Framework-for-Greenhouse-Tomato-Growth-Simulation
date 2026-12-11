# Changelog

All versions of the greenhouse prototype. Newest first.

## v3.0 — 2026-10-21

**First comparison with measured plants.**
- Data layer for all seasons of the two Mendeley datasets: xylem 2020, 2021, 2022 and Hoog 2018, 2019
  (`sera/datasets/`, `tools/build_data.py`, `data/processed/quality.json`); raw-data download and SHA-256
  verification (`tools/download_data.py`); reproducible data checks behind every data decision
  (`tools/data_checks.py`).
- Light rebuilt from outside (RMI) daily radiation × assumed transmission; 2021–2022 lamps by the published rule.
- Model started from the first measurement of each season; calibration on Hoogstraten 2020 (Nm, δ, LAImax,
  internode length, n1); independent test on KU Leuven 2021.
- Results: 2021 stem length improves (RMSE 28 → 16 cm), node rate too high (+2.6 nodes), trusses about one early.
- Seasons xylem 2022 and Hoog 2018/2019 wired in but **held out** (not run) for the final test of v3.1.
- Corrections: the earlier "75 kg per plant" yield note was an aggregation error (Plant ID is not unique).

## v2.2 — 2026-10-21

**Input layer and run identity** (model unchanged; v2.1 results reproduced exactly, tested).
- Single light input `total_par` (µmol m⁻² s⁻¹); measured hourly climate CSV import (ISO 8601 time stamps,
  averaging of finer data, gap filling ≤ 3 steps, whole days).
- Day period for Tday defined separately from light (`solar` or `fixed_hours`).
- Run id (hash of settings, scenarios and climate file content), manifest, settings file; every run in its own
  results folder; "Run simulation" button.
- Supplemental lighting and programmed day/night temperatures deferred (not present / not needed in the data);
  corrected note: the Leuven 2021–2022 seasons were lit.

## v2.1 — 2026-10-21

**Fixes after the external review** (English UI).
- Night PAR exactly zero; daytime defined by PAR > threshold → Tday about 2 °C higher than in v2.0.
- Real table L-system: growth, pruning and leaf-area rewriting rules produce the string every day; the turtle
  interpretation draws it. Node count of the string = floor(N); ρ·ΣA = LAI (tested).
- Trusses on their own nodes (first at n1 = 8, then every fourth node; J99 p.256).
- `dW ≥ dWf` guard and GRnet ≥ 0 clipping removed (J99 eq. 5 and 9); clipping kept as an option.
- Pruning by area only after LAImax; mature leaves keep their area.
- Gainesville comparison relabelled as a consistency check, not validation.

## v2.0 — 2026-10-21

**Mechanistic growth model and a tomato L-system** (superseded by v2.1 the same day; Turkish UI).
- Growth: reduced TOMGRO (Jones, Kenig & Vallejos 1999) with five states (N, LAI, W, Wf, Wm) and hourly
  photosynthesis (Acock canopy equation, Jones et al. 1991).
- Parameters and auxiliary functions checked against Jones 1999, Jones 1991 and Shamshiri 2016
  (`DOGRULAMA.md`); several first-draft values corrected (D_Fmax, E, initial values, f_N, PGRED, f_R, g, Q_e).
- Structure: tomato phytomers (internode, leaf, truss) aged in thermal time.
- Consistency check against the Gainesville 1994 experiment of Jones et al. (1999).
- **Problems found by an external review (fixed in v2.1):** night PAR noise made ~49 % of night hours "daytime";
  the L-system string was only displayed, not produced by rules; trusses were placed on leaf nodes; a
  `dW ≥ dWf` guard hid respiration losses; pruning did not match LAImax; validation wording overclaimed.

## v1.0 — 2026-10-21

**Starting point: the original repository, made reproducible and comparable.**
- Code base: *A Digital Twin Prototype for Greenhouse Crop Growth* (MIT). Growth and climate equations unchanged;
  regression tests confirm identical results to the original code with the default settings.
- Height → L-system structure: continuous development stage instead of hard thresholds (no jumps from 10 to 38
  segments); the drawing is scaled to the simulated height.
- All parameters moved to `config/default.toml`; six scenarios with the same random seed; stress factors logged
  hourly; CSV, PNG and HTML report export; Streamlit UI in English.
- Known limits: height model only (no biomass), weak light effect (growth continues at 40 % at night), synthetic
  climate, not validated.
