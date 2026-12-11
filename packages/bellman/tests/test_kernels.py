"""The kernel of an operation and the function compiled from it: what its
record prints, the routes that read it, the arguments and the values of its
function `func` and of the plain function `func.compiled`, arrays and
products of sets, the kernels of the policy builder, closed forms of
certainty equivalents, and JAX. The record of a builder's kernels, the
operations that compile to no function, the text of a kernel in another
version, Numba and pickle stand in test_kernel_records_numba_and_pickle.py."""

import functools
import inspect
import math
import re
import types

import numpy
import pytest
from application_files import (
    BUFFER_STOCK_BASELINE_CALIBRATION,
    BUFFER_STOCK_METHODS,
    MARKET_RESOURCES,
    PERFECT_FORESIGHT_CALIBRATION,
    ROOT,
    SA_SAVINGS_CALIBRATIONS,
    TENURE_CALIBRATION,
    consumption_at_human_wealth,
    stage_file_id,
)
from skips import require_package
from snapshot.record import ELABORATED_FILES
from stage_builders import boxes_inside_bubble, methodized_by, stage_from_text
from stage_graphs import DECISION_PULLBACK
from stage_texts import (
    BUFFER_STOCK_XA_DEFINITION,
    CONSUMPTION,
    EGM_LINES,
    HUMAN_WEALTH_DEFINITION,
    JOINT_CHOICE,
    LINEAR_EVALUATION,
    Y_IDENTITY,
    buffer_stock_text_with_changes,
    changed,
    cons_text_with_policy_lines,
    corpus_text,
    two_nodes_text_with_changes,
)
from two_sets import one_row_by_default

from bellman.refusal_examples import EXPLICIT_POLICY
from bellman.refusals import ConstructionError
from bellman.stage import TransitionMatrix
from bellman.stage.binding_verbs import calibrate, methodize
from bellman.stage.boxes import kind_of
from bellman.stage.denotations import card
from bellman.stage.kernels import derivative_pieces, kernel_of
from bellman.syntax import terms
from bellman.typing import typed_expressions

# the aggregation of the backward decision builder, which applies the
# aggregator 𝐺; a compiled kernel writes the continuation value V≻ as the
# Python name V_cntn
DECISION_AGGREGATION = "cntn_to_dcsn:Aggregation"


@pytest.fixture(scope="module")
def cons_at_rho_two(cons):
    """The consumption stage without methods, calibrated at ρ = 2."""
    return cons.bind({"ρ": 2.0})


@pytest.fixture(scope="module")
def cons_at_rho_three(cons):
    """The consumption stage without methods, calibrated at ρ = 3."""
    return cons.bind({"ρ": 3.0})


@pytest.mark.parametrize(
    ("operation", "printed"),
    [
        pytest.param(
            DECISION_PULLBACK,
            "𝑔≻ : (m_d : Xm, c : ℝ₊₊) → Xa,  c ∈ Γ(m_d)\na = 𝑔≻(m_d, c) = m_d − c",
            id="pullback",
        ),
        pytest.param(
            DECISION_AGGREGATION,
            "𝐺≻ : (V≻ : [−∞, ∞), m_d : Xm, c : ℝ₊₊) → [−∞, ∞),  c ∈ Γ(m_d)\n"
            "V∼ = 𝐺≻(V≻, m_d, c) = 𝑢(c) + V≻",
            id="aggregation",
        ),
        # no declaration gives a set of the derivative, so the rule stands on
        # one line with the set of its argument
        pytest.param(
            "marginal:Derivative:1",
            "D_{m_d}V∼ = 𝐺_marginal≻(c) = 𝑑𝑢(c),  c ∈ ℝ₊₊",
            id="derivative-line-without-a-result-set",
        ),
    ],
)
def test_the_kernel_of_an_operation_prints_the_function_that_the_operation_applies(
    cons_at_rho_two, operation, printed
):
    assert kernel_of(cons_at_rho_two, operation).math == printed


@pytest.mark.parametrize(
    ("operation", "signature", "parameters"),
    [
        pytest.param(DECISION_PULLBACK, "(m_d, c)", (), id="pullback"),
        pytest.param(DECISION_AGGREGATION, "(V_cntn, m_d, c, ρ)", ("ρ",), id="aggregation"),
    ],
)
def test_a_compiled_kernel_takes_the_arguments_of_its_kernel_then_the_parameters_it_reads(
    cons_at_rho_two, operation, signature, parameters
):
    assert str(inspect.signature(kernel_of(cons_at_rho_two, operation).func.compiled)) == signature
    assert kernel_of(cons_at_rho_two, operation).parameters == parameters


@pytest.fixture(scope="module")
def buffer_stock_with_its_methods(buffer_stock):
    """The buffer-stock stage with its methods file, at its baseline
    calibration, where R = Γ = 1.03, β = 0.96 and ρ = 2."""
    return methodize(buffer_stock, ROOT / BUFFER_STOCK_METHODS).bind(
        BUFFER_STOCK_BASELINE_CALIBRATION
    )


def test_the_aggregator_of_the_decision_builder_is_one_record_by_its_three_routes(
    buffer_stock_with_its_methods,
):
    builder = buffer_stock_with_its_methods.builder["cntn_to_dcsn"]
    owner, operation = builder.G, builder["Aggregation"].kernel
    assert owner == operation == builder.kernels()["Aggregation"]
    assert (owner.key, owner.address, owner.name) == (
        "Aggregation",
        "cntn_to_dcsn:Aggregation",
        "𝐺≻",
    )


def test_an_operation_answers_one_record_at_the_builder_grain_and_at_the_primitive_grain(
    buffer_stock_with_its_methods,
):
    builder = buffer_stock_with_its_methods.builder["cntn_to_dcsn"]
    assert builder.primitives["Aggregation"].kernel is builder.G


def test_the_law_of_the_arrival_builder_and_one_output_of_the_aggregator_evaluate_at_a_point(
    buffer_stock_with_its_methods,
):
    law = buffer_stock_with_its_methods.builder["arvl_to_dcsn"].g
    aggregator = buffer_stock_with_its_methods.builder["cntn_to_dcsn"].G
    # m = R·k/(Γ·ψ) + ξ with R = Γ: 2.5 at (k, ψ, ξ) = (2, 1, 0.5), and 4.5
    # where the keyword gives R the value 2.06 = 2Γ
    assert law.func(2.0, 1.0, 0.5) == pytest.approx(2.5)
    assert law.func(2.0, 1.0, 0.5, R=2.06) == pytest.approx(4.5)
    # V∼ = 𝑢(c) + β·V≻ with 𝑢(c) = −1/c at ρ = 2: −2 + 0.96 at V≻ = 1
    # and c = 0.5
    assert aggregator["V"].arguments == ("V≻", "c")
    assert aggregator["V"].func(1.0, 0.5) == pytest.approx(-1.04)


# calls by name of 𝐺≻(V≻, h_min≻, m, c), the aggregator of the decision builder
# of buffer stock, at V≻ = 1, h_min≻ = 0 and c = 0.5, where (V∼, h_min∼) is
# (−1.04, 0); no output reads m
@pytest.mark.parametrize(
    ("stage_name", "named"),
    [
        pytest.param(
            "buffer_stock_with_its_methods",
            {"V≻": 1.0, "h_min≻": 0.0, "m": 2.0, "c": 0.5},
            id="printed-names",
        ),
        pytest.param(
            "buffer_stock_with_its_methods",
            {"V[>]": 1.0, "h_min[>]": 0.0, "c": 0.5},
            id="written-names-without-m",
        ),
        pytest.param(
            "buffer_stock_with_its_methods",
            {"V": 1.0, "h_min": 0.0, "c": 0.5},
            id="bare-names-without-m",
        ),
        pytest.param(
            "buffer_stock",
            {"V": 1.0, "h_min": 0.0, "c": 0.5, "β": 0.96, "ρ": 2.0},
            id="parameters-given-on-a-stage-without-a-calibration",
        ),
    ],
)
def test_a_call_by_name_matches_a_name_as_a_key_at_a_perch_is_matched(request, stage_name, named):
    aggregator = request.getfixturevalue(stage_name).builder["cntn_to_dcsn"].G
    assert aggregator.func(**named) == pytest.approx((-1.04, 0.0))


@pytest.mark.parametrize(
    ("stage_name", "named", "error", "phrase"),
    [
        pytest.param(
            "buffer_stock_with_its_methods",
            {"V": 1.0, "h_min": 0.0, "c": 0.5, "ζ": 1.0},
            TypeError,
            "unexpected keyword argument 'ζ'",
            id="a-name-of-no-argument-and-no-parameter",
        ),
        pytest.param(
            "buffer_stock_with_its_methods",
            {"V": 1.0, "c": 0.5},
            TypeError,
            "missing the arguments h_min≻",
            id="an-argument-that-an-output-reads",
        ),
        pytest.param(
            "buffer_stock",
            {"V": 1.0, "h_min": 0.0, "c": 0.5},
            AttributeError,
            "the parameter 'β' has no value on this version",
            id="a-parameter-on-a-stage-without-a-calibration",
        ),
    ],
)
def test_a_call_is_refused_where_a_name_matches_nothing_or_a_value_is_missing(
    request, stage_name, named, error, phrase
):
    aggregator = request.getfixturevalue(stage_name).builder["cntn_to_dcsn"].G
    with pytest.raises(error, match=re.escape(phrase)):
        aggregator.func(**named)


def test_the_sort_of_a_kernel_pairs_each_argument_and_output_with_its_declared_set(
    buffer_stock_with_its_methods,
):
    aggregator = buffer_stock_with_its_methods.builder["cntn_to_dcsn"].G
    assert aggregator.sort.outputs == (
        ("V∼", terms.Named("ℝ")),
        ("h_min∼", terms.Named("ℝ₊")),
    )
    candidate = buffer_stock_with_its_methods.builder.policy.kernels()[
        "g_cntn_to_dcsn:Aggregation"
    ]
    # no declaration gives a set of the derivative D_{a}V≻
    assert candidate.sort.inputs[2] == ("D_{a}V≻", None)


@pytest.mark.parametrize(
    ("read", "phrase"),
    [
        pytest.param(
            lambda stage: stage.builder.policy.G,
            "the keys of its kernels are 'g_cntn_to_dcsn:Aggregation'",
            id="the-aggregator-of-the-policy-builder",
        ),
        pytest.param(
            lambda stage: stage.builder["cntn_to_dcsn"].g,
            'stage.builder["dcsn_to_cntn"].g',
            id="the-law-of-a-backward-builder",
        ),
        pytest.param(
            lambda stage: stage.builder["dcsn_to_cntn"].G,
            'stage.builder["dcsn_to_cntn"].g',
            id="the-aggregator-of-a-forward-builder",
        ),
        pytest.param(
            lambda stage: stage.cntn["V"].d["a"].kernel,
            "no line states it, so it is supplied with the input. It has no kernel.",
            id="a-derivative-that-no-line-states",
        ),
    ],
)
def test_a_read_of_a_kernel_that_its_owner_does_not_have_names_the_read_that_answers(
    buffer_stock_with_its_methods, read, phrase
):
    with pytest.raises(AttributeError) as refused:
        read(buffer_stock_with_its_methods)
    assert phrase in str(refused.value)


def test_the_kernel_of_a_derivative_line_is_read_at_its_derivative_and_by_its_key(
    buffer_stock_with_its_methods,
):
    stage = buffer_stock_with_its_methods
    held = stage.dcsn["V"].d["m"].kernel
    assert held == stage.builder["cntn_to_dcsn"].kernels()["marginal:Derivative:1"]
    assert (held.address, held.name, held.arguments, held.outputs) == (
        "cntn_to_dcsn.marginal:Derivative:1",
        "𝐺_marginal≻",
        ("c",),
        ("D_{m}V∼",),
    )
    # 𝑑𝑢(c) = c^(−ρ) = 4 at c = 0.5 and ρ = 2
    assert held.func(0.5) == pytest.approx(4.0)


def test_an_integrand_is_named_by_its_printed_expression_and_its_rule_has_no_left_side(
    buffer_stock_with_its_methods,
):
    integrand = buffer_stock_with_its_methods.builder["dcsn_to_arvl"]["value:Aggregation:1"]
    assert integrand.kernel.outputs == ("(Γ · ψ)^(1 − ρ) · V∼",)
    assert integrand.kernel.math.startswith("𝐺_value:1≺(V∼, k, ψ, ξ) = (Γ · ψ)^(1 − ρ) · V∼,  ")


def printed_kernels(version):
    """The printed kernel of every operation of every builder of `version`,
    with the section of a law at a label, and of every derivative line."""
    found = []
    for name in version.builder.list():
        builder = version.builder[name]
        for entry in builder.list().entries:
            if entry.kind == "primitive":
                held = builder[entry.key].kernel
                found.extend(item for item in (held, held.section) if item is not None)
        found.extend(kernel_of(version, piece) for piece in derivative_pieces(version, name))
    return found


@pytest.mark.parametrize("src", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_no_two_kernels_of_a_stage_print_under_one_name_and_no_kernel_repeats_a_name(
    read_only_stage_from_file, src
):
    rules, repeated = {}, []
    for held in printed_kernels(read_only_stage_from_file(src)):
        if held.name is None:
            continue
        rules.setdefault(held.name, set()).add(held.math)
        names = list(held.arguments) + list(held.outputs)
        if len(set(names)) != len(names):
            repeated.append((held.name, names))
    # the operations applying one law print the one kernel of that law
    assert {name: rule for name, rule in rules.items() if len(rule) > 1} == {}
    assert repeated == []


def test_two_coordinates_of_one_name_in_one_kernel_each_carry_the_mark_of_their_perch():
    # the law of motion writes the continuation state m from the decision
    # state m
    text = CONSUMPTION.replace(
        "(a : ℝ) : !cntn] {\n    a = m - c", "(m : ℝ) : !cntn] {\n    m[>] = m - c"
    )
    law = stage_from_text(text).builder["dcsn_to_cntn"].primitives["Pushforward"]
    assert (law.kernel.arguments, law.kernel.outputs) == (("m∼", "c"), ("m≻",))
    assert law.kernel.math.endswith("𝑔≻(m∼, c) = m∼ − c")
    assert str(inspect.signature(law.kernel.func.compiled)) == "(m_dcsn, c)"


def test_a_kept_constant_carries_the_mark_of_its_perch_in_the_law_and_in_the_aggregator(tenure):
    law, aggregator = tenure.builder["dcsn_to_cntn"].g, tenure.builder["cntn_to_dcsn"].G
    assert {"age_kp≻", "age_adj≻"} <= set(law.arguments)
    assert "age_kp≻" in aggregator.arguments


# the pullback of tenure along the branch `keep`, whose kernel holds the
# section of the law at that label
KEEP_PULLBACK = "cntn_to_dcsn:Pullback:keep"


# the Python name of a kernel's function, read from its printed name: the mark
# as the word of the perch and every other sign as `_`
@pytest.mark.parametrize(
    ("stage_name", "read", "python_name"),
    [
        pytest.param(
            "buffer_stock_with_its_methods",
            lambda stage: stage.builder["cntn_to_dcsn"].G,
            "G_cntn",
            id="aggregator",
        ),
        pytest.param(
            "buffer_stock_with_its_methods",
            lambda stage: stage.builder["dcsn_to_arvl"]["value:Aggregation:1"].kernel,
            "G_value_1_arvl",
            id="integrand",
        ),
        pytest.param(
            "buffer_stock_with_its_methods",
            lambda stage: stage.dcsn["V"].d["m"].kernel,
            "G_marginal_cntn",
            id="derivative-line",
        ),
        pytest.param(
            "tenure",
            lambda stage: stage.builder.bwd.primitives[KEEP_PULLBACK].kernel.section,
            "g_keep_cntn",
            id="section-of-a-law",
        ),
    ],
)
def test_the_function_of_a_kernel_is_named_from_the_printed_name_of_the_kernel(
    request, stage_name, read, python_name
):
    assert read(request.getfixturevalue(stage_name)).func.compiled.__name__ == python_name


def test_the_comment_lines_of_a_kernels_text_name_its_stage_file_output_sets_and_names(
    cons, cons_at_rho_two
):
    phrases = [
        "cons, cntn_to_dcsn:Aggregation",
        "cons.bl sha256 " + cons.provenance["sha256"],
        "output V",
        "ρ ∈ [1, inf)",
        "V_cntn is V≻",
        "u is 𝑢",
    ]
    text = kernel_of(cons_at_rho_two, DECISION_AGGREGATION).python
    assert [phrase for phrase in phrases if phrase not in text] == []


def test_a_changed_law_of_motion_gives_the_pullback_a_new_kernel(cons_at_rho_two):
    text = changed(corpus_text("cons"), ("    a = m_d - c\n", "    a = (m_d - c)/2\n"))
    halved = stage_from_text(text, "cons.bl").bind({"ρ": 2.0})
    assert kernel_of(halved, DECISION_PULLBACK).math.endswith("= 𝑔≻(m_d, c) = (m_d − c)/2")
    assert (
        kernel_of(halved, DECISION_PULLBACK).python
        != kernel_of(cons_at_rho_two, DECISION_PULLBACK).python
    )
    # (m_d, c) = (2, 0.5): (2 - 0.5)/2 under the changed law, 2 - 0.5
    # under the law of cons.bl
    assert (
        float(kernel_of(halved, DECISION_PULLBACK).func.compiled(2, 0.5)),
        float(kernel_of(cons_at_rho_two, DECISION_PULLBACK).func.compiled(2, 0.5)),
    ) == (0.75, 1.5)


def test_a_new_calibration_passes_its_values_to_the_function_already_made(
    cons_at_rho_two, cons_at_rho_three
):
    aggregator = kernel_of(cons_at_rho_two, DECISION_AGGREGATION).func.compiled
    again = kernel_of(cons_at_rho_three, DECISION_AGGREGATION)
    assert again.python == kernel_of(cons_at_rho_two, DECISION_AGGREGATION).python
    assert again.parameter_values == (3.0,)
    # (V≻, m_d, c) = (4, 2, 1): 𝑢(1) + 4 = 1/(1 - ρ) + 4, which is 3.5 at
    # ρ = 3 and 3 at ρ = 2
    assert float(aggregator(4, 2, 1, *again.parameter_values)) == 3.5
    assert float(aggregator(4, 2, 1, 2.0)) == 3.0


def test_a_symbolic_kernel_has_the_text_and_parameters_of_a_calibrated_one_and_no_values(
    cons, cons_at_rho_three
):
    symbolic = kernel_of(cons, DECISION_AGGREGATION)
    calibrated = kernel_of(cons_at_rho_three, DECISION_AGGREGATION)
    assert (symbolic.python, symbolic.parameters, symbolic.parameter_values) == (
        calibrated.python,
        ("ρ",),
        None,
    )


def test_a_compiled_kernel_given_numbers_returns_a_number(cons_at_rho_two):
    # (m_d, c) = (2, 0.5): the saving 2 - 0.5
    saved = kernel_of(cons_at_rho_two, DECISION_PULLBACK).func.compiled(2.0, 0.5)
    assert isinstance(saved, float) and saved == 1.5


@pytest.fixture(scope="module")
def cons_obs_with_resources_in_its_value():
    """The stage `cons_obs.bl` with its value line V = m_d*𝑢(c) + V[>], reading
    m_d, which its block's header does not list, calibrated at ρ = 2."""
    text = changed(
        corpus_text("cons_obs"), ("V        = 𝑢(c) + V[>]", "V        = m_d*𝑢(c) + V[>]")
    )
    return stage_from_text(text, "cons_obs.bl").bind({"ρ": 2})


# a stage whose decision value V = m*V[>] reads the decision state m, and
# whose arrival value V[<] = E_{ε}(m*V) reads it through the law of motion
# m = k*b + ε
VALUE_TIMES_STATE = (
    "@stage: target_read\n\nk : ℝ₊₊\n\nε : ℝ\nε ~ N(0, 1)\n\n"
    "[id=arvl_to_dcsn, (b : ℝ, ε) : !arvl -> (m : ℝ) : !dcsn] {\n    m = k*b + ε\n}\n\n"
    "[id=dcsn_to_cntn, (m) : !dcsn -> (m_a : ℝ) : !cntn] {\n    m_a = m\n}\n\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = m*V[>]                   :: [id=value]\n}\n\n"
    "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n"
    "    V[<] = E_{ε}(m*V)            :: [id=value]\n}\n"
)


@pytest.fixture(scope="module")
def stage_reading_a_state_in_its_values():
    """The stage of `VALUE_TIMES_STATE`, whose value lines read the
    decision state m, calibrated at k = 2."""
    return stage_from_text(VALUE_TIMES_STATE).bind({"k": 2})


@pytest.mark.parametrize(
    ("stage", "arguments", "value"),
    [
        # (V≻, m_d, c) = (4, 2, 1) and ρ = 2: 2*𝑢(1) + 4 = 2*(-1) + 4
        pytest.param(
            "cons_obs_with_resources_in_its_value", (4, 2, 1), 2.0, id="resources-times-utility"
        ),
        # (V≻, m) = (1, 3): 3*1
        pytest.param(
            "stage_reading_a_state_in_its_values", (1.0, 3.0), 3.0, id="state-times-continuation"
        ),
    ],
)
def test_a_backward_aggregation_reads_a_state_of_its_output_perch_as_an_argument_of_its_kernel(
    request, stage, arguments, value
):
    version = request.getfixturevalue(stage)
    aggregator = kernel_of(version, DECISION_AGGREGATION).func.compiled
    values = kernel_of(version, DECISION_AGGREGATION).parameter_values
    assert float(aggregator(*arguments, *values)) == value


def test_an_arrival_aggregation_reads_a_decision_state_through_the_law_of_motion(
    stage_reading_a_state_in_its_values,
):
    operation = "dcsn_to_arvl.value:Aggregation:1"
    values = kernel_of(stage_reading_a_state_in_its_values, operation).parameter_values
    # (V, b, ε) = (1, 1, 0.5) and k = 2: (2*1 + 0.5)*1
    assert (
        kernel_of(stage_reading_a_state_in_its_values, operation).func.compiled(
            1.0, 1.0, 0.5, *values
        )
        == 2.5
    )


# a forward block whose second output n = m + b reads its first output
# m = k*b + ε
TWO_OUTPUTS_IN_ORDER = (
    "@stage: g_output_read\n\nk : ℝ₊₊\n\nε : ℝ\nε ~ N(0, 1)\n\n"
    "[id=arvl_to_dcsn, (b : ℝ, ε) : !arvl -> (m : ℝ, n : ℝ) : !dcsn] {\n"
    "    m = k*b + ε                  :: [id=first_output]\n"
    "    n = m + b                    :: [id=second_output]\n}\n\n"
    "[id=dcsn_to_cntn, (m, n) : !dcsn -> (m_a : ℝ, n_a : ℝ) : !cntn] {\n"
    "    m_a = m\n    n_a = n\n}\n\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = V[>]\n}\n\n"
    "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n    V[<] = E_{ε}(V)\n}\n"
)


def test_a_law_whose_second_output_reads_the_first_compiles_to_both_outputs_in_order():
    stage = stage_from_text(TWO_OUTPUTS_IN_ORDER).bind({"k": 2})
    # (b, ε, k) = (1, 0.5, 2): m = 2*1 + 0.5 and n = m + 1
    numpy.testing.assert_allclose(
        kernel_of(stage, "arvl_to_dcsn:Pushforward").func.compiled(1.0, 0.5, 2), (2.5, 3.5)
    )


# the function 𝑢 of cons.bl, written in closed form
UTILITY = "𝑢(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)"


@pytest.fixture(scope="module")
def cons_with_utility_as_an_alias():
    """The consumption stage whose 𝑢 is an alias of a function `utility`
    written in closed form, calibrated at ρ = 2."""
    text = changed(
        corpus_text("cons"), (UTILITY, "utility(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)\n𝑢 := utility")
    )
    return stage_from_text(text, "cons.bl").bind({"ρ": 2.0})


@pytest.fixture(scope="module")
def cons_with_utility_as_a_derivative():
    """The consumption stage whose 𝑢 is the derivative D_{c}(utility) of a
    function written in closed form, calibrated at ρ = 2."""
    text = changed(
        corpus_text("cons"), (UTILITY, "utility(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)\n𝑢 := D_{c}(utility)")
    )
    return stage_from_text(text, "cons.bl").bind({"ρ": 2.0})


def test_the_function_of_a_kernel_is_made_through_an_alias_and_refused_through_a_derivative(
    cons_with_utility_as_an_alias, cons_with_utility_as_a_derivative
):
    aggregator = kernel_of(cons_with_utility_as_an_alias, DECISION_AGGREGATION).func.compiled
    # (V≻, m_d, c, ρ) = (4, 2, 0.5, 2): 𝑢(0.5) + 4 = -2 + 4
    assert float(aggregator(4, 2, 0.5, 2.0)) == 2.0
    with pytest.raises(ConstructionError) as refused:
        kernel_of(cons_with_utility_as_a_derivative, DECISION_AGGREGATION).func
    assert refused.value.rule == "kernel-form" and "𝑢 := D_{c}(utility)" in refused.value.message


def test_a_kernel_text_is_written_for_a_function_reached_by_an_alias_and_not_for_a_derivative(
    cons_with_utility_as_an_alias, cons_with_utility_as_a_derivative
):
    assert "utility is 𝑢" in kernel_of(cons_with_utility_as_an_alias, DECISION_AGGREGATION).python
    assert kernel_of(cons_with_utility_as_a_derivative, DECISION_AGGREGATION).python is None


@pytest.fixture(scope="module")
def joint_choice_stage():
    """The stage of `JOINT_CHOICE`, with the control u declared on ℝ × ℝ and
    the law of motion a = x_d + u[1] + u[2], calibrated with no parameter."""
    return stage_from_text(JOINT_CHOICE).bind({})


@pytest.mark.parametrize(
    ("operation", "signature"),
    [
        pytest.param(DECISION_PULLBACK, "(x_d, u)", id="pullback"),
        pytest.param(DECISION_AGGREGATION, "(V_cntn, x_d, u)", id="aggregation"),
    ],
)
def test_a_control_on_a_product_of_two_sets_is_one_argument_of_a_compiled_kernel(
    joint_choice_stage, operation, signature
):
    assert (
        str(inspect.signature(kernel_of(joint_choice_stage, operation).func.compiled)) == signature
    )


@pytest.mark.parametrize(
    ("operation", "arguments", "value"),
    [
        # a = x_d + u[1] + u[2] at x_d = [10, 20] and u = [(1, 2), (3, 4)]
        pytest.param(
            DECISION_PULLBACK,
            (numpy.array([10, 20]), [[1, 2], [3, 4]]),
            [13, 27],
            id="pullback-on-arrays",
        ),
        # V = -u[1]^2 - u[2]^2 + V≻ at V≻ = [10, 30], x_d = [10, 20] and the
        # same u
        pytest.param(
            DECISION_AGGREGATION,
            (numpy.array([10, 30]), [10, 20], [[1, 2], [3, 4]]),
            [5, 5],
            id="aggregation-on-arrays",
        ),
        # a = 10 + 1 + 2 at one point, u given as a tuple
        pytest.param(DECISION_PULLBACK, (10, (1, 2)), 13, id="pullback-at-one-point"),
    ],
)
def test_a_compiled_kernel_reads_the_components_of_a_product_control_on_its_last_axis(
    joint_choice_stage, operation, arguments, value
):
    result = kernel_of(joint_choice_stage, operation).func.compiled(*arguments)
    assert numpy.shape(result) == numpy.shape(value)
    numpy.testing.assert_array_equal(result, value)


def test_a_compiled_kernel_does_not_check_the_declared_shape_of_a_product_control(
    joint_choice_stage,
):
    # a = 10 + 1 + 2; the component 3 is not read
    assert (
        float(kernel_of(joint_choice_stage, DECISION_PULLBACK).func.compiled(10, (1, 2, 3))) == 13
    )


# the headers and the value lines of the blocks cntn_to_dcsn and dcsn_to_arvl
# of the buffer-stock stage file
DECISION_VALUE_HEADER = (
    "(V[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !vlu @ !cnst, c) : !cntn"
    " -> (V : ℝ @ !vlu, h_min : ℝ₊ @ !vlu @ !cnst) : !dcsn]"
)


DECISION_VALUE_LINE = "    V = 𝑢(c) + β*V[>]               :: [id=value]\n"


ARRIVAL_VALUE_HEADER = (
    "(V, h_min) : !dcsn -> (V[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !vlu @ !cnst) : !arvl]"
)


ARRIVAL_VALUE_LINE = "    V[<] = E_{ψ,ξ}((Γ*ψ)^(1-ρ) * V)     :: [id=value]\n"


def aggregation_with_a_second_field(line, declarations="b : ℝ\n"):
    """The aggregation of the buffer-stock stage with a second value field Θ
    that `line` writes, with `declarations` added and calibrated at b = -1."""
    text = buffer_stock_text_with_changes(
        (BUFFER_STOCK_XA_DEFINITION, BUFFER_STOCK_XA_DEFINITION + declarations),
        (
            DECISION_VALUE_HEADER,
            "(V[>] : ℝ @ !vlu, Θ[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !vlu @ !cnst, c) : !cntn"
            " -> (V : ℝ @ !vlu, Θ : ℝ @ !vlu, h_min : ℝ₊ @ !vlu @ !cnst) : !dcsn]",
        ),
        (DECISION_VALUE_LINE, f"{DECISION_VALUE_LINE}    {line}\n"),
        (
            ARRIVAL_VALUE_HEADER,
            "(V, Θ, h_min) : !dcsn"
            " -> (V[<] : ℝ @ !vlu, Θ[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !vlu @ !cnst) : !arvl]",
        ),
        (ARRIVAL_VALUE_LINE, f"{ARRIVAL_VALUE_LINE}    Θ[<] = E_{{ψ,ξ}}(Θ)\n"),
    )
    stage = stage_from_text(text, "buffer_stock.bl").bind(
        {"calibration": {**BUFFER_STOCK_BASELINE_CALIBRATION, "b": -1.0}}
    )
    return stage.builder["cntn", "dcsn"]["Aggregation"]


@pytest.fixture(scope="module")
def aggregation_with_the_greater_of_two():
    """The aggregation of the buffer-stock stage whose second field is
    Θ = max(Θ[>], b)."""
    return aggregation_with_a_second_field("Θ = max(Θ[>], b)")


@pytest.fixture(scope="module")
def aggregation_with_the_lesser_of_two():
    """The aggregation of the buffer-stock stage whose second field is
    Θ = min(Θ[>], b)."""
    return aggregation_with_a_second_field("Θ = min(Θ[>], b)")


def values_at_one_point(aggregation, second_field):
    """The values V and Θ, as lists, of the compiled kernel of `aggregation` at
    V[>] = 1, 2, 3, Θ[>] = `second_field`, h_min[>] = 0, m = 2 and c = 0.5."""
    function = aggregation.kernel.func.compiled
    # the third output is the bound h_min, which the block keeps
    value, second, _ = function(
        numpy.array([1.0, 2.0, 3.0]),
        numpy.array(second_field),
        0.0,
        2.0,
        0.5,
        *aggregation.kernel.parameter_values,
    )
    return value.tolist(), second.tolist()


# the kernel reads the bound h_min, which the block keeps, by the name that its
# header lists and writes it as its last output; max and min print as the
# line writes them, where the card of the aggregator prints the supremum
@pytest.mark.parametrize(
    ("aggregation", "printed"),
    [
        pytest.param(
            "aggregation_with_the_greater_of_two",
            "(V∼, Θ∼, h_min∼) = 𝐺≻(V≻, Θ≻, h_min≻, m, c) = (𝑢(c) + β · V≻, max(Θ≻, b), h_min≻)",
            id="max",
        ),
        pytest.param(
            "aggregation_with_the_lesser_of_two",
            "(V∼, Θ∼, h_min∼) = 𝐺≻(V≻, Θ≻, h_min≻, m, c) = (𝑢(c) + β · V≻, min(Θ≻, b), h_min≻)",
            id="min",
        ),
    ],
)
def test_the_kernel_of_a_line_that_writes_max_or_min_prints_the_call_as_written(
    request, aggregation, printed
):
    held = request.getfixturevalue(aggregation).kernel
    assert held.math.splitlines()[1] == printed


@pytest.mark.parametrize(
    ("aggregation", "second_field"),
    [
        # the greater of Θ≻ = -2, -1 and 0.5 and b = -1
        pytest.param("aggregation_with_the_greater_of_two", [-1.0, -1.0, 0.5], id="max"),
        # the lesser of the same
        pytest.param("aggregation_with_the_lesser_of_two", [-2.0, -1.0, -1.0], id="min"),
    ],
)
def test_an_aggregation_with_max_or_min_gives_its_value_and_the_greater_or_lesser_argument(
    request, aggregation, second_field
):
    piece = request.getfixturevalue(aggregation)
    assert piece.kernel.parameters == ("b", "β", "ρ")
    assert piece.kernel.parameter_values == (-1.0, 0.96, 2.0)
    value, second = values_at_one_point(piece, [-2.0, -1.0, 0.5])
    # 𝑢(0.5) + β*V≻ = -2 + 0.96*V≻ at V≻ = 1, 2 and 3, at ρ = 2
    assert value == pytest.approx([-1.04, -0.08, 0.88])
    assert second == second_field


def test_a_function_named_max_that_the_stage_defines_is_the_function_called():
    piece = aggregation_with_a_second_field(
        "Θ = max(Θ[>], b)", "b : ℝ\nmax(x : ℝ, y : ℝ) := x + y\n"
    )
    assert piece.kernel.parameters == ("b", "β", "ρ")
    assert piece.kernel.parameter_values == (-1.0, 0.96, 2.0)
    # max(x, y) := x + y at Θ≻ = -2, -1 and 0.5 and b = -1
    assert values_at_one_point(piece, [-2.0, -1.0, 0.5])[1] == [-3.0, -2.0, -0.5]


def test_the_decision_pullback_reads_the_law_of_motion_at_the_policy_written_out(cons):
    pullback = cons.dcsn.builder.bwd["Pullback"].math
    identities = {
        str(identity) for identity in typed_expressions.free_identities(pullback.expression)
    }
    assert {"cons:function:dcsn:c", "cons:g:dcsn_to_cntn"} <= identities
    assert not any(":alias:" in identity for identity in identities)
    assert pullback.where == ()


@pytest.mark.parametrize(
    ("operation", "reads"),
    [
        pytest.param("Aggregation", True, id="aggregation-reads-it"),
        pytest.param("Evaluation", False, id="evaluation-does-not"),
    ],
)
def test_the_decision_aggregation_reads_the_policy_function_and_the_evaluation_does_not(
    cons, operation, reads
):
    expression = cons.dcsn.builder.bwd[operation].math.expression
    identities = {str(identity) for identity in typed_expressions.free_identities(expression)}
    assert ("cons:function:dcsn:c" in identities) == reads


@pytest.fixture(scope="module")
def two_nodes_with_a_shock_law_of_the_control():
    """The small stage `two_nodes` of the tests, whose shock y has here the
    law N(c, 1), which reads the control c."""
    text = two_nodes_text_with_changes(
        declarations="y ~ N(c,1)\nz : ℝ\nz ~ N(0,1)\n",
        header="(V[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu) : !dcsn]",
    )
    return stage_from_text(text)


def records_of_kind(graph, kind):
    """The record that `math` answers for each operation of kind `kind`
    of a builders graph at the primitive grain."""
    return [graph[name].math for name in graph.list() if kind_of(graph[name].box) == kind]


def test_an_expectation_by_a_law_of_the_control_holds_its_law_by_reference_not_at_the_policy(
    two_nodes_with_a_shock_law_of_the_control,
):
    builder = two_nodes_with_a_shock_law_of_the_control.dcsn.builder.bwd.primitives
    records = records_of_kind(builder, "Expectation")
    assert records
    for record in records:
        held = record.outputs[0].expression.body
        identities = typed_expressions.free_identities(record.expression)
        assert isinstance(held, terms.Operator) and held.head == "E"
        assert Y_IDENTITY in {str(item.identity) for item in record.definitions}
        assert "two_nodes:function:dcsn:c" not in {str(identity) for identity in identities}


def test_the_forward_extension_by_a_law_of_the_control_reads_the_control_through_the_policy(
    two_nodes_with_a_shock_law_of_the_control,
):
    builder = two_nodes_with_a_shock_law_of_the_control.dcsn.builder.fwd.primitives
    records = records_of_kind(builder, "ShockDraw")
    assert records
    identities = [
        {str(identity) for identity in typed_expressions.free_identities(record.expression)}
        for record in records
    ]
    assert any("two_nodes:function:dcsn:c" in found for found in identities)
    assert all("two_nodes:dcsn:c" not in found for found in identities)


# the candidate line of `EGM_LINES` with its clause, and as an equality
INVERSE_EULER_WITH_CLAUSE = "c[>]   <= 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>]) ⟂ a >= 0"


INVERSE_EULER_AS_EQUALITY = "c[>]   = 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>])"


# the operation that the candidate line and the grid line of the policy
# block form together
ENDOGENOUS_GRID = "policy.endoggrid:Aggregation"


@pytest.fixture(scope="module")
def interior_cons_text():
    """The consumption stage with the policy lines of `EGM_LINES`, its
    candidate line written as an equality without the clause ⟂ a >= 0."""
    return changed(
        cons_text_with_policy_lines("cons", EGM_LINES),
        (INVERSE_EULER_WITH_CLAUSE, INVERSE_EULER_AS_EQUALITY),
    )


@pytest.fixture(scope="module")
def interior_cons(interior_cons_text):
    """The stage of `interior_cons_text`, calibrated at ρ = 2."""
    return stage_from_text(interior_cons_text).bind({"ρ": 2.0})


def test_the_candidate_line_and_the_grid_line_form_one_aggregation_of_the_policy_builder(
    interior_cons,
):
    held = kernel_of(interior_cons, ENDOGENOUS_GRID)
    assert held.math.splitlines() == [
        "𝐺_policy.endoggrid≻ : (V≻ : [−∞, ∞), a : Xa, D_{a}V≻) → ℝ₊₊ × Xm",
        "(c≻, m_d≻) = 𝐺_policy.endoggrid≻(V≻, a, D_{a}V≻) = (𝑑𝑢𝑖𝑛𝑣(D_{a}V≻), a + 𝑑𝑢𝑖𝑛𝑣(D_{a}V≻))",
    ]
    # each output reads its own arguments, and neither reads V≻
    assert [held[output].arguments for output in held.outputs] == [
        ("D_{a}V≻",),
        ("a", "D_{a}V≻"),
    ]


def test_the_aggregation_of_the_two_lines_compiles_to_consumption_and_resources(interior_cons):
    aggregator = kernel_of(interior_cons, ENDOGENOUS_GRID).func.compiled
    assert str(inspect.signature(aggregator)) == "(V_cntn, a, D_a_V_cntn, ρ)"
    # (V≻, a, D_{a}V≻, ρ) = (0, 3, 4, 2): c = 4^(-1/2) and m_d = 3 + c
    assert tuple(map(float, aggregator(0.0, 3.0, 4.0, 2.0))) == (0.5, 3.5)
    assert tuple(map(float, aggregator(17.0, 3.0, 4.0, 2.0))) == (0.5, 3.5)


def test_the_card_of_the_aggregation_of_the_two_lines_quotes_both_lines(interior_cons):
    face = card(interior_cons, ENDOGENOUS_GRID)
    assert "c[>]   = 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>])" in face and "m_d[>] = a + c[>]" in face


def test_the_aggregation_of_the_two_lines_types_its_wires_by_the_declared_sets_of_their_fields(
    interior_cons,
):
    answer = interior_cons.builder.bwd["policy", "endoggrid:Aggregation"].math
    assert [(wire.name, wire.type) for wire in answer.inputs] == [("𝑉≻", "(a : Xa) → [−∞, ∞)")]
    assert [(wire.name, wire.type) for wire in answer.outputs] == [
        ("𝑐≻", "(a : Xa) → ℝ₊₊"),
        ("𝑚_d≻", "(a : Xa) → Xm"),
    ]


def test_the_function_of_the_identification_of_the_policy_block_is_refused_as_a_relation(
    interior_cons,
):
    # the candidate lines compile; a refusal here fails the test
    kernel_of(interior_cons, ENDOGENOUS_GRID).func.compiled
    relation = interior_cons.builder.bwd["policy", "cons_choice:Pullback"].box
    with pytest.raises(ConstructionError) as refused:
        kernel_of(interior_cons, relation).func
    assert refused.value.rule == "kernel-target"


def test_the_maximization_stands_as_the_condition_on_the_output_of_the_policy_builder(
    interior_cons,
):
    [declared] = interior_cons.builder.bwd["policy"].math.doc
    assert typed_expressions.format_expression(declared.statement, width=None) == (
        "c∼(m_d) ∈ argmax_{cp ∈ Γ(m_d)} [𝑢(cp) + V≻(𝑔(m_d, cp))]"
    )


def test_a_candidate_computed_from_the_saving_alone_reads_no_value_input(interior_cons_text):
    text = changed(interior_cons_text, (INVERSE_EULER_AS_EQUALITY, "c[>]   = a/2"))
    rule = stage_from_text(text).bind({"ρ": 2.0})
    assert kernel_of(rule, ENDOGENOUS_GRID).math.splitlines() == [
        "𝐺_policy.endoggrid≻ : (a : Xa) → ℝ₊₊ × Xm",
        "(c≻, m_d≻) = 𝐺_policy.endoggrid≻(a) = (a/2, a + a/2)",
    ]
    aggregator = kernel_of(rule, ENDOGENOUS_GRID).func.compiled
    assert str(inspect.signature(aggregator)) == "(a)"
    # a = 3: c = 3/2 and m_d = 3 + c
    assert tuple(map(float, aggregator(3.0))) == (1.5, 4.5)


def inverse_euler_line(text):
    """The line of `text` whose id is InvEuler."""
    return next(line for line in text.splitlines() if "[id=InvEuler]" in line)


def test_a_local_name_of_the_policy_block_is_folded_into_the_kernel_of_the_line_that_reads_it(
    interior_cons_text,
):
    line = inverse_euler_line(interior_cons_text)
    assert interior_cons_text.count(line) == 1
    scaled_line = line.replace("𝑑𝑢𝑖𝑛𝑣(D_{a}V[>])", "𝑑𝑢𝑖𝑛𝑣(x)    ")
    text = interior_cons_text.replace(
        line, "    x      = 2*D_{a}V[>]                 :: [id=scale]\n" + scaled_line
    )
    scaled = stage_from_text(text).bind({"ρ": 2.0})
    assert kernel_of(scaled, ENDOGENOUS_GRID).math.splitlines()[1] == (
        "(c≻, m_d≻) = 𝐺_policy.endoggrid≻(V≻, a, D_{a}V≻) = "
        "(𝑑𝑢𝑖𝑛𝑣(2 · D_{a}V≻), a + 𝑑𝑢𝑖𝑛𝑣(2 · D_{a}V≻))"
    )
    answer = scaled.builder.bwd["policy", "endoggrid:Aggregation"].math
    assert [
        (str(statement.address), statement.text)
        for statement in answer.kernel.statements
        if str(statement.address) == "policy.scale"
    ] == [("policy.scale", "x      = 2*D_{a}V[>]                 :: [id=scale]")]
    # (V≻, a, D_{a}V≻, ρ) = (0, 3, 2, 2): x = 2*2, c = 4^(-1/2) and
    # m_d = 3 + c
    aggregator = kernel_of(scaled, ENDOGENOUS_GRID).func.compiled
    assert tuple(map(float, aggregator(0.0, 3.0, 2.0, 2.0))) == (0.5, 3.5)


def test_a_candidate_of_the_policy_block_is_accepted_for_a_control_and_refused_for_another_name(
    interior_cons, interior_cons_text
):
    accepted = {str(key) for key in interior_cons.builder.bwd.primitives.list()}
    assert ENDOGENOUS_GRID in accepted
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(interior_cons_text.replace("c[>]", "cc[>]"))
    assert (refused.value.rule, refused.value.address) == (
        "candidate-coordinate",
        "policy.InvEuler",
    )


def test_the_policy_block_refuses_a_value_input_read_on_the_grid_of_another_perch(
    interior_cons_text,
):
    line = inverse_euler_line(interior_cons_text)
    assert interior_cons_text.count(line) == 1
    text = interior_cons_text.replace(
        line, line + "\n    x[<]   = D_{a}V[>]                   :: [id=arrival_read]"
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text)
    assert (refused.value.rule, refused.value.address) == (
        "not-constructed",
        "policy.arrival_read",
    )
    assert "reads V[>], a function of (a)" in refused.value.message


def test_the_policy_block_refuses_a_field_that_two_of_its_lines_define(interior_cons_text):
    grid_line = "    m_d[>] = a + c[>]                :: [id=endoggrid]"
    assert interior_cons_text.count(grid_line) == 1
    text = interior_cons_text.replace(
        grid_line, grid_line + "\n    m_d[>] = a + 1                   :: [id=again]"
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text)
    assert (refused.value.rule, refused.value.address) == ("defined-once", "policy.again")


@pytest.fixture(scope="module")
def interior_cons_with_a_node_at_the_candidate(interior_cons_text):
    """The stage of `interior_cons_text` with its candidate line marked
    `!node`, calibrated at ρ = 2."""
    text = changed(interior_cons_text, (":: [id=InvEuler]", ":: [id=InvEuler, !node]"))
    return stage_from_text(text).bind({"ρ": 2.0})


def test_a_node_at_the_candidate_line_gives_the_candidate_its_own_kernel(
    interior_cons_with_a_node_at_the_candidate,
):
    policy = interior_cons_with_a_node_at_the_candidate.builder.policy
    candidate = policy["InvEuler", "Aggregation"].kernel.func.compiled
    # (V≻, a, D_{a}V≻, ρ) = (0, 3, 4, 2): c = 4^(-1/2)
    assert float(candidate(0.0, 3.0, 4.0, 2.0)) == 0.5


def test_the_refusal_of_the_aggregator_of_the_policy_builder_lists_a_key_inside_a_node(
    interior_cons_with_a_node_at_the_candidate,
):
    with pytest.raises(AttributeError) as refused:
        interior_cons_with_a_node_at_the_candidate.builder.policy.G
    assert "('InvEuler', 'Aggregation')" in str(refused.value)


def test_a_node_at_the_candidate_line_leaves_the_grid_line_a_kernel_of_the_candidate(
    interior_cons_with_a_node_at_the_candidate,
):
    grid = interior_cons_with_a_node_at_the_candidate.builder.policy["endoggrid:Aggregation"]
    assert grid.kernel.math.splitlines() == [
        "𝐺_policy.endoggrid≻ : (c≻ : ℝ₊₊, a : Xa) → Xm",
        "m_d≻ = 𝐺_policy.endoggrid≻(c≻, a) = a + c≻",
    ]


def test_the_primitive_grain_composes_the_grid_line_with_the_candidate_of_its_own_node(
    interior_cons_with_a_node_at_the_candidate,
):
    stage = interior_cons_with_a_node_at_the_candidate
    candidate = stage.builder.policy["InvEuler", "Aggregation"].kernel.func.compiled
    resources = stage.builder.bwd.primitives[ENDOGENOUS_GRID].kernel.func.compiled
    # (V≻, a, D_{a}V≻, ρ) = (0, 3, 4, 2): c = 0.5, then (c, a) = (0.5, 3)
    assert float(resources(candidate(0.0, 3.0, 4.0, 2.0), 3.0)) == 3.5


# relative tolerance of the comparisons with closed forms: every value is a
# few elementary operations from its formula
RELATIVE = 1e-12


@pytest.fixture(scope="module")
def smooth_ambiguity_kernels(sa_savings):
    """`smooth_ambiguity_kernels(index)`: the compiled kernels, by name, of the
    smooth-ambiguity savings stage at `SA_SAVINGS_CALIBRATIONS[index]`."""

    @functools.cache
    def made(index):
        stage = sa_savings.bind(SA_SAVINGS_CALIBRATIONS[index])
        sub_builders = stage.builder.bwd.sub_builders
        risk = boxes_inside_bubble(sub_builders, "cntn_to_dcsn.risk_ce")
        ambiguity = boxes_inside_bubble(sub_builders, "cntn_to_dcsn.ambiguity_ce")
        primitive = {box.name: box for box in stage.builder.bwd.primitives.graph.boxes}
        boxes = {
            "law of motion": risk["cntn_to_dcsn.risk_ce:Pullback"],
            "risk power": risk["cntn_to_dcsn.risk_ce:Aggregation:1"],
            "risk root": risk["cntn_to_dcsn.risk_ce:Aggregation"],
            "ambiguity power": ambiguity["cntn_to_dcsn.ambiguity_ce:Aggregation:1"],
            "ambiguity root": ambiguity["cntn_to_dcsn.ambiguity_ce:Aggregation"],
            "value": next(
                box for box in sub_builders.graph.boxes if box.name == "cntn_to_dcsn:Aggregation"
            ),
            "primitive ambiguity power": primitive["cntn_to_dcsn.ambiguity_ce:Aggregation:1"],
            "primitive value": primitive["cntn_to_dcsn:Aggregation"],
        }
        return {name: at_the_calibration(stage, box) for name, box in boxes.items()}

    return made


def at_the_calibration(stage, box):
    """The function compiled from the kernel of `box`, given the values that
    `stage`'s calibration binds to its parameters after its own arguments."""
    function, bound = kernel_of(stage, box).func.compiled, kernel_of(stage, box).parameter_values
    return lambda *arguments: function(*arguments, *bound)


def comparison_points(values):
    """The points of the comparisons at the calibration `values`, as arrays
    that broadcast together over four axes."""
    resources = numpy.array([0.5, 1.0, 2.0]).reshape(3, 1, 1, 1)
    consumption = numpy.array([0.2, 0.5, 0.8]).reshape(1, 3, 1, 1) * resources
    mean = values["κ_1"] + values["σ_ν"] * numpy.array([-1.0, 0.0, 1.0]).reshape(1, 1, 3, 1)
    shock = numpy.array([-1.0, 0.0, 1.0]).reshape(1, 1, 1, 3)
    return types.SimpleNamespace(
        m_d=resources,
        c=consumption,
        s=resources - consumption,
        ν=mean,
        Ψ=numpy.exp(mean + values["σ_Ψ"] * shock),
    )


def risk_moment(points, values):
    """The closed form of E_Ψ[(s*Ψ)^(1-γ)] at the mean ν of the log return,
    s^(1-γ)*exp((1-γ)*ν + (1-γ)^2*σ_Ψ^2/2)."""
    γ, σ_Ψ = values["γ"], values["σ_Ψ"]
    return points.s ** (1 - γ) * numpy.exp((1 - γ) * points.ν + (1 - γ) ** 2 * σ_Ψ**2 / 2)


def ambiguity_moment(points, values):
    """The closed form of E_ν[CE^(1-η)], with CE the risk certainty
    equivalent, s^(1-η)*exp((1-η)*(κ_1 + (1-γ)*σ_Ψ^2/2) + (1-η)^2*σ_ν^2/2)."""
    γ, η, κ, σ_ν, σ_Ψ = (values[name] for name in ("γ", "η", "κ_1", "σ_ν", "σ_Ψ"))
    return points.s ** (1 - η) * numpy.exp(
        (1 - η) * (κ + (1 - γ) * σ_Ψ**2 / 2) + (1 - η) ** 2 * σ_ν**2 / 2
    )


def ambiguity_equivalent(points, values):
    """The closed form of the ambiguity certainty equivalent,
    s*exp(κ_1 + (1-η)*σ_ν^2/2 + (1-γ)*σ_Ψ^2/2)."""
    γ, η, κ, σ_ν, σ_Ψ = (values[name] for name in ("γ", "η", "κ_1", "σ_ν", "σ_Ψ"))
    return points.s * numpy.exp(κ + (1 - η) * σ_ν**2 / 2 + (1 - γ) * σ_Ψ**2 / 2)


# the two calibrations of the smooth-ambiguity stage, by their index in
# SA_SAVINGS_CALIBRATIONS: ambiguity aversion η = 8 above risk aversion
# γ = 5, and η = γ = 5
CALIBRATIONS = [
    pytest.param(0, id="ambiguity-aversion-above-risk-aversion"),
    pytest.param(1, id="equal-aversions"),
]


@pytest.mark.parametrize("index", CALIBRATIONS)
def test_the_law_of_motion_of_the_smooth_ambiguity_stage_gives_the_saving_times_the_return(
    smooth_ambiguity_kernels, index
):
    points = comparison_points(SA_SAVINGS_CALIBRATIONS[index])
    law = smooth_ambiguity_kernels(index)["law of motion"]
    assert law(points.m_d, points.c, points.Ψ) == pytest.approx(
        points.s * points.Ψ, rel=RELATIVE, abs=0
    )


@pytest.mark.parametrize("index", CALIBRATIONS)
def test_the_kernels_of_the_risk_certainty_equivalent_give_its_closed_form(
    smooth_ambiguity_kernels, index
):
    values = SA_SAVINGS_CALIBRATIONS[index]
    points, made = comparison_points(values), smooth_ambiguity_kernels(index)
    γ, σ_Ψ = values["γ"], values["σ_Ψ"]
    saved = points.s * points.Ψ
    assert made["risk power"](saved, points.m_d, points.c, points.Ψ) == pytest.approx(
        saved ** (1 - γ), rel=RELATIVE, abs=0
    )
    root = made["risk root"](risk_moment(points, values), points.m_d, points.c, points.ν)
    assert root == pytest.approx(
        points.s * numpy.exp(points.ν + (1 - γ) * σ_Ψ**2 / 2), rel=RELATIVE, abs=0
    )


@pytest.mark.parametrize("index", CALIBRATIONS)
def test_the_kernels_of_the_ambiguity_certainty_equivalent_give_its_closed_form(
    smooth_ambiguity_kernels, index
):
    values = SA_SAVINGS_CALIBRATIONS[index]
    points, made = comparison_points(values), smooth_ambiguity_kernels(index)
    η = values["η"]
    equivalent = made["risk root"](risk_moment(points, values), points.m_d, points.c, points.ν)
    power = equivalent ** (1 - η)
    # the reference power is computed from a kernel's output: the assert
    # checks that it is finite and positive, so that agreement to a relative
    # tolerance shows that the compared value is finite and positive too
    assert numpy.isfinite(power).all() and (power > 0).all()
    assert made["ambiguity power"](equivalent, points.m_d, points.c, points.ν) == pytest.approx(
        power, rel=RELATIVE, abs=0
    )
    root = made["ambiguity root"](ambiguity_moment(points, values), points.m_d, points.c)
    assert root == pytest.approx(ambiguity_equivalent(points, values), rel=RELATIVE, abs=0)


@pytest.mark.parametrize("index", CALIBRATIONS)
def test_the_primitive_grain_composes_the_ambiguity_power_with_the_risk_root(
    smooth_ambiguity_kernels, index
):
    values = SA_SAVINGS_CALIBRATIONS[index]
    points, made = comparison_points(values), smooth_ambiguity_kernels(index)
    root = made["risk root"](risk_moment(points, values), points.m_d, points.c, points.ν)
    power = made["ambiguity power"](root, points.m_d, points.c, points.ν)
    # the reference is a kernel's output: the assert checks that it is finite
    # and positive, so that agreement to a relative tolerance shows that the
    # compared value is finite and positive too
    assert numpy.isfinite(power).all() and (power > 0).all()
    assert made["primitive ambiguity power"](
        root, points.m_d, points.c, points.ν
    ) == pytest.approx(power, rel=RELATIVE, abs=0)


def test_at_equal_aversions_the_ambiguity_power_undoes_the_risk_root(smooth_ambiguity_kernels):
    values = SA_SAVINGS_CALIBRATIONS[1]
    points, made = comparison_points(values), smooth_ambiguity_kernels(1)
    assert values["η"] == values["γ"]
    moment = risk_moment(points, values)
    root = made["risk root"](moment, points.m_d, points.c, points.ν)
    assert made["primitive ambiguity power"](
        root, points.m_d, points.c, points.ν
    ) == pytest.approx(moment, rel=RELATIVE, abs=0)


@pytest.mark.parametrize("index", CALIBRATIONS)
def test_the_value_of_the_smooth_ambiguity_stage_is_the_ces_aggregate_of_its_closed_form(
    smooth_ambiguity_kernels, index
):
    values = SA_SAVINGS_CALIBRATIONS[index]
    points, made = comparison_points(values), smooth_ambiguity_kernels(index)
    β, ρ = values["β"], values["ρ"]
    equivalent = made["ambiguity root"](ambiguity_moment(points, values), points.m_d, points.c)
    reference = ambiguity_equivalent(points, values)
    assert made["value"](equivalent, points.m_d, points.c) == pytest.approx(
        ((1 - β) * points.c ** (1 - ρ) + β * reference ** (1 - ρ)) ** (1 / (1 - ρ)),
        rel=RELATIVE,
        abs=0,
    )


@pytest.mark.parametrize("index", CALIBRATIONS)
def test_the_primitive_grain_composes_the_value_with_the_ambiguity_root(
    smooth_ambiguity_kernels, index
):
    values = SA_SAVINGS_CALIBRATIONS[index]
    points, made = comparison_points(values), smooth_ambiguity_kernels(index)
    root = made["ambiguity root"](ambiguity_moment(points, values), points.m_d, points.c)
    value = made["value"](root, points.m_d, points.c)
    # the reference is a kernel's output: the assert checks that it is finite
    # and positive, so that agreement to a relative tolerance shows that the
    # compared value is finite and positive too
    assert numpy.isfinite(value).all() and (value > 0).all()
    assert made["primitive value"](root, points.m_d, points.c) == pytest.approx(
        value, rel=RELATIVE, abs=0
    )


# the definitions of human wealth h by cases that the JAX tests read, each
# with three growth factors Γ and the values of h that calibration gives
# there, at the interest factor R = 1.04 of the perfect-foresight
# calibration
DEFINITIONS_BY_CASES = [
    pytest.param(
        "h : ℝ_{+∞} := if Γ < R then 1/(1 - Γ/R) else inf",
        (1.02, 1.04, 1.05),
        [52.0, math.inf, math.inf],
        id="infinite-at-and-above-the-interest-factor",
    ),
    pytest.param(
        "h := if Γ < R then 1/(1 - Γ/R) else 1000",
        (1.02, 1.04, 1.05),
        [52.0, 1000.0, 1000.0],
        id="a-number-at-and-above-the-interest-factor",
    ),
    pytest.param(
        "h0 := if Γ < R then 2 else 3\nh := h0^(-1)",
        (1.02, 1.04, 1.05),
        [1 / 2, 1 / 3, 1 / 3],
        id="a-negative-power-of-an-integer-branch",
    ),
    # (h0^60 + 1) - h0^60 is 1 in integers and 0 in floats; h has no value
    # at Γ = R
    pytest.param(
        "h0 := if Γ < R then 2 else 3\nh := (h0^60 + 1) - h0^60 + 1/(1 - Γ/R)",
        (1.02, 1.05, 1.02),
        [52.0, -104.0, 52.0],
        id="arithmetic-exact-in-integers-alone",
    ),
]


def wealth_by_calibration(derived_parameters, stage, growths):
    """The value that calibration gives h at each growth factor Γ of
    `growths`, each a calibration of `stage`."""
    return [
        stage.bind({**derived_parameters.calibration, "Γ": growth}).par["h"].value
        for growth in growths
    ]


def consumption_under_jax(derived_parameters, stage):
    """The function of the consumption kernel of `stage`, run with `jax.numpy`,
    and the calibrated values of its parameters."""
    stage = methodize(stage, {"text": EXPLICIT_POLICY, "origin": "explicit_policy.bl"})
    stage = calibrate(stage, {"calibration": derived_parameters.calibration})
    held = stage.builder.policy.primitives["consumption:Aggregation"].kernel
    namespace = {}
    exec(held.python.replace("import numpy as np", "import jax.numpy as np"), namespace)
    return namespace["G_policy_consumption"], dict(
        zip(held.parameters, held.parameter_values, strict=True)
    )


@pytest.mark.parametrize(("definition", "growths", "wealth"), DEFINITIONS_BY_CASES)
def test_a_kernel_that_reads_a_definition_by_cases_gives_calibrations_value_under_jax_jit(
    derived_parameter_stages, definition, growths, wealth
):
    jax = require_package("jax")
    jax.config.update("jax_enable_x64", True)
    stage = derived_parameter_stages.stage((HUMAN_WEALTH_DEFINITION, definition))
    assert wealth_by_calibration(derived_parameter_stages, stage, growths) == pytest.approx(wealth)
    function, held = consumption_under_jax(derived_parameter_stages, stage)
    # a traced test of the conditional has no single truth value, so both
    # branches are evaluated and one is selected
    traced = jax.jit(function)
    for growth, value in zip(growths, wealth, strict=True):
        assert numpy.allclose(
            traced(MARKET_RESOURCES, **{**held, "Γ": growth}), consumption_at_human_wealth(value)
        ), growth


@pytest.mark.parametrize(("definition", "growths", "wealth"), DEFINITIONS_BY_CASES)
def test_a_kernel_that_reads_a_definition_by_cases_gives_calibrations_value_at_a_float_under_jax(
    derived_parameter_stages, definition, growths, wealth
):
    jax = require_package("jax")
    jax.config.update("jax_enable_x64", True)
    stage = derived_parameter_stages.stage((HUMAN_WEALTH_DEFINITION, definition))
    assert wealth_by_calibration(derived_parameter_stages, stage, growths) == pytest.approx(wealth)
    function, held = consumption_under_jax(derived_parameter_stages, stage)
    # the test of the conditional has one truth value and the chosen branch is
    # a float, so arithmetic exact in integers gives calibration's value
    for growth, value in zip(growths, wealth, strict=True):
        assert numpy.allclose(
            function(jax.numpy.asarray(MARKET_RESOURCES), **{**held, "Γ": growth}),
            consumption_at_human_wealth(value),
        ), growth


@pytest.mark.parametrize(("definition", "growths", "wealth"), DEFINITIONS_BY_CASES)
def test_a_kernel_that_reads_a_definition_by_cases_gives_calibrations_values_at_jax_arrays(
    derived_parameter_stages, definition, growths, wealth
):
    jax = require_package("jax")
    jax.config.update("jax_enable_x64", True)
    stage = derived_parameter_stages.stage((HUMAN_WEALTH_DEFINITION, definition))
    assert wealth_by_calibration(derived_parameter_stages, stage, growths) == pytest.approx(wealth)
    function, held = consumption_under_jax(derived_parameter_stages, stage)
    # both branches are evaluated, even one that divides by zero at Γ = R where
    # it is not chosen, and two integer branches are selected as floats
    concrete = function(
        jax.numpy.asarray(MARKET_RESOURCES), **{**held, "Γ": jax.numpy.asarray(growths)}
    )
    assert numpy.allclose(concrete, consumption_at_human_wealth(wealth))


def test_a_rectangular_matrix_is_read_only_on_its_own_forward_builder(
    perfect_foresight_explicit,
):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    pair = ("dcsn", "cntn")
    matrix = TransitionMatrix(
        numpy.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]),
        (5.0, 6.0),
        (0.0, 37 / 13, 99 / 26),
        ("m",),
        ("a",),
        "exact grid points",
        "rows",
        "probability",
    )
    stage.supply({stage.builder[pair]: matrix})
    assert stage.builder[pair].tmat is matrix
    assert ([1.0, 0.0] @ matrix.matrix).tolist() == [0.0, 1.0, 0.0]
    with pytest.raises(AttributeError):
        stage.builder["cntn", "dcsn"].tmat


def test_a_branching_builder_matrix_requires_all_labelled_destination_grids(tenure):
    from dataclasses import replace

    stage = methodized_by(tenure, LINEAR_EVALUATION).bind(TENURE_CALIBRATION).bind({})
    pair = ("dcsn", "cntn")
    matrix = TransitionMatrix(
        numpy.array([[0.6, 0.1, 0.2]]),
        ((2.0, 1.0, 0.0),),
        {"keep": ((1.0, 1.0, 0.0), (2.0, 1.0, 0.0)), "adjust": ((3.0, 0.0),)},
        ("a_d", "h_d", "z_d"),
        {"keep": ("w_kp", "h_kp", "z_kp"), "adjust": ("w_adj", "z_adj")},
        "point allocation",
        "rows",
        "finite mass",
    )
    omitted = replace(matrix, target_grid={"keep": matrix.target_grid["keep"]})
    with pytest.raises(ConstructionError, match="labels keep, adjust"):
        stage.supply({stage.builder[pair]: omitted})
    stage.supply({stage.builder[pair]: matrix})
    assert stage.builder[pair].tmat.source_totals == pytest.approx([0.9])
