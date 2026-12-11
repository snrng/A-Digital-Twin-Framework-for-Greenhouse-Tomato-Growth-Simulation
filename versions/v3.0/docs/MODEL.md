# Model description — v3.0

Data flow: **hourly climate → reduced TOMGRO (daily step, hourly photosynthesis) → tomato table L-system →
outputs**. The structure reads TOMGRO's N, LAI and thermal time; it does not feed back on growth (one-way coupling).

v3.0: as v2.2, plus season runs from measured climate and a calibrated parameter set (below).

Source abbreviations: **J99** Jones, Kenig & Vallejos (1999); **J91** Jones et al. (1991); **S16** Shamshiri et al.
(2016). Parameter-by-parameter source mapping: `VALIDATION.md`.

## 1. State equations (`sera/tomgro.py`)

| Equation | Source |
|---|---|
| dN/dt = Nm · mean_hours f_N(T) | J99 eq. 1 |
| dLAI/dt = ρ δ λ(Td) · e^{β(N−Nb)} / (1 + e^{β(N−Nb)}) · dN/dt, while LAI < LAImax | J99 eq. 4 |
| GRnet = E (Pg − Rm)(1 − f_R(N)); may be negative | J99 eq. 5 |
| Pg = mean_hours (D LFmax PGRED(T)/K) ln[((1−m)LFmax + Qe K I)/((1−m)LFmax + Qe K I e^{−K LAI})], LFmax = τ_c C | J91 eq. 16–17 |
| Rm = mean_hours Q10^{(T−20)/10} · rm · (W − Wm) | J99 eq. 6 |
| dWf/dt = max(0, GRnet) αF f_F(Td) (1 − e^{−ν(N−NFF)}) g(Tday), N > NFF | J99 eq. 7 |
| dW/dt = min(GRnet − p1 ρ dN/dt, dWf/dt + (Vmax − p1) ρ dN/dt) | J99 eq. 9–10 |
| dWm/dt = D_F(Td)(Wf − Wm), N > NFF + κF | J99 eq. 11 |

I = PAR (µmol m⁻² s⁻¹), T = hourly temperature, C = CO₂ (ppm), Td = daily mean temperature, Tday = mean temperature
of the day period.

## 2. Auxiliary functions

| Function | Form | Source |
|---|---|---|
| f_N(T) | max(0, min(1, 0.25 + 0.025T, 2.5 − 0.05T)) | S16 eq. 2 |
| PGRED(T) | J91 Table 3, linear interpolation (falls from 1 to 0 between 28 and 35 °C) | J91 |
| Qe(T) | 0.084 (1 − 0.143 e^{0.0295(T − 23)}) | S16 eq. 4 |
| f_R(N) | max(0.02, 0.18 − 0.0032 N) | S16 eq. 8 |
| f_F(Td) | max(0, min(1, 0.0625 (Td − 8))) — Tmin = 8 °C assumed | S16 eq. 11 |
| g(Tday) | max(0.09, min(1, 1 − 0.154 (Tday − 24.4))) | J99 eq. 8, S16 eq. 12 |
| D_F(Td) | D_Fmax · max(0, min(1, 0.0714 (Td − 9))) | S16 eq. 14 |
| λ(Td) | 1 (not defined in any source) | assumption |

## 3. Parameters (Gainesville set, J99 unless noted)

Nm 0.5 · ρ 3.1 · δ 0.038 · β 0.169 · Nb 16 · LAImax 4 · Vmax 8 (Avignon) · p1 2 · NFF 22 · κF 5 · αF 0.8 ·
ν 0.135 · T_crit 24.4 · D_Fmax 0.08 · τ_c 0.0693 (J91) · D 2.593 · K 0.58 · m 0.1 · Q10 1.4 · rm 0.016 · E 0.70 (J91);
initial N 6, LAI 0.006, W 0.28 g m⁻² (J99 Table 2).

**Calibrated set (v3.0, `config/calibrated.toml`, fitted on Hoogstraten 2020 only):** Nm 0.668 · δ 0.0885 ·
LAImax 4.99 · ℓmax 7.36 cm · a50 74.8 °C·d · n1 13. The sourced set above stays the default for the synthetic
scenarios; the measured seasons use ρ and the initial state of each season (README "v3.0").

## 4. Structure: table L-system (`sera/structure.py`)

Modules: `A` apex · `I(k,a)` internode · `L(k,a,A)` leaf with area A (m²) · `T(j,k,a)` truss · `[ ]` branch;
a = thermal age (°C·day), ΔTT = max(0, Td − 10 °C).

| Table | Rule | Meaning |
|---|---|---|
| Growth | I(k,a) → I(k,a+ΔTT); L(k,a,A) → L(k,a+ΔTT,A); T(j,k,a) → T(j,k,a+ΔTT) | ageing |
| Growth | A → I(n,0)[L(n,0,0)] … A, or I(n,0)[T(j,n,0)] on truss nodes | one phytomer per new node n = floor(N) |
| Pruning | L(k,a,A) → ε for the oldest leaves while ρ ΣA > LAImax; empty [ ] removed | only after LAImax |
| Leaf area | youngest L(k,a,A) → L(k,a,A + ΔA), ΔA = LAI/ρ − ΣA | each leaf receives the LAI produced while youngest |

Truss nodes: first at n1, then every (s + 1)-th node (s = leaves between trusses). Interpretation (turtle):
internode length ℓ(a) = ℓmax / (1 + e^{−(a − a50)/s_I}); height H = Σ ℓ; leaf drawn with area A; truss with fruit
mass Wf/ρ split by truss age (visual rule), ripening from the bottom.

Checked by tests: node count of the string = floor(N); ρ ΣA = LAI every day; mature leaf area constant; no pruning
before LAImax.

## 5. Outputs

Daily: N, LAI, W, Wf, Wm, fresh yield (Wm / 0.055), height, leaves, trusses, Pg, Rm, GRnet, limiting functions,
Td, Tday, DLI. Plant drawings and an HTML report.
