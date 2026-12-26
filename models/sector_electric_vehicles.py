"""Electricity, hydrogen, heating and flexible electric vehicles (12-workshop-pypsa-sector-coupling.ipynb)."""

from _sector import Sector


def solve() -> dict:
    return Sector().run()


if __name__ == "__main__":
    print(solve())
