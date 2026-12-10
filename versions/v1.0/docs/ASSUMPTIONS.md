# Assumptions register

Every value or rule that is not taken from a measurement or a source, what it affects, what it does not affect, and how it could be checked.

| ID | Since | Assumption | Value | Basis | Affects | Does not affect | How to check |
|---|---|---|---|---|---|---|---|
| A01 | v1.0 | Synthetic climate: the same daily cycle every day plus small noise | 22 ± 6 °C, peak 850 µmol m⁻² s⁻¹, 800 ppm | original repository | all v1–v2 scenario results | — | replace by measured climate (v2.2+) |
| A02 | v1.0 | Light term of the height model | 0.6·f_I + 0.4 | original repository | v1 light response (growth at night) | v2+ | set light weight = 1 |
