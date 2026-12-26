"""Time series, cost assumptions and the stored network of the workshops.

None of these files has a licence that allows to redistribute it here, see the section Data of the README. They are
downloaded on first use from the addresses used by the course, checked against a hash and kept in data/cache.
"""

import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path

import h5py
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
HOURS = 4  # length of a time step
TUBCLOUD = "https://tubcloud.tu-berlin.de/s"
TECHNOLOGY_DATA = (
    "https://raw.githubusercontent.com/PyPSA/technology-data/b888a8cc67445e8c183d0e97531790da573c6e71/outputs"
)
KIT_COURSE = (
    "https://raw.githubusercontent.com/pitmonticone/EnergySystemModelling/204a4f214b9dcb35b2c71ff84b63e29ed353d5ff"
)
FILES = {
    "time_series.csv": (
        f"{TUBCLOUD}/pKttFadrbTKSJKF/download/time-series-lecture-2.csv",
        "3ba2e4c10640662185539716fc1de596b3d636c46df33f3471f9592adf446610",
    ),
    "heat_load.csv": (
        f"{TUBCLOUD}/mSkHERH8fJCKNXx/download/heat-load-example.csv",
        "466d7a59a3e73cdd925e18d2bae74df2397579850047e3f2abc7c9f82133dbd8",
    ),
    "ev_demand.csv": (
        f"{TUBCLOUD}/9r5bMSbzzQiqG7H/download/electric-vehicle-profile-example.csv",
        "41016850b26353a363ecec3bf35ec7f173c000ec358bba51573eca924ae554c2",
    ),
    "ev_availability.csv": (
        f"{TUBCLOUD}/E3PBWPfYaWwCq7a/download/electric-vehicle-availability-example.csv",
        "d555e3fd0ab4f12320d361d59d65aa88241e9e6973a501172a2ae8da63b4a23d",
    ),
    "temperature.csv": (
        f"{TUBCLOUD}/S4jRAQMP5Te96jW/download/ninja_weather_country_DE_merra-2_population_weighted.csv",
        "3c7e975fd83c28207c3e27d86c765af67d37dd8e15b0ceed53f914ffaf603f72",
    ),
    "network_cem.nc": (
        f"{TUBCLOUD}/kpWaraGc9LeaxLK/download/network-cem.nc",
        "2def8f19049e5ae995f788ebefa7c4ba45ab6b3d331dc836693d49ea2508c03a",
    ),
    "costs_2030.csv": (
        f"{TECHNOLOGY_DATA}/costs_2030.csv",
        "676e7e2a79ae2e0bc142449ea674d26a806c1d8b723582dcde9f9db1b40063d6",
    ),
    "costs_2050.csv": (
        f"{TECHNOLOGY_DATA}/costs_2050.csv",
        "ba5748f42635641dd4d66ce576540bef03f5307a1a22187ae7a38a56b69642c0",
    ),
    "great_britain.csv": (
        f"{KIT_COURSE}/Tutorials/01-tutorial-04.06.2020/notebooks/data/gb_data.csv",
        "4cb6ca766dcc2408c6950dde7b8368db6559f8f6d682c83f104baa427dad69d2",
    ),
}
TECHNOLOGIES = ["OCGT", "battery inverter", "battery storage", "electrolysis", "fuel cell", "gas"]
TECHNOLOGIES += ["hydrogen storage underground", "nuclear", "offwind", "onwind", "solar", "uranium"]


def fetch(name: str) -> Path:
    url, digest = FILES[name]
    path = DATA / "cache" / name
    if not path.exists():
        with urllib.request.urlopen(url, timeout=120) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != digest:
            raise RuntimeError(f"{url} has changed since the reference values were recorded")
        path.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            file.write(content)
        os.replace(file.name, path)  # atomic, because several tests may download at the same time
    return path


def germany() -> pd.DataFrame:
    """Load (MW) and capacity factors of every fourth hour of 2015."""
    series = pd.read_csv(fetch("time_series.csv"), index_col=0, parse_dates=True)
    series["load"] *= 1000
    return series.resample(f"{HOURS}h").first()[["load", "onwind", "offwind", "solar"]]


def series(name: str) -> pd.Series:
    """A series that is already given for every fourth hour of 2015."""
    return pd.read_csv(fetch(f"{name}.csv"), index_col=0, parse_dates=True).iloc[:, 0]


def temperature() -> pd.Series:
    """Population-weighted temperature of Germany in every fourth hour of 2015."""
    table = pd.read_csv(fetch("temperature.csv"), skiprows=2, index_col="time", usecols=["time", "temperature"])
    return table.loc["2015-01-01 00:00:00":"2015-12-31 23:00:00", "temperature"].iloc[::HOURS]


def great_britain() -> pd.DataFrame:
    """Wind and solar capacity factors of Great Britain in every fourth hour of 2013."""
    table = pd.read_csv(fetch("great_britain.csv"), index_col="time")
    return table.loc["2013-01-01 00:00:00":"2013-12-31 23:00:00", ["wind", "solar"]].iloc[::HOURS]


def stored_network() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generators and storage units of the network that the course provides as a file."""
    columns = {
        "generators": ["capital_cost", "marginal_cost", "efficiency", "carrier"],
        "storage_units": ["capital_cost", "max_hours", "efficiency_store", "efficiency_dispatch"],
    }
    with h5py.File(fetch("network_cem.nc")) as file:

        def table(component, names):
            index = file[f"{component}_i"].asstr()[:]
            text = {"carrier"}
            read = {x: file[f"{component}_{x}"] for x in names}
            return pd.DataFrame({x: v.asstr()[:] if x in text else v[:] for x, v in read.items()}, index=index)

        generators, storage = (table(component, names) for component, names in columns.items())
        carriers = table("carriers", ["co2_emissions"])["co2_emissions"]
    generators["co2_emissions"] = generators.pop("carrier").map(carriers)
    return generators, storage


def annuity(rate: float, years: float) -> float:
    return rate / (1 - (1 + rate) ** -years)


def costs(year: int = 2030) -> pd.DataFrame:
    """Costs per MW or MWh from technology-data, processed as in the notebook."""
    table = pd.read_csv(fetch(f"costs_{year}.csv"), index_col=[0, 1]).loc[TECHNOLOGIES]
    table.loc[table.unit.str.contains("/kW"), "value"] *= 1e3
    table = table.value.unstack()
    defaults = {"FOM": 0, "VOM": 0, "efficiency": 1, "fuel": 0, "investment": 0, "lifetime": 25, "CO2 intensity": 0}
    table = table.fillna(defaults)
    table.loc["OCGT", ["fuel", "CO2 intensity"]] = table.loc["gas", ["fuel", "CO2 intensity"]]
    if "uranium" in table.index:
        table.loc["nuclear", "fuel"] = table.at["uranium", "fuel"]
    table["marginal_cost"] = table["VOM"] + table["fuel"] / table["efficiency"]
    table["capital_cost"] = (annuity(0.07, table["lifetime"]) + table["FOM"] / 100) * table["investment"]
    return table
