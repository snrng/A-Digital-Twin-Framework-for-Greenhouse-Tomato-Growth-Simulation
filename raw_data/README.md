# Raw data (shared by all versions; not included in the zip)

Put the two Mendeley datasets here, unzipped:

- `raw_data/xylem/` — Šalagovič et al. (2024), *Model prediction of xylem water potential in growing tomato plant
  under heterogeneous growing conditions dataset*, doi:10.17632/9hyv69sm82.1 (CC BY 4.0)
- `raw_data/hoog/` — Šalagovič et al. (2024), *Microclimate monitoring in commercial tomato greenhouse production
  and its effect on plant growth, yield and fruit quality*, doi:10.17632/tkbkzdt5nr.2 (licence not stated)

From the current version's folder:

```bash
python tools/download_data.py            # download + verify
python tools/download_data.py --verify   # only verify files you placed here by hand
```

Verification compares every file with `data/raw_manifest.json` of the version (SHA-256 of all 151 files). The data are needed only
to rebuild `data/processed/`, to run `tools/data_checks.py` and the raw-data notebook; the model and the evaluation
run without them. Downloaded once, they are used by every version (v3.0 and later).
