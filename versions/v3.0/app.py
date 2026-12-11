"""
Greenhouse Prototype v3.0 — Streamlit arayüzü (reduced TOMGRO + domates L-system). Arayüz dili: İngilizce.

Çalıştırma:   python -m streamlit run app.py

v2.2: ayarlar "Run simulation" düğmesiyle uygulanır; her çalıştırmanın bir run_id'si vardır ve ekranda,
grafiklerde, raporda ve indirilen dosya adlarında görünür. İklim sentetik veya ölçülmüş CSV olabilir.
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
from sera.climate_io import (LIGHTING_NOTE, ClimateFileError, describe_day_period,  # noqa: E402
                             read_climate_csv, to_standard_frame)
from sera.config import load_config, scenario_list  # noqa: E402
from sera.report import (SUMMARY_COLS, UNVERIFIED, V1V2_COLS, build_figures, claim_sentence,  # noqa: E402
                         climate_description, config_text, html_report, pretty)
from sera.evaluation import VARIABLES, evaluate_all, load_calibrated  # noqa: E402
from sera.simulation import run_all  # noqa: E402
from sera.structure import lstring, plant_at_day  # noqa: E402
from sera.version import FULL_NAME, VERSION, file_tag, stamp  # noqa: E402

st.set_page_config(page_title=FULL_NAME, page_icon="🍅", layout="wide")


def show(fig) -> None:
    P.stamp_figure(fig, stamp(RID))
    st.pyplot(fig)
    plt.close(fig)


@st.cache_data(show_spinner="Running the measured seasons…")
def evaluate(cfg_json: str, params_json: str):
    params = {(a, b): v for a, b, v in json.loads(params_json)}
    return evaluate_all(json.loads(cfg_json), params)


@st.cache_data(show_spinner="Simulating…")
def simulate(cfg_json: str, keys: tuple, extra_json: str, climate_bytes: bytes, climate_name: str):
    cfg = json.loads(cfg_json)
    climate = info = None
    if climate_bytes:
        climate, info = read_climate_csv(climate_bytes, cfg["simulation"]["interval_minutes"],
                                         cfg["climate"]["co2_default_ppm"], cfg["climate"]["max_gap_steps"])
        info["name"] = climate_name
        cfg["climate"]["file"] = climate_name
    return run_all(cfg, keys=list(keys), extra=json.loads(extra_json) or None, climate=climate, climate_info=info)


# ---------------------------------------------------------------------------
# Kenar çubuğu — ayarlar bir form içinde; yalnızca "Run simulation" ile uygulanır
# ---------------------------------------------------------------------------
BASE = load_config()
defined = scenario_list(BASE)
labels = {s["key"]: s["label"] for s in defined}

st.sidebar.title("🎛️ Experiment settings")
source = st.sidebar.radio("Climate input", ["synthetic", "file"],
                          format_func=lambda v: "Synthetic scenarios" if v == "synthetic"
                          else "Measured climate file (CSV)")

with st.sidebar.form("settings"):
    cfg = copy.deepcopy(BASE)
    chosen, custom, upload = [], [], None
    if source == "synthetic":
        chosen = st.multiselect(
            "Scenarios to compare", options=list(labels),
            default=[k for k in ("baseline", "cool", "hot", "low_light", "co2_400") if k in labels],
            format_func=lambda k: labels[k])
        with st.expander("➕ Custom scenario", expanded=False):
            use_custom = st.checkbox("Add custom scenario", value=False)
            env = cfg["environment"]
            c_temp = st.slider("Mean temperature (°C)", 10.0, 35.0, float(env["base_temp"]), 0.5)
            c_par = st.slider("Peak PAR (µmol/m²/s)", 100.0, 1200.0, float(env["max_par"]), 25.0)
            c_co2 = st.slider("Mean CO₂ (ppm)", 350.0, 1200.0, float(env["base_co2"]), 50.0)
        if use_custom:
            custom = [{"key": "custom", "label": f"Custom ({c_temp:.1f} °C, {c_par:.0f} PAR, {c_co2:.0f} ppm)",
                       "base_temp": c_temp, "max_par": c_par, "base_co2": c_co2}]
        cfg["simulation"]["days"] = st.slider("Simulation length (days)", 30, 180,
                                              int(cfg["simulation"]["days"]), 5)
        cfg["simulation"]["seed"] = int(st.number_input("Random seed", 0, 10_000, int(cfg["simulation"]["seed"])))
    else:
        seasons = {k: v["label"] for k, v in BASE["seasons"].items() if v["role"] != "held_out"}
        builtin = st.selectbox("Climate file", ["upload"] + list(seasons),
                               format_func=lambda k: "Upload my own CSV" if k == "upload"
                               else f"Built-in: {seasons[k]}")
        upload = st.file_uploader("Hourly climate CSV", type=["csv"],
                                  help="Columns: timestamp (ISO 8601), temperature_C, total_par_umol_m2_s; "
                                       "optional co2_ppm, humidity_pct. See README.")
        cfg["climate"]["co2_default_ppm"] = st.number_input(
            "CO₂ if not in file (ppm, constant)", 300.0, 1500.0, float(cfg["climate"]["co2_default_ppm"]), 50.0)

    with st.expander("☀️ Day period (for Tday)", expanded=False):
        dp = cfg["day_period"]
        defs = ["solar", "fixed_hours"]
        dp["definition"] = st.selectbox("Definition", defs, index=defs.index(dp["definition"]),
                                        format_func=lambda v: "Solar: total PAR > threshold" if v == "solar"
                                        else "Fixed hours")
        dp["par_threshold"] = st.number_input("PAR threshold (µmol/m²/s)", 0.0, 50.0,
                                              5.0 if source == "file" else float(dp["par_threshold"]), 1.0,
                                              help="0 for the synthetic climate (night PAR is exactly 0); "
                                                   "~5 for measured data (sensor noise).")
        dp["start_hour"] = int(st.number_input("Start hour (fixed hours)", 0, 23, int(dp["start_hour"])))
        dp["end_hour"] = int(st.number_input("End hour (fixed hours, exclusive)", 0, 23, int(dp["end_hour"])))

    with st.expander("⚙️ Model settings", expanded=False):
        cfg["tomgro"]["rho"] = st.slider("Plant density ρ (plants/m²)", 1.5, 4.5, float(cfg["tomgro"]["rho"]), 0.1)
        integ = ["hourly", "daily_mean"]
        cfg["tomgro"]["photosynthesis_integration"] = st.selectbox(
            "Photosynthesis integration", integ, index=integ.index(cfg["tomgro"]["photosynthesis_integration"]),
            format_func=lambda v: ("Hourly sum (Jones 1999)" if v == "hourly"
                                   else "Daily mean light (not in the paper; comparison only)"))

    with st.expander("🍅 Structure settings", expanded=False):
        s_cfg = cfg["structure"]
        s_cfg["first_truss_node"] = int(st.slider("First truss node n1", 6, 12, int(s_cfg["first_truss_node"])))
        s_cfg["leaves_per_truss"] = int(st.slider("Leaves between trusses s", 2, 4, int(s_cfg["leaves_per_truss"])))
        s_cfg["internode_max_cm"] = st.slider("Mature internode length (cm)", 5.0, 12.0,
                                              float(s_cfg["internode_max_cm"]), 0.5)

    submitted = st.form_submit_button("▶ Run simulation", type="primary")

st.sidebar.caption(f"{FULL_NAME} (version {VERSION}). Defaults come from `config/default.toml`.")


class _Builtin:
    """Projeye gömülü sezon iklimini yüklenmiş dosya gibi sunar."""
    def __init__(self, path):
        self.name = Path(path).name
        self._b = (Path(__file__).resolve().parent / path).read_bytes()

    def getvalue(self):
        return self._b


if source == "file" and builtin != "upload":
    upload = _Builtin(BASE["seasons"][builtin]["climate_file"])


def _run():
    if source == "file" and upload is None:
        st.session_state["run_error"] = "Upload a climate CSV file, then press Run simulation."
        return
    if source == "synthetic" and not chosen and not custom:
        st.session_state["run_error"] = "Select at least one scenario, then press Run simulation."
        return
    if cfg["day_period"]["definition"] == "fixed_hours" and \
            cfg["day_period"]["start_hour"] == cfg["day_period"]["end_hour"]:
        st.session_state["run_error"] = "Day period: start and end hour must differ."
        return
    data = upload.getvalue() if upload is not None else b""
    name = upload.name if upload is not None else ""
    try:
        st.session_state["res"] = simulate(json.dumps(cfg), tuple(chosen + [c["key"] for c in custom]),
                                           json.dumps(custom), data, name)
        st.session_state.pop("run_error", None)
    except ClimateFileError as e:
        st.session_state["run_error"] = f"Climate file error: {e}"


if submitted or "res" not in st.session_state:
    _run()

if st.session_state.get("run_error"):
    st.error(st.session_state["run_error"])
if "res" not in st.session_state:
    st.stop()

res = st.session_state["res"]
RID = res["run_id"]
rcfg = res["cfg"]
scs, daily, hourly, summary = res["scenarios"], res["daily"], res["hourly"], res["summary"]
palette_ref = defined + [{"key": "custom", "label": "Custom"}, {"key": "measured", "label": "Measured"}]
n_days = int(daily["day"].max())

# ---------------------------------------------------------------------------
# Başlık + kartlar
# ---------------------------------------------------------------------------
st.title(f"🍅 {FULL_NAME} — TOMGRO + tomato L-system")
st.caption(f"**Run {RID}** · version {VERSION} · {n_days} days · climate: "
           f"{'synthetic' if rcfg['climate']['source'] == 'synthetic' else 'measured file'} · "
           f"{describe_day_period(rcfg['day_period'])}. "
           "Results always correspond to the last **Run simulation**; the settings used are under Data & export.")
if rcfg["climate"]["source"] != source:
    st.info("The climate input selection changed. Press **Run simulation** to update the results.")
st.caption(claim_sentence(rcfg) + " Not calibrated to a specific greenhouse.")

base_wm = summary.loc[summary["scenario"] == "baseline", "Wm"]
for chunk in [summary.iloc[i:i + 4] for i in range(0, len(summary), 4)]:
    cols = st.columns(4)
    for col, r in zip(cols, chunk.itertuples()):
        delta = None
        if len(base_wm) and r.scenario != "baseline" and base_wm.iloc[0] > 0:
            delta = f"{100 * (r.Wm / base_wm.iloc[0] - 1):+.0f}% mature fruit"
        col.metric(r.label, f"{r.fresh_yield_kg_m2:.1f} kg/m² fresh", delta)

has_v1 = "v1_vs_v2" in res
tab_names = ["📏 Evaluation (measured data)", "📈 Growth (TOMGRO)", "🍅 Plant structure",
             "🌡️ Climate, carbon & temperature"]
tab_names += ["🔁 v1 vs TOMGRO"] if has_v1 else []
tab_names += ["💾 Data & export", "ℹ️ Model & assumptions"]
tabs = dict(zip(tab_names, st.tabs(tab_names)))

# 0 — Ölçüm–model karşılaştırması (v3) ------------------------------------------
with tabs["📏 Evaluation (measured data)"]:
    CAL = load_calibrated()
    st.markdown(
        "**Measured seasons** (Mendeley *xylem* dataset, Šalagovič et al. 2024, CC BY 4.0). The model is "
        "**calibrated on Hoogstraten 2020** and then run **unchanged on KU Leuven 2021** (a different greenhouse, "
        "density and lighting) as an independent test. This is the split used by Šalagovič et al. (2025) for plant "
        "growth. Each run starts from the measured node number on its first measurement day. These runs use the "
        "measured temperature and do not depend on the sidebar settings.")
    if not CAL:
        st.warning("No calibrated parameters found (`config/calibrated.toml`). Run `python tools/calibrate.py`.")
    ev = evaluate(json.dumps(BASE), json.dumps([[a, b, v] for (a, b), v in CAL.items()]))
    held = [v["label"] for v in BASE["seasons"].values() if v["role"] == "held_out"]
    st.caption("Held out for the final test of a later version (not run here): " + "; ".join(held) + ".")
    season = st.radio("Season", list(ev), horizontal=True, format_func=lambda k: BASE["seasons"][k]["label"])
    show_def = st.checkbox("Also show the model with default (Jones 1999) parameters", value=True)
    show(P.fig_evaluation(ev[season], BASE["seasons"][season]["label"], show_def))
    st.subheader("Goodness of fit")
    mt = []
    for tag in ev[season]:
        m = ev[season][tag]["metrics"].copy()
        m.insert(0, "Parameters", "calibrated on 2020" if tag == "calibrated" else "default (J99)")
        mt.append(m)
    mt = pd.concat(mt).drop(columns=["variable"]).rename(columns={
        "label": "Variable", "unit": "Unit", "n_dates": "Dates", "rel_RMSE_pct": "RMSE (% of mean)",
        "bias": "Bias (model − measured)", "NSE": "NSE (= R²)", "explained_var": "Explained variance"})
    st.dataframe(mt.round(3))
    st.caption("The first measurement day is excluded for nodes and stem length, because the model starts from it. "
               "NSE = 1 − Σ(model − measured)² / Σ(measured − mean)². Explained variance ignores a constant bias "
               "(the measure reported by Šalagovič et al. 2025: 0.88 nodes, 0.99 stem length on 2021).")
    st.subheader("Parameters")
    prm = []
    for (sec, k), v in CAL.items():
        prm.append({"Parameter": f"{sec}.{k}", "Default": BASE[sec][k], "Calibrated (2020)": v,
                    "Fitted to": {"Nm": "nodes", "delta": "LAI", "LAImax": "LAI", "internode_max_cm": "stem length",
                                  "internode_a50": "stem length", "first_truss_node": "trusses"}.get(k, "")})
    if prm:
        st.dataframe(pd.DataFrame(prm))
    q_path = Path(__file__).resolve().parent / "data" / "processed" / "quality.json"
    st.subheader("What this shows — and what it does not")
    st.markdown("""
- **Compared:** nodes on the main stem, stem length, number of trusses (both seasons) and LAI (2020 only).
  In TOMGRO these depend on **temperature only**, so the uncertain light input (greenhouse transmission τ, lamp
  output in 2021) does not affect them.
- **Not validated:** biomass (W), fruit (Wf, Wm) and yield. The light input is rebuilt from outside radiation with an
  assumed transmission (τ = 0.65) and, for 2021, an assumed lamp output (150 µmol m⁻² s⁻¹).
- **2020 nodes are not an independent measurement:** in the file, node number = 4 × highest truss + 10 for every
  record, so nodes and trusses carry the same information in 2020. In 2021 nodes are leaves + trusses, counted, and
  valid only until the first leaf pruning (4 dates).
- **LAI:** TOMGRO holds LAI constant at LAImax; the measured LAI keeps rising from 4 to about 6 in March–April, so
  NSE for LAI is low even after calibration.
- **Independent test (2021):** with the 2020 parameters, stem length improves (bias −14 cm after 6 weeks), but the node
  rate is too high (+2.6 nodes) and trusses appear about one truss too early. Possible causes: the temperature
  response f_N (rises up to 30 °C) and the warmer, lit summer greenhouse. Only 4–7 measurement dates are available.
""")
    if q_path.exists():
        with st.expander("Data quality report (data/processed/quality.json)"):
            st.json(json.loads(q_path.read_text(encoding="utf-8")), expanded=False)

# 1 — Büyüme ---------------------------------------------------------------
with tabs["📈 Growth (TOMGRO)"]:
    show(P.fig_states(daily, scs, palette_ref))
    st.subheader("Summary (final day)")
    st.dataframe(pretty(summary, SUMMARY_COLS))
    st.caption(f"Fresh yield = Wm / {rcfg['output']['fruit_dry_matter_fraction']} "
               "(assumed fruit dry-matter fraction). CO₂ is the realized mean of the hourly input, not a set-point.")

# 2 — Yapı ------------------------------------------------------------------
with tabs["🍅 Plant structure"]:
    day = st.slider("Day", 0, n_days, n_days, key="plant_day")
    show(P.fig_plants(rcfg, daily, scs, day))
    info = []
    for s in scs:
        pl = plant_at_day(daily[daily["scenario"] == s["key"]], day, rcfg)
        ripe = sum(1 for *_, wf, wm in pl.trusses if wf > 0 and wm / wf > 0.99)
        info.append({"Scenario": s["label"], "Height (cm)": round(pl.height_cm, 1), "Nodes": pl.n_nodes,
                     "Leaves (kept)": pl.n_leaves, "Trusses": pl.n_trusses, "Ripe trusses": ripe,
                     "Mean leaf area (m²)": round(pl.lai_scale, 4),
                     "Leaf area × ρ (= LAI)": round(pl.leaf_area_per_m2(rcfg["tomgro"]["rho"]), 3)})
    st.dataframe(pd.DataFrame(info))
    with st.expander("L-system string on this day (first scenario)"):
        pl0 = plant_at_day(daily[daily["scenario"] == scs[0]["key"]], day, rcfg)
        st.code(lstring(pl0.word), language="text")
        st.caption("This string is produced by the daily rewriting rules (growth table + pruning table) and is the "
                   "only input to the drawing.")
    st.markdown("---")
    strip_key = st.selectbox("Scenario for the development strip", [s["key"] for s in scs],
                             format_func=lambda k: next(s["label"] for s in scs if s["key"] == k))
    strip_days = sorted({max(1, int(round(n_days * f))) for f in (0.1, 0.25, 0.5, 0.75, 1.0)})
    show(P.fig_filmstrip(rcfg, daily, strip_key, next(s["label"] for s in scs if s["key"] == strip_key),
                         strip_days))
    st.caption("Leaf area: each leaf receives TOMGRO's LAI increment while it is the youngest leaf, so mature leaves "
               "keep their area; after LAImax the oldest leaves are pruned to hold LAI constant. Fruit is distributed "
               "over trusses by a visual rule (age-based weights; ripening from the bottom). Height comes from "
               "assumed internode lengths (not measured) and does not respond to light.")

# 3 — İklim, karbon ve sıcaklık ----------------------------------------------
with tabs["🌡️ Climate, carbon & temperature"]:
    st.subheader("Input climate")
    st.caption(climate_description(rcfg, res))
    cols = st.columns(4)
    d1 = daily[daily["day"] > 0]
    cols[0].metric("Mean DLI (first scenario)", f"{d1[d1['scenario'] == scs[0]['key']]['dli_mol_m2_d'].mean():.1f} "
                   "mol/m²/day")
    cols[1].metric("Mean Td", f"{d1[d1['scenario'] == scs[0]['key']]['Td'].mean():.1f} °C")
    cols[2].metric("Mean Tday", f"{d1[d1['scenario'] == scs[0]['key']]['Tday'].mean():.1f} °C")
    cols[3].metric("Mean day-period length", f"{d1[d1['scenario'] == scs[0]['key']]['day_period_hours'].mean():.1f} h")
    prof_days = st.slider("Days shown in the hourly profile", 1, min(14, n_days), min(2, n_days))
    show(P.fig_climate_profile(hourly, scs, palette_ref, days=prof_days, source=rcfg["climate"]["source"]))
    show(P.fig_daily_climate(daily, scs, palette_ref))
    st.info(LIGHTING_NOTE)
    st.subheader("Carbon and temperature responses")
    show(P.fig_pg_rm(daily, scs, palette_ref))
    show(P.fig_limiters(daily, scs, palette_ref))
    st.dataframe(P.limiter_table(daily, scs).round(3))
    st.warning(UNVERIFIED)

# 4 — v1 ve TOMGRO ------------------------------------------------------------
if has_v1:
    with tabs["🔁 v1 vs TOMGRO"]:
        st.markdown(
            "v1 was a **height** model: its light term `0.6·f_I + 0.4` allowed growth at night and made light "
            "effects weak. In the TOMGRO model (v2 and later), photosynthesis is computed hourly from light, CO₂ and "
            "LAI. Light and CO₂ do not change the **structure**: node appearance in TOMGRO depends on temperature "
            "only.")
        v1v2 = res["v1_vs_v2"]
        if (v1v2["scenario"] == "baseline").any() and len(v1v2) > 1:
            show(P.fig_v1_v2(v1v2))
        else:
            st.info("Select the baseline scenario and at least one other scenario to see the comparison chart.")
        st.dataframe(pretty(v1v2, V1V2_COLS))

# 5 — Veri ve dışa aktarım --------------------------------------------------
with tabs["💾 Data & export"]:
    st.markdown(f"All files of this run carry the run id **{RID}** in their names. Re-running with the downloaded "
                "settings file reproduces the same results: `python run_experiments.py --config <file>`.")
    c = st.columns(3)
    c[0].download_button("Daily results (CSV)", daily.to_csv(index=False).encode("utf-8-sig"),
                         file_tag("daily", RID, "csv"), "text/csv")
    c[1].download_button("Hourly climate (CSV)", to_standard_frame(hourly).to_csv(index=False).encode("utf-8-sig"),
                         file_tag("hourly_climate", RID, "csv"), "text/csv")
    c[2].download_button("Summary (CSV)", summary.to_csv(index=False).encode("utf-8-sig"),
                         file_tag("summary", RID, "csv"), "text/csv")
    c = st.columns(3)
    c[0].download_button("Settings used (TOML)", config_text(rcfg, RID).encode("utf-8"),
                         file_tag("config", RID, "toml"), "text/plain")
    c[1].download_button("Run manifest (JSON)", json.dumps(res["manifest"], indent=2, ensure_ascii=False)
                         .encode("utf-8"), file_tag("manifest", RID, "json"), "application/json")
    if has_v1:
        c[2].download_button("v1 vs TOMGRO (CSV)", res["v1_vs_v2"].to_csv(index=False).encode("utf-8-sig"),
                             file_tag("v1_vs_tomgro", RID, "csv"), "text/csv")
    # Rapor yalnızca üretildiği run_id için geçerlidir; ayarlar değişince eskisi gösterilmez.
    reports = st.session_state.setdefault("reports", {})
    if st.button("Build HTML report"):
        with st.spinner("Building report…"):
            figs = build_figures(rcfg, res, st.session_state.get("plant_day", n_days))
            reports.clear()
            reports[RID] = html_report(rcfg, res, figs)
    if RID in reports:
        st.download_button("Download HTML report", reports[RID].encode("utf-8"),
                           file_tag("report", RID, "html"), "text/html")
    st.subheader("Settings used for this run")
    st.code(config_text(rcfg, RID), language="toml")
    st.subheader("Daily data preview")
    st.dataframe(daily.round(3).head(300))

# 6 — Model ve varsayımlar --------------------------------------------------
with tabs["ℹ️ Model & assumptions"]:
    st.markdown("**Pipeline:** `config/default.toml` → climate (`sera/environment.py` synthetic, or "
                "`sera/climate_io.py` measured CSV) → `sera/tomgro.py` (daily TOMGRO, hourly photosynthesis) → "
                "`sera/structure.py` (tomato L-system) → outputs.")
    st.markdown(f"**Inputs per hour:** temperature (°C), total PAR (µmol/m²/s), CO₂ (ppm). "
                f"**Td** = mean of all records of the day; **Tday** = mean over the day period "
                f"({describe_day_period(rcfg['day_period'])}); **DLI** = Σ total PAR × Δt / 10⁶.")
    st.info(LIGHTING_NOTE)
    st.markdown("**State equations** — Jones, Kenig & Vallejos (1999), reduced TOMGRO")
    st.latex(r"\frac{dN}{dt} = N_m\,\overline{f_N(T)}\quad\text{(hourly)}")
    st.latex(r"\frac{dLAI}{dt} = \rho\,\delta\,\lambda(T_d)\,\frac{e^{\beta(N-N_b)}}{1+e^{\beta(N-N_b)}}\,"
             r"\frac{dN}{dt}\quad (LAI<LAI_{max})")
    st.latex(r"\frac{dW_f}{dt} = \max(0,GR_{net})\,\alpha_F\,f_F(T_d)\,\big(1-e^{-\nu(N-N_{FF})}\big)\,g(T_{day})"
             r"\quad (N>N_{FF})")
    st.latex(r"\frac{dW}{dt} = \min\Big(\frac{dW_f}{dt}+(V_{max}-p_1)\rho\frac{dN}{dt},\;"
             r"GR_{net}-p_1\rho\frac{dN}{dt}\Big)")
    st.latex(r"\frac{dW_m}{dt} = D_F(T_d)\,(W_f-W_m)\quad (N>N_{FF}+K_F)")
    st.latex(r"GR_{net}=E\,(P_g-R_m)\,(1-f_R(N))\quad\text{(may be negative; J99 eq. 5)}")
    st.latex(r"P_g=\overline{\frac{D\,LF_{max}\,PGRED(T)}{K}\ln\frac{(1-m)LF_{max}+Q_e(T)KI}"
             r"{(1-m)LF_{max}+Q_e(T)KI\,e^{-K\,LAI}}},\quad LF_{max}=\tau C,\; I=\text{total PAR}")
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
**Climate input file (CSV):** `timestamp` (ISO 8601, local time), `temperature_C`, `total_par_umol_m2_s`;
optional `co2_ppm`, `humidity_pct`. Finer steps are averaged to the simulation step, gaps up to 3 steps are filled
linearly, the series is trimmed to whole days. Without a CO₂ column a constant value is used and labelled as such.

**What this prototype is not:** it is not calibrated to a specific greenhouse; the structure does not feed back on
growth (one-way coupling); fruit distribution over trusses is visual; organ growth parameters are estimates; height
does not respond to light or to day–night temperature difference (DIF).

**Implementation choices:** GRnet may be negative (J99 eq. 5; set `clip_negative_growth = true` for the J91
behaviour); fruit growth uses only positive net growth; LAI is capped at LAImax within a daily step.
""")
    st.json({"tomgro": rcfg["tomgro"], "structure": rcfg["structure"], "day_period": rcfg["day_period"]},
            expanded=False)
