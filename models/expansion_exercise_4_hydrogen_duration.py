"""Energy to power ratio of the hydrogen storage (10-workshop-pypsa-cem.ipynb, task 4)."""

from _data import costs
from _expansion import Expansion, hydrogen_cost, technology_data

DURATIONS = (84, 168, 336, 504, 672, 1008)  # hours


def solve() -> dict:
    system = Expansion(*technology_data())
    system.co2_limit[...] = 0
    table = costs()
    objective = {}
    for hours in DURATIONS:
        system.max_hours["hydrogen"] = hours
        system.s_capital["hydrogen"] = hydrogen_cost(table, hours)
        objective[str(hours)] = system.run()["objective_bn"]
    return {"objective_bn": objective, "best_duration": int(min(objective, key=objective.get))}


if __name__ == "__main__":
    print(solve())
