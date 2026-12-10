import copy
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sera.config import load_config, _validate  # noqa: E402
from sera.growth import GrowthModel  # noqa: E402
from sera.simulation import run_all, run_scenario  # noqa: E402
from sera.structure import (build_geometry, drawn_height, expand, original_depth_from_height,  # noqa: E402
                            stage_from_height)


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def results(cfg):
    return run_all(cfg)


# --- Orijinal davranışın korunduğu (regresyon) ------------------------------
@pytest.mark.parametrize("key,expected", [("baseline", 82.11), ("cool", 67.33), ("hot", 65.56)])
def test_matches_original_repo(results, key, expected):
    """Değerler, orijinal repodaki PlantGrowthModel + GreenhouseEnvironment ile tohum 42'de üretildi."""
    s = results["summary"].set_index("scenario")
    assert s.loc[key, "final_height_cm"] == pytest.approx(expected, abs=0.01)


def test_reproducible(cfg):
    a = run_scenario(cfg, {"key": "baseline"})
    b = run_scenario(cfg, {"key": "baseline"})
    assert np.allclose(a["plant_height"], b["plant_height"])


def test_height_monotonic_and_bounded(results, cfg):
    for _, d in results["hourly"].groupby("scenario"):
        h = d["plant_height"].values
        assert np.all(np.diff(h) >= 0)
        assert h[-1] < cfg["growth"]["max_height"]


def test_scenario_ordering(results):
    s = results["summary"].set_index("scenario")["final_height_cm"]
    assert s["baseline"] > s["cool"] and s["baseline"] > s["hot"]
    assert s["high_light"] > s["baseline"] > s["low_light"]
    assert s["hot_low_light"] < min(s["hot"], s["low_light"])


# --- Yanıt fonksiyonları ----------------------------------------------------
def test_temperature_factor(cfg):
    m = GrowthModel(cfg["growth"])
    assert m.f_temp(5) == 0 and m.f_temp(40) == 0
    assert m.f_temp(22) == 1
    assert m.f_temp(14) == pytest.approx(0.5)
    assert m.f_temp(32) == pytest.approx(0.5)


def test_light_weight_one_removes_night_growth(cfg):
    p = copy.deepcopy(cfg["growth"])
    p["light_weight"] = 1.0
    r = GrowthModel(p).step(22, 70, 800, 0.0, 1 / 24, 10.0)
    assert r["growth_cm"] == 0.0


# --- Yapı bağlantısı --------------------------------------------------------
def test_lsystem_symbols_match_original(cfg):
    # Kuşak izleme sembol dizisini değiştirmemeli (orijinal üretecin çıktısı)
    s = "X"
    for _ in range(3):
        s = "".join({"X": "F[+X][-X]FX", "F": "FF"}.get(c, c) for c in s)
    toks = expand("X", cfg["structure"]["rules"], 3)
    assert "".join(t for t, _ in toks) == s


def test_stage_is_continuous(cfg):
    h = np.linspace(0, 200, 4001)
    s = np.array([stage_from_height(v, cfg["structure"]) for v in h])
    assert np.all(np.diff(s) >= 0)
    assert np.max(np.diff(s)) < 0.01  # sert eşik yok


def test_original_thresholds_jump():
    assert original_depth_from_height(19.9) == 1 and original_depth_from_height(20.0) == 2


@pytest.mark.parametrize("h", [5, 19.9, 20.1, 59, 61, 119.9, 120.1, 180])
def test_drawn_height_equals_simulated(cfg, h):
    g = build_geometry(h, cfg["structure"])
    assert drawn_height(g) == pytest.approx(h, rel=1e-6)


def test_no_visual_jump_across_threshold(cfg):
    a = build_geometry(19.99, cfg["structure"])
    b = build_geometry(20.01, cfg["structure"])
    # yeni segmentler doğar ama boyları ~0: taç genişliği neredeyse aynı kalmalı
    assert abs(a.width_cm - b.width_cm) < 0.5


# --- Ayar ve dışa aktarım ---------------------------------------------------
def test_config_validation(cfg):
    bad = copy.deepcopy(cfg)
    bad["structure"]["stage_anchors"] = [0, 1]
    with pytest.raises(ValueError):
        _validate(bad)


def test_export(cfg, tmp_path):
    from sera.report import export_all
    small = copy.deepcopy(cfg)
    small["simulation"]["days"] = 10
    res = run_all(small, keys=["baseline", "hot"])
    paths = export_all(small, res, tmp_path)
    assert paths["report"].stat().st_size > 10_000
    assert (tmp_path / "summary.csv").exists()
    assert len(list((tmp_path / "figures").glob("*.png"))) == 8
