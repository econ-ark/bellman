"""Explicit solutions written in a methods file: the method type `!explicit`,
the kernels its lines compile, the closed form it generates at the
Evaluation, the refusals of what is no explicit solution, and the derived
parameters of the perfect-foresight stage of `bellman.refusal_examples`."""

import math
import re
from types import SimpleNamespace

import numpy as np
import pytest
from application_files import (
    CONS_PORT,
    CORPUS,
    PERFECT_FORESIGHT_FILE,
    PERFECT_FORESIGHT_FOLDER,
    PERFECT_FORESIGHT_ORIGIN,
    ROOT,
)
from stage_builders import methodized_by, stage_from_file, stage_from_text
from stage_texts import (
    EXPLICIT_GRID_SETTINGS,
    KEPT_BOUND,
    changed,
    explicit_policy_with_entries,
    line_of,
    perfect_foresight_text,
)

from bellman.refusals import ConstructionError
from bellman.stage import method_types
from bellman.stage.binding_verbs import methodize

# the perfect-foresight stage of `bellman.refusal_examples` is the stage text
# PERFECT_FORESIGHT of that module, whose derived parameters are h and R_n;
# one test reads, through the fixture `perfect_foresight_files`, the stage file
# of the perfect-foresight application, which defines the derived parameter q

# the solution methods whose block reads the continuation value, which a
# refusal of a line of an explicit block names as the methods under which
# such a line is written
CONTINUATION_VALUE_METHODS = "!egm or !euler_root, whose block reads the continuation value"


# each addition appended to the stage that the fixture of the first column
# names, with the builder at which it is refused, the line of the addition at
# which it is refused, and the phrases of the refusal's message; the id of each
# row says what makes the addition no explicit solution. An addition is read
# after its line `@methods: <the stage's name>`, so the entry or the block
# header stands on line 2 and the first line of a block on line 3; a refusal
# stands at the line at fault, or at the typing entry where no line is at
# fault.
EXPLICIT_REFUSALS = [
    pytest.param(
        "perfect_foresight",
        "policy.method : !explicit\n",
        "policy",
        2,
        (
            "no addition appends a line to the block",
            "`[id=policy, policy.method : !explicit]`",
        ),
        id="an-entry-without-a-block",
    ),
    pytest.param(
        "perfect_foresight",
        "arvl_to_dcsn.method : !explicit\n",
        "arvl_to_dcsn",
        2,
        ("is a forward builder", "policy builder or on a backward value builder"),
        id="a-forward-builder",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=policy, policy.method : !explicit] {\n"
        "    c^(-ρ) = β*R*D_{a}V[>]    :: [id=euler]\n}\n",
        "policy",
        3,
        ("`policy.euler`", "states a relation", CONTINUATION_VALUE_METHODS),
        id="a-relation",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=policy, policy.method : !explicit] {\n"
        "    c = (β*D_{a}V[>])^(-1/ρ)    :: [id=inverse]\n}\n",
        "policy",
        3,
        ("reads V[>], a value input", CONTINUATION_VALUE_METHODS),
        id="the-derivative-of-a-value-input",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=cntn_to_dcsn, cntn_to_dcsn.method : !explicit] {\n"
        "    V = 𝑢(c)/(1-β)    :: [id=stationary]\n}\n",
        "cntn_to_dcsn",
        3,
        ("reads c, a control input of the builder's header", CONTINUATION_VALUE_METHODS),
        id="a-control-read-by-the-decision-builder",
    ),
    pytest.param(
        "kept_bound",
        "[id=cntn_to_dcsn, cntn_to_dcsn.method : !explicit] {\n"
        "    W = m - L    :: [id=closed]\n    L[~] = 0    :: [id=bound]\n}\n",
        "cntn_to_dcsn",
        3,
        ("reads L[>], an auxiliary variable", CONTINUATION_VALUE_METHODS),
        id="an-auxiliary-variable",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=policy, policy.method : !explicit] {\n"
        "    κ = 1 - (R*β)^(1/ρ)/R    :: [id=mpc]\n"
        "    c = argmax_{cp : Γ_c(m)}(κ*𝑢(cp))    :: [id=chosen]\n}\n",
        "policy",
        4,
        ("`policy.chosen`", "applies argmax, an operator", CONTINUATION_VALUE_METHODS),
        id="argmax-on-a-second-line",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=policy, policy.method : !explicit] {\n"
        "    c = solve_{c}(c - (1 - (R*β)^(1/ρ)/R)*(m - 1 + 1/(1 - Γ/R)))    :: [id=solved]\n}\n",
        "policy",
        3,
        ("applies solve, an operator", CONTINUATION_VALUE_METHODS),
        id="solve",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=policy, policy.method : !explicit] {\n    c = D_{m}(m^2)    :: [id=slope]\n}\n",
        "policy",
        3,
        ("applies D, an operator", CONTINUATION_VALUE_METHODS),
        id="a-derivative-operator",
    ),
    # a line that applies the expectation E applies an operator, which an
    # explicit block refuses; the buffer-stock stage has the two shocks ψ and
    # ξ. The block also writes minimum human wealth h_min[<], which the
    # addition sets to zero.
    pytest.param(
        "buffer_stock_without_derivative_lines",
        "[id=dcsn_to_arvl, dcsn_to_arvl.method : !explicit] {\n"
        "    V[<] = E_{ψ,ξ}((Γ*ψ)^(1-ρ) * 𝑢(R*k/(Γ*ψ) + ξ))    :: [id=closed]\n"
        "    h_min[<] = 0    :: [id=closed_bound]\n}\n",
        "dcsn_to_arvl",
        3,
        ("applies E, an operator", CONTINUATION_VALUE_METHODS),
        id="an-expectation-over-two-shocks",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=policy, policy.method : !explicit] {\n"
        "    c[>] = (1 - (R*β)^(1/ρ)/R)*(a + 1)    :: [id=candidate]\n"
        "    c = c[>]    :: [id=identification]\n}\n",
        "policy",
        3,
        ("defines c[>], a field at another perch", "write the line under !egm"),
        id="a-variable-at-another-perch",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=policy, policy.method : !explicit] {\n    κ = 1 - (R*β)^(1/ρ)/R    :: [id=mpc]\n}\n",
        "policy",
        2,
        (
            "no line the addition appends writes c",
            "write a line `c = <expression>` in the block",
        ),
        id="an-output-that-no-line-writes",
    ),
]


# Each row gives a solution method that iterates on the continuation value,
# the fixture of a stage, and the path of the methods file of that stage. The
# policy block of that methods file is written under the method and reads the
# derivative of the continuation value.
ITERATING_METHODS = [
    pytest.param(
        "!egm",
        "cons_savings_iid",
        (ROOT / CORPUS["cons_savings_iid"]).parent / "methods.bl",
        id="egm",
    ),
    pytest.param(
        "!euler_root",
        "cons_port_portfolio_stage",
        CONS_PORT / "stages" / "port" / "methods.bl",
        id="euler-root",
    ),
]


@pytest.fixture(scope="module")
def kept_bound():
    """The symbolic stage of `KEPT_BOUND`, whose blocks read the auxiliary
    variable L."""
    return stage_from_text(KEPT_BOUND, "consumption.bl")


@pytest.fixture(scope="module")
def cons_port_portfolio_stage():
    """The symbolic portfolio stage `port` of the cons-port application, whose
    methods file solves its policy builder by `!euler_root`."""
    return stage_from_file(CONS_PORT / "stages" / "port" / "port.bl")


@pytest.fixture(scope="module")
def perfect_foresight_files():
    """The texts of the stage file and of the methods file of the
    perfect-foresight application, as the repository holds them."""
    folder = ROOT / PERFECT_FORESIGHT_FOLDER
    return SimpleNamespace(
        stage=(ROOT / PERFECT_FORESIGHT_FILE).read_text(encoding="utf-8"),
        methods=(folder / "methods.bl").read_text(encoding="utf-8"),
    )


@pytest.fixture(scope="module")
def calibrated_perfect_foresight(derived_parameter_stages):
    """The perfect-foresight stage at the baseline calibration, β = 1/1.04,
    ρ = 2, R = 1.04 and Γ = 1.02, whose derived parameters are h and R_n."""
    return derived_parameter_stages.stage().bind(
        {"calibration": derived_parameter_stages.calibration}
    )


# the baseline calibration of the buffer-stock stage is R = 1.03, β = 0.96,
# Γ = 1.03, ρ = 2, σ_ψ = 0.1, σ_ξ = 0.1 and p_zero = 0.005
@pytest.fixture(scope="module")
def buffer_stock_at_zero_standard_deviation_of_the_transitory_shock(derived_parameter_stages):
    """The buffer-stock stage at its baseline calibration with σ_ξ = 0, the
    standard deviation of log ξ, the transitory shock, where ξ is positive."""
    return derived_parameter_stages.buffer_stock().bind(
        {"calibration": {**derived_parameter_stages.buffer_stock_calibration, "σ_ξ": 0.0}}
    )


# the method type


def test_the_method_type_explicit_is_a_solution_at_a_builder_with_a_block_no_keyword_and_no_grid():
    row = method_types["!explicit"]
    assert (row.kind, row.takes_block, row.admits, dict(row.keywords), row.grid) == (
        "solution",
        True,
        ("builder",),
        {},
        None,
    )


# the lines, the compiled kernel and the printed policy of an explicit policy
# builder


def test_the_line_of_an_explicit_block_stands_in_place_of_the_maximization(
    perfect_foresight_explicit,
):
    pieces = perfect_foresight_explicit.builder.policy.kernels().pieces
    assert [piece.key for piece in pieces] == ["consumption:Aggregation", "Evaluation"]


def test_the_output_of_an_explicit_policy_prints_under_the_name_of_its_control(
    perfect_foresight_explicit,
):
    address = str(perfect_foresight_explicit.dcsn["c"].func.math).splitlines()
    card = str(perfect_foresight_explicit.builder.policy.math)
    assert address[0].startswith("𝑐∼ : ") and address[1].startswith("𝑐∼(m) = ")
    assert re.search(r"out  𝑐∼ +: ", card) and "rule: 𝑐∼(m) = " in card
    assert "Evaluation:" not in card


def test_a_block_of_the_initial_diagram_lists_the_maximization_that_an_explicit_policy_replaces(
    perfect_foresight_explicit,
):
    names = perfect_foresight_explicit.initial.backward["policy"].list().names
    assert "policy.optimality" in names


# the closed form that `!explicit` generates at the Evaluation


def test_the_bound_methods_print_the_closed_form_as_generated(
    perfect_foresight_explicit,
):
    printed = str(perfect_foresight_explicit.methods)
    assert "policy.evaluate   !closed_form   generated from policy.method" in printed


def test_the_signature_of_the_evaluation_prints_its_closed_form_as_generated(
    perfect_foresight_explicit,
):
    evaluation = perfect_foresight_explicit.builder.policy.primitives["policy:Evaluation"]
    assert "method     !closed_form  generated from policy.method" in str(evaluation.signature())


def test_an_authored_representation_at_the_evaluation_replaces_the_generated_closed_form(
    perfect_foresight,
):
    methodized = methodized_by(
        perfect_foresight,
        EXPLICIT_GRID_SETTINGS
        + explicit_policy_with_entries(
            "policy.evaluate.method : !Linear | policy.evaluate.grid : !Cartesian(m=(lo, hi, n))"
        ),
    )
    held = methodized.methods["policy.evaluate"]
    assert (held.word, held.source, held.generated_from) == ("!Linear", "own nodes", None)


def test_an_empty_addition_generates_no_closed_form(perfect_foresight_explicit):
    assert "policy.evaluate" in perfect_foresight_explicit.methods
    # the empty addition replaces the addition that solves the policy builder
    # explicitly
    assert dict(methodized_by(perfect_foresight_explicit, "").methods) == {}


# the refusals of what is no explicit solution


@pytest.mark.parametrize(
    ("stage_fixture", "addition", "builder", "line", "phrases"), EXPLICIT_REFUSALS
)
def test_an_addition_that_is_no_explicit_solution_is_refused_at_its_builder_and_line(
    request, stage_fixture, addition, builder, line, phrases
):
    with pytest.raises(ConstructionError) as refused:
        methodized_by(request.getfixturevalue(stage_fixture), addition)
    refusal = refused.value
    assert (refusal.rule, refusal.address, refusal.file, refusal.line) == (
        "explicit-solution",
        builder,
        "addition-1.bl",
        line,
    )
    assert [phrase for phrase in phrases if phrase not in refusal.message] == []


@pytest.mark.parametrize(("word", "stage_fixture", "methods"), ITERATING_METHODS)
def test_an_iterating_method_refuses_lines_that_read_no_value_input_and_binds_lines_that_do(
    request, perfect_foresight, word, stage_fixture, methods
):
    with pytest.raises(ConstructionError) as refused:
        methodized_by(
            perfect_foresight,
            f"[id=policy, policy.method : {word}] {{\n"
            "    c = (1 - (R*β)^(1/ρ)/R)*(m - 1 + h)    :: [id=consumption]\n}\n",
        )
    refusal = refused.value
    assert (refusal.rule, refusal.address, refusal.file, refusal.line) == (
        "explicit-solution",
        "policy",
        "addition-1.bl",
        2,
    )
    phrases = (f"builder under {word}", "type !explicit")
    assert [phrase for phrase in phrases if phrase not in refusal.message] == []
    methodized = methodize(request.getfixturevalue(stage_fixture), methods)
    assert methodized.methods["policy"].word == word


def test_an_explicit_line_that_compiles_to_no_kernel_is_refused_at_its_builder(
    perfect_foresight,
):
    with pytest.raises(ConstructionError) as refused:
        methodized_by(
            perfect_foresight,
            "[id=policy, policy.method : !explicit] {\n    c = log(m)    :: [id=consumption]\n}\n",
        )
    refusal = refused.value
    assert (refusal.rule, refusal.address) == ("explicit-solution", "policy")
    phrases = ("has no executable compiled kernel", "under kernel-form")
    assert [phrase for phrase in phrases if phrase not in refusal.message] == []


def test_an_explicit_entry_in_the_stage_file_is_refused_with_the_block_to_write():
    text = perfect_foresight_text(
        ("[id=policy, (V[>]", "policy.method : !explicit\n[id=policy, (V[>]"),
        ("c = argmax_{cp : Γ_c(m)}(𝑢(cp) + β*V[>])", "c = 0.5*(m - 1 + h)"),
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, PERFECT_FORESIGHT_ORIGIN)
    refusal = refused.value
    assert (refusal.rule, refusal.address) == ("explicit-solution", "policy")
    assert "a block `[id=policy, policy.method : !explicit]`" in refusal.message
    assert refusal.write.startswith("Write in the methods file the block")


def test_an_output_that_an_explicit_block_of_a_methods_file_leaves_unwritten_is_refused(
    perfect_foresight_files,
):
    stage_file, methods_file = "perfect_foresight.bl", "methods.bl"
    # the stage file of the perfect-foresight application, changed so that its
    # two backward blocks also write a second variable of value type, written
    # `Θ`
    text = changed(
        perfect_foresight_files.stage,
        (
            "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h[>] : ℝ₊ @ !aux @ !cnst, c) : !cntn"
            " -> (V : ℝ @ !vlu, h : ℝ₊ @ !aux @ !cnst) : !dcsn] {\n"
            "    V = 𝑢(c) + β*V[>]               :: [id=value]\n",
            "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, Θ[>] : ℝ @ !vlu, h[>] : ℝ₊ @ !aux @ !cnst, c)"
            " : !cntn -> (V : ℝ @ !vlu, Θ : ℝ @ !vlu, h : ℝ₊ @ !aux @ !cnst) : !dcsn] {\n"
            "    V = 𝑢(c) + β*V[>]               :: [id=value]\n"
            "    Θ = Θ[>]                        :: [id=limit]\n",
        ),
        (
            "[id=dcsn_to_arvl, (V, h) : !dcsn"
            " -> (V[<] : ℝ @ !vlu, h[<] : ℝ₊ @ !aux @ !cnst) : !arvl] {\n"
            "    V[<] = Γ^(1-ρ) * V              :: [id=value]\n",
            "[id=dcsn_to_arvl, (V, Θ, h) : !dcsn"
            " -> (V[<] : ℝ @ !vlu, Θ[<] : ℝ @ !vlu, h[<] : ℝ₊ @ !aux @ !cnst) : !arvl] {\n"
            "    V[<] = Γ^(1-ρ) * V              :: [id=value]\n"
            "    Θ[<] = Θ                        :: [id=limit]\n",
        ),
    )
    methods = perfect_foresight_files.methods
    stage = stage_from_text(text, stage_file)
    with pytest.raises(ConstructionError) as refused:
        methodized_by(stage, {"text": methods, "origin": methods_file})
    refusal = refused.value
    assert (refusal.rule, refusal.address) == ("output-defined", "cntn_to_dcsn")
    assert (refusal.file, refusal.line) == (
        methods_file,
        line_of(methods, "[id=cntn_to_dcsn, cntn_to_dcsn.method : !explicit]"),
    )
    advice = (
        "Write in that block of methods.bl a line that defines Θ: `Θ = …`, or, if block "
        "'cntn_to_dcsn' is not meant to write Θ, remove Θ from the output side of its header"
    )
    assert refusal.message == (
        "the header of block 'cntn_to_dcsn' lists Θ on its output side, and no line defines "
        "Θ in the block `[id=cntn_to_dcsn]` of methods.bl, whose lines stand in place of the "
        f"stage file's lines of the block under !explicit. {advice}"
    )
    assert refusal.write == advice
    (listed,) = refusal.related
    assert (listed.role, listed.file, listed.line) == (
        "listed output",
        stage_file,
        line_of(text, "[id=cntn_to_dcsn,"),
    )


# the derived parameters of the perfect-foresight stage: human wealth
# h := 1/(1 - Γ/R) and the interest factor normalized by growth R_n := R/Γ


def test_a_derived_parameter_of_a_symbolic_stage_prints_its_definition_unbound(
    derived_parameter_stages,
):
    assert str(derived_parameter_stages.stage().par["h"]) == "h := 1/(1 - Γ/R), unbound"


def test_the_compiled_law_of_motion_reads_the_value_of_a_derived_parameter(
    calibrated_perfect_foresight,
):
    law = calibrated_perfect_foresight.builder["arvl", "dcsn"]["Pushforward"]
    kernel = law.kernel
    # the compiled function takes the savings k, then the parameter values
    #
    # the law of motion m = R_n*k + 1 gives 1.04/1.02 + 1 at k = 1 at the
    # baseline calibration
    assert law.kernel.func.compiled(np.array([1.0]), *kernel.parameter_values) == pytest.approx(
        [1.04 / 1.02 + 1]
    )


def test_the_card_of_a_derived_parameter_shows_its_definition_with_its_value(
    calibrated_perfect_foresight,
):
    stage = calibrated_perfect_foresight
    identity_of_h = next(
        identity for identity in stage.definitions if str(identity).endswith(":derived:h")
    )
    card = str(stage.definitions[identity_of_h].math)
    assert "h  := 1/(1 − Γ/R)" in card and f"= {stage.par['h'].value!r}" in card


# a derived parameter that a methods addition defines: the marginal
# propensity to consume κ := 1 - (R*β)^(1/ρ)/R


def test_a_derived_parameter_of_a_methods_addition_is_listed_last_once_the_addition_is_read(
    calibrated_perfect_foresight, derived_parameter_stages
):
    assert "κ" not in calibrated_perfect_foresight.par
    stage = calibrated_perfect_foresight.bind(derived_parameter_stages.addition)
    assert list(stage.par)[-1] == "κ"


def test_an_addition_whose_derived_parameter_has_no_value_at_the_calibration_is_refused(
    calibrated_perfect_foresight, derived_parameter_stages
):
    stage = calibrated_perfect_foresight.bind(derived_parameter_stages.addition)
    with pytest.raises(ConstructionError) as refused:
        methodize(
            stage, {"text": "@methods: perfect_foresight\nκ := 1/(R - 1.04)\n", "origin": "m.bl"}
        )
    assert (refused.value.rule, refused.value.address) == ("derived-parameter", "m.bl:2")


def test_methodize_with_no_addition_removes_kappa_and_keeps_the_calibration(
    calibrated_perfect_foresight, derived_parameter_stages
):
    stage = calibrated_perfect_foresight.bind(derived_parameter_stages.addition)
    with pytest.raises(ConstructionError):
        methodize(
            stage, {"text": "@methods: perfect_foresight\nκ := 1/(R - 1.04)\n", "origin": "m.bl"}
        )
    stage = methodize(stage, [])
    stored = stage.bindings.calibration
    assert "κ" not in stage.par and dict(stored) == derived_parameter_stages.calibration


# the derived location μ_ξ of the logarithm of the positive component of the
# transitory shock ξ of the buffer-stock stage,
# μ_ξ := -log(1 - p_zero) - σ_ξ^2/2


def test_at_a_zero_standard_deviation_the_positive_value_of_xi_is_one_over_one_minus_p_zero(
    buffer_stock_at_zero_standard_deviation_of_the_transitory_shock, derived_parameter_stages
):
    p_zero = derived_parameter_stages.buffer_stock_calibration["p_zero"]
    location = buffer_stock_at_zero_standard_deviation_of_the_transitory_shock.par["μ_ξ"].value
    assert math.exp(location) == pytest.approx(1 / (1 - p_zero))


def test_a_calibration_at_which_a_derived_standard_deviation_is_negative_is_refused(
    derived_parameter_stages,
):
    # the variant takes μ_ξ as the standard deviation of the logarithm of the
    # positive component of ξ; at σ_ξ = 0.2 and p_zero = 0.005,
    # μ_ξ = -log(1 - 0.005) - 0.2^2/2, about -0.0150, lies below zero
    variant = derived_parameter_stages.buffer_stock("μ_ξ")
    with pytest.raises(ConstructionError) as refused:
        variant.bind(
            {"calibration": {**derived_parameter_stages.buffer_stock_calibration, "σ_ξ": 0.2}}
        )
    assert refused.value.rule == "distribution-domain"
    phrases = ("μ_ξ = -0.0149874581", "σ ≥ 0")
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []
