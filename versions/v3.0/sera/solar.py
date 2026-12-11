"""
Günlük küresel radyasyonu saatlere dağıtma ve sera içi PAR'a çevirme (v3).

Kullanım: dış istasyonun (RMI) yalnızca GÜNLÜK toplam radyasyonu var. Saatlik değer,
güneş yükseklik açısının sinüsüyle orantılı dağıtılır (gün içi toplam korunur):
    G_h = H_gün · max(0, sin β_h) / Σ_h max(0, sin β_h)
Sera içi PAR (µmol m⁻² s⁻¹) = G_h · τ · f_PAR · c
    τ     : sera ışık geçirgenliği (VARSAYIM, config [light_model])
    f_PAR : PAR'ın küresel radyasyondaki payı (0.43; Šalagovič ve ark. 2025'in kullandığı değer)
    c     : 4.57 µmol/J (güneş ışığı için PAR enerji → foton dönüşümü)
Güneş konumu: standart astronomik yaklaşım (Spencer 1971 eğim açısı + zaman denklemi).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _declination_and_eot(doy: np.ndarray):
    g = 2.0 * np.pi / 365.0 * (doy - 1)
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g)
            + 0.000907 * np.sin(2 * g) - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    eot_min = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g) - 0.014615 * np.cos(2 * g)
                        - 0.040849 * np.sin(2 * g))
    return decl, eot_min


def sin_elevation(timestamps_utc: pd.DatetimeIndex, lat_deg: float, lon_deg: float) -> np.ndarray:
    """Verilen UTC anlarında güneş yükseklik açısının sinüsü."""
    t = pd.DatetimeIndex(timestamps_utc)
    doy = t.dayofyear.to_numpy().astype(float)
    decl, eot = _declination_and_eot(doy)
    minutes = (t.hour * 60 + t.minute + t.second / 60.0).to_numpy()
    solar_time = minutes + eot + 4.0 * lon_deg              # dakika
    hour_angle = np.radians(solar_time / 4.0 - 180.0)
    lat = np.radians(lat_deg)
    return np.sin(lat) * np.sin(decl) + np.cos(lat) * np.cos(decl) * np.cos(hour_angle)


def hourly_global_from_daily(daily_J_m2: pd.Series, lat_deg: float, lon_deg: float,
                             utc_offset_h: float) -> pd.Series:
    """Günlük toplamı (J/m², indeks = yerel tarih) saatlik ortalama ışınıma (W/m²) çevirir.
    Dönüş indeksi: yerel saat başları (her saat [t, t+1h) aralığını temsil eder)."""
    out = []
    for day, H in daily_J_m2.dropna().items():
        local = pd.date_range(pd.Timestamp(day).normalize(), periods=24, freq="h")
        mid_utc = local + pd.Timedelta(minutes=30) - pd.Timedelta(hours=utc_offset_h)
        w = np.clip(sin_elevation(mid_utc, lat_deg, lon_deg), 0.0, None)
        w = w / w.sum() if w.sum() > 0 else w
        out.append(pd.Series(H * w / 3600.0, index=local))
    return pd.concat(out) if out else pd.Series(dtype=float)


def global_to_par(G_W_m2, tau: float, par_fraction: float = 0.43, umol_per_J: float = 4.57):
    """Dış küresel ışınım (W/m²) → sera içi PAR (µmol m⁻² s⁻¹)."""
    return np.asarray(G_W_m2, dtype=float) * tau * par_fraction * umol_per_J
