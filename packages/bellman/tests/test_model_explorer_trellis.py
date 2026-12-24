"""The view of a trellis in Model Explorer: its collection of graphs, the
layers of its periods and stage occurrences, the joins and the boundary of
its builders graphs, its initial diagrams, its restricted views, the place of
a node, and its files and its page."""

import json
from urllib.parse import unquote

import pytest
from model_explorer_views import (
    FORWARD_ONLY_STAGE,
    answering_server,
    applied_layer_style,
    attribute_of,
    attributes,
    collection_as_json,
    collection_in_viewer_classes,
    graph_named,
    layers_of,
    needs_viewer,
    occurrence_of,
    two_period_lesson_trellis,
)
from stage_builders import stage_from_text

from bellman.factory.elaboration import at_latest_levels
from bellman.factory.model_explorer import (
    PAIRING_RULES,
    VIEWER_HEALTH,
    _trellis_collection,
    _write_view,
    serve,
)
from bellman.refusals import FactoryError
from bellman.trellis import (
    BOUNDARY_IDS,
    LAYER_ID_ENDING,
    NODE_STYLE,
    accrete,
    explore,
    node_place,
    to_model_explorer,
    trellis_selection,
    write_model_explorer,
)

# the four graphs of a trellis view made with its initial diagrams
TRELLIS_GRAPHS = ["backward", "forward", "backward initial diagram", "forward initial diagram"]

# the ids of the rows of a table over those graphs
TRELLIS_GRAPH_IDS = [graph_id.replace(" ", "-") for graph_id in TRELLIS_GRAPHS]

# the port-cons trellis is the trellis of six periods that the recipe
# `spec.port-cons.yml` of the cons-port application reads from its trellis
# file `trellis.port-cons.yml`, the portfolio stage `port` first in each
# period; the entry perch of a stage of that trellis is the perch at which a
# join from another stage occurrence arrives: the arrival perch where the
# stage declares one, else the decision perch, since `port` and `cons`
# declare none
ENTRY_PERCH = {"port": "dcsn", "cons": "dcsn", "disc": "arvl"}


def entry_perch_of(variable_node):
    """The entry perch of the stage occurrence in which a variable node of an
    initial diagram of the port-cons trellis stands."""
    return ENTRY_PERCH[variable_node.namespace.split("/")[1]]


def boundary_ports(graph, kind):
    """The ids of the ports of the boundary nodes of kind `kind` of a graph
    of a trellis view, in the order of the nodes."""
    return [
        m.id
        for node in graph.nodes
        if not node.namespace and attributes(node).get("kind") == kind
        for m in (*node.outputsMetadata, *node.inputsMetadata)
    ]


def join_edges(graph):
    """The edges of a graph of a trellis view that join two stage occurrences,
    each as the occurrences it leaves and enters, its `join` and its wires."""
    found = []
    for node in graph.nodes:
        ports = {m.id: attributes(m) for m in node.inputsMetadata}
        for edge in node.incomingEdges:
            source, target = occurrence_of(edge.sourceNodeId), occurrence_of(node.id)
            if source and target and source != target:
                wires = (edge.sourceNodeOutputId, edge.targetNodeInputId)
                found.append(
                    (source, target, ports[edge.targetNodeInputId]["join"])
                    + tuple(wire.split("/", 2)[2] for wire in wires)
                )
    return found


def routed_edges(graph):
    """The edges of a graph that carry a route record, each with the node
    it enters."""
    return [
        (node, edge)
        for node in graph.nodes
        for edge in node.incomingEdges
        if attribute_of(edge, "route") is not None
    ]


def outside_marks(view, graph_id, side):
    """Each port on `side` of the `outside` nodes of a graph of a view, with
    its join, its outside occurrence and the node's label and target."""
    return [
        (
            port.id,
            attributes(port).get("join"),
            attributes(port).get("outside"),
            node.label,
            attributes(node)["target"],
        )
        for node in graph_named(view, graph_id).nodes
        if not node.namespace and attributes(node).get("kind") == "outside"
        for port in getattr(node, side)
    ]


@pytest.fixture(scope="module")
def port_cons_view(bound_port_cons_trellis):
    """The view of the port-cons trellis with its two initial diagrams."""
    return to_model_explorer(bound_port_cons_trellis, initial=True)


@pytest.fixture(scope="module")
def port_cons_selection(bound_port_cons_trellis):
    """The selection of the connections of the port-cons trellis."""
    return trellis_selection(bound_port_cons_trellis)


@pytest.fixture(scope="module")
def restricted_view(bound_port_cons_trellis):
    """The view of the port-cons trellis restricted to the consumption
    stage of periods 0 and 1."""
    return to_model_explorer(bound_port_cons_trellis, periods=range(0, 2), stages=["cons"])


@pytest.fixture(scope="module")
def one_period_view(one_period_cons_trellis):
    """The view of the trellis of one period with no registry."""
    return to_model_explorer(one_period_cons_trellis)


@pytest.fixture(scope="module")
def one_period_view_with_a_last_age(cons):
    """The view of a trellis of one period whose registry's calibration gives
    the last age, 64; periods[0] is the last period."""
    trellis = accrete(
        {"periods": [], "inter_connectors": [], "registry": {"calibration": {"last_age": 64}}},
        {"stages": {"consumption": cons}, "connectors": []},
    )
    return to_model_explorer(trellis)


@pytest.fixture(scope="module")
def cons_methodized_without_calibration_view(cons_methodized_without_calibration):
    """The view of the consumption stage with its methods bound."""
    return to_model_explorer(cons_methodized_without_calibration)


@pytest.fixture(scope="module")
def retiree_death_view(retiree_death):
    """The view of the stage `retiree_death`, a branching stage whose
    forward builders graph is refused."""
    return to_model_explorer(retiree_death)


@pytest.fixture(scope="module")
def two_period_lesson_trellis_view(cons_methodized_without_calibration, port):
    """The view of a trellis of two periods of the stages `port`, `cons` and
    `disc`."""
    return to_model_explorer(two_period_lesson_trellis(cons_methodized_without_calibration, port))


@pytest.fixture
def trellis_builds(monkeypatch, bound_port_cons_trellis, port_cons_view):
    """The list of the builds of the view of the port-cons trellis, each as its
    selection, while each such build returns the view already built."""
    expected = at_latest_levels(bound_port_cons_trellis)
    built = []

    def build(graph_builder, trellis, *selection):
        if trellis != expected:
            return _trellis_collection(graph_builder, trellis, *selection)
        built.append(selection)
        return port_cons_view

    monkeypatch.setattr("bellman.factory.model_explorer._trellis_collection", build)
    return built


@pytest.fixture
def served_pages(monkeypatch):
    """The keyword arguments of each call of `serve`, which then starts no
    server and answers an address, while no browser window opens."""
    served = []
    monkeypatch.setattr(
        "bellman.factory.model_explorer.serve",
        lambda *args, **kwargs: served.append(kwargs) or "http://localhost:0/",
    )
    monkeypatch.setattr("webbrowser.open", lambda url, *args, **kwargs: None)
    return served


@pytest.fixture
def written_trellis_files(trellis_builds, bound_port_cons_trellis, tmp_path):
    """The paths of the two files that `write_model_explorer` writes for
    the port-cons trellis."""
    return write_model_explorer(bound_port_cons_trellis, tmp_path)


@needs_viewer
def test_the_view_of_a_trellis_whole_or_restricted_is_labeled_trellis(
    port_cons_view, restricted_view
):
    assert port_cons_view.label == "trellis"
    assert restricted_view.label == port_cons_view.label


@needs_viewer
def test_a_trellis_view_holds_its_two_initial_diagrams_only_when_asked(bound_port_cons_trellis):
    assert [graph.id for graph in to_model_explorer(bound_port_cons_trellis).graphs] == [
        "backward",
        "forward",
    ]
    assert [
        graph.id for graph in to_model_explorer(bound_port_cons_trellis, initial=True).graphs
    ] == [
        "backward",
        "forward",
        "backward initial diagram",
        "forward initial diagram",
    ]


@needs_viewer
@pytest.mark.parametrize(
    ("period", "key", "keywords", "fixtures", "match"),
    [
        pytest.param(
            2, "cons", {"initial": True}, {}, "holds its initial diagrams always", id="initial"
        ),
        pytest.param(
            0, "cons", {"periods": [0]}, {}, "selects no periods and no stages", id="periods"
        ),
        pytest.param(
            0, "cons", {"stages": ["cons"]}, {}, "selects no periods and no stages", id="stages"
        ),
        pytest.param(
            0,
            "cons",
            {},
            {"selection": "port_cons_selection"},
            "selects no periods and no stages",
            id="selection",
        ),
        pytest.param(0, "disc", {"unjoined": True}, {}, "marks no unjoined field", id="unjoined"),
    ],
)
def test_the_view_of_a_stage_refuses_each_keyword_of_a_trellis_view(
    request, bound_port_cons_trellis, period, key, keywords, fixtures, match
):
    stage = bound_port_cons_trellis["periods"][period]["stages"][key]
    # a keyword whose value a fixture gives reads it by the fixture's name
    given = keywords | {name: request.getfixturevalue(value) for name, value in fixtures.items()}
    with pytest.raises(TypeError, match=match):
        to_model_explorer(stage, **given)


@needs_viewer
@pytest.mark.parametrize("graph_id", TRELLIS_GRAPHS, ids=TRELLIS_GRAPH_IDS)
def test_the_nodes_of_each_graph_of_a_trellis_view_have_distinct_ids(port_cons_view, graph_id):
    graph = graph_named(port_cons_view, graph_id)
    nodes = {n.id: n for n in graph.nodes}
    assert len(nodes) == len(graph.nodes)


@needs_viewer
@pytest.mark.parametrize("graph_id", TRELLIS_GRAPHS, ids=TRELLIS_GRAPH_IDS)
def test_each_edge_of_a_trellis_view_joins_an_output_of_its_source_to_an_input_of_its_target(
    port_cons_view, graph_id
):
    graph = graph_named(port_cons_view, graph_id)
    nodes = {n.id: n for n in graph.nodes}
    for node in graph.nodes:
        inputs = {m.id for m in node.inputsMetadata}
        for edge in node.incomingEdges:
            outputs = {m.id for m in nodes[edge.sourceNodeId].outputsMetadata}
            assert edge.sourceNodeOutputId in outputs and edge.targetNodeInputId in inputs


@needs_viewer
@pytest.mark.parametrize("graph_id", ["backward", "forward"])
def test_every_input_port_of_a_builders_graph_of_a_trellis_view_has_an_edge(
    port_cons_view, graph_id
):
    for node in graph_named(port_cons_view, graph_id).nodes:
        inputs = {m.id for m in node.inputsMetadata}
        assert inputs == {e.targetNodeInputId for e in node.incomingEdges}, node.id


@needs_viewer
@pytest.mark.parametrize("graph_id", ["backward", "forward"])
def test_the_viewer_lays_out_and_colors_each_layer_of_a_trellis_graph_by_its_depth(
    port_cons_view, graph_id
):
    graph = graph_named(port_cons_view, graph_id)
    # each as (layout, fill, border color, label color), the layout 1 left to
    # right and 0 top to bottom: the periods side by side, each white, its
    # stages in forward order; an occurrence on the lightest of the three
    # pale blues and a builder on the second, each with a navy border and
    # label
    configs, navy = graph.groupNodeConfigs, "#172A52"
    assert {
        (namespace.count("/") + 1, applied_layer_style(configs, namespace))
        for namespace in layers_of(graph)
    } == {
        (1, (1, "#FFFFFF", navy, navy)),
        (2, (0, "#EDF7FC", navy, navy)),
        (3, (0, "#C5E5F1", navy, navy)),
    }
    # the root, which is no layer, laid out left to right; a sub-builder,
    # which no stage of this trellis holds, on the third and darkest blue
    assert applied_layer_style(configs, "") == (1, None, None, None)
    assert applied_layer_style(configs, "periods[0]/sa/cntn_to_dcsn/risk_ce") == (
        0,
        "#91BED7",
        navy,
        navy,
    )


@needs_viewer
@pytest.mark.parametrize(
    ("view", "graph_id", "period"),
    [
        *[
            pytest.param(
                "port_cons_view",
                graph_id,
                "periods[2]",
                id=f"recipe-without-last-age-{graph_id.replace(' ', '-')}",
            )
            for graph_id in TRELLIS_GRAPHS
        ],
        *[
            pytest.param(
                "one_period_view_with_a_last_age",
                graph_id,
                "periods[0]",
                id=f"last-age-64-{graph_id}",
            )
            for graph_id in ("backward", "forward")
        ],
        *[
            pytest.param("one_period_view", graph_id, "periods[0]", id=f"no-registry-{graph_id}")
            for graph_id in ("backward", "forward")
        ],
    ],
)
def test_a_period_layer_shows_no_age_even_where_the_registry_gives_the_last_age(
    request, view, graph_id, period
):
    graph = graph_named(request.getfixturevalue(view), graph_id)
    assert graph.groupNodeAttributes[period] == {}


@needs_viewer
@pytest.mark.parametrize(
    ("view", "graph_id", "layer", "shown"),
    [
        *[
            pytest.param(
                "port_cons_view",
                graph_id,
                "periods[2]/cons",
                {"stage": "cons calibrated methodized configured"},
                id=f"bound-cons-{graph_id.replace(' ', '-')}",
            )
            for graph_id in TRELLIS_GRAPHS
        ],
        *[
            pytest.param(
                "one_period_view_with_a_last_age",
                graph_id,
                "periods[0]/consumption",
                {"stage": "cons"},
                id=f"symbolic-cons-{graph_id}",
            )
            for graph_id in ("backward", "forward")
        ],
    ],
)
def test_an_occurrence_layer_shows_its_stage_with_the_bindings_it_holds(
    request, view, graph_id, layer, shown
):
    graph = graph_named(request.getfixturevalue(view), graph_id)
    assert graph.groupNodeAttributes[layer] == shown


@needs_viewer
@pytest.mark.parametrize("graph_id", ["backward", "forward"])
def test_an_occurrence_holds_the_boxes_and_layers_of_its_stage_view(
    bound_port_cons_trellis, port_cons_view, graph_id
):
    graph = graph_named(port_cons_view, graph_id)
    prefix = "periods[2]/cons/"
    alone = graph_named(
        to_model_explorer(bound_port_cons_trellis["periods"][2]["stages"]["cons"]), graph_id
    )
    layers = graph.groupNodeAttributes
    inner = {ns[len(prefix) :]: shown for ns, shown in layers.items() if ns.startswith(prefix)}
    assert inner == alone.groupNodeAttributes
    held = {
        n.id[len(prefix) :]: n
        for n in graph.nodes
        if n.id.startswith(prefix) and n.id[len(prefix) :] not in BOUNDARY_IDS
    }
    boxes = [n for n in alone.nodes if n.id not in BOUNDARY_IDS]
    assert set(held) == {n.id for n in boxes}
    for node in boxes:
        copy = held[node.id]
        assert (copy.label, copy.attrs, copy.style) == (node.label, node.attrs, node.style)
        assert copy.namespace == prefix + node.namespace


@needs_viewer
@pytest.mark.parametrize("graph_id", ["backward", "forward"])
def test_a_builders_graph_of_a_trellis_view_carries_no_perch_overlay(port_cons_view, graph_id):
    assert graph_named(port_cons_view, graph_id).tasksData is None


@needs_viewer
@pytest.mark.parametrize(("key", "control"), [("port", "ς"), ("cons", "c")], ids=["port", "cons"])
def test_each_policy_ends_at_an_outputs_node_in_the_layer_of_its_occurrence(
    port_cons_view, key, control
):
    nodes = {n.id: n for n in graph_named(port_cons_view, "backward").nodes}
    # the port-cons trellis holds six periods, periods[0] to periods[5]
    own = {h: nodes[f"periods[{h}]/{key}/GraphOutputs"] for h in range(6)}
    assert {h: (n.label, n.namespace, n.style) for h, n in own.items()} == {
        h: ("Outputs", f"periods[{h}]/{key}", NODE_STYLE) for h in range(6)
    }
    assert {h: [m.id for m in n.inputsMetadata] for h, n in own.items()} == {
        h: [f"periods[{h}]/{key}/policy:Evaluation:{control}:result"] for h in range(6)
    }
    assert {h: [e.sourceNodeId for e in n.incomingEdges] for h, n in own.items()} == {
        h: [f"periods[{h}]/{key}/policy:Evaluation"] for h in range(6)
    }


@needs_viewer
def test_an_occurrence_that_chooses_no_control_has_no_outputs_node(port_cons_view):
    nodes = {n.id for n in graph_named(port_cons_view, "backward").nodes}
    # the six periods of the port-cons trellis
    assert [h for h in range(6) if f"periods[{h}]/disc/GraphOutputs" in nodes] == []


@needs_viewer
def test_the_forward_graph_of_a_trellis_view_holds_no_outputs_node(port_cons_view):
    forward = graph_named(port_cons_view, "forward")
    # the forward graph gives no policy
    assert not [n.id for n in forward.nodes if n.id.endswith("/GraphOutputs")]


@needs_viewer
def test_the_forward_joins_of_a_trellis_are_labeled_by_the_pairs_they_join(port_cons_view):
    forward = graph_named(port_cons_view, "forward")
    joins = [join[:3] for join in join_edges(forward)]
    # from `disc` in one period to `port` in the next in time, which has the
    # lower index, by the inter-period mapping of the lower index: five
    # mappings between the six periods
    between = [join for join in joins if join[0][0] != join[1][0]]
    assert sorted(between) == sorted(
        ((f"periods[{h + 1}]", "disc"), (f"periods[{h}]", "port"), f"inter_connectors[{h}] a → k")
        for h in range(5)
    )
    # within each of the six periods, `port` to `cons` by the connector and
    # `cons` to `disc` by their equal name `a`
    within = sorted(join for join in joins if join[0][0] == join[1][0])
    assert within == sorted(
        [((f"periods[{h}]", "port"), (f"periods[{h}]", "cons"), "w → m") for h in range(6)]
        + [((f"periods[{h}]", "cons"), (f"periods[{h}]", "disc"), "a") for h in range(6)]
    )


@needs_viewer
def test_each_backward_join_reads_the_value_at_the_entry_perch_of_the_later_occurrence(
    port_cons_view,
):
    # two joins within each of the six periods, and one between each two
    # adjacent periods by the five inter-period mappings
    labeled = (
        [((f"periods[{h}]", "cons"), (f"periods[{h}]", "port"), "w → m") for h in range(6)]
        + [((f"periods[{h}]", "disc"), (f"periods[{h}]", "cons"), "a") for h in range(6)]
        + [
            (
                (f"periods[{h}]", "port"),
                (f"periods[{h + 1}]", "disc"),
                f"inter_connectors[{h}] a → k",
            )
            for h in range(5)
        ]
    )
    assert set(join_edges(graph_named(port_cons_view, "backward"))) == {
        (
            later,
            earlier,
            label,
            f"{later[1]}:function:{ENTRY_PERCH[later[1]]}:V",
            f"{earlier[1]}:function:cntn:V",
        )
        for later, earlier, label in labeled
    }


@needs_viewer
def test_each_backward_join_names_the_rule_that_paired_its_wire(port_cons_view):
    rules = {}
    for node in graph_named(port_cons_view, "backward").nodes:
        for port in node.inputsMetadata:
            shown = attributes(port)
            if "join" in shown:
                rules[port.id] = shown["paired by"]
    assert rules and set(rules.values()) <= set(PAIRING_RULES)
    assert PAIRING_RULES == ("one wire per role", "equal name")
    # the rule `equal name` comes before the pairing of the one wire left on
    # each side
    assert rules["periods[1]/cons/cons:function:cntn:V"] == "equal name"


@needs_viewer
def test_no_port_of_the_forward_graph_names_a_rule(port_cons_view):
    # a forward join carries a measure along the identification of its
    # variables
    for node in graph_named(port_cons_view, "forward").nodes:
        for port in node.inputsMetadata:
            assert "paired by" not in attributes(port)


@needs_viewer
def test_the_forward_graph_runs_from_the_first_entry_measure_to_the_last_continuation_measure(
    port_cons_view,
):
    forward = graph_named(port_cons_view, "forward")
    assert boundary_ports(forward, "start") == ["periods[5]/port/port:measure:dcsn"]
    assert boundary_ports(forward, "end") == ["periods[0]/disc/disc:measure:cntn"]
    assert [m.id for m in forward.nodes[0].outputsMetadata] == boundary_ports(forward, "start")
    assert [m.id for m in forward.nodes[-1].inputsMetadata] == boundary_ports(forward, "end")


@needs_viewer
def test_the_backward_graph_starts_at_the_continuation_value_of_the_last_stage(port_cons_view):
    backward = graph_named(port_cons_view, "backward")
    assert boundary_ports(backward, "start") == [
        "periods[0]/disc/disc:function:cntn:V",
    ]
    assert [m.id for n in backward.nodes[:1] for m in n.outputsMetadata] == boundary_ports(
        backward, "start"
    )


@needs_viewer
def test_the_backward_graph_ends_at_the_decision_value_of_the_first_stage_in_time(
    port_cons_view,
):
    backward = graph_named(port_cons_view, "backward")
    given = [n for n in backward.nodes if attributes(n).get("kind") == "end"]
    # `port` declares no arrival perch
    assert boundary_ports(backward, "end") == [
        "periods[5]/port/port:function:dcsn:V",
    ]
    assert {occurrence_of(e.sourceNodeId) for n in given for e in n.incomingEdges} == {
        ("periods[5]", "port")
    }


@needs_viewer
@pytest.mark.parametrize("direction", ["backward", "forward"])
def test_the_initial_diagram_of_a_trellis_holds_variable_and_block_nodes_alone(
    port_cons_view, direction
):
    initial = graph_named(port_cons_view, f"{direction} initial diagram")
    kinds = {attribute_of(n, "kind") for n in initial.nodes}
    assert kinds <= {"field", "block"}, kinds


@needs_viewer
@pytest.mark.parametrize("direction", ["backward", "forward"])
def test_each_node_of_a_trellis_initial_diagram_stands_in_the_layer_of_its_kind(
    port_cons_view, direction
):
    initial = graph_named(port_cons_view, f"{direction} initial diagram")
    for node in initial.nodes:
        parts = node.namespace.split("/")
        if attribute_of(node, "kind") == "field" and ":shck:" not in node.id:
            assert len(parts) == 3 and parts[2] in ("arvl", "dcsn", "cntn"), node.namespace
        else:
            # a block, or a shock, which belongs to no perch
            assert len(parts) == 2, node.namespace
    layers = initial.groupNodeAttributes
    assert {ns.split("/")[2] for ns in layers if ns.count("/") == 2} <= {"arvl", "dcsn", "cntn"}


@needs_viewer
def test_the_backward_initial_diagram_draws_as_many_join_wires_as_pairs_of_ports_joined_by_a_route(
    port_cons_view,
):
    given = [edge for _, edge in routed_edges(graph_named(port_cons_view, "backward"))]
    routed = routed_edges(graph_named(port_cons_view, "backward initial diagram"))
    assert given
    # the backward builders graph draws a wire once for each box that reads it
    ports = {(edge.sourceNodeOutputId, edge.targetNodeInputId): edge for edge in given}
    assert len(routed) == len(ports), (len(routed), len(ports))


@needs_viewer
def test_the_forward_initial_diagram_draws_as_many_join_wires_as_its_routes_have_pairs(
    port_cons_view,
):
    given = [edge for _, edge in routed_edges(graph_named(port_cons_view, "forward"))]
    routed = routed_edges(graph_named(port_cons_view, "forward initial diagram"))
    assert given
    ports = {(edge.sourceNodeOutputId, edge.targetNodeInputId): edge for edge in given}
    assert len(routed) == sum(len(attribute_of(edge, "route")["pairs"]) for edge in ports.values())


@needs_viewer
@pytest.mark.parametrize("direction", ["backward", "forward"])
def test_each_join_of_a_trellis_initial_diagram_is_a_wire_between_the_variables_it_joins(
    port_cons_view, direction
):
    initial = graph_named(port_cons_view, f"{direction} initial diagram")
    nodes = {n.id: n for n in initial.nodes}
    routed = routed_edges(initial)
    assert routed, direction
    for node, edge in routed:
        source = nodes[edge.sourceNodeId]
        assert attribute_of(node, "kind") == "field" and attribute_of(source, "kind") == "field"
        assert node.namespace.split("/")[2] == (
            "cntn" if direction == "backward" else entry_perch_of(node)
        )
        assert source.namespace.split("/")[2] == (
            entry_perch_of(source) if direction == "backward" else "cntn"
        )


@needs_viewer
@pytest.mark.parametrize("direction", ["backward", "forward"])
def test_the_reading_port_of_each_join_wire_of_a_trellis_initial_diagram_names_its_join(
    port_cons_view, direction
):
    routed = routed_edges(graph_named(port_cons_view, f"{direction} initial diagram"))
    assert routed, direction
    for node, edge in routed:
        port = next(m for m in node.inputsMetadata if m.id == edge.targetNodeInputId)
        assert attribute_of(port, "join"), port


@needs_viewer
@pytest.mark.parametrize("direction", ["backward", "forward"])
def test_each_join_wire_of_a_trellis_initial_diagram_carries_a_route_of_the_builders_graph(
    port_cons_view, direction
):
    given = [edge for _, edge in routed_edges(graph_named(port_cons_view, direction))]
    routed = routed_edges(graph_named(port_cons_view, f"{direction} initial diagram"))
    assert routed, direction
    for _, edge in routed:
        assert any(attribute_of(edge, "route") == attribute_of(e, "route") for e in given)


# each mark as the port, its join, its outside occurrence, and the label and
# the target of its node, the last three each the occurrence outside the view
@needs_viewer
@pytest.mark.parametrize(
    ("graph_id", "side", "marks"),
    [
        pytest.param(
            "backward",
            "outputsMetadata",
            [
                (f"periods[{h}]/cons/cons:function:cntn:V", "a", *[f"periods[{h}]/disc"] * 3)
                for h in (1, 0)
            ],
            id="backward-continuation-value",
        ),
        # the consumption stage declares no arrival perch and is entered at
        # its decision perch
        pytest.param(
            "backward",
            "inputsMetadata",
            [
                (f"periods[{h}]/cons/cons:function:dcsn:V", "w → m", *[f"periods[{h}]/port"] * 3)
                for h in (1, 0)
            ],
            id="backward-decision-value",
        ),
        pytest.param(
            "forward",
            "outputsMetadata",
            [
                (f"periods[{h}]/cons/cons:measure:dcsn", "w → m", *[f"periods[{h}]/port"] * 3)
                for h in (1, 0)
            ],
            id="forward-decision-measure",
        ),
        pytest.param(
            "forward",
            "inputsMetadata",
            [
                (f"periods[{h}]/cons/cons:measure:cntn", "a", *[f"periods[{h}]/disc"] * 3)
                for h in (1, 0)
            ],
            id="forward-continuation-measure",
        ),
    ],
)
def test_a_join_that_leaves_a_restricted_view_is_marked_at_an_outside_node(
    restricted_view, graph_id, side, marks
):
    assert outside_marks(restricted_view, graph_id, side) == marks


@needs_viewer
def test_a_trellis_view_restricted_to_every_occurrence_is_the_whole_view(
    bound_port_cons_trellis, port_cons_view
):
    every_period = range(len(bound_port_cons_trellis["periods"]))
    assert collection_as_json(
        to_model_explorer(
            bound_port_cons_trellis,
            periods=every_period,
            stages=["cons", "disc", "port"],
            initial=True,
        )
    ) == collection_as_json(port_cons_view)


@needs_viewer
@pytest.mark.parametrize(
    ("selection", "sentence"),
    [
        pytest.param(
            {"periods": [7]},
            "the trellis holds 6 periods, and periods[7] is none of them",
            id="period-the-trellis-does-not-hold",
        ),
        pytest.param(
            {"stages": ["nope"]},
            "the periods selected hold no stage 'nope'; they hold cons, disc, port",
            id="stage-no-period-holds",
        ),
        pytest.param(
            {"periods": []},
            "the selection holds no stage occurrence of the trellis",
            id="no-period",
        ),
    ],
)
def test_a_restriction_that_holds_no_occurrence_is_refused_in_one_sentence(
    bound_port_cons_trellis, selection, sentence
):
    with pytest.raises(FactoryError) as refused:
        to_model_explorer(bound_port_cons_trellis, **selection)
    assert (refused.value.rule, refused.value.message) == ("trellis-file-shape", sentence)


@needs_viewer
def test_a_trellis_whose_occurrence_refuses_a_direction_refuses_that_graph_alone():
    stage = stage_from_text(FORWARD_ONLY_STAGE, "refused.bl")
    trellis = accrete(
        {"periods": [], "inter_connectors": []}, {"stages": {"only": stage}, "connectors": []}
    )
    backward, forward = to_model_explorer(trellis).graphs
    (node,) = backward.nodes
    assert node.label == "backward builders graph refused (not-constructed)"
    assert attributes(node)["refusal"].startswith("periods[0]/only: ")
    # the other direction is drawn
    assert len(forward.nodes) > 1


# the rows of the table of `node_place`: the view by the name of its
# fixture, the graph, the id of a node or of a layer, and the place that
# `node_place` answers
NODE_PLACES = [
    # in a stage view a namespace opens with the block
    pytest.param(
        "cons_methodized_without_calibration_view",
        "backward",
        "policy.InvEuler:Aggregation",
        ("", "policy"),
        id="stage-box-of-a-sub-builder",
    ),
    pytest.param(
        "cons_methodized_without_calibration_view",
        "backward",
        "cntn_to_dcsn:Pullback",
        ("", "cntn_to_dcsn"),
        id="stage-box-of-a-backward-builder",
    ),
    pytest.param(
        "cons_methodized_without_calibration_view",
        "backward",
        "policy:Evaluation",
        ("", "policy"),
        id="stage-box-of-the-policy-builder",
    ),
    pytest.param(
        "cons_methodized_without_calibration_view",
        "backward",
        "GraphInputs",
        ("", ""),
        id="stage-inputs-node",
    ),
    pytest.param(
        "cons_methodized_without_calibration_view",
        "backward",
        "policy" + LAYER_ID_ENDING,
        ("", "policy"),
        id="stage-layer-of-a-builder",
    ),
    # in an initial diagram a block's node is its own block, and a
    # variable's node has none
    pytest.param(
        "cons_methodized_without_calibration_view",
        "backward initial diagram",
        "policy",
        ("", "policy"),
        id="stage-initial-diagram-block",
    ),
    pytest.param(
        "cons_methodized_without_calibration_view",
        "backward initial diagram",
        "cons:dcsn:c",
        ("", ""),
        id="stage-initial-diagram-variable",
    ),
    pytest.param(
        "retiree_death_view", "forward", "forward:refused", ("", ""), id="stage-refused-graph"
    ),
    # in a trellis view a namespace opens with the period and the key
    pytest.param(
        "two_period_lesson_trellis_view",
        "backward",
        "periods[0]/cons/policy.InvEuler:Aggregation",
        ("periods[0]/cons", "policy"),
        id="trellis-box-of-a-sub-builder",
    ),
    pytest.param(
        "two_period_lesson_trellis_view",
        "backward",
        "periods[0]/cons/GraphOutputs",
        ("periods[0]/cons", ""),
        id="trellis-outputs-node",
    ),
    pytest.param(
        "two_period_lesson_trellis_view",
        "backward",
        "periods[1]/port" + LAYER_ID_ENDING,
        ("periods[1]/port", ""),
        id="trellis-layer-of-an-occurrence",
    ),
    pytest.param(
        "two_period_lesson_trellis_view",
        "backward",
        "periods[1]" + LAYER_ID_ENDING,
        ("periods[1]", ""),
        id="trellis-layer-of-a-period",
    ),
    # a boundary node of a trellis stands at the graph's root
    pytest.param(
        "two_period_lesson_trellis_view",
        "backward",
        "start:periods[0]/disc/disc:function:cntn:V",
        ("", ""),
        id="trellis-boundary-node",
    ),
    # in a trellis's initial diagram a block's id stands under its
    # occurrence
    pytest.param(
        "port_cons_view",
        "backward initial diagram",
        "periods[0]/cons/cons:cntn:V",
        ("periods[0]/cons", ""),
        id="trellis-initial-diagram-variable",
    ),
    pytest.param(
        "port_cons_view",
        "backward initial diagram",
        "periods[0]/cons/cntn_to_dcsn",
        ("periods[0]/cons", "cntn_to_dcsn"),
        id="trellis-initial-diagram-block",
    ),
    pytest.param(
        "port_cons_view",
        "backward initial diagram",
        "periods[0]/cons/cntn" + LAYER_ID_ENDING,
        ("periods[0]/cons", ""),
        id="trellis-initial-diagram-layer-of-a-perch",
    ),
    pytest.param(
        "port_cons_view",
        "backward initial diagram",
        "periods[0]/cons" + LAYER_ID_ENDING,
        ("periods[0]/cons", ""),
        id="trellis-initial-diagram-layer-of-an-occurrence",
    ),
    pytest.param(
        "port_cons_view",
        "backward initial diagram",
        "periods[0]" + LAYER_ID_ENDING,
        ("periods[0]", ""),
        id="trellis-initial-diagram-layer-of-a-period",
    ),
]


@needs_viewer
@pytest.mark.parametrize(("view", "graph_id", "node_id", "place"), NODE_PLACES)
def test_node_place_reads_the_occurrence_and_the_block_of_a_node_from_its_namespace(
    request, view, graph_id, node_id, place
):
    assert node_place(request.getfixturevalue(view), graph_id, node_id) == place


@needs_viewer
def test_node_place_puts_a_box_of_one_branch_in_its_block(retiree_death_view):
    place = node_place(retiree_death_view, "backward", "cntn_to_dcsn:Pullback:survive")
    assert place.block == "cntn_to_dcsn"


@needs_viewer
@pytest.mark.parametrize(
    ("graph_id", "node_id", "error", "match"),
    [
        pytest.param(
            "backward",
            "no:such",
            KeyError,
            "the graph 'backward' holds no node 'no:such'",
            id="node-the-graph-does-not-hold",
        ),
        pytest.param(
            "sideways",
            "GraphInputs",
            ValueError,
            "and none named 'sideways'",
            id="graph-the-view-does-not-hold",
        ),
    ],
)
def test_node_place_refuses_a_node_or_a_graph_that_the_view_does_not_hold(
    cons_methodized_without_calibration_view, graph_id, node_id, error, match
):
    with pytest.raises(error, match=match):
        node_place(cons_methodized_without_calibration_view, graph_id, node_id)


@needs_viewer
def test_the_view_of_a_trellis_is_built_once_for_its_two_files(
    trellis_builds, written_trellis_files
):
    assert len(trellis_builds) == 1
    assert [p.name for p in written_trellis_files] == [
        "trellis.graph.json",
        "trellis.edge-overlays.json",
    ]


@needs_viewer
def test_the_graph_file_of_a_trellis_holds_its_view_in_the_viewers_classes(
    port_cons_view, written_trellis_files
):
    # the viewer, an optional extra, is imported where a test needs it
    import dacite
    from model_explorer import graph_builder

    graph_text = written_trellis_files[0].read_text(encoding="utf-8")
    assert json.loads(graph_text) == collection_as_json(port_cons_view)
    assert dacite.from_dict(graph_builder.GraphCollection, json.loads(graph_text)) == (
        collection_in_viewer_classes(port_cons_view)
    )


@needs_viewer
def test_the_overlays_file_of_a_trellis_paints_edges_of_its_view_with_no_label(
    port_cons_view, written_trellis_files
):
    import dacite
    from model_explorer import graph_builder

    overlays_text = written_trellis_files[1].read_text(encoding="utf-8")
    overlays = dacite.from_dict(graph_builder.EdgeOverlaysData, json.loads(overlays_text))
    edges = {
        (e.sourceNodeId, n.id)
        for g in port_cons_view.graphs
        for n in g.nodes
        for e in n.incomingEdges
    }
    painted = [(e.sourceNodeId, e.targetNodeId) for o in overlays.overlays for e in o.edges]
    assert painted and set(painted) <= edges
    assert all(e.label is None for o in overlays.overlays for e in o.edges)


@needs_viewer
def test_explore_opens_the_backward_graph_of_a_trellis_with_its_periods_open_from_one_build(
    bound_port_cons_trellis, trellis_builds, served_pages, tmp_path
):
    explore(bound_port_cons_trellis, folder=tmp_path, open_browser=True)
    ((kwargs,),) = [served_pages]
    assert kwargs["layers"] == tuple(f"periods[{h}]" for h in range(5, -1, -1))
    assert kwargs["graph_id"] == "backward" and len(trellis_builds) == 1


@needs_viewer
@pytest.mark.parametrize(
    ("stage_or_trellis", "located"),
    [
        pytest.param("bound_port_cons_trellis", "periods[1]", id="trellis-of-six-periods"),
        pytest.param("cons", None, id="stage"),
        pytest.param("one_period_cons_trellis", None, id="trellis-of-one-period"),
    ],
)
def test_explore_locates_only_a_trellis_of_several_periods_on_periods_1(
    request, trellis_builds, served_pages, tmp_path, stage_or_trellis, located
):
    explore(request.getfixturevalue(stage_or_trellis), folder=tmp_path, open_browser=True)
    assert [kwargs["located"] for kwargs in served_pages] == [located]


@needs_viewer
def test_the_page_selects_the_layer_located_and_none_where_none_is_located(
    port_cons_view, tmp_path
):
    paths = _write_view(port_cons_view, tmp_path / "view")
    with answering_server(VIEWER_HEALTH) as port:
        url = serve(paths[0], port=port, layers=("periods[1]",), located="periods[1]")
        fitted = serve(paths[0], port=port)
    (pane,) = json.loads(unquote(url.partition("?data=")[2]))["uiState"]["paneStates"]
    assert pane["selectedNodeId"] == "periods[1]___group___"
    (pane,) = json.loads(unquote(fitted.partition("?data=")[2]))["uiState"]["paneStates"]
    assert pane["selectedNodeId"] == ""
