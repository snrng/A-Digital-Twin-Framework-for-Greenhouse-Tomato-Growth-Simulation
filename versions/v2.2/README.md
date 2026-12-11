# Greenhouse Prototype v2.2 — reduced TOMGRO + tomato L-system

**What this is:** a prototype with a growth model adapted from reduced TOMGRO and an L-system-generated tomato
architecture, driven by synthetic inputs or by a measured hourly climate file.

**v2.2 in one line:** the growth model and the L-system are unchanged from v2.1 (same results, checked by a test); the
input layer now accepts measured climate, the day period used for Tday is defined explicitly, and every run carries a
version and run id so that results, figures, reports and settings cannot be mixed up.

- **Growth:** reduced TOMGRO (Jones, Kenig & Vallejos 1999), 5 state variables, hourly photosynthesis.
- **Structure:** a table L-system rewrites the plant every day; the drawing is the turtle interpretation of the
  produced string.
- **Sources:** parameters and equations were checked against three sources; see **`VALIDATION.md`**.
- **Not yet:** calibrated to a greenhouse, or evaluated against measured plant data (that is v3).

---

## Quick start

```bash
cd greenhouse_thesis/versions/v2.2
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1     macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

python -m streamlit run app.py           # UI -> http://localhost:8501
python run_experiments.py                # results/v2.2_<run id>/: CSV, PNG, report, manifest, settings
python run_experiments.py --climate examples/climate_example.csv   # measured-climate mode (example file)
python validation/gainesville_1994.py    # consistency check against Jones (1999) Figure 1
python -m pytest -q                      # 92 tests
```

- **Requirements:** Python 3.9+; numpy, pandas, matplotlib, streamlit.
- **Why `python -m ...`:** on Windows the `streamlit`/`pytest` executables may not be on PATH, and this form avoids that.
- **Fallback:** `results/v2.2_<run id>/report_v2.2_<run id>.html` opens in any browser.
- **In the UI, settings are applied with the "Run simulation" button.** The run id shown under the title is also in
  every downloaded file name.

---

## Model

### Climate — `sera/environment.py` (synthetic) and `sera/climate_io.py` (measured file)

- **One light input:** `total_par` (µmol m⁻² s⁻¹). Photosynthesis uses it in every hour.
- **Synthetic hourly series:** temperature, humidity, CO₂ and PAR, the same generator as v1. Night PAR is exactly 0.
- **Measured hourly series (CSV):** see *Climate input file* below. `[climate] source = "file"` in the config, the
  `--climate` option of `run_experiments.py`, or the file upload in the UI.
- **Day period (for Tday only):** `[day_period] definition = "solar"` (total PAR > `par_threshold`; identical to
  v2.1 with threshold 0) or `"fixed_hours"` (`[start_hour, end_hour)`, may cross midnight). For measured data a
  threshold of about 5 µmol m⁻² s⁻¹ avoids counting sensor noise as daylight.
- **Daily inputs to TOMGRO:** Td = mean of all records of the day; Tday = mean over the day period;
  DLI = Σ total PAR × Δt / 10⁶ (mol m⁻² d⁻¹). CO₂ reported in tables is the realized mean of the hourly input.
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
- **Daytime:** Tday = mean temperature over the day period (J99 Table 1, "average temperature during daytime
  hours"); the definition is set in `[day_period]` and printed in every report.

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

## Supplemental lighting

**Supplemental lighting is not modelled in this version.**

- **Hoogstraten seasons (Hoog 2018–2020, xylem 2020): no supplemental lighting.** Šalagovič et al. (2025, Table 3)
  list no illumination for 2020. The Hoog 2019 light record (Dec 2018 – Sep 2019, including winter; canopy-bottom
  and top sensors) shows night-time PAR at sensor-noise level (≤ 3 µmol m⁻² s⁻¹) and a sun-only daily profile
  (rises at 08:00, peaks at 13:00, ends at 17:00 in winter).
- **KU Leuven seasons (xylem 2021 and 2022): supplemental lighting from 06:00 to 22:00 whenever irradiance was below
  250 W m⁻²** (Šalagovič et al. 2025, Table 3). The lamps are visible in the light records: in 2022 the inside
  irradiance stays at about 35 W m⁻² from 19:00 to 22:00, and in August 2021 PAR is above zero after sunset.
- **Correction:** an earlier version of this note said that no period in the datasets was lit. That check only looked
  at 00:00–04:00, which is outside the lamp window, and was wrong for 2021–2022.
- **Consequence:** the input layer takes a single `total_par`. Where light is measured inside the greenhouse, the
  measurement already contains the lamp light. For periods without inside measurements in the Leuven seasons, a lamp
  rule will be needed to rebuild the light input (planned for v3).

Programmed day/night temperature setpoints were deferred for the same reason: the real-data versions use measured
hourly temperature.

---

## Climate input file

CSV, one row per time step, comma-separated, UTF-8:

| Column | Unit | Required |
|---|---|---|
| `timestamp` | ISO 8601 local time, e.g. `2020-03-01T13:00:00` | yes |
| `temperature_C` | °C | yes |
| `total_par_umol_m2_s` | µmol m⁻² s⁻¹ at plant level | yes |
| `co2_ppm` | ppm | no — a constant `co2_default_ppm` is used and labelled "not measured; set-point value" |
| `humidity_pct` | % | no (not used by TOMGRO) |

Processing (reported in the manifest and the report): duplicates removed; negative PAR set to 0; data finer than the
simulation step averaged (e.g. 5 min → 1 h); coarser data rejected; gaps up to `max_gap_steps` (3) filled linearly,
longer gaps rejected with their position; trimmed to whole days (00:00–24:00). Time-zone information is dropped
(wall-clock time is used). `examples/climate_example.csv` is 30 days of the synthetic baseline in this format.

---

## Versions, run ids and reproducibility

- **Run id:** first 10 characters of a SHA-256 over the version, all settings, the selected scenarios and (for file
  mode) the climate file's SHA-256. Same inputs → same id; any change → new id.
- **Output folder:** `results/v2.2_<run id>/` with `daily.csv`, `hourly_climate.csv`, `summary.csv`, `figures/`,
  `report_v2.2_<run id>.html`, `manifest.json` (version, run id, ISO 8601 time, library versions, climate file
  details, units) and `config_used.toml`. Older runs stay in their own folders.
- **Reproduce a run:** `python run_experiments.py --config results/v2.2_<run id>/config_used.toml` gives the same run
  id and identical results (tested).
- **UI:** the HTML report is valid only for the run id it was built from; a new run discards it.

---

## Changes in v2.2

| Change | Why |
|---|---|
| Version label v2.2 in folder, UI, figures, reports and file names; run id and manifest | v2.1 still showed "v2" everywhere |
| `light_intensity` → `total_par` (µmol m⁻² s⁻¹) | One clearly named light input for synthetic and measured climate |
| Day period defined separately from light (`[day_period]`) | Tday must not depend on whether light happens to be present |
| Measured hourly climate input (CSV) | Needed for v3 (Mendeley data) |
| "Run simulation" button; settings shown with results; downloadable settings and manifest | Results always match a known set of settings |
| Daily climate figure (Td, Tday, DLI) and day-period shading in the hourly profile | Inputs to TOMGRO are visible |
| Model tab: GRnet equation corrected (no max(0, …)) | The UI still showed the pre-review form |
| Lamp schedule and day/night temperature programs | **Deferred**, see *Supplemental lighting* |

## Changes after the external review (21 Oct, v2.1)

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
- **Inputs:** default climate is synthetic; fresh yield assumes a fruit dry-matter fraction of 0.055.
- **Not modelled:** supplemental lighting (needed for the Leuven 2021–2022 seasons, see above); day–night temperature difference (DIF) effects on stem elongation; height
  does not respond to light.

## Roadmap

| Version | Content |
|---|---|
| v2.2 (this) | Input layer, day period, measured-climate file, versioning |
| v3 | Mendeley data loader and cleaning; calibration on xylem 2021; open-loop evaluation on xylem 2020 (nodes, stem length, trusses, LAI) |
| v3.1 | Sensitivity analysis (Morris) to choose parameters for estimation; second-season check (Hoog 2019) |
| v4a | Ensemble Kalman Filter with the L-system as observation operator; synthetic twin experiment |
| v4b | EnKF on real data: forecasts after assimilating up to week k vs open-loop; measurement type/frequency experiments |
| v5 (stretch) | FSPM-lite: layered light interception from the L-system replacing the Acock canopy term; check against top/middle/bottom PAR |

---

## Project layout

```
config/default.toml       all parameters (with sources), scenarios, v1 parameters
VALIDATION.md             source – parameter – function mapping, consistency check
validation/               Jones (1999) Gainesville 1994 consistency check
sera/environment.py       hourly synthetic climate (night PAR = 0)
sera/climate_io.py        measured climate CSV import/export, day period, lighting note
sera/version.py           version, run id, manifest
examples/                 example climate file
sera/tomgro.py            reduced TOMGRO
sera/structure.py         table L-system (rules, derivation, turtle interpretation, drawing)
sera/simulation.py        scenarios or measured climate, tables, v1 vs TOMGRO
sera/plotting.py          plots
sera/report.py            CSV, PNG, HTML report, manifest, settings file
sera/legacy/              v1 height model and fractal structure
app.py                    Streamlit UI
run_experiments.py        command line
tests/                    92 tests (22 new in test_v22_inputs.py)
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
| `docs/DATA.md` | data sources, folders, processing |
| `notebooks/` | step-by-step Jupyter notebooks |
| `CHANGELOG.md` | history of all versions up to this one |
| `CITATION.cff`, `pyproject.toml` | citation and package metadata |
