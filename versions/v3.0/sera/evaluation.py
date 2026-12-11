"""
v3: ölçülmüş sezonlarda modelin çalıştırılması, ölçümle karşılaştırma, kalibrasyon.

Tasarım (README "v3 evaluation"):
- Kalibrasyon: Hoogstraten 2020 (uzun sezon, 12 bitki, haftalık). Bağımsız test: KU Leuven 2021
  (farklı sera, yoğunluk, lamba; parametreler DEĞİŞTİRİLMEDEN). Šalagovič ve ark. (2025) da bitki
  büyümesini 2021'de doğrulamıştır → sonuçlar onların değerleriyle karşılaştırılabilir.
- Model, ilk ölçüm gününden ölçülen düğüm sayısıyla başlatılır. LAI0 TOMGRO'nun kendi düğüm–yaprak
  alanı ilişkisinden (J99 eş. 4'ün N üzerinden integrali), W0 = W_per_LAI × LAI0 (varsayım).
- Gövde boyu "ilk ölçüm + o günden beri modelin hesapladığı uzama" olarak karşılaştırılır
  (ölçüm de işaretlenen noktadan itibaren toplam uzamadır; Šalagovič ve ark. 2025).
- Karşılaştırılan değişkenler: düğüm (N), gövde boyu, salkım sayısı, LAI (yalnız 2020).
  Bu dört değişken TOMGRO'da yalnızca sıcaklığa bağlıdır → ışık girdisindeki belirsizlik (τ, lamba)
  bunları etkilemez. Biyokütle ve verim bu sürümde doğrulanmaz.
"""

from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from sera.climate_io import read_climate_csv
from sera.config import PROJECT_DIR
from sera.simulation import run_scenario
from sera.structure import structure_summary

VARIABLES = {
    "nodes": {"label": "Nodes on main stem", "unit": "-", "sim": "N"},
    "stem_cm": {"label": "Stem length", "unit": "cm", "sim": "stem_cm"},
    "trusses": {"label": "Trusses", "unit": "-", "sim": "n_trusses"},
    "lai": {"label": "Leaf area index", "unit": "m²/m²", "sim": "LAI"},
    # artış değişkenleri (2022): ref_date'ten bu yana değişim; model de aynı şekilde farkla karşılaştırılır
    "nodes_inc": {"label": "New nodes since segment start", "unit": "-", "sim": "N"},
    "stem_inc_cm": {"label": "Stem elongation since segment start", "unit": "cm", "sim": "height_cm"},
    # yalnız ışığı ölçülmüş sezonlarda anlamlı (v3.0'da değerlendirilmez)
    "yield_fresh_kg_m2": {"label": "Cumulative fresh yield", "unit": "kg/m²", "sim": "fresh_yield_kg_m2"},
}
EVALUATED_ROLES = ("calibration", "test")       # held_out sezonlar v3.0'da çalıştırılmaz

# Kalibre edilen parametreler (sırayla; Šalagovič ve ark. 2025 de aynı sırayı izler: düğüm → gövde → yaprak)
CALIBRATED = [
    ("tomgro", "Nm", "nodes"),
    ("tomgro", "delta", "lai"),
    ("tomgro", "LAImax", "lai"),
    ("structure", "internode_max_cm", "stem_cm"),
    ("structure", "internode_a50", "stem_cm"),
    ("structure", "first_truss_node", "trusses"),
]

_CLIMATE_CACHE: Dict[str, Tuple[pd.DataFrame, Dict]] = {}


def _path(p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else PROJECT_DIR / q


def load_climate(cfg: Dict, key: str) -> Tuple[pd.DataFrame, Dict]:
    f = str(_path(cfg["seasons"][key]["climate_file"]))
    if f not in _CLIMATE_CACHE:
        clim, info = read_climate_csv(f, cfg["simulation"]["interval_minutes"], cfg["climate"]["co2_default_ppm"],
                                      cfg["climate"]["max_gap_steps"])
        info["name"] = Path(f).name
        _CLIMATE_CACHE[f] = (clim, info)
    clim, info = _CLIMATE_CACHE[f]
    return clim.copy(), dict(info)


def load_obs(cfg: Dict, key: str) -> pd.DataFrame:
    obs = pd.read_csv(_path(cfg["seasons"][key]["obs_file"]))
    obs["date"] = pd.to_datetime(obs["date"])
    if "ref_date" in obs:
        obs["ref_date"] = pd.to_datetime(obs["ref_date"])
    return obs


def apply_params(cfg: Dict, params: Optional[Dict]) -> Dict:
    c = copy.deepcopy(cfg)
    for (sec, name), v in (params or {}).items():
        c[sec][name] = int(round(v)) if name == "first_truss_node" else float(v)
    return c


def lai_from_nodes(N0: float, p: Dict, rho: float) -> float:
    """J99 eş. 4'ün (λ = 1) N üzerinden integrali: dikimdeki N=init.N, LAI=init.LAI'den N0'a."""
    b, Nb, d = p["beta"], p["Nb"], p["delta"]
    n_tr = p["init"]["N"]
    f = lambda n: math.log1p(math.exp(b * (n - Nb)))  # noqa: E731
    return min(p["LAImax"], p["init"]["LAI"] + rho * d / b * (f(N0) - f(n_tr)))


def season_config(cfg: Dict, key: str, obs: pd.DataFrame) -> Dict:
    s = cfg["seasons"][key]
    c = copy.deepcopy(cfg)
    c["tomgro"]["rho"] = float(s["rho"])
    start = pd.Timestamp(s["start_date"])
    n0 = obs[obs["variable"].isin(["nodes", "nodes_init"]) & (obs["date"] == start)]["mean"]
    if n0.empty:
        raise ValueError(f"{key}: no node observation on the start date {s['start_date']}")
    N0 = float(n0.iloc[0])
    LAI0 = lai_from_nodes(N0, c["tomgro"], c["tomgro"]["rho"])
    c["tomgro"]["init"] = {"N": N0, "LAI": LAI0, "W": c["evaluation"]["W_per_LAI"] * LAI0, "Wf": 0.0, "Wm": 0.0}
    c["day_period"] = {"definition": "solar", "par_threshold": 0.0, "start_hour": 6, "end_hour": 18}
    c["climate"]["source"] = "file"
    return c


def run_season(cfg: Dict, key: str, params: Optional[Dict] = None, tomgro_daily: Optional[pd.DataFrame] = None):
    """(saatlik iklim, günlük tablo [date + stem_cm], başlangıç ayarları) döndürür."""
    obs = load_obs(cfg, key)
    c = season_config(apply_params(cfg, params), key, obs)
    clim, info = load_climate(c, key)
    start = pd.Timestamp(c["seasons"][key]["start_date"])
    clim = clim[clim["timestamp"] >= start].reset_index(drop=True)
    clim["day"] = np.arange(len(clim)) / 24.0
    if tomgro_daily is None:
        h, daily = run_scenario(c, {"key": key}, clim)
    else:  # yalnız yapı parametreleri değiştiyse TOMGRO'yu yeniden koşma
        h = clim
        daily = tomgro_daily.drop(columns=[x for x in ("height_cm", "n_trusses", "n_leaves", "lai_scale_c",
                                                       "n_modules", "stem_cm") if x in tomgro_daily])
        daily = daily.merge(structure_summary(daily, c), on="day", how="left")
    daily["date"] = start + pd.to_timedelta(daily["day"], unit="D")
    stem0 = obs[(obs["variable"] == "stem_cm") & (obs["date"] == start)]["mean"]
    stem0 = float(stem0.iloc[0]) if len(stem0) else float(daily["height_cm"].iloc[0])
    daily["stem_cm"] = stem0 + daily["height_cm"] - daily["height_cm"].iloc[0]
    info["season"] = key
    return h, daily, c, info


def compare(daily: pd.DataFrame, obs: pd.DataFrame) -> pd.DataFrame:
    """Ölçüm tarihlerinde model değerleri (uzun tablo)."""
    rows = []
    d = daily.set_index("date")
    for _, r in obs.iterrows():
        if r["date"] not in d.index or r["variable"] not in VARIABLES:
            continue
        col = VARIABLES[r["variable"]]["sim"]
        sim = float(d.loc[r["date"], col])
        ref = r.get("ref_date") if "ref_date" in r.index else None
        if ref is not None and not pd.isna(ref):
            if ref not in d.index:
                continue
            sim -= float(d.loc[ref, col])
        rows.append({"date": r["date"], "variable": r["variable"], "obs": r["mean"], "obs_sd": r["sd"],
                     "n": r["n"], "sim": sim})
    return pd.DataFrame(rows)


def metrics(table: pd.DataFrame, skip_first: bool = True) -> pd.DataFrame:
    """Değişken başına RMSE, bias (model − ölçüm), NSE (= R², 1 − SSres/SStot), açıklanan varyans.
    skip_first: başlangıç günü (model ölçümle başlatıldığı için) hesaba katılmaz."""
    rows = []
    for var, g in table.groupby("variable", sort=False):
        if var not in VARIABLES or var == "nodes_init":
            continue
        g = g.sort_values("date")
        if skip_first and var in ("nodes", "stem_cm"):
            g = g.iloc[1:]
        if len(g) < 2:
            continue
        e = g["sim"] - g["obs"]
        sst = float(((g["obs"] - g["obs"].mean()) ** 2).sum())
        rows.append({"variable": var, "label": VARIABLES[var]["label"], "unit": VARIABLES[var]["unit"],
                     "n_dates": len(g), "RMSE": float(np.sqrt((e ** 2).mean())), "bias": float(e.mean()),
                     "rel_RMSE_pct": float(100 * np.sqrt((e ** 2).mean()) / g["obs"].mean()),
                     "NSE": 1 - float((e ** 2).sum()) / sst if sst > 0 else np.nan,
                     "explained_var": 1 - float(e.var(ddof=0)) / float(g["obs"].var(ddof=0))
                     if g["obs"].var(ddof=0) > 0 else np.nan})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Kalibrasyon — sıralı, her adımda 1–2 parametre (açıklanabilir; tanımlanabilirlik sorunu az)
# ---------------------------------------------------------------------------
def _sse(cfg, key, params, var, tomgro_daily=None):
    _, daily, _, _ = run_season(cfg, key, params, tomgro_daily)
    t = compare(daily, load_obs(cfg, key))
    t = t[t["variable"] == var]
    if var in ("nodes", "stem_cm"):
        t = t.sort_values("date").iloc[1:]
    return float(((t["sim"] - t["obs"]) ** 2).sum())


def calibrate(cfg: Dict, key: str = "xylem2020", log=print) -> Dict:
    from scipy.optimize import minimize, minimize_scalar

    params: Dict = {}
    b = cfg["calibration_bounds"]

    r = minimize_scalar(lambda x: _sse(cfg, key, {**params, ("tomgro", "Nm"): x}, "nodes"),
                        bounds=tuple(b["Nm"]), method="bounded", options={"xatol": 1e-4})
    params[("tomgro", "Nm")] = float(r.x)
    log(f"Nm = {r.x:.4f}  (nodes SSE {r.fun:.2f})")

    x0 = [cfg["tomgro"]["delta"], max(cfg["tomgro"]["LAImax"], b["LAImax"][0])]
    r = minimize(lambda x: _sse(cfg, key, {**params, ("tomgro", "delta"): x[0], ("tomgro", "LAImax"): x[1]}, "lai"),
                 x0, method="Nelder-Mead", bounds=[tuple(b["delta"]), tuple(b["LAImax"])],
                 options={"xatol": 1e-4, "fatol": 1e-4, "maxiter": 200})
    params[("tomgro", "delta")], params[("tomgro", "LAImax")] = map(float, r.x)
    log(f"delta = {r.x[0]:.4f}, LAImax = {r.x[1]:.3f}  (LAI SSE {r.fun:.3f})")

    _, base, _, _ = run_season(cfg, key, params)          # TOMGRO artık sabit → yalnız yapı
    x0 = [cfg["structure"]["internode_max_cm"], cfg["structure"]["internode_a50"]]
    r = minimize(lambda x: _sse(cfg, key, {**params, ("structure", "internode_max_cm"): x[0],
                                           ("structure", "internode_a50"): x[1]}, "stem_cm", base),
                 x0, method="Nelder-Mead", bounds=[tuple(b["internode_max_cm"]), tuple(b["internode_a50"])],
                 options={"xatol": 1e-3, "fatol": 1e-2, "maxiter": 200})
    params[("structure", "internode_max_cm")], params[("structure", "internode_a50")] = map(float, r.x)
    log(f"internode_max_cm = {r.x[0]:.3f}, internode_a50 = {r.x[1]:.1f}  (stem SSE {r.fun:.1f})")

    lo, hi = b["first_truss_node"]
    sse = {n: _sse(cfg, key, {**params, ("structure", "first_truss_node"): n}, "trusses", base)
           for n in range(int(lo), int(hi) + 1)}
    n1 = min(sse, key=sse.get)
    params[("structure", "first_truss_node")] = n1
    log(f"first_truss_node = {n1}  (trusses SSE {sse[n1]:.2f})")
    return params


def params_to_toml(params: Dict, header: str) -> str:
    lines = [f"# {h}" for h in header.splitlines()]
    for sec in ("tomgro", "structure"):
        lines.append(f"\n[{sec}]")
        for (s, k), v in params.items():
            if s == sec:
                lines.append(f"{k} = {int(v) if k == 'first_truss_node' else round(float(v), 5)}")
    return "\n".join(lines) + "\n"


def load_calibrated(path: Optional[Path] = None) -> Dict:
    """config/calibrated.toml → {(bölüm, ad): değer}. Dosya yoksa boş."""
    try:
        import tomllib as _t
    except ModuleNotFoundError:  # pragma: no cover
        import tomli as _t  # type: ignore
    p = Path(path) if path else PROJECT_DIR / "config" / "calibrated.toml"
    if not p.exists():
        return {}
    with open(p, "rb") as fh:
        d = _t.load(fh)
    return {(sec, k): v for sec in ("tomgro", "structure") for k, v in d.get(sec, {}).items()}


def evaluate_all(cfg: Dict, params: Optional[Dict] = None, roles=EVALUATED_ROLES) -> Dict:
    """Her sezon için: günlük tablo, karşılaştırma ve metrikler (varsayılan ve kalibre parametrelerle).
    Yalnız 'roles' içindeki sezonlar çalıştırılır (held_out sezonlar dokunulmadan kalır)."""
    out = {}
    for key in [k for k, s in cfg["seasons"].items() if s["role"] in roles]:
        res = {}
        for tag, pr in (("default", None), ("calibrated", params)):
            if tag == "calibrated" and not params:
                continue
            h, daily, c, info = run_season(cfg, key, pr)
            t = compare(daily, load_obs(cfg, key))
            res[tag] = {"hourly": h, "daily": daily, "cfg": c, "climate_info": info, "table": t,
                        "metrics": metrics(t)}
        out[key] = res
    return out
