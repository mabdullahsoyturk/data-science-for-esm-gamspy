"""The storage ends at its initial state of charge (exercise 2 of 08-workshop-pyomo.ipynb, 14-workshop-linopy.ipynb)."""

from _storage_market import Market


def solve() -> dict:
    return {"objective": Market(cyclic=True).run()["objective"], "empty_start": Market().run()["objective"]}


if __name__ == "__main__":
    print(solve())
