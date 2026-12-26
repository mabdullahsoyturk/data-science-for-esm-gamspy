"""Two variables and two covering constraints (14-workshop-linopy.ipynb, "Solve a Basic Model")."""

import gamspy as gp


def solve() -> dict:
    m = gp.Container()
    x = gp.Variable(m, "x", type="positive")
    y = gp.Variable(m, "y", type="positive")

    con0 = gp.Equation(m, "con0", definition=3 * x + 7 * y >= 10)
    con1 = gp.Equation(m, "con1", definition=5 * x + 2 * y >= 3)

    lp = gp.Model(m, "small_lp", equations=[con0, con1], sense="MIN", objective=x + 2 * y)
    lp.solve()
    assert lp.status == gp.ModelStatus.OptimalGlobal, lp.status
    return {
        "objective": lp.objective_value,
        "x": x.toValue(),
        "y": y.toValue(),
        "shadow_prices": {"con0": con0.toDense("marginal").item(), "con1": con1.toDense("marginal").item()},
    }


if __name__ == "__main__":
    print(solve())
