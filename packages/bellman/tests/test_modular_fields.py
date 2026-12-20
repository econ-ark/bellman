"""Fields supplied by one stage to another in a modular model."""

import math
import re

import numpy as np
import pytest
from application_files import (
    BENHABIB_STAGE_FILE,
    BUFFER_STOCK_BASELINE_CALIBRATION,
    BUFFER_STOCK_METHODS,
    BUFFER_STOCK_SETTINGS,
    DURABLES,
    LIFE_CYCLE_CONSUMPTION_FILE,
    LIFE_CYCLE_DRAW_FILE,
    LIFE_CYCLE_MORTALITY_FILE,
    PORTFOLIO,
    ROOT,
    stage_file_id,
)
from snapshot.record import ELABORATED_FILES
from stage_builders import kernel_outputs, methodized_by, period
from stage_texts import (
    CONSUMPTION,
    EGM,
    FIELD_KNOWN_AT_ARRIVAL,
    FUNCTION_VALUE,
    KEPT_BOUND,
    LINEAR_EVALUATION,
    PENSION_STAGE_TEXT,
    PENSION_WITH_SUPPLIED_TABLE,
    RETIREMENT_STAGE_TEXT,
    SECOND_FIELD,
    THRICE,
    TWICE,
    TWO_STATE_GRID_STAGE,
    UNCHANGED,
)
from two_sets import one_row_by_default

from bellman.refusals import ConstructionError
from bellman.stage import PopulationSample, elaborate_text
from bellman.stage.binding_verbs import methodize
from bellman.stage.objects import variable_names
from bellman.syntax.source import to_source
from bellman.trellis import connection_report, elaborate_trellis


def test_a_kept_state_keeps_its_value_through_the_forward_block():
    text = (
        CONSUMPTION.replace("(k : ℝ) : !arvl -> (m : ℝ)", "(k : ℝ, z : ℝ) : !arvl -> (m : ℝ, z)")
        .replace("(m, c : ℝ₊ @ !ctrl)", "(m, z, c : ℝ₊ @ !ctrl)")
        .replace("a = m - c", "a = m - c + z")
    )
    stage = elaborate_text(text, "consumption.bl")
    # the arrival state z and the decision state z, two coordinates of one
    # name, each carry the mark of their perch
    values = kernel_outputs(
        stage.builder["arvl", "dcsn"].kernels(), "Pushforward", k=2, **{"z≺": 7}
    )
    assert values == {"m": 3, "z∼": 7}


def test_a_kept_bound_keeps_its_value_through_the_backward_block():
    stage = elaborate_text(KEPT_BOUND, "consumption.bl")
    values = kernel_outputs(
        stage.builder["cntn", "dcsn"].kernels(),
        "Aggregation",
        **{"W≻": 4, "L≻": -2, "m": 3, "c": 1},
    )
    assert values == {"W∼": 3, "L∼": -2}


def test_a_field_that_reads_an_arrival_state_keeps_its_value_back_to_arrival():
    stage = elaborate_text(FIELD_KNOWN_AT_ARRIVAL, "consumption.bl")
    values = kernel_outputs(
        stage.builder["dcsn", "arvl"].kernels(),
        "Aggregation",
        w=4,
        k=3,
        z=-2,
        **{"W∼": 4, "B∼": -2},
    )
    assert values == {"W≺": 4, "B≺": -2}


def test_a_constant_field_that_depends_on_the_choice_is_refused():
    text = SECOND_FIELD.replace("B : ℝ @ !vlu", "B : ℝ @ !vlu @ !cnst").replace(
        "W = c + W[>]/2", "W = c + W[>]/2\n    B = c"
    )
    with pytest.raises(
        ConstructionError, match=r"(?is)(?=.*\bB\b)(?=.*\b(?:choice|control)\b).*constant"
    ):
        elaborate_text(text, "consumption.bl")


def test_a_first_order_condition_that_reads_an_unintegrated_shock_is_refused():
    text = (
        CONSUMPTION.replace("@stage: consumption", "@stage: consumption\ny : ℝ\ny ~ N(0, 1)")
        .replace("(m, c : ℝ₊ @ !ctrl)", "(m, c : ℝ₊ @ !ctrl, y)")
        .replace("a = m - c", "a = m - c + y")
        .replace("W = c + W[>]/2", "W = c + E_{y}(W[>])/2")
        .replace("c = argmax_{cp : Γ_c(m)}(cp + W[>]/2)", "1*D_{a}W[>] = 1/(c + 1)")
    )
    with pytest.raises(ConstructionError) as refusal:
        elaborate_text(text, "consumption.bl")
    assert refusal.value.rule == "shock-observed"
    assert "y" in refusal.value.message


def test_a_decision_field_that_reads_an_unintegrated_shock_is_refused():
    text = (
        SECOND_FIELD.replace("@stage: consumption", "@stage: consumption\ny : ℝ\ny ~ N(0, 1)")
        .replace("(m, c : ℝ₊ @ !ctrl)", "(m, c : ℝ₊ @ !ctrl, y)")
        .replace("a = m - c", "a = m - c + y")
        .replace("W = c + W[>]/2", "W = c + E_{y}(W[>])/2\n    B = W[>]")
        .replace("cp + W[>]/2", "cp + E_{y}(W[>])/2")
    )
    with pytest.raises(ConstructionError) as refusal:
        elaborate_text(text, "consumption.bl")
    assert refusal.value.rule == "shock-observed"
    assert "y" in refusal.value.message


def _with_line_of_b(line):
    """`SECOND_FIELD` whose block cntn_to_dcsn defines B by `B = line`."""
    return SECOND_FIELD.replace("W = c + W[>]/2", f"W = c + W[>]/2\n    B = {line}")


# the policy maximizes W, which equals c + W[>]/2, and B = c/2 reads its choice
ONE_OBJECTIVE = _with_line_of_b("c/2")
# `ONE_OBJECTIVE` with the policy c = m/2 in place of the maximization
EXPLICIT_POLICY = ONE_OBJECTIVE.replace("argmax_{cp : Γ_c(m)}(cp + W[>]/2)", "m/2")


def test_a_feasible_set_that_reads_a_decision_field_set_by_the_choice_is_refused():
    text = ONE_OBJECTIVE.replace(
        "Γ_c(x : ℝ) := [0, x]", "Γ_c(x : ℝ) := {cp : ℝ₊ | cp <= x - B}"
    ).replace("[id=policy, (W[>]) : !cntn", "[id=policy, (W[>] : !cntn, B : !dcsn)")
    with pytest.raises(ConstructionError, match=r"(?is)(?=.*\bB\b).*(choice|control)") as refusal:
        elaborate_text(text, "consumption.bl")
    assert refusal.value.rule == "policy-feasibility"
    # the feasible set may read a decision field that depends on no choice
    elaborate_text(text.replace("B = c/2", "B = m/2"), "consumption.bl")


@pytest.mark.parametrize(
    ("text", "pattern"),
    [
        pytest.param(
            ONE_OBJECTIVE.replace("cp + W[>]/2", "2*cp + W[>]/2"),
            r"(?is)(?=.*argmax).*objective",
            id="no-objective",
        ),
        pytest.param(
            _with_line_of_b("c + W[>]/2"),
            r"(?s)(?=.*\bW\b)(?=.*\bB\b).*objective",
            id="duplicate-objective",
        ),
    ],
)
def test_an_argmax_whose_objective_is_not_one_value_field_is_refused(text, pattern):
    with pytest.raises(ConstructionError, match=pattern):
        elaborate_text(text, "consumption.bl")


@pytest.mark.parametrize(
    "text", [ONE_OBJECTIVE, EXPLICIT_POLICY], ids=["one-objective", "explicit-policy"]
)
def test_the_evaluation_writes_each_decision_field_at_the_policy(text):
    builder = elaborate_text(text, "consumption.bl").builder["cntn", "dcsn"]
    equations = str(builder["Evaluation"].math)
    assert "𝑊∼(m) = 𝑐∼(m)" in equations
    assert "𝐵∼(m) = 𝑐∼(m)/2" in equations


def test_an_explicit_policy_line_gives_the_choice_its_value():
    policy = elaborate_text(EXPLICIT_POLICY, "consumption.bl").dcsn.builder.policy.kernels()
    c = kernel_outputs(policy, "1:Aggregation", m=4.0)["c"]
    assert c == 2.0


@pytest.mark.parametrize(
    ("text", "c", "expected"),
    [
        # W increases with c for a constant continuation. Its maximizer is c=m.
        pytest.param(ONE_OBJECTIVE, 4.0, (6.0, 2.0), id="one-objective"),
        # the explicit policy c = m/2 chooses c = 2 at m = 4
        pytest.param(EXPLICIT_POLICY, 2.0, (4.0, 1.0), id="explicit-policy"),
    ],
)
def test_the_aggregation_writes_each_decision_field_at_the_chosen_control(text, c, expected):
    builder = elaborate_text(text, "consumption.bl").builder["cntn", "dcsn"]
    m = 4.0
    with np.errstate(divide="raise", invalid="raise"):
        values = kernel_outputs(builder.kernels(), "Aggregation", **{"W≻": 4.0, "m": m, "c": c})
    assert (values["W∼"], values["B∼"]) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(_with_line_of_b("if m > 0 then 1/m else -1"), [-1.0, 0.5], id="partial-line"),
        pytest.param(
            _with_line_of_b("if m > 0 then (1/m, m) else (-1, 0)")
            .replace("B : ℝ", "B : ℝ × ℝ")
            .replace("B[<] : ℝ", "B[<] : ℝ × ℝ"),
            [[-1.0, 0.0], [0.5, 2.0]],
            id="partial-product",
        ),
        pytest.param(_with_line_of_b("min((m, m + 1))"), [0.0, 2.0], id="tuple-minimum"),
        pytest.param(_with_line_of_b("max((m, m + 1))"), [1.0, 3.0], id="tuple-maximum"),
    ],
)
def test_a_decision_field_by_cases_or_by_extremum_is_evaluated_and_compiled(text, expected):
    from numba import njit

    builder = elaborate_text(text, "consumption.bl").builder["cntn", "dcsn"]
    m = np.array([0.0, 2.0])
    # W increases with c for a constant continuation. Its maximizer is c=m.
    c = m
    with np.errstate(divide="raise", invalid="raise"):
        values = kernel_outputs(builder.kernels(), "Aggregation", **{"W≻": 4.0, "m": m, "c": c})
    np.testing.assert_array_equal(values["W∼"], [2.0, 4.0])
    np.testing.assert_array_equal(values["B∼"], expected)
    piece = builder.kernels()["Aggregation"]
    compiled = njit(piece.func.compiled)
    for point, result in ((m, expected), (0.0, expected[0])):
        arguments = {"W≻": 4.0, "m": point, "c": point}
        actual = compiled(*(arguments[name] for name in piece.arguments))
        np.testing.assert_array_equal(actual[1], result)


AGE_LAW = (
    CONSUMPTION.replace("@stage: consumption", "@stage: consumption\ny : ℝ\ny(_age) ~ N(_age, 1)")
    .replace("(k : ℝ) : !arvl", "(k : ℝ, y, age) : !arvl")
    .replace("m = k + 1", "m = k + y(age) + y[age]")
    .replace("(W[>] : ℝ @ !vlu, c)", "(W[>] : ℝ @ !vlu, age : ℝ @ !vlu @ !cnst, c)")
    .replace("W[<] = W", "W[<] = E_{y}(W)")
)


def test_selecting_a_function_valued_field_by_cases_does_not_call_it():
    text = (
        FUNCTION_VALUE.replace(
            "f : F @ !vlu @ !cnst, c",
            "f : F @ !vlu @ !cnst, g : F @ !vlu @ !cnst, L : ℝ @ !vlu @ !cnst, c",
        )
        .replace("B : ℝ @ !vlu", "B : F @ !vlu @ !cnst")
        .replace("B[<] : ℝ @ !vlu", "B[<] : F @ !vlu @ !cnst")
        .replace("B = f(c)", "B = if L > 0 then f else g")
    )
    stage = elaborate_text(text, "functions.bl")

    def first(_x):
        pytest.fail("selecting a function value must not invoke it")

    def second(_x):
        pytest.fail("selecting a function value must not invoke it")

    record = stage.builder["cntn", "dcsn"].kernels()
    for bound, expected in ((1, first), (0, second), (-1, second)):
        values = kernel_outputs(
            record,
            "Aggregation",
            **{"W≻": 4, "f≻": first, "g≻": second, "L≻": bound, "m": 3, "c": 2},
        )
        assert values["B∼"] is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(PENSION_STAGE_TEXT, 8, id="marked-age"),
        pytest.param(
            PENSION_STAGE_TEXT.replace("Y_tab[age[>]]", "Y_tab[age]"), 5, id="same-block-age"
        ),
    ],
)
def test_a_table_selected_by_a_constant_age_reads_the_entry_of_that_age(text, expected):
    # the incoming age is 2, and the age of the block is 3 - 2 = 1
    stage = elaborate_text(text, "pension.bl").bind({"calibration": {"Y_tab": [5, 8]}})
    values = kernel_outputs(
        stage.builder["cntn", "dcsn"].kernels(), "Aggregation", **{"age≻": 2, "m": 3}
    )
    assert values["pension∼"] == expected


def test_a_function_valued_constant_field_is_called_at_the_choice():
    stage = elaborate_text(FUNCTION_VALUE, "consumption.bl")

    def utility(c):
        return c * c + 1

    values = kernel_outputs(
        stage.builder["cntn", "dcsn"].kernels(),
        "Aggregation",
        **{"W≻": 4, "f≻": utility, "m": 3, "c": 2},
    )
    assert values == {"W∼": 4, "B∼": 5}
    stage = methodized_by(stage, LINEAR_EVALUATION).bind({}).bind({})
    function = stage.cntn["f"].func
    stage.supply({function: utility})
    assert function() is utility
    with pytest.raises(TypeError, match="takes no state arguments"):
        function(2)


def test_a_shock_law_applied_at_two_different_constant_fields_is_refused():
    text = (
        AGE_LAW.replace("y[age]", "y[other_age]")
        .replace("(k : ℝ, y, age)", "(k : ℝ, y, age, other_age)")
        .replace(
            "age : ℝ @ !vlu @ !cnst, c)",
            "age : ℝ @ !vlu @ !cnst, other_age : ℝ @ !vlu @ !cnst, c)",
        )
    )
    with pytest.raises(
        ConstructionError, match=r"(?s)(?=.*\by\b)(?=.*\bage\b)(?=.*\bother_age\b)"
    ):
        elaborate_text(text, "consumption.bl")


def test_a_shock_law_applied_at_a_constant_field_reads_its_supplied_value():
    stage = elaborate_text(AGE_LAW, "consumption.bl")
    inputs = {stage.cntn["age"].func: 6, stage.cntn["W"].func: lambda a: a}
    forward = stage.builder["arvl", "dcsn"].kernels(inputs=inputs)
    backward = stage.builder["dcsn", "arvl"].kernels(inputs=inputs)
    # Each spelling adds the same realized income of 7 to assets of 3.
    assert kernel_outputs(forward, "Pushforward", k=3, y=7, age=6) == {"m": 17}
    (extension,) = (piece for piece in forward.pieces if piece.kind == "ShockDraw")
    (expectation,) = (piece for piece in backward.pieces if piece.kind == "Expectation")
    for law in (forward.laws[extension.key], backward.laws[expectation.key]):
        (declaration,) = law.declarations
        assert re.fullmatch(r"N\(6(?:\.0)?, 1(?:\.0)?\)", to_source(declaration.term))


INITIAL_TRELLIS = {
    "periods": [period({key: CONSUMPTION}) for key in ("latest", "earliest")],
    "inter_connectors": [{"a": "k"}],
}

RETIREMENT_TRELLIS = {
    "periods": [
        period(
            {"choice": RETIREMENT_STAGE_TEXT, "work": KEPT_BOUND, "retire": KEPT_BOUND},
            [{"a_w": "work.k", "a_r": "retire.k", "L_w": "work.L", "L_r": "retire.L"}],
        )
    ],
    "inter_connectors": [],
}


def test_a_terminal_table_is_checked_in_place_and_refused_at_an_entry_that_is_no_number():
    stage = elaborate_text(PENSION_WITH_SUPPLIED_TABLE, "pension.bl")
    table = np.array([5.0, 8.0])
    age, tabulated = stage.cntn["age"].func, stage.cntn["Y_tab"].func
    values = {age: np.int64(2), tabulated: table}
    assert stage.check_inputs(values) == ()
    assert values[tabulated] is table
    np.testing.assert_array_equal(table, [5.0, 8.0])
    with pytest.raises(ConstructionError, match="Y_tab"):
        stage.check_inputs({age: 2, tabulated: np.array([5.0, np.nan])})
    stage = methodized_by(stage, LINEAR_EVALUATION).bind({}).bind({})
    stage.supply({tabulated: table})
    assert stage.cntn["Y_tab"].func() is table


def test_checking_terminal_inputs_does_not_sample_a_continuation_function():
    stage = elaborate_text(CONSUMPTION, "consumption.bl")

    def continuation(_a):
        pytest.fail("checking terminal inputs must not sample a callable")

    conditions = stage.check_inputs({stage.cntn["W"].func: continuation})
    assert any(item.status == "required" and "W" in str(item) for item in conditions)


def test_a_terminal_bound_is_checked_against_its_declared_set_under_its_bare_name():
    stage = elaborate_text(KEPT_BOUND, "consumption.bl")
    value, bound = stage.cntn["W"].func, stage.cntn["L"].func

    continuation = {value: lambda _a: 0.0}
    conditions = stage.check_inputs({**continuation, bound: np.float64(-2)})
    assert conditions and all("W" in str(item) for item in conditions)
    with pytest.raises(ConstructionError, match=r"(?s)\bL\b.*\b2\b"):
        stage.check_inputs({**continuation, bound: 2})
    with pytest.raises(ConstructionError, match=r'missing stage\.cntn\["W"\]\.func'):
        stage.check_inputs({stage.dcsn["W"].func: continuation[value], bound: -2})


def test_the_law_of_the_initial_arrival_is_a_required_condition_of_the_earliest_period():
    trellis = elaborate_trellis(INITIAL_TRELLIS)
    report = connection_report(trellis)
    (condition,) = report.obligations
    assert (condition.condition, condition.status) == ("initial-law-supported", "required")
    assert "periods[1].earliest.k" in condition.explanation
    assert "mass one" in str(report)
    assert connection_report(trellis, periods=(1,)).obligations == (condition,)


def test_a_choice_whose_branch_bounds_are_not_marked_constant_is_refused():
    with pytest.raises(ConstructionError) as refusal:
        elaborate_text(RETIREMENT_STAGE_TEXT.replace(" @ !cnst", ""), "choice.bl")
    assert refusal.value.rule == "branch-value-position"


def test_each_branch_of_a_choice_is_supplied_its_kept_constant_by_its_own_stage():
    routes = connection_report(elaborate_trellis(RETIREMENT_TRELLIS)).routes
    observed = {}
    for route in routes:
        fields = [item.required.rsplit(":", 1)[-1] for item in route.components]
        observed[route.branch] = (
            route.status,
            [name for name in fields if name.startswith("L_")],
        )
    assert observed == {"work": ("certified", ["L_w"]), "retire": ("certified", ["L_r"])}


@pytest.mark.parametrize(
    ("later", "connector", "status", "expected"),
    [
        pytest.param(KEPT_BOUND, {"a": "k"}, "certified", "L", id="same-name"),
        pytest.param(
            KEPT_BOUND.replace("L[<]", "M[<]"),
            {"a": "k", "L": "M"},
            "certified",
            "M",
            id="explicit-pair",
        ),
        pytest.param(
            KEPT_BOUND.replace("L[<]", "M[<]"),
            {"a": "k"},
            "uncertified",
            None,
            id="unpaired-kept-field",
        ),
    ],
)
def test_a_connector_pairs_a_kept_constant_by_its_name_or_by_an_explicit_entry(
    later, connector, status, expected
):
    trellis = elaborate_trellis(
        {
            "periods": [period({"consumption": later}), period({"consumption": KEPT_BOUND})],
            "inter_connectors": [connector],
        }
    )
    (route,) = connection_report(trellis).routes
    assert route.status == status
    (bound,) = (component for component in route.components if component.required.endswith(":L"))
    assert (bound.supplied.rsplit(":", 1)[-1] if bound.supplied else None) == expected


def _with_utility(text):
    """`text` with the choice c in ℝ₊₊, the utility 𝑢(c) = -1/c in its value
    and its objective, and the feasible set (0, x)."""
    return (
        text.replace("c : ℝ₊ @ !ctrl", "c : ℝ₊₊ @ !ctrl")
        .replace("Γ_c(x : ℝ) := [0, x]", "Γ_c(x : ℝ) := (0, x)\n𝑢(c : ℝ₊₊) := -1/c")
        .replace("c + W[>]/2", "𝑢(c) + W[>]/2")
        .replace("cp + W[>]/2", "𝑢(cp) + W[>]/2")
    )


def _bound_by_methods(text, methods):
    """The stage of `text` bound by the methods text `methods`, an empty
    calibration and settings: extra_grid 0, a_min 0, a_max 2 and n_a 3."""
    return (
        methodize(
            elaborate_text(text, "consumption.bl"), {"text": methods, "origin": "methods.bl"}
        )
        .bind({"calibration": {}})
        .bind({"settings": {"extra_grid": 0, "a_min": 0, "a_max": 2, "n_a": 3}})
    )


def test_a_savings_grid_bounded_by_a_kept_field_starts_at_its_supplied_value():
    text = (
        _with_utility(KEPT_BOUND)
        .replace("[id=policy, (W[>])", "[id=policy, (W[>], L)")
        .replace("Γ_c(x : ℝ) := (0, x)", "Γ_c(x : ℝ) := {c : ℝ₊₊ | c < x - L}")
    )
    stage = _bound_by_methods(text, EGM.replace("a=(a_min,", "a=(L + extra_grid,"))
    policy = stage.dcsn.builder.policy
    assert "L" in policy.kernels().grids["policy"].reason
    bound, value = stage.cntn["L"].func, stage.cntn["W"].func
    first = policy.kernels(inputs={bound: -2, value: lambda _a: 0.0})
    second = policy.kernels(inputs={bound: -4, value: lambda _a: 0.0})
    assert first.grids["policy"].points == ((-2.0,), (0.0,), (2.0,))
    assert second.grids["policy"].points == ((-4.0,), (-1.0,), (2.0,))


def test_savings_grid_includes_the_zero_consumption_limit():
    stage = _bound_by_methods(_with_utility(CONSUMPTION), EGM)
    record = stage.dcsn.builder.policy.kernels()
    values = kernel_outputs(
        record, "grid:Aggregation", **{"a": 0.0, "W≻": -1.0, "D_{a}W≻": math.inf}
    )
    assert values == {"c≻": 0.0, "m≻": 0.0}
    (condition,) = (item for item in stage.obligations() if item.condition == "euler-eligibility")
    assert re.search(r"\binfinite\b|\+∞|∞\]", condition.explanation)


HUMAN_WEALTH = """\
@stage: perfect_foresight
Γ : ℝ₊₊
R : ℝ₊₊
β : (0, 1)
ρ : (1, inf)
𝑢(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)
Γ_c(x : ℝ) := {c : ℝ₊₊ | c < x + h[>]}

[id=arvl_to_dcsn, (k : ℝ) : !arvl -> (m : ℝ) : !dcsn] {
    m = R*k/Γ + 1
}
[id=dcsn_to_cntn, (m, c : ℝ₊₊ @ !ctrl) : !dcsn -> (a : ℝ) : !cntn] {
    a = m - c
}
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h[>] : ℝ₊ @ !vlu @ !cnst, c) : !cntn
    -> (V : ℝ @ !vlu, h : ℝ₊ @ !vlu @ !cnst) : !dcsn] {
    V = 𝑢(c) + β*V[>]
    h = 1 + h[>]
}
[id=dcsn_to_arvl, (V, h) : !dcsn -> (V[<] : ℝ @ !vlu, h[<] : ℝ₊ @ !vlu @ !cnst) : !arvl] {
    V[<] = Γ^(1-ρ) * V
    h[<] = h*Γ/R
}
[id=policy, (V[>], h[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{cp : Γ_c(m)}(𝑢(cp) + β*V[>])
}
"""


def _discounted_income(remaining):
    """The sum of (51/52)^j over the periods j = 0, ..., `remaining`."""
    ratio = 51 / 52
    return math.fsum(ratio**j for j in range(remaining + 1))


@pytest.mark.parametrize(
    ("start", "periods", "expected"),
    [
        pytest.param(0.0, 1, _discounted_income(0), id="last-period"),
        pytest.param(0.0, 101, _discounted_income(100), id="100-later-periods"),
        pytest.param(0.0, 2001, _discounted_income(2000), id="2000-later-periods"),
        # 52 solves h = 1 + (51/52) h, and the arrival value is (51/52) 52 = 51
        pytest.param(51.0, 1, 52.0, id="stationary"),
    ],
)
def test_human_wealth_equals_discounted_future_income(start, periods, expected):
    stage = elaborate_text(HUMAN_WEALTH, "perfect_foresight.bl").bind(
        {"calibration": {"β": 1 / 1.04, "ρ": 2, "R": 1.04, "Γ": 1.02}}
    )
    inputs = stage.dcsn.builder.policy.signature().inputs
    assert {
        wire.identity.field: tuple(coordinate.field for coordinate in wire.sort.coordinates)
        for wire in inputs
    } == {"V": ("a",), "h": ()}
    assert not stage.diagnostics()["unread_inputs"]
    to_decision = stage.builder["cntn", "dcsn"].kernels()
    to_arrival = stage.builder["dcsn", "arvl"].kernels()
    taken = start
    for _ in range(periods):
        decision = kernel_outputs(
            to_decision, "Aggregation", **{"V≻": 0.0, "h≻": taken, "m": 2.0, "c": 1.0}
        )["h∼"]
        arrival = kernel_outputs(to_arrival, "Aggregation", k=0.0, **{"V∼": 0.0, "h∼": decision})
        taken = arrival["h≺"]
    ratio = 51 / 52
    # The tolerance allows rounding when the two kernels run once per period.
    assert (decision, taken) == pytest.approx((expected, ratio * expected), abs=2e-12, rel=0)


@pytest.mark.parametrize(
    ("key", "perch", "name"),
    [
        pytest.param("V[<]", "arvl", "V", id="the arrival value"),
        pytest.param("V", "dcsn", "V", id="the decision value"),
        pytest.param("V[>]", "cntn", "V", id="the continuation value"),
        pytest.param("h_min[>]", "cntn", "h_min", id="a constant at continuation"),
        pytest.param("k", "arvl", "k", id="a state written at arrival"),
        pytest.param("a", "cntn", "a", id="a state written at continuation without a mark"),
    ],
)
def test_a_name_as_the_stage_file_writes_it_reads_the_address_of_the_read_at_its_perch(
    buffer_stock, key, perch, name
):
    # equal addresses are of one type and one version, so every reading of
    # the two is the same
    assert buffer_stock[key] == getattr(buffer_stock, perch)[name]


@pytest.mark.parametrize(
    ("src", "perch"),
    [
        pytest.param(
            LIFE_CYCLE_MORTALITY_FILE, "cntn", id="typed at continuation and kept at two perches"
        ),
        pytest.param(
            LIFE_CYCLE_CONSUMPTION_FILE, "dcsn", id="typed at decision and kept at arrival"
        ),
        pytest.param(BENHABIB_STAGE_FILE, "dcsn", id="typed at decision beside the input age[>]"),
    ],
)
def test_a_name_without_a_mark_reads_at_the_perch_where_the_file_types_it(
    read_only_stage_from_file, src, perch
):
    stage = read_only_stage_from_file(src)
    assert stage["age"] == getattr(stage, perch)["age"]


@pytest.mark.parametrize(
    ("text", "perch"),
    [
        pytest.param(TWICE, "dcsn", id="typed at arrival and at decision"),
        pytest.param(
            THRICE, "arvl", id="typed at arrival, kept at decision, typed at continuation"
        ),
    ],
)
def test_a_name_typed_at_two_perches_reads_the_decision_variable_where_the_file_types_it(
    text, perch
):
    stage = elaborate_text(text, "two_perches.bl")
    assert stage["a"] == getattr(stage, perch)["a"]


def test_a_name_written_at_arrival_and_with_the_mark_of_continuation_reads_two_variables(
    read_only_stage_from_file,
):
    # disc.bl writes a at arrival and a[>] at continuation
    stage = read_only_stage_from_file(PORTFOLIO / "stages/disc/disc.bl")
    assert stage["a"] == stage.arvl["a"]
    assert stage["a[>]"] == stage.cntn["a"]


def test_the_candidate_control_of_the_endogenous_grid_method_is_read_at_continuation(
    buffer_stock,
):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    assert stage["c[>]"] == stage.cntn["c"]
    assert stage["c[>]"] != stage["c[~]"]


@pytest.mark.parametrize(
    ("key", "refusal"),
    [
        pytest.param(
            "c[<]",
            "'c[<]' names no variable at arrival; 'c' is read at decision as stage[\"c\"]",
            id="a mark of a perch without the variable",
        ),
        pytest.param(
            "ψ",
            "'ψ' names no variable at a perch; 'ψ' is a shock, which stands at an edge "
            "and not at a perch, and is read at the forward builder that draws it, "
            'stage.builder["arvl_to_dcsn"].shocks["ψ"]',
            id="a shock",
        ),
        pytest.param(
            "β",
            "'β' names no variable at a perch; 'β' is a parameter, read at stage.par[\"β\"]",
            id="a parameter",
        ),
        pytest.param("zz", "'zz' names no variable at a perch", id="an undeclared name"),
        pytest.param(5, "5 names no variable at a perch", id="a key that is no string"),
    ],
)
def test_a_key_that_names_no_variable_at_a_perch_is_refused_with_the_read_of_its_name(
    buffer_stock, key, refusal
):
    with pytest.raises(KeyError) as refused:
        buffer_stock[key]
    assert refused.value.args[0] == (
        f"stage 'buffer_stock': {refusal}; stage.variables() lists every declared name"
    )


def test_a_name_written_at_arrival_and_continuation_and_not_at_decision_is_refused():
    # the text writes the state a at arrival and at continuation, and a_d at
    # decision
    stage = elaborate_text(UNCHANGED, "unchanged.bl")
    with pytest.raises(KeyError) as refused:
        stage["a"]
    assert refused.value.args[0] == (
        "stage 'unchanged': 'a' names a variable at arrival and continuation and none at "
        'decision; each is read by its name with the mark of its perch, stage["a[<]"], '
        'stage["a[>]"]; stage.variables() lists every declared name'
    )


def test_a_name_that_the_stage_writes_with_a_mark_alone_is_refused_without_its_mark(
    read_only_stage_from_file,
):
    # the policy block of cons_obs.bl defines the multiplier μ[>], which no
    # header lists
    stage = read_only_stage_from_file(PORTFOLIO / "stages/cons_obs/cons_obs.bl")
    with pytest.raises(KeyError) as refused:
        stage["μ"]
    assert refused.value.args[0] == (
        "stage 'cons_obs': 'μ' names no variable, since the stage writes this name with a "
        'mark alone; it is read at continuation as stage["μ[>]"]; '
        "stage.variables() lists every declared name"
    )


@pytest.mark.parametrize("src", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_variable_at_a_perch_is_read_at_the_stage_by_its_name_with_the_mark_of_its_perch(
    read_only_stage_from_file, src
):
    stage = read_only_stage_from_file(src)
    marks = {"arvl": "[<]", "dcsn": "[~]", "cntn": "[>]"}
    at_perches = [identity for identity in stage.variables() if identity.perch in marks]
    unequal = [
        identity
        for identity in at_perches
        if stage[identity.field + marks[identity.perch]]
        != getattr(stage, identity.perch)[identity.field]
    ]
    assert at_perches and unequal == []


@pytest.mark.parametrize("src", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_name_that_an_application_stage_writes_is_read_at_the_stage(
    read_only_stage_from_file, src
):
    stage = read_only_stage_from_file(src)
    names = variable_names(stage)
    assert names
    assert [name for name, named in names.items() if stage[name].identity not in named] == []


def test_the_address_of_a_variable_reads_the_sort_of_the_initial_wire_that_it_names(
    buffer_stock,
):
    wires = [
        sort
        for diagram in (buffer_stock.initial.forward, buffer_stock.initial.backward)
        for types in diagram.graph.spider_types
        for sort in types.inside
        if sort.perch in ("arvl", "dcsn", "cntn")
    ]
    # the ten variables of buffer_stock.bl that have a perch: k, m, c, a, and
    # V and h_min at each of the three perches
    assert len({sort.identity for sort in wires}) == 10
    assert [s for s in wires if getattr(buffer_stock, s.perch)[s.identity.field].sort != s] == []


def test_a_key_at_a_perch_may_carry_the_mark_of_that_perch_and_not_of_another(buffer_stock):
    for mark, perch in (("[>]", "cntn"), ("[~]", "dcsn"), ("[<]", "arvl")):
        node = getattr(buffer_stock, perch)
        assert node["h_min" + mark] == node["h_min"]
        assert node["h_min"].identity.perch == perch
    with pytest.raises(KeyError, match=r'stage\.arvl\["h_min"\]'):
        buffer_stock.cntn["h_min[<]"]


def test_buffer_stock_admits_nonnegative_continuation_minimum_human_wealth(buffer_stock):
    limit = buffer_stock.cntn["h_min"].func
    continuation = {buffer_stock.cntn["V"].func: lambda _a: 0.0}
    conditions = buffer_stock.check_inputs({**continuation, limit: 1.5})
    assert all("V[>]" in item.explanation for item in conditions)
    with pytest.raises(ConstructionError, match="outside the declared set ℝ₊"):
        buffer_stock.check_inputs({**continuation, limit: -1.5})
    with pytest.raises(ConstructionError, match=r'missing stage\.cntn\["h_min"\]\.func'):
        buffer_stock.check_inputs({**continuation, buffer_stock.dcsn["h_min"].func: 1.5})


def test_quantity_reads_its_field_and_representing_function(buffer_stock):
    value = buffer_stock.cntn["V"]
    assert value.var.identity == value.identity
    assert value.var.name == value.name
    assert "var" in value.list()
    (coordinate,) = value.args
    assert coordinate == buffer_stock.cntn["a"]
    assert value.func.math == buffer_stock.builder["cntn", "dcsn"].signature().inputs[0]


@pytest.mark.parametrize(
    ("perch", "name", "printed"),
    [
        pytest.param("cntn", "V", "V≻ : ℝ @ !vlu @ !cntn", id="a value"),
        pytest.param("cntn", "h_min", "h_min≻ : ℝ₊ @ !vlu @ !cnst @ !cntn", id="a constant"),
        pytest.param("arvl", "k", "k≺ : Xa @ !state @ !arvl", id="a state of a named set"),
        pytest.param("dcsn", "c", "c∼ : ℝ₊₊ @ !ctrl @ !dcsn", id="a control"),
    ],
)
def test_a_declaration_prints_its_name_declared_set_role_and_perch_and_no_set_of_names(
    buffer_stock, perch, name, printed
):
    assert str(getattr(buffer_stock, perch)[name].math) == printed


def test_the_population_variable_has_the_sort_var_of_its_initial_wire_and_prints_one_line(
    buffer_stock,
):
    value = buffer_stock.cntn["V"]
    sort = value.var.sort
    assert (str(sort.identity), sort.kind) == ("buffer_stock:var:cntn:V", "var")
    assert (sort.perch, sort.role, sort.domain) == (value.sort.perch, "value", value.sort.domain)
    assert str(value.var.math) == "V≻ : Ω → ℝ,  known at the continuation perch"


def test_disp_gives_the_italic_symbol_of_a_function_and_the_roman_symbol_of_a_variable(
    buffer_stock,
):
    sympy = pytest.importorskip("sympy")
    value = buffer_stock.cntn["V"]
    function, variable = value.func.disp, value.var.disp
    assert (str(function), str(variable)) == (r"V_{\succ}", r"\mathrm{V}_{\succ}")
    assert (function.sympy, variable.sympy) == (sympy.Function("V_succ"), sympy.Symbol("V_succ"))


def test_a_required_derivative_prints_its_condition_in_words(buffer_stock):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    assert " ".join(str(stage.cntn["V"].d["a"].math).split()) == (
        "continuation-input: A line reads the derivative D_{a}𝑉≻ of the continuation input "
        "𝑉≻ in a, and no line states it, so it is supplied with the input. [required]"
    )


def test_the_print_of_a_function_shows_each_retained_rule_under_its_signature(buffer_stock):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    assert str(stage.cntn["c"].func.math).splitlines() == [
        "𝑐≻ : (a : Xa) → ℝ₊₊",
        "𝑐≻(a) = (β · D_{a}𝑉≻(a))^(−1/ρ)",
    ]
    # the supplied continuation value has no retained rule
    assert str(stage.cntn["V"].func.math) == "𝑉≻ : (a : Xa) → ℝ"


def test_the_latex_of_a_constant_a_measure_and_an_authored_derivative_is_its_written_form(
    buffer_stock,
):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    # written from the stage file and its methods file, with the spaces that
    # the package writes and TeX ignores: the subscript min is upright, the
    # constant is typed on the state of its perch, the words of a measure are
    # text, and the envelope line is D_m V = 𝑑𝑢(c)
    constant = r"h_{\mathrm{min}\,\succ} : (a : Xa) \to  \mathbb{R}_{+}, \text{constant}"
    assert stage.cntn["h_min"].func.math.latex == constant
    assert stage.cntn["a"].dist.math.latex == r"\mu _{a\,\succ} : \text{finite measure on } Xa"
    assert stage.dcsn["V"].d["m"].math.latex == r"D_{m}V_{\sim}(m) = du(c_{\sim}(m))"


def test_the_law_of_the_one_state_of_a_perch_is_the_measure_of_the_perch(buffer_stock):
    savings = buffer_stock.cntn["a"]
    measure = savings.dist
    assert measure.coordinates == (savings.identity,)
    assert str(measure.math).splitlines() == ["μ_a≻ : finite measure on Xa", "μ_a≻ = μ≻"]
    # the rule of the push-forward stands at the law of the perch
    assert str(buffer_stock.cntn.dist.math).splitlines()[1].startswith("μ≻(B) = μ∼(")


def test_the_law_of_a_perch_is_the_joint_measure_of_its_states_and_a_state_reads_its_marginal(
    read_only_stage_from_file,
):
    # the draw stage of the life-cycle application, whose continuation
    # states are z_3 in Z and a_3 in Xa
    stage = read_only_stage_from_file(ROOT / LIFE_CYCLE_DRAW_FILE)
    assert str(stage.cntn.dist.math).splitlines()[0] == "μ≻ : finite measure on Z × Xa"
    assert str(stage.cntn["a_3"].dist.math).splitlines() == [
        "μ_{a_3}≻ : finite measure on Xa",
        "μ_{a_3}≻(B) = μ≻({z_3, a_3 ∈ Z × Xa | a_3 ∈ B})",
    ]


def test_the_listing_of_a_perch_holds_each_variable_with_its_role_and_the_shocks_drawn_before(
    buffer_stock,
):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    assert str(stage.cntn.list()).splitlines() == [
        "a       state",
        "V       value      never supplied",
        "h_min   value      never supplied",
        "c       auxiliary  never supplied",
        "m       auxiliary  never supplied",
        "shocks drawn before this perch: ψ, ξ",
    ]


def test_func_supplied_returns_the_object_supplied_under_a_function_or_a_derivative(
    buffer_stock,
):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    stage = stage.bind(BUFFER_STOCK_BASELINE_CALIBRATION).bind(ROOT / BUFFER_STOCK_SETTINGS)
    value = stage.cntn["V"]
    with pytest.raises(ConstructionError) as refused:
        value.func.supplied
    assert refused.value.address == 'stage.cntn["V"].func.supplied'
    function, derivative = (lambda a: 0 * a), (lambda a: 1 + 0 * a)
    stage.supply({value.func: function, value.d["a"].func: derivative})
    assert value.func.supplied is function
    assert value.d["a"].func.supplied is derivative


def test_a_sample_supplied_under_the_variable_of_a_shock_is_read_back_at_its_builder(
    buffer_stock,
):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    stage = stage.bind(BUFFER_STOCK_BASELINE_CALIBRATION).bind(ROOT / BUFFER_STOCK_SETTINGS)
    sample = PopulationSample(np.array([1.0, 1.1]), ("first", "second"), 0, (0.5, 0.5))
    stage.supply({stage.builder["arvl_to_dcsn"].shocks["ψ"].var: sample})
    assert stage.builder["arvl_to_dcsn"].shocks["ψ"].val.num is sample


def test_two_addresses_of_one_name_are_equal_and_each_reading_answers_its_own_verbs_alone(
    buffer_stock,
):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    value = stage.dcsn["V"]
    assert value == stage.dcsn["V"] and hash(value) == hash(stage.dcsn["V"])
    verbs = {
        value.func: {"sort", "name", "math", "denote", "disp", "__call__"},
        value.var: {"sort", "name", "math", "denote", "disp"},
        stage.dcsn["m"].dist: {"sort", "name", "math", "denote", "disp"},
        value.d["m"]: {"name", "math", "denote", "disp", "func", "d"},
        value.d["m"].func: {"name", "math", "__call__"},
    }
    every = set().union(*verbs.values()) | {"val", "num", "var", "dist", "args", "list"}
    for reading, answered in verbs.items():
        assert {verb for verb in every if hasattr(reading, verb)} == answered


def test_a_derivative_of_a_derivative_is_the_second_derivative_and_is_called_through_func_alone(
    buffer_stock,
):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    stage = stage.bind(BUFFER_STOCK_BASELINE_CALIBRATION).bind(ROOT / BUFFER_STOCK_SETTINGS)
    first = stage.dcsn["V"].d["m"]
    second = first.d["m"]
    resources = stage.dcsn["m"].identity
    assert (first.coordinates, second.coordinates) == ((resources,), (resources, resources))
    assert second.name == "D_{m}D_{m}𝑉∼"
    stage.supply({first.func: lambda m: 2 * m, second.func: lambda m: 2 + 0 * m})
    assert (first.func(3.0), second.func(3.0)) == (6.0, 2.0)
    assert not callable(first) and not callable(second)
    with pytest.raises(KeyError, match="'zz' is no coordinate of 𝑉≻, whose coordinates are a"):
        stage.cntn["V"].d["zz"]


def test_quantity_derivative_distinguishes_a_rule_from_a_required_input(buffer_stock):
    stage = methodized_by(buffer_stock, ROOT / BUFFER_STOCK_METHODS)
    derivative = stage.dcsn["V"].d["m"]
    required = stage.cntn["V"].d["a"]
    left = derivative.math.statement.left
    argument = left.args[0].args[0].symbol.name
    assert left.subs[0].name == argument and argument.field == "m"
    assert required.math.status == "required"
    assert required.math.named_identities == (stage.cntn["V"].identity, stage.cntn["a"].identity)


def test_bequest_partials_read_the_decision_value_at_terminal_wealth(read_only_stage_from_file):
    import sympy as sp

    path = DURABLES / "stages/bequest"
    stage = methodized_by(read_only_stage_from_file(path / "bequest.bl"), path / "methods.bl")
    a, h, x, R, R_H, delta = sp.symbols("a_bq h_bq x R R_H δ")
    wealth = R * a + R_H * (1 - delta) * h
    # the decision value, whose SymPy name carries the suffix of its perch
    value = sp.Function("V_sim")
    quadratic = sp.Lambda(x, x**2)
    for coordinate, slope in (("a_bq", R), ("h_bq", R_H * (1 - delta))):
        rule = stage.arvl["V"].d[coordinate].math.sympy
        marginal = rule.rhs.subs(value, quadratic).doit()
        assert sp.simplify(marginal - 2 * wealth * slope) == 0


def test_two_partials_of_a_value_with_equal_coordinate_domains_select_different_arguments():
    import sympy as sp

    from bellman.stage.term_operations import reduced
    from bellman.syntax import terms as T
    from bellman.typing import typed_expressions as S
    from bellman.typing.symbolic import expression

    text = (
        TWO_STATE_GRID_STAGE.replace("@stage: grids", "@stage: D")
        .replace("(a : ℝ₊", "(a : ℝ")
        .replace(
            "V = 𝑢(c) + V[>]",
            "V = 𝑢(c) + V[>]\n    D_{m}V = D_{a}V[>]\n    D_{z}V = D_{z_n}V[>]",
        )
    )
    stage = elaborate_text(text, "grids.bl")
    first, second = (stage.dcsn["V"].d[name].math for name in ("m", "z"))
    assert first.statement.right.function != second.statement.right.function
    a, z = sp.symbols("a z")
    value = sp.Function("V_succ")
    quadratic = sp.Lambda((a, z), a**2 + 3 * z**2)
    point = T.Tuple((T.Number(3), T.Number(3)))
    terms = [S.Apply(rule.statement.right.function, (point,)) for rule in (first, second)]
    for pair in (terms, [reduced(term, beta=True) for term in terms]):
        assert [expression(term).subs(value, quadratic).doit() for term in pair] == [6, 18]
