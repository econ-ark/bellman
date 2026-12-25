"""Variables supplied by one stage to another in a modular model."""

import math
import re
import warnings

import numpy as np
import pytest
from stage_builders import kernel_outputs, period
from stage_texts import (
    CONSUMPTION,
    EGM,
    FUNCTION_VALUE,
    KEPT_BOUND,
    PENSION_STAGE_TEXT,
    PENSION_WITH_SUPPLIED_TABLE,
    RETIREMENT_STAGE_TEXT,
    SECOND_VARIABLE,
    VARIABLE_KNOWN_AT_ARRIVAL,
)

from bellman.refusals import ConstructionError
from bellman.stage import elaborate_stage, elaborate_text
from bellman.stage.binding_verbs import methodize
from bellman.syntax.source import to_source
from bellman.trellis import (
    calibrate_trellis,
    connection_report,
    elaborate_trellis,
    methodize_trellis,
)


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


def test_a_line_of_a_value_function_reads_a_value_and_an_auxiliary_variable_together():
    text = (
        KEPT_BOUND.replace("W = c + W[>]/2", "W = c + W[>]/2 + L")
        .replace("[id=policy, (W[>])", "[id=policy, (W[>], L)")
        .replace("cp + W[>]/2", "cp + W[>]/2 + L")
    )
    stage = elaborate_text(text, "consumption.bl")
    values = kernel_outputs(
        stage.builder["cntn", "dcsn"].kernels(),
        "Aggregation",
        **{"W≻": 4, "L≻": -2, "m": 3, "c": 1},
    )
    # W = 1 + 4/2 - 2
    assert values == {"W∼": 1, "L∼": -2}


def test_a_variable_that_reads_an_arrival_state_keeps_its_value_back_to_arrival():
    stage = elaborate_text(VARIABLE_KNOWN_AT_ARRIVAL, "consumption.bl")
    values = kernel_outputs(
        stage.builder["dcsn", "arvl"].kernels(),
        "Aggregation",
        w=4,
        k=3,
        z=-2,
        **{"W∼": 4, "B∼": -2},
    )
    assert values == {"W≺": 4, "B≺": -2}


def test_a_constant_that_depends_on_the_choice_is_refused():
    text = (
        SECOND_VARIABLE.replace("B : ℝ @ !vlu", "B : ℝ @ !aux @ !cnst")
        .replace("B[<] : ℝ @ !vlu", "B[<] : ℝ @ !aux @ !cnst")
        .replace("W = c + W[>]/2", "W = c + W[>]/2\n    B = c")
    )
    with pytest.raises(
        ConstructionError, match=r"(?is)(?=.*\bB\b)(?=.*\b(?:choice|control)\b).*constant"
    ):
        elaborate_text(text, "consumption.bl")


# `CONSUMPTION` with two constants sent backward, a bound L and an age n, whose
# listings write the role word of a value function
CONSTANTS_TYPED_AS_VALUES = (
    CONSUMPTION.replace(
        "(W[>] : ℝ @ !vlu, c) : !cntn -> (W : ℝ @ !vlu)",
        "(W[>] : ℝ @ !vlu, L[>] : (-inf, 0] @ !vlu @ !cnst,\n    n[>] : ℝ @ !vlu @ !cnst, c)"
        " : !cntn -> (W : ℝ @ !vlu, L : (-inf, 0] @ !vlu @ !cnst, n : ℝ @ !vlu @ !cnst)",
    )
    .replace("W = c + W[>]/2", "W = c + W[>]/2\n    L = L[>]\n    n = n[>] - 1")
    .replace(
        "(W) : !dcsn -> (W[<] : ℝ @ !vlu)",
        "(W, L, n) : !dcsn -> (W[<] : ℝ @ !vlu, L[<] : (-inf, 0] @ !vlu @ !cnst,"
        " n[<] : ℝ @ !vlu @ !cnst)",
    )
    .replace("W[<] = W", "W[<] = W\n    L[<] = L\n    n[<] = n")
)


def test_each_constant_typed_by_the_word_of_a_value_function_warns_once_with_the_line_to_write():
    with pytest.warns(FutureWarning) as warned:
        elaborate_text(CONSTANTS_TYPED_AS_VALUES, "consumption.bl")
    first, second = (str(warning.message) for warning in warned)
    assert "stage 'consumption', variable 'L'" in first
    assert "`!vlu` types a value function" in first
    # `L[>]` is the first listing of L, on line 10 of the text
    assert "consumption.bl:10:37-10:68 (address 'cntn_to_dcsn.in.L[>]')" in first
    assert first.endswith("write: `L[>] : (-inf, 0] @ !aux @ !cnst`")
    assert "stage 'consumption', variable 'n'" in second
    assert "consumption.bl:11:5-" in second
    assert second.endswith("write: `n[>] : ℝ @ !aux @ !cnst`")


def test_the_warning_of_a_constant_in_one_tuple_with_a_value_function_takes_it_out_of_the_tuple():
    # the declaration at file level says that L is a constant, and one tuple
    # of a header types W and L `!vlu`
    text = (
        KEPT_BOUND.replace("@stage: consumption", "@stage: consumption\nL : ℝ @ !cnst")
        .replace("W[>] : ℝ @ !vlu, L : (-inf, 0] @ !aux @ !cnst", "(W[>], L) : ℝ × ℝ @ !vlu")
        .replace("L[<] : (-inf, 0] @ !aux @ !cnst", "L[<]")
    )
    with pytest.warns(FutureWarning) as warned:
        elaborate_text(text, "consumption.bl")
    (message,) = (str(warning.message) for warning in warned)
    assert message.endswith(
        "write: Type L outside the tuple `(W[>], L)`, with `!aux` in place of `!vlu`"
    )


def _methodized_in_the_steps_of_a_trellis(record):
    """The trellis of one period with the stage of `record`, after the steps
    of its calibration and its methods."""
    one_period = {"stages": {"consumption": record}, "connectors": []}
    syntactic = {"periods": [one_period], "inter_connectors": []}
    return methodize_trellis(calibrate_trellis(elaborate_trellis(syntactic), syntactic), syntactic)


@pytest.mark.parametrize(
    "construct",
    [
        pytest.param(elaborate_stage, id="in one call"),
        pytest.param(
            lambda record: methodize(elaborate_stage(record, bind=False), record["methods"]),
            id="in two steps",
        ),
        pytest.param(_methodized_in_the_steps_of_a_trellis, id="in the steps of a trellis"),
    ],
)
def test_the_construction_of_a_stage_with_its_methods_file_warns_of_each_constant_once(construct):
    record = {
        "stage": {"text": CONSTANTS_TYPED_AS_VALUES, "origin": "consumption.bl"},
        "calibration": {},
        "methods": [{"text": EGM, "origin": "methods.bl"}],
        "settings": {},
    }
    with pytest.warns(FutureWarning) as warned:
        construct(record)
    names = [re.search("variable '(.*?)'", str(warning.message))[1] for warning in warned]
    assert names == ["L", "n"]


# `CONSUMPTION` with an auxiliary variable B = c/2 that the block
# `cntn_to_dcsn` writes and the block `dcsn_to_arvl` reads
AUXILIARY_AT_DECISION = (
    CONSUMPTION.replace("(W : ℝ @ !vlu) : !dcsn", "(W : ℝ @ !vlu, B : ℝ @ !aux) : !dcsn")
    .replace("W = c + W[>]/2", "W = c + W[>]/2\n    B = c/2")
    .replace("(W) : !dcsn", "(W, B) : !dcsn")
    .replace("W[<] = W", "W[<] = W + B")
)


@pytest.mark.parametrize(
    ("line", "with_a_derivative"),
    [
        pytest.param("W[<] = W + B", "W[<] = W + D_{m}B", id="a term of a line"),
        pytest.param("B = c/2", "B = c/2\n    D_{m}B = 1/2", id="the left side of a line"),
        pytest.param(
            "(W[>] : ℝ @ !vlu, c) : !cntn -> (W : ℝ @ !vlu, B : ℝ @ !aux) : !dcsn] {\n"
            "    W = c + W[>]/2\n    B = c/2",
            "(W[>] : ℝ @ !vlu, B[>] : ℝ @ !aux, c) : !cntn"
            " -> (W : ℝ @ !vlu, B : ℝ @ !aux) : !dcsn] {\n"
            "    W = c + W[>]/2\n    B = D_{a}B[>]",
            id="a term at continuation",
        ),
    ],
)
def test_a_derivative_of_an_auxiliary_variable_that_a_header_lists_is_refused(
    line, with_a_derivative
):
    with pytest.raises(ConstructionError) as refusal:
        elaborate_text(AUXILIARY_AT_DECISION.replace(line, with_a_derivative), "consumption.bl")
    assert refusal.value.rule == "derivative-coordinate"
    assert "B is an auxiliary variable" in refusal.value.message
    assert "a derivative term is of a value function" in refusal.value.message
    assert "Where B is a value function, type B `!vlu`" in refusal.value.write


def test_a_derivative_of_a_candidate_under_the_name_of_an_auxiliary_variable_is_admitted():
    # the header lists the auxiliary variable B at decision alone; B[>] is the
    # value candidate of the upper envelope, which a line of the methods file
    # defines
    methods = (
        EGM.replace("extra_grid", "m_bar")
        .replace(
            "policy.method : !egm", "policy.method : !egm | upper_env.method : !FUES(m_bar=m_bar)"
        )
        .replace("[id=InvEuler]\n", "[id=InvEuler]\n    B[>] = c[>] + W[>]/2 :: [id=candidate]\n")
        .replace("a + c[>] ", "a + c[>] + 0*D_{a}B[>] ")
        .replace("c[~] = c[>]", "c = upper_env(m[>], c[>], B[>])")
    )
    stage = methodize(
        elaborate_text(AUXILIARY_AT_DECISION, "consumption.bl"),
        {"text": methods, "origin": "methods.bl"},
    )
    assert (stage.dcsn["B"].sort.role, "B" in stage.cntn.list()) == ("aux", True)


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


def test_a_value_variable_at_the_decision_perch_that_reads_an_unintegrated_shock_is_refused():
    text = (
        SECOND_VARIABLE.replace("@stage: consumption", "@stage: consumption\ny : ℝ\ny ~ N(0, 1)")
        .replace("(m, c : ℝ₊ @ !ctrl)", "(m, c : ℝ₊ @ !ctrl, y)")
        .replace("a = m - c", "a = m - c + y")
        .replace("W = c + W[>]/2", "W = c + E_{y}(W[>])/2\n    B = W[>]")
        .replace("cp + W[>]/2", "cp + E_{y}(W[>])/2")
    )
    with pytest.raises(ConstructionError) as refusal:
        elaborate_text(text, "consumption.bl")
    assert refusal.value.rule == "shock-observed"
    assert "y" in refusal.value.message


def _text_with_line_of_b(line):
    """`SECOND_VARIABLE` whose block cntn_to_dcsn defines B by `B = line`."""
    return SECOND_VARIABLE.replace("W = c + W[>]/2", f"W = c + W[>]/2\n    B = {line}")


# the policy maximizes W, which equals c + W[>]/2, and B = c/2 reads its choice
ONE_OBJECTIVE = _text_with_line_of_b("c/2")
# `ONE_OBJECTIVE` with the policy c = m/2 in place of the maximization
EXPLICIT_POLICY = ONE_OBJECTIVE.replace("argmax_{cp : Γ_c(m)}(cp + W[>]/2)", "m/2")


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(ONE_OBJECTIVE, id="a second value function, typed without `!cnst`"),
        pytest.param(
            CONSUMPTION.replace("W[>] : ℝ @ !vlu", "W[>] : ℝ @ !vlu @ !cnst"),
            id="a value function that is a constant at one perch",
        ),
        pytest.param(
            AUXILIARY_AT_DECISION.replace("!aux", "!aux @ !cnst").replace("B = c/2", "B = 1"),
            id="a constant typed `!aux`",
        ),
    ],
)
def test_a_header_without_a_constant_typed_as_a_value_function_warns_of_nothing(text):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        elaborate_text(text, "consumption.bl")


def test_a_feasible_set_that_reads_a_value_variable_set_by_the_choice_is_refused():
    text = ONE_OBJECTIVE.replace(
        "Γ_c(x : ℝ) := [0, x]", "Γ_c(x : ℝ) := {cp : ℝ₊ | cp <= x - B}"
    ).replace("[id=policy, (W[>]) : !cntn", "[id=policy, (W[>] : !cntn, B : !dcsn)")
    with pytest.raises(ConstructionError, match=r"(?is)(?=.*\bB\b).*(choice|control)") as refusal:
        elaborate_text(text, "consumption.bl")
    assert refusal.value.rule == "policy-feasibility"
    # the feasible set may read a value variable at the decision perch that
    # depends on no choice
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
            _text_with_line_of_b("c + W[>]/2"),
            r"(?s)(?=.*\bW\b)(?=.*\bB\b).*objective",
            id="duplicate-objective",
        ),
        pytest.param(
            CONSUMPTION.replace("!vlu", "!aux"),
            r"(?s)the objective is the right side of W, typed `!aux`.*type W `!vlu`",
            id="objective-of-an-auxiliary-variable",
        ),
    ],
)
def test_an_argmax_whose_objective_is_not_one_value_variable_is_refused(text, pattern):
    with pytest.raises(ConstructionError, match=pattern):
        elaborate_text(text, "consumption.bl")


@pytest.mark.parametrize(
    "text", [ONE_OBJECTIVE, EXPLICIT_POLICY], ids=["one-objective", "explicit-policy"]
)
def test_the_evaluation_writes_each_value_variable_at_the_decision_perch_at_the_policy(text):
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
def test_the_aggregation_writes_each_value_variable_at_the_decision_perch_at_the_chosen_control(
    text, c, expected
):
    builder = elaborate_text(text, "consumption.bl").builder["cntn", "dcsn"]
    m = 4.0
    with np.errstate(divide="raise", invalid="raise"):
        values = kernel_outputs(builder.kernels(), "Aggregation", **{"W≻": 4.0, "m": m, "c": c})
    assert (values["W∼"], values["B∼"]) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            _text_with_line_of_b("if m > 0 then 1/m else -1"), [-1.0, 0.5], id="partial-line"
        ),
        pytest.param(
            _text_with_line_of_b("if m > 0 then (1/m, m) else (-1, 0)")
            .replace("B : ℝ", "B : ℝ × ℝ")
            .replace("B[<] : ℝ", "B[<] : ℝ × ℝ"),
            [[-1.0, 0.0], [0.5, 2.0]],
            id="partial-product",
        ),
        pytest.param(_text_with_line_of_b("min((m, m + 1))"), [0.0, 2.0], id="tuple-minimum"),
        pytest.param(_text_with_line_of_b("max((m, m + 1))"), [1.0, 3.0], id="tuple-maximum"),
    ],
)
def test_a_value_variable_at_the_decision_perch_by_cases_or_by_extremum_is_evaluated_and_compiled(
    text, expected
):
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


SHOCK_DISTRIBUTION_BY_AGE = (
    CONSUMPTION.replace("@stage: consumption", "@stage: consumption\ny : ℝ\ny(_age) ~ N(_age, 1)")
    .replace("(k : ℝ) : !arvl", "(k : ℝ, y, age) : !arvl")
    .replace("m = k + 1", "m = k + y(age) + y[age]")
    .replace("(W[>] : ℝ @ !vlu, c)", "(W[>] : ℝ @ !vlu, age : ℝ @ !aux @ !cnst, c)")
    .replace("W[<] = W", "W[<] = E_{y}(W)")
)


def test_selecting_a_function_valued_variable_by_cases_does_not_call_it():
    text = (
        FUNCTION_VALUE.replace(
            "f : F @ !aux @ !cnst, c",
            "f : F @ !aux @ !cnst, g : F @ !aux @ !cnst, L : ℝ @ !aux @ !cnst, c",
        )
        .replace("B : ℝ @ !vlu", "B : F @ !aux @ !cnst")
        .replace("B[<] : ℝ @ !vlu", "B[<] : F @ !aux @ !cnst")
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


def test_a_function_valued_constant_is_called_at_the_choice():
    stage = elaborate_text(FUNCTION_VALUE, "consumption.bl")

    def utility(c):
        return c * c + 1

    values = kernel_outputs(
        stage.builder["cntn", "dcsn"].kernels(),
        "Aggregation",
        **{"W≻": 4, "f≻": utility, "m": 3, "c": 2},
    )
    assert values == {"W∼": 4, "B∼": 5}


def test_a_shock_probability_distribution_applied_at_two_different_constants_is_refused():
    text = (
        SHOCK_DISTRIBUTION_BY_AGE.replace("y[age]", "y[other_age]")
        .replace("(k : ℝ, y, age)", "(k : ℝ, y, age, other_age)")
        .replace(
            "age : ℝ @ !aux @ !cnst, c)",
            "age : ℝ @ !aux @ !cnst, other_age : ℝ @ !aux @ !cnst, c)",
        )
    )
    with pytest.raises(
        ConstructionError, match=r"(?s)(?=.*\by\b)(?=.*\bage\b)(?=.*\bother_age\b)"
    ):
        elaborate_text(text, "consumption.bl")


def test_a_shock_probability_distribution_applied_at_a_constant_reads_its_supplied_value():
    stage = elaborate_text(SHOCK_DISTRIBUTION_BY_AGE, "consumption.bl")
    inputs = {stage.cntn["age"].func: 6, stage.cntn["W"].func: lambda a: a}
    forward = stage.builder["arvl", "dcsn"].kernels(inputs=inputs)
    backward = stage.builder["dcsn", "arvl"].kernels(inputs=inputs)
    # Each spelling adds the same realized income of 7 to assets of 3.
    assert kernel_outputs(forward, "Pushforward", k=3, y=7, age=6) == {"m": 17}
    (extension,) = (piece for piece in forward.pieces if piece.kind == "ShockDraw")
    (expectation,) = (piece for piece in backward.pieces if piece.kind == "Expectation")
    for distribution in (forward.laws[extension.key], backward.laws[expectation.key]):
        (declaration,) = distribution.declarations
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
    with pytest.raises(ConstructionError, match=r"(?s)\bL\b.*\b2\b.*outside the declared set"):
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
        variables = [item.required.rsplit(":", 1)[-1] for item in route.components]
        observed[route.branch] = (
            route.status,
            [name for name in variables if name.startswith("L_")],
        )
    assert observed == {"work": ("certified", ["L_w"]), "retire": ("certified", ["L_r"])}


@pytest.mark.parametrize(
    ("later_stage", "connector", "status", "expected"),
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
            id="unpaired-kept-constant",
        ),
    ],
)
def test_a_connector_pairs_a_kept_constant_by_its_name_or_by_an_explicit_entry(
    later_stage, connector, status, expected
):
    trellis = elaborate_trellis(
        {
            "periods": [period({"consumption": later_stage}), period({"consumption": KEPT_BOUND})],
            "inter_connectors": [connector],
        }
    )
    (route,) = connection_report(trellis).routes
    assert route.status == status
    (bound,) = (component for component in route.components if component.required.endswith(":L"))
    assert (bound.supplied.rsplit(":", 1)[-1] if bound.supplied else None) == expected


@pytest.mark.filterwarnings("ignore:.*the file types the variable:FutureWarning")
@pytest.mark.parametrize(
    ("later_listing", "connector", "supplied"),
    [
        pytest.param("L[<]", {"a": "k"}, "L", id="a pair by equal names"),
        pytest.param("M[<]", {"a": "k", "L": "M"}, "M", id="an explicit pair"),
    ],
)
def test_a_connection_of_a_value_function_and_an_auxiliary_variable_is_reported_as_one_pair(
    later_listing, connector, supplied
):
    later_stage = KEPT_BOUND.replace("!aux", "!vlu").replace("L[<]", later_listing)
    trellis = elaborate_trellis(
        {
            "periods": [
                period({"consumption": later_stage}),
                period({"consumption": KEPT_BOUND}),
            ],
            "inter_connectors": [connector],
        }
    )
    report = connection_report(trellis)
    (route,) = report.routes
    (fault,) = (component for component in route.components if component.status != "compatible")
    assert (route.status, fault.status) == ("uncertified", "incompatible")
    assert (fault.required, fault.supplied) == (
        "consumption:function:cntn:L",
        f"consumption:function:arvl:{supplied}",
    )
    assert "periods[1].consumption types L[>] `!aux`" in fault.reason
    assert f"periods[0].consumption types {supplied}[<] `!vlu`" in fault.reason
    assert [item.rule for item in report.diagnostics] == ["route-incompatible"]


def test_a_pair_of_auxiliary_variables_without_a_state_route_is_reported_as_no_value_pair():
    trellis = elaborate_trellis(
        {
            "periods": [
                period({"consumption": KEPT_BOUND.replace("L[<]", "M[<]")}),
                period({"consumption": KEPT_BOUND}),
            ],
            "inter_connectors": [{"L": "M"}],
        }
    )
    (diagnostic,) = connection_report(trellis).diagnostics
    assert diagnostic.rule == "route-not-established"
    assert diagnostic.message.startswith(
        "the pair of variables sent backward periods[1].consumption.L → periods[0].consumption.M"
        " has no state route"
    )


def _text_with_utility(text):
    """`text` with the choice c in ℝ₊₊, the utility 𝑢(c) = -1/c in its value
    and its objective, and the feasible set (0, x)."""
    return (
        text.replace("c : ℝ₊ @ !ctrl", "c : ℝ₊₊ @ !ctrl")
        .replace("Γ_c(x : ℝ) := [0, x]", "Γ_c(x : ℝ) := (0, x)\n𝑢(c : ℝ₊₊) := -1/c")
        .replace("c + W[>]/2", "𝑢(c) + W[>]/2")
        .replace("cp + W[>]/2", "𝑢(cp) + W[>]/2")
    )


def _specified_stage(text, methods):
    """The specified version of `text`: the methods text `methods`, an empty
    calibration, and the settings extra_grid 0, a_min 0, a_max 2 and n_a 3."""
    return (
        methodize(
            elaborate_text(text, "consumption.bl"), {"text": methods, "origin": "methods.bl"}
        )
        .bind({"calibration": {}})
        .bind({"settings": {"extra_grid": 0, "a_min": 0, "a_max": 2, "n_a": 3}})
    )


def test_a_savings_grid_bounded_by_a_kept_constant_starts_at_its_supplied_value():
    text = (
        _text_with_utility(KEPT_BOUND)
        .replace("[id=policy, (W[>])", "[id=policy, (W[>], L)")
        .replace("Γ_c(x : ℝ) := (0, x)", "Γ_c(x : ℝ) := {c : ℝ₊₊ | c < x - L}")
    )
    stage = _specified_stage(text, EGM.replace("a=(a_min,", "a=(L + extra_grid,"))
    policy = stage.dcsn.builder.policy
    assert "L" in policy.kernels().grids["policy"].reason
    bound, value = stage.cntn["L"].func, stage.cntn["W"].func
    first = policy.kernels(inputs={bound: -2, value: lambda _a: 0.0})
    second = policy.kernels(inputs={bound: -4, value: lambda _a: 0.0})
    assert first.grids["policy"].points == ((-2.0,), (0.0,), (2.0,))
    assert second.grids["policy"].points == ((-4.0,), (-1.0,), (2.0,))


def test_savings_grid_includes_the_zero_consumption_limit():
    stage = _specified_stage(_text_with_utility(CONSUMPTION), EGM)
    record = stage.dcsn.builder.policy.kernels()
    values = kernel_outputs(
        record, "grid:Aggregation", **{"a": 0.0, "W≻": -1.0, "D_{a}W≻": math.inf}
    )
    assert values == {"c≻": 0.0, "m≻": 0.0}
    (condition,) = (item for item in stage.obligations() if item.condition == "euler-eligibility")
    assert re.search(r"\binfinite\b|\+∞|∞\]", condition.explanation)


HUMAN_WEALTH_TEXT = """\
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
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h[>] : ℝ₊ @ !aux @ !cnst, c) : !cntn
    -> (V : ℝ @ !vlu, h : ℝ₊ @ !aux @ !cnst) : !dcsn] {
    V = 𝑢(c) + β*V[>]
    h = 1 + h[>]
}
[id=dcsn_to_arvl, (V, h) : !dcsn -> (V[<] : ℝ @ !vlu, h[<] : ℝ₊ @ !aux @ !cnst) : !arvl] {
    V[<] = Γ^(1-ρ) * V
    h[<] = h*Γ/R
}
[id=policy, (V[>], h[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{cp : Γ_c(m)}(𝑢(cp) + β*V[>])
}
"""


@pytest.mark.filterwarnings("ignore:.*the file types the variable:FutureWarning")
def test_a_stage_gives_the_same_equations_with_its_constant_typed_as_an_auxiliary_variable():
    typed_as_value = HUMAN_WEALTH_TEXT.replace("!aux @ !cnst", "!vlu @ !cnst")
    as_value, as_auxiliary = (
        elaborate_text(text, "perfect_foresight.bl").builder
        for text in (typed_as_value, HUMAN_WEALTH_TEXT)
    )
    assert str(as_auxiliary.bwd.math) == str(as_value.bwd.math)
    assert str(as_auxiliary.fwd.math) == str(as_value.fwd.math)
    for block in ("cntn_to_dcsn", "dcsn_to_arvl", "policy"):
        assert str(as_auxiliary[block].kernels()) == str(as_value[block].kernels())


def _discounted_income(remaining):
    """The sum of (51/52)^j over the periods j = 0, ..., `remaining`."""
    ratio = 51 / 52
    return math.fsum(ratio**j for j in range(remaining + 1))


@pytest.fixture(scope="module")
def human_wealth():
    """The calibrated stage of `HUMAN_WEALTH_TEXT` and its kernel records
    from continuation to decision and from decision to arrival."""
    stage = elaborate_text(HUMAN_WEALTH_TEXT, "perfect_foresight.bl").bind(
        {"calibration": {"β": 1 / 1.04, "ρ": 2, "R": 1.04, "Γ": 1.02}}
    )
    return stage, stage.builder["cntn", "dcsn"].kernels(), stage.builder["dcsn", "arvl"].kernels()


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
def test_human_wealth_equals_discounted_future_income(human_wealth, start, periods, expected):
    stage, to_decision, to_arrival = human_wealth
    inputs = stage.dcsn.builder.policy.signature().inputs
    assert {
        wire.identity.field: tuple(coordinate.field for coordinate in wire.sort.coordinates)
        for wire in inputs
    } == {"V": ("a",), "h": ()}
    assert not stage.diagnostics()["unread_inputs"]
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
