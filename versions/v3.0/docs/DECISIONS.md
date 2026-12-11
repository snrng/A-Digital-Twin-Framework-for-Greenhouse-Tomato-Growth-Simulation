# Decision log

Every design or data decision, the alternatives that were considered, the reason, and where the evidence is.
Decisions of earlier versions are kept, so the history of the project can be followed.

| ID | Version | Decision | Alternatives considered | Reason | Evidence / where |
|---|---|---|---|---|---|
| D01 | v1.0 | Keep the original growth and climate equations unchanged | Rewrite the model immediately | A traceable starting point; differences to later versions can be measured | `tests/test_core.py` regression against the original code |
| D02 | v1.0 | Continuous development stage for the L-system instead of hard height thresholds | Original thresholds (<20, <60, <120 cm) | Thresholds made the plant jump from 10 to 38 segments between 59 and 61 cm | README 'What changed' |
| D03 | v1.0 | All parameters in `config/default.toml`; same seed for every scenario | Constants in code | Experiments must differ only in what is being compared | config file |
| D04 | v2.0 | Replace the height model with reduced TOMGRO (Jones et al. 1999) | Vanthoor (2011) greenhouse–crop model; TUM 2023 model; keep v1 | Published, tomato-specific, five states, parameters reported for several sites; small enough to verify by hand | `VALIDATION.md` source mapping |
| D05 | v2.0 | Hourly photosynthesis summed per day | Daily mean light (simpler) | J99 p.258 computes hourly; daily mean light overestimates W by 25 % | README 'Results' |
| D06 | v2.0 | Tomato table L-system with organ ages in thermal time | Generic fractal of v1 | Tomato architecture (phytomers, trusses every fourth node) and Prusinkiewicz et al. (2018) table L-systems | `sera/structure.py` |
| D07 | v2.1 | Night PAR exactly zero; daytime = PAR > threshold | Keep generator noise at night | Noise made 49 % of night hours 'daytime' and Tday 2 °C too low | external review; `test_tomgro.py` |
| D08 | v2.1 | The L-system string is produced by rewriting rules and is the only input to the drawing | Geometry computed directly, string only displayed | Otherwise it is not an L-system | `tests/test_structure_v2.py` |
| D09 | v2.1 | A node carries a leaf or a truss; first truss at n1, then every fourth node | Trusses added on leaf nodes | J99 p.256 definition; keeps node count = N | `test_truss_rule_every_fourth_node` |
| D10 | v2.1 | No lower bound on dW/dt; GRnet may be negative (J91 clipping optional) | `dW ≥ dWf` guard, GRnet ≥ 0 | The guards hid respiration losses; J99 eq. 5 and 9 have no bound | `test_biomass_can_decrease_in_the_dark` |
| D11 | v2.2 | One light input `total_par`; lamps and day/night temperature programs deferred | Solar/lamp split and lamp schedule now | The data contain measured or rebuilt total light; programs cannot be validated | README 'Supplemental lighting' |
| D12 | v2.2 | Day period for Tday defined separately from light | Day = PAR > 0 only | With lamps, light at night is not daytime | `test_tday_follows_day_period_not_light` |
| D13 | v2.2 | Run id = SHA-256 of version, settings, scenarios and climate-file content; one folder per run | Overwrite `results/` | Results, figures, reports and settings cannot be mixed up | `test_saved_settings_reproduce_run` |
| D14 | v3.0 | Calibrate on Hoogstraten 2020; test unchanged on KU Leuven 2021 | Calibrate on 2021, test on 2020 | 2020 is the long, complete season; the same split as Šalagovič et al. (2025), so results are comparable | README 'v3.0' |
| D15 | v3.0 | Light from outside daily radiation (RMI) × assumed transmission, not from inside sensors | Inside sensors (lux conversion for 2020) | Inside sensors correlate r = 0.42–0.70 with outside radiation | `tools/data_checks.py` §1 |
| D16 | v3.0 | The RMI value at 00:00 of day d+1 is the total of day d | Same-day assignment | Higher correlation with every inside sensor | `tools/data_checks.py` §2 |
| D17 | v3.0 | 2020 node numbers treated as derived from trusses; 3 records removed | Treat nodes and trusses as independent | nodes = 4 × truss + 10 in all 381 records | `tools/data_checks.py` §4 |
| D18 | v3.0 | 2021 node count = leaves + trusses, only until the first leaf pruning | Use all dates | After pruning the leaf count no longer counts nodes | `tools/data_checks.py` §5 |
| D19 | v3.0 | Start each season from its first measurement; stem length compared as elongation since then | Start at transplanting with literature initial values | Initial plant size is measured, transplant state is not | `sera/evaluation.py: season_config` |
| D20 | v3.0 | Sequential calibration, 1–2 parameters per step (Nm → δ, LAImax → ℓmax, a50 → n1) | Joint fit of all parameters | Explainable; fewer identifiability problems; same order as Šalagovič et al. (2025) | `tools/calibrate.py` |
| D21 | v3.0 | Hold out xylem 2022 and Hoog 2018/2019 (wired in, not run) | Use all seasons now | Model corrections in v3.1 need data that were never used to choose them | `EVALUATED_ROLES` in `sera/evaluation.py`; test `test_held_out_seasons_not_evaluated` |
| D22 | v3.0 | Hoog seasons are structure-only (light from a monthly radiation climatology) | Skip Hoog | No outside radiation for 2018/2019; stem length and trusses do not depend on light in TOMGRO | `sera/datasets/hoog.py` |
| D23 | v3.0 | Hoog plant identity = row + column + plant (+ branch for yield) | Plant ID only | Plant ID repeats in every row and column | `tools/data_checks.py` §7 |
| D24 | v3.0 | 2022 growth used as increments within marked segments; day 0 = 7 Jan 2022 | Discard 2022 | The file has no dates or absolute lengths; counters restart on day 47 | `sera/datasets/xylem.py: _obs_2022` |
| D25 | v3.0 | Temperature gaps > 6 h filled from the same hour of the neighbouring ±3 days | Linear interpolation; drop the season | Hoog 2019 has a 132 h gap in March | `quality.json` |
