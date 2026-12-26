"""Synthetic methane limited to 10 TWh and to zero (12-workshop-pypsa-sector-coupling.ipynb, task 3)."""

from _sector import Sector


def solve() -> dict:
    return {f"{limit}_twh": Sector(gas_twh=limit).run() for limit in (10, 0)}


if __name__ == "__main__":
    print(solve())
