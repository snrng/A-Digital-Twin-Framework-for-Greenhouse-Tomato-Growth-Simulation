"""
Yapı modülü — domates L-system (Prusinkiewicz ve ark. 2018, böl. 8; tablo L-system).

Bitki, MODÜL DİZİSİ olarak tutulur ve her gün üretim kurallarıyla yeniden yazılır. Geometri,
üretilen dizi turtle ile yorumlanarak çıkarılır (yapıyı formüller değil kurallar üretir).

Modüller
    A              ana gövde ucu (apeks)
    I(k, a)        k. düğümün boğum arası, yaş a (°C·gün)
    L(k, a, A)     k. düğümdeki yaprak; A = yaprak alanı (m²/bitki)
    T(j, k, a)     k. düğümdeki j. salkım
    [  ]           dal (yan organ) aç / kapat

Düğüm tanımı (J99 s.256): her düğüm YA yaprak YA salkım taşır. İlk salkım n1. düğümde, sonra
"her dördüncü düğüm" salkımdır (3 yaprak + 1 salkım). Böylece L-system'deki düğüm sayısı =
TOMGRO'nun N çıktısı.

Tablo 1 — büyüme (her gün, paralel yeniden yazım)
    p1  I(k,a)      → I(k, a+ΔTT)
    p2  L(k,a,A)    → L(k, a+ΔTT, A)
    p3  T(j,k,a)    → T(j, k, a+ΔTT)
    p4  A           → I(n,0) [ L(n,0,0) ] … A      her yeni n için, n ∈ (floor(N_dün), floor(N_bugün)]
                      (n salkım düğümüyse  [ T(j,n,0) ])
    ΔTT = max(0, Td − T_base); yeni düğüm sayısını TOMGRO'nun N'i verir (çevreye duyarlı L-system).
Tablo 2 — budama (yalnız TOMGRO'da LAI ≥ LAImax olduktan sonra; J99 s.258: "LAImax'ta yapraklar
          budanır veya yaşlanıp düşer, böylece LAI sabit kalır")
    p5  L(k,a,A)    → ε          en eski yapraklar, ρ·Σ A ≤ LAImax olana dek (bütün yaprak olarak)
Tablo 3 — yaprak alanı (J99: dLAI/dN = düğüm başına gelişen yaprak alanı)
    p7  L(k,a,A)    → L(k, a, A + ΔA)   yalnız EN GENÇ yaprak için; ΔA = LAI/ρ − Σ A (o günkü açık)
        Böylece her yaprak, kendi düğümü en gençken üretilen LAI artışını alır; olgun yaprakların alanı
        sabit kalır. LAImax'tan sonra en genç yaprak J99 eş. 4'ün POTANSİYEL artışını alır
        (δ·λ·e^{β(N−Nb)}/(1+e^{β(N−Nb)})·dN), sonra p5 budar, kalan küçük açık yine en genç yaprağa eklenir.
        Her gün ρ·Σ A = LAI.
    p6  [ ]         → ε          boş dal temizliği
Yorumlama (turtle)
    I(k,a)   gövdede ℓ_I(a) = ℓ_max·φ(a) kadar yukarı
    L(k,a,A) alanı A olan yaprak (yeniden ölçekleme yok)
    T(j,k,a) Wf/ρ yaşa göre salkımlara, Wm/ρ en alttan doldurulur (görsel kural)
    φ(a; a50, s) = 1 / (1 + e^{−(a − a50)/s})
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

Module = Tuple  # ("A",) | ("I", k, a) | ("L", k, a, A) | ("T", j, k, a) | ("[",) | ("]",)


def phi(a, a50: float, s: float):
    return 1.0 / (1.0 + np.exp(-(np.asarray(a, dtype=float) - a50) / s))


def truss_period(s_cfg: Dict) -> int:
    return int(s_cfg["leaves_per_truss"]) + 1


def is_truss_node(n: int, s_cfg: Dict) -> bool:
    n1, per = int(s_cfg["first_truss_node"]), truss_period(s_cfg)
    return n >= n1 and (n - n1) % per == 0


def truss_count(n_nodes: int, s_cfg: Dict) -> int:
    n1, per = int(s_cfg["first_truss_node"]), truss_period(s_cfg)
    return 0 if n_nodes < n1 else 1 + (n_nodes - n1) // per


# ---------------------------------------------------------------------------
# L-system: üretim kuralları
# ---------------------------------------------------------------------------
def _phytomer(n: int, age: float, s_cfg: Dict, n_trusses_so_far: int) -> List[Module]:
    if is_truss_node(n, s_cfg):
        return [("I", n, age), ("[",), ("T", n_trusses_so_far + 1, n, age), ("]",)]
    return [("I", n, age), ("[",), ("L", n, age, 0.0), ("]",)]


def axiom(n0: float, s_cfg: Dict) -> List[Module]:
    """Fide: floor(N0) fitomer, yaşları init_tt_per_node aralıkla geriye dağıtılmış + apeks."""
    n0 = int(math.floor(n0))
    out: List[Module] = []
    nt = 0
    for n in range(1, n0 + 1):
        ph = _phytomer(n, (n0 - n) * s_cfg["init_tt_per_node"], s_cfg, nt)
        nt += sum(1 for m in ph if m[0] == "T")
        out += ph
    return out + [("A",)]


def growth_step(word: List[Module], dtt: float, new_nodes: List[int], s_cfg: Dict) -> List[Module]:
    """Tablo 1: paralel yeniden yazım (p1–p4)."""
    nt = sum(1 for m in word if m[0] == "T")
    out: List[Module] = []
    for m in word:
        sym = m[0]
        if sym == "I":                       # p1
            out.append(("I", m[1], m[2] + dtt))
        elif sym == "L":                     # p2
            out.append(("L", m[1], m[2] + dtt, m[3]))
        elif sym == "T":                     # p3
            out.append(("T", m[1], m[2], m[3] + dtt))
        elif sym == "A":                     # p4
            for n in new_nodes:
                ph = _phytomer(n, 0.0, s_cfg, nt)
                nt += sum(1 for x in ph if x[0] == "T")
                out += ph
            out.append(("A",))
        else:
            out.append(m)
    return out


def prune_to_lai(word: List[Module], max_area: float) -> List[Module]:
    """p5: en eski yaprakları, toplam alan max_area'yı aşmayana dek siler."""
    leaves = sorted((m[1], m[3]) for m in word if m[0] == "L")
    total = sum(a for _, a in leaves)
    k_cut = 0
    for k, a in leaves[:-1]:            # en genç yaprak hiçbir zaman budanmaz
        if total <= max_area + 1e-12:
            break
        total -= a
        k_cut = k
    return pruning_step(word, k_cut) if k_cut else word


def pruning_step(word: List[Module], k_cut: int) -> List[Module]:
    """Tablo 2: p5 (k ≤ k_cut yaprakları sil) + p6 (boş dalları temizle)."""
    tmp = [m for m in word if not (m[0] == "L" and m[1] <= k_cut)]
    out: List[Module] = []
    i = 0
    while i < len(tmp):
        if tmp[i][0] == "[" and i + 1 < len(tmp) and tmp[i + 1][0] == "]":
            i += 2
            continue
        out.append(tmp[i])
        i += 1
    return out


def leaf_count(word: List[Module]) -> int:
    return sum(1 for m in word if m[0] == "L")


def leaf_area_step(word: List[Module], target_area: float) -> List[Module]:
    """Tablo 3 (p7): o günkü yaprak alanı açığını en genç yaprağa ekler."""
    leaves = [i for i, m in enumerate(word) if m[0] == "L"]
    if not leaves:
        return word
    deficit = target_area - sum(word[i][3] for i in leaves)
    i = max(leaves, key=lambda j: word[j][1])
    out = list(word)
    m = out[i]
    out[i] = ("L", m[1], m[2], m[3] + deficit)
    return out


def derive(daily_one: pd.DataFrame, cfg: Dict, upto_day: Optional[int] = None) -> List[List[Module]]:
    """Gün 0'dan itibaren türetim. Dönüş: her gün için dizi (index = gün)."""
    s_cfg, p = cfg["structure"], cfg["tomgro"]
    d = daily_one.sort_values("day")
    if upto_day is not None:
        d = d[d["day"] <= upto_day]
    N = d["N"].to_numpy()
    tt = d["tt_day"].to_numpy()
    lai = d["LAI"].to_numpy()
    rho = p["rho"]
    dN = d["dN"].fillna(0.0).to_numpy() if "dN" in d else np.r_[0.0, np.diff(N)]
    word = axiom(N[0], s_cfg)
    nl = leaf_count(word)
    word = [("L", m[1], m[2], lai[0] / rho / nl) if m[0] == "L" else m for m in word]  # fide: eşit pay
    words = [word]
    for i in range(1, len(d)):
        new_nodes = list(range(int(math.floor(N[i - 1])) + 1, int(math.floor(N[i])) + 1))
        word = growth_step(word, float(tt[i]), new_nodes, s_cfg)
        if lai[i - 1] >= p["LAImax"] - 1e-12:          # kanopi dolu: potansiyel artış + budama
            e = math.exp(p["beta"] * (N[i - 1] - p["Nb"]))
            pot = p["delta"] * p["functions"]["lambda_const"] * e / (1.0 + e) * dN[i]   # m²/bitki
            current = sum(m[3] for m in word if m[0] == "L")
            word = leaf_area_step(word, current + pot)
            word = prune_to_lai(word, float(lai[i]) / rho)
        word = leaf_area_step(word, float(lai[i]) / rho)      # Tablo 3
        words.append(word)
    return words


def lstring(word: List[Module], max_modules: Optional[int] = None) -> str:
    def fmt(m):
        if m[0] in ("A", "[", "]"):
            return m[0]
        if m[0] == "T":
            return f"T({m[1]},{m[2]},{m[3]:.0f})"
        if m[0] == "L":
            return f"L({m[1]},{m[2]:.0f},{m[3] * 1e4:.0f}cm²)"
        return f"{m[0]}({m[1]},{m[2]:.0f})"
    mods = word if max_modules is None else word[:max_modules]
    s = " ".join(fmt(m) for m in mods)
    return s + (" …" if max_modules is not None and len(word) > max_modules else "")


# ---------------------------------------------------------------------------
# Yorumlama: dizi → bitki
# ---------------------------------------------------------------------------
@dataclass
class Plant:
    day: int
    N: float
    height_cm: float
    lai: float
    lai_scale: float
    internodes: List[Tuple[int, float, float]] = field(default_factory=list)            # (k, yaş, uzunluk cm)
    leaves: List[Tuple[int, float, float, bool]] = field(default_factory=list)           # (k, yaş, alan m², False)
    trusses: List[Tuple[int, int, float, float, float]] = field(default_factory=list)    # (j, düğüm, yaş, wf, wm)
    word: List[Module] = field(default_factory=list)

    @property
    def n_nodes(self) -> int:
        return len(self.internodes)

    @property
    def n_trusses(self) -> int:
        return len(self.trusses)

    @property
    def n_leaves(self) -> int:
        return len(self.leaves)

    def leaf_area_per_m2(self, rho: float) -> float:
        return rho * sum(area for _, _, area, _ in self.leaves)


def interpret(word: List[Module], row: pd.Series, cfg: Dict, day: int) -> Plant:
    s_cfg, rho = cfg["structure"], cfg["tomgro"]["rho"]
    internodes, leaves_raw, trusses_raw = [], [], []
    stack = []
    for m in word:                                       # turtle yürüyüşü
        if m[0] == "I":
            internodes.append((m[1], m[2], float(s_cfg["internode_max_cm"] *
                                                 phi(m[2], s_cfg["internode_a50"], s_cfg["internode_s"]))))
        elif m[0] == "L":
            leaves_raw.append((m[1], m[2], m[3]))
        elif m[0] == "T":
            trusses_raw.append((m[1], m[2], m[3]))
        elif m[0] == "[":
            stack.append(len(internodes))
        elif m[0] == "]":
            stack.pop()
    leaves = [(k, a, float(A), False) for k, a, A in leaves_raw]
    c = float(np.mean([A for *_, A in leaves_raw])) if leaves_raw else 0.0   # ortalama yaprak alanı (m²)

    wf_total, wm_total = float(row["Wf"]) / rho, float(row["Wm"]) / rho
    if trusses_raw and wf_total > 0:
        w = np.array([float(phi(a, s_cfg["truss_a50"], s_cfg["truss_s"])) for *_, a in trusses_raw])
        wf = wf_total * w / w.sum()
    else:
        wf = np.zeros(len(trusses_raw))
    wm = np.zeros(len(trusses_raw))
    remaining = wm_total
    for i in range(len(trusses_raw)):                    # en alttaki (en yaşlı) salkımdan doldur
        take = min(wf[i], remaining)
        wm[i] = take
        remaining -= take
    trusses = [(j, k, a, float(wf[i]), float(wm[i])) for i, (j, k, a) in enumerate(trusses_raw)]
    height = float(sum(l for *_, l in internodes))
    return Plant(day, float(row["N"]), height, float(row["LAI"]), c, internodes, leaves, trusses, word)


def plant_at_day(daily_one: pd.DataFrame, day: int, cfg: Dict) -> Plant:
    d = daily_one.set_index("day")
    day = int(np.clip(day, d.index.min(), d.index.max()))
    words = derive(daily_one, cfg, upto_day=day)
    return interpret(words[-1], d.loc[day], cfg, day)


def structure_summary(daily_one: pd.DataFrame, cfg: Dict) -> pd.DataFrame:
    d = daily_one.sort_values("day").set_index("day")
    words = derive(daily_one, cfg)
    rows = []
    for day, w in zip(d.index, words):
        pl = interpret(w, d.loc[day], cfg, int(day))
        rows.append({"day": int(day), "height_cm": pl.height_cm, "n_trusses": pl.n_trusses,
                     "n_leaves": pl.n_leaves, "lai_scale_c": pl.lai_scale, "n_modules": len(w)})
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
        side = 1.0 if math.cos(n * phyl) >= 0 else -1.0   # salkım kendi düğümünde (J99: düğüm = yaprak veya salkım)
        x0, y0 = 0.0, node_y.get(n, 0.0)
        tx, ty = side * 9.0, y0 - 6.0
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
