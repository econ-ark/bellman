"""Shock distributions: the objects that a declaration denotes and the
builders graphs that its stage constructs, the measure at the written
arguments and the numbers that the measure gives, the product distribution
of an indexed shock, and the encoding and the source form of a declaration."""

import json
import math
import re
from contextlib import nullcontext

import mpmath
import pytest
from application_files import BUFFER_STOCK_CALIBRATION_AT_R_1_04, COPIED_FILES_FOLDER, ROOT
from stage_builders import DEFAULT_ORIGIN, stage_from_text
from stage_texts import (
    BUFFER_STOCK_FEASIBLE_SET_LINE,
    CHAIN_CALIBRATION_J1,
    CHAIN_TEXT,
    PSI_IDENTITY,
    TRUNCATED_PSI_LAW,
    TWO_NODES_CALIBRATION,
    UNADMITTED_FAMILY_AFTER_DECISION,
    Y_IDENTITY,
    chain_text_with_law_of_epsilon,
    changed,
    text_with_psi_law,
    two_nodes_text_with_changes,
    two_nodes_text_with_law_of_y,
)

from bellman.display.encoding_checks import validate_encoding

# a window is the truncation interval [l, u] of a truncated distribution
# written in the standard-normal variable: [(l − μ)/σ, (u − μ)/σ] for a
# truncated normal distribution and [(ln l − μ)/σ, (ln u − μ)/σ] for a
# truncated lognormal distribution; `truncation.standardized_window` gives
# the window of a truncated lognormal distribution, and `truncation.mass`
# the standard normal probability of a window; no family of the package
# calls either function
from bellman.distributions import truncation
from bellman.distributions.families import TRUNCATED_LOGNORMAL, law_tree
from bellman.native.identity import box_identity
from bellman.native.predicates import And, Member
from bellman.refusals import ConstructionError, NotConstructed
from bellman.stage.binding_verbs import calibrate
from bellman.stage.grains import operators_of
from bellman.stage.kernels import kernel_of
from bellman.syntax.decode import from_json
from bellman.syntax.lower import parse_with_spans, to_json
from bellman.syntax.source import to_source
from bellman.syntax.terms import Add, Call, Div, Mul, Neg, Number, Pow, Sub, Sym
from bellman.trellis import connection_report, elaborate_trellis
from bellman.typing.primitive_definitions import primitive_definition
from bellman.typing.typed_expressions import (
    Apply,
    Integral,
    Lambda,
    Measure,
    ProductMeasure,
    format_expression,
)

# the identity of the declaration of ε in the chain stage `CHAIN_TEXT`
EPSILON_IDENTITY = "chain:distribution:ε"


# the truncations of the lognormal law of y, by their ids: the arguments as
# written and as numbers (μ, σ, l, u); the far tail is [e⁹, e¹⁰], whose
# window in the standard-normal variable is [9, 10]
TRUNCATED_LOGNORMAL_ARGUMENTS = {
    "two-sided": ("0.1, 0.5, 0.5, 2", (0.1, 0.5, 0.5, 2.0)),
    "the-whole-half-line": ("0, 1, 0, inf", (0.0, 1.0, 0.0, math.inf)),
    "one-sided": ("0.2, 0.3, 1, inf", (0.2, 0.3, 1.0, math.inf)),
    "far-tail": (
        "0, 1, 8103.083927575384, 22026.465794806718",
        (0.0, 1.0, math.exp(9), math.exp(10)),
    ),
}

# the truncations of the normal law of y, by their ids: the arguments as
# written and as numbers (μ, σ, l, u); the far tail is l = μ + 9σ, u = μ + 10σ
TRUNCATED_NORMAL_ARGUMENTS = {
    "symmetric": ("0, 1, -1, 1", (0, 1, -1, 1)),
    "one-sided": ("0, 1, 0, inf", (0, 1, 0, math.inf)),
    "nonstandard": ("2, 0.5, 1, 4", (2, 0.5, 1, 4)),
    "two-infinite-endpoints": ("0, 1, -inf, inf", (0, 1, -math.inf, math.inf)),
    "far-tail": ("0, 1, 9, 10", (0, 1, 9, 10)),
}


# the calibration of the chain stage at J = 2, without the parameters of the
# joint normal law
CHAIN_CALIBRATION_J2 = {
    "J": 2,
    "β": 0.9,
    "Π": [[0.8, 0.1, 0.1], [0.2, 0.6, 0.2], [0.1, 0.1, 0.8]],
}

# the admitted families in the order of the table of families, which the
# message of `not-constructed` lists before the operations
FAMILIES = (
    "N",
    "LogNormal",
    "Uniform",
    "TruncatedNormal",
    "TruncatedLogNormal",
    "TypeIExtremeValue",
    "DiscreteMarkov",
    "MarkovChain",
    "Mixture",
    "Categorical",
    "Bernoulli",
    "Normal",
    "PointMass",
)

# [−8, 60] in standard units holds all the mass of the extreme-value law but
# less than 10⁻²⁶, and quadrature over it avoids the overflow of exp(−z) far
# below −8; the quadrature is split at the mode z = 0
EXTREME_VALUE_LOW, EXTREME_VALUE_HIGH = -8, 60


# The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
# with the state k, the control c in [0, 1], the shocks y and z, each drawn
# from N(0, 1), and two nodes in its block `cntn_to_dcsn`, each an
# expectation over y and z.

# the two-node stage whose shock y has the parent z
NORMAL_GIVEN_PARENT = two_nodes_text_with_changes(declarations="z : ℝ\nz ~ N(0,1)\ny ~ N(z, 1)\n")

# the chain stage with ε ~ TruncatedLogNormal(0, 1, 0.5, 2) on I_J, and with
# ε ~ TypeIExtremeValue(0, 1)
TRUNCATED_CHAIN_TEXT = chain_text_with_law_of_epsilon("TruncatedLogNormal(0, 1, 0.5, 2)")
EXTREME_VALUE_CHAIN_TEXT = chain_text_with_law_of_epsilon("TypeIExtremeValue(0, 1)")


def text_before(text, block):
    """A stage text cut before the header of the block `block`: its
    declarations and the blocks written before that block."""
    return text[: text.index(f"[id={block}")]


def law_of(stage, shock):
    """The law of the shock `shock` as the record of its declaration holds
    it."""
    record = next(
        held.record
        for held in stage.definitions.values()
        if held.kind == "distribution" and shock in held.record.equations[0].subjects
    )
    return record.equations[0].law


def numeric_value(term, point=None):
    """The number, as an `mpmath` number, of an arithmetic term of a measure,
    its one bound variable at `point`."""
    if isinstance(term, Number):
        return mpmath.mpf(term.value)
    if isinstance(term, Neg):
        return -numeric_value(term.operand, point)
    if isinstance(term, Call):
        if str(term.fun) != "external:exp":
            raise ValueError(f"no number for the call {term}")
        (argument,) = term.args
        return mpmath.exp(numeric_value(argument, point))
    if isinstance(term, Sym):
        name = str(term.symbol.name)
        if name in ("inf", "∞"):
            return mpmath.inf
        if name == "external:pi":
            return mpmath.pi
        if point is None:
            raise LookupError(name)
        return mpmath.mpf(point)
    if isinstance(term, Pow):
        return numeric_value(term.base, point) ** numeric_value(term.exponent, point)
    left, right = numeric_value(term.left, point), numeric_value(term.right, point)
    return {
        Add: lambda: left + right,
        Sub: lambda: left - right,
        Mul: lambda: left * right,
        Div: lambda: left / right,
    }[type(term)]()


def comparisons_of(condition):
    """The comparisons and memberships of a region's condition, a tuple of
    conditions or a conjunction."""
    if isinstance(condition, tuple):
        return [part for item in condition for part in comparisons_of(item)]
    if isinstance(condition, And):
        return comparisons_of(condition.left) + comparisons_of(condition.right)
    return [condition]


def region(comprehension):
    """The endpoints, in increasing order, and the image of a region
    `{z ∈ ℝ | image ∈ B ∧ l ≤ image ∧ image ≤ u}`."""
    bounds, images = [], []
    for part in comparisons_of(comprehension.conds):
        sides = (part.subject,) if isinstance(part, Member) else (part.left, part.right)
        for side in sides:
            try:
                bounds.append(numeric_value(side))
            except LookupError:
                images.append(side)
    return tuple(sorted(bounds)), images[0]


def location_and_scale(image):
    """The location m and the scale s of an affine image m + s·z."""
    location = numeric_value(image, 0)
    return location, numeric_value(image, 1) - location


def density_and_image(integral):
    """The density of an integral of a measure as a function of its bound
    variable z, and the location m and the scale s of its image m + s·z."""
    _, image = region(integral.binding[1])
    location, scale = location_and_scale(image)
    return (lambda z: numeric_value(integral.body, z)), location, scale


def measure_of(text, origin=DEFAULT_ORIGIN):
    """The measure, the second object, that the declaration of y in the stage
    text `text` denotes."""
    return stage_from_text(text, origin).definitions[Y_IDENTITY].math.denoted[1].expression


def agree(computed, expected):
    """Whether two numbers agree to a relative error of 10⁻⁹."""
    return math.isclose(float(computed), float(expected), rel_tol=1e-9)


def flat(expression):
    """The printed form of an expression on one line."""
    return " ".join(format_expression(expression).split())


def definition_lists(value):
    """The `definitions` list of every record that an encoded value holds,
    each as the pairs of its entries' symbols and identities."""
    found = []
    if isinstance(value, dict):
        fields = value.get("fields")
        if isinstance(fields, dict) and isinstance(fields.get("definitions"), list):
            found.append(
                [
                    (entry["fields"]["symbol"], entry["fields"]["identity"])
                    for entry in fields["definitions"]
                ]
            )
        for item in value.values():
            found += definition_lists(item)
    elif isinstance(value, list):
        for item in value:
            found += definition_lists(item)
    return found


@pytest.fixture(scope="module")
def truncated_psi_text(buffer_stock_file_text):
    """The buffer-stock stage text with `ψ ~ TRUNCATED_PSI`."""
    return text_with_psi_law(buffer_stock_file_text, TRUNCATED_PSI_LAW)


@pytest.fixture(scope="module")
def truncated_psi_text_without_the_feasible_set(truncated_psi_text):
    """`truncated_psi_text` without the definition of the feasible set, so that
    the text cut after its first block is a stage."""
    return changed(truncated_psi_text, (BUFFER_STOCK_FEASIBLE_SET_LINE, ""))


@pytest.fixture(scope="module")
def truncated_psi_stage(truncated_psi_text):
    """The stage of `truncated_psi_text`, which the tests read and do not
    calibrate."""
    return stage_from_text(truncated_psi_text, "buffer_stock.bl")


@pytest.fixture(scope="module")
def calibrated_truncated_psi_stage(truncated_psi_text):
    """The stage of `truncated_psi_text` calibrated by
    `BUFFER_STOCK_CALIBRATION_AT_R_1_04`."""
    stage = stage_from_text(truncated_psi_text, "buffer_stock.bl")
    return stage.bind(BUFFER_STOCK_CALIBRATION_AT_R_1_04)


@pytest.fixture(scope="module")
def truncated_mixture_stage(buffer_stock_file_text):
    """The buffer-stock stage whose ψ is drawn from a mixture of a point mass
    at 1 and the truncated lognormal law `TRUNCATED_PSI_LAW`."""
    mixture = f"Mixture((p_zero, 1), (1 - p_zero, {TRUNCATED_PSI_LAW}))"
    return stage_from_text(text_with_psi_law(buffer_stock_file_text, mixture), "buffer_stock.bl")


@pytest.fixture(scope="module")
def truncated_normal_text():
    """The two-node stage text with
    `y ~ TruncatedNormal(μ_y, σ_y, l_y, u_y)`."""
    return two_nodes_text_with_law_of_y(
        "TruncatedNormal(μ_y, σ_y, l_y, u_y)", "μ_y : ℝ\nσ_y : ℝ₊₊\nl_y : ℝ\nu_y : ℝ\n"
    )


@pytest.fixture(scope="module")
def extreme_value_text():
    """The two-node stage text with `y ~ TypeIExtremeValue(μ_y, s_y)`."""
    return two_nodes_text_with_law_of_y("TypeIExtremeValue(μ_y, s_y)", "μ_y : ℝ\ns_y : ℝ₊₊\n")


@pytest.fixture(scope="module")
def uniform_stage(uniform_text):
    """The stage of `uniform_text`, calibrated at a_y = 0 and b_y = 1."""
    calibration = {**TWO_NODES_CALIBRATION, "a_y": 0.0, "b_y": 1.0}
    return stage_from_text(uniform_text).bind(calibration)


@pytest.fixture(scope="module")
def truncated_normal_stage(truncated_normal_text):
    """The stage of `truncated_normal_text`, calibrated at the standard normal
    law truncated to [−1, 2]."""
    calibration = {**TWO_NODES_CALIBRATION, "μ_y": 0.0, "σ_y": 1.0, "l_y": -1.0, "u_y": 2.0}
    return stage_from_text(truncated_normal_text).bind(calibration)


@pytest.fixture(scope="module")
def extreme_value_stage(extreme_value_text):
    """The stage of `extreme_value_text`, calibrated at the location 0 and the
    scale 1."""
    calibration = {**TWO_NODES_CALIBRATION, "μ_y": 0.0, "s_y": 1.0}
    return stage_from_text(extreme_value_text).bind(calibration)


@pytest.fixture(scope="module")
def unadmitted_family_after_decision_stage():
    """The stage `UNADMITTED_FAMILY_AFTER_DECISION`, whose shock ε is drawn
    from the family `Weird`, outside the table of families."""
    return stage_from_text(UNADMITTED_FAMILY_AFTER_DECISION, "no_law.bl")


@pytest.fixture(scope="module")
def calibrated_truncated_chain():
    """The stage of `TRUNCATED_CHAIN_TEXT`, calibrated at J = 1."""
    stage = stage_from_text(TRUNCATED_CHAIN_TEXT)
    return stage.bind(CHAIN_CALIBRATION_J1)


@pytest.fixture(scope="module")
def truncated_chain():
    """The stage of `TRUNCATED_CHAIN_TEXT`."""
    return stage_from_text(TRUNCATED_CHAIN_TEXT)


@pytest.fixture(scope="module")
def lognormal_chain():
    """The chain stage with ε ~ LogNormal(0, 1) on I_J."""
    return stage_from_text(chain_text_with_law_of_epsilon("LogNormal(0, 1)"), "chain.bl")


@pytest.fixture(scope="module")
def joint_normal_chain():
    """The chain stage as written, with the joint normal law of ε on I_J."""
    return stage_from_text(CHAIN_TEXT, "chain.bl")


@pytest.fixture(scope="module")
def hafiscal():
    """The stage `HAFiscal`, a copy of a stage file kept with the tests, whose
    employment state z is drawn from a `Categorical` distribution."""
    path = f"{COPIED_FILES_FOLDER}/HAFiscal/HAFiscal.bl"
    return stage_from_text((ROOT / path).read_text(encoding="utf-8"), path)


@pytest.fixture(scope="module")
def truncated_lognormal_measures():
    """The measure that `y ~ TruncatedLogNormal(...)` of the two-node stage
    denotes for each truncation of `TRUNCATED_LOGNORMAL_ARGUMENTS`, by id."""
    return {
        truncation_id: measure_of(two_nodes_text_with_law_of_y(f"TruncatedLogNormal({written})"))
        for truncation_id, (written, _) in TRUNCATED_LOGNORMAL_ARGUMENTS.items()
    }


@pytest.fixture(scope="module")
def truncated_normal_measures():
    """The measure that `y ~ TruncatedNormal(...)` of the two-node stage
    denotes for each truncation of `TRUNCATED_NORMAL_ARGUMENTS`, by id."""
    return {
        truncation_id: measure_of(two_nodes_text_with_law_of_y(f"TruncatedNormal({written})"))
        for truncation_id, (written, _) in TRUNCATED_NORMAL_ARGUMENTS.items()
    }


@pytest.fixture(scope="module")
def uniform_measure():
    """The measure that `y ~ Uniform(0, 2)` of the two-node stage denotes."""
    return measure_of(two_nodes_text_with_law_of_y("Uniform(0, 2)"))


@pytest.fixture(scope="module")
def extreme_value_measure():
    """The measure that `y ~ TypeIExtremeValue(1.5, 2)` of the two-node stage
    denotes."""
    return measure_of(two_nodes_text_with_law_of_y("TypeIExtremeValue(1.5, 2)"))


@pytest.mark.parametrize(
    "stage, written",
    [
        pytest.param(
            "truncated_psi_stage",
            "TruncatedLogNormal(-σ_ψ^2/2, σ_ψ, 0.5, 2)",
            id="truncated-lognormal",
        ),
        pytest.param(
            "truncated_mixture_stage",
            "Mixture((p_zero, 1), (1 - p_zero, TruncatedLogNormal(-σ_ψ^2/2, σ_ψ, 0.5, 2)))",
            id="mixture-with-a-truncated-component",
        ),
    ],
)
def test_the_record_of_a_declaration_holds_the_distribution_as_written(request, stage, written):
    # `to_source` prints the distribution without the parentheses of the
    # location as written
    assert to_source(law_of(request.getfixturevalue(stage), "ψ")) == written


# the stages by their fixtures, each with the refusal that the listing of its
# forward builders graph raises, or none
FORWARD_GRAPHS = [
    pytest.param("truncated_psi_stage", nullcontext(), id="truncated-lognormal"),
    pytest.param(
        "calibrated_truncated_psi_stage", nullcontext(), id="truncated-lognormal-calibrated"
    ),
    pytest.param(
        "truncated_mixture_stage", nullcontext(), id="mixture-with-a-truncated-component"
    ),
    pytest.param(
        "buffer_stock", nullcontext(), id="lognormal-and-mixture-of-the-buffer-stock-file"
    ),
    pytest.param("uniform_stage", nullcontext(), id="uniform-calibrated"),
    pytest.param("truncated_normal_stage", nullcontext(), id="truncated-normal-calibrated"),
    pytest.param("extreme_value_stage", nullcontext(), id="extreme-value-calibrated"),
    pytest.param(
        "calibrated_truncated_chain", nullcontext(), id="indexed-truncated-lognormal-calibrated"
    ),
    # the printed refusal lists the admitted families and ends with its rule
    pytest.param(
        "unadmitted_family_after_decision_stage",
        pytest.raises(
            NotConstructed,
            match=re.escape(f"the families {', '.join(FAMILIES)}") + r".*; rule not-constructed\)",
        ),
        id="a-family-outside-the-table",
    ),
]


@pytest.mark.parametrize("stage, refusal", FORWARD_GRAPHS)
def test_the_forward_builders_graph_is_constructed_only_for_a_law_of_the_table_of_families(
    request, stage, refusal
):
    stage = request.getfixturevalue(stage)
    with refusal:
        assert list(stage.builder.fwd.list()) == ["arvl_to_dcsn", "dcsn_to_cntn"]


@pytest.mark.parametrize(
    "stage",
    [
        pytest.param("truncated_psi_stage", id="truncated-lognormal"),
        pytest.param("uniform_stage", id="uniform-calibrated"),
        pytest.param("truncated_normal_stage", id="truncated-normal-calibrated"),
        pytest.param("extreme_value_stage", id="extreme-value-calibrated"),
        pytest.param("truncated_mixture_stage", id="mixture-with-a-truncated-component"),
        pytest.param("unadmitted_family_after_decision_stage", id="a-family-outside-the-table"),
    ],
)
def test_the_backward_builders_graph_is_constructed_whatever_the_family_of_the_law(request, stage):
    assert "cntn_to_dcsn" in str(request.getfixturevalue(stage).builder.bwd.list())


# the scalar declarations by their stage fixtures: the identity of the
# declaration, the symbol of its law, the law as printed, its type, the
# symbol of its measure, and the kind of the measure's body, a quotient of
# two integrals for a truncation and one integral otherwise
SCALAR_DENOTATIONS = [
    pytest.param(
        "truncated_psi_stage",
        PSI_IDENTITY,
        "ψ",
        "TruncatedLogNormal(−σ_ψ²/2, σ_ψ, 0.5, 2)",
        "probability measure on ℝ₊₊",
        "P_ψ",
        Div,
        id="truncated-lognormal",
    ),
    pytest.param(
        "buffer_stock",
        PSI_IDENTITY,
        "ψ",
        "LogNormal(−σ_ψ²/2, σ_ψ)",
        "probability measure on ℝ₊₊",
        "P_ψ",
        Integral,
        id="lognormal",
    ),
    pytest.param(
        "uniform_stage",
        Y_IDENTITY,
        "y",
        "Uniform(a_y, b_y)",
        "probability measure on ℝ",
        "P_y",
        Integral,
        id="uniform",
    ),
    pytest.param(
        "truncated_normal_stage",
        Y_IDENTITY,
        "y",
        "TruncatedNormal(μ_y, σ_y, l_y, u_y)",
        "probability measure on ℝ",
        "P_y",
        Div,
        id="truncated-normal",
    ),
    pytest.param(
        "extreme_value_stage",
        Y_IDENTITY,
        "y",
        "TypeIExtremeValue(μ_y, s_y)",
        "probability measure on ℝ",
        "P_y",
        Integral,
        id="extreme-value",
    ),
    pytest.param(
        "two_nodes_stage",
        Y_IDENTITY,
        "y",
        "N(0, 1)",
        "probability measure on ℝ",
        "P_y",
        Integral,
        id="normal",
    ),
]


@pytest.mark.parametrize(
    "stage, identity, symbol, law, law_type, measure_symbol, body_kind", SCALAR_DENOTATIONS
)
def test_a_scalar_declaration_denotes_two_objects_the_law_as_written_and_its_measure(
    request, stage, identity, symbol, law, law_type, measure_symbol, body_kind
):
    first, second = request.getfixturevalue(stage).definitions[identity].math.denoted
    assert (first.symbol, format_expression(first.expression, width=None)) == (symbol, law)
    assert str(first.mathematical_type) == law_type
    assert (second.symbol, second.mathematical_type, second.identity) == (
        measure_symbol,
        first.mathematical_type,
        first.identity,
    )
    assert isinstance(second.expression, Measure)
    assert isinstance(second.expression.body, body_kind)


@pytest.mark.parametrize(
    "stage, identity, phrases",
    [
        pytest.param(
            "truncated_psi_stage",
            PSI_IDENTITY,
            (
                "measure on (0, ∞)",
                "Lebesgue",
                "0.5 ≤ exp(−σ_ψ²/2 + σ_ψ · z)",
                "exp(−σ_ψ²/2 + σ_ψ · z) ≤ 2",
                "∈ B",
            ),
            id="truncated-lognormal",
        ),
        pytest.param(
            "uniform_stage",
            Y_IDENTITY,
            ("Lebesgue", "1/(b_y − a_y)", "a_y", "b_y"),
            id="uniform",
        ),
        pytest.param(
            "truncated_normal_stage",
            Y_IDENTITY,
            ("Lebesgue", "μ_y + σ_y · z", "μ_y", "σ_y", "l_y", "u_y"),
            id="truncated-normal",
        ),
        pytest.param(
            "extreme_value_stage",
            Y_IDENTITY,
            ("Lebesgue", "exp(−z − exp(−z))", "μ_y", "s_y"),
            id="extreme-value",
        ),
        pytest.param("two_nodes_stage", Y_IDENTITY, ("0 + 1^(1/2) · z ∈ B",), id="normal"),
    ],
)
def test_the_measure_of_a_scalar_declaration_prints_its_definition_at_the_written_arguments(
    request, stage, identity, phrases
):
    denoted = request.getfixturevalue(stage).definitions[identity].math.denoted
    printed = flat(denoted[1].expression)
    assert [phrase for phrase in phrases if phrase not in printed] == [], printed


@pytest.mark.parametrize(
    "text, origin, cut, identity",
    [
        # the block arvl_to_dcsn of the buffer-stock stage reads ψ
        pytest.param(
            "truncated_psi_text_without_the_feasible_set",
            "buffer_stock.bl",
            "dcsn_to_cntn",
            PSI_IDENTITY,
            id="truncated-lognormal",
        ),
        # the block dcsn_to_cntn of the two-node stage reads y
        pytest.param("uniform_text", DEFAULT_ORIGIN, "cntn_to_dcsn", Y_IDENTITY, id="uniform"),
        pytest.param(
            "truncated_normal_text",
            DEFAULT_ORIGIN,
            "cntn_to_dcsn",
            Y_IDENTITY,
            id="truncated-normal",
        ),
        pytest.param(
            "extreme_value_text",
            DEFAULT_ORIGIN,
            "cntn_to_dcsn",
            Y_IDENTITY,
            id="extreme-value",
        ),
    ],
)
def test_the_encoding_writes_the_two_objects_of_a_scalar_declaration_as_apply_and_measure(
    request, text, origin, cut, identity
):
    alone = stage_from_text(text_before(request.getfixturevalue(text), cut), origin)
    encoding = validate_encoding(json.loads(json.dumps(alone.encoding())))
    stored = [entry["identity"] for entry in encoding["definitions"]]
    card = encoding["derived"]["definitions"][stored.index(identity)]
    denoted = [item["fields"]["expression"]["node"] for item in card["value"]["fields"]["denoted"]]
    assert denoted == ["semantic.Apply", "semantic.Measure"]


@pytest.mark.parametrize(
    "stage, identity, symbol, law_type, law",
    [
        pytest.param(
            "buffer_stock",
            "buffer_stock:distribution:ξ",
            "ξ",
            "probability measure on ℝ₊",
            "Mixture((p_zero, 0), (1 − p_zero, LogNormal(μ_ξ, σ_ξ)))",
            id="mixture",
        ),
        pytest.param(
            "truncated_mixture_stage",
            PSI_IDENTITY,
            "ψ",
            "probability measure on ℝ₊₊",
            "Mixture((p_zero, 1), (1 − p_zero, TruncatedLogNormal(−σ_ψ²/2, σ_ψ, 0.5, 2)))",
            id="mixture-with-a-truncated-component",
        ),
        # the vector and matrix parameters of a joint law are held as written
        pytest.param(
            "port",
            "port:distribution:Ψ_θ",
            "(Ψ, θ)",
            "probability measure on ℝ₊₊ × ℝ₊₊",
            "LogNormal((μ_Ψ, μ_θ), ((σ_Ψ², ρ_ζ · σ_Ψ · σ_θ), (ρ_ζ · σ_Ψ · σ_θ, σ_θ²)))",
            id="joint-lognormal-of-a-tuple-subject",
        ),
        pytest.param(
            "joint_normal_chain",
            EPSILON_IDENTITY,
            "ε",
            "probability measure on I_J → ℝ",
            "N(μ_ε, Σ_ε)",
            id="joint-normal-on-an-index-set",
        ),
        pytest.param(
            "tuple_argument_chain",
            EPSILON_IDENTITY,
            "ε",
            "probability measure on I_J → ℝ",
            "LogNormal((0, 1), 1)",
            id="tuple-argument-on-an-index-set",
        ),
    ],
)
def test_a_declaration_that_is_no_scalar_law_of_a_defined_family_denotes_its_law_alone(
    request, stage, identity, symbol, law_type, law
):
    (denoted,) = request.getfixturevalue(stage).definitions[identity].math.denoted
    assert isinstance(denoted.expression, Apply)
    assert (denoted.symbol, str(denoted.mathematical_type)) == (symbol, law_type)
    assert format_expression(denoted.expression, width=None) == law


# the text of each scalar law of the two-node stage by its fixture, the law,
# and the position of its declaration among the items of the parsed file:
# `@stage`, β, R, y : ℝ and the parameter declarations stand before it
SCALAR_LAW_DECLARATIONS = [
    pytest.param("uniform_text", "Uniform(a_y, b_y)", 4 + 2, id="uniform"),
    pytest.param(
        "truncated_normal_text",
        "TruncatedNormal(μ_y, σ_y, l_y, u_y)",
        4 + 4,
        id="truncated-normal",
    ),
    pytest.param("extreme_value_text", "TypeIExtremeValue(μ_y, s_y)", 4 + 2, id="extreme-value"),
]


@pytest.mark.parametrize("text, law, position", SCALAR_LAW_DECLARATIONS)
def test_a_scalar_declaration_prints_to_source_as_written(request, text, law, position):
    # the `core` of a parsed statement is the statement without the
    # annotation `:: [...]` that its line may carry
    term = parse_with_spans(request.getfixturevalue(text), DEFAULT_ORIGIN).term
    assert to_source(term.items[position].core) == f"y ~ {law}"


@pytest.mark.parametrize(
    "text, position",
    [
        # `@stage`, β, R, y : ℝ and the parameter declarations stand before
        # the declaration of y
        pytest.param("uniform_text", 4 + 2, id="uniform"),
        pytest.param("truncated_normal_text", 4 + 4, id="truncated-normal"),
        pytest.param("extreme_value_text", 4 + 2, id="extreme-value"),
    ],
)
def test_the_source_of_a_scalar_declaration_parses_to_an_equal_core(request, text, position):
    declaration = parse_with_spans(request.getfixturevalue(text), DEFAULT_ORIGIN).term.items[
        position
    ]
    printed = to_source(declaration.core)
    reparsed = parse_with_spans("@stage: x\n" + printed + "\n").term.items[1]
    assert to_json(reparsed.core) == to_json(declaration.core)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("uniform_text", id="uniform"),
        pytest.param("truncated_normal_text", id="truncated-normal"),
        pytest.param("extreme_value_text", id="extreme-value"),
    ],
)
def test_the_parsed_file_of_a_scalar_law_reads_back_from_its_json_form_unchanged(request, text):
    term = parse_with_spans(request.getfixturevalue(text), DEFAULT_ORIGIN).term
    assert from_json(json.loads(json.dumps(to_json(term)))) == term


@pytest.mark.parametrize(
    "stage",
    [
        pytest.param("uniform_stage", id="uniform"),
        pytest.param("truncated_normal_stage", id="truncated-normal"),
        pytest.param("extreme_value_stage", id="extreme-value"),
    ],
)
def test_a_period_of_two_occurrences_of_a_stage_with_a_scalar_law_certifies_its_route(
    request, stage
):
    stage = request.getfixturevalue(stage)
    period = {"stages": {"S": stage, "T": stage}, "connectors": [{"S.a": "T.k"}]}
    report = connection_report(elaborate_trellis({"periods": [period], "inter_connectors": []}))
    (route,) = report.selection.routes
    assert route.status == "certified", route.obligations
    assert [diagnostic.rule for diagnostic in report.selection.diagnostics] == []


@pytest.mark.parametrize("truncation_id", TRUNCATED_LOGNORMAL_ARGUMENTS)
def test_the_measure_of_a_truncated_lognormal_holds_its_truncation_interval_and_its_image(
    truncated_lognormal_measures, truncation_id
):
    _, (mu, sigma, low, high) = TRUNCATED_LOGNORMAL_ARGUMENTS[truncation_id]
    measure = truncated_lognormal_measures[truncation_id]
    assert isinstance(measure, Measure) and isinstance(measure.body, Div)
    numerator, denominator = measure.body.left, measure.body.right
    assert isinstance(numerator, Integral) and isinstance(denominator, Integral)
    assert format_expression(denominator.measure) == "Lebesgue"
    (left, right), image = region(denominator.binding[1])
    assert (float(left), float(right)) == (low, high)
    assert region(numerator.binding[1])[0] == (left, right)
    assert "∈ B" in flat(numerator.binding[1]) and "∈ B" not in flat(denominator.binding[1])
    # the image is exp(μ + σ·z): its logarithm at z = 0 is μ, and at z = 1 is
    # μ + σ
    location = mpmath.log(numeric_value(image, 0))
    scale = mpmath.log(numeric_value(image, 1)) - location
    assert agree(location, mu) and agree(scale, sigma)


@pytest.mark.parametrize(
    "truncation_id, expected",
    [
        pytest.param(
            "two-sided",
            ((math.log(0.5) - 0.1) / 0.5, (math.log(2) - 0.1) / 0.5),
            id="two-sided",
        ),
        pytest.param("the-whole-half-line", (-math.inf, math.inf), id="the-whole-half-line"),
        pytest.param("one-sided", ((math.log(1) - 0.2) / 0.3, math.inf), id="one-sided"),
        pytest.param("far-tail", (9, 10), id="far-tail"),
    ],
)
def test_the_standardized_window_of_a_truncated_lognormal_is_the_standardized_log_of_its_endpoints(
    truncation_id, expected
):
    _, (mu, sigma, low, high) = TRUNCATED_LOGNORMAL_ARGUMENTS[truncation_id]
    assert truncation.standardized_window(mu, sigma, low, high) == pytest.approx(expected)


@pytest.mark.parametrize(
    "lower, upper",
    [
        # the windows of the truncations of the lognormal law of y,
        # ((ln l − μ)/σ, (ln u − μ)/σ)
        pytest.param(
            (math.log(0.5) - 0.1) / 0.5,
            (math.log(2) - 0.1) / 0.5,
            id="lognormal-two-sided",
        ),
        pytest.param((math.log(1) - 0.2) / 0.3, math.inf, id="lognormal-one-sided"),
        pytest.param(-math.inf, math.inf, id="the-whole-line"),
        pytest.param(9, 10, id="far-tail"),
        # the windows of the truncations of the normal law of y,
        # ((l − μ)/σ, (u − μ)/σ)
        pytest.param(-1, 1, id="normal-symmetric"),
        pytest.param(0, math.inf, id="normal-one-sided"),
        # (1 − 2)/0.5 and (4 − 2)/0.5
        pytest.param(-2, 4, id="normal-nonstandard"),
        # a window below the mean, whose upper endpoint is negative
        pytest.param(-2, -1, id="below-the-mean"),
    ],
)
def test_truncation_mass_is_the_standard_normal_probability_of_a_window(lower, upper):
    mass = truncation.mass(lower, upper)
    with mpmath.workdps(40):
        exact = mpmath.ncdf(upper) - mpmath.ncdf(lower)
    assert mass > 0
    assert agree(mass, exact), (mass, exact)


def test_truncation_mass_of_the_whole_line_is_exactly_one():
    assert truncation.mass(-math.inf, math.inf) == 1.0


@pytest.mark.parametrize("truncation_id", TRUNCATED_LOGNORMAL_ARGUMENTS)
def test_the_mean_of_a_truncated_lognormal_draw_is_its_closed_form(
    truncated_lognormal_measures, truncation_id
):
    _, (mu, sigma, low, high) = TRUNCATED_LOGNORMAL_ARGUMENTS[truncation_id]
    denominator = truncated_lognormal_measures[truncation_id].body.right
    _, image = region(denominator.binding[1])
    z_low, z_high = truncation.standardized_window(mu, sigma, low, high)
    mass = truncation.mass(z_low, z_high)
    # an infinite endpoint of the window is integrated to 40 in standard units
    lowest = -40 if math.isinf(z_low) else z_low
    highest = 40 if math.isinf(z_high) else z_high
    with mpmath.workdps(40):
        exact = mpmath.ncdf(z_high) - mpmath.ncdf(z_low)
        drawn_mean = (
            mpmath.quad(
                lambda z: numeric_value(image, z) * numeric_value(denominator.body, z),
                [lowest, highest],
            )
            / exact
        )
    closed = (
        math.exp(mu + sigma * sigma / 2) * truncation.mass(z_low - sigma, z_high - sigma) / mass
    )
    assert agree(drawn_mean, closed), (drawn_mean, closed)


def test_the_table_of_definitions_defines_the_truncated_lognormal_with_four_arguments_m_s_l_u():
    definition = primitive_definition(TRUNCATED_LOGNORMAL)
    assert definition is not None
    expression = definition.equations[0]
    assert [name.identity.field for name, _ in expression.bindings] == ["m", "s", "l", "u"]
    printed = flat(expression)
    assert printed.startswith(
        "(m, s, l, u) ↦ measure on (0, ∞) given by B ↦ ∫_{z ∈ {z ∈ ℝ | exp(m + s · z) ∈ B ∧ "
        "l ≤ exp(m + s · z) ∧ exp(m + s · z) ≤ u}} [exp(−z²/2)/(2 · pi)^(1/2)] Lebesgue(dz)"
        "/∫_{z ∈ {z ∈ ℝ | l ≤ exp(m + s · z) ∧ exp(m + s · z) ≤ u}}"
    ), printed


def test_the_measure_of_a_uniform_law_integrates_over_its_interval_against_lebesgue_measure(
    uniform_measure,
):
    assert isinstance(uniform_measure, Measure) and isinstance(uniform_measure.body, Integral)
    uniform_integral = uniform_measure.body
    assert format_expression(uniform_integral.measure) == "Lebesgue"
    (a, b), image = region(uniform_integral.binding[1])
    # the image of z = 1.25 is 1.25
    assert (a, b) == (0, 2) and numeric_value(image, 1.25) == 1.25


def test_the_density_of_a_uniform_law_is_constant_with_mass_one(uniform_measure):
    uniform_integral = uniform_measure.body
    (a, b), _ = region(uniform_integral.binding[1])
    density = numeric_value(uniform_integral.body)
    assert density == 0.5
    assert density * (b - a) == 1


def test_the_mean_of_a_uniform_law_is_the_midpoint_of_its_interval(uniform_measure):
    uniform_integral = uniform_measure.body
    (a, b), _ = region(uniform_integral.binding[1])
    mean = mpmath.quad(lambda x: x * numeric_value(uniform_integral.body, x), [a, b])
    assert agree(mean, (a + b) / 2) and agree(mean, 1)


@pytest.mark.parametrize("truncation_id", TRUNCATED_NORMAL_ARGUMENTS)
def test_the_measure_of_a_truncated_normal_holds_its_truncation_interval_and_its_image(
    truncated_normal_measures, truncation_id
):
    _, (mu, sigma, low, high) = TRUNCATED_NORMAL_ARGUMENTS[truncation_id]
    measure = truncated_normal_measures[truncation_id]
    assert isinstance(measure, Measure) and isinstance(measure.body, Div)
    numerator, denominator = measure.body.left, measure.body.right
    assert isinstance(numerator, Integral) and isinstance(denominator, Integral)
    assert format_expression(denominator.measure) == "Lebesgue"
    (left, right), image = region(denominator.binding[1])
    assert (left, right) == (low, high) and region(numerator.binding[1])[0] == (low, high)
    assert "∈ B" in flat(numerator.binding[1]) and "∈ B" not in flat(denominator.binding[1])
    assert location_and_scale(image) == (mu, sigma)


@pytest.mark.parametrize("truncation_id", TRUNCATED_NORMAL_ARGUMENTS)
def test_a_truncated_normal_density_integrates_to_the_mass_of_its_window(
    truncated_normal_measures, truncation_id
):
    denominator = truncated_normal_measures[truncation_id].body.right
    (left, right), image = region(denominator.binding[1])
    location, scale = location_and_scale(image)
    lower, upper = (left - location) / scale, (right - location) / scale
    with mpmath.workdps(40):
        exact = mpmath.ncdf(upper) - mpmath.ncdf(lower)
        integrated = mpmath.quad(lambda z: numeric_value(denominator.body, z), [lower, upper])
    assert agree(integrated, exact), integrated


def test_the_measure_of_an_extreme_value_law_integrates_its_density_at_an_affine_image(
    extreme_value_measure,
):
    assert isinstance(extreme_value_measure, Measure)
    extreme_value_integral = extreme_value_measure.body
    assert isinstance(extreme_value_integral, Integral)
    assert format_expression(extreme_value_integral.measure) == "Lebesgue"
    assert flat(extreme_value_integral.body) == "exp(−z − exp(−z))"
    assert "1.5 + 2 · z ∈ B" in flat(extreme_value_integral.binding[1])
    _, image = region(extreme_value_integral.binding[1])
    assert location_and_scale(image) == (1.5, 2)


def test_the_extreme_value_density_is_higher_at_z_equal_to_3_than_at_z_equal_to_minus_3(
    extreme_value_measure,
):
    density, _, _ = density_and_image(extreme_value_measure.body)
    assert density(3) > density(-3)


def test_the_extreme_value_density_integrates_to_one(extreme_value_measure):
    density, _, _ = density_and_image(extreme_value_measure.body)
    assert agree(mpmath.quad(density, [EXTREME_VALUE_LOW, 0, EXTREME_VALUE_HIGH]), 1)


@pytest.mark.parametrize(
    "x", [pytest.param(1.5, id="at-the-location"), pytest.param(4, id="at-four")]
)
def test_the_extreme_value_density_integrates_to_its_cumulative_distribution(
    extreme_value_measure, x
):
    density, location, scale = density_and_image(extreme_value_measure.body)
    # x is the image of z = (x − location)/scale
    below_x = mpmath.quad(density, [EXTREME_VALUE_LOW, (x - location) / scale])
    assert agree(below_x, mpmath.exp(-mpmath.exp(-(x - 1.5) / 2)))


def test_the_mean_of_an_extreme_value_law_is_its_location_plus_euler_constant_times_scale(
    extreme_value_measure,
):
    density, location, scale = density_and_image(extreme_value_measure.body)
    mean = location + scale * mpmath.quad(
        lambda z: z * density(z), [EXTREME_VALUE_LOW, 0, EXTREME_VALUE_HIGH]
    )
    assert agree(mean, 1.5 + 2 * mpmath.euler) and mean > location


@pytest.mark.parametrize(
    "stage, shock, law",
    [
        pytest.param(
            "cons_savings_iid",
            "y",
            "y ~ Mixture((p_zero, 0), (1 − p_zero, LogNormal(μ_y, σ_y)))",
            id="mixture",
        ),
        pytest.param("buffer_stock", "ξ", "Mixture", id="mixture-with-a-derived-parameter"),
        pytest.param(
            "truncated_mixture_stage",
            "ψ",
            "TruncatedLogNormal",
            id="mixture-with-a-truncated-component",
        ),
        pytest.param("hafiscal", "z", "Categorical", id="categorical"),
        pytest.param("cons_portfolio", "Adjust", "Bernoulli", id="bernoulli"),
    ],
)
def test_a_mixture_categorical_or_bernoulli_shock_is_drawn_by_one_shock_draw(
    request, stage, shock, law
):
    stage = request.getfixturevalue(stage)
    extensions = [
        box.name
        for box in operators_of(stage, "forward")
        if box_identity(box).kind == "ShockDraw" and box_identity(box).subjects == (shock,)
    ]
    assert extensions == [f"arvl_to_dcsn:ShockDraw:{shock}"]
    assert law in kernel_of(stage, extensions[0]).math


@pytest.mark.parametrize(
    "stage, law, product",
    [
        pytest.param(
            "truncated_chain",
            "TruncatedLogNormal(0, 1, 0.5, 2)",
            "⊗_{i ∈ I_J} TruncatedLogNormal(0, 1, 0.5, 2)",
            id="truncated-lognormal",
        ),
        pytest.param(
            "extreme_value_chain",
            "TypeIExtremeValue(0, 1)",
            "⊗_{i ∈ I_J} TypeIExtremeValue(0, 1)",
            id="extreme-value",
        ),
        pytest.param(
            "lognormal_chain",
            "LogNormal(0, 1)",
            "⊗_{i ∈ I_J} LogNormal(0, 1)",
            id="lognormal",
        ),
    ],
)
def test_an_indexed_shock_with_a_scalar_law_denotes_the_product_of_the_law_over_its_index(
    request, stage, law, product
):
    first, _ = request.getfixturevalue(stage).definitions[EPSILON_IDENTITY].math.denoted
    assert isinstance(first.expression, ProductMeasure)
    assert format_expression(first.expression.binding[1]) == "I_J"
    assert format_expression(first.expression.body) == law
    assert flat(first.expression) == product


@pytest.mark.parametrize(
    "stage, body_kind, phrase",
    [
        pytest.param("truncated_chain", Div, "0.5 ≤ exp(0 + 1 · z)", id="truncated-lognormal"),
        pytest.param("extreme_value_chain", Integral, "[exp(−z − exp(−z))]", id="extreme-value"),
        pytest.param("lognormal_chain", Integral, "exp(0 + 1 · z) ∈ B", id="lognormal"),
    ],
)
def test_the_measure_of_an_indexed_shock_is_the_product_of_the_scalar_measure(
    request, stage, body_kind, phrase
):
    first, second = request.getfixturevalue(stage).definitions[EPSILON_IDENTITY].math.denoted
    assert isinstance(second.expression, ProductMeasure)
    assert second.expression.binding == first.expression.binding
    scalar_measure = second.expression.body
    assert isinstance(scalar_measure, Measure) and isinstance(scalar_measure.body, body_kind)
    assert phrase in flat(second.expression)


def test_an_indexed_shock_with_a_parent_denotes_a_product_law_given_the_parent(parent_chain):
    first, _ = parent_chain.definitions[EPSILON_IDENTITY].math.denoted
    assert first.symbol == "P_{ε|η}"
    assert isinstance(first.expression, Lambda)
    assert isinstance(first.expression.body, ProductMeasure)
    assert format_expression(first.expression.body.body) == "TypeIExtremeValue(η, 1)"


def test_the_measure_of_an_indexed_shock_with_a_parent_is_a_product_given_the_parent(
    parent_chain,
):
    _, second = parent_chain.definitions[EPSILON_IDENTITY].math.denoted
    assert isinstance(second.expression, Lambda)
    assert isinstance(second.expression.body, ProductMeasure)


@pytest.mark.parametrize(
    "calibrations",
    [
        pytest.param((CHAIN_CALIBRATION_J1,), id="J-is-1"),
        pytest.param((CHAIN_CALIBRATION_J2,), id="J-is-2"),
        pytest.param((CHAIN_CALIBRATION_J1, CHAIN_CALIBRATION_J2), id="J-is-2-after-J-is-1"),
    ],
)
def test_the_chain_stage_holds_the_value_of_J_that_its_last_calibration_gives(
    calibrations,
):
    stage = stage_from_text(EXTREME_VALUE_CHAIN_TEXT, "chain.bl")
    for calibration in calibrations:
        stage = calibrate(stage, calibration)
    assert stage.par["J"].value == calibrations[-1]["J"]


def test_the_encoding_of_an_indexed_shock_writes_its_product_measure():
    stage = stage_from_text(EXTREME_VALUE_CHAIN_TEXT, "chain.bl")
    # the second calibration replaces the first
    stage = calibrate(calibrate(stage, CHAIN_CALIBRATION_J1), CHAIN_CALIBRATION_J2)
    encoding = validate_encoding(json.loads(json.dumps(stage.encoding())))
    assert '"semantic.ProductMeasure"' in json.dumps(encoding)


def test_the_product_density_gives_a_rectangle_the_product_of_the_probabilities_of_its_sides(
    extreme_value_chain,
):
    _, second = extreme_value_chain.definitions[EPSILON_IDENTITY].math.denoted
    density, location, scale = density_and_image(second.expression.body.body)

    def side(low, high):
        return mpmath.quad(density, [(low - location) / scale, (high - location) / scale])

    def cumulative(x):
        return mpmath.exp(-mpmath.exp(-x))

    rectangle = side(-1, 1) * side(0, 2)
    assert agree(rectangle, (cumulative(1) - cumulative(-1)) * (cumulative(2) - cumulative(0)))
    # the two-dimensional integral equals the product of the integrals over
    # the sides for every density, so that this statement checks the
    # quadrature of the test and no change of the package fails it
    joint = mpmath.quad(
        lambda u, w: density(u) * density(w),
        [(-1 - location) / scale, (1 - location) / scale],
        [(0 - location) / scale, (2 - location) / scale],
    )
    assert agree(joint, rectangle)


@pytest.mark.parametrize(
    "text, present, absent",
    [
        pytest.param(
            NORMAL_GIVEN_PARENT,
            ("z′ ∈ ℝ", "z + 1^(1/2) · z′"),
            ("z + 1^(1/2) · z ∈",),
            id="a-parent-z",
        ),
        pytest.param(
            two_nodes_text_with_law_of_y("Uniform(x, x + 1)", "x : ℝ\n"),
            ("{x′ ∈ ℝ | x′ ∈ B ∧ x ≤ x′ ∧ x′ ≤ x + 1}",),
            ("{x ∈ ℝ | x ∈ B",),
            id="a-parameter-x",
        ),
    ],
)
def test_a_bound_variable_of_a_definition_is_primed_where_an_argument_reads_its_name(
    text, present, absent
):
    # the bound variable is primed so that the argument keeps its own meaning
    printed = flat(measure_of(text))
    assert [phrase for phrase in present if phrase not in printed] == [], printed
    assert [phrase for phrase in absent if phrase in printed] == [], printed


def test_the_index_of_a_product_is_primed_where_the_law_reads_a_parameter_of_its_name():
    text = changed(
        chain_text_with_law_of_epsilon("TypeIExtremeValue(i, 1)"),
        ("ε   : I_J", "i   : ℝ\nε   : I_J"),
    )
    product, _ = stage_from_text(text, "chain.bl").definitions[EPSILON_IDENTITY].math.denoted
    assert flat(product.expression) == "⊗_{i′ ∈ I_J} TypeIExtremeValue(i, 1)"


def test_the_card_of_a_declaration_given_a_parent_lists_the_declaration_of_the_parent_alone():
    card = stage_from_text(NORMAL_GIVEN_PARENT).definitions[Y_IDENTITY].math
    assert [str(item.identity) for item in card.definitions] == ["two_nodes:distribution:z"]


# the declaration of the shock ψ in the buffer-stock stage file, and the
# declarations of the two bounds that the lines below read, written before it
PSI_SET_LINE = "ψ : ℝ₊₊\n"
PSI_BOUNDS = "ψ_min : ℝ₊₊\nψ_max : ℝ₊₊\n"


def psi_text(text, law):
    """The buffer-stock stage text `text` with `ψ ~ law` and the parameters
    `ψ_min` and `ψ_max` declared."""
    return text_with_psi_law(text, law, (PSI_SET_LINE, PSI_BOUNDS + PSI_SET_LINE))


@pytest.mark.parametrize(
    "law, refusal",
    [
        pytest.param("2 * N(0, 1)", "writes arithmetic on a distribution", id="arithmetic"),
        pytest.param(
            "log(N(0, 1))", "writes a function of numbers on a distribution", id="log-of-a-law"
        ),
        pytest.param(
            "Truncated(0.5, 0, 1)",
            "writes 0.5 as argument 1 of `Truncated`, a number, where `Truncated` takes a law",
            id="a-number-for-a-law",
        ),
        pytest.param(
            "Truncated(LogNormal(0, 0.1), 0.8)",
            "a call of 2 arguments; `Truncated` takes 3 arguments",
            id="a-wrong-count",
        ),
        pytest.param(
            "LogNormal(N(0, 1), 0.1)",
            "writes N(0, 1) as argument 1 of `LogNormal`, a distribution where a family takes a "
            "number",
            id="a-law-for-a-number",
        ),
        pytest.param(
            "exp(2 * N(0, 1))",
            "writes 2*N(0, 1) as argument 1 of `exp`, arithmetic on a distribution, where `exp` "
            "takes a law",
            id="exp-of-arithmetic-on-a-law",
        ),
        pytest.param(
            "exp(Normal(0, 1), 2)",
            "a call of 2 arguments that holds a distribution; `exp` applied to a law takes one "
            "argument",
            id="exp-of-a-wrong-count",
        ),
        pytest.param("Invariant(σ_ψ, σ_ξ)", None, id="invariant"),
        pytest.param(
            "Mixture((p_zero, 0), (1 - p_zero, LogNormal(μ_ξ, σ_ξ)))", None, id="mixture"
        ),
        pytest.param("Mixture((0.5, ψ_min), (0.5, ψ_max))", None, id="mixture-of-parameters"),
        pytest.param("LogNormal(-(σ_ψ^2)/2, 0)", None, id="lognormal-of-zero-spread"),
    ],
)
def test_a_right_side_outside_the_form_of_a_law_is_refused_and_one_of_today_elaborates(
    buffer_stock_file_text, law, refusal
):
    text = psi_text(buffer_stock_file_text, law)
    if refusal is None:
        stage_from_text(text, "buffer_stock.bl")
        return
    with pytest.raises(ConstructionError, match=re.escape(refusal)) as refused:
        stage_from_text(text, "buffer_stock.bl")
    assert refused.value.rule == "readable-form"


def test_the_two_spellings_of_a_truncated_lognormal_have_one_tree():
    def law_of(text):
        return parse_with_spans(f"ψ ~ {text}\n").term.items[0].core.law

    values = {"σ_ψ": 0.1, "ψ_min": 0.8, "ψ_max": 1.25}
    composed = law_of("Truncated(LogNormal(-(σ_ψ^2)/2, σ_ψ), ψ_min, ψ_max)")
    written = law_of("TruncatedLogNormal(-(σ_ψ^2)/2, σ_ψ, ψ_min, ψ_max)")
    assert (
        law_tree(composed, values)
        == law_tree(written, values)
        == (
            "Truncated",
            ("LogNormal(-σ_ψ^2/2, σ_ψ)", "ψ_min", "ψ_max"),
            (("LogNormal", ("-σ_ψ^2/2", "σ_ψ"), (-(0.1**2) / 2, 0.1)), 0.8, 1.25),
        )
    )


def test_a_family_inside_an_operation_takes_its_arguments_by_name(buffer_stock_file_text):
    def term_of(law):
        return parse_with_spans(psi_text(buffer_stock_file_text, law)).term

    assert term_of("Truncated(LogNormal(μ=0, σ=0.1), 0.8, 1.25)") == term_of(
        "Truncated(LogNormal(0, 0.1), 0.8, 1.25)"
    )
