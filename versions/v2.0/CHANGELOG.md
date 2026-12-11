# Changelog

All versions of the greenhouse prototype. Newest first.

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
