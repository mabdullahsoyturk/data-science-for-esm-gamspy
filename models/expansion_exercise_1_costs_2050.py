"""The emission-free system with cost assumptions for 2050 (10-workshop-pypsa-cem.ipynb, task 1)."""

from _expansion import Expansion, technology_data


def solve() -> dict:
    system = Expansion(*technology_data(2050))
    system.co2_limit[...] = 0
    return system.run()


if __name__ == "__main__":
    print(solve())
