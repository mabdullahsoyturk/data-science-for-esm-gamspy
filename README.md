# Data Science for Energy System Modelling in GAMSPy

GAMSPy translations of the optimisation workshops in Fabian Neumann's course
[Data Science for Energy System Modelling](https://github.com/fneum/data-science-for-esm):
electricity markets in Pyomo and linopy, and dispatch, capacity expansion and
sector-coupled networks in PyPSA. The PyPSA networks are written out as explicit
linear programs.

Translated from `fneum/data-science-for-esm` at commit
`4a4f2f8574bc2334deb205227f74aa019187778d`. This is an independent adaptation, not
affiliated with the author of the course or with PyPSA.

## Usage

```sh
uv sync
uv run python models/sector_heating.py   # run one model
uv run pytest -n auto                    # compare every model with its reference value
```

The `expansion_*` and `sector_*` models download four time series (0.7 MB) on first use,
see [Data](#data). The models run with solvers bundled with GAMSPy (CPLEX); these models
and `scigrid_de` are larger than the demo limits and need a full or academic license.

## How the translations are checked

Each model defines `solve()`, which returns its results. The test suite compares them
with `oracle/expected.json`:

- `executed`: the code cells of the notebooks were run with Pyomo, linopy 0.10.1 and
  PyPSA 1.4.0, all with HiGHS. The Pyomo and linopy notebooks contain the same four
  electricity markets; both give the same objective values.
- `derived`: the exercises have no solution in the course. They were solved by applying
  the change to the PyPSA network of the notebook, or with a second model in linopy.

```sh
uv run --group oracle python oracle/run_reference.py <checkout of fneum/data-science-for-esm>
```

The capacity expansion notebook loads the current state of the cost database
`PyPSA/technology-data`. The values here belong to its commit
`b888a8cc67445e8c183d0e97531790da573c6e71`.

## Remarks on the results

- The first exercise on electricity markets asks for half of the emissions. This is
  infeasible: without coal the other plants cannot meet the load, and at most 2.4% of
  the emissions can be avoided.
- The break-even costs of nuclear power and of the ground-sourced heat pump are what a
  unit would earn at the prices of the system without it, so no parameter sweep is
  needed. The models confirm them with costs 5% below and 5% above.
- Task 5 on capacity expansion takes weather from model.energy, which computes it on
  request. The model uses wind and solar series of Great Britain in 2013 instead.

## Models

| Model | Description | Translated from | Reference value |
|---|---|---|---|
| [ac_dc_meshed](models/ac_dc_meshed.py) | Investment in a meshed AC and DC network with an emission limit (ac_dc_meshed in 11-workshop-groupwork.ipynb). | `dsesm/11-workshop-groupwork.ipynb` | derived |
| [expansion_course_network](models/expansion_course_network.py) | The stored emission-free network of the course (13-workshop-interactive-visualisation.ipynb). | `dsesm/13-workshop-interactive-visualisation.ipynb` | executed |
| [expansion_exercise_1_costs_2050](models/expansion_exercise_1_costs_2050.py) | The emission-free system with cost assumptions for 2050 (10-workshop-pypsa-cem.ipynb, task 1). | `dsesm/10-workshop-pypsa-cem.ipynb` | derived |
| [expansion_exercise_2_one_storage](models/expansion_exercise_2_one_storage.py) | The emission-free system without hydrogen or without batteries (10-workshop-pypsa-cem.ipynb, task 2). | `dsesm/10-workshop-pypsa-cem.ipynb` | derived |
| [expansion_exercise_3_one_renewable](models/expansion_exercise_3_one_renewable.py) | The emission-free system with only solar or only wind (10-workshop-pypsa-cem.ipynb, task 3). | `dsesm/10-workshop-pypsa-cem.ipynb` | derived |
| [expansion_exercise_4_hydrogen_duration](models/expansion_exercise_4_hydrogen_duration.py) | Energy to power ratio of the hydrogen storage (10-workshop-pypsa-cem.ipynb, task 4). | `dsesm/10-workshop-pypsa-cem.ipynb` | derived |
| [expansion_exercise_5_other_region](models/expansion_exercise_5_other_region.py) | The emission-free system with weather from another region (10-workshop-pypsa-cem.ipynb, task 5). | `dsesm/10-workshop-pypsa-cem.ipynb` | derived |
| [expansion_exercise_6_nuclear](models/expansion_exercise_6_nuclear.py) | How cheap nuclear power must be to enter the emission-free system (10-workshop-pypsa-cem.ipynb, task 6). | `dsesm/10-workshop-pypsa-cem.ipynb` | derived |
| [expansion_gas_and_renewables](models/expansion_gas_and_renewables.py) | Least-cost mix of wind, solar and gas turbines for Germany (10-workshop-pypsa-cem.ipynb, "Model Run"). | `dsesm/10-workshop-pypsa-cem.ipynb` | executed |
| [expansion_storage_and_emission_limits](models/expansion_storage_and_emission_limits.py) | Batteries and hydrogen storage under CO2 limits from none to zero (10-workshop-pypsa-cem.ipynb). | `dsesm/10-workshop-pypsa-cem.ipynb` | executed |
| [linopy_small_lp](models/linopy_small_lp.py) | Two variables and two covering constraints (14-workshop-linopy.ipynb, "Solve a Basic Model"). | `dsesm/14-workshop-linopy.ipynb` | executed |
| [linopy_time_indexed_lp](models/linopy_time_indexed_lp.py) | The small covering problem repeated over ten time steps (14-workshop-linopy.ipynb, "Use Coordinates"). | `dsesm/14-workshop-linopy.ipynb` | executed |
| [market_exercise_cyclic_storage](models/market_exercise_cyclic_storage.py) | The storage ends at its initial state of charge (exercise 2 of 08-workshop-pyomo.ipynb, 14-workshop-linopy.ipynb). | `dsesm/08-workshop-pyomo.ipynb` | derived |
| [market_exercise_emission_limit](models/market_exercise_emission_limit.py) | Emission limit in the storage example (exercise 1 of 08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb). | `dsesm/08-workshop-pyomo.ipynb` | derived |
| [market_exercise_storage_parameters](models/market_exercise_storage_parameters.py) | Cost as a function of the storage parameters (exercise 3 of 08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb). | `dsesm/08-workshop-pyomo.ipynb` | derived |
| [market_several_periods](models/market_several_periods.py) | One bidding zone over four periods with varying wind and load (08-workshop-pyomo.ipynb, 14-workshop-linopy.ipynb). | `dsesm/08-workshop-pyomo.ipynb` | executed |
| [market_single_zone](models/market_single_zone.py) | Merit order dispatch in a single bidding zone and hour (08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb). | `dsesm/08-workshop-pyomo.ipynb` | executed |
| [market_storage](models/market_storage.py) | Four periods with a storage unit that starts empty (08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb). | `dsesm/08-workshop-pyomo.ipynb` | executed |
| [market_two_zones](models/market_two_zones.py) | South Africa and Mozambique linked by a line (08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb). | `dsesm/08-workshop-pyomo.ipynb` | executed |
| [pyomo_small_lp](models/pyomo_small_lp.py) | Two variables, three constraints and their shadow prices (08-workshop-pyomo.ipynb, "Basic Components"). | `dsesm/08-workshop-pyomo.ipynb` | executed |
| [pypsa_two_countries](models/pypsa_two_countries.py) | Two countries with 500 and 400 MW of transmission and an emission limit (09-workshop-pypsa.ipynb). | `dsesm/09-workshop-pypsa.ipynb` | executed |
| [pypsa_two_countries_exercises](models/pypsa_two_countries_exercises.py) | Line outage, twice the wind capacity and a new nuclear plant (09-workshop-pypsa.ipynb, tasks 1 to 3). | `dsesm/09-workshop-pypsa.ipynb` | executed |
| [scigrid_de](models/scigrid_de.py) | DC optimal power flow of the German SciGRID network for one day (09-workshop-pypsa.ipynb). | `dsesm/09-workshop-pypsa.ipynb` | executed |
| [sector_electric_vehicles](models/sector_electric_vehicles.py) | Electricity, hydrogen, heating and flexible electric vehicles (12-workshop-pypsa-sector-coupling.ipynb). | `dsesm/12-workshop-pypsa-sector-coupling.ipynb` | executed |
| [sector_exercise_1_hydrogen_store_cost](models/sector_exercise_1_hydrogen_store_cost.py) | Hydrogen storage at ten times the cost (12-workshop-pypsa-sector-coupling.ipynb, task 1). | `dsesm/12-workshop-pypsa-sector-coupling.ipynb` | derived |
| [sector_exercise_2_ground_heat_pump](models/sector_exercise_2_ground_heat_pump.py) | A ground-sourced heat pump with a constant COP of 3.5 (12-workshop-pypsa-sector-coupling.ipynb, task 2). | `dsesm/12-workshop-pypsa-sector-coupling.ipynb` | derived |
| [sector_exercise_3_gas_limit](models/sector_exercise_3_gas_limit.py) | Synthetic methane limited to 10 TWh and to zero (12-workshop-pypsa-sector-coupling.ipynb, task 3). | `dsesm/12-workshop-pypsa-sector-coupling.ipynb` | derived |
| [sector_heat_storage](models/sector_heat_storage.py) | Heat storage with standing losses (12-workshop-pypsa-sector-coupling.ipynb, Long-duration Heat Storage). | `dsesm/12-workshop-pypsa-sector-coupling.ipynb` | executed |
| [sector_heating](models/sector_heating.py) | Heat pumps, resistive heaters and combined heat and power (12-workshop-pypsa-sector-coupling.ipynb, Heating). | `dsesm/12-workshop-pypsa-sector-coupling.ipynb` | executed |
| [sector_hydrogen](models/sector_hydrogen.py) | Hydrogen storage, electrolysis and a hydrogen demand (12-workshop-pypsa-sector-coupling.ipynb, Hydrogen). | `dsesm/12-workshop-pypsa-sector-coupling.ipynb` | executed |

## Not translated

- `01-workshop-python`, `02-workshop-numpy`, `03-workshop-pandas`, `04-workshop-geopandas`,
  `05-workshop-pysheds`, `06-workshop-atlite`: programming and data processing without an
  optimisation model.
- `07-workshop-networkx`: graph data structures and plots, no optimisation or flow problem.
- `11-workshop-groupwork`: weather data downloads, map projections and the installation of
  a solver. Its only network, `ac_dc_meshed`, is translated.
- `13-workshop-interactive-visualisation`: plots. The network that it optimises first is
  translated as `expansion_course_network`.
- The unsolved components in section "Indexed Components and Sets" of `08-workshop-pyomo`,
  which show the syntax of Pyomo and have no objective.

## Data

The following files do not have a licence that fits this repository, so they are not part of
it. `models/_data.py` downloads the original files from the addresses used in the course to
`data/cache` (27 MB, ignored by git), checks their hashes and selects the rows and hours. The
first run therefore needs an internet connection, and the terms of the sources apply to the
downloaded files.

| File | Origin | Terms |
|---|---|---|
| `temperature.csv` | population-weighted temperature of Germany, [Renewables.ninja](https://www.renewables.ninja), derived from NASA MERRA-2 | CC BY-NC 4.0 |
| `costs_2030.csv`, `costs_2050.csv` | [PyPSA/technology-data](https://github.com/PyPSA/technology-data), commit `b888a8cc` | GPL-3.0 |
| `network_cem.nc` | network stored by the author of the course, with costs from technology-data | no licence stated |
| `time_series.csv`, `heat_load.csv`, `ev_demand.csv`, `ev_availability.csv` | load, wind, solar, heat and electric vehicle profiles of the course | no licence stated |
| `great_britain.csv` | wind and solar series of the course [Energy System Modelling](https://github.com/pitmonticone/EnergySystemModelling) by Tom Brown | collection under CC BY 4.0, origin of the series not documented |

Part of this repository:

- `data/ac_dc_meshed/` (3 kB): example network of [PyPSA](https://github.com/PyPSA/PyPSA) by the
  PyPSA contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- `data/scigrid_de/` (530 kB): example network of PyPSA by the PyPSA contributors, CC BY 4.0.
  Its lines and transformers come from [SciGRID](https://www.power.scigrid.de) version 0.2, which
  is derived from OpenStreetMap: (c) OpenStreetMap contributors, available under the
  [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Changed or
  extended versions of `lines.csv` and `transformers.csv` have to stay under the ODbL.

Changes were made to both: they were converted to CSV files with only the columns used.

## Licence

MIT License, Copyright (c) 2022 Fabian Neumann, see [LICENSE](LICENSE). The models were
rewritten in GAMSPy and are distributed under the same licence. The files in `data/`
are not covered by it and keep the terms given above.
