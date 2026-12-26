"""Heat pumps, resistive heaters and combined heat and power (12-workshop-pypsa-sector-coupling.ipynb, Heating)."""

from _sector import Sector


def solve() -> dict:
    return Sector(heat_storage=False, vehicles=False).run()


if __name__ == "__main__":
    print(solve())
