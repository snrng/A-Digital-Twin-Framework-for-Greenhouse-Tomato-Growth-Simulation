"""Matplotlib grafikleri (v2.2) — Streamlit arayüzü ve HTML rapor aynı fonksiyonları kullanır."""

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
    panels = [("N", "Node number N (nodes/plant)"), ("LAI", "LAI (m²/m²)"),
              ("W", "Total dry weight W (g/m²)"), ("Wm", "Mature fruit Wm (g/m²)  · dashed: Wf")]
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
        ax.set_xlabel("Day", color=TEXT)
    handles, labels = axs[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=min(4, len(labels)), frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("TOMGRO state variables", x=0.01, ha="left", fontsize=12, color=TEXT)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return fig


def fig_pg_rm(daily, scenarios, all_scenarios):
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for s in scenarios:
        d = daily[(daily["scenario"] == s["key"]) & (daily["day"] > 0)]
        ax.plot(d["day"], d["Pg"], color=cmap[s["key"]], lw=1.8, label=lab[s["key"]])
        ax.plot(d["day"], d["Rm"], color=cmap[s["key"]], lw=1.0, ls="--", alpha=0.8)
    _style(ax, "Day", "g CH₂O / m² / day")
    ax.set_title("Gross photosynthesis Pg (solid) and maintenance respiration Rm (dashed)", loc="left", fontsize=11,
                 color=TEXT)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    return fig


LIMITERS = [("f_N", "Node rate f_N(T)"), ("pgred_day", "Photosynthesis temp. PGRED"),
            ("f_F", "Fruit partitioning f_F(Td) *"), ("g", "Fruit set g(Tday)")]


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
    fig.suptitle("Mean temperature response functions (1 = no limitation;  * Tmin not given in sources, assumed)",
                 x=0.01, ha="left", fontsize=10.5, color=TEXT)
    fig.tight_layout()
    return fig


def stamp_figure(fig, text: str) -> None:
    """Grafiğin sağ alt köşesine sürüm + run_id yazar (dışa aktarılan grafiklerin hangi deneyden
    geldiği belli olsun diye)."""
    fig.text(0.995, 0.003, text, ha="right", va="bottom", fontsize=7, color=MUTED)


def _shade_day_period(ax, hrs: np.ndarray, mask: np.ndarray, step_h: float) -> None:
    on = False
    for h, m in zip(hrs, mask):
        if m and not on:
            start, on = h, True
        if not m and on:
            ax.axvspan(start, h, color="#fff3c4", alpha=0.6, lw=0, zorder=0)
            on = False
    if on:
        ax.axvspan(start, hrs[-1] + step_h, color="#fff3c4", alpha=0.6, lw=0, zorder=0)


def fig_climate_profile(hourly, scenarios, all_scenarios, days: int = 2, source: str = "synthetic"):
    """Saatlik girdi: sıcaklık (gündüz dönemi gölgeli) ve toplam PAR."""
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.4), sharex=True)
    first = hourly[(hourly["scenario"] == scenarios[0]["key"]) & (hourly["day"] < days)]
    step_h = float(first["day"].diff().median() * 24) if len(first) > 1 else 1.0
    if "is_day_period" in first:
        for ax in (a1, a2):
            _shade_day_period(ax, first["day"].to_numpy() * 24, first["is_day_period"].to_numpy(bool), step_h)
    for s in scenarios:
        d = hourly[(hourly["scenario"] == s["key"]) & (hourly["day"] < days)]
        hrs = d["day"] * 24
        a1.plot(hrs, d["temperature"], color=cmap[s["key"]], lw=1.5, label=lab[s["key"]], drawstyle="steps-post")
        a2.plot(hrs, d["total_par"], color=cmap[s["key"]], lw=1.5, drawstyle="steps-post")
    _style(a1, "", "Temperature (°C)")
    _style(a2, "Hour from start", "Total PAR (µmol/m²/s)")
    what = "synthetic" if source == "synthetic" else "measured"
    a1.set_title(f"Input climate — first {days} days ({what}); shaded = day period used for Tday", loc="left",
                 fontsize=11, color=TEXT)
    h, l = a1.get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=7.5, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.04 + 0.03 * ((len(l) - 1) // 4), 1, 1))
    return fig


def fig_daily_climate(daily, scenarios, all_scenarios):
    """Günlük girdi özetleri: Td, Tday ve DLI (toplam PAR'dan)."""
    cmap, lab = color_map(all_scenarios), _labels(all_scenarios)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8))
    for s in scenarios:
        d = daily[(daily["scenario"] == s["key"]) & (daily["day"] > 0)]
        a1.plot(d["day"], d["Td"], color=cmap[s["key"]], lw=1.4, label=lab[s["key"]])
        a1.plot(d["day"], d["Tday"], color=cmap[s["key"]], lw=1.0, ls="--")
        a2.plot(d["day"], d["dli_mol_m2_d"], color=cmap[s["key"]], lw=1.4)
    _style(a1, "Day", "Temperature (°C)")
    _style(a2, "Day", "DLI (mol/m²/day)")
    a1.set_title("Daily mean Td (solid) and day-period mean Tday (dashed)", loc="left", fontsize=10, color=TEXT)
    a2.set_title("Daily light integral from total PAR", loc="left", fontsize=10, color=TEXT)
    h, l = a1.get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=7.5, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.05 + 0.04 * ((len(l) - 1) // 4), 1, 1))
    return fig


def fig_plants(cfg, daily, scenarios, day: int):
    n = len(scenarios)
    keys = [s["key"] for s in scenarios]
    sub = daily[daily["scenario"].isin(keys) & (daily["day"] <= day)]
    ymax = float(sub["height_cm"].max()) * 1.02
    fig, axs = plt.subplots(1, n, figsize=(max(2.3 * n, 4), 7.5), squeeze=False)
    for i, (ax, s) in enumerate(zip(axs[0], scenarios)):
        pl = plant_at_day(daily[daily["scenario"] == s["key"]], day, cfg)
        draw_plant(ax, pl, cfg, f"{s.get('label', s['key'])}\n{pl.height_cm:.0f} cm · {pl.n_trusses} trusses",
                   y_max=ymax, show_scale=(i == 0))
    fig.suptitle(f"Day {day}: tomato structure (same scale; red = ripe fruit)", x=0.01, ha="left",
                 fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def fig_filmstrip(cfg, daily, key: str, label: str, days: List[int]):
    d = daily[daily["scenario"] == key]
    ymax = float(d[d["day"] <= max(days)]["height_cm"].max()) * 1.02
    fig, axs = plt.subplots(1, len(days), figsize=(2.3 * len(days), 6.5))
    for i, (ax, day) in enumerate(zip(np.atleast_1d(axs), days)):
        pl = plant_at_day(d, day, cfg)
        draw_plant(ax, pl, cfg, f"Day {day}\n{pl.height_cm:.0f} cm", y_max=ymax, show_scale=(i == 0))
    fig.suptitle(f"Development over time — {label}", x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


def fig_v1_v2(table: pd.DataFrame):
    t = table[table["scenario"] != "baseline"].copy()
    series = [("v1_height_pct", "v1: height", PALETTE[0]), ("v2_W_pct", "v2: total dry weight W", PALETTE[1]),
              ("v2_Wm_pct", "v2: mature fruit Wm", PALETTE[2])]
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
    _style(ax, "Change vs baseline scenario (%)")
    ax.grid(axis="x", color=GRID)
    lim = max(10, float(np.nanmax(np.abs(t[[c for c, *_ in series]].to_numpy()))) * 1.2)
    ax.set_xlim(-lim, lim * 0.6 if t[[c for c, *_ in series]].to_numpy().max() < lim * 0.5 else lim)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    ax.set_title("Response of v1 and v2 to the same scenarios", loc="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# v3: ölçüm – model karşılaştırması
# ---------------------------------------------------------------------------
def fig_evaluation(season_res: Dict, title: str, show_default: bool = True):
    """2×2 panel: ölçüm (ortalama ± std) ve model (kalibre: düz, varsayılan: kesikli)."""
    from sera.evaluation import VARIABLES

    variables = [v for v in VARIABLES if (season_res[next(iter(season_res))]["table"]["variable"] == v).any()]
    n = len(variables)
    cols = 2
    rows = int(np.ceil(n / cols))
    fig, axs = plt.subplots(rows, cols, figsize=(11, 3.6 * rows), squeeze=False)
    t_all = season_res[next(iter(season_res))]["table"]
    x_end = t_all["date"].max() + pd.Timedelta(days=7)
    styles = {"calibrated": dict(color=PALETTE[0], lw=1.8, ls="-", label="Model, calibrated on 2020"),
              "default": dict(color=MUTED, lw=1.3, ls="--", label="Model, default parameters (J99)")}
    for ax, var in zip(axs.flat, variables):
        meta = VARIABLES[var]
        for tag in ("default", "calibrated"):
            if tag not in season_res or (tag == "default" and not show_default):
                continue
            d = season_res[tag]["daily"]
            d = d[d["date"] <= x_end]
            ax.plot(d["date"], d[meta["sim"]], **styles[tag])
        t = season_res[next(iter(season_res))]["table"]
        t = t[t["variable"] == var]
        ax.errorbar(t["date"], t["obs"], yerr=t["obs_sd"].fillna(0), fmt="o", ms=4, color=PALETTE[1],
                    ecolor=PALETTE[1], elinewidth=0.8, capsize=2, label="Measured (mean ± SD)")
        unit = f" ({meta['unit']})" if meta["unit"] != "-" else ""
        _style(ax, "", meta["label"] + unit)
        ax.set_title(meta["label"], loc="left", fontsize=10, color=TEXT)
        for lab in ax.get_xticklabels():
            lab.set_rotation(30)
            lab.set_ha("right")
    for ax in list(axs.flat)[n:]:
        ax.axis("off")
    h, l = axs.flat[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=8.5, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 0.0))
    fig.suptitle(title, x=0.01, ha="left", fontsize=11.5, color=TEXT)
    fig.tight_layout(rect=(0, 0.05, 1, 0.97))
    return fig
