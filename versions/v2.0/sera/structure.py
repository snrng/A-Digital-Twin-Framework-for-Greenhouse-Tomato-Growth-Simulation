"""
Yapı modülü — domates L-system (organ yaşları derece-gün ile; Prusinkiewicz ve ark. 2018, böl. 8).

Modüller
    A                  ana gövde ucu (apeks)
    I(k, a)            k. boğum arası, yaş a (°C·gün)
    L(k, a)            k. düğümdeki yaprak
    T(j, a, wf, wm)    j. salkım; kuru madde wf, olgun kısmı wm (g/bitki)

Kurallar (günde bir kez)
    p1 yaşlanma : I(k,a) → I(k, a+ΔTT);  L(k,a) → L(k, a+ΔTT);  T(j,a,·,·) → T(j, a+ΔTT, wf_j, wm_j)
    p2 oluşum   : floor(N) arttıkça her yeni düğüm n için
                  A → I(n,0) L(n,0) [T(j,0,0,0)]? A
                  köşeli parantez yalnızca n == n1 veya (n > n1 ve (n − n1) mod s == 0)
    ΔTT = max(0, Td − T_base).  Yeni düğümlerin zamanını L-system değil TOMGRO'daki N belirler.

Yorumlama (organ büyüme fonksiyonları)
    φ(a; a50, s) = 1 / (1 + e^{−(a − a50)/s})
    boğum arası  ℓ_I(a) = ℓ_max · φ(a; a_I50, s_I)
    yaprak alanı A_L(a) = c · φ(a; a_L50, s_L)
    c = LAI / (ρ · Σ_{budanmamış} φ(a_k))          → yapıdaki yaprak alanı × ρ = TOMGRO LAI
    boy          H = Σ_k ℓ_I(a_k)                    → boy artık modelin ÇIKTISI
    salkımlar    Wf/ρ ağırlık w_j = φ(a_j; a_F50, s_F) oranında; Wm/ρ en yaşlı salkımdan doldurulur
                 (görselleştirme kuralı; organlar arası karbon dağıtımı sonraki sürümlere kaldı)

Bu modülün durumu yoktur: herhangi bir günün yapısı, günlük tablodan (N ve kümülatif
derece-gün) yeniden kurulur.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def phi(a, a50: float, s: float):
    return 1.0 / (1.0 + np.exp(-(np.asarray(a, dtype=float) - a50) / s))


def is_truss_node(n: int, s_cfg: Dict) -> bool:
    n1, s = int(s_cfg["first_truss_node"]), int(s_cfg["leaves_per_truss"])
    return n == n1 or (n > n1 and (n - n1) % s == 0)


def truss_count(n_nodes: int, s_cfg: Dict) -> int:
    n1, s = int(s_cfg["first_truss_node"]), int(s_cfg["leaves_per_truss"])
    return 0 if n_nodes < n1 else 1 + (n_nodes - n1) // s


def node_birth_tt(daily_one: pd.DataFrame, s_cfg: Dict) -> np.ndarray:
    """Her düğümün doğduğu andaki kümülatif derece-gün (index 0 → düğüm 1)."""
    N = daily_one["N"].to_numpy()
    tt = daily_one["tt_cum"].to_numpy()
    n0 = int(math.floor(N[0]))
    n_max = int(math.floor(N[-1]))
    births = np.empty(n_max)
    for k in range(1, n_max + 1):
        if k <= n0:
            births[k - 1] = -(n0 - k) * s_cfg["init_tt_per_node"]
        else:
            births[k - 1] = tt[int(np.argmax(np.floor(N) >= k))]
    return births


# ---------------------------------------------------------------------------
# L-string (formal gösterim) — yalnızca raporda/anlatımda kullanılır
# ---------------------------------------------------------------------------
def lstring(n_nodes: int, s_cfg: Dict) -> str:
    parts = []
    j = 0
    for n in range(1, n_nodes + 1):
        parts.append(f"I({n}) L({n})")
        if is_truss_node(n, s_cfg):
            j += 1
            parts.append(f"[T({j})]")
    parts.append("A")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Bir günün bitkisi
# ---------------------------------------------------------------------------
@dataclass
class Plant:
    day: int
    N: float
    height_cm: float
    lai: float
    lai_scale: float
    internodes: List[Tuple[int, float, float]] = field(default_factory=list)       # (k, yaş, uzunluk cm)
    leaves: List[Tuple[int, float, float, bool]] = field(default_factory=list)      # (k, yaş, alan m², budandı mı)
    trusses: List[Tuple[int, int, float, float, float]] = field(default_factory=list)  # (j, düğüm, yaş, wf, wm)

    @property
    def n_nodes(self) -> int:
        return len(self.internodes)

    @property
    def n_trusses(self) -> int:
        return len(self.trusses)

    @property
    def n_leaves(self) -> int:
        return sum(1 for *_, pruned in self.leaves if not pruned)

    def leaf_area_per_m2(self, rho: float) -> float:
        return rho * sum(area for _, _, area, pruned in self.leaves if not pruned)


def plant_at_day(daily_one: pd.DataFrame, day: int, cfg: Dict) -> Plant:
    """daily_one: TEK senaryonun günlük tablosu (gün 0 dahil)."""
    s_cfg, p = cfg["structure"], cfg["tomgro"]
    rho = p["rho"]
    d = daily_one.set_index("day")
    day = int(np.clip(day, d.index.min(), d.index.max()))
    row = d.loc[day]
    upto = daily_one[daily_one["day"] <= day]
    n_nodes = int(math.floor(row["N"]))
    births = node_birth_tt(upto, s_cfg)[:n_nodes]
    ages = np.maximum(0.0, row["tt_cum"] - births)

    # Boğum araları
    lengths = s_cfg["internode_max_cm"] * phi(ages, s_cfg["internode_a50"], s_cfg["internode_s"])
    internodes = [(k + 1, float(ages[k]), float(lengths[k])) for k in range(n_nodes)]

    # Yapraklar + LAI tutarlılık katsayısı
    pruned = np.arange(1, n_nodes + 1) <= n_nodes - int(s_cfg["n_keep"])
    rel = phi(ages, s_cfg["leaf_a50"], s_cfg["leaf_s"])
    denom = rho * float(rel[~pruned].sum())
    c = float(row["LAI"]) / denom if denom > 0 else 0.0
    leaves = [(k + 1, float(ages[k]), float(c * rel[k]) if not pruned[k] else 0.0, bool(pruned[k]))
              for k in range(n_nodes)]

    # Salkımlar ve meyve dağıtımı
    tnodes = [n for n in range(1, n_nodes + 1) if is_truss_node(n, s_cfg)]
    t_ages = np.array([ages[n - 1] for n in tnodes]) if tnodes else np.array([])
    wf_total, wm_total = float(row["Wf"]) / rho, float(row["Wm"]) / rho
    if len(tnodes) and wf_total > 0:
        w = phi(t_ages, s_cfg["truss_a50"], s_cfg["truss_s"])
        wf = wf_total * w / w.sum()
    else:
        wf = np.zeros(len(tnodes))
    wm = np.zeros(len(tnodes))
    remaining = wm_total
    for j in range(len(tnodes)):  # en yaşlı (en alttaki) salkımdan başla
        take = min(wf[j], remaining)
        wm[j] = take
        remaining -= take
    trusses = [(j + 1, tnodes[j], float(t_ages[j]), float(wf[j]), float(wm[j])) for j in range(len(tnodes))]

    return Plant(day, float(row["N"]), float(lengths.sum()), float(row["LAI"]), c,
                 internodes, leaves, trusses)


def structure_summary(daily_one: pd.DataFrame, cfg: Dict) -> pd.DataFrame:
    """Her gün için boy, salkım, yaprak sayısı ve c."""
    rows = []
    for day in daily_one["day"]:
        pl = plant_at_day(daily_one, int(day), cfg)
        rows.append({"day": int(day), "height_cm": pl.height_cm, "n_trusses": pl.n_trusses,
                     "n_leaves": pl.n_leaves, "lai_scale_c": pl.lai_scale})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Çizim (matplotlib, 2B yandan görünüş)
# ---------------------------------------------------------------------------
_STEM = "#5d4037"
_LEAF = "#2e7d32"
_LEAF_EDGE = "#1b5e20"
_GREEN_FRUIT = np.array([124, 179, 66]) / 255.0
_RED_FRUIT = np.array([211, 47, 47]) / 255.0
_FLOWER = "#f9c74f"


def fruit_color(ripe_fraction: float):
    r = float(np.clip(ripe_fraction, 0.0, 1.0))
    return tuple(_GREEN_FRUIT + (_RED_FRUIT - _GREEN_FRUIT) * r)


def draw_plant(ax, plant: Plant, cfg: Dict, title: str = "", y_max: float | None = None,
               x_half: float = 60.0, show_scale: bool = True) -> None:
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Ellipse

    s_cfg = cfg["structure"]
    phyl = math.radians(s_cfg["phyllotaxis_deg"])
    leaf_ang = math.radians(s_cfg["leaf_angle_deg"])

    # Gövde
    y = 0.0
    node_y = {}
    segs, widths = [], []
    max_age = max([a for _, a, _ in plant.internodes], default=1.0) or 1.0
    for k, age, length in plant.internodes:
        segs.append([(0.0, y), (0.0, y + length)])
        widths.append(1.2 + 3.0 * min(1.0, age / max_age))
        y += length
        node_y[k] = y
    if segs:
        ax.add_collection(LineCollection(segs, linewidths=widths, colors=_STEM,
                                         capstyle="projecting", zorder=3))

    # Yapraklar: rachis çizgisi + yaprakçık elipsleri
    for k, age, area, pruned in plant.leaves:
        if pruned or area <= 0:
            continue
        side = 1.0 if math.cos(k * phyl) >= 0 else -1.0
        proj = max(s_cfg["min_projection"], abs(math.cos(k * phyl)))
        L = 100.0 * math.sqrt(area / s_cfg["leaf_shape_factor"])  # cm
        dx, dy = side * L * proj * math.cos(leaf_ang), L * math.sin(leaf_ang) * 0.6
        x0, y0 = 0.0, node_y[k]
        ax.plot([x0, x0 + dx], [y0, y0 + dy], color=_LEAF_EDGE, lw=0.8, zorder=2)
        for t in (0.35, 0.6, 0.85, 1.0):
            cx, cy = x0 + dx * t, y0 + dy * t
            size = L * 0.22 * (1.15 - 0.3 * t)
            ax.add_patch(Ellipse((cx, cy), size * max(proj, 0.5), size * 0.45,
                                 angle=math.degrees(math.atan2(dy, dx)),
                                 facecolor=_LEAF, edgecolor=_LEAF_EDGE, lw=0.4, alpha=0.85, zorder=2))

    # Salkımlar: yaprağın karşı tarafında
    # Salkım boyutu SABİT bir referansa göre ölçeklenir; böylece senaryolar arasında karşılaştırılabilir
    wf_ref = float(s_cfg.get("truss_display_ref_g", 20.0))
    for j, n, age, wf, wm in plant.trusses:
        side = -1.0 if math.cos(n * phyl) >= 0 else 1.0
        x0, y0 = 0.0, node_y.get(n, 0.0) - 2.0
        tx, ty = side * 7.0, y0 - 5.0
        ax.plot([x0, tx], [y0, ty], color=_STEM, lw=0.8, zorder=3)
        if wf <= 1e-6:
            ax.scatter([tx], [ty], s=14, color=_FLOWER, edgecolors="none", zorder=4)
            continue
        r = 0.6 + 4.4 * min(1.0, wf / wf_ref) ** (1 / 3)
        col = fruit_color(wm / wf)
        for (ox, oy) in ((0, 0), (1.6, -1.3), (-1.6, -1.3), (0, -2.6)):
            ax.add_patch(plt_circle((tx + ox * r * 0.6, ty + oy * r * 0.6), r, col))

    ym = y_max if y_max else max(plant.height_cm, 10.0)
    ax.set_xlim(-x_half, x_half)
    ax.set_ylim(-ym * 0.03, ym * 1.06)
    ax.set_aspect("equal", adjustable="box")
    ax.axhline(0, color="#8d6e63", lw=2, zorder=1)
    ax.set_xticks([])
    if show_scale:
        ax.set_ylabel("cm")
    else:
        ax.set_yticks([])
    for sp in ("top", "right", "bottom"):
        ax.spines[sp].set_visible(False)
    if title:
        ax.set_title(title, fontsize=9)


def plt_circle(xy, r, color):
    from matplotlib.patches import Circle
    return Circle(xy, r, facecolor=color, edgecolor="#5a1a1a", lw=0.3, zorder=4)
