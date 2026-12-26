"""One bidding zone over four periods with varying wind and load (08-workshop-pyomo.ipynb, 14-workshop-linopy.ipynb)."""

from _storage_market import CAPACITY, Market


def solve() -> dict:
    market = Market(storage=False)
    result = market.run()
    level = market.g.toDict()
    result["dispatch"] = {s: [level.get((s, str(t)), 0.0) for t in range(1, 5)] for s in CAPACITY}
    result["price"] = market.energy_balance.toDense("marginal").tolist()
    return result


if __name__ == "__main__":
    print(solve())
