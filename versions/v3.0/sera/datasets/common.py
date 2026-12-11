"""
Veri setlerinden model girdisi üretmede ortak yardımcılar (v3).

- Ham klasörün kökünü bulma
- Sıcaklık: ham kayıt → saatlik ortalama (kısa boşluklar doldurulur, en uzun boşluk raporlanır)
- RMI günlük küresel radyasyon ve ondan aylık iklimsel ortalama
- Saatlik iklim tablosunu v2.2 CSV biçiminde kurma (güneş + lamba PAR'ı ayrı sütunlarda)
- Ölçümleri tarih başına ortalama / std / n olarak özetleme
"""

from __future__ import annotations

import glob
import warnings
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from sera.solar import global_to_par, hourly_global_from_daily

warnings.filterwarnings("ignore", category=UserWarning)

UTC_OFFSET_H = 1.0      # kayıtlarda yaz saati sıçraması yok → yerel standart saat (CET) kabul edilir


def find_root(raw_dir: str, marker_dirs=("Environment", "Plant")) -> Path:
    """Verilen klasörün altında marker_dirs klasörlerinin hepsini içeren ilk klasörü döndürür."""
    p = Path(raw_dir)
    if all((p / m).is_dir() for m in marker_dirs):
        return p
    for h in glob.glob(str(p / "**" / marker_dirs[0]), recursive=True):
        parent = Path(h).parent
        if all((parent / m).is_dir() for m in marker_dirs):
            return parent
    raise FileNotFoundError(f"No folder with {', '.join(marker_dirs)} under {raw_dir}")


def longest_run(mask: np.ndarray) -> int:
    best = cur = 0
    for m in mask:
        cur = cur + 1 if m else 0
        best = max(best, cur)
    return int(best)


def hourly_temperature(df: pd.DataFrame, time_col: str, t_col: str, rh_col: Optional[str],
                       source: str, max_fill_h: int = 6) -> Tuple[pd.DataFrame, Dict]:
    t = pd.to_datetime(df[time_col], errors="coerce")
    d = pd.DataFrame({"T": pd.to_numeric(df[t_col], errors="coerce").to_numpy(),
                      "RH": pd.to_numeric(df[rh_col], errors="coerce").to_numpy() if rh_col else np.nan},
                     index=pd.DatetimeIndex(t))
    d = d[d.index.notna()].sort_index()
    n_dup = int(d.index.duplicated().sum())
    d = d[~d.index.duplicated()]
    h = d.resample("h").mean()
    miss = h["T"].isna().to_numpy()
    q = {"temperature_source": source, "temperature_record": f"{h.index.min()} → {h.index.max()}",
         "temperature_hours_missing": int(miss.sum()), "temperature_longest_gap_h": longest_run(miss),
         "temperature_duplicates": n_dup, "timezone_assumption": "local standard time (UTC+1); no DST jumps found"}
    h = h.interpolate(method="time", limit=max_fill_h, limit_direction="both")
    # Daha uzun boşluklar: çevredeki ±3 günün aynı saatteki ortalaması (gün içi profil korunur)
    long_gaps = h["T"].isna()
    if long_gaps.any():
        hour = h.index.hour
        for col in ("T", "RH"):
            prof = h[col].groupby([h.index.normalize(), hour]).mean().unstack()
            prof = prof.rolling(7, center=True, min_periods=1).mean()
            fill = prof.stack().reindex(list(zip(h.index.normalize(), hour))).to_numpy()
            h[col] = h[col].fillna(pd.Series(fill, index=h.index))
        gaps = [(str(t), n) for t, n in _runs(long_gaps)]
        q["long_gaps_filled_from_neighbouring_days"] = {"hours": int(long_gaps.sum()), "gaps": gaps}
    return h, q


def _runs(mask: pd.Series):
    out, start, n = [], None, 0
    for t, m in mask.items():
        if m:
            start = t if n == 0 else start
            n += 1
        elif n:
            out.append((start, n))
            n = 0
    if n:
        out.append((start, n))
    return out


def rmi_daily(path: Path, sheet: str) -> pd.Series:
    """RMI günlük küresel radyasyon (J/m²). (d+1) günü 00:00 kaydı d gününe aittir (tools/data_checks.py §2)."""
    r = pd.read_excel(path, sheet_name=sheet)
    tcol = "Time" if "Time" in r.columns else "timestamp"
    r.index = pd.to_datetime(r[tcol])
    sw = r["short_wave_from_sky_24hours"].dropna()
    sw = sw[sw.index.hour == 0]
    sw.index = sw.index.normalize() - pd.Timedelta(days=1)
    return sw.astype(float)


def monthly_climatology(daily_series: list) -> pd.Series:
    """Birden çok yılın günlük radyasyonundan ay başına ortalama günlük toplam (J/m²)."""
    s = pd.concat(daily_series)
    s = s[~s.index.duplicated()]
    g = s.groupby(s.index.month)
    return g.mean()[g.count() >= 20]          # en az 20 günlük veri olan aylar


def climatology_daily(clim_month: pd.Series, start: str, end: str) -> pd.Series:
    days = pd.date_range(start, end, freq="D", inclusive="left")
    vals = [clim_month.get(d.month, np.nan) for d in days]
    if np.isnan(vals).any():
        raise ValueError("Radiation climatology does not cover all months of the season")
    return pd.Series(vals, index=days)


def build_climate_table(T: pd.DataFrame, daily_rad: pd.Series, start: str, end: str, site: Dict,
                        light: Dict, lamps: Optional[Dict] = None) -> Tuple[pd.DataFrame, Dict]:
    """[start, end) saatlik iklim tablosu (dosya biçimi) + kalite bilgisi."""
    idx = pd.date_range(start, end, freq="h", inclusive="left")
    G = hourly_global_from_daily(daily_rad, site["lat"], site["lon"], UTC_OFFSET_H).reindex(idx)
    q: Dict = {"radiation_days_missing": int(G.isna().groupby(G.index.normalize()).any().sum())}
    G = G.interpolate(limit_direction="both")
    solar = global_to_par(G.to_numpy(), light["tau"], light["par_fraction"], light["umol_per_J"])
    lamp = np.zeros(len(idx))
    if lamps:
        h = idx.hour
        on = (h >= lamps["on_hour"]) & (h < lamps["off_hour"]) & (G.to_numpy() < lamps["threshold_W_m2"])
        lamp = np.where(on, float(lamps["lamp_par"]), 0.0)
        q["lamp_hours_per_day"] = round(float(on.sum() / (len(idx) / 24)), 2)
    Tr = T.reindex(idx)
    if Tr["T"].isna().any():
        raise ValueError(f"Temperature record does not cover {start} → {end} "
                         f"({int(Tr['T'].isna().sum())} hours missing)")
    df = pd.DataFrame({
        "timestamp": idx.strftime("%Y-%m-%dT%H:%M:%S"),
        "temperature_C": Tr["T"].round(2).to_numpy(),
        "total_par_umol_m2_s": np.round(solar + lamp, 2),
        "solar_par_umol_m2_s": np.round(solar, 2),
        "lamp_par_umol_m2_s": np.round(lamp, 2),
        "humidity_pct": Tr["RH"].round(1).to_numpy(),
    })
    q.update({"site": site["place"], "tau": light["tau"], "par_fraction": light["par_fraction"],
              "umol_per_J": light["umol_per_J"], "lamps": lamps or "none",
              "co2": "not measured (set-point 800 ppm used by the model)", "start": start, "end": end})
    return df, q


def agg(df: pd.DataFrame, col: str, var: str, date_col: str = "Date") -> pd.DataFrame:
    g = df.groupby(date_col)[col].agg(["mean", "std", "count"]).reset_index()
    g = g[g["count"] > 0]
    g.columns = ["date", "mean", "sd", "n"]
    g.insert(1, "variable", var)
    return g
