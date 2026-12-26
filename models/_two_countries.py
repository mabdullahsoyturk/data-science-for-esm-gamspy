"""Dispatch of the generators in South Africa (SA) and Mozambique (MZ), which share one 500 MW line."""

import gamspy as gp

FUEL_COST = {"coal": 8, "gas": 100, "oil": 48}  # EUR/MWh of fuel
EFFICIENCY = {"coal": 0.33, "gas": 0.58, "oil": 0.35}
EMISSIONS = {"coal": 0.34, "gas": 0.2, "oil": 0.26}  # t/MWh of fuel
POWER_PLANTS = {
    ("MZ", "hydro"): 1200,
    ("SA", "coal"): 35000,
    ("SA", "wind"): 3000,
    ("SA", "gas"): 8000,
    ("SA", "oil"): 2000,
}  # MW
LOADS = {"SA": 42000, "MZ": 650}  # MW


class TwoCountries:
    def __init__(self, line: float = 500, wind_factor: float = 1, nuclear: bool = False):
        plants = dict(POWER_PLANTS)
        plants["SA", "wind"] *= wind_factor
        fuel_cost = dict(FUEL_COST)
        if nuclear:
            plants["SA", "nuclear"] = 1000
            fuel_cost["nuclear"] = 20  # the efficiency is one, so this is the cost per MWh of electricity
        technologies = list(dict.fromkeys(s for _, s in plants))

        m = self.container = gp.Container()
        i = gp.Set(m, "i", records=list(LOADS), description="buses")
        s = gp.Set(m, "s", records=technologies, description="technologies")
        p_nom = gp.Parameter(m, "p_nom", domain=[i, s], records=[(*k, v) for k, v in plants.items()])
        cost = gp.Parameter(
            m, "cost", domain=s, records=[(k, fuel_cost.get(k, 0) / EFFICIENCY.get(k, 1)) for k in technologies]
        )
        co2 = gp.Parameter(
            m, "co2", domain=s, records=[(k, EMISSIONS.get(k, 0) / EFFICIENCY.get(k, 1)) for k in technologies]
        )
        load = gp.Parameter(m, "load", domain=i, records=list(LOADS.items()))
        incidence = gp.Parameter(m, "incidence", domain=i, records=[("SA", 1), ("MZ", -1)])
        self.line = gp.Parameter(m, "line", records=line)
        self.emission_limit = gp.Parameter(m, "emission_limit", records=float("inf"))

        p = self.p = gp.Variable(m, "p", type="positive", domain=[i, s], description="dispatch")
        p.up[i, s] = p_nom[i, s]
        f = self.f = gp.Variable(m, "f", description="flow from SA to MZ")

        self.balance = gp.Equation(m, "balance", domain=i)
        self.balance[i] = gp.Sum(s, p[i, s]) - incidence[i] * f == load[i]
        line_upper = gp.Equation(m, "line_upper", definition=f <= self.line)
        line_lower = gp.Equation(m, "line_lower", definition=f >= -self.line)
        self.co2_limit = gp.Equation(m, "co2_limit", definition=gp.Sum([i, s], co2[s] * p[i, s]) <= self.emission_limit)
        self.emissions = gp.Parameter(m, "emissions")
        self.emissions_expression = gp.Sum([i, s], co2[s] * p.l[i, s])
        self.model = gp.Model(
            m,
            "dispatch",
            equations=[self.balance, line_upper, line_lower, self.co2_limit],
            sense="MIN",
            objective=gp.Sum([i, s], cost[s] * p[i, s]),
        )
        self.plants = list(plants)

    def status(self) -> str:
        self.model.solve()
        return "optimal" if self.model.status == gp.ModelStatus.OptimalGlobal else "infeasible"

    def run(self) -> dict:
        status = self.status()
        assert status == "optimal", self.model.status
        self.emissions[...] = self.emissions_expression
        level = self.p.toDict()
        return {
            "objective": self.model.objective_value,
            "dispatch": {f"{i} {s}": level.get((i, s), 0.0) for i, s in self.plants},
            "flow": self.f.toValue(),
            "emissions": self.emissions.toValue(),
            "price": self.balance.toDict("marginal"),
        }
