"""Least-cost mix of wind, solar and gas turbines for Germany (10-workshop-pypsa-cem.ipynb, "Model Run")."""

from _expansion import Expansion, technology_data


def solve() -> dict:
    generators, _ = technology_data()
    return Expansion(generators).run()


if __name__ == "__main__":
    print(solve())
