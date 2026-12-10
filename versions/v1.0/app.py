"""
Sera Büyüme + L-System Prototipi (v1) — Streamlit arayüzü (arayüz dili: İngilizce)

Çalıştırma:   python -m streamlit run app.py
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402

from sera import plotting as P  # noqa: E402
from sera.config import load_config, scenario_list  # noqa: E402
from sera.report import build_figures, html_report, pretty_summary  # noqa: E402
from sera.simulation import geometry_at_day, run_all  # noqa: E402

st.set_page_config(page_title="Greenhouse Growth Prototype", page_icon="🌱", layout="wide")


def show(fig) -> None:
    st.pyplot(fig)
    plt.close(fig)


@st.cache_data(show_spinner="Simulating scenarios…")
def simulate(cfg_json: str, keys: tuple, extra_json: str):
    cfg = json.loads(cfg_json)
    extra = json.loads(extra_json)
    return run_all(cfg, keys=list(keys), extra=extra or None)


# ---------------------------------------------------------------------------
# Kenar çubuğu
# ---------------------------------------------------------------------------
BASE_CFG = load_config()
cfg = copy.deepcopy(BASE_CFG)
all_defined = scenario_list(cfg)

st.sidebar.title("🎛️ Experiment settings")
labels = {s["key"]: s["label"] for s in all_defined}
default_keys = [k for k in ("baseline", "cool", "hot", "low_light") if k in labels]
chosen = st.sidebar.multiselect(
    "Scenarios to compare", options=list(labels), default=default_keys,
    format_func=lambda k: labels[k],
)

with st.sidebar.expander("➕ Custom scenario", expanded=False):
    use_custom = st.checkbox("Add custom scenario", value=False)
    env = cfg["environment"]
    c_temp = st.slider("Mean temperature (°C)", 10.0, 35.0, float(env["base_temp"]), 0.5)
    c_par = st.slider("Peak PAR (µmol/m²/s)", 100.0, 1200.0, float(env["max_par"]), 25.0)
    c_co2 = st.slider("Mean CO₂ (ppm)", 400.0, 1200.0, float(env["base_co2"]), 50.0)
    c_rh = st.slider("Mean relative humidity (%)", 40.0, 90.0, float(env["base_humidity"]), 1.0)

with st.sidebar.expander("⚙️ Model settings", expanded=False):
    cfg["simulation"]["days"] = st.slider("Simulation length (days)", 20, 150, int(cfg["simulation"]["days"]), 5)
    cfg["simulation"]["seed"] = int(st.number_input("Random seed", 0, 10_000, int(cfg["simulation"]["seed"])))
    cfg["growth"]["light_weight"] = st.slider(
        "Light weight w", 0.0, 1.0, float(cfg["growth"]["light_weight"]), 0.05,
        help="Multiplier = w·f_I + (1−w). Original value 0.6: plants still grow at 40% when light is zero.",
    )
    branch_angle = st.slider("Branching angle (°)", 10.0, 45.0, float(cfg["structure"]["branch_angle"]), 1.0)
    cfg["structure"]["branch_angle"] = branch_angle

st.sidebar.caption("Defaults come from `config/default.toml`.")

custom = []
if use_custom:
    custom = [{"key": "custom", "label": f"Custom ({c_temp:.1f} °C, {c_par:.0f} PAR)",
               "base_temp": c_temp, "max_par": c_par, "base_co2": c_co2, "base_humidity": c_rh}]

if not chosen and not custom:
    st.warning("Select at least one scenario in the sidebar.")
    st.stop()

res = simulate(json.dumps(cfg), tuple(chosen), json.dumps(custom))
scs = res["scenarios"]
palette_ref = all_defined + [{"key": "custom", "label": "Custom"}]
daily, hourly, summary = res["daily"], res["hourly"], res["summary"]
n_days = int(daily["day"].max())

# ---------------------------------------------------------------------------
# Başlık + özet kartları
# ---------------------------------------------------------------------------
st.title("🌱 Greenhouse plant growth + L-system structure prototype")
st.caption(
    "Synthetic greenhouse climate → simplified plant-height growth model → parametric L-system structure. "
    f"{cfg['simulation']['days']} days, hourly step, same initial height and same random seed."
)

cols = st.columns(min(len(scs), 6))
base_h = summary.loc[summary["scenario"] == "baseline", "final_height_cm"]
for col, row in zip(cols, summary.itertuples()):
    delta = None
    if len(base_h) and row.scenario != "baseline":
        delta = f"{100 * (row.final_height_cm / base_h.iloc[0] - 1):+.1f}% vs baseline"
    col.metric(row.label, f"{row.final_height_cm:.1f} cm", delta)

tabs = st.tabs(["📈 Growth", "🌿 Plant structure", "🌡️ Climate & stress",
                "🔁 Original vs new", "💾 Data & export", "ℹ️ Model & assumptions"])

# 1 — Büyüme ---------------------------------------------------------------
with tabs[0]:
    show(P.fig_height(daily, scs, palette_ref))
    st.subheader("Scenario summary")
    st.dataframe(pretty_summary(summary))
    show(P.fig_growth_rate(daily, scs, palette_ref))

# 2 — Yapı ------------------------------------------------------------------
with tabs[1]:
    day = st.slider("Day", 1, n_days, n_days, key="plant_day")
    show(P.fig_plants(cfg, daily, scs, day, branch_angle))
    info = []
    for s in scs:
        g = geometry_at_day(cfg, daily, s["key"], day, branch_angle)
        info.append({"Scenario": s["label"], "Height (cm)": round(g.height_cm, 1),
                     "Stage s": round(g.stage, 2), "L-system iterations": g.iterations,
                     "Segments": g.n_segments, "Leaves": g.n_leaves,
                     "Crown width (cm)": round(g.width_cm, 1), "Vigour (0–1)": round(g.vigor, 2)})
    st.dataframe(info)
    st.markdown("---")
    strip_key = st.selectbox("Scenario for the development strip", [s["key"] for s in scs],
                             format_func=lambda k: next(s["label"] for s in scs if s["key"] == k))
    strip_days = sorted({max(1, int(round(n_days * f))) for f in (0.1, 0.25, 0.5, 0.75, 1.0)})
    show(P.fig_filmstrip(cfg, daily, strip_key,
                         next(s["label"] for s in scs if s["key"] == strip_key), strip_days))
    st.caption("Leaf colour is only a visual indicator of the mean environmental multiplier over the last few days; "
               "it is not a chlorophyll or nitrogen model.")

# 3 — Çevre ve stres --------------------------------------------------------
with tabs[2]:
    show(P.fig_factors(hourly, scs, palette_ref))
    st.dataframe(P.factor_table(hourly, scs).round(3))
    st.info(f"Light weight w = {cfg['growth']['light_weight']:.2f}: when light is zero the multiplier is "
            f"{1 - cfg['growth']['light_weight']:.2f}. With a small w, light scenarios give similar results.")
    show(P.fig_climate_profile(hourly, scs, palette_ref))

# 4 — Orijinal ve yeni ------------------------------------------------------
with tabs[3]:
    st.markdown(
        "**Original:** height is mapped to 1–4 iterations with hard thresholds; the drawn height does not match "
        "the simulated height.  \n"
        "**New:** height → continuous stage *s*; the newest generation is drawn partially grown; the drawing uses "
        "the same scale as the simulated height (cm)."
    )
    show(P.fig_mapping(cfg, daily, scs[0]["key"]))
    show(P.fig_original_vs_new(cfg))
    st.dataframe(P.original_vs_new_table(cfg))

# 5 — Veri ve dışa aktarım --------------------------------------------------
with tabs[4]:
    c1, c2, c3 = st.columns(3)
    c1.download_button("Summary (CSV)", summary.to_csv(index=False).encode("utf-8-sig"),
                       "summary.csv", "text/csv")
    c2.download_button("Daily data (CSV)", daily.to_csv(index=False).encode("utf-8-sig"),
                       "daily.csv", "text/csv")
    c3.download_button("Hourly data (CSV)", hourly.to_csv(index=False).encode("utf-8-sig"),
                       "hourly.csv", "text/csv")
    if st.button("Build HTML report"):
        with st.spinner("Building report…"):
            figs = build_figures(cfg, res, st.session_state.get("plant_day", n_days))
            st.session_state["report_html"] = html_report(cfg, res, figs)
    if "report_html" in st.session_state:
        st.download_button("Download HTML report", st.session_state["report_html"].encode("utf-8"),
                           "greenhouse_report.html", "text/html")
    st.subheader("Daily data preview")
    st.dataframe(daily.round(3).head(200))

# 6 — Model ve varsayımlar --------------------------------------------------
with tabs[5]:
    st.markdown(r"""
**Pipeline:** `config/default.toml` → `sera/environment.py` (climate) → `sera/growth.py` (height) →
`sera/structure.py` (L-system) → `sera/plotting.py` / `sera/report.py` (outputs).

**Growth equation (taken unchanged from the original repository):**
""")
    st.latex(r"\frac{dh}{dt} = r_{max}\, f_T(T)\,\big(w\,f_I(I) + 1 - w\big)\, f_{CO_2}\, f_{RH}\,"
             r"\max\!\Big(0.01,\; 1 - \frac{h}{h_{max}}\Big)")
    st.markdown(r"""
- $f_T$: trapezoidal temperature response (10 → 18–26 → 38 °C) · $f_I = I/(I+350)$ · $f_{CO_2}$: linear, bounded to 0.5–1.4 · $f_{RH}$: decreases outside 60–80 %.
- Hourly step; with the same seed, every scenario sees the same noise.

**Structure coupling (this prototype's contribution):**
1. Height → continuous developmental stage $s$ (piecewise linear, set in the config file).
2. The L-system is expanded $\lceil s \rceil$ times; each symbol carries the generation it was born in.
3. Segment length scales with maturity: $m = \mathrm{clip}(s - (k-1), 0, 1)$.
4. The drawing is scaled so that its top equals the simulated height.

**What this prototype is not:** it is not a biomass/carbon-balance, organ-partitioning, nitrogen or root–shoot model,
and it is not calibrated against real data. Structure does not feed back on growth (one-way coupling).
The climate is synthetic and identical from day to day (same cycle + noise).
""")
