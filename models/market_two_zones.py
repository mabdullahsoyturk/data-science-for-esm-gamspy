"""South Africa and Mozambique linked by a line (08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb).

The Pyomo notebook then removes the line limit and fixes the South African coal output to 34000 MW.
"""

import gamspy as gp

CAPACITY = [
    ("South Africa", "Coal", 35000),
    ("South Africa", "Wind", 3000),
    ("South Africa", "Gas", 8000),
    ("South Africa", "Oil", 2000),
    ("Mozambique", "Hydro", 1200),
]  # MW
MARGINAL_COST = {"Wind": 0, "Coal": 30, "Gas": 60, "Oil": 80, "Hydro": 0}  # EUR/MWh
LOAD = {"South Africa": 42000, "Mozambique": 650}  # MW
TRANSMISSION = 500  # MW


def solve() -> dict:
    m = gp.Container()
    c = gp.Set(m, "c", records=list(LOAD), description="countries")
    s = gp.Set(m, "s", records=list(MARGINAL_COST), description="technologies")
    o = gp.Parameter(m, "o", domain=s, records=list(MARGINAL_COST.items()), description="marginal cost")
    capacity = gp.Parameter(m, "capacity", domain=[c, s], records=CAPACITY, description="capacity")
    d = gp.Parameter(m, "d", domain=c, records=list(LOAD.items()), description="load")
    K = gp.Parameter(m, "K", domain=c, records=[("South Africa", 1), ("Mozambique", -1)], description="incidence")

    g = gp.Variable(m, "g", type="positive", domain=[c, s], description="dispatch")
    f = gp.Variable(m, "f", description="flow from South Africa to Mozambique")
    g.up[c, s] = capacity[c, s]
    f.lo = -TRANSMISSION
    f.up = TRANSMISSION

    kcl = gp.Equation(m, "kcl", domain=c, description="Kirchhoff's current law")
    kcl[c] = gp.Sum(s, g[c, s]) - K[c] * f == d[c]

    market = gp.Model(m, "market", equations=[kcl], sense="MIN", objective=gp.Sum([c, s], o[s] * g[c, s]))

    def run() -> dict:
        market.solve()
        assert market.status == gp.ModelStatus.OptimalGlobal, market.status
        return {
            "objective": market.objective_value,
            "dispatch": {tech: g.toDict().get((country, tech), 0.0) for country, tech, _ in CAPACITY},
            "flow": f.toValue(),
            "price": kcl.toDict("marginal"),
        }

    result = {"base": run()}
    f.lo = float("-inf")
    f.up = float("inf")
    g.fx["South Africa", "Coal"] = 34000
    result["unlimited_line_fixed_coal"] = run()
    return result


if __name__ == "__main__":
    print(solve())
