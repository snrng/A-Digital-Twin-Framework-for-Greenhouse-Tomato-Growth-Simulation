"""Matplotlib grafikleri — Streamlit arayüzü ve HTML rapor aynı fonksiyonları kullanır."""

from __future__ import annotations

from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from sera.simulation import geometry_at_day  # noqa: E402
from sera.structure import draw_plant, original_depth_from_height, stage_from_height  # noqa: E402

# Sabit sıralı kategorik palet; renk senaryoya bağlıdır, sıraya değil.
PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
TEXT = "#333333"
MUTED = "#777777"
GRID = "#e6e6e6"


def color_map(scenarios: List[Dict]) -> Dict[str, str]:
    """Senaryo -> renk. Ayar dosyasındaki sıraya göre sabit; filtre rengi değiştirmez."""
    return {s["key"]: PALETTE[i % len(PALETTE)] for i, s in enumerate(scenarios)}


def _style(ax, xlabel: str = "", ylabel: str = "") -> None:
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.set_xlabel(xlabel, color=TEXT, fontsize=10)
    ax.set_ylabel(ylabel, color=TEXT, fontsize=10)


def _labels(scenarios: List[Dict]) -> Dict[str, str]:
    return {s["key"]: s.get("label", s["key"]) for s in scenarios}


def fig_height(daily: pd.DataFrame, scenarios: List[Dict], all_scenarios: List[Dict],
               marker_day: Optional[int] = None):
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ends = []
    for s in scenarios:
        d = daily[daily["scenario"] == s["key"]]
        ax.plot(d["day"], d["height_cm"], color=cmap[s["key"]], lw=2, label=lab[s["key"]])
        ends.append([d["height_cm"].iloc[-1], d["day"].iloc[-1]])
    # Uç etiketlerini çakışmayacak şekilde dikeyde ayır
    ends.sort()
    gap = 0.045 * max(e[0] for e in ends)
    ys = [e[0] for e in ends]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    for (h, x), y in zip(ends, ys):
        ax.annotate(f"{h:.0f} cm", (x, h), xytext=(x + 0.8, y), textcoords="data",
                    va="center", fontsize=8, color=TEXT, annotation_clip=False)
    if marker_day:
        ax.axvline(marker_day, color=MUTED, lw=1, ls="--")
    _style(ax, "Day", "Plant height (cm)")
    ax.set_title("Plant height by scenario", loc="left", fontsize=12, color=TEXT)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    return fig


def fig_growth_rate(daily: pd.DataFrame, scenarios: List[Dict], all_scenarios: List[Dict]):
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for s in scenarios:
        d = daily[daily["scenario"] == s["key"]]
        ax.plot(d["day"], d["growth_cm"], color=cmap[s["key"]], lw=2, label=lab[s["key"]])
    _style(ax, "Day", "Daily height gain (cm/day)")
    ax.set_title("Daily growth rate (declines over time due to the logistic ceiling)", loc="left",
                 fontsize=12, color=TEXT)
    ax.legend(frameon=False, fontsize=9)
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    return fig


FACTOR_COLS = [
    ("f_temp", "Temperature  f_T"),
    ("light_term", "Light term  w·f_I+(1−w)"),
    ("f_co2", "CO₂  f_CO2"),
    ("f_humidity", "Humidity  f_RH"),
]


def factor_table(hourly: pd.DataFrame, scenarios: List[Dict]) -> pd.DataFrame:
    lab = _labels(scenarios)
    keys = [s["key"] for s in scenarios]
    t = (hourly[hourly["scenario"].isin(keys)]
         .groupby("scenario")[[c for c, _ in FACTOR_COLS] + ["env_multiplier"]].mean())
    t = t.reindex(keys)
    t.index = [lab[k] for k in t.index]
    return t


def fig_factors(hourly: pd.DataFrame, scenarios: List[Dict], all_scenarios: List[Dict]):
    """Küçük çoklu grafik: her panel bir stres faktörü, çubuklar senaryolar."""
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    t = factor_table(hourly, scenarios)
    fig, axs = plt.subplots(1, len(FACTOR_COLS), figsize=(12, 0.55 * len(scenarios) + 1.6), sharey=True)
    ypos = np.arange(len(scenarios))
    for ax, (col, title) in zip(axs, FACTOR_COLS):
        vals = t[col].values
        ax.barh(ypos, vals, color=[cmap[s["key"]] for s in scenarios], height=0.62)
        for y, v in zip(ypos, vals):
            ax.text(v + 0.02, y, f"{v:.2f}", va="center", fontsize=8, color=TEXT)
        ax.set_xlim(0, 1.55)
        ax.axvline(1.0, color=MUTED, lw=0.8, ls=":")
        ax.set_title(title, fontsize=10, color=TEXT, loc="left")
        _style(ax)
        ax.grid(False)
    axs[0].set_yticks(ypos)
    axs[0].set_yticklabels([lab[s["key"]] for s in scenarios], fontsize=9)
    axs[0].invert_yaxis()
    fig.suptitle("Mean environmental factors (1.0 = no limitation; their product scales growth)",
                 x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def fig_climate_profile(hourly: pd.DataFrame, scenarios: List[Dict], all_scenarios: List[Dict],
                        days: int = 2):
    """İlk N günün saatlik sıcaklık ve PAR profili — iki ayrı panel (çift eksen yok)."""
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True)
    for s in scenarios:
        d = hourly[(hourly["scenario"] == s["key"]) & (hourly["day"] < days)]
        hrs = d["day"] * 24
        a1.plot(hrs, d["temperature"], color=cmap[s["key"]], lw=1.6, label=lab[s["key"]])
        a2.plot(hrs, d["light_intensity"], color=cmap[s["key"]], lw=1.6)
    a1.axhspan(18, 26, color="#1baf7a", alpha=0.08, lw=0)
    a1.text(0.5, 25.4, "optimum 18–26 °C", fontsize=8, color=MUTED, va="top")
    _style(a1, "", "Temperature (°C)")
    _style(a2, "Hour", "PAR (µmol/m²/s)")
    a1.set_title(f"Input climate — first {days} days (same daily cycle + noise)", loc="left",
                 fontsize=12, color=TEXT)
    a1.legend(frameon=False, fontsize=8, ncol=3, loc="lower right")
    fig.tight_layout()
    return fig


def fig_plants(cfg: Dict, daily: pd.DataFrame, scenarios: List[Dict], day: int,
               branch_angle: Optional[float] = None):
    n = len(scenarios)
    fig, axs = plt.subplots(1, n, figsize=(max(3.2 * n, 4), 4.6), squeeze=False)
    ymax = daily[(daily["day"] <= day) & daily["scenario"].isin([s["key"] for s in scenarios])][
        "height_cm"].max()
    for ax, s in zip(axs[0], scenarios):
        g = geometry_at_day(cfg, daily, s["key"], day, branch_angle)
        draw_plant(ax, g, f"{s.get('label', s['key'])}\n{g.height_cm:.1f} cm · stage {g.stage:.2f}",
                   y_max=ymax, show_scale=(ax is axs[0][0]))
    fig.suptitle(f"Day {day}: L-system structure (same scale; leaf colour = recent vigour)",
                 x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def fig_filmstrip(cfg: Dict, daily: pd.DataFrame, key: str, label: str, days: List[int]):
    fig, axs = plt.subplots(1, len(days), figsize=(2.3 * len(days), 3.8))
    ymax = daily[daily["scenario"] == key]["height_cm"].max()
    for ax, d in zip(np.atleast_1d(axs), days):
        g = geometry_at_day(cfg, daily, key, d)
        draw_plant(ax, g, f"Day {d}\n{g.height_cm:.0f} cm", y_max=ymax, show_scale=(d == days[0]))
    fig.suptitle(f"Development over time — {label}", x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def original_vs_new_table(cfg: Dict, heights=(10, 19, 21, 59, 61, 100, 119, 121, 180)) -> pd.DataFrame:
    from sera.structure import build_geometry, drawn_height, original_geometry
    rows = []
    for h in heights:
        o, n = original_geometry(h), build_geometry(h, cfg["structure"])
        rows.append({
            "simulated height (cm)": h,
            "original iterations": o.iterations,
            "original segments": o.n_segments,
            "original drawn height": round(drawn_height(o), 1),
            "new stage s": round(n.stage, 2),
            "new segments": n.n_segments,
            "new drawn height (cm)": round(drawn_height(n), 1),
        })
    return pd.DataFrame(rows)


def fig_original_vs_new(cfg: Dict, heights=(19, 21, 59, 61, 119, 121)):
    from sera.structure import build_geometry, original_geometry
    fig, axs = plt.subplots(2, len(heights), figsize=(2.2 * len(heights), 5.6))
    ymax = max(heights)
    for j, h in enumerate(heights):
        draw_plant(axs[0, j], original_geometry(h), f"{h} cm", y_max=ymax, show_scale=(j == 0))
        draw_plant(axs[1, j], build_geometry(h, cfg["structure"]), f"{h} cm", y_max=ymax,
                   show_scale=(j == 0))
    axs[0, 0].set_ylabel("Original\n(units)", fontsize=9)
    axs[1, 0].set_ylabel("New\n(cm)", fontsize=9)
    fig.suptitle("Original (top) vs new (bottom) structure around the thresholds — same axis scale",
                 x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def fig_mapping(cfg: Dict, daily: Optional[pd.DataFrame] = None, key: str = "baseline"):
    """Orijinal sert eşikli eşleme ile yeni sürekli eşlemenin karşılaştırması."""
    s_cfg = cfg["structure"]
    h = np.linspace(0, cfg["growth"]["max_height"], 801)
    orig = [original_depth_from_height(v) for v in h]
    new = [stage_from_height(v, s_cfg) for v in h]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.step(h, orig, where="post", color="#eb6834", lw=2, label="Original: hard thresholds (1–4 iterations)")
    ax.plot(h, new, color="#2a78d6", lw=2, label="New: continuous developmental stage s")
    if daily is not None and (daily["scenario"] == key).any():
        d = daily[daily["scenario"] == key]
        ax.scatter(d["height_cm"], d["stage"], s=10, color="#2a78d6", alpha=0.5, zorder=3,
                   label="Baseline scenario, daily values")
    _style(ax, "Plant height (cm)", "L-system stage / iterations")
    ax.set_title("Height → structure coupling: original vs new", loc="left", fontsize=12, color=TEXT)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    fig.tight_layout()
    return fig
