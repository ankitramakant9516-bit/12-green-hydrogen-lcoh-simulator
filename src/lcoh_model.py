"""Green Hydrogen LCOH, stack degradation/replacement, and MNRE carbon compliance model."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

DEFAULT_SPECS_PATH = Path(__file__).resolve().parent.parent / "data" / "electrolyzer_specs.json"
TECHNOLOGIES = ("alkaline", "pem", "soec")
STATES = ("gujarat", "rajasthan", "tamil_nadu", "karnataka", "maharashtra")


def load_specs(path: Path | str = DEFAULT_SPECS_PATH) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


@dataclass(frozen=True)
class LCOHResult:
    technology: str
    state: str
    lcoh_usd_per_kg: float
    lcoh_inr_per_kg: float
    electricity_usd_per_kg: float
    capex_usd_per_kg: float
    stack_repl_usd_per_kg: float
    fixed_om_usd_per_kg: float
    water_usd_per_kg: float
    thermal_usd_per_kg: float
    avg_specific_elec_kwh_per_kg: float
    lhv_efficiency_pct: float
    annual_h2_tonnes: float
    stack_replacements_count: int
    annual_water_ml: float
    land_footprint_m2: float
    carbon_intensity_kg_co2_per_kg: float
    meets_mnre_standard: bool
    parity_gap_vs_grey_usd: float
    implied_carbon_price_usd_per_tco2: float

    def to_row(self) -> dict[str, Any]:
        return {
            "technology": self.technology,
            "state": self.state,
            "lcoh_usd_per_kg": round(self.lcoh_usd_per_kg, 4),
            "lcoh_inr_per_kg": round(self.lcoh_inr_per_kg, 2),
            "electricity_usd": round(self.electricity_usd_per_kg, 4),
            "capex_usd": round(self.capex_usd_per_kg, 4),
            "stack_repl_usd": round(self.stack_repl_usd_per_kg, 4),
            "fixed_om_usd": round(self.fixed_om_usd_per_kg, 4),
            "water_usd": round(self.water_usd_per_kg, 4),
            "thermal_usd": round(self.thermal_usd_per_kg, 4),
            "avg_kwh_per_kg": round(self.avg_specific_elec_kwh_per_kg, 2),
            "lhv_eff_pct": round(self.lhv_efficiency_pct, 2),
            "annual_h2_tonnes": round(self.annual_h2_tonnes, 1),
            "stack_replacements": self.stack_replacements_count,
            "carbon_kg_co2e_per_kg": round(self.carbon_intensity_kg_co2_per_kg, 4),
            "meets_mnre_2kg": self.meets_mnre_standard,
            "parity_gap_usd": round(self.parity_gap_vs_grey_usd, 3),
            "breakeven_carbon_usd_per_t": round(self.implied_carbon_price_usd_per_tco2, 1),
        }


def compute_lcoh(
    technology: str,
    state: str = "gujarat",
    specs: dict[str, Any] | None = None,
    overrides: dict[str, float] | None = None,
) -> LCOHResult:
    """Compute discounted LCOH ($/kg, INR/kg) and well-to-gate emissions (kg CO2e/kg H2)."""
    data = specs if specs is not None else load_specs()
    if technology not in data["electrolyzers"]:
        raise ValueError(f"Unknown technology: {technology}")
    if state not in data["indian_states"]:
        raise ValueError(f"Unknown state: {state}")

    ov = overrides or {}
    dflt = data["defaults"]
    tech = data["electrolyzers"][technology]
    st = data["indian_states"][state]

    plant_mw = float(ov.get("plant_mw", dflt["plant_mw"]))
    plant_kw = plant_mw * 1000.0
    n_years = int(ov.get("project_years", dflt["project_years"]))
    wacc = float(ov.get("wacc", dflt["wacc"]))
    fx = float(ov.get("fx_inr_per_usd", dflt["fx_inr_per_usd"]))

    capex_kw = float(ov.get("capex_usd_per_kw", tech["capex_usd_per_kw"]))
    elec_bol = float(ov.get("specific_elec_kwh_per_kg", tech["specific_elec_kwh_per_kg"]))
    thermal_kwh = float(tech["thermal_kwh_per_kg"])
    stack_life_h = float(ov.get("stack_lifetime_hrs", tech["stack_lifetime_hrs"]))
    stack_repl_frac = float(tech["stack_replacement_frac"])
    deg_rate = float(tech["degradation_pct_per_1000h"]) / 100.0
    om_frac = float(tech["fixed_om_pct_capex"])
    water_l_kg = float(tech["water_l_per_kg"])

    re_tariff_mwh = float(ov.get("re_tariff_usd_per_mwh", st["re_tariff_usd_per_mwh"]))
    elec_usd_kwh = re_tariff_mwh / 1000.0
    cf = float(ov.get("capacity_factor", st["capacity_factor"]))
    water_usd_l = float(ov.get("water_cost_usd_per_l", st["water_cost_usd_per_l"]))
    thermal_usd_kwh = float(ov.get("thermal_heat_usd_per_kwh", dflt["thermal_heat_usd_per_kwh"]))

    grid_share = float(np.clip(ov.get("grid_backup_share", st["grid_backup_share"]), 0.0, 1.0))
    re_ef = float(ov.get("re_lca_co2_kg_per_kwh", st["re_lca_co2_kg_per_kwh"]))
    grid_ef = float(ov.get("cea_grid_co2_kg_per_kwh", dflt["cea_grid_co2_kg_per_kwh"]))
    blended_elec_ef = (1.0 - grid_share) * re_ef + grid_share * grid_ef

    capex_total = plant_kw * capex_kw
    annual_hours = 8760.0 * cf
    annual_elec_kwh = plant_kw * annual_hours

    disc_h2_kg = 0.0
    disc_elec = 0.0
    disc_stack = 0.0
    disc_om = 0.0
    disc_water = 0.0
    disc_thermal = 0.0
    total_h2_kg = 0.0
    total_elec_for_h2 = 0.0

    stack_hrs = 0.0
    replacements = 0

    for yr in range(1, n_years + 1):
        df_yr = (1.0 + wacc) ** yr
        # Mid-year cumulative stack hours determines average efficiency degradation in year yr
        mid_hrs = stack_hrs + 0.5 * annual_hours
        eff_kwh_kg = elec_bol * (1.0 + deg_rate * (mid_hrs / 1000.0))
        h2_yr_kg = annual_elec_kwh / eff_kwh_kg

        stack_hrs += annual_hours
        stack_cost_yr = 0.0
        while stack_hrs >= stack_life_h and yr < n_years:
            stack_cost_yr += capex_total * stack_repl_frac
            stack_hrs -= stack_life_h
            replacements += 1

        elec_cost_yr = annual_elec_kwh * elec_usd_kwh
        om_cost_yr = capex_total * om_frac
        water_cost_yr = h2_yr_kg * water_l_kg * water_usd_l
        thermal_cost_yr = h2_yr_kg * thermal_kwh * thermal_usd_kwh

        disc_h2_kg += h2_yr_kg / df_yr
        disc_elec += elec_cost_yr / df_yr
        disc_stack += stack_cost_yr / df_yr
        disc_om += om_cost_yr / df_yr
        disc_water += water_cost_yr / df_yr
        disc_thermal += thermal_cost_yr / df_yr

        total_h2_kg += h2_yr_kg
        total_elec_for_h2 += annual_elec_kwh

    c_capex = capex_total / disc_h2_kg
    c_elec = disc_elec / disc_h2_kg
    c_stack = disc_stack / disc_h2_kg
    c_om = disc_om / disc_h2_kg
    c_water = disc_water / disc_h2_kg
    c_thermal = disc_thermal / disc_h2_kg
    lcoh_usd = c_capex + c_elec + c_stack + c_om + c_water + c_thermal

    avg_kwh_kg = total_elec_for_h2 / total_h2_kg
    lhv_eff = 100.0 * float(dflt["h2_lhv_kwh_per_kg"]) / avg_kwh_kg

    # Well-to-gate emissions (kg CO2e/kg H2): electricity + thermal heat + water treatment + embodied stack/BoP
    ci_kg_co2 = (
        avg_kwh_kg * blended_elec_ef
        + thermal_kwh * float(dflt["thermal_heat_co2_kg_per_kwh"])
        + water_l_kg * float(dflt["water_co2_kg_per_l"])
        + float(tech["embodied_co2_kg_per_kg_h2"])
    )
    meets_mnre = ci_kg_co2 <= float(dflt["mnre_standard_kg_co2_per_kg"])

    grey_lcoh = float(dflt["grey_smr_lcoh_usd_per_kg"])
    grey_ci = float(dflt["grey_smr_co2_kg_per_kg"])
    parity_gap = lcoh_usd - grey_lcoh
    co2_avoided_per_kg = max(1e-6, grey_ci - ci_kg_co2)
    # Implied carbon price ($/tCO2) needed to equate green LCOH with grey SMR
    carbon_price = max(0.0, parity_gap / (co2_avoided_per_kg / 1000.0))

    avg_annual_h2_t = (total_h2_kg / n_years) / 1000.0
    annual_water_ml = (total_h2_kg / n_years) * water_l_kg / 1e6

    return LCOHResult(
        technology=technology,
        state=state,
        lcoh_usd_per_kg=lcoh_usd,
        lcoh_inr_per_kg=lcoh_usd * fx,
        electricity_usd_per_kg=c_elec,
        capex_usd_per_kg=c_capex,
        stack_repl_usd_per_kg=c_stack,
        fixed_om_usd_per_kg=c_om,
        water_usd_per_kg=c_water,
        thermal_usd_per_kg=c_thermal,
        avg_specific_elec_kwh_per_kg=avg_kwh_kg,
        lhv_efficiency_pct=lhv_eff,
        annual_h2_tonnes=avg_annual_h2_t,
        stack_replacements_count=replacements,
        annual_water_ml=annual_water_ml,
        land_footprint_m2=plant_mw * float(tech["footprint_m2_per_mw"]),
        carbon_intensity_kg_co2_per_kg=ci_kg_co2,
        meets_mnre_standard=meets_mnre,
        parity_gap_vs_grey_usd=parity_gap,
        implied_carbon_price_usd_per_tco2=carbon_price,
    )


def run_state_technology_matrix(specs: dict[str, Any] | None = None) -> pd.DataFrame:
    data = specs if specs is not None else load_specs()
    rows = []
    for st in STATES:
        for tech in TECHNOLOGIES:
            rows.append(compute_lcoh(tech, st, specs=data).to_row())
    return pd.DataFrame(rows)


def run_tornado_sensitivity(
    technology: str = "alkaline",
    state: str = "gujarat",
    perturbation: float = 0.25,
    specs: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """One-at-a-time (+/- perturbation) LCOH tornado sensitivity."""
    data = specs if specs is not None else load_specs()
    base = compute_lcoh(technology, state, specs=data)
    st = data["indian_states"][state]
    tech = data["electrolyzers"][technology]
    dflt = data["defaults"]

    # Specific electricity bounded to +/-10% to stay above the 39.4 kWh/kg HHV thermoneutral limit for ALK/PEM
    sec_pert = min(perturbation, 0.10)
    cases = [
        ("RE Electricity Tariff (+/-25%)", perturbation, lambda m: {"re_tariff_usd_per_mwh": st["re_tariff_usd_per_mwh"] * m}),
        ("Capacity Factor (+/-25%)", perturbation, lambda m: {"capacity_factor": min(0.95, st["capacity_factor"] * m)}),
        ("Electrolyzer CAPEX (+/-25%)", perturbation, lambda m: {"capex_usd_per_kw": tech["capex_usd_per_kw"] * m}),
        ("Specific Electricity (+/-10%)", sec_pert, lambda m: {"specific_elec_kwh_per_kg": tech["specific_elec_kwh_per_kg"] * m}),
        ("WACC (+/-25%)", perturbation, lambda m: {"wacc": dflt["wacc"] * m}),
        ("Stack Lifetime (+/-25%)", perturbation, lambda m: {"stack_lifetime_hrs": tech["stack_lifetime_hrs"] * m}),
    ]

    rows = []
    for label, p, builder in cases:
        low_r = compute_lcoh(technology, state, specs=data, overrides=builder(1.0 - p))
        high_r = compute_lcoh(technology, state, specs=data, overrides=builder(1.0 + p))
        rows.append(
            {
                "parameter": label,
                "baseline_lcoh_usd": round(base.lcoh_usd_per_kg, 4),
                "low_lcoh_usd": round(low_r.lcoh_usd_per_kg, 4),
                "high_lcoh_usd": round(high_r.lcoh_usd_per_kg, 4),
                "swing_usd_per_kg": round(abs(high_r.lcoh_usd_per_kg - low_r.lcoh_usd_per_kg), 4),
            }
        )
    return pd.DataFrame(rows).sort_values("swing_usd_per_kg", ascending=False).reset_index(drop=True)


def run_grid_blending_curve(
    technology: str = "alkaline",
    state: str = "gujarat",
    specs: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Well-to-gate emissions across 0% to 10% CEA grid firming share vs MNRE 2 kg CO2e/kg cap."""
    data = specs if specs is not None else load_specs()
    rows = []
    for pct in np.linspace(0.0, 10.0, 21):
        res = compute_lcoh(technology, state, specs=data, overrides={"grid_backup_share": float(pct / 100.0)})
        rows.append(
            {
                "cea_grid_share_pct": round(float(pct), 2),
                "carbon_intensity_kg_co2e_per_kg": round(res.carbon_intensity_kg_co2_per_kg, 4),
                "meets_mnre_standard": res.meets_mnre_standard,
            }
        )
    return pd.DataFrame(rows)
