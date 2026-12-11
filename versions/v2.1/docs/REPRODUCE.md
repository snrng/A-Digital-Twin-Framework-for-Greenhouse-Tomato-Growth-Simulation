# Reproducing Greenhouse Prototype v2.1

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
python -m pytest -q                       # 70 tests
python run_experiments.py                 # results/: CSV, PNG, report_v2.html
python validation/gainesville_1994.py     # consistency check (not validation)
python -m streamlit run app.py
```

## 4. Expected results

| Item | Expected |
|---|---|
| Tests | 70 passed |
| Baseline (120 days): N, LAI, W, Wm | 54.00, 4.00, 1045.16, 344.98 g m⁻² |
| Baseline fresh yield, height, trusses | 6.27 kg m⁻², 405.6 cm, 12 |
| Gainesville cool treatment vs paper's simulation | within ±10 % (LAI −3 %, W +6 %, Wf +3 %, Wm −9 %) |

If a number differs, first compare `python --version` and the library versions with `requirements-lock.txt`.
