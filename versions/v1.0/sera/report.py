"""Sonuçları dosyalara yazar: CSV tablolar, PNG grafikler ve tek dosyalık HTML rapor."""

from __future__ import annotations

import base64
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt

from sera import plotting as P

SUMMARY_COLS = {
    "label": "Scenario",
    "temp_mean": "Mean temperature (°C)",
    "dli_mean": "Mean DLI (mol/m²/day)",
    "env_multiplier_mean": "Mean environmental multiplier",
    "final_height_cm": "Final height (cm)",
    "vs_baseline_pct": "vs baseline (%)",
    "day_reach_50cm": "Day reaching 50 cm",
    "final_stage": "Final L-system stage",
}


def pretty_summary(summary):
    cols = [c for c in SUMMARY_COLS if c in summary.columns]
    return summary[cols].rename(columns=SUMMARY_COLS).round(2)


def fig_to_png_bytes(fig, dpi: int = 130) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def build_figures(cfg: Dict, res: Dict, plant_day: int | None = None) -> Dict[str, bytes]:
    scs = res["scenarios"]
    days = int(res["daily"]["day"].max())
    plant_day = plant_day or days
    first = scs[0]
    strip_days = sorted({max(1, int(round(days * f))) for f in (0.1, 0.25, 0.5, 0.75, 1.0)})
    return {
        "01_height_comparison": fig_to_png_bytes(P.fig_height(res["daily"], scs, scs)),
        "02_growth_rate": fig_to_png_bytes(P.fig_growth_rate(res["daily"], scs, scs)),
        "03_stress_factors": fig_to_png_bytes(P.fig_factors(res["hourly"], scs, scs)),
        "04_climate_profile": fig_to_png_bytes(P.fig_climate_profile(res["hourly"], scs, scs)),
        "05_plant_structures": fig_to_png_bytes(P.fig_plants(cfg, res["daily"], scs, plant_day)),
        "06_development_strip": fig_to_png_bytes(
            P.fig_filmstrip(cfg, res["daily"], first["key"], first.get("label", first["key"]), strip_days)),
        "07_mapping_original_vs_new": fig_to_png_bytes(P.fig_mapping(cfg, res["daily"], first["key"])),
        "08_structure_original_vs_new": fig_to_png_bytes(P.fig_original_vs_new(cfg)),
    }


def _img(b: bytes, alt: str) -> str:
    return f'<img alt="{alt}" src="data:image/png;base64,{base64.b64encode(b).decode()}">'


def html_report(cfg: Dict, res: Dict, figs: Dict[str, bytes]) -> str:
    summ = pretty_summary(res["summary"]).to_html(index=False, border=0, classes="t", na_rep="—")
    fact = P.factor_table(res["hourly"], res["scenarios"]).round(3).to_html(border=0, classes="t")
    ovn = P.original_vs_new_table(cfg).to_html(index=False, border=0, classes="t")
    sim = cfg["simulation"]
    params = json.dumps({k: cfg[k] for k in ("simulation", "environment", "growth")}, indent=2,
                        ensure_ascii=False)
    f = {k: _img(v, k) for k, v in figs.items()}
    w = cfg['growth']['light_weight']
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Greenhouse Growth Report</title>
<style>
:root{{--bg:#fff;--fg:#222;--muted:#666;--line:#e3e3e3;--accent:#2e7d32}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:1080px;margin:0 auto;padding:24px 16px 64px}}
h1{{font-size:1.6rem;margin:.2em 0}} h2{{font-size:1.2rem;margin-top:2.2em;border-bottom:2px solid var(--accent);padding-bottom:4px}}
.muted{{color:var(--muted)}} img{{max-width:100%;height:auto;display:block;margin:12px 0}}
.t{{border-collapse:collapse;font-size:13px;margin:8px 0;width:100%}}
.t th,.t td{{padding:5px 8px;border-bottom:1px solid var(--line);text-align:right}}
.t th:first-child,.t td:first-child{{text-align:left}}
.wrap{{overflow-x:auto}} .note{{background:#f5f8f2;border-left:4px solid var(--accent);padding:10px 14px;margin:12px 0}}
pre{{background:#f6f6f6;padding:12px;overflow-x:auto;font-size:12px}}
</style></head><body><main>
<h1>Greenhouse plant growth + L-system structure prototype</h1>
<p class="muted">Generated: {datetime.now():%Y-%m-%d %H:%M} · {sim['days']} days · {sim['interval_minutes']}-min step · seed {sim['seed']}</p>
<div class="note">This report shows how a simplified <b>plant-height</b> growth model behaves under different temperature
and light scenarios, and how that height is turned into structure by a parametric L-system. The input climate is
synthetic; results have not been validated against real plant measurements. No carbon balance, biomass partitioning
or nitrogen is modelled.</div>

<h2>1. Scenario summary</h2><div class="wrap">{summ}</div>
{f['01_height_comparison']}{f['02_growth_rate']}

<h2>2. Which factor limits growth?</h2>
<p>Growth = r<sub>max</sub> · f<sub>T</sub> · (w·f<sub>I</sub> + 1 − w) · f<sub>CO2</sub> · f<sub>RH</sub> · logistic term.
The table shows each factor averaged over all hours.</p>
{f['03_stress_factors']}<div class="wrap">{fact}</div>
<div class="note"><b>Model limitation:</b> with light weight w = {w}, the multiplier is still {1 - w:.1f} when light is
zero (growth at night). Light scenarios therefore differ much less than temperature scenarios. Adjustable via
<code>light_weight</code> in <code>config/default.toml</code>.</div>
{f['04_climate_profile']}

<h2>3. Growth → structure</h2>
{f['05_plant_structures']}{f['06_development_strip']}

<h2>4. Changes from the original version</h2>
{f['07_mapping_original_vs_new']}{f['08_structure_original_vs_new']}
<div class="wrap">{ovn}</div>
<p>In the original version the drawn plant is only about 20–37% of the simulated height, and the number of segments
jumps at the thresholds (e.g. 10 → 38 between 59 and 61 cm). In the new version the drawn height equals the simulated
height and stage transitions are continuous.</p>

<h2>5. Parameters used</h2><pre>{params}</pre>
</main></body></html>"""


def export_all(cfg: Dict, res: Dict, out_dir: Path, plant_day: int | None = None) -> Dict[str, Path]:
    out_dir = Path(out_dir)
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)
    paths = {}
    for name in ("hourly", "daily", "summary"):
        p = out_dir / f"{name}.csv"
        res[name].to_csv(p, index=False, encoding="utf-8-sig")
        paths[name] = p
    figs = build_figures(cfg, res, plant_day)
    for k, b in figs.items():
        p = out_dir / "figures" / f"{k}.png"
        p.write_bytes(b)
        paths[k] = p
    p = out_dir / "report.html"
    p.write_text(html_report(cfg, res, figs), encoding="utf-8")
    paths["report"] = p
    return paths
