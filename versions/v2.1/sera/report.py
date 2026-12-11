"""Sonuçları dosyalara yazar: CSV tablolar, PNG grafikler ve tek dosyalık HTML rapor (v2)."""

from __future__ import annotations

import base64
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import matplotlib.pyplot as plt

from sera import plotting as P
from sera.structure import lstring, plant_at_day

SUMMARY_COLS = {
    "label": "Scenario",
    "Td_mean": "Mean temp. (°C)",
    "dli_mean": "Mean DLI (mol/m²/day)",
    "co2_mean": "Mean CO₂ (ppm)",
    "N": "Nodes N",
    "LAI": "LAI",
    "W": "W (g/m²)",
    "W_vs_base_pct": "W vs baseline (%)",
    "Wm": "Wm (g/m²)",
    "Wm_vs_base_pct": "Wm vs baseline (%)",
    "fresh_yield_kg_m2": "Fresh yield (kg/m²)",
    "first_ripe_day": "First ripe fruit (day)",
    "height_cm": "Height (cm)",
    "n_trusses": "Trusses",
}

V1V2_COLS = {
    "label": "Scenario",
    "v1_height_cm": "v1 height (cm)",
    "v1_height_pct": "v1 height change (%)",
    "v2_height_cm": "v2 height (cm)",
    "v2_W_pct": "v2 W change (%)",
    "v2_Wm_pct": "v2 Wm change (%)",
}

UNVERIFIED = ("Parameters and equations were checked against Jones et al. (1999), Jones et al. (1991) and "
              "Shamshiri et al. (2016) (see VALIDATION.md). λ(Td) is not defined in any source (set to 1) and the "
              "Tmin in f_F is not given (8 °C assumed). Against the Gainesville 1994 simulation curves of Jones et al. "
              "(1999), rebuilt from the paper's climate summaries and read from the figures, the cool treatment is "
              "within ±10%, but LAI is +53% and fruit −59% in the hot treatment. This is a consistency check, not an "
              "independent validation. Plant height comes from assumed internode lengths and has not been compared "
              "with measurements.")


def pretty(df, cols):
    use = [c for c in cols if c in df.columns]
    return df[use].rename(columns=cols).round(2)


def fig_to_png_bytes(fig, dpi: int = 120) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def build_figures(cfg: Dict, res: Dict, plant_day: Optional[int] = None) -> Dict[str, bytes]:
    scs, daily, hourly = res["scenarios"], res["daily"], res["hourly"]
    days = int(daily["day"].max())
    plant_day = plant_day or days
    first = scs[0]
    strip = sorted({max(1, int(round(days * f))) for f in (0.1, 0.25, 0.5, 0.75, 1.0)})
    figs = {
        "01_states": P.fig_states(daily, scs, scs),
        "02_photosynthesis_respiration": P.fig_pg_rm(daily, scs, scs),
        "03_limiters": P.fig_limiters(daily, scs, scs),
        "04_climate_profile": P.fig_climate_profile(hourly, scs, scs),
        "05_plant_structures": P.fig_plants(cfg, daily, scs, plant_day),
        "06_development_strip": P.fig_filmstrip(cfg, daily, first["key"], first.get("label", first["key"]), strip),
    }
    if "v1_vs_v2" in res and (res["v1_vs_v2"]["scenario"] == "baseline").any():
        figs["07_v1_vs_v2"] = P.fig_v1_v2(res["v1_vs_v2"])
    return {k: fig_to_png_bytes(v) for k, v in figs.items()}


def _img(b: bytes, alt: str) -> str:
    return f'<img alt="{alt}" src="data:image/png;base64,{base64.b64encode(b).decode()}">'


def html_report(cfg: Dict, res: Dict, figs: Dict[str, bytes]) -> str:
    sim = cfg["simulation"]
    summ = pretty(res["summary"], SUMMARY_COLS).to_html(index=False, border=0, classes="t", na_rep="—")
    lim = P.limiter_table(res["daily"], res["scenarios"]).round(3).to_html(border=0, classes="t")
    v1v2 = (pretty(res["v1_vs_v2"], V1V2_COLS).to_html(index=False, border=0, classes="t", na_rep="—")
            if "v1_vs_v2" in res else "")
    params = json.dumps({k: cfg[k] for k in ("simulation", "environment", "tomgro", "structure", "output")},
                        indent=2, ensure_ascii=False)
    first_daily = res["daily"][res["daily"]["scenario"] == res["scenarios"][0]["key"]]
    word = plant_at_day(first_daily, int(first_daily["day"].max()), cfg).word
    f = {k: _img(v, k) for k, v in figs.items()}
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Greenhouse Prototype v2</title>
<style>
:root{{--bg:#fff;--fg:#222;--muted:#666;--line:#e3e3e3;--accent:#2e7d32;--warn:#fff4e5}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:24px 16px 64px}}
h1{{font-size:1.6rem;margin:.2em 0}} h2{{font-size:1.2rem;margin-top:2.2em;border-bottom:2px solid var(--accent);padding-bottom:4px}}
.muted{{color:var(--muted)}} img{{max-width:100%;height:auto;display:block;margin:12px 0}}
.t{{border-collapse:collapse;font-size:12.5px;margin:8px 0;width:100%}}
.t th,.t td{{padding:5px 7px;border-bottom:1px solid var(--line);text-align:right}}
.t th:first-child,.t td:first-child{{text-align:left}}
.wrap{{overflow-x:auto}} .note{{background:#f5f8f2;border-left:4px solid var(--accent);padding:10px 14px;margin:12px 0}}
.warn{{background:var(--warn);border-left:4px solid #e08a00;padding:10px 14px;margin:12px 0}}
pre{{background:#f6f6f6;padding:12px;overflow-x:auto;font-size:12px;white-space:pre-wrap}}
</style></head><body><main>
<h1>Greenhouse Prototype v2 — TOMGRO + tomato L-system</h1>
<p class="muted">Generated: {datetime.now():%Y-%m-%d %H:%M} · {sim['days']} days · seed {sim['seed']} · photosynthesis: {cfg['tomgro'].get('photosynthesis_integration','hourly')}</p>
<div class="note"><b>Prototype with a growth model adapted from reduced TOMGRO and an L-system-generated tomato
architecture, driven by synthetic inputs.</b> TOMGRO (Jones, Kenig &amp; Vallejos 1999) computes node number, LAI, total,
fruit and mature fruit dry weight. A table L-system rewrites the plant every day (growth, pruning and leaf-area rules)
using TOMGRO's N, LAI and thermal time; the drawing is the turtle interpretation of the produced string. Coupling is
one-way and the model is not calibrated to a specific greenhouse.</div>
<div class="warn"><b>Validation status:</b> {UNVERIFIED}</div>

<h2>1. Scenario summary (final day)</h2><div class="wrap">{summ}</div>
{f['01_states']}

<h2>2. Carbon: photosynthesis and respiration</h2>
{f['02_photosynthesis_respiration']}
<h2>3. Temperature responses</h2>
{f['03_limiters']}<div class="wrap">{lim}</div>
{f['04_climate_profile']}

<h2>4. Structure</h2>
<p>L-system string on the final day ({res['scenarios'][0].get('label','')}; first 40 of {len(word)} modules, produced by
the daily rewriting rules and interpreted by the turtle to draw the plant):<br><code>{lstring(word, 40)}</code></p>
{f['05_plant_structures']}{f['06_development_strip']}

<h2>5. v1 vs v2</h2>
<p>In v1, halving the light reduced plant height by only a few percent; in v2 photosynthesis depends directly on light
and CO₂. The large loss in the hot scenario comes from the PGRED table of Jones et al. (1991) (photosynthesis falls
steeply above 28 °C) and from fruit abortion. In v2, light and CO₂ do not change the structure: node appearance in
TOMGRO depends on temperature only.</p>
{f.get('07_v1_vs_v2','')}<div class="wrap">{v1v2}</div>

<h2>6. Parameters</h2><pre>{params}</pre>
</main></body></html>"""


def export_all(cfg: Dict, res: Dict, out_dir: Path, plant_day: Optional[int] = None) -> Dict[str, Path]:
    out_dir = Path(out_dir)
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)
    paths = {}
    tables = {"daily": res["daily"], "hourly_climate": res["hourly"], "summary": res["summary"]}
    if "v1_vs_v2" in res:
        tables["v1_vs_v2"] = res["v1_vs_v2"]
    for name, df in tables.items():
        p = out_dir / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8-sig")
        paths[name] = p
    figs = build_figures(cfg, res, plant_day)
    for k, b in figs.items():
        p = out_dir / "figures" / f"{k}.png"
        p.write_bytes(b)
        paths[k] = p
    p = out_dir / "report_v2.html"
    p.write_text(html_report(cfg, res, figs), encoding="utf-8")
    paths["report"] = p
    return paths
