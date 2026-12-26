"""Cost as a function of the storage parameters (exercise 3 of 08-workshop-pyomo.ipynb and 14-workshop-linopy.ipynb).

Each parameter is improved by 10% on its own; for the efficiency this means 0.99, for the standing loss a 10% cut.
"""

from _storage_market import Market

VARIANTS = {
    "base": {},
    "power": {"power": 1100},
    "energy": {"energy": 6600},
    "efficiency": {"efficiency": 0.99},
    "standing_loss": {"standing_loss": 0.000009},
}


def solve() -> dict:
    return {"objective": {name: Market(**options).run()["objective"] for name, options in VARIANTS.items()}}


if __name__ == "__main__":
    print(solve())
