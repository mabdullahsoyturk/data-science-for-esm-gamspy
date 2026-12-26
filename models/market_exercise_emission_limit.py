"""Emission limit in the storage example (exercise 1 of 08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb).

The exercise asks for 50% of the emissions of the unconstrained optimum. This is infeasible because coal is needed
to meet the load, so the lowest possible emissions and the optimum halfway to that limit are computed as well.
"""

import gamspy as gp
from _storage_market import Market


def solve() -> dict:
    market = Market()
    unconstrained = market.run()

    market.emission_limit[...] = 0.5 * unconstrained["emissions"]
    market.model.solve()
    half = "infeasible" if market.model.status != gp.ModelStatus.OptimalGlobal else "optimal"

    market.emission_limit[...] = float("inf")
    least = gp.Model(
        market.container, "least_emissions", equations=market.equations, sense="MIN", objective=market.emissions
    )
    least.solve()
    assert least.status == gp.ModelStatus.OptimalGlobal, least.status

    market.emission_limit[...] = (unconstrained["emissions"] + least.objective_value) / 2
    halfway = market.run()
    return {
        "unconstrained": unconstrained,
        "status_at_50_percent": half,
        "least_emissions": least.objective_value,
        "halfway": halfway,
    }


if __name__ == "__main__":
    print(solve())
