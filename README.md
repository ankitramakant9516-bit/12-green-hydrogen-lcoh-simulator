# Green Hydrogen Production LCOH & Carbon-Intensity Simulator

Techno-economic Levelized Cost of Hydrogen (LCOH) and well-to-gate greenhouse gas accounting model comparing **Alkaline (ALK)**, **Proton Exchange Membrane (PEM)**, and **Solid Oxide Electrolyzer Cell (SOEC)** plants across five Indian renewable energy hubs, benchmarked against India's **MNRE National Green Hydrogen Standard (`<= 2.0 kg CO2e/kg H2`)** and grey SMR parity (`$1.75/kg`).

## Engineering Methodology (`src/lcoh_model.py`)

- **Plant Basis**: `100 MW` electrolyzer system, `20-year` project life, `8.5%` WACC, `84 INR/USD` exchange rate.
- **Stack Degradation & Replacement Timing**: Tracks cumulative stack operating hours annually (`8,760 * CF`), escalating specific electricity consumption per 1,000 operating hours and triggering discounted stack replacements whenever operating hours reach stack lifetime (`80,000 h` ALK, `65,000 h` PEM, `25,000 h` SOEC).
- **Exact Additive LCOH Decomposition**:
  $$\text{LCOH} = \frac{\text{CAPEX} + \sum_{t=1}^{N} (C_{\text{elec},t} + C_{\text{stack},t} + C_{\text{O\&M},t} + C_{\text{water},t} + C_{\text{th},t})(1+r)^{-t}}{\sum_{t=1}^{N} m_{\text{H}_2,t}(1+r)^{-t}}$$
- **Well-to-Gate Emissions**: Combines renewable PPA lifecycle factor, optional India CEA grid firming share (`0.716 kg CO2e/kWh`, CEA v19), SOEC industrial steam heat, water purification, and amortized stack/BoP embodied emissions.

## Computed Results (`python main.py`)

### 1. Indian State & Electrolyzer Technology Comparison (100 MW, 20-Yr)

| State | Technology | LCOH ($/kg) | LCOH (INR/kg) | Electricity ($/kg) | CAPEX ($/kg) | Stack Repl. ($/kg) | Emissions (kg CO2e/kg) | MNRE <= 2 kg | Breakeven Carbon Price ($/tCO2) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| **Rajasthan** | Alkaline | **3.24** | **272.00** | 1.81 | 1.03 | 0.08 | 1.74 | Pass | 169.8 |
| **Gujarat** | Alkaline | **3.27** | **274.92** | 1.92 | 0.98 | 0.09 | 1.63 | Pass | 171.6 |
| Gujarat | PEM | 4.06 | 341.24 | 2.03 | 1.40 | 0.18 | 1.73 | Pass | 263.7 |
| Gujarat | SOEC | 4.90 | 411.58 | 1.51 | 1.67 | 0.97 | 1.50 | Pass | 350.0 |
| Tamil Nadu | Alkaline | 3.46 | 290.47 | 2.03 | 1.05 | 0.08 | 1.52 | Pass | 190.2 |
| Karnataka | Alkaline | 3.64 | 305.91 | 2.13 | 1.12 | 0.08 | 1.74 | Pass | 215.9 |
| Maharashtra | Alkaline | 3.98 | 333.93 | 2.40 | 1.24 | 0.00 | 1.90 | Pass | 258.7 |
| Maharashtra | PEM | 5.03 | 422.62 | 2.53 | 1.77 | 0.18 | 2.01 | **Fail** | 386.6 |

### 2. Key Insights & Sensitivity

- **Lowest-Cost Indian Hubs**: Rajasthan (`$3.24/kg`, `INR 272/kg`) and Gujarat (`$3.27/kg`, `INR 275/kg`) with Alkaline electrolysis lead Indian green hydrogen competitiveness, driven by `$34-36/MWh` solar-wind hybrid tariffs and `53-56%` capacity factors.
- **SOEC Trade-off**: SOEC achieves the lowest electricity cost (`$1.51/kg` in Gujarat) and lowest carbon intensity (`1.50 kg CO2e/kg`), yet carries the highest overall LCOH (`$4.90/kg`) due to high CAPEX (`$1,850/kW`) and frequent `25,000 h` stack replacements (`$0.97/kg`).
- **MNRE Grid-Firming Carbon Ceiling**: For an Alkaline plant in Gujarat, blending more than **1.0%** electricity from the India CEA national grid (`0.716 kg CO2e/kWh`) breaches the `2.0 kg CO2e/kg H2` MNRE threshold.
- **1-Way Tornado Sensitivity (Alkaline, Gujarat, baseline `$3.27/kg`)**:
  1. `RE Electricity Tariff (+/-25%)`: `$2.79 - $3.75/kg` (`$0.96/kg` swing)
  2. `Electrolyzer CAPEX (+/-25%)`: `$2.95 - $3.60/kg` (`$0.65/kg` swing)
  3. `Specific Electricity (+/-10%)`: `$2.95 - $3.59/kg` (`$0.64/kg` swing, bounded above the `39.4 kWh/kg` HHV thermoneutral limit)
  4. `Capacity Factor (+/-25%)`: `$3.58 - $3.04/kg` (`$0.54/kg` swing)
  5. `WACC (+/-25%)`: `$3.15 - $3.41/kg` (`$0.26/kg` swing)
  6. `Stack Lifetime (+/-25%)`: `$3.28 - $3.21/kg` (`$0.08/kg` swing)

## Repository Structure

```text
12-green-hydrogen-lcoh-simulator/
├── data/electrolyzer_specs.json  # IEA/IRENA/MNRE specs & 5 Indian state RE hubs
├── src/lcoh_model.py             # Discounted LCOH, stack cycling, MNRE carbon engine
├── src/plotting.py               # Stacked breakdown, state, tornado, MNRE charts
├── main.py                       # Headless batch runner exporting CSVs and PNGs
├── app.py                        # Interactive Streamlit + Plotly LCOH explorer
├── tests/test_lcoh_model.py      # Accounting identity, monotonicity & MNRE tests
└── outputs/                      # Exported tables and figures
```

## Quick Start

```bash
pip install -r requirements.txt
python main.py
pytest -q
streamlit run app.py
```

## Author

Ankit Prajapati — M.Tech Sustainable Energy Engineering, IIT Kanpur.
