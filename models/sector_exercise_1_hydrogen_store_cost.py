"""Hydrogen storage at ten times the cost (12-workshop-pypsa-sector-coupling.ipynb, task 1)."""

from _sector import Sector


def solve() -> dict:
    return Sector(hydrogen_store_factor=10).run()


if __name__ == "__main__":
    print(solve())
