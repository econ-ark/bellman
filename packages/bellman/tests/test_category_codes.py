"""Category codes: a finite set of integers whose members carry names, read
through their codes in kernels and across periods."""

import json
from typing import NamedTuple

import pytest
from stage_builders import stage_from_text
from stage_texts import changed, line_of

from bellman.display.encoding_checks import validate_encoding
from bellman.native import records
from bellman.refusals import ConstructionError
from bellman.stage import make_sem_ontology, to_source
from bellman.syntax.decode import from_json
from bellman.syntax.lower import parse_with_spans, to_json
from bellman.trellis import connection_report, elaborate_trellis

# the origin under which each stage text of this file is elaborated
ORIGIN = "household_status.bl"


# the identity of the named set `HouseholdStatus` among the definitions of the
# household stage `HOUSEHOLD` below
SET_IDENTITY = "household_status:set:HouseholdStatus"


# the comprehension that defines the set of the household's status
COMPREHENSION = "{i : ℤ | i >= 0, i <= 1}"


# the annotation of that set: the marker `!categories`, the identifier
# `household_status` and the category of each code
ANNOTATION = "[!categories household_status, newborn=0, old=1]"


# the same codes as the arguments of `records.CategoryCodes`: the identifier,
# then each code with its category
HOUSEHOLD_CODES = ("household_status", ((0, "newborn"), (1, "old")))


# The household stage, written out from the section "Category codes" of the
# public page "Stage Syntax" (docs/Bellman-Sym/01-stage.md, §2.2), with its
# three status variables declared on the named set. The status at decision, n,
# is the status at arrival, n_pre; the status next period is n_next = 1, old;
# the value is the payment 100 − 120·n plus the discounted continuation value.
HOUSEHOLD = """@stage: household_status

β : (0,1)              :: ["discount factor"]

HouseholdStatus := {i : ℤ | i >= 0, i <= 1} :: [!categories household_status, newborn=0, old=1]

n_pre  : HouseholdStatus
n      : HouseholdStatus
n_next : HouseholdStatus

[id=arvl_to_dcsn, (n_pre) : !arvl -> (n) : !dcsn] {
    n = n_pre                    :: [id=status]
}
[id=dcsn_to_cntn, (n) : !dcsn -> (n_next) : !cntn] {
    n_next = 1                   :: [id=ageing]
}
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {
    V = 100 - 120*n + β*V[>]     :: [id=value]
}
[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    V[<] = V                     :: [id=value]
}
"""


# The forward household stage: the household stage cut before its block
# `cntn_to_dcsn`, with its declarations and its two forward blocks, which read
# n_pre and write n and n_next. Its connections are those of the whole stage,
# and its encoding is smaller.
HOUSEHOLD_FORWARD = HOUSEHOLD[: HOUSEHOLD.index("[id=cntn_to_dcsn")]


# the three ways of pairing that `compatibility_by_way_of_pairing` answers, in
# its order: authored within a period, inferred within a period, and authored
# between periods
WAYS_OF_PAIRING = ("authored", "inferred", "inter-period")


def household_text_with_set(codes=ANNOTATION, body=COMPREHENSION, text=HOUSEHOLD):
    """The text of the household stage, or the text `text`, with `codes` and
    `body` in place of the annotation and the body of `HouseholdStatus`."""
    return changed(text, (ANNOTATION, codes), (COMPREHENSION, body))


def household_text_with_lines(lines, after=ANNOTATION, text=HOUSEHOLD):
    """The text of the household stage, or the text `text`, with `lines` after
    the line that ends with `after`, by default the line of the coded set."""
    return changed(text, (after + "\n", f"{after}\n{lines}\n"))


# the annotation of the set with the codes the other way round: 0 is old and
# 1 is newborn
OPPOSITE_ANNOTATION = "[!categories household_status, newborn=1, old=0]"


# the forward household stage with the codes the other way round
FORWARD_HOUSEHOLD_WITH_OPPOSITE_CODES = household_text_with_set(
    codes=OPPOSITE_ANNOTATION, text=HOUSEHOLD_FORWARD
)


# the forward household stage whose annotation writes no identifier, so that
# its categories belong to the set of this one stage text
FORWARD_HOUSEHOLD_WITHOUT_AN_IDENTIFIER = household_text_with_set(
    codes="[!categories, newborn=0, old=1]", text=HOUSEHOLD_FORWARD
)


@pytest.fixture(scope="module")
def household_stage():
    """The symbolic household stage."""
    return stage_from_text(HOUSEHOLD, ORIGIN)


@pytest.fixture(scope="module")
def forward_stage():
    """The symbolic forward household stage."""
    return stage_from_text(HOUSEHOLD_FORWARD, ORIGIN)


@pytest.fixture(scope="module")
def forward_term():
    """The parsed term of the forward household stage."""
    term, _ = parse_with_spans(HOUSEHOLD_FORWARD, ORIGIN)
    return term


@pytest.fixture(scope="module")
def forward_encoding(forward_stage):
    """The encoding of the forward household stage, written to JSON and read
    back, which `validate_encoding` admits."""
    return validate_encoding(json.loads(json.dumps(forward_stage.encoding())))


# the denotation of the set and the domains of its variables


def test_the_denotation_of_a_set_with_category_codes_holds_the_set_and_its_map_of_codes(
    household_stage,
):
    record = household_stage.definitions[SET_IDENTITY].record
    denoted = household_stage.definitions[SET_IDENTITY].math.denoted
    assert [(item.symbol, item.expression) for item in denoted] == [
        ("HouseholdStatus", record.equations[0]),
        ("HouseholdStatus", record.categories),
    ]
    assert [item.rule for item in denoted] == [
        "{i ∈ ℤ | i ≥ 0 ∧ i ≤ 1}",
        "0 ↦ newborn, 1 ↦ old (categories household_status)",
    ]


@pytest.mark.parametrize(
    "denotation_of",
    [
        pytest.param(lambda stage: stage.math, id="the-stage"),
        pytest.param(
            lambda stage: stage.builder["dcsn", "cntn"].math,
            id="the-builder-from-decision-to-continuation",
        ),
    ],
)
def test_the_definitions_referenced_by_a_denotation_hold_the_denotation_of_the_coded_set(
    household_stage, denotation_of
):
    denoted = household_stage.definitions[SET_IDENTITY].math.denoted
    # the set as written and its map of codes, so that the comparison below
    # is not one of two empty lists
    assert len(denoted) == 2
    referenced = denotation_of(household_stage).definitions
    assert [
        definition for definition in referenced if definition.identity == SET_IDENTITY
    ] == list(denoted)


# the forms that the marker `!categories` admits and refuses


class ExpectedRefusal(NamedTuple):
    """A row whose text is refused under `category-codes` at the line holding
    `refused_line` and at `address`, with each of `phrases` in its message."""

    refused_line: str
    phrases: tuple
    # where None, the file position of the line that holds `refused_line`
    address: str | None = None


class ExpectedElaboration(NamedTuple):
    """A row whose text elaborates: the tags of the set as written, the
    `CategoryCodes` arguments or None, and the set as its card prints it."""

    tags: tuple
    codes: tuple | None
    printed_set: str


# the household stage whose marked set is bounded above by a parameter J,
# which the marker refuses; without its annotation the stage elaborates
HOUSEHOLD_WITH_A_SET_BOUNDED_BY_A_PARAMETER = changed(
    household_text_with_set(body="{i : ℤ | i >= 0, i <= J}"), ("β : (0,1)", "J : ℕ\nβ : (0,1)")
)


def refused_marked_set(case, *phrases, **change):
    """A row of a fault: `household_text_with_set(**change)`, refused at the
    line of the set with a message naming the set and each of `phrases`."""
    expected = ExpectedRefusal("HouseholdStatus :=", ("HouseholdStatus", *phrases))
    return pytest.param(household_text_with_set(**change), expected, id=case)


MARKED_SETS = [
    # the entries and the marker of the set
    refused_marked_set(
        "a-code-outside-the-range",
        "`old=2`",
        "outside",
        "the member 1 has no category",
        codes=ANNOTATION.replace("old=1", "old=2"),
    ),
    refused_marked_set(
        "a-reserved-key",
        "`!categories=household_status`",
        codes=ANNOTATION.replace("!categories ", "!categories="),
    ),
    refused_marked_set("a-bare-tag", "`retired`", codes=ANNOTATION.replace("]", ", retired]")),
    refused_marked_set(
        "a-single-quoted-entry", "`'retired'`", codes=ANNOTATION.replace("]", ", 'retired']")
    ),
    refused_marked_set(
        "a-code-of-minus-0-that-repeats-0", "`old=-0`", codes=ANNOTATION.replace("old=1", "old=-0")
    ),
    refused_marked_set(
        "a-second-marker",
        "`!categories age`",
        codes=ANNOTATION.replace(", newborn", ", !categories age, newborn"),
    ),
    refused_marked_set(
        "a-marker-of-two-words",
        "`!categories household status`",
        codes=ANNOTATION.replace("household_status", "household status"),
    ),
    refused_marked_set(
        "a-code-that-is-no-integer", "`newborn=zero`", codes=ANNOTATION.replace("=0", "=zero")
    ),
    refused_marked_set(
        "a-tab-after-the-marker",
        "U+0009",
        codes=ANNOTATION.replace("!categories ", "!categories\t"),
    ),
    # the set the marker stands on
    refused_marked_set("the-natural-numbers-from-0", "ℕ", body="{i : ℕ | i >= 0, i <= 1}"),
    refused_marked_set("a-binder-over-the-reals", "`ℝ`", body="{i : ℝ | i >= 0, i <= 1}"),
    refused_marked_set("a-lower-bound-alone", "upper bound", body="{i : ℤ | i >= 0}"),
    refused_marked_set("an-equality-condition", "`i = 1`", body="{i : ℤ | i >= 0, i = 1}"),
    refused_marked_set("an-empty-range", "leave no integer", body="{i : ℤ | i > 0, i < 1}"),
    refused_marked_set("the-integers", "`ℤ`", body="ℤ"),
    refused_marked_set("an-interval", "`[0, 1]`", body="[0, 1]"),
    refused_marked_set("an-integer-range", "`{0, …, 1}`", body="{0, …, 1}"),
    refused_marked_set("listed-integers", "`{0, 1}`", body="{0, 1}"),
    pytest.param(
        HOUSEHOLD_WITH_A_SET_BOUNDED_BY_A_PARAMETER,
        ExpectedRefusal("HouseholdStatus :=", ("HouseholdStatus", "`i <= J`")),
        id="a-parameter-bound",
    ),
    # a set of names and a restriction of the coded set, each defined after the
    # coded set and marked with `!categories`
    pytest.param(
        household_text_with_lines(f"Labels := {{newborn, old}} :: {ANNOTATION}"),
        ExpectedRefusal("Labels :=", ("Labels", "`{newborn, old}`")),
        id="a-set-of-names",
    ),
    pytest.param(
        household_text_with_lines(
            "Old := {j : HouseholdStatus | j >= 1} :: [!categories household_status, old=1]"
        ),
        ExpectedRefusal("Old :=", ("Old", "`HouseholdStatus`")),
        id="a-restricted-coded-set",
    ),
    # texts that elaborate
    pytest.param(
        HOUSEHOLD,
        ExpectedElaboration(
            ("!categories household_status", "newborn=0", "old=1"),
            HOUSEHOLD_CODES,
            "{i ∈ ℤ | i ≥ 0 ∧ i ≤ 1}",
        ),
        id="the-household-set-as-written",
    ),
    pytest.param(
        household_text_with_set(
            codes='["!categories household_status", "newborn=0", "old=1"]', body="ℤ"
        ),
        ExpectedElaboration(
            ('"!categories household_status"', '"newborn=0"', '"old=1"'), None, "ℤ"
        ),
        id="double-quoted-entries-on-an-unmarked-set",
    ),
    pytest.param(
        household_text_with_set(codes="[!categories_status]", body="ℤ"),
        ExpectedElaboration(("!categories_status",), None, "ℤ"),
        id="a-longer-word-than-the-marker",
    ),
    pytest.param(
        changed(HOUSEHOLD_WITH_A_SET_BOUNDED_BY_A_PARAMETER, (" :: " + ANNOTATION, "")),
        ExpectedElaboration((), None, "{i ∈ ℤ | i ≥ 0 ∧ i ≤ J}"),
        id="an-unmarked-comprehension-with-a-parameter-bound",
    ),
    pytest.param(
        household_text_with_set(
            codes=ANNOTATION.replace(", newborn", ', id=status, "the status", newborn')
        ),
        ExpectedElaboration(
            ("!categories household_status", "id=status", '"the status"', "newborn=0", "old=1"),
            HOUSEHOLD_CODES,
            "{i ∈ ℤ | i ≥ 0 ∧ i ≤ 1}",
        ),
        id="an-id-and-a-description-beside-the-codes",
    ),
    # the bounds −1 and 0, written either way round, strictly and with signs;
    # the transition's 1 lies outside them and stays a recorded condition
    pytest.param(
        household_text_with_set(
            codes="[!categories household_status, newborn=-1, old=0]",
            body="{i : ℤ | -1 <= i, i > -2, i < 1}",
        ),
        ExpectedElaboration(
            ("!categories household_status", "newborn=-1", "old=0"),
            ("household_status", ((-1, "newborn"), (0, "old"))),
            "{i ∈ ℤ | −1 ≤ i ∧ i > −2 ∧ i < 1}",
        ),
        id="bounds-written-either-way-strict-or-negative",
    ),
]


@pytest.mark.parametrize("text, expected", MARKED_SETS)
def test_a_marked_set_elaborates_only_in_its_admitted_form_and_an_unmarked_set_keeps_its_meaning(
    text, expected
):
    if isinstance(expected, ExpectedElaboration):
        stage = stage_from_text(text, ORIGIN)
        record = stage.definitions[SET_IDENTITY].record
        assert record.tags == expected.tags
        codes = None if expected.codes is None else records.CategoryCodes(*expected.codes)
        assert record.categories == codes
        denoted = stage.definitions[SET_IDENTITY].math.denoted
        assert [item.expression for item in denoted] == [record.equations[0]] + (
            [] if codes is None else [codes]
        )
        assert denoted[0].rule == expected.printed_set
    else:
        with pytest.raises(ConstructionError) as refused:
            stage_from_text(text, ORIGIN)
        line = line_of(text, expected.refused_line)
        address = expected.address or f"{ORIGIN}:{line}"
        assert (refused.value.rule, refused.value.address, refused.value.line) == (
            "category-codes",
            address,
            line,
        )
        message = refused.value.message
        assert [phrase for phrase in expected.phrases if phrase not in message] == []


def test_the_marker_of_categories_written_alone_is_refused_alike_bracketed_bare_or_quoted():
    bracketed, bare, quoted = (
        household_text_with_set(codes=alone)
        for alone in ("[!categories]", "!categories", '"!categories"')
    )
    with pytest.raises(ConstructionError) as refused_bracketed:
        stage_from_text(bracketed, ORIGIN)
    with pytest.raises(ConstructionError) as refused_bare:
        stage_from_text(bare, ORIGIN)
    with pytest.raises(ConstructionError) as refused_quoted:
        stage_from_text(quoted, ORIGIN)
    refusals = [refused_bracketed.value, refused_bare.value, refused_quoted.value]
    line = line_of(bracketed, "HouseholdStatus :=")
    message = refusals[0].message
    assert [(error.rule, error.address, error.line, error.message) for error in refusals] == [
        ("category-codes", f"{ORIGIN}:{line}", line, message)
    ] * 3
    phrases = ("HouseholdStatus", "writes no category")
    assert [phrase for phrase in phrases if phrase not in message] == []


MARKER_ON_ANOTHER_ITEM = [
    pytest.param(
        changed(
            HOUSEHOLD,
            ("n      : HouseholdStatus\n", f"n      : HouseholdStatus :: {ANNOTATION}\n"),
        ),
        ExpectedRefusal("n      : HouseholdStatus ::", ("`!categories household_status`",)),
        id="a-variable-declaration",
    ),
    pytest.param(
        household_text_with_lines(
            f"𝑝(m : HouseholdStatus) := 100 - 120*m :: {ANNOTATION}",
            after="n_next : HouseholdStatus",
        ),
        ExpectedRefusal("𝑝(m", ("𝑝", "`!categories household_status`")),
        id="a-function",
    ),
    pytest.param(
        changed(HOUSEHOLD, (":: [id=ageing]", ":: [id=ageing, !categories household_status]")),
        ExpectedRefusal("n_next = 1", ("`!categories household_status`",), "dcsn_to_cntn.ageing"),
        id="a-line",
    ),
    pytest.param(
        changed(HOUSEHOLD, ("[id=dcsn_to_cntn, (n)", "[id=dcsn_to_cntn, !categories, (n)")),
        ExpectedRefusal("[id=dcsn_to_cntn", ("`!categories`",), "dcsn_to_cntn"),
        id="a-block-header",
    ),
]


@pytest.mark.parametrize("text, expected", MARKER_ON_ANOTHER_ITEM)
def test_the_marker_of_categories_is_refused_on_a_declaration_a_function_a_line_or_a_header(
    text, expected
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, ORIGIN)
    line = line_of(text, expected.refused_line)
    address = expected.address or f"{ORIGIN}:{line}"
    assert (refused.value.rule, refused.value.address, refused.value.line) == (
        "category-codes",
        address,
        line,
    )
    message = refused.value.message
    assert [phrase for phrase in expected.phrases if phrase not in message] == []


def test_a_block_header_that_writes_another_set_for_a_coded_variable_is_refused_at_the_block():
    text = changed(HOUSEHOLD, ("[id=dcsn_to_cntn, (n)", "[id=dcsn_to_cntn, (n : ℤ)"))
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, ORIGIN)
    line = line_of(text, "[id=dcsn_to_cntn")
    assert (refused.value.rule, refused.value.address, refused.value.line) == (
        "category-codes",
        "dcsn_to_cntn",
        line,
    )
    message = refused.value.message
    assert [phrase for phrase in ("`HouseholdStatus`", "`ℤ`") if phrase not in message] == []


# the kernels, which compute with the codes


def category_of_each_code(stage, domain):
    """The category of each code of the named set `domain`: the map that the
    set's denotation holds as its second object."""
    _, coded = stage.definitions[f"household_status:set:{domain.name}"].math.denoted
    return dict(coded.expression.codes)


def calibrated_stage_law_and_aggregation(text):
    """The stage `text` calibrated at β = 0.96, with the push-forward of its
    law of motion and the aggregation of its value statement."""
    stage = stage_from_text(text, ORIGIN).bind({"β": 0.96})
    law = stage.builder.fwd["dcsn_to_cntn"].primitives["Pushforward"]
    aggregation = stage.builder.bwd["cntn_to_dcsn"].primitives["Aggregation"]
    return stage, law, aggregation


def kernel_outcomes(stage, law, aggregation):
    """The next status and the value at V≻ = 0 that the compiled kernels give
    at each code of n, and the next category and payment of each category."""
    (status,) = law.kernel.sort.inputs
    category_of_status = category_of_each_code(stage, status[1])
    category_of_next_status = category_of_each_code(
        stage, stage.variables()["household_status:cntn:n_next"].domain
    )
    law_kernel, value_kernel = law.kernel.func.compiled, aggregation.kernel.func.compiled
    law_parameters = law.kernel.parameter_values
    value_parameters = aggregation.kernel.parameter_values
    # the law reads n alone; the aggregation reads V≻, here 0, and then n
    numbers = {
        code: (
            int(law_kernel(code, *law_parameters)),
            float(value_kernel(0.0, code, *value_parameters)),
        )
        for code in category_of_status
    }
    decoded = {
        category_of_status[code]: (category_of_next_status[next_code], payment)
        for code, (next_code, payment) in numbers.items()
    }
    return numbers, decoded


def test_the_compiled_law_of_motion_and_value_aggregation_compute_with_the_integer_codes():
    stage, law, aggregation = calibrated_stage_law_and_aggregation(HOUSEHOLD)
    # the law reads n alone, and the aggregation reads n, in the same set,
    # as its second argument, as `kernel_outcomes` calls them
    (status,) = law.kernel.sort.inputs
    assert status[0] == "n" and aggregation.kernel.sort.inputs[1] == status
    numbers, _ = kernel_outcomes(stage, law, aggregation)
    assert numbers == {0: (1, 100.0), 1: (1, -20.0)}


def test_full_recoding_keeps_the_outcome_of_each_category_and_recoding_the_codes_alone_does_not():
    swapped_codes = "[!categories household_status, old=0, newborn=1]"
    fully_recoded_text = changed(
        household_text_with_set(codes=swapped_codes),
        ("n_next = 1 ", "n_next = 0 "),
        ("V = 100 - 120*n", "V = -20 + 120*n"),
    )
    text_with_the_codes_alone_recoded = household_text_with_set(codes=swapped_codes)
    # in each stage the law reads n alone, and the aggregation reads n, in the
    # same set, as its second argument, as `kernel_outcomes` calls them
    stage, law, aggregation = calibrated_stage_law_and_aggregation(HOUSEHOLD)
    (status,) = law.kernel.sort.inputs
    assert status[0] == "n" and aggregation.kernel.sort.inputs[1] == status
    _, decoded = kernel_outcomes(stage, law, aggregation)
    stage, law, aggregation = calibrated_stage_law_and_aggregation(fully_recoded_text)
    (status,) = law.kernel.sort.inputs
    assert status[0] == "n" and aggregation.kernel.sort.inputs[1] == status
    assert kernel_outcomes(stage, law, aggregation)[1] == decoded
    stage, law, aggregation = calibrated_stage_law_and_aggregation(
        text_with_the_codes_alone_recoded
    )
    (status,) = law.kernel.sort.inputs
    assert status[0] == "n" and aggregation.kernel.sort.inputs[1] == status
    assert kernel_outcomes(stage, law, aggregation)[1] == {
        "old": ("newborn", 100.0),
        "newborn": ("newborn", -20.0),
    }


# the compatibility of two coded domains joined by a pair


def compatibility_by_way_of_pairing(writer, reader):
    """The compatibility and the reason of the pair from `n_next` of `writer`
    to the arrival variable of `reader`, for each of `WAYS_OF_PAIRING`."""
    writing_stage = stage_from_text(writer, ORIGIN)
    reading = stage_from_text(reader, ORIGIN)
    renamed_reading_stage = stage_from_text(
        reader.replace("n_next", "n_after").replace("n_pre", "n_next"), ORIGIN
    )
    trellises = (
        (
            [
                {
                    "stages": {"W": writing_stage, "R": reading},
                    "connectors": [{"W.n_next": "R.n_pre"}],
                }
            ],
            [],
        ),
        ([{"stages": {"W": writing_stage, "R": renamed_reading_stage}, "connectors": []}], []),
        (
            [
                {"stages": {"R": reading}, "connectors": []},
                {"stages": {"W": writing_stage}, "connectors": []},
            ],
            [{"n_next": "n_pre"}],
        ),
    )
    found = {}
    for way, (periods, inter_connectors) in zip(WAYS_OF_PAIRING, trellises):
        report = connection_report(
            elaborate_trellis({"periods": periods, "inter_connectors": inter_connectors})
        )
        (found[way],) = [
            (pair.compatibility, pair.reason) for pair in report.pairs if pair.reading.key == "R"
        ] + [
            # an inferred candidate that is not selected answers the status
            # that its rule names
            (rejected.rule.removeprefix("candidate-"), rejected.message)
            for rejected in report.rejected
            if rejected.reading.key == "R"
        ]
    return found


def coded_domain_pairs():
    """The rows of the table of pairs: a writing and a reading text, changes of
    the forward household stage, and the compatibility by way of pairing."""
    forward = HOUSEHOLD_FORWARD
    declarations = "n_pre  : HouseholdStatus\nn      : HouseholdStatus\nn_next : HouseholdStatus\n"
    integers = changed(forward, (f"{COMPREHENSION} :: {ANNOTATION}", "ℤ"))
    entries_reversed = household_text_with_set(
        codes="[!categories household_status, old=1, newborn=0]", text=forward
    )
    another_identifier = household_text_with_set(
        codes=ANNOTATION.replace("household_status", "age_group"), text=forward
    )
    uncoded = changed(forward, (" :: " + ANNOTATION, ""))
    # the restriction of the coded set to old, written into and read from
    with_the_set_old = household_text_with_lines(
        "Old := {j : HouseholdStatus | j >= 1}", text=forward
    )
    written_into_old = changed(with_the_set_old, ("n_next : HouseholdStatus", "n_next : Old"))
    read_from_old = changed(with_the_set_old, ("n_pre  : HouseholdStatus", "n_pre  : Old"))
    # the product of the coded set and the positive reals, on all three
    # variables
    product = changed(
        forward,
        (declarations, declarations.replace("HouseholdStatus\n", "HouseholdStatus × ℝ₊\n")),
        ("n_next = 1 ", "n_next = n "),
    )
    product_with_opposite_codes = changed(product, (ANNOTATION, OPPOSITE_ANNOTATION))
    # the restriction by the parameter k, declared on the arrival variable
    # n_pre alone, and then on both n_pre and n_next
    read_from_eligible = changed(
        household_text_with_lines(
            "k : ℤ\nEligible := {j : HouseholdStatus | j >= k}", text=forward
        ),
        ("n_pre  : HouseholdStatus", "n_pre  : Eligible"),
    )
    eligible_on_both_sides = changed(
        read_from_eligible, ("n_next : HouseholdStatus", "n_next : Eligible")
    )
    eligible_under_another_identifier = changed(
        eligible_on_both_sides, (ANNOTATION, ANNOTATION.replace("household_status", "age_group"))
    )
    # the restriction by the equality j = 1, written into and read from
    with_the_set_one = household_text_with_lines(
        "One := {j : HouseholdStatus | j = 1}", text=forward
    )
    written_into_one = changed(with_the_set_one, ("n_next : HouseholdStatus", "n_next : One"))
    read_from_one = changed(with_the_set_one, ("n_pre  : HouseholdStatus", "n_pre  : One"))
    bounded = changed(
        household_text_with_lines(
            "k : ℤ\nBounded := {j : HouseholdStatus | j >= 1, j <= k}", text=forward
        ),
        ("n_next : HouseholdStatus", "n_next : Bounded"),
    )
    with_a_set_that_calls_a_function = changed(
        household_text_with_lines(
            "k : ℤ\n𝑓(x : ℤ) := x + k\nCalled := {j : HouseholdStatus | j >= 𝑓(0)}",
            text=forward,
        ),
        ("n_pre  : HouseholdStatus", "n_pre  : Called"),
        ("n_next : HouseholdStatus", "n_next : Called"),
    )
    local_in_another_text = changed(
        FORWARD_HOUSEHOLD_WITHOUT_AN_IDENTIFIER, ("discount", "the discount")
    )
    # a stage that writes n_next = 1 − n into the set with the opposite codes
    recoding = changed(
        household_text_with_lines(
            f"Recoded := {COMPREHENSION} :: {OPPOSITE_ANNOTATION}", text=forward
        ),
        ("n_next : HouseholdStatus", "n_next : Recoded"),
        ("n_next = 1 ", "n_next = 1 - n "),
    )
    compatible = ("compatible",) * 3
    incompatible = ("incompatible",) * 3
    not_established = ("not-established",) * 3
    return [
        pytest.param(integers, integers, compatible, id="two-domains-of-integers-without-codes"),
        pytest.param(forward, forward, compatible, id="one-identifier"),
        pytest.param(forward, entries_reversed, compatible, id="entries-reversed"),
        pytest.param(forward, another_identifier, incompatible, id="another-identifier"),
        pytest.param(
            forward, FORWARD_HOUSEHOLD_WITH_OPPOSITE_CODES, incompatible, id="opposite-codes"
        ),
        pytest.param(forward, uncoded, incompatible, id="coded-into-uncoded"),
        pytest.param(uncoded, forward, incompatible, id="uncoded-into-coded"),
        pytest.param(written_into_old, forward, compatible, id="restriction-into-the-set"),
        pytest.param(forward, read_from_old, incompatible, id="set-into-the-restriction"),
        pytest.param(product, product, compatible, id="agreeing-products"),
        pytest.param(
            product, product_with_opposite_codes, incompatible, id="a-conflicting-product-factor"
        ),
        pytest.param(
            forward, read_from_eligible, not_established, id="a-restriction-by-a-parameter"
        ),
        pytest.param(
            eligible_on_both_sides,
            FORWARD_HOUSEHOLD_WITH_OPPOSITE_CODES,
            not_established,
            id="a-restriction-that-may-be-empty",
        ),
        pytest.param(written_into_one, forward, compatible, id="an-equality-into-the-set"),
        pytest.param(forward, read_from_one, incompatible, id="the-set-into-an-equality"),
        pytest.param(bounded, read_from_old, compatible, id="a-literal-bound-beside-a-parameter"),
        pytest.param(
            eligible_on_both_sides,
            eligible_under_another_identifier,
            not_established,
            id="one-restriction-under-two-identifiers",
        ),
        pytest.param(
            with_a_set_that_calls_a_function,
            with_a_set_that_calls_a_function,
            not_established,
            id="a-condition-that-calls-a-function",
        ),
        pytest.param(
            FORWARD_HOUSEHOLD_WITHOUT_AN_IDENTIFIER,
            local_in_another_text,
            incompatible,
            id="two-texts-without-an-identifier",
        ),
        pytest.param(forward, recoding, compatible, id="a-pair-into-the-recoding-stage"),
        pytest.param(
            recoding,
            FORWARD_HOUSEHOLD_WITH_OPPOSITE_CODES,
            compatible,
            id="a-pair-out-of-the-recoding-stage",
        ),
        # one set within a period; between periods k names two parameters
        pytest.param(
            eligible_on_both_sides,
            eligible_on_both_sides,
            ("compatible", "compatible", "not-established"),
            id="one-restriction-by-a-parameter-on-both-sides",
        ),
    ]


@pytest.mark.parametrize("writer, reader, statuses", coded_domain_pairs())
def test_the_compatibility_of_two_domains_follows_from_their_maps_of_codes_and_their_restrictions(
    writer, reader, statuses
):
    found = {
        way: status for way, (status, _) in compatibility_by_way_of_pairing(writer, reader).items()
    }
    assert found == dict(zip(WAYS_OF_PAIRING, statuses))


def test_a_set_whose_categories_carry_no_identifier_joins_its_next_period_occurrence_by_its_text():
    assert (
        compatibility_by_way_of_pairing(
            FORWARD_HOUSEHOLD_WITHOUT_AN_IDENTIFIER, FORWARD_HOUSEHOLD_WITHOUT_AN_IDENTIFIER
        )["inter-period"][0]
        == "compatible"
    )
    stage_without_a_text = make_sem_ontology(
        *parse_with_spans(FORWARD_HOUSEHOLD_WITHOUT_AN_IDENTIFIER, ORIGIN)
    )
    report = connection_report(
        elaborate_trellis(
            {
                "periods": [
                    {"stages": {"R": stage_without_a_text}, "connectors": []},
                    {"stages": {"W": stage_without_a_text}, "connectors": []},
                ],
                "inter_connectors": [{"n_next": "n_pre"}],
            }
        )
    )
    (pair,) = [pair for pair in report.pairs if pair.reading.key == "R"]
    assert pair.compatibility == "not-established" and "no digest" in pair.reason, pair.reason


def test_the_reason_of_an_incompatible_pair_of_coded_domains_writes_the_map_of_each_side():
    status, reason = compatibility_by_way_of_pairing(
        HOUSEHOLD_FORWARD, FORWARD_HOUSEHOLD_WITH_OPPOSITE_CODES
    )["authored"]
    # the pair is incompatible, the case whose reason this test reads
    assert status == "incompatible"
    maps = ("0 ↦ newborn, 1 ↦ old", "0 ↦ old, 1 ↦ newborn")
    assert [phrase for phrase in maps if phrase not in reason] == [], reason


# the printed source, the abstract syntax and the encoding


def test_the_definition_of_a_coded_set_prints_to_source_without_its_annotation(forward_term):
    statement = forward_term.items[2]  # the item after `@stage` and the declaration of β
    assert to_source(statement.core) == "HouseholdStatus := {i : ℤ | i >= 0, i <= 1}"


def test_the_parsed_term_of_a_stage_with_category_codes_is_read_back_equal_from_its_json(
    forward_term,
):
    assert from_json(json.loads(json.dumps(to_json(forward_term)))) == forward_term


def test_the_entry_of_the_coded_set_alone_holds_its_codes_in_the_definitions_of_the_encoding(
    forward_encoding,
):
    entries = {entry["identity"]: entry for entry in forward_encoding["definitions"]}
    assert [identity for identity, entry in entries.items() if "categories" in entry] == [
        SET_IDENTITY
    ]
    assert entries[SET_IDENTITY]["categories"] == {
        "identifier": "household_status",
        "codes": [[0, "newborn"], [1, "old"]],
    }


def test_the_card_of_the_coded_set_under_derived_holds_its_codes_as_its_second_denoted_object(
    forward_encoding,
):
    order = [entry["identity"] for entry in forward_encoding["definitions"]]
    card = forward_encoding["derived"]["definitions"][order.index(SET_IDENTITY)]
    denoted = [item["fields"]["expression"] for item in card["value"]["fields"]["denoted"]]
    assert [expression["node"] for expression in denoted] == [
        "terms.Comprehension",
        "records.CategoryCodes",
    ]
    assert denoted[1]["fields"] == {
        "identifier": "household_status",
        "codes": [[0, "newborn"], [1, "old"]],
    }


def codes_that_decrease(encoding):
    """Reverse the codes in the entry of the household set among the
    definitions of `encoding`."""
    order = [entry["identity"] for entry in encoding["definitions"]]
    encoding["definitions"][order.index(SET_IDENTITY)]["categories"]["codes"].reverse()


def codes_on_a_parameter(encoding):
    """Write a map of codes into the entry of the parameter β among the
    definitions of `encoding`."""
    order = [entry["identity"] for entry in encoding["definitions"]]
    encoding["definitions"][order.index("household_status:parameter:β")]["categories"] = {
        "identifier": "household_status",
        "codes": [[0, "newborn"], [1, "old"]],
    }


def a_category_written_twice(encoding):
    """Write the category `newborn` for the code 1 in the map of codes of the
    card of the household set under `derived` in `encoding`."""
    order = [entry["identity"] for entry in encoding["definitions"]]
    card = encoding["derived"]["definitions"][order.index(SET_IDENTITY)]["value"]["fields"]
    card["denoted"][1]["fields"]["expression"]["fields"]["codes"][1][1] = "newborn"


@pytest.mark.parametrize(
    "fault, phrase",
    [
        pytest.param(codes_that_decrease, "increase strictly", id="codes-that-decrease"),
        pytest.param(codes_on_a_parameter, "writes no category map", id="codes-on-a-parameter"),
        pytest.param(
            a_category_written_twice,
            "names must be distinct",
            id="a-category-written-twice-on-the-card",
        ),
    ],
)
def test_validate_encoding_refuses_a_map_of_codes_out_of_order_misplaced_or_with_repeated_names(
    forward_encoding, fault, phrase
):
    broken = json.loads(json.dumps(forward_encoding))
    fault(broken)
    with pytest.raises(ValueError, match=phrase):
        validate_encoding(broken)


# four stages made from one text, each of which holds a record of the codes


def four_stages_of_one_text(stage):
    """The forward household stage four times: `stage` calibrated at β = 0.96
    and 0.9, and its two stage occurrences in a two-period trellis."""
    record = {
        "stage": {"text": HOUSEHOLD_FORWARD, "origin": ORIGIN},
        "calibration": {},
        "settings": {},
        "methods": {},
    }
    trellis = elaborate_trellis(
        {
            "periods": [{"stages": {"H": record}, "connectors": []} for _ in range(2)],
            "inter_connectors": [{"n_next": "n_pre"}],
        }
    )
    calibrated = [
        stage.bind({"β": 0.96}),
        stage.bind({"β": 0.9}),
    ]
    return calibrated + [period["stages"]["H"] for period in trellis["periods"]]


def test_two_calibrations_of_a_stage_hold_the_record_of_its_codes_that_the_stage_holds(
    forward_stage,
):
    codes = forward_stage.definitions[SET_IDENTITY].record.categories
    calibrated = [forward_stage.bind({"β": β}) for β in (0.96, 0.9)]
    assert all(
        version.definitions[SET_IDENTITY].record.categories is codes for version in calibrated
    )


def test_a_refused_construction_under_the_same_identifier_leaves_the_records_of_other_stages(
    forward_stage,
):
    stages = four_stages_of_one_text(forward_stage)
    held = [stage.definitions[SET_IDENTITY].record.categories for stage in stages]
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            household_text_with_set(
                codes=ANNOTATION.replace("old=1", "old=2"), text=HOUSEHOLD_FORWARD
            ),
            ORIGIN,
        )
    assert refused.value.rule == "category-codes"
    assert all(
        stage.definitions[SET_IDENTITY].record.categories is codes
        for stage, codes in zip(stages, held)
    )
    assert held == [records.CategoryCodes(*HOUSEHOLD_CODES)] * 4
