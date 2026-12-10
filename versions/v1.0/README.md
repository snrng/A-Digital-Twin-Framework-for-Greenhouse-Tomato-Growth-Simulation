# Greenhouse Plant Growth + L-System Structure Prototype (v1)

Synthetic greenhouse climate → simplified plant-height growth model → parametric L-system structure.
The prototype compares temperature and light scenarios from the same initial state. It exports the results as
plots, tables, CSV files and a single-file HTML report.

The code is based on *A Digital Twin Prototype for Greenhouse Crop Growth* (MIT licence, see
`LICENSE_ORIGINAL_REPO`). The growth and climate equations were taken over unchanged. With the default settings
the results are identical to the original code, and the tests check this.

---

## Quick start

```bash
cd greenhouse_thesis/versions/v1.0
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1     macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

python -m streamlit run app.py      # UI -> http://localhost:8501
python run_experiments.py           # no UI: CSV + PNG + report.html in results/
python -m pytest -q                 # 22 tests
```

- **Python version:** 3.9 or newer (3.11+ recommended). `python -m ...`:** on Windows the `streamlit`/`pytest` executables may not be on PATH.
- **Fallback:** `results/report.html` opens in any browser without installing anything.

---

## Project layout

```
config/default.toml     all parameters + scenario definitions (no magic numbers in code)
sera/config.py          config loading, validation, scenario merging
sera/environment.py     input: hourly greenhouse climate (temperature, humidity, CO2, PAR)
sera/growth.py          growth module: stress factors + logistic height increase
sera/structure.py       structural model: height -> continuous stage -> L-system geometry
sera/simulation.py      runs scenarios; hourly / daily / summary tables
sera/plotting.py        plots (shared by UI and report)
sera/report.py          CSV, PNG and HTML report export
app.py                  Streamlit UI
run_experiments.py      command-line experiment runner
tests/test_core.py      tests
```

The data flow is one-way: **climate → growth → structure**. The structure only reads the `plant_height` column.

---

## Scenarios (default: 60 days, seed 42)

| Scenario | Final height (cm) | vs baseline |
|---|---:|---:|
| Baseline (22 °C, 850 PAR) | 82.1 | — |
| Cool (16 °C) | 67.3 | −18.0 % |
| Hot (28 °C) | 65.6 | −20.2 % |
| Low light (425 PAR) | 77.5 | −5.6 % |
| High light (1100 PAR) | 83.7 | +2.0 % |
| Hot + low light | 62.6 | −23.7 % |

To add a scenario, append a `[[scenarios]]` block to `config/default.toml`. You can also try one without
saving it under "Custom scenario" in the UI.

---

## What changed compared with the original repo?

| | Original | This prototype |
|---|---|---|
| Height → structure | Hard thresholds: <20 cm → 1, <60 → 2, <120 → 3, else 4 iterations | Piecewise-linear **continuous stage** *s* (configurable) |
| Stage transitions | Sudden jump at each threshold (10 → 38 segments between 59 and 61 cm) | Newest generation drawn partially grown; no jumps |
| Drawing scale | Drawn height ≈ 20–37 % of simulated height, unitless | Top of the drawing = simulated height (cm) |
| Parameters | Scattered through the code | `config/default.toml` |
| Scenario comparison | None | 6 scenarios + custom, same seed |
| Stress analysis | Factors computed and discarded | Logged every hour, plotted and tabulated |
| Export | None | CSV + PNG + HTML report |

**How continuous development works.**
1. The L-system is expanded ⌈s⌉ times, and each symbol carries the generation (k) it was born in.
2. In a rule, the first copy of the left-hand symbol in the output is old tissue and keeps its generation; everything
   else is new tissue. For example, in `F → FF` the first F is the old stem and the second F is new elongation.
3. Segment length is multiplied by maturity: `m = clip(s − (k − 1), 0, 1)`.
4. The geometry is then scaled so that its top equals the simulated height.

---

## Known limitations (state them in the presentation)

- **A height model, not a physiological model.** No biomass, carbon balance, organ partitioning or nitrogen.
- **Weak light effect.** The multiplier is `0.6·f_I + 0.4`, so plants still grow at 40 % at night. Halving the
  light reduces height by only ~6 %. This assumption comes from the original model and can be changed with
  "Light weight w" in the UI (w = 1 → no growth at night).
- **One-way coupling.** The structure does not feed back on growth.
- **Synthetic climate.** Every day has the same cycle plus small noise.
- **Leaf colour** is only a visual indicator of the recent mean environmental multiplier.
- **Not validated.** No result has been compared against real plant measurements.

The next version (v2) replaces the height model with the reduced TOMGRO tomato model and the generic fractal
with a tomato L-system.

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
