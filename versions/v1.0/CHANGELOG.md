# Changelog

All versions of the greenhouse prototype. Newest first.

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
