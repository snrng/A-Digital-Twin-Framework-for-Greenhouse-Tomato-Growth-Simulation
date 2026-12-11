"""v2.2: toplam PAR girdisi, gündüz dönemi, ölçülmüş iklim dosyası, sürüm/run_id ve yeniden üretilebilirlik."""

import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sera.climate_io import (LIGHTING_NOTE, ClimateFileError, day_period_mask, read_climate_csv,  # noqa: E402
                             to_standard_frame)
from sera.config import DEFAULTS, dump_toml, load_config, loads_config  # noqa: E402
from sera.report import config_text, export_all  # noqa: E402
from sera.simulation import climate_series, run_all, run_scenario  # noqa: E402
from sera.tomgro import TomgroState, step_day  # noqa: E402
from sera.version import VERSION, VERSION_LABEL  # noqa: E402

BASE = {"key": "baseline"}


@pytest.fixture(scope="module")
def cfg():
    return load_config()


def _csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def _hourly_frame(days=2, step_min=60, start="2020-03-01 00:00:00", par=None, temp=None, co2=True):
    ts = pd.date_range(start, periods=int(days * 24 * 60 / step_min), freq=f"{step_min}min")
    h = ts.hour + ts.minute / 60.0
    d = {"timestamp": ts.strftime("%Y-%m-%dT%H:%M:%S"),
         "temperature_C": temp if temp is not None else 20.0 + 3.0 * np.sin(2 * np.pi * (h - 8) / 24),
         "total_par_umol_m2_s": par if par is not None else np.where((h >= 6) & (h < 18), 400.0, 0.0)}
    if co2:
        d["co2_ppm"] = 700.0
    return pd.DataFrame(d)


# --- Geriye uyumluluk ---------------------------------------------------------
def test_v21_results_unchanged(cfg):
    """Lamba yok + 'solar' gündüz tanımı: sonuçlar v2.1 ile birebir aynı."""
    _, d = run_scenario(cfg, BASE)
    last = d.iloc[-1]
    assert (round(last["N"], 2), round(last["W"], 2), round(last["Wm"], 2)) == (54.00, 1045.16, 344.98)


def test_old_config_without_new_sections_loads(cfg):
    old = {k: v for k, v in cfg.items() if k not in ("climate", "day_period")}
    new = loads_config(dump_toml(old))
    assert new["climate"] == DEFAULTS["climate"] and new["day_period"] == DEFAULTS["day_period"]


# --- Işık girdisi -------------------------------------------------------------
def test_climate_has_total_par_and_zero_at_night(cfg):
    c = climate_series(cfg, BASE)
    assert "total_par" in c and "light_intensity" not in c
    h = pd.to_datetime(c["timestamp"]).dt.hour
    assert (c.loc[(h < 6) | (h > 18), "total_par"] == 0).all()


def test_dli_consistent_with_hourly_par(cfg):
    clim, d = run_scenario(cfg, BASE)
    per_day = 24
    for day in (1, 50, 120):
        par = clim["total_par"].iloc[(day - 1) * per_day: day * per_day]
        assert d.loc[d["day"] == day, "dli_mol_m2_d"].item() == pytest.approx(par.sum() * 3600 / 1e6)


# --- Gündüz dönemi --------------------------------------------------------------
def test_solar_day_period_matches_v21_definition(cfg):
    c = climate_series(cfg, BASE)
    m = day_period_mask(c["timestamp"], c["total_par"].to_numpy(), {"definition": "solar", "par_threshold": 0.0})
    assert (m == (c["total_par"] > 0).to_numpy()).all()


def test_fixed_hours_half_open_interval():
    ts = pd.Series(pd.date_range("2020-01-01", periods=24, freq="h"))
    m = day_period_mask(ts, np.zeros(24), {"definition": "fixed_hours", "start_hour": 6, "end_hour": 18})
    assert [h for h in range(24) if m[h]] == list(range(6, 18))      # 18:00 dahil değil


def test_fixed_hours_across_midnight():
    ts = pd.Series(pd.date_range("2020-01-01", periods=24, freq="h"))
    m = day_period_mask(ts, np.zeros(24), {"definition": "fixed_hours", "start_hour": 22, "end_hour": 6})
    assert [h for h in range(24) if m[h]] == [0, 1, 2, 3, 4, 5, 22, 23]


def test_equal_start_end_rejected(cfg):
    ts = pd.Series(pd.date_range("2020-01-01", periods=24, freq="h"))
    with pytest.raises(ValueError):
        day_period_mask(ts, np.zeros(24), {"definition": "fixed_hours", "start_hour": 6, "end_hour": 6})
    bad = json.loads(json.dumps(cfg))
    bad["day_period"].update(definition="fixed_hours", start_hour=6, end_hour=6)
    with pytest.raises(ValueError):
        loads_config(dump_toml(bad))


def test_tday_follows_day_period_not_light(cfg):
    """Gece ışık olsa bile (ör. ölçülmüş veride) Tday, tanımlı gündüz döneminden hesaplanır;
    Td her zaman günün tüm kayıtlarının ortalamasıdır."""
    p = cfg["tomgro"]
    T = np.array([16.0] * 6 + [24.0] * 12 + [16.0] * 6)
    I = np.full(24, 150.0)                             # her saat ışık var
    mask = np.array([False] * 6 + [True] * 12 + [False] * 6)
    _, diag = step_day(TomgroState.initial(p), I, T, np.full(24, 800.0), p, 60, mask)
    assert diag["Tday"] == pytest.approx(24.0)
    assert diag["Td"] == pytest.approx(20.0)
    _, diag_light = step_day(TomgroState.initial(p), I, T, np.full(24, 800.0), p, 60)   # eski tanım: PAR > 0
    assert diag_light["Tday"] == pytest.approx(20.0)


def test_day_period_changes_only_tday_dependent_terms(cfg):
    """Gündüz tanımı fotosentezi değiştirmez (Pg her saat total_par ile)."""
    p = cfg["tomgro"]
    T, I, C = np.full(24, 22.0), np.r_[np.zeros(6), np.full(12, 500.0), np.zeros(6)], np.full(24, 800.0)
    s = TomgroState(30.0, 2.0, 300.0, 50.0, 10.0)
    _, a = step_day(s, I, T, C, p, 60, np.r_[np.zeros(6), np.ones(12), np.zeros(6)].astype(bool))
    _, b = step_day(s, I, T, C, p, 60, np.ones(24, dtype=bool))
    assert a["Pg"] == b["Pg"] and a["Rm"] == b["Rm"]


# --- Ölçülmüş iklim dosyası ---------------------------------------------------
def test_round_trip_file_equals_synthetic(cfg):
    """Sentetik iklimi dosyaya yazıp geri okumak aynı sonuçları vermeli."""
    c30 = json.loads(json.dumps(cfg))
    c30["simulation"]["days"] = 30
    clim = climate_series(c30, BASE)
    data = _csv(to_standard_frame(clim).drop(columns=["scenario"]))
    measured, info = read_climate_csv(data, 60)
    assert info["days"] == 30 and info["co2_source"] == "measured" and info["gap_steps_filled"] == 0
    _, d_syn = run_scenario(c30, BASE)
    _, d_file = run_scenario(c30, {"key": "measured"}, measured)
    cols = ["N", "LAI", "W", "Wf", "Wm", "Td", "Tday", "dli_mol_m2_d", "height_cm"]
    pd.testing.assert_frame_equal(d_syn[cols], d_file[cols])


def test_finer_data_is_averaged():
    f = _hourly_frame(days=1, step_min=5)
    out, info = read_climate_csv(_csv(f), 60)
    assert len(out) == 24 and info["step_minutes_in"] == 5
    assert out["total_par"].iloc[7] == pytest.approx(400.0) and out["total_par"].iloc[2] == 0


def test_short_gap_filled_long_gap_rejected():
    f = _hourly_frame(days=2)
    out, info = read_climate_csv(_csv(f.drop(index=[30, 31])), 60)
    assert info["gap_steps_filled"] == 2 and out["temperature"].notna().all()
    with pytest.raises(ClimateFileError, match="Gap of 5 steps"):
        read_climate_csv(_csv(f.drop(index=range(30, 35))), 60)


def test_trimmed_to_whole_days_and_cleaned():
    f = _hourly_frame(days=3, start="2020-03-01 05:00:00")
    f = pd.concat([f, f.iloc[[10]]])                                 # yinelenen satır
    f.loc[f.index[3], "total_par_umol_m2_s"] = -4.0                   # negatif PAR
    out, info = read_climate_csv(_csv(f), 60)
    assert out["timestamp"].iloc[0] == pd.Timestamp("2020-03-02 00:00:00")
    assert info["days"] == 2 and len(out) == 48
    assert info["duplicates_removed"] == 1 and info["negative_par_clipped"] == 1


def test_missing_co2_uses_labelled_constant():
    out, info = read_climate_csv(_csv(_hourly_frame(co2=False)), 60, co2_default=850.0)
    assert (out["co2"] == 850.0).all() and info["co2_source"].startswith("constant 850")


@pytest.mark.parametrize("change,msg", [
    (lambda f: f.drop(columns=["total_par_umol_m2_s"]), "Missing column"),
    (lambda f: f.iloc[::2], "coarser"),
    (lambda f: f.assign(timestamp="yesterday"), "ISO 8601"),
])
def test_bad_files_rejected(change, msg):
    with pytest.raises(ClimateFileError, match=msg):
        read_climate_csv(_csv(change(_hourly_frame(days=2))), 60)


def test_measured_run_uses_file_length(cfg):
    measured, info = read_climate_csv(_csv(_hourly_frame(days=5)), 60)
    res = run_all(cfg, climate=measured, climate_info=info)
    assert res["cfg"]["simulation"]["days"] == 5 and res["cfg"]["climate"]["source"] == "file"
    assert [s["key"] for s in res["scenarios"]] == ["measured"] and "v1_vs_v2" not in res
    assert res["daily"]["day"].max() == 5 and res["manifest"]["climate_file"]["sha256"] == info["sha256"]


# --- Sürüm, run_id ve yeniden üretilebilirlik -----------------------------------
def test_run_id_changes_with_settings(cfg):
    a = run_all(cfg, keys=["baseline"], with_v1=False)
    b = run_all(cfg, keys=["baseline"], with_v1=False)
    c2 = json.loads(json.dumps(cfg))
    c2["tomgro"]["rho"] = 3.0
    c = run_all(c2, keys=["baseline"], with_v1=False)
    d = run_all(cfg, keys=["baseline", "cool"], with_v1=False)
    assert a["run_id"] == b["run_id"]
    assert len({a["run_id"], c["run_id"], d["run_id"]}) == 3


def test_saved_settings_reproduce_run(cfg):
    a = run_all(cfg, keys=["baseline", "hot"], with_v1=False)
    again = run_all(loads_config(config_text(a["cfg"], a["run_id"])), keys=["baseline", "hot"], with_v1=False)
    assert again["run_id"] == a["run_id"]
    pd.testing.assert_frame_equal(a["daily"], again["daily"])


def test_export_folder_report_and_manifest_agree(cfg, tmp_path):
    c20 = json.loads(json.dumps(cfg))
    c20["simulation"]["days"] = 20
    res = run_all(c20, keys=["baseline", "cool"])
    paths = export_all(c20, res, tmp_path)
    rid = res["run_id"]
    assert paths["dir"].name == f"{VERSION_LABEL}_{rid}"
    man = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    assert man["version"] == VERSION and man["run_id"] == rid
    html = paths["report"].read_text(encoding="utf-8")
    assert f"run {rid}" in html and VERSION_LABEL in html and LIGHTING_NOTE[:40] in html
    used = loads_config(paths["config"].read_text(encoding="utf-8"))
    assert run_all(used, keys=["baseline", "cool"], with_v1=False)["run_id"] == rid
    hourly = pd.read_csv(paths["hourly_climate"], encoding="utf-8-sig")
    for col in ("timestamp", "temperature_C", "total_par_umol_m2_s", "co2_ppm", "is_day_period"):
        assert col in hourly
    daily = pd.read_csv(paths["daily"], encoding="utf-8-sig")
    for col in ("Td", "Tday", "dli_mol_m2_d", "N", "LAI", "W", "Wf", "Wm", "height_cm", "n_leaves", "n_trusses",
                "veg_mass_negative", "day_period_hours"):
        assert col in daily
