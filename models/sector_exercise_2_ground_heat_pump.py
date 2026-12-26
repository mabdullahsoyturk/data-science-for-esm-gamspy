"""A ground-sourced heat pump with a constant COP of 3.5 (12-workshop-pypsa-sector-coupling.ipynb, task 2).

It costs twice as much as the air-sourced heat pump and is built nevertheless. The prices of the system without it
show how much one would earn, which is the highest capital cost at which it is part of the optimal mix. This is
confirmed with costs 5% below and 5% above that value.
"""

from _sector import Sector

COP = 3.5


def solve() -> dict:
    without = Sector()
    without.run()
    price = without.balance.records.pivot(index="t", columns="i", values="marginal")  # EUR/MW per time step
    break_even = float((COP * price["heat"] - price["electricity"]).clip(lower=0).sum())

    system = Sector(ground_heat_pump=True)
    double = system.n_capital.toDict()["ground heat pump"]
    result = {
        "double_cost": system.run(),
        "break_even_capital_cost": break_even,
        "break_even_relative_to_air_heat_pump": 2 * break_even / double,
    }
    for name, factor in (("below", 0.95), ("above", 1.05)):
        system.n_capital["ground heat pump"] = factor * break_even
        result[f"gw_{name}_break_even"] = system.run()["capacity_gw"]["ground heat pump"]
    return result


if __name__ == "__main__":
    print(solve())
