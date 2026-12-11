"""
Simülasyon sürücüsü (v2.2): iklim (saatlik; sentetik veya ölçülmüş dosya) → TOMGRO (günlük) → domates yapısı.
Tüm senaryolar aynı başlangıç durumu ve aynı tohumla çalışır.
"""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from sera.climate_io import day_period_mask
from sera.config import environment_for, legacy_config, scenario_list
from sera.environment import GreenhouseEnvironment
from sera.structure import structure_summary
from sera.tomgro import TomgroState, step_day
from sera.version import manifest, run_id

STATE_COLS = ["N", "LAI", "W", "Wf", "Wm"]


def climate_series(cfg: Dict, scenario: Dict) -> pd.DataFrame:
    sim = cfg["simulation"]
    env = GreenhouseEnvironment.from_dict(environment_for(cfg, scenario))
    steps = int(sim["days"] * 24 * 60 / sim["interval_minutes"])
    start = datetime.strptime(sim["start_date"], "%Y-%m-%d %H:%M:%S")
    clim = env.series(start, steps, sim["interval_minutes"], sim["noise_level"], sim["seed"])
    clim = clim.rename(columns={"light_intensity": "total_par"})   # v2.2: tek ışık girdisi = toplam PAR
    clim.insert(0, "scenario", scenario["key"])
    clim["day"] = np.arange(len(clim)) * sim["interval_minutes"] / (24.0 * 60.0)
    return clim[["scenario", "timestamp", "day", "temperature", "humidity", "co2", "total_par"]]


def run_scenario(cfg: Dict, scenario: Dict, climate: Optional[pd.DataFrame] = None):
    """(saatlik iklim, günlük tablo) döndürür. Günlük tabloda gün 0 = başlangıç durumu.
    climate verilirse (ölçülmüş iklim, sera/climate_io.read_climate_csv) sentetik üreteç kullanılmaz."""
    sim, p, s_cfg = cfg["simulation"], cfg["tomgro"], cfg["structure"]
    if climate is None:
        clim = climate_series(cfg, scenario)
    else:
        clim = climate.copy()
        clim.insert(0, "scenario", scenario["key"])
    clim["is_day_period"] = day_period_mask(clim["timestamp"], clim["total_par"].to_numpy(), cfg["day_period"],
                                            clim["solar_par"].to_numpy() if "solar_par" in clim else None)
    per_day = int(24 * 60 / sim["interval_minutes"])
    n_days = len(clim) // per_day

    state = TomgroState.initial(p)
    rows = [{"day": 0, "date": clim["timestamp"].iloc[0].strftime("%Y-%m-%d"), **state.as_dict(),
             "tt_day": 0.0, "tt_cum": 0.0}]
    tt_cum = 0.0
    I_all = clim["total_par"].to_numpy(dtype=float)
    T_all = clim["temperature"].to_numpy(dtype=float)
    C_all = clim["co2"].to_numpy(dtype=float)
    M_all = clim["is_day_period"].to_numpy(dtype=bool)
    for d in range(n_days):
        sl = slice(d * per_day, (d + 1) * per_day)
        state, diag = step_day(state, I_all[sl], T_all[sl], C_all[sl], p, sim["interval_minutes"], M_all[sl])
        tt = max(0.0, diag["Td"] - s_cfg["T_base"])
        tt_cum += tt
        rows.append({"day": d + 1, "date": clim["timestamp"].iloc[d * per_day].strftime("%Y-%m-%d"),
                     **state.as_dict(), "tt_day": tt, "tt_cum": tt_cum,
                     "day_period_hours": float(M_all[sl].sum() * sim["interval_minutes"] / 60.0), **diag})
    daily = pd.DataFrame(rows)
    daily.insert(0, "scenario", scenario["key"])
    daily["fresh_yield_kg_m2"] = daily["Wm"] / cfg["output"]["fruit_dry_matter_fraction"] / 1000.0
    daily = daily.merge(structure_summary(daily, cfg), on="day", how="left")
    return clim, daily


def run_all(cfg: Dict, keys: Optional[List[str]] = None,
            extra: Optional[List[Dict]] = None, with_v1: bool = True,
            climate: Optional[pd.DataFrame] = None, climate_info: Optional[Dict] = None) -> Dict:
    """Senaryoları çalıştırır. climate verilirse tek bir 'measured' çalıştırması yapılır
    (senaryo farkları sentetik üretecin parametreleri olduğundan ölçülmüş iklime uygulanmaz)."""
    cfg = copy.deepcopy(cfg)
    if climate is not None:
        per_day = int(24 * 60 / cfg["simulation"]["interval_minutes"])
        cfg["simulation"]["days"] = len(climate) // per_day
        cfg["climate"]["source"] = "file"
        info = climate_info or {}
        scs = [{"key": "measured",
                "label": f"Measured climate ({info.get('start', '')[:10]} → {info.get('end', '')[:10]})"}]
        with_v1 = False
    else:
        cfg["climate"]["source"] = "synthetic"
        scs = [s for s in scenario_list(cfg) if keys is None or s["key"] in keys]
        if extra:
            scs = scs + list(extra)
    rid = run_id(cfg, scs, (climate_info or {}).get("sha256"))
    clims, dailies = [], []
    for s in scs:
        c, d = run_scenario(cfg, s, climate)
        clims.append(c)
        dailies.append(d)
    hourly = pd.concat(clims, ignore_index=True)
    daily = pd.concat(dailies, ignore_index=True)
    summary = summary_table(daily, scs)
    out = {"hourly": hourly, "daily": daily, "summary": summary, "scenarios": scs, "cfg": cfg,
           "run_id": rid, "manifest": manifest(cfg, scs, rid, climate_info)}
    if with_v1:
        out["v1_vs_v2"] = v1_vs_v2_table(cfg, scs, summary)
    return out


def summary_table(daily: pd.DataFrame, scenarios: List[Dict]) -> pd.DataFrame:
    rows = []
    for s in scenarios:
        d = daily[daily["scenario"] == s["key"]]
        last = d.iloc[-1]
        ripe = d.loc[d["Wm"] > 0, "day"]
        rows.append({
            "scenario": s["key"], "label": s.get("label", s["key"]),
            "Td_mean": d["Td"].iloc[1:].mean(), "Tday_mean": d["Tday"].iloc[1:].mean(),
            "dli_mean": d["dli_mol_m2_d"].iloc[1:].mean(),
            "co2_mean": d["co2_mean"].iloc[1:].mean(),
            "N": last["N"], "LAI": last["LAI"], "W": last["W"], "Wf": last["Wf"], "Wm": last["Wm"],
            "fresh_yield_kg_m2": last["fresh_yield_kg_m2"], "height_cm": last["height_cm"],
            "n_trusses": int(last["n_trusses"]),
            "first_ripe_day": int(ripe.iloc[0]) if len(ripe) else np.nan,
        })
    out = pd.DataFrame(rows)
    if (out["scenario"] == "baseline").any():
        b = out.loc[out["scenario"] == "baseline"].iloc[0]
        out["W_vs_base_pct"] = 100.0 * (out["W"] / b["W"] - 1.0)
        out["Wm_vs_base_pct"] = 100.0 * (out["Wm"] / b["Wm"] - 1.0) if b["Wm"] > 0 else np.nan
    return out


def v1_vs_v2_table(cfg: Dict, scenarios: List[Dict], summary: pd.DataFrame) -> pd.DataFrame:
    """Aynı senaryo ve sürede v1 boy modeli ile v2 TOMGRO'nun referansa göre tepkisi."""
    from sera.legacy.simulation_v1 import run_all as run_v1

    lcfg = legacy_config(cfg)
    v1 = run_v1(lcfg, extra=[s for s in scenarios if s["key"] not in
                             {x["key"] for x in lcfg["scenarios"]}] or None,
                keys=[s["key"] for s in scenarios])["summary"].set_index("scenario")
    v2 = summary.set_index("scenario")
    rows = []
    for s in scenarios:
        k = s["key"]
        rows.append({"scenario": k, "label": s.get("label", k),
                     "v1_height_cm": v1.loc[k, "final_height_cm"],
                     "v2_height_cm": v2.loc[k, "height_cm"],
                     "v2_W": v2.loc[k, "W"], "v2_Wm": v2.loc[k, "Wm"]})
    t = pd.DataFrame(rows)
    if (t["scenario"] == "baseline").any():
        b = t.loc[t["scenario"] == "baseline"].iloc[0]
        t["v1_height_pct"] = 100 * (t["v1_height_cm"] / b["v1_height_cm"] - 1)
        t["v2_W_pct"] = 100 * (t["v2_W"] / b["v2_W"] - 1)
        t["v2_Wm_pct"] = 100 * (t["v2_Wm"] / b["v2_Wm"] - 1) if b["v2_Wm"] > 0 else np.nan
    return t
