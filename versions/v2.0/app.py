"""
Sera Prototipi v2 — Streamlit arayüzü (reduced TOMGRO + domates L-system)

Çalıştırma:   streamlit run app.py
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from sera import plotting as P  # noqa: E402
from sera.config import load_config, scenario_list  # noqa: E402
from sera.report import (SUMMARY_COLS, UNVERIFIED, V1V2_COLS, build_figures, html_report,  # noqa: E402
                         pretty)
from sera.simulation import run_all  # noqa: E402
from sera.structure import lstring, plant_at_day  # noqa: E402

st.set_page_config(page_title="Sera Prototipi v2", page_icon="🍅", layout="wide")


def show(fig) -> None:
    st.pyplot(fig)
    plt.close(fig)


@st.cache_data(show_spinner="Senaryolar simüle ediliyor…")
def simulate(cfg_json: str, keys: tuple, extra_json: str):
    cfg = json.loads(cfg_json)
    return run_all(cfg, keys=list(keys), extra=json.loads(extra_json) or None)


# ---------------------------------------------------------------------------
# Kenar çubuğu
# ---------------------------------------------------------------------------
BASE = load_config()
cfg = copy.deepcopy(BASE)
defined = scenario_list(cfg)
labels = {s["key"]: s["label"] for s in defined}

st.sidebar.title("🎛️ Deney ayarları")
chosen = st.sidebar.multiselect(
    "Karşılaştırılacak senaryolar", options=list(labels),
    default=[k for k in ("baseline", "cool", "hot", "low_light", "co2_400") if k in labels],
    format_func=lambda k: labels[k],
)

with st.sidebar.expander("➕ Kendi senaryon", expanded=False):
    use_custom = st.checkbox("Özel senaryoyu ekle", value=False)
    env = cfg["environment"]
    c_temp = st.slider("Ortalama sıcaklık (°C)", 10.0, 35.0, float(env["base_temp"]), 0.5)
    c_par = st.slider("Tepe PAR ışığı (µmol/m²/s)", 100.0, 1200.0, float(env["max_par"]), 25.0)
    c_co2 = st.slider("Ortalama CO₂ (ppm)", 350.0, 1200.0, float(env["base_co2"]), 50.0)

with st.sidebar.expander("⚙️ Model ayarları", expanded=False):
    cfg["simulation"]["days"] = st.slider("Simülasyon süresi (gün)", 30, 180, int(cfg["simulation"]["days"]), 5)
    cfg["simulation"]["seed"] = int(st.number_input("Rastgelelik tohumu", 0, 10_000, int(cfg["simulation"]["seed"])))
    cfg["tomgro"]["rho"] = st.slider("Bitki yoğunluğu ρ (bitki/m²)", 1.5, 4.5, float(cfg["tomgro"]["rho"]), 0.1)
    integ = ["hourly", "daily_mean"]
    cfg["tomgro"]["photosynthesis_integration"] = st.selectbox(
        "Fotosentez hesabı", integ, index=integ.index(cfg["tomgro"]["photosynthesis_integration"]),
        format_func=lambda v: "Saatlik toplam (Jones 1999)" if v == "hourly" else "Günlük ortalama ışık (yayında yok, karşılaştırma)",
    )

with st.sidebar.expander("🍅 Yapı ayarları", expanded=False):
    s_cfg = cfg["structure"]
    s_cfg["first_truss_node"] = int(st.slider("İlk salkım düğümü n1", 6, 12, int(s_cfg["first_truss_node"])))
    s_cfg["leaves_per_truss"] = int(st.slider("Salkımlar arası yaprak s", 2, 4, int(s_cfg["leaves_per_truss"])))
    s_cfg["n_keep"] = int(st.slider("Budanmadan kalan yaprak", 10, 30, int(s_cfg["n_keep"])))
    s_cfg["internode_max_cm"] = st.slider("Olgun boğum arası (cm)", 5.0, 12.0, float(s_cfg["internode_max_cm"]), 0.5)

st.sidebar.caption("Varsayılanlar `config/default.toml` dosyasından gelir.")

custom = []
if use_custom:
    custom = [{"key": "custom", "label": f"Özel ({c_temp:.1f} °C, {c_par:.0f} PAR, {c_co2:.0f} ppm)",
               "base_temp": c_temp, "max_par": c_par, "base_co2": c_co2}]
if not chosen and not custom:
    st.warning("Kenar çubuğundan en az bir senaryo seçin.")
    st.stop()

res = simulate(json.dumps(cfg), tuple(chosen + [c["key"] for c in custom]), json.dumps(custom))
scs, daily, hourly, summary = res["scenarios"], res["daily"], res["hourly"], res["summary"]
palette_ref = defined + [{"key": "custom", "label": "Özel"}]
n_days = int(daily["day"].max())

# ---------------------------------------------------------------------------
# Başlık + kartlar
# ---------------------------------------------------------------------------
st.title("🍅 Sera Prototipi v2 — TOMGRO + domates L-system")
st.caption(
    "Sentetik sera iklimi → reduced TOMGRO (düğüm, LAI, kuru madde, meyve) → domates yapısı. "
    f"{cfg['simulation']['days']} gün, aynı başlangıç ve aynı tohum. Model kalibre edilmemiştir."
)

base_wm = summary.loc[summary["scenario"] == "baseline", "Wm"]
rows = [summary.iloc[i:i + 4] for i in range(0, len(summary), 4)]
for chunk in rows:
    cols = st.columns(4)
    for col, r in zip(cols, chunk.itertuples()):
        delta = None
        if len(base_wm) and r.scenario != "baseline" and base_wm.iloc[0] > 0:
            delta = f"{100 * (r.Wm / base_wm.iloc[0] - 1):+.0f}% olgun meyve"
        col.metric(r.label, f"{r.fresh_yield_kg_m2:.1f} kg/m² taze", delta)

tabs = st.tabs(["📈 Büyüme (TOMGRO)", "🍅 Bitki yapısı", "🌡️ Karbon ve sıcaklık", "🔁 v1 ve v2",
                "💾 Veri ve dışa aktarım", "ℹ️ Model ve varsayımlar"])

# 1 — Büyüme ---------------------------------------------------------------
with tabs[0]:
    show(P.fig_states(daily, scs, palette_ref))
    st.subheader("Senaryo özeti (son gün)")
    st.dataframe(pretty(summary, SUMMARY_COLS))
    st.caption(f"Taze verim = Wm / {cfg['output']['fruit_dry_matter_fraction']} (meyve kuru madde oranı varsayımı).")

# 2 — Yapı ------------------------------------------------------------------
with tabs[1]:
    day = st.slider("Gün", 0, n_days, n_days, key="plant_day")
    show(P.fig_plants(cfg, daily, scs, day))
    info = []
    for s in scs:
        pl = plant_at_day(daily[daily["scenario"] == s["key"]], day, cfg)
        ripe = sum(1 for *_, wf, wm in pl.trusses if wf > 0 and wm / wf > 0.99)
        info.append({"Senaryo": s["label"], "Boy (cm)": round(pl.height_cm, 1), "Düğüm": pl.n_nodes,
                     "Yaprak (kalan)": pl.n_leaves, "Salkım": pl.n_trusses, "Olgun salkım": ripe,
                     "Yaprak başına alan c (m²)": round(pl.lai_scale, 4),
                     "Yaprak alanı × ρ (= LAI)": round(pl.leaf_area_per_m2(cfg["tomgro"]["rho"]), 3)})
    st.dataframe(pd.DataFrame(info))
    with st.expander("L-string (ilk senaryo)"):
        pl0 = plant_at_day(daily[daily["scenario"] == scs[0]["key"]], day, cfg)
        st.code(lstring(pl0.n_nodes, cfg["structure"]), language="text")
    st.markdown("---")
    strip_key = st.selectbox("Gelişim şeridi için senaryo", [s["key"] for s in scs],
                             format_func=lambda k: next(s["label"] for s in scs if s["key"] == k))
    strip_days = sorted({max(1, int(round(n_days * f))) for f in (0.1, 0.25, 0.5, 0.75, 1.0)})
    show(P.fig_filmstrip(cfg, daily, strip_key, next(s["label"] for s in scs if s["key"] == strip_key),
                         strip_days))
    st.caption("Meyvenin salkımlara dağıtımı görsel bir kuraldır (yaşa göre ağırlık; olgunluk en alttan). "
               "Organlar arası karbon dağıtımı sonraki sürümdedir.")

# 3 — Karbon ve sıcaklık ----------------------------------------------------
with tabs[2]:
    show(P.fig_pg_rm(daily, scs, palette_ref))
    show(P.fig_limiters(daily, scs, palette_ref))
    st.dataframe(P.limiter_table(daily, scs).round(3))
    st.warning(UNVERIFIED)
    show(P.fig_climate_profile(hourly, scs, palette_ref))

# 4 — v1 ve v2 --------------------------------------------------------------
with tabs[3]:
    st.markdown(
        "v1 bir **boy** modeliydi; ışık terimi `0.6·f_I + 0.4` olduğu için gece de büyüme vardı ve ışık etkisi zayıftı. "
        "v2'de fotosentez saatlik ışık, CO₂ ve LAI'den hesaplanır. Buna karşılık v2'de ışık ve CO₂ **yapıyı** "
        "değiştirmez: TOMGRO'da düğüm oluşumu yalnızca sıcaklığa bağlıdır."
    )
    v1v2 = res["v1_vs_v2"]
    if (v1v2["scenario"] == "baseline").any() and len(v1v2) > 1:
        show(P.fig_v1_v2(v1v2))
    else:
        st.info("Karşılaştırma grafiği için referans senaryoyu ve en az bir senaryo daha seçin.")
    st.dataframe(pretty(v1v2, V1V2_COLS))

# 5 — Veri ve dışa aktarım --------------------------------------------------
with tabs[4]:
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("Özet (CSV)", summary.to_csv(index=False).encode("utf-8-sig"), "ozet_v2.csv", "text/csv")
    c2.download_button("Günlük (CSV)", daily.to_csv(index=False).encode("utf-8-sig"), "gunluk_v2.csv", "text/csv")
    c3.download_button("Saatlik iklim (CSV)", hourly.to_csv(index=False).encode("utf-8-sig"),
                       "saatlik_iklim.csv", "text/csv")
    c4.download_button("v1 ve v2 (CSV)", res["v1_vs_v2"].to_csv(index=False).encode("utf-8-sig"),
                       "v1_v2.csv", "text/csv")
    if st.button("HTML raporu oluştur"):
        with st.spinner("Rapor hazırlanıyor…"):
            figs = build_figures(cfg, res, st.session_state.get("plant_day", n_days))
            st.session_state["report_html"] = html_report(cfg, res, figs)
    if "report_html" in st.session_state:
        st.download_button("HTML raporu indir", st.session_state["report_html"].encode("utf-8"),
                           "sera_rapor_v2.html", "text/html")
    st.subheader("Günlük veri önizleme")
    st.dataframe(daily.round(3).head(300))

# 6 — Model ve varsayımlar --------------------------------------------------
with tabs[5]:
    st.markdown("**Akış:** `config/default.toml` → `sera/environment.py` (saatlik iklim) → "
                "`sera/tomgro.py` (günlük TOMGRO) → `sera/structure.py` (domates L-system) → çıktı.")
    st.markdown("**Durum denklemleri** — Jones, Kenig & Vallejos (1999), reduced TOMGRO")
    st.latex(r"\frac{dN}{dt} = N_m\,\overline{f_N(T)}\quad\text{(saatlik)}")
    st.latex(r"\frac{dLAI}{dt} = \rho\,\delta\,\lambda(T_d)\,\frac{e^{\beta(N-N_b)}}{1+e^{\beta(N-N_b)}}\,"
             r"\frac{dN}{dt}\quad (LAI<LAI_{max})")
    st.latex(r"\frac{dW_f}{dt} = GR_{net}\,\alpha_F\,f_F(T_d)\,\big(1-e^{-\nu(N-N_{FF})}\big)\,g(T_{day})"
             r"\quad (N>N_{FF})")
    st.latex(r"\frac{dW}{dt} = \min\Big(\frac{dW_f}{dt}+(V_{max}-p_1)\rho\frac{dN}{dt},\;"
             r"GR_{net}-p_1\rho\frac{dN}{dt}\Big)")
    st.latex(r"\frac{dW_m}{dt} = D_F(T_d)\,(W_f-W_m)\quad (N>N_{FF}+K_F)")
    st.latex(r"GR_{net}=\max\big(0,\,E\,(P_g-R_m)(1-f_R(N))\big)")
    st.latex(r"P_g=\overline{\frac{D\,LF_{max}\,PGRED(T)}{K}\ln\frac{(1-m)LF_{max}+Q_e(T)KI}"
             r"{(1-m)LF_{max}+Q_e(T)KI\,e^{-K\,LAI}}},\quad LF_{max}=\tau C")
    st.markdown("Kaynaklar: durum denklemleri ve parametreler Jones ve ark. (1999); fotosentez ve PGRED Jones ve ark. "
                "(1991); f_N, Q_e(T), f_R, f_F, g ve D_F biçimleri Shamshiri ve ark. (2016). Ayrıntı: `DOGRULAMA.md`.")
    st.markdown("**Yapı:** organ yaşları derece-gün (ΔTT = max(0, Td − 10 °C)); "
                "boğum arası ve yaprak boyu yaşın lojistik fonksiyonu; yapıdaki yaprak alanı × ρ = LAI; "
                "ilk salkım n1. düğümde, sonra her s yaprakta bir.")
    st.latex(r"\phi(a)=\frac{1}{1+e^{-(a-a_{50})/s}},\quad \ell_I(a)=\ell_{max}\phi(a),\quad "
             r"H=\sum_k \ell_I(a_k)")
    st.warning(UNVERIFIED)
    st.markdown("""
**Doğrulama:** Jones (1999) Gainesville 1994 deneyi, makaledeki iklim özetleriyle yaklaşık yeniden üretildi:
serin işlemde LAI, W, Wf ve Wm makale simülasyonunun ±%10'u içinde. Sıcaklık arttıkça LAI fazla tahmin ediliyor
(λ(Td) kaynaklarda tanımlı değil). Çalıştırma: `python validation/gainesville_1994.py`.

**Bu prototip ne değildir:** sizin seranıza kalibre edilmiş bir model değildir; iklim sentetiktir; yapı büyümeyi geri etkilemez
(tek yönlü bağlantı); meyvenin salkımlara dağıtımı görseldir; organ büyüme parametreleri tahminidir.

**Uygulamaya özgü güvenlik sınırları:** dW/dt ≥ dWf/dt, LAI ≤ LAImax, Wm ≤ Wf.
""")
    st.json({"tomgro": cfg["tomgro"], "structure": cfg["structure"]}, expanded=False)
