"""Accounting identity, thermodynamic, and MNRE carbon threshold tests."""

from __future__ import annotations

import pytest

from src.lcoh_model import (
    STATES,
    TECHNOLOGIES,
    compute_lcoh,
    load_specs,
    run_state_technology_matrix,
    run_tornado_sensitivity,
)


def test_lcoh_component_sum_and_fx_identities() -> None:
    specs = load_specs()
    fx = specs["defaults"]["fx_inr_per_usd"]
    for st in STATES:
        for tech in TECHNOLOGIES:
            res = compute_lcoh(tech, st, specs=specs)
            comp_sum = (
                res.electricity_usd_per_kg
                + res.capex_usd_per_kg
                + res.stack_repl_usd_per_kg
                + res.fixed_om_usd_per_kg
                + res.water_usd_per_kg
                + res.thermal_usd_per_kg
            )
            assert comp_sum == pytest.approx(res.lcoh_usd_per_kg, rel=1e-9)
            assert res.lcoh_inr_per_kg == pytest.approx(res.lcoh_usd_per_kg * fx, rel=1e-9)


def test_economic_monotonicity_tariff_capex_wacc_cf() -> None:
    base = compute_lcoh("alkaline", "gujarat")
    hi_tar = compute_lcoh("alkaline", "gujarat", overrides={"re_tariff_usd_per_mwh": 55.0})
    hi_cap = compute_lcoh("alkaline", "gujarat", overrides={"capex_usd_per_kw": 1200.0})
    hi_wacc = compute_lcoh("alkaline", "gujarat", overrides={"wacc": 0.12})
    hi_cf = compute_lcoh("alkaline", "gujarat", overrides={"capacity_factor": 0.72})

    assert hi_tar.lcoh_usd_per_kg > base.lcoh_usd_per_kg
    assert hi_cap.lcoh_usd_per_kg > base.lcoh_usd_per_kg
    assert hi_wacc.lcoh_usd_per_kg > base.lcoh_usd_per_kg
    assert hi_cf.lcoh_usd_per_kg < base.lcoh_usd_per_kg


def test_soec_electrical_efficiency_exceeds_alk_and_pem() -> None:
    alk = compute_lcoh("alkaline", "gujarat")
    pem = compute_lcoh("pem", "gujarat")
    soec = compute_lcoh("soec", "gujarat")
    assert soec.avg_specific_elec_kwh_per_kg < alk.avg_specific_elec_kwh_per_kg < pem.avg_specific_elec_kwh_per_kg
    assert soec.thermal_usd_per_kg > 0.0 and alk.thermal_usd_per_kg == 0.0


def test_mnre_green_hydrogen_carbon_compliance() -> None:
    pure_re = compute_lcoh("alkaline", "gujarat", overrides={"grid_backup_share": 0.0})
    mixed = compute_lcoh("alkaline", "gujarat", overrides={"grid_backup_share": 0.05})
    full_grid = compute_lcoh("alkaline", "gujarat", overrides={"grid_backup_share": 1.0})

    assert pure_re.meets_mnre_standard is True
    assert pure_re.carbon_intensity_kg_co2_per_kg <= 2.0
    assert mixed.carbon_intensity_kg_co2_per_kg > pure_re.carbon_intensity_kg_co2_per_kg
    assert full_grid.meets_mnre_standard is False
    assert full_grid.carbon_intensity_kg_co2_per_kg > 35.0


def test_tornado_and_state_matrix_shapes() -> None:
    mat = run_state_technology_matrix()
    assert len(mat) == len(STATES) * len(TECHNOLOGIES)
    tor = run_tornado_sensitivity("alkaline", "gujarat")
    assert tor["swing_usd_per_kg"].is_monotonic_decreasing
    assert tor["parameter"].iloc[0].startswith("RE Electricity Tariff")
