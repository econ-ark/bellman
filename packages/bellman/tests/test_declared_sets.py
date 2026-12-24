"""The set that a declaration writes for a name: several sets in one type, the
set kept and printed for them, the sets that parameters of application stage
files keep, the sets refused where they are written, perch words, empty
intervals and differences, the sets that may hold an infinity, the intersection
of the sets of a variable, and the observable set of a policy block.

`test_declared_sets_at_calibration.py` holds the tests of the names that the
set of a parameter, a setting or a derived parameter may read, and of the
membership of a value in its set, which parameterization and settingization
decide."""

import functools
import itertools
import math

import pytest
from application_files import COPIED_FILES_FOLDER
from stage_builders import (
    construction_refusal,
    declared_set_of,
    stage_from_file,
    stage_from_text,
    two_nodes_stage_with_declared_sets,
    undecided_memberships,
)
from stage_texts import (
    TWO_NODES_ARRIVAL_K_DECLARATION,
    corpus_text,
    two_nodes_text_with_joint_normal_law,
    two_nodes_text_with_parameter_sets,
)

from bellman.refusal_examples import TWO_NODES
from bellman.refusals import ConstructionError
from bellman.stage.binding_verbs import configure
from bellman.stage.stage_answers import variables
from bellman.syntax.lower import parse_with_spans
from bellman.syntax.source import may_hold_infinity, to_source
from bellman.syntax.terms import Comprehension

# the line that defines the named set Xn, which a declaration of the tests
# may read
DEFINITION_OF_XN = "Xn := [0, 9]\n"

# The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
# with the parameters β and R, the shocks y and z, the four blocks that join
# its perches and its policy block; the tests write their declarations into its
# text.
#
# A refusal of a top-level declaration of the two-node stage names the file
# `t.bl`, which `stage_from_text` gives as the origin, and the line of the
# declaration at column 1; the address of the declaration is the number of that
# line. β stands on line 2, R on line 3 and the shock y on line 4, so a second
# line written in place of β stands on line 3. The address of a line of a block
# is the id of the block and the position of the line in the block, as
# `cntn_to_dcsn.1` for the first line of `cntn_to_dcsn`.


def set_of_beta(declaration):
    """The declared set of β of the two-node stage whose declaration of β is
    `declaration`."""
    return stage_from_text(two_nodes_text_with_parameter_sets(declaration)).par["β"].domain


def kept_set(declaration):
    """The set that the lowering of `declaration` keeps, read from the parsed
    line with no stage built."""
    return declared_set_of(DEFINITION_OF_XN + declaration)


def base_and_conditions(declared):
    """The base and the conditions of a kept set, each as printed; a set
    with no condition is its own base."""
    if not isinstance(declared, Comprehension):
        return to_source(declared), []
    return to_source(declared.base), [to_source(condition) for condition in declared.conds]


# for a set as written, the two-node stage in which a parameter, a setting or a
# derived parameter is declared on that set
KINDS_OF_DECLARATION = [
    pytest.param(
        lambda written: two_nodes_stage_with_declared_sets(f"β : {written}"), id="a-parameter"
    ),
    pytest.param(
        lambda written: two_nodes_stage_with_declared_sets("β : ℝ₊₊", f"tol : {written}\n"),
        id="a-setting",
    ),
    pytest.param(
        lambda written: two_nodes_stage_with_declared_sets(f"β : ℝ₊₊\nq : {written} := β*R"),
        id="a-derived-parameter",
    ),
]


def test_a_word_among_several_sets_is_read_as_one_type_with_them():
    with_word = stage_from_text(TWO_NODES.replace("z : ℝ\n", "z : (-1, 1) @ !shck @ (-inf, R)\n"))
    assert to_source(variables(with_word)["two_nodes:shck:z"].domain) == "(-1, 1) @ (-1, R)"


def test_a_bound_written_after_a_comma_is_refused_with_its_reason_and_the_type_to_write():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_parameter_sets("β : (0,1), < R"))
    error = refused.value
    assert (error.rule, error.file, error.line, error.column) == ("syntax", "t.bl", 2, 1)
    phrases = ("`β < R`", "after a comma", "retired")
    assert [phrase for phrase in phrases if phrase not in error.parts.why] == []
    assert error.write == "write `(0, 1) @ (0, R)`"


# declarations that write a bound after a comma, each with the type that
# its refusal advises and the base and the conditions of that type: the
# declaration's own sets and words and each bound, also over a base that may
# hold an infinity
ADVISED_TYPES = [
    pytest.param(
        "β : ℝ, >= 1, <= 10",
        "ℝ @ [1, 10]",
        "ℝ",
        ["β >= 1", "β <= 10"],
        id="two-bounds-on-the-reals",
    ),
    pytest.param(
        "β : ℝ̄, < 2", "ℝ̄ @ [-inf, 2)", "ℝ̄", ["β < 2"], id="an-upper-bound-on-the-extended-reals"
    ),
    pytest.param(
        "β : (0, inf], > R",
        "(0, inf] @ (R, inf]",
        "(0, inf]",
        ["β > R"],
        id="a-lower-bound-on-an-interval-closed-at-infinity",
    ),
    pytest.param(
        "β : (0,1) @ (0, 2*R), < R",
        "(0, 1) @ (0, 2*R) @ (0, R)",
        "(0, 1)",
        ["β < 2*R", "β < R"],
        id="a-bound-after-two-sets",
    ),
    pytest.param(
        "z : (-1, 1) @ !shck, < R",
        "(-1, 1) @ (-1, R) @ !shck",
        "(-1, 1)",
        ["z < R"],
        id="a-bound-after-a-set-and-a-word",
    ),
]


@pytest.mark.parametrize("comma_line, advised, base, conditions", ADVISED_TYPES)
def test_the_type_that_the_refusal_of_a_comma_advises_keeps_the_base_and_the_bounds(
    comma_line, advised, base, conditions
):
    with pytest.raises(ConstructionError) as refused:
        kept_set(comma_line)
    assert refused.value.write == f"write `{advised}`"
    name = comma_line.split(" : ")[0]
    assert base_and_conditions(kept_set(f"{name} : {advised}")) == (base, conditions)


def test_the_refusal_of_a_comma_writes_the_bound_on_a_name_with_its_perch_mark():
    with pytest.raises(ConstructionError) as refused:
        kept_set("V[>] : ℝ, < 2")
    assert "`V[>] < 2`" in refused.value.message


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("β : (0,1),", id="a-comma-with-nothing-after-it"),
        pytest.param("β : (0,1) (0, R)", id="two-sets-with-no-sign-between-them"),
    ],
)
def test_a_declaration_that_the_parser_cannot_read_is_refused_with_no_word_of_a_comparison(text):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_parameter_sets(text))
    assert refused.value.rule == "syntax" and "comparison" not in refused.value.parts.why


# the law of motion of the block dcsn_to_cntn of the two-node stage
LAW_OF_MOTION = "a = k_d*(c*y + (1-c)*R) + z"


def test_a_comparison_after_a_comma_inside_a_call_is_refused_at_its_column():
    assert TWO_NODES.count(LAW_OF_MOTION) == 1
    text = TWO_NODES.replace(LAW_OF_MOTION, "a = max(k_d, < 2)")
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text)
    error = refused.value
    rows = text.split("\n")
    line = next(number for number, row in enumerate(rows, start=1) if "max(k_d" in row)
    column = rows[line - 1].index("<") + 1
    assert (error.rule, error.line, error.column) == ("syntax", line, column)
    phrases = ("`< 2)`", "a name, a number")
    assert [phrase for phrase in phrases if phrase not in error.parts.why] == []


# declarations of β by several sets, each with the base and the conditions
# of the set kept and its printed text
SEVERAL_SETS_OF_BETA = [
    pytest.param(
        "β : (0,1) @ (0, R)",
        "(0, 1)",
        ["β < R"],
        "(0, 1) @ (0, R)",
        id="an-upper-bound-by-a-parameter",
    ),
    pytest.param(
        "β : (0,1) @ (-inf, R)",
        "(0, 1)",
        ["β < R"],
        "(0, 1) @ (0, R)",
        id="an-upper-bound-by-a-parameter-in-an-interval-from-minus-infinity",
    ),
    # on each side the base takes the number, wherever it stands
    pytest.param(
        "β : (0, R) @ (0,1)",
        "(0, 1)",
        ["β < R"],
        "(0, 1) @ (0, R)",
        id="the-interval-of-numbers-written-second",
    ),
    pytest.param(
        "β : (R, 1) @ (0, 2*R)",
        "(0, 1)",
        ["β > R", "β < 2*R"],
        "(0, 1) @ (R, 2*R)",
        id="a-number-and-a-formula-on-each-side",
    ),
    # where several numbers bound one side, the tightest of them alone
    # restricts that side
    pytest.param(
        "β : (0, 5) @ (-inf, 2)", "(0, 2)", [], "(0, 2)", id="the-tightest-number-on-each-side"
    ),
    pytest.param(
        "β : (0, R) @ (1, R)",
        "(1, R)",
        [],
        "(1, R)",
        id="a-tighter-lower-number-and-one-formula-twice",
    ),
    pytest.param(
        "β : ℝ @ (0, 5) @ (1, 2)",
        "ℝ",
        ["β > 1", "β < 2"],
        "ℝ @ (1, 2)",
        id="the-tightest-numbers-of-two-intervals-on-the-reals",
    ),
    # where no number bounds a side, the base takes the formula that stands
    # first in the printed order
    pytest.param(
        "β : (0, R) @ (0, 2*R)",
        "(0, 2*R)",
        ["β < R"],
        "(0, 2*R) @ (0, R)",
        id="two-formulas-on-the-upper-side",
    ),
    pytest.param(
        "β : ℝ₊₊ @ [R, inf)",
        "ℝ₊₊",
        ["β >= R"],
        "ℝ₊₊ @ [R, inf)",
        id="a-closed-lower-bound-on-the-positive-reals",
    ),
    pytest.param(
        "β : [R, inf) @ ℝ₊₊",
        "ℝ₊₊",
        ["β >= R"],
        "ℝ₊₊ @ [R, inf)",
        id="a-closed-lower-bound-written-before-the-positive-reals",
    ),
    pytest.param(
        "β : ℤ @ [1, inf)",
        "ℤ",
        ["β >= 1"],
        "ℤ @ [1, inf)",
        id="a-closed-lower-bound-on-the-integers",
    ),
    pytest.param(
        "β : (0,1) @ [R, 2*R]",
        "(0, 1)",
        ["β >= R", "β <= 2*R"],
        "(0, 1) @ [R, 2*R]",
        id="two-closed-bounds-by-formulas",
    ),
    # an endpoint that one set closes and another opens is open, the stricter
    # of the two; an endpoint that both sets close stays closed
    pytest.param(
        "β : [0,1] @ (0, R)",
        "(0, 1]",
        ["β < R"],
        "(0, 1] @ (0, R)",
        id="an-endpoint-closed-in-one-set-and-open-in-the-other",
    ),
    pytest.param(
        "β : [0,1] @ [0, R)",
        "[0, 1]",
        ["β < R"],
        "[0, 1] @ [0, R)",
        id="an-endpoint-closed-in-both-sets",
    ),
    # the lower bounds stand before the upper ones, however grouped
    pytest.param(
        "β : (0,1) @ (R/2, inf) @ (-inf, R)",
        "(0, 1)",
        ["β > R/2", "β < R"],
        "(0, 1) @ (R/2, R)",
        id="a-lower-and-an-upper-bound-in-two-intervals",
    ),
    pytest.param(
        "β : (0,1) @ (0, R) @ (0, R)",
        "(0, 1)",
        ["β < R"],
        "(0, 1) @ (0, R)",
        id="the-same-interval-twice",
    ),
    pytest.param(
        "β : ℝ @ (R, 5) @ (0, 2*R)",
        "ℝ",
        ["β > 0", "β > R", "β < 5", "β < 2*R"],
        "ℝ @ (0, 5) @ (R, 2*R)",
        id="numbers-and-formulas-on-both-sides-on-the-reals",
    ),
    # an open infinite endpoint bounds a base that may hold that infinity
    pytest.param(
        "β : ℝ̄ @ (-inf, inf)",
        "ℝ̄",
        ["β > -inf", "β < inf"],
        "ℝ̄ @ (-inf, inf)",
        id="open-infinite-endpoints-on-the-extended-reals",
    ),
    pytest.param(
        "β : ℝ̄ @ [-inf, inf)",
        "ℝ̄",
        ["β < inf"],
        "ℝ̄ @ [-inf, inf)",
        id="a-closed-and-an-open-infinite-endpoint-on-the-extended-reals",
    ),
    pytest.param(
        "β : ℝ̄ @ (0, inf)",
        "ℝ̄",
        ["β > 0", "β < inf"],
        "ℝ̄ @ (0, inf)",
        id="an-open-upper-infinity-on-the-extended-reals",
    ),
    pytest.param(
        "β : ℝ̄ @ (-inf, R) @ (0, 5)",
        "ℝ̄",
        ["β > 0", "β < 5", "β < R"],
        "ℝ̄ @ (0, 5) @ [-inf, R)",
        id="two-intervals-on-the-extended-reals",
    ),
    # where every set is an interval, an open infinite endpoint opens the base
    # itself at that infinity and adds no condition
    pytest.param(
        "β : (0, inf] @ (R, inf)",
        "(0, inf)",
        ["β > R"],
        "(0, inf) @ (R, inf)",
        id="an-interval-closed-at-infinity-and-an-open-one",
    ),
]


@pytest.fixture(scope="module")
def beta_sets():
    """`beta_sets(declaration)`: the declared set of β of the two-node stage
    whose declaration of β is `declaration`, elaborated once."""
    return functools.cache(set_of_beta)


@pytest.mark.parametrize("declaration, base, conditions, printed", SEVERAL_SETS_OF_BETA)
def test_several_sets_of_one_type_are_kept_as_a_base_restricted_by_conditions(
    beta_sets, declaration, base, conditions, printed
):
    assert base_and_conditions(beta_sets(declaration)) == (base, conditions)


@pytest.mark.parametrize("declaration, base, conditions, printed", SEVERAL_SETS_OF_BETA)
def test_the_set_kept_for_several_sets_prints_as_its_base_and_the_intervals_of_its_conditions(
    beta_sets, declaration, base, conditions, printed
):
    assert to_source(beta_sets(declaration)) == printed


@pytest.mark.parametrize("declaration, base, conditions, printed", SEVERAL_SETS_OF_BETA)
def test_the_printed_text_of_a_kept_set_is_read_back_as_that_set(
    beta_sets, declaration, base, conditions, printed
):
    kept = beta_sets(declaration)
    assert set_of_beta(f"β : {to_source(kept)}") == kept


# the pool of sets that the pairs below are made of: intervals with every
# pair of brackets and with numbers, formulas and infinities at both ends,
# and four sets that are no intervals
POOL_INTERVALS = [
    f"{left}{low}, {high}{right}"
    for low in ("-inf", "0", "1", "R")
    for high in ("1", "2", "R", "2*R", "inf")
    for left in "(["
    for right in ")]"
]


# the four sets of the pool that are no intervals, each with its endpoints
# written as an interval, or None for the named set Xn, whose endpoints the
# lowering of a declaration does not know
POOL_OTHERS = {"ℝ": "(-inf, inf)", "ℝ₊₊": "(0, inf)", "ℝ̄": "[-inf, inf]", "Xn": None}


# the endpoints of the pool that are numbers, by their spelling; an endpoint
# that is a formula of R bounds nothing that the lowering decides
POOL_NUMBERS = {"-inf": -math.inf, "0": 0.0, "1": 1.0, "2": 2.0, "inf": math.inf}


def pool_pairs():
    """Every pair of two different sets of the pool of which at least one
    is an interval, in the order of the pool."""
    return [
        (first, second)
        for first, second in itertools.combinations(POOL_INTERVALS + list(POOL_OTHERS), 2)
        if first in POOL_INTERVALS or second in POOL_INTERVALS
    ]


def share_a_number(first, second):
    """Whether the endpoints that are numbers of two sets of the pool leave a
    number in common, an open endpoint stricter than an equal closed one."""
    greatest_lower, greatest_lower_open, least_upper, least_upper_open = (
        -math.inf,
        False,
        math.inf,
        False,
    )
    for written in (first, second):
        interval = POOL_OTHERS.get(written, written)
        if interval is None:
            continue
        low, high = interval[1:-1].split(", ")
        low_open, high_open = interval[0] == "(", interval[-1] == ")"
        if low in POOL_NUMBERS and (POOL_NUMBERS[low], low_open) > (
            greatest_lower,
            greatest_lower_open,
        ):
            greatest_lower, greatest_lower_open = POOL_NUMBERS[low], low_open
        if high in POOL_NUMBERS and (-POOL_NUMBERS[high], high_open) > (
            -least_upper,
            least_upper_open,
        ):
            least_upper, least_upper_open = POOL_NUMBERS[high], high_open
    return greatest_lower < least_upper or (
        greatest_lower == least_upper and not greatest_lower_open and not least_upper_open
    )


@pytest.fixture(scope="module")
def pool_kept_sets():
    """The set kept for each pair of the pool whose endpoints share a number,
    written in the order of the pool, by the pair."""
    return {
        (first, second): kept_set(f"β : {first} @ {second}")
        for first, second in pool_pairs()
        if share_a_number(first, second)
    }


def test_two_sets_of_the_pool_that_share_a_number_keep_one_set_in_either_order(pool_kept_sets):
    for (first, second), kept in pool_kept_sets.items():
        pair_and_kept_set = f"`{first} @ {second}`, kept as `{to_source(kept)}`"
        assert kept_set(f"β : {second} @ {first}") == kept, pair_and_kept_set


def test_the_set_kept_for_two_sets_of_the_pool_is_read_back_from_its_printed_text(
    pool_kept_sets,
):
    for (first, second), kept in pool_kept_sets.items():
        pair_and_kept_set = f"`{first} @ {second}`, kept as `{to_source(kept)}`"
        assert kept_set(f"β : {to_source(kept)}") == kept, pair_and_kept_set


def test_a_third_interval_of_the_outer_endpoints_of_two_intervals_changes_no_kept_set(
    pool_kept_sets,
):
    intervals = {
        (first, second): kept
        for (first, second), kept in pool_kept_sets.items()
        if first in POOL_INTERVALS and second in POOL_INTERVALS
    }
    for (first, second), kept in intervals.items():
        pair_and_kept_set = f"`{first} @ {second}`, kept as `{to_source(kept)}`"
        low, high = first.split(", ")[0], second.split(", ")[1]
        regrouped = kept_set(f"β : {first} @ {second} @ {low}, {high}")
        assert regrouped == kept, pair_and_kept_set


def test_two_sets_of_the_pool_whose_endpoints_leave_no_number_are_refused_in_either_order():
    for first, second in pool_pairs():
        if share_a_number(first, second):
            continue
        with pytest.raises(ConstructionError) as refused:
            kept_set(f"β : {first} @ {second}")
        assert "no number in common" in refused.value.message, f"`{first} @ {second}`"
        with pytest.raises(ConstructionError, match="no number in common"):
            kept_set(f"β : {second} @ {first}")


# a declaration on a listed set that writes an infinity, as a subset of the
# extended reals, with an interval open at that infinity
LISTED_SET_WITH_AN_INFINITY = "β : {0, inf} ⊂ ℝ̄ @ (-1, inf)"


# declarations with an open infinite endpoint, each with the conditions of
# the set kept: the endpoint restricts a base that may hold the infinity
# and no other
OPEN_INFINITE_ENDPOINTS = [
    pytest.param(
        LISTED_SET_WITH_AN_INFINITY,
        ["β > -1", "β < inf"],
        id="a-listed-set-that-writes-an-infinity",
    ),
    pytest.param("β : {0, 1, 2} @ (-1, inf)", ["β > -1"], id="a-list-of-numbers"),
]


@pytest.mark.parametrize("declaration, conditions", OPEN_INFINITE_ENDPOINTS)
def test_an_open_infinite_endpoint_restricts_only_a_base_that_may_hold_that_infinity(
    declaration, conditions
):
    assert base_and_conditions(kept_set(declaration))[1] == conditions


def test_a_listed_set_that_holds_an_infinity_is_read_back_from_its_printed_text():
    listed = kept_set(LISTED_SET_WITH_AN_INFINITY)
    assert kept_set(f"β : {to_source(listed)}") == listed


# a declaration of the value V[>], a name with a perch mark. Its second set is
# bounded below by V, the same name at another perch.
MARKED_NAME_ABOVE_V = "V[>] : ℝ @ (V, inf)"


def test_the_conditions_of_a_name_with_a_perch_mark_are_written_on_the_marked_name():
    assert base_and_conditions(kept_set(MARKED_NAME_ABOVE_V)) == ("ℝ", ["V[>] > V"])


def test_the_set_of_a_name_with_a_perch_mark_prints_its_bound_as_an_interval():
    assert to_source(kept_set(MARKED_NAME_ABOVE_V)) == "ℝ @ (V, inf)"


def test_an_endpoint_beyond_the_floating_point_numbers_is_compared_by_its_value():
    assert to_source(kept_set("β : (0, 1e400) @ (0, 5)")) == "(0, 5)"


def test_two_sets_of_one_type_that_are_no_intervals_are_refused_at_the_declaration():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_parameter_sets("β : ℝ₊₊ @ ℤ"))
    error = refused.value
    assert (error.rule, error.file, error.line, error.column) == ("syntax", "t.bl", 2, 1)
    phrases = ("`ℝ₊₊`", "`ℤ`", "are no intervals")
    assert [phrase for phrase in phrases if phrase not in error.parts.why] == []
    assert "`β : ℝ₊₊ @ (0, 1)`" in error.write


def test_a_set_of_labels_among_several_sets_is_refused_at_the_declaration():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_parameter_sets("β : {a, b} @ (0, 1)"))
    error = refused.value
    assert (error.rule, error.line, error.column) == ("syntax", 2, 1)
    phrases = ("`{a, b}`", "a set of labels")
    assert [phrase for phrase in phrases if phrase not in error.parts.why] == []


def test_a_name_typed_inside_its_parentheses_is_refused_for_that_type_not_as_several_names():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_parameter_sets("(β : (0,1)) : (0, R) @ (0, 2)"))
    error = refused.value
    assert (error.rule, error.line, error.column) == ("syntax", 2, 1)
    assert "inside its parentheses" in error.parts.why and "more than one" not in error.parts.why
    assert "after one colon" in error.write


@pytest.mark.parametrize(
    "typed",
    [
        pytest.param("y : ℝ \\ {0}", id="a-difference"),
        pytest.param("y : ℝ₊", id="a-reserved-set"),
    ],
)
def test_a_law_whose_subject_types_a_shock_inside_its_parentheses_is_refused(typed):
    joint = two_nodes_text_with_joint_normal_law()
    assert joint.count("(y, z) ~") == 1
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(joint.replace("(y, z) ~", f"({typed}, z) ~"))
    error = refused.value
    assert error.rule == "syntax"
    assert (
        "the distribution is declared for (y, z), and its subject types y inside the "
        "parentheses; a `~` line names its shocks"
    ) in error.message
    assert error.write == (
        "write the names alone, `(y, z) ~ …`, and the type of each shock on a line of its "
        "own, as in `y : ℝ`"
    )


def test_several_sets_on_a_name_listed_in_a_header_are_refused_at_the_block():
    assert TWO_NODES.count(TWO_NODES_ARRIVAL_K_DECLARATION) == 1
    # several sets are read only at the top level
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            TWO_NODES.replace(TWO_NODES_ARRIVAL_K_DECLARATION, "(k : ℝ @ [0, 1]) : !arvl")
        )
    error = refused.value
    assert (error.rule, error.address) == ("readable-form", "arvl_to_dcsn")
    phrases = ("carries two sets", "at the top level")
    assert [phrase for phrase in phrases if phrase not in error.message] == []


@pytest.fixture(scope="module")
def two_nodes_with_one_perch_word_twice():
    """The two-node stage whose arrival variable k is listed as
    `(k : ℝ @ !arvl @ !arvl) : !arvl`; elaboration here raises any refusal."""
    return stage_from_text(
        TWO_NODES.replace(TWO_NODES_ARRIVAL_K_DECLARATION, "(k : ℝ @ !arvl @ !arvl) : !arvl")
    )


@pytest.mark.usefixtures("two_nodes_with_one_perch_word_twice")
@pytest.mark.parametrize(
    "words",
    [
        pytest.param("!arvl @ !dcsn", id="the-arrival-word-first"),
        pytest.param("!dcsn @ !arvl", id="the-decision-word-first"),
    ],
)
def test_two_different_perch_words_in_one_type_are_refused_and_one_word_twice_is_read(words):
    assert TWO_NODES.count(TWO_NODES_ARRIVAL_K_DECLARATION) == 1
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            TWO_NODES.replace(TWO_NODES_ARRIVAL_K_DECLARATION, f"(k : ℝ @ {words}) : !arvl")
        )
    assert refused.value.rule == "field-perch"
    phrases = ("`!arvl`", "`!dcsn`")
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []
    assert "in place of `k`" not in (refused.value.write or "")


def test_a_top_level_declaration_that_carries_two_perch_words_is_refused():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_parameter_sets("β : ℝ₊₊ @ !arvl @ !dcsn"))
    assert refused.value.rule == "field-perch"
    assert "β at the top level carries two perch words" in refused.value.message


def test_a_perch_word_that_disagrees_with_its_header_is_refused_with_the_advice_to_remove_it():
    assert TWO_NODES.count(TWO_NODES_ARRIVAL_K_DECLARATION) == 1
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            TWO_NODES.replace(TWO_NODES_ARRIVAL_K_DECLARATION, "(k : ℝ @ !dcsn) : !arvl")
        )
    error = refused.value
    assert (error.rule, error.address) == ("field-perch", "arvl_to_dcsn")
    assert "the perch word `!dcsn` on k" in error.message and "the mark" not in error.message
    assert error.write == "Remove `!dcsn` from the listing of k in block 'arvl_to_dcsn'"


# declarations of several sets whose endpoints, written as ratios of two
# integers or as decimals, leave no number in common; each row gives the sets
# as written, the sets as the refusal quotes them, and the words of the refusal
# for the two endpoints between which no number lies
NO_NUMBER_IN_COMMON = [
    pytest.param(
        "(0,1) @ (1/2, 1/3)",
        "`(0, 1)` and `(1/2, 1/3)`",
        "above 1/2 and below 1/3",
        id="two-sets",
    ),
    pytest.param(
        "(0,1) @ (1/2, 1) @ (0, 1/3)",
        "`(0, 1)`, `(1/2, 1)` and `(0, 1/3)`",
        "above 1/2 and below 1/3",
        id="three-sets",
    ),
    pytest.param(
        "ℝ₊₊ @ [1/2, 1/2)",
        "`ℝ₊₊` and `[1/2, 1/2)`",
        "at least 1/2 and below 1/2",
        id="an-interval-of-one-number-open-at-one-end",
    ),
    # of two spellings of one endpoint, the open one bounds the sets
    pytest.param(
        "[0, 0.5] @ (1/4, 1/2) @ [1/2, 1]",
        "`[0, 0.5]`, `(1/4, 1/2)` and `[1/2, 1]`",
        "at least 1/2 and below 1/2",
        id="a-decimal-and-a-ratio-of-one-upper-endpoint",
    ),
    pytest.param(
        "[0.5, 1] @ (1/2, 3/4) @ [0, 1/2]",
        "`[0.5, 1]`, `(1/2, 3/4)` and `[0, 1/2]`",
        "above 1/2 and at most 1/2",
        id="a-decimal-and-a-ratio-of-one-lower-endpoint",
    ),
]


@pytest.fixture(scope="module")
def printed_ratio_sets_that_leave_a_number():
    """The printed texts of the sets kept for three declarations with ratio
    endpoints, in the order of `declarations`."""
    # in the third, the decimal 0.1 and the ratio 1/10 are one number
    declarations = ("β : (0,1) @ (1/4, 1/2)", "β : (0,1) @ (1/2, R)", "β : [0.1, 1] @ [0, 1/10]")
    return tuple(to_source(declared_set_of(declaration)) for declaration in declarations)


@pytest.mark.parametrize("written, carried, between", NO_NUMBER_IN_COMMON)
def test_sets_with_ratio_endpoints_are_refused_only_where_they_leave_no_number_quoting_them(
    printed_ratio_sets_that_leave_a_number, written, carried, between
):
    # the printed texts of `β : (0,1) @ (1/4, 1/2)`, `β : (0,1) @ (1/2, R)` and
    # `β : [0.1, 1] @ [0, 1/10]`, in this order
    assert printed_ratio_sets_that_leave_a_number == (
        "(0, 1) @ (1/4, 1/2)",
        "(0, 1) @ (1/2, R)",
        "[0.1, 1] @ [0.1, 1/10]",
    )
    with pytest.raises(ConstructionError) as refused:
        declared_set_of(f"β : {written}")
    assert refused.value.rule == "syntax"
    assert (
        f"the declaration of β carries the sets {carried}, which have no number in common: "
        f"no number is {between}; "
    ) in refused.value.message


@pytest.mark.parametrize(
    "declaration, printed",
    [
        pytest.param("β : ℝ₊₊ @ ℝ₊₊", "ℝ₊₊", id="two-equal-sets"),
        pytest.param(
            "β : ℝ₊₊ @ (0, R) @ ℝ₊₊", "ℝ₊₊ @ (0, R)", id="two-equal-sets-around-an-interval"
        ),
    ],
)
def test_two_equal_sets_in_one_type_are_one_set(declaration, printed):
    assert to_source(declared_set_of(declaration)) == printed


def test_a_declaration_of_several_names_reads_equal_sets_as_one_and_refuses_different_sets():
    assert to_source(declared_set_of("(a, b) : ℝ₊₊ @ ℝ₊₊")) == "ℝ₊₊"
    with pytest.raises(ConstructionError, match="declares more than one"):
        declared_set_of("(a, b) : ℝ₊₊ @ (0,1)")


@pytest.mark.parametrize(
    "declaration",
    [
        pytest.param("β : (0, n)", id="in-an-interval"),
        pytest.param("β : ℝ₊₊ @ (0, n)", id="in-a-second-set-of-the-type"),
        pytest.param("β : (0, E_{y}(n*y^2))", id="under-an-expectation"),
    ],
)
def test_a_declared_set_that_reads_an_undeclared_name_is_refused_where_it_is_written(declaration):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_parameter_sets(declaration))
    error = refused.value
    assert (error.rule, error.address) == ("name-in-scope", "2")
    assert "reads the name 'n', which the stage does not declare" in error.message
    assert error.write.startswith("Write one of the names in scope here: Γ, β, R, y, z")


# declarations of a name W that the block cntn_to_dcsn writes, each with the
# methods text that declares W where it is a setting, and the phrases of
# the refusal of that line
WRITTEN_NAMES = [
    # a name declared at the top level that no header lists is a parameter
    pytest.param(
        "β : ℝ₊₊\nW : ℝ",
        None,
        ("writes W", "a parameter is written by no line"),
        id="a-parameter",
    ),
    pytest.param(
        "β : ℝ₊₊\nW : ℝ₊₊ := β*R",
        None,
        ("a derived parameter is written by no line",),
        id="a-derived-parameter-with-a-declared-set",
    ),
    pytest.param(
        "β : ℝ₊₊\nW := β*R",
        None,
        ("a derived parameter is written by no line",),
        id="a-derived-parameter",
    ),
    pytest.param("β : ℝ₊₊", "W : ℝ\n", ("a setting is written by no line",), id="a-setting"),
]


@pytest.mark.parametrize("declarations, addition, phrases", WRITTEN_NAMES)
def test_a_line_of_a_block_that_writes_a_parameter_a_derived_parameter_or_a_setting_is_refused(
    declarations, addition, phrases
):
    with pytest.raises(ConstructionError) as refused:
        two_nodes_stage_with_declared_sets(declarations, addition)
    error = refused.value
    assert (error.rule, error.address) == ("parameter-or-field", "cntn_to_dcsn.1")
    assert [phrase for phrase in phrases if phrase not in error.message] == []


# the reason of the refusal of an interval whose lower endpoint lies above its
# upper one; the two `{}` take the lower and the upper endpoint
LOWER_ENDPOINT_ABOVE_UPPER_REASON = (
    "has the lower endpoint {} above the upper endpoint {}, so it is empty; "
)


# the reason of the refusal of an interval whose endpoints are equal and that
# has an open end; the two `{}` take the two endpoints
EQUAL_ENDPOINTS_WITH_AN_OPEN_END_REASON = (
    "has the lower endpoint {} equal to the upper endpoint {} and an open end, so it is empty; "
)


# intervals of numbers that hold no number, each with the reason of its
# refusal
EMPTY_INTERVALS = [
    pytest.param(
        "(2, 1)",
        LOWER_ENDPOINT_ABOVE_UPPER_REASON.format(2, 1),
        id="open-with-the-lower-endpoint-above",
    ),
    pytest.param(
        "[2, 1]",
        LOWER_ENDPOINT_ABOVE_UPPER_REASON.format(2, 1),
        id="closed-with-the-lower-endpoint-above",
    ),
    pytest.param(
        "(1/2, 1/3)",
        LOWER_ENDPOINT_ABOVE_UPPER_REASON.format("1/2", "1/3"),
        id="ratios-with-the-lower-endpoint-above",
    ),
    pytest.param(
        "(1, -inf)",
        LOWER_ENDPOINT_ABOVE_UPPER_REASON.format(1, "-inf"),
        id="an-upper-endpoint-at-minus-infinity",
    ),
    pytest.param(
        "(1, 1)",
        EQUAL_ENDPOINTS_WITH_AN_OPEN_END_REASON.format(1, 1),
        id="equal-endpoints-open-at-both-ends",
    ),
    pytest.param(
        "[1, 1)",
        EQUAL_ENDPOINTS_WITH_AN_OPEN_END_REASON.format(1, 1),
        id="equal-endpoints-open-at-the-upper-end",
    ),
    pytest.param(
        "(1, 1]",
        EQUAL_ENDPOINTS_WITH_AN_OPEN_END_REASON.format(1, 1),
        id="equal-endpoints-open-at-the-lower-end",
    ),
]


@pytest.fixture(scope="module")
def intervals_of_one_number():
    """The two-node stage in which β and the derived parameter q are declared
    on intervals of one number, calibrated at those numbers."""
    stage = stage_from_text(two_nodes_text_with_parameter_sets("β : [1, 1]\nq : [2, 2] := β*R"))
    return stage.bind({"β": 1.0, "R": 2.0})


@pytest.mark.parametrize("declare", KINDS_OF_DECLARATION)
@pytest.mark.parametrize("interval, reason", EMPTY_INTERVALS)
def test_an_interval_of_numbers_that_holds_no_number_is_refused_and_one_of_one_number_is_read(
    intervals_of_one_number, declare, interval, reason
):
    assert undecided_memberships(intervals_of_one_number) == []
    error = construction_refusal(lambda: declare(interval))
    assert error.rule == "readable-form"
    assert f"the set {interval} {reason}" in error.message
    assert "an interval of numbers holds at least one number" in error.message
    assert error.write.startswith("Write the smaller endpoint first")


def test_a_setting_declared_on_an_interval_of_one_number_takes_that_number_at_settingization():
    stage = two_nodes_stage_with_declared_sets("β : ℝ₊₊", "tol : [1, 1]\n")
    assert configure(stage, {"tol": 1.0}).bindings.settings["tol"] == 1.0


@pytest.mark.parametrize(
    "closed",
    [
        pytest.param("[0.1, 1/10]", id="the-decimal-first"),
        pytest.param("[1/10, 0.1]", id="the-ratio-first"),
    ],
)
def test_a_decimal_and_a_ratio_of_one_number_are_read_as_equal_endpoints_of_an_interval(closed):
    assert (
        stage_from_text(two_nodes_text_with_parameter_sets(f"β : {closed}")).par["β"].domain
        is not None
    )
    error = construction_refusal(
        lambda: stage_from_text(two_nodes_text_with_parameter_sets("β : (0.1, 1/10]"))
    )
    assert error.rule == "readable-form"
    assert (
        "the set (0.1, 1/10] " + EQUAL_ENDPOINTS_WITH_AN_OPEN_END_REASON.format("0.1", "1/10")
        in error.message
    )


def test_a_variable_listed_on_a_header_with_an_empty_interval_is_refused():
    assert TWO_NODES.count(TWO_NODES_ARRIVAL_K_DECLARATION) == 1
    error = construction_refusal(
        lambda: stage_from_text(
            TWO_NODES.replace(TWO_NODES_ARRIVAL_K_DECLARATION, "(k : (2, 1)) : !arvl")
        )
    )
    assert error.rule == "readable-form" and "so it is empty" in error.message


# the top-level declaration of the shock y of the two-node stage
SHOCK_Y = "y : ℝ\n"


def test_a_variable_declared_at_the_top_level_with_an_empty_interval_is_refused_at_its_line():
    assert TWO_NODES.count(SHOCK_Y) == 1
    error = construction_refusal(
        lambda: stage_from_text(TWO_NODES.replace(SHOCK_Y, "y : (2, 1)\n"))
    )
    assert (error.rule, error.address, error.line) == ("readable-form", "4", 4)
    assert "the set (2, 1) has the lower endpoint 2 above the upper endpoint 1" in error.message


# differences whose left side lies within their right side, each with the
# reason of its refusal
EMPTY_DIFFERENCES = [
    pytest.param(
        "ℝ \\ ℝ",
        "the set ℝ \\ ℝ has the left side ℝ within the right side ℝ",
        id="a-set-less-itself",
    ),
    pytest.param(
        "(0,1) \\ ℝ₊",
        "the set (0, 1) \\ ℝ₊ has the left side (0, 1) within the right side ℝ₊",
        id="an-interval-less-a-set-that-holds-it",
    ),
    pytest.param(
        "{1} \\ {1}",
        "the set {1} \\ {1} has the left side {1} within the right side {1}",
        id="a-listed-set-less-itself",
    ),
]


# differences that the rules of inclusion do not decide to be empty, and
# one that is a member of a union, since another member of the union may
# hold a number
READABLE_DIFFERENCES = ("ℝ₊ \\ {1}", "(0, R) \\ (0, 1)", "(0,1) \\ ℝ₊ \\/ (2, 3)")


@pytest.fixture(scope="module")
def stages_with_readable_differences():
    """The two-node stages whose β is declared on each of
    `READABLE_DIFFERENCES`; the elaboration raises any refusal here."""
    return [
        stage_from_text(two_nodes_text_with_parameter_sets(f"β : {declared}"))
        for declared in READABLE_DIFFERENCES
    ]


@pytest.mark.usefixtures("stages_with_readable_differences")
@pytest.mark.parametrize("declare", KINDS_OF_DECLARATION)
@pytest.mark.parametrize("difference, reason", EMPTY_DIFFERENCES)
def test_a_difference_is_refused_as_empty_only_where_its_left_side_lies_within_its_right(
    declare, difference, reason
):
    error = construction_refusal(lambda: declare(difference))
    assert error.rule == "readable-form"
    assert error.message == (
        f"{reason}, so it is empty; a difference holds at least one number, so its left "
        "side holds a number that its right side does not hold"
    )
    assert error.write == ("Write a left side that holds a number outside the right side")


def test_an_empty_difference_of_a_named_set_is_refused_at_the_declaration():
    error = construction_refusal(
        lambda: stage_from_text(two_nodes_text_with_parameter_sets("Xb := [0, 1)\nβ : Xb \\ ℝ₊"))
    )
    assert (error.rule, error.address, error.line) == ("readable-form", "3", 3)
    assert "the set Xb \\ ℝ₊ has the left side Xb within the right side ℝ₊" in error.message


# sets of one declaration, each with whether its form may hold inf and whether
# it may hold -inf. A form may hold the infinity of a side where it is an
# interval closed at that side at the infinity or at the bare name of a
# parameter, an extended real set that holds the infinity, a union with a
# member of that form, a difference whose left side is of that form, or a set
# with conditions on a base of that form of which no condition excludes the
# infinity. An interval open at that side, or closed at a number or at a
# formula such as `2*T` or `-T`, may hold no infinity at that side.
INFINITY_BY_FORM = [
    pytest.param("(0, inf]", True, False, id="an-interval-closed-at-inf"),
    pytest.param("(0, inf)", False, False, id="an-interval-open-at-inf"),
    pytest.param("[-inf, 0)", False, True, id="an-interval-closed-at-minus-inf"),
    pytest.param("(0, T]", True, False, id="an-interval-closed-at-a-name-above"),
    pytest.param("[T, 5)", False, True, id="an-interval-closed-at-a-name-below"),
    pytest.param("(0, T)", False, False, id="an-interval-open-at-a-name"),
    pytest.param("(0, 5]", False, False, id="an-interval-closed-at-a-number"),
    pytest.param("(0, 2*T]", False, False, id="an-interval-closed-at-a-formula"),
    pytest.param("(0, -T]", False, False, id="an-interval-closed-at-a-negated-name"),
    pytest.param("ℝ", False, False, id="the-reals"),
    pytest.param("ℝ_{+∞}", True, False, id="the-reals-with-inf"),
    pytest.param("ℝ_{-∞}", False, True, id="the-reals-with-minus-inf"),
    pytest.param("ℝ̄", True, True, id="the-extended-reals"),
    pytest.param("{1, …, 5}", False, False, id="a-range-of-integers"),
    pytest.param("(0, 1) \\/ [2, T]", True, False, id="a-union-with-a-member-closed-at-a-name"),
    pytest.param("(0, 1) \\/ (2, 3)", False, False, id="a-union-of-bounded-intervals"),
    pytest.param("ℝ̄ \\ {0}", True, True, id="a-difference-from-the-extended-reals"),
    pytest.param("ℝ \\ {0}", False, False, id="a-difference-from-the-reals"),
    pytest.param("ℝ̄ @ (0, 5)", False, False, id="the-extended-reals-bounded-by-numbers"),
    pytest.param("ℝ̄ @ (0, inf)", False, False, id="the-extended-reals-open-at-inf"),
    pytest.param("ℝ̄ @ (0, inf]", True, False, id="the-extended-reals-closed-at-inf"),
    pytest.param("ℝ̄ @ [-inf, 5)", False, True, id="the-extended-reals-closed-at-minus-inf"),
    pytest.param("ℝ̄ @ (0, 5]", False, False, id="the-extended-reals-closed-at-a-number"),
    pytest.param(
        "ℝ̄ @ [-5, inf]", True, False, id="the-extended-reals-from-a-number-closed-at-inf"
    ),
    pytest.param("ℝ̄ @ (0, T)", False, False, id="the-extended-reals-open-at-a-name"),
    pytest.param("ℝ̄ @ (0, T]", True, False, id="the-extended-reals-closed-at-a-name-above"),
    pytest.param("ℝ̄ @ [T, 5)", False, True, id="the-extended-reals-closed-at-a-name-below"),
    pytest.param("ℝ_{+∞} @ (0, 100]", False, False, id="the-reals-with-inf-closed-at-a-number"),
    pytest.param("ℝ₊₊ @ (0, R)", False, False, id="the-positive-reals-open-at-a-name"),
    pytest.param("(0, 1) @ (0, R)", False, False, id="an-interval-open-at-a-name-above"),
]


@pytest.mark.parametrize("written, above, below", INFINITY_BY_FORM)
def test_the_form_of_a_declared_set_shows_which_infinities_it_may_hold(written, above, below):
    declared = declared_set_of(f"β : {written}")
    assert may_hold_infinity(declared, negative=False) is above
    assert may_hold_infinity(declared, negative=True) is below


# named sets written with a bar, each with whether it may hold inf and whether
# it may hold -inf. A condition excludes inf where it bounds the name that the
# set binds, x, strictly from above, `x < e` with any `e`, or from above by a
# number, `x <= 5`; it excludes -inf where it bounds x from below in the same
# two ways; both hold also where the condition writes x on its right side. A
# weak bound of x by another name, `x >= T`, excludes neither.
INFINITY_BY_CONDITIONS = [
    pytest.param("{x : ℝ̄ | x < 100}", False, True, id="a-strict-upper-bound"),
    pytest.param(
        "{x : ℝ̄ | 100 > x}", False, True, id="a-strict-upper-bound-with-the-name-on-the-right"
    ),
    pytest.param(
        "{x : ℝ̄ | 0 <= x}", True, False, id="a-lower-bound-by-a-number-with-the-name-on-the-right"
    ),
    pytest.param("{x : ℝ̄ | x >= T}", True, True, id="a-lower-bound-by-a-name"),
]


@pytest.mark.parametrize("written, above, below", INFINITY_BY_CONDITIONS)
def test_the_conditions_of_a_named_set_with_a_bar_show_which_infinities_it_may_hold(
    written, above, below
):
    term, _ = parse_with_spans(f"H := {written}\n", "t.bl")
    defined = term.items[-1].core.value.set
    assert isinstance(defined, Comprehension)
    assert may_hold_infinity(defined, negative=False) is above
    assert may_hold_infinity(defined, negative=True) is below


def variable_sets(text):
    """The declared set of each variable of the stage `text`, as printed, or
    None where the variable has none, by the identity of the variable."""
    return {
        identity: None if sort.domain is None else to_source(sort.domain)
        for identity, sort in variables(stage_from_text(text)).items()
    }


# a stage whose arrival variables x, y and z are listed with a set on the
# headers of two blocks; `R++` is a second spelling of ℝ₊₊, and the named set
# Xa, which the stage defines by a set with a bar, is a set that the package
# does not intersect with another
THREE_VARIABLES_LISTED_TWICE = (
    "@stage: t\n"
    "Xa := {q : ℝ | q >= 1}\n"
    "[id=b, (x : ℝ, y : [0, 2), z : Xa) : !arvl -> (w : ℝ) : !dcsn] {\n    w = x\n}\n"
    "[id=d, (x : R++, y : (1, 3], z : Xa) : !arvl -> (v : ℝ) : !dcsn] {\n    v = x\n}\n"
)


# a stage whose arrival variable x is listed on the interval [-inf, inf) and
# on the reals
ONE_VARIABLE_ON_THE_EXTENDED_AND_THE_REAL_LINE = (
    "@stage: t\n"
    "[id=b, (x : [-inf, inf)) : !arvl -> (w : ℝ) : !dcsn] {\n    w = x\n}\n"
    "[id=d, (x : ℝ) : !arvl -> (v : ℝ) : !dcsn] {\n    v = x\n}\n"
)


# a stage whose arrival variable x is listed on the named set Xa and on ℝ₊, a
# pair that the package does not intersect
ONE_VARIABLE_ON_TWO_SETS_NOT_INTERSECTED = (
    "@stage: t\n"
    "Xa := {q : ℝ | q >= 1}\n"
    "[id=b, (x : Xa) : !arvl -> (w : ℝ) : !dcsn] {\n    w = x\n}\n"
    "[id=d, (x : ℝ₊) : !arvl -> (v : ℝ) : !dcsn] {\n    v = x\n}\n"
)


@pytest.mark.parametrize(
    "text, identities, sets",
    [
        pytest.param(
            THREE_VARIABLES_LISTED_TWICE,
            ("t:arvl:x", "t:arvl:y", "t:arvl:z"),
            ("ℝ₊₊", "(1, 2)", "Xa"),
            id="three-variables-listed-twice",
        ),
        pytest.param(
            ONE_VARIABLE_ON_THE_EXTENDED_AND_THE_REAL_LINE,
            ("t:arvl:x",),
            ("ℝ",),
            id="an-interval-of-the-extended-reals-and-the-reals",
        ),
    ],
)
def test_a_variable_carries_the_intersection_of_the_sets_of_its_listings(text, identities, sets):
    found = variable_sets(text)
    assert tuple(found[identity] for identity in identities) == sets


def test_a_variable_whose_listed_sets_the_package_does_not_intersect_carries_no_set():
    assert variable_sets(ONE_VARIABLE_ON_TWO_SETS_NOT_INTERSECTED)["t:arvl:x"] is None


# a copy of the stage file `generation.bl` of the folder
# `benhabib-bisin-zhu-2011`, kept with the tests, whose decision variable r,
# the return, is declared on ℝ₊₊ @ [ρ, inf) with the parameter ρ
GENERATION = f"{COPIED_FILES_FOLDER}/benhabib-bisin-zhu-2011/generation.bl"


def test_a_variable_may_be_declared_on_a_set_bounded_by_a_parameter():
    stage = stage_from_file(GENERATION)
    assert to_source(variables(stage)["generation:dcsn:r"].domain) == "ℝ₊₊ @ [ρ, inf)"


def test_the_observable_set_of_the_policy_block_is_written_with_a_bound_that_names_a_parameter():
    text = (
        corpus_text("cons_obs")
        .replace("Xa := ℝ₊", "Xa := ℝ\nθ : ℝ₊")
        .replace("μ[>]   : ℝ₊ ⟂ a >= 0", "μ[>]   : ℝ₊ ⟂ a >= -θ")
    )
    card = str(stage_from_text(text, "cons_obs.bl").builder.policy)
    # the card writes the name of the set Xa in roman type; it lists the
    # coordinates a and μ, with no perch mark, before the bar; and it writes
    # the slack of a ≥ −θ as a − (−θ)
    assert "A≻,policy = {a, μ ∈ Xa × ℝ₊ | a ≥ −θ ∧ μ · (a − (−θ)) = 0}" in card
