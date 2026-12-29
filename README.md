# green-collaborative-perception

A reproducible framework for energy, communication, and carbon break-even analysis of risk-adaptive collaborative perception in connected vehicles, comparing direct V2V and MEC-assisted vehicular AI. Developed within the Horizon Europe MSCA ASCENT project.

## Green CP
SANAA SAUD MAHDI 
GS-LDA, AVEIRO

Companion code for *Is Collaborative Perception Green? A Break-Even Analysis of Risk-Adaptive V2V and Edge-Assisted Vehicular AI*.

**Contributor** — Sanaa Saud Mahdi, GS-LDA, Aveiro, Portugal.

How much driving energy would collaborative perception (CP) have to save to offset its own electricity use? This deterministic model counts the extra work of vehicles, their helpers and the radio and edge infrastructure per ego vehicle served. The no-CP baseline retains onboard perception.

## Reproduce the results

Use Python 3.8 or later for both scripts. They use only the standard library.

```bash
git clone https://github.com/GS-LDA/green-collaborative-perception.git
cd green-collaborative-perception
python3 green_cp_reproducible_model.py --check
```

The first line should start with `PASS`. Compare the remaining output with [numerical_output.txt](numerical_output.txt). The checks cover baseline power and data rates, dedicated infrastructure, carbon intensity, latency and the conditional urban scenario.

### Sensitivity analysis

Run [green_cp_sensitivity.py](green_cp_sensitivity.py) from the repository root to reproduce the revised paper’s results.

```bash
python3 green_cp_sensitivity.py --check --export results
```

The script runs numerical checks and writes seven CSV files to `results/`. If you have the manuscript, place `Green_CP.tex` beside the script to also compare the four result tables. Without it, the script reports that it skipped the manuscript comparison.

| Output | Paper | Analysis |
| --- | --- | --- |
| `policy.csv` | Table II | Power, traffic, electricity and operational emissions |
| `threshold.csv` | Table III | Charging losses, embodied emissions and break-even thresholds |
| `radio.csv` | Table IV | PC5 and Uu capacity and deadline limits |
| `occupancy.csv` | Table V | Variable demand, overflow to direct V2V and idle power |
| `placement.csv` | Figure 2(a) | Fixed host power and concurrent sessions |
| `carbon.csv` | Figure 2(b) | Grid carbon intensity and charging efficiency. Multiply g/km by 1,000 for mg/km. |
| `context.csv` | Figure 2(c) | Route composition and mean power |

The optional `--sync` flag overwrites the four marked result tables in a local copy of `Green_CP.tex`. It leaves the prose, input table and plot formulas unchanged.

## Default scenario

Two helpers share data with one ego vehicle. The trip averages 40 km/h including stops. Cruising, urban driving and blind intersections occupy 70%, 25% and 5% of trip time. Four active sessions share 40 W of fixed edge power during offloading. The calculation assumes unit charging efficiency and electricity intensities of 250 g CO₂e/kWh for charging and 350 g CO₂e/kWh for infrastructure.

| Policy | Added power (W) | Offered traffic (Mbit/s) | Added energy (Wh/km) | Operational emissions (g CO₂e/km) |
|---|---:|---:|---:|---:|
| No CP | 0 | 0 | 0 | 0 |
| Always dense V2V | 70 | 40 | 1.750 | 0.43750 |
| Always sparse V2V | 30 | 9.600 | 0.750 | 0.18750 |
| Always dense MEC | 54 | 60.800 | 1.350 | 0.41750 |
| Adaptive V2V | 13.8 | 4.512 | 0.345 | 0.08625 |
| Adaptive hybrid | 13.0 | 5.552 | 0.325 | 0.08525 |

Adaptive V2V sends object metadata while cruising, sparse features in urban traffic and dense features at blind intersections. Adaptive hybrid changes only the last step, moving dense fusion to multi-access edge computing (MEC).

Adaptive V2V reduces power by 54% and offered traffic by 53% relative to continuous sparse V2V. To save energy relative to no CP, it would have to reduce traction demand by more than **0.345 Wh/km** under these assumptions.

The hybrid saves 0.8 W relative to Adaptive V2V when charged only for active MEC use. Sharing a continuously powered dedicated node among four subscribers raises hybrid power to **22.5 W**. At the default active allocation, dense MEC and dense V2V tie on operational carbon when infrastructure electricity reaches **375 g CO₂e/kWh**.

**Scope.** The inputs are illustrative. The sensitivity analysis varies assumed embodied emissions and uses measured charging efficiencies from [Reick et al., Table 8](https://doi.org/10.3390/vehicles3040043). The models do not measure detection quality, tail latency, safety or actual traction savings. The urban-only MEC example uses externally assumed feasibility flags.

## Explore route mix

Run this Python example from the repository directory to sample the cruise shares in Figure 2(c). The blind-intersection share stays at 5%.

```python
from green_cp_reproducible_model import POLICIES, report

for cruise in (0.20, 0.50, 0.70, 0.90):
    shares = {"cruise": cruise, "urban": 0.95 - cruise, "blind": 0.05}
    result = report(POLICIES["Adaptive hybrid"], shares=shares)
    print(f"{cruise:.0%} cruise, {result['total_w']:.1f} W, {result['mbps']:.3f} Mbit/s")
```

## Citation

When citing the [baseline model](green_cp_reproducible_model.py) or [sensitivity analysis](green_cp_sensitivity.py), include the commit SHA used for your calculations.

> S. S. Mahdi, *Green Collaborative Perception*, Python research software, GS-LDA, 2026. https://github.com/GS-LDA/green-collaborative-perception

## Acknowledgment

Funded by the European Union through the Horizon Europe Marie Skłodowska-Curie Actions (MSCA), Grant Agreement No. [101086159 (ASCENT)](https://cordis.europa.eu/project/id/101086159).

Views and opinions expressed are however those of the author(s) only and do not necessarily reflect those of the European Union or the European Research Executive Agency (REA). Neither the European Union nor the granting authority can be held responsible for them.
