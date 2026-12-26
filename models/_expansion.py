"""Capacity expansion of a one-bus electricity system with wind, solar, gas and storage.

Formulation of the PyPSA network in 10-workshop-pypsa-cem.ipynb: every fourth hour of 2015 represents four hours.
"""

import gamspy as gp
import pandas as pd
from _data import HOURS, costs, germany

RENEWABLE = ("onwind", "offwind", "solar")


def technology_data(year: int = 2030) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The generators and storage units of the workshop."""
    c = costs(year)
    generators = c.loc[["OCGT", *RENEWABLE], ["capital_cost", "marginal_cost"]].copy()
    generators["co2"] = c["CO2 intensity"] / c["efficiency"]  # t per MWh of electricity
    inverter = c.at["battery inverter", "efficiency"] ** 0.5
    storage = pd.DataFrame(
        {
            "battery": [
                c.at["battery inverter", "capital_cost"] + 4 * c.at["battery storage", "capital_cost"],
                4,
                inverter,
                inverter,
            ],
            "hydrogen": [
                hydrogen_cost(c, 336),
                336,
                c.at["electrolysis", "efficiency"],
                c.at["fuel cell", "efficiency"],
            ],
        },
        index=["capital_cost", "max_hours", "efficiency_in", "efficiency_out"],
    ).T
    return generators, storage


def hydrogen_cost(c: pd.DataFrame, hours: float) -> float:
    return (
        c.at["electrolysis", "capital_cost"]
        + c.at["fuel cell", "capital_cost"]
        + hours * c.at["hydrogen storage underground", "capital_cost"]
    )


class Expansion:
    def __init__(
        self, generators: pd.DataFrame, storage: pd.DataFrame | None = None, series: pd.DataFrame | None = None
    ):
        series = germany() if series is None else series
        steps = range(1, len(series) + 1)
        self.demand = HOURS * series["load"].sum()

        m = self.container = gp.Container()
        t = gp.Set(m, "t", records=steps, description="time steps")
        g = self.g = gp.Set(m, "g", records=list(generators.index), description="generators")
        s = self.s = gp.Set(m, "s", description="storage units")

        capital = self.capital = gp.Parameter(m, "capital", domain=g, records=generators["capital_cost"].reset_index())
        marginal = gp.Parameter(m, "marginal", domain=g, records=generators["marginal_cost"].reset_index())
        co2 = gp.Parameter(m, "co2", domain=g, records=generators["co2"].reset_index())
        profiles = pd.DataFrame({name: series.get(name, 1.0) for name in generators.index}, index=series.index)
        cf = gp.Parameter(m, "cf", domain=[g, t], description="capacity factor")
        cf.setRecords(profiles.T.to_numpy())
        load = gp.Parameter(m, "load", domain=t)
        load.setRecords(series["load"].to_numpy())
        self.co2_limit = gp.Parameter(m, "co2_limit", records=float("inf"), description="t per year")

        # MW and MWh are scaled to GW and GWh, the objective is in thousand euros.
        p = self.p = gp.Variable(m, "p", type="positive", domain=[g, t], description="generation in GW")
        p_nom = self.p_nom = gp.Variable(m, "p_nom", type="positive", domain=g, description="capacity in GW")

        s_capital = self.s_capital = gp.Parameter(m, "s_capital", domain=s)
        hours = self.max_hours = gp.Parameter(m, "max_hours", domain=s, description="energy to power ratio")
        eff_in = gp.Parameter(m, "eff_in", domain=s)
        eff_out = gp.Parameter(m, "eff_out", domain=s)
        if storage is not None:
            s.setRecords(list(storage.index))
            for parameter, column in (
                (s_capital, "capital_cost"),
                (hours, "max_hours"),
                (eff_in, "efficiency_in"),
                (eff_out, "efficiency_out"),
            ):
                parameter.setRecords(storage[column].reset_index())
        charge = gp.Variable(m, "charge", type="positive", domain=[s, t])
        discharge = gp.Variable(m, "discharge", type="positive", domain=[s, t])
        soc = gp.Variable(m, "soc", type="positive", domain=[s, t], description="state of charge in GWh")
        s_nom = self.s_nom = gp.Variable(m, "s_nom", type="positive", domain=s, description="storage power in GW")

        self.balance = gp.Equation(m, "balance", domain=t)
        self.balance[t] = gp.Sum(g, p[g, t]) + gp.Sum(s, discharge[s, t] - charge[s, t]) == load[t] / 1000
        generation_limit = gp.Equation(m, "generation_limit", domain=[g, t])
        generation_limit[g, t] = p[g, t] <= cf[g, t] * p_nom[g]
        equations = [self.balance, generation_limit]
        if storage is not None:
            storage_balance = gp.Equation(m, "storage_balance", domain=[s, t])
            storage_balance[s, t] = (
                soc[s, t]
                == soc[s, t.lag(1, "circular")]
                + HOURS * eff_in[s] * charge[s, t]
                - HOURS * discharge[s, t] / eff_out[s]
            )
            charge_limit = gp.Equation(m, "charge_limit", domain=[s, t])
            charge_limit[s, t] = charge[s, t] <= s_nom[s]
            discharge_limit = gp.Equation(m, "discharge_limit", domain=[s, t])
            discharge_limit[s, t] = discharge[s, t] <= s_nom[s]
            energy_limit = gp.Equation(m, "energy_limit", domain=[s, t])
            energy_limit[s, t] = soc[s, t] <= hours[s] * s_nom[s]
            equations += [storage_balance, charge_limit, discharge_limit, energy_limit]
        emission_limit = gp.Equation(m, "emission_limit")
        emission_limit[...] = HOURS * gp.Sum([g, t], co2[g] * p[g, t]) <= self.co2_limit / 1000
        equations.append(emission_limit)

        self.model = gp.Model(
            m,
            "expansion",
            equations=equations,
            sense="MIN",
            objective=gp.Sum(g, capital[g] * p_nom[g] + HOURS * gp.Sum(t, marginal[g] * p[g, t]))
            + gp.Sum(s, s_capital[s] * s_nom[s]),
        )
        self.co2 = generators["co2"]

    def run(self) -> dict:
        # The barrier method with crossover; the simplex method is slow on these models.
        self.model.solve(solver_options={"lpmethod": 4, "threads": 2})
        assert self.model.status == gp.ModelStatus.OptimalGlobal, self.model.status
        energy = HOURS * self.p.records.groupby("g", observed=False)["level"].sum()
        capacity = {**self.p_nom.toDict(), **self.s_nom.toDict()}
        return {
            "objective_bn": self.model.objective_value / 1e6,
            "capacity_gw": capacity,
            "generation_twh": (energy / 1000).to_dict(),
            "emissions_mt": float((energy * self.co2).sum() / 1000),
        }

    def operating_profit(self, marginal_cost: float) -> float:
        """What a plant that can always run would earn at the prices of the last solution, in EUR/MW/a.

        It is chosen if its capital cost is lower. The reduced cost of its unused capacity does not give this value,
        because the multipliers of the generation limits are not unique as long as the capacity is zero.
        """
        price = self.balance.toDense("marginal")  # EUR/MW for a time step of four hours
        return float((price - HOURS * marginal_cost).clip(min=0).sum())
