import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sera.config import load_config  # noqa: E402
from sera.simulation import run_scenario  # noqa: E402
from sera.structure import is_truss_node, lstring, plant_at_day, truss_count  # noqa: E402


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def daily(cfg):
    return run_scenario(cfg, {"key": "baseline"})[1]


@pytest.mark.parametrize("day", [0, 1, 15, 40, 80, 120])
def test_node_and_truss_counts(cfg, daily, day):
    pl = plant_at_day(daily, day, cfg)
    n = int(math.floor(daily.set_index("day").loc[day, "N"]))
    assert pl.n_nodes == n
    assert pl.n_trusses == truss_count(n, cfg["structure"])
    assert pl.n_trusses == sum(is_truss_node(k, cfg["structure"]) for k in range(1, n + 1))


@pytest.mark.parametrize("day", [0, 15, 40, 80, 120])
def test_leaf_area_matches_lai(cfg, daily, day):
    pl = plant_at_day(daily, day, cfg)
    assert pl.leaf_area_per_m2(cfg["tomgro"]["rho"]) == pytest.approx(pl.lai, rel=1e-9)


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
    assert all(wm <= wf + 1e-12 for *_, wf, wm in pl.trusses)


def test_ripening_starts_from_bottom(cfg, daily):
    pl = plant_at_day(daily, 120, cfg)
    frac = [wm / wf if wf > 0 else 0 for *_, wf, wm in pl.trusses]
    assert all(a >= b - 1e-12 for a, b in zip(frac, frac[1:]))


def test_ages_advance_by_thermal_time(cfg, daily):
    a = plant_at_day(daily, 50, cfg)
    b = plant_at_day(daily, 51, cfg)
    dtt = float(daily.set_index("day").loc[51, "tt_day"])
    for (k1, age1, _), (k2, age2, _) in zip(a.internodes, b.internodes):
        assert k1 == k2 and age2 - age1 == pytest.approx(dtt)


def test_pruning_keeps_n_keep(cfg, daily):
    pl = plant_at_day(daily, 120, cfg)
    assert pl.n_leaves == min(cfg["structure"]["n_keep"], pl.n_nodes)


def test_truss_rule():
    s = {"first_truss_node": 8, "leaves_per_truss": 3}
    assert [n for n in range(1, 21) if is_truss_node(n, s)] == [8, 11, 14, 17, 20]
    assert truss_count(7, s) == 0 and truss_count(8, s) == 1 and truss_count(20, s) == 5


def test_lstring():
    s = {"first_truss_node": 2, "leaves_per_truss": 2}
    assert lstring(4, s) == "I(1) L(1) I(2) L(2) [T(1)] I(3) L(3) I(4) L(4) [T(2)] A"
