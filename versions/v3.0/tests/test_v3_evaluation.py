"""v3: Mendeley verisinden üretilen girdiler, sezon çalıştırmaları, karşılaştırma ve kalibrasyon sonuçları."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sera.climate_io import day_period_mask, read_climate_csv  # noqa: E402
from sera.config import load_config  # noqa: E402
from sera.evaluation import (compare, evaluate_all, lai_from_nodes, load_calibrated, load_climate,  # noqa: E402
                             load_obs, metrics, run_season, season_config)
from sera.simulation import run_scenario  # noqa: E402
from sera.solar import hourly_global_from_daily  # noqa: E402

DATA = ROOT / "data" / "processed"


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def ev(cfg):
    return evaluate_all(cfg, load_calibrated())


# --- Girdi dosyaları ------------------------------------------------------------
@pytest.mark.parametrize("key", ["xylem2020", "xylem2021"])
def test_climate_files_complete(cfg, key):
    s = cfg["seasons"][key]
    clim, info = read_climate_csv(str(ROOT / s["climate_file"]), 60)
    assert clim["timestamp"].iloc[0] == pd.Timestamp(s["climate_start"])
    assert clim["timestamp"].iloc[-1] == pd.Timestamp(s["climate_end"]) - pd.Timedelta(hours=1)
    assert info["gap_steps_filled"] == 0 and clim[["temperature", "total_par"]].notna().all().all()
    assert info["co2_source"].startswith("constant")                       # CO₂ ölçülmedi
    assert np.allclose(clim["total_par"], clim["solar_par"] + clim["lamp_par"], atol=0.02)


def test_lamps_only_in_2021_window(cfg):
    c20, _ = read_climate_csv(str(ROOT / cfg["seasons"]["xylem2020"]["climate_file"]), 60)
    c21, _ = read_climate_csv(str(ROOT / cfg["seasons"]["xylem2021"]["climate_file"]), 60)
    assert (c20["lamp_par"] == 0).all()
    lit = c21[c21["lamp_par"] > 0]
    assert len(lit) > 0 and lit["timestamp"].dt.hour.between(6, 21).all()
    assert (lit["lamp_par"] == cfg["lamps"]["lamp_par"]).all()


def test_day_period_ignores_lamp_light(cfg):
    c21, _ = read_climate_csv(str(ROOT / cfg["seasons"]["xylem2021"]["climate_file"]), 60)
    m = day_period_mask(c21["timestamp"], c21["total_par"].to_numpy(), {"definition": "solar", "par_threshold": 0},
                        c21["solar_par"].to_numpy())
    lamp_only = (c21["lamp_par"] > 0) & (c21["solar_par"] == 0)
    assert lamp_only.any() and not m[lamp_only.to_numpy()].any()


def test_solar_disaggregation_keeps_daily_total():
    H = pd.Series([5e6, 25e6], index=pd.to_datetime(["2020-01-15", "2020-06-21"]))
    g = hourly_global_from_daily(H, 51.2, 5.0, 1.0)
    daily = g.groupby(g.index.normalize()).sum() * 3600
    assert np.allclose(daily.to_numpy(), H.to_numpy())
    assert (g[g.index.hour.isin([0, 1, 2, 23])] == 0).all()
    assert g.idxmax().hour in (11, 12, 13)


def test_observation_cleaning_recorded():
    q = json.loads((DATA / "quality.json").read_text(encoding="utf-8"))
    o20 = q["xylem2020"]["observations"]
    assert o20["node_estimate_derived_from_trusses"] and o20["node_records_removed"] == 3
    assert q["xylem2021"]["observations"]["nodes_valid_until"] == "2021-07-30"
    obs = pd.read_csv(DATA / "obs_xylem2020.csv")
    late = obs[(obs["variable"] == "nodes") & (obs["date"] >= "2020-08-21")]
    assert (late["mean"] > 100).all()                                       # hatalı "10" kayıtları çıkarıldı


# --- Sezon çalıştırması ---------------------------------------------------------
@pytest.mark.parametrize("key", ["xylem2020", "xylem2021"])
def test_season_starts_from_measurement(cfg, key):
    _, daily, c, _ = run_season(cfg, key, load_calibrated())
    obs = load_obs(cfg, key)
    start = pd.Timestamp(cfg["seasons"][key]["start_date"])
    o = obs[obs["date"] == start].set_index("variable")["mean"]
    assert daily["N"].iloc[0] == pytest.approx(o["nodes"])
    assert daily["stem_cm"].iloc[0] == pytest.approx(o["stem_cm"])
    assert c["tomgro"]["rho"] == cfg["seasons"][key]["rho"]


def test_lai_from_nodes(cfg):
    p = cfg["tomgro"]
    assert lai_from_nodes(p["init"]["N"], p, p["rho"]) == pytest.approx(p["init"]["LAI"])
    assert lai_from_nodes(12, p, 3.33) < lai_from_nodes(20, p, 3.33) <= p["LAImax"]


@pytest.mark.parametrize("key", ["xylem2020", "xylem2021"])
def test_compared_variables_do_not_depend_on_light(cfg, key):
    """Düğüm, boy, salkım ve LAI TOMGRO'da yalnız sıcaklığa bağlı → ışık belirsizliği bunları etkilemez."""
    obs = load_obs(cfg, key)
    c = season_config(cfg, key, obs)
    clim, _ = load_climate(c, key)
    clim = clim[clim["timestamp"] >= pd.Timestamp(c["seasons"][key]["start_date"])].reset_index(drop=True)
    _, a = run_scenario(c, {"key": key}, clim)
    dim = clim.assign(total_par=clim["total_par"] * 0.5)
    _, b = run_scenario(c, {"key": key}, dim)
    for col in ("N", "LAI", "height_cm", "n_trusses"):
        assert np.allclose(a[col], b[col]), col
    assert b["W"].iloc[-1] < a["W"].iloc[-1]                                # biyokütle ışığa bağlı


# --- Karşılaştırma ve kalibrasyon --------------------------------------------------
def test_metrics_definitions():
    t = pd.DataFrame({"date": pd.date_range("2020-01-01", periods=4), "variable": "trusses",
                      "obs": [1.0, 2.0, 3.0, 4.0], "obs_sd": 0.1, "n": 5, "sim": [2.0, 3.0, 4.0, 5.0]})
    m = metrics(t).iloc[0]
    assert m["RMSE"] == pytest.approx(1.0) and m["bias"] == pytest.approx(1.0)
    assert m["NSE"] == pytest.approx(1 - 4 / 5) and m["explained_var"] == pytest.approx(1.0)


def test_calibrated_parameters_within_bounds(cfg):
    cal = load_calibrated()
    assert set(k for _, k in cal) == {"Nm", "delta", "LAImax", "internode_max_cm", "internode_a50",
                                      "first_truss_node"}
    for (_, k), v in cal.items():
        lo, hi = cfg["calibration_bounds"][k]
        assert lo <= v <= hi, k


def test_calibration_fits_2020(ev):
    m = ev["xylem2020"]["calibrated"]["metrics"].set_index("variable")
    for var in ("nodes", "stem_cm", "trusses"):
        assert m.loc[var, "NSE"] > 0.95, var
    d = ev["xylem2020"]["default"]["metrics"].set_index("variable")
    assert m.loc["stem_cm", "RMSE"] < d.loc["stem_cm", "RMSE"]


def test_independent_2021_results_snapshot(ev):
    """2021 sonuçları (bağımsız test) — değişirse bilerek güncellenmeli."""
    m = ev["xylem2021"]["calibrated"]["metrics"].set_index("variable")
    assert m.loc["stem_cm", "RMSE"] == pytest.approx(15.57, abs=0.05)
    assert m.loc["nodes", "bias"] == pytest.approx(2.59, abs=0.05)
    assert m.loc["trusses", "bias"] == pytest.approx(0.93, abs=0.05)
    assert "lai" not in m.index                                             # 2021'de LAI ölçümü yok


def test_compare_uses_measurement_dates(cfg, ev):
    t = ev["xylem2021"]["calibrated"]["table"]
    obs = load_obs(cfg, "xylem2021")
    assert len(t) == len(obs)
    assert set(t["date"]) <= set(obs["date"])


# --- v3.0 veri katmanı: bütün sezonlar bağlı, held_out sezonlar değerlendirilmez -------------
def test_all_seasons_have_processed_files(cfg):
    for key, s in cfg["seasons"].items():
        assert (ROOT / s["climate_file"]).exists() and (ROOT / s["obs_file"]).exists(), key
        clim, _ = read_climate_csv(str(ROOT / s["climate_file"]), 60)
        assert clim["timestamp"].iloc[0] == pd.Timestamp(s["climate_start"]), key


def test_held_out_seasons_not_evaluated(cfg, ev):
    held = {k for k, s in cfg["seasons"].items() if s["role"] == "held_out"}
    assert held == {"xylem2022", "hoog2018", "hoog2019"}
    assert not held & set(ev)


def test_hoog_yield_uses_unique_stems():
    q = json.loads((DATA / "quality.json").read_text(encoding="utf-8"))
    y = q["hoog2018"]["observations"]["yield"]
    assert y["stems"] == 178 and 10 < y["season_total_kg_per_stem"]["mean"] < 20


def test_increment_variables_compared_as_differences(cfg):
    obs = load_obs(cfg, "xylem2022")
    inc = obs[obs["variable"].isin(["stem_inc_cm", "nodes_inc"])]
    assert len(inc) > 0 and inc["ref_date"].notna().all() and (inc["date"] > inc["ref_date"]).all()
    _, daily, _, _ = run_season(cfg, "xylem2022")          # yalnız yapı testi: karşılaştırma metrikleri bakılmaz
    t = compare(daily, obs)
    d = daily.set_index("date")
    r = t[t["variable"] == "stem_inc_cm"].iloc[0]
    ref = inc[inc["variable"] == "stem_inc_cm"].iloc[0]["ref_date"]
    assert r["sim"] == pytest.approx(d.loc[r["date"], "height_cm"] - d.loc[ref, "height_cm"])
