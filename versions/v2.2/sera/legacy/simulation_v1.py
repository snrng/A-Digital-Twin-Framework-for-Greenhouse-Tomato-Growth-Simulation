"""
Simülasyon sürücüsü: çevre -> büyüme -> (istenirse) yapı.
Senaryoları aynı başlangıç koşulu ve aynı tohumla çalıştırıp tablolar üretir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from sera.config import environment_for, scenario_list
from sera.environment import GreenhouseEnvironment
from sera.legacy.height_model import GrowthModel
from sera.legacy.structure_v1 import build_geometry, stage_from_height, PlantGeometry


def run_scenario(cfg: Dict, scenario: Dict) -> pd.DataFrame:
    """Bir senaryoyu çalıştırır, saatlik tablo döndürür."""
    sim = cfg["simulation"]
    env_params = environment_for(cfg, scenario)
    env = GreenhouseEnvironment.from_dict(env_params)
    model = GrowthModel(cfg["growth"])

    steps = int(sim["days"] * 24 * 60 / sim["interval_minutes"])
    start = datetime.strptime(sim["start_date"], "%Y-%m-%d %H:%M:%S")
    climate = env.series(start, steps, sim["interval_minutes"], sim["noise_level"], sim["seed"],
                         zero_night_par=False)  # orijinal repo davranışı

    dt_days = sim["interval_minutes"] / (24.0 * 60.0)
    h = float(cfg["growth"]["initial_height"])
    rows = []
    for rec in climate.itertuples(index=False):
        r = model.step(rec.temperature, rec.humidity, rec.co2, rec.light_intensity, dt_days, h)
        h += r["growth_cm"]
        r["plant_height"] = h
        rows.append(r)
    out = pd.concat([climate, pd.DataFrame(rows)], axis=1)
    out.insert(0, "scenario", scenario["key"])
    out["day"] = np.arange(len(out)) * dt_days
    out["stage"] = [stage_from_height(v, cfg["structure"]) for v in out["plant_height"]]
    return out


def daily_table(hourly: pd.DataFrame, cfg: Dict) -> pd.DataFrame:
    """Günlük özet: ortalama iklim, günlük ışık integrali (DLI), gün sonu boy."""
    interval_s = cfg["simulation"]["interval_minutes"] * 60.0
    d = hourly.copy()
    d["day_idx"] = np.floor(d["day"] + 1e-9).astype(int) + 1
    g = d.groupby(["scenario", "day_idx"])
    daily = pd.DataFrame({
        "temp_mean": g["temperature"].mean(),
        "temp_min": g["temperature"].min(),
        "temp_max": g["temperature"].max(),
        "humidity_mean": g["humidity"].mean(),
        "co2_mean": g["co2"].mean(),
        "dli_mol_m2_d": g["light_intensity"].sum() * interval_s / 1e6,
        "env_multiplier_mean": g["env_multiplier"].mean(),
        "f_temp_mean": g["f_temp"].mean(),
        "growth_cm": g["growth_cm"].sum(),
        "height_cm": g["plant_height"].last(),
        "stage": g["stage"].last(),
        "gdd": g["gdd"].last(),
    }).reset_index().rename(columns={"day_idx": "day"})
    return daily


def run_all(cfg: Dict, keys: Optional[List[str]] = None,
            extra: Optional[List[Dict]] = None) -> Dict[str, pd.DataFrame]:
    scs = [s for s in scenario_list(cfg) if keys is None or s["key"] in keys]
    if extra:
        scs = scs + list(extra)
    hourly = pd.concat([run_scenario(cfg, s) for s in scs], ignore_index=True)
    daily = daily_table(hourly, cfg)
    summary = summary_table(daily, scs, cfg)
    return {"hourly": hourly, "daily": daily, "summary": summary, "scenarios": scs}


def summary_table(daily: pd.DataFrame, scenarios: List[Dict], cfg: Dict) -> pd.DataFrame:
    labels = {s["key"]: s.get("label", s["key"]) for s in scenarios}
    rows = []
    for key in labels:
        d = daily[daily["scenario"] == key]
        reach50 = d.loc[d["height_cm"] >= 50.0, "day"]
        rows.append({
            "scenario": key,
            "label": labels[key],
            "temp_mean": d["temp_mean"].mean(),
            "dli_mean": d["dli_mol_m2_d"].mean(),
            "env_multiplier_mean": d["env_multiplier_mean"].mean(),
            "final_height_cm": d["height_cm"].iloc[-1],
            "day_reach_50cm": int(reach50.iloc[0]) if len(reach50) else np.nan,
            "final_stage": d["stage"].iloc[-1],
        })
    s = pd.DataFrame(rows)
    if "baseline" in labels:
        base = s.loc[s["scenario"] == "baseline", "final_height_cm"].iloc[0]
        s["vs_baseline_pct"] = 100.0 * (s["final_height_cm"] / base - 1.0)
    return s


def geometry_at_day(cfg: Dict, daily: pd.DataFrame, key: str, day: int,
                    branch_angle: Optional[float] = None) -> PlantGeometry:
    d = daily[(daily["scenario"] == key)].set_index("day")
    day = int(np.clip(day, d.index.min(), d.index.max()))
    h = float(d.loc[day, "height_cm"])
    w = int(cfg["structure"].get("vigor_window_days", 3))
    window = d.loc[max(d.index.min(), day - w + 1):day, "env_multiplier_mean"]
    # Canlılık: son günlerin çarpanı, referans koşulların tipik değerine göre normalize
    ref = float(cfg["structure"].get("vigor_reference", 0.6))
    floor = float(cfg["structure"].get("vigor_floor", 0.3))
    vigor = float(np.clip((window.mean() - floor) / (ref - floor), 0.0, 1.0))
    return build_geometry(h, cfg["structure"], vigor=vigor, branch_angle=branch_angle)
