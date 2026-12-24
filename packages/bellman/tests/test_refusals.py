"""Refusals: the words of the refusals, the smallest example of each rule,
the catalogue of the rules, the position and the four parts of a refusal
under `syntax`, the perch marks of a stage file, the refusals of graph
construction beside their acceptances, the refusals of supplied numerical
objects, the related locations of a refusal, and the action of a refusal and
the command line. The action of a refusal is the part that the public page of
the refusals heads "What to write", which the field `write` of the refusal
holds."""

import io
import re
from contextlib import redirect_stdout
from dataclasses import replace
from types import MappingProxyType

import numpy as np
import pytest
from application_files import CORPUS, PERFECT_FORESIGHT_CALIBRATION, ROOT, TENURE_CALIBRATION
from stage_builders import methodized_by, stage_from_text
from stage_texts import (
    GRID_STAGE,
    JOINT_CHOICE,
    KEPT_BOUND,
    LINEAR_EVALUATION,
    branching_text,
    changed,
    corpus_text,
    two_nodes_text_with_changes,
)
from two_sets import REFUSAL_CATALOGUE_GROUP, one_row_by_default

from bellman import refusal_catalogue
from bellman.__main__ import main
from bellman.refusal_catalogue import VOCABULARIES, entry, refusal_of, text_of
from bellman.refusal_examples import EXAMPLES, INVERSE_EULER, Example, corrected
from bellman.refusals import (
    FACTORY_RULES,
    RULES,
    TARGET_RULES,
    ConstructionError,
    FactoryError,
    NotConstructed,
    TargetError,
)
from bellman.stage import PopulationSample, Stage, TransitionMatrix
from bellman.stage.binding_verbs import configure
from bellman.trellis import (
    accrete,
    load_trellis,
    methodize_trellis,
    specify_trellis,
    supply_trellis,
)

# the tests of this module run in one process of a run with -n, which computes
# the catalogue of refusals once for the tests that read it
pytestmark = pytest.mark.xdist_group(REFUSAL_CATALOGUE_GROUP)

# --- the stage texts and the helpers ---

# the value statement of the branching stage, the text `BRANCHING` of
# `bellman.refusal_examples`, whose control d chooses between the branch of
# work, with the saving a_w and the value V_w, and the branch of retirement,
# with a_r and V_r; its tests write a derivative line of the choice value after
# this statement
CHOICE_VALUE = "    V = (V_w[>], V_r[>])[d]                :: [id=choice_value]\n"


# the grid line and the identification of the inverse Euler form, the text
# `INVERSE_EULER` of `bellman.refusal_examples`: a consumption stage whose
# policy block writes the candidate c[>] by the inverse Euler line, then the
# grid line and the identification c = c[>]; the tests of the candidate lines
# change these two lines
GRID_LINE = "    m[>] = a + c[>]        :: [id=grid]\n"


IDENTIFICATION = "    c = c[>]               :: [id=identification]\n"


# the derivative line of the block `cntn_to_dcsn` of the consumption stage
CONS_DERIVATIVE_LINE = "    D_{m_d}V = 𝑑𝑢(c)                :: [id=marginal]\n"


# a header that writes `!contrl`, a word the vocabulary of the language does
# not hold, in place of `!ctrl`
MISSPELLED_WORD = "@stage: t\n[id=b, (x : ℝ) : !contrl -> (y : ℝ) : !dcsn] {\n    y = x\n}\n"


# a stage whose forward measures cannot be built: the distribution of its
# shock names a family that the package does not admit, so the graph is
# refused where the distribution is written
STAGE_WITH_A_DISTRIBUTION_THE_PACKAGE_DOES_NOT_ADMIT = """@stage: opaque_law
z : ℝ₊
z ~ Weird(0.2, 0.8)
[id=flow, (x:ℝ₊,z):!arvl -> (y:ℝ₊):!dcsn] { y=x+z }
[id=value, (W:ℝ @ !vlu):!dcsn -> (V:ℝ @ !vlu):!arvl] {
 V=E_{z}(W) :: [id=average]
}
"""


# a settings file whose value of a_min, -1.0, lies outside the declared set
# ℝ₊ of a_min; the key a_min stands on line 3, column 3 of the file
SETTINGS_OUTSIDE_THE_SET = "settings:\n  n_a: 30\n  a_min: -1.0\n  a_max: 20.0\n"


def cons_stage_with_a_changed_line(line_as_written, line_as_changed):
    """The stage that the elaboration makes of the text of the consumption
    stage with the line `line_as_written` replaced by `line_as_changed`."""
    text = changed(corpus_text("cons"), (line_as_written, line_as_changed))
    return stage_from_text(text, CORPUS["cons"])


def branching_text_with_a_derivative_line(term):
    """The text of the branching stage with a derivative line of its choice
    value that reads `term` in the branch of work."""
    derivative_line = f"    D_{{a_d}}V = ({term}, D_{{a_r}}V_r[>])[d]  :: [id=marginal]\n"
    return branching_text((CHOICE_VALUE, CHOICE_VALUE + derivative_line))


def printed_from_fields(error):
    """The text that `ConstructionError.__str__` prints, built from the
    fields of the refusal `error`."""
    if error.line is None:
        head = f"{error.file}: address {error.address!r}: {error.message} (rule {error.rule})"
    else:
        where = f"{error.file}:{error.line}:{error.column}"
        if error.end_line is not None:
            where += f"-{error.end_line}:{error.end_column}"
        if error.address is None:
            head = f"{where}: {error.message} (rule {error.rule})"
        else:
            head = f"{where}: {error.message} (address {error.address!r}; rule {error.rule})"
    after = "".join(f"\n  {location}" for location in error.related)
    if error.write:
        after += f"\n  write: {error.write}"
    return head + after


def position(error):
    """The file, the range and the address of a refusal."""
    return error.file, error.line, error.column, error.end_line, error.end_column, error.address


# --- the words of the refusals ---

# The phrases by which a sentence would misname a term of the documentation:
# `value block` or `value builder` for a backward block; `transition g`,
# `transition from`, `transition defines` or `forward transition` for the law
# of motion or for the edge on which a shock is drawn; and `law` or `laws`
# alone for the distribution of a shock. `law` in `law of motion` or `laws of
# motion`, and `law` joined by a hyphen to the word before it, are no such
# phrase, and the word `transition` in any other phrase, such as
# `transition block`, is not read.
MISNAMING_PHRASES = re.compile(
    r"value block|value builder|transition g\b|\btransition (?:from|defines)"
    r"|\bforward transition|(?<!-)\blaws?\b(?! of motion)"
)


@pytest.fixture(scope="module")
def sentence_by_rule(catalogue_entries):
    """The sentence of the refusal that the example of each rule provokes, by
    the rule, as the catalogue gives it."""
    return MappingProxyType({item.rule: item.why for item in catalogue_entries})


def test_no_catalogue_sentence_misnames_a_backward_block_law_of_motion_edge_or_distribution(
    sentence_by_rule,
):
    assert [
        sentence for sentence in sentence_by_rule.values() if MISNAMING_PHRASES.search(sentence)
    ] == []


@pytest.mark.parametrize(
    "declarations, backward",
    [
        pytest.param(
            "y ~ N(0,1)\nz : ℝ\nz ~ N(0,1)\ny ~ N(0,2)\n",
            None,
            id="a second distribution of y",
        ),
        pytest.param(
            "y ~ N(0,1)\nz : ℝ\n(y, z) ~ N((0,0),((1,0),(0,1)))\n",
            None,
            id="y again in a joint distribution",
        ),
        pytest.param(
            "y ~ N(0,1)\nz : ℝ\nz ~ N(0,1)\nq : ℝ\n",
            "    V = E_{q}(V[>]) :: [id=value]\n",
            id="an expectation over q which has no distribution",
        ),
    ],
)
def test_a_distribution_refusal_misnames_no_backward_block_law_of_motion_edge_or_distribution(
    declarations, backward
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(two_nodes_text_with_changes(declarations=declarations, backward=backward))
    assert MISNAMING_PHRASES.findall(refused.value.message) == []


def test_the_refusal_of_a_transition_without_an_expectation_asks_for_a_backward_block(
    sentence_by_rule,
):
    assert sentence_by_rule["transition-without-expectation"].endswith(
        "through the law of motion 𝑔 and takes no expectation; "
        "write the integration in a backward block"
    )


@pytest.mark.parametrize(
    "rule, phrase",
    [
        pytest.param(
            "shock-observed",
            "; the edge from the arvl perch to the dcsn perch draws the shock y,",
            id="the edge that draws a shock",
        ),
        pytest.param(
            "forward-composite",
            "Write the cntn-perch variable the law of motion defines",
            id="the law of motion",
        ),
        pytest.param(
            "branch-law",
            "has no distribution; the branches are weighted by the distribution of the shock",
            id="the distribution of a shock",
        ),
    ],
)
def test_a_refusal_names_the_edge_the_law_of_motion_or_the_distribution_of_a_shock(
    sentence_by_rule, rule, phrase
):
    assert phrase in sentence_by_rule[rule]


# --- the smallest example of each rule ---


@pytest.mark.parametrize("rule", RULES)
def test_the_smallest_example_breaking_a_rule_of_construction_is_refused_under_it(rule):
    example = EXAMPLES[rule]
    error = refusal_of(example)
    assert isinstance(error, ConstructionError), rule
    assert (error.rule, error.address) == (rule, example.address)
    assert error.file == example.origin
    assert [word for word in example.words if word not in error.message] == []
    assert str(error) == printed_from_fields(error)


# the rules whose example reads the function of a kernel of the built stage
COMPILATION_RULES = [rule for rule in RULES if EXAMPLES[rule].provokes == "func"]


@pytest.mark.parametrize("rule", COMPILATION_RULES)
def test_a_refusal_of_the_function_of_a_kernel_names_no_line_of_the_file(rule):
    error = refusal_of(EXAMPLES[rule])
    assert error.rule == rule
    # the stage keeps no position after its construction
    assert error.line is None


@pytest.mark.parametrize("rule", TARGET_RULES)
def test_the_smallest_example_breaking_a_rule_for_the_names_of_pieces_is_refused_under_it(rule):
    example = EXAMPLES[rule]
    error = refusal_of(example)
    assert isinstance(error, TargetError), rule
    assert (error.rule, error.target) == (rule, example.address)
    assert error.stage == example.corpus
    assert [word for word in example.words if word not in str(error)] == []


@pytest.mark.parametrize("rule", FACTORY_RULES)
def test_the_smallest_example_breaking_a_rule_of_the_factory_is_refused_under_it(rule):
    example = EXAMPLES[rule]
    error = refusal_of(example)
    assert isinstance(error, FactoryError), rule
    assert (error.rule, error.address) == (rule, example.address)
    assert [word for word in example.words if word not in error.message] == []
    assert error.written and error.write, rule
    assert str(error).endswith(f"(rule {rule})")


# --- the catalogue ---


def test_the_catalogue_lists_every_rule_of_the_three_vocabularies_in_their_order(
    catalogue_entries,
):
    assert [item.rule for item in catalogue_entries] == (
        list(RULES) + list(TARGET_RULES) + list(FACTORY_RULES)
    )


def test_the_example_of_every_rule_is_refused_and_its_corrected_form_is_not(catalogue_entries):
    rules_without_a_refusal = [item.rule for item in catalogue_entries if not item.refusal]
    assert rules_without_a_refusal == [], rules_without_a_refusal
    assert {item.rule: item.corrected for item in catalogue_entries if item.corrected} == {}


@pytest.mark.parametrize("rule", FACTORY_RULES)
def test_the_entry_of_a_rule_of_the_factory_gives_the_four_parts_of_its_refusal(
    catalogue_entries, rule
):
    (item,) = [item for item in catalogue_entries if item.rule == rule]
    assert all((item.where, item.what, item.why, item.write)), item.rule


# the examples that are no rule's own example in the catalogue: a second
# example of a rule, which the catalogue does not run
SECOND_EXAMPLES = [name for name in EXAMPLES if name not in RULES + TARGET_RULES + FACTORY_RULES]


@pytest.mark.parametrize("name", SECOND_EXAMPLES)
def test_a_second_example_of_a_rule_is_refused_and_its_corrected_form_is_not(name):
    example = EXAMPLES[name]
    assert refusal_of(example) is not None
    refusal = refusal_of(corrected(example))
    assert refusal is None, str(refusal).splitlines()[0]


# the row `checkout` runs every example from the repository and takes over
# two seconds
@pytest.mark.parametrize(
    "installed", one_row_by_default([False, True], default=True), ids=["checkout", "installed"]
)
def test_entry_answers_every_rule_from_the_repository_or_the_installed_package(
    installed, tmp_path, monkeypatch
):
    # the installed package stands outside the repository: the root of the
    # repository, from which an example reads a stage file, is an empty folder
    if installed:
        monkeypatch.setattr(refusal_catalogue, "ROOT", tmp_path)
    wrong = {}
    for _, _, table in VOCABULARIES:
        for rule in table:
            catalogue_entry = entry(rule)
            example = EXAMPLES[rule]
            if installed and (example.corpus or example.stages):
                answered = not catalogue_entry.refusal and bool(catalogue_entry.why)
            else:
                answered = bool(catalogue_entry.refusal) and refusal_of(example).rule == rule
            if not (
                catalogue_entry.vocabulary
                and catalogue_entry.operation
                and catalogue_entry.condition
                and answered
            ):
                wrong[rule] = (catalogue_entry.operation, catalogue_entry.why)
    assert wrong == {}


def test_a_name_that_no_vocabulary_holds_has_no_entry():
    # `unread-input` is the rule of a diagnostic
    assert entry("unread-input") is None


# --- the position and the four parts of a refusal under syntax ---


def test_the_refusal_of_the_syntax_example_prints_its_line_with_a_mark_under_its_column():
    example = EXAMPLES["syntax"]
    error = refusal_of(example)
    # line 16 of cons.bl, as the example changes it, is the header of the
    # block `dcsn_to_cntn`, in which the `]` written after ℝ₊₊ is the 40th
    # character:
    # [id=dcsn_to_cntn, (m_d, c : !ctrl @ ℝ₊₊] : !dcsn -> (a : Xa) : !cntn] {
    assert (error.file, error.line, error.column) == ("cons.bl", 16, 40)
    assert str(error).startswith("cons.bl:16:")
    # line 16 of the changed text
    assert text_of(example).splitlines()[15] in str(error)
    # the line is printed indented by four spaces, so the mark stands four
    # places to the right of its column
    assert "\n" + " " * (4 + error.column - 1) + "^" in str(error)


def test_a_syntax_refusal_gives_the_grammars_sentence_as_its_action_and_not_in_its_message():
    error = refusal_of(EXAMPLES["syntax"])
    assert "a side of a block header" in error.write and error.write not in error.message


def test_a_word_the_vocabulary_does_not_hold_is_refused_under_syntax_at_the_word():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(MISSPELLED_WORD)
    error = refused.value
    # the seven characters of `!contrl` stand on line 2 from column 18, and
    # the range ends at column 25
    assert (error.rule, position(error)) == ("syntax", ("t.bl", 2, 18, 2, 25, None))
    assert "!contrl" in error.message


# three texts of the parser that a refusal under `syntax` does not print: the
# opening of the error that the parsing library raises when a step of the
# parsing fails, and the rule `word_type` and the token `TAGBANG` of the
# grammar of the language
PARSER_NAMES = ("Error trying to process rule", "word_type", "TAGBANG")


@pytest.mark.parametrize(
    "example",
    [
        EXAMPLES["syntax"],
        Example(rule="syntax", address=None, words=(), text=MISSPELLED_WORD),
    ],
    ids=["a side closed by a bracket", "a word the vocabulary does not hold"],
)
def test_a_syntax_refusal_prints_neither_the_parsers_error_text_nor_two_names_of_its_grammar(
    example,
):
    error = refusal_of(example)
    assert error.rule == "syntax"
    assert [name for name in PARSER_NAMES if name in str(error)] == []


# Forms that the parser reads and the language gives no meaning, each refused
# under `syntax` where it is written: the text after the `@stage: t` line,
# the line and the column of the refusal, the words of its sentence and the
# words of its action.
FORMS_REFUSED_UNDER_SYNTAX = [
    pytest.param(
        "k : ℝ\n[id=b, (x : ℝ) : !arvl -> (y : ℝ) : !dcsn] {\n    y = (1, 2)[k + 1]\n}\n",
        4,
        9,
        ("`(1, 2)[k + 1]`", "selects by `k + 1`", "a position or a name"),
        "`(1, 2)[1]`",
        id="a computed selector",
    ),
    pytest.param(
        "[id=b, (x[1] : ℝ) : !arvl -> (y : ℝ) : !dcsn] {\n    y = x\n}\n",
        2,
        9,
        ("`x[1]`", "a selection from x", "by its name"),
        "`x[>]`",
        id="a selection on the side of a header",
    ),
    pytest.param(
        "x[1] : ℝ\n",
        2,
        1,
        ("`x[1]`", "a selection from x"),
        "`x : …`",
        id="a selection declared",
    ),
    pytest.param(
        "x : ℝ\nx[1] ~ N(0, 1)\n",
        3,
        1,
        ("`x[1]`", "names its shocks by name"),
        "`x ~ …`",
        id="a selection given a distribution",
    ),
    pytest.param(
        "x : ℝ\nx[~] ~ N(0, 1)\n",
        3,
        1,
        ("`x[~]`", "names its shocks by name"),
        "`x ~ …`",
        id="a name with the decision mark given a distribution",
    ),
    pytest.param(
        "x : ℝ\nz : ℝ\n(x, z[>]) ~ N((0, 0), ((1, 0), (0, 1)))\n",
        4,
        1,
        ("`(x, z[>])`", "`z[>]`", "names its shocks by name"),
        "`(x, z) ~ …`",
        id="a name with the mark of a perch in a joint subject given a distribution",
    ),
    pytest.param(
        "Γ(x : ℝ) := {c : !ctrl | c < x}\n",
        2,
        13,
        ("`{c : !ctrl | c < x}`", "typed by `!ctrl`", "one set"),
        "`{c : ℝ₊ | …}`",
        id="a comprehension binder typed by a role word",
    ),
    pytest.param(
        "γ : ℝ₊, < 2\n",
        2,
        1,
        ("`γ < 2`", "after a comma", "retired"),
        "`ℝ₊ @ (-inf, 2)`",
        id="a bound written after a comma",
    ),
    pytest.param(
        "γ : ℝ₊ @ ℤ\n",
        2,
        1,
        ("`ℝ₊`", "`ℤ`", "are no intervals"),
        "`γ : ℝ₊ @ (0, 1)`",
        id="two sets of one type that are no intervals",
    ),
    pytest.param(
        "γ : {a, b} @ (0, 1)\n",
        2,
        1,
        ("`{a, b}`", "a set of labels"),
        "the one set γ takes its values in",
        id="a set of labels with an interval",
    ),
    pytest.param(
        "(γ, δ) : ℝ₊ × ℝ₊, < 2\n",
        2,
        1,
        ("`< 2`", "after a comma", "retired"),
        "`γ : ℝ₊ @ (-inf, 2)`",
        id="a bound after a comma on two names",
    ),
    pytest.param(
        "(γ, δ) : ℝ₊ × ℝ₊ @ (0, 1)\n",
        2,
        1,
        ("of (γ, δ) carries", "one declared name"),
        "each name on its own line",
        id="several sets on a declaration of two names",
    ),
    pytest.param(
        "[id=b, (x : ℝ) : !dcsn -> (y : ℝ, w : ℝ) : !dcsn] {\n"
        "    y = x :: [id=same]\n    w = x :: [id=same]\n}\n",
        4,
        5,
        ("'b.same'", "the first at t.bl:3:5"),
        "another id",
        id="two lines under one id",
    ),
]


# four texts that a refusal under `syntax` does not print: `@in`, a spelling
# of membership that the language does not read and that no sentence of the
# package writes; `Select(` and `Sym(`, the openings of the printed forms of
# two terms of the package; and `NotImplementedError`, an error of Python
INTERNAL_TEXTS = ("@in", "Select(", "Sym(", "NotImplementedError")


@pytest.mark.parametrize("body, line, column, words, write", FORMS_REFUSED_UNDER_SYNTAX)
def test_a_form_the_parser_reads_but_the_language_does_not_is_refused_where_it_is_written(
    body, line, column, words, write
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text("@stage: t\n" + body)
    error = refused.value
    assert (error.rule, error.file, error.line, error.column) == ("syntax", "t.bl", line, column)
    assert all(word in error.parts.why for word in words), (words, error.parts.why)
    assert write in error.write and "^" in error.parts.what
    assert [text for text in INTERNAL_TEXTS if text in str(error)] == []


# --- the perch marks of a stage file ---


@pytest.mark.parametrize(
    ("listed", "perch"),
    [
        pytest.param("x[~]", "dcsn", id="the decision mark"),
        pytest.param("x[>]", "cntn", id="the continuation mark"),
    ],
)
def test_a_mark_on_a_listing_that_names_a_perch_other_than_the_word_of_its_side_is_refused(
    listed, perch
):
    text = (
        f"[id=arvl_to_dcsn, ({listed} : ℝ) : !arvl -> (y : ℝ) : !dcsn] {{\n    y = {listed}\n}}\n"
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text("@stage: t\n" + text)
    assert (refused.value.rule, refused.value.address) == ("field-perch", "arvl_to_dcsn")
    phrases = (
        f"the mark on {listed} is read as the perch type `!{perch}`",
        "a mark agrees with the perch word of its side",
    )
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


def test_a_name_that_a_line_marks_for_the_decision_perch_where_the_stage_places_none_is_refused():
    text = "[id=arvl_to_dcsn, (k : ℝ) : !arvl -> (y : ℝ) : !dcsn] {\n    y = k[~]\n}\n"
    with pytest.raises(ConstructionError) as refused:
        stage_from_text("@stage: t\n" + text)
    assert (refused.value.rule, refused.value.address) == ("name-in-scope", "arvl_to_dcsn.1")
    assert "k[~], the variable k at the decision perch" in refused.value.message
    assert "k is a variable at the arrival perch" in refused.value.message
    assert refused.value.write == "Write `k[<]` for the arrival variable"


def test_a_top_level_declaration_written_with_the_decision_mark_is_refused():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text("@stage: t\n\nc[~] : ℝ₊₊\n")
    # a top-level item is addressed by its position among the items of the
    # text, counted from 1: the line `@stage: t` is the first item and the
    # declaration the second
    assert (refused.value.rule, refused.value.address) == ("field-perch", "2")
    phrases = (
        "the top-level declaration of c[~] carries a perch mark",
        "a name is marked for a perch only where a block header lists it",
    )
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


# --- the refusals of graph construction beside their acceptances ---


def test_a_variable_defined_twice_in_a_block_is_refused_unless_the_first_is_a_documentation_line():
    example = EXAMPLES["defined-once"]
    error = refusal_of(example)
    assert error.rule == "defined-once"
    # the second definition of W stands on line 4, indented by four spaces
    assert (error.line, error.column) == (4, 5)
    # a documentation line is a line marked `!doc`
    text_with_a_documentation_line = example.text.replace("[id=first, !node]", "[id=first, !doc]")
    assert stage_from_text(text_with_a_documentation_line).name == "t"


def test_the_entry_of_defined_once_gives_the_four_parts_of_the_refusal_of_its_example():
    error = refusal_of(EXAMPLES["defined-once"])
    catalogue_entry = entry("defined-once")
    assert catalogue_entry.where == "t.bl, line 4, column 5 (address 'b.second')"
    assert "W = 2*V[>]" in catalogue_entry.what and "^" in catalogue_entry.what
    assert catalogue_entry.why == error.message
    assert "t.bl:3:5 (term address 'b.first')" in catalogue_entry.why
    assert catalogue_entry.write == error.write
    phrases = ("Remove one of the two definitions of W", "another name", "`!doc`")
    assert [phrase for phrase in phrases if phrase not in catalogue_entry.write] == []


def test_a_derivative_stated_twice_in_one_block_is_refused_at_the_second_line_naming_the_first():
    repeated_line = "    D_{m_d}V = 2*𝑑𝑢(c)              :: [id=marginal2]\n"
    with pytest.raises(ConstructionError) as refused:
        cons_stage_with_a_changed_line(CONS_DERIVATIVE_LINE, CONS_DERIVATIVE_LINE + repeated_line)
    assert (refused.value.rule, refused.value.address) == (
        "defined-once",
        "cntn_to_dcsn.marginal2",
    )
    assert "block 'cntn_to_dcsn' already states D_{m_d}V at" in refused.value.message
    assert "(term address 'cntn_to_dcsn.marginal')" in refused.value.message


# Each address below is the term address of the item that names the set: for
# a top-level item, its order among the items of the consumption stage,
# counting the `@stage` line as the first. The items of that stage before its
# blocks are the `@stage` line, Xm, Xa, ρ, 𝑢, 𝑑𝑢 and Γ, items 1 to 7, so a
# declaration written after ρ is item 5 and a set written after Xa is item 4.
@pytest.mark.parametrize(
    "line_as_written, line_as_changed, address, named_by",
    [
        pytest.param(
            "ρ : [1, inf)\n",
            "ρ : [1, inf)\nn_m : Foo\n",
            "5",
            "the declaration of 'n_m'",
            id="a declaration",
        ),
        pytest.param(
            "(m_d, c : !ctrl @ ℝ₊₊) : !dcsn",
            "(m_d, c : !ctrl @ Foo) : !dcsn",
            "dcsn_to_cntn",
            "the header of block 'dcsn_to_cntn', which types c",
            id="a block header",
        ),
        pytest.param(
            "𝑑𝑢(c : ℝ₊₊) := c^(-ρ)",
            "𝑑𝑢(c : Foo) := c^(-ρ)",
            "6",
            "the argument 'c' of the function '𝑑𝑢'",
            id="an argument of a function",
        ),
        pytest.param(
            "Xa := ℝ₊\n",
            "Xa := ℝ₊\nXq := Xm × Foo\n",
            "4",
            "the definition of the set 'Xq'",
            id="a factor of a product set",
        ),
    ],
)
def test_a_set_the_stage_does_not_define_is_refused_where_it_is_named_with_the_sets_in_scope(
    line_as_written, line_as_changed, address, named_by
):
    with pytest.raises(ConstructionError) as refused:
        cons_stage_with_a_changed_line(line_as_written, line_as_changed)
    assert (refused.value.rule, refused.value.address) == ("name-in-scope", address)
    assert f"{named_by} names the set 'Foo'" in refused.value.message
    assert "the sets in scope here: Xm, Xa" in refused.value.message
    assert "ℝ, ℝ₊, ℝ₊₊, ℤ, ℕ" in refused.value.message


# The addresses are term addresses, counted as in the table above; the
# definition of 𝑑𝑢𝑖𝑛𝑣 and the declaration of n_m written after Γ are items 8
# and 9.
@pytest.mark.parametrize(
    "line_as_written, line_as_changed, address, named_by, function",
    [
        pytest.param(
            "ρ : [1, inf)\n",
            "ρ : [1, inf)\nn_m : 𝑑𝑢\n",
            "5",
            "the declaration of 'n_m'",
            "𝑑𝑢",
            id="a declaration",
        ),
        pytest.param(
            "Xa := ℝ₊\n",
            "Xa := ℝ₊\nXq := Xm × 𝑑𝑢\n",
            "4",
            "the definition of the set 'Xq'",
            "𝑑𝑢",
            id="a factor of a product set",
        ),
        pytest.param(
            "Γ(x : ℝ₊₊) := (0, x]\n",
            "Γ(x : ℝ₊₊) := (0, x]\n𝑑𝑢𝑖𝑛𝑣 := Inv(𝑑𝑢)\nn_m : 𝑑𝑢𝑖𝑛𝑣\n",
            "9",
            "the declaration of 'n_m'",
            "𝑑𝑢𝑖𝑛𝑣",
            id="a declaration by a function defined as an inverse",
        ),
    ],
)
def test_a_function_of_the_stage_written_where_a_set_stands_is_refused_naming_its_definition(
    line_as_written, line_as_changed, address, named_by, function
):
    with pytest.raises(ConstructionError) as refused:
        cons_stage_with_a_changed_line(line_as_written, line_as_changed)
    assert (refused.value.rule, refused.value.address) == ("name-in-scope", address)
    assert (
        f"{named_by} names the set {function!r}, which the stage defines as a function at"
        in refused.value.message
    )
    assert "and as no set" in refused.value.message


def test_a_call_to_a_function_the_file_does_not_declare_is_recorded_as_a_condition():
    stage = cons_stage_with_a_changed_line(
        CONS_DERIVATIVE_LINE, CONS_DERIVATIVE_LINE.replace("𝑑𝑢(c)", "𝑓𝑜𝑜(c)")
    )
    assert "external-callable-signature-and-provider" in {
        obligation.condition for obligation in stage.obligations()
    }


def test_a_derivative_of_a_branch_value_is_taken_only_in_the_coordinates_of_that_branch():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(branching_text_with_a_derivative_line("D_{a_r}V_w[>]"))
    assert (refused.value.rule, refused.value.address) == (
        "derivative-coordinate",
        "cntn_to_dcsn.marginal",
    )
    assert (
        "names 'a_r', which is no state coordinate of the branch 'work' of the cntn perch"
        in refused.value.message
    )
    assert (
        "the coordinates of the branch 'work' of the cntn perch are a_w" in refused.value.message
    )
    assert stage_from_text(branching_text_with_a_derivative_line("D_{a_w}V_w[>]")).name == "t"


def test_a_value_candidate_is_admitted_only_where_an_upper_envelope_compares_it():
    value_candidate = GRID_LINE + "    v[>] = 𝑢(c[>]) + V[>]    :: [id=cand_value]\n"
    envelope = "    c = upper_env(m[>], c[>], v[>])    :: [id=envelope]\n"
    with_envelope = INVERSE_EULER.replace(GRID_LINE, value_candidate).replace(
        IDENTIFICATION, envelope
    )
    assert stage_from_text(with_envelope).name == "t"
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(INVERSE_EULER.replace(GRID_LINE, value_candidate))
    assert (refused.value.rule, refused.value.address) == (
        "candidate-coordinate",
        "policy.cand_value",
    )
    assert "writes v[>], a candidate of 'v'" in refused.value.message
    assert "no upper envelope of block 'policy' compares it" in refused.value.message


def test_the_grid_line_reads_the_candidate_of_the_control_and_needs_no_reader_itself():
    closed_form_line = "    c = 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>])     :: [id=closed]\n"
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(INVERSE_EULER.replace(GRID_LINE + IDENTIFICATION, closed_form_line))
    assert (refused.value.rule, refused.value.address) == ("candidate-read", "policy.InvEuler")
    # the Evaluation reads the grid line as the knots of the policy
    assert stage_from_text(INVERSE_EULER.replace(IDENTIFICATION, closed_form_line)).name == "t"


@pytest.mark.parametrize(
    "block, address, first",
    [
        pytest.param(
            "[id=value2, (V[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
            "    V = 2*𝑢(c) + V[>]    :: [id=value]\n}\n",
            "value2",
            "cntn_to_dcsn",
            id="a second backward block writing the value",
        ),
        pytest.param(
            "[id=step2, (m, c : !ctrl @ ℝ₊₊) : !dcsn -> (a : ℝ₊) : !cntn] {\n    a = m - 2*c\n}\n",
            "step2",
            "dcsn_to_cntn",
            id="a second forward block writing the saving",
        ),
    ],
)
def test_a_second_block_writing_a_variable_between_the_same_perches_is_refused(
    block, address, first
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(INVERSE_EULER + block)
    assert (refused.value.rule, refused.value.address) == ("one-builder-per-output", address)
    assert f"which block '{first}' already writes" in refused.value.message


def test_a_forward_graph_the_construction_refused_names_its_file_its_position_and_its_rule():
    with pytest.raises(NotConstructed) as refused:
        stage_from_text(STAGE_WITH_A_DISTRIBUTION_THE_PACKAGE_DOES_NOT_ADMIT).builder.fwd.list()
    error = refused.value
    # the distribution `z ~ Weird(0.2, 0.8)` stands on line 3
    assert (error.stage, error.address, error.rule, error.line, error.column) == (
        "opaque_law",
        "t.bl:3",
        "not-constructed",
        3,
        1,
    )
    assert str(error).startswith(
        "t.bl:3:1-3:20: the forward measures are not constructed: the distribution of z "
        "is written with the family 'Weird'"
    )
    assert str(error).endswith("(address 't.bl:3'; rule not-constructed)")


def test_a_refusal_with_no_position_and_no_address_ends_its_text_with_its_rule():
    named = NotConstructed("no forward builder", rule="not-constructed")
    assert str(named).endswith("(rule not-constructed)")


# Two stage texts after their `@stage: t` line, each with a line `LINE` that
# the rows below replace: two functions 𝑓 and 𝑔 and a parameter β, read in
# the line of a forward block, which is line 6 of the file; and a shock y,
# read in the value statement of a backward block, which is line 11 of the
# file.
FUNCTIONS_AND_A_FORWARD_LINE = (
    "𝑓(x : ℝ₊) := x + 1\n𝑔(x : ℝ × ℝ) := x[1]\nβ : ℝ₊₊\n"
    "[id=b, (v : ℝ₊) : !arvl -> (w : ℝ₊) : !dcsn] {\n    w = LINE\n}\n"
)


SHOCK_AND_A_VALUE_LINE = (
    "y : ℝ\ny ~ N(0, 1)\n"
    "[id=arvl_to_dcsn, (k : ℝ) : !arvl -> (k_d : ℝ) : !dcsn] {\n    k_d = k\n}\n"
    "[id=dcsn_to_cntn, (k_d, y) : !dcsn -> (a : ℝ) : !cntn] {\n    a = k_d + y\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = LINE\n}\n"
    "[id=dcsn_to_arvl, V : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n    V[<] = V\n}\n"
)


# The faults found when a line is typed, each refused at the line under its
# rule: the text after the `@stage: t` line, the rule, the line and the words
# of the sentence.
TYPING_REFUSALS = [
    pytest.param(
        FUNCTIONS_AND_A_FORWARD_LINE.replace("LINE", "𝑓 + 1"),
        "well-typed",
        6,
        ("`𝑓` is a function", "`𝑓 + 1` reads it as a number", "`𝑓(…)`"),
        id="a function used as a number",
    ),
    pytest.param(
        SHOCK_AND_A_VALUE_LINE.replace("LINE", "E_{y, y}(V[>])"),
        "declared-once",
        11,
        ("`E_{y, y}(V[>])` names y twice", "`E_{y}(…)`"),
        id="a binder named twice",
    ),
    pytest.param(
        FUNCTIONS_AND_A_FORWARD_LINE.replace("LINE", "Inv(β)"),
        "well-typed",
        6,
        ("`Inv(β)` inverts a number", "one function"),
        id="Inv of a number",
    ),
    pytest.param(
        FUNCTIONS_AND_A_FORWARD_LINE.replace("LINE", "𝑔(v)"),
        "well-typed",
        6,
        ("argument 1 of the call to 𝑔 is a number", "a tuple of values"),
        id="a function of a pair applied to a number",
    ),
    pytest.param(
        FUNCTIONS_AND_A_FORWARD_LINE.replace("LINE", "𝑓"),
        "well-typed",
        6,
        ("the right side of `w = 𝑓` is a function", "the left side a number"),
        id="the two sides of a line of two kinds",
    ),
    pytest.param(
        "[id=b, (d : {keep, adjust}) : !dcsn -> (y : ℝ) : !dcsn] {\n    y = d + 1\n}\n",
        "well-typed",
        3,
        ("`d` is a label", "`d + 1` reads it as a number"),
        id="arithmetic on a label",
    ),
]


@pytest.mark.parametrize("body, rule, line, words", TYPING_REFUSALS)
def test_a_fault_found_when_a_line_is_typed_is_refused_at_the_line_under_its_rule(
    body, rule, line, words
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text("@stage: t\n" + body)
    error = refused.value
    # each line is indented by four spaces, so it begins at column 5
    assert (error.rule, error.line, error.column) == (rule, line, 5), (error.rule, error.line)
    assert all(word in error.message for word in words), (words, error.message)
    # two texts that a refusal of a fault of a line does not hold, since no
    # code of the package writes either: a fault of a line is refused with a
    # sentence of the package
    assert "requires scalar operands" not in error.message and "task file" not in error.message


# --- the refusals of supplied numerical objects ---

# Each refusal below falls under the rule supplied-result. A test whose call
# of supply is accepted binds a stage of its own, since supply and discard
# attach to the stage that they are called on.


@pytest.mark.parametrize(
    ("call", "read"),
    [
        pytest.param(
            lambda stage: stage.dcsn["c"].func(2.0), 'stage.dcsn["c"].func', id="a function"
        ),
        pytest.param(
            lambda stage: stage.dcsn["V"].d["m"].func(2.0),
            'stage.dcsn["V"].d["m"].func',
            id="a derivative",
        ),
    ],
)
def test_a_call_with_nothing_supplied_is_refused_at_its_read_naming_the_key_that_supply_takes(
    buffer_stock, call, read
):
    with pytest.raises(ConstructionError) as refused:
        call(buffer_stock)
    assert (refused.value.rule, refused.value.address) == ("supplied-result", read)
    assert refused.value.message == (
        "No numerical object was supplied at this item. "
        f"The object is supplied by stage.supply, with {read} as the key."
    )


def test_a_read_of_paths_with_nothing_supplied_is_refused_at_the_variable(buffer_stock):
    with pytest.raises(ConstructionError) as refused:
        buffer_stock.cntn["V"].val.num
    assert (refused.value.rule, refused.value.address) == (
        "supplied-result",
        "buffer_stock:cntn:V",
    )
    assert refused.value.message == "No numerical object was supplied at this item."


@pytest.mark.parametrize(
    ("bind", "missing"),
    [
        pytest.param(lambda stage: stage, ["parameters", "methods", "settings"], id="symbolic"),
        pytest.param(
            lambda stage: stage.bind(PERFECT_FORESIGHT_CALIBRATION),
            ["methods", "settings"],
            id="parameters bound",
        ),
    ],
)
def test_supply_refuses_a_stage_that_lacks_a_layer_and_names_it(perfect_foresight, bind, missing):
    stage = bind(perfect_foresight)
    with pytest.raises(ConstructionError) as refused:
        stage.supply({stage.cntn["V"].func: abs})
    assert (refused.value.rule, refused.value.address) == ("supplied-result", "supply")
    named = re.findall(r"its (\w+) \(stage = stage\.bind\((\w+)\)\)", refused.value.message)
    assert named == [(layer, layer) for layer in missing]


def test_supply_refuses_a_policy_value_that_is_not_a_function_on_its_coordinates():
    stage = methodized_by(stage_from_text(JOINT_CHOICE, "joint.bl"), LINEAR_EVALUATION)
    stage = stage.bind({}).bind({})
    with pytest.raises(ConstructionError) as refused:
        stage.supply({stage.dcsn["u"].func: (0, 0)})
    assert (refused.value.rule, refused.value.address) == (
        "supplied-result",
        "joint_choice:dcsn:u",
    )
    assert "requires a representing function on (x_d)" in refused.value.message


def test_supply_refuses_samples_on_one_path_that_differ_in_their_histories(
    perfect_foresight_explicit,
):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    sample = PopulationSample(np.array([[-2.0, -1.0]]), ("first",), (0, 1), (1.0,))
    other = PopulationSample(np.array([[1.0, 2.0]]), ("second",), (0, 1), (1.0,))
    with pytest.raises(ConstructionError) as refused:
        stage.supply({stage.cntn["V"].var: sample, stage.cntn["a"].var: other})
    assert (refused.value.rule, refused.value.address) == (
        "supplied-result",
        "perfect_foresight:cntn:a",
    )
    assert "share dates, history order and weights" in refused.value.message
    assert stage.result_record is None


def test_a_branching_builder_matrix_requires_all_labelled_destination_grids(tenure):
    stage = methodized_by(tenure, LINEAR_EVALUATION).bind(TENURE_CALIBRATION).bind({})
    pair = ("dcsn", "cntn")
    matrix = TransitionMatrix(
        np.array([[0.6, 0.1, 0.2]]),
        ((2.0, 1.0, 0.0),),
        {"keep": ((1.0, 1.0, 0.0), (2.0, 1.0, 0.0)), "adjust": ((3.0, 0.0),)},
        ("a_d", "h_d", "z_d"),
        {"keep": ("w_kp", "h_kp", "z_kp"), "adjust": ("w_adj", "z_adj")},
        "point allocation",
        "rows",
        "finite mass",
    )
    omitted = replace(matrix, target_grid={"keep": matrix.target_grid["keep"]})
    with pytest.raises(ConstructionError) as refused:
        stage.supply({stage.builder[pair]: omitted})
    assert (refused.value.rule, refused.value.address) == ("supplied-result", "dcsn_to_cntn")
    assert "labels keep, adjust" in refused.value.message
    stage.supply({stage.builder[pair]: matrix})
    assert stage.builder[pair].tmat is matrix


def test_supply_trellis_refuses_to_reuse_a_run_after_a_change_to_the_connectors(
    perfect_foresight_explicit,
):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    base = accrete({"periods": [], "inter_connectors": []}, {"stages": {"cons": stage}})
    supplied = supply_trellis(base, {(0, "cons", stage.cntn["V"].func): abs})
    supplied["periods"][0]["connectors"].append({})
    with pytest.raises(ConstructionError) as refused:
        supply_trellis(supplied)
    assert (refused.value.rule, refused.value.address) == ("supplied-result", "supply_trellis")
    assert refused.value.message == (
        "Cannot reuse this run after a change to the connectors in period 0."
    )


def test_discard_refuses_a_reading_never_supplied_and_keeps_the_supplied_function(
    perfect_foresight_explicit,
):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    function = stage.cntn["V"].func
    stage.supply({function: abs})
    # the value function is supplied and the assets are not, so that the
    # refusal shows that discard checks each reading that it names before it
    # releases any
    with pytest.raises(ConstructionError) as refused:
        stage.discard(function, stage.cntn["a"].var)
    assert (refused.value.rule, refused.value.address) == (
        "supplied-result",
        "perfect_foresight:cntn:a",
    )
    assert refused.value.message == "No numerical object was supplied at this item."
    assert function(-2) == 2


# --- the related locations of a refusal ---

# A related location is a `Location` of the field `related` of a refusal: an
# earlier item or a file that the refusal names beside the item it stands
# at, under a role that says what it is: `original declaration` for the
# earlier of two items written twice, `rejected setting` for the key of a
# settings file and `settings source` for the settings file itself. The
# refusal prints each related location on a line of its own after its
# sentence.


# The four refusals of the union of a stage file with a methods file, each
# raised at the later item and naming the earlier one as its original
# declaration: the rule, the file, the range and the address of the later
# item, and the file and the address of the earlier item. The later items
# stand in the methods file m.bl of each example of `bellman.refusal_examples`:
# `policy.method : !valuemax` on line 2 from column 29; the branch
# `[label=rent, …]` from line 3, column 5 to line 5, column 6; `V : ℝ @ !vlu`
# on line 2 from column 26; and `@methods: port`, of fourteen characters, on
# line 1 from column 1. Each range ends one column after its last character.
@pytest.mark.parametrize(
    "rule, later, file, address",
    [
        pytest.param(
            "declared-twice",
            ("m.bl", 2, 29, 2, 54, "policy.policy.method"),
            "m.bl",
            "policy.method",
            id="declared-twice",
        ),
        pytest.param(
            "label-not-in-parent",
            ("m.bl", 3, 5, 5, 6, "dcsn_to_cntn.rent"),
            "t.bl",
            "dcsn_to_cntn",
            id="label-not-in-parent",
        ),
        pytest.param(
            "type-conflict",
            ("m.bl", 2, 26, 2, 38, "cntn_to_dcsn.out.V"),
            "t.bl",
            "cntn_to_dcsn.out.V",
            id="type-conflict",
        ),
        pytest.param(
            "metadata-mismatch",
            ("m.bl", 1, 1, 1, 15, "1"),
            "t.bl",
            "1",
            id="metadata-mismatch",
        ),
    ],
)
def test_a_refusal_of_a_methods_file_names_the_earlier_item_as_its_original_declaration(
    rule, later, file, address
):
    error = refusal_of(EXAMPLES[rule])
    assert (error.rule, position(error)) == (rule, later)
    (earlier,) = error.related
    assert (earlier.role, earlier.file, earlier.address) == ("original declaration", file, address)
    assert None not in (earlier.line, earlier.column, earlier.end_line, earlier.end_column)
    assert f"{earlier.file}:{earlier.line}:{earlier.column} (term address {address!r})" in (
        error.message
    )
    assert str(error).splitlines()[0].endswith(f"(address {later[-1]!r}; rule {rule})")
    assert f"\n  {earlier}" in str(error)


def test_a_refusal_prints_its_original_declaration_and_then_its_action_on_lines_of_their_own():
    error = refusal_of(EXAMPLES["metadata-mismatch"])
    # the line `@stage: cons`, of twelve characters, stands from column 1 to
    # column 13 of line 1
    assert tuple(error.related[0]) == ("original declaration", "t.bl", 1, 1, 1, 13, "1")
    assert error.write == "Write `@methods: cons`"
    assert str(error).endswith(
        "\n  original declaration: t.bl:1:1-1:13 (address '1')\n  write: Write `@methods: cons`"
    )


def test_a_key_written_twice_in_a_trellis_file_is_refused_at_the_second_naming_the_first(
    tmp_path,
):
    trellis = tmp_path / "trellis.yml"
    trellis.write_text(
        f"periods:\n  - stages:\n      cons: {{stage: {ROOT / CORPUS['cons']}}}\n"
        "    connectors: []\nperiods: []\ninter_connectors: []\n",
        encoding="utf-8",
    )
    with pytest.raises(FactoryError) as refused:
        load_trellis(trellis)
    error = refused.value
    # the second key `periods` stands on line 5, the first on line 1
    assert (error.rule, error.file, error.line, error.column, error.address) == (
        "trellis-file-shape",
        str(trellis),
        5,
        1,
        "periods",
    )
    assert tuple(error.related[0]) == (
        "original declaration",
        str(trellis),
        1,
        1,
        None,
        None,
        "periods",
    )
    assert str(error).startswith(
        f"{trellis}:5:1: address 'periods': the key 'periods' is written twice"
    )
    assert str(error).endswith(f"\n  original declaration: {trellis}:1:1 (address 'periods')")


def test_a_setting_outside_its_set_is_refused_at_its_declaration_naming_its_key_in_the_file(
    tmp_path, stage_with_one_addition
):
    example = EXAMPLES["setting-outside-set"]
    stage = stage_with_one_addition(text_of(example), example.additions[0][1])
    settings = tmp_path / "settings.yml"
    settings.write_text(SETTINGS_OUTSIDE_THE_SET, encoding="utf-8")
    with pytest.raises(ConstructionError) as refused:
        configure(stage, settings)
    error = refused.value
    # a_min is declared on line 3 of the methods file
    assert (error.rule, error.file, error.line, error.address) == (
        "setting-outside-set",
        "methods.bl",
        3,
        "methods.bl:3",
    )
    assert tuple(error.related[0]) == (
        "rejected setting",
        str(settings),
        3,
        3,
        None,
        None,
        "a_min",
    )


def test_after_a_refused_configuration_a_file_without_a_value_is_refused_naming_that_file(
    tmp_path, stage_with_one_addition
):
    example = EXAMPLES["setting-outside-set"]
    stage = stage_with_one_addition(text_of(example), example.additions[0][1])
    settings = tmp_path / "settings.yml"
    settings.write_text(SETTINGS_OUTSIDE_THE_SET, encoding="utf-8")
    with pytest.raises(ConstructionError):
        configure(stage, settings)
    unvalued_settings_file = tmp_path / "unvalued.yml"
    unvalued_settings_file.write_text("settings:\n  a_min: 0.0\n  a_max: 20.0\n", encoding="utf-8")
    # a stage that refused one settings file keeps none of its values
    with pytest.raises(ConstructionError) as refused:
        configure(stage, unvalued_settings_file)
    assert refused.value.rule == "setting-unvalued"
    assert tuple(refused.value.related[0]) == (
        "settings source",
        str(unvalued_settings_file),
        None,
        None,
        None,
        None,
        None,
    )


GRID_WITH_VALUEMAX = GRID_STAGE + "cntn_to_dcsn.method : !valuemax\n"
GRID_WITH_JOINT_SHOCK = GRID_WITH_VALUEMAX + "(y,z) ~ N((0,0),((1,0),(0,1)))\n"


@pytest.mark.parametrize(
    ("stage_text", "grid_entry", "address", "phrase"),
    [
        pytest.param(
            GRID_WITH_VALUEMAX,
            "cntn_to_dcsn.grid : !Points(nodes=Γ_c)",
            "cntn_to_dcsn",
            "names 'Γ_c' as its points",
            id="correspondence",
        ),
        pytest.param(
            GRID_WITH_VALUEMAX,
            "cntn_to_dcsn.grid : !Cartesian(m=(B, hi, n))",
            "cntn_to_dcsn",
            "names 'B'",
            id="set as bound",
        ),
        pytest.param(
            GRID_WITH_VALUEMAX + "r : ℝ\n",
            "cntn_to_dcsn.grid : !Cartesian(m=r)",
            "cntn_to_dcsn",
            "names 'r'",
            id="parameter as nodes",
        ),
        pytest.param(
            GRID_WITH_VALUEMAX,
            "cntn_to_dcsn.grid : !Points(nodes=c)",
            "cntn_to_dcsn",
            "names 'c' as its points",
            id="a header variable",
        ),
        pytest.param(
            KEPT_BOUND.replace("[id=policy, (W[>])", "[id=policy, (W[>], L)"),
            "policy.grid : !Cartesian(m=(L + Γ_c, hi, n))",
            "policy",
            "writes the expression L + Γ_c",
            id="expression",
        ),
        pytest.param(
            GRID_WITH_VALUEMAX + "y ~ N(0, 1)\n",
            "cntn_to_dcsn.grid : !Cartesian(m=(y, hi, n))",
            "cntn_to_dcsn",
            "the factor m=(y, hi, n) of the grid names 'y'",
            id="undrawn shock",
        ),
        pytest.param(
            GRID_WITH_JOINT_SHOCK,
            "cntn_to_dcsn.grid : !Cartesian(m=y)",
            "cntn_to_dcsn",
            "the factor m=y of the grid names 'y'",
            id="joint shock first",
        ),
        pytest.param(
            GRID_WITH_JOINT_SHOCK,
            "cntn_to_dcsn.grid : !Points(nodes=z)",
            "cntn_to_dcsn",
            "names 'z' as its points",
            id="joint shock second",
        ),
    ],
)
def test_a_declared_grid_refuses_a_name_that_cannot_become_a_setting(
    stage_text, grid_entry, address, phrase
):
    record = {
        "stage": {"text": stage_text + grid_entry + "\n", "origin": "stage.bl"},
        "calibration": {},
        "methods": [],
        "settings": {},
    }
    syntactic = {"periods": [{"stages": {"t": record}, "connectors": []}], "inter_connectors": []}
    with pytest.raises(ConstructionError) as standalone:
        Stage(record)
    with pytest.raises(ConstructionError) as occurrence:
        specify_trellis(syntactic, kinds=())
    for refusal in (standalone.value, occurrence.value):
        assert (refusal.rule, refusal.address) == ("grid-setting-declared", address)
        assert phrase in refusal.message


def test_an_empty_methods_step_requires_the_settings_named_by_the_declared_grid():
    record = {
        "stage": {"text": text_of(EXAMPLES["setting-outside-set"]), "origin": "t.bl"},
        "calibration": {},
        "methods": [],
        "settings": {},
    }
    syntactic = {"periods": [{"stages": {"t": record}, "connectors": []}], "inter_connectors": []}
    stage = Stage(record).bind({})
    calibrated = specify_trellis(syntactic, None, ("calibration",))
    with pytest.raises(ConstructionError) as standalone:
        stage.bind([])
    with pytest.raises(ConstructionError) as occurrence:
        methodize_trellis(calibrated, syntactic)
    for refusal in (standalone.value, occurrence.value):
        assert (refusal.rule, refusal.address) == ("grid-setting-declared", "policy")
        assert "the factor a=(a_min, a_max, n_a) of the grid names 'a_min'" in refusal.message
    assert occurrence.value.__notes__ == [
        "Affected stage occurrences: periods[0].stages['t']",
        "Binding kind: methods",
    ]


def test_a_trellis_record_whose_setting_lies_outside_its_set_is_refused_naming_its_key(
    tmp_path,
):
    example = EXAMPLES["setting-outside-set"]
    settings = tmp_path / "settings.yml"
    settings.write_text(SETTINGS_OUTSIDE_THE_SET, encoding="utf-8")
    (tmp_path / "t.bl").write_text(text_of(example), encoding="utf-8")
    (tmp_path / "methods.bl").write_text(example.additions[0][1], encoding="utf-8")
    trellis_file = tmp_path / "bound.yml"
    trellis_file.write_text(
        "periods:\n  - stages:\n"
        "      t: {stage: t.bl, methods: methods.bl, settings: settings.yml}\n"
        "    connectors: []\ninter_connectors: []\n",
        encoding="utf-8",
    )
    with pytest.raises(ConstructionError) as refused:
        specify_trellis(load_trellis(trellis_file))
    assert (refused.value.rule, refused.value.address) == (
        "setting-outside-set",
        f"{tmp_path / 'methods.bl'}:3",
    )
    assert tuple(refused.value.related[0]) == (
        "rejected setting",
        str(settings),
        3,
        3,
        None,
        None,
        "a_min",
    )


def test_a_typing_of_the_derivative_operator_is_refused_over_the_range_of_its_entry():
    error = refusal_of(EXAMPLES["no-method-for-derivative"])
    # the entry, of eighteen characters, stands from column 1 to column 19;
    # its term address, 7, counts the items of the stage with the typing
    # entries after the blocks: the `@stage` line, β, the four blocks, then
    # the entry
    assert (error.rule, position(error)) == (
        "no-method-for-derivative",
        ("t.bl", 3, 1, 3, 19, "7"),
    )


def test_a_method_typed_twice_at_one_task_is_refused_at_the_second_naming_the_first():
    error = refusal_of(EXAMPLES["component-typed-twice"])
    # line 10 reads `    | evaluate.method : !Linear | evaluate[V].method :
    # !pchip] {`: the first typing, of 25 characters, stands from column 7 to
    # column 32, and the second, of 27 characters, from column 35 to column 62
    assert position(error) == ("t.bl", 10, 35, 10, 62, "cntn_to_dcsn.evaluate[V].method")
    assert tuple(error.related[0]) == (
        "original declaration",
        "t.bl",
        10,
        7,
        10,
        32,
        "cntn_to_dcsn.evaluate.method",
    )
    assert "at t.bl:10:7 and by" in error.message


def test_an_expectation_binder_already_bound_where_it_stands_is_refused_at_its_declaration():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text("@stage: t\nz ~ N(0,1)\nw ~ N(E_{z}(E_{z}(z)), 1)\n")
    error = refused.value
    # the declaration of w is the third item of the file, on its third line,
    # counting the `@stage` line as the first
    assert (error.rule, error.address, error.line) == ("declared-once", "3", 3)
    assert "binds 'z', a name already bound where it stands" in error.message


# --- the action of a refusal and the command line ---


def test_the_refusal_of_a_state_in_a_backward_header_writes_the_header_without_it():
    error = refusal_of(EXAMPLES["header-coordinate"])
    assert (
        error.write == "Remove x_d from the header: `(V[>] : ℝ @ !vlu) -> (V : ℝ @ !vlu) : !dcsn`"
    )


def test_the_command_line_prints_a_refusal_as_its_first_line_and_then_its_action(tmp_path):
    example = EXAMPLES["header-coordinate"]
    file = tmp_path / "t.bl"
    file.write_text(text_of(example), encoding="utf-8")
    error = refusal_of(example)
    out = io.StringIO()
    # `main` is the function that `python -m bellman` runs
    with redirect_stdout(out):
        assert main([str(file)]) == 1
    first, *after = out.getvalue().splitlines()
    # the refused block `cntn_to_dcsn` stands from line 5, column 1 to line
    # 7, column 2
    assert first == (
        f"{file}:5:1-7:2: {error.message} (address 'cntn_to_dcsn'; rule header-coordinate)"
    )
    assert after == [f"  write: {error.write}"]
