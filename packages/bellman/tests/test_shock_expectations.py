"""Shocks in expectations: conditioning, joint distributions and their
factorization, the rows of a Markov matrix, the edge that draws each shock,
and the readings of a shock and its distribution at the forward builder of
that edge.

The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
with the parameters β and R, the shocks y and z, the four blocks that join
its perches and its policy block."""

import hashlib
import math
from operator import attrgetter

import pytest
from application_files import BUFFER_STOCK_CALIBRATION_AT_R_1_04, COPIED_FILES_FOLDER, ROOT
from stage_builders import stage_from_text
from stage_texts import (
    CONS_RISKY_ASSET_PORT_TEXT,
    TWO_PARENT_SHOCKS_TEXT,
    Y_IDENTITY,
    changed,
    two_nodes_text_with_changes,
    two_nodes_text_with_joint_normal_law,
)

from bellman.refusals import ConstructionError
from bellman.stage.kernels import kernel_of
from bellman.syntax import terms
from bellman.typing import typed_expressions

# --- a forward builder that lists one shock of a joint law ---


@pytest.fixture(scope="module")
def stage_listing_one_shock_of_a_joint_law():
    """The two-node stage with the joint law `(y, z) ~ N(…)`, whose forward
    builder lists `y` alone among its inputs."""
    text = two_nodes_text_with_changes(
        transition="    a = y\n",
        declarations="z : ℝ\nr : [-1,1]\n(y, z) ~ N((0,0),((1,r),(r,1)))\n",
        backward="    V = E_{y,z}(V[>]) :: [id=value]\n",
        objective="E_{y,z}(V[>])",
    )
    listed = (
        "(k_d, c : !ctrl @ [0,1], y, z) : !dcsn",
        "(k_d, c : !ctrl @ [0,1], y) : !dcsn",
    )
    return stage_from_text(changed(text, listed), "one_listed.bl")


def test_the_sheet_says_both_shocks_of_a_joint_distribution_are_drawn_where_one_is_listed(
    stage_listing_one_shock_of_a_joint_law,
):
    printed = str(stage_listing_one_shock_of_a_joint_law)
    assert "y, z drawn after decision, before continuation" in printed


# --- a distribution reading a parent shock and a Markov state by a tuple ---


@pytest.fixture(scope="module")
def indexed_law_stage():
    """The stage of `TWO_PARENT_SHOCKS_TEXT`, whose distribution of θ reads
    the shock η directly and the Markov state s by the tuple `(σ, 0)[s]`."""
    return stage_from_text(TWO_PARENT_SHOCKS_TEXT)


@pytest.fixture(scope="module")
def indexed_law_expectation(indexed_law_stage):
    """The record that the expectation of the arrival value of that stage
    denotes."""
    return indexed_law_stage.builder.bwd["dcsn_to_arvl", "value:Expectation:1"].math


def test_the_distribution_of_theta_denotes_a_kernel_reading_eta_by_name_and_s_by_a_tuple(
    indexed_law_stage,
):
    conditional = indexed_law_stage.definitions["key_selection_reads:distribution:θ"].math.denoted[
        0
    ]
    assert conditional.symbol == "P_{θ|η, s}"
    assert isinstance(conditional.mathematical_type.carrier, typed_expressions.StochasticKernelSet)
    assert isinstance(conditional.expression, typed_expressions.Lambda)
    law = conditional.expression.body
    assert (
        isinstance(law, typed_expressions.Apply)
        and typed_expressions.format_expression(law.function) == "LogNormal"
    )
    eta, scale = law.args
    assert isinstance(eta, terms.Sym) and typed_expressions.variable_identity(eta).field == "η"
    assert (
        isinstance(scale, terms.Select)
        and isinstance(scale.sel, terms.Key)
        and scale.sel.at == "s"
    )


def test_the_input_of_an_expectation_is_the_value_composed_with_the_law_of_motion(
    indexed_law_expectation,
):
    assert indexed_law_expectation.inputs[0].name == "𝑉∼ ∘ 𝑔≺"
    assert isinstance(
        indexed_law_expectation.inputs[0].mathematical_type.carrier,
        typed_expressions.MeasurableMapSet,
    )


def test_the_kernel_of_an_expectation_denotes_each_distribution_it_integrates_as_defined(
    indexed_law_expectation,
):
    laws = {str(item.identity): item for item in indexed_law_expectation.kernel.denoted}
    assert set(laws) == {
        "key_selection_reads:distribution:s",
        "key_selection_reads:distribution:η",
        "key_selection_reads:distribution:θ",
    }
    theta = laws["key_selection_reads:distribution:θ"]
    assert isinstance(theta.expression, typed_expressions.Lambda)
    conditional_call = theta.expression.body
    assert isinstance(conditional_call, typed_expressions.Apply)
    assert typed_expressions.format_expression(conditional_call.function) == "LogNormal"
    assert typed_expressions.format_expression(conditional_call.args[0]) == "η"
    scale = conditional_call.args[1]
    assert (
        isinstance(scale, terms.Select)
        and isinstance(scale.sel, terms.Key)
        and scale.sel.at == "s"
    )


def test_an_expectation_binds_one_variable_for_each_shock_under_the_name_of_the_shock(
    indexed_law_expectation,
):
    output = indexed_law_expectation.outputs[0].expression
    assert isinstance(output, typed_expressions.Lambda) and isinstance(output.body, terms.Operator)
    assert output.body.head == "E"
    assert {
        typed_expressions.variable_identity(subscript.name).field for subscript in output.body.subs
    } == {
        "s",
        "θ",
        "η",
    }


def test_an_integrand_evaluates_the_value_at_the_law_of_motion_of_k_s_and_theta_by_name(
    indexed_law_expectation,
):
    value = indexed_law_expectation.outputs[0].expression.body.args[0]
    assert isinstance(value, typed_expressions.Apply) and isinstance(
        value.args[0], typed_expressions.Apply
    )
    point = value.args[0].args[0]
    assert isinstance(point, terms.Tuple)
    assert [typed_expressions.variable_identity(item).field for item in point.items] == [
        "k",
        "s",
        "θ",
    ]


# --- an expectation written in an alias of the policy builder ---

# the first-order condition of the portfolio stage `port`, whose expectation
# the stages below write in the alias `q`
FIRST_ORDER_CONDITION = "    ς = solve_{ς}(E_{φ}((φ - R)*w_d*D_{k_next}V[>]))  :: [id=foc]"

# the alias `q`, the residual of the first-order condition
RESIDUAL_ALIAS = "    q = E_{φ}((φ - R)*w_d*D_{k_next}V[>])          :: [id=residual]\n"

# the values of the parameters that the policy builder of `port` reads
PORT_CALIBRATION = {"R": 1.03, "φ_mean": 1.08, "σ_φ": 0.2}


def port_with_the_residual_alias(solve_line):
    """The calibrated stage `port` with its first-order condition written as
    the alias `q` followed by `solve_line`."""
    text = changed(
        CONS_RISKY_ASSET_PORT_TEXT, (FIRST_ORDER_CONDITION, RESIDUAL_ALIAS + solve_line)
    )
    return stage_from_text(text).bind(PORT_CALIBRATION)


@pytest.fixture(scope="module")
def residual_alias_port():
    """The calibrated stage `port` whose policy builder solves
    `ς = solve_{ς}(q)` for the alias `q`."""
    return port_with_the_residual_alias("    ς = solve_{ς}(q)   :: [id=foc]")


@pytest.fixture(scope="module")
def residual_aggregation(residual_alias_port):
    """The record that the aggregation of the integrand of the alias `q`
    denotes."""
    return residual_alias_port.builder.bwd["policy", "residual:Aggregation:1"].math


@pytest.fixture(scope="module")
def residual_expectation(residual_alias_port):
    """The record that the expectation of the alias `q` denotes."""
    return residual_alias_port.builder.bwd["policy", "residual:Expectation:1"].math


def test_an_alias_expectation_is_a_primitive_of_its_own_reading_the_aggregation_of_its_integrand(
    residual_alias_port, residual_aggregation, residual_expectation
):
    assert residual_expectation.inputs[0].identity == residual_aggregation.outputs[0].identity
    assert "policy:Expectation" not in list(residual_alias_port.builder.bwd.primitives.list())
    assert [str(wire.identity) for wire in residual_expectation.inputs] == [
        "policy.residual:Aggregation:1:result"
    ]
    assert [str(wire.identity) for wire in residual_expectation.outputs] == [
        "policy.residual:Expectation:1:result"
    ]


def test_the_kernel_of_an_expectation_in_an_alias_denotes_the_declared_law_of_its_shock(
    residual_expectation,
):
    assert residual_expectation.kernel.kind == "shock probability distribution"
    assert residual_expectation.kernel.symbol == "P_φ"
    [law] = residual_expectation.kernel.denoted
    assert (law.identity.kind, law.identity.subjects) == ("distribution", ("φ",))
    assert isinstance(law.mathematical_type.carrier, typed_expressions.ProbabilityMeasureSet)


def test_the_aggregation_of_the_integrand_of_an_alias_reads_the_shock_and_the_state_by_name(
    residual_aggregation,
):
    formula = residual_aggregation.outputs[0].expression.body
    assert isinstance(formula, terms.Mul) and isinstance(formula.left, terms.Mul)
    assert isinstance(formula.left.left, terms.Sub)
    assert typed_expressions.variable_identity(formula.left.left.left).field == "φ"
    assert typed_expressions.variable_identity(formula.left.right).field == "w_d"


def test_the_compiled_aggregation_of_the_integrand_of_an_alias_evaluates_the_integrand(
    residual_alias_port,
):
    parameter_values = kernel_of(
        residual_alias_port, "policy.residual:Aggregation:1"
    ).parameter_values
    integrand = kernel_of(residual_alias_port, "policy.residual:Aggregation:1").func.compiled
    # the arguments are (V≻, w_d, ς, φ, D_{k_next}(V≻)) and then the parameter
    # R = 1.03: (1.2 - 1.03) * 2 * 4 = 1.36
    assert integrand(0.0, 2.0, 0.3, 1.2, 4.0, *parameter_values) == pytest.approx(1.36)


@pytest.fixture(scope="module")
def aggregation_reading_the_alias_twice():
    """The record that the aggregation of `ς = solve_{ς}(q + q)` denotes, on
    the calibrated stage `port` with the alias `q`."""
    stage = port_with_the_residual_alias("    ς = solve_{ς}(q + q)   :: [id=foc]")
    return stage.builder.bwd["policy", "foc:Aggregation"].math


def test_two_readings_of_an_alias_share_its_one_expectation(aggregation_reading_the_alias_twice):
    assert [str(wire.identity) for wire in aggregation_reading_the_alias_twice.inputs] == [
        "policy.residual:Expectation:1:result"
    ]
    residual_line, _ = aggregation_reading_the_alias_twice.outputs[0].rules
    shared_formula = residual_line.statement.right
    assert isinstance(shared_formula, terms.Add)
    assert shared_formula.left == shared_formula.right


def test_the_aggregation_of_the_form_solve_denotes_the_set_of_controls_with_a_zero_residual(
    aggregation_reading_the_alias_twice,
):
    assert isinstance(aggregation_reading_the_alias_twice.expression.body, terms.Comprehension)
    _, solve_line = aggregation_reading_the_alias_twice.outputs[0].rules
    assert (
        typed_expressions.format_expression(solve_line.statement, width=None)
        == "ς = solve_{ς}(r₁)"
    )


def test_an_expectation_written_again_beside_an_alias_is_a_second_expectation():
    stage = port_with_the_residual_alias(
        "    ς = solve_{ς}(q - E_{φ}((φ - R)*w_d*D_{k_next}V[>]))   :: [id=foc]"
    )
    twice_aggregation = stage.builder.bwd["policy", "foc:Aggregation"].math
    assert [str(wire.identity) for wire in twice_aggregation.inputs] == [
        "policy.residual:Expectation:1:result",
        "policy.foc:Expectation:1:result",
    ]
    twice_formula = twice_aggregation.outputs[0].rules[0].statement.right
    assert isinstance(twice_formula, terms.Sub)
    assert twice_formula.left != twice_formula.right


# --- a law that reads a row of a matrix ---


# the row of the matrix from which the stage draws z is the one that the
# previous state `z_prev` selects
@pytest.fixture(scope="module")
def hafiscal_stage():
    """The stage of `HAFiscal/HAFiscal.bl`, a copy of a stage file kept with
    the tests, whose employment state z is drawn from a row of a matrix."""
    path = ROOT / COPIED_FILES_FOLDER / "HAFiscal/HAFiscal.bl"
    return stage_from_text(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "graph",
    [
        pytest.param("initial.backward.graph", id="backward-initial-diagram"),
        pytest.param("builder.bwd.graph", id="backward-builders-graph"),
    ],
)
def test_the_printed_kernel_of_the_arrival_block_names_the_state_that_selects_each_row(
    hafiscal_stage, graph
):
    attrgetter(graph)(hafiscal_stage)
    expectation = hafiscal_stage.builder.bwd.primitives["dcsn_to_arvl.value:Expectation:1"]
    assert expectation.kernel.math.splitlines()[0] == (
        "distribution of (z, ψ, ξ): "
        "z ~ Categorical(((1 − π_eu, π_eu, 0, 0), (π_ue, 0, 1 − π_ue, 0), "
        "(π_ue, 0, 0, 1 − π_ue), (π_ue, 0, 0, 1 − π_ue))[z_prev]) · "
        "ψ | z ~ LogNormal(−(σ_ψ, 0, 0, 0)[z]²/2, (σ_ψ, 0, 0, 0)[z]) · "
        "ξ | z ~ LogNormal(−(σ_ξ, 0, 0, 0)[z]²/2, (σ_ξ, 0, 0, 0)[z])"
    )


def test_the_hafiscal_stage_extends_its_forward_measure_by_a_categorical_distribution_of_z(
    hafiscal_stage,
):
    extension = hafiscal_stage.builder.fwd.primitives["arvl_to_dcsn:ShockDraw:z"]
    assert "Categorical" in extension.kernel.math


# --- Markov laws and a Bernoulli law ---


@pytest.mark.parametrize(
    ("path", "identity", "expected"),
    [
        pytest.param(
            f"{COPIED_FILES_FOLDER}/ma-stachurski-toda-2020/cons.bl",
            "cons:distribution:z",
            "Z → probability measure on Z",
            id="discrete-markov-law-whose-two-sets-are-one",
        ),
        pytest.param(
            f"{COPIED_FILES_FOLDER}/benhabib-bisin-zhu-2011/generation.bl",
            "generation:distribution:z_q",
            "Rstate → probability measure on Rstate × Ystate",
            id="markov-chain-of-a-pair-whose-two-sets-differ",
        ),
        pytest.param(
            f"{COPIED_FILES_FOLDER}/bloom-2009/unit.bl",
            "unit:distribution:s",
            "Sigma → probability measure on Sigma",
            id="row-of-a-two-state-chain-whose-two-sets-are-one",
        ),
    ],
)
def test_a_markov_law_given_the_preceding_state_is_a_kernel_from_the_set_of_that_state(
    path, identity, expected
):
    stage = stage_from_text((ROOT / path).read_text(encoding="utf-8"), path)
    [distribution] = stage.definitions[identity].math.denoted
    assert str(distribution.mathematical_type) == expected


def test_a_bernoulli_distribution_with_probability_1_minus_chi_owes_one_condition_on_its_weights():
    stage = stage_from_text(
        two_nodes_text_with_changes(
            declarations="χ : [0,1]\ny ~ Bernoulli(1 - χ)\nz : ℝ\nz ~ N(0,1)\n"
        )
    )
    weights = [
        item.explanation
        for item in stage.obligations()
        if item.condition == "distribution-weights-are-a-probability-vector"
    ]
    assert len(weights) == 1
    assert (
        "gives its subject the value 1 with probability 1 - χ and the value 0 with probability "
        "1 - (1 - χ)"
    ) in weights[0]


# --- the paths on which an expectation integrates the shocks of its edge ---


def test_the_expectation_of_a_sum_integrates_a_shock_that_one_term_integrates_and_another_reads():
    stage_of_the_sum = stage_from_text(
        two_nodes_text_with_changes(
            backward="    W1 = E_{y}(V[>])\n    W2 = V[>]\n"
            "    V = E_{y,z}(W1 + W2) :: [id=value]\n",
            objective="E_{y,z}(E_{y}(V[>]) + V[>])",
        )
    )
    expectation = stage_of_the_sum.builder.bwd.primitives["cntn_to_dcsn.value:Expectation:1"]
    assert expectation.kernel.math.splitlines()[:2] == [
        "distribution of (y, z): y ~ N(0, 1) · z ~ N(0, 1)",
        "conditioned on none declared; drawn on the edge dcsn_to_cntn; "
        "in cntn_to_dcsn at each point of k_d, integrates y, z; "
        "declared at two_nodes:distribution:y, two_nodes:distribution:z",
    ]


def test_a_term_whose_path_integrates_some_shocks_may_read_a_constant():
    stage_with_a_constant_term = stage_from_text(
        two_nodes_text_with_changes(
            backward="    V = E_{y,z}(V[>]) + E_{y}(1) :: [id=value]\n",
            objective="E_{y,z}(V[>]) + E_{y}(1)",
        )
    )
    aggregation = stage_with_a_constant_term.builder.bwd.primitives[
        "cntn_to_dcsn.value:Aggregation:2"
    ]
    assert aggregation.kernel.math.splitlines() == [
        "𝐺_value:2≻(V≻, k_d, c) = 1,  V≻ ∈ ℝ, k_d ∈ ℝ, c ∈ [0, 1], c ∈ Γ(k_d)",
    ]
    # the one output reads none of the arguments
    assert aggregation.kernel["1"].arguments == ()


@pytest.mark.xfail(
    strict=True,
    reason="The test expects the refusal under `shock-observed` of the term `E_{z}(z)` beside "
    "`E_{y,z}(V[>])`, since the path of the term integrates the shock z and not the shock y "
    "of the same edge. Today the package accepts the line, since it no longer checks that "
    "each path to an output integrates every shock of the edge.",
)
def test_a_term_whose_path_integrates_some_shocks_and_reads_a_shock_is_refused():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            two_nodes_text_with_changes(
                backward="    V = E_{y,z}(V[>]) + E_{z}(z) :: [id=value]\n",
                header="(V[>] : ℝ @ !vlu, z) : !cntn -> (V : ℝ @ !vlu) : !dcsn]",
                objective="E_{y,z}(V[>]) + E_{z}(z)",
            )
        )
    assert (refused.value.rule, refused.value.address) == ("shock-observed", "cntn_to_dcsn.value")
    assert (
        "from the shock z read in cntn_to_dcsn.value by a path that integrates z and not y"
        in refused.value.message
    )


def test_a_term_whose_expectation_leaves_a_shock_of_its_edge_unbound_is_refused():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            two_nodes_text_with_changes(
                backward="    V = E_{y,z}(V[>]) + E_{z}(V[>]) :: [id=value]\n",
                objective="E_{y,z}(V[>]) + E_{z}(V[>])",
            )
        )
    assert (refused.value.rule, refused.value.address) == ("shock-observed", "cntn_to_dcsn.value")
    assert (
        "the edge from the dcsn perch to the cntn perch draws the shock y, so the value of "
        "V[>] is not known at the dcsn perch"
    ) in refused.value.message


# --- the factorization of the joint law of an edge ---


def test_a_factorization_states_independence_of_separate_shocks_and_not_of_shocks_with_a_parent(
    two_nodes_stage,
):
    [factorization] = [
        item
        for item in two_nodes_stage.obligations()
        if item.condition == "joint-distribution-factorization"
    ]
    assert factorization.entries == (
        Y_IDENTITY,
        "two_nodes:distribution:z",
        "dcsn_to_cntn",
    )
    assert factorization.explanation == (
        "The joint distribution for dcsn_to_cntn is assumed to be the product of the declared "
        "conditional distributions given their named parents and the source coordinates: "
        "y given (k_d, c) by "
        "two_nodes:distribution:y; z given (k_d, c) by two_nodes:distribution:z; "
        "y and z are conditionally independent given (k_d, c)."
    )
    text = two_nodes_text_with_changes(
        declarations="y ~ N(0,1)\nz : ℝ\nz ~ N(y,1)\nw : ℝ\nw ~ N(y,1)\n",
        transition="    a = k_d*(c*z + (1-c)*R) + w\n",
        backward="    V = E_{y,z,w}(V[>]) :: [id=value]\n",
        objective="E_{y,z,w}(V[>])",
    )
    text = changed(
        text, ("(k_d, c : !ctrl @ [0,1], y, z) : !dcsn", "(k_d, c : !ctrl @ [0,1], z, w) : !dcsn")
    )
    [factorization] = [
        item
        for item in stage_from_text(text).obligations()
        if item.condition == "joint-distribution-factorization"
    ]
    assert factorization.explanation.endswith(
        "y given (k_d, c) by two_nodes:distribution:y; "
        "z given y and (k_d, c) by two_nodes:distribution:z; "
        "w given y and (k_d, c) by two_nodes:distribution:w."
    )


# --- the conditional and the marginal laws of a joint normal law ---


@pytest.fixture(scope="module")
def nested_joint_normal():
    """The joint-normal stage, `(y, z) ~ N((0,0),((1,r),(r,1)))` with the
    decision value `E_{z}(E_{y}(V[>]))`, calibrated at r = 0.5."""
    return stage_from_text(two_nodes_text_with_joint_normal_law()).bind(
        {"β": 0.96, "R": 1.03, "r": 0.5}
    )


@pytest.mark.parametrize(
    ("box", "lines"),
    [
        pytest.param(
            "cntn_to_dcsn.value:Expectation:2",
            [
                "distribution of y: y | z ~ N(r*z, 1 - r*r)",
                "conditioned on z; drawn on the edge dcsn_to_cntn; "
                "in cntn_to_dcsn at each point of (k_d, z), integrates y; "
                "declared at two_nodes:distribution:y_z",
                # at r = 0.5, with unit variances: r/1 = 0.5, 1 - r*r/1 = 0.75
                "at the calibration: y | z ~ N(0.5*z, 0.75)",
            ],
            id="inner-expectation-integrates-the-conditional-law",
        ),
        pytest.param(
            "cntn_to_dcsn.value:Expectation:1",
            [
                "distribution of z: z ~ N(0, 1)",
                "conditioned on none declared; drawn on the edge dcsn_to_cntn; "
                "in cntn_to_dcsn at each point of k_d, integrates z; "
                "declared at two_nodes:distribution:y_z",
                "at the calibration: z ~ N(0.0, 1.0)",
            ],
            id="outer-expectation-integrates-the-marginal-law",
        ),
    ],
)
def test_nested_expectations_of_a_joint_normal_law_integrate_a_conditional_inside_a_marginal(
    nested_joint_normal, box, lines
):
    assert kernel_of(nested_joint_normal, box).math.splitlines() == lines


def test_an_expectation_over_both_shocks_of_a_joint_normal_law_integrates_the_joint_law():
    joint_normal_stage = stage_from_text(
        two_nodes_text_with_joint_normal_law(
            backward="    V = E_{y,z}(V[>]) :: [id=value]\n", objective="E_{y,z}(V[>])"
        )
    )
    assert kernel_of(joint_normal_stage, "cntn_to_dcsn.value:Expectation:1").math.splitlines()[
        0
    ] == ("distribution of (y, z): (y, z) ~ N((0, 0), ((1, r), (r, 1)))")


def test_a_joint_normal_covariance_is_admitted_where_singular_and_refused_where_not_semidefinite():
    # r = 1 gives the conditional law of y given z the variance 1 - 1*1 = 0
    stage_at_r_equal_to_one = stage_from_text(two_nodes_text_with_joint_normal_law()).bind(
        {"β": 0.96, "R": 1.03, "r": 1.0}
    )
    assert kernel_of(
        stage_at_r_equal_to_one, "cntn_to_dcsn.value:Expectation:2"
    ).math.splitlines()[2] == ("at the calibration: y | z ~ N(1.0*z, 0.0)")
    # a singular joint covariance, integrated with no conditioning, elaborates
    stage_from_text(
        two_nodes_text_with_joint_normal_law(
            covariance="((1,0),(0,0))",
            backward="    V = E_{y,z}(V[>]) :: [id=value]\n",
            objective="E_{y,z}(V[>])",
        )
    )
    # r = 2 gives the covariance ((1, 2), (2, 1)), whose determinant is -3; the
    # law `(y, z) ~ N(…)` is the seventh line of the stage text
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_joint_normal_law(r_set="ℝ")).bind(
            {"β": 0.96, "R": 1.03, "r": 2.0}
        )
    assert (refused.value.rule, refused.value.address) == ("distribution-domain", "t.bl:7")
    assert "not positive semidefinite" in refused.value.message


# --- the readings of a shock at the forward builder of its edge ---


def test_the_shocks_of_an_edge_are_read_at_its_forward_builder_in_the_order_of_their_draws(
    buffer_stock,
):
    shocks = buffer_stock.builder["arvl_to_dcsn"].shocks
    assert list(shocks) == ["ψ", "ξ"]
    assert list(buffer_stock.builder["dcsn_to_cntn"].shocks) == []
    assert not hasattr(buffer_stock.builder["cntn_to_dcsn"], "shocks")
    assert str(shocks["ψ"].var.math) == "ψ : Ω → ℝ₊₊,  known at the decision perch"


# the first sixteen hexadecimal digits of the SHA-256 digest of each printed
# reading of the two shocks of the buffer-stock stage file at their forward
# builder, recorded before the reading `tree` was added: the population
# variable, the distribution, and the sort of the distribution
SHOCK_READING_DIGESTS = {
    ("ψ", "var.math"): "db5772f5f5c87922",
    ("ψ", "dist.math"): "8cd800ed618b6936",
    ("ψ", "dist.sort"): "7c9944e9749b45a1",
    ("ξ", "var.math"): "f63c604587232d38",
    ("ξ", "dist.math"): "2f83dcc5591e5323",
    ("ξ", "dist.sort"): "7541c4d84b0ae8f3",
}


def test_the_printed_readings_of_each_shock_of_the_buffer_stock_stage_keep_their_digests(
    buffer_stock,
):
    shocks = buffer_stock.builder["arvl_to_dcsn"].shocks
    printed = {
        (name, reading): text
        for name in ("ψ", "ξ")
        for reading, text in (
            ("var.math", str(shocks[name].var.math)),
            ("dist.math", str(shocks[name].dist.math)),
            ("dist.sort", repr(shocks[name].dist.sort)),
        )
    }
    digests = {
        key: hashlib.sha256(text.encode()).hexdigest()[:16] for key, text in printed.items()
    }
    assert digests == SHOCK_READING_DIGESTS


# the parameters that the three lines of the paper's two shocks read, beside
# those of the buffer-stock stage file, declared before the set of ψ, and
# their values
PAPER_PARAMETERS = (
    "μ_ψ : ℝ\ns_ψ : ℝ₊₊\nψ_min : ℝ₊₊\nψ_max : ℝ₊₊\ns_θ : ℝ₊₊\nξ_emp_min : ℝ₊₊\n"
    "ξ_emp_max : ℝ₊₊\nbot_ψ : ℝ\ntop_ψ : ℝ\n"
)
PAPER_VALUES = {
    "μ_ψ": -0.005,
    "s_ψ": 0.1,
    "ψ_min": 0.8,
    "ψ_max": 1.25,
    "s_θ": 0.2,
    "ξ_emp_min": 0.5,
    "ξ_emp_max": 2.0,
    "bot_ψ": -3.0,
    "top_ψ": 3.0,
}
# the lines of the buffer-stock stage file that declare the laws of ψ and ξ
BUFFER_STOCK_SHOCK_LINES = {
    "ψ": "ψ ~ LogNormal(-(σ_ψ^2)/2, σ_ψ)",
    "ξ": "ξ ~ Mixture((p_zero, 0), (1 - p_zero, LogNormal(μ_ξ, σ_ξ)))",
}
# μ_ξ = −log(1 − p_zero) − σ_ξ²/2, the derived parameter of the stage file
MU_XI = -math.log(1 - 0.005) - 0.1**2 / 2


@pytest.mark.parametrize(
    "shock, law, tree",
    [
        pytest.param(
            "ψ",
            "Truncated(LogNormal(μ_ψ, s_ψ), ψ_min, ψ_max)",
            (
                "Truncated",
                ("LogNormal(μ_ψ, s_ψ)", "ψ_min", "ψ_max"),
                (("LogNormal", ("μ_ψ", "s_ψ"), (-0.005, 0.1)), 0.8, 1.25),
            ),
            id="permanent",
        ),
        pytest.param(
            "ξ",
            "Mixture((p_zero, PointMass(0)), "
            "(1 - p_zero, Truncated(LogNormal(μ_ξ, s_θ), ξ_emp_min, ξ_emp_max)))",
            (
                "Mixture",
                (
                    "(p_zero, PointMass(0))",
                    "(1 - p_zero, Truncated(LogNormal(μ_ξ, s_θ), ξ_emp_min, ξ_emp_max))",
                ),
                (
                    (0.005, ("PointMass", ("0",), (0.0,))),
                    (
                        0.995,
                        (
                            "Truncated",
                            ("LogNormal(μ_ξ, s_θ)", "ξ_emp_min", "ξ_emp_max"),
                            (("LogNormal", ("μ_ξ", "s_θ"), (MU_XI, 0.2)), 0.5, 2.0),
                        ),
                    ),
                ),
            ),
            id="transitory",
        ),
        pytest.param(
            "ψ",
            "MeanOne(exp(Standardized(Truncated(Normal(0, 1), bot_ψ, top_ψ), 0, σ_ψ)))",
            (
                "MeanOne",
                ("exp(Standardized(Truncated(Normal(0, 1), bot_ψ, top_ψ), 0, σ_ψ))",),
                (
                    (
                        "exp",
                        ("Standardized(Truncated(Normal(0, 1), bot_ψ, top_ψ), 0, σ_ψ)",),
                        (
                            (
                                "Standardized",
                                ("Truncated(Normal(0, 1), bot_ψ, top_ψ)", "0", "σ_ψ"),
                                (
                                    (
                                        "Truncated",
                                        ("Normal(0, 1)", "bot_ψ", "top_ψ"),
                                        (("Normal", ("0", "1"), (0.0, 1.0)), -3.0, 3.0),
                                    ),
                                    0.0,
                                    0.1,
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            id="standardized-permanent",
        ),
    ],
)
def test_each_line_of_the_two_shocks_of_the_paper_takes_parameters_and_reads_its_tree(
    buffer_stock_file_text, shock, law, tree
):
    text = changed(
        buffer_stock_file_text,
        ("ψ : ℝ₊₊\n", PAPER_PARAMETERS + "ψ : ℝ₊₊\n"),
        (BUFFER_STOCK_SHOCK_LINES[shock], f"{shock} ~ {law}"),
    )
    stage = stage_from_text(text, "buffer_stock.bl").bind(
        {**BUFFER_STOCK_CALIBRATION_AT_R_1_04, **PAPER_VALUES}
    )
    assert stage.builder["arvl_to_dcsn"].shocks[shock].dist.tree == tree


def test_a_parent_shock_that_no_header_lists_has_an_address_at_the_builder_that_draws_it(
    sa_savings,
):
    # the law of Ψ reads ν, which no block header lists
    shocks = sa_savings.builder["dcsn_to_cntn"].shocks
    assert list(shocks) == ["ν", "Ψ"]
    assert str(shocks["ν"].math) == "ν : ℝ @ !shck"


def test_the_law_of_a_shock_is_its_declaration_where_declared_alone_and_otherwise_a_marginal(
    sa_savings,
):
    shocks = sa_savings.builder["dcsn_to_cntn"].shocks
    assert shocks["ν"].dist.math == sa_savings.definitions["sa_savings:distribution:ν"].math
    # Ψ is declared given ν, so its law is the marginal of the measure after
    # the draws of ν and Ψ, which leave the decision perch
    assert str(shocks["Ψ"].dist.math).splitlines() == [
        "μ_Ψ≻ : finite measure on ℝ₊₊",
        "μ_Ψ≻(B) = μ∼⊗P_ν⊗P_Ψ({m_d, ν, Ψ ∈ ℝ₊₊ × ℝ × ℝ₊₊ | Ψ ∈ B})",
    ]
    assert str(shocks.dist.math).splitlines()[0] == "μ_{ν, Ψ}≻ : finite measure on ℝ × ℝ₊₊"


def test_the_tree_is_read_where_one_declaration_states_the_law_alone(sa_savings):
    shocks = sa_savings.builder["dcsn_to_cntn"].shocks
    assert shocks["ν"].dist.tree[:2] == ("N", ("κ_1", "σ_ν^2"))
    # Ψ is declared given ν: its law is a marginal, which no one line states
    assert shocks["Ψ"].dist.tree is None


@pytest.mark.parametrize(
    ("reading", "phrase"),
    [
        pytest.param(
            lambda stage: stage.arvl["ψ"],
            "stands at an edge and not at a perch, and is read at the forward builder that draws "
            'it, stage.builder["arvl_to_dcsn"].shocks["ψ"]',
            id="a shock at a perch",
        ),
        pytest.param(
            lambda stage: stage.builder["arvl_to_dcsn"].shocks["ψ"].func,
            "a shock has no representing function in general",
            id="the function of a shock",
        ),
        pytest.param(
            lambda stage: stage.builder["arvl_to_dcsn"].shocks["m"],
            "'m' is no shock drawn by arvl_to_dcsn, whose shocks are ψ, ξ",
            id="a state at the builder",
        ),
        pytest.param(
            lambda stage: stage.builder["dcsn_to_cntn"].shocks["ψ"],
            'drawn by the builder of the other edge, stage.builder["arvl_to_dcsn"].shocks["ψ"]',
            id="a shock at the builder of the other edge",
        ),
    ],
)
def test_a_shock_read_away_from_its_builder_and_a_name_that_is_no_shock_of_the_edge_are_refused(
    buffer_stock, reading, phrase
):
    with pytest.raises((AttributeError, KeyError)) as refused:
        reading(buffer_stock)
    assert phrase in refused.value.args[0]


# --- the edge that draws the shocks, and refusals ---


@pytest.mark.parametrize(
    ("stage_name", "box", "line"),
    [
        pytest.param(
            "port",
            "cntn_to_dcsn.value:Expectation:1",
            "conditioned on none declared; drawn on the edge dcsn_to_cntn; "
            "in cntn_to_dcsn at each point of k_d, integrates Ψ, θ; "
            "declared at port:distribution:Ψ_θ",
            id="decision-builder-of-port",
        ),
        pytest.param(
            "port",
            "policy.foc:Expectation:1",
            "conditioned on none declared; drawn on the edge dcsn_to_cntn; "
            "in policy at each point of (k_d, ς), integrates Ψ, θ; "
            "declared at port:distribution:Ψ_θ",
            id="policy-builder-of-port",
        ),
        pytest.param(
            "tenure",
            "dcsn_to_arvl.value:Expectation:1",
            "conditioned on none declared; drawn on the edge arvl_to_dcsn; "
            "in dcsn_to_arvl at each point of (a, h, z), integrates ε; "
            "declared at tenure:distribution:ε",
            id="shock-of-the-arrival-edge-of-tenure",
        ),
    ],
)
def test_the_printed_kernel_of_an_expectation_names_the_edge_that_draws_its_shocks(
    request, stage_name, box, line
):
    stage = request.getfixturevalue(stage_name)
    assert stage.builder.bwd.primitives[box].kernel.math.splitlines()[1] == line


def test_a_shock_that_bears_the_name_of_a_named_space_is_refused_with_the_line_of_the_space():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            "@stage: t\nZ := ℝ₊₊\nZ ~ N(0, 1)\n"
            "[id=b, (x : ℝ) : !dcsn -> (y : ℝ) : !dcsn] {\n    y = x\n}\n"
        )
    assert refused.value.rule == "one-name-one-meaning"
    phrases = ("'Z' is a shock", "named space", "t.bl:2")
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


def test_the_reversed_expectations_are_refused_naming_the_undeclared_conditional_distribution(
    corpus_path,
):
    text = corpus_path("sa_savings").read_text(encoding="utf-8")
    # the policy is the explicit rule c = m_d/2, so that the value lines alone
    # integrate the shocks: a maximization of the reversed value would be
    # refused at its own line before the value lines are read
    (maximization,) = [line for line in text.splitlines() if "argmax" in line]
    reversed_order = changed(
        text,
        ("CE = E_{Ψ}(V[>]^(1-γ))^(1/(1-γ))", "CE = E_{ν}(V[>]^(1-γ))^(1/(1-γ))"),
        ("AMB = E_{ν}(CE^(1-η))^(1/(1-η))", "AMB = E_{Ψ}(CE^(1-η))^(1/(1-η))"),
        (maximization, "    c = m_d/2 :: [id=objective]"),
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(reversed_order)
    error = refused.value
    assert (error.rule, error.address) == ("conditional-not-declared", "cntn_to_dcsn.risk_ce")
    assert (
        "the expectation over ν on line cntn_to_dcsn.risk_ce needs the distribution of ν given Ψ"
        in error.message
    )
