"""Record the reference values of the models with Pyomo, linopy and PyPSA, all solved by HiGHS.

Usage: uv run --group oracle python oracle/run_reference.py <checkout of fneum/data-science-for-esm> [group ...]

"executed" entries come from the unmodified cells of the notebooks. The exercises have no solution in the course;
their entries are "derived" by applying the changes to the network of the notebook here.
"""

import json
import logging
import sys
import warnings
from pathlib import Path

import linopy
import pandas as pd
import pypsa
from notebook import Notebook

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "models"))
from _data import great_britain  # noqa: E402

HERE = Path(__file__).resolve().parent
FILE = HERE / "expected.json"
SOURCE = Path(sys.argv[1]) / "dsesm"
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

# The notebooks load the current state of the cost database, the reference values need a fixed one.
COMMIT = "b888a8cc67445e8c183d0e97531790da573c6e71"
FIXED = {"PyPSA/technology-data/master": f"PyPSA/technology-data/{COMMIT}"}
NAMES = {
    "battery storage": "battery",
    "hydrogen storage underground": "hydrogen",
}


def record(model: str, source: str, expected: dict, kind: str = "executed", note: str = "", rtol: float | None = None):
    entries = json.loads(FILE.read_text()) if FILE.exists() else {}
    entry = {"source": source, "kind": kind}
    if note:
        entry["note"] = note
    if rtol:
        entry["rtol"] = rtol
    entries[f"models/{model}.py"] = entry | {"expected": expected}
    FILE.write_text(json.dumps(dict(sorted(entries.items())), indent=1, default=float) + "\n")
    print(model, json.dumps(expected, default=float)[:200], flush=True)


# --- small models and electricity markets -----------------------------------------------------------------------------


def pyomo_market():
    source = "dsesm/08-workshop-pyomo.ipynb"
    book = Notebook(SOURCE / "08-workshop-pyomo.ipynb")

    m = book.run(57)["m"]
    record(
        "pyomo_small_lp",
        source,
        {
            "objective": m.obj(),
            "x": m.x(),
            "y": m.y(),
            "shadow_prices": {"c1": m.dual[m.c1], "c2 + c3": m.dual[m.c2] + m.dual[m.c3]},
        },
    )

    m = book.run(127)["m"]
    techs = ["Coal", "Wind", "Gas", "Oil"]
    single = {
        "objective": m.cost(),
        "dispatch": {s: m.g[s]() for s in techs},
        "price": m.dual[m.energy_balance],
        "scarcity_rent": {s: m.dual[m.generator_limit[s]] for s in techs},
    }
    record("market_single_zone", source, single)

    def two_zones(m):
        dispatch = {s: m.g["South Africa", s]() for s in techs} | {"Hydro": m.g["Mozambique", "Hydro"]()}
        price = {c: m.dual[m.kcl[c]] for c in m.countries}
        return {"objective": m.cost(), "dispatch": dispatch, "flow": m.f(), "price": price}

    result = {"base": two_zones(book.run(160)["m"])}
    result["unlimited_line_fixed_coal"] = two_zones(book.run(165)["m"])
    record("market_two_zones", source, result)

    m = book.run(182)["m"]
    several = {
        "objective": m.cost(),
        "dispatch": {s: [m.g[s, t]() for t in m.T] for s in techs},
        "price": [m.dual[m.energy_balance[t]] for t in m.T],
    }
    record("market_several_periods", source, several)

    m = book.run(200)["m"]
    storage = {"objective": m.cost(), "generation": {s: sum(m.g[s, t]() for t in m.T) for s in techs}}
    record(
        "market_storage",
        source,
        storage,
        note="The charging pattern is not unique, so only the generation is compared.",
    )
    return {"single": single, "two": result["base"], "several": several, "storage": storage}


def linopy_market():
    source = "dsesm/14-workshop-linopy.ipynb"
    book = Notebook(SOURCE / "14-workshop-linopy.ipynb")
    names = book.run(38)
    m, x, y = names["m"], names["x"], names["y"]
    prices = {c: float(m.dual[c]) for c in ("con0", "con1")}
    expected = {
        "objective": m.objective.value,
        "x": float(x.solution),
        "y": float(y.solution),
        "shadow_prices": prices,
    }
    record("linopy_small_lp", source, expected)
    names = book.run(58)
    solution = names["m"].solution.to_dataframe()
    record(
        "linopy_time_indexed_lp",
        source,
        {"objective": names["m"].objective.value, "x": solution["x"].tolist(), "y": solution["y"].tolist()},
    )
    objectives = {"single": 85, "two": 113, "several": 135, "storage": 156}
    return {name: book.run(cell)["m"].objective.value for name, cell in objectives.items()}


def markets():
    pyomo, linopy_objectives = pyomo_market(), linopy_market()
    for name, objective in linopy_objectives.items():
        assert abs(pyomo[name]["objective"] / objective - 1) < 1e-9, (name, pyomo[name], objective)
    print("The Pyomo and linopy notebooks give the same four objective values.")


def market_exercises():
    source = "dsesm/08-workshop-pyomo.ipynb"
    techs = pd.Index(["Coal", "Wind", "Gas", "Oil"], name="s")
    time = pd.RangeIndex(4, name="t")
    cost = pd.Series([30.0, 0, 60, 80], techs)
    factor = pd.Series([0.34 / 0.33, 0, 0.2 / 0.58, 0.26 / 0.35], techs)
    limit = pd.DataFrame(1.0, index=time, columns=techs).mul([35000, 3000, 8000, 2000])
    limit["Wind"] *= [0.3, 0.6, 0.4, 0.5]
    load = pd.Series([42000, 43000, 45000, 46000], time)

    def build(cyclic=False, power=1000, energy=6000, efficiency=0.9, standing_loss=0.00001, cap=None, least=False):
        m = linopy.Model()
        g = m.add_variables(lower=0, upper=limit, name="g")
        out = m.add_variables(lower=0, upper=power, coords=[time], name="out")
        into = m.add_variables(lower=0, upper=power, coords=[time], name="into")
        soc = m.add_variables(lower=0, upper=energy, coords=[time], name="soc")
        for t in time:
            change = efficiency * into.loc[t] - 1 / efficiency * out.loc[t] - soc.loc[t]
            if t > 0 or cyclic:
                change = change + (1 - standing_loss) * soc.loc[(t - 1) % 4]
            m.add_constraints(change == 0, name=f"soc{t}")
        m.add_constraints(g.sum("s") + out - into == load, name="balance")
        if cap is not None:
            m.add_constraints((g * factor).sum() <= cap, name="cap")
        m.add_objective((g * (factor if least else cost)).sum())
        status, _ = m.solve("highs", io_api="direct")
        if status != "ok":
            return {"objective": None, "emissions": None}
        generation = g.solution.sum("t").to_series()
        return {
            "objective": m.objective.value,
            "generation": generation.to_dict(),
            "emissions": float((generation * factor).sum()),
        }

    base = build()
    least = build(least=True)["objective"]
    half = build(cap=0.5 * base["emissions"])
    record(
        "market_exercise_emission_limit",
        source,
        {
            "unconstrained": base,
            "status_at_50_percent": "infeasible" if half["objective"] is None else "optimal",
            "least_emissions": least,
            "halfway": build(cap=(base["emissions"] + least) / 2),
        },
        "derived",
        "Rebuilt with linopy. The 50% limit of the exercise is infeasible.",
    )
    cyclic = {"objective": build(cyclic=True)["objective"], "empty_start": base["objective"]}
    record("market_exercise_cyclic_storage", source, cyclic, "derived", "Rebuilt with linopy.")
    variants = {
        "base": {},
        "power": {"power": 1100},
        "energy": {"energy": 6600},
        "efficiency": {"efficiency": 0.99},
        "standing_loss": {"standing_loss": 0.000009},
    }
    objective = {name: build(**options)["objective"] for name, options in variants.items()}
    record("market_exercise_storage_parameters", source, {"objective": objective}, "derived", "Rebuilt with linopy.")


# --- dispatch in networks ---------------------------------------------------------------------------------------------


def dispatch():
    source = "dsesm/09-workshop-pypsa.ipynb"
    book = Notebook(SOURCE / "09-workshop-pypsa.ipynb")

    def results(n):
        p = n.generators_t.p.loc["now"]
        co2 = n.generators.carrier.map(n.carriers.co2_emissions).fillna(0) / n.generators.efficiency
        return {
            "objective": n.objective,
            "dispatch": p.to_dict(),
            "flow": n.lines_t.p0.loc["now"].sum() if len(n.lines) else 0.0,
            "emissions": (p * co2).sum(),
            "price": n.buses_t.marginal_price.loc["now"].to_dict(),
        }

    result = {"base": results(book.run(68)["n"]), "line_400_mw": results(book.run(85)["n"])}
    n = book.run(98)["n"]
    result["emissions_90_percent"] = results(n) | {"co2_price": -n.global_constraints.mu["emission_limit"]}
    n = book.run(101)["n"]
    result["emissions_85_percent"] = n.model.termination_condition
    record("pypsa_two_countries", source, result)

    n = book.run(141)["n2"]
    generation = n.generators_t.p.sum().groupby(n.generators.carrier).sum()
    # The split between the generators without marginal cost, and between the two kinds of hydro power, is not unique.
    hydro = ["Run of River", "Storage Hydro"]
    free = n.generators.groupby("carrier").marginal_cost.max() == 0
    hydro_gwh = generation[hydro].sum() / 1000
    generation = generation[~free].drop(hydro)
    record(
        "scigrid_de",
        source,
        {
            "objective": n.objective,
            "generation_gwh": (generation / 1000).to_dict(),
            "hydro_gwh": hydro_gwh,
            "average_price": n.buses_t.marginal_price.mean().mean(),
        },
        note="The output of the generators without marginal cost is not unique and not compared. Run of river and "
        "storage hydro have the same marginal cost, so that their sum is compared.",
    )

    names = book.run()
    result = {
        key: results(names[n]) for key, n in (("line_outage", "n_t1"), ("double_wind", "n_t2"), ("nuclear", "n_t3"))
    }
    record("pypsa_two_countries_exercises", source, result, note="The solution cells of the notebook.")


def ac_dc():
    book = Notebook(SOURCE / "11-workshop-groupwork.ipynb")
    book.names["pypsa"] = pypsa
    book.execute(31)
    n = book.names["n"]
    n.optimize(solver_name="highs", log_to_console=False)
    total = n.statistics.capex().sum() + n.statistics.opex().sum()
    record(
        "ac_dc_meshed",
        "dsesm/11-workshop-groupwork.ipynb",
        {
            "objective": total,
            "generators_mw": n.generators.p_nom_opt.to_dict(),
            "lines_mw": n.lines.s_nom_opt.to_dict(),
            "links_mw": n.links.p_nom_opt.to_dict(),
        },
        "derived",
        "The notebook loads this network to test a solver; the reference run solves it with HiGHS.",
    )


# --- capacity expansion -----------------------------------------------------------------------------------------------


def expansion_results(n):
    weight = n.snapshot_weightings.generators
    energy = weight @ n.generators_t.p
    co2 = n.generators.carrier.map(n.carriers.co2_emissions).fillna(0) / n.generators.efficiency
    capacity = pd.concat([n.generators.p_nom_opt, n.storage_units.p_nom_opt]).rename(NAMES)
    return {
        "objective_bn": n.objective / 1e9,
        "capacity_gw": (capacity / 1e3).to_dict(),
        "generation_twh": (energy / 1e6).to_dict(),
        "emissions_mt": (energy * co2).sum() / 1e6,
    }


def solve(n):
    n.optimize(solver_name="highs", log_to_console=False, solver_options={"solver": "ipm"})
    assert n.model.termination_condition == "optimal", n.model.termination_condition
    return expansion_results(n)


def expansion():
    source = "dsesm/10-workshop-pypsa-cem.ipynb"
    book = Notebook(SOURCE / "10-workshop-pypsa-cem.ipynb", FIXED)
    record("expansion_gas_and_renewables", source, expansion_results(book.run(56)["n"]))
    result = {"no_limit": expansion_results(book.run(78)["n"])}
    result["0_mt"] = expansion_results(book.run(96)["n"])
    total = book.names["tsc"].sum(axis=1).sum() * 1e9 / book.names["demand"].sum()
    assert abs(total / (result["0_mt"]["objective_bn"] * 1e9 / book.names["demand"].sum()) - 1) < 1e-3
    result["cost_eur_per_mwh"] = result["0_mt"]["objective_bn"] * 1e9 / book.names["demand"].sum()
    # The loop of the last code cell, which only keeps the costs per technology.
    n = book.names["n"]
    for co2 in (150, 100, 50, 25):
        n.global_constraints.loc["CO2Limit", "constant"] = co2 * 1e6
        result[f"{co2}_mt"] = solve(n)
    record("expansion_storage_and_emission_limits", source, result)


def emission_free_network(changes=None):
    """The network of the notebook with storage units and the CO2 limit, and the table of costs."""
    book = Notebook(SOURCE / "10-workshop-pypsa-cem.ipynb", FIXED | (changes or {}))
    book.run(55)
    for cell in (74, 76, 83):
        book.execute(cell)
    return book.names["n"], book.names["costs"]


def expansion_exercises():
    source = "dsesm/10-workshop-pypsa-cem.ipynb"
    base, costs = emission_free_network()
    note = "The change was applied to the PyPSA network of the notebook."

    future, _ = emission_free_network({"year = 2030": "year = 2050"})
    record("expansion_exercise_1_costs_2050", source, solve(future), "derived", note)

    result = {}
    for key, unit in (("hydrogen", "hydrogen storage underground"), ("battery", "battery storage")):
        n = base.copy()
        n.remove("StorageUnit", unit)
        result[f"without_{key}"] = solve(n)
    record("expansion_exercise_2_one_storage", source, result, "derived", note)

    result = {}
    for key, removed in (("only_solar", ["onwind", "offwind"]), ("only_wind", ["solar"])):
        n = base.copy()
        n.remove("Generator", removed)
        result[key] = solve(n)
    record("expansion_exercise_3_one_renewable", source, result, "derived", note)

    objective = {}
    for hours in (84, 168, 336, 504, 672, 1008):
        n = base.copy()
        unit = "hydrogen storage underground"
        n.storage_units.loc[unit, "max_hours"] = hours
        n.storage_units.loc[unit, "capital_cost"] += (hours - 336) * costs.at[unit, "capital_cost"]
        objective[str(hours)] = solve(n)["objective_bn"]
    record("expansion_exercise_4_hydrogen_duration", source, {"objective_bn": objective}, "derived", note)

    n = base.copy()
    n.remove("Generator", "offwind")
    weather = great_britain()
    n.generators_t.p_max_pu["onwind"] = weather["wind"].to_numpy()
    n.generators_t.p_max_pu["solar"] = weather["solar"].to_numpy()
    record("expansion_exercise_5_other_region", source, solve(n), "derived", note)


def nuclear_exercise():
    base, costs = emission_free_network()

    def with_nuclear(capital_cost):
        n = base.copy()
        n.add(
            "Generator",
            "nuclear",
            bus="electricity",
            carrier="nuclear",
            capital_cost=capital_cost,
            marginal_cost=costs.at["nuclear", "VOM"] + costs.at["uranium", "fuel"] / costs.at["nuclear", "efficiency"],
            p_nom_extendable=True,
        )
        return n, solve(n)

    assumed = costs.at["nuclear", "capital_cost"]
    n = base.copy()
    solve(n)
    marginal = costs.at["nuclear", "VOM"] + costs.at["uranium", "fuel"] / costs.at["nuclear", "efficiency"]
    margin = (n.buses_t.marginal_price["electricity"] - marginal).clip(lower=0)
    break_even = n.snapshot_weightings.objective @ margin
    record(
        "expansion_exercise_6_nuclear",
        "dsesm/10-workshop-pypsa-cem.ipynb",
        {
            "assumed_capital_cost": assumed,
            "assumed_cost": with_nuclear(assumed)[1],
            "break_even_capital_cost": break_even,
            "nuclear_gw_below_break_even": with_nuclear(0.95 * break_even)[1]["capacity_gw"]["nuclear"],
            "nuclear_gw_above_break_even": with_nuclear(1.05 * break_even)[1]["capacity_gw"]["nuclear"],
        },
        "derived",
        "The generator was added to the PyPSA network of the notebook.",
    )


def course_network():
    book = Notebook(SOURCE / "13-workshop-interactive-visualisation.ipynb")
    book.names["pypsa"] = pypsa
    for cell in (9, 10):
        book.execute(cell)
    record(
        "expansion_course_network",
        "dsesm/13-workshop-interactive-visualisation.ipynb",
        expansion_results(book.names["n"]),
        note="The network has a storage efficiency of 0.96 per direction, the current notebook the square root of it.",
    )


# --- sector coupling --------------------------------------------------------------------------------------------------


def sector_results(n):
    links = n.links[n.links.p_nom_extendable].p_nom_opt
    capacity = pd.concat([n.generators.p_nom_opt, n.storage_units.p_nom_opt, links]).rename(NAMES)
    stores = n.stores[n.stores.e_nom_extendable].e_nom_opt
    return {
        "objective_bn": n.objective / 1e9,
        "capacity_gw": (capacity.drop("OCGT", errors="ignore") / 1e3).to_dict(),
        "storage_twh": (stores / 1e6).to_dict(),
        "link_input_twh": (n.snapshot_weightings.generators @ n.links_t.p0 / 1e6).to_dict(),
    }


def sector():
    source = "dsesm/12-workshop-pypsa-sector-coupling.ipynb"
    book = Notebook(SOURCE / "12-workshop-pypsa-sector-coupling.ipynb")
    for name, cell in (("hydrogen", 30), ("heating", 77), ("heat_storage", 87), ("electric_vehicles", 113)):
        record(f"sector_{name}", source, sector_results(book.run(cell)["n"]))


def sector_exercises():
    source = "dsesm/12-workshop-pypsa-sector-coupling.ipynb"
    book = Notebook(SOURCE / "12-workshop-pypsa-sector-coupling.ipynb", {"n.optimize(": "(lambda **options: None)("})
    # The complete network without the solutions of the intermediate stages.
    for number, cell in enumerate(book.cells[:110]):
        if not any(result in "".join(cell["source"]) for result in ("n.objective", "n.statistics", "n.stores_t")):
            book.execute(number)
    base = book.names["n"]
    note = "The change was applied to the PyPSA network of the notebook."

    def run(n):
        n.optimize(solver_name="highs", log_to_console=False, solver_options={"solver": "ipm"})
        assert n.model.termination_condition == "optimal", n.model.termination_condition
        return sector_results(n)

    n = base.copy()
    n.stores.loc["hydrogen storage", "capital_cost"] *= 10
    record("sector_exercise_1_hydrogen_store_cost", source, run(n), "derived", note)

    def ground(capital_cost):
        n = base.copy()
        n.add(
            "Link",
            "ground heat pump",
            bus0="electricity",
            bus1="heat",
            efficiency=3.5,
            capital_cost=capital_cost,
            p_nom_extendable=True,
        )
        return run(n)

    air = base.links.at["heat pump", "capital_cost"]
    n = base.copy()
    run(n)
    price = n.buses_t.marginal_price
    break_even = n.snapshot_weightings.objective @ (3.5 * price["heat"] - price["electricity"]).clip(lower=0)
    record(
        "sector_exercise_2_ground_heat_pump",
        source,
        {
            "double_cost": ground(2 * air),
            "break_even_capital_cost": break_even,
            "break_even_relative_to_air_heat_pump": break_even / air,
            "gw_below_break_even": ground(0.95 * break_even)["capacity_gw"]["ground heat pump"],
            "gw_above_break_even": ground(1.05 * break_even)["capacity_gw"]["ground heat pump"],
        },
        "derived",
        note,
    )

    result = {}
    for limit in (10, 0):
        n = base.copy()
        n.stores.loc["gas storage", "e_initial"] = limit * 1e6
        result[f"{limit}_twh"] = run(n)
    record("sector_exercise_3_gas_limit", source, result, "derived", note)


GROUPS = {
    f.__name__: f
    for f in (
        markets,
        market_exercises,
        dispatch,
        ac_dc,
        course_network,
        expansion,
        expansion_exercises,
        nuclear_exercise,
        sector,
        sector_exercises,
    )
}

if __name__ == "__main__":
    for group in sys.argv[2:] or GROUPS:
        print("==", group, flush=True)
        GROUPS[group]()
