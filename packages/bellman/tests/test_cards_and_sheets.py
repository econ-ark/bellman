"""The printed forms of a stage: its sheet, the cards of its pieces, the short
forms of its handles, the printing of terms with precedence and brackets, and
the breaking of long lines within the width of a card."""

import gc
import re
import weakref

import pytest
from application_files import (
    COPIED_FILES_FOLDER,
    FIRST_CALIBRATIONS,
    METHODS_SOURCES_BY_STAGE,
    PORT_METHODS,
    ROOT,
    stage_file_id,
)
from discopy.frobenius import Spider

# `WIDTH` is 78 columns: no line of a sheet or of a card passes column 78
from printed_text import WIDTH, PrintedStage, cards_of_every_handle, parse_every_sheet, split_sets
from snapshot.record import ELABORATED_FILES
from stage_builders import corpus_stage, name_term, read_only_printed_text, stage_from_text
from stage_graphs import graphs_of
from stage_texts import (
    EGM,
    KEPT_BOUND,
    changed,
    corpus_text,
    two_nodes_text_with_changes,
)
from two_sets import one_row_by_default

from bellman.native import predicates
from bellman.refusals import NotConstructed, TargetError
from bellman.stage import denotations
from bellman.stage.binding_verbs import methodize
from bellman.syntax import terms
from bellman.syntax.lower import parse_with_spans
from bellman.typing import typed_expressions

# a character of a printed name or a perch mark after it, which ends no name
NAME_CHARACTER = r"[\w≺∼≻′]"


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_printed_name_of_a_function_at_the_decision_perch_carries_the_decision_mark(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    # the address of a variable lists `func` where the variable has a
    # function; the listing of the perch is not read, since it is refused
    # where the forward measures are not constructed
    variables = stage.variables().items()
    fields = [identity.field for identity, sort in variables if sort.perch == "dcsn"]
    names = [stage.dcsn[field].func.name for field in fields if "func" in stage.dcsn[field].list()]
    assert [name for name in names if not name.endswith("∼")] == []
    bare = [
        re.compile(f"(?<!{NAME_CHARACTER}){re.escape(name[:-1])}(?!{NAME_CHARACTER})")
        for name in names
    ]
    # the printed text of the stage and the listing of every builder
    listings = (str(stage.builder[name].list()) for name in stage.builder.list())
    text = "\n".join((read_only_printed_text(stage_file), *listings))
    assert [line for line in text.splitlines() if any(name.search(line) for name in bare)] == []


# the typing of a function in a printed line: the colon, its domain and the
# arrow of a map or of a correspondence
FUNCTION_TYPING = re.compile(r"(?:^|\s): (?P<domain>\S.*?) [→⇉] ")


PERCH_OF_MARK = {"≺": "arvl", "∼": "dcsn", "≻": "cntn"}


def admits_the_empty_product(stage, name):
    """Whether the function printed as `name` may be typed on `{()}`: one at
    a perch with no state, or a constant at a perch of states on branches."""
    perch = PERCH_OF_MARK.get(name[-1:])
    held = [(i.field, sort) for i, sort in stage.variables().items() if sort.perch == perch]
    states = [field for field, sort in held if sort.role == "state"]
    if not states:
        return perch is not None
    at = getattr(stage, perch)
    constant = any(sort.constant and at[field].func.name == name for field, sort in held)
    # the law of a state on a branch is read from the measure of that branch
    return constant and all(at[field].dist.identity.field for field in states)


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_printed_signature_of_a_function_names_each_argument_in_its_domain(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    listing = stage.definitions.list()
    # the card of a definition other than an authored function types it as
    # the file declares it
    declared = {
        str(identity) for kind in listing if kind != "function" for identity in listing[kind]
    }
    unnamed = [
        line
        for title, text, _ in PrintedStage(stage).cards
        if title not in declared
        for line in text.splitlines()
        for typing in FUNCTION_TYPING.finditer(line)
        # a named domain, `(k : Xa)`; a comprehension, which binds its
        # arguments; the empty product, at a perch with no state and for a
        # constant at a perch whose states the branches of a block write
        if not re.match(r"\(\S+ : |\{(?!\(\)\})", typing["domain"])
        and not (
            typing["domain"] == "{()}"
            and admits_the_empty_product(stage, line.split(" : ")[0].split()[-1])
        )
    ]
    assert unnamed == []


# a law of motion printed without the mark of its edge: the letter 𝑔 that no
# mark, no subscript and no further letter follows
UNMARKED_LAW = re.compile(f"(?<!{NAME_CHARACTER})𝑔(?!{NAME_CHARACTER})")


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_printed_rule_signature_and_label_names_a_law_of_motion_with_its_edge_mark(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    # the rules of the function of each variable, the signature of each
    # operation, the label of each box of each graph, and the cards
    texts = [read_only_printed_text(stage_file)]
    for identity, sort in stage.variables().items():
        if sort.perch in ("arvl", "dcsn", "cntn"):
            at = getattr(stage, sort.perch)[identity.field]
            texts += [str(at.func.math)] if "func" in at.list() else []
    for name in stage.builder.list():
        builder = stage.builder[name]
        entries = [entry for entry in builder.list().entries if entry.kind == "primitive"]
        texts += [str(builder[entry.key].signature()) for entry in entries]
    graphs = [graph for *_, graph in graphs_of(stage) if not isinstance(graph, NotConstructed)]
    texts += [str(graph) for graph in graphs]
    lines = [line for text in texts for line in text.splitlines()]
    assert [line for line in lines if UNMARKED_LAW.search(line)] == []


def sheet_sections(text):
    """The non-blank lines of each section of a sheet, by its label; a section
    opens at column zero with a hairline, drawn in full or in dashes."""
    found, label = {}, None
    for line in text.splitlines():
        if (
            line
            and not line.startswith(" ")
            and ("─" in line or "┄" in line)
            and not line.startswith("━")
        ):
            label = line.split("─")[0].split("┄")[0].strip()
            found[label] = []
        elif label is not None:
            found[label].append(line)
    return {label: [line for line in lines if line.strip()] for label, lines in found.items()}


def headings_of(card):
    """The headings of a card in order: the words before two spaces of each
    line at column zero below the title, a heavy or a light line excepted."""
    return [
        line.split("  ")[0]
        for line in card.splitlines()[1:]
        if line and not line[0].isspace() and line[0] not in "━─"
    ]


# The handles through which the printed text of a stage holds the card of a
# primitive, of a sub-builder and of a line.
THROUGH_PRIMITIVES = "builder.primitives[key]"


THROUGH_SUB_BUILDERS = "builder.sub_builders[key]"


THROUGH_DEFINITIONS = "stage.definitions[identity].math"


def title_of(*keys):
    """The title of a piece reached by `keys`, one key or a tuple of keys for
    each level, joined with ` / ` as the printed text joins them."""
    flat = []
    for key in keys:
        flat += list(key) if isinstance(key, tuple) else [key]
    return " / ".join(flat)


def builder_cards(direction, name, builder):
    """`(title, handle, card, other handle, other card)` for each piece of one
    builder that a second handle reaches, `builder` being its handle."""
    primitives, sub_builders = builder.primitives, builder.sub_builders
    cards_through_primitives = {
        entry.name: str(primitives[entry.key]) for entry in primitives.list().entries
    }
    cards_through_sub_builders = {
        entry.name: str(sub_builders[entry.key])
        for entry in sub_builders.list().entries
        if entry.kind == "sub-builder"
    }
    for handle, reached in (("builder[key]", builder), (THROUGH_SUB_BUILDERS, sub_builders)):
        for entry in reached.list().entries:
            title = f"{direction} {title_of(name, entry.key)}"
            if entry.kind == "primitive":
                other = cards_through_primitives.get(entry.name)
                yield title, handle, str(reached[entry.key]), THROUGH_PRIMITIVES, other
            elif entry.kind == "sub-builder" and reached is builder:
                other = cards_through_sub_builders.get(entry.name)
                yield title, handle, str(reached[entry.key]), THROUGH_SUB_BUILDERS, other


def line_cards(stage, direction, block, keys):
    """`(title, handle, card, other handle, other card)` for each line under
    `block` at any depth, with the card of its definition as the other card."""
    # for a line that reads no wire both handles reach one record, so the two
    # cards of such a line are one computation printed twice
    for entry in block.list().entries:
        title = f"initial {direction} {title_of(*keys, entry.key)}"
        if entry.kind == "line":
            other = str(stage.definitions[entry.name].math)
            yield title, "block[key]", str(block[entry.key]), THROUGH_DEFINITIONS, other
        elif entry.kind == "block":
            yield from line_cards(stage, direction, block[entry.key], keys + (entry.key,))


def cards_through_two_handles(stage):
    """`(title, handle, card, other handle, other card)` for each piece of
    `stage` that two handles reach, from `builder_cards` and `line_cards`."""
    for direction, graph in (("backward", stage.builder.bwd), ("forward", stage.builder.fwd)):
        try:
            names = graph.list()
        except NotConstructed:
            continue
        for name in names:
            yield from builder_cards(direction, name, graph[name])
    for direction, diagram in (
        ("backward", stage.initial.backward),
        ("forward", stage.initial.forward),
    ):
        try:
            blocks = diagram.list()
        except NotConstructed:
            continue
        for block in blocks:
            yield from line_cards(stage, direction, diagram[block], (block,))


def pieces_with_two_cards(cards):
    """A message for each piece among `cards`, as `cards_through_two_handles`
    yields them, whose card through one handle differs from the other card."""
    return [
        f"{title}: the card through {handle} differs from the card through {other_handle}"
        for title, handle, printed, other_handle, other in cards
        if printed != other
    ]


@pytest.fixture(scope="module")
def retire():
    """The terminal stage of `retire.bl` of Gourinchas and Parker (2002), whose
    initial diagrams and builders graphs are refused as `not-constructed`."""
    path = f"{COPIED_FILES_FOLDER}/gourinchas-parker-2002/retire.bl"
    return stage_from_text((ROOT / path).read_text(encoding="utf-8"), path)


@pytest.fixture(scope="module")
def specified_sheet(cons_specified):
    """The sheet of `cons` bound by the calibration, the methods file and the
    settings of its application."""
    return str(cons_specified)


@pytest.fixture(scope="module")
def bindings_section(specified_sheet):
    """The lines of the section `BINDINGS` of the sheet of the specified
    `cons`."""
    return sheet_sections(specified_sheet)["BINDINGS"]


# The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
# with the state k, the control c in [0, 1], the shocks y and z, each drawn
# from N(0, 1), and two nodes in its block `cntn_to_dcsn`, each an
# expectation over y and z.


@pytest.fixture(scope="module")
def long_aggregation():
    """The aggregation of the decision builder `cntn_to_dcsn` of the two-node
    stage; its signature is too wide for one line of its card."""
    # the value statement reads the control, so that the input and the
    # output of the signature of the aggregation are too wide for one line
    # of its card
    stage = stage_from_text(
        two_nodes_text_with_changes(
            backward="    V = E_{y,z}(β*V[>]*(c*y + (1-c)*R + z)) :: [id=value]\n",
            header="(V[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu) : !dcsn]",
            objective="E_{y,z}(β*V[>]*(c*y + (1-c)*R + z))",
        ),
        "t.bl",
    )
    return stage.builder.bwd.primitives["cntn_to_dcsn.value:Aggregation:1"]


@pytest.fixture(scope="module")
def decision_builder_of_cons(cons):
    """The decision builder `cntn_to_dcsn` of the backward builders graph of
    `cons`."""
    return cons.builder.bwd["cntn_to_dcsn"]


@pytest.fixture(scope="module")
def backward_builders_graph_of_cons(cons):
    """The backward builders graph of `cons`."""
    return cons.builder.bwd


@pytest.fixture(scope="module")
def keep_branch_of_tenure(tenure):
    """The branch `keep` of the block `dcsn_to_cntn` of the forward initial
    diagram of `tenure`."""
    return tenure.initial.forward["dcsn_to_cntn"]["dcsn_to_cntn.keep"]


@pytest.fixture(scope="module")
def decision_builder_of_sa_savings(sa_savings):
    """The decision builder `cntn_to_dcsn` of the backward builders graph of
    `sa_savings`, whose operations hold the sub-builder `risk_ce`."""
    return sa_savings.builder.bwd["cntn_to_dcsn"]


@pytest.fixture(scope="module")
def policy_card_of_cons(cons_methodized):
    """The card of the policy builder of `cons`, calibrated and bound with
    its addition, the methods file of its application."""
    return str(cons_methodized.builder.policy.math)


@pytest.fixture(scope="module")
def decision_card_of_port(port):
    """The card of the decision builder of the methodized portfolio stage
    `port`, its expectation typed as a quadrature with keyword arguments."""
    return str(methodize(port, str(PORT_METHODS)).builder["cntn", "dcsn"].math)


@pytest.fixture(scope="module")
def stage_with_a_union_and_a_difference():
    """The stage of `cons_obs.bl` with ρ declared on a union and a parameter
    σ declared on a difference."""
    text = changed(
        corpus_text("cons_obs"), ("ρ : [1, inf)\n", "ρ : (0,1) \\/ (1, inf)\nσ : ℝ₊₊ \\ {1}\n")
    )
    return stage_from_text(text, "cons_obs.bl")


def test_a_stage_whose_graphs_are_refused_prints_its_sheet_within_the_width_with_the_refusal(
    retire,
):
    text = str(retire)
    assert max(len(line) for line in text.splitlines()) <= WIDTH
    assert "refused under not-constructed" in text


def test_the_card_of_a_refused_initial_diagram_states_the_refusal_and_its_source(retire):
    # the premise: the sheet is printed first, and printing it must leave
    # the refused diagram as it was
    str(retire)
    diagram = str(retire.initial.backward)
    flat = " ".join(diagram.split())
    # the header of the block `cntn_to_dcsn` stands on line 24 of `retire.bl`
    assert diagram.splitlines()[0] == "STAGE retire / BACKWARD INITIAL DIAGRAM"
    assert "\nSource  retire.bl\n" in diagram
    assert diagram.count("retire.bl") == 1
    assert "rule not-constructed" in flat and " 24 cntn_to_dcsn " in flat
    assert (
        "no rule assigns this block to the backward or the forward initial diagram: "
        "its output roles and its declared input and output perches match none"
    ) in flat


@pytest.mark.parametrize("verb", ["list", "signature"])
def test_a_verb_of_a_refused_initial_diagram_raises_the_refusal_that_it_holds(retire, verb):
    # the premise: the sheet is printed first, and printing it must leave
    # the refused diagram as it was
    str(retire)
    with pytest.raises(NotConstructed) as refusal:
        getattr(retire.initial.backward, verb)()
    assert refusal.value.rule == "not-constructed"


def test_the_row_auxiliaries_of_a_sheet_lists_the_auxiliary_variables_that_a_header_lists():
    # the header lists L; the lines of the endogenous grid method define the
    # auxiliary variables c[>] and m[>]
    stage = methodize(stage_from_text(KEPT_BOUND), {"text": EGM, "origin": "methods.bl"})
    rows = sheet_sections(stage.view())["VARIABLES"]
    assert [line for line in rows if line.split()[0] == "auxiliaries"] == [
        "  auxiliaries      L at every perch"
    ]


def test_the_view_of_a_stage_is_its_sheet(cons):
    assert cons.view() == str(cons)


@pytest.mark.parametrize(
    ("version", "stamp"),
    [
        pytest.param("cons_calibrated", "[VERSION = CALIBRATED]", id="calibrated"),
        pytest.param("cons_methodized", "[VERSION = METHODIZED]", id="calibrated-and-methodized"),
        pytest.param(
            "cons_specified", "[VERSION = SPECIFIED]", id="after-the-three-layering-steps"
        ),
        pytest.param(
            "cons_methodized_without_calibration", "[VERSION = METHODS]", id="methodized-alone"
        ),
    ],
)
def test_the_first_line_of_a_sheet_names_the_version_of_the_stage(request, version, stamp):
    assert str(request.getfixturevalue(version)).splitlines()[0].endswith(stamp)


def test_the_sheet_of_a_specified_stage_is_within_the_width(specified_sheet):
    assert max(len(line) for line in specified_sheet.splitlines()) <= WIDTH


def test_the_hairline_of_the_bindings_section_of_a_specified_stage_is_drawn_in_full(
    specified_sheet,
):
    hairline = [line for line in specified_sheet.splitlines() if line.startswith("BINDINGS")][0]
    assert "┄" not in hairline and "─" in hairline


def test_the_bindings_section_lists_the_value_that_the_calibration_binds(bindings_section):
    assert "ρ = 6.0" in " ".join(bindings_section)


@pytest.mark.parametrize(
    ("task", "method"),
    [
        pytest.param("cntn_to_dcsn.evaluate", "!Linear", id="evaluation-of-the-decision-builder"),
        pytest.param("policy", "!egm", id="policy-builder"),
    ],
)
def test_the_bindings_section_writes_each_task_and_its_method_at_the_start_of_one_line(
    bindings_section, task, method
):
    # the line of a setting names the task that reads it after the setting
    # and its value, so that only the line of the method starts with the task
    lines = [line for line in bindings_section if line.split()[:2] == [task, method]]
    assert len(lines) == 1


def test_an_aggregation_with_a_long_signature_types_its_output_on_the_state_and_the_two_shocks(
    long_aggregation,
):
    assert long_aggregation.math.outputs[0].type == "(k_d : ℝ, y : ℝ, z : ℝ) → ℝ"


def test_the_kernel_of_an_aggregation_with_a_long_signature_keeps_the_control_and_its_set(
    long_aggregation,
):
    kernel_denotation = long_aggregation.math.kernel.denoted[0]
    assert " ".join(kernel_denotation.type.split()) == (
        "{V≻, k_d, c, y, z ∈ ℝ × ℝ × [0, 1] × ℝ × ℝ | c ∈ Γ(k_d)} → UNRESOLVED[𝐺; result set]"
    )


def test_the_card_of_a_long_signature_breaks_its_lines_within_the_width_ending_none_in_an_arrow(
    long_aggregation,
):
    # the statement also asks that no line end in an arrow; the layout breaks
    # a signature before `↦` and before `:` and sets each set of maps on one
    # line, so that no line of this card ends in an arrow unless the layout
    # breaks inside a set that fits on its line
    card = str(long_aggregation)
    assert all(len(line) <= WIDTH and not line.endswith("→") for line in card.splitlines())


def test_the_settings_of_the_bindings_section_name_the_task_that_reads_each_in_one_column(
    bindings_section,
):
    first = next(index for index, line in enumerate(bindings_section) if "n_m " in line)
    # the three settings n_m, m_min and m_max stand on three lines in turn
    settings = bindings_section[first : first + 3]
    assert all(line.endswith("cntn_to_dcsn.evaluate   !Linear") for line in settings)
    assert len({line.index("cntn_to_dcsn.evaluate") for line in settings}) == 1


def test_a_task_and_its_method_too_wide_for_one_line_break_at_spaces_under_one_column(
    bindings_section,
):
    evaluate = next(
        index
        for index, line in enumerate(bindings_section)
        if line.split()[:1] == ["cntn_to_dcsn.evaluate"]
    )
    policy = next(
        index for index, line in enumerate(bindings_section) if line.split()[:1] == ["policy"]
    )
    lines_of_the_task = bindings_section[evaluate:policy]
    assert len(lines_of_the_task) > 1 and all(len(line) <= WIDTH for line in lines_of_the_task)
    assert " ".join(" ".join(lines_of_the_task).split()) == (
        "cntn_to_dcsn.evaluate !Linear !Cartesian(m_d=(m_min, m_max, n_m)) "
        '"cons-port:_make_interp"'
    )
    assert len({len(line) - len(line.lstrip()) for line in lines_of_the_task}) == 1


def test_a_product_of_eleven_intervals_breaks_within_the_width_and_keeps_each_interval_whole():
    # eleven factors `[0, 1]` joined by ` × ` take 96 columns, more than the
    # width of 78
    rates = stage_from_text("@stage: t\nrates : " + " × ".join(["[0,1]"] * 11) + "\n")
    listing = str(rates.definitions.list()).splitlines()
    assert sum(line.count("[0, 1]") for line in listing) == 11
    assert split_sets(listing) == []
    assert all(len(line) <= WIDTH for line in listing)


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_the_sheets_of_a_stage_file_read_back_within_the_width_with_no_trailing_space_or_split_set(
    stage_file, read_only_stage_from_file
):
    report = parse_every_sheet(read_only_stage_from_file(stage_file))
    assert report["sheets"] > 0
    faults = ("unparsed", "over_width", "trailing", "split_set")
    assert {fault: report[fault] for fault in faults} == {fault: [] for fault in faults}


def test_the_policy_signature_writes_the_two_controls_as_one_tuple_in_one_policy_set(
    adjuster_cons_with_egm_lines,
):
    signature = str(adjuster_cons_with_egm_lines.builder.bwd["policy"].signature())
    assert "(𝑐∼(m, z_d), ℎ_choice∼(m, z_d)) : 𝒫(" in signature
    assert signature.count("𝒫(") == 1


def test_the_card_of_a_two_control_policy_builder_leaves_no_joint_set_unresolved(
    adjuster_cons_with_egm_lines,
):
    card = str(adjuster_cons_with_egm_lines.builder.bwd["policy"].math)
    # the reasons that the package writes in an unresolved set where it
    # cannot project the set of joint policies onto the set of one control,
    # and where it cannot represent the candidate of a joint solution; the
    # second stands only in the formula of an operator and in the expression
    # of an operator's output wires, neither of which the card of a builder
    # prints, so that only the first can reach this card
    reasons = ("joint relation projection", "joint solution candidate representation")
    assert [reason for reason in reasons if reason in card] == []


@pytest.mark.parametrize("direction", ["bwd", "fwd"], ids=["backward", "forward"])
def test_no_kernel_of_a_two_control_builder_at_the_decision_perch_writes_an_unresolved_projection(
    adjuster_cons_with_egm_lines, direction
):
    # a kernel reads the sets that the stage file declares for the controls,
    # not the set of joint policies, so that the package can fail this test
    # only by writing an unresolved set into a kernel
    answer = getattr(adjuster_cons_with_egm_lines.dcsn.builder, direction).math
    kernels = [
        str(piece.record.kernel) for piece in answer.pieces if piece.record.kernel is not None
    ]
    # the premise: the builder has a kernel, so that the row compares one
    assert kernels != []
    assert all("joint relation projection" not in kernel for kernel in kernels)


def test_the_policy_has_one_latex_text_on_its_two_paths_the_latex_of_its_signature(buffer_stock):
    policy = buffer_stock.dcsn["c"].func.math
    output = buffer_stock.builder.policy.signature().outputs[0]
    signature = str(policy).splitlines()[0]
    assert signature == "𝑐∼ : (m : Xm) → ℝ₊₊,  𝑐∼(m) ∈ Γ_c(m)"
    # the signature in LaTeX, with the spaces that the package writes and TeX
    # ignores
    latex = r"c_{\sim} : (m : Xm) \to  \mathbb{R}_{++}, c_{\sim}(m) \in  \Gamma _{c}(m)"
    assert policy.latex == output.latex == latex


@pytest.mark.parametrize(
    ("identity", "expected"),
    [
        pytest.param("cons:function:𝑢", "c ↦ c^(1 − ρ)/(1 − ρ)", id="utility"),
        pytest.param("cons:correspondence:Γ", "x ↦ (0, x]", id="feasible-correspondence"),
    ],
)
def test_a_function_or_a_correspondence_prints_as_a_map_from_its_argument_by_name(
    cons_with_egm_lines, identity, expected
):
    [definition] = cons_with_egm_lines.definitions[identity].math.denoted
    assert typed_expressions.format_expression(definition.expression, width=None) == expected


# Each row: the printed text and the term, built from the classes of the
# terms: `terms.Sub(x, y)` is x − y, `terms.Div` a quotient, `terms.Mul` a
# product, `terms.Neg` a sign, `terms.Pow` a power, `terms.Rel` a relation,
# `predicates.And`, `Or`, `Not`, `Compare` and `Member` a conjunction, a
# disjunction, a negation, a comparison and a membership.
PARENTHESES = [
    pytest.param(
        "a − (b − c)",
        terms.Sub(name_term("a"), terms.Sub(name_term("b"), name_term("c"))),
        id="subtraction-as-the-right-operand-of-a-subtraction",
    ),
    pytest.param(
        "a/(b · c)",
        terms.Div(name_term("a"), terms.Mul(name_term("b"), name_term("c"))),
        id="product-as-the-right-operand-of-a-quotient",
    ),
    pytest.param(
        "a/(b/c)",
        terms.Div(name_term("a"), terms.Div(name_term("b"), name_term("c"))),
        id="quotient-as-the-right-operand-of-a-quotient",
    ),
    # an integer exponent prints as superscript digits
    pytest.param(
        "(−c)²",
        terms.Pow(terms.Neg(name_term("c")), terms.Number(2)),
        id="sign-as-the-base-of-a-power",
    ),
    pytest.param(
        "c^(−ρ)",
        terms.Pow(name_term("c"), terms.Neg(name_term("ρ"))),
        id="sign-as-the-exponent-of-a-power",
    ),
    pytest.param(
        "a − (b + c)",
        terms.Sub(name_term("a"), terms.Add(name_term("b"), name_term("c"))),
        id="sum-as-the-right-operand-of-a-subtraction",
    ),
    pytest.param(
        "argmax_{c ∈ Γ(a)} [𝑢(c) + b]",
        terms.Operator(
            "argmax",
            (terms.In("c", terms.Call("Γ", (name_term("a"),))),),
            (terms.Add(terms.Call("𝑢", (name_term("c"),)), name_term("b")),),
        ),
        id="objective-of-an-argmax",
    ),
    pytest.param(
        "∀ x ∈ ℝ₊₊: (a = b ∧ b ≤ c)",
        terms.Operator(
            "forall",
            (terms.In("x", terms.Named("ℝ₊₊")),),
            (
                terms.Rel(name_term("a"), terms.Eq(), name_term("b")),
                terms.Rel(name_term("b"), terms.Le(), name_term("c")),
            ),
        ),
        id="body-of-a-quantifier",
    ),
    pytest.param(
        "a − b − c",
        terms.Sub(terms.Sub(name_term("a"), name_term("b")), name_term("c")),
        id="subtraction-as-the-left-operand-of-a-subtraction",
    ),
    pytest.param(
        "a/b/c",
        terms.Div(terms.Div(name_term("a"), name_term("b")), name_term("c")),
        id="quotient-as-the-left-operand-of-a-quotient",
    ),
    pytest.param(
        "a/b · c",
        terms.Mul(terms.Div(name_term("a"), name_term("b")), name_term("c")),
        id="quotient-as-the-left-operand-of-a-product",
    ),
    pytest.param(
        "−c²",
        terms.Neg(terms.Pow(name_term("c"), terms.Number(2))),
        id="power-under-a-sign",
    ),
    pytest.param(
        "−a · b",
        terms.Mul(terms.Neg(name_term("a")), name_term("b")),
        id="sign-as-the-left-operand-of-a-product",
    ),
    pytest.param(
        "a − b + c",
        terms.Add(terms.Sub(name_term("a"), name_term("b")), name_term("c")),
        id="subtraction-as-the-left-operand-of-a-sum",
    ),
    pytest.param(
        "a − b = 0",
        terms.Rel(terms.Sub(name_term("a"), name_term("b")), terms.Eq(), terms.Number(0)),
        id="subtraction-as-a-side-of-a-relation",
    ),
    pytest.param(
        "a = b ∧ b ≤ c",
        predicates.And(
            predicates.Compare(name_term("a"), "=", name_term("b")),
            predicates.Compare(name_term("b"), "<=", name_term("c")),
        ),
        id="comparisons-in-a-conjunction",
    ),
    pytest.param(
        "(a = b ∨ b = c) ∧ c = a",
        predicates.And(
            predicates.Or(
                predicates.Compare(name_term("a"), "=", name_term("b")),
                predicates.Compare(name_term("b"), "=", name_term("c")),
            ),
            predicates.Compare(name_term("c"), "=", name_term("a")),
        ),
        id="disjunction-in-a-conjunction",
    ),
    pytest.param(
        "¬(1 − ρ = 0)",
        predicates.Not(
            predicates.Compare(terms.Sub(terms.Number(1), name_term("ρ")), "=", terms.Number(0))
        ),
        id="comparison-under-a-negation",
    ),
    pytest.param(
        "a − b ∈ ℝ₊",
        predicates.Member(terms.Sub(name_term("a"), name_term("b")), terms.Named("ℝ₊")),
        id="subtraction-as-the-element-of-a-membership",
    ),
    pytest.param(
        "a + (−b)",
        terms.Add(name_term("a"), terms.Neg(name_term("b"))),
        id="sign-as-the-right-operand-of-a-sum",
    ),
    pytest.param(
        "−(−a)",
        terms.Neg(terms.Neg(name_term("a"))),
        id="sign-under-a-sign",
    ),
    pytest.param(
        "(a^b)^c",
        terms.Pow(terms.Pow(name_term("a"), name_term("b")), name_term("c")),
        id="power-as-the-base-of-a-power",
    ),
    pytest.param(
        "pi ∈ (ℝ₊₊ → ℝ₊₊)",
        predicates.Member(
            name_term("pi"), typed_expressions.FunctionSet(terms.Named("ℝ₊₊"), terms.Named("ℝ₊₊"))
        ),
        id="set-of-functions-as-the-set-of-a-membership",
    ),
    pytest.param(
        "(ℝ₊₊ → ℝ) × (ℝ₊₊ → ℝ₊₊)",
        terms.Product(
            (
                typed_expressions.FunctionSet(terms.Named("ℝ₊₊"), terms.Named("ℝ")),
                typed_expressions.FunctionSet(terms.Named("ℝ₊₊"), terms.Named("ℝ₊₊")),
            )
        ),
        id="sets-of-functions-as-the-factors-of-a-product",
    ),
]


@pytest.mark.parametrize(("expected", "term"), PARENTHESES)
def test_a_term_prints_the_parentheses_that_the_order_of_operations_needs_and_no_others(
    expected, term
):
    assert typed_expressions.format_expression(term, width=None) == expected


def test_the_identification_of_the_policy_writes_the_truth_of_its_relation_in_square_brackets(
    cons_with_egm_lines,
):
    identification = next(
        piece.record
        for piece in cons_with_egm_lines.builder.bwd["policy"].math.pieces
        if piece.record.kind == "Pullback"
    )
    text = typed_expressions.format_expression(identification.expression, width=None)
    assert "sup_{truth ∈ " in text and "} [truth]" in text and "} (truth)" not in text


@pytest.mark.parametrize(
    ("handle", "short_forms"),
    [
        pytest.param(
            "decision_builder_of_cons",
            [
                "Builder('cons', 'cntn_to_dcsn')",
                "Builder('cons', 'cntn_to_dcsn', primitives)",
                "Builder('cons', 'cntn_to_dcsn', sub_builders)",
            ],
            id="builder",
        ),
        pytest.param(
            "backward_builders_graph_of_cons",
            [
                "BuildersGraph('cons', 'backward')",
                "BuildersGraph('cons', 'backward', primitives)",
                "BuildersGraph('cons', 'backward', sub_builders)",
            ],
            id="builders-graph",
        ),
    ],
)
def test_the_short_form_of_a_handle_names_the_grain_at_which_it_is_opened(
    request, handle, short_forms
):
    piece = request.getfixturevalue(handle)
    assert [repr(piece), repr(piece.primitives), repr(piece.sub_builders)] == short_forms


def test_a_branch_opened_at_the_primitive_grain_prints_a_short_form_that_names_the_grain(
    keep_branch_of_tenure,
):
    assert (
        repr(keep_branch_of_tenure.primitives)
        == "Block('tenure', 'dcsn_to_cntn.keep', primitives)"
    )


@pytest.mark.parametrize(
    ("handle", "grain"),
    [
        pytest.param(
            "decision_builder_of_cons", "primitives", id="builder-at-the-primitive-grain"
        ),
        pytest.param(
            "decision_builder_of_cons", "sub_builders", id="builder-at-the-sub-builder-grain"
        ),
        pytest.param("keep_branch_of_tenure", "primitives", id="branch-at-the-primitive-grain"),
    ],
)
def test_a_piece_opened_at_a_finer_grain_answers_the_obligations_of_the_piece(
    request, handle, grain
):
    piece = request.getfixturevalue(handle)
    assert getattr(piece, grain).obligations() == piece.obligations()


@pytest.mark.parametrize(
    ("handle", "grain", "title"),
    [
        pytest.param(
            "decision_builder_of_cons",
            "primitives",
            "cntn_to_dcsn",
            id="builder-at-the-primitive-grain",
        ),
        pytest.param(
            "decision_builder_of_cons",
            "sub_builders",
            "cntn_to_dcsn",
            id="builder-at-the-sub-builder-grain",
        ),
        pytest.param(
            "keep_branch_of_tenure",
            "primitives",
            "FORWARD BLOCK dcsn_to_cntn / keep",
            id="branch-at-the-primitive-grain",
        ),
    ],
)
def test_the_card_of_a_piece_opened_at_a_finer_grain_names_the_piece(
    request, handle, grain, title
):
    assert title in str(getattr(request.getfixturevalue(handle), grain))


def test_a_branch_opened_at_the_primitive_grain_lists_the_entries_of_the_branch(
    keep_branch_of_tenure,
):
    branch = keep_branch_of_tenure
    assert list(branch.primitives.list()) == list(branch.list()) != []


def test_a_branch_opened_at_the_primitive_grain_prints_the_signature_of_the_branch(
    keep_branch_of_tenure,
):
    branch = keep_branch_of_tenure
    assert str(branch.primitives.signature()) == str(branch.signature())


def test_the_listing_of_a_builder_numbers_each_primitive_as_its_primitive_grain_does(
    decision_builder_of_sa_savings,
):
    builder = decision_builder_of_sa_savings
    # the premise: the builder lists the pullback `risk_ce` second, a
    # sub-builder, which carries no number, beside its primitives
    assert builder.list()[1] == ("risk_ce", "Pullback")
    numbered = [
        (entry.name, entry.number) for entry in builder.list().entries if entry.number is not None
    ]
    assert numbered == [(entry.name, entry.number) for entry in builder.primitives.list().entries]


def test_the_listing_of_a_primitive_prints_none(decision_builder_of_sa_savings):
    assert str(decision_builder_of_sa_savings["Evaluation"].list()) == "none"


def test_each_builder_numbers_its_primitives_as_the_primitive_grain_of_its_graph_does(
    sa_savings,
):
    graph = sa_savings.builder.bwd
    graph_numbers = {entry.name: entry.number for entry in graph.primitives.list().entries}
    for name in graph.list():
        own = graph[name].primitives.list()
        assert [graph_numbers[entry.name] for entry in own.entries] == [
            entry.number for entry in own.entries
        ]


def test_the_records_kept_for_the_cards_of_a_version_refer_to_no_version():
    symbolic = corpus_stage("cons")
    methodized = (
        corpus_stage("cons")
        .bind(FIRST_CALIBRATIONS["cons"])
        .bind(METHODS_SOURCES_BY_STAGE["cons"])
    )
    cards = cards_of_every_handle(symbolic) + cards_of_every_handle(methodized)
    # the premise: each version keeps the record of its policy builder's card,
    # so that `math` answers the same record when it is asked again
    assert all(
        version.builder.policy.math is version.builder.policy.math
        for version in (symbolic, methodized)
    )
    references = [weakref.ref(symbolic), weakref.ref(methodized)]
    del symbolic, methodized
    gc.collect()
    assert [reference() for reference in references] == [None, None]
    assert [str(record) for _, _, record in cards] == [text for _, text, _ in cards]


@pytest.mark.parametrize(
    ("card", "headings"),
    [
        pytest.param(
            "policy_card_of_cons",
            [
                "Signature",
                "Declared",
                "Operations",
                "Conditions",
                "Method",
                "Source",
                "Source",
                "Definitions referenced",
            ],
            id="policy-builder-of-cons",
        ),
        # one `Method` section for each task that the methods file types,
        # the keyword arguments of the quadrature under `Options`
        pytest.param(
            "decision_card_of_port",
            [
                "Signature",
                "At",
                "Operations",
                "Conditions",
                "Method",
                "Method",
                "Options",
                "Method",
                "Source",
                "Definitions referenced",
            ],
            id="decision-builder-of-port",
        ),
    ],
)
def test_the_card_of_a_bound_builder_prints_its_sections_in_order(request, card, headings):
    assert headings_of(request.getfixturevalue(card)) == headings


def test_the_policy_builder_of_cons_prints_a_source_section_for_each_file_the_stage_file_first(
    policy_card_of_cons,
):
    assert [line for line in policy_card_of_cons.splitlines() if line.startswith("Source  ")] == [
        "Source  cons.bl",
        "Source  methods.bl",
    ]


def test_the_definitions_referenced_by_the_policy_builder_name_the_file_of_the_addition(
    policy_card_of_cons,
):
    # the methods file of `cons` in the portfolio application,
    # `applications/portfolio-choice/declaration/stages/cons/methods.bl`,
    # defines 𝑑𝑢𝑖𝑛𝑣 on its line 19
    rows = [line.split() for line in policy_card_of_cons.splitlines()]
    assert ["𝑑𝑢𝑖𝑛𝑣", "cons:function:𝑑𝑢𝑖𝑛𝑣", "methods.bl:19"] in rows


def test_the_method_section_of_the_policy_builder_writes_its_method_grid_implementation_and_task(
    policy_card_of_cons,
):
    method = next(line for line in policy_card_of_cons.splitlines() if line.startswith("  !egm"))
    assert method.startswith(
        '  !egm   !Cartesian(a=(a_min, a_max, n_a))   "cons-port:egm"'
    ) and method.endswith("policy")


def test_the_options_section_of_the_decision_builder_of_port_writes_each_keyword_argument(
    decision_card_of_port,
):
    assert "  n_Ψ = n_Ψ_nodes\n  n_θ = n_θ_nodes\n" in decision_card_of_port


@pytest.mark.parametrize(
    "card", ["policy_card_of_cons", "decision_card_of_port"], ids=["policy", "decision"]
)
def test_the_card_of_a_bound_builder_is_within_78_columns(request, card):
    assert max(len(line) for line in request.getfixturevalue(card).splitlines()) <= 78


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        pytest.param("ρ", "ρ : (0, 1) \\/ (1, inf), unbound", id="union"),
        pytest.param("σ", "σ : ℝ₊₊ \\ {1}, unbound", id="difference"),
    ],
)
def test_the_record_of_a_parameter_prints_a_union_or_a_difference_with_the_signs_of_the_file(
    stage_with_a_union_and_a_difference, name, expected
):
    assert str(stage_with_a_union_and_a_difference.par[name]) == expected


@pytest.mark.parametrize(
    "declaration",
    [
        pytest.param("ρ : (0, 1) \\/ (1, inf)", id="union"),
        pytest.param("σ : ℝ₊₊ \\ {1}", id="difference"),
    ],
)
def test_the_sheet_prints_a_union_or_a_difference_with_the_signs_of_the_file(
    stage_with_a_union_and_a_difference, declaration
):
    assert declaration in stage_with_a_union_and_a_difference.view()


@pytest.mark.parametrize(
    ("written", "printed"),
    [
        pytest.param("ℝ \\ {0} \\/ {5}", "(ℝ ∖ {0}) ∪ {5}", id="difference-in-a-union"),
        pytest.param(
            "(0,1) \\/ (2,3) \\ {5}", "((0, 1) ∪ (2, 3)) ∖ {5}", id="union-in-a-difference"
        ),
        pytest.param(
            "{1, …, 2} → (0,1) \\/ (1, 2)",
            "{1, …, 2} → (0, 1) ∪ (1, 2)",
            id="union-as-the-set-of-values-of-a-map-keeps-no-parentheses",
        ),
        # `⊂` would otherwise be read as a claim about the whole set
        pytest.param(
            "ℝ \\ {θ} ⊂ (0, 1)",
            "ℝ ∖ ({θ} ⊂ (0, 1))",
            id="listed-set-within-a-set-in-a-difference",
        ),
        pytest.param(
            "{θ} ⊂ (0, 1) \\/ (2, 3)",
            "(2, 3) ∪ ({θ} ⊂ (0, 1))",
            id="listed-set-within-a-set-in-a-union",
        ),
    ],
)
def test_an_operand_of_a_union_or_a_difference_prints_in_parentheses_where_it_is_compound(
    written, printed
):
    term, _ = parse_with_spans(f"β : {written}\n", "t.bl")
    (domain,) = [
        classifier
        for classifier in term.items[-1].declaration.classifiers
        if isinstance(classifier, terms.Domain)
    ]
    assert typed_expressions.format_expression(domain.space) == printed


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_a_piece_prints_one_card_whichever_handle_reaches_it(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    # for a line that reads no wire both handles reach one record, so that
    # its two cards are one computation printed twice
    assert pieces_with_two_cards(cards_through_two_handles(stage)) == []


def test_the_comparison_of_two_cards_reports_a_piece_whose_card_has_one_symbol_changed(cons):
    title = "backward policy / Pullback"
    cards_with_one_symbol_changed = [
        (name, handle, printed.replace("𝑉", "𝑊", 1), other_handle, other)
        if (name, handle) == (title, THROUGH_SUB_BUILDERS)
        else (name, handle, printed, other_handle, other)
        for name, handle, printed, other_handle, other in cards_through_two_handles(cons)
    ]
    assert pieces_with_two_cards(cards_with_one_symbol_changed) == [
        f"{title}: the card through {THROUGH_SUB_BUILDERS} differs from the card through "
        f"{THROUGH_PRIMITIVES}"
    ]


def test_the_card_of_a_box_of_the_wiring_is_refused_under_the_rule_target_version(retiree_death):
    # the test reads this stage because its forward builders graph is
    # refused, and the query for the card of a box disregards that refusal
    graph = retiree_death.initial.forward.graph
    block = next(box for box in graph.boxes if box.name == "dcsn_to_cntn")
    spider = next(box for box in block.arg.boxes if isinstance(box, Spider))
    # the package places no box of the wiring in a graph of the stage
    with pytest.raises(TargetError) as refused:
        denotations.card(retiree_death, spider)
    assert refused.value.rule == "target-version"


# one row for each kind of piece whose class defines `denote`
@pytest.mark.parametrize(
    "reach",
    [
        pytest.param(lambda stage: stage, id="the-stage"),
        pytest.param(lambda stage: stage.builder.bwd, id="a-builders-graph"),
        pytest.param(lambda stage: stage.builder["cntn_to_dcsn"], id="a-builder"),
        pytest.param(
            lambda stage: stage.builder.bwd["cntn_to_dcsn", "Pullback"], id="an-operation"
        ),
        pytest.param(
            lambda stage: stage.initial.backward["policy"]["optimality"],
            id="a-line-that-reads-no-wire",
        ),
        pytest.param(lambda stage: stage.cntn["V"], id="an-address"),
        pytest.param(lambda stage: stage.cntn["V"].func, id="a-function-reading"),
        pytest.param(lambda stage: stage.cntn["V"].var, id="a-variable-reading"),
        pytest.param(lambda stage: stage.cntn["a"].dist, id="a-measure-reading"),
        pytest.param(lambda stage: stage.dcsn["V"].d["m_d"], id="a-derivative-address"),
        pytest.param(
            lambda stage: stage.definitions["cons:g:dcsn_to_cntn"],
            id="a-record-of-the-definitions-table",
        ),
    ],
)
def test_math_equals_denote_on_each_kind_of_piece(cons_methodized, reach):
    piece = reach(cons_methodized)
    assert piece.math == piece.denote()


def test_the_definitions_table_denotes_an_identity_by_the_math_of_its_record(cons_methodized):
    identity = "cons:g:dcsn_to_cntn"
    definitions = cons_methodized.definitions
    assert definitions.denote(identity) == definitions[identity].math
