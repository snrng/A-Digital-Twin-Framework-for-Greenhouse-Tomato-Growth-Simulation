import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sera.config import load_config  # noqa: E402
from sera.simulation import run_scenario  # noqa: E402
from sera.structure import (axiom, derive, growth_step, interpret, is_truss_node, leaf_area_step,  # noqa: E402
                            lstring, plant_at_day, prune_to_lai, pruning_step, truss_count)


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def daily(cfg):
    return run_scenario(cfg, {"key": "baseline"})[1]


@pytest.fixture(scope="module")
def words(cfg, daily):
    return derive(daily, cfg)


# --- Üretim kuralları (yeniden yazım) ----------------------------------------
def test_truss_rule_every_fourth_node():
    """J99 s.256: ilk salkımdan sonra her dördüncü düğüm salkım (3 yaprak + 1 salkım)."""
    s = {"first_truss_node": 8, "leaves_per_truss": 3}
    assert [n for n in range(1, 25) if is_truss_node(n, s)] == [8, 12, 16, 20, 24]
    assert truss_count(7, s) == 0 and truss_count(8, s) == 1 and truss_count(24, s) == 5


def test_growth_step_rewrites_apex_and_ages():
    s = {"first_truss_node": 2, "leaves_per_truss": 1, "init_tt_per_node": 10.0}
    w = axiom(1, s)
    assert lstring(w) == "I(1,0) [ L(1,0,0cm²) ] A"
    w = growth_step(w, 5.0, [2, 3], s)
    assert lstring(w) == "I(1,5) [ L(1,5,0cm²) ] I(2,0) [ T(1,2,0) ] I(3,0) [ L(3,0,0cm²) ] A"
    w = growth_step(w, 5.0, [], s)
    assert [m[2] for m in w if m[0] == "I"] == [10.0, 5.0, 5.0]


def test_pruning_and_empty_branch_removal():
    w = [("I", 1, 0), ("[",), ("L", 1, 0, 0.1), ("]",), ("I", 2, 0), ("[",), ("L", 2, 0, 0.1), ("]",), ("A",)]
    out = pruning_step(w, 1)
    assert [m[0] for m in out] == ["I", "I", "[", "L", "]", "A"]
    assert prune_to_lai(w, 0.15) == out          # en eski yaprak gider, en genç asla


def test_leaf_area_rule_gives_deficit_to_youngest_leaf():
    w = [("L", 1, 50, 0.2), ("L", 2, 10, 0.05)]
    out = leaf_area_step(w, 0.3)
    assert out[0][3] == 0.2 and out[1][3] == pytest.approx(0.1)


# --- Türetim ve TOMGRO ile eşleşme -------------------------------------------
@pytest.mark.parametrize("day", [0, 1, 15, 40, 80, 120])
def test_nodes_match_tomgro_N(cfg, daily, words, day):
    w = words[day]
    n = int(math.floor(daily.set_index("day").loc[day, "N"]))
    assert sum(1 for m in w if m[0] == "I") == n
    assert sum(1 for m in w if m[0] == "T") == truss_count(n, cfg["structure"])
    assert sorted(m[2] for m in w if m[0] == "T") == [k for k in range(1, n + 1) if is_truss_node(k, cfg["structure"])]


@pytest.mark.parametrize("day", [0, 15, 40, 80, 112, 113, 114, 120])
def test_leaf_area_equals_lai(cfg, daily, words, day):
    row = daily.set_index("day").loc[day]
    area = sum(m[3] for m in words[day] if m[0] == "L")
    assert cfg["tomgro"]["rho"] * area == pytest.approx(row["LAI"], rel=1e-9)


def test_mature_leaf_area_is_constant(words):
    """Olgun bir yaprağın alanı, sonraki günlerde yeniden ölçeklenmez."""
    def area(i, k):
        return next(m[3] for m in words[i] if m[0] == "L" and m[1] == k)
    vals = [area(i, 10) for i in (40, 60, 80, 100)]
    assert max(vals) - min(vals) < 1e-12


def test_no_pruning_before_laimax(cfg, daily, words):
    first_full = int(daily.loc[daily["LAI"] >= cfg["tomgro"]["LAImax"] - 1e-12, "day"].iloc[0])
    for i in range(0, first_full + 1):
        n = int(math.floor(daily.set_index("day").loc[i, "N"]))
        expected = n - truss_count(n, cfg["structure"])
        assert sum(1 for m in words[i] if m[0] == "L") == expected


def test_pruning_after_laimax(cfg, daily, words):
    n = int(math.floor(daily["N"].iloc[-1]))
    leaves_without_pruning = n - truss_count(n, cfg["structure"])
    assert sum(1 for m in words[-1] if m[0] == "L") < leaves_without_pruning


def test_ages_advance_by_thermal_time(daily, words):
    dtt = float(daily.set_index("day").loc[51, "tt_day"])
    a = {m[1]: m[2] for m in words[50] if m[0] == "I"}
    b = {m[1]: m[2] for m in words[51] if m[0] == "I"}
    for k in a:
        assert b[k] - a[k] == pytest.approx(dtt)


# --- Yorumlama -----------------------------------------------------------------
def test_interpretation_reads_only_the_word(cfg, daily, words):
    row = daily.set_index("day").loc[90]
    pl = interpret(words[90], row, cfg, 90)
    assert pl.n_nodes == sum(1 for m in words[90] if m[0] == "I")
    assert pl.n_leaves == sum(1 for m in words[90] if m[0] == "L")
    assert pl.leaf_area_per_m2(cfg["tomgro"]["rho"]) == pytest.approx(row["LAI"])


def test_height_monotonic_and_bounded(cfg, daily):
    h = daily["height_cm"].to_numpy()
    assert (np.diff(h) >= -1e-9).all()
    assert (h <= np.floor(daily["N"]) * cfg["structure"]["internode_max_cm"] + 1e-9).all()


@pytest.mark.parametrize("day", [60, 90, 120])
def test_fruit_distribution_conserves_mass(cfg, daily, day):
    pl = plant_at_day(daily, day, cfg)
    row = daily.set_index("day").loc[day]
    rho = cfg["tomgro"]["rho"]
    assert sum(t[3] for t in pl.trusses) == pytest.approx(row["Wf"] / rho)
    assert sum(t[4] for t in pl.trusses) == pytest.approx(row["Wm"] / rho)


def test_ripening_starts_from_bottom(cfg, daily):
    pl = plant_at_day(daily, 120, cfg)
    frac = [wm / wf if wf > 0 else 0 for *_, wf, wm in pl.trusses]
    assert all(a >= b - 1e-12 for a, b in zip(frac, frac[1:]))
