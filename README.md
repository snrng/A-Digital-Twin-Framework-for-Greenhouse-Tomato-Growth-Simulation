# Greenhouse tomato growth with an L-system plant structure — bachelor thesis project

Ayşe Sena Ürünoğlu — Istanbul Technical University, Control and Automation Engineering (KON4902E).

Reduced TOMGRO (Jones, Kenig & Vallejos 1999) computes tomato development and growth from hourly climate; a table
L-system turns the model state into an explicit plant (internodes, leaves, trusses). From v3.0 on, the model is
calibrated and tested on five measured greenhouse seasons from two Mendeley datasets (Šalagovič et al. 2024).

## Current version: **v3.2** → [`versions/v3.2/`](versions/v3.2/)

In progress: **v4.0** → [`versions/v4.0/`](versions/v4.0/) (growth → 3D geometry → MuJoCo; see `versions/v4.0/docs/V4_BLOCK1.md` and `V4_BLOCK2_3.md`).

```bash
cd greenhouse_thesis/versions/v3.2
python -m pip install -r requirements.txt pytest
python run_all.py                    # every step of this version; then:
python -m streamlit run app.py       # user interface
```

Work always happens in the newest version folder. When a new version starts, the newest folder is copied to the
next version number (for example `versions/v3.2` → `versions/v4.0`) and work continues there; the older folder is not
changed again.

## All versions

Every folder is a complete, runnable copy with its own README, CHANGELOG, `docs/`, `run_all.py` and tests.
To look at an old version, run the same commands inside its folder.

| Version | What it added | Tests |
|---|---|---:|
| [v1.0](versions/v1.0/) | original repository made reproducible; height model; continuous L-system stage | 22 |
| [v2.0](versions/v2.0/) | reduced TOMGRO + tomato L-system (Turkish UI, before the external review; superseded) | 61 |
| [v2.1](versions/v2.1/) | fixes after the external review: real rewriting rules, truss rule, night PAR, no hidden guards | 70 |
| [v2.2](versions/v2.2/) | measured-climate input, day period, run id and manifest | 92 |
| [v3.0](versions/v3.0/) | data layer for five seasons; calibration on Hoogstraten 2020; test on KU Leuven 2021 | 112 |
| [v3.1](versions/v3.1/) | model options selected on 2021; final test on Leuven 2022 and Hoogstraten 2018/2019 | 123 |
| [v3.2](versions/v3.2/) | review fixes: data processing, 2022 exploratory, truss typing errors, rate metrics, provenance ([changes](versions/v3.2/docs/CHANGES_v3.2.md)) | 138 |
| **[v4.0](versions/v4.0/)** (in progress) | model snapshot → organ list; 3D geometry, preview and static MuJoCo scene; I-22 fixed | 152 |

History: [`CHANGELOG.md`](CHANGELOG.md). Main result so far (v3.2): the 2020 calibration transfers to other years in
the same greenhouse (stem-length RMSE 48 → 11 cm and 57 → 13 cm; trusses 0.5–0.9; re-evaluated, not blind), but the
week-to-week growth rates are not predicted. Transfer to the Leuven greenhouse is an open hypothesis (2021 only).

## Known issues

A review of all versions (22 Oct 2026) is in [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md): 21 items, none deleted. v3.2 resolves most of them; the status column says which are still open (I-08, I-10, I-15, I-16) and which v3.2 decisions need approval (I-21, selection). Found during v4.0: **I-22** (leaf list collapsed to one leaf after LAImax) — resolved in v4.0; **I-23** (the youngest, top leaves are the largest because leaves do not grow with age) — open, planned for the final project.

## Folders

```
greenhouse_thesis/
├── README.md        this file
├── CHANGELOG.md     history of all versions
├── KNOWN_ISSUES.md  review of all versions: what must be fixed or improved next
├── raw_data/        raw Mendeley data, shared by all versions (not in the zip; see raw_data/README.md)
└── versions/
    ├── v1.0/ … v3.1/   earlier versions (frozen)
    └── v3.2/           current version
```
