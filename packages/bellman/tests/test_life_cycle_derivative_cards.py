"""Authored partial derivatives are read at the law's image."""

from pathlib import Path

import pytest

from bellman.stage import elaborate_stage, load_stage
from bellman.trellis import assemble_trellis

_RECIPE = Path(__file__).resolve().parents[3] / "applications" / "life-cycle" / "declaration"


@pytest.fixture(scope="module")
def stages():
    """The stages of the second period of the assembled life-cycle trellis,
    which the tests read and do not change."""
    return assemble_trellis(_RECIPE, "spec.yml")["periods"][1]["stages"]


def test_derivative_rules_apply_the_partial_at_the_forward_coordinates(stages):
    declared = elaborate_stage(load_stage(_RECIPE / "stages/consumption/consumption.bl"))
    for version in (declared.builder, stages["consumption"].builder):
        arrival = version["dcsn", "arvl"]
        for piece in (arrival, arrival.primitives["Evaluation"]):
            card = str(piece.math)
            assert "(z_c, m) = 𝑔≺(z_3, a_3, age_next≻)" in card
            assert "D_{a_3}𝑉≺(z_3, a_3) = R · D_{m}𝑉∼(z_c, m)" in card

    draw = str(stages["draw"].builder["dcsn", "arvl"].math)
    assert "D_{a_2}𝑉≺(z_2, a_2) = E_{z}[D_{a_d}𝑉∼(𝑔≺(z_2, a_2, z))]" in draw
    mortality = str(stages["mortality"].builder["cntn", "dcsn"].math)
    assert "E_{s}[(D_{a_2}𝑉≻(𝑔_survive≻(z_m, a_m)), b · (a_m + ξ)^(−ρ))[s]]" in mortality


def test_symbolic_partial_is_evaluated_on_the_coordinates_of_the_law_image(stages):
    import sympy as sp

    for name, coordinate in (("consumption", "a_3"), ("draw", "a_2")):
        rule = stages[name].arvl["V"].d[coordinate].math.sympy
        (partial,) = rule.rhs.atoms(sp.Subs)
        (axis,) = partial.variables
        (a_next,) = partial.point
        z_next, _ = partial.expr.expr.args
        z, a = sp.symbols("z a")
        value = sp.Function("V_sim")

        assert rule.lhs.doit() == rule.lhs
        assert partial.expr == sp.Derivative(value(z_next, axis), axis)
        assert partial.subs(value, sp.Lambda((z, a), z * a**2)).doit() == 2 * z_next * a_next
        assert partial.subs(value, sp.Lambda((z, a), z)).doit() == 0

        if name == "consumption":
            # The formal coordinate m and the law output m differ in scope.
            assert axis != a_next
        else:
            # Both coordinates come from a single draw of the joint transition.
            assert z_next.base == a_next.base and z_next.indices == (0,) and a_next.indices == (1,)


def test_arrival_derivative_accepts_the_marginal_value_at_each_law_image(stages):
    stage = stages["consumption"]
    record = stage.builder["dcsn", "arvl"].kernels()
    law, marginal = record["Pullback"], record["marginal_arrival:Derivative:1"]
    (gross_return,) = marginal.parameter_values
    results = []
    for age in (2, 5):
        values = {"z_3": 2, "a_3": 1.5, "age_next≻": age}
        z_c, m = law.func(*(values[name] for name in law.arguments))
        # The decision value z_c · m² supplies the partial derivative in m.
        values.update({"V∼": z_c * m**2, "age∼": age, "D_{m}V∼": 2 * z_c * m})
        result = marginal.func(*(values[name] for name in marginal.arguments))
        assert result == pytest.approx(gross_return * 2 * z_c * m)
        results.append(result)
    assert results[0] != results[1]
