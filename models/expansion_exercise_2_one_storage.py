"""The emission-free system without hydrogen or without batteries (10-workshop-pypsa-cem.ipynb, task 2)."""

from _expansion import Expansion, technology_data


def solve() -> dict:
    generators, storage = technology_data()
    result = {}
    for removed in ("hydrogen", "battery"):
        system = Expansion(generators, storage.drop(removed))
        system.co2_limit[...] = 0
        result[f"without_{removed}"] = system.run()
    return result


if __name__ == "__main__":
    print(solve())
