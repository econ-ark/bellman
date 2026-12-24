"""The set and the measure of a law expression: the set that its form gives,
the measure that the recursion over its operations forms, and the
definition record of a line written with operations."""

import json

import pytest
from stage_builders import stage_from_text
from stage_texts import (
    BUFFER_STOCK_FEASIBLE_SET_LINE,
    LOGNORMAL_PSI_LINE,
    PSI_IDENTITY,
    changed,
    text_with_psi_law,
)

from bellman.display.encoding_checks import validate_encoding
from bellman.stage.defining_expressions import definition_measure, law_expression_set
from bellman.syntax import terms as T
from bellman.typing.typed_expressions import Measure, alpha_equivalent, format_expression

XI_IDENTITY = "buffer_stock:distribution:ξ"
XI_LINE = "ξ ~ Mixture((p_zero, 0), (1 - p_zero, LogNormal(μ_ξ, σ_ξ)))"
PSI_SET_LINE = "ψ : ℝ₊₊\n"
# the parameters that the lines of these tests read and the buffer-stock
# stage file does not declare
PARAMETERS = (
    "ψ_min : ℝ₊₊\nψ_max : ℝ₊₊\nμ_ψ : ℝ\ns_ψ : ℝ₊₊\ns_θ : ℝ₊₊\n"
    "ξ_emp_min : ℝ₊₊\nξ_emp_max : ℝ₊₊\nbot_ψ : ℝ\ntop_ψ : ℝ\n"
    "bot_θ : ℝ\ntop_θ : ℝ\nσ_θ : ℝ₊₊\nξ_scale : ℝ₊₊\n"
)

REAL = T.Named("ℝ")
POSITIVE = T.Interval(
    T.Range(left=T.Open(), lower=T.Number(0), upper=T.Number(float("inf")), right=T.Open())
)

# the two shock distributions of the paper of Carroll (2024) on buffer-stock
# saving and a third distribution of ψ, each with the shock it draws, in the
# composed form, which writes a distribution with the operations of the
# language
PAPER_LINES = (
    ("ψ", "Truncated(LogNormal(μ_ψ, s_ψ), ψ_min, ψ_max)"),
    (
        "ξ",
        "Mixture((p_zero, PointMass(0)), (1 - p_zero, "
        "Truncated(LogNormal(μ_ξ, s_θ), ξ_emp_min, ξ_emp_max)))",
    ),
    ("ψ", "MeanOne(exp(Standardized(Truncated(Normal(0, 1), bot_ψ, top_ψ), 0, σ_ψ)))"),
)


@pytest.fixture(scope="module")
def stage_of(buffer_stock_file_text):
    """The buffer-stock stage with the law `law` of the shock `shock` and the
    parameters `PARAMETERS` declared, one stage for each pair."""
    stages = {}

    def stage(shock, law):
        if (shock, law) not in stages:
            text = changed(buffer_stock_file_text, (PSI_SET_LINE, PARAMETERS + PSI_SET_LINE))
            if shock == "ψ":
                text = text_with_psi_law(text, law)
            else:
                text = changed(text, (XI_LINE, f"ξ ~ {law}"))
            stages[shock, law] = stage_from_text(text, "buffer_stock.bl")
        return stages[shock, law]

    return stage


def record_of(stage, shock):
    """The definition record of the distribution of `shock`."""
    return stage.definitions[PSI_IDENTITY if shock == "ψ" else XI_IDENTITY].record


@pytest.mark.parametrize(
    "shock, law, expected",
    [
        pytest.param(
            "ψ", "Truncated(LogNormal(-(σ_ψ^2)/2, σ_ψ), ψ_min, ψ_max)", POSITIVE, id="truncated"
        ),
        pytest.param(
            "ψ",
            "MeanOne(exp(Standardized(Truncated(Normal(0, 1), -2, 2), 0, σ_ψ)))",
            POSITIVE,
            id="mean-one",
        ),
        pytest.param("ψ", "exp(Normal(0, σ_ψ))", POSITIVE, id="exp"),
        pytest.param("ψ", "Scaled(LogNormal(0, σ_ψ), 2)", POSITIVE, id="scaled"),
        pytest.param("ψ", "Standardized(Normal(0, 1), 1, σ_ψ)", REAL, id="standardized"),
        pytest.param("ψ", "MeanOne(LogNormal(0, σ_ψ))", POSITIVE, id="mean-one-of-a-lognormal"),
        pytest.param(
            "ξ",
            "Mixture((p_zero, PointMass(0)), (1 - p_zero, Scaled(MeanOne(exp(Standardized("
            "Truncated(Normal(0, 1), bot_θ, top_θ), 0, σ_θ))), ξ_scale)))",
            REAL,
            id="mixture-with-operations",
        ),
    ],
)
def test_a_law_expression_has_the_set_that_its_form_gives(stage_of, shock, law, expected):
    written = record_of(stage_of(shock, law), shock).equations[0].law
    assert law_expression_set(written) == expected


@pytest.mark.parametrize(
    "composed, today",
    [
        # the pair of the truncated lognormal is also the measure of the two
        # spellings of that law
        pytest.param(
            "Truncated(LogNormal(μ_ψ, s_ψ), ψ_min, ψ_max)",
            "TruncatedLogNormal(μ_ψ, s_ψ, ψ_min, ψ_max)",
            id="truncated-lognormal",
        ),
        pytest.param(
            "Truncated(Normal(μ_ψ, s_ψ), ψ_min, ψ_max)",
            "TruncatedNormal(μ_ψ, s_ψ, ψ_min, ψ_max)",
            id="truncated-normal",
        ),
        pytest.param("exp(Normal(μ_ψ, s_ψ))", "LogNormal(μ_ψ, s_ψ)", id="exp-of-a-normal"),
    ],
)
def test_a_spelling_of_today_and_its_composed_form_have_one_set_and_one_measure(
    stage_of, composed, today
):
    composed_stage, today_stage = stage_of("ψ", composed), stage_of("ψ", today)
    composed_record, today_record = record_of(composed_stage, "ψ"), record_of(today_stage, "ψ")
    assert law_expression_set(composed_record.equations[0].law) == law_expression_set(
        today_record.equations[0].law
    )
    assert alpha_equivalent(
        definition_measure(composed_stage, composed_record),
        definition_measure(today_stage, today_record),
    )


def test_the_truncated_lognormal_of_the_paper_has_its_measure_on_the_positive_reals(stage_of):
    shock, law = PAPER_LINES[0]
    denoted = stage_of(shock, law).definitions[PSI_IDENTITY].math.denoted
    measure = denoted[1].expression
    assert isinstance(measure, Measure)
    assert measure.domain == POSITIVE


@pytest.mark.parametrize(
    "shock, law", [pytest.param(*line, id=f"line-{n}") for n, line in enumerate(PAPER_LINES, 1)]
)
def test_the_definition_record_of_a_line_of_the_paper_prints_the_line(stage_of, shock, law):
    stage = stage_of(shock, law)
    identity = PSI_IDENTITY if shock == "ψ" else XI_IDENTITY
    printed = format_expression(stage.definitions[identity].math.denoted[0].expression, width=None)
    assert printed == law.replace(" - ", " − ")


@pytest.mark.parametrize(
    "shock, law", [pytest.param(*line, id=f"line-{n}") for n, line in enumerate(PAPER_LINES, 1)]
)
def test_the_encoded_card_of_a_line_of_the_paper_names_no_unresolved_reference(
    buffer_stock_file_text, shock, law
):
    # the stage of the declarations and the first block alone, whose encoding
    # takes a second
    text = changed(
        buffer_stock_file_text,
        (PSI_SET_LINE, PARAMETERS + PSI_SET_LINE),
        (BUFFER_STOCK_FEASIBLE_SET_LINE, ""),
        (LOGNORMAL_PSI_LINE, f"ψ ~ {law}") if shock == "ψ" else (XI_LINE, f"ξ ~ {law}"),
    )
    stage = stage_from_text(text[: text.index("[id=dcsn_to_cntn")], "buffer_stock.bl")
    encoding = validate_encoding(json.loads(json.dumps(stage.encoding())))
    identities = [entry["identity"] for entry in encoding["definitions"]]
    identity = PSI_IDENTITY if shock == "ψ" else XI_IDENTITY
    card = encoding["derived"]["definitions"][identities.index(identity)]
    assert '"unresolved"' not in json.dumps(card)
