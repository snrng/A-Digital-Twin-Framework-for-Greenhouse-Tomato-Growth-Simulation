"""
Bütün sezonların model girdilerini ham veri klasörlerinden üretir (data/processed/).

    climate_<sezon>.csv   saatlik iklim (v2.2 CSV biçimi + solar_par / lamp_par)
    obs_<sezon>.csv       ölçümler: date, variable, mean, sd, n (+ ref_date, segment: artış değişkenleri için)
    quality.json          her sezon için veri kalite raporu ve varsayımlar
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import pandas as pd

from sera.datasets import hoog, xylem
from sera.datasets.common import monthly_climatology


def build_all(cfg: Dict, xylem_raw: str, hoog_raw: str, out_dir: str) -> Dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    xr = xylem.root(xylem_raw)
    hr = hoog.root(hoog_raw) if hoog_raw else None
    report: Dict = {"sources": {
        "xylem": "Šalagovič et al. (2024) Mendeley Data doi:10.17632/9hyv69sm82.1, CC BY 4.0",
        "hoog": "Šalagovič et al. (2024) Mendeley Data doi:10.17632/tkbkzdt5nr.2 (licence not stated)"}}
    clim_rad = monthly_climatology([xylem.radiation(xr, y) for y in ("2020", "2021", "2022")])
    report["radiation_climatology_MJ_m2_d"] = {int(m): round(v / 1e6, 2) for m, v in clim_rad.items()}
    for key, s in cfg["seasons"].items():
        if s["dataset"] == "xylem":
            clim, qc = xylem.climate(xr, s, cfg)
            obs, qo = xylem.observations(xr, s["year"])
        elif hr is not None:
            clim, qc = hoog.climate(hr, s, cfg, clim_rad)
            obs, qo = hoog.observations(hr, s["year"], s["start_date"])
        else:
            continue
        clim.to_csv(out / Path(s["climate_file"]).name, index=False)
        o = obs.copy()
        o["date"] = pd.to_datetime(o["date"]).dt.strftime("%Y-%m-%d")
        if "ref_date" in o:
            o["ref_date"] = pd.to_datetime(o["ref_date"]).dt.strftime("%Y-%m-%d")
        o.to_csv(out / Path(s["obs_file"]).name, index=False)
        report[key] = {"role": s["role"], "climate": qc, "observations": qo}
    (out / "quality.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return report
