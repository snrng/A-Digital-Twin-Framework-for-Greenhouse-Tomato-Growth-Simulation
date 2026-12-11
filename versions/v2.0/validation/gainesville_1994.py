"""
Jones ve ark. (1999) Gainesville 1994 deneyinin YAKLAŞIK yeniden üretimi.

Makalede saatlik iklim verisi yok; yalnızca özetler var (s.259):
    79 gün; ortalama sıcaklık 25.2 / 26.1 / 28.1 °C (serin / ılık / sıcak)
    gündüz ortalaması 26.2 / 27.5 / 31.1 °C; güneş ışınımı ortalama 10.60 MJ/m²/gün
    başlangıç (Tablo 2): ρ = 3.5, N = 2.17, LAI = 0.0028, W = 0.175
Bu özetlerden saatlik iklim kurulur:
    - gündüz 14 saat (Haziran, Florida), gündüz sıcaklığı = Tday, gece sıcaklığı ortalamayı tutturacak şekilde
    - PAR = 10.60 MJ × 2.1 mol/MJ (≈ %46 PAR oranı × 4.57 µmol/J) — VARSAYIM
    - CO2 = 350 ppm — makalede verilmemiş, VARSAYIM
Karşılaştırma değerleri: J99 Şekil 1'deki SİMÜLE eğrilerin 79. gündeki değerleri, grafikten gözle okundu
(yaklaşık ±%10 okuma hatası). Gözlemler de verilmiştir.

Çalıştırma:  python validation/gainesville_1994.py
"""

import copy
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sera.config import load_config  # noqa: E402
from sera.tomgro import TomgroState, step_day  # noqa: E402

DAYS = 79
DAY_HOURS = 14
PAR_MOL_PER_MJ = 2.1
CO2 = 350.0
SOLAR_MJ = 10.60

TREATMENTS = {  # Td, Tday
    "serin": (25.2, 26.2),
    "ılık": (26.1, 27.5),
    "sıcak": (28.1, 31.1),
}

# J99 Şekil 1, gün ~79: (simüle, gözlem) — grafikten okunmuştur
PAPER = {
    "serin": {"LAI": (2.8, 2.8), "W": (420, 355), "Wf": (113, 113), "Wm": (66, 76)},
    "ılık": {"LAI": (2.4, 2.1), "W": (370, 340), "Wf": (83, 83), "Wm": (45, 53)},
    "sıcak": {"LAI": (1.85, 2.05), "W": (240, 240), "Wf": (20, 12), "Wm": (10, 4)},
}


def hourly_day(Td, Tday):
    h = np.arange(24)
    start = 12 - DAY_HOURS / 2
    is_day = (h >= start) & (h < start + DAY_HOURS)
    shape = np.where(is_day, np.sin(np.pi * (h - start + 0.5) / DAY_HOURS), 0.0)
    dli_umol = SOLAR_MJ * PAR_MOL_PER_MJ * 1e6
    I = shape / shape.sum() * dli_umol / 3600.0
    Tn = (24 * Td - DAY_HOURS * Tday) / (24 - DAY_HOURS)
    T = np.where(is_day, Tday, Tn)
    C = np.full(24, CO2)
    return I, T, C


def simulate(cfg, Td, Tday):
    p = copy.deepcopy(cfg["tomgro"])
    p["rho"] = 3.5
    p["init"] = {"N": 2.17, "LAI": 0.0028, "W": 0.175, "Wf": 0.0, "Wm": 0.0}
    s = TomgroState.initial(p)
    I, T, C = hourly_day(Td, Tday)
    for _ in range(DAYS):
        s, _ = step_day(s, I, T, C, p, 60)
    return s


def compare(cfg=None):
    cfg = cfg or load_config()
    rows = []
    for name, (Td, Tday) in TREATMENTS.items():
        s = simulate(cfg, Td, Tday)
        for var in ("LAI", "W", "Wf", "Wm"):
            ours = getattr(s, var)
            sim, obs = PAPER[name][var]
            rows.append((name, var, ours, sim, obs, 100 * (ours / sim - 1)))
    return rows


if __name__ == "__main__":
    print(f"{'İşlem':6} {'Değ.':4} {'bizim':>8} {'J99 sim':>8} {'J99 gözlem':>10} {'fark %':>7}")
    for name, var, ours, sim, obs, diff in compare():
        print(f"{name:6} {var:4} {ours:8.2f} {sim:8.2f} {obs:10.2f} {diff:+7.0f}")
