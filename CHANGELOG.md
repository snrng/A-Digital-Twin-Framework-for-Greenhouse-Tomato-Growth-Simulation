# Changelog

All versions of the greenhouse prototype. Newest first.

## v4.0 — in progress (from 2026-12-01)

**Growth → geometry → Gazebo (static prototype).** Growth model, calibration, data and v3.2 results unchanged.
- Block 1: `sera/plant3d/snapshot.py` + `tools/snapshot.py` — organ list (initial stem, internodes, leaves, trusses)
  extracted from the selected model run, in metres / m², with provenance per quantity and structural checks.
  Explicit `stem_initial` organ keeps the evaluated stem length (no rescaling). Tests: `tests/test_v40_snapshot.py`.
- Found and fixed KNOWN_ISSUES I-22 (leaf list collapsed to one leaf after LAImax): `structure.prune_to_lai_partial`, setting `structure.leaf_prune_rule = "partial"`; v3.2 rule kept as `"whole_leaf"`. Growth outputs and v3.2 metrics unchanged. Details: `docs/V4_BLOCK1.md`.
- Blocks 2–3: `config/geometry.toml`, `sera/plant3d/geometry.py` (organs → parts in metres; lowered high-wire stem keeps arc length), `preview.py` (matplotlib 3D), `mjcf.py` (static MuJoCo scene; MuJoCo replaces Gazebo), `checks.py`, `tools/export_plant.py`. Example dates 13 Mar, 15 May, 17 Jul 2020. Ripe (harvested) trusses drawn as stubs; side-view camera. Open: I-23 (largest leaves at the top). `tools/growth_series.py`: growth row (dates side by side) and playback in the MuJoCo viewer. What-if inputs (temperature offset, CO2): `tools/scenario_row.py` (saved scene) and `tools/greenhouse_live.py` (MuJoCo greenhouse with sliders and Run). Tests: `tests/test_v40_geometry.py` (152 tests). Details: `docs/V4_BLOCK2_3.md`.

## v3.2 — 2026-10-22

**Data processing and evaluation corrected after the review (KNOWN_ISSUES I-01–I-21). Model equations unchanged.**
Details per issue (file, function, reason, effect): `versions/v3.2/docs/CHANGES_v3.2.md`.
- Temperature gaps filled as documented (blocks ≤ 6 h linear, longer blocks from neighbouring days; method per hour)
  (I-02). Seasonal means over the same plants ("anchored") (I-03). RMI station per season; Hoog climatology from
  station 6464 only (I-04).
- KU Leuven 2022 re-processed: two cohorts kept apart, both readings of the counters, flowers not used as trusses;
  moved from the final test to **exploratory** (I-01). The v3.1 claim "the calibration fails in 2022" is withdrawn.
- New (I-21, pending approval): typing errors in "Highest truss" removed (Hoog 2018: three values of 70 on the start
  date; Hoog 2019: 35 dropped digits; xylem 2020: one). Most of the v3.1 Hoog truss error came from these records.
- Labels and traceability: derived 2020 nodes named as estimates (I-05); counted trusses and pruning date from the
  2020 LAI file (I-06); light checklist instead of a correlation threshold (I-07); provenance columns and a
  data-source table per season (I-11); Hoog seasons labelled "re-evaluated, not blind" (I-12).
- Evaluation: growth-rate metrics and n-weighted RMSE (I-13, I-14); initial-node sensitivity (I-09).
- Results: Hoogstraten 2018/2019 stem-length RMSE 10.9 / 12.7 cm (default 47.9 / 57.5), trusses 0.86 / 0.48.
  Selection is a practical tie (47.2–47.7); the unchanged rule D27 selects fn_j91 (v3.1: v30). Rate NSE ≈ 0: the
  weekly growth dynamics are not predicted.
- Not resolved: I-08 (no sensor-to-zone map for 2020), I-10, I-15, I-16 (documented only).
- Tests: 138 (new `tests/test_v32_fixes.py`).

## v3.1 — 2026-10-21

**Model corrections chosen by a fixed protocol, and a final test on unseen seasons.**
- Protocol (rules fixed in code before the run): every model option is calibrated on Hoogstraten 2020 with the same
  procedure; one option is selected on KU Leuven 2021; the selected model is tested once on KU Leuven 2022 and
  Hoogstraten 2018/2019, which were never used before.
- Options: temperature response of node development f_N — Shamshiri 2016 (v3.0), Jones 1991 table, Šalagovič 2025
  plateau (19.7–28 °C); LAI from TOMGRO with LAImax, or from the L-system leaves with the published weekly pruning
  rule (new `lai_mode = "structure"`; with it, the L-system feeds back on photosynthesis through LAI).
- Selection result: **the v3.0 model was kept.** The alternative f_N options did not lower the 2021 score (the plateau
  improved stem length but worsened nodes and trusses); L-system LAI fitted 2020 LAI worse (RMSE 1.01 vs 0.43).
- Final test: in the calibration greenhouse in other years (Hoogstraten 2018, 2019) the calibrated model is much
  better than the default (stem length RMSE 47 → 12 cm and 57 → 13 cm); in the other greenhouse (Leuven 2022) it is
  worse (stem increments 13.6 → 17.1 cm, nodes too high): the calibration does not transfer between greenhouses.
- New tools: `tools/select_model.py`, `tools/final_test.py`; the app's Evaluation tab shows the three stages; sidebar
  options for f_N and the LAI source.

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
