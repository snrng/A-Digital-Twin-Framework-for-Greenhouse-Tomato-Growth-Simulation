"""
Sera Prototipi v2 — Streamlit arayüzü (reduced TOMGRO + domates L-system). Arayüz dili: İngilizce.

Çalıştırma:   python -m streamlit run app.py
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

st.set_page_config(page_title="Greenhouse Prototype v2", page_icon="🍅", layout="wide")


def show(fig) -> None:
    st.pyplot(fig)
    plt.close(fig)


@st.cache_data(show_spinner="Simulating scenarios…")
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

st.sidebar.title("🎛️ Experiment settings")
chosen = st.sidebar.multiselect(
    "Scenarios to compare", options=list(labels),
    default=[k for k in ("baseline", "cool", "hot", "low_light", "co2_400") if k in labels],
    format_func=lambda k: labels[k],
)

with st.sidebar.expander("➕ Custom scenario", expanded=False):
    use_custom = st.checkbox("Add custom scenario", value=False)
    env = cfg["environment"]
    c_temp = st.slider("Mean temperature (°C)", 10.0, 35.0, float(env["base_temp"]), 0.5)
    c_par = st.slider("Peak PAR (µmol/m²/s)", 100.0, 1200.0, float(env["max_par"]), 25.0)
    c_co2 = st.slider("Mean CO₂ (ppm)", 350.0, 1200.0, float(env["base_co2"]), 50.0)

with st.sidebar.expander("⚙️ Model settings", expanded=False):
    cfg["simulation"]["days"] = st.slider("Simulation length (days)", 30, 180, int(cfg["simulation"]["days"]), 5)
    cfg["simulation"]["seed"] = int(st.number_input("Random seed", 0, 10_000, int(cfg["simulation"]["seed"])))
    cfg["tomgro"]["rho"] = st.slider("Plant density ρ (plants/m²)", 1.5, 4.5, float(cfg["tomgro"]["rho"]), 0.1)
    integ = ["hourly", "daily_mean"]
    cfg["tomgro"]["photosynthesis_integration"] = st.selectbox(
        "Photosynthesis integration", integ, index=integ.index(cfg["tomgro"]["photosynthesis_integration"]),
        format_func=lambda v: ("Hourly sum (Jones 1999)" if v == "hourly"
                               else "Daily mean light (not in the paper; comparison only)"),
    )

with st.sidebar.expander("🍅 Structure settings", expanded=False):
    s_cfg = cfg["structure"]
    s_cfg["first_truss_node"] = int(st.slider("First truss node n1", 6, 12, int(s_cfg["first_truss_node"])))
    s_cfg["leaves_per_truss"] = int(st.slider("Leaves between trusses s", 2, 4, int(s_cfg["leaves_per_truss"])))
    s_cfg["internode_max_cm"] = st.slider("Mature internode length (cm)", 5.0, 12.0,
                                          float(s_cfg["internode_max_cm"]), 0.5)

st.sidebar.caption("Defaults come from `config/default.toml`.")

custom = []
if use_custom:
    custom = [{"key": "custom", "label": f"Custom ({c_temp:.1f} °C, {c_par:.0f} PAR, {c_co2:.0f} ppm)",
               "base_temp": c_temp, "max_par": c_par, "base_co2": c_co2}]
if not chosen and not custom:
    st.warning("Select at least one scenario in the sidebar.")
    st.stop()

res = simulate(json.dumps(cfg), tuple(chosen + [c["key"] for c in custom]), json.dumps(custom))
scs, daily, hourly, summary = res["scenarios"], res["daily"], res["hourly"], res["summary"]
palette_ref = defined + [{"key": "custom", "label": "Custom"}]
n_days = int(daily["day"].max())

# ---------------------------------------------------------------------------
# Başlık + kartlar
# ---------------------------------------------------------------------------
st.title("🍅 Greenhouse Prototype v2 — TOMGRO + tomato L-system")
st.caption(
    "Synthetic greenhouse climate → reduced TOMGRO (nodes, LAI, dry weight, fruit) → tomato structure. "
    f"{cfg['simulation']['days']} days, same initial state and same random seed. "
    "Not calibrated to a specific greenhouse."
)

base_wm = summary.loc[summary["scenario"] == "baseline", "Wm"]
for chunk in [summary.iloc[i:i + 4] for i in range(0, len(summary), 4)]:
    cols = st.columns(4)
    for col, r in zip(cols, chunk.itertuples()):
        delta = None
        if len(base_wm) and r.scenario != "baseline" and base_wm.iloc[0] > 0:
            delta = f"{100 * (r.Wm / base_wm.iloc[0] - 1):+.0f}% mature fruit"
        col.metric(r.label, f"{r.fresh_yield_kg_m2:.1f} kg/m² fresh", delta)

tabs = st.tabs(["📈 Growth (TOMGRO)", "🍅 Plant structure", "🌡️ Carbon & temperature", "🔁 v1 vs v2",
                "💾 Data & export", "ℹ️ Model & assumptions"])

# 1 — Büyüme ---------------------------------------------------------------
with tabs[0]:
    show(P.fig_states(daily, scs, palette_ref))
    st.subheader("Scenario summary (final day)")
    st.dataframe(pretty(summary, SUMMARY_COLS))
    st.caption(f"Fresh yield = Wm / {cfg['output']['fruit_dry_matter_fraction']} "
               "(assumed fruit dry-matter fraction).")

# 2 — Yapı ------------------------------------------------------------------
with tabs[1]:
    day = st.slider("Day", 0, n_days, n_days, key="plant_day")
    show(P.fig_plants(cfg, daily, scs, day))
    info = []
    for s in scs:
        pl = plant_at_day(daily[daily["scenario"] == s["key"]], day, cfg)
        ripe = sum(1 for *_, wf, wm in pl.trusses if wf > 0 and wm / wf > 0.99)
        info.append({"Scenario": s["label"], "Height (cm)": round(pl.height_cm, 1), "Nodes": pl.n_nodes,
                     "Leaves (kept)": pl.n_leaves, "Trusses": pl.n_trusses, "Ripe trusses": ripe,
                     "Mean leaf area (m²)": round(pl.lai_scale, 4),
                     "Leaf area × ρ (= LAI)": round(pl.leaf_area_per_m2(cfg["tomgro"]["rho"]), 3)})
    st.dataframe(pd.DataFrame(info))
    with st.expander("L-system string on this day (first scenario)"):
        pl0 = plant_at_day(daily[daily["scenario"] == scs[0]["key"]], day, cfg)
        st.code(lstring(pl0.word), language="text")
        st.caption("This string is produced by the daily rewriting rules (growth table + pruning table) and is the "
                   "only input to the drawing.")
    st.markdown("---")
    strip_key = st.selectbox("Scenario for the development strip", [s["key"] for s in scs],
                             format_func=lambda k: next(s["label"] for s in scs if s["key"] == k))
    strip_days = sorted({max(1, int(round(n_days * f))) for f in (0.1, 0.25, 0.5, 0.75, 1.0)})
    show(P.fig_filmstrip(cfg, daily, strip_key, next(s["label"] for s in scs if s["key"] == strip_key),
                         strip_days))
    st.caption("Leaf area: each leaf receives TOMGRO's LAI increment while it is the youngest leaf, so mature leaves "
               "keep their area; after LAImax the oldest leaves are pruned to hold LAI constant. Fruit is distributed "
               "over trusses by a visual rule (age-based weights; ripening from the bottom); organ-level carbon "
               "partitioning comes in a later version. Height comes from assumed internode lengths (not measured).")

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
        "v1 was a **height** model: its light term `0.6·f_I + 0.4` allowed growth at night and made light effects "
        "weak. In v2, photosynthesis is computed hourly from light, CO₂ and LAI. On the other hand, light and CO₂ "
        "do not change the **structure** in v2: node appearance in TOMGRO depends on temperature only."
    )
    v1v2 = res["v1_vs_v2"]
    if (v1v2["scenario"] == "baseline").any() and len(v1v2) > 1:
        show(P.fig_v1_v2(v1v2))
    else:
        st.info("Select the baseline scenario and at least one other scenario to see the comparison chart.")
    st.dataframe(pretty(v1v2, V1V2_COLS))

# 5 — Veri ve dışa aktarım --------------------------------------------------
with tabs[4]:
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("Summary (CSV)", summary.to_csv(index=False).encode("utf-8-sig"),
                       "summary_v2.csv", "text/csv")
    c2.download_button("Daily (CSV)", daily.to_csv(index=False).encode("utf-8-sig"), "daily_v2.csv", "text/csv")
    c3.download_button("Hourly climate (CSV)", hourly.to_csv(index=False).encode("utf-8-sig"),
                       "hourly_climate.csv", "text/csv")
    c4.download_button("v1 vs v2 (CSV)", res["v1_vs_v2"].to_csv(index=False).encode("utf-8-sig"),
                       "v1_vs_v2.csv", "text/csv")
    if st.button("Build HTML report"):
        with st.spinner("Building report…"):
            figs = build_figures(cfg, res, st.session_state.get("plant_day", n_days))
            st.session_state["report_html"] = html_report(cfg, res, figs)
    if "report_html" in st.session_state:
        st.download_button("Download HTML report", st.session_state["report_html"].encode("utf-8"),
                           "greenhouse_report_v2.html", "text/html")
    st.subheader("Daily data preview")
    st.dataframe(daily.round(3).head(300))

# 6 — Model ve varsayımlar --------------------------------------------------
with tabs[5]:
    st.markdown("**Pipeline:** `config/default.toml` → `sera/environment.py` (hourly climate) → "
                "`sera/tomgro.py` (daily TOMGRO) → `sera/structure.py` (tomato L-system) → outputs.")
    st.markdown("**State equations** — Jones, Kenig & Vallejos (1999), reduced TOMGRO")
    st.latex(r"\frac{dN}{dt} = N_m\,\overline{f_N(T)}\quad\text{(hourly)}")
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
    st.markdown("Sources: state equations and parameters from Jones et al. (1999); photosynthesis and PGRED from "
                "Jones et al. (1991); the forms of f_N, Q_e(T), f_R, f_F, g and D_F from Shamshiri et al. (2016). "
                "Details: `VALIDATION.md`.")
    st.markdown("""**Structure — table L-system, rewritten once per day** (modules: A apex, I(k,a) internode, L(k,a,A) leaf,
T(j,k,a) truss; a = thermal age in °C·day, ΔTT = max(0, Td − 10 °C)):

| Table | Rule | Meaning |
|---|---|---|
| Growth | I(k,a) → I(k,a+ΔTT), L(k,a,A) → L(k,a+ΔTT,A), T(j,k,a) → T(j,k,a+ΔTT) | ageing |
| Growth | A → I(n,0) [L(n,0,0)] … A, or I(n,0) [T(j,n,0)] on truss nodes | one phytomer per new node n from TOMGRO's N |
| Pruning | L(k,a,A) → ε for the oldest leaves while ρ·ΣA > LAImax | only after LAImax (J99 p.258) |
| Leaf area | youngest L(k,a,A) → L(k,a,A+ΔA), ΔA = LAI/ρ − ΣA | each leaf gets the LAI produced while it is youngest |

Truss nodes (J99 p.256): first truss at node n1, then every fourth node (3 leaves + 1 truss), so the node count
of the string equals TOMGRO's N. The drawing is produced only by interpreting this string with a turtle.""")
    st.latex(r"\ell_I(a)=\ell_{max}\,\frac{1}{1+e^{-(a-a_{50})/s}},\qquad H=\sum_k \ell_I(a_k)")
    st.warning(UNVERIFIED)
    st.markdown("""
**Consistency check (not an independent validation):** the Gainesville 1994 experiment of Jones et al. (1999) was
re-simulated with a climate rebuilt from the paper's summaries and compared with the paper's simulated curves read
from its figures. Cool treatment: within ±10%. Hot treatment: LAI +53%, fruit −59% (λ(Td) is not defined in the
sources). Run: `python validation/gainesville_1994.py`.

**What this prototype is not:** it is not calibrated to your greenhouse; the climate is synthetic; the structure does
not feed back on growth (one-way coupling); fruit distribution over trusses is visual; organ growth parameters are
estimates.

**Implementation choices:** GRnet may be negative (J99 eq. 5; set `clip_negative_growth = true` for the J91 behaviour);
fruit growth uses only positive net growth; LAI is capped at LAImax within a daily step. Night PAR is exactly zero and
"daytime" means PAR > `day_par_threshold`.
""")
    st.json({"tomgro": cfg["tomgro"], "structure": cfg["structure"]}, expanded=False)
