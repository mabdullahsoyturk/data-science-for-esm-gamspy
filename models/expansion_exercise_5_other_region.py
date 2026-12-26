"""The emission-free system with weather from another region (10-workshop-pypsa-cem.ipynb, task 5).

The task takes capacity factors from model.energy, which computes them on request. Here they are the wind and solar
series of Great Britain in 2013 from Tom Brown's course "Energy System Modelling"; the load is still the German one.
"""

from _data import germany, great_britain
from _expansion import Expansion, technology_data


def solve() -> dict:
    weather = great_britain()
    series = germany()
    series["onwind"] = weather["wind"].to_numpy()
    series["solar"] = weather["solar"].to_numpy()
    generators, storage = technology_data()
    system = Expansion(generators.drop("offwind"), storage, series)
    system.co2_limit[...] = 0
    return system.run()


if __name__ == "__main__":
    print(solve())
