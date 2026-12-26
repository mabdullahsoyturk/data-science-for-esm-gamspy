"""Four periods with a storage unit that starts empty (08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb)."""

from _storage_market import Market


def solve() -> dict:
    market = Market()
    result = market.run()
    result["discharge"] = market.discharge.toDense().tolist()
    result["charge"] = market.charge.toDense().tolist()
    result["state_of_charge"] = market.soc.toDense().tolist()
    return result


if __name__ == "__main__":
    print(solve())
