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
| A12 | v3.0 | Greenhouse light transmission τ | 0.65 | typical glass greenhouse 0.6–0.75 | biomass, fruit | nodes, stem length, trusses, LAI (tested) | inside PAR of Hoog 2019 vs outside radiation |
| A13 | v3.0 | PAR fraction and conversion | 0.43; 4.57 µmol/J | Šalagovič et al. (2025); sunlight | biomass | development | — |
| A14 | v3.0 | Lamp output (Leuven 2021–2022) | 150 µmol m⁻² s⁻¹ | not published | biomass (2021–2022) | development | authors / lamp specification |
| A15 | v3.0 | Lamp switching threshold refers to outside irradiance | < 250 W m⁻² | Table 3 does not say inside/outside | lamp hours | development | — |
| A16 | v3.0 | Records are in local standard time (UTC+1) | no DST shift | no DST jumps found in any file | hour of day, day period | daily means | metadata from the authors |
| A17 | v3.0 | Initial dry weight at the season start | W₀ = 55 g m⁻² per unit LAI | SLA ≈ 0.025 m² g⁻¹ + stem | biomass | development (tested) | — |
| A18 | v3.0 | Hoog initial nodes from trusses | N₀ = 4 × highest truss + 10 | conversion used in the 2020 file | Hoog node and truss trajectory | — | node counts |
| A19 | v3.0 | 2022 'Days after planting' = 0 on 7 Jan 2022 | start of measurements | Table 3 | 2022 dates | — | authors |
| A20 | v3.0 | 2022 new nodes = new leaves + new flowering trusses | — | 1:3 truss:leaf ratio in the data | 2022 node increments | — | — |
| A21 | v3.0 | Hoog light | monthly radiation climatology from RMI 2020–2022 | no outside radiation for 2018/2019 | Hoog biomass (not used) | Hoog stem length and trusses | RMI open data for 2018/2019 |
| A22 | v3.0 | 2022 temperature | SHT41 crop sensor (level not stated) | no central-station file for 2022 | 2022 development | — | authors |
