"""
Mendeley "xylem" veri seti (Šalagovič ve ark. 2024, doi:10.17632/9hyv69sm82.1, CC BY 4.0) → model girdileri.

Sezonlar (Šalagovič ve ark. 2025, Tablo 3):
    2020  Hoogstraten   dikim 07.01.2020   3.33 gövde/m²   lamba yok
    2021  KU Leuven     dikim 24.06.2021   2.5  gövde/m²   06–22 lamba (< 250 W/m²)
    2022  KU Leuven     dikim 16.12.2021   2.5  gövde/m²   06–22 lamba; ayar değerleri +4 °C

Seçimler (gerekçeler: README "Data processing" ve tools/data_checks.py):
- Sıcaklık: 2020–2021 Priva merkez istasyonu; 2022 SHT41 sensörü (merkez istasyon dosyası yok). → saatlik.
- Işık: RMI günlük küresel radyasyon → saatlere dağıtım × τ × 0.43 × 4.57 (içerideki sensörler güvenilmez).
- 2021–2022 lambalar yayımlanmış kurala göre; lamba PAR'ı VARSAYIM (config [lamps]).
- CO₂ ölçülmedi → model ayar değerini (800 ppm) sabit kullanır.
Bitki ölçümleri:
- 2020: "düğüm (tahmin)" = 4 × en üst salkım + 10 (her kayıtta) → bağımsız değil; salkımı boş kayıtlar çıkarılır.
- 2021: düğüm = yaprak + salkım (sayım), ilk yaprak budamasına kadar geçerli.
- 2022: tarih yok, "Days after planting" var; gün 0 = ölçümlerin başladığı 07.01.2022 kabul edilir (VARSAYIM).
  Yeni segment işaretlemesi nedeniyle (DAP 47'de sayaçlar sıfırlanıyor) iki segmentte ARTIŞ olarak kullanılır:
  yeni düğüm = yeni yaprak + yeni çiçek salkımı (segment 1), gövde uzaması (segment 1 ve 2).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from sera.datasets.common import agg, build_climate_table, find_root, hourly_temperature, rmi_daily

SITE = {
    "2020": {"lat": 51.2214, "lon": 5.0272, "place": "Proefcentrum Hoogstraten (BE)"},
    "2021": {"lat": 50.8640, "lon": 4.6840, "place": "KU Leuven, Heverlee (BE)"},
    "2022": {"lat": 50.8640, "lon": 4.6840, "place": "KU Leuven, Heverlee (BE)"},
}
DAY0_2022 = pd.Timestamp("2022-01-07")   # "Days after planting" = 0 → ölçümlerin başladığı gün (VARSAYIM)


def root(raw_dir: str) -> Path:
    return find_root(raw_dir, ("Environment", "Plant"))


def temperature(r: Path, year: str):
    if year == "2022":
        s = pd.read_excel(r / "Environment" / "2022" / "S_2022.xlsx")
        return hourly_temperature(s, "Time", "T", "RH", "SHT41 sensor in the crop (no central-station file for 2022), "
                                                         "10 min → 1 h")
    c = pd.read_excel(r / "Environment" / year / f"Central_{year}.xlsx")
    return hourly_temperature(c, "Time", "T", "RH", "Priva central station above the canopy, 5 min → 1 h")


def radiation(r: Path, year: str) -> pd.Series:
    return rmi_daily(r / "Environment" / year / f"RMI_{year}.xlsx", f"RMI_{year}")


def climate(r: Path, season: Dict, cfg: Dict) -> Tuple[pd.DataFrame, Dict]:
    year = season["year"]
    T, q = temperature(r, year)
    df, qc = build_climate_table(T, radiation(r, year), season["climate_start"], season["climate_end"], SITE[year],
                                 cfg["light_model"], cfg["lamps"] if season.get("lamps") else None)
    q.update(qc)
    q["light_source"] = "RMI daily global radiation (station 6464), distributed by solar elevation"
    return df, q


def observations(r: Path, year: str) -> Tuple[pd.DataFrame, Dict]:
    return {"2020": _obs_2020, "2021": _obs_2021, "2022": _obs_2022}[year](r)


def _obs_2020(r: Path):
    g = pd.read_excel(r / "Plant" / "2020" / "Growth_2020.xlsx")
    g["Date"] = pd.to_datetime(g["Date"])
    node_col = "Initialized number of nodes (estimate)"
    derived = bool(((g[node_col] - 4 * g["Highest truss"]).dropna() == 10).all())
    n_bad = int((g["Highest truss"].isna() & g[node_col].notna()).sum())
    g.loc[g["Highest truss"].isna(), node_col] = np.nan
    lai = pd.read_excel(r / "Plant" / "2020" / "LAI_2020.xlsx")
    lai["Date"] = pd.to_datetime(lai["Date"])
    obs = pd.concat([agg(g, node_col, "nodes"), agg(g, "Total stem length", "stem_cm"),
                     agg(g, "Highest truss", "trusses"), agg(lai, "LAI", "lai")], ignore_index=True)
    nodes = obs[obs["variable"] == "nodes"].sort_values("date")
    q = {"plants": int(g["Plant ID"].nunique() * g["Zone"].nunique()), "zones": int(g["Zone"].nunique()),
         "node_count_definition": "cumulative nodes on the main stem incl. pruned ones (Šalagovič et al. 2025)",
         "node_estimate_derived_from_trusses": derived,
         "node_estimate_formula": "nodes = 4 × highest truss + 10 in every record" if derived else "not derived",
         "node_records_removed": n_bad,
         "node_mean_decreases_on": nodes.loc[nodes["mean"].diff() < 0, "date"].dt.strftime("%Y-%m-%d").tolist(),
         "lai_method": "LAI-2200C canopy analyser, 10 locations per plot",
         "lai_dates": int(obs.loc[obs["variable"] == "lai", "date"].nunique())}
    return obs, q


def _obs_2021(r: Path):
    g = pd.read_excel(r / "Plant" / "2021" / "PlantGrowth_2021.xlsx")
    g["Date"] = pd.to_datetime(g["Date"])
    g["nodes"] = g["Leaves"] + g["Trusses"]
    leaves = g.groupby("Date")["Leaves"].mean()
    first_drop = leaves.index[np.r_[False, np.diff(leaves.to_numpy()) < 0]]
    valid_until = leaves.index[leaves.index < first_drop[0]].max() if len(first_drop) else leaves.index.max()
    obs = pd.concat([agg(g[g["Date"] <= valid_until], "nodes", "nodes"), agg(g, "Stem length", "stem_cm"),
                     agg(g, "Trusses", "trusses")], ignore_index=True)
    q = {"plants": int(g["Plant"].nunique()),
         "node_count_definition": "leaves + trusses on the plant; valid only until the first leaf pruning",
         "nodes_valid_until": valid_until.strftime("%Y-%m-%d"),
         "days_after_planting_note": "file column starts at 43 on 2021-07-02 although transplanting was "
                                     "2021-06-24 (Šalagovič et al. 2025, Table 3); dates are used, not this column"}
    return obs, q


def _obs_2022(r: Path):
    g = pd.read_excel(r / "Plant" / "2022" / "Growth_2022.xlsx")
    g["Date"] = DAY0_2022 + pd.to_timedelta(g["Days after planting"], unit="D")
    for c in ("Leaves", "Flowers", "New leaves", "New flowers", "New stem"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    days = sorted(g["Days after planting"].unique())
    # segment 2: sayaçların sıfırlandığı ilk gün (yeni yaprak sayısı öncekinden küçük)
    m = g.groupby("Days after planting")["New stem"].mean()
    reset = [d for i, d in enumerate(days) if i > 0 and m[d] < m[days[i - 1]]]
    seg2 = reset[0] if reset else None
    g["segment"] = np.where((seg2 is not None) & (g["Days after planting"] >= (seg2 or 1e9)), 2, 1)
    g["new_nodes"] = g["New leaves"] + g["New flowers"]
    rows = []
    for seg, gs in g.groupby("segment"):
        ref_day = gs["Days after planting"].min()
        ref_date = DAY0_2022 + pd.Timedelta(days=int(ref_day))
        base = gs[gs["Days after planting"] == ref_day].set_index("Plant")
        gs = gs.copy()
        gs["stem_inc"] = gs["New stem"] - gs["Plant"].map(base["New stem"])
        gs["nodes_inc"] = gs["new_nodes"] - gs["Plant"].map(base["new_nodes"])
        later = gs[gs["Days after planting"] > ref_day]
        for col, var in (("stem_inc", "stem_inc_cm"), ("nodes_inc", "nodes_inc")):
            a = agg(later.dropna(subset=[col]), col, var)
            a["ref_date"] = ref_date
            a["segment"] = int(seg)
            rows.append(a)
    start = g[g["Days after planting"] == 0]
    init = pd.DataFrame([{"date": DAY0_2022, "variable": "nodes_init",
                          "mean": float((start["Leaves"] + start["Flowers"]).mean()),
                          "sd": float((start["Leaves"] + start["Flowers"]).std()), "n": int(len(start))}])
    obs = pd.concat(rows + [init], ignore_index=True)
    q = {"plants": int(g["Plant"].nunique()), "day0_assumption": f"Days after planting 0 = {DAY0_2022.date()} "
         "(start of measurements, Šalagovič et al. 2025 Table 3)",
         "segment_2_starts_day": int(seg2) if seg2 is not None else None,
         "variables": "increments since the first day of each marked segment: new nodes = new leaves + new "
                      "flowering trusses; stem elongation",
         "initial_nodes": round(float((start["Leaves"] + start["Flowers"]).mean()), 2),
         "note": "no absolute stem length or dates in the file; 'New leaves' missing after the second segment's "
                 "first day, so node increments exist for segment 1 only"}
    return obs, q
