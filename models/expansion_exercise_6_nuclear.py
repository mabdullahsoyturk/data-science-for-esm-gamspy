"""How cheap nuclear power must be to enter the emission-free system (10-workshop-pypsa-cem.ipynb, task 6).

With the cost assumptions of the workshop it is already part of the optimal mix. The prices of the system without
nuclear power show how much a plant would earn, which is the highest capital cost at which it is chosen. This is
confirmed with costs 5% below and 5% above that value.
"""

from _data import costs
from _expansion import Expansion, technology_data


def solve() -> dict:
    generators, storage = technology_data()
    nuclear = costs().loc["nuclear"]
    generators.loc["nuclear"] = [nuclear["capital_cost"], nuclear["marginal_cost"], 0.0]
    system = Expansion(generators, storage)
    system.co2_limit[...] = 0
    result = {"assumed_capital_cost": nuclear["capital_cost"], "assumed_cost": system.run()}

    without = Expansion(generators.drop("nuclear"), storage)
    without.co2_limit[...] = 0
    without.run()
    break_even = without.operating_profit(nuclear["marginal_cost"])
    result["break_even_capital_cost"] = break_even
    for name, factor in (("below", 0.95), ("above", 1.05)):
        system.capital["nuclear"] = factor * break_even
        result[f"nuclear_gw_{name}_break_even"] = system.run()["capacity_gw"]["nuclear"]
    return result


if __name__ == "__main__":
    print(solve())
