"""Merit order dispatch in a single bidding zone and hour (08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb)."""

import gamspy as gp

MARGINAL_COST = {"Wind": 0, "Coal": 30, "Gas": 60, "Oil": 80}  # EUR/MWh
CAPACITY = {"Coal": 35000, "Wind": 3000, "Gas": 8000, "Oil": 2000}  # MW
LOAD = 42000  # MW


def solve() -> dict:
    m = gp.Container()
    s = gp.Set(m, "s", records=list(CAPACITY), description="technologies")
    o = gp.Parameter(m, "o", domain=s, records=list(MARGINAL_COST.items()), description="marginal cost")
    capacity = gp.Parameter(m, "capacity", domain=s, records=list(CAPACITY.items()), description="capacity")

    g = gp.Variable(m, "g", type="positive", domain=s, description="dispatch")

    generator_limit = gp.Equation(m, "generator_limit", domain=s)
    generator_limit[s] = g[s] <= capacity[s]
    energy_balance = gp.Equation(m, "energy_balance", definition=gp.Sum(s, g[s]) == LOAD)

    market = gp.Model(
        m, "market", equations=[generator_limit, energy_balance], sense="MIN", objective=gp.Sum(s, o[s] * g[s])
    )
    market.solve()
    assert market.status == gp.ModelStatus.OptimalGlobal, market.status
    limit_price = generator_limit.toDict("marginal")
    return {
        "objective": market.objective_value,
        "dispatch": {tech: g.toDict().get(tech, 0.0) for tech in CAPACITY},
        "price": energy_balance.toDense("marginal").item(),
        "scarcity_rent": {tech: limit_price.get(tech, 0.0) for tech in CAPACITY},
    }


if __name__ == "__main__":
    print(solve())
