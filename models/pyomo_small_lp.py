"""Two variables, three constraints and their shadow prices (08-workshop-pyomo.ipynb, "Basic Components")."""

import gamspy as gp


def solve() -> dict:
    m = gp.Container()
    x = gp.Variable(m, "x", type="positive")
    y = gp.Variable(m, "y", type="positive")

    c1 = gp.Equation(m, "c1", definition=x <= 4)
    c2 = gp.Equation(m, "c2", definition=2 * x + y <= 10)
    c3 = gp.Equation(m, "c3", definition=x + y <= 10)

    lp = gp.Model(m, "small_lp", equations=[c1, c2, c3], sense="MAX", objective=4 * x + 3 * y)
    lp.solve()
    assert lp.status == gp.ModelStatus.OptimalGlobal, lp.status
    # At the optimum (0, 10) the constraints c2, c3 and x >= 0 are all active, so the shadow prices are not unique.
    return {
        "objective": lp.objective_value,
        "x": x.toValue(),
        "y": y.toValue(),
        "shadow_prices": {
            "c1": c1.toDense("marginal").item(),
            "c2 + c3": (c2.toDense("marginal") + c3.toDense("marginal")).item(),
        },
    }


if __name__ == "__main__":
    print(solve())
