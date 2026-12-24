"""Shock distributions: the conditions on a declaration, the refusal of
arguments outside a family's domain, the obligations that a stage records
and a calibration decides, the factorization of a joint distribution among
them, the support of a distribution against the declared set of its shock,
and the weights of a mixture, a Bernoulli distribution and a categorical
distribution."""

import pytest
from application_files import BUFFER_STOCK_CALIBRATION_AT_R_1_04, COPIED_FILES_FOLDER, ROOT
from stage_builders import DEFAULT_ORIGIN, stage_from_text
from stage_texts import (
    PARENT_CHAIN_TEXT,
    PSI_IDENTITY,
    TRUNCATED_PSI_LAW,
    TWO_NODES_CALIBRATION,
    UNIFORM_ENDPOINTS_TEXT,
    Y_IDENTITY,
    changed,
    corpus_text,
    line_of,
    text_with_psi_law,
    two_nodes_text_with_changes,
    two_nodes_text_with_law_of_y,
)

from bellman.refusals import CONDITIONS, ConstructionError
from bellman.stage.binding_verbs import calibrate

# the law `TRUNCATED_PSI_LAW` with the endpoints the parameters l_ψ and u_ψ,
# which the pair ENDPOINT_DECLARATIONS declares on the line after the
# declaration of σ_ψ
TRUNCATED_ENDPOINTS = "TruncatedLogNormal(-(σ_ψ^2)/2, σ_ψ, l_ψ, u_ψ)"
SIGMA_PSI_DESCRIPTION = ':: ["standard deviation of the log permanent shock"]'
ENDPOINT_DECLARATIONS = (SIGMA_PSI_DESCRIPTION, SIGMA_PSI_DESCRIPTION + "\nl_ψ : ℝ₊\nu_ψ : ℝ₊")


def factorization_of(stage):
    """The sentence of the one obligation `joint-distribution-factorization`
    of `stage`."""
    (item,) = [
        item
        for item in stage.obligations()
        if item.condition == "joint-distribution-factorization"
    ]
    return item.explanation


def support_status_and_evidence(stage, shock):
    """The status and the evidence of the obligation `law-support` of the
    shock `shock` of the buffer-stock stage."""
    (item,) = [
        item
        for item in stage.obligations()
        if item.condition == "law-support" and str(item.entries[0]) == f"buffer_stock:shck:{shock}"
    ]
    return item.status, item.evidence


@pytest.fixture(scope="module")
def truncated_endpoints_text(buffer_stock_file_text):
    """The buffer-stock stage text with `ψ ~ TRUNCATED_ENDPOINTS` and the two
    endpoints declared as parameters."""
    return text_with_psi_law(buffer_stock_file_text, TRUNCATED_ENDPOINTS, ENDPOINT_DECLARATIONS)


@pytest.fixture(scope="module")
def algan_ragot_money():
    """The stage `returns`, a copy of a stage file kept with the tests, whose
    productivity state e_n is drawn from the row that the state e_c selects."""
    path = f"{COPIED_FILES_FOLDER}/AlganRagotMoney/returns.bl"
    return stage_from_text((ROOT / path).read_text(encoding="utf-8"), path)


def test_the_factorization_states_independent_components_only_for_a_product_law(
    extreme_value_chain, tuple_argument_chain
):
    product = factorization_of(extreme_value_chain)
    independent = "the components of ε are independent, each with the law TypeIExtremeValue(0, 1)"
    assert independent in product, product
    no_product = factorization_of(tuple_argument_chain)
    assert "the components of ε" not in no_product, no_product


def test_the_factorization_states_the_components_conditionally_independent_given_a_parent(
    parent_chain,
):
    said = factorization_of(parent_chain)
    phrase = "the components of ε are conditionally independent given "
    assert phrase in said, said
    clause = said.split(phrase, 1)[1]
    assert clause.startswith("η") and "each with the law TypeIExtremeValue(η, 1)" in clause, said


def test_an_expectation_over_a_parent_inside_the_one_over_the_shock_given_the_parent_is_refused():
    stage_from_text(PARENT_CHAIN_TEXT, "chain.bl")
    reversed_order = changed(PARENT_CHAIN_TEXT, ("E_{η}(E_{e_n, ε}(V))", "E_{e_n, ε}(E_{η}(V))"))
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(reversed_order, "chain.bl")
    error = refusal.value
    assert (error.rule, error.address) == ("conditional-not-declared", "dcsn_to_arvl.value")
    assert "needs the distribution of η given" in error.message, error.message


# the refusals of a truncated lognormal law of ψ: the law, the rule, and
# phrases of the message
TRUNCATED_LOGNORMAL_REFUSALS = [
    pytest.param(
        "TruncatedLogNormal(σ_ψ, 0, inf)",
        "readable-form",
        ("a call of 3 arguments", "4 arguments"),
        id="three-arguments",
    ),
    pytest.param(
        "TruncatedLogNormal(0, σ_ψ, 0, inf, 1)",
        "readable-form",
        ("a call of 5 arguments",),
        id="five-arguments",
    ),
    pytest.param(
        "TruncatedLogNormal(0, 0, 0, inf)",
        "distribution-domain",
        ("σ = 0", "not positive"),
        id="zero-sigma",
    ),
    pytest.param(
        "TruncatedLogNormal(0, -1, 0, inf)",
        "distribution-domain",
        ("σ = -1", "not positive"),
        id="negative-sigma",
    ),
    pytest.param(
        "TruncatedLogNormal(0, 1, -1, 1)",
        "distribution-domain",
        ("l = -1", "negative", "0 for no lower bound"),
        id="negative-lower-endpoint",
    ),
    pytest.param(
        "TruncatedLogNormal(0, 1, -inf, 1)",
        "distribution-domain",
        ("l = -inf", "negative"),
        id="lower-endpoint-minus-inf",
    ),
    pytest.param(
        "TruncatedLogNormal(0, 1, 2, 2)",
        "distribution-domain",
        ("l = 2 and u = 2", "not in order"),
        id="equal-endpoints",
    ),
    pytest.param(
        "TruncatedLogNormal(0, 1, 2, 1)",
        "distribution-domain",
        ("not in order",),
        id="reversed-endpoints",
    ),
    pytest.param(
        "TruncatedLogNormal(0, 1, inf, inf)",
        "distribution-domain",
        ("not in order",),
        id="both-endpoints-inf",
    ),
    pytest.param(
        "TruncatedLogNormal(inf, 1, 0, inf)",
        "distribution-domain",
        ("μ = inf", "not finite"),
        id="infinite-mu",
    ),
    pytest.param(
        "TruncatedLogNormal(0, inf, 0, inf)",
        "distribution-domain",
        ("σ = inf", "not finite"),
        id="infinite-sigma",
    ),
    pytest.param(
        "TruncatedLogNormal((0, 1), 1, 0, inf)",
        "distribution-domain",
        ("not a real number",),
        id="a-tuple-argument",
    ),
    pytest.param(
        "Mixture((p_zero, 1), (1 - p_zero, TruncatedLogNormal(0, 1, 2, 1)))",
        "distribution-domain",
        ("TruncatedLogNormal component of the Mixture declaration", "not in order"),
        id="a-mixture-component",
    ),
]


@pytest.mark.parametrize("law, rule, phrases", TRUNCATED_LOGNORMAL_REFUSALS)
def test_a_truncated_lognormal_with_arguments_the_family_does_not_take_is_refused(
    buffer_stock_file_text, law, rule, phrases
):
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(text_with_psi_law(buffer_stock_file_text, law), "buffer_stock.bl")
    message = refusal.value.message
    assert refusal.value.rule == rule, message
    assert [phrase for phrase in phrases if phrase not in message] == [], message


@pytest.mark.parametrize(
    "text, origin, identity, sentence",
    [
        pytest.param(
            "truncated_endpoints_text",
            "buffer_stock.bl",
            PSI_IDENTITY,
            "the parameters of the TruncatedLogNormal declaration buffer_stock:distribution:ψ "
            "of ψ lie in the family's domain: σ > 0 and 0 ≤ l < u, with μ = -σ_ψ^2/2 and "
            "σ = σ_ψ finite, l = l_ψ and u = u_ψ",
            id="truncated-lognormal-endpoints",
        ),
        pytest.param(
            "uniform_text",
            DEFAULT_ORIGIN,
            Y_IDENTITY,
            "the parameters of the Uniform declaration two_nodes:distribution:y of y lie in "
            "the family's domain: a < b, with a = a_y and b = b_y, both finite",
            id="uniform-endpoints",
        ),
    ],
)
def test_a_family_condition_on_named_parameters_is_recorded_as_one_obligation_with_its_sentence(
    request, text, origin, identity, sentence
):
    stage = stage_from_text(request.getfixturevalue(text), origin)
    (recorded,) = [
        item
        for item in stage.obligations()
        if item.condition == "distribution-parameters-in-domain"
    ]
    assert [str(entry) for entry in recorded.entries] == [identity]
    assert recorded.explanation == sentence


@pytest.mark.parametrize(
    "law, changes, values, evidence",
    [
        pytest.param(
            TRUNCATED_PSI_LAW,
            (),
            BUFFER_STOCK_CALIBRATION_AT_R_1_04,
            "calibration σ_ψ = 0.1; the support [0.5, 2] lies within ℝ₊₊",
            id="two-sided",
        ),
        pytest.param(
            "TruncatedLogNormal(-(σ_ψ^2)/2, σ_ψ, 0, inf)",
            (),
            BUFFER_STOCK_CALIBRATION_AT_R_1_04,
            "calibration σ_ψ = 0.1; the support (0, inf) lies within ℝ₊₊",
            id="open-at-both-endpoints",
        ),
        pytest.param(
            "TruncatedLogNormal(-(σ_ψ^2)/2, σ_ψ, 0, 2)",
            (),
            BUFFER_STOCK_CALIBRATION_AT_R_1_04,
            "calibration σ_ψ = 0.1; the support (0, 2] lies within ℝ₊₊",
            id="open-at-a-lower-endpoint-zero",
        ),
        pytest.param(
            TRUNCATED_ENDPOINTS,
            (ENDPOINT_DECLARATIONS,),
            {**BUFFER_STOCK_CALIBRATION_AT_R_1_04, "l_ψ": 0.5, "u_ψ": 2.0},
            "calibration σ_ψ = 0.1, l_ψ = 0.5, u_ψ = 2.0; the support [0.5, 2] lies within ℝ₊₊",
            id="endpoints-as-parameters",
        ),
    ],
)
def test_parameterization_establishes_the_condition_law_support_of_a_truncated_lognormal(
    buffer_stock_file_text, law, changes, values, evidence
):
    stage = stage_from_text(
        text_with_psi_law(buffer_stock_file_text, law, *changes), "buffer_stock.bl"
    )
    assert support_status_and_evidence(stage.bind(values), "ψ") == ("established", (evidence,))


@pytest.mark.parametrize(
    "text, origin, declared, refused, fault",
    [
        pytest.param(
            "truncated_endpoints_text",
            "buffer_stock.bl",
            "ψ ~ ",
            {**BUFFER_STOCK_CALIBRATION_AT_R_1_04, "l_ψ": 2.0, "u_ψ": 1.0},
            "not in order",
            id="truncated-lognormal-endpoints-reversed",
        ),
        pytest.param(
            "truncated_endpoints_text",
            "buffer_stock.bl",
            "ψ ~ ",
            {**BUFFER_STOCK_CALIBRATION_AT_R_1_04, "l_ψ": 0.5, "u_ψ": 2.0, "σ_ψ": 0.0},
            "not positive",
            id="truncated-lognormal-zero-sigma",
        ),
        pytest.param(
            "uniform_text",
            DEFAULT_ORIGIN,
            "y ~ ",
            {**TWO_NODES_CALIBRATION, "a_y": 1.0, "b_y": 0.0},
            "are not in order",
            id="uniform-endpoints-reversed",
        ),
    ],
)
def test_a_calibration_that_puts_an_argument_outside_the_domain_of_its_family_is_refused(
    request, read_only_stage_from_text, text, origin, declared, refused, fault
):
    text = request.getfixturevalue(text)
    with pytest.raises(ConstructionError) as refusal:
        calibrate(read_only_stage_from_text(text, origin), refused)
    error = refusal.value
    address = f"{origin}:{line_of(text, declared)}"
    assert (error.rule, error.address) == ("distribution-domain", address)
    phrases = ("with the calibration values", fault)
    assert [phrase for phrase in phrases if phrase not in error.message] == [], error.message


def test_every_declaration_records_the_condition_law_support_as_required(buffer_stock_file_text):
    stage = stage_from_text(
        text_with_psi_law(buffer_stock_file_text, TRUNCATED_PSI_LAW), "buffer_stock.bl"
    )
    recorded = {
        str(item.entries[0]): item
        for item in stage.obligations()
        if item.condition == "law-support"
    }
    assert set(recorded) == {"buffer_stock:shck:ψ", "buffer_stock:shck:ξ"}
    assert all(item.status == "required" for item in recorded.values())
    assert recorded["buffer_stock:shck:ξ"].explanation == (
        "The distribution of ξ gives probability only to values in the declared shock set."
    )


def test_the_conditions_a_stage_states_hold_law_support_and_none_on_a_provider_of_a_distribution():
    # `law-support-and-provider`, the former name of `law-support`, names no
    # condition: the numerical routine that provides a distribution to a
    # solver is no condition of the stage
    assert "law-support" in CONDITIONS and "law-support-and-provider" not in CONDITIONS


@pytest.mark.parametrize(
    "psi_law, shock",
    [
        # ψ is truncated, and the row reads ξ, the file's mixture of a point
        # mass at 0 and a lognormal law
        pytest.param(TRUNCATED_PSI_LAW, "ξ", id="mixture-of-a-point-mass-and-a-lognormal"),
        pytest.param(
            f"Mixture((p_zero, 1), (1 - p_zero, {TRUNCATED_PSI_LAW}))",
            "ψ",
            id="mixture-with-a-truncated-component",
        ),
    ],
)
def test_the_support_condition_of_a_law_other_than_a_truncated_lognormal_stays_required(
    buffer_stock_file_text, psi_law, shock
):
    stage = stage_from_text(text_with_psi_law(buffer_stock_file_text, psi_law), "buffer_stock.bl")
    calibrated = stage.bind(BUFFER_STOCK_CALIBRATION_AT_R_1_04)
    assert support_status_and_evidence(calibrated, shock) == ("required", ())


def test_parameterization_refuses_a_truncated_lognormal_whose_support_is_outside_the_declared_set(
    buffer_stock_file_text,
):
    text = text_with_psi_law(
        buffer_stock_file_text, TRUNCATED_PSI_LAW, ("ψ : ℝ₊₊\n", "ψ : [0.9, 1.1]\n")
    )
    narrow = stage_from_text(text, "buffer_stock.bl")
    outside = r"\[0\.5, 2\], which lies outside the declared set \[0\.9, 1\.1\]"
    with pytest.raises(ValueError, match=outside):
        narrow.bind(BUFFER_STOCK_CALIBRATION_AT_R_1_04)


def test_the_condition_law_support_is_decided_at_the_value_of_a_derived_parameter():
    # the name of the derived parameter r := R - 1 is a letter of the law's
    # printed text
    text = (
        "@stage: t\nΓ : ℝ₊₊\nR : ℝ₊₊\nw := 2*Γ\nr := R - 1\nξ : [0, 2]\n"
        "ξ ~ TruncatedLogNormal(0, 0.1, 0.5, w)\n"
        "[id=arvl_to_dcsn, (k : ℝ, ξ) : !arvl -> (m : ℝ) : !dcsn] {\n    m = k + ξ\n}\n"
    )
    # Γ = 0.9 gives w = 1.8, within [0, 2]; Γ = 1.02 gives w = 2.04, outside
    stage = stage_from_text(text).bind({"calibration": {"Γ": 0.9, "R": 1.04}})
    (support,) = [item for item in stage.obligations() if item.condition == "law-support"]
    assert support.status == "established"
    assert support.evidence[0] == "calibration w = 1.8; the support [0.5, 1.8] lies within [0, 2]"
    with pytest.raises(ValueError) as refusal:
        stage_from_text(text).bind({"calibration": {"Γ": 1.02, "R": 1.04}})
    assert "calibration w = 2.04 gives the distribution of ξ the support [0.5, 2.04]" in str(
        refusal.value
    )


# The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
# with the state k, the control c in [0, 1], the shocks y and z, each drawn
# from N(0, 1), and two nodes in its block `cntn_to_dcsn`, each an
# expectation over y and z.


def domain_refusal(law, *phrases, case):
    """A row of the refusals of the declaration `y ~ law` of the two-node stage
    under `distribution-domain`, whose message holds each of `phrases`."""
    return pytest.param(
        two_nodes_text_with_law_of_y(law), "distribution-domain", phrases, "y ~ ", id=case
    )


# the refusals of a declaration: the stage text, the rule, phrases of the
# message, and the start of the line of the declaration that is refused
DECLARATION_REFUSALS = [
    pytest.param(
        two_nodes_text_with_law_of_y("Uniform(1)"),
        "readable-form",
        ("`Uniform` takes 2 arguments",),
        "y ~ ",
        id="uniform-of-one-argument",
    ),
    domain_refusal(
        "Uniform(1, 0)", "are not in order", "a < b", case="uniform-endpoints-reversed"
    ),
    domain_refusal("Uniform(1, 1)", "are not in order", "a < b", case="uniform-endpoints-equal"),
    domain_refusal("Uniform(0, inf)", "which is not finite", case="uniform-infinite-endpoint"),
    domain_refusal(
        "TruncatedNormal(0, 0, -1, 1)", "which is not positive", case="truncated-normal-zero-sigma"
    ),
    domain_refusal(
        "TruncatedNormal(0, -1, -1, 1)",
        "which is not positive",
        case="truncated-normal-negative-sigma",
    ),
    domain_refusal(
        "TruncatedNormal(0, 1, 1, -1)",
        "are not in order",
        "l < u",
        case="truncated-normal-endpoints-reversed",
    ),
    domain_refusal(
        "TruncatedNormal(0, 1, inf, inf)",
        "are not in order",
        "l < u",
        case="truncated-normal-both-endpoints-infinite",
    ),
    domain_refusal(
        "TruncatedNormal(0, 1, 2, 2)",
        "are not in order",
        "l < u",
        case="truncated-normal-endpoints-equal",
    ),
    domain_refusal(
        "TruncatedNormal(inf, 1, -1, 1)",
        "which is not finite",
        case="truncated-normal-infinite-mu",
    ),
    domain_refusal(
        "TypeIExtremeValue(0, 0)", "which is not positive", case="extreme-value-zero-scale"
    ),
    domain_refusal(
        "Uniform(0/0, 1)", "has no number", "a division by zero", "0/0", case="division-by-zero"
    ),
    domain_refusal(
        "Uniform(0, 10^400)",
        "has no number",
        "a power beyond the floating-point range",
        case="an-overflowing-power",
    ),
    domain_refusal("Uniform(0, inf - inf)", "is not a number", case="not-a-number"),
    domain_refusal("Uniform((0, 1), 2)", "is not a real number", case="a-tuple-argument"),
    pytest.param(
        two_nodes_text_with_changes(declarations="z : ℝ\n(y, z) ~ Uniform(0, 1)\n"),
        "distribution-domain",
        ("one real subject",),
        "(y, z) ~",
        id="a-tuple-subject",
    ),
    pytest.param(
        two_nodes_text_with_law_of_y("Uniform(μ, 1)", "J : ℕ\nI_J := {0, …, J}\nμ : I_J → ℝ\n"),
        "distribution-domain",
        ("declared on", "a collection", "μ"),
        "y ~ ",
        id="a-parameter-declared-on-a-collection",
    ),
    domain_refusal(
        "Mixture((0.5, 0), (0.5, Uniform(1, 0)))",
        "component",
        "are not in order",
        case="a-uniform-component",
    ),
    domain_refusal("Mixture((0.5, 0), (0.5, N(0, -1)))", "component", case="a-normal-component"),
    pytest.param(
        two_nodes_text_with_changes(
            declarations="z : ℝ\n(y, z) ~ Mixture((0.5, N((0, 0), ((1, 0), (0, -1)))), "
            "(0.5, N((1, 1), ((1, 0), (0, 1)))))\n"
        ),
        "distribution-domain",
        ("N component of the Mixture declaration", "not positive semidefinite"),
        "(y, z) ~",
        id="a-joint-normal-component",
    ),
    domain_refusal(
        "Mixture((0.5, 0), (0.5, LogNormal(0, -1)))", "component", case="a-lognormal-component"
    ),
]


@pytest.mark.parametrize("text, rule, phrases, declared", DECLARATION_REFUSALS)
def test_a_declaration_with_arguments_or_a_subject_its_family_does_not_take_is_refused_at_its_line(
    text, rule, phrases, declared
):
    line = line_of(text, declared)
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(text)
    error = refusal.value
    assert (error.rule, error.address, error.line) == (rule, f"{DEFAULT_ORIGIN}:{line}", line), (
        str(error)
    )
    assert [phrase for phrase in phrases if phrase not in error.message] == [], error.message


def test_a_parameter_declared_on_a_product_set_is_refused_whereas_one_on_the_reals_is_not():
    stage_from_text(UNIFORM_ENDPOINTS_TEXT)
    text = changed(UNIFORM_ENDPOINTS_TEXT, ("b_y : ℝ\n", "b_y : ℝ × ℝ\n"))
    line = line_of(text, "y ~ ")
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(text)
    error = refusal.value
    assert (error.rule, error.address, error.line) == (
        "distribution-domain",
        f"{DEFAULT_ORIGIN}:{line}",
        line,
    ), str(error)
    phrases = ("declared on ℝ × ℝ", "a product set")
    assert [phrase for phrase in phrases if phrase not in error.message] == [], error.message


def test_a_truncated_normal_far_in_the_tail_is_admitted_where_its_endpoints_are_in_order():
    # the endpoints of a truncated normal distribution need only be in order,
    # whatever the probability of the truncation interval, about 10⁻¹⁹ here
    stage = stage_from_text(two_nodes_text_with_law_of_y("TruncatedNormal(0, 1, 9, 10)"))
    assert stage.bind(TWO_NODES_CALIBRATION).par["β"].value == 0.96
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(two_nodes_text_with_law_of_y("TruncatedNormal(0, 1, 10, 9)"))
    assert refusal.value.rule == "distribution-domain", refusal.value.message


@pytest.mark.parametrize(
    "stage, identity, phrases",
    [
        pytest.param(
            "cons_savings_iid",
            "cons_savings_iid:distribution:y",
            ("in [0, 1]", "sum to one"),
            id="mixture",
        ),
        pytest.param(
            "cons_portfolio",
            "cons:distribution:Adjust",
            ("value 1 with probability", "in [0, 1]"),
            id="bernoulli",
        ),
        pytest.param(
            "algan_ragot_money",
            "returns:distribution:e_n",
            ("each row of", "sums to one"),
            id="categorical-of-the-rows-of-a-matrix",
        ),
    ],
)
def test_weights_of_a_mixture_bernoulli_or_categorical_distribution_are_recorded_as_one_obligation(
    request, stage, identity, phrases
):
    stage = request.getfixturevalue(stage)
    recorded = [item for item in stage.obligations() if "weight" in item.condition]
    assert [(item.condition, item.entries) for item in recorded] == [
        ("distribution-weights-are-a-probability-vector", (identity,))
    ]
    said = recorded[0].explanation
    assert [phrase for phrase in phrases if phrase not in said] == [], said


# the line of the consumption-savings stage file that writes the weights of
# the mixture of y, and the same mixture whose second weight is a parameter q
ONE_MINUS_P_ZERO_WEIGHT = "y ~ Mixture((p_zero, 0), (1 - p_zero, LogNormal(μ_y, σ_y)))"
PARAMETER_WEIGHT = "q : [0,1]\ny ~ Mixture((p_zero, 0), (q, LogNormal(μ_y, σ_y)))"


def test_mixture_weights_that_do_not_sum_to_one_are_refused_when_parameterization_decides_them():
    text = corpus_text("cons_savings_iid")
    assert text.count(ONE_MINUS_P_ZERO_WEIGHT) == 1
    stage = stage_from_text(text.replace(ONE_MINUS_P_ZERO_WEIGHT, PARAMETER_WEIGHT))
    assert [
        item.condition
        for item in stage.obligations()
        if item.condition == "distribution-weights-are-a-probability-vector"
    ]
    values = {"β": 0.96, "γ": 2.0, "R": 1.02, "μ_y": 0.0, "σ_y": 0.1, "p_zero": 0.3, "q": 0.7}
    stage = stage.bind(values)  # 0.3 and 0.7 sum to one
    with pytest.raises(ConstructionError) as refusal:
        calibrate(stage, {**values, "q": 0.5})
    error = refusal.value
    assert error.rule == "distribution-domain"
    phrases = ("p_zero, q", "the Mixture declaration `y ~ Mixture(", "sum to 0.8", "not to one")
    assert [phrase for phrase in phrases if phrase not in error.message] == [], error.message


def test_a_mixture_weight_written_outside_the_unit_interval_is_refused_at_construction():
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(
            "@stage: t\ny : ℝ\ny ~ Mixture((1.5, 0), (-0.5, N(0, 1)))\n"
            "[id=b, (x : ℝ, y) : !dcsn -> (w : ℝ) : !dcsn] {\n    w = x + y\n}\n"
        )
    message = refusal.value.message
    assert refusal.value.rule == "distribution-domain"
    phrases = ("the Mixture declaration `y ~ Mixture(", "1.5", "not a probability")
    assert [phrase for phrase in phrases if phrase not in message] == [], message


# a stage whose one block reads the shock z, with the declaration of z written
# in place of DECLARATION, on line 6 of the text
DISCRETE_MARKOV_STAGE = (
    "@stage: t\nz_lo : ℝ\nz_hi : ℝ\nΠ : [0,1]\nz : ℝ\nDECLARATION\n"
    "[id=b, (x : ℝ, z) : !dcsn -> (w : ℝ) : !dcsn] {\n    w = x + z\n}\n"
)


@pytest.mark.parametrize(
    "admitted, refused, counted",
    [
        pytest.param(
            "z ~ DiscreteMarkov(Π, (z_lo, z_hi))",
            "z ~ DiscreteMarkov((z_lo, z_hi))",
            "a call of 1 argument",
            id="one-argument-where-two-are-admitted",
        ),
        pytest.param(
            "z ~ DiscreteMarkov(Π, (z_lo, z_hi), x)",
            "z ~ DiscreteMarkov(Π, (z_lo, z_hi), x, x)",
            "a call of 4 arguments",
            id="four-arguments-where-three-are-admitted",
        ),
    ],
)
def test_a_discrete_markov_call_of_a_number_of_arguments_it_does_not_take_is_refused(
    admitted, refused, counted
):
    stage_from_text(DISCRETE_MARKOV_STAGE.replace("DECLARATION", admitted))
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(DISCRETE_MARKOV_STAGE.replace("DECLARATION", refused))
    message = refusal.value.message
    assert refusal.value.rule == "readable-form"
    assert refusal.value.address == "t.bl:6"
    phrases = (
        "the DiscreteMarkov declaration `z ~ DiscreteMarkov(",
        counted,
        "`DiscreteMarkov` takes 2 or 3 arguments",
        "the transition probabilities",
        "the chain's states",
        "the previous state",
    )
    assert [phrase for phrase in phrases if phrase not in message] == [], message


# --- the conditions of a law expression written with operations ---


# the declarations of the two bounds ψ_min and ψ_max, written before the
# declared set of ψ, which the laws of ψ below read
PSI_BOUNDS = ("ψ : ℝ₊₊\n", "ψ_min : ℝ₊₊\nψ_max : ℝ₊₊\nψ : ℝ₊₊\n")


def text_with_bounded_psi_law(text, law):
    """The buffer-stock stage text `text` with `ψ ~ law` and the parameters
    ψ_min and ψ_max declared."""
    return text_with_psi_law(text, law, PSI_BOUNDS)


# the refusals of a law expression whose written numbers fail the condition of
# a family or an operation: the law of ψ and phrases of the message
NUMBER_CONDITION_REFUSALS = [
    pytest.param("Normal(0, 0)", ("σ = 0", "not positive", "`Normal(μ, σ)`"), id="normal-zero"),
    pytest.param("Normal(0, -1)", ("σ = -1", "not positive"), id="normal-negative"),
    pytest.param("Normal(inf, 1)", ("μ = inf", "not finite"), id="normal-infinite-mean"),
    pytest.param("PointMass(inf)", ("the point x = inf", "not finite"), id="point-mass-infinite"),
    pytest.param(
        "Truncated(LogNormal(0, 0.1), 2, 1)",
        ("l = 2 and u = 1", "not in order", "`Truncated(D, l, u)` takes l < u"),
        id="truncated-reversed",
    ),
    pytest.param(
        "Truncated(Normal(0, 1), inf, inf)", ("not in order",), id="truncated-both-bounds-inf"
    ),
    pytest.param(
        "Scaled(LogNormal(0, 0.1), 0)", ("c = 0", "not positive", "c > 0"), id="scaled-zero"
    ),
    pytest.param(
        "Scaled(LogNormal(0, 0.1), inf)", ("c = inf", "not finite"), id="scaled-infinite"
    ),
    pytest.param(
        "Standardized(Normal(0, 1), 0, 0)", ("s = 0", "not positive", "s > 0"), id="standardized"
    ),
    pytest.param(
        "Standardized(Normal(0, 1), inf, 1)", ("m = inf", "not finite"), id="standardized-mean"
    ),
    pytest.param(
        "Truncated(LogNormal(0, -1), 0.8, 1.25)",
        ("the law LogNormal(0, -1) within the Truncated declaration", "negative"),
        id="a-family-inside-an-operation",
    ),
    pytest.param(
        "MeanOne(exp(Normal(0, -1)))",
        ("the law Normal(0, -1) within the MeanOne declaration", "not positive"),
        id="a-family-under-exp",
    ),
    pytest.param(
        "Mixture((p_zero, PointMass(0)), (1 - p_zero, Truncated(LogNormal(0, 0.1), 2, 1)))",
        ("the Truncated component of the Mixture declaration", "not in order"),
        id="an-operation-in-a-mixture",
    ),
    pytest.param(
        "Truncated(Mixture((0.7, 1), (0.7, LogNormal(0, 0.1))), 0.5, 2)",
        (
            "the weights 0.7, 0.7 of the law Mixture((0.7, 1), (0.7, LogNormal(0, 0.1))) within "
            "the Truncated declaration",
            "sum to 1.4",
        ),
        id="the-weights-of-a-mixture-inside-an-operation",
    ),
    pytest.param(
        "exp(Mixture((2, Normal(0, 1)), (0.5, Normal(1, 1))))",
        ("within the exp declaration", "has the weight 2", "not a probability"),
        id="a-weight-of-a-mixture-under-exp",
    ),
    pytest.param(
        "Mixture((0.5, Mixture((0.9, 1), (0.9, 2))), (0.5, LogNormal(0, 0.1)))",
        ("the weights 0.9, 0.9 of the Mixture component of the Mixture declaration", "1.8"),
        id="the-weights-of-a-mixture-in-a-mixture",
    ),
    pytest.param(
        "Scaled(Bernoulli(1.5), 2)",
        ("the law Bernoulli(1.5) within the Scaled declaration", "not a probability"),
        id="a-probability-inside-an-operation",
    ),
]


@pytest.mark.parametrize("law, phrases", NUMBER_CONDITION_REFUSALS)
def test_a_written_number_outside_the_condition_of_a_family_or_an_operation_is_refused(
    buffer_stock_file_text, law, phrases
):
    text = text_with_psi_law(buffer_stock_file_text, law)
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(text, "buffer_stock.bl")
    error = refusal.value
    assert (error.rule, error.address) == (
        "distribution-domain",
        f"buffer_stock.bl:{line_of(text, 'ψ ~ ')}",
    ), str(error)
    assert [phrase for phrase in phrases if phrase not in error.message] == [], error.message


def test_a_normal_by_its_deviation_refuses_zero_where_the_normal_by_its_variance_reads_it(
    buffer_stock_file_text,
):
    stage_from_text(text_with_psi_law(buffer_stock_file_text, "N(0, 0)"), "buffer_stock.bl")
    with pytest.raises(ConstructionError) as refusal:
        stage_from_text(
            text_with_psi_law(buffer_stock_file_text, "Normal(0, 0)"), "buffer_stock.bl"
        )
    assert refusal.value.rule == "distribution-domain", refusal.value.message


@pytest.mark.parametrize(
    "law, refused, fault",
    [
        pytest.param("Normal(0, σ_ψ)", {"σ_ψ": 0.0}, "σ = σ_ψ = 0.0", id="normal"),
        pytest.param(
            "Truncated(LogNormal(0, 0.1), ψ_min, ψ_max)",
            {"ψ_min": 2.0, "ψ_max": 1.0},
            "not in order",
            id="truncated",
        ),
        pytest.param("Scaled(LogNormal(0, 0.1), σ_ψ)", {"σ_ψ": 0.0}, "c = σ_ψ", id="scaled"),
        pytest.param(
            "Standardized(Normal(0, 1), 0, σ_ψ)", {"σ_ψ": 0.0}, "s = σ_ψ", id="standardized"
        ),
        pytest.param(
            "Truncated(Mixture((σ_ψ, 1), (1 - σ_ψ, LogNormal(0, 0.1))), ψ_min, ψ_max)",
            {"σ_ψ": 1.5},
            "the weight σ_ψ = 1.5",
            id="a-weight-inside-an-operation",
        ),
    ],
)
def test_a_parameter_outside_the_condition_of_a_family_or_an_operation_is_refused_when_bound(
    buffer_stock_file_text, law, refused, fault
):
    text = text_with_bounded_psi_law(buffer_stock_file_text, law)
    valid = {**BUFFER_STOCK_CALIBRATION_AT_R_1_04, "ψ_min": 0.8, "ψ_max": 1.25}
    stage = stage_from_text(text, "buffer_stock.bl").bind(valid)
    with pytest.raises(ConstructionError) as refusal:
        calibrate(stage, {**valid, **refused})
    error = refusal.value
    assert error.rule == "distribution-domain", error.message
    phrases = ("with the calibration values", fault, "not")
    assert [phrase for phrase in phrases if phrase not in error.message] == [], error.message


# the sentence that the stage records for the law of ψ: each condition
# defined by an integral, and before it the condition on the numbers of a
# family or an operation where a number is not written as a number
RECORDED_CONDITIONS = [
    pytest.param(
        "Truncated(LogNormal(0, 0.1), ψ_min, ψ_max)",
        f"the numbers of the Truncated declaration {PSI_IDENTITY} of ψ satisfy: l < u, with "
        "l = ψ_min and u = ψ_max; "
        "the law Truncated(LogNormal(0, 0.1), ψ_min, ψ_max) of the Truncated declaration "
        f"{PSI_IDENTITY} of ψ satisfies D(A) > 0, with D = LogNormal(0, 0.1) and "
        "A = {x ∈ Z : l ≤ x ≤ u}, Z the set of D, l = ψ_min and u = ψ_max",
        id="truncated",
    ),
    pytest.param(
        "Standardized(Normal(0, 1), 0, σ_ψ)",
        f"the numbers of the Standardized declaration {PSI_IDENTITY} of ψ satisfy: s > 0, with "
        "m = 0 and s = σ_ψ, both finite; "
        "the law Standardized(Normal(0, 1), 0, σ_ψ) of the Standardized declaration "
        f"{PSI_IDENTITY} of ψ satisfies: D has a finite mean and a finite, positive variance, "
        "with D = Normal(0, 1)",
        id="standardized",
    ),
    pytest.param(
        "MeanOne(LogNormal(0, σ_ψ))",
        f"the law MeanOne(LogNormal(0, σ_ψ)) of the MeanOne declaration {PSI_IDENTITY} of ψ "
        "satisfies: X > 0 with probability one and D has a finite mean, with "
        "D = LogNormal(0, σ_ψ) and X a draw of D",
        id="mean-one",
    ),
    pytest.param(
        "Truncated(Normal(0, k), -1, 1)",
        f"the law Truncated(Normal(0, k), -1, 1) of the Truncated declaration {PSI_IDENTITY} of "
        "ψ satisfies D(A) > 0, with D = Normal(0, k) and A = {x ∈ Z : l ≤ x ≤ u}, Z the set of "
        "D, l = -1 and u = 1; "
        f"the parameters of the law Normal(0, k) within the Truncated declaration {PSI_IDENTITY} "
        "of ψ lie in the family's domain: σ > 0, with μ = 0 and σ = k, both finite",
        id="a-deviation-that-reads-the-state",
    ),
    pytest.param(
        "Scaled(LogNormal(0, 0.1), log(0.5))",
        f"the numbers of the Scaled declaration {PSI_IDENTITY} of ψ satisfy: c > 0, with "
        "c = log(0.5) finite",
        id="a-factor-written-with-a-function",
    ),
]


@pytest.mark.parametrize("law, sentence", RECORDED_CONDITIONS)
def test_a_condition_that_the_package_does_not_decide_is_recorded_and_stays_required_when_bound(
    buffer_stock_file_text, law, sentence
):
    def recorded(stage):
        return [
            (item.explanation, item.status)
            for item in stage.obligations()
            if item.condition == "distribution-parameters-in-domain"
        ]

    text = text_with_bounded_psi_law(buffer_stock_file_text, law)
    stage = stage_from_text(text, "buffer_stock.bl")
    assert recorded(stage) == [(sentence, "required")]
    values = {**BUFFER_STOCK_CALIBRATION_AT_R_1_04, "ψ_min": 0.8, "ψ_max": 1.25}
    assert recorded(stage.bind(values)) == [(sentence, "required")]


def test_the_weights_of_a_mixture_inside_an_operation_are_recorded_until_they_are_numbers(
    buffer_stock_file_text,
):
    law = "Truncated(Mixture((p_zero, 1), (1 - p_zero, LogNormal(0, 0.1))), ψ_min, ψ_max)"
    stage = stage_from_text(
        text_with_bounded_psi_law(buffer_stock_file_text, law), "buffer_stock.bl"
    )
    recorded = [
        item.explanation
        for item in stage.obligations()
        if item.condition == "distribution-weights-are-a-probability-vector"
        and PSI_IDENTITY in item.explanation
    ]
    assert recorded == [
        "the weights (p_zero, 1 - p_zero) of the law Mixture((p_zero, 1), (1 - p_zero, "
        f"LogNormal(0, 0.1))) within the Truncated declaration {PSI_IDENTITY} of ψ each lie in "
        "[0, 1] and sum to one"
    ]


def test_the_two_spellings_of_a_truncated_lognormal_have_one_support_and_one_decided_condition(
    buffer_stock_file_text,
):
    values = {**BUFFER_STOCK_CALIBRATION_AT_R_1_04, "ψ_min": 0.8, "ψ_max": 1.25}
    decided = [
        support_status_and_evidence(
            stage_from_text(
                text_with_bounded_psi_law(buffer_stock_file_text, law), "buffer_stock.bl"
            ).bind(values),
            "ψ",
        )
        for law in (
            "TruncatedLogNormal(-(σ_ψ^2)/2, σ_ψ, ψ_min, ψ_max)",
            "Truncated(LogNormal(-(σ_ψ^2)/2, σ_ψ), ψ_min, ψ_max)",
        )
    ]
    evidence = (
        "calibration σ_ψ = 0.1, ψ_min = 0.8, ψ_max = 1.25; the support [0.8, 1.25] lies within ℝ₊₊"
    )
    assert decided == [("established", (evidence,))] * 2
