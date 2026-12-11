# Reproducing Greenhouse Prototype v2.2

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
python -m pytest -q                                              # 92 tests
python run_experiments.py                                        # results/v2.2_<run id>/
python run_experiments.py --scenarios baseline cool hot low_light co2_400
python run_experiments.py --climate examples/climate_example.csv
python run_experiments.py --config results/v2.2_<run id>/config_used.toml   # reproduce a run
```

## 4. Expected results

| Item | Expected |
|---|---|
| Tests | 92 passed |
| Run id, all 8 scenarios | 95127d4577 |
| Run id, `--scenarios baseline cool hot low_light co2_400` (= UI default) | 9035469682 |
| Run id, `--climate examples/climate_example.csv` | 0596bc5c41 |
| Baseline results | identical to v2.1 (N 54.00, W 1045.16, Wm 344.98) |
| Example climate (30 days): N, W, height, trusses | 18.0, 51.94 g m⁻², 117.7 cm, 3 |

If a number differs, first compare `python --version` and the library versions with `requirements-lock.txt`.
