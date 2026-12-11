# Greenhouse Prototype v2 — reduced TOMGRO + tomato L-system

**What this is:** a prototype with a growth model adapted from reduced TOMGRO and an L-system-generated tomato
architecture, driven by synthetic inputs.

- **Growth:** reduced TOMGRO (Jones, Kenig & Vallejos 1999), 5 state variables, hourly photosynthesis.
- **Structure:** a table L-system rewrites the plant every day; the drawing is the turtle interpretation of the
  produced string.
- **Sources:** parameters and equations were checked against three sources; see **`VALIDATION.md`**.
- **Not yet:** calibrated to a greenhouse, or evaluated against measured data.

---

## Quick start

```bash
cd greenhouse_thesis/versions/v2.1
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1     macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

python -m streamlit run app.py           # UI -> http://localhost:8501
python run_experiments.py                # results/: CSV + PNG + report_v2.html
python validation/gainesville_1994.py    # consistency check against Jones (1999) Figure 1
python -m pytest -q                      # 70 tests
```

- **Requirements:** Python 3.9+; numpy, pandas, matplotlib, streamlit.
- **Why `python -m ...`:** on Windows the `streamlit`/`pytest` executables may not be on PATH, and this form avoids that.
- **Fallback:** `results/report_v2.html` opens in any browser.

---

## Model

### Climate — `sera/environment.py`

- **Synthetic hourly series:** temperature, humidity, CO₂ and PAR, the same generator as v1.
- **Night PAR is exactly 0.** Noise is added only during the day, so the daytime definition (PAR > `day_par_threshold`)
  is not polluted by noise.
- **v1 behaviour kept for legacy:** the legacy v1 run keeps the original generator (noise at night) so that its
  regression against the original repository still holds.

### Growth — `sera/tomgro.py`

**Source abbreviations:**
- **J99:** Jones, Kenig & Vallejos (1999).
- **J91:** Jones et al. (1991).
- **S16:** Shamshiri et al. (2016), a port of Jones's reduced-model spreadsheet.

```
dN/dt   = Nm · f_N(T)              f_N computed hourly and summed over the day      J99 eq. 1
dLAI/dt = ρ·δ·λ(Td) · e^{β(N−Nb)} / (1 + e^{β(N−Nb)}) · dN/dt   (LAI ≤ LAImax)  J99 eq. 4
dWf/dt  = max(0, GRnet) · αF · f_F(Td) · (1 − e^{−ϑ(N−NFF)}) · g(Tday)  (N > NFF) J99 eq. 7
dW/dt   = min( GRnet − p1·ρ·dN/dt , dWf/dt + (Vmax − p1)·ρ·dN/dt )             J99 eq. 9–10
dWm/dt  = D_F(Td) · (Wf − Wm)                                     (N > NFF+κF)  J99 eq. 11
GRnet   = E · (Pg − Rm) · (1 − f_R(N))          may be negative                 J99 eq. 5
Pg      = Σ_hours (D/24) · LFmax·PGRED(T)/K · ln( ((1−m)LFmax + Qe(T)·K·I) /
                                                   ((1−m)LFmax + Qe(T)·K·I·e^{−K·LAI}) ),  LFmax = τ·CO2   J91 eq. 16–17
Rm      = Σ_hours (1/24) · Q10^((T−20)/10) · rm · (W − Wm)                      J99 eq. 6
```

**Auxiliary functions:**

| Function | Form | Source |
|---|---|---|
| f_N(T) | max(0, min(1, 0.25 + 0.025T, 2.5 − 0.05T)) | S16 eq. 2 |
| PGRED(T) | J91 Table 3; falls from 1 to 0 between 28 and 35 °C | J91 |
| Qe(T) | 0.084·(1 − 0.143·e^{0.0295(T−23)}) | S16 eq. 4 |
| f_R(N) | max(0.02, 0.18 − 0.0032N) | S16 eq. 8 |
| f_F(Td) | max(0, min(1, 0.0625(Td − Tmin))) | S16 eq. 11; Tmin not given, 8 °C assumed |
| g(Tday) | max(0.09, min(1, 1 − 0.154(Tday − T_crit))) | J99 eq. 8, S16 eq. 12 |
| D_F(Td) | D_Fmax·max(0, min(1, 0.0714(Td − 9))) | S16 eq. 14 |
| λ(Td) | 1 | not defined in any source; assumed |

**Implementation choices (stated, not hidden):**
- **Negative growth:** no artificial lower bound on dW/dt; respiration can reduce biomass. `clip_negative_growth = true`
  reproduces the J91 behaviour, where the supply/demand ratio is limited to 0–1.
- **Fruit:** fruit growth uses only positive net growth, because J99 does not define negative GRnet for fruit.
- **LAI cap:** LAI is capped at LAImax within the daily step.
- **Daytime:** daytime temperature Tday = mean temperature of steps with PAR > threshold (J99 Table 1).

### Structure — `sera/structure.py` (table L-system)

```
Modules     A apex · I(k,a) internode · L(k,a,A) leaf with area A · T(j,k,a) truss · [ ] branch
            a = thermal age (°C·day), ΔTT = max(0, Td − 10 °C)

Growth table (every day, parallel rewriting)
  I(k,a) → I(k,a+ΔTT)     L(k,a,A) → L(k,a+ΔTT,A)     T(j,k,a) → T(j,k,a+ΔTT)
  A → I(n,0) [L(n,0,0)] … A        for every new node n given by TOMGRO's N
      I(n,0) [T(j,n,0)]            on truss nodes: n1 = 8, then every 4th node (J99 p.256: 3 leaves + 1 truss)
Pruning table (only after LAImax, J99 p.258)
  L(k,a,A) → ε  oldest leaves first, while ρ·ΣA > LAImax;   [ ] → ε
Leaf-area table (J99: dLAI/dN = leaf area developed per node)
  youngest L(k,a,A) → L(k,a,A+ΔA),  ΔA = LAI/ρ − ΣA
  → each leaf gets the LAI produced while it is the youngest leaf; mature leaves keep their area.
    After LAImax the youngest leaf gets the potential increment of J99 eq. 4, then pruning holds LAI constant.

Interpretation (turtle): I → stem segment ℓ_I(a) = ℓmax·φ(a); L → leaf of area A; T → truss
  Fruit: Wf/ρ split over trusses by age; Wm/ρ filled from the bottom (visual rule)
  Truss drawing size scaled to a fixed reference (20 g dry matter per truss)
```

- **Coupling:** the node count of the string equals floor(N) and ρ·ΣA = LAI every day; both are checked by tests.
  The coupling is one-way.
- **Height:** the sum of internode lengths, which come from **assumed** internode parameters. Height is not a TOMGRO
  output and has not been compared with measurements.

---

## Consistency check against the source paper (`validation/gainesville_1994.py`)

The Gainesville 1994 experiment of J99 was re-simulated with an hourly climate rebuilt from the paper's summaries
(mean and daytime temperature, radiation, initial values). It was compared with the paper's **simulated** curves,
read by eye from Figure 1:

| Treatment | LAI | W | Wf | Wm |
|---|---:|---:|---:|---:|
| Cool | −3 % | +6 % | +3 % | −9 % |
| Warm | +18 % | +23 % | +9 % | +6 % |
| Hot | +53 % | +2 % | −59 % | −56 % |

This is a **consistency check**, not an independent validation:
- the climate is reconstructed;
- the references are read from figures;
- the targets are the paper's own simulations.

The cool treatment agrees within ±10%. The hot treatment does not; the LAI difference is consistent with the
missing λ(Td).

---

## Results (default: 120 days, seed 42, synthetic climate)

| Scenario | N | W (g/m²) | W change | Wm (g/m²) | Wm change | Fresh yield (kg/m²) | Height (cm) | Trusses | v1 height change |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline (22 °C, 850 PAR, 800 ppm) | 54 | 1045 | — | 345 | — | 6.3 | 406 | 12 | — |
| Cool (16 °C) | 45 | 904 | −14 % | 128 | −63 % | 2.3 | 323 | 10 | −15 % |
| Hot (28 °C) | 58 | 337 | −68 % | 17 | −95 % | 0.3 | 447 | 13 | −17 % |
| Low light (425 PAR) | 54 | 593 | −43 % | 197 | −43 % | 3.6 | 406 | 12 | −4 % |
| High light (1100 PAR) | 54 | 1264 | +21 % | 417 | +21 % | 7.6 | 406 | 12 | +2 % |
| Hot + low light | 58 | 172 | −84 % | 9 | −97 % | 0.2 | 447 | 13 | −20 % |
| CO₂ 400 ppm | 54 | 853 | −18 % | 285 | −18 % | 5.2 | 406 | 12 | −11 % |
| CO₂ 1000 ppm | 54 | 1111 | +6 % | 365 | +6 % | 6.6 | 406 | 12 | +5 % |

- **Baseline fruit abortion:** with the corrected daytime temperature (25.6 °C, above T_crit = 24.4 °C), fruit abortion
  is already active in the baseline (mean g = 0.82).
- **Hot scenario:** photosynthesis also drops between 28 and 35 °C (J91 PGRED). These are the source model's
  responses, not compared with a real greenhouse.
- **Photosynthesis integration:** computing it from daily mean light (not in the paper) overestimates baseline W by
  25% (1304 vs 1045 g/m²).

---

## Changes after the external review (21 Oct)

| Issue | Fix |
|---|---|
| Random noise made night PAR > 0, so ~49% of night hours counted as daytime (Tday ~2 °C too low) | Night PAR = 0; explicit `day_par_threshold` |
| L-system rules were only described; geometry was computed directly | Real table L-system: rewriting rules produce the string, the turtle interprets it |
| Trusses were added on leaf nodes (8, 11, 14…) | J99 definition: a node carries a leaf **or** a truss; trusses at 8, 12, 16… |
| `dW = max(dW, dWf)` and GRnet ≥ 0 hid respiration losses | Removed; GRnet may be negative (J91 clipping available as an option) |
| Drawing pruned to 18 leaves from day 33 while the model's leaf loss starts at LAImax | Pruning only after LAImax, by area; each leaf keeps the area it received; no global rescaling |
| Comparison with the paper presented as validation | Re-labelled as a consistency check; height marked as unvalidated |

---

## Known limitations

- **λ(Td) and the Tmin in f_F are missing from the sources** (Kenig & Jones 1997, BARD report IS-1995-91RC).
  LAI is overestimated under hot conditions.
- **Parameter set:** the Gainesville set. Fruit parameters vary with cultivar and management (J99); not calibrated.
- **Light and CO₂ do not change the structure:** node development depends on temperature only.
- **Coupling and fruit:** one-way coupling; fruit distribution over trusses is visual; internode parameters are estimates.
- **Inputs:** the climate is synthetic; fresh yield assumes a fruit dry-matter fraction of 0.055.

## Next steps

1. Evaluate against real data (Hoogstraten greenhouse: measured PAR, temperature, stem growth, trusses, yield).
2. Then decide on model extensions (Vanthoor carbohydrate buffer, FSPM light feedback).

---

## Project layout

```
config/default.toml       all parameters (with sources), scenarios, v1 parameters
VALIDATION.md             source – parameter – function mapping, consistency check
validation/               Jones (1999) Gainesville 1994 consistency check
sera/environment.py       hourly synthetic climate (night PAR = 0)
sera/tomgro.py            reduced TOMGRO
sera/structure.py         table L-system (rules, derivation, turtle interpretation, drawing)
sera/simulation.py        scenarios, tables, v1 vs v2
sera/plotting.py          plots
sera/report.py            CSV, PNG, HTML report
sera/legacy/              v1 height model and fractal structure
app.py                    Streamlit UI
run_experiments.py        command line
tests/                    70 tests
```

Code base: *A Digital Twin Prototype for Greenhouse Crop Growth* (MIT, `LICENSE_ORIGINAL_REPO`).
Code comments are in Turkish.

### References

- Jones, J.W., Kenig, A., Vallejos, C.E. (1999). Reduced state-variable tomato growth model. *Trans. ASAE* 42(1):255–265.
- Jones, J.W., Dayan, E., Allen, L.H., Van Keulen, H., Challa, H. (1991). A dynamic tomato growth and yield model (TOMGRO). *Trans. ASAE* 34(2):663–672.
- Shamshiri, R. et al. (2016). Evaluation of the reduced state-variable TOMGRO model using boundary data. ASABE Paper 162454205.
- Prusinkiewicz, P. et al. (2018). Modeling Plant Development with L-Systems. *Mathematical Modelling in Plant Biology*, ch. 8.
- de Visser, P.H.B. et al. (2014). Optimizing illumination in the greenhouse using a 3D model of tomato and a ray tracer. *Front. Plant Sci.* 5:48.

---

## Version kit

| Item | Purpose |
|---|---|
| `run_all.py` | every step of this version in one command (`--list` to see them) |
| `docs/MODEL.md` | model equations and parameters |
| `docs/DECISIONS.md` | decision log: what was decided, alternatives, reason, evidence |
| `docs/ASSUMPTIONS.md` | assumptions register: value, basis, what it affects and does not affect |
| `docs/REPRODUCE.md` | from a clean computer to the expected numbers |
| `notebooks/` | step-by-step Jupyter notebooks |
| `CHANGELOG.md` | history of all versions up to this one |
| `CITATION.cff`, `pyproject.toml` | citation and package metadata |
