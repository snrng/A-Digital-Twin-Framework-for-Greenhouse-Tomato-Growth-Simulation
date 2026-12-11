"""
İklim girdisi katmanı (v2.2).

- Standart iklim tablosu (iç adlar):  timestamp, temperature (°C), total_par (µmol/m²/s), co2 (ppm),
  humidity (%), is_day_period (bool), day (başlangıçtan gün).
- Dosya biçimi (CSV, dışa/içe aktarım):  timestamp (ISO 8601), temperature_C, total_par_umol_m2_s,
  co2_ppm (isteğe bağlı), humidity_pct (isteğe bağlı), is_day_period (yalnız dışa aktarımda).
- Gündüz dönemi (Tday için) ışıktan ayrı tanımlanır: "solar" (PAR > eşik) veya "fixed_hours".

Ek aydınlatma: bu sürümde modellenmez. Hoogstraten sezonları aydınlatmasız; KU Leuven 2021–2022
sezonlarında 06–22 arası lamba var (README, "Supplemental lighting"). Işık girdisi tek bir ölçülmüş/türetilmiş total_par'dır.
"""

from __future__ import annotations

import hashlib
import io
from typing import Dict, Tuple, Union

import numpy as np
import pandas as pd

FILE_COLUMNS = {                      # dosyadaki ad → iç ad
    "temperature_C": "temperature",
    "total_par_umol_m2_s": "total_par",
    "co2_ppm": "co2",
    "humidity_pct": "humidity",
    "solar_par_umol_m2_s": "solar_par",   # isteğe bağlı (v3): güneş payı; gündüz tanımı bunu kullanır
    "lamp_par_umol_m2_s": "lamp_par",     # isteğe bağlı (v3): lamba payı
}
REQUIRED_FILE_COLUMNS = ("timestamp", "temperature_C", "total_par_umol_m2_s")


LIGHTING_NOTE = (
    "Supplemental lighting is not modelled in this version. The Hoogstraten seasons (Hoog 2018–2020, xylem 2020) "
    "were not lit: Šalagovič et al. (2025, Table 3) list no illumination for 2020, and the Hoog 2019 light record "
    "(including winter) shows night-time PAR at sensor-noise level (≤ 3 µmol m⁻² s⁻¹) and a sun-only daily profile. "
    "The KU Leuven seasons (xylem 2021 and 2022) were lit from 06:00 to 22:00 whenever irradiance was below "
    "250 W m⁻² (Šalagovič et al. 2025), and the lamps are visible in their light records; those seasons need a "
    "measured total PAR or a lamp model (planned for v3). Light input is a single measured or derived total PAR "
    "(µmol m⁻² s⁻¹).")


class ClimateFileError(ValueError):
    """Kullanıcıya gösterilecek, anlaşılır iklim dosyası hatası."""


# ---------------------------------------------------------------------------
# Gündüz dönemi
# ---------------------------------------------------------------------------
def day_period_mask(timestamps: pd.Series, total_par: np.ndarray, dcfg: Dict,
                    solar_par: np.ndarray = None) -> np.ndarray:
    """Tday'in hesaplandığı 'gündüz dönemi'.

    definition = "solar":       total_par > par_threshold  (v2.1 ile aynı; sentetik iklimde eşik 0)
    definition = "fixed_hours": start_hour ≤ saat < end_hour; gece yarısını geçebilir (ör. 22 → 6).
    Gündüz dönemi yalnızca Tday'i belirler; fotosentez her saat total_par ile hesaplanır.
    """
    definition = dcfg.get("definition", "solar")
    if definition == "solar":
        # v3: güneş payı ayrı biliniyorsa (lambalı sezon) gündüz yalnız güneşe göre tanımlanır
        light = solar_par if solar_par is not None and not np.all(np.isnan(solar_par)) else total_par
        return np.asarray(light, dtype=float) > float(dcfg.get("par_threshold", 0.0))
    if definition == "fixed_hours":
        start, end = float(dcfg["start_hour"]), float(dcfg["end_hour"])
        if start == end:
            raise ValueError("day_period: start_hour and end_hour must differ")
        ts = pd.to_datetime(pd.Series(timestamps))
        h = (ts.dt.hour + ts.dt.minute / 60.0).to_numpy()
        if start < end:
            return (h >= start) & (h < end)
        return (h >= start) | (h < end)          # gece yarısını geçen aralık
    raise ValueError(f"Unknown day_period definition: {definition!r} (use 'solar' or 'fixed_hours')")


def describe_day_period(dcfg: Dict) -> str:
    if dcfg.get("definition", "solar") == "solar":
        return f"daytime = hours with total PAR > {float(dcfg.get('par_threshold', 0.0)):g} µmol/m²/s"
    return f"daytime = fixed hours [{dcfg['start_hour']:g}:00, {dcfg['end_hour']:g}:00)"


# ---------------------------------------------------------------------------
# Dışa aktarım
# ---------------------------------------------------------------------------
def to_standard_frame(clim: pd.DataFrame) -> pd.DataFrame:
    """İç tabloyu dosya biçimine çevirir (birimler sütun adında)."""
    out = pd.DataFrame({"timestamp": pd.to_datetime(clim["timestamp"]).dt.strftime("%Y-%m-%dT%H:%M:%S")})
    if "scenario" in clim:
        out.insert(0, "scenario", clim["scenario"].to_numpy())
    for f_name, i_name in FILE_COLUMNS.items():
        if i_name in clim:
            out[f_name] = clim[i_name].to_numpy()
    if "is_day_period" in clim:
        out["is_day_period"] = clim["is_day_period"].astype(bool).to_numpy()
    return out


# ---------------------------------------------------------------------------
# İçe aktarım
# ---------------------------------------------------------------------------
def _runs(mask: np.ndarray):
    """True dizilerinin (başlangıç, uzunluk) listesi."""
    runs, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            runs.append((i, j - i))
            i = j
        else:
            i += 1
    return runs


def read_climate_csv(src: Union[str, bytes, io.IOBase], interval_minutes: int = 60,
                     co2_default: float = 800.0, max_gap_steps: int = 3) -> Tuple[pd.DataFrame, Dict]:
    """Ölçülmüş iklimi okur, simülasyon adımına getirir ve tam günlere kırpar.

    - Daha sık örnekli veri (ör. 5 dk) adım ortalamasına indirgenir; daha seyrek veri reddedilir.
    - ≤ max_gap_steps adımlık boşluklar zamanla doğrusal doldurulur; daha uzun boşluk hata verir.
    - CO₂ sütunu yoksa sabit co2_default kullanılır ve bu açıkça 'constant' olarak işaretlenir.
    - Saat dilimi bilgisi varsa atılır; yerel saat (duvar saati) kullanılır.
    """
    if isinstance(src, (bytes, bytearray)):
        raw = bytes(src)
    elif hasattr(src, "read"):
        raw = src.read()
        raw = raw.encode("utf-8") if isinstance(raw, str) else raw
    else:
        with open(src, "rb") as fh:
            raw = fh.read()
    sha = hashlib.sha256(raw).hexdigest()

    try:
        df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig")
    except Exception as e:  # noqa: BLE001
        raise ClimateFileError(f"Could not read the CSV file: {e}") from e
    missing = [c for c in REQUIRED_FILE_COLUMNS if c not in df.columns]
    if missing:
        raise ClimateFileError(f"Missing column(s): {', '.join(missing)}. Required: "
                               f"{', '.join(REQUIRED_FILE_COLUMNS)}; optional: co2_ppm, humidity_pct.")
    n_in = len(df)
    try:
        try:
            ts = pd.to_datetime(df["timestamp"], format="ISO8601")
        except TypeError:   # pandas < 2.0
            ts = pd.to_datetime(df["timestamp"], errors="raise")
    except Exception as e:  # noqa: BLE001
        raise ClimateFileError(f"Timestamps must be ISO 8601 (e.g. 2020-03-01T13:00:00): {e}") from e
    if getattr(ts.dt, "tz", None) is not None:
        ts = ts.dt.tz_localize(None)
    df = df.assign(timestamp=ts).rename(columns=FILE_COLUMNS)
    keep = ["timestamp"] + [c for c in FILE_COLUMNS.values() if c in df.columns]
    df = df[keep].sort_values("timestamp")
    n_dup = int(df["timestamp"].duplicated().sum())
    df = df.drop_duplicates("timestamp", keep="first")
    for c in keep[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    n_neg = int((df["total_par"] < 0).sum())
    df.loc[df["total_par"] < 0, "total_par"] = 0.0

    step_in = df["timestamp"].diff().dt.total_seconds().median() / 60.0
    if not np.isfinite(step_in):
        raise ClimateFileError("The file needs at least two timestamps.")
    if step_in > interval_minutes + 1e-9:
        raise ClimateFileError(f"Data step is {step_in:g} min, coarser than the simulation step "
                               f"({interval_minutes} min).")

    rs = df.set_index("timestamp").resample(f"{interval_minutes}min").mean()
    # Tam günlere kırp: ilk gece yarısından son tam günün sonuna
    first_mid = rs.index[0].normalize()
    if rs.index[0] != first_mid:
        first_mid = first_mid + pd.Timedelta(days=1)
    per_day = 24 * 60 // interval_minutes
    rs = rs[rs.index >= first_mid]
    n_days = len(rs) // per_day
    if n_days < 1:
        raise ClimateFileError("The file must contain at least one complete day (00:00–24:00).")
    rs = rs.iloc[: n_days * per_day]

    for c in ("temperature", "total_par"):
        for start, length in _runs(rs[c].isna().to_numpy()):
            if length > max_gap_steps:
                raise ClimateFileError(
                    f"Gap of {length} steps in '{c}' starting {rs.index[start]:%Y-%m-%d %H:%M} "
                    f"(maximum fillable gap: {max_gap_steps} steps).")
    gaps_filled = int(rs[["temperature", "total_par"]].isna().any(axis=1).sum())   # doldurulan zaman adımı
    for c in ("temperature", "total_par"):
        rs[c] = rs[c].interpolate(method="time", limit_direction="both")

    if "co2" in rs and rs["co2"].notna().any():
        co2_source = "measured"
        rs["co2"] = rs["co2"].interpolate(method="time", limit_direction="both")
    else:
        co2_source = f"constant {co2_default:g} ppm (not measured; set-point value)"
        rs["co2"] = float(co2_default)
    if "humidity" not in rs:
        rs["humidity"] = np.nan
    extra = [c for c in ("solar_par", "lamp_par") if c in rs]
    for c in extra:
        rs[c] = rs[c].interpolate(method="time", limit_direction="both")

    out = rs.reset_index()[["timestamp", "temperature", "humidity", "co2", "total_par"] + extra]
    out["day"] = np.arange(len(out)) * interval_minutes / (24.0 * 60.0)
    info = {
        "sha256": sha,
        "rows_in": n_in,
        "step_minutes_in": float(step_in),
        "start": out["timestamp"].iloc[0].strftime("%Y-%m-%dT%H:%M:%S"),
        "end": (out["timestamp"].iloc[-1] + pd.Timedelta(minutes=interval_minutes)).strftime("%Y-%m-%dT%H:%M:%S"),
        "days": int(n_days),
        "duplicates_removed": n_dup,
        "negative_par_clipped": n_neg,
        "gap_steps_filled": int(gaps_filled),
        "co2_source": co2_source,
    }
    return out, info
