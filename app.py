"""Interactive Streamlit Green Hydrogen LCOH & Carbon Compliance Explorer."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.lcoh_model import (
    STATES,
    TECHNOLOGIES,
    compute_lcoh,
    load_specs,
    run_state_technology_matrix,
    run_tornado_sensitivity,
)

st.set_page_config(page_title="Green Hydrogen LCOH Simulator", layout="wide")
st.title("Green Hydrogen Production LCOH & Carbon-Intensity Simulator")
st.caption("Electrolyzer techno-economics (Alkaline vs PEM vs SOEC) benchmarked against MNRE Green H2 standard and grey SMR parity.")

specs = load_specs()

with st.sidebar:
    st.header("Plant & Policy Parameters")
    technology = st.selectbox(
        "Electrolyzer Technology",
        TECHNOLOGIES,
        format_func=lambda k: specs["electrolyzers"][k]["label"],
    )
    state = st.selectbox(
        "Indian State",
        STATES,
        format_func=lambda k: specs["indian_states"][k]["label"],
    )
    st_cfg = specs["indian_states"][state]
    tech_cfg = specs["electrolyzers"][technology]

    re_tariff = st.slider("RE PPA Tariff ($/MWh)", 15.0, 75.0, float(st_cfg["re_tariff_usd_per_mwh"]), 1.0)
    cap_factor = st.slider("Electrolyzer Capacity Factor (%)", 25, 85, int(round(st_cfg["capacity_factor"] * 100)), 1)
    capex_kw = st.slider("Electrolyzer CAPEX ($/kW)", 400, 2500, int(tech_cfg["capex_usd_per_kw"]), 50)
    wacc_pct = st.slider("WACC (%)", 5.0, 14.0, 8.5, 0.5)
    grid_share_pct = st.slider("India CEA Grid Firming Share (%)", 0.0, 10.0, 0.0, 0.5)

overrides = {
    "re_tariff_usd_per_mwh": re_tariff,
    "capacity_factor": cap_factor / 100.0,
    "capex_usd_per_kw": float(capex_kw),
    "wacc": wacc_pct / 100.0,
    "grid_backup_share": grid_share_pct / 100.0,
}
res = compute_lcoh(technology, state, specs=specs, overrides=overrides)

c1, c2, c3, c4 = st.columns(4)
c1.metric("LCOH (USD)", f"${res.lcoh_usd_per_kg:.2f} / kg", f"{res.parity_gap_vs_grey_usd:+.2f} vs Grey SMR")
c2.metric("LCOH (INR)", f"INR {res.lcoh_inr_per_kg:.0f} / kg")
c3.metric(
    "Well-to-Gate Emissions",
    f"{res.carbon_intensity_kg_co2_per_kg:.2f} kg CO2e/kg",
    "MNRE Compliant" if res.meets_mnre_standard else "Exceeds 2.0 kg Limit",
    delta_color="normal" if res.meets_mnre_standard else "inverse",
)
c4.metric("Annual Output (100 MW)", f"{res.annual_h2_tonnes:,.0f} t H2/yr")

tab_bd, tab_st, tab_tor = st.tabs(["LCOH Cost Breakdown", "Indian State Comparison", "Tornado Sensitivity"])

with tab_bd:
    parts = {
        "Electricity": res.electricity_usd_per_kg,
        "Electrolyzer CAPEX": res.capex_usd_per_kg,
        "Stack Replacement": res.stack_repl_usd_per_kg,
        "Fixed O&M": res.fixed_om_usd_per_kg,
        "Thermal Heat": res.thermal_usd_per_kg,
        "Water": res.water_usd_per_kg,
    }
    fig_bd = px.bar(
        x=list(parts.keys()),
        y=list(parts.values()),
        labels={"x": "Cost Component", "y": "USD / kg H2"},
        title=f"LCOH Component Breakdown: {specs['electrolyzers'][technology]['label']}",
    )
    st.plotly_chart(fig_bd, use_container_width=True)

with tab_st:
    mat_df = run_state_technology_matrix(specs=specs)
    fig_st = px.bar(
        mat_df,
        x="state",
        y="lcoh_usd_per_kg",
        color="technology",
        barmode="group",
        title="Baseline LCOH Across Indian States & Electrolyzers",
        labels={"lcoh_usd_per_kg": "LCOH (USD / kg H2)"},
    )
    fig_st.add_hline(y=1.75, line_dash="dash", annotation_text="Grey SMR ($1.75/kg)")
    st.plotly_chart(fig_st, use_container_width=True)
    st.dataframe(mat_df, use_container_width=True, hide_index=True)

with tab_tor:
    t_df = run_tornado_sensitivity(technology, state, perturbation=0.25, specs=specs).iloc[::-1]
    base_v = float(t_df["baseline_lcoh_usd"].iloc[0])
    fig_tor = go.Figure()
    fig_tor.add_trace(go.Bar(y=t_df["parameter"], x=t_df["low_lcoh_usd"] - base_v, base=base_v, orientation="h", name="-25%", marker_color="#2e86c1"))
    fig_tor.add_trace(go.Bar(y=t_df["parameter"], x=t_df["high_lcoh_usd"] - base_v, base=base_v, orientation="h", name="+25%", marker_color="#c0392b"))
    fig_tor.update_layout(barmode="overlay", title="1-Way Tornado Sensitivity (+/-25%)", xaxis_title="LCOH (USD / kg H2)")
    st.plotly_chart(fig_tor, use_container_width=True)
