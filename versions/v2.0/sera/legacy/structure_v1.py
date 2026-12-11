"""
Yapısal model (L-system katmanı) — büyüme modülünün çıktısını kullanır.

Orijinal bağlantı:  boy -> sert eşiklerle 1..4 iterasyon; adım uzunluğu kaba
ölçeklenir. Sonuç: bitki 19.9 cm'den 20 cm'ye geçerken aniden "sıçrar" ve
çizimdeki boy simüle edilen boyla eşleşmez.

Bu sürüm (parametreli, sürekli gelişim):
1. Boy -> sürekli gelişim evresi  s  (ayar dosyasındaki parçalı doğrusal eşleme).
2. L-system  N = ceil(s)  kez açılır; her sembol doğduğu kuşağı (gen) taşır.
   - Bir kuralda, sol taraftaki sembolün çıktıdaki *ilk* kopyası eski dokudur
     (kuşağını korur); diğer her şey o adımda doğan yeni dokudur.
     Ör. F->FF: ilk F eski gövde, ikinci F yeni uzama.
3. Her segmentin olgunluğu  m = clip(s - (gen-1), 0, 1);  uzunluğu  m ile çarpılır.
   En yeni kuşak kısmen büyümüş çizilir -> evreler arasında sıçrama olmaz.
4. Geometri, en üst nokta simüle edilen boya eşit olacak şekilde ölçeklenir
   (çizimdeki cm = modeldeki cm).
5. Yaprak boyu dalın (köşeli parantezin) olgunluğuyla, rengi son günlerin
   ortalama çevresel çarpanıyla (canlılık) belirlenir. Renk yalnızca görsel
   bir göstergedir; klorofil/azot modeli değildir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np

Token = Tuple[str, int]  # (sembol, doğduğu kuşak)


# ---------------------------------------------------------------------------
# Boy -> gelişim evresi
# ---------------------------------------------------------------------------
def stage_from_height(height_cm: float, s_cfg: Dict) -> float:
    s = float(np.interp(height_cm, s_cfg["height_anchors"], s_cfg["stage_anchors"]))
    return float(np.clip(s, 0.0, s_cfg["max_stage"]))


def original_depth_from_height(height_cm: float) -> int:
    """Orijinal repodaki sert eşikli eşleme (karşılaştırma için)."""
    if height_cm < 20.0:
        return 1
    if height_cm < 60.0:
        return 2
    if height_cm < 120.0:
        return 3
    return 4


# ---------------------------------------------------------------------------
# Kuşak izlemeli L-system
# ---------------------------------------------------------------------------
def expand(axiom: str, rules: Dict[str, str], iterations: int) -> List[Token]:
    tokens: List[Token] = [(c, 0) for c in axiom]
    for k in range(1, iterations + 1):
        out: List[Token] = []
        for sym, gen in tokens:
            rhs = rules.get(sym)
            if rhs is None:
                out.append((sym, gen))
                continue
            kept = False
            for c in rhs:
                if c == sym and not kept:
                    out.append((c, gen))
                    kept = True
                else:
                    out.append((c, k))
        tokens = out
    return tokens


@dataclass
class PlantGeometry:
    stage: float
    iterations: int
    height_cm: float
    segments: List[Tuple[float, float, float, float, int]] = field(default_factory=list)  # x1,y1,x2,y2,gen
    leaves: List[Tuple[float, float, float]] = field(default_factory=list)                # x,y,olgunluk
    vigor: float = 1.0

    @property
    def n_segments(self) -> int:
        return len(self.segments)

    @property
    def n_leaves(self) -> int:
        return sum(1 for *_, m in self.leaves if m > 0.05)

    @property
    def width_cm(self) -> float:
        if not self.segments:
            return 0.0
        xs = [s[0] for s in self.segments] + [s[2] for s in self.segments]
        return max(xs) - min(xs)


def build_geometry(height_cm: float, s_cfg: Dict, vigor: float = 1.0,
                   branch_angle: float | None = None) -> PlantGeometry:
    stage = stage_from_height(height_cm, s_cfg)
    n_iter = max(1, int(math.ceil(stage - 1e-9)))
    tokens = expand(s_cfg["axiom"], s_cfg["rules"], n_iter)
    angle_step = math.radians(branch_angle if branch_angle is not None else s_cfg["branch_angle"])

    def maturity(gen: int) -> float:
        return float(np.clip(stage - (gen - 1), 0.0, 1.0))

    x, y, a = 0.0, 0.0, math.pi / 2.0
    stack: List[Tuple[float, float, float, int]] = []
    segs, leaves = [], []
    for sym, gen in tokens:
        if sym == "F":
            L = maturity(gen)
            if L <= 0.0:
                continue
            nx, ny = x + L * math.cos(a), y + L * math.sin(a)
            segs.append((x, y, nx, ny, gen))
            x, y = nx, ny
        elif sym == "+":
            a -= angle_step
        elif sym == "-":
            a += angle_step
        elif sym == "[":
            stack.append((x, y, a, gen))
        elif sym == "]":
            if stack:
                _, _, _, bgen = stack[-1]
                leaves.append((x, y, maturity(bgen)))
                x, y, a, _ = stack.pop()

    # Ölçekleme: en üst nokta = simüle edilen boy
    top = max([max(s[1], s[3]) for s in segs], default=0.0)
    k = height_cm / top if top > 0 else 0.0
    segs = [(x1 * k, y1 * k, x2 * k, y2 * k, g) for x1, y1, x2, y2, g in segs]
    leaves = [(lx * k, ly * k, m) for lx, ly, m in leaves]
    return PlantGeometry(stage, n_iter, height_cm, segs, leaves, float(np.clip(vigor, 0, 1)))


def original_geometry(height_cm: float, branch_angle: float = 25.0) -> PlantGeometry:
    """Orijinal PlantRenderer.render_plotly_2d mantığı (karşılaştırma için birebir)."""
    it = original_depth_from_height(height_cm)
    tokens = expand("X", {"X": "F[+X][-X]FX", "F": "FF"}, it)
    step = max(0.5, height_cm / (10.0 * (it ** 1.5)))
    ang = math.radians(branch_angle)
    x, y, a = 0.0, 0.0, math.pi / 2.0
    stack, segs, leaves = [], [], []
    for sym, _ in tokens:
        if sym == "F":
            nx, ny = x + step * math.cos(a), y + step * math.sin(a)
            segs.append((x, y, nx, ny, 1))
            x, y = nx, ny
        elif sym == "+":
            a -= ang
        elif sym == "-":
            a += ang
        elif sym == "[":
            stack.append((x, y, a))
        elif sym == "]":
            leaves.append((x, y, 1.0))
            if stack:
                x, y, a = stack.pop()
    g = PlantGeometry(float(it), it, height_cm, segs, leaves, 1.0)
    return g


def drawn_height(geom: PlantGeometry) -> float:
    return max([max(s[1], s[3]) for s in geom.segments], default=0.0)


# ---------------------------------------------------------------------------
# Çizim (matplotlib) — Streamlit ve rapor ortak kullanır
# ---------------------------------------------------------------------------
_HEALTHY = np.array([46, 125, 50]) / 255.0   # koyu yeşil
_STRESSED = np.array([205, 170, 60]) / 255.0  # sarımsı


def leaf_color(vigor: float):
    v = float(np.clip(vigor, 0.0, 1.0))
    return tuple(_STRESSED + (_HEALTHY - _STRESSED) * v)


def draw_plant(ax, geom: PlantGeometry, title: str = "", y_max: float | None = None,
               show_scale: bool = True) -> None:
    from matplotlib.collections import LineCollection

    max_gen = max([s[4] for s in geom.segments], default=1)
    if geom.segments:
        lines = [[(x1, y1), (x2, y2)] for x1, y1, x2, y2, _ in geom.segments]
        widths = [0.6 + 1.1 * (max_gen - g + 1) for *_, g in geom.segments]  # eski doku daha kalın
        ax.add_collection(LineCollection(lines, linewidths=widths, colors="#5d4037",
                                         capstyle="projecting", joinstyle="round", zorder=2))
    if geom.leaves:
        lx = [l[0] for l in geom.leaves]
        ly = [l[1] for l in geom.leaves]
        ls = [8 + 60 * l[2] for l in geom.leaves]
        ax.scatter(lx, ly, s=ls, color=leaf_color(geom.vigor), edgecolors="none", alpha=0.9, zorder=3)
    ax.axhline(0, color="#8d6e63", lw=2, zorder=1)
    ax.set_aspect("equal", adjustable="box")
    ym = y_max if y_max else max(geom.height_cm, 1.0)
    ax.set_ylim(-ym * 0.04, ym * 1.08)
    ax.set_xlim(-ym * 0.55, ym * 0.55)
    ax.set_xticks([])
    if show_scale:
        ax.set_ylabel("cm")
    else:
        ax.set_yticks([])
    for sp in ("top", "right", "bottom"):
        ax.spines[sp].set_visible(False)
    if title:
        ax.set_title(title, fontsize=10)
