"""Matplotlib grafikleri (v2) — Streamlit arayüzü ve HTML rapor aynı fonksiyonları kullanır."""

from __future__ import annotations

from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from sera.structure import draw_plant, plant_at_day  # noqa: E402

PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948",
           "#555555"]
TEXT, MUTED, GRID = "#333333", "#777777", "#e6e6e6"


def color_map(scenarios: List[Dict]) -> Dict[str, str]:
    """Senaryo → renk; ayar dosyasındaki sıraya sabit (filtre değişse de aynı senaryo aynı renk)."""
    return {s["key"]: PALETTE[i % len(PALETTE)] for i, s in enumerate(scenarios)}


def _labels(scenarios):
    return {s["key"]: s.get("label", s["key"]) for s in scenarios}


def _style(ax, xlabel="", ylabel=""):
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.set_xlabel(xlabel, color=TEXT, fontsize=10)
    ax.set_ylabel(ylabel, color=TEXT, fontsize=10)


def _end_labels(ax, ends, fmt):
    """Uç etiketlerini çakışmayacak şekilde dikeyde ayırır. ends: [(y, x)]"""
    if not ends:
        return
    # Aynı görünen değerleri tek etikette birleştir
    uniq = {}
    for y, x in ends:
        uniq.setdefault(fmt(y), (y, x))
    ends = sorted(uniq.values())
    span = max(e[0] for e in ends) - min(0.0, min(e[0] for e in ends)) or 1.0
    gap = 0.05 * span
    ys = [e[0] for e in ends]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    for (y, x), yy in zip(ends, ys):
        ax.annotate(fmt(y), (x, y), xytext=(x + 1.5, yy), textcoords="data", va="center",
                    fontsize=7.5, color=TEXT, annotation_clip=False)


# ---------------------------------------------------------------------------
def fig_states(daily, scenarios, all_scenarios, marker_day: Optional[int] = None):
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    panels = [("N", "Düğüm sayısı N (düğüm/bitki)"), ("LAI", "LAI (m²/m²)"),
              ("W", "Toplam kuru madde W (g/m²)"), ("Wm", "Olgun meyve Wm (g/m²)  · kesikli: Wf")]
    fig, axs = plt.subplots(2, 2, figsize=(11, 7), sharex=True)
    for ax, (col, title) in zip(axs.flat, panels):
        ends = []
        for s in scenarios:
            d = daily[daily["scenario"] == s["key"]]
            ax.plot(d["day"], d[col], color=cmap[s["key"]], lw=1.8, label=lab[s["key"]])
            if col == "Wm":
                ax.plot(d["day"], d["Wf"], color=cmap[s["key"]], lw=1.0, ls="--", alpha=0.7)
            ends.append((float(d[col].iloc[-1]), float(d["day"].iloc[-1])))
        _end_labels(ax, ends, lambda v: f"{v:.0f}" if v >= 10 else f"{v:.2f}")
        if marker_day:
            ax.axvline(marker_day, color=MUTED, lw=1, ls=":")
        _style(ax)
        ax.set_title(title, loc="left", fontsize=10, color=TEXT)
        ax.set_ylim(bottom=0)
    for ax in axs[1]:
        ax.set_xlabel("Gün", color=TEXT)
    handles, labels = axs[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=min(4, len(labels)), frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("TOMGRO durum değişkenleri", x=0.01, ha="left", fontsize=12, color=TEXT)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return fig


def fig_pg_rm(daily, scenarios, all_scenarios):
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for s in scenarios:
        d = daily[(daily["scenario"] == s["key"]) & (daily["day"] > 0)]
        ax.plot(d["day"], d["Pg"], color=cmap[s["key"]], lw=1.8, label=lab[s["key"]])
        ax.plot(d["day"], d["Rm"], color=cmap[s["key"]], lw=1.0, ls="--", alpha=0.8)
    _style(ax, "Gün", "g CH₂O / m² / gün")
    ax.set_title("Brüt fotosentez Pg (düz) ve bakım solunumu Rm (kesikli)", loc="left", fontsize=11,
                 color=TEXT)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    return fig


LIMITERS = [("f_N", "Düğüm hızı f_N(Td)"), ("pgred_day", "Fotosentez sıcaklık PGRED"),
            ("f_F", "Meyveye pay f_F(Td) *"), ("g", "Meyve tutumu g(Tday)")]


def limiter_table(daily, scenarios):
    lab = _labels(scenarios)
    keys = [s["key"] for s in scenarios]
    t = (daily[daily["scenario"].isin(keys) & (daily["day"] > 0)]
         .groupby("scenario")[[c for c, _ in LIMITERS] + ["Pg", "Rm", "GRnet"]].mean().reindex(keys))
    t.index = [lab[k] for k in t.index]
    return t


def fig_limiters(daily, scenarios, all_scenarios):
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    t = limiter_table(daily, scenarios)
    fig, axs = plt.subplots(1, len(LIMITERS), figsize=(12, 0.5 * len(scenarios) + 1.8), sharey=True)
    ypos = np.arange(len(scenarios))
    for ax, (col, title) in zip(axs, LIMITERS):
        vals = t[col].to_numpy()
        ax.barh(ypos, vals, color=[cmap[s["key"]] for s in scenarios], height=0.62)
        for y, v in zip(ypos, vals):
            ax.text(v + 0.02, y, f"{v:.2f}", va="center", fontsize=8, color=TEXT)
        ax.set_xlim(0, 1.25)
        ax.axvline(1.0, color=MUTED, lw=0.8, ls=":")
        ax.set_title(title, fontsize=9.5, color=TEXT, loc="left")
        _style(ax)
        ax.grid(False)
    axs[0].set_yticks(ypos)
    axs[0].set_yticklabels([lab[s["key"]] for s in scenarios], fontsize=8.5)
    axs[0].invert_yaxis()
    fig.suptitle("Sıcaklık yanıt fonksiyonlarının ortalaması (1 = sınırlama yok;  * Tmin kaynakta yok, varsayım)",
                 x=0.01, ha="left", fontsize=10.5, color=TEXT)
    fig.tight_layout()
    return fig


def fig_climate_profile(hourly, scenarios, all_scenarios, days: int = 2):
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.4), sharex=True)
    for s in scenarios:
        d = hourly[(hourly["scenario"] == s["key"]) & (hourly["day"] < days)]
        hrs = d["day"] * 24
        a1.plot(hrs, d["temperature"], color=cmap[s["key"]], lw=1.5, label=lab[s["key"]])
        a2.plot(hrs, d["light_intensity"], color=cmap[s["key"]], lw=1.5)
    _style(a1, "", "Sıcaklık (°C)")
    _style(a2, "Saat", "PAR (µmol/m²/s)")
    a1.set_title(f"Girdi iklimi — ilk {days} gün (sentetik; her gün aynı döngü + gürültü)", loc="left",
                 fontsize=11, color=TEXT)
    a1.legend(frameon=False, fontsize=7.5, ncol=3, loc="lower right")
    fig.tight_layout()
    return fig


def fig_plants(cfg, daily, scenarios, day: int):
    n = len(scenarios)
    keys = [s["key"] for s in scenarios]
    sub = daily[daily["scenario"].isin(keys) & (daily["day"] <= day)]
    ymax = float(sub["height_cm"].max()) * 1.02
    fig, axs = plt.subplots(1, n, figsize=(max(2.3 * n, 4), 7.5), squeeze=False)
    for i, (ax, s) in enumerate(zip(axs[0], scenarios)):
        pl = plant_at_day(daily[daily["scenario"] == s["key"]], day, cfg)
        draw_plant(ax, pl, cfg, f"{s.get('label', s['key'])}\n{pl.height_cm:.0f} cm · {pl.n_trusses} salkım",
                   y_max=ymax, show_scale=(i == 0))
    fig.suptitle(f"Gün {day}: domates yapısı (aynı ölçek; kırmızı = olgun meyve)", x=0.01, ha="left",
                 fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def fig_filmstrip(cfg, daily, key: str, label: str, days: List[int]):
    d = daily[daily["scenario"] == key]
    ymax = float(d[d["day"] <= max(days)]["height_cm"].max()) * 1.02
    fig, axs = plt.subplots(1, len(days), figsize=(2.3 * len(days), 6.5))
    for i, (ax, day) in enumerate(zip(np.atleast_1d(axs), days)):
        pl = plant_at_day(d, day, cfg)
        draw_plant(ax, pl, cfg, f"Gün {day}\n{pl.height_cm:.0f} cm", y_max=ymax, show_scale=(i == 0))
    fig.suptitle(f"Zaman içinde gelişim — {label}", x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def fig_v1_v2(table: pd.DataFrame):
    t = table[table["scenario"] != "baseline"].copy()
    series = [("v1_height_pct", "v1: boy", PALETTE[0]), ("v2_W_pct", "v2: toplam kuru madde W", PALETTE[1]),
              ("v2_Wm_pct", "v2: olgun meyve Wm", PALETTE[2])]
    y = np.arange(len(t))
    h = 0.26
    fig, ax = plt.subplots(figsize=(10, 0.6 * len(t) + 1.8))
    for i, (col, name, colr) in enumerate(series):
        vals = t[col].to_numpy()
        ax.barh(y + (i - 1) * h, vals, height=h * 0.92, color=colr, label=name)
        for yy, v in zip(y + (i - 1) * h, vals):
            ax.text(v + (1.5 if v >= 0 else -1.5), yy, f"{v:+.0f}%", va="center",
                    ha="left" if v >= 0 else "right", fontsize=7.5, color=TEXT)
    ax.axvline(0, color="#999999", lw=1)
    ax.set_yticks(y)
    ax.set_yticklabels(t["label"], fontsize=8.5)
    ax.invert_yaxis()
    _style(ax, "Referans senaryoya göre değişim (%)")
    ax.grid(axis="x", color=GRID)
    lim = max(10, float(np.nanmax(np.abs(t[[c for c, *_ in series]].to_numpy()))) * 1.2)
    ax.set_xlim(-lim, lim * 0.6 if t[[c for c, *_ in series]].to_numpy().max() < lim * 0.5 else lim)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    ax.set_title("Aynı senaryolara v1 ve v2'nin tepkisi", loc="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig
