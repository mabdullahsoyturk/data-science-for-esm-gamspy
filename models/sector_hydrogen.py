"""Hydrogen storage, electrolysis and a hydrogen demand (12-workshop-pypsa-sector-coupling.ipynb, Hydrogen)."""

from _sector import Sector


def solve() -> dict:
    return Sector(heating=False, heat_storage=False, vehicles=False).run()


if __name__ == "__main__":
    print(solve())
