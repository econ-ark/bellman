"""The values of derived parameters at a calibration: the value of a
definition and the order of evaluation, the branch that a definition by cases
chooses, infinite values and the declared sets that hold them, the conditions
that such values give, the kernels that compute the values, the natural
borrowing limit in the buffer-stock stage of the tests, and the definitions
listing, the sheet and a card that print derived parameters.

The perfect-foresight stage of these tests is the one of
`bellman.refusal_examples`."""

import functools
import json
import math
import warnings

import numpy
import pytest
from application_files import (
    BUFFER_STOCK_BASELINE_CALIBRATION,
    MARKET_RESOURCES,
    PERFECT_FORESIGHT_CALIBRATION,
    consumption_at_human_wealth,
)
from stage_builders import (
    calibration_refusal_sentence,
    declared_set_of,
    methodized_by,
    stage_from_text,
    undecided_memberships,
)
from stage_texts import (
    BUFFER_STOCK_FEASIBLE_SET_LINE,
    GROWTH_LINE,
    HUMAN_WEALTH_DEFINITION,
    HUMAN_WEALTH_RIGHT_SIDE_BY_CASES,
    RESOURCES_LINE,
    ZERO_DRAW_PROBABILITY_LINE,
    buffer_stock_text,
    changed,
    perfect_foresight_text,
)

from bellman.native.predicates import Member
from bellman.refusal_examples import EXPLICIT_POLICY
from bellman.refusals import ConstructionError
from bellman.stage.calibration_requirements import declared_set_terms, membership, predicate_value
from bellman.syntax import terms

# human wealth by cases, on a declared set that holds the infinity of its
# second branch
BY_CASES = f"h : ℝ_{{+∞}} := {HUMAN_WEALTH_RIGHT_SIDE_BY_CASES}"


# human wealth by cases with a finite second branch
FINITE = "h := if Γ < R then 1/(1 - Γ/R) else 1000"


# the second branch has no real value at ρ = 2, where it divides by zero, nor
# at ρ = 5/2, where it takes the square root of a negative number
UNDEFINED = "h := if Γ < R then 1/(1 - Γ/R) else 1/(ρ - 2) + (ρ - 3)^(1/2)"


# human wealth with a floor on its divisor, which the calibration does not
# reach: 1 - Γ/R = 1/52 exceeds 1/100
FLOORED = "h := 1/max(1 - Γ/R, 1/100, 1/200)"


# two parameters that a calibration gives as integers, N = 2 and M = 4
INTEGERS = "h := max(N, M)^(-1)"


# max and min of two integers written as numbers, under a negative integer
# power
MAX_OF_INTEGERS = "h := max(1, 2)^(-1)"
MIN_OF_INTEGERS = "h := min(2, 4)^(-2)"


# a definition by cases whose two branches are integers, under a negative
# integer power: h is 1/2 where Γ < R and 1/3 otherwise
INTEGER_BRANCHES = "h0 := if Γ < R then 2 else 3\nh := h0^(-1)"


# the same two branches under arithmetic that is exact in integers and rounds
# in floats: (h0^60 + 1) - h0^60 is 1 in integers and 0 in floats, and the
# calibrated stage, whose value of h0 is a float, gives h the value 1/(1 - Γ/R)
EXACT_INTEGERS = "h0 := if Γ < R then 2 else 3\nh := (h0^60 + 1) - h0^60 + 1/(1 - Γ/R)"


def declarations_and_first_block(text):
    """A stage text up to its block `dcsn_to_cntn`: its declarations and its
    first block, whose encoding is small."""
    return text[: text.index("[id=dcsn_to_cntn")]


def perfect_foresight_stage(*lines, changes=(), first_block_alone=False):
    """The symbolic stage of the perfect-foresight text with `lines` after the
    growth factor and `changes` made, whole or with its first block alone."""
    declared = "".join(line + "\n" for line in lines)
    text = perfect_foresight_text((GROWTH_LINE, GROWTH_LINE + declared), *changes)
    return stage_from_text(declarations_and_first_block(text) if first_block_alone else text)


def condition_of_the_definition(stage, name):
    """The one condition that a stage records for the definition of the
    derived parameter `name`."""
    (owned,) = [
        item
        for item in stage.obligations()
        if item.entries and str(item.entries[0]).endswith(f":derived:{name}")
    ]
    return owned


@pytest.fixture(scope="module")
def cached_perfect_foresight_stage():
    """`cached_perfect_foresight_stage(*lines, changes=())`: the stage that
    `perfect_foresight_stage` makes, made once for each set of arguments."""
    return functools.cache(perfect_foresight_stage)


@pytest.fixture(scope="module")
def human_wealth_stage(cached_perfect_foresight_stage):
    """`human_wealth_stage(definition)`: the symbolic perfect-foresight stage
    with `definition` as human wealth, and N and M on ℤ for `INTEGERS`."""

    def make(definition):
        integer_lines = ("N : ℤ", "M : ℤ") if definition == INTEGERS else ()
        return cached_perfect_foresight_stage(
            *integer_lines, changes=((HUMAN_WEALTH_DEFINITION, definition),)
        )

    return make


@pytest.fixture(scope="module")
def versions_of_human_wealth_by_cases(human_wealth_stage):
    """The stage of human wealth `BY_CASES`, symbolic and calibrated at a
    finite and at an infinite value, by name."""
    symbolic = human_wealth_stage(BY_CASES)
    return {
        "symbolic": symbolic,
        "finite": symbolic.bind(PERFECT_FORESIGHT_CALIBRATION),
        "infinite": symbolic.bind({**PERFECT_FORESIGHT_CALIBRATION, "Γ": 1.04}),
    }


# R = 1.04 and Γ = 1.02 at the calibration, so that 1 - Γ/R is 1/52
@pytest.mark.parametrize(
    "definition, change, expected",
    [
        pytest.param(BY_CASES, {}, 52.0, id="by cases, first branch"),
        pytest.param(BY_CASES, {"Γ": 1.05}, math.inf, id="by cases, growth above interest"),
        pytest.param(FINITE, {}, 52.0, id="a finite branch, first branch"),
        pytest.param(FINITE, {"Γ": 1.04}, 1000.0, id="a finite branch, growth equal to interest"),
        pytest.param(FINITE, {"Γ": 1.05}, 1000.0, id="a finite branch, growth above interest"),
        pytest.param("h := if Γ <= R then 1 else 2", {}, 1.0, id="at most"),
        pytest.param("h := if Γ = R then 1 else 2", {}, 2.0, id="equal to"),
        pytest.param("h := if Γ >= R then 1 else 2", {}, 2.0, id="at least"),
        pytest.param("h : ℝ_{-∞} := if Γ > R then 1 else -inf", {}, -math.inf, id="minus inf"),
        pytest.param(
            "h := if R - Γ > 1 then 1 else if R - Γ > 0 then 2 else 3", {}, 2.0, id="nested"
        ),
        pytest.param(
            "h := if max(Γ, R) = R then min(Γ, R) else log(R)",
            {},
            1.02,
            id="min, max and log in the test of the conditional and a branch",
        ),
        pytest.param(INTEGER_BRANCHES, {}, 1 / 2, id="integer branches, first branch"),
        pytest.param(
            INTEGER_BRANCHES, {"Γ": 1.04}, 1 / 3, id="integer branches, growth equal to interest"
        ),
        pytest.param(
            INTEGER_BRANCHES, {"Γ": 1.05}, 1 / 3, id="integer branches, growth above interest"
        ),
        pytest.param(
            EXACT_INTEGERS, {}, 52.0, id="integer branches in floating point, first branch"
        ),
        # h0 = 3 gives h = 1/(1 - 1.05/1.04) = -104
        pytest.param(
            EXACT_INTEGERS,
            {"Γ": 1.05},
            -104.0,
            id="integer branches in floating point, second branch",
        ),
        pytest.param(FLOORED, {}, 52.0, id="max of three"),
        pytest.param(MAX_OF_INTEGERS, {}, 0.5, id="max of two integers"),
        pytest.param(MIN_OF_INTEGERS, {}, 0.25, id="min of two integers"),
        pytest.param(INTEGERS, {"N": 2, "M": 4}, 0.25, id="max of two integer parameters"),
        pytest.param("h := sqrt(R)", {"R": 4.0}, 2.0, id="the square root"),
        pytest.param("h := abs(R - 5)", {"R": 4.0}, 1.0, id="the absolute value"),
    ],
)
def test_parameterization_computes_human_wealth_from_its_definition_and_keeps_no_value_of_it(
    definition, change, expected, human_wealth_stage
):
    values = {**PERFECT_FORESIGHT_CALIBRATION, **change}
    calibrated = human_wealth_stage(definition).bind(values)
    assert calibrated.par["h"].value == pytest.approx(expected)
    assert "h" not in calibrated.bindings.calibration


# θ_min = 0.3 and ξ_u = 0.1, and 1 - Γ/R is 1/52
@pytest.mark.parametrize(
    "definition, expected",
    [
        pytest.param("x := min(ξ_u, θ_min)", 0.1, id="the least of two"),
        pytest.param("x := max(ξ_u, θ_min)", 0.3, id="the greatest of two"),
        pytest.param("x := min(θ_min, ξ_u, 1/R)", 0.1, id="the least of three"),
        pytest.param("x := max(θ_min, ξ_u, 1/R)", 1 / 1.04, id="the greatest of three"),
        pytest.param("x := min(ξ_u)", 0.1, id="min of one argument"),
        pytest.param("x := 1/max(1 - Γ/R, 1/2)", 2.0, id="a floor on a divisor"),
        pytest.param("x := -min(ξ_u, θ_min)*log(exp(2))", -0.2, id="min with log and exp"),
        pytest.param("x := max(h, 60) - min(h, 60)", 8.0, id="min and max of human wealth"),
    ],
)
def test_min_and_max_take_the_least_and_greatest_argument_and_the_calibration_keeps_no_value_of_x(
    definition, expected
):
    stage = perfect_foresight_stage("θ_min : (0, 1]", "ξ_u : ℝ₊", definition)
    calibrated = stage.bind({**PERFECT_FORESIGHT_CALIBRATION, "θ_min": 0.3, "ξ_u": 0.1})
    assert calibrated.par["x"].value == pytest.approx(expected)
    assert "x" not in calibrated.bindings.calibration


@pytest.mark.parametrize(
    "reading, finite_value",
    [
        pytest.param("1 - h", -51.0, id="in a formula"),
        pytest.param("-h", -52.0, id="under a sign"),
        pytest.param("max(h, 60)", 60.0, id="in a call"),
        pytest.param("if h > 60 then 1 else 0", 0.0, id="in the test of a conditional"),
        pytest.param(
            "if Γ < R then 1 else h",
            1.0,
            id="as the branch that the test of the conditional chooses",
        ),
        pytest.param("h", 52.0, id="as the whole right side"),
    ],
)
def test_a_definition_that_reads_an_infinite_value_has_no_value(
    reading, finite_value, derived_parameter_stages
):
    change = (HUMAN_WEALTH_DEFINITION, f"{BY_CASES}\nw := {reading}")
    values = derived_parameter_stages.calibration
    calibrated = derived_parameter_stages.stage(change).bind({"calibration": values})
    assert calibrated.par["w"].value == pytest.approx(finite_value)
    with pytest.raises(ConstructionError) as refused:
        derived_parameter_stages.stage(change).bind({"calibration": {**values, "Γ": 1.04}})
    error = refused.value
    # w is defined on line 9, after the definition of h
    assert (error.rule, error.address) == (
        "derived-parameter",
        f"{derived_parameter_stages.origin}:9",
    )
    assert (
        f"the derived parameter w, defined as `{reading}`, has no value: the value inf "
        "of h is no finite number; "
    ) in error.message
    assert error.write == "Write parameter values at which the definition of w has a value"


@pytest.fixture(scope="module")
def stage_with_min_in_a_bound_and_max_in_a_definition():
    """The perfect-foresight stage with a parameter b declared on a set whose
    bound calls min, and q := max(β, R) on the declared set (0, 3)."""
    return perfect_foresight_stage("b : ℝ₊₊ @ (0, min(R, 2))", "q : (0, 3) := max(β, R)")


def test_a_bound_that_calls_min_is_decided_at_parameterization(
    stage_with_min_in_a_bound_and_max_in_a_definition,
):
    values = {**PERFECT_FORESIGHT_CALIBRATION, "b": 1.0}
    assert (
        undecided_memberships(stage_with_min_in_a_bound_and_max_in_a_definition.bind(values)) == []
    )
    assert (
        "the condition b < min(R, 2) of the declared set at R = 1.04"
        in calibration_refusal_sentence(
            stage_with_min_in_a_bound_and_max_in_a_definition, {**values, "b": 1.5}
        )
    )


@pytest.mark.parametrize(
    "version, status",
    [
        pytest.param("symbolic", "required", id="symbolic"),
        pytest.param("finite", "established", id="a finite value"),
        pytest.param("infinite", "established", id="the infinite value"),
    ],
)
def test_a_definition_with_an_infinite_branch_owns_the_condition_of_a_value_in_its_set(
    version, status, versions_of_human_wealth_by_cases
):
    owned = condition_of_the_definition(versions_of_human_wealth_by_cases[version], "h")
    assert (owned.condition, owned.status) == ("arithmetic-definedness", status)
    assert owned.explanation == (
        f"The derived parameter h, defined as `{HUMAN_WEALTH_RIGHT_SIDE_BY_CASES}`, must have a "
        "value in ℝ_{+∞} at the calibration."
    )


@pytest.mark.parametrize(
    "definition, printed",
    [
        pytest.param(
            BY_CASES,
            f"h = inf : ℝ_{{+∞}} := {HUMAN_WEALTH_RIGHT_SIDE_BY_CASES}",
            id="the reals with the infinity",
        ),
        pytest.param(
            f"h : (0, inf] := {HUMAN_WEALTH_RIGHT_SIDE_BY_CASES}",
            f"h = inf : (0, inf] := {HUMAN_WEALTH_RIGHT_SIDE_BY_CASES}",
            id="an interval closed at infinity",
        ),
    ],
)
def test_the_record_of_a_definition_by_cases_prints_its_infinite_value_with_its_set(
    definition, printed, human_wealth_stage
):
    infinite = human_wealth_stage(definition).bind({**PERFECT_FORESIGHT_CALIBRATION, "Γ": 1.04})
    assert str(infinite.par["h"]) == printed


@pytest.mark.parametrize(
    "definition, phrases",
    [
        pytest.param(
            BY_CASES,
            ("h  ∈ ℝ_{+∞},  := if Γ < R then 1/(1 − Γ/R) else ∞", "= ∞"),
            id="the reals with the infinity",
        ),
        pytest.param(
            f"h : (0, inf] := {HUMAN_WEALTH_RIGHT_SIDE_BY_CASES}",
            ("  h  ∈ (0, ∞],  := if Γ < R then 1/(1 − Γ/R) else ∞\n     = ∞\n",),
            id="an interval closed at infinity",
        ),
    ],
)
def test_the_card_of_a_calibrated_definition_prints_an_infinite_value_as_infinity(
    definition, phrases, human_wealth_stage
):
    infinite = human_wealth_stage(definition).bind({**PERFECT_FORESIGHT_CALIBRATION, "Γ": 1.04})
    card = str(infinite.definitions["perfect_foresight:derived:h"].math)
    assert [phrase for phrase in phrases if phrase not in card] == []


# debt on ℝ₊ bounded by human wealth
DEBT = "debt : ℝ₊ @ [0, h)"


# human wealth declared on ℝ_{+∞}, the real numbers with positive infinity
# adjoined, with no definition
H_DECLARED = "h : ℝ_{+∞}"


# debt on ℝ bounded by human wealth: its condition refuses a negative debt
DEBT_ON_THE_REALS = "debt : ℝ @ [0, h)"


@pytest.mark.parametrize(
    "definition, change, expected, phrases",
    [
        pytest.param(BY_CASES, {"debt": 10.0}, 52.0, None, id="admitted, derived, finite"),
        pytest.param(
            BY_CASES, {"Γ": 1.04, "debt": 1e6}, math.inf, None, id="admitted, derived, infinite"
        ),
        pytest.param(
            H_DECLARED, {"h": math.inf, "debt": 1e6}, math.inf, None, id="admitted, declared"
        ),
        # in floating point 1/(1 - 1.02/1.04) is 51.999…, which the sentence
        # prints in full
        pytest.param(
            BY_CASES,
            {"debt": 60.0},
            None,
            ("parameter 'debt'", "the condition debt < h of the declared set at h = 51.99"),
            id="refused, derived, debt above a finite h",
        ),
    ],
)
def test_an_endpoint_that_is_the_bare_name_of_a_parameter_reads_as_its_value_finite_or_infinite(
    definition, change, expected, phrases, cached_perfect_foresight_stage
):
    stage = cached_perfect_foresight_stage(
        DEBT_ON_THE_REALS, changes=((HUMAN_WEALTH_DEFINITION, definition),)
    )
    values = {**PERFECT_FORESIGHT_CALIBRATION, **change}
    if phrases is None:
        calibrated = stage.bind(values)
        assert calibrated.par["h"].value == pytest.approx(expected)
        assert undecided_memberships(calibrated) == []
    else:
        sentence = calibration_refusal_sentence(stage, values)
        assert [phrase for phrase in phrases if phrase not in sentence] == []


@pytest.mark.parametrize(
    "debt, definition, change, reason",
    [
        pytest.param(debt, definition, change, reason, id=f"{part}, {kind} h")
        for debt, part, reason in (
            (DEBT_ON_THE_REALS, "on the reals", "does not satisfy the condition debt >= 0"),
            (DEBT, "on the positive reals", "lies outside the declared set ℝ₊"),
        )
        # Γ = R = 1.04 gives h = inf
        for definition, change, kind in (
            (BY_CASES, {"Γ": 1.04}, "derived"),
            (H_DECLARED, {"h": math.inf}, "declared"),
        )
    ],
)
def test_a_negative_debt_is_refused_by_the_first_of_its_two_sets_that_excludes_it(
    debt, definition, change, reason, cached_perfect_foresight_stage
):
    stage = cached_perfect_foresight_stage(debt, changes=((HUMAN_WEALTH_DEFINITION, definition),))
    values = {**PERFECT_FORESIGHT_CALIBRATION, **change, "debt": -1.0}
    phrases = ("parameter 'debt'", f"the value -1.0 {reason}")
    sentence = calibration_refusal_sentence(stage, values)
    assert [phrase for phrase in phrases if phrase not in sentence] == []


@pytest.mark.parametrize(
    "lines, changes, change",
    [
        pytest.param(
            ("w : (h, inf)",), ((HUMAN_WEALTH_DEFINITION, BY_CASES),), {"Γ": 1.04}, id="derived"
        ),
        pytest.param(("T : ℝ̄", "w : (T, inf)"), (), {"T": math.inf}, id="declared"),
    ],
)
def test_an_interval_whose_lower_endpoint_is_the_infinity_holds_no_number(lines, changes, change):
    stage = perfect_foresight_stage(*lines, changes=changes)
    values = {**PERFECT_FORESIGHT_CALIBRATION, **change, "w": 1e6}
    assert "the value 1000000.0 lies outside the declared set" in calibration_refusal_sentence(
        stage, values
    )


@pytest.fixture(scope="module")
def stage_with_two_named_sets():
    """The perfect-foresight stage with T declared on the extended reals, a
    named set of extended reals and a named interval."""
    return perfect_foresight_stage("T : ℝ̄", "Xe := {x : ℝ̄ | x >= 0}", "Xr := [0, inf)")


# each form of a set, a name for it, and whether it holds the infinity and
# the negative infinity, None where neither `membership` nor
# `predicate_value` decides
INFINITIES_HELD = (
    ("ℝ", "the reals", (False, False)),
    ("ℝ₊₊", "the positive reals", (False, False)),
    ("ℤ", "the integers", (False, False)),
    ("ℝ̄", "the extended reals", (True, True)),
    ("ℝ_{+∞}", "the reals with the infinity", (True, False)),
    ("ℝ_{-∞}", "the reals with the negative infinity", (False, True)),
    ("ℝ_{±∞}", "the reals with both infinities", (True, True)),
    ("(0, inf)", "an interval open at infinity", (False, False)),
    ("(0, inf]", "an interval closed at infinity", (True, False)),
    ("[-inf, 0)", "an interval closed at the negative infinity", (False, True)),
    ("[-inf, inf]", "the closed extended interval", (True, True)),
    ("(0, T]", "an interval closed at a parameter at infinity", (True, False)),
    ("(0, T)", "an interval open at a parameter at infinity", (False, False)),
    ("{1, …, 5}", "a range of integers", (False, False)),
    ("ℝ̄ @ (0, inf)", "the extended reals with a condition open at infinity", (False, False)),
    ("ℝ̄ @ (0, inf]", "the extended reals with a condition closed at infinity", (True, False)),
    ("(0, 1) \\/ (1, inf]", "a union closed at infinity", (True, False)),
    ("ℝ̄ \\ (0, inf]", "the extended reals less an interval closed at infinity", (False, True)),
    ("ℝ \\ {0}", "the reals less zero", (False, False)),
    ("Xe", "a named set of extended reals", (True, False)),
    ("Xr", "a named interval open at infinity", (False, False)),
    ("Foo", "an undefined name", (None, None)),
)


@pytest.mark.parametrize(
    "written, value, answer",
    [
        *[
            pytest.param(written, infinity, answer, id=f"{words}, {sign}")
            for written, words, held in INFINITIES_HELD
            for infinity, answer, sign in zip(
                (math.inf, -math.inf), held, ("the infinity", "the negative infinity")
            )
        ],
        *[
            pytest.param(written, 5.0, True, id=f"{words}, a finite number")
            for written, words, _ in INFINITIES_HELD
            if written in ("ℝ̄", "ℝ_{+∞}", "ℝ_{-∞}", "ℝ_{±∞}")
        ],
    ],
)
def test_membership_and_the_value_of_a_condition_give_one_answer_at_an_infinity_or_a_number(
    written, value, answer, stage_with_two_named_sets
):
    at = {**PERFECT_FORESIGHT_CALIBRATION, "T": math.inf}
    declared_set = declared_set_of(f"x : {written}")
    definitions = {key: held.record for key, held in stage_with_two_named_sets.definitions.items()}
    judged = membership(stage_with_two_named_sets, definitions, declared_set, value, at)[0]
    assert (judged if judged in (True, False) else None) is answer
    predicate = Member(terms.Sym(terms.Constant("w")), declared_set)
    named = declared_set_terms(stage_with_two_named_sets)
    assert predicate_value(predicate, {**at, "w": value}, named).value is answer


# h by cases and h declared on ℝ_{+∞}, each with the calibrations at which h
# is infinite and 52, and the words that name its infinite value
INFINITE_HUMAN_WEALTH = (
    (
        "derived h",
        BY_CASES,
        {"Γ": 1.04},
        {},
        f"h = inf (the derived parameter h := {HUMAN_WEALTH_RIGHT_SIDE_BY_CASES})",
    ),
    ("declared h", H_DECLARED, {"h": math.inf}, {"h": 52.0}, "h = inf"),
)


# the declared set of debt is ℝ₊ @ (0, bound), and ℝ @ (-inf, -h) for the
# bound -h, which lies below zero
@pytest.mark.parametrize(
    "bound, declared, definition, at_infinity, infinite_value_words",
    [
        pytest.param(
            bound,
            f"ℝ @ (-inf, {bound})" if bound == "-h" else f"ℝ₊ @ (0, {bound})",
            definition,
            at_infinity,
            infinite_value_words,
            id=f"{words}, {kind}",
        )
        for bound, words in (
            ("2*h", "twice h"),
            ("h + 1", "h plus one"),
            ("h/2", "half of h"),
            ("max(h, 1)", "max of h and one"),
            ("-h", "minus h"),
        )
        for kind, definition, at_infinity, _, infinite_value_words in INFINITE_HUMAN_WEALTH
    ],
)
def test_a_bound_that_computes_with_a_name_valued_at_an_infinity_has_no_value(
    bound, declared, definition, at_infinity, infinite_value_words
):
    stage = perfect_foresight_stage(
        f"debt : {declared}", changes=((HUMAN_WEALTH_DEFINITION, definition),)
    )
    sentence = calibration_refusal_sentence(
        stage, {**PERFECT_FORESIGHT_CALIBRATION, **at_infinity, "debt": 1.0}
    )
    phrases = (
        "parameter 'debt'",
        f"the bound `{bound}` of the declared set {declared} has no value at "
        f"{infinite_value_words}: the "
        "value inf of h is no finite number; a declared set is defined at the values only where "
        "each of its bounds has a value; ",
    )
    assert [phrase for phrase in phrases if phrase not in sentence] == [], sentence


@pytest.mark.parametrize(
    "bound, definition, at_infinity, at_finite",
    [
        pytest.param(bound, definition, at_infinity, at_finite, id=f"{words}, {kind}")
        for bound, words in (
            ("2*inf", "twice the infinity"),
            ("max(inf, 1)", "max of the infinity and one"),
        )
        for kind, definition, at_infinity, at_finite, _ in INFINITE_HUMAN_WEALTH
    ],
)
def test_a_bound_that_computes_with_inf_is_refused_with_advice_whether_h_is_infinite_or_finite(
    bound, definition, at_infinity, at_finite
):
    declared = f"ℝ₊ @ (0, {bound})"
    reason = "has no value: it computes with `inf`, and no arithmetic of infinities is defined"
    stage = perfect_foresight_stage(
        f"debt : {declared}", changes=((HUMAN_WEALTH_DEFINITION, definition),)
    )
    sentence = calibration_refusal_sentence(
        stage, {**PERFECT_FORESIGHT_CALIBRATION, **at_infinity, "debt": 1.0}
    )
    phrases = (
        "parameter 'debt'",
        f"the bound `{bound}` of the declared set {declared} {reason}; a declared set is "
        "defined at the values only where each of its bounds has a value; ",
    )
    assert [phrase for phrase in phrases if phrase not in sentence] == [], sentence
    assert sentence.endswith("; write another bound"), sentence
    sentence_at_a_finite_value = calibration_refusal_sentence(
        stage, {**PERFECT_FORESIGHT_CALIBRATION, **at_finite, "debt": 1.0}
    )
    assert reason in sentence_at_a_finite_value and sentence_at_a_finite_value.endswith(
        "; write another bound"
    ), sentence_at_a_finite_value


def test_a_value_of_a_setting_is_refused_at_settingization_where_the_bound_of_its_set_has_no_value(
    human_wealth_stage,
):
    methodized = methodized_by(human_wealth_stage(BY_CASES), "tol : (0, h + 1)\n").bind(
        {**PERFECT_FORESIGHT_CALIBRATION, "Γ": 1.04}
    )
    with pytest.raises(ConstructionError) as refused:
        methodized.bind({"tol": 0.5})
    assert refused.value.rule == "setting-outside-set"
    assert "the bound `h + 1` of the declared set (0, h + 1) has no value" in refused.value.message


def test_a_key_inf_of_a_calibration_source_is_no_name_of_a_stage():
    stray = perfect_foresight_stage("debt : ℝ₊ @ (0, 2*inf)")
    values = {**PERFECT_FORESIGHT_CALIBRATION, "debt": 1.0, "inf": 3.0}
    assert "it computes with `inf`" in calibration_refusal_sentence(stray, values)


def test_a_key_inf_of_a_settings_source_is_no_name_of_a_stage():
    methodized = methodized_by(perfect_foresight_stage(), "tol : (0, 2*inf)\n").bind(
        PERFECT_FORESIGHT_CALIBRATION
    )
    with pytest.raises(ConstructionError) as refused:
        methodized.bind({"tol": 0.5, "inf": 3.0})
    assert "it computes with `inf`" in refused.value.message


# the law of motion of resources with h added and taken away, so that the
# line computes with human wealth
COMPUTES_WITH_H = (RESOURCES_LINE, "    m = R_n*k + 1 + h - h           :: [id=market_resources]")


@pytest.fixture(scope="module")
def resources_line_stage():
    """`resources_line_stage(definition)`: the symbolic stage with `definition`
    as h and the line `COMPUTES_WITH_H`."""

    @functools.cache
    def make(definition):
        return stage_from_text(
            perfect_foresight_text((HUMAN_WEALTH_DEFINITION, definition), COMPUTES_WITH_H)
        )

    return make


def conditions_of_the_resources_line(stage):
    """The conditions that `stage` records for the line of resources, each as
    its name and its explanation."""
    return sorted(
        (item.condition, item.explanation)
        for item in stage.obligations()
        if "arvl_to_dcsn" in item.explanation
    )


@pytest.mark.parametrize(
    "definition, declaration",
    [
        pytest.param(BY_CASES, H_DECLARED, id="by cases on the reals with the infinity"),
        pytest.param(
            "h : (0, inf] := 1/(1 - Γ/R)",
            "h : (0, inf]",
            id="a formula on an interval closed at infinity",
        ),
    ],
)
def test_a_line_that_reads_a_derived_parameter_whose_set_may_hold_an_infinity_owns_its_conditions(
    definition, declaration, resources_line_stage
):
    owned = conditions_of_the_resources_line(resources_line_stage(definition))
    assert owned != []
    assert owned == conditions_of_the_resources_line(resources_line_stage(declaration))


@pytest.mark.parametrize(
    "definition",
    [
        pytest.param(HUMAN_WEALTH_DEFINITION, id="no declared set"),
        pytest.param("h : (0, 100) := 1/(1 - Γ/R)", id="a finite interval"),
        # a set of extended reals whose condition excludes both infinities
        # holds neither
        pytest.param(
            "h : ℝ̄ @ (0, 100) := 1/(1 - Γ/R)", id="the extended reals with a finite condition"
        ),
    ],
)
def test_a_line_that_reads_a_derived_parameter_whose_set_holds_no_infinity_owns_no_condition(
    definition, resources_line_stage
):
    conditions_by_cases = conditions_of_the_resources_line(resources_line_stage(BY_CASES))
    assert conditions_by_cases != []
    assert conditions_of_the_resources_line(resources_line_stage(definition)) == []


def test_a_line_that_reads_human_wealth_by_cases_owns_the_conditions_of_defined_arithmetic(
    resources_line_stage,
):
    owned = conditions_of_the_resources_line(resources_line_stage(BY_CASES))
    assert (
        "finite-real-arithmetic",
        "The operands of Sub at arvl_to_dcsn.market_resources must have a defined result.",
    ) in owned
    assert (
        "numeric-domain-compatibility",
        "The set ℝ_{+∞} used in arithmetic at arvl_to_dcsn.market_resources must be numeric.",
    ) in owned


def test_the_conditions_of_a_line_stay_required_at_an_infinite_value(resources_line_stage):
    at_infinity = resources_line_stage(BY_CASES).bind({**PERFECT_FORESIGHT_CALIBRATION, "Γ": 1.04})
    assert {
        item.status for item in at_infinity.obligations() if "market_resources" in item.explanation
    } == {"required"}


def test_a_power_of_an_infinite_value_is_refused_without_calling_h_greater_than_zero_false():
    power = (RESOURCES_LINE, "    m = R_n*k + h^(1/2)             :: [id=market_resources]")
    stage_with_a_root_of_h = stage_from_text(
        perfect_foresight_text((HUMAN_WEALTH_DEFINITION, BY_CASES), power)
    )
    assert stage_with_a_root_of_h.bind(PERFECT_FORESIGHT_CALIBRATION).par["h"].value == (
        pytest.approx(52.0)
    )
    sentence = calibration_refusal_sentence(
        stage_with_a_root_of_h, {**PERFECT_FORESIGHT_CALIBRATION, "Γ": 1.04}
    )
    assert "calibration h = inf makes" in sentence and "h > 0 false" not in sentence


@pytest.fixture(scope="module")
def encoded_versions():
    """Stages with the first block alone: debt bounded by h by cases, symbolic,
    at a finite and at an infinite h, and a stage whose h calls min and max."""
    small = perfect_foresight_stage(
        DEBT, changes=((HUMAN_WEALTH_DEFINITION, BY_CASES),), first_block_alone=True
    )
    values = PERFECT_FORESIGHT_CALIBRATION
    return {
        "symbolic": small,
        "finite": small.bind({**values, "debt": 10.0}),
        "infinite": small.bind({**values, "Γ": 1.04, "debt": 1e6}),
        "min and max": perfect_foresight_stage(
            changes=((HUMAN_WEALTH_DEFINITION, "h := max(min(Γ, R), 1/2)"),),
            first_block_alone=True,
        ),
    }


@pytest.mark.parametrize("version", ["symbolic", "finite", "infinite", "min and max"])
def test_the_encoding_of_a_stage_with_a_derived_parameter_is_a_strict_json_document_of_the_schema(
    version, encoded_versions, encoding_validator
):
    # `json.dumps` and the validator each raise where the encoding is no valid
    # document
    written = json.dumps(encoded_versions[version].encoding(), allow_nan=False, ensure_ascii=False)
    encoding_validator.validate(json.loads(written))


def test_the_encoding_writes_an_infinite_value_as_the_float_inf(encoded_versions):
    finite_text, infinite_text = (
        json.dumps(encoded_versions[name].encoding(), allow_nan=False, ensure_ascii=False)
        for name in ("finite", "infinite")
    )
    assert '{"float": "inf"}' in infinite_text
    assert '{"float": "inf"}' not in finite_text


# human wealth read through q, which the file defines after h, and a power of
# the negative number -q; R_n written through log and exp
EVALUATION_ORDER = (
    (HUMAN_WEALTH_DEFINITION, "h := 1/(1 - q)\nq := Γ/R\nz := (-q)^ρ"),
    ("R_n := R/Γ", "R_n := exp(log(R) - log(Γ))"),
)


@pytest.fixture(scope="module")
def evaluation_order_stage(derived_parameter_stages):
    """The symbolic perfect-foresight stage with the definitions
    `EVALUATION_ORDER`."""
    return derived_parameter_stages.stage(*EVALUATION_ORDER)


@pytest.fixture(scope="module")
def evaluation_order_calibrated(evaluation_order_stage, derived_parameter_stages):
    """`evaluation_order_stage` calibrated at the calibration of
    the perfect-foresight stage, at which ρ = 2."""
    return evaluation_order_stage.bind({"calibration": derived_parameter_stages.calibration})


# q = Γ/R at Γ = 1.02 and R = 1.04
Q = 1.02 / 1.04


def test_a_derived_parameter_is_evaluated_after_the_derived_parameters_it_reads(
    evaluation_order_stage, evaluation_order_calibrated
):
    # `stage.par` lists the four declared parameters β, ρ, R and Γ first
    assert list(evaluation_order_stage.par)[4:] == ["h", "q", "z", "R_n"]
    assert evaluation_order_calibrated.par["h"].value == pytest.approx(1 / (1 - Q))


def test_a_power_of_a_negative_base_takes_its_value_where_its_exponent_is_an_integer(
    evaluation_order_calibrated,
):
    assert evaluation_order_calibrated.par["z"].value == pytest.approx(Q**2)


def test_the_definitions_listing_counts_the_derived_parameters(evaluation_order_calibrated):
    assert "DERIVED PARAMETERS 4" in str(evaluation_order_calibrated.definitions.list())


def test_the_sheet_of_a_stage_lists_the_derived_parameters_by_their_definitions(
    evaluation_order_calibrated,
):
    assert "derived parameters       4   h := 1/(1 - q), q := Γ/R, z := (-q)^ρ" in str(
        evaluation_order_calibrated
    )


def test_the_kernel_of_a_law_of_motion_takes_the_declared_parameters_that_it_reads(
    evaluation_order_calibrated,
):
    kernel = evaluation_order_calibrated.builder["arvl", "dcsn"]["Pushforward"].kernel
    assert kernel.parameters == ("R", "Γ")


def test_the_kernel_writes_log_and_exp_as_the_functions_of_numpy(evaluation_order_calibrated):
    kernel = evaluation_order_calibrated.builder["arvl", "dcsn"]["Pushforward"].kernel
    assert "    R_n = np.exp(np.log(R) - np.log(Γ))\n" in kernel.python


# the calibration of the kernels, where `INTEGERS` alone reads N and M
KERNEL_VALUES = {**PERFECT_FORESIGHT_CALIBRATION, "N": 2, "M": 4}


@pytest.fixture(scope="module")
def consumption_kernel(human_wealth_stage):
    """`consumption_kernel(definition)`: the kernel of the consumption line of
    the explicit policy, its compiled function and its parameter values."""

    @functools.cache
    def make(definition):
        explicit = {"text": EXPLICIT_POLICY, "origin": "explicit_policy.bl"}
        stage = methodized_by(human_wealth_stage(definition), explicit).bind(
            {"calibration": KERNEL_VALUES}
        )
        consumption = stage.builder.policy.primitives["consumption:Aggregation"]
        kernel = consumption.kernel
        held = dict(zip(kernel.parameters, kernel.parameter_values, strict=True))
        return kernel, consumption.kernel.func.compiled, held

    return make


def calibrated_wealth(stage, change):
    """The value of human wealth in `stage` calibrated at
    `KERNEL_VALUES` with the values `change`."""
    return stage.bind({**KERNEL_VALUES, **change}).par["h"].value


@pytest.mark.parametrize(
    "definition, parameters",
    [
        pytest.param(BY_CASES, ("β", "ρ", "R", "Γ"), id="by cases"),
        pytest.param(FLOORED, ("β", "ρ", "R", "Γ"), id="max of three"),
        pytest.param(INTEGERS, ("β", "ρ", "R", "N", "M"), id="max of two integer parameters"),
    ],
)
def test_the_kernel_of_the_explicit_policy_takes_the_declared_parameters_alone(
    definition, parameters, consumption_kernel
):
    kernel, _, _ = consumption_kernel(definition)
    assert kernel.parameters == parameters


@pytest.mark.parametrize(
    "definition, line",
    [
        pytest.param(BY_CASES, f"# derived parameter: {BY_CASES}\n", id="the comment line"),
        pytest.param(
            BY_CASES,
            "    h = by_cases(Γ < R, lambda: 1/(1 - Γ/R), lambda: np.inf)\n",
            id="a conditional",
        ),
        pytest.param(
            FLOORED, "    h = 1/np.maximum(np.maximum(1 - Γ/R, 1/100), 1/200)\n", id="max of three"
        ),
        # the first argument is a float where no argument is surely one
        pytest.param(
            INTEGERS, "    h = np.maximum(1.0*N, M)**(-1)\n", id="max of two integer parameters"
        ),
        pytest.param(
            MIN_OF_INTEGERS, "    h = np.minimum(1.0*2, 4)**(-2)\n", id="min of two integers"
        ),
        # the argument of abs is a float where it is not surely one
        pytest.param("h := abs(2)^(-1)", "    h = np.abs(1.0*2)**(-1)\n", id="abs of an integer"),
        pytest.param(
            INTEGER_BRANCHES,
            "    h0 = by_cases(Γ < R, lambda: 2, lambda: 3)\n",
            id="integer branches",
        ),
        pytest.param(INTEGER_BRANCHES, "    h = h0**(-1)\n", id="a power of a derived parameter"),
    ],
)
def test_the_kernel_writes_a_derived_parameter_through_its_definition(
    definition, line, consumption_kernel
):
    kernel, _, _ = consumption_kernel(definition)
    assert line in kernel.python


# R = 1.04: the test of the conditional of each definition by cases chooses
# the first branch where Γ < R and the second where Γ >= R
@pytest.mark.parametrize(
    "definition, change",
    [
        pytest.param(BY_CASES, {"Γ": 1.02}, id="by cases, the first branch"),
        pytest.param(BY_CASES, {"Γ": 1.05}, id="by cases, the infinite branch"),
        pytest.param(FINITE, {"Γ": 1.02}, id="a finite branch, the first branch"),
        pytest.param(FINITE, {"Γ": 1.05}, id="a finite branch, the second branch"),
        *[
            pytest.param(INTEGER_BRANCHES, {"Γ": gamma}, id=f"integer branches, {where}")
            for gamma, where in (
                (1.02, "the first branch"),
                (1.04, "the second branch where growth equals interest"),
                (1.05, "the second branch where growth exceeds interest"),
            )
        ],
        # the second branch is complex at ρ = 5/2, and no warning is raised
        # for it
        pytest.param(
            UNDEFINED, {"ρ": 2.5, "Γ": 1.02}, id="an undefined branch at 2.5, the first branch"
        ),
        # the kernel gives the chosen integer branch as a float, as the
        # calibrated stage does, so that arithmetic that is exact in integers
        # gives the same value in the kernel and in the calibrated stage; in
        # floats h does not depend on the branch
        pytest.param(
            EXACT_INTEGERS, {"Γ": 1.02}, id="integer branches in floating point, the first branch"
        ),
        pytest.param(
            EXACT_INTEGERS, {"Γ": 1.05}, id="integer branches in floating point, the second branch"
        ),
    ],
)
def test_the_compiled_kernel_gives_at_one_value_the_consumption_at_the_calibrated_wealth(
    definition, change, consumption_kernel, human_wealth_stage
):
    _, compiled, held = consumption_kernel(definition)
    wealth = calibrated_wealth(human_wealth_stage(definition), change)
    consumption = compiled(MARKET_RESOURCES, **{**held, **change})
    assert numpy.allclose(consumption, consumption_at_human_wealth(wealth))


@pytest.mark.parametrize(
    "definition, change",
    [
        # at Γ = R = 1.04 the first branch divides by zero
        pytest.param(BY_CASES, {"Γ": 1.04}, id="by cases, a first branch without a value"),
        pytest.param(FINITE, {"Γ": 1.04}, id="a finite branch, a first branch without a value"),
        # at ρ = 2 the second branch divides by zero
        pytest.param(
            UNDEFINED, {"ρ": 2.0, "Γ": 1.02}, id="an undefined branch, a second branch at 2"
        ),
    ],
)
def test_the_compiled_kernel_evaluates_no_branch_that_the_test_of_the_conditional_does_not_choose(
    definition, change, consumption_kernel, human_wealth_stage
):
    _, compiled, held = consumption_kernel(definition)
    wealth = calibrated_wealth(human_wealth_stage(definition), change)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        consumption = compiled(MARKET_RESOURCES, **{**held, **change})
    assert numpy.allclose(consumption, consumption_at_human_wealth(wealth))


@pytest.mark.parametrize(
    "definition, fixed, growths",
    [
        pytest.param(BY_CASES, {}, (1.02, 1.04, 1.05), id="by cases"),
        pytest.param(FINITE, {}, (1.02, 1.04, 1.05), id="a finite branch"),
        # two integer branches are selected as floats, so that the negative
        # power of the selected value is that of the calibrated stage
        pytest.param(INTEGER_BRANCHES, {}, (1.02, 1.04, 1.05), id="integer branches"),
        pytest.param(
            EXACT_INTEGERS, {}, (1.02, 1.05, 1.02), id="integer branches in floating point"
        ),
        # the test of the conditional holds at each entry, and the second
        # branch, chosen at none, has no real value
        pytest.param(UNDEFINED, {"ρ": 2.0}, (1.02, 1.03, 1.02), id="an undefined branch at 2"),
        pytest.param(UNDEFINED, {"ρ": 2.5}, (1.02, 1.03, 1.02), id="an undefined branch at 2.5"),
    ],
)
def test_the_compiled_kernel_gives_at_each_entry_of_an_array_the_calibrated_consumption(
    definition, fixed, growths, consumption_kernel, human_wealth_stage
):
    _, compiled, held = consumption_kernel(definition)
    stage = human_wealth_stage(definition)
    wealth = [calibrated_wealth(stage, {**fixed, "Γ": gamma}) for gamma in growths]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        consumption = compiled(MARKET_RESOURCES, **{**held, **fixed, "Γ": numpy.array(growths)})
    assert numpy.isrealobj(consumption)
    assert numpy.allclose(consumption, consumption_at_human_wealth(wealth)), definition


# The lowest transitory income ξ_min is the employed floor where unemployment
# has probability zero, and otherwise the lower of that floor and the income
# in unemployment. The natural borrowing limit a_Nat is minus the present value
# of the lowest income where Γ*ψ_min < R, and -inf otherwise. The artificial
# limit a_Art lies above it.
BORROWING_LIMIT_LINES = (
    "θ_min : (0, 1]",
    "ψ_min : (0, 1]",
    "ξ_u : ℝ₊",
    "ξ_min := if p_zero = 0 then θ_min else min(ξ_u, θ_min*(1 - p_zero*ξ_u)/(1 - p_zero))",
    "a_Nat : ℝ_{-∞} := if Γ*ψ_min < R then -ξ_min*Γ*ψ_min/(R - Γ*ψ_min) else -inf",
    "a_Art : (-inf, 0] @ (a_Nat, inf)",
)


# Γ = R = 1.03 and ψ_min = 0.8, so that the natural limit is -4 times the
# lowest income
BORROWING_LIMIT_CALIBRATION = {
    **BUFFER_STOCK_BASELINE_CALIBRATION,
    "θ_min": 0.3,
    "ξ_u": 0.1,
    "ψ_min": 0.8,
}


# the buffer-stock stage with its declarations and its first block alone, in
# the default set, and the whole stage, in the complete set
STAGE_PARTS = [
    pytest.param(True, id="first block alone"),
    pytest.param(False, id="whole stage", marks=pytest.mark.complete_set),
]


@pytest.fixture(scope="module")
def natural_limit_stage():
    """`natural_limit_stage(first_block_alone)`: the buffer-stock stage, whole
    or its first block, with `BORROWING_LIMIT_LINES`; p_zero may be zero."""

    @functools.cache
    def make(first_block_alone):
        zero_admitted = ZERO_DRAW_PROBABILITY_LINE.replace("(0,1)", "[0,1)")
        stated = buffer_stock_text().replace(
            ZERO_DRAW_PROBABILITY_LINE,
            zero_admitted + "".join(line + "\n" for line in BORROWING_LIMIT_LINES),
        )
        text = stated
        if first_block_alone:
            # the feasible set reads h_min[>], which only the later blocks
            # declare, so the text cut after the first block leaves it out
            text = declarations_and_first_block(
                changed(stated, (BUFFER_STOCK_FEASIBLE_SET_LINE, ""))
            )
        return stage_from_text(text, "buffer_stock.bl")

    return make


# the employed floor θ_min*(1 - p_zero*ξ_u)/(1 - p_zero) at θ_min = 0.3,
# ξ_u = 0.5 and p_zero = 0.005, the value of p_zero in
# `BUFFER_STOCK_BASELINE_CALIBRATION`
FLOOR = 0.3 * (1 - 0.005 * 0.5) / 0.995


@pytest.mark.parametrize("first_block_alone", STAGE_PARTS)
@pytest.mark.parametrize(
    "change, lowest, limit",
    [
        pytest.param(
            {"a_Art": -0.3}, 0.1, -0.4, id="the unemployment event with positive probability"
        ),
        pytest.param({"ξ_u": 0.5, "a_Art": -1.0}, FLOOR, -4 * FLOOR, id="income above the floor"),
        pytest.param(
            {"p_zero": 0.0, "a_Art": -1.0}, 0.3, -1.2, id="the unemployment event absent"
        ),
        pytest.param(
            {"p_zero": 0.0, "ξ_u": 0.0, "a_Art": -1.0},
            0.3,
            -1.2,
            id="the unemployment event absent, no unemployment income",
        ),
        pytest.param(
            {"ψ_min": 1.0, "a_Art": -50.0}, 0.1, -math.inf, id="growth equal to interest"
        ),
        pytest.param(
            {"ψ_min": 1.0, "R": 1.01, "a_Art": -50.0}, 0.1, -math.inf, id="growth above interest"
        ),
    ],
)
def test_the_natural_borrowing_limit_is_the_negative_present_value_of_the_lowest_income(
    change, lowest, limit, first_block_alone, natural_limit_stage
):
    assert buffer_stock_text().count(ZERO_DRAW_PROBABILITY_LINE) == 1
    stage = natural_limit_stage(first_block_alone)
    calibrated = stage.bind({**BORROWING_LIMIT_CALIBRATION, **change})
    assert undecided_memberships(calibrated) == []
    assert (calibrated.par["ξ_min"].value, calibrated.par["a_Nat"].value) == (
        pytest.approx(lowest),
        pytest.approx(limit),
    )


@pytest.mark.parametrize("first_block_alone", STAGE_PARTS)
@pytest.mark.parametrize(
    "change, phrases",
    [
        pytest.param(
            {"a_Art": -0.5},
            (
                "parameter 'a_Art'",
                "the condition a_Art > a_Nat of the declared set at a_Nat = -0.4",
            ),
            id="refused below a finite limit",
        ),
        pytest.param(
            {"p_zero": 0.0, "a_Art": -1.3},
            ("parameter 'a_Art'",),
            id="refused, the unemployment event absent",
        ),
        pytest.param({"ψ_min": 1.0, "a_Art": 0.0}, None, id="admitted, growth equal to interest"),
        pytest.param(
            {"ψ_min": 1.0, "R": 1.01, "a_Art": 0.0}, None, id="admitted, growth above interest"
        ),
    ],
)
def test_an_artificial_limit_is_refused_below_a_finite_natural_limit_and_admitted_above_minus_inf(
    change, phrases, first_block_alone, natural_limit_stage
):
    assert buffer_stock_text().count(ZERO_DRAW_PROBABILITY_LINE) == 1
    stage = natural_limit_stage(first_block_alone)
    values = {**BORROWING_LIMIT_CALIBRATION, **change}
    if phrases is None:
        calibrated = stage.bind(values)
        assert undecided_memberships(calibrated) == []
        assert calibrated.par["a_Nat"].value == -math.inf
    else:
        sentence = calibration_refusal_sentence(stage, values)
        assert [phrase for phrase in phrases if phrase not in sentence] == []


@pytest.mark.parametrize("first_block_alone", STAGE_PARTS)
@pytest.mark.parametrize(
    "change",
    [
        pytest.param(None, id="symbolic"),
        pytest.param({"a_Art": -0.3}, id="a finite natural limit"),
        pytest.param({"a_Art": -50.0, "ψ_min": 1.0}, id="an infinite natural limit"),
    ],
)
def test_the_encoding_of_the_buffer_stock_stage_with_its_limits_is_a_document_of_the_schema(
    change, first_block_alone, natural_limit_stage, encoding_validator
):
    assert buffer_stock_text().count(ZERO_DRAW_PROBABILITY_LINE) == 1
    stage = natural_limit_stage(first_block_alone)
    version = stage if change is None else stage.bind({**BORROWING_LIMIT_CALIBRATION, **change})
    # `json.dumps` and the validator each raise where the encoding is no valid
    # document
    document = json.dumps(version.encoding(), allow_nan=False, ensure_ascii=False)
    encoding_validator.validate(json.loads(document))


@pytest.mark.parametrize("first_block_alone", STAGE_PARTS)
def test_the_encoding_writes_an_infinite_natural_limit_as_the_float_minus_inf(
    first_block_alone, natural_limit_stage
):
    stage = natural_limit_stage(first_block_alone)
    calibrated = stage.bind({**BORROWING_LIMIT_CALIBRATION, "a_Art": -50.0, "ψ_min": 1.0})
    assert '{"float": "-inf"}' in json.dumps(calibrated.encoding())
