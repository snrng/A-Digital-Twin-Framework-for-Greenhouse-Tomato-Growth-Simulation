# Reproducing Greenhouse Prototype v3.0

## 1. Environment (once)

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1      macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install notebook        # optional: to open notebooks/ in Jupyter (or use VS Code)
python -m pip freeze > requirements-lock.txt   # record the exact versions you used
```

On Windows, always start tools with `python -m …` (the `streamlit`/`pytest` executables may not be on PATH).
The versions this snapshot was tested with are listed in `results/…/manifest.json` (v2.2 and later) or can be
recorded with the last command above.

## 2. Everything in one command

```bash
python run_all.py --list   # shows the steps
python run_all.py
```

## 3. Step by step

```bash
python tools/download_data.py            # raw Mendeley data → raw_data/ (shared) (or download by hand; --verify)
python tools/build_data.py               # data/processed/ (already included; rebuild to check)
python tools/data_checks.py              # results/data_checks/: evidence for the data decisions
python tools/calibrate.py                # config/calibrated.toml (already included; ~20 s)
python run_experiments.py --evaluate     # results/v3.0_evaluation/
python -m pytest -q                      # 112 tests
python -m streamlit run app.py           # first tab: Evaluation (measured data)
```

## 4. Expected results

| Item | Expected |
|---|---|
| Tests | 112 passed |
| Raw data verification | xylem 56/56, hoog 95/95 files |
| Calibrated parameters | Nm 0.6681, δ 0.08853, LAImax 4.992, ℓmax 7.360, a50 74.79, n1 13 |
| 2020 (calibration), calibrated | NSE nodes 0.997, stem 0.999, trusses 0.996, LAI 0.321 |
| 2021 (independent test), calibrated | stem RMSE 15.57 cm (bias −14.21), nodes RMSE 3.21 (bias +2.59), trusses RMSE 1.12 (bias +0.93) |
| 2021, default parameters | stem RMSE 28.08 cm, nodes RMSE 1.31, trusses RMSE 1.57 |
| Held-out seasons | xylem2022, hoog2018, hoog2019 built but not run |

If a number differs, first compare `python --version` and the library versions with `requirements-lock.txt`.
