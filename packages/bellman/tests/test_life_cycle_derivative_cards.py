"""The cards of the stages of the life-cycle trellis: the authored partial
derivatives are read at the law's image, and the distributions of the shocks
keep their formal and supplied ages."""

from pathlib import Path

import pytest
from application_files import LIFE_CYCLE_CONSUMPTION_FILE
from skips import require_package

from bellman.trellis import assemble_trellis

_RECIPE = Path(__file__).resolve().parents[3] / "applications" / "life-cycle" / "declaration"


@pytest.fixture(scope="module")
def stages():
    """The stages of `periods[1]` of the assembled life-cycle trellis, which
    the tests read and do not change."""
    return assemble_trellis(_RECIPE, "spec.yml")["periods"][1]["stages"]


def test_derivative_rules_apply_the_partial_at_the_forward_coordinates(
    stages, read_only_stage_from_file
):
    declared = read_only_stage_from_file(LIFE_CYCLE_CONSUMPTION_FILE)
    for builders in (declared.builder, stages["consumption"].builder):
        arrival = builders["dcsn", "arvl"]
        for piece in (arrival, arrival.primitives["Evaluation"]):
            card = str(piece.math)
            assert "(z_c, m) = 𝑔≺(z_3, a_3, age_next≻)" in card
            assert "D_{a_3}𝑉≺(z_3, a_3) = R · D_{m}𝑉∼(z_c, m)" in card

    draw = str(stages["draw"].builder["dcsn", "arvl"].math)
    assert "D_{a_2}𝑉≺(z_2, a_2) = E_{z}[D_{a_d}𝑉∼(𝑔≺(z_2, a_2, z))]" in draw
    mortality = str(stages["mortality"].builder["cntn", "dcsn"].math)
    assert "E_{s}[(D_{a_2}𝑉≻(𝑔_survive≻(z_m, a_m)), b · (a_m + ξ)^(−ρ))[s]]" in mortality


@pytest.mark.parametrize(
    ("name", "coordinate", "indices"),
    [
        # the law of motion of the consumption stage gives two plain names
        pytest.param("consumption", "a_3", (None, None), id="consumption"),
        # both coordinates come from a single draw of the joint transition
        pytest.param("draw", "a_2", ((0,), (1,)), id="draw"),
    ],
)
def test_symbolic_partial_is_evaluated_on_the_coordinates_of_the_law_image(
    stages, name, coordinate, indices
):
    sympy = require_package("sympy", extra="symbolic")
    rule = stages[name].arvl["V"].d[coordinate].math.sympy
    (partial,) = rule.rhs.atoms(sympy.Subs)
    (axis,) = partial.variables
    (a_next,) = partial.point
    z_next, _ = partial.expr.expr.args
    z, a = sympy.symbols("z a")
    value = sympy.Function("V_sim")

    assert rule.lhs.doit() == rule.lhs
    assert partial.expr == sympy.Derivative(value(z_next, axis), axis)
    assert partial.subs(value, sympy.Lambda((z, a), z * a**2)).doit() == 2 * z_next * a_next
    assert partial.subs(value, sympy.Lambda((z, a), z)).doit() == 0
    # the formal coordinate of the partial and the coordinate of the law
    # image differ in scope, even where both are named m
    assert axis != a_next
    coordinates = (z_next, a_next)
    assert tuple(getattr(c, "indices", None) for c in coordinates) == indices
    assert len({getattr(c, "base", None) for c in coordinates}) == 1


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


@pytest.mark.parametrize(
    ("stage_name", "edge", "binding", "carrier", "application"),
    (
        (
            "draw",
            ("arvl", "dcsn"),
            "(_age, z_2) ↦ MarkovChain(Π[_age], Z, z_2)",
            "Ages × Z → probability measure on Z",
            "P_{z|z_2}(age≻, z_2)",
        ),
        (
            "mortality",
            ("dcsn", "cntn"),
            "_age ↦ Categorical(ψ[_age], 1 − ψ[_age])",
            "Ages → probability measure on {survive, die}",
            "P_s(age≻)",
        ),
    ),
    ids=("draw", "mortality"),
)
def test_probability_law_binds_formal_age_and_reads_supplied_age(
    stages, stage_name, edge, binding, carrier, application
):
    stage = stages[stage_name]
    (definition,) = (d for d in stage.definitions.values() if d.kind == "distribution")
    law = stage.definitions[definition.identity].math
    assert binding in str(law)
    assert str(law.denoted[0].mathematical_type) == carrier
    (subject,) = definition.identity.subjects
    builder = stage.builder[edge]
    extension = builder.primitives[f"ShockDraw:{subject}"]
    for piece in (builder, extension):
        assert application in " ".join(str(piece.math).split())
