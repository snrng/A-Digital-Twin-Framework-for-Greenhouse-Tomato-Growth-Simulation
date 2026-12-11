# TOMGRO validation table (v3.0)

Every parameter and function was checked one by one against three sources:

- **J99:** Jones, Kenig & Vallejos (1999). Reduced state-variable tomato growth model. *Trans. ASAE* 42(1):255–265.
- **J91:** Jones, Dayan, Allen, Van Keulen & Challa (1991). A dynamic tomato growth and yield model (TOMGRO). *Trans. ASAE* 34(2):663–672.
- **S16:** Shamshiri et al. (2016). Evaluation of the reduced state-variable TOMGRO model using boundary data. ASABE paper 162454205.
  The authors ported Jones's own reduced-model spreadsheet to Simulink and reproduced the Lake City results
  (pp. 4–5). This is the closest available source for the forms of the auxiliary functions.

Status: **✔** matches the source · **✎** corrected (differed in the first version) · **⚠** not defined in any source, assumed.

## State equations

| Equation | Source | Status | Note |
|---|---|---|---|
| dN/dt = Nm · f_N(T) | J99 eq. 1 | ✎ | f_N is computed **hourly** and summed over the day (J99 p.257). The first version used the daily mean temperature. |
| dLAI/dt = ρδλ(Td)·e^{β(N−Nb)}/(1+e^{β(N−Nb)})·dN/dt | J99 eq. 4 | ✔ | |
| dWf/dt = GRnet·αF·f_F(Td)·(1−e^{−ϑ(N−NFF)})·g(Tday) | J99 eq. 7 | ✔ | |
| dW/dt = min(GRnet − p1ρ dN/dt, dWf/dt + (Vmax − p1)ρ dN/dt) | J99 eq. 9–10 | ✔ | S16 eq. 9 gives only the first term; the J99 text explicitly takes the minimum of both. |
| dWm/dt = D_F(Td)·(Wf − Wm), N > NFF + κF | J99 eq. 11 | ✔ | |
| GRnet = E·(Pg − Rm)·(1 − f_R(N)) | J99 eq. 5 | ✔ | |
| Pg: hourly, Acock (1978) canopy equation | J99 p.258, J91 eq. 16–17 | ✔ | The earlier claim that "daily mean light is the original approach" was wrong; the paper computes hourly. |
| Rm = ∫ Q10^{(T−20)/10}·rm·(W − Wm) dt | J99 eq. 6 | ✔ | |

## Parameters

| Parameter | Value | Source | Status | First version |
|---|---|---|---|---|
| Nm | 0.5 nodes/day | J99 p.260 | ✔ | |
| ρ | 3.1 plants/m² | J99 Table 2 (Gainesville 1993) | ✔ | |
| δ | 0.038 | J99 Table 4 | ✔ | |
| β | 0.169 | J99 Table 4 | ✔ | |
| Nb | 16 | J99 Table 4 | ✔ | |
| LAImax | 4.0 | J99 p.260 (Lake City) | ✔ | |
| Vmax | 8.0 g/node | J99 Table 4 (**Avignon only**) | ⚠ | not estimated for Gainesville |
| p1 | 2.0 | J99 p.260 | ✔ | |
| NFF | 22 | J99 Table 4 | ✔ | |
| κF | 5 | J99 Table 4 | ✔ | |
| αF | 0.80 | J99 Table 4 | ✔ | |
| ϑ (nu) | 0.135 | J99 Table 4 | ✔ | |
| T_crit | 24.4 °C | J99 Table 4 | ✔ | |
| D_Fmax | **0.08** | J99 Table 4 (Gainesville) | ✎ | 0.04 (the Lake City value) |
| τ | 0.0693 | J91 Table 1 | ✔ | |
| D | 2.593 | J91 Table 1 | ✔ | |
| K | 0.58 | J91 Table 1 | ✔ | |
| m | 0.1 | J91 Table 1 | ✔ | |
| Q10 | 1.4 | J91 Table 1 | ✔ | |
| rm | 0.016 | J99 p.260 | ✔ | |
| E | **0.70** | J91 Table 1 | ✎ | 0.717 (from an unofficial implementation) |
| Initial N, LAI, W | **6, 0.006, 0.28** | J99 Table 2 (Gainesville 1993) | ✎ | 6, 0.06, 5 |

## Auxiliary functions

| Function | Form used | Source | Status | First version |
|---|---|---|---|---|
| f_N(T) | max(0, min(1, 0.25 + 0.025T, 2.5 − 0.05T)) | S16 eq. 2 | ✎ | linear 12–28 °C, zero below 12 °C. J91 Table 3 kept as an option (`fN_source`). |
| PGRED(T) | J91 Table 3: 0→0, 9→0.67, 12→1, 28→1, 35→0 (linear interpolation) | J91 Table 3 | ✎ | was 1 up to 35 °C. **Photosynthesis drops steeply above 28 °C.** |
| Qe(T) | 0.084·(1 − 0.143·e^{0.0295(T−23)}) | S16 eq. 4 | ✎ | constant 0.0645 (J91), kept as an option (`qe_source`). |
| λ(Td) | 1 | — | ⚠ | used in J99 eq. 4 but **not defined in any source**. See the comparison below. |
| f_R(N) | max(0.02, 0.18 − 0.0032N) | S16 eq. 8 | ✎ | max(0.07, 0.2034 − 0.0046N) |
| f_F(Td) | max(0, min(1, 0.0625(Td − Tmin))) | S16 eq. 11 | ⚠ | form confirmed; **Tmin value not given**, 8 °C assumed. |
| g(Tday) | max(0.09, min(1, 1 − 0.154(Tday − T_crit))) | J99 eq. 8 + S16 eq. 12 | ✎ | no 0.09 floor |
| D_F(Td) | D_Fmax·max(0, min(1, 0.0714(Td − 9))) | S16 eq. 14 (D_Fmax = 0.04 there = Lake City) | ✔ | |
| Tday | mean temperature during daytime hours | J99 Table 1 | ✔ | |

## Approximate reproduction: Gainesville 1994 (J99 Figure 1)

The paper gives no hourly climate, only summaries: mean and daytime temperatures, mean radiation and initial values.
The hourly climate was rebuilt from these; the assumptions are listed in `validation/gainesville_1994.py`. The
reference values are the simulated curves of J99 Figure 1, read by eye (reading error about ±10%).

| Treatment | Variable | This model | J99 simulation | J99 observed | Difference |
|---|---|---:|---:|---:|---:|
| Cool | LAI | 2.71 | 2.8 | 2.8 | −3 % |
| Cool | W (g/m²) | 445 | 420 | 355 | +6 % |
| Cool | Wf | 117 | 113 | 113 | +3 % |
| Cool | Wm | 60 | 66 | 76 | −9 % |
| Warm | LAI | 2.82 | 2.4 | 2.1 | +18 % |
| Warm | W | 454 | 370 | 340 | +23 % |
| Warm | Wf | 90 | 83 | 83 | +9 % |
| Warm | Wm | 48 | 45 | 53 | +6 % |
| Hot | LAI | 2.83 | 1.85 | 2.05 | +53 % |
| Hot | W | 244 | 240 | 240 | +2 % |
| Hot | Wf | 8 | 20 | 12 | −59 % |
| Hot | Wm | 4 | 10 | 4 | −56 % |

**Interpretation**

This is a **consistency check, not an independent validation**: the climate is reconstructed from summaries, the
reference values are read from figures, and the targets are the paper's own simulated curves.

- **Cool treatment:** all four variables are within ±10% of the paper's simulation. This is consistent with the
  equations and verified parameters being implemented as published, but it does not prove it. It is a permanent
  test: `test_gainesville_1994_cool_treatment`.
- **LAI rises above the paper as temperature increases.** J99 states that high temperature suppressed leaf expansion
  more than node development, and that λ(Td) was added for this. Its form is unknown, so λ = 1 here; the difference is
  consistent with this, but other causes cannot be excluded.
- **Fruit in the hot treatment:** both models show almost complete fruit loss; the absolute values are very small, and
  the constant daytime temperature of the reconstructed climate may contribute.
- **Plant height** is not a TOMGRO output: it comes from assumed internode parameters in the structure model and has
  not been evaluated against measurements.

## Implementation choices (not from the sources)

| Choice | Reason |
|---|---|
| GRnet is not clipped at 0 (`clip_negative_growth = false`) | J99 eq. 5 and 9 have no lower bound; J91 clipping available as an option |
| Fruit growth uses max(0, GRnet) | J99 does not define fruit growth for negative GRnet |
| LAI capped at LAImax within the daily step | Discrete-time form of J99 eq. 4 |
| Night PAR = 0 in the synthetic climate | Generator noise made ~49% of night hours "daytime" in the first version |
| Tday over an explicit day period (`[day_period]`; default "solar", PAR > 0) | v2.2: separates the day period from light; default reproduces v2.1 exactly |
| Supplemental lighting not modelled | Hoogstraten seasons were unlit; Leuven 2021–2022 were lit 06–22 (README, "Supplemental lighting") |

An earlier version also forced `dW ≥ dWf` and clipped GRnet at 0. Both were removed after review because they hid
respiration losses.

## Remaining gaps

1. **λ(Td):** source is Kenig & Jones (1997), TOMGRO V3.0, BARD report IS-1995-91RC (ch. II-5). Add it if that report
   can be obtained.
2. **Tmin in f_F:** same report, or Jones's spreadsheet.
3. **Vmax:** not estimated for Gainesville; the Avignon value is used.
4. **Lake City climate:** S16 (pp. 8–9) reports that the Lake City climate data in J99 look function-generated.
   Keep this in mind if Lake City results are used as a validation target.

## v3.0 — measured seasons

The equations are unchanged. v3.0 adds a **calibrated parameter set** (`config/calibrated.toml`, fitted on
Hoogstraten 2020 only) next to the sourced default set above. The default set stays the reference for the synthetic
scenarios; the Evaluation tab shows both. Data, set-up, calibration and results: README, "v3.0 — evaluation against
measured data".

| Parameter | Sourced default | Calibrated (2020) | Note |
|---|---:|---:|---|
| Nm | 0.50 | 0.668 | with S16 f_N (=1 only at 30 °C) |
| δ | 0.038 | 0.0885 | Merlice, high-wire crop; measured LAI 4–6 |
| LAImax | 4.0 | 4.99 | J99: depends on leaf-pruning management |
| ℓmax internode | 8 cm (assumed) | 7.36 cm | measured mean 7.9 cm/node over the season |
| n1 | 8 (assumed) | 13 | 2020 node estimate = 4 × truss + 10 (file) |
