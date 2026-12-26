"""DC optimal power flow of the German SciGRID network for one day (09-workshop-pypsa.ipynb).

585 buses, 852 lines and 96 transformers over 24 hours with pumped hydro storage. The power flow is written with
voltage angles; PyPSA uses the equivalent cycle constraints.
"""

from pathlib import Path

import gamspy as gp
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "scigrid_de"


def solve() -> dict:
    lines = pd.read_csv(DATA / "lines.csv", dtype={"name": str, "bus0": str, "bus1": str})
    lines.loc[lines.name.isin(["316", "527", "602"]), "s_nom"] = 1715
    lines["limit"] = 0.7 * lines.s_nom  # approximates N-1 security
    transformers = pd.read_csv(DATA / "transformers.csv", dtype={"name": str, "bus0": str, "bus1": str})
    transformers["limit"] = transformers.s_nom
    transformers["name"] = "T" + transformers.name
    branches = pd.concat([lines, transformers])
    generators = pd.read_csv(DATA / "generators.csv", dtype={"bus": str})
    storage = pd.read_csv(DATA / "storage_units.csv", dtype={"bus": str})
    load = pd.read_csv(DATA / "loads.csv", dtype={"bus": str}).set_index("bus")
    availability = pd.read_csv(DATA / "availability.csv").set_index("name")
    hours = list(load.columns)
    buses = sorted(set(branches.bus0) | set(branches.bus1), key=lambda b: (len(b), b))

    m = gp.Container()
    t = gp.Set(m, "t", records=hours, description="hours")
    i = gp.Set(m, "i", records=buses, description="buses")
    j = gp.Alias(m, "j", i)
    b = gp.Set(m, "b", records=branches.name, description="lines and transformers")
    g = gp.Set(m, "g", records=generators.name, description="generators")
    k = gp.Set(m, "k", records=storage.name, description="pumped hydro storage")
    ends = gp.Set(m, "ends", domain=[b, i, j], records=branches[["name", "bus0", "bus1"]])
    at_g = gp.Set(m, "at_g", domain=[g, i], records=generators[["name", "bus"]])
    at_k = gp.Set(m, "at_k", domain=[k, i], records=storage[["name", "bus"]])

    x = gp.Parameter(m, "x", domain=b, records=branches[["name", "x_pu_eff"]], description="reactance in p.u.")
    limit = gp.Parameter(m, "limit", domain=b, records=branches[["name", "limit"]])
    d = gp.Parameter(m, "d", domain=[i, t], records=load.stack().reset_index())
    cost = gp.Parameter(m, "cost", domain=g, records=generators[["name", "marginal_cost"]])
    # Generators without an availability profile can always run at their nominal power.
    available = availability.reindex(generators.name, fill_value=1.0).mul(generators.p_nom.values, axis=0)
    p_max = gp.Parameter(m, "p_max", domain=[g, t], records=available.stack().reset_index())
    k_power = gp.Parameter(m, "k_power", domain=k, records=storage[["name", "p_nom"]])
    k_hours = gp.Parameter(m, "k_hours", domain=k, records=storage[["name", "max_hours"]])
    k_cost = gp.Parameter(m, "k_cost", domain=k, records=storage[["name", "marginal_cost"]])
    k_in = gp.Parameter(m, "k_in", domain=k, records=storage[["name", "efficiency_store"]])
    k_out = gp.Parameter(m, "k_out", domain=k, records=storage[["name", "efficiency_dispatch"]])

    p = gp.Variable(m, "p", type="positive", domain=[g, t], description="generation")
    p.up[g, t] = p_max[g, t]
    dispatch = gp.Variable(m, "dispatch", type="positive", domain=[k, t])
    store = gp.Variable(m, "store", type="positive", domain=[k, t])
    soc = gp.Variable(
        m, "soc", type="positive", domain=[k, t], description="state of charge, zero before the first hour"
    )
    dispatch.up[k, t] = k_power[k]
    store.up[k, t] = k_power[k]
    soc.up[k, t] = k_hours[k] * k_power[k]
    f = gp.Variable(m, "f", domain=[b, t], description="flow")
    f.lo[b, t] = -limit[b]
    f.up[b, t] = limit[b]
    theta = gp.Variable(m, "theta", domain=[i, t], description="voltage angle, scaled by 0.001")
    theta.fx[i, t].where[i.first] = 0

    flow = gp.Equation(m, "flow", domain=[b, t])
    flow[b, t] = 1000 * x[b] * f[b, t] == gp.Sum(ends[b, i, j], theta[i, t] - theta[j, t])
    charge = gp.Equation(m, "charge", domain=[k, t])
    charge[k, t] = soc[k, t] == soc[k, t.lag(1)] + k_in[k] * store[k, t] - dispatch[k, t] / k_out[k]
    balance = gp.Equation(m, "balance", domain=[i, t], description="Kirchhoff's current law")
    balance[i, t] = (
        gp.Sum(at_g[g, i], p[g, t])
        + gp.Sum(at_k[k, i], dispatch[k, t] - store[k, t])
        - gp.Sum(ends[b, i, j], f[b, t])
        + gp.Sum(ends[b, j, i], f[b, t])
        == d[i, t]
    )

    opf = gp.Model(
        m,
        "opf",
        equations=[flow, charge, balance],
        sense="MIN",
        objective=gp.Sum([g, t], cost[g] * p[g, t]) + gp.Sum([k, t], k_cost[k] * dispatch[k, t]),
    )
    opf.solve()
    assert opf.status == gp.ModelStatus.OptimalGlobal, opf.status

    energy = p.records.groupby("g", observed=True)["level"].sum()
    by_carrier = energy.groupby(generators.set_index("name").carrier).sum()
    return {
        "objective": opf.objective_value,
        "generation_gwh": (by_carrier / 1000).to_dict(),
        "hydro_gwh": by_carrier[["Run of River", "Storage Hydro"]].sum() / 1000,  # same cost, the split is not unique
        "average_price": balance.records["marginal"].mean(),
    }


if __name__ == "__main__":
    print(solve())
