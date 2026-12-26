"""Line outage, twice the wind capacity and a new nuclear plant (09-workshop-pypsa.ipynb, tasks 1 to 3)."""

from _two_countries import TwoCountries


def solve() -> dict:
    return {
        "line_outage": TwoCountries(line=0).run(),
        "double_wind": TwoCountries(line=400, wind_factor=2).run(),
        "nuclear": TwoCountries(line=400, nuclear=True).run(),
    }


if __name__ == "__main__":
    print(solve())
