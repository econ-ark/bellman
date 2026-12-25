"""The grammar of a stage file: what the parser reads, what the lowering makes
of it and the printer writes back, and where the parser, the lowering or the
elaboration refuses a text."""

import functools
import importlib.util
import json
import os
import re
import subprocess
import sys

import pytest
from lark.exceptions import LexError, UnexpectedInput
from stage_builders import differing_sections, stage_from_text
from stage_texts import INPUT_SIDE_WITH_THE_CONTROL, changed, corpus_text
from two_sets import one_row_by_default

from bellman.refusals import ConstructionError
from bellman.stage import to_source
from bellman.syntax import terms
from bellman.syntax.lower import parse_with_spans, to_json
from bellman.syntax.parse import build_parser
from bellman.syntax.walk import nodes

# a stage whose policy maximizes over a feasible set with a complementarity
# clause; `{rp}` is the set of the argument of Γ, and `{sep}` the sign
# between the control and its feasible set in the binder of the maximization
MAXIMIZATION_STAGE = """@stage: t

b : ℝ₊
Γ(x : {rp}) := (0, x]

[id=pol, (b) -> (c : ℝ₊₊)] {{
    c = argmax_{{cp {sep} Γ(b)}}(u(cp)) ⟂ b >= 0    :: [id=optimality, !doc]
}}

[id=g, V : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {{
    V[<] = V
}}
"""


INEQUALITY_STAGE = """@stage: t

b : ℝ₊

[id=pol, (V[>] : ℝ @ !vlu, b) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c[>] <= duinv(D_{b}V[>]) ⟂ b >= 0 :: [id=InvEuler]
    c    = c[>]                       :: [id=cons_choice]
}
"""


# a stage whose variables at the decision perch are written with the decision
# perch mark `[~]`
MARKED_STAGE = """@stage: t

V : ℝ

[id=policy, (V[>] : ℝ @ !vlu, a) : !cntn -> (c[~] : ℝ₊₊ @ !ctrl) : !dcsn] {
    c[>] = 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>])  :: [id=InvEuler]
    c[~] = c[>]                :: [id=cons_choice]
}
[id=dcsn_to_arvl, (V[~]) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    V[<] = V[~]
}
"""


# a stage with one line in its block `b`, written with `{selected}` on the
# right of its equation
SELECTION_STAGE = "@stage: t\n\n[id=b, (v) : !cntn -> (w) : !dcsn] {{\n    w = {selected}\n}}\n"


EXTENDED_REAL_STAGE = """@stage: t

V : {ty} @ !vlu
q : ℝ₊

[id=b, (v : {ty} @ !vlu, c) : !cntn -> (w : ℝ₊) : !dcsn] {{
    w = v + c
}}
"""


# an interval `{shape}` written in a declaration, on the input side of a
# block and in the binder of a function
INTERVAL_IN_A_DECLARATION = """@stage: t

p : {shape}
q : ℝ₊
"""


INTERVAL_ON_A_SIDE = """@stage: t

[id=b, (v : {shape} @ !vlu, c) : !cntn -> (w : ℝ₊) : !dcsn] {{
    w = v + c
    c = w - v
}}
"""


INTERVAL_IN_A_BINDER = """@stage: t

k : ℝ₊

[id=b, (v : ℝ₊, c) -> (w : ℝ₊)] {{
    𝑓(x : {shape}) := x + k
    w = 𝑓(v)
}}
"""


# the feasible set of the smooth-ambiguity stage `sa_savings`, the consumption
# levels c in ℝ₊₊ below the resources x, written by comprehension
COMPREHENSION = "Γ(x : ℝ₊₊) := {c : ℝ₊₊ | c < x}"


# the retiree stage whose state set is defined once by name with the
# parameter ā as its upper endpoint; `{definition}` is the body after `:=`
NAMED_SET = """@stage: retiree

β : (0,1)
r : ℝ
ā : ℝ₊₊
Xa := {definition}

𝑢(c : ℝ₊₊) := log(c)
Γ(x : Xa) := (0, (1+r)*x]

[id=arvl_to_dcsn, (a_r : Xa) : !arvl -> (a_d : Xa) : !dcsn] {{
    a_d = a_r                                                  :: [id=assets]
}}

[id=dcsn_to_cntn, (a_d, c : ℝ₊₊ @ !ctrl) : !dcsn -> (a_rr : Xa) : !cntn] {{
    a_rr = (1+r)*a_d - c                                       :: [id=savings]
}}

[id=cntn_to_dcsn, (V[>] : [-inf, inf) @ !vlu, c) : !cntn -> (V : [-inf, inf) @ !vlu) : !dcsn] {{
    V = 𝑢(c) + β*V[>]                                          :: [id=value]
}}

[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : [-inf, inf) @ !vlu) : !arvl] {{
    V[<] = V                                                   :: [id=value]
}}

[id=policy, (V[>]) : !cntn -> (c) : !dcsn] {{
    c = argmax_{{c : Γ(a_d)}}(𝑢(c) + β*V[>])                     :: [id=choice]
}}
"""


# the node by which the encoding names the set Xa
NAMED_XA = {"__class__": "Named", "name": "Xa"}


def inline_form(definition):
    """The stage of `NAMED_SET` with the interval written at each use of `Xa`
    and a comment in place of the definition line, keeping its line numbers."""
    return (
        NAMED_SET.format(definition=definition)
        .replace(f"Xa := {definition}", "# the interval is written at each use")
        .replace(": Xa", f": {definition}")
    )


def assignment_statement(line):
    """The `Statement` item the lowering makes of one definition line written
    after a declaration of ā."""
    return parse_with_spans(f"@stage: t\n\nā : ℝ₊₊\n{line}\n").term.items[2]


def core_of_the_item_after_the_metadata(line):
    """The core of the item the lowering makes of one line written after the
    metadata line of a stage file."""
    return parse_with_spans(f"@stage: t\n\n{line}\n").term.items[1].core


def encoding_document(stage):
    """The stage encoding as the JSON document it is written as."""
    return json.loads(json.dumps(stage.encoding(), default=str))


def encoding_with_the_name_replaced(document, name_node, term):
    """The encoding with every occurrence of the node `name_node` replaced by
    the term it is defined as."""
    if isinstance(document, dict):
        if document == name_node:
            return json.loads(json.dumps(term))
        return {
            key: encoding_with_the_name_replaced(value, name_node, term)
            for key, value in document.items()
        }
    if isinstance(document, list):
        return [encoding_with_the_name_replaced(value, name_node, term) for value in document]
    return document


@pytest.fixture(scope="module")
def named_set_stage():
    """`named_set_stage(definition)`: the stage of `NAMED_SET` that defines
    Xa as `definition`, elaborated once for each definition."""
    return functools.cache(
        lambda definition: stage_from_text(NAMED_SET.format(definition=definition))
    )


@pytest.fixture(scope="module")
def inline_set_stage():
    """`inline_set_stage(definition)`: the stage of `inline_form(definition)`,
    elaborated once for each definition."""
    return functools.cache(lambda definition: stage_from_text(inline_form(definition)))


# the names that would collide with the spelling of an identity, each as the
# stage text that writes it, the address the refusal names and a phrase of
# its message
COLLIDING_NAMES = {
    "a variable named result": (
        "@stage: t\n[id=b, (x : ℝ) : !dcsn -> (result : ℝ) : !dcsn] {\n    result = x\n}\n",
        "b",
        "the variable 'result'",
    ),
    "a block named merged": (
        "@stage: t\n[id=merged, (x : ℝ) : !dcsn -> (y : ℝ) : !dcsn] {\n    y = x\n}\n",
        "merged",
        "the block id 'merged'",
    ),
    "a variable named declared": (
        "@stage: t\n[id=b, (x : ℝ) : !dcsn -> (declared : ℝ) : !dcsn] {\n    declared = x\n}\n",
        "b",
        "the variable 'declared'",
    ),
    "a statement named merged": (
        "@stage: t\n[id=b, (x : ℝ) : !dcsn -> (y : ℝ) : !dcsn] {\n    y = x :: [id=merged]\n}\n",
        "b.merged",
        "the statement id 'merged'",
    ),
    "a stage name with a colon": (
        "@stage: t:u\n[id=b, (x : ℝ) : !dcsn -> (y : ℝ) : !dcsn] {\n    y = x\n}\n",
        "1",
        "the stage name 't:u'",
    ),
}


# a stage with the shock `z_1`, whose name holds the underscore that joins
# the subjects of a distribution in the spelling of an identity
SHOCK_WITH_AN_UNDERSCORE = (
    "@stage: t\nz_1 : ℝ\nz_1 ~ N(0,1)\n"
    "[id=arvl_to_dcsn, (k : ℝ) : !arvl -> (k_d : ℝ) : !dcsn] {\n    k_d = k\n}\n"
    "[id=dcsn_to_cntn, (k_d, z_1) : !dcsn -> (a : ℝ) : !cntn] {\n    a = k_d + z_1\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = E_{z_1}(V[>])\n}\n"
    "[id=dcsn_to_arvl, V : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n    V[<] = V\n}\n"
)


# a stage with two distribution declarations, of `a_b` and of `(a, b)`, whose
# subjects joined by `_` spell one identity; the function that makes
# identities reads one declaration at a time, and the check of the
# declarations reads both
DECLARATIONS_SPELLING_ONE_IDENTITY = (
    "@stage: t\na_b : ℝ\na : ℝ\nb : ℝ\na_b ~ N(0,1)\n(a, b) ~ N((0,0), ((1,0),(0,1)))\n"
    "[id=blk, (k : ℝ) : !dcsn -> (y : ℝ) : !dcsn] {\n    y = k\n}\n"
)


@pytest.mark.parametrize(
    "rp",
    [
        pytest.param("ℝ₊", id="the nonnegative reals written ℝ₊"),
        pytest.param("R_{+}", id="the nonnegative reals written R_{+}"),
        pytest.param("R+", id="the nonnegative reals written R+"),
    ],
)
def test_a_maximization_over_a_feasible_set_with_a_complementarity_clause_encodes_each_construct(
    rp,
):
    term, _ = parse_with_spans(MAXIMIZATION_STAGE.format(rp=rp, sep=":"))
    classes = set(
        re.findall(r'"__class__": "(\w+)"', json.dumps(to_json(term), ensure_ascii=False))
    )
    assert [name for name in ("CorrDef", "In", "Slack") if name not in classes] == []


def test_a_complementarity_sign_in_place_of_the_colon_of_a_binder_is_refused_by_the_parser():
    with pytest.raises(UnexpectedInput):
        parse_with_spans(MAXIMIZATION_STAGE.format(rp="ℝ₊", sep="⟂"))


def test_an_inequality_line_with_a_complementarity_clause_lowers_to_an_inequality_in_the_clause():
    term, _ = parse_with_spans(INEQUALITY_STAGE)
    block = [item for item in term.items if isinstance(item, terms.Block)][0]
    core = block.body[0].core
    assert isinstance(core, terms.Slack) and isinstance(core.core, terms.Inequality)
    assert isinstance(core.core.op, terms.Le)


def test_an_inequality_line_with_a_complementarity_clause_prints_back_as_it_is_written():
    term, _ = parse_with_spans(INEQUALITY_STAGE)
    block = [item for item in term.items if isinstance(item, terms.Block)][0]
    assert to_source(block.body[0].core) == "c[>] <= duinv(D_{b}V[>]) ⟂ b >= 0"


# the decision mark `[~]` written on each name of `cons.bl` at the decision
# perch, in its headers and in its lines, but for its derivative line
DECISION_MARKS = (
    ("(m_d : Xm) : !dcsn]", "(m_d[~] : Xm) : !dcsn]"),
    ("(m_d, c : !ctrl @ ℝ₊₊) : !dcsn", "(m_d[~], c[~] : !ctrl @ ℝ₊₊) : !dcsn"),
    ("    a = m_d - c\n", "    a = m_d[~] - c[~]\n"),
    ("    V        = 𝑢(c) + V[>]", "    V[~]     = 𝑢(c[~]) + V[>]"),
    ("(V) : !dcsn -> (V[<]", "(V[~]) : !dcsn -> (V[<]"),
    ("    V[<] = V  ", "    V[<] = V[~]"),
    ("-> (c : ℝ₊₊ @ !ctrl) : !dcsn]", "-> (c[~] : ℝ₊₊ @ !ctrl) : !dcsn]"),
    ("argmax_{cp : Γ(m_d)}", "argmax_{cp : Γ(m_d[~])}"),
)


def test_a_stage_whose_decision_names_carry_the_decision_mark_prints_as_the_stage_without_it():
    text = corpus_text("cons")
    marked = changed(text, *DECISION_MARKS)
    assert str(stage_from_text(marked, "cons.bl")) == str(stage_from_text(text, "cons.bl"))


@pytest.mark.parametrize(
    ("block", "line", "side", "symbol"),
    [
        # block and line count from 0; a Variable is written with its name,
        # its perch and its shift in time, 0
        # the line `V[<] = V[~]` of the block `dcsn_to_arvl`
        pytest.param(
            1,
            0,
            "lhs",
            terms.Variable("V", terms.At(terms.Arrival()), 0),
            id="the arrival mark",
        ),
        # the line `c[~] = c[>]` of the block `policy`
        pytest.param(
            0,
            1,
            "lhs",
            terms.Variable("c", terms.At(terms.Decision()), 0),
            id="the decision mark",
        ),
        pytest.param(
            0,
            1,
            "rhs",
            terms.Variable("c", terms.At(terms.Continuation()), 0),
            id="the continuation mark",
        ),
    ],
)
def test_a_name_written_with_a_perch_mark_lowers_to_the_name_at_that_perch(
    block, line, side, symbol
):
    term, _ = parse_with_spans(MARKED_STAGE)
    core = [item for item in term.items if isinstance(item, terms.Block)][block].body[line].core
    assert getattr(core, side) == terms.Sym(symbol)


def test_the_word_aux_on_a_listing_of_a_header_lowers_to_the_role_auxiliary():
    term, _ = parse_with_spans(
        "@stage: t\n[id=b, (h[>] : ℝ @ !aux) : !cntn -> (h) : !dcsn] {\n    h = h[>]\n}\n"
    )
    roles = [node for node in nodes(term) if isinstance(node, terms.Role)]
    assert roles == [terms.Role(terms.Auxiliary())]


def test_a_decision_perch_mark_before_a_selector_of_a_key_lowers_to_the_selection_at_that_perch():
    marked, _ = parse_with_spans(SELECTION_STAGE.format(selected="v[~][keep]"))
    block = [item for item in marked.items if isinstance(item, terms.Block)][0]
    assert block.body[0].core.rhs == terms.Select(
        terms.Sym(terms.Variable("v", terms.At(terms.Decision()), 0)), terms.Key("keep")
    )


@pytest.mark.parametrize(
    "mark",
    [
        pytest.param("~", id="the decision perch mark"),
        pytest.param(">", id="the continuation mark"),
    ],
)
def test_a_perch_mark_after_a_selector_of_a_key_is_refused_by_the_lowering_with_the_text_to_write(
    mark,
):
    with pytest.raises(ValueError) as caught:
        parse_with_spans(SELECTION_STAGE.format(selected=f"v[keep][{mark}]"))
    # line 4 of the stage text, the column of the mark after `w = v[keep][`
    assert (caught.value.line, caught.value.column) == (4, 17)
    assert f"perch mark `{mark}` follows the first selector" in str(caught.value)
    assert caught.value.write == f"write one perch mark first, as `v[{mark}][keep]`"
    assert "Error trying to process rule" not in str(caught.value)


def test_the_span_of_a_line_written_with_the_decision_perch_mark_starts_at_its_first_name():
    _, spans = parse_with_spans(MARKED_STAGE, "marked.bl")
    span = spans["policy.cons_choice"]
    assert (span.line, span.column) == (7, 5)
    assert MARKED_STAGE.splitlines()[span.line - 1][span.column - 1 :].startswith("c[~] = c[>]")


@pytest.mark.parametrize(
    "ty",
    [
        pytest.param("ℝ̄", id="the real numbers with both infinities adjoined, written ℝ̄"),
        pytest.param("ℝ_{-∞}", id="the real numbers with negative infinity adjoined"),
        pytest.param("ℝ_{+∞}", id="the real numbers with positive infinity adjoined"),
        pytest.param(
            "ℝ_{±∞}", id="the real numbers with both infinities adjoined, written ℝ_{±∞}"
        ),
    ],
)
def test_each_spelling_of_the_reals_with_an_infinity_lowers_to_the_named_set_of_that_spelling(ty):
    term, _ = parse_with_spans(EXTENDED_REAL_STAGE.format(ty=ty))
    domains = [
        node
        for node in nodes(term)
        if isinstance(node, terms.Domain) and node.space != terms.Named("ℝ₊")
    ]
    assert domains == [terms.Domain(terms.Named(ty))] * 2


@pytest.mark.parametrize(
    ("shape", "left", "right"),
    [
        pytest.param("(0, 1)", terms.Open(), terms.Open(), id="open"),
        pytest.param("(0, 1]", terms.Open(), terms.Closed(), id="open on the left"),
        pytest.param("[0, 1)", terms.Closed(), terms.Open(), id="open on the right"),
        pytest.param("[0, 1]", terms.Closed(), terms.Closed(), id="closed"),
    ],
)
@pytest.mark.parametrize(
    "template",
    [
        pytest.param(INTERVAL_IN_A_DECLARATION, id="in a declaration"),
        pytest.param(INTERVAL_ON_A_SIDE, id="on the side of a block"),
        pytest.param(INTERVAL_IN_A_BINDER, id="in the binder of a function"),
    ],
)
def test_an_interval_lowers_to_one_range_with_its_open_or_closed_ends_in_each_position(
    template, shape, left, right
):
    term, _ = parse_with_spans(template.format(shape=shape))
    ranges = [node for node in nodes(term) if isinstance(node, terms.Range)]
    assert ranges == [terms.Range(left, terms.Number(0), terms.Number(1), right)]


def test_a_feasible_set_written_by_comprehension_prints_back_as_it_is_written():
    assert (
        to_source(core_of_the_item_after_the_metadata(COMPREHENSION))
        == "Γ(x : ℝ₊₊) := {c : ℝ₊₊ | c < x}"
    )


def test_a_function_whose_body_is_a_pair_lowers_to_a_function_with_a_tuple_body():
    pair = core_of_the_item_after_the_metadata("𝑓(x : ℝ₊₊) := (0, x)")
    assert isinstance(pair, terms.FuncDef) and isinstance(pair.body, terms.Tuple)


@pytest.mark.parametrize(
    ("line", "printed"),
    [
        pytest.param(
            'Xa := [0, ā] :: ["assets"]', "Xa := [0, ā]", id="closed, with an annotation"
        ),
        pytest.param("Xa := (0, ā]", "Xa := (0, ā]", id="open on the left"),
        pytest.param("Xa := [0, ā)", "Xa := [0, ā)", id="open on the right"),
    ],
)
def test_a_definition_line_of_an_interval_prints_back_as_it_is_written(line, printed):
    assert to_source(assignment_statement(line).core) == printed


def test_a_named_interval_encodes_as_the_interval_written_at_each_use_once_the_name_is_replaced(
    named_set_stage, inline_set_stage
):
    named = encoding_document(named_set_stage("[0, ā]"))
    inline = encoding_document(inline_set_stage("[0, ā]"))
    definition = next(
        entry for entry in named["definitions"] if entry["identity"] == "retiree:set:Xa"
    )
    resolved = encoding_with_the_name_replaced(named, NAMED_XA, definition["equations"][0]["term"])
    resolved["definitions"] = [
        entry for entry in resolved["definitions"] if entry["identity"] != "retiree:set:Xa"
    ]
    # `derived` names the set by its identity and quotes the headers as
    # written, and `provenance` holds a digest of the text; every other
    # section agrees
    sections = (
        "definitions",
        "initial_diagrams",
        "builders",
        "bindings",
        "obligations",
        "diagnostics",
    )
    assert {section: resolved[section] for section in sections} == {
        section: inline[section] for section in sections
    }


def test_a_set_defined_by_a_pair_is_refused_at_its_definition_line():
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(NAMED_SET.format(definition="(0, ā)"))
    error = refused.value
    # line 6 of NAMED_SET is the definition line `Xa := ...`
    assert (error.rule, error.line) == ("not-constructed", 6)
    assert "definition 'Xa'" in error.message and "(0, ā)" in error.message


def test_the_printer_refuses_a_named_set_whose_interval_is_open_at_both_ends():
    open_open = terms.Interval(
        terms.Range(
            left=terms.Open(), lower=terms.Number(0), upper=terms.Number(1), right=terms.Open()
        )
    )
    # the grammar would read the assignment of an interval open at both ends as
    # a tuple
    with pytest.raises(NotImplementedError, match="tuple"):
        to_source(terms.Assignment(terms.Constant("Xa"), terms.Space(open_open)))


def test_a_control_listed_at_the_arrival_perch_on_the_continuation_side_is_refused():
    text = corpus_text("cons")
    assert text.count(INPUT_SIDE_WITH_THE_CONTROL) == 1
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            text.replace(
                INPUT_SIDE_WITH_THE_CONTROL,
                INPUT_SIDE_WITH_THE_CONTROL.replace(", c)", ", c : !arvl)"),
            ),
            "cons.bl",
        )
    assert refused.value.rule == "field-perch"
    assert refused.value.address == "cntn_to_dcsn"
    phrases = (
        "c on the input side of block 'cntn_to_dcsn'",
        "a control placed at the arvl perch",
        "a control is at the decision perch wherever it is listed",
    )
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


@pytest.mark.parametrize(
    ("marked", "perch"),
    [
        pytest.param("c[>]", "cntn", id="the continuation mark"),
        pytest.param("c[<]", "arvl", id="the arrival mark"),
    ],
)
def test_a_control_written_with_the_mark_of_a_perch_other_than_the_decision_perch_is_refused(
    marked, perch
):
    text = corpus_text("cons")
    assert text.count(INPUT_SIDE_WITH_THE_CONTROL) == 1
    # a mark names the variable at its perch, even where the mark names the
    # perch of the side
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            text.replace(
                INPUT_SIDE_WITH_THE_CONTROL,
                INPUT_SIDE_WITH_THE_CONTROL.replace(", c)", f", {marked})"),
            ),
            "cons.bl",
        )
    assert refused.value.rule == "field-perch"
    assert refused.value.address == "cntn_to_dcsn"
    phrases = (
        f"{marked} on the input side of block 'cntn_to_dcsn'",
        f"a control placed at the {perch} perch",
    )
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


# the input side `INPUT_SIDE_WITH_THE_CONTROL` of the header of the decision
# builder of `cons.bl` with no perch written after its input tuple
INPUT_SIDE_WITHOUT_A_PERCH = "(V[>] : [-inf, inf) @ !vlu, c) ->"


@pytest.mark.parametrize(
    "header",
    [
        pytest.param(
            INPUT_SIDE_WITH_THE_CONTROL.replace(", c)", ", c : !cntn)"),
            id="control-marked-at-the-continuation",
        ),
        pytest.param(
            INPUT_SIDE_WITH_THE_CONTROL.replace(", c)", ", c : !dcsn)"),
            id="control-marked-at-the-decision",
        ),
        pytest.param(INPUT_SIDE_WITHOUT_A_PERCH, id="no-perch-written"),
        pytest.param(
            INPUT_SIDE_WITHOUT_A_PERCH.replace(", c)", ", c : !cntn)"),
            id="no-perch-and-control-marked-at-the-continuation",
        ),
        pytest.param(
            INPUT_SIDE_WITHOUT_A_PERCH.replace(", c)", ", c : !dcsn)"),
            id="no-perch-and-control-marked-at-the-decision",
        ),
    ],
)
def test_a_backward_header_gives_the_decision_builder_one_signature_however_it_writes_the_perches(
    header, cons
):
    source = corpus_text("cons")
    assert source.count(INPUT_SIDE_WITH_THE_CONTROL) == 1
    rewritten = stage_from_text(source.replace(INPUT_SIDE_WITH_THE_CONTROL, header), "cons.bl")
    assert rewritten.dcsn.builder.bwd.signature() == cons.dcsn.builder.bwd.signature()


@pytest.mark.parametrize("written", COLLIDING_NAMES)
def test_a_name_that_would_collide_with_the_spelling_of_an_identity_is_refused_where_it_is_written(
    written,
):
    source, address, named = COLLIDING_NAMES[written]
    # the colon separates the parts of an identity, and the last part of an
    # identity reserves `result`, `declared` and `merged`
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(source)
    error = refused.value
    assert (error.rule, error.address) == ("identity-collision", address)
    assert named in error.message
    assert str(error).endswith(f"(address {address!r}; rule identity-collision)")


def test_a_shock_name_with_an_underscore_is_refused_only_if_two_declarations_spell_one_identity():
    stage = stage_from_text(SHOCK_WITH_AN_UNDERSCORE)
    assert "t:shck:z_1" in {str(identity) for identity in stage.variables()}
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(DECLARATIONS_SPELLING_ONE_IDENTITY)
    error = refused.value
    # the address "6" is the sixth item of the file, the declaration of (a, b)
    assert (error.rule, error.address) == ("identity-collision", "6")
    assert "spelled 'a_b' joined" in error.message
    assert str(error).endswith("(address '6'; rule identity-collision)")


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(
            "@stage: t\n[id=a.b, (x : ℝ) : !dcsn -> (y : ℝ) : !dcsn] {\n    y = x\n}\n",
            id="a dot in a block id",
        ),
        pytest.param(
            "@stage: t\n[id=b, (x : ℝ) : !dcsn -> (y.z : ℝ) : !dcsn] {\n    y.z = x\n}\n",
            id="a dot in a variable name",
        ),
    ],
)
def test_a_dot_in_a_block_id_or_a_variable_name_is_refused_as_syntax_and_not_as_a_collision(text):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text)
    assert refused.value.rule == "syntax"
    assert "identity-collision" not in str(refused.value)


@pytest.mark.parametrize(
    ("selected", "column", "remedy"),
    [
        # the column of the mark after `w = v[keep][`, and of the second mark
        # after `w = v[<][`
        pytest.param("v[keep][~]", 17, "v[~][keep]", id="the decision perch mark after a key"),
        pytest.param("v[<][>]", 14, "v[>]", id="a second perch mark"),
    ],
)
def test_a_perch_mark_after_a_selector_is_refused_as_syntax_at_its_column_with_the_text_to_write(
    selected, column, remedy
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(SELECTION_STAGE.format(selected=selected), "selectors.bl")
    error = refused.value
    assert (
        error.rule,
        error.file,
        error.line,
        error.column,
        error.end_line,
        error.end_column,
    ) == (
        "syntax",
        "selectors.bl",
        4,
        column,
        4,
        column + 1,
    )
    assert "perch mark" in error.message and "first selector" in error.message
    assert error.write == f"write one perch mark first, as `{remedy}`"
    assert error.write not in error.message
    # the message quotes the line after four spaces, so the caret stands
    # after 4 + (column - 1) spaces
    assert "\n" + " " * (column + 3) + "^" in error.message
    assert "VisitError" not in str(error) and "Error trying to process rule" not in str(error)


# a stage of one block in the forms that the stage files write: no separator
# between the header and its body, no sign before a first term, and no line
# that holds only spaces or tabs
ONE_BLOCK = (
    "@stage: t\n"
    "x := 1\n"
    "[id=move, (a : ℝ) : !arvl -> (b : ℝ) : !dcsn] {\n"
    "    b = a*2 - x\n"
    "    b = a\n"
    "}\n"
)


def with_the_separator(text, separator=" :: "):
    """`text` with `separator` written between each block header that ends a
    line with its opening brace and that brace."""
    return re.sub(r"\][ \t]*\{[ \t]*$", f"]{separator}{{", text, flags=re.MULTILINE)


@pytest.mark.parametrize(
    ("plain", "separator"),
    [
        pytest.param(ONE_BLOCK, " :: ", id="a space on each side"),
        pytest.param(ONE_BLOCK, "::", id="no space"),
        pytest.param(ONE_BLOCK, "\t::  ", id="a tab and two spaces"),
        pytest.param(
            "@stage: t\n[id=outer] {\n[label=inner] {\nb = a\n}\n}\n", " :: ", id="a nested block"
        ),
    ],
)
def test_a_block_with_two_colons_before_its_body_lowers_to_the_term_of_the_block_without_them(
    plain, separator
):
    written = with_the_separator(plain, separator)
    assert parse_with_spans(written).term == parse_with_spans(plain).term


# the consumption-savings stage file written in two other spellings; the first
# is the row of the default set
REWRITTEN = {
    "two colons before every body": with_the_separator(corpus_text("cons_savings_iid")),
    "two spaces and a tab on every blank line": re.sub(
        r"^\n", "  \t\n", corpus_text("cons_savings_iid"), flags=re.MULTILINE
    ),
}


@pytest.mark.parametrize("spelling", one_row_by_default(REWRITTEN))
def test_two_colons_before_every_body_or_spaces_on_every_blank_line_change_only_the_provenance(
    spelling,
):
    plain = corpus_text("cons_savings_iid")
    written = REWRITTEN[spelling]
    assert written != plain
    encodings = (stage_from_text(written).encoding(), stage_from_text(plain).encoding())
    assert differing_sections(*encodings) == ["provenance"]


@pytest.mark.parametrize(
    ("text", "column", "admitted"),
    [
        pytest.param(
            "@stage: t\n[id=move, (a : ℝ) -> (b : ℝ)]\n",
            30,
            "the language admits `{` or `::` at this place",
            id="a header that no body follows",
        ),
        pytest.param(
            "@stage: t\n[id=move, (a : ℝ) -> (b : ℝ)] ::\n{\n    b = a\n}\n",
            33,
            "the language admits `{` at this place",
            id="two colons and the body on the next line",
        ),
        pytest.param(
            "@stage: t\n[id=move, (a : ℝ) -> (b : ℝ)] :: :: {\n    b = a\n}\n",
            34,
            "the language admits `{` at this place",
            id="two colons written twice",
        ),
    ],
)
def test_a_header_is_followed_on_its_line_by_its_body_or_by_two_colons_and_its_body(
    text, column, admitted
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text)
    error = refused.value
    assert (error.rule, error.line, error.column) == ("syntax", 2, column)
    assert admitted in error.parts.why, error.parts.why


@pytest.mark.parametrize(
    ("written", "plain"),
    [
        pytest.param("x := +y", "x := y", id="before a name"),
        pytest.param("x := +y*2 - z", "x := y*2 - z", id="before a product"),
    ],
)
def test_a_plus_sign_before_the_first_term_of_a_sum_lowers_to_the_term_without_the_sign(
    written, plain
):
    assert core_of_the_item_after_the_metadata(written) == core_of_the_item_after_the_metadata(
        plain
    )


@pytest.mark.parametrize(
    ("line", "column"),
    [
        pytest.param("    b = a + +a", 13, id="after a plus sign"),
        pytest.param("    b = a - +a", 13, id="after a minus sign"),
        pytest.param("    b = ++a", 10, id="after another plus sign"),
        pytest.param("    b = a*+a", 11, id="after a product sign"),
    ],
)
def test_a_plus_sign_after_another_sign_is_refused_at_its_column(line, column):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed(ONE_BLOCK, ("    b = a\n", line + "\n")))
    error = refused.value
    assert (error.rule, error.line, error.column) == ("syntax", 5, column)
    assert "the file writes `+a` here" in error.parts.why, error.parts.why


@pytest.mark.parametrize(
    "written",
    [
        pytest.param(ONE_BLOCK.replace("x := 1\n", "x := 1\n   \n"), id="between two items"),
        pytest.param(ONE_BLOCK.replace("{\n", "{\n    \n"), id="before the first line of a block"),
        pytest.param(
            ONE_BLOCK.replace("- x\n", "- x\n\t\n    \n"), id="between two lines of a block"
        ),
        pytest.param(ONE_BLOCK.replace("}\n", "    \n}\n"), id="after the last line of a block"),
        pytest.param(ONE_BLOCK + "  \n\t\n", id="after the last item"),
        pytest.param(
            ONE_BLOCK.replace("x := 1\n", "x := 1\n  \n# a comment\n  \n"),
            id="before and after a comment",
        ),
    ],
)
def test_a_line_that_holds_only_spaces_or_tabs_is_read_as_a_blank_line(written):
    assert written != ONE_BLOCK
    assert parse_with_spans(written).term == parse_with_spans(ONE_BLOCK).term


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="an empty text"),
        pytest.param("# nothing yet\n", id="a comment alone"),
        pytest.param("\n   \n\t\n", id="blank lines alone"),
    ],
)
def test_a_text_with_no_item_is_refused_as_syntax_where_it_ends(text):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text)
    assert refused.value.rule == "syntax"
    assert "the file ends here" in refused.value.parts.why


@pytest.mark.parametrize(
    "retired",
    [
        pytest.param(False, id="the grammar of the language"),
        pytest.param(True, id="the grammar that also reads a bound after a comma"),
    ],
)
def test_the_parser_builds_in_strict_mode_with_no_conflict_and_no_collision_of_terminals(retired):
    if importlib.util.find_spec("interegular") is None:
        # Lark refuses every strict build at the lexer without interegular,
        # after the check of its tables; the test skips with that result
        with pytest.raises(LexError) as refused:
            build_parser(strict=True, retired=retired)
        assert "interegular" in str(refused.value), refused.value
        pytest.skip(
            "the tables of the strict build have no conflict, and the check of its "
            "terminals needs the library interegular, which is not installed"
        )
    # the build raises where Lark finds a conflict or a collision
    build_parser(strict=True, retired=retired)


def test_the_grammar_files_are_read_where_the_default_encoding_of_the_system_is_ascii():
    # with the C locale, and with Python's coercion of that locale and its
    # UTF-8 mode off, a new interpreter reads a text file as ASCII by default;
    # on Windows the default is a code page of the system
    program = (
        "import locale\n"
        "from bellman.syntax.parse import PLACES, build_parser, grammar_sentence\n"
        "assert locale.getencoding().lower().replace('-', '') != 'utf8', locale.getencoding()\n"
        "build_parser(retired=True)\n"
        "assert any(grammar_sentence(place) for place in PLACES)\n"
    )
    environment = {**os.environ, "LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0"}
    done = subprocess.run(
        [sys.executable, "-c", program], env=environment, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
