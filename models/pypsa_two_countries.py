"""Two countries with 500 and 400 MW of transmission and an emission limit (09-workshop-pypsa.ipynb)."""

from _two_countries import TwoCountries


def solve() -> dict:
    network = TwoCountries()
    result = {"base": network.run()}

    network.line[...] = 400
    result["line_400_mw"] = network.run()
    emissions = result["line_400_mw"]["emissions"]

    network.emission_limit[...] = 0.9 * emissions
    result["emissions_90_percent"] = network.run()
    result["emissions_90_percent"]["co2_price"] = -network.co2_limit.toDense("marginal").item()

    network.emission_limit[...] = 0.85 * emissions
    result["emissions_85_percent"] = network.status()
    return result


if __name__ == "__main__":
    print(solve())
