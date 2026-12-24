"""Drawings of graphs, periods and trellises."""

import os
import re
import subprocess
import sys

import pytest
from application_files import CORPUS, ROOT, stage_file_id
from discopy.frobenius import Bubble, Hypergraph
from skips import require_package
from stage_builders import stage_from_text
from stage_graphs import GRAINS

from bellman.display import drawing as drawing_module
from bellman.display.drawing import FAILED_IMPORT, NO_LAYOUT, Drawing, to_drawing
from bellman.graphs.builders_graphs import bundles
from bellman.native.identity import box_identity
from bellman.native.labels import is_wiring
from bellman.period import diagram_period
from bellman.refusals import FactoryError
from bellman.stage.grains import graph_of
from bellman.stage.pieces import GraphHandle
from bellman.trellis import diagram_trellis, elaborate_trellis, load_recipe

# a stage whose backward block `expected_value` authors a node: the
# expectation of W over the income shock, marked `!node` and named `integrate`
STAGE_WITH_AN_AUTHORED_NODE = """@stage: arrival_value
β : (0,1)
R : ℝ₊₊
y : ℝ₊
y ~ LogNormal(0, 1)
[id=income, (a : ℝ₊, y) : !arvl -> (m : ℝ₊) : !dcsn] {
    m = R*a + y
}
[id=expected_value, (W : ℝ @ !vlu) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    EW = E_{y}(W) :: [id=integrate, !node]
    V[<] = β*EW
}
"""


# the twelve drawings of one stage: the two initial diagrams and the two
# builders graphs at the five grains
DRAWINGS = [("initial", direction, "builder") for direction in ("backward", "forward")] + [
    ("builders", direction, grain) for direction in ("backward", "forward") for grain in GRAINS
]


# the three models, the stages that each state a whole economic problem, by
# the names that the shared fixtures give them
MODELS = ("cons", "cons_savings_iid", "sa_savings")


# the width of a notebook cell and the height of a page, in inches
WIDTH_LIMIT, HEIGHT_LIMIT = 7.0, 13.5


# the drawings that stand taller than a page, each with its height in inches.
# Graphviz measures a label with the fonts of the machine, so a height
# differs a little between machines. A listed drawing taller than its
# recorded height fails the test as an unlisted one does, and a listed drawing
# that fits the page fails the test until its entry is deleted. No drawing is
# listed.
DRAWINGS_TALLER_THAN_A_PAGE = {}


DOT_NODE_LINE = re.compile(r'^\s*"(\w+)"\s*\[(.*)\];$')


DOT_EDGE_LINE = re.compile(r'^\s*"(\w+)"\s*->\s*"(\w+)"\s*(?:\[(.*)\])?;$')


DOT_ATTRIBUTE = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')


SVG_SIZE = re.compile(r'<svg width="([\d.]+)pt" height="([\d.]+)pt"')


# (stage fixture, level, direction, grain) of each graph whose drawing is
# compared with the text that `str` prints of it: the backward builders graph
# of `ez_savings` at three grains, and the builders graphs at the builder,
# sub-builder and primitive grains and the two initial diagrams of the stage
# with an authored node
LISTED_GRAPHS = [
    ("ez_savings", "builders", "backward", "builder"),
    ("ez_savings", "builders", "backward", "sub-builder"),
    ("ez_savings", "builders", "backward", "primitive"),
    *[
        ("stage_with_an_authored_node", "builders", direction, grain)
        for direction in ("backward", "forward")
        for grain in ("builder", "sub-builder", "primitive")
    ],
    ("stage_with_an_authored_node", "initial", "backward", "builder"),
    ("stage_with_an_authored_node", "initial", "forward", "builder"),
]


def tooltip_identity(attributes):
    """The identity that a tooltip names: the text before the em dash that
    separates it from the sentence that the card prints."""
    return attributes.get("tooltip", "").split(" — ", 1)[0]


def parts_shown_in_drawing(source):
    """The boxes, the wires and the incidences (box, wire, `in` or `out`) that
    the DOT text `source` shows, each box and wire named by its tooltip."""
    dot_nodes = {
        found.group(1): dict(DOT_ATTRIBUTE.findall(found.group(2)))
        for found in (DOT_NODE_LINE.match(line) for line in source.splitlines())
        if found and not DOT_EDGE_LINE.match(found.string)
    }
    boxes = {
        tooltip_identity(attributes)
        for name, attributes in dot_nodes.items()
        if name.startswith("b")
    }
    wires = {
        tooltip_identity(attributes)
        for name, attributes in dot_nodes.items()
        if name.startswith("w")
    }
    incidences = set()
    for line in source.splitlines():
        found = DOT_EDGE_LINE.match(line)
        if not found:
            continue
        source_name, target_name = found.group(1), found.group(2)
        attributes = dict(DOT_ATTRIBUTE.findall(found.group(3) or ""))
        if not attributes:
            if source_name.startswith("w"):
                incidences.add(
                    (
                        tooltip_identity(dot_nodes[target_name]),
                        tooltip_identity(dot_nodes[source_name]),
                        "in",
                    )
                )
            else:
                incidences.add(
                    (
                        tooltip_identity(dot_nodes[source_name]),
                        tooltip_identity(dot_nodes[target_name]),
                        "out",
                    )
                )
            continue
        # an arrow that carries a label is a wire folded into it
        folded = tooltip_identity(attributes)
        wires.add(folded)
        incidences.add((tooltip_identity(dot_nodes[source_name]), folded, "out"))
        incidences.add((tooltip_identity(dot_nodes[target_name]), folded, "in"))
    return boxes, wires, incidences


def parts_held_in_graph(graph):
    """The boxes, the wires and the incidences that `graph` holds at every
    depth, each wire spelled by its identities, a value bundle as one wire."""
    bundled = bundles(graph)

    def spelled(wire):
        return ", ".join(str(member) for member in bundled.get(wire.identity, (wire.identity,)))

    boxes, wires, incidences = set(), set(), set()

    def walk(part):
        inside = part if isinstance(part, Hypergraph) else Hypergraph.from_diagram(part)
        for spider in inside.spider_types:
            for wire in spider.inside:
                wires.add(spelled(wire))
        for box in part.to_diagram().boxes if isinstance(part, Hypergraph) else part.boxes:
            if is_wiring(box):
                continue
            if isinstance(box, Bubble):
                for wire in box.dom.inside + box.cod.inside:
                    wires.add(spelled(wire))
                walk(box.arg)
                continue
            boxes.add(str(box_identity(box)))
            for wire in box.dom.inside:
                wires.add(spelled(wire))
                incidences.add((str(box_identity(box)), spelled(wire), "in"))
            for wire in box.cod.inside:
                wires.add(spelled(wire))
                incidences.add((str(box_identity(box)), spelled(wire), "out"))

    for wire in graph.dom.inside + graph.cod.inside:
        wires.add(spelled(wire))
    walk(graph)
    return boxes, wires, incidences


def bubble_count(diagram):
    """The number of bubbles of a diagram, at every depth."""
    return sum(1 + bubble_count(box.arg) for box in diagram.boxes if isinstance(box, Bubble))


def graph_at(stage, level, direction, grain):
    """The graph of `stage` at a level, a direction and a grain: an initial
    diagram from `stage.initial`, and a builders graph from `graph_of`."""
    if level == "initial":
        return getattr(stage.initial, direction).graph
    return graph_of(stage, level, direction, grain)


def lines_with_tooltip(source, identity):
    """The lines of a DOT text whose tooltip opens with `identity`."""
    return [line for line in source.splitlines() if f'tooltip="{identity}' in line]


@pytest.fixture(scope="module")
def period_of_two_stages(cons, port):
    """The drawing of one period of the portfolio stage `port` and the
    consumption stage `cons`, which the connector `m_next → m` joins."""
    trellis = {
        "periods": [{"stages": {"cons": cons, "port": port}, "connectors": [{"m_next": "m"}]}],
        "inter_connectors": [],
    }
    return diagram_period(trellis, 0)


@pytest.fixture(scope="module")
def trellis_of_three_periods(two_nodes_registry):
    """The elaborated trellis of three periods of the two-node registry,
    which names no `last_age`."""
    return elaborate_trellis(load_recipe(two_nodes_registry, "spec.yml"))


@pytest.fixture(scope="module")
def drawing_with_a_last_age(trellis_of_three_periods):
    """The drawing of the trellis of three periods, with a registry that
    names the last age 65."""
    return diagram_trellis(
        {**trellis_of_three_periods, "registry": {"calibration": {"last_age": 65}}}
    )


@pytest.fixture(scope="module")
def drawing_of_periods_0_and_1(trellis_of_three_periods):
    """The drawing of the periods 0 and 1 of the trellis of three periods."""
    return diagram_trellis(trellis_of_three_periods, periods=[0, 1])


@pytest.fixture(scope="module")
def stage_with_an_authored_node():
    """The symbolic stage of `STAGE_WITH_AN_AUTHORED_NODE`."""
    return stage_from_text(STAGE_WITH_AN_AUTHORED_NODE)


@pytest.fixture(scope="module")
def dot_text_of_the_primitive_drawing_of_port(port):
    """The DOT text of the drawing of the backward builders graph of the
    portfolio stage at the primitive grain."""
    return port.builder.bwd.primitives.diagram().source


# the three models are in the default set: a layout starts no program, and
# the size of a picture depends on the fonts of the machine, so each machine
# that runs the tests measures every drawing
@pytest.fixture(
    scope="module",
    params=[ROOT / CORPUS[name] for name in MODELS],
    ids=stage_file_id,
)
def drawings_of_a_model(request, read_only_stage_from_file):
    """(name, SVG text) of each of the twelve drawings of the stage file of
    the row, laid out by `Drawing.svg()`."""
    require_package("pygraphviz")
    stage = read_only_stage_from_file(request.param)
    return [
        (
            f"{stage.name} {level} {direction} {grain}",
            GraphHandle(stage, level, direction, grain).diagram().svg(),
        )
        for level, direction, grain in DRAWINGS
    ]


def test_a_drawing_is_laid_out_with_no_program_on_the_search_path(cons, tmp_path, monkeypatch):
    require_package("pygraphviz")
    monkeypatch.setenv("PATH", str(tmp_path))
    drawing = cons.builder.bwd.diagram()
    svg = drawing.svg()
    assert svg.startswith("<?xml") and svg.rstrip().endswith("</svg>")
    assert "cntn_to_dcsn" in svg
    assert drawing._repr_svg_() == svg


def test_a_drawing_refuses_with_a_message_where_pygraphviz_is_not_installed(cons, monkeypatch):
    monkeypatch.setattr(drawing_module, "pygraphviz", None)
    drawing = cons.builder.bwd.diagram()
    with pytest.raises(RuntimeError) as refused:
        drawing.svg()
    assert str(refused.value) == NO_LAYOUT
    # a notebook shows the drawing's short form where `_repr_svg_()` answers
    # None
    assert drawing._repr_svg_() is None
    assert repr(drawing).startswith("Drawing of ")


# what a new interpreter runs to read how a drawing answers there: it imports
# the module of the stage's pieces, which imports the drawing module, then
# prints what `_repr_svg_()` answers and the message that `svg()` refuses with
REFUSAL_IN_A_NEW_INTERPRETER = """
import bellman.stage.pieces
from bellman.display.drawing import Drawing
drawing = Drawing("digraph { a -> b }", ("a", "b"))
print(drawing._repr_svg_())
try:
    drawing.svg()
except RuntimeError as refused:
    print(refused)
"""


def answer_in_a_new_interpreter(set_up, search_path=()):
    """The lines printed by `REFUSAL_IN_A_NEW_INTERPRETER` in a new interpreter
    that runs `set_up` first and reads `search_path` before its packages."""
    folders = [str(folder) for folder in search_path] + [os.environ.get("PYTHONPATH", "")]
    done = subprocess.run(
        [sys.executable, "-c", set_up + REFUSAL_IN_A_NEW_INTERPRETER],
        # the interpreter starts in the folder of the package, so that it
        # imports the package of this repository
        cwd=ROOT / "packages" / "bellman",
        env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, folders))},
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return done.stdout.splitlines()


def test_the_drawing_module_is_imported_where_pygraphviz_is_not_installed():
    # the test starts a new interpreter, since its own process has imported the
    # drawing module
    shown, refusal = answer_in_a_new_interpreter("import sys; sys.modules['pygraphviz'] = None")
    assert shown == "None"
    assert refusal == NO_LAYOUT


def test_an_installed_pygraphviz_that_cannot_be_imported_is_reported_with_its_error(tmp_path):
    stand_in = 'raise ImportError("the library of Graphviz cannot be loaded")\n'
    (tmp_path / "pygraphviz.py").write_text(stand_in, encoding="utf-8")
    shown, refusal = answer_in_a_new_interpreter("", search_path=[tmp_path])
    assert shown == "None"
    assert refusal == FAILED_IMPORT + "ImportError: the library of Graphviz cannot be loaded"


def test_svg_refuses_with_a_runtime_error_a_source_that_graphviz_does_not_read():
    require_package("pygraphviz")
    # a caller catches one class of error for every drawing that is not
    # laid out
    with pytest.raises(RuntimeError, match="Graphviz did not lay out the drawing"):
        Drawing("digraph { a -> ", ()).svg()


def test_each_cluster_of_a_drawing_has_an_identifier_of_its_own(
    read_only_stage_from_file, corpus_path
):
    # in the forward initial diagram of `tenure` a builder's last box is a
    # sub-builder
    stage = read_only_stage_from_file(corpus_path("tenure"))
    for level, direction, grain in DRAWINGS:
        source = GraphHandle(stage, level, direction, grain).diagram().source
        names = re.findall(r'subgraph "(cluster_\w+)"', source)
        # Graphviz warns where two clusters have the same identifier
        assert len(names) == len(set(names)), f"{level} {direction} {grain}: {names}"
    nested = GraphHandle(stage, "initial", "forward", "builder").diagram().source
    assert len(re.findall(r'subgraph "cluster_', nested)) > 2


def test_diagram_period_draws_one_box_for_each_stage_in_forward_order(period_of_two_stages):
    assert repr(period_of_two_stages) == "Drawing of 2 boxes"
    assert period_of_two_stages.labels == ("port: port", "cons: cons")


def test_diagram_period_draws_a_connector_as_a_wire_labeled_with_its_two_variables(
    period_of_two_stages,
):
    assert '"port" -> "cons" [label="m_next → m"]' in period_of_two_stages.source


def test_diagram_period_draws_a_continuation_variable_that_no_stage_takes_as_a_plain_label(
    period_of_two_stages,
):
    source = period_of_two_stages.source
    assert 'label="a"' in source
    assert '"cons" -> "out0";' in source


def test_diagram_period_labels_a_box_by_its_key_and_by_its_stage_where_the_two_differ(
    cons, period_of_two_stages
):
    assert '"cons" [label="cons"];' in period_of_two_stages.source
    renamed = diagram_period(
        {"periods": [{"stages": {"consumption": cons}, "connectors": []}], "inter_connectors": []},
        0,
    )
    assert '"consumption" [label="consumption\\n(cons)"];' in renamed.source


@pytest.mark.parametrize(
    "index", [5, -1, "0"], ids=["past the last period", "negative", "a string"]
)
def test_diagram_period_draws_index_0_of_a_trellis_of_one_period_and_refuses_any_other(
    cons, index
):
    # like `diagram_trellis`, `diagram_period` refuses an index that the
    # trellis does not hold, so that the reader meets no IndexError of Python
    # and no period counted from the end for a negative index
    trellis = {"periods": [{"stages": {"cons": cons}, "connectors": []}], "inter_connectors": []}
    assert repr(diagram_period(trellis, 0)) == "Drawing of 1 boxes"
    with pytest.raises(FactoryError) as refused:
        diagram_period(trellis, index)
    assert (refused.value.rule, refused.value.address, refused.value.written) == (
        "trellis-file-shape",
        "periods",
        repr(index),
    )
    assert "the trellis holds 1 periods" in refused.value.message
    assert refused.value.write == "an index between 0 and 0"


def test_diagram_trellis_lists_its_boxes_as_the_trellis_lists_its_periods(drawing_with_a_last_age):
    assert repr(drawing_with_a_last_age) == "Drawing of 3 boxes"
    assert drawing_with_a_last_age.labels == (
        "periods[0] two_nodes: two_nodes",
        "periods[1] two_nodes: two_nodes",
        "periods[2] two_nodes: two_nodes",
    )


def test_diagram_trellis_labels_a_period_by_its_index_alone_where_the_registry_names_a_last_age(
    drawing_with_a_last_age, drawing_of_periods_0_and_1
):
    # the registry names last_age 65, and no label states an age
    labels = [
        'label="periods[0]: h = 0"',
        'label="periods[1]: h = 1"',
        'label="periods[2]: h = 2"',
    ]
    assert [label for label in labels if label not in drawing_with_a_last_age.source] == []
    # the registry of the trellis of three periods names no last_age, and each
    # cluster is labeled by its index alone there as well
    assert ", age " not in drawing_of_periods_0_and_1.source
    labels_without_age = ['label="periods[0]: h = 0"', 'label="periods[1]: h = 1"']
    assert [
        label for label in labels_without_age if label not in drawing_of_periods_0_and_1.source
    ] == []


def test_diagram_trellis_writes_the_periods_in_economic_time_the_earliest_first(
    drawing_with_a_last_age,
):
    source = drawing_with_a_last_age.source
    assert (
        source.index('"periods[2] two_nodes"')
        < source.index('"periods[1] two_nodes"')
        < source.index('"periods[0] two_nodes"')
    )


def test_diagram_trellis_draws_each_inter_period_connector_with_its_index_and_its_two_variables(
    drawing_with_a_last_age,
):
    source = drawing_with_a_last_age.source
    assert (
        '"periods[1] two_nodes" -> "periods[0] two_nodes" [label="inter_connectors[0]\\na → k"]'
        in source
    )
    assert (
        '"periods[2] two_nodes" -> "periods[1] two_nodes" [label="inter_connectors[1]\\na → k"]'
        in source
    )


def test_diagram_trellis_states_the_direction_of_economic_time_and_of_the_computation(
    drawing_with_a_last_age,
):
    source = drawing_with_a_last_age.source
    assert (
        "economic time runs left to right" in source
        and "the backward computation right to left" in source
    )


def test_diagram_trellis_keeps_two_periods_that_no_wire_joins_in_order_by_an_invisible_edge(
    drawing_with_a_last_age, trellis_of_three_periods
):
    assert 'style="invis"' not in drawing_with_a_last_age.source
    source_of_periods_0_and_2 = diagram_trellis(trellis_of_three_periods, periods=[0, 2]).source
    assert (
        "inter_connectors" not in source_of_periods_0_and_2
        and '-> "periods[0] two_nodes" [style="invis"]' in source_of_periods_0_and_2
    )


def test_diagram_trellis_draws_the_listed_periods_alone_and_refuses_one_that_it_does_not_hold(
    trellis_of_three_periods, drawing_of_periods_0_and_1
):
    drawn = drawing_of_periods_0_and_1
    assert repr(drawn) == "Drawing of 2 boxes" and "periods[2]" not in drawn.source
    with pytest.raises(FactoryError) as refused:
        diagram_trellis(trellis_of_three_periods, periods=[3])
    assert (refused.value.rule, refused.value.address) == ("trellis-file-shape", "periods")


def test_diagram_trellis_draws_only_the_wires_between_the_periods_that_it_lists(
    drawing_of_periods_0_and_1,
):
    source = drawing_of_periods_0_and_1.source
    assert "inter_connectors[0]" in source and "inter_connectors[1]" not in source


@pytest.mark.parametrize(
    ("stage_fixture", "level", "direction", "grain"),
    LISTED_GRAPHS,
    ids=[" ".join(row) for row in LISTED_GRAPHS],
)
def test_the_labels_of_the_drawing_of_a_graph_are_the_lines_that_str_prints_of_the_graph(
    request, stage_fixture, level, direction, grain
):
    graph = graph_at(request.getfixturevalue(stage_fixture), level, direction, grain)
    assert str(graph).splitlines() == list(to_drawing(graph).labels)


@pytest.mark.parametrize(
    ("stage_fixture", "grain", "count"),
    [
        pytest.param(
            "ez_savings", "builder", 2, id="ez_savings at the builder grain, two bubbles"
        ),
        pytest.param(
            "ez_savings", "sub-builder", 0, id="ez_savings at the sub-builder grain, no bubble"
        ),
        pytest.param(
            "ez_savings", "primitive", 0, id="ez_savings at the primitive grain, no bubble"
        ),
    ],
)
def test_the_dot_text_of_the_drawing_of_a_graph_is_a_digraph_with_a_subgraph_for_each_bubble(
    request, stage_fixture, grain, count
):
    graph = graph_of(request.getfixturevalue(stage_fixture), "builders", "backward", grain)
    source, held = to_drawing(graph).source, bubble_count(graph.to_diagram())
    # the graph holds the bubbles that the row states: two at the builder
    # grain, and none at the finer grains of a stage that writes no line
    # marked `!node`
    assert held == count
    assert source.startswith("digraph {") and source.count("subgraph ") == held


@pytest.mark.parametrize(
    "stage_fixture", ["cons", "port", "ez_savings", "cons_savings_iid", "sa_savings"]
)
def test_every_drawing_of_a_stage_shows_the_boxes_the_wires_and_the_incidences_of_its_graph(
    request, stage_fixture
):
    stage = request.getfixturevalue(stage_fixture)
    differences = []
    for level, direction, grain in DRAWINGS:
        graph = graph_of(stage, level, direction, grain)
        drawing = GraphHandle(stage, level, direction, grain).diagram()
        shown, held = parts_shown_in_drawing(drawing.source), parts_held_in_graph(graph)
        if shown != held:
            parts = [
                word
                for word, one, two in zip(("boxes", "wires", "incidences"), shown, held)
                if one != two
            ]
            differences.append(f"{stage.name} {level} {direction} {grain}: {', '.join(parts)}")
    assert differences == []


def test_the_result_of_the_expectation_of_the_arrival_block_is_one_plain_wire_naming_the_composite(
    cons_savings_iid,
):
    # the expectation reads the output of the pullback, printed as the
    # composite of the value function with the law of motion, whose
    # arguments are the coordinates, the state b and the shock y
    source = cons_savings_iid.builder.bwd.primitives.diagram().source
    named = lines_with_tooltip(source, "dcsn_to_arvl.value:Expectation:1:result")
    assert len(named) == 1
    _, tooltip = named[0].split(' tooltip="', 1)
    assert "𝑉∼(𝑔≺(b, y))" in tooltip
    assert 'class="wire-' in named[0] and 'penwidth="3"' not in named[0]


def test_the_primitive_drawing_of_port_holds_the_expectation_of_foc_and_none_of_the_line_objective(
    dot_text_of_the_primitive_drawing_of_port,
):
    objective = lines_with_tooltip(
        dot_text_of_the_primitive_drawing_of_port, "policy.objective:Expectation:1:result"
    )
    foc = lines_with_tooltip(
        dot_text_of_the_primitive_drawing_of_port, "policy.foc:Expectation:1:result"
    )
    # the maximization of the policy builder is a documentation line, marked
    # `!doc`, and forms no operator
    assert len(objective) == 0 and len(foc) == 1


def test_the_expectation_of_the_line_foc_prints_both_shocks_by_name_over_the_aggregation_it_reads(
    dot_text_of_the_primitive_drawing_of_port,
):
    foc = lines_with_tooltip(
        dot_text_of_the_primitive_drawing_of_port, "policy.foc:Expectation:1:result"
    )
    assert len(foc) == 1
    assert "E_{Ψ, θ}[policy.foc:Aggregation:1(k_d, ς, Ψ, θ)]" in foc[0]
    assert "(Ψ, θ)[1]" not in foc[0]


def test_the_result_of_the_aggregation_of_the_line_foc_holds_the_integrand_by_shock_names(
    dot_text_of_the_primitive_drawing_of_port,
):
    integrand = lines_with_tooltip(
        dot_text_of_the_primitive_drawing_of_port, "policy.foc:Aggregation:1:result"
    )
    assert len(integrand) == 1
    assert "D_{m_next}𝑉≻(𝑔≻(k_d, ς, Ψ, θ)) · (Ψ − R)" in integrand[0]
    assert "(Ψ, θ)[1]" not in integrand[0]


def test_every_drawing_of_a_model_fits_a_notebook_cell_and_a_page_at_its_natural_size(
    drawings_of_a_model,
):
    over, fitting = [], []
    for name, svg in drawings_of_a_model:
        # an SVG states its size in points, 72 to the inch
        width, height = (float(value) / 72 for value in SVG_SIZE.search(svg).groups())
        listed = DRAWINGS_TALLER_THAN_A_PAGE.get(name)
        if width > WIDTH_LIMIT or height > HEIGHT_LIMIT:
            if listed is None or width > WIDTH_LIMIT or round(height, 2) > listed:
                over.append(f"{name}: {width:.2f} × {height:.2f} inches")
        elif listed is not None:
            fitting.append(
                f"{name} now fits, {width:.2f} × {height:.2f} inches; "
                "delete it from DRAWINGS_TALLER_THAN_A_PAGE"
            )
    # a drawing that sets no `size` and no `ratio` is drawn at the scale 1,
    # so that a 10-point label is 10 points
    scaled = [
        name
        for name, svg in drawings_of_a_model
        if not ("scale(1 1)" in svg or "scale(" not in svg)
    ]
    assert scaled == []
    assert over == [] and fitting == []


def test_the_smallest_text_in_the_drawings_of_a_model_is_drawn_at_9_points(drawings_of_a_model):
    # a scaled drawing keeps the font size that its text states and draws the
    # text smaller, so that the stated sizes are those of the page only where
    # no drawing is scaled
    scaled = [
        name
        for name, svg in drawings_of_a_model
        if not ("scale(1 1)" in svg or "scale(" not in svg)
    ]
    assert scaled == []
    sizes = [
        float(value)
        for _, svg in drawings_of_a_model
        for value in re.findall(r'font-size="([\d.]+)"', svg)
    ]
    assert min(sizes, default=None) == 9.0
