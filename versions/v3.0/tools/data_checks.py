"""
Veri kararlarının gerekçesini yeniden üreten kontroller (v3).

    python tools/data_checks.py            # varsayılan: ortak ham veri klasörü (sera/paths.py)
    python tools/data_checks.py --xylem "<xylem klasörü>" --hoog "<Hoog klasörü>"

Çıktı: results/data_checks/  →  data_checks.md (rapor), data_checks.json (sayılar), figures/*.png

Her bölüm README'deki bir kararı destekler:
  1. Sera içi ışık sensörleri güvenilir mi?           → ışık RMI'dan türetildi
  2. RMI günlük kaydı hangi güne ait?                  → (d+1) 00:00 kaydı = d günü
  3. Gece/lamba ışığı var mı?                          → Hoogstraten aydınlatmasız, Leuven 06–22 lambalı
  4. 2020 düğüm sayısı nasıl elde edilmiş?             → 4 × en üst salkım + 10 (bağımsız değil)
  5. 2021 düğüm sayısı ne zamana kadar geçerli?        → ilk yaprak budamasına kadar
  6. Sıcaklık kayıtları: boşluklar ve saat düzeni      → saatlik ortalama, ≤ 6 saat doldurma, UTC+1
  7. Verim verisinde bitki nasıl tanımlanır?           → Sıra + Sütun + Bitki + Gövde (Bitki No tek başına değil)
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from sera.datasets import hoog as hoog_ds  # noqa: E402
from sera.paths import raw_root  # noqa: E402
from sera.datasets import xylem as xylem_ds  # noqa: E402

warnings.filterwarnings("ignore")


def rmi_daily(x: Path, year: str) -> pd.Series:
    return xylem_ds.radiation(x, year)


def _daily_light(series: pd.Series, step_s: float = None) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce").dropna().sort_index()
    dt = step_s or s.index.to_series().diff().dt.total_seconds().median()
    return (s * dt).resample("D").sum(), s.resample("D").count(), dt


def _corr_with_rmi(daily: pd.Series, count: pd.Series, rmi: pd.Series, min_frac: float = 0.9):
    m = pd.concat([daily.rename("in"), count.rename("n"), rmi.rename("rmi")], axis=1).dropna()
    m = m[m["n"] >= min_frac * m["n"].max()]
    if len(m) < 10:
        return None
    return {"days": int(len(m)), "r": round(float(np.corrcoef(m["in"], m["rmi"])[0, 1]), 3)}


def check_inside_light(x: Path, h: Path, out: dict):
    """1–2: içerideki sensörlerin günlük toplamı ↔ RMI günlük radyasyonu (iki hizalama)."""
    res = {}
    rmi20 = rmi_daily(x, "2020")
    rmi20_same = rmi20.copy()
    rmi20_same.index = rmi20_same.index + pd.Timedelta(days=1)      # 00:00 kaydını aynı güne yazmak
    for f in ("GROW1", "GROW2"):
        g = pd.read_excel(h / "Environment" / "PAR" / "2020" / f"{f}.xlsx")
        g.index = pd.to_datetime(g["Date"])
        g = g.sort_index()["2020-01-01":"2020-11-01"]
        d, n, _ = _daily_light(g["Top"])
        res[f"2020 {f} Top"] = {"max_value": float(g["Top"].max()),
                                "rmi_next_day_rule": _corr_with_rmi(d, n, rmi20),
                                "rmi_same_day_rule": _corr_with_rmi(d, n, rmi20_same)}
    rmi21 = rmi_daily(x, "2021")
    rmi21_same = rmi21.copy()
    rmi21_same.index = rmi21_same.index + pd.Timedelta(days=1)
    l21 = pd.read_excel(x / "Environment" / "2021" / "Light_2021.xlsx")
    l21.index = pd.to_datetime(l21["Time"], errors="coerce")
    l21 = l21[l21.index.notna()].sort_index()
    for c in ("TotalIradiation_top", "PAR_top", "PAR_bottom"):
        d, n, _ = _daily_light(l21[c])
        s = pd.to_numeric(l21[c], errors="coerce")
        res[f"2021 {c}"] = {"max_value": float(s.max()),
                            "median_at_13h": float(s[s.index.hour == 13].median()),
                            "rmi_next_day_rule": _corr_with_rmi(d, n, rmi21),
                            "rmi_same_day_rule": _corr_with_rmi(d, n, rmi21_same)}
    out["1_2_inside_light_vs_rmi"] = res


def check_night_light(x: Path, h: Path, out: dict, figdir: Path):
    """3: saat başına 95. yüzdelik ışık (gece ve lamba penceresi)."""
    prof = {}
    p = pd.read_excel(h / "Environment" / "PAR" / "2019" / "PAR1.xlsx")
    p.index = pd.to_datetime(p["Timestamp"], errors="coerce")
    s = pd.to_numeric(p["Bottom"], errors="coerce")["2018-12-20":"2019-02-28"]
    prof["Hoogstraten winter 2018/19 — PAR bottom (µmol/m²/s)"] = s.groupby(s.index.hour).quantile(0.95)
    l21 = pd.read_excel(x / "Environment" / "2021" / "Light_2021.xlsx")
    l21.index = pd.to_datetime(l21["Time"], errors="coerce")
    s = pd.to_numeric(l21["PAR_top"], errors="coerce")
    prof["Leuven Jul–Sep 2021 — PAR_top (file units)"] = s.groupby(s.index.hour).quantile(0.95)
    l22 = pd.read_excel(x / "Environment" / "2022" / "Light_2022.xlsx")
    l22.index = pd.to_datetime(l22["Time"])
    prof["Leuven Feb–May 2022 — G (W/m²)"] = l22["G"].groupby(l22.index.hour).quantile(0.95)
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, (k, v) in zip(axs, prof.items()):
        ax.bar(v.index, v.to_numpy(), color="#2a78d6")
        ax.axvspan(5.5, 21.5, color="#fff3c4", alpha=0.5, zorder=0)
        ax.set_title(k, fontsize=9, loc="left")
        ax.set_xlabel("Hour of day")
    axs[0].set_ylabel("95th percentile")
    fig.suptitle("Night and lamp-window light (shaded = 06:00–22:00 lamp window of the Leuven greenhouse)",
                 x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(figdir / "night_light_profiles.png", dpi=110)
    plt.close(fig)
    out["3_night_light_p95_by_hour"] = {k: {int(hh): round(float(vv), 1) for hh, vv in v.items()}
                                        for k, v in prof.items()}


def check_nodes(x: Path, out: dict):
    """4–5: 2020 düğüm tahmininin kaynağı; 2021 düğüm sayısının geçerlilik süresi."""
    g = pd.read_excel(x / "Plant" / "2020" / "Growth_2020.xlsx")
    col = "Initialized number of nodes (estimate)"
    diff = (g[col] - 4 * g["Highest truss"]).dropna()
    bad = g[g["Highest truss"].isna() & g[col].notna()]
    out["4_nodes_2020"] = {"records": int(len(diff)), "value_counts_of_nodes_minus_4x_truss":
                           {str(k): int(v) for k, v in diff.value_counts().items()},
                           "records_with_missing_truss_but_node_value":
                           bad[["Date", "Zone", "Plant ID", col]].astype(str).to_dict("records")}
    g21 = pd.read_excel(x / "Plant" / "2021" / "PlantGrowth_2021.xlsx")
    leaves = g21.groupby("Date")["Leaves"].mean()
    out["5_leaves_2021_mean_by_date"] = {str(k.date()): round(float(v), 2) for k, v in leaves.items()}


def check_temperature(x: Path, out: dict):
    """6: sıcaklık kayıtlarında boşluklar ve yaz saati."""
    res = {}
    for y in ("2020", "2021"):
        c = pd.read_excel(x / "Environment" / y / f"Central_{y}.xlsx")
        t = pd.to_datetime(c["Time"])
        hh = c.set_index(t)["T"].resample("h").mean()
        miss = hh.isna().to_numpy()
        runs, cur = [], 0
        for m in miss:
            cur = cur + 1 if m else 0
            runs.append(cur)
        res[y] = {"start": str(t.min()), "end": str(t.max()), "hours_missing": int(miss.sum()),
                  "longest_gap_h": int(max(runs) if runs else 0), "duplicate_timestamps": int(t.duplicated().sum())}
    out["6_temperature"] = res


def check_yield(h: Path, out: dict):
    """7: Hoog verimi — 'Plant ID' tek başına benzersiz mi? Gövde başına sezon toplamı makul mü?"""
    y = pd.read_excel(h / "PlantData" / "Yield_2018.xlsx")
    y["Date"] = pd.to_datetime(y["Date"], errors="coerce")
    w = "Truss Weight [kg]"
    by_id = y[y["Branch"] == "main"].groupby("Plant ID")[w].sum()
    key = ["Row", "Column", "Plant ID", "Branch"]
    by_stem = y.groupby(key)[w].sum()
    out["7_yield_2018"] = {
        "rows": int(len(y)), "rows_with_year_before_2000": int((y["Date"].dt.year < 2000).sum()),
        "distinct_plant_id_values": int(y["Plant ID"].nunique()),
        "distinct_stems_row_column_plant_branch": int(by_stem.size),
        "WRONG_grouping_by_plant_id_only_kg": {k: round(float(v), 1) for k, v in by_id.describe().items()},
        "correct_kg_per_stem_and_season": {k: round(float(v), 1) for k, v in by_stem.describe().items()},
        "note": "Plant ID repeats in every row/column, so grouping by it alone sums many plants (≈ 75 kg). "
                "Grouping by row + column + plant + branch gives 13 kg per stem on average (up to 24 kg), "
                "which is plausible for a commercial high-wire crop."}


def report_md(out: dict) -> str:
    L = ["# Data checks (v3)", "", "Generated by `tools/data_checks.py`. Numbers in `data_checks.json`.", ""]
    L += ["## 1–2. Inside light sensors vs outside (RMI) daily radiation", "",
          "| Sensor | Max value | r (RMI next-day rule) | r (same-day rule) |", "|---|---:|---:|---:|"]
    for k, v in out["1_2_inside_light_vs_rmi"].items():
        a, b = v["rmi_next_day_rule"], v["rmi_same_day_rule"]
        L.append(f"| {k} | {v['max_value']:.0f} | {a['r'] if a else '—'} | {b['r'] if b else '—'} |")
    L += ["", "A reliable sensor at the top of the canopy would correlate above about 0.9 with outside radiation.",
          "The next-day rule (the RMI value at 00:00 of day d+1 is the total of day d) gives the higher r.", ""]
    L += ["## 3. Night and lamp-window light", "", "![night light](figures/night_light_profiles.png)", "",
          "Hoogstraten winter: light only between about 08:00 and 17:00 → no lamps. Leuven 2022: a constant level "
          "until 22:00 → lamps (as stated by Šalagovič et al. 2025).", ""]
    n4 = out["4_nodes_2020"]
    L += ["## 4. 2020 node numbers", "", f"nodes − 4 × highest truss over {n4['records']} records: "
          f"{n4['value_counts_of_nodes_minus_4x_truss']} → the node column is derived from the truss column.",
          f"Records with a missing truss but a node value (removed): {len(n4['records_with_missing_truss_but_node_value'])}.",
          ""]
    L += ["## 5. 2021 leaves per plant (mean)", "", ", ".join(f"{k}: {v}" for k, v in
                                                          out["5_leaves_2021_mean_by_date"].items()),
          "", "The first decrease marks the first leaf pruning; leaves + trusses is a valid node count only before it.",
          ""]
    L += ["## 6. Temperature records", ""] + [f"- {y}: {v}" for y, v in out["6_temperature"].items()] + [""]
    y7 = out["7_yield_2018"]
    L += ["## 7. Yield 2018 (Hoog): how to identify a stem", "",
          f"- Distinct 'Plant ID' values: {y7['distinct_plant_id_values']}; distinct stems (row + column + plant + "
          f"branch): {y7['distinct_stems_row_column_plant_branch']}.",
          f"- Wrong grouping (Plant ID only), kg per 'plant': mean {y7['WRONG_grouping_by_plant_id_only_kg']['mean']}.",
          f"- Correct grouping, kg per stem and season: mean {y7['correct_kg_per_stem_and_season']['mean']}, "
          f"max {y7['correct_kg_per_stem_and_season']['max']}.",
          f"- {y7['note']}", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="Reproduce the data checks behind the v3 data decisions")
    ap.add_argument("--xylem", default=str(raw_root() / "xylem"))
    ap.add_argument("--hoog", default=str(raw_root() / "hoog"))
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "data_checks")
    a = ap.parse_args()
    x, h = xylem_ds.root(a.xylem), hoog_ds.root(a.hoog)
    (a.out / "figures").mkdir(parents=True, exist_ok=True)
    out: dict = {}
    check_inside_light(x, h, out)
    check_night_light(x, h, out, a.out / "figures")
    check_nodes(x, out)
    check_temperature(x, out)
    check_yield(h, out)
    (a.out / "data_checks.json").write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str),
                                            encoding="utf-8")
    (a.out / "data_checks.md").write_text(report_md(out), encoding="utf-8")
    print(report_md(out))


if __name__ == "__main__":
    main()
