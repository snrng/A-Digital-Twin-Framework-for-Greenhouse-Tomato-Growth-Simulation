# Decision log

Every design or data decision, the alternatives that were considered, the reason, and where the evidence is.
Decisions of earlier versions are kept, so the history of the project can be followed.

| ID | Version | Decision | Alternatives considered | Reason | Evidence / where |
|---|---|---|---|---|---|
| D01 | v1.0 | Keep the original growth and climate equations unchanged | Rewrite the model immediately | A traceable starting point; differences to later versions can be measured | `tests/test_core.py` regression against the original code |
| D02 | v1.0 | Continuous development stage for the L-system instead of hard height thresholds | Original thresholds (<20, <60, <120 cm) | Thresholds made the plant jump from 10 to 38 segments between 59 and 61 cm | README 'What changed' |
| D03 | v1.0 | All parameters in `config/default.toml`; same seed for every scenario | Constants in code | Experiments must differ only in what is being compared | config file |
