"""The graphs of a stage at each grain: their boxes, wires, ports, bubbles,
signatures and denotations, and the diagnostics and obligations of a stage."""

import gc
import re
import weakref
from collections import Counter, defaultdict
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest
from application_files import (
    BUFFER_STOCK_FILE,
    COPIED_FILES_FOLDER,
    CORPUS,
    ROOT,
    SAVING_STAGE_FILES,
    stage_file_id,
)
from discopy.frobenius import Box, Bubble, Hypergraph, Spider, Ty
from printed_text import PrintedStage
from skips import require_package
from snapshot.record import ELABORATED_FILES
from stage_builders import stage_from_file, stage_from_text
from stage_graphs import (
    boxes_with_wires,
    graphs_inside,
    graphs_of,
    interior_of,
    port_wires,
    wire_sorts,
)
from stage_texts import SECOND_VARIABLE, UNADMITTED_FAMILY_AT_ARRIVAL, changed, corpus_text
from two_sets import one_row_by_default

from bellman.display.drawing import to_drawing
from bellman.native.hypergraphs import copy_native
from bellman.native.records import Sort
from bellman.refusal_examples import INVERSE_EULER, TWO_NODES
from bellman.refusals import ConstructionError, NotConstructed
from bellman.stage import elaborate_stage, load_stage
from bellman.stage.binding_verbs import methodize
from bellman.stage.grains import graph_of, kind_of, wire_table
from bellman.syntax import terms
from bellman.syntax.walk import nodes


def test_a_drawing_types_the_wires_of_an_initial_diagram_as_objects_and_not_those_of_a_builder(
    buffer_stock,
):
    assert "!object" in buffer_stock.initial.forward.diagram().source
    assert "!object" not in buffer_stock.arvl.builder.fwd.diagram().source


# the inputs of the forward builders graph of a stage file in its reading on
# variables; the buffer-stock stage alone is in the default set
FORWARD_GRAPH_INPUTS = {
    BUFFER_STOCK_FILE: "in   (k≺, ψ, ξ)",
    "applications/life-cycle/declaration/stages/consumption/consumption.bl": (
        "in   (z_3≺, a_3≺, age_next≻)"
    ),
}


@pytest.mark.parametrize(
    "path",
    one_row_by_default(FORWARD_GRAPH_INPUTS, default=BUFFER_STOCK_FILE),
    ids=["a state and two shocks", "two states and a fixed input"],
)
def test_the_reading_of_the_forward_builders_graph_lists_its_states_shocks_and_fixed_inputs(
    read_only_stage_from_file, path
):
    reading = str(read_only_stage_from_file(path).builder.fwd.math)
    on_variables = reading.split("!var → !var")[1].split("!measure → !measure")[0]
    # the graph reads no state an earlier builder of it writes and no control
    assert FORWARD_GRAPH_INPUTS[path] in on_variables


# The roles of the variables that a line of a backward initial diagram reads
# at the perch of its own output, and that no box writes. A variable of one
# of these roles at that perch is a coordinate of the function that the line
# writes: in the builders graphs of `cons_obs.bl`, the sort of
# `cons_obs:function:cntn:c` has the coordinates `cons_obs:cntn:a` and
# `cons_obs:cntn:μ`.
ROLES_READ_WITHOUT_A_WRITER = ("state", "multiplier")


# the law of the shock `y` as `cons_savings_iid.bl` writes it, which two
# tests replace by a finite mixture
CONS_SAVINGS_IID_LAW = "Mixture((p_zero, 0), (1 - p_zero, LogNormal(μ_y, σ_y)))"


# A label of a measure's wire that is followed by coordinates: `μ`, then a
# subscript `_` with the label of the measure's branch where it has one, then
# a perch mark where it has one, then an opening parenthesis.
MEASURE_LABEL_WITH_COORDINATES = re.compile(r'μ(?:_[^\s"(]+)?[≺∼≻]?\(')


# The label of a measure's wire in a drawing: a label that opens with `μ`,
# followed by a tooltip that names the identity of a measure.
MEASURE_WIRE_LABEL = re.compile(r'label="μ[^"]*" tooltip="[^"]*:measure:')


def repeated_wire_identities(graph, name):
    """Each identity that two or more wires carry, in the graph or in a graph
    inside one of its bubbles."""
    violations = []
    for where, graph_or_interior in graphs_inside(graph, name):
        counts = Counter(str(sort.identity) for sort in wire_sorts(graph_or_interior))
        violations += [
            f"{where}: {count} wires carry the identity {identity}"
            for identity, count in counts.items()
            if count > 1
        ]
    return violations


def wires_written_by_two_boxes(graph, name):
    """Each wire that two or more boxes of the graph write; a bubble's lines,
    each listing the unknowns of a jointly solved system, are not read."""
    sorts = wire_sorts(graph)
    counts = Counter(wire for _, _, written in boxes_with_wires(graph) for wire in written)
    return [
        f"{name}: {count} boxes write the wire of {sorts[wire].identity}"
        for wire, count in counts.items()
        if count > 1
    ]


def wires_at_no_port(graph, name):
    """Each wire that stands at no input or output of the graph or of a box,
    in the graph or in a graph inside one of its bubbles."""
    violations = []
    for where, graph_or_interior in graphs_inside(graph, name):
        sorts = wire_sorts(graph_or_interior)
        inputs, outputs = port_wires(graph_or_interior)
        at_a_port = set(inputs) | set(outputs)
        for _, read, written in boxes_with_wires(graph_or_interior):
            at_a_port |= set(read) | set(written)
        violations += [
            f"{where}: the wire of {sorts[wire].identity} stands at no port"
            for wire in range(len(sorts))
            if wire not in at_a_port
        ]
    return violations


def wires_read_and_not_written(
    graph,
    name,
    roles_read_without_a_writer=(),
    *,
    variables_without_a_writer=None,
    perches_of_lines=None,
):
    """Each wire that a box reads, that no box writes, that is no input of the
    graph and that the arguments do not excuse, in the graph or its bubbles."""
    violations = []
    for where, graph_or_interior in graphs_inside(graph, name):
        sorts = wire_sorts(graph_or_interior)
        inputs, _ = port_wires(graph_or_interior)
        boxes = boxes_with_wires(graph_or_interior)
        written = set(inputs).union(*(outputs for _, _, outputs in boxes))
        for box, read, outputs in boxes:
            perches = {sorts[wire].perch for wire in outputs}
            perches |= (perches_of_lines or {}).get(box.name, set())
            for wire in read:
                sort = sorts[wire]
                # a variable of one of these roles at the perch of an output
                # of the box is a coordinate of the function that the box
                # writes
                excused = sort.role in roles_read_without_a_writer and sort.perch in perches
                allowed = variables_without_a_writer or {}
                excused = excused or sort.identity in allowed.get(box.name.split(".")[0], ())
                excused = excused or sort.identity in allowed.get(box.name, ())
                if wire not in written and not excused:
                    violations.append(
                        f"{where}: {box.name} reads {sort.identity}, which no box writes"
                    )
    return violations


def left_sides_of_lines(stage):
    """`(address, block, left side)` for each line of `stage` that is an
    equation, read from the definitions table of the stage."""
    for address, definition in stage.definitions.items():
        equations = definition.record.equations if definition.kind == "line" else ()
        left = getattr(equations[0], "lhs", None) if equations else None
        if left is not None:
            yield address, definition.identity.block, left


def variables_read_without_a_writer(stage):
    """The variables that lines of the backward initial diagram of `stage`
    may read although no box writes them, by block name or line address."""
    graph = stage.initial.backward.graph
    sorts = wire_sorts(graph)
    inputs, _ = port_wires(graph)
    constants = {sorts[wire].identity for wire in inputs if sorts[wire].constant}
    written = defaultdict(set)
    for _, block, left in left_sides_of_lines(stage):
        if not isinstance(left, terms.Operator):
            written[block] |= {
                node.symbol.name for node in nodes(left) if isinstance(node, terms.Sym)
            }
    boxes = boxes_with_wires(graph)
    kept = {
        sorts[wire].identity
        for block, _, outputs in boxes
        for wire in outputs
        if sorts[wire].identity.field not in written[block.name]
    }
    allowed = {
        block.name: {sorts[wire].identity for wire in read} & kept for block, read, _ in boxes
    }
    for address, definition in stage.definitions.items():
        equations = definition.record.equations if definition.kind == "line" else ()
        right = getattr(equations[0], "rhs", None) if equations else None
        # covers the law of a shock, not a law of motion, which no file needs
        if right is not None and any(
            isinstance(node, terms.Operator) and str(node.head).startswith("E")
            for node in nodes(right)
        ):
            allowed[address] = set(constants)
    return allowed


def perches_of_derivative_lines(stage):
    """The perches of the outputs of the block of each derivative line of
    `stage`, a line whose left side is a derivative, by the line's address."""
    # a derivative line writes no wire of the backward initial diagram, and the
    # value that it differentiates stands at these perches
    graph = stage.initial.backward.graph
    sorts = wire_sorts(graph)
    perches = {
        block.name: {sorts[wire].perch for wire in written}
        for block, _, written in boxes_with_wires(graph)
    }
    return {
        address: perches[block]
        for address, block, left in left_sides_of_lines(stage)
        if isinstance(left, terms.Operator) and left.head == "D" and block in perches
    }


def grains_with_other_inputs_or_outputs(graphs):
    """Each graph of `graphs` whose ordered inputs or outputs differ, by
    identity, from those of the first graph of its level and direction."""
    first = {}
    violations = []
    for level, direction, grain, graph in graphs:
        first_grain, first_graph = first.setdefault((level, direction), (grain, graph))
        for side, ours, theirs in (
            ("inputs", graph.dom, first_graph.dom),
            ("outputs", graph.cod, first_graph.cod),
        ):
            if ours != theirs:
                violations.append(
                    f"{level} {direction} {grain}: other {side} than the {first_grain} grain"
                )
    return violations


def bubbles_with_other_inputs_or_outputs(graph, name):
    """Each bubble at any depth of the graph whose ordered inputs or outputs
    differ by identity from those of the graph inside it."""
    violations = []
    for where, graph_or_interior in graphs_inside(graph, name):
        for box in graph_or_interior.boxes:
            interior = interior_of(box)
            if interior is None:
                continue
            for side, ours, theirs in (
                ("inputs", box.dom, interior.dom),
                ("outputs", box.cod, interior.cod),
            ):
                if ours != theirs:
                    violations.append(
                        f"{where}: the bubble {box.name} has other {side} than the graph inside it"
                    )
    return violations


def identities_with_two_sorts(graphs):
    """Each identity that wires carry with sorts of two or more different
    `repr` among `graphs`, the graphs inside bubbles included."""
    # the package checks that an identity carries one typing only while it
    # types a stage, so the graphs of the grains built after need this check
    sorts = defaultdict(set)
    for level, direction, grain, graph in graphs:
        if isinstance(graph, NotConstructed):
            continue
        for _, graph_or_interior in graphs_inside(graph, f"{level} {direction} {grain}"):
            for sort in wire_sorts(graph_or_interior):
                sorts[str(sort.identity)].add(repr(sort))
    return [
        f"the identity {identity} carries {len(printed_sorts)} sorts"
        for identity, printed_sorts in sorts.items()
        if len(printed_sorts) > 1
    ]


def without_box(graph, name):
    """The hypergraph `graph` without its box called `name`; the wires of
    that box stay in the graph."""
    kept = [index for index, box in enumerate(graph.boxes) if box.name != name]
    return Hypergraph(
        graph.dom,
        graph.cod,
        tuple(graph.boxes[index] for index in kept),
        (graph.dom_wires, tuple(graph.box_wires[index] for index in kept), graph.cod_wires),
    )


@pytest.fixture(scope="module")
def stage_of_a_family_not_admitted():
    """The stage of `UNADMITTED_FAMILY_AT_ARRIVAL`, whose shock `z` is drawn
    from a family for which the package constructs no forward measure."""
    return stage_from_text(UNADMITTED_FAMILY_AT_ARRIVAL)


@pytest.fixture(scope="module")
def stage_with_an_external_call_in_its_utility(cons_with_egm_lines_text):
    """The stage `cons` with the lines of the endogenous grid method, whose
    utility calls `neverdef`, which no definition of the stage declares."""
    return stage_from_text(cons_with_egm_lines_text.replace("c^(1-ρ)/(1-ρ)", "neverdef(c)/(1-ρ)"))


@pytest.fixture(scope="module")
def stage_with_a_call_of_a_law_name_in_its_utility(cons_with_egm_lines_text):
    """`cons` with the lines of the endogenous grid method, whose utility calls
    `Scaled`, an operation on distributions, which no definition declares."""
    return stage_from_text(cons_with_egm_lines_text.replace("c^(1-ρ)/(1-ρ)", "Scaled(c, 2)/(1-ρ)"))


@pytest.fixture(scope="module")
def stage_with_an_external_call_in_a_shock_law():
    """The stage of `TWO_NODES` with its shock `y` drawn from `N(log(1),1)`,
    whose mean calls `log`, which no definition of the stage declares."""
    # the last argument, 1, replaces the first law of the text alone, the law
    # of `y`
    return stage_from_text(TWO_NODES.replace("N(0,1)", "N(log(1),1)", 1))


def second_variable_text(definitions, line="B = f(c)"):
    """`SECOND_VARIABLE` with the lines `definitions` before its first block
    and with `line`, which defines B, in its block `cntn_to_dcsn`."""
    return changed(
        SECOND_VARIABLE,
        ("\n\n[id=arvl_to_dcsn", f"\n{definitions}\n[id=arvl_to_dcsn"),
        ("W = c + W[>]/2\n", f"W = c + W[>]/2\n    {line}\n"),
    )


@pytest.fixture(scope="module")
def stage_with_unbound_functions():
    """`SECOND_VARIABLE` whose feasible set and whose functions f, δ and h
    depend on the unbound functions g_sym, f_sym and δ_sym."""
    definitions = (
        "f(x : ℝ₊) := f_sym(x)\nδ(r : ℝ₊, n : ℤ) := δ_sym(r, n)\nh(x : ℝ₊) := 2*f(x) + 1\n"
    )
    return stage_from_text(changed(second_variable_text(definitions), ("[0, x]", "[0, g_sym(x)]")))


@pytest.fixture(scope="module")
def stage_calling_sqrt_abs_min_and_max():
    """`SECOND_VARIABLE` whose functions f, s, p, q and r have the formulas
    sqrt(x), abs(x), min(x, 1), max(x, 1) and sqrt(x, 2)."""
    definitions = (
        "f(x : ℝ₊) := sqrt(x)\ns(x : ℝ₊) := abs(x)\n"
        "p(x : ℝ₊) := min(x, 1)\nq(x : ℝ₊) := max(x, 1)\nr(x : ℝ₊) := sqrt(x, 2)\n"
    )
    return stage_from_text(second_variable_text(definitions))


@pytest.fixture(scope="module")
def stage_defining_its_own_sqrt_and_min():
    """`SECOND_VARIABLE` with functions of its own named sqrt and min, and
    the functions f and p, whose formulas sqrt(x) and min(x, 1) call them."""
    definitions = (
        "sqrt(a : ℝ₊) := 2*a + 1\nmin(a : ℝ, b : ℝ) := a + b\n"
        "f(x : ℝ₊) := sqrt(x)\np(x : ℝ₊) := min(x, 1)\n"
    )
    return stage_from_text(second_variable_text(definitions))


@pytest.fixture(scope="module")
def backward_drawing_of_sa_savings(sa_savings):
    """The source of the drawing of the backward builders graph of
    `sa_savings.bl` at the sub-builder grain."""
    return to_drawing(sa_savings.builder.bwd.sub_builders.graph).source


@pytest.fixture(scope="module")
def forward_drawings(sa_savings, tenure):
    """The source of the drawing of the forward builders graph at the
    primitive grain of `sa_savings.bl` and of `tenure.bl`, by fixture name."""
    return {
        name: to_drawing(stage.builder.fwd.primitives.graph).source
        for name, stage in (("sa_savings", sa_savings), ("tenure", tenure))
    }


@pytest.fixture
def answer_of_a_collected_stage():
    """The record `math` answers for a builder of `cons.bl` and what it gave,
    held after the stage is deleted and collected."""
    stage = stage_from_text(corpus_text("cons"), "detached.bl")
    answer = stage.builder.bwd["cntn_to_dcsn"].math
    held = SimpleNamespace(
        stage=weakref.ref(stage),
        answer=answer,
        inputs=answer.inputs,
        outputs=answer.outputs,
        pieces=answer.pieces,
        wire=answer.inputs[0],
        wire_hash=hash(answer.inputs[0]),
    )
    del stage
    gc.collect()
    return held


# --- the query of a graph ---


@pytest.mark.parametrize(
    ("level", "direction", "grain", "message"),
    [
        pytest.param(
            "diagram",
            "backward",
            "builder",
            "level must be 'initial' or 'builders'",
            id="an-unknown-level",
        ),
        pytest.param("builders", None, "builder", "require direction=", id="no-direction"),
        pytest.param(
            "builders", "backward", "fine", "grain must be one of", id="an-unknown-grain"
        ),
    ],
)
def test_graph_of_refuses_a_level_a_direction_or_a_grain_that_names_no_graph(
    cons, level, direction, grain, message
):
    with pytest.raises(ValueError, match=message):
        graph_of(cons, level, direction, grain)


# --- the labels of the wires in a drawing ---


@pytest.mark.parametrize(
    ("identity", "label"),
    [
        pytest.param(
            "sa_savings:function:cntn:V", "𝑉≻(a)", id="continuation-value-at-an-input-of-the-graph"
        ),
        pytest.param(
            "sa_savings:function:dcsn:CE",
            "𝐶𝐸∼(m_d, ν)",
            id="risk-certainty-equivalent-at-a-state-and-a-shock-between-two-boxes",
        ),
        pytest.param(
            "sa_savings:function:dcsn:AMB",
            "𝐴𝑀𝐵∼(m_d)",
            id="ambiguity-certainty-equivalent-at-a-state-between-two-boxes",
        ),
        pytest.param(
            "sa_savings:function:dcsn:V", "𝑉∼(m_d)", id="decision-value-at-an-output-of-the-graph"
        ),
    ],
)
def test_a_function_wire_is_labeled_by_its_function_at_the_coordinates_of_its_sort(
    backward_drawing_of_sa_savings, identity, label
):
    assert f'label="{label}" tooltip="{identity} — {label}"' in backward_drawing_of_sa_savings


@pytest.mark.parametrize(
    ("stage_name", "identity", "label"),
    [
        pytest.param(
            "sa_savings",
            "sa_savings:measure:dcsn",
            "μ∼",
            id="sa-savings-decision-measure-at-an-input-of-the-graph",
        ),
        pytest.param(
            "sa_savings",
            "sa_savings:measure:cntn",
            "μ≻",
            id="sa-savings-continuation-measure",
        ),
        pytest.param("tenure", "tenure:measure:arvl", "μ≺", id="tenure-arrival-measure"),
        pytest.param(
            "tenure",
            "tenure:measure:dcsn",
            "μ∼",
            id="tenure-decision-measure-between-two-boxes",
        ),
        pytest.param(
            "tenure",
            "tenure:measure:cntn:keep",
            "μ_keep≻",
            id="tenure-continuation-measure-of-the-branch-keep",
        ),
        pytest.param(
            "tenure",
            "tenure:measure:cntn:adjust",
            "μ_adjust≻",
            id="tenure-continuation-measure-of-the-branch-adjust",
        ),
    ],
)
def test_a_measure_wire_is_labeled_mu_with_its_perch_mark_and_the_label_of_its_branch_if_any(
    forward_drawings, stage_name, identity, label
):
    assert f'label="{label}" tooltip="{identity} — {label}"' in forward_drawings[stage_name]


@pytest.mark.parametrize(
    "stage_name",
    [
        pytest.param("sa_savings", id="sa-savings"),
        pytest.param("tenure", id="tenure-with-an-arrival-measure-and-two-branches"),
    ],
)
def test_no_measure_wire_is_labeled_with_coordinates(forward_drawings, stage_name):
    # `sa_savings.bl` has no arrival perch, and so no arrival measure; the
    # first assert statement checks that the drawing labels a measure's wire
    assert MEASURE_WIRE_LABEL.search(forward_drawings[stage_name]) is not None
    assert MEASURE_LABEL_WITH_COORDINATES.findall(forward_drawings[stage_name]) == []


# --- the diagnostics of a stage ---


def test_the_diagnostics_of_the_consumption_stage_answer_with_nothing_missing(cons):
    # `forward_map` names the lines that read a variable of a later perch
    # through a transition that the stage does not write, and `builder_choice`
    # the pairs of perches that several builders could serve; `unread_inputs`
    # names the value inputs that a backward header lists and no line reads,
    # and the policy header of `cons.bl` lists `V[>]` alone, which its lines
    # read
    assert dict(cons.diagnostics()) == {
        "complete_signature": True,
        "missing_builders": (),
        "exposed_inputs": (),
        "unused_outputs": (),
        "forward_map": (),
        "builder_choice": (),
        "external_calls": (),
        "unread_inputs": (),
        "ready_for_interpretation": True,
    }


@pytest.mark.parametrize(
    ("stage_name", "ready"),
    [
        pytest.param("cons", True, id="the-consumption-stage"),
        pytest.param(
            "stage_of_a_family_not_admitted", False, id="a-forward-builders-graph-refused"
        ),
        pytest.param(
            "stage_with_an_external_call_in_its_utility",
            False,
            id="an-external-call-in-a-function",
        ),
        pytest.param(
            "stage_with_an_external_call_in_a_shock_law",
            False,
            id="an-external-call-in-a-shock-law",
        ),
    ],
)
def test_readiness_for_interpretation_needs_the_forward_builders_graph_and_no_external_call(
    request, stage_name, ready
):
    stage = request.getfixturevalue(stage_name)
    assert stage.diagnostics()["ready_for_interpretation"] is ready


@pytest.mark.parametrize(
    ("stage_name", "calls"),
    [
        pytest.param(
            "stage_with_an_external_call_in_its_utility",
            [("neverdef", 1)],
            id="in-the-body-of-a-function",
        ),
        pytest.param(
            "stage_with_an_external_call_in_a_shock_law",
            [("log", 1)],
            id="in-a-parameter-of-a-shock-law",
        ),
        pytest.param(
            "stage_with_a_call_of_a_law_name_in_its_utility",
            [("Scaled", 2)],
            id="the-name-of-a-law-outside-a-distribution-line",
        ),
    ],
)
def test_a_call_of_an_undeclared_function_is_listed_as_external_with_its_count_of_arguments(
    request, stage_name, calls
):
    external_calls = request.getfixturevalue(stage_name).diagnostics()["external_calls"]
    # each entry is the address of the call, the name of the function and
    # the count of its arguments
    assert [entry[1:] for entry in external_calls] == calls


def test_the_forward_builders_graph_is_constructed_for_a_shock_distribution_with_an_external_call(
    stage_with_an_external_call_in_a_shock_law,
):
    graph = stage_with_an_external_call_in_a_shock_law.builder.fwd.graph
    assert isinstance(graph, Hypergraph)


@pytest.mark.parametrize(
    ("identity", "row"),
    [
        pytest.param(
            "consumption:function:f",
            "  𝑓  : (x : ℝ₊),  x ↦ 𝑓_sym(x),  𝑓_sym unbound",
            id="a-function-of-one-argument",
        ),
        pytest.param(
            "consumption:function:δ",
            "  𝛿  : (r : ℝ₊, n : ℤ),  (r, n) ↦ 𝛿_sym(r, n),  𝛿_sym unbound",
            id="a-function-of-two-arguments",
        ),
        pytest.param(
            "consumption:function:h",
            "  ℎ  : (x : ℝ₊),  x ↦ 2 · 𝑓(x) + 1,  𝑓_sym unbound",
            id="a-function-that-applies-a-declared-function",
        ),
        pytest.param(
            "consumption:correspondence:Γ_c",
            "  Γ_c  : ℝ ⇉ ℝ₊,  x ↦ [0, 𝑔_sym(x)],  𝑔_sym unbound",
            id="a-correspondence",
        ),
    ],
)
def test_the_card_of_a_function_or_correspondence_names_each_unbound_function_after_its_rule(
    stage_with_unbound_functions, identity, row
):
    card = str(stage_with_unbound_functions.definitions[identity].math)
    assert row in card.splitlines()


def test_the_card_of_a_function_that_calls_sqrt_prints_its_set_of_values_and_no_word_unbound(
    stage_calling_sqrt_abs_min_and_max,
):
    card = str(stage_calling_sqrt_abs_min_and_max.definitions["consumption:function:f"].math)
    assert "  𝑓  : (x : ℝ₊) → ℝ,  x ↦ sqrt(x)" in card.splitlines()
    assert "unbound" not in card


def test_the_card_of_a_call_of_sqrt_with_two_arguments_is_unresolved_with_the_reason(
    stage_calling_sqrt_abs_min_and_max,
):
    card = str(stage_calling_sqrt_abs_min_and_max.definitions["consumption:function:r"].math)
    assert "UNRESOLVED[r; one argument for sqrt]" in card


def test_the_card_of_a_function_calling_the_stage_s_own_sqrt_prints_the_values_of_that_function(
    stage_defining_its_own_sqrt_and_min,
):
    card = str(stage_defining_its_own_sqrt_and_min.definitions["consumption:function:f"].math)
    assert "  𝑓  : (x : ℝ₊) → [1, ∞),  x ↦ 𝑠𝑞𝑟𝑡(x)" in card.splitlines()


# Each row: the formula of the function f that the line `B = f(c)` calls, and
# the two phrases of the refusal of `func` that name the call and what the
# author writes. Each row elaborates a stage, and the first row is in the
# default set.
@pytest.mark.parametrize(
    "case",
    one_row_by_default(
        [
            (
                "f_sym(x)",
                "the call f_sym(x) of the unbound function f_sym",
                "write the formula of f_sym in the stage file, or read the kernel at its math",
            ),
            (
                "log(x + 1)",
                "the call log(x + 1) of a function no definition of the stage declares",
                "define that function in closed form, or read the kernel at its math",
            ),
        ]
    ),
    ids=["an-unbound-function", "a-function-that-the-package-defines"],
)
def test_func_refused_at_an_unbound_function_asks_for_its_formula_and_at_log_for_a_closed_form(
    case,
):
    formula, *phrases = case
    stage = stage_from_text(second_variable_text(f"f(x : ℝ₊) := {formula}\n"))
    with pytest.raises(ConstructionError) as refused:
        stage.builder["cntn_to_dcsn"].G["B"].func(0.5)
    assert refused.value.rule == "kernel-form"
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


# Each row: a stage text, the title of one of its cards, and the line of that
# card that prints a call: the mark of a call that the package does not hold
# as written, and `log` in the rule of a function. Each row elaborates a
# stage, and the first row is in the default set.
@pytest.mark.parametrize(
    "case",
    one_row_by_default(
        [
            (
                second_variable_text("", "B = h_sym(c)"),
                "backward cntn_to_dcsn",
                "           𝐵∼(m) = UNRESOLVED[h_sym; mathematical definition]",
            ),
            (
                second_variable_text("σ : ℝ₊₊\nψ ~ LogNormal(f_sym(1), σ)\n", "B = c"),
                "consumption:distribution:ψ",
                "  ψ    ~ LogNormal(UNRESOLVED[f_sym; mathematical definition], σ)",
            ),
            (
                changed(INVERSE_EULER, ("c = c[>]  ", "c = upper_env(m[>], c[>])  ")),
                "backward policy",
                "     rule: 𝑐∼(m) = UNRESOLVED[upper_env; mathematical definition]        on ℝ₊",
            ),
            (
                second_variable_text("f(x : ℝ₊) := log(x + 1)\n"),
                "consumption:function:f",
                "  𝑓  : (x : ℝ₊) → ℝ,  x ↦ log(x + 1)",
            ),
        ]
    ),
    ids=[
        "an-unbound-function-in-a-line-of-a-block",
        "an-unbound-function-in-the-law-of-a-shock",
        "upper_env-in-a-line-of-a-policy-block",
        "log-in-the-formula-of-a-function",
    ],
)
def test_a_call_not_held_as_written_prints_its_mark_and_a_call_of_log_prints_log(case):
    text, title, line = case
    cards = {title: card for title, card, _ in PrintedStage(stage_from_text(text))}
    assert line in cards[title].splitlines()


# --- the obligations of a stage ---


def test_a_relation_that_no_operator_realizes_is_retained_with_an_obligation_on_its_line():
    path = f"{COPIED_FILES_FOLDER}/rendahl-2015/growth.bl"
    stage = stage_from_text((ROOT / path).read_text(encoding="utf-8"), path)
    retained = [item for item in stage.obligations() if item.condition == "retained-relation"]
    assert [str(item.entries[0]) for item in retained] == ["cntn_to_dcsn.slackness"]
    assert "no operator of the builder realises it" in retained[0].explanation


def test_the_elaboration_records_law_support_on_a_shock_with_an_atom_outside_its_set():
    text = corpus_text("cons_savings_iid")
    assert text.count(CONS_SAVINGS_IID_LAW) == 1
    stage = stage_from_text(text.replace(CONS_SAVINGS_IID_LAW, "Mixture((0.5, -1), (0.5, 1))"))
    support = [item for item in stage.obligations() if item.condition == "law-support"]
    assert [str(item.entries[0]) for item in support] == ["cons_savings_iid:shck:y"]
    assert "gives probability only to values in the declared shock set" in support[0].explanation


# Each row: the set declared for the control c, and the explanations of the
# conditions that the stage records on the argument of the line `B = sqrt(c)`.
# Each row elaborates a stage, and the first row is in the default set.
@pytest.mark.parametrize(
    "case",
    one_row_by_default(
        [
            (
                "ℝ",
                [
                    "The argument for x of bellman:function:sqrt at cntn_to_dcsn.2, from ℝ, "
                    "must belong to ℝ₊."
                ],
            ),
            ("ℝ₊", []),
        ]
    ),
    ids=["the-reals", "the-nonnegative-reals"],
)
def test_a_call_of_sqrt_records_a_condition_on_an_argument_whose_set_holds_a_negative_number(
    case,
):
    declared, explanations = case
    text = second_variable_text("", "B = sqrt(c)")
    stage = stage_from_text(text.replace("c : ℝ₊ @ !ctrl", f"c : {declared} @ !ctrl"))
    recorded = [
        item.explanation
        for item in stage.obligations()
        if item.condition == "function-argument-domain-inclusion"
    ]
    assert recorded == explanations


# --- denotations, signatures, descriptions and types ---


def test_a_wire_of_the_record_math_answers_refuses_a_new_identity_and_keeps_its_hash(
    answer_of_a_collected_stage,
):
    held = answer_of_a_collected_stage
    with pytest.raises(FrozenInstanceError):
        held.wire.identity = held.outputs[0].identity
    assert hash(held.wire) == held.wire_hash


def test_the_graphs_of_two_elaborations_of_one_stage_file_are_equal(cons):
    # `differing_graph_triples` compares the parts of two graphs first, so this
    # test alone asks `==` of two graphs of equal content
    of_the_stage = ("builders", "backward", "primitive")
    elaborated_anew = stage_from_file(CORPUS["cons"])
    assert graph_of(cons, *of_the_stage) == graph_of(elaborated_anew, *of_the_stage)


def test_a_wire_of_a_signature_is_the_pair_of_its_identity_and_its_printed_type(cons):
    [wire] = cons.builder.bwd["cntn_to_dcsn"].signature().inputs
    identity, printed_type = wire
    assert identity == wire.identity
    # the printed type names the argument of the function, as the wire's
    # line of the signature does
    assert printed_type == "(a : Xa) → [−∞, ∞)"
    assert wire == (identity, printed_type)
    assert (identity, printed_type) == wire
    assert hash(wire) == hash((identity, printed_type))


def test_a_calibrated_and_methodized_version_keeps_the_type_of_the_input_of_its_decision_builder(
    cons, cons_methodized
):
    symbolic = cons.dcsn.builder.bwd.signature().inputs[0].mathematical_type
    methodized = cons_methodized.dcsn.builder.bwd.signature().inputs[0].mathematical_type
    assert symbolic == methodized
    assert hash(symbolic) == hash(methodized)


def test_the_expression_of_a_function_does_not_depend_on_the_name_of_its_argument(cons):
    text = corpus_text("cons")
    utility = "𝑢(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)"
    assert text.count(utility) == 1
    renamed = stage_from_text(text.replace(utility, "𝑢(d : ℝ₊₊) := d^(1-ρ)/(1-ρ)"))
    original = cons.definitions["cons:function:𝑢"].math.denoted[0].expression
    assert renamed.definitions["cons:function:𝑢"].math.denoted[0].expression == original


def test_a_call_of_log_with_two_arguments_leaves_the_expression_unresolved_with_the_reason():
    stage = stage_from_text(corpus_text("cons").replace("c^(-ρ)", "log(c,c)"))
    marginal = stage.definitions["cons:function:𝑑𝑢"].math.denoted[0]
    printed = str(marginal.expression)
    assert [
        phrase for phrase in ("UNRESOLVED", "one argument for log") if phrase not in printed
    ] == []


# --- the wire table and the numbers of coordinates ---


@pytest.mark.parametrize(
    "methodized",
    [
        pytest.param(False, id="a-copy-that-carries-the-wire-table"),
        pytest.param(True, id="a-copy-of-the-methodized-version-that-builds-its-wire-table-again"),
    ],
)
def test_a_copy_of_a_stage_raises_the_refusal_of_its_wire_table_anew_with_notes_of_its_own(
    methodized,
):
    # `gourinchas-parker-2002/retire.bl`, a copy of a stage file kept with the
    # tests, holds such a refusal, for its block `cntn_to_dcsn`, which no rule
    # assigns to a direction; the table of the sorts of its wires,
    # `wire_table`, raises it when asked for the rows of the backward
    # direction
    stage = elaborate_stage(
        load_stage(ROOT / COPIED_FILES_FOLDER / "gourinchas-parker-2002/retire.bl")
    )
    with pytest.raises(NotConstructed) as first_refusal:
        wire_table(stage).rows("backward")
    first_refusal.value.add_note("Stage occurrence: periods[0].stages['retire']")
    # a copy that `copy_native` makes of the stage carries the wire table
    # that the stage keeps, with a copy of its refusal; `methodize` returns a
    # new stage version, elaborated anew from the stage file, which keeps no
    # wire table, so a copy of the methodized version builds its wire table
    # again
    copy = copy_native(methodize(stage, []) if methodized else stage)
    with pytest.raises(NotConstructed) as carried:
        wire_table(copy).rows("backward")
    assert carried.value is not first_refusal.value and str(carried.value) == str(
        first_refusal.value
    )
    assert getattr(carried.value, "__notes__", []) == []
    carried.value.add_note("Stage occurrence: periods[1].stages['retire']")
    assert first_refusal.value.__notes__ == ["Stage occurrence: periods[0].stages['retire']"]


# --- the wires, ports, bubbles and sorts of every graph ---


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_no_two_wires_of_a_graph_carry_one_identity(read_only_stage_from_file, stage_file):
    violations = []
    for level, direction, grain, graph in graphs_of(read_only_stage_from_file(stage_file)):
        if isinstance(graph, NotConstructed):
            continue
        violations += repeated_wire_identities(graph, f"{level} {direction} {grain}")
    assert violations == []


# the default row is `adjuster_saving.bl`, whose two Euler equations are
# solved jointly for c and h_choice, so that the lines of the system must be
# one box at each grain of its backward initial diagram
@pytest.mark.parametrize(
    "stage_file",
    one_row_by_default(ELABORATED_FILES, default=ROOT / SAVING_STAGE_FILES["adjuster_saving"]),
    ids=stage_file_id,
)
def test_no_wire_of_a_graph_is_written_by_two_boxes(read_only_stage_from_file, stage_file):
    violations = []
    for level, direction, grain, graph in graphs_of(read_only_stage_from_file(stage_file)):
        if isinstance(graph, NotConstructed):
            continue
        violations += wires_written_by_two_boxes(graph, f"{level} {direction} {grain}")
    assert violations == []


def test_repeated_wire_identities_reports_an_input_whose_reader_takes_a_new_wire():
    graph = stage_from_file(CORPUS["cons"]).builder.bwd.primitives.graph
    reader = [box.name for box in graph.boxes].index("policy:Pullback")
    box_wires = list(graph.box_wires)
    box_wires[reader] = ((len(graph.spider_types),), box_wires[reader][1])
    split = Hypergraph(
        graph.dom, graph.cod, graph.boxes, (graph.dom_wires, tuple(box_wires), graph.cod_wires)
    )
    assert repeated_wire_identities(split, "split") == [
        "split: 2 wires carry the identity cons:function:cntn:V"
    ]


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_wire_of_a_graph_stands_at_a_port(read_only_stage_from_file, stage_file):
    violations = []
    for level, direction, grain, graph in graphs_of(read_only_stage_from_file(stage_file)):
        if isinstance(graph, NotConstructed):
            continue
        violations += wires_at_no_port(graph, f"{level} {direction} {grain}")
    assert violations == []


def test_wires_at_no_port_reports_a_wire_added_at_no_port(cons):
    graph = cons.builder.bwd.primitives.graph
    measure = next(
        sort
        for sort in wire_sorts(cons.builder.fwd.primitives.graph)
        if str(sort.identity) == "cons:measure:arvl"
    )
    added = Hypergraph(
        graph.dom, graph.cod, graph.boxes, graph.wires, graph.spider_types + (Ty(measure),)
    )
    assert wires_at_no_port(added, "added") == [
        "added: the wire of cons:measure:arvl stands at no port"
    ]


def test_a_box_of_the_wiring_gives_the_perch_of_its_variable_as_its_kind(cons):
    graph = cons.initial.backward.graph
    block = next(box for box in graph.boxes if box.name == "cntn_to_dcsn")
    spider = next(box for box in block.arg.boxes if isinstance(box, Spider))
    assert kind_of(spider) == "dcsn"


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_wire_that_a_box_reads_is_written_in_its_graph(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    allowed = {
        "variables_without_a_writer": variables_read_without_a_writer(stage),
        "perches_of_lines": perches_of_derivative_lines(stage),
    }
    violations = []
    for level, direction, grain, graph in graphs_of(stage):
        if isinstance(graph, NotConstructed):
            continue
        name = f"{level} {direction} {grain}"
        if (level, direction) == ("initial", "backward"):
            violations += wires_read_and_not_written(
                graph, name, ROLES_READ_WITHOUT_A_WRITER, **allowed
            )
        else:
            violations += wires_read_and_not_written(graph, name)
    assert violations == []


def test_wires_read_and_not_written_reports_a_wire_whose_writer_is_removed():
    graph = stage_from_file(CORPUS["cons"]).builder.bwd.primitives.graph
    removed = without_box(graph, "cntn_to_dcsn:Pullback")
    assert wires_read_and_not_written(removed, "removed") == [
        "removed: cntn_to_dcsn:Aggregation reads cons:function:cntn:V:g, which no box writes"
    ]


def test_wires_read_and_not_written_reports_a_wire_in_a_bubble_whose_writer_is_removed():
    graph = stage_from_file(CORPUS["cons"]).builder.bwd.graph
    bubble = next(box for box in graph.boxes if box.name == "cntn_to_dcsn")
    interior = without_box(Hypergraph.from_diagram(bubble.arg), "cntn_to_dcsn:Pullback")
    diagram = interior.to_diagram()
    changed_bubble = Bubble(diagram, dom=bubble.dom, cod=bubble.cod, name=bubble.name)
    changed = Hypergraph(
        graph.dom,
        graph.cod,
        tuple(changed_bubble if box is bubble else box for box in graph.boxes),
        graph.wires,
    )
    assert wires_read_and_not_written(changed, "changed") == [
        "changed / cntn_to_dcsn: cntn_to_dcsn:Aggregation reads cons:function:cntn:V:g, "
        "which no box writes"
    ]


def test_wires_read_and_not_written_reports_a_state_read_at_another_perch_than_the_output():
    graph = stage_from_file(CORPUS["cons"]).initial.backward.primitives.graph
    sorts = wire_sorts(graph)
    arrival_value_wire = [str(sort.identity) for sort in sorts].index("cons:arvl:V")
    index = [box.name for box in graph.boxes].index("policy.optimality")
    optimality_box = graph.boxes[index]
    optimality_box_writing_the_arrival_value = Box(
        optimality_box.name, optimality_box.dom, Ty(sorts[arrival_value_wire])
    )
    box_wires = list(graph.box_wires)
    box_wires[index] = (box_wires[index][0], (arrival_value_wire,))
    changed = Hypergraph(
        graph.dom,
        graph.cod,
        tuple(
            optimality_box_writing_the_arrival_value if box is optimality_box else box
            for box in graph.boxes
        ),
        (graph.dom_wires, tuple(box_wires), graph.cod_wires),
    )
    assert wires_read_and_not_written(changed, "changed", ROLES_READ_WITHOUT_A_WRITER) == [
        "changed: policy.optimality reads cons:dcsn:m_d, which no box writes"
    ]


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_the_five_grains_of_a_graph_have_the_same_inputs_and_outputs(
    read_only_stage_from_file, stage_file
):
    graphs = [
        (level, direction, grain, graph)
        for level, direction, grain, graph in graphs_of(read_only_stage_from_file(stage_file))
        if not isinstance(graph, NotConstructed)
    ]
    assert grains_with_other_inputs_or_outputs(graphs) == []


def test_grains_with_other_inputs_or_outputs_reports_a_grain_without_its_last_output():
    stage = stage_from_file(CORPUS["cons"])
    primitive = stage.builder.bwd.primitives.graph
    shorter = Hypergraph(
        primitive.dom,
        primitive.cod[:-1],
        primitive.boxes,
        (primitive.dom_wires, primitive.box_wires, primitive.cod_wires[:-1]),
    )
    graphs = [
        (level, direction, grain, shorter if grain == "primitive" else graph)
        for level, direction, grain, graph in graphs_of(stage)
        if (level, direction) == ("builders", "backward")
    ]
    assert grains_with_other_inputs_or_outputs(graphs) == [
        "builders backward primitive: other outputs than the builder grain"
    ]


# the default row is adjuster_cons.bl, which holds a bubble with two outputs
@pytest.mark.parametrize(
    "stage_file",
    one_row_by_default(
        ELABORATED_FILES,
        default=ROOT / "applications/durables/declaration/stages/adjuster_cons/adjuster_cons.bl",
    ),
    ids=stage_file_id,
)
def test_every_bubble_has_the_inputs_and_outputs_of_the_graph_inside_it(
    read_only_stage_from_file, stage_file
):
    violations = []
    for level, direction, grain, graph in graphs_of(read_only_stage_from_file(stage_file)):
        if isinstance(graph, NotConstructed):
            continue
        violations += bubbles_with_other_inputs_or_outputs(graph, f"{level} {direction} {grain}")
    assert violations == []


def test_bubbles_with_other_inputs_or_outputs_reports_a_graph_inside_with_inputs_reversed(cons):
    graph = cons.initial.forward.graph
    block = next(box for box in graph.boxes if box.name == "arvl_to_dcsn")
    interior = Hypergraph.from_diagram(block.arg)
    exchanged = Hypergraph(
        Ty(*reversed(interior.dom.inside)),
        interior.cod,
        interior.boxes,
        (tuple(reversed(interior.dom_wires)), interior.box_wires, interior.cod_wires),
    )
    changed_block = Bubble(exchanged.to_diagram(), dom=block.dom, cod=block.cod, name=block.name)
    changed = Hypergraph(
        graph.dom,
        graph.cod,
        tuple(changed_block if box is block else box for box in graph.boxes),
        graph.wires,
    )
    assert bubbles_with_other_inputs_or_outputs(changed, "changed") == [
        "changed: the bubble arvl_to_dcsn has other inputs than the graph inside it"
    ]


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_one_identity_has_one_sort_in_every_graph_of_a_stage(
    read_only_stage_from_file, stage_file
):
    assert identities_with_two_sorts(graphs_of(read_only_stage_from_file(stage_file))) == []


def test_identities_with_two_sorts_reports_an_identity_given_another_role():
    stage = stage_from_file(CORPUS["cons"])
    primitive = stage.builder.bwd.primitives.graph
    sorts = wire_sorts(primitive)
    [wire], _ = port_wires(primitive)
    input_sort = sorts[wire]
    sort_with_another_role = Sort(
        input_sort.identity,
        input_sort.kind,
        perch=input_sort.perch,
        role="state",
        domain=input_sort.domain,
        coordinates=input_sort.coordinates,
        derivatives=input_sort.derivatives,
    )
    types = tuple(
        Ty(sort_with_another_role) if number == wire else Ty(sort)
        for number, sort in enumerate(sorts)
    )
    changed = Hypergraph(primitive.dom, primitive.cod, primitive.boxes, primitive.wires, types)
    graphs = [
        (level, direction, grain, changed if grain == "primitive" else graph)
        for level, direction, grain, graph in graphs_of(stage)
        if (level, direction) == ("builders", "backward")
    ]
    assert identities_with_two_sorts(graphs) == [
        "the identity cons:function:cntn:V carries 2 sorts"
    ]


def test_the_symbolic_value_rule_preserves_the_scope_of_the_shock_expectation(ez_savings):
    sympy = require_package("sympy", extra="symbolic")

    (value, *_) = ez_savings.builder["cntn", "dcsn"].signature().outputs
    rule = value.rules[0].sympy
    (expectation,) = (
        call
        for call in rule.rhs.atoms(sympy.Function)
        if call.func == sympy.Function("Expectation")
    )
    law, integrand = expectation.args
    assert tuple(map(str, integrand.variables)) == tuple(map(str, law))
    assert set(integrand.variables).isdisjoint(expectation.free_symbols)
    assert integrand.expr.is_Pow
    # The certainty equivalent raises the expectation, then combines it with
    # current consumption. The two powers must stand outside the expectation.
    assert any(power.base == expectation for power in rule.rhs.atoms(sympy.Pow))
    assert rule.rhs.is_Pow and rule.rhs.base.is_Add


def test_the_sympy_read_of_a_formula_gives_sqrt_abs_min_and_max_as_the_functions_of_sympy(
    stage_calling_sqrt_abs_min_and_max,
):
    sympy = require_package("sympy", extra="symbolic")

    x = sympy.Symbol("x")
    definitions = stage_calling_sqrt_abs_min_and_max.definitions
    formulas = [definitions[f"consumption:function:{name}"].sympy[0].expr for name in "fspq"]
    assert formulas == [sympy.sqrt(x), sympy.Abs(x), sympy.Min(x, 1), sympy.Max(x, 1)]


def test_the_sympy_read_of_sqrt_called_with_two_arguments_is_an_undefined_function(
    stage_calling_sqrt_abs_min_and_max,
):
    sympy = require_package("sympy", extra="symbolic")

    definitions = stage_calling_sqrt_abs_min_and_max.definitions
    formula = definitions["consumption:function:r"].sympy[0].expr
    assert formula == sympy.Function("sqrt")(sympy.Symbol("x"), 2)


def test_the_sympy_read_keeps_a_call_of_the_stage_s_own_sqrt_or_min_an_undefined_function(
    stage_defining_its_own_sqrt_and_min,
):
    sympy = require_package("sympy", extra="symbolic")

    x = sympy.Symbol("x")
    definitions = stage_defining_its_own_sqrt_and_min.definitions
    formulas = [definitions[f"consumption:function:{name}"].sympy[0].expr for name in "fp"]
    assert formulas == [sympy.Function("sqrt")(x), sympy.Function("min")(x, 1)]
