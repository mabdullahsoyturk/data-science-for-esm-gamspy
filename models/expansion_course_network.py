"""The stored emission-free network of the course (13-workshop-interactive-visualisation.ipynb).

The network was saved with older cost assumptions than those of 10-workshop-pypsa-cem.ipynb. It is also the
starting point of 12-workshop-pypsa-sector-coupling.ipynb.
"""

from _data import stored_network
from _expansion import Expansion


def solve() -> dict:
    generators, storage = stored_network()
    generators["co2"] = generators["co2_emissions"] / generators["efficiency"]
    storage.index = ["battery", "hydrogen"]
    storage = storage.rename(columns={"efficiency_store": "efficiency_in", "efficiency_dispatch": "efficiency_out"})
    system = Expansion(generators, storage)
    system.co2_limit[...] = 0
    return system.run()


if __name__ == "__main__":
    print(solve())
