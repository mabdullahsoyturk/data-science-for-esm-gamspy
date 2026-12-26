"""Sector-coupled energy system: electricity, hydrogen, heating and electric vehicles.

Formulation of the PyPSA network in 12-workshop-pypsa-sector-coupling.ipynb: every fourth hour of 2015 represents four
hours. Links convert the energy of one bus (their input) into energy at one or two other buses.
"""

import math

import gamspy as gp
import numpy as np
import pandas as pd
from _data import HOURS, annuity, germany, series, stored_network, temperature

CARS = 40e6
BATTERY_HOURS = 4


def links() -> pd.DataFrame:
    """Input bus, output buses with efficiencies, and capital cost in EUR/MW/a of input power."""
    return pd.DataFrame(
        [
            ("electrolysis", "electricity", {"hydrogen": 0.65}, annuity(0.07, 25) * 1_500_000),
            ("fuel cell", "hydrogen", {"electricity": 0.45}, annuity(0.07, 25) * 550_000),
            ("heat pump", "electricity", {"heat": "cop"}, annuity(0.05, 18) * 280_000),
            ("resistive heater", "electricity", {"heat": 0.9}, annuity(0.05, 20) * 120_000),
            ("OCGT", "gas", {"electricity": 0.4}, annuity(0.07, 25) * 450_000),
            ("CHP", "gas", {"electricity": 0.4, "heat": 0.4}, annuity(0.07, 25) * 600_000),
            ("EV charger", "electricity", {"EV": 0.9}, 0.0),
            ("V2G", "EV", {"electricity": 0.9}, 0.0),
        ],
        columns=["name", "bus", "outputs", "capital_cost"],
    ).set_index("name")


def cop(source: pd.Series, sink: float = 55) -> pd.Series:
    """Coefficient of performance of an air-sourced heat pump."""
    difference = sink - source
    return 6.81 - 0.121 * difference + 0.00063 * difference**2


class Sector:
    """All stages of the notebook: heating, heat_storage and vehicles are added one after the other."""

    def __init__(
        self,
        heating: bool = True,
        heat_storage: bool = True,
        vehicles: bool = True,
        ground_heat_pump: bool = False,
        hydrogen_store_factor: float = 1,
        gas_twh: float = 100,
    ):
        data = germany()
        names = ["electrolysis", "fuel cell"]
        if heating:
            names += ["heat pump", "resistive heater", "OCGT", "CHP"]
        if vehicles:
            names += ["EV charger", "V2G"]
        table = links().loc[names]
        if ground_heat_pump:
            table.loc["ground heat pump"] = [
                "electricity",
                {"heat": 3.5},
                2 * table.at["heat pump", "capital_cost"],
            ]
        buses = list(dict.fromkeys(["electricity", "hydrogen", *(b for o in table.outputs for b in o), *table.bus]))
        stores = ["hydrogen storage"]
        if heating:
            stores.append("gas storage")
        if heat_storage:
            stores.append("heat storage")
        if vehicles:
            stores.append("EV battery")
        store_bus = {
            "hydrogen storage": "hydrogen",
            "gas storage": "gas",
            "heat storage": "heat",
            "EV battery": "EV",
        }

        m = self.container = gp.Container()
        t = gp.Set(m, "t", records=range(1, len(data) + 1), description="time steps")
        i = self.i = gp.Set(m, "i", records=buses, description="energy carriers")
        r = gp.Set(m, "r", records=["onwind", "offwind", "solar"], description="renewable generators")
        n = self.n = gp.Set(m, "n", records=list(table.index), description="links")
        k = self.k = gp.Set(m, "k", records=stores, description="stores")
        n_in = gp.Set(m, "n_in", domain=[n, i], records=list(table.bus.items()))
        at = gp.Set(m, "at", domain=[k, i], records=[(name, store_bus[name]) for name in stores])
        cyclic = gp.Set(m, "cyclic", domain=k, records=[x for x in stores if x in ("hydrogen storage", "EV battery")])

        # The generators and the battery come from the stored network. Its gas turbine must not emit any CO2, so it
        # cannot run and is left out; with heating it is replaced by one that burns synthetic methane.
        plants, storage = stored_network()
        plants, battery = plants.drop("OCGT"), storage.loc["battery storage"]
        r_capital = gp.Parameter(m, "r_capital", domain=r, records=plants["capital_cost"].reset_index())
        r_marginal = gp.Parameter(m, "r_marginal", domain=r, records=plants["marginal_cost"].reset_index())
        cf = gp.Parameter(m, "cf", domain=[r, t], records=data[["onwind", "offwind", "solar"]].T.to_numpy())

        demand = {"electricity": data["load"], "hydrogen": data["load"] * 0 + data["load"].mean()}
        if heating:
            demand["heat"] = series("heat_load")
        if vehicles:
            demand["EV"] = series("ev_demand")
        zero = np.zeros(len(data))
        d = gp.Parameter(m, "d", domain=[i, t], description="demand in GW")
        d.setRecords(np.array([demand[b].to_numpy() / 1000 if b in demand else zero for b in buses]))

        heat_pump_cop = cop(temperature()).to_numpy()
        efficiency = np.zeros((len(table), len(buses), len(data)))
        for row, outputs in enumerate(table.outputs):
            for bus, value in outputs.items():
                efficiency[row, buses.index(bus)] = heat_pump_cop if value == "cop" else value
        eta = gp.Parameter(m, "eta", domain=[n, i, t], records=efficiency, description="output per unit of input")
        self.n_capital = gp.Parameter(m, "n_capital", domain=n, records=table["capital_cost"].reset_index())

        # MW and MWh are scaled to GW and GWh, the objective is in thousand euros.
        g = self.g = gp.Variable(m, "g", type="positive", domain=[r, t], description="renewable generation")
        g_nom = self.g_nom = gp.Variable(m, "g_nom", type="positive", domain=r, description="capacity")
        p = self.p = gp.Variable(m, "p", type="positive", domain=[n, t], description="input of the links")
        p_nom = self.p_nom = gp.Variable(m, "p_nom", type="positive", domain=n, description="capacity of the links")
        charge = gp.Variable(m, "charge", type="positive", domain=t, description="battery charging")
        discharge = gp.Variable(m, "discharge", type="positive", domain=t, description="battery discharging")
        soc = gp.Variable(m, "soc", type="positive", domain=t, description="battery state of charge")
        b_nom = self.b_nom = gp.Variable(m, "b_nom", type="positive", description="battery power")
        e = self.e = gp.Variable(m, "e", type="positive", domain=[k, t], description="energy in the stores")
        e_nom = self.e_nom = gp.Variable(m, "e_nom", type="positive", domain=k, description="size of the stores")
        q = gp.Variable(m, "q", domain=[k, t], description="power taken from the stores")

        e_capital = self.e_capital = gp.Parameter(m, "e_capital", domain=k, description="EUR/MWh/a")
        e_capital["hydrogen storage"] = hydrogen_store_factor * annuity(0.07, 1000) * 2_000
        e_marginal = gp.Parameter(m, "e_marginal", domain=k, description="EUR/MWh taken from the store")
        retention = gp.Parameter(m, "retention", domain=k, description="share of energy left after one time step")
        retention[k] = 1
        self.initial = gp.Parameter(m, "initial", domain=k, description="initial energy in GWh")
        if heating:
            e_marginal["gas storage"] = 150
            self.initial["gas storage"] = gas_twh * 1000
            e_nom.fx["gas storage"] = 100_000
        if heat_storage:
            e_capital["heat storage"] = 300
            retention["heat storage"] = math.exp(-1 / 24 / 180) ** HOURS
        if vehicles:
            # Cars charge with 11 kW when they are plugged in. Half of the 50 kWh batteries are flexible and must be
            # at least 75% full at eight in the morning.
            plugged_in = gp.Parameter(m, "plugged_in", domain=t, records=series("ev_availability").to_numpy())
            for name in ("EV charger", "V2G"):
                p.up[name, t] = CARS * 0.011 / 1000 * plugged_in[t]
            e_nom.fx["EV battery"] = CARS * 0.05 * 0.5 / 1000
            morning = gp.Set(m, "morning", domain=t, records=[x + 1 for x, h in enumerate(data.index.hour) if h == 8])
            e.lo["EV battery", morning[t]] = 0.75 * CARS * 0.05 * 0.5 / 1000

        self.balance = gp.Equation(m, "balance", domain=[i, t])
        electric = gp.Number(1).where[i.sameAs("electricity")]
        self.balance[i, t] = (
            electric * (gp.Sum(r, g[r, t]) + discharge[t] - charge[t])
            + gp.Sum(n, eta[n, i, t] * p[n, t])
            - gp.Sum(n_in[n, i], p[n, t])
            + gp.Sum(at[k, i], q[k, t])
            == d[i, t]
        )
        renewable_limit = gp.Equation(m, "renewable_limit", domain=[r, t])
        renewable_limit[r, t] = g[r, t] <= cf[r, t] * g_nom[r]
        # Both links for the vehicles have a given capacity, which is in the bounds of p.
        extendable = gp.Set(
            m, "extendable", domain=n, records=[x for x in table.index if x not in ("EV charger", "V2G")]
        )
        link_limit = gp.Equation(m, "link_limit", domain=[n, t])
        link_limit[extendable[n], t] = p[n, t] <= p_nom[n]
        eff_in, eff_out = battery["efficiency_store"], battery["efficiency_dispatch"]
        battery_balance = gp.Equation(m, "battery_balance", domain=t)
        battery_balance[t] = (
            soc[t] == soc[t.lag(1, "circular")] + HOURS * eff_in * charge[t] - HOURS / eff_out * discharge[t]
        )
        battery_charge = gp.Equation(m, "battery_charge", domain=t)
        battery_charge[t] = charge[t] <= b_nom
        battery_discharge = gp.Equation(m, "battery_discharge", domain=t)
        battery_discharge[t] = discharge[t] <= b_nom
        battery_energy = gp.Equation(m, "battery_energy", domain=t)
        battery_energy[t] = soc[t] <= BATTERY_HOURS * b_nom
        store_balance = gp.Equation(m, "store_balance", domain=[k, t])
        store_balance[k, t] = (
            e[k, t]
            == retention[k]
            * (e[k, t.lag(1)] + e[k, t.lag(1, "circular")].where[t.first & cyclic[k]] + self.initial[k].where[t.first])
            - HOURS * q[k, t]
        )
        store_limit = gp.Equation(m, "store_limit", domain=[k, t])
        store_limit[k, t] = e[k, t] <= e_nom[k]

        self.model = gp.Model(
            m,
            "sector",
            equations=[
                self.balance,
                renewable_limit,
                link_limit,
                battery_balance,
                battery_charge,
                battery_discharge,
                battery_energy,
                store_balance,
                store_limit,
            ],
            sense="MIN",
            objective=gp.Sum(r, r_capital[r] * g_nom[r] + HOURS * gp.Sum(t, r_marginal[r] * g[r, t]))
            + battery["capital_cost"] * b_nom
            + gp.Sum(n, self.n_capital[n] * p_nom[n])
            + gp.Sum(k, e_capital[k] * e_nom[k] + HOURS * gp.Sum(t, e_marginal[k] * q[k, t])),
        )

    def run(self) -> dict:
        # The barrier method with crossover; the simplex method is slow on this model.
        self.model.solve(solver_options={"lpmethod": 4, "threads": 2})
        assert self.model.status == gp.ModelStatus.OptimalGlobal, self.model.status
        extendable = [x for x in self.n.toList() if x not in ("EV charger", "V2G")]
        links_gw = self.p_nom.toDict()
        stores = self.e_nom.toDict()
        result = {
            "objective_bn": self.model.objective_value / 1e6,
            "capacity_gw": {
                **self.g_nom.toDict(),
                "battery": self.b_nom.toValue(),
                **{name: links_gw.get(name, 0.0) for name in extendable},
            },
            "storage_twh": {x: stores[x] / 1000 for x in stores if x in ("hydrogen storage", "heat storage")},
        }
        energy = HOURS / 1000 * self.p.records.groupby("n", observed=False)["level"].sum()
        result["link_input_twh"] = energy.to_dict()
        return result
