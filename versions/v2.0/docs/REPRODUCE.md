# Reproducing Greenhouse Prototype v2.0 (historical, Turkish UI)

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
python -m pytest -q                       # 61 tests
python run_experiments.py                 # results/: CSV, PNG, rapor_v2.html (Turkish)
python validation/gainesville_1994.py
```

## 4. Expected results

| Item | Expected |
|---|---|
| Tests | 61 passed |
| Baseline (120 days): N, W, Wm | 54.00, 1066.02, 427.77 g m⁻² (differs from v2.1 because of the problems fixed there) |

If a number differs, first compare `python --version` and the library versions with `requirements-lock.txt`.
