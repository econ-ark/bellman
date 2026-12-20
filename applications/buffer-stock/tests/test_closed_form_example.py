"""The closed-form example of `notebooks/closed_form_example.py` on the
buffer-stock stage: the addresses of the ten variables with a perch, the records of
their items, the reads before and after supply, and the supplied functions,
derivatives, paths and matrix against the compiled lines of the stage file
and of its methods file. The notebook beside the example,
`notebooks/semantic-stage-architecture.ipynb`, shows each comparison, and
these tests make its claims."""

import sys
from copy import copy
from pathlib import Path

import numpy as np
import pytest

from bellman.refusals import ConstructionError
from bellman.stage import TransitionMatrix, elaborate_stage, load_stage

APPLICATION = Path(__file__).resolve().parents[1]
# the folder of the stage, which the package keeps with its tests
DECLARATION = (
    APPLICATION.parents[1] / "packages/bellman/tests/fixtures/buffer-stock/declaration"
)
sys.path.insert(0, str(APPLICATION / "notebooks"))

import closed_form_example as example  # noqa: E402

RUN = {"run": "buffer-stock finite continuation"}


@pytest.fixture(scope="module")
def specified():
    """The buffer-stock stage with its calibration and its methods file bound,
    and no setting, since the model's files declare none."""
    stage = elaborate_stage(load_stage(str(DECLARATION / "stages/buffer_stock/buffer_stock.bl")))
    stage = stage.bind(DECLARATION / "calibration/buffer_stock.yml")
    stage = stage.bind(DECLARATION / "stages/buffer_stock/methods.bl")
    return stage.bind({"settings": {}})


@pytest.fixture(scope="module")
def supplied(specified):
    """A copy of the specified stage holding the example's objects, as the
    notebook supplies them."""
    matrix = TransitionMatrix(
        matrix=example.masses,
        source_grid=example.resources_grid,
        target_grid=example.savings_grid,
        source_fields=("m",),
        target_fields=("a",),
        allocation="linear split between the two neighboring grid points",
        orientation="rows",
        measure="probability",
    )
    stage = copy(specified)
    objects = example.supplied_objects(stage) | {stage.builder["dcsn_to_cntn"]: matrix}
    return stage.supply(objects, record=RUN)


def test_the_ten_addresses_reach_the_variables_of_the_stage_that_have_a_perch(specified):
    reached = {str(example.at(specified, variable).identity) for variable in example.ADDRESSES}
    shocks = {"buffer_stock:shck:ψ", "buffer_stock:shck:ξ"}
    assert reached == {str(identity) for identity in specified.variables()} - shocks


@pytest.mark.parametrize(
    "variable, items",
    [
        pytest.param(("arvl", "k"), ("var", "dist"), id="a state"),
        pytest.param(("dcsn", "c"), ("var", "func", "args"), id="the control"),
        pytest.param(("cntn", "V"), ("var", "func", "args", "d"), id="a value"),
        pytest.param(("cntn", "h_min"), ("var", "func", "args"), id="a constant"),
    ],
)
def test_a_quantity_lists_the_items_of_its_role(specified, variable, items):
    assert tuple(example.at(specified, variable).list()) == items


def test_the_sympy_form_of_the_continuation_value_is_its_function_applied_to_savings(specified):
    sympy = pytest.importorskip("sympy")
    assert specified.cntn["V"].func.math.sympy == sympy.Function("V_succ")(sympy.Symbol("a"))


def test_the_envelope_rule_differentiates_the_value_at_the_policy_argument(specified):
    import sympy as sp

    rule = specified.dcsn["V"].d["m"].math.sympy
    m = sp.Symbol("m")
    assert rule.lhs.doit() == sp.Derivative(sp.Function("V_sim")(m), m)
    assert rule.rhs.free_symbols == {m}


@pytest.mark.parametrize(
    "read",
    [
        pytest.param(lambda stage: stage.cntn["V"].val.num, id="the paths of a value"),
        pytest.param(
            lambda stage: stage.cntn["V"].d["a"].func(1.0), id="a derivative of a value"
        ),
    ],
)
def test_a_numerical_read_before_supply_is_refused(specified, read):
    with pytest.raises(ConstructionError, match="No numerical object was supplied"):
        read(specified)


def test_the_measure_of_a_state_has_no_numerical_reading(supplied):
    with pytest.raises(AttributeError, match="num"):
        supplied.cntn["a"].dist.num


def test_the_run_record_holds_the_record_given_to_supply(supplied):
    assert dict(supplied.result_record["submission"]) == RUN


def test_the_quadrature_weights_of_the_example_sum_to_one():
    assert example.shock_weights.sum() == pytest.approx(1.0, rel=0, abs=1e-12)


@pytest.mark.parametrize(
    "variable, coordinate",
    [
        pytest.param(("cntn", "V"), ("cntn", "a"), id="the continuation value in savings"),
        pytest.param(("dcsn", "V"), ("dcsn", "m"), id="the decision value in resources"),
        pytest.param(("arvl", "V"), ("arvl", "k"), id="the arrival value in capital"),
    ],
)
def test_each_supplied_derivative_is_the_central_difference_of_its_supplied_value(
    supplied, variable, coordinate
):
    value = example.at(supplied, variable)
    points = example.at(supplied, coordinate).val.num.values
    difference = example.central_difference(value.func, points)
    np.testing.assert_allclose(value.d[coordinate[1]].func(points), difference, rtol=1e-8)


def test_the_supplied_decision_derivative_satisfies_the_envelope_line_of_the_methods_file(
    supplied,
):
    envelope = example.compiled_line(supplied.builder["cntn_to_dcsn"], "marginal:Derivative:1")
    m, c = supplied.dcsn["m"].val.num.values, supplied.dcsn["c"].val.num.values
    # the envelope line `D_{m}V = 𝑑𝑢(c)` takes the one argument its right side reads
    expected = envelope(c)
    np.testing.assert_allclose(supplied.dcsn["V"].d["m"].func(m), expected, rtol=1e-12)


def test_the_supplied_arrival_derivative_satisfies_the_arrival_line_of_the_methods_file(supplied):
    capital = supplied.arvl["k"].val.num.values
    expected = example.arrival_marginal_by_the_nodes(supplied, capital)
    np.testing.assert_allclose(supplied.arvl["V"].d["k"].func(capital), expected, rtol=1e-12)


def test_the_supplied_arrival_paths_satisfy_the_arrival_value_line_of_the_stage_file(supplied):
    capital = supplied.arvl["k"].val.num.values
    expected = example.arrival_value_by_the_nodes(supplied, capital)
    np.testing.assert_allclose(supplied.arvl["V"].val.num.values, expected, rtol=1e-12)


def test_the_supplied_policy_satisfies_the_inverted_euler_equation_of_the_methods_file(supplied):
    line = supplied.builder.policy["g_cntn_to_dcsn:Aggregation"]
    savings, value = supplied.cntn["a"].val.num.values, supplied.cntn["V"].val.num.values
    marginal = supplied.cntn["V"].d["a"].func(savings)
    consumption, resources = line.kernel.func(value, savings, marginal)
    np.testing.assert_allclose(consumption, supplied.dcsn["c"].val.num.values, rtol=1e-12)
    np.testing.assert_allclose(resources, supplied.dcsn["m"].val.num.values, rtol=1e-12)


@pytest.mark.parametrize(
    "pair, arguments, result",
    [
        pytest.param(
            ("arvl", "dcsn"),
            lambda stage: (
                stage.arvl["k"].val.num.values,
                example.shock_paths["ψ"],
                example.shock_paths["ξ"],
            ),
            ("dcsn", "m"),
            id="resources from capital and shocks",
        ),
        pytest.param(
            ("dcsn", "cntn"),
            lambda stage: (stage.dcsn["m"].val.num.values, stage.dcsn["c"].val.num.values),
            ("cntn", "a"),
            id="savings from resources and consumption",
        ),
    ],
)
def test_the_supplied_paths_obey_the_laws_of_motion_of_the_stage_file(
    supplied, pair, arguments, result
):
    law = example.compiled_line(supplied.builder[pair], "Pushforward")
    observed = example.at(supplied, result).val.num.values
    np.testing.assert_allclose(law(*arguments(supplied)), observed, rtol=1e-12)


def test_each_row_of_the_matrix_sends_one_unit_of_mass_to_the_savings_the_law_gives(supplied):
    matrix = supplied.builder["dcsn_to_cntn"].tmat
    law = supplied.builder["dcsn_to_cntn"].g.func
    destinations = law(matrix.source_grid, supplied.dcsn["c"].func(matrix.source_grid))
    np.testing.assert_allclose(matrix.source_totals, 1.0, rtol=1e-12)
    np.testing.assert_allclose(matrix.matrix @ matrix.target_grid, destinations, rtol=1e-12)
    # the destinations 0.495 and 1.485 lie between the savings points 0 and 1
    # and between 1 and 2, the two points a linear split gives each unit to
    assert [tuple(np.flatnonzero(row)) for row in matrix.matrix] == [(0, 1), (1, 2)]
