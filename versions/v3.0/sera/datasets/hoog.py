"""
Mendeley "Hoog" veri seti (Šalagovič ve ark. 2024, Frontiers in Horticulture 3:1425285;
doi:10.17632/tkbkzdt5nr.2; sayfada lisans belirtilmemiş → ham veri yeniden dağıtılmaz) → model girdileri.

Sezonlar (Frontiers makalesi, Tablo 1; Proefcentrum Hoogstraten, 3.33 gövde/m², cv. Merlice/Maxifort):
    2018  bölme A   dikim 02.01.2018   tepe alma 10.09.2018
    2019  bölme B   dikim 18.12.2018   tepe alma 07.08.2019

Seçimler:
- Sıcaklık: Priva merkez istasyonu (CENTRAL.xlsx), 5 dk → saatlik. 2018 kaydı 26.04.2018'de başlar →
  2018 sezonu o tarihten sonraki ilk ölçüm gününden başlatılır.
- Işık: bu yıllar için dış istasyon (RMI) verisi veri setlerinde YOK. Bu sezonlar yalnız gelişim (gövde boyu,
  salkım) testi içindir; bu değişkenler modelde ışığa bağlı değildir. Işık girdisi, xylem veri setindeki RMI
  yıllarından (2020–2022) hesaplanan AYLIK İKLİMSEL ORTALAMADIR → biyokütle/verim çıktıları anlamsızdır.
- Bitki: yalnız ana gövdeler ("main"). Bitki kimliği = Sıra + Sütun + Bitki No (Bitki No tek başına benzersiz değil).
  Gövde boyu = "Stem growth" artışlarının birikimli toplamı (ilk ölçüm tam boydur); bir artış eksikse o bitki
  o tarihten sonra çıkarılır. Başlangıç düğüm sayısı = 4 × en üst salkım + 10 (2020 dosyasındaki dönüşüm; VARSAYIM).
- Verim: salkım taze ağırlıkları (kg) → gövde başına birikimli → tüm gövdelerin ortalaması × 3.33 gövde/m².
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from sera.datasets.common import (agg, build_climate_table, climatology_daily, find_root, hourly_temperature)

SITE = {"lat": 51.2214, "lon": 5.0272, "place": "Proefcentrum Hoogstraten (BE)"}
YIELD_COLS = {"2018": {"x": "Row", "y": "Column", "plant": "Plant ID", "branch": "Branch",
                       "w": "Truss Weight [kg]", "truss": "Truss number"},
              "2019": {"x": "X", "y": "Y", "plant": "Plant", "branch": "Branch", "w": "Truss Weight",
                       "truss": "Truss"}}
STEM_DENSITY = 3.33


def root(raw_dir: str) -> Path:
    return find_root(raw_dir, ("Environment", "PlantData"))


def temperature(r: Path, year: str):
    c = pd.read_excel(r / "Environment" / "T&RH" / year / "CENTRAL.xlsx")
    tcol = "Timestep" if "Timestep" in c.columns else "TimeStep"
    return hourly_temperature(c, tcol, "Temperature", "RelativeHumidity",
                              "Priva central station above the canopy, 5 min → 1 h")


def climate(r: Path, season: Dict, cfg: Dict, rad_climatology: pd.Series) -> Tuple[pd.DataFrame, Dict]:
    T, q = temperature(r, season["year"])
    daily = climatology_daily(rad_climatology, season["climate_start"], season["climate_end"])
    df, qc = build_climate_table(T, daily, season["climate_start"], season["climate_end"], SITE, cfg["light_model"])
    q.update(qc)
    q["light_source"] = ("monthly radiation CLIMATOLOGY from RMI 2020–2022 (no outside radiation for this year) — "
                         "structure-only season; biomass and yield outputs are not meaningful")
    return df, q


def _growth(r: Path, year: str) -> Tuple[pd.DataFrame, Dict]:
    g = pd.read_excel(r / "PlantData" / f"Growth_{year}.xlsx")
    n_in = len(g)
    g["Date"] = pd.to_datetime(g["Date"], errors="coerce")
    bad_dates = int(g["Date"].isna().sum())
    g = g[g["Date"].notna() & (g["Branch"] == "main")].copy()
    for c in ("Stem growth", "Highest truss"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    key = ["Row", "Column", "Plant ID"]
    g = g.sort_values(key + ["Date"])
    # birikimli boy; ilk eksik artıştan sonra o bitkinin boyu bilinmez
    g["stem_cm"] = g.groupby(key)["Stem growth"].cumsum()
    broken = g["Stem growth"].isna().groupby([g[k] for k in key]).cummax()
    g.loc[broken.to_numpy(), "stem_cm"] = np.nan
    obs = pd.concat([agg(g, "stem_cm", "stem_cm"), agg(g, "Highest truss", "trusses")], ignore_index=True)
    q = {"rows_in": n_in, "rows_with_invalid_date": bad_dates, "main_stems": int(g.groupby(key).ngroups),
         "plant_key": "Row + Column + Plant ID (Plant ID alone is not unique)",
         "stem_length": "cumulative sum of 'Stem growth' (first record = full length); stopped at the first gap",
         "dates": int(g["Date"].nunique())}
    return obs, q


def _yield(r: Path, year: str) -> Tuple[pd.DataFrame, Dict]:
    c = YIELD_COLS[year]
    y = pd.read_excel(r / "PlantData" / f"Yield_{year}.xlsx")
    y["Date"] = pd.to_datetime(y["Date"], errors="coerce")
    bad = int((y["Date"].isna() | (y["Date"].dt.year < 2000)).sum())
    y = y[y["Date"].notna() & (y["Date"].dt.year >= 2000)].copy()
    y[c["w"]] = pd.to_numeric(y[c["w"]], errors="coerce")
    stem = [c["x"], c["y"], c["plant"], c["branch"]]
    n_stems = y.groupby(stem).ngroups
    per_day = y.groupby(["Date"] + stem)[c["w"]].sum().unstack(stem).fillna(0.0).sort_index()
    cum = per_day.cumsum()
    yield_m2 = cum.mean(axis=1) * STEM_DENSITY
    sd_m2 = cum.std(axis=1) * STEM_DENSITY
    obs = pd.DataFrame({"date": yield_m2.index, "variable": "yield_fresh_kg_m2", "mean": yield_m2.to_numpy(),
                        "sd": sd_m2.to_numpy(), "n": n_stems})
    per_stem = cum.iloc[-1]
    q = {"harvest_rows": int(len(y)), "rows_with_invalid_date": bad, "stems": int(n_stems),
         "stem_key": " + ".join(stem), "branches": {str(k): int(v) for k, v in y[c["branch"]].value_counts().items()},
         "season_total_kg_per_stem": {k: round(float(v), 2) for k, v in per_stem.describe().items()},
         "season_total_kg_m2": round(float(yield_m2.iloc[-1]), 2),
         "method": "cumulative truss fresh weight per stem, mean over all stems × 3.33 stems/m²"}
    return obs, q


def observations(r: Path, year: str, start_date: str) -> Tuple[pd.DataFrame, Dict]:
    obs_g, qg = _growth(r, year)
    obs_y, qy = _yield(r, year)
    tr = obs_g[(obs_g["variable"] == "trusses") & (obs_g["date"] == pd.Timestamp(start_date))]
    rows = [obs_g, obs_y]
    if len(tr):
        rows.append(pd.DataFrame([{"date": pd.Timestamp(start_date), "variable": "nodes_init",
                                   "mean": 4 * float(tr["mean"].iloc[0]) + 10, "sd": 4 * float(tr["sd"].iloc[0]),
                                   "n": int(tr["n"].iloc[0])}]))
    return pd.concat(rows, ignore_index=True), {"growth": qg, "yield": qy,
                                                "initial_nodes": "4 × highest truss + 10 (assumption, see 2020 file)"}
