"""The emission-free system with only solar or only wind (10-workshop-pypsa-cem.ipynb, task 3)."""

from _expansion import Expansion, technology_data


def solve() -> dict:
    generators, storage = technology_data()
    result = {}
    for name, removed in (("only_solar", ["onwind", "offwind"]), ("only_wind", ["solar"])):
        system = Expansion(generators.drop(removed), storage)
        system.co2_limit[...] = 0
        result[name] = system.run()
    return result


if __name__ == "__main__":
    print(solve())
