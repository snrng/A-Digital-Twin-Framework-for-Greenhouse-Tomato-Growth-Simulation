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
from sera.structure import lstring

SUMMARY_COLS = {
    "label": "Senaryo",
    "Td_mean": "Ort. sıcaklık (°C)",
    "dli_mean": "Ort. DLI (mol/m²/gün)",
    "co2_mean": "Ort. CO₂ (ppm)",
    "N": "Düğüm N",
    "LAI": "LAI",
    "W": "W (g/m²)",
    "W_vs_base_pct": "W, referansa göre (%)",
    "Wm": "Wm (g/m²)",
    "Wm_vs_base_pct": "Wm, referansa göre (%)",
    "fresh_yield_kg_m2": "Taze verim (kg/m²)",
    "first_ripe_day": "İlk olgun meyve (gün)",
    "height_cm": "Boy (cm)",
    "n_trusses": "Salkım",
}

V1V2_COLS = {
    "label": "Senaryo",
    "v1_height_cm": "v1 boy (cm)",
    "v1_height_pct": "v1 boy farkı (%)",
    "v2_height_cm": "v2 boy (cm)",
    "v2_W_pct": "v2 W farkı (%)",
    "v2_Wm_pct": "v2 Wm farkı (%)",
}

UNVERIFIED = ("Parametreler ve denklemler Jones ve ark. (1999), Jones ve ark. (1991) ve Shamshiri ve ark. (2016) "
              "ile tek tek karşılaştırıldı (DOGRULAMA.md). İki açık kaldı: λ(Td) hiçbir kaynakta tanımlı değil "
              "(1 alındı) ve f_F'deki Tmin değeri verilmemiş (8 °C varsayıldı). Gainesville 1994 deneyinin yaklaşık "
              "yeniden üretiminde serin işlem ±%10 içinde tuttu; sıcaklık arttıkça LAI fazla tahmin ediliyor "
              "(ılık +%18, sıcak +%53), büyük olasılıkla λ(Td) eksikliğinden.")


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
        "01_durumlar": P.fig_states(daily, scs, scs),
        "02_fotosentez_solunum": P.fig_pg_rm(daily, scs, scs),
        "03_sinirlayicilar": P.fig_limiters(daily, scs, scs),
        "04_iklim_profili": P.fig_climate_profile(hourly, scs, scs),
        "05_bitki_yapilari": P.fig_plants(cfg, daily, scs, plant_day),
        "06_gelisim_seridi": P.fig_filmstrip(cfg, daily, first["key"], first.get("label", first["key"]), strip),
    }
    if "v1_vs_v2" in res and (res["v1_vs_v2"]["scenario"] == "baseline").any():
        figs["07_v1_v2"] = P.fig_v1_v2(res["v1_vs_v2"])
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
    n_last = int(res["daily"].loc[res["daily"]["scenario"] == res["scenarios"][0]["key"], "N"].iloc[-1])
    f = {k: _img(v, k) for k, v in figs.items()}
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sera Prototipi v2</title>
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
<h1>Sera Prototipi v2 — TOMGRO + domates L-system</h1>
<p class="muted">Oluşturma: {datetime.now():%Y-%m-%d %H:%M} · {sim['days']} gün · tohum {sim['seed']} · fotosentez: {cfg['tomgro'].get('photosynthesis_integration','hourly')}</p>
<div class="note">Büyüme reduced TOMGRO (Jones, Kenig &amp; Vallejos 1999) ile hesaplanır: düğüm sayısı, LAI, toplam,
meyve ve olgun meyve kuru maddesi. Domates yapısı bu çıktılardan tek yönlü beslenir; organ yaşları derece-gün ile
ilerler, yapıdaki yaprak alanı TOMGRO'nun LAI'sine eşitlenir ve boy, boğum aralarının toplamı olarak çıkar.
İklim sentetiktir; model kalibre edilmemiştir.</div>
<div class="warn"><b>Doğrulama durumu:</b> {UNVERIFIED}</div>

<h2>1. Senaryo özeti (son gün)</h2><div class="wrap">{summ}</div>
{f['01_durumlar']}

<h2>2. Karbon: fotosentez ve solunum</h2>
{f['02_fotosentez_solunum']}
<h2>3. Sıcaklık yanıtları</h2>
{f['03_sinirlayicilar']}<div class="wrap">{lim}</div>
{f['04_iklim_profili']}

<h2>4. Yapı</h2>
<p>L-string (referans, son gün, ilk {n_last} düğüm): <code>{lstring(min(n_last, 14), cfg['structure'])} …</code></p>
{f['05_bitki_yapilari']}{f['06_gelisim_seridi']}

<h2>5. v1 ve v2</h2>
<p>v1'de ışığı yarıya indirmek boyu yalnızca birkaç yüzde azaltıyordu; v2'de fotosentez doğrudan ışık ve CO₂'ye bağlı.
Sıcak senaryodaki büyük kayıp, J91'deki PGRED tablosundan (28 °C üstünde fotosentez hızla düşer) ve meyve dökümünden gelir.
v2'de ışık ve CO₂ yapıyı değiştirmez: düğüm oluşumu TOMGRO'da yalnızca sıcaklığa bağlıdır.</p>
{f.get('07_v1_v2','')}<div class="wrap">{v1v2}</div>

<h2>6. Parametreler</h2><pre>{params}</pre>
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
    p = out_dir / "rapor_v2.html"
    p.write_text(html_report(cfg, res, figs), encoding="utf-8")
    paths["report"] = p
    return paths
