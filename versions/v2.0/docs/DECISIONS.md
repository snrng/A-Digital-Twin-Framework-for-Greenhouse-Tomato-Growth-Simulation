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
