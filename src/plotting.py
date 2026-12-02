"""Publication charts for Green Hydrogen LCOH and MNRE carbon compliance."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_tech_cost_breakdown(matrix_df: pd.DataFrame, state: str, out_path: Path) -> None:
    sub = matrix_df[matrix_df["state"] == state].copy()
    labels = [t.upper() for t in sub["technology"]]
    x = np.arange(len(sub))

    components = [
        ("electricity_usd", "Electricity", "#f39c12"),
        ("capex_usd", "Electrolyzer CAPEX", "#2471a3"),
        ("stack_repl_usd", "Stack Replacement", "#8e44ad"),
        ("fixed_om_usd", "Fixed O&M", "#16a085"),
        ("thermal_usd", "Thermal Heat (SOEC)", "#d35400"),
        ("water_usd", "Demin. Water", "#5dade2"),
    ]

    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    bottom = np.zeros(len(sub))
    for col, lbl, color in components:
        vals = sub[col].to_numpy(dtype=float)
        ax.bar(x, vals, width=0.52, bottom=bottom, label=lbl, color=color)
        bottom += vals

    ax.axhline(1.75, color="#555555", linestyle="--", linewidth=1.2, label="Grey SMR Parity ($1.75/kg)")
    ax.axhline(2.45, color="#2980b9", linestyle=":", linewidth=1.2, label="Blue SMR+CCS ($2.45/kg)")
    for xi, tot in zip(x, bottom):
        ax.text(xi, tot + 0.08, f"${tot:.2f}/kg", ha="center", va="bottom", fontsize=9.5, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("LCOH (USD / kg H2)")
    ax.set_title(f"Green Hydrogen LCOH Breakdown ({state.replace('_', ' ').title()}, 100 MW Plant)")
    ax.set_ylim(0, max(bottom) * 1.18)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(frameon=False, ncol=2, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def plot_state_competitiveness(matrix_df: pd.DataFrame, out_path: Path) -> None:
    states = ["gujarat", "rajasthan", "tamil_nadu", "karnataka", "maharashtra"]
    techs = [("alkaline", "ALK", "#1e8449"), ("pem", "PEM", "#2471a3"), ("soec", "SOEC", "#d35400")]
    x = np.arange(len(states))
    w = 0.25

    fig, ax = plt.subplots(figsize=(10.2, 4.8))
    for idx, (tech, lbl, col) in enumerate(techs):
        sub = matrix_df[matrix_df["technology"] == tech].set_index("state").loc[states]
        ax.bar(x + (idx - 1) * w, sub["lcoh_usd_per_kg"], w, label=lbl, color=col)

    ax.axhline(1.75, color="#555555", linestyle="--", linewidth=1.1, label="Grey SMR ($1.75/kg)")
    ax.set_xticks(x)
    ax.set_xticklabels([s.replace("_", " ").title() for s in states])
    ax.set_ylabel("LCOH (USD / kg H2)")
    ax.set_title("Indian State Competitiveness Across Electrolyzer Technologies")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def plot_tornado(tornado_df: pd.DataFrame, out_path: Path) -> None:
    df = tornado_df.iloc[::-1].reset_index(drop=True)
    base = float(df["baseline_lcoh_usd"].iloc[0])
    y = np.arange(len(df))

    fig, ax = plt.subplots(figsize=(8.6, 4.5))
    ax.barh(y, df["low_lcoh_usd"] - base, left=base, height=0.55, color="#2e86c1", label="Low parameter bound")
    ax.barh(y, df["high_lcoh_usd"] - base, left=base, height=0.55, color="#c0392b", label="High parameter bound")
    ax.axvline(base, color="#111111", linewidth=1.1)
    ax.set_yticks(y)
    ax.set_yticklabels(df["parameter"])
    ax.set_xlabel("LCOH (USD / kg H2)")
    ax.set_title("1-Way Tornado Sensitivity: Alkaline Electrolyzer (Gujarat)")
    ax.grid(axis="x", alpha=0.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def plot_mnre_grid_threshold(curve_df: pd.DataFrame, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.0, 4.4))
    ax.plot(
        curve_df["cea_grid_share_pct"],
        curve_df["carbon_intensity_kg_co2e_per_kg"],
        marker="o",
        linewidth=2.2,
        color="#2471a3",
        label="Alkaline Well-to-Gate Emissions",
    )
    ax.axhline(2.0, color="#c0392b", linestyle="--", linewidth=1.4, label="MNRE Green H2 Limit (2.0 kg CO2e/kg)")
    ax.fill_between(curve_df["cea_grid_share_pct"], 0, 2.0, color="#1e8449", alpha=0.10)
    ax.set_xlabel("India CEA Grid Firming Share (% of Electricity)")
    ax.set_ylabel("Well-to-Gate Carbon Intensity (kg CO2e / kg H2)")
    ax.set_title("MNRE Green Hydrogen Carbon Standard Compliance vs Grid Firming Share")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
