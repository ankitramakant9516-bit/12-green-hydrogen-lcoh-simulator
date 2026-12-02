"""Headless CLI runner for Green Hydrogen LCOH and MNRE carbon intensity analysis."""

from __future__ import annotations

from pathlib import Path

from src.lcoh_model import (
    load_specs,
    run_grid_blending_curve,
    run_state_technology_matrix,
    run_tornado_sensitivity,
)
from src.plotting import (
    plot_mnre_grid_threshold,
    plot_state_competitiveness,
    plot_tech_cost_breakdown,
    plot_tornado,
)

OUT_DIR = Path(__file__).resolve().parent / "outputs"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = load_specs()

    matrix_df = run_state_technology_matrix(specs=specs)
    tornado_df = run_tornado_sensitivity("alkaline", "gujarat", perturbation=0.25, specs=specs)
    grid_curve_df = run_grid_blending_curve("alkaline", "gujarat", specs=specs)

    matrix_df.to_csv(OUT_DIR / "state_technology_lcoh.csv", index=False)
    tornado_df.to_csv(OUT_DIR / "tornado_alkaline_gujarat.csv", index=False)
    grid_curve_df.to_csv(OUT_DIR / "mnre_grid_blending_curve.csv", index=False)

    plot_tech_cost_breakdown(matrix_df, "gujarat", OUT_DIR / "lcoh_breakdown_gujarat.png")
    plot_state_competitiveness(matrix_df, OUT_DIR / "indian_state_competitiveness.png")
    plot_tornado(tornado_df, OUT_DIR / "tornado_alkaline_gujarat.png")
    plot_mnre_grid_threshold(grid_curve_df, OUT_DIR / "mnre_carbon_threshold.png")

    print("=== Green Hydrogen LCOH & Carbon Intensity Across Indian States (100 MW, 20-Yr) ===")
    cols = [
        "state", "technology", "lcoh_usd_per_kg", "lcoh_inr_per_kg",
        "electricity_usd", "capex_usd", "stack_repl_usd",
        "carbon_kg_co2e_per_kg", "meets_mnre_2kg", "breakeven_carbon_usd_per_t",
    ]
    print(matrix_df[cols].to_string(index=False))

    print("\n=== 1-Way Tornado Sensitivity (+/-25%, Alkaline, Gujarat) ===")
    print(tornado_df.to_string(index=False))

    compliant = grid_curve_df[grid_curve_df["meets_mnre_standard"]]
    max_grid_pct = float(compliant["cea_grid_share_pct"].max()) if not compliant.empty else 0.0
    print(f"\nMNRE 2.0 kg CO2e/kg threshold: max allowable India CEA grid firming share (Alkaline, Gujarat) = {max_grid_pct:.1f}%")


if __name__ == "__main__":
    main()
