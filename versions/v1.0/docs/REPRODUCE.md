# Reproducing Greenhouse Prototype v1.0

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
python -m pytest -q                  # 22 tests
python run_experiments.py            # results/: CSV, PNG, report.html
python -m streamlit run app.py       # interactive UI
```

## 4. Expected results

| Item | Expected |
|---|---|
| Tests | 22 passed |
| Baseline final height (60 days) | 82.11 cm |
| Cool / Hot / Low light vs baseline | −18.00 % / −20.16 % / −5.59 % |
| Same numbers as the original repository | yes (regression tests) |

If a number differs, first compare `python --version` and the library versions with `requirements-lock.txt`.
