"""The small covering problem repeated over ten time steps (14-workshop-linopy.ipynb, "Use Coordinates")."""

import gamspy as gp


def solve() -> dict:
    m = gp.Container()
    t = gp.Set(m, "t", records=range(10))
    x = gp.Variable(m, "x", type="positive", domain=t)
    y = gp.Variable(m, "y", type="positive", domain=t)

    con1 = gp.Equation(m, "con1", domain=t)
    con1[t] = 3 * x[t] + 7 * y[t] >= 10 * t.val
    con2 = gp.Equation(m, "con2", domain=t)
    con2[t] = 5 * x[t] + 2 * y[t] >= 3 * t.val

    lp = gp.Model(m, "time_lp", equations=[con1, con2], sense="MIN", objective=gp.Sum(t, x[t] + 2 * y[t]))
    lp.solve()
    assert lp.status == gp.ModelStatus.OptimalGlobal, lp.status
    return {
        "objective": lp.objective_value,
        "x": x.toDense().tolist(),
        "y": y.toDense().tolist(),
    }


if __name__ == "__main__":
    print(solve())
