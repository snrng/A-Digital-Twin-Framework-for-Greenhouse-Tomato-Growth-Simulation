# Assumptions register

Every value or rule that is not taken from a measurement or a source, what it affects, what it does not affect, and how it could be checked.

| ID | Since | Assumption | Value | Basis | Affects | Does not affect | How to check |
|---|---|---|---|---|---|---|---|
| A01 | v1.0 | Synthetic climate: the same daily cycle every day plus small noise | 22 ± 6 °C, peak 850 µmol m⁻² s⁻¹, 800 ppm | original repository | all v1–v2 scenario results | — | replace by measured climate (v2.2+) |
| A02 | v1.0 | Light term of the height model | 0.6·f_I + 0.4 | original repository | v1 light response (growth at night) | v2+ | set light weight = 1 |
| A03 | v2.0 | λ(Td) in J99 eq. 4 | 1 | not defined in any available source | LAI under heat | nodes, stem, trusses | Kenig & Jones (1997) BARD report |
| A04 | v2.0 | Tmin in f_F | 8 °C | form from S16; value not given | fruit growth at low Td | development | Jones's spreadsheet |
| A05 | v2.0 | Vmax | 8 g/node (Avignon) | not estimated for Gainesville | vegetative biomass | development | biomass data |
| A06 | v2.0 | Internode length curve ℓ(a) = ℓmax/(1 + e^(−(a − a50)/s)) | ℓmax 8 cm, a50 75 °C·d, s 15 | typical greenhouse tomato | height | TOMGRO states | calibrated on 2020 in v3.0 |
| A07 | v2.0 | First truss node n1 and leaves per truss s | 8 and 3 | tomato 7–10 and 3 (J99) | trusses | TOMGRO states | calibrated n1 = 13 in v3.0 |
| A08 | v2.0 | Fruit dry-matter fraction (fresh yield = Wm / f) | 0.055 | literature; 2020 data: 0.053 | fresh yield | dry weights | fruit files 2020 |
| A09 | v2.0 | Fruit distribution over trusses and truss drawing size | age-weighted; 20 g reference | visual rule | drawing only | all numbers | — |
| A10 | v2.2 | Time stamps in climate files are local wall time | time-zone info dropped | simplicity | hour of day | daily totals | — |
| A11 | v2.2 | CO₂ when not in the file | constant 800 ppm (labelled as set-point) | set-point of all seasons | photosynthesis, biomass | development | CO₂ measurements |
