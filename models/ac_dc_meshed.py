"""Investment in a meshed AC and DC network with an emission limit (ac_dc_meshed in 11-workshop-groupwork.ipynb).

Nine buses, seven lines, four converters, wind and gas over ten hours. The capacities are all extendable from their
minimum, and Kirchhoff's voltage law holds in the AC networks and in the DC network.
"""

from pathlib import Path

import gamspy as gp
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "ac_dc_meshed"
CO2_LIMIT = 1000  # t


def solve() -> dict:
    lines, links, generators, load, availability = (
        pd.read_csv(DATA / f"{name}.csv", dtype={"name": str})
        for name in ("lines", "links", "generators", "loads", "availability")
    )
    branches = pd.concat([lines, links])
    hours = list(load.columns[1:])

    m = gp.Container()
    t = gp.Set(m, "t", records=hours)
    i = gp.Set(m, "i", records=pd.unique(branches[["bus0", "bus1"]].values.ravel()), description="buses")
    j = gp.Alias(m, "j", i)
    b = gp.Set(m, "b", records=branches.name, description="lines and converters")
    line = gp.Set(m, "line", domain=b, records=lines.name)
    g = gp.Set(m, "g", records=generators.name)
    ends = gp.Set(m, "ends", domain=[b, i, j], records=branches[["name", "bus0", "bus1"]])
    at = gp.Set(m, "at", domain=[g, i], records=generators[["name", "bus"]])

    x = gp.Parameter(m, "x", domain=b, records=lines[["name", "reactance"]], description="reactance or resistance")
    b_cost = gp.Parameter(m, "b_cost", domain=b, records=branches[["name", "capital_cost"]])
    rating = gp.Parameter(m, "rating", domain=b, records=branches[["name", "p_max_pu"]].fillna(1.0))
    b_min = gp.Parameter(
        m,
        "b_min",
        domain=b,
        records=pd.concat(
            [
                lines[["name", "s_nom_min"]].set_axis(["b", "v"], axis=1),
                links[["name", "p_nom_min"]].set_axis(["b", "v"], axis=1),
            ]
        ),
    )
    g_cost = gp.Parameter(m, "g_cost", domain=g, records=generators[["name", "marginal_cost"]])
    g_capital = gp.Parameter(m, "g_capital", domain=g, records=generators[["name", "capital_cost"]])
    g_min = gp.Parameter(m, "g_min", domain=g, records=generators[["name", "p_nom_min"]])
    generators["co2"] = generators.co2_emissions / generators.efficiency
    co2 = gp.Parameter(m, "co2", domain=g, records=generators[["name", "co2"]])
    cf = gp.Parameter(m, "cf", domain=[g, t])
    cf[g, t] = 1
    wind = gp.Set(m, "wind", domain=g, records=availability.name)
    profile = gp.Parameter(m, "profile", domain=[g, t], records=availability.set_index("name").stack().reset_index())
    cf[wind[g], t] = profile[g, t]
    d = gp.Parameter(m, "d", domain=[i, t], records=load.set_index("bus").stack().reset_index())

    p = gp.Variable(m, "p", type="positive", domain=[g, t], description="generation")
    p_nom = gp.Variable(m, "p_nom", type="positive", domain=g, description="generation capacity")
    p_nom.lo[g] = g_min[g]
    f = gp.Variable(m, "f", domain=[b, t], description="flow")
    f_nom = gp.Variable(m, "f_nom", type="positive", domain=b, description="capacity of lines and converters")
    f_nom.lo[b] = b_min[b]
    theta = gp.Variable(m, "theta", domain=[i, t], description="voltage angle, scaled by 0.001")

    generation_limit = gp.Equation(m, "generation_limit", domain=[g, t])
    generation_limit[g, t] = p[g, t] <= cf[g, t] * p_nom[g]
    flow_upper = gp.Equation(m, "flow_upper", domain=[b, t])
    flow_upper[b, t] = f[b, t] <= rating[b] * f_nom[b]
    flow_lower = gp.Equation(m, "flow_lower", domain=[b, t])
    flow_lower[b, t] = f[b, t] >= -rating[b] * f_nom[b]
    voltage = gp.Equation(m, "voltage", domain=[b, t], description="Kirchhoff's voltage law")
    voltage[line[b], t] = 1000 * x[b] * f[b, t] == gp.Sum(ends[b, i, j], theta[i, t] - theta[j, t])
    balance = gp.Equation(m, "balance", domain=[i, t], description="Kirchhoff's current law")
    balance[i, t] = (
        gp.Sum(at[g, i], p[g, t]) - gp.Sum(ends[b, i, j], f[b, t]) + gp.Sum(ends[b, j, i], f[b, t]) == d[i, t]
    )
    emission_limit = gp.Equation(m, "emission_limit", definition=gp.Sum([g, t], co2[g] * p[g, t]) <= CO2_LIMIT)

    network = gp.Model(
        m,
        "network",
        equations=[generation_limit, flow_upper, flow_lower, voltage, balance, emission_limit],
        sense="MIN",
        objective=gp.Sum(g, g_capital[g] * p_nom[g] + gp.Sum(t, g_cost[g] * p[g, t])) + gp.Sum(b, b_cost[b] * f_nom[b]),
    )
    network.solve()
    assert network.status == gp.ModelStatus.OptimalGlobal, network.status
    capacity = f_nom.toDict()
    return {
        "objective": network.objective_value,
        "generators_mw": p_nom.toDict(),
        "lines_mw": {name: capacity.get(name, 0.0) for name in lines.name},
        "links_mw": {name: capacity.get(name, 0.0) for name in links.name},
    }


if __name__ == "__main__":
    print(solve())
