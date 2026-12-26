"""The South African market over four periods, with an optional storage unit and emission limit."""

import gamspy as gp

CAPACITY = {"Coal": 35000, "Wind": 3000, "Gas": 8000, "Oil": 2000}  # MW
MARGINAL_COST = {"Wind": 0, "Coal": 30, "Gas": 60, "Oil": 80}  # EUR/MWh
WIND = [0.3, 0.6, 0.4, 0.5]
LOAD = [42000, 43000, 45000, 46000]  # MW
# Emissions in t/MWh of fuel divided by the efficiency, both from 09-workshop-pypsa.ipynb.
EMISSIONS = {"Coal": 0.34 / 0.33, "Wind": 0.0, "Gas": 0.2 / 0.58, "Oil": 0.26 / 0.35}


class Market:
    def __init__(
        self,
        storage: bool = True,
        cyclic: bool = False,
        power: float = 1000,
        energy: float = 6000,
        efficiency: float = 0.9,
        standing_loss: float = 0.00001,
    ):
        m = self.container = gp.Container()
        t = self.t = gp.Set(m, "t", records=range(1, 5), description="periods")
        s = self.s = gp.Set(m, "s", records=list(CAPACITY), description="technologies")
        o = gp.Parameter(m, "o", domain=s, records=list(MARGINAL_COST.items()), description="marginal cost")
        capacity = gp.Parameter(m, "capacity", domain=s, records=list(CAPACITY.items()), description="capacity")
        cf = gp.Parameter(m, "cf", domain=[s, t], description="capacity factor")
        cf[s, t] = 1
        wind = gp.Parameter(m, "wind", domain=t, records=list(zip(range(1, 5), WIND)))
        cf["Wind", t] = wind[t]
        d = gp.Parameter(m, "d", domain=t, records=list(zip(range(1, 5), LOAD)), description="load")
        self.emission_factor = gp.Parameter(m, "emission_factor", domain=s, records=list(EMISSIONS.items()))
        self.emission_limit = gp.Parameter(m, "emission_limit", records=float("inf"))

        g = self.g = gp.Variable(m, "g", type="positive", domain=[s, t], description="dispatch")
        g.up[s, t] = cf[s, t] * capacity[s]
        discharge = self.discharge = gp.Variable(m, "discharge", type="positive", domain=t)
        charge = self.charge = gp.Variable(m, "charge", type="positive", domain=t)
        soc = self.soc = gp.Variable(m, "soc", type="positive", domain=t, description="state of charge")
        self.power = gp.Parameter(m, "power", records=power if storage else 0)
        self.energy = gp.Parameter(m, "energy", records=energy)
        self.power_limit(self.power)
        soc.up[t] = self.energy

        previous = soc[t.lag(1, "circular")] if cyclic else soc[t.lag(1)]
        storage_consistency = gp.Equation(m, "storage_consistency", domain=t)
        storage_consistency[t] = (
            soc[t] == (1 - standing_loss) * previous + efficiency * charge[t] - 1 / efficiency * discharge[t]
        )
        self.energy_balance = gp.Equation(m, "energy_balance", domain=t)
        self.energy_balance[t] = gp.Sum(s, g[s, t]) + discharge[t] - charge[t] == d[t]

        self.emissions = gp.Sum([s, t], self.emission_factor[s] * g[s, t])
        co2_limit = gp.Equation(m, "co2_limit", definition=self.emissions <= self.emission_limit)

        self.equations = [storage_consistency, self.energy_balance, co2_limit]
        self.model = gp.Model(
            m, "market", equations=self.equations, sense="MIN", objective=gp.Sum([s, t], o[s] * g[s, t])
        )

    def power_limit(self, value) -> None:
        self.discharge.up[self.t] = value
        self.charge.up[self.t] = value

    def run(self) -> dict:
        self.model.solve()
        assert self.model.status == gp.ModelStatus.OptimalGlobal, self.model.status
        level = self.g.toDict()
        return {
            "objective": self.model.objective_value,
            "generation": {s: sum(level.get((s, str(t)), 0.0) for t in range(1, 5)) for s in CAPACITY},
            "emissions": sum(EMISSIONS[s] * value for (s, _), value in level.items()),
        }
