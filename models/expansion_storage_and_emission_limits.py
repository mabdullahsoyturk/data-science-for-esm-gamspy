"""Batteries and hydrogen storage under CO2 limits from none to zero (10-workshop-pypsa-cem.ipynb)."""

from _expansion import Expansion, technology_data


def solve() -> dict:
    system = Expansion(*technology_data())
    result = {"no_limit": system.run()}
    for limit in (150, 100, 50, 25, 0):
        system.co2_limit[...] = limit * 1e6
        result[f"{limit}_mt"] = system.run()
    result["cost_eur_per_mwh"] = result["0_mt"]["objective_bn"] * 1e9 / system.demand
    return result


if __name__ == "__main__":
    print(solve())
