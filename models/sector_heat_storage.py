"""Heat storage with standing losses (12-workshop-pypsa-sector-coupling.ipynb, Long-duration Heat Storage)."""

from _sector import Sector


def solve() -> dict:
    return Sector(vehicles=False).run()


if __name__ == "__main__":
    print(solve())
