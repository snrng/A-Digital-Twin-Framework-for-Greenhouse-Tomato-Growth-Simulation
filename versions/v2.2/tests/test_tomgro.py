import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sera.config import load_config, validate  # noqa: E402
from sera.simulation import run_all, run_scenario  # noqa: E402
from sera.tomgro import (D_F, TomgroState, canopy_pg_rate, f_F, f_N, f_R, g_abort, pgred,  # noqa: E402
                         quantum_efficiency, step_day)


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def p(cfg):
    return cfg["tomgro"]


@pytest.fixture(scope="module")
def results(cfg):
    return run_all(cfg, with_v1=False)


# --- Yardımcı fonksiyonlar: kaynaktaki değerler -------------------------------
def test_f_N_reduced_spreadsheet(p):
    """S16 eş. 2: min(1, 0.25 + 0.025T, 2.5 − 0.05T); 12 °C'de J91 Tablo 3 ile aynı (0.55)."""
    f = p["functions"]
    assert float(f_N(12.0, f)) == pytest.approx(0.55)
    assert float(f_N(30.0, f)) == pytest.approx(1.0)
    assert float(f_N(50.0, f)) == pytest.approx(0.0)
    assert float(f_N(20.0, f)) == pytest.approx(0.75)
    assert float(f_N(-20.0, f)) == 0.0


def test_f_N_1991_table(p):
    f = dict(p["functions"], fN_source="tomgro_1991")
    assert float(f_N(9.0, f)) == 0.0 and float(f_N(12.0, f)) == pytest.approx(0.55)
    assert float(f_N(28.0, f)) == pytest.approx(1.0) and float(f_N(20.0, f)) == pytest.approx(0.775)


def test_pgred_1991_table(p):
    f = p["functions"]
    assert float(pgred(9.0, f)) == pytest.approx(0.67)
    assert float(pgred(20.0, f)) == 1.0
    assert float(pgred(31.5, f)) == pytest.approx(0.5)
    assert float(pgred(35.0, f)) == 0.0


def test_quantum_efficiency(p):
    assert float(quantum_efficiency(23.0, p)) == pytest.approx(0.084 * (1 - 0.143))
    q = dict(p, functions=dict(p["functions"], qe_source="constant"))
    assert float(quantum_efficiency(23.0, q)) == pytest.approx(0.0645)


def test_g_abort(p):
    f, Tc = p["functions"], p["Tcrit"]
    assert g_abort(20.0, Tc, f) == 1.0
    assert g_abort(Tc + 2, Tc, f) == pytest.approx(0.692)
    assert g_abort(40.0, Tc, f) == pytest.approx(0.09)  # S16 tabanı


def test_fR_fF_DF(p):
    f = p["functions"]
    assert f_R(10, f) == pytest.approx(0.18 - 0.0032 * 10)
    assert f_R(60, f) == pytest.approx(0.02)
    assert f_F(24.0, f) == pytest.approx(1.0) and f_F(8.0, f) == 0.0
    assert D_F(9.0, p) == 0.0 and D_F(30.0, p) == pytest.approx(p["DFmax"])


def test_parameters_match_jones_1999(p):
    """J99 Tablo 4 (Gainesville) ve s.260; J91 Tablo 1."""
    expected = {"delta": 0.038, "beta": 0.169, "Nb": 16.0, "alphaF": 0.80, "nu": 0.135, "NFF": 22.0,
                "Tcrit": 24.4, "KF": 5.0, "DFmax": 0.08, "Nm": 0.5, "p1": 2.0, "rm": 0.016,
                "tau": 0.0693, "D": 2.593, "K": 0.58, "m": 0.1, "Q10": 1.4, "E": 0.70}
    for k, v in expected.items():
        assert p[k] == pytest.approx(v), k
    assert p["init"] == {"N": 6.0, "LAI": 0.006, "W": 0.28, "Wf": 0.0, "Wm": 0.0}


# --- Fotosentez ------------------------------------------------------------
def test_no_photosynthesis_at_night(p):
    assert float(canopy_pg_rate(0.0, 20.0, 800.0, 3.0, p)) == pytest.approx(0.0)


def test_D_unit_conversion():
    # 1 µmol CO2/m²/s × 86 400 s × 30 g/mol × 1e-6 mol/µmol
    assert 86400 * 30 * 1e-6 == pytest.approx(2.593, abs=0.002)


def test_pg_increases_with_light_co2_lai(p):
    base = float(canopy_pg_rate(500, 22, 800, 2.0, p))
    assert float(canopy_pg_rate(800, 22, 800, 2.0, p)) > base
    assert float(canopy_pg_rate(500, 22, 1000, 2.0, p)) > base
    assert float(canopy_pg_rate(500, 22, 800, 3.0, p)) > base


def test_hourly_below_daily_mean(cfg):
    """Işık yanıtı içbükey → günlük ortalama ışıkla hesap (yayında yok) fotosentezi fazla tahmin eder."""
    c2 = copy.deepcopy(cfg)
    c2["tomgro"]["photosynthesis_integration"] = "daily_mean"
    _, a = run_scenario(cfg, {"key": "baseline"})
    _, b = run_scenario(c2, {"key": "baseline"})
    assert a["W"].iloc[-1] < b["W"].iloc[-1]


# --- Durum dinamiği --------------------------------------------------------
def test_mass_balance_every_day(results, p):
    d = results["daily"]
    assert (d["W"] >= d["Wf"] - 1e-9).all()          # bitkisel kütle eksiye düşmez (kendiliğinden, sınırsız)
    assert (d["Wf"] >= d["Wm"] - 1e-9).all()
    assert (d["Wm"] >= 0).all()
    assert (d["LAI"] <= p["LAImax"] + 1e-12).all()
    assert not d["veg_mass_negative"].fillna(False).any()
    for _, g in d.groupby("scenario"):
        assert (np.diff(g["N"]) >= 0).all()


def test_biomass_can_decrease_in_the_dark(p):
    """J99 eş. 5 ve 9: fotosentez yokken solunum biyokütleyi azaltır (yapay alt sınır yok)."""
    s = TomgroState(30, 2.0, 300.0, 50.0, 10.0)
    s2, d = step_day(s, np.zeros(24), np.full(24, 22.0), np.full(24, 800.0), p, 60)
    assert d["Pg"] == 0.0 and d["Rm"] > 0
    assert s2.W < s.W and s2.Wf == s.Wf
    clip = dict(p, clip_negative_growth=True)
    s3, _ = step_day(s, np.zeros(24), np.full(24, 22.0), np.full(24, 800.0), clip, 60)
    assert s3.W == s.W                                # J91 seçeneği: kütle azalmaz


def test_fruit_thresholds(results, p):
    d = results["daily"].copy()
    # Bir günün Wf artışı, o günün BAŞINDAKİ N'ye göre belirlenir
    d["N_prev"] = d.groupby("scenario")["N"].shift(1)
    d = d.dropna(subset=["N_prev"])
    assert (d.loc[d["N_prev"] <= p["NFF"], "dWf"] == 0).all()
    assert (d.loc[d["N_prev"] <= p["NFF"] + p["KF"], "dWm"] == 0).all()


def test_monotonic_light_and_co2(results):
    s = results["summary"].set_index("scenario")
    assert s.loc["low_light", "W"] < s.loc["baseline", "W"] < s.loc["high_light", "W"]
    assert s.loc["co2_400", "W"] < s.loc["baseline", "W"] < s.loc["co2_1000", "W"]
    assert s.loc["low_light", "Wm"] < s.loc["baseline", "Wm"] < s.loc["high_light", "Wm"]


def test_light_and_co2_do_not_change_development(results):
    s = results["summary"].set_index("scenario")
    for k in ("low_light", "high_light", "co2_400", "co2_1000"):
        assert s.loc[k, "N"] == pytest.approx(s.loc["baseline", "N"])


def test_reproducible(cfg):
    _, a = run_scenario(cfg, {"key": "baseline"})
    _, b = run_scenario(cfg, {"key": "baseline"})
    assert np.allclose(a["W"], b["W"])


def test_plausible_yield(results):
    """Makullük kontrolü (doğrulama değil): 120 günde referans taze verim 3–10 kg/m²."""
    s = results["summary"].set_index("scenario")
    assert 3.0 <= s.loc["baseline", "fresh_yield_kg_m2"] <= 10.0


def test_gainesville_1994_cool_treatment(cfg):
    """J99 Şekil 1, serin işlem: makaledeki iklim özetiyle LAI, W, Wf, Wm makale simülasyonunun ±%15'i içinde."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validation"))
    from gainesville_1994 import compare
    for name, var, ours, sim, obs, diff in compare(cfg):
        if name == "cool":
            assert abs(diff) <= 15, (var, ours, sim)


def test_regression_snapshot(results):
    """Referans değerler: kaynak parametreleri, gece PAR = 0, biyokütle sınırı yok (sentetik iklim, 120 gün)."""
    s = results["summary"].set_index("scenario")
    assert s.loc["baseline", "N"] == pytest.approx(54.00, abs=0.01)
    assert s.loc["baseline", "W"] == pytest.approx(1045.16, abs=0.05)
    assert s.loc["baseline", "Wm"] == pytest.approx(344.98, abs=0.05)


def test_single_step_no_fruit_early(p):
    s0 = TomgroState.initial(p)
    I = np.r_[np.zeros(6), np.full(12, 600.0), np.zeros(6)]
    s1, diag = step_day(s0, I, np.full(24, 22.0), np.full(24, 800.0), p, 60)
    assert s1.N > s0.N and s1.W > s0.W and s1.Wf == 0.0
    assert diag["Tday"] == pytest.approx(22.0)


def test_config_validation(cfg):
    bad = copy.deepcopy(cfg)
    bad["tomgro"]["photosynthesis_integration"] = "weekly"
    with pytest.raises(ValueError):
        validate(bad)
