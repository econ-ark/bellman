"""The semgraph of a stage or of a trellis as the graph Google's Model
Explorer draws, the interactive reading of the drawing of `diagram()`.

A view is a `GraphCollection` of the package's copy of the viewer's classes
(`graph_records`), so that a view is built and written with no viewer
installed. The view writes no mathematics and no rule of pairing of its own:
its labels are read from what the drawing reads, and its joins from the
trellis's selection of its connections. In a stage view a port's id is the
wire's identity string at both ends, and an empty attribute is not written.
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import hashlib
import http.client
import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections import namedtuple
from collections.abc import Mapping
from importlib import import_module, metadata
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote, unquote

from discopy.frobenius import Bubble

from bellman.display.cards import (
    Wire,
    card_sections,
    header_line,
    rule_rows,
    source_lines,
)
from bellman.display.drawing import (
    box_symbol,
    drawn_sorts,
    wire_label,
)
from bellman.display.printed_records import SIDE_WORDS
from bellman.factory import graph_records as graph_builder
from bellman.factory.connections import (  # noqa: F401, PAIRING_RULES keeps its name here
    AUTHORED,
    COMPATIBLE,
    PAIRING_RULES,
    trellis_selection,
)
from bellman.factory.elaboration import at_latest_levels
from bellman.factory.joins import forward_order, unjoined_fields
from bellman.factory.trellis import written_bindings
from bellman.factory.trellis_drawings import chosen_periods, join_label
from bellman.fold.block_lines import blocks_in_file_order, header_of
from bellman.fold.conditions import parameters_named
from bellman.native.identity import SEPARATOR, Identity, box_identity
from bellman.native.labels import (
    function_field,
    function_name,
    function_wire_name,
    is_wiring,
    operator_kind,
    value_aggregations_of,
)
from bellman.native.provenance import package_version, source_file
from bellman.native.records import setting_names
from bellman.native.versions import kept_answer, stored
from bellman.refusals import ConstructionError, FactoryError, NotConstructed
from bellman.stage.boxes import boxes_inside, piece_named, row_of
from bellman.stage.builder_pairs import DIRECTION_WORDS
from bellman.stage.carriers import perch_states_of_constant, wire_type
from bellman.stage.denotations import box_signature
from bellman.stage.grains import DIRECTIONS, graph_of, wire_table
from bellman.stage.kernels import kernel_of
from bellman.syntax import terms as T
from bellman.stage.pieces import drawing_arguments
from bellman.stage.places import is_methodized
from bellman.stage.stage_answers import branches, entry_perch, variables
from bellman.syntax.source import to_source
from bellman.syntax.vocabulary import (
    AUXILIARY,
    BACKWARD_ROLES,
    PERCH_MARK,
    PERCHES,
    spelled_name,
)
from bellman.typing import typed_expressions as S

PERCH_NAMES = {"arvl": "arrival", "dcsn": "decision", "cntn": "continuation"}
# the ids of the two initial diagrams of a stage view, the documentation's
# words for them (02-initial.md), by direction; the two builders graphs keep
# the ids `backward` and `forward`, by which the lessons and Bellman Workbench
# name them
INITIAL_IDS = {direction: f"{direction} initial diagram" for direction in ("backward", "forward")}
# the graph a view opens on, the backward builders graph
OPENED_GRAPH = "backward"
# The label form the study of 30 September proposed (line 6) and AAS has
# not yet ruled on, since the drawing shares it (`_short_names`,
# `port_label`): False, the recorded form, a result wire labeled by the
# expression it denotes, `m_d ↦ 𝑢(𝑐∼(m_d)) + 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d)))`; True, the
# proposed form, a result wire that carries a function by the function at
# its coordinates, `𝑉∼(m_d)`, a candidate set keeping its expression.
SHORT_LABELS = False
# the words by which a reading port of a forward join names what supplies
# its measure: the joint law the route's source branch writes on the route's
# state tuple; a backward join names one of `connections.PAIRING_RULES`,
# imported above under its name
LAW_RULE = "joint law"
# the ids of the two nodes whose ports are a builders graph's own inputs and
# outputs; the viewer has no node of this kind, and these two are this
# module's. An initial diagram has neither: its fields are its nodes.
BOUNDARY_IDS = ("GraphInputs", "GraphOutputs")
# The kinds of the boundary nodes of a trellis graph, which stand at its root
# in place of the trellis's own `Inputs` and `Outputs`: `start`, a wire
# that enters the graph and that no join
# supplies; `end`, a wire that leaves it and that no join reads; and
# `outside`, the wires that the joins between one occurrence of a restricted
# view and one occurrence outside it carry, each wire a port of the node.
# The node's attribute `kind` holds one of them.
BOUNDARY_KINDS = ("start", "end", "outside")
# The word of each role of a `start` and an `end` node by direction, which
# its label writes before the label of its wire, `starting data μ≺`. An
# `outside` node is labeled by the occurrence
# it reaches.
BOUNDARY_WORDS = {
    "forward": {"start": "starting data", "end": "terminal"},
    "backward": {"start": "terminal condition", "end": "result"},
}
# the key of the attribute under which an edge of a trellis graph carries the
# record of the route that establishes it (`_route_record`)
ROUTE_KEY = "route"
# the endings of the names of a view's two files, which follow the stem:
# the collection and the perch overlays
FILE_ENDINGS = (".graph.json", ".edge-overlays.json")
# the host on which the viewer's server is started: this machine's own name
VIEWER_HOST = "localhost"
# the wait, in seconds, for a server just started to answer
# (the request in progress when the wait ends adds up to one second)
SERVER_WAIT_SECONDS = 5
# the port every view is served from unless another is given, the viewer's
# own default; the browser keeps the viewer's settings for each port
VIEWER_PORT = 8080
# the text the viewer's server answers at its route `check_health`
VIEWER_HEALTH = "model_explorer_ok"
# the ending the viewer writes after a layer's namespace to form its id
LAYER_ID_ENDING = "___group___"
# the namespace of the layer a view of a trellis opens located on: the first
# period after the terminal period, `periods[0]`
LOCATED_PERIOD = "periods[1]"
# the sentence that tells the reader how to see the mathematical labels
SVG_TEXT_SENTENCE = (
    'The mathematical labels are drawn once "Use SVG text renderer" is turned on in the '
    "viewer's settings, behind the gear icon; the browser keeps the setting for this address."
)
# the label of the view of a trellis dictionary that holds no name
TRELLIS_LABEL = "trellis"
# the roles of the wires a join of a trellis carries in each direction
# (the wire table gives a measure the role `measure`)
JOINED_ROLES = {"backward": BACKWARD_ROLES, "forward": ("measure",)}


def _viewer_server():
    """The viewer's two modules that start its server and write the address
    of a page, `apis` and `config`, imported when first asked, or refused in
    one sentence where one of them is missing."""
    # imported by name, so that the package imports without them and no
    # module of the package imports inside a function
    try:
        return import_module("model_explorer.apis"), import_module("model_explorer.config")
    except ImportError as missing:
        raise ImportError(
            "The interactive view needs Google's Model Explorer, the extra `explore` of the "
            'package: pip install -e "packages/bellman[explore]" (or pip install '
            "ai-edge-model-explorer)."
        ) from missing


# --- the colors ---

# The brand's colors, each under the name of the custom property by which
# `docs/_stylesheets/bellman.css` defines it and with the value the
# stylesheet gives it there; a test reads the stylesheet. Every color the
# view writes, in its nodes, its layers and its overlays, is one of these.
# The slate is written by no view: the display of a view in the lessons
# (`tutorials/checkout.py`) reads it, with the navy, the ice, the
# ultramarine and the white.
PALETTE = {
    "--bf-face": "#FFFFFF",
    "--bl-navy": "#172A52",
    "--bl-slate": "#4B5A7A",
    "--bl-ultramarine": "#214EDA",
    "--bl-ice": "#EDF7FC",
    "--bl-ice-2": "#C5E5F1",
    "--bl-ice-3": "#91BED7",
    "--bf-arvl": "#172A52",
    "--bf-accent-line": "#C45C1D",
    "--bf-cntn-line": "#214EDA",
}


@dataclasses.dataclass(frozen=True)
class _NodeStyle:
    """The style of a node as the viewer's page reads it: the three attributes
    of the viewer's `GraphNodeStyle` and `textColor`, the color of the
    node's label, which the page reads (its `types.ts`) and that class does
    not declare. The page reads a style on the nodes of operators alone,
    `Inputs` and `Outputs` among them, and on no layer."""

    backgroundColor: str
    borderColor: str
    hoveredBorderColor: str
    textColor: str


@dataclasses.dataclass(frozen=True)
class _LayerConfig:
    """The configuration of the layers whose namespace `namespaceRegex`
    matches, as the viewer's page reads it: the two fields of the viewer's
    `GroupNodeConfig` and a layer's fill, border and label colors, which the
    page reads (its `types.ts`) and that class does not declare. The page
    lays a layer out by the first configuration whose pattern matches it,
    and takes each color from the first that matches it and sets that
    color; a color left None is not set."""

    namespaceRegex: str
    layoutDirection: int | None = None
    backgroundColor: str | None = None
    borderColor: str | None = None
    textColor: str | None = None


@dataclasses.dataclass
class _RouteEdge:
    """An edge of a trellis graph that a route of the trellis's selection
    establishes: the three fields of `IncomingEdge` and
    `attrs`, `KeyValue` pairs, which hold the route's record under
    `ROUTE_KEY` (`_route_record`). The viewer's classes declare no attribute
    of an edge and its page reads none; Bellman Workbench reads this one."""

    sourceNodeId: str
    sourceNodeOutputId: str
    targetNodeInputId: str
    attrs: list


def _node_style(fill, ink, label=None):
    """The `_NodeStyle` of fill `fill`, border `ink`, label `label` or else
    `ink`, and an ultramarine border while the pointer is over it."""
    return _NodeStyle(
        backgroundColor=fill,
        borderColor=ink,
        hoveredBorderColor=PALETTE["--bl-ultramarine"],
        textColor=label or ink,
    )


# The style of a node, white with a navy border and a navy label and an
# ultramarine border while the pointer is over it: the node of a primitive
# operator whose outputs are read within its builder's layer alone, the
# nodes `Inputs` and `Outputs`, and the fields and blocks of an initial
# diagram.
NODE_STYLE = _node_style(PALETTE["--bf-face"], PALETTE["--bl-navy"])
# The style of the node of a primitive operator that writes a wire read
# outside its builder's layer, by another builder, by `Outputs` or by a join
# of a trellis: white with an ultramarine border and a navy label, so that
# what each builder delivers is seen at a glance. The viewer colors no edge
# and no port, so the border of the box that writes them shows the outputs.
# Its border is navy while the pointer is over it, so that it changes under
# the pointer as every other node does.
OUTPUT_STYLE = _NodeStyle(
    backgroundColor=PALETTE["--bf-face"],
    borderColor=PALETTE["--bl-ultramarine"],
    hoveredBorderColor=PALETTE["--bl-navy"],
    textColor=PALETTE["--bl-navy"],
)
# the style of the one node of a refused graph: a navy label on white, in
# a border of the orange the site gives a warning, in its form for a line
REFUSAL_STYLE = _node_style(
    PALETTE["--bf-face"], PALETTE["--bf-accent-line"], PALETTE["--bl-navy"]
)
# The colors of a layer by its level, (fill, border, label), each with a
# navy border and a navy label: a period of a trellis white, a stage
# occurrence on the first step of the ice, a builder on the second, and a
# sub-builder, with every layer within one, on the third, so that each
# level a reader opens is one step darker. The perch layers of an initial
# diagram, which divide one stage, stand on the stage's step.
LAYER_COLORS = {
    "period": (PALETTE["--bf-face"], PALETTE["--bl-navy"], PALETTE["--bl-navy"]),
    "stage": (PALETTE["--bl-ice"], PALETTE["--bl-navy"], PALETTE["--bl-navy"]),
    "builder": (PALETTE["--bl-ice-2"], PALETTE["--bl-navy"], PALETTE["--bl-navy"]),
    "sub-builder": (PALETTE["--bl-ice-3"], PALETTE["--bl-navy"], PALETTE["--bl-navy"]),
}
# The color of each perch's overlay, the stylesheet's token of the perch in
# the form it takes for a line: arrival `--bf-arvl`, navy; decision
# `--bf-accent-line`, the orange of `--bf-dcsn` darkened for a line; and
# continuation `--bf-cntn-line`, ultramarine. The page draws an overlay's
# labels in its color as well, so each is dark enough to read on white.
PERCH_COLORS = {
    "arvl": PALETTE["--bf-arvl"],
    "dcsn": PALETTE["--bf-accent-line"],
    "cntn": PALETTE["--bf-cntn-line"],
}


# --- the stage view ---


def to_model_explorer(
    stage_or_trellis,
    *,
    periods=None,
    stages=None,
    unjoined=False,
    selection=None,
    initial=False,
):
    """The `GraphCollection` of a stage version or of a trellis dictionary:
    its two builders graphs at the primitive grain, `backward` and
    `forward`, each primitive a node, and, for a stage version, its two
    initial diagrams before them. The collection of a stage version holds
    four graphs, first its two initial diagrams, `backward initial diagram`
    and `forward initial diagram` (`INITIAL_IDS`, `_initial_graph`), the
    authored surface, each field a node in the layer of its perch and each
    block a node that relates the fields it reads to the fields it writes,
    and then its backward and its forward builders graphs (`_graph`), each
    builder a layer. A direction the construction refused is a graph of one
    node that states the refusal. The collection of a stage version is
    labeled with the stage's name and the bindings the version holds,
    `cons` or `cons calibrated`. A trellis dictionary, a mapping, answers
    the two builders graphs of the trellis and, with `initial`, its two
    initial diagrams after them (`_trellis_initial_graph`), which the page
    asks for once its Initial view is chosen,
    since those of a long trellis are large (`_trellis_collection`);
    `periods`, indices of its periods, and
    `stages`, keys of its stages, restrict that view to the occurrences
    both select (`_selection`), and a join that leaves them is marked by
    the `outside` node at which its wire then enters or leaves the graph,
    and on that wire's port (`_leaving`, `_boundary_node`). A stage version
    takes no selection, and one given with it is refused with a TypeError.
    With `unjoined`, the forward graph
    of a trellis holds one port for each state field of a stage occurrence
    at its arrival and its continuation perch, on the occurrence's own
    `Inputs` or `Outputs` and carrying no wire, a field that no join of the
    whole trellis reaches marked `unjoined` and an arrival field that joins
    reach counting them in `sources` (`_with_field_ports`); a stage version
    given it is refused with a TypeError, as one given a selection is.
    `selection` reuses the connections selected for this exact trellis
    version, including on a restriction-only redraw. A `Stage` is read
    as the level it made last."""
    stage_or_trellis = at_latest_levels(stage_or_trellis)
    if isinstance(stage_or_trellis, Mapping):
        return _trellis_collection(
            graph_builder, stage_or_trellis, periods, stages, unjoined, selection, initial
        )
    if initial:
        raise TypeError(
            "a view of a stage version holds its initial diagrams always; `initial` asks "
            "for a trellis's"
        )
    if periods is not None or stages is not None or selection is not None:
        raise TypeError(
            "a view of a stage version selects no periods and no stages; give the "
            "trellis that holds the stage"
        )
    if unjoined:
        raise TypeError(
            "a view of a stage version marks no unjoined field, since which fields no "
            "join reaches is a fact of a trellis; give the trellis that holds the stage"
        )
    stage = stage_or_trellis
    return graph_builder.GraphCollection(
        label=_collection_label(stage),
        graphs=[_initial_graph(graph_builder, stage, direction) for direction in DIRECTIONS]
        + [_graph(graph_builder, stage, direction) for direction in DIRECTIONS],
    )


def _collection_label(stage):
    """The label of the collection: the stage's name followed by a word for
    each binding the version holds, `cons` or `cons calibrated`."""
    bound = [
        word
        for word, held in (
            ("calibrated", stage.bindings.calibration is not None),
            ("methodized", is_methodized(stage)),
            ("configured", stage.bindings.settings is not None),
        )
        if held
    ]
    return " ".join([stage.name, *bound])


def _graph(graph_builder, stage, direction):
    """The builders graph of `direction` at the primitive grain as a viewer
    `Graph`, or a graph of one node that states the construction's refusal."""
    try:
        hypergraph = graph_of(stage, "builders", direction, grain="primitive")
    except NotConstructed as refusal:
        return _refused_graph(
            graph_builder, direction, _refused_label(direction, refusal), {"refusal": str(refusal)}
        )
    wiring = _wiring(stage, hypergraph)
    holders = _holders(stage, direction)
    unread = _unread_inputs(stage, holders, wiring)
    # the graph's signature, as the builders handle prints it, on its two
    # boundary nodes: the sides the ports give wire by wire, as one object
    sides = _signature_sides(getattr(stage.builder, DIRECTION_WORDS[direction]).signature())
    nodes = _boundary_nodes(
        graph_builder,
        stage,
        hypergraph,
        wiring,
        [
            graph_builder.GraphNode(
                id=str(box_identity(box)),
                label=node_label(stage, direction, wiring.sources, box),
                namespace=_namespace(box, holders),
                attrs=_key_values(graph_builder, box_attributes(stage, direction, box)),
                incomingEdges=_edges(graph_builder, wiring, box.dom.inside),
                outputsMetadata=_ports(graph_builder, stage, wiring, box.cod.inside),
                inputsMetadata=_with_unread(
                    graph_builder,
                    _ports(graph_builder, stage, wiring, box.dom.inside),
                    unread,
                    str(box_identity(box)),
                ),
                style=_style(box, wiring),
            )
            for box in wiring.boxes
        ],
        {"inputs": sides["inputs"]},
        {"outputs": sides["outputs"]},
    )
    # The viewer applies the first configuration whose pattern it finds in
    # a layer's namespace, so the deeper level stands first.
    top_bottom = graph_builder.LayoutDirection.TOP_BOTTOM
    layouts = [
        # a sub-builder, `cntn_to_dcsn/risk_ce`, and every layer within one
        _layer_config("/", top_bottom, LAYER_COLORS["sub-builder"]),
        # a builder, `policy`, and the graph's root, which is no layer
        _layer_config(".*", top_bottom, LAYER_COLORS["builder"]),
    ]
    # the targets of the methods bound within the primitives
    # (a layer shows only the methods bound within it at no primitive)
    held = {
        target for box in wiring.boxes for target in piece_handle(stage, direction, box).methods
    }
    rows = _layer_attributes(stage, direction, holders, held, wiring.boxes)
    return graph_builder.Graph(
        id=direction,
        nodes=nodes,
        groupNodeAttributes=rows,
        groupNodeConfigs=layouts,
    )


def _unread_inputs(stage, holders, wiring):
    """The inputs of each builder that no operation inside it reads, joined
    by `; ` under the reading port that names them."""
    found = {}
    for address, holder in holders.items():
        if holder.within is not None:
            continue
        inside = [box for box in wiring.boxes if box_identity(box).block == address]
        read = {ob.identity for box in inside for ob in box.dom.inside}
        for ob in holder.bubble.dom.inside:
            if ob.identity in read:
                continue
            writer = wiring.writers.get(ob.identity)
            # the layout draws an input among the wires of its port's line, so
            # that the line entering the opened builder is the bundle of the
            # wires its header lists
            port = next(
                (
                    (str(box_identity(box)), str(wire.identity))
                    for box in inside
                    for wire in box.dom.inside
                    if wiring.writers.get(wire.identity) == writer
                ),
                None,
            )
            if port is not None:
                named = f"{writer}::{ob.identity}"
                found[port] = f"{found[port]}; {named}" if port in found else named
    return found


def _with_unread(graph_builder, items, unread, node_id):
    """The metadata items `items` of the reading ports of the node `node_id`,
    each port `unread` names holding its inputs in the attribute `unread`."""
    for item in items:
        named = unread.get((node_id, item.id))
        if named:
            item.attrs.append(graph_builder.KeyValue(key="unread", value=named))
    return items


def _refused_graph(graph_builder, graph_id, label, attributes):
    """The graph `graph_id` of one node, `<graph id>:refused`, labeled `label`,
    that states why it is refused in its attributes `attributes`."""
    return graph_builder.Graph(
        id=graph_id,
        nodes=[
            graph_builder.GraphNode(
                id=f"{graph_id}:refused",
                label=label,
                attrs=_key_values(graph_builder, attributes),
                style=REFUSAL_STYLE,
            )
        ],
    )


def _refused_label(direction, refusal, level="builders"):
    """The label of the node that states a graph's refusal: the graph's name,
    `refused`, and the rule `refusal` names, if it names one."""
    rule = getattr(refusal, "rule", None)
    name = INITIAL_IDS[direction] if level == "initial" else f"{direction} builders graph"
    return f"{name} refused" + (f" ({rule})" if rule else "")


def _key_values(graph_builder, attributes):
    """The attributes of a node as `KeyValue` pairs, in the order given."""
    return [graph_builder.KeyValue(key=key, value=value) for key, value in attributes.items()]


def _ports(graph_builder, stage, wiring, wires):
    """The metadata items of the ports of `wires` (`_port_item`)."""
    return [_port_item(graph_builder, stage, wiring.sources, ob.identity) for ob in wires]


def _edges(graph_builder, wiring, wires):
    """The edges into the ports of `wires`, each from the node that writes
    the wire (`_edge`)."""
    return [_edge(graph_builder, wiring.writers, ob.identity) for ob in wires]


def _boundary_nodes(graph_builder, stage, hypergraph, wiring, nodes, inputs, outputs):
    """The nodes of one graph of the view: `Inputs`, whose ports are the
    graph's own inputs, `nodes`, and `Outputs`, whose ports are its outputs."""
    return [
        graph_builder.GraphNode(
            id=BOUNDARY_IDS[0],
            label="Inputs",
            attrs=_key_values(graph_builder, inputs),
            outputsMetadata=_ports(graph_builder, stage, wiring, hypergraph.dom.inside),
            style=NODE_STYLE,
        ),
        *nodes,
        graph_builder.GraphNode(
            id=BOUNDARY_IDS[1],
            label="Outputs",
            attrs=_key_values(graph_builder, outputs),
            incomingEdges=_edges(graph_builder, wiring, hypergraph.cod.inside),
            inputsMetadata=_ports(graph_builder, stage, wiring, hypergraph.cod.inside),
            style=NODE_STYLE,
        ),
    ]


# --- the initial diagrams ---

# the perches in the order a direction reads them, the order in which the
# layers of an initial diagram stand from left to right: the forward diagram
# arrival, decision, continuation, and the backward diagram the reverse
PERCH_ORDER = {"forward": PERCHES, "backward": tuple(reversed(PERCHES))}


def _initial_graph(graph_builder, stage, direction):
    """The initial diagram of `direction` as a viewer `Graph`, the fields and
    the blocks as nodes, or a graph of one node that states its refusal."""
    # the diagram has no nodes `Inputs` and `Outputs`: a field no block writes
    # is one the diagram takes, and a field no block reads one it gives
    try:
        hypergraph = graph_of(stage, "initial", direction)
    except NotConstructed as refusal:
        return _refused_graph(
            graph_builder,
            INITIAL_IDS[direction],
            _refused_label(direction, refusal, "initial"),
            {"refusal": str(refusal)},
        )
    wiring = _wiring(stage, hypergraph)
    fields_ = _field_nodes(graph_builder, stage, direction, hypergraph, wiring)
    blocks = [
        graph_builder.GraphNode(
            id=str(box_identity(box)),
            label=node_label(stage, direction, wiring.sources, box),
            attrs=_key_values(graph_builder, block_attributes(stage, direction, box)),
            incomingEdges=[_field_edge(graph_builder, ob.identity) for ob in box.dom.inside],
            outputsMetadata=_ports(graph_builder, stage, wiring, box.cod.inside),
            inputsMetadata=_ports(graph_builder, stage, wiring, box.dom.inside),
            style=NODE_STYLE,
        )
        for box in wiring.boxes
    ]
    layout = _layer_config(".*", graph_builder.LayoutDirection.LEFT_RIGHT, LAYER_COLORS["stage"])
    return graph_builder.Graph(
        id=INITIAL_IDS[direction],
        nodes=fields_ + blocks,
        # a perch's layer holds no attribute: its fields are its nodes
        groupNodeAttributes={node.namespace: {} for node in fields_ if node.namespace},
        groupNodeConfigs=[layout],
    )


def _field_nodes(graph_builder, stage, direction, hypergraph, wiring):
    """The nodes of the fields of one initial diagram, perch by perch in the
    order `direction` reads the perches, the shocks after them."""
    read = {ob.identity for box in wiring.boxes for ob in box.dom.inside}
    met = dict.fromkeys(
        [ob.identity for ob in hypergraph.dom.inside]
        + [ob.identity for box in wiring.boxes for ob in box.cod.inside]
    )
    perches = {perch: [] for perch in PERCH_ORDER[direction]}
    perches[None] = []
    for identity in met:
        perches[identity.perch if identity.perch in PERCH_NAMES else None].append(identity)
    listed = _listing_lines(stage)
    edges = variables(stage).edges
    nodes = []
    for perch, identities in perches.items():
        for identity in identities:
            port = _port_item(graph_builder, stage, wiring.sources, identity)
            written = wiring.writers[identity] != BOUNDARY_IDS[0]
            nodes.append(
                graph_builder.GraphNode(
                    id=str(identity),
                    label=port_label(wiring.sources, identity),
                    namespace=perch or "",
                    attrs=_key_values(
                        graph_builder,
                        field_attributes(wiring.sources.sorts[identity], listed, edges),
                    ),
                    incomingEdges=[_edge(graph_builder, wiring.writers, identity)]
                    if written
                    else [],
                    outputsMetadata=[port] if identity in read else [],
                    inputsMetadata=[port] if written else [],
                    style=NODE_STYLE,
                )
            )
    return nodes


def field_attributes(sort, listed, edges) -> dict:
    """The attributes a field's node shows in the side panel, each one line,
    in the order the fields table prints a field's row (`stage.variables()`):
    `kind`, `field`; `perch`, the perch the field belongs to, or for a shock,
    which belongs to none, `edge`, the pair of perches of the transition that
    draws it as the fields table prints it, `∼→≻` (`edges`, the table's
    `edges`); `role`, where the sort carries one; `set`, the
    field's declared set as the fields table prints it (`to_source` of the
    sort's domain), where a header declares one; and `lines`, the file and
    the line of the header that first lists the field (`listed`,
    `_listing_lines`), `cons.bl 13`, where a header at a position lists it.
    An attribute that would hold nothing is not written."""
    identity = sort.identity
    shown = {"kind": "field"}
    if identity.perch in PERCH_NAMES:
        shown["perch"] = identity.perch
    elif edges.get(identity):
        shown["edge"] = "→".join(PERCH_MARK[perch] for perch in edges[identity])
    if sort.role:
        shown["role"] = sort.role
    if sort.domain is not None:
        shown["set"] = to_source(sort.domain)
    line = listed.get(identity)
    if line is not None:
        shown["lines"] = _line_numbers([line])
    return shown


def _listing_lines(stage):
    """The line of the header that first lists each field, by the field's
    identity, as a `SourceLine`, read in the order of the file."""
    holders = {}
    for direction in DIRECTIONS:
        try:
            graph = graph_of(stage, "initial", direction)
        except NotConstructed:
            continue
        for box in graph.boxes:
            if not is_wiring(box):
                holders.setdefault(box.name, direction)
    found = {}
    for box in blocks_in_file_order(stage):
        if box.name not in holders:
            continue
        line = header_line(getattr(stage.initial, holders[box.name])[box.name].math)
        if line is None:
            continue
        declared_in, declared_out = header_of(box)
        for sort in declared_in + declared_out:
            found.setdefault(sort.identity, line)
    return found


def _field_edge(graph_builder, identity):
    """The edge of one field into a block that reads it, from the field's node,
    the wire's identity string the node's id and the port id at both ends."""
    return graph_builder.IncomingEdge(
        sourceNodeId=str(identity),
        sourceNodeOutputId=str(identity),
        targetNodeInputId=str(identity),
    )


def block_attributes(stage, direction, box) -> dict:
    """The attributes a block's node shows in the side panel, each one line,
    read from the block's record, `stage.initial.backward["cntn_to_dcsn"]
    .math`: `kind`, `block`; `header`, the block's header as the file
    writes it after the id, the fields it reads and writes with their
    declared sets and roles and the control it is read at; `statement`, each
    authored line of the block as the card's `Source` section quotes it,
    with its line number, numbered where there are several (`_numbered`);
    and `lines`, the file and the numbers of the header's line and the
    quoted lines, `cons.bl 21–23` (`_line_numbers`), by which a block's node
    returns to its header as a builder's box returns to its block."""
    record = getattr(stage.initial, direction)[box.name].math
    shown = {"kind": record.kind, "header": record.header[0]}
    shown.update(_numbered("statement", _rows(card_sections(record), "source")))
    header = header_line(record)
    lines = _line_numbers(([] if header is None else [header]) + list(source_lines(record)))
    if lines:
        shown["lines"] = lines
    return shown


# What the view reads from one builders graph for its edges: its operator
# boxes, what the drawing writes its labels from (`label_sources`), the node
# that writes each wire (`_writers`) and each wire a node reads (`_reads`).
_Wiring = namedtuple("_Wiring", "boxes sources writers reads")


def _wiring(stage, hypergraph):
    """The `_Wiring` of one graph of the view: its boxes, operators or blocks,
    its label sources, each wire's writer and the wires each node reads."""
    boxes = [box for box in hypergraph.boxes if not is_wiring(box)]
    return _Wiring(
        boxes=boxes,
        sources=label_sources(stage, hypergraph),
        writers=_writers(hypergraph, boxes),
        reads=_reads(hypergraph, boxes),
    )


def _reads(hypergraph, boxes):
    """Each wire a node of the view reads, as (node id, wire identity) pairs:
    the inputs of each box, then the outputs under `BOUNDARY_IDS[1]`."""
    return [(str(box_identity(box)), ob.identity) for box in boxes for ob in box.dom.inside] + [
        (BOUNDARY_IDS[1], ob.identity) for ob in hypergraph.cod.inside
    ]


def _writers(hypergraph, boxes):
    """The id of the node that writes each wire, by its identity: `Inputs` for
    a wire the graph takes, and otherwise the box whose output it is."""
    # in an initial diagram `Inputs` stands for no node, since the field's own
    # node is the source there
    written = {ob.identity: BOUNDARY_IDS[0] for ob in hypergraph.dom.inside}
    for box in boxes:
        name = str(box_identity(box))
        for ob in box.cod.inside:
            writer = written.setdefault(ob.identity, name)
            if writer != name:
                raise ValueError(
                    f"the wire {ob.identity} is written by both {writer} and {name}; a wire of "
                    "a hypergraph has one writer, and the view cannot show two"
                )
    for reader, identity in _reads(hypergraph, boxes):
        if identity not in written:
            raise ValueError(
                f"the wire {identity} that {reader} reads is written by no node of the graph "
                "and is not one of its inputs; the view has no edge to show for it"
            )
    return written


def _edge(graph_builder, writers, identity):
    """The edge of one wire into a node that reads it, from the node that
    writes it, the wire's identity string the port id at both ends."""
    return graph_builder.IncomingEdge(
        sourceNodeId=writers[identity],
        sourceNodeOutputId=str(identity),
        targetNodeInputId=str(identity),
    )


# --- the layers ---

# One builder or sub-builder of a builders graph: the namespace of its layer,
# its bubble in the stored graph, and `within`, the address of the builder or
# sub-builder it stands in, None for a builder.
_Holder = namedtuple("_Holder", "namespace bubble within")


def _holders(stage, direction):
    """Each builder and sub-builder of one builders graph by its address, as a
    `_Holder`, read from the bubbles of the graph at the builder grain."""
    found = {}

    def walk(boxes, holder):
        for box in boxes:
            if isinstance(box, Bubble):
                address = box_identity(box).address
                key = piece_named(box, holder)
                namespace = f"{found[holder].namespace}/{key}" if holder else key
                found[address] = _Holder(namespace, box, holder)
                walk(boxes_inside(box), address)

    walk(graph_of(stage, "builders", direction).boxes, None)
    return found


def _namespace(box, holders):
    """The namespace of a primitive: that of the innermost builder or
    sub-builder its identity is rooted at (`Identity.key_within`)."""
    # an address names the statement a box is born at even where that
    # statement is no sub-builder; such a box stands directly in its builder
    identity = box_identity(box)
    rooted = [address for address in holders if identity.key_within(address) is not None]
    return holders[max(rooted, key=len)].namespace if rooted else ""


# the edges that cross a layer's border are the wires its primitives read and
# write, so a wire of the signature that no primitive reads is no edge, and
# the signature stands in the layer's attributes
def _layer_attributes(stage, direction, holders, held, boxes):
    """The attributes of each layer by its namespace: its signature's sides, on
    a builder's layer what its primitives share, and its own bound method."""
    found = {}
    for address, holder in holders.items():
        found[holder.namespace] = _signature_sides(box_signature(stage, holder.bubble))
        if holder.within is None:
            inside = [box for box in boxes if box_identity(box).block == address]
            found[holder.namespace].update(
                _builder_attributes(stage, direction, holder.namespace, inside)
            )
    claimed = set(held)
    # the deepest layers are read first
    # (a binding within a sub-builder then stands on the sub-builder alone)
    for holder in sorted(holders.values(), key=lambda layer: -layer.namespace.count("/")):
        handle = _layer_handle(stage, direction, holder.namespace)
        own = [target for target in handle.methods if target not in claimed]
        if not own:
            continue
        method = _bound_method(stage, handle, own)
        if holder.within is None and method is not None:
            # the version's settings stand on the builder's layer below
            method = method._replace(settings=())
        found[holder.namespace].update(_method_attributes(method))
        claimed.update(own)
    settings = _numbered("setting", _version_settings(stage))
    for holder in holders.values():
        if holder.within is None:
            found[holder.namespace].update(settings)
    return found


def _signature_sides(signature):
    """The two sides of `signature` as the attributes `inputs` and `outputs`,
    each on one line, its entries separated by `, ` (`_one_line`)."""
    return {
        side: ", ".join(
            _one_line(str(line).split("\n"))
            for word, line in signature.entries
            if word == SIDE_WORDS[key]
        )
        for side, key in (("inputs", "in"), ("outputs", "out"))
    }


def _builder_attributes(stage, direction, namespace, boxes):
    """The attributes of a builder's layer that its primitives `boxes` share:
    `where` rows, a policy's `feasible set`, and each `parameter` they read."""
    handle = _layer_handle(stage, direction, namespace)
    # a builder's record holds the local abbreviations its pieces introduce,
    # so its card is read only where the record of a primitive holds one
    introduced = any(piece_handle(stage, direction, box).math.where for box in boxes)
    rows = _rows(card_sections(handle.math), "where") if introduced else []
    shown = _numbered("where", rows)
    if direction == "backward" and namespace in wire_table(stage).policy_blocks:
        shown.update(_numbered("feasible set", _feasible_sets(stage, handle)))
    shown.update(_numbered("parameter", _parameter_lines(stage, boxes)))
    return shown


def _feasible_sets(stage, handle):
    """The definition of each correspondence the record of the policy builder
    `handle` reaches, its feasible sets, as `to_source` writes it."""
    return [
        to_source(equation)
        for denoted in handle.math.definitions
        if getattr(denoted.identity, "kind", None) == "correspondence"
        for equation in stored(stage, "definitions")[denoted.identity].equations
    ]


def _parameter_lines(stage, boxes):
    """Each parameter that the rows of `boxes` read, directly or through the
    functions they call, as `stage.par` prints it, in declaration order."""
    named = set(parameters_named(stage, [row_of(stage, box) for box in boxes]))
    parameters = stage.par
    return [str(parameters[name]) for name in parameters if name in named]


def _version_settings(stage):
    """Every setting the version binds, in binding order, as `stage.settings`
    prints it, `n_a = 300`; none on a version no configuration has bound."""
    configured = stage.settings
    return [str(configured[name]) for name in configured]


def _layer_handle(stage, direction, namespace):
    """The handle of a builder or a sub-builder by the namespace of its layer,
    read from the builders graph of `direction` one segment at a time."""
    handle = getattr(stage.builder, DIRECTION_WORDS[direction])
    for segment in namespace.split("/"):
        handle = handle[segment]
    return handle


# --- the labels, the ports and the style ---

# What the drawing of one graph writes its labels from, read once for the
# graph: the sort of every wire, the name the stage gives each wire and the
# law or the aggregator each box applies where the box does not name it (the
# two arguments `pieces.drawing_arguments` gives `to_drawing`), the value
# aggregations of the graph, and the proposed form `SHORT_LABELS` chooses:
# the name of each result wire that carries a function, by the function at
# its coordinates.
LabelSources = namedtuple("LabelSources", "sorts names laws value_aggregations short_names")


def label_sources(stage, hypergraph) -> LabelSources:
    """What the drawing of `hypergraph` writes its labels from: the sorts and
    the value aggregations it reads itself (`drawn_sorts`,
    `value_aggregations_of`), the wire names and the laws it is given, by
    the one function that gives them to the drawing
    (`pieces.drawing_arguments`), and the proposed form of a result wire's
    label (`_short_names`)."""
    arguments = drawing_arguments(stage, hypergraph)
    sorts = drawn_sorts(hypergraph)
    return LabelSources(
        sorts=sorts,
        names=arguments["wire_names"],
        laws=arguments["laws"],
        value_aggregations=value_aggregations_of(hypergraph),
        short_names=_short_names(stage, sorts),
    )


def _short_names(stage, sorts):
    """The proposed label of each result wire that carries a function, by the
    wire's identity: the function at its coordinates, `𝑉∼(m_d)`."""
    return {
        identity: wire_label(sort)
        for identity, sort in sorts.items()
        if identity.is_result
        and isinstance(wire_type(stage, sort).carrier, S.MeasurableMapSet)
        and not isinstance(wire_type(stage, sort).carrier.codomain, S.PowerSet)
    }


def node_label(stage, direction, sources, box) -> str:
    """The text the node of `box` shows, a box of the graph of `direction`
    whose label sources are `sources`: one line, the head of the symbol the
    drawing shows for the box (`box_symbol`), given the law `_drawn_law`
    names, so that no law and no aggregator is written out at a policy,
    `𝑉≻ ∘ 𝑔≻`, `𝐺`, `𝑔≺∗μ`, followed, where a method is bound within the box,
    by ` · ` and its tag as its `method` row reads it (`_bound_method`),
    `𝑉∼(m_d), 𝑑𝑉∼(m_d) · !Linear`. The kind of the operator and the
    policies its row is held at are not written on the box (AAS, 4 October
    2026: "use clean symbols"); they stand in the box's `kind` and `policy`
    rows, which the card and the panel print, and the legend names the marks.
    A box that applies no primitive operator, a block of an initial diagram,
    shows the symbol the drawing shows."""
    kind = operator_kind(box)
    if kind is None:
        return box_symbol(box, sources.value_aggregations)
    row = row_of(stage, box)
    symbol = box_symbol(
        box, sources.value_aggregations, _drawn_law(stage, direction, sources, box, row)
    )
    method = _bound_method(stage, piece_handle(stage, direction, box))
    if method is not None and method.tag:
        symbol += f" · {method.tag}"
    return symbol


def _drawn_law(stage, direction, sources, box, row):
    """The law a pullback or push-forward names on its node, the section that
    `sources.laws` gives or its card's name of its law of motion; else None."""
    if operator_kind(box) not in ("Pullback", "Pushforward"):
        return None
    if row.section is not None:
        law = sources.laws.get(box_identity(box))
        if law is None:
            raise ValueError(
                f"{box.name} reads the section of the branch labeled {row.section}, and the "
                "drawing's laws hold no section for that label; a node names the section as "
                "the drawing names it, and the view writes no bare 𝑔 in its place"
            )
        return law
    if getattr(row.definition, "kind", None) != "g":
        return None
    # the card's name, so that the backward pullback and the forward
    # push-forward that read one law name it alike
    definitions = piece_handle(stage, direction, box).math.definitions
    named = [held.symbol for held in definitions if held.identity == row.definition]
    if not named:
        raise ValueError(
            f"{box.name} references the law of motion {row.definition}, and its card's record "
            "holds no definition of it, so the view refuses to label the box's node: a node "
            "names a law of motion as the box's card names it, and the view writes no bare 𝑔 "
            "in its place"
        )
    return named[0]


def port_label(sources, identity) -> str:
    """The label the drawing gives a wire, `𝑉≻(a)` or `μ≺`: its
    `wire_label`, with the name the stage gives the wire where it gives
    one; with `SHORT_LABELS`, a result wire that carries a function takes
    the proposed name `𝑉∼(m_d)` (`_short_names`)."""
    if SHORT_LABELS and identity in sources.short_names:
        return sources.short_names[identity]
    return wire_label(sources.sorts[identity], sources.names.get(identity))


def _port_item(graph_builder, stage, sources, identity):
    """The metadata item of the port of wire `identity`, the same at its two
    ends: its label, perch, role, and type or, for a field, declared set."""
    sort = sources.sorts[identity]
    label = port_label(sources, identity)
    # `__tensor_tag` is the key under which the viewer names an input; the
    # side panel lists no key of an output that begins with two underscores,
    # so the label stands again under `label`
    shown = {"__tensor_tag": label, "label": label}
    if identity.perch:
        shown["perch"] = identity.perch
    if sort.role:
        shown["role"] = sort.role
    if getattr(sort, "derivatives", ()):
        # the coordinates in which the value carries its derivative by a
        # stated line, which the port's hover lists
        shown["derivatives"] = ", ".join(coordinate.field for coordinate in sort.derivatives)
    if getattr(sort, "kind", None) == "field":
        if sort.domain is not None:
            shown["set"] = to_source(sort.domain)
    else:
        shown["type"] = _type_text(stage, sort)
    return graph_builder.MetadataItem(id=str(identity), attrs=_key_values(graph_builder, shown))


def _type_text(stage, sort):
    """The type of a wire as a builder's signature prints it, the carrier
    `wire_type` derives with the arguments of a function named, on one line
    (`_one_line`): the `type` of the wire's record."""
    record = Wire(
        str(sort.identity),
        sort.identity,
        sort,
        mathematical_type=wire_type(stage, sort),
        perch_states=perch_states_of_constant(stage, sort),
    )
    return _one_line(record.type.split("\n"))


def _style(box, wiring):
    """The style of the node of `box`: `OUTPUT_STYLE` where it writes a wire
    read by another builder or by `Outputs`, and `NODE_STYLE` otherwise."""
    builder = box_identity(box).block
    builders = {str(box_identity(other)): box_identity(other).block for other in wiring.boxes}
    written = {ob.identity for ob in box.cod.inside}
    for reader, identity in wiring.reads:
        if identity in written and (reader == BOUNDARY_IDS[1] or builders[reader] != builder):
            return OUTPUT_STYLE
    return NODE_STYLE


def _layer_config(pattern, direction, colors=None):
    """The `_LayerConfig` of the layers whose namespace `pattern` matches, with
    layout `direction` and the fill, border and label of `colors`, if given."""
    fill, border, label = colors or (None, None, None)
    return _LayerConfig(
        namespaceRegex=pattern,
        layoutDirection=direction,
        backgroundColor=fill,
        borderColor=border,
        textColor=label,
    )


# --- the side panel: a primitive's card, one line to an attribute ---


def piece_handle(stage, direction, box):
    """The handle of a primitive, read from the builders graph of its
    direction at the primitive grain by its whole name,
    `stage.builder.bwd.primitives["cntn_to_dcsn:Pullback"]`: its `math`
    answers the box's card, and its `methods` the methods bound within the
    box."""
    return getattr(stage.builder, DIRECTION_WORDS[direction]).primitives[str(box_identity(box))]


def box_attributes(stage, direction, box) -> dict:
    """The attributes a primitive's node shows in the side panel, each one
    line, by key: `kind`, the kind of its operator; `policy`, the policies its
    row is held at, where it is held at any; `kernel`, the lines of the
    `math` of its kernel, from which the card's `Where` and `Rule` sections
    are written; `rule`, the rules of the card's `Rule` section, each on one
    line with the region it holds on after it (`cards.rule_rows`); `lines`,
    the file and the numbers of the lines the card's `Source` section quotes
    (`_line_numbers`), `benhabib_bellman.bl 26–27`, where it quotes one; and
    the attributes of the method bound within the box
    (`_method_attributes`). An evaluation, whose kernel is the identity,
    lists under `rule` only the rules its card holds that no box writing a
    wire it reads holds (`_copied_rules`), its typing rows. A kernel of one
    line and a section of one row are one attribute, and several lines or
    rows are numbered, `rule 1`, `rule 2` (`_numbered`). The rows of the
    card's `Where` section stand once, on the layer of the box's builder
    (`_layer_attributes`), and the rows of its `Conditions` are not shown
    (AAS, 30 September 2026). The rules and the lines are those the card
    module answers from the box's record, so no printed card is read back."""
    handle = piece_handle(stage, direction, box)
    record = handle.math
    shown = {"kind": operator_kind(box) or ""}
    held = ", ".join(
        function_name(policy.field, policy.perch) for policy in row_of(stage, box).policy
    )
    if held:
        # the policies the box's row is held at, `𝑐∼`: the box applies its
        # operator with the control set to the policy
        shown["policy"] = held
    copied = _copied_rules(stage, direction, box) if operator_kind(box) == "Evaluation" else ()
    shown.update(_numbered("rule", rule_rows(record, copied)))
    shown.update(_numbered("kernel", kernel_of(stage, box).math.split("\n")))
    shown.update(_method_attributes(_bound_method(stage, handle)))
    lines = _line_numbers(source_lines(record))
    if lines:
        shown["lines"] = lines
    return shown


def _copied_rules(stage, direction, box):
    """The `Rule` records that the cards of the boxes writing a wire `box`
    reads hold on their outputs: the rules an evaluation's card repeats."""
    # the records are compared, not their printing, since the card of an
    # evaluation may spell a local abbreviation otherwise than the card of the
    # box before it
    graph = graph_of(stage, "builders", direction, grain="primitive")
    read = {ob.identity for ob in box.dom.inside}
    return {
        rule
        for other in graph.boxes
        if not is_wiring(other) and read.intersection(ob.identity for ob in other.cod.inside)
        for wire in piece_handle(stage, direction, other).math.outputs
        for rule in wire.rules
    }


def _line_numbers(quoted):
    """The file and the numbers of the authored lines `quoted`, each file once
    in the order quoted with its numbers (`_runs`), files separated by `; `."""
    files = {}
    for line in quoted:
        if line.file is not None:
            files.setdefault(line.file, []).extend([] if line.number is None else [line.number])
    return "; ".join(" ".join((name, _runs(numbers))).strip() for name, numbers in files.items())


def _runs(numbers):
    """Line numbers as runs, `18–19, 22`: each run of consecutive numbers as
    its first and last joined by an en dash, the runs in order."""
    runs = []
    for number in sorted(set(numbers)):
        if runs and number == runs[-1][1] + 1:
            runs[-1][1] = number
        else:
            runs.append([number, number])
    return ", ".join(str(first) if first == last else f"{first}–{last}" for first, last in runs)


def _one_line(row):
    """A row of a card on one line: the lines the row prints on, each without
    the columns it stands in, joined by one space."""
    return " ".join(line.strip() for line in row)


def _rows(sections, label):
    """The rows of a card's sections of the heading key `label`, `where` for
    `Where`, in order, each on one line (`_one_line`)."""
    return [
        _one_line(row) for section in sections if section.label == label for row in section.rows
    ]


def _numbered(word, values):
    """One attribute to each of `values`, named `word` where there is one and
    numbered from one where there are several, `rule 1`, `rule 2`."""
    if len(values) == 1:
        return {word: values[0]}
    return {f"{word} {number}": value for number, value in enumerate(values, 1)}


# The components typed within a piece, as the view shows them.
# `tag` is the method word as the card writes it, `!egm`, or empty where no
# method component is typed.
# `grid` is the grid component as the card writes it, or empty.
# `handler` is the program the card's `Method` row names, or empty.
# `options` holds the rows of the card's `Options` section, each on one line.
# `settings` holds the settings the components name, as the version prints them.
_BoundMethod = namedtuple("_BoundMethod", "tag grid handler options settings")


def _bound_method(stage, handle, targets=None):
    """The components typed within a piece, at `targets` where given, read from
    `handle` and its card as one `_BoundMethod`; None if nothing is typed."""
    # a primitive's rows, its label and a builder's layer read a piece's
    # methods here, so the three cannot disagree
    within = [target for target in handle.methods if targets is None or target in targets]
    if not within:
        return None
    record = handle.math
    bindings = [
        bound
        for bound in _bindings(record, card_sections(record))
        if bound.clause.address in within
    ]
    clauses = _the_methods([bound.clause for bound in bindings])
    if not clauses:
        return None
    options = [
        row
        for clause in clauses
        for row in next(bound.options for bound in bindings if bound.clause is clause)
    ]
    settings = [line for clause in clauses for line in _setting_lines(stage, clause)]
    return _BoundMethod(
        tag=", ".join(f"!{clause.method.name}" for clause in clauses if clause.method is not None),
        grid=", ".join(
            to_source(T.Grid(clause.grid)) for clause in clauses if clause.grid is not None
        ),
        handler=", ".join(clause.handler for clause in clauses if clause.handler),
        options=tuple(_one_line(row) for row in options),
        settings=tuple(dict.fromkeys(settings)),
    )


# One binding within a piece as its card prints it: the method clause of the
# card's record, and the rows of the `Options` section after its `Method`
# section.
_Bound = namedtuple("_Bound", "clause options")


def _bindings(record, sections):
    """Each method clause of the card's record with the rows of its `Options`
    section, in the order the card prints them, as `_Bound` pairs."""
    groups = []
    for section in sections:
        if section.label == "method":
            groups.append(())
        elif section.label == "options" and groups:
            groups[-1] = section.rows
    clauses = tuple(getattr(record, "method", ()))
    if len(groups) != len(clauses):
        raise ValueError(
            f"the card prints {len(groups)} `Method` sections for the {len(clauses)} methods "
            "its record binds; the view reads each method's options from its own section"
        )
    return [_Bound(clause, options) for clause, options in zip(clauses, groups)]


def _the_methods(bound):
    """The method clauses of `bound` distinct in `method`, `grid` and
    `handler`, in the order of its card; places typed alike are one entry."""
    found = []
    for method in bound:
        written = (method.method, method.grid, method.handler)
        if not any(written == (held.method, held.grid, held.handler) for held in found):
            found.append(method)
    return found


def _method_attributes(method):
    """The attributes of `method`, the components typed within a piece: each
    component it holds, one line each, options and settings numbered."""
    if method is None:
        return {}
    shown = {
        key: value
        for key, value in (
            ("method", method.tag),
            ("grid", method.grid),
            ("handler", method.handler),
        )
        if value
    }
    shown.update(_numbered("option", method.options))
    shown.update(_numbered("setting", method.settings))
    return shown


def _setting_lines(stage, clause):
    """Each setting that the method word and the grid of `clause` name, in
    the order they name them, as the version's settings print it."""
    configured = stage.settings
    return [
        str(configured[name])
        for name in dict.fromkeys([
            *setting_names(clause.method), *setting_names(clause.grid, declared=configured)
        ])
        if name in configured
    ]


# --- the overlays ---


def _attribute(item, key):
    """The value of the attribute `key` of a node or of a port, or the empty
    text where it has none."""
    return next((pair.value for pair in item.attrs if pair.key == key), "")


# the graphs do not carry the overlays, so the view opens without them: the
# viewer draws an overlay edge as a straight line between the borders of its
# two nodes, not along the graph's edge
def perch_overlays(stage_or_trellis):
    """The three perch overlays of a stage version or a trellis, arrival,
    decision and continuation, in the perches' colors (`PERCH_COLORS`): each
    holds every edge of every graph of the view whose wire lives at its
    perch (`_collected_overlays`), with no label. The view of a stage
    version holds four graphs, its two initial diagrams and its two builders
    graphs, and the view of a trellis its two builders graphs. The graphs of
    the view do not carry the overlays; `write_model_explorer` writes them
    to a file of their own, which a reader loads through the viewer's panel
    of edge overlays."""
    return _collected_overlays(graph_builder, to_model_explorer(stage_or_trellis))


def _collected_overlays(graph_builder, collection):
    """The three perch overlays of the view `collection`, each in its perch's
    color with an edge for each edge into a port at its perch."""
    # an overlay edge has no label: the viewer draws an edge's label with a
    # renderer that cannot draw the mathematical letters
    found = {perch: [] for perch in PERCH_NAMES}
    for graph in collection.graphs:
        for node in graph.nodes:
            perches = {item.id: _attribute(item, "perch") for item in node.inputsMetadata}
            for edge in node.incomingEdges:
                perch = perches[edge.targetNodeInputId]
                if perch in found:
                    found[perch].append(
                        graph_builder.Edge(sourceNodeId=edge.sourceNodeId, targetNodeId=node.id)
                    )
    return [
        graph_builder.EdgeOverlay(
            name=PERCH_NAMES[perch], edgeColor=PERCH_COLORS[perch], edges=edges
        )
        for perch, edges in found.items()
    ]


# --- the trellis view ---

# One stage occurrence of a trellis as the view names it: the index `h` of
# its period, its key in the period's `stages` mapping, the stage version at
# that position, and its address `periods[h]/<key>`, which is the namespace
# of its layer and the prefix of its ids.
_Occurrence = namedtuple("_Occurrence", "h key stage address")

# One join of a trellis: the address of the occurrence it leaves and the
# continuation field it carries, the address of the occurrence it reaches and
# the arrival field it joins, its label on one line, the text of the trellis
# drawing (`join_label`), after the mapping's index for a join between
# periods, `inter_connectors[0] a → k`, and the address in the trellis of the
# entry that writes it, `inter_connectors[0]` or `periods[0].connectors[1]`,
# the empty text for an inferred pair, which no entry writes (`_join`).
_Join = namedtuple("_Join", "source field target arrival label connector")


def _trellis_collection(
    graph_builder, trellis, periods=None, stages=None, unjoined=False, selection=None, initial=False
):
    """The `GraphCollection` of the selected occurrences of a trellis: its two
    builders graphs and, with `initial`, its initial diagrams after them."""
    if selection is None:
        selection = trellis_selection(trellis)
    # read from the whole trellis before the view restricts it, so that a
    # field whose join leaves the view is never taken for one no join reaches
    marked = unjoined_fields(trellis, selection) if unjoined else None
    occurrences, joins, crossing = _selection(trellis, periods, stages, selection)
    return graph_builder.GraphCollection(
        label=str(trellis.get("name") or TRELLIS_LABEL),
        graphs=[
            *(
                _trellis_graph(
                    graph_builder,
                    trellis,
                    occurrences,
                    joins,
                    direction,
                    selection,
                    crossing,
                    marked if direction == "forward" else None,
                )
                for direction in DIRECTIONS
            ),
            *(
                _trellis_initial_graph(
                    graph_builder, trellis, occurrences, joins, direction, selection, crossing
                )
                for direction in (DIRECTIONS if initial else ())
            ),
        ],
    )


def _selection(trellis, periods, stages, selection):
    """The occurrences of the trellis that `periods` and `stages` select, the
    joins between two of them and the joins that leave them."""
    occurrences, joins = _occurrences(trellis, selection), _joins(selection, trellis)
    if periods is None and stages is None:
        return occurrences, joins, []
    held = chosen_periods(trellis["periods"], periods)
    keys = None if stages is None else list(dict.fromkeys(stages))
    if keys is not None:
        present = sorted({key for h in held for key in trellis["periods"][h]["stages"]})
        missing = [key for key in keys if key not in present]
        if missing:
            raise FactoryError(
                f"the periods selected hold no stage {missing[0]!r}; "
                f"they hold {', '.join(present)}",
                rule="trellis-file-shape",
                address="periods",
                written=", ".join(keys),
                write=f"stage keys among {', '.join(present)}",
            )
    chosen = {
        occurrence.address
        for occurrence in occurrences
        if occurrence.h in held and (keys is None or occurrence.key in keys)
    }
    if not chosen:
        raise FactoryError(
            "the selection holds no stage occurrence of the trellis",
            rule="trellis-file-shape",
            address="periods",
            written=repr({"periods": None if periods is None else list(periods), "stages": keys}),
            write="indices of periods the trellis holds, or no `periods` for every period",
        )
    return (
        [occurrence for occurrence in occurrences if occurrence.address in chosen],
        [join for join in joins if join.source in chosen and join.target in chosen],
        [join for join in joins if (join.source in chosen) != (join.target in chosen)],
    )


def _leaving(crossing, hypergraphs, direction, entries, selection):
    """The wires that the joins `crossing` carry at the end the view holds, by
    occurrence and port id, each with the join's label and the other end."""
    found = {}
    roles = JOINED_ROLES[direction]
    backward = direction == "backward"
    routes = _routes_of_joins(selection)
    for join in crossing:
        entry = entries.get(join.target, "arvl")
        route = routes[(join.source, join.field, join.target, join.arrival)]
        # the constants that the join's route pairs, backward alone
        read, written = (
            (_required(route), _supplied_names(route)) if backward else ((), ())
        )
        reader = (
            (join.source, "cntn", join.field) if backward else (join.target, entry, join.arrival)
        )
        writer = (
            (join.target, entry, join.arrival) if backward else (join.source, "cntn", join.field)
        )
        if reader[0] in hypergraphs:
            (inside, perch, field), outside = reader, writer[0]
            wires = _carried(hypergraphs[inside].dom.inside, perch, field, roles, read)
        else:
            (inside, perch, field), outside = writer, reader[0]
            wires = _carried(hypergraphs[inside].cod.inside, perch, field, roles, written)
        for sort in wires:
            found.setdefault((inside, str(sort.identity)), []).append((join.label, outside))
    return found


def _occurrences(trellis, selection):
    """The stage occurrences of a trellis in the order its drawing places them,
    the periods from the last index to the first, read from `selection`."""
    periods = trellis["periods"]
    return [
        _Occurrence(h, key, periods[h]["stages"][key], f"periods[{h}]/{key}")
        for h in reversed(range(len(periods)))
        for key in forward_order(periods[h], f"periods[{h}]", selection=selection)
    ]


def _joins(selection, trellis):
    """The joins of a trellis in the order of time, each a selected pair: for
    each period from the last index, the pairs into it, then within it."""
    found = []
    for h in reversed(range(len(trellis["periods"]))):
        found += [
            _join(pair)
            for pair in selection.pairs
            if pair.reading.h == h and pair.writing.h == h + 1
        ]
        found += sorted(
            (
                _join(pair)
                for pair in selection.pairs
                if pair.reading.h == h and pair.writing.h == h
            ),
            key=lambda join: (join.source, join.field, join.target, join.arrival),
        )
    return found


def _join(pair):
    """The `_Join` of the selected `pair`; the label follows the mapping's
    address between periods, and an inferred pair has an empty connector."""
    writing, reading = pair.writing, pair.reading
    label = join_label({"from": (writing.key, writing.field), "to": (reading.key, reading.field)})
    return _Join(
        f"periods[{writing.h}]/{writing.key}",
        writing.field,
        f"periods[{reading.h}]/{reading.key}",
        reading.field,
        (f"{pair.address} " if writing.h != reading.h else "") + label,
        pair.address if pair.origin == AUTHORED else "",
    )


# The stage views and the hypergraphs of a trellis view, by version key and
# direction. Within a process both are kept in memory, in `_VIEW_CACHE` and
# `_HYPERGRAPH_CACHE`, across readings: a trellis read again after a save
# holds the same versions apart from the one changed, and each version's
# view is computed once. The two caches are bounded; the oldest entry leaves
# when a new one would exceed the bound. Between processes the stage views
# alone are kept, each as one JSON file, its entry, in the folder of the
# views under the user's cache folder (`_views_folder`), read before a view
# is computed and written after (`_kept_view`); the hypergraphs are kept in
# memory alone. The name of the folder of the views covers the package's
# version and source files, Python's major and minor version and the
# installed versions of the package's pinned dependencies, as they stand
# when this module is imported (`_source_version`); it does not cover a
# module the process loaded before a change of those files, or any other
# distribution.
# The name of an entry covers its version key, its direction and the value
# of the switch `SHORT_LABELS` (`_view_entry`). The folder can be removed at
# any time: the one cost is that the first export of each version computes
# its view again.
_VIEW_CACHE_BOUND = 256
_VIEW_CACHE = {}
_HYPERGRAPH_CACHE = {}
# the folder of the package, whose source files name the folder of the views
_PACKAGE_FOLDER = Path(__file__).resolve().parents[1]
# the folder of the package's grammar files
_GRAMMAR_FOLDER = _PACKAGE_FOLDER / "syntax" / "grammars"
# the folders of the views under the user's cache folder
_VIEWS_FOLDER = ("bellman-workbench", "views")
# The distributions whose code computes a stage view, by the names
# `importlib.metadata` reads: the package's run-time dependencies as its
# `pyproject.toml` pins them. The classes that hold a view are the package's
# own (`graph_records`), so the viewer's distribution is not among them. A
# change of a pin or an upgrade leaves every source file of the package
# unchanged, so their installed versions, as a process finds them when it
# imports this module, enter the name of the folder of the views
# (`_source_version`).
_VIEW_DISTRIBUTIONS = (
    "discopy",
    "jsonschema",
    "lark",
    "numpy",
    "pyyaml",
)


def _cached(cache, key, make):
    """The value of `key` in `cache`, made by `make` and kept where absent,
    the oldest entry dropped at the bound."""
    if key in cache:
        return cache[key]
    value = make()
    if len(cache) >= _VIEW_CACHE_BOUND:
        del cache[next(iter(cache))]
    cache[key] = value
    return value


def _kept_view(graph_builder, key, make):
    """The stage view of key `key`, computed by `make` unless its entry in the
    folder of the views is read, and written there if the process has one."""
    if _views_folder() is None:
        # with no name for the folder, an entry cannot be told to be one
        # computed by this process's files and versions
        return make()
    entry = _view_entry(key)
    view = _read_entry(graph_builder, entry)
    if view is None:
        view = make()
        _write_entry(entry, view)
    return view


@functools.cache
def _source_version():
    """The version that names the folder of the views: the package version and
    a digest of its source files and the installed versions; else None."""
    # the version alone has stayed `0.1.0` through development; the digest
    # tells two states of the source, of Python or of the distributions apart
    try:
        names = sorted(
            path.relative_to(_PACKAGE_FOLDER).as_posix()
            for path in (
                *_PACKAGE_FOLDER.rglob("*.py"),
                *_GRAMMAR_FOLDER.glob("*.lark"),
                *_GRAMMAR_FOLDER.glob("*.asdl"),
            )
            if path.is_file()
        )
        digest = hashlib.sha256()
        for name in names:
            content = (_PACKAGE_FOLDER / name).read_bytes()
            # the path and the number of bytes are digested before the bytes,
            # so that two different sets of files never give one sequence of
            # bytes
            digest.update(f"{name}\0{len(content)}\0".encode("utf-8"))
            digest.update(content)
        # a JSON object holds no NUL byte, so the versions after the files are
        # never read as a file's path and number of bytes
        digest.update(json.dumps(_installed_versions()).encode("utf-8"))
        return f"{package_version()}-{digest.hexdigest()[:12]}"
    # the errors of a file that cannot be read, of a metadata file that is no
    # UTF-8 or holds no version, and of a package without its metadata
    except (OSError, ValueError, KeyError, metadata.PackageNotFoundError):
        return None


def _installed_versions():
    """Python's major and minor version under `python`, and the installed
    version of each of `_VIEW_DISTRIBUTIONS`, None for one not installed."""
    versions = {"python": f"{sys.version_info.major}.{sys.version_info.minor}"}
    for name in _VIEW_DISTRIBUTIONS:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


# The package version is computed now, as the module is imported, and held
# for the process: computed at the first export instead, it would describe
# files changed after the process loaded its code, and the views this
# process computes with its older code would be written into the folder
# named for the newer files, where every later process would read them as
# current.
_source_version()


def _views_folder():
    """The folder of the views, `bellman-workbench/views/<package version>`
    under the user's cache folder; None where `_source_version` is None."""
    version = _source_version()
    if version is None:
        return None
    # the cache folder as the XDG Base Directory Specification has it
    named = Path(os.environ.get("XDG_CACHE_HOME", ""))
    home = named if named.is_absolute() else Path.home() / ".cache"
    return home.joinpath(*_VIEWS_FOLDER, version)


def _view_entry(key):
    """The entry of the stage view of key `key`: the file of the folder of the
    views named by the SHA-256 digest of the key as `repr` writes it."""
    return _views_folder() / f"{hashlib.sha256(repr(key).encode('utf-8')).hexdigest()}.json"


def _read_entry(graph_builder, entry):
    """The stage view the file `entry` holds, rebuilt (`_rebuilt_view`); None
    where the file cannot be read or holds no stage view."""
    try:
        return _rebuilt_view(graph_builder, json.loads(entry.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def _write_entry(entry, view):
    """The stage view `view` written to the file `entry` as plain JSON in
    ASCII, through a temporary file that one `os.replace` puts in its place."""
    # one replacement, so that another process reading the folder finds the
    # whole entry or none
    try:
        text = json.dumps(dataclasses.asdict(view))
        entry.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(suffix=".tmp", dir=entry.parent)
    except (OSError, TypeError, ValueError):
        return
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(temporary, entry)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(temporary)


def _rebuilt_view(graph_builder, document):
    """The `Graph` of a stage view rebuilt from `document`, the plain JSON of
    its entry, equal to the one `_graph` or `_initial_graph` computed."""

    def pairs(entries):
        """The attributes `entries` as `KeyValue` pairs."""
        return [graph_builder.KeyValue(**pair) for pair in entries]

    def items(entries):
        """The ports `entries` as `MetadataItem`s."""
        return [
            graph_builder.MetadataItem(**{**item, "attrs": pairs(item["attrs"])})
            for item in entries
        ]

    nodes = [
        graph_builder.GraphNode(
            **{
                **node,
                "attrs": pairs(node["attrs"]),
                "incomingEdges": [
                    graph_builder.IncomingEdge(**edge) for edge in node["incomingEdges"]
                ],
                "outputsMetadata": items(node["outputsMetadata"]),
                "inputsMetadata": items(node["inputsMetadata"]),
                "style": None if node["style"] is None else _NodeStyle(**node["style"]),
                "config": (
                    None
                    if node["config"] is None
                    else graph_builder.GraphNodeConfig(**node["config"])
                ),
            }
        )
        for node in document["nodes"]
    ]
    configs = document["groupNodeConfigs"]
    return graph_builder.Graph(
        **{
            **document,
            "nodes": nodes,
            "groupNodeConfigs": (
                None if configs is None else [_LayerConfig(**config) for config in configs]
            ),
        }
    )


def _version_key(stage):
    """The identity of a stage version among the occurrences of a trellis: the
    package version, its text's digest and origin, and its three bindings."""
    recorded = tuple(stage.provenance.get(name) for name in ("sha256", "origin"))
    written = tuple(repr(held) for held in written_bindings(stage))
    return (_source_version(), *recorded, *written)


def _trellis_graph(
    graph_builder, trellis, occurrences, joins, direction, selection, crossing=(), unjoined=None
):
    """One graph of a trellis, `backward` or `forward`: the stage view of each
    occurrence, its ids prefixed by its address, and the joins as edges."""
    refused, hypergraphs, supplied = _paired_or_refused(
        graph_builder, occurrences, joins, direction, selection, direction, "builders"
    )
    if refused is not None:
        return refused
    # the entry perch of each occurrence, at which its stage receives the
    # joins: the arrival perch where the stage declares one, the decision
    # perch otherwise (`stage_answers.entry_perch`)
    entries = {occurrence.address: entry_perch(occurrence.stage) for occurrence in occurrences}
    # the wires of the joins that leave a restricted view, at the end it holds
    leaving = _leaving(crossing, hypergraphs, direction, entries, selection)
    # one stage view per version: the occurrences of one version hold the
    # same graphs and bindings, so their views are one (`_version_key`)
    views = {}
    for occurrence in occurrences:
        # the switch `SHORT_LABELS` changes a view's labels and not the
        # hypergraph, so the views' key holds its value and `_version_key`,
        # which keys the hypergraphs as well, does not
        key = (_version_key(occurrence.stage), direction, SHORT_LABELS)
        views[occurrence.address] = _cached(
            _VIEW_CACHE, key, lambda: _kept_view(graph_builder, key, lambda: _graph(graph_builder, occurrence.stage, direction))
        )
    # the node of an occurrence's stage view that writes each wire, by the
    # occurrence's address and the wire's port id
    # the stage view's `Inputs` node writes each wire the occurrence takes
    written = {
        address: {item.id: node.id for node in view.nodes for item in node.outputsMetadata}
        for address, view in views.items()
    }

    def places(address, port):
        """The addresses of the occurrences outside a restricted view that
        the joins leaving it with the wire `port` of the occurrence at
        `address` reach, each once, in the order of the joins (`_leaving`);
        none where no such join carries the wire."""
        return list(dict.fromkeys(where for _, where in leaving.get((address, port), ())))

    def sources(address, port):
        """The node and the port of the trellis each wire an occurrence reads
        comes from, each with the route that establishes the edge, None for
        an edge no route establishes: the prefixed node of the occurrence
        that writes it; for a wire the occurrence takes, the writer of each
        wire a join supplies it from, with the route that holds the join,
        and where no join supplies it, its boundary node (`_boundary_id`),
        the `outside` node of the occurrence at `address` and of each
        occurrence outside the view whose join supplies it, and else its
        `start` node."""
        if written[address][port] != BOUNDARY_IDS[0]:
            return [(f"{address}/{written[address][port]}", f"{address}/{port}", None)]
        feeds = supplied.get((address, port))
        wire = f"{address}/{port}"
        if not feeds:
            outside = places(address, port)
            if outside:
                return [(_boundary_id("outside", address, where), wire, None) for where in outside]
            return [(_boundary_id("start", wire), wire, None)]
        # the joins of one feed belong to one route: a feed is the wire of
        # one branch of the source into one destination (`_route_pairs`)
        return [
            (source, output, supplies[0].route)
            for (writer, supplying), supplies in feeds.items()
            for source, output, _ in sources(writer, supplying)
        ]

    def edges(address, ports):
        """The edges of the trellis into the ports `ports` of a node of an
        occurrence, each named by its id in the occurrence's stage view, each
        from the node and the port its wire comes from (`sources`), carrying
        the record of the route that establishes it where one does
        (`_trellis_edge`)."""
        return [
            _trellis_edge(graph_builder, source, output, f"{address}/{port}", route)
            for port in ports
            for source, output, route in sources(address, port)
        ]

    def unread_named(address, value):
        """The value of the attribute `unread` of a reading port of the
        occurrence at `address` (`_unread_inputs`), each input
        `<writer>::<identity>` of its stage view named by the node and the
        output port of the trellis that write the wire (`sources`), as the
        edges into the port are, several joined by `; `; the stage view's
        `Inputs`, which the trellis does not hold, is never named."""
        return "; ".join(
            f"{source}::{output}"
            for named in value.split("; ")
            for source, output, _ in sources(address, named.partition("::")[2])
        )

    def port_item(address, port):
        """The metadata item of a port of an occurrence's node, its id
        prefixed, with the attribute `join` naming the joins that supply its
        wire where any do; on a backward join, `paired by` naming the rule
        that paired the wire with the one that supplies it
        (`PAIRING_RULES`), so that a pairing by equal names is never
        silent; `compatibility` naming the status of the route's component
        or law where it is not compatible, so that an uncertified pair is
        never silent; for a join that leaves a restricted view, `outside`,
        the address of the occurrence it reaches outside the view; and the
        attribute `unread` naming the trellis's writers (`unread_named`)."""
        feeds = supplied.get((address, port.id), {})
        outside = leaving.get((address, port.id), [])
        attrs = [
            graph_builder.KeyValue(key="unread", value=unread_named(address, pair.value))
            if pair.key == "unread"
            else pair
            for pair in port.attrs
        ] + _join_attributes(graph_builder, feeds, outside, direction)
        return graph_builder.MetadataItem(id=f"{address}/{port.id}", attrs=attrs)

    # the wires the joins read, by the writing occurrence's address and port
    read = {writer for feeds in supplied.values() for writer in feeds}
    # the names of the state fields no join reaches, by the occurrence's
    # address and the field's perch
    marked = {}
    for side, perch in (("reading", None), ("writing", "cntn")):
        for h, key, name in (unjoined or {}).get(side, ()):
            address = f"periods[{h}]/{key}"
            # a reading field stands at the occurrence's entry perch
            marked.setdefault((address, perch or entries.get(address, "arvl")), []).append(name)
    # the number of joins that reach each arrival state field joins reach,
    # by `(h, key, field)`
    reached = {
        field: len(entries) for field, entries in (unjoined or {}).get("sources", {}).items()
    }

    # the boundary nodes at which wires enter the graph and those at which
    # they leave it, which stand first and last among its nodes, each by its
    # id in the order in which a wire first reaches it, as `[kind, target,
    # label, items, edges]`: its kind, the occurrence an `outside` node
    # reaches, the label of the wire of a `start` or an `end` node, the
    # items of its ports and, for a node wires leave at, the edges from the
    # wires' writers
    entered, left = {}, {}

    def boundary(address, port, entering):
        """Records the wire `port` of the occurrence at `address` that no
        join of the view supplies, where `entering`, or reads, at its
        boundary nodes (`_boundary_node`): for each occurrence outside the
        view that a join carrying the wire reaches, the `outside` node of
        that occurrence and the occurrence at `address`, which holds the
        wire's port beside the ports of the other wires those joins carry;
        and else the wire's own `start` or `end` node.
        A node wires leave at holds the edge from each wire's writer."""
        item = port_item(address, port)
        held = entered if entering else left
        outside = places(address, port.id)
        if outside:
            ends = [
                (_boundary_id("outside", address, where), "outside", where) for where in outside
            ]
        else:
            kind = "start" if entering else "end"
            ends = [(_boundary_id(kind, item.id), kind, None)]
        for node_id, kind, where in ends:
            found = held.setdefault(node_id, [kind, where, _attribute(port, "label"), [], []])
            if item.id not in {each.id for each in found[3]}:
                found[3].append(item)
            if not entering:
                found[4] += edges(address, [port.id])

    # the label sources of the forward initial diagram, the branches and the
    # fields of each stage version the graph holds, by the version's key,
    # each computed once
    diagrams = {}
    nodes = []
    for occurrence in occurrences:
        # the index of the occurrence's first node among the trellis's nodes
        first = len(nodes)
        address, view = occurrence.address, views[occurrence.address]
        # the wires the nodes of the occurrence's stage view read
        reads = {edge.targetNodeInputId for node in view.nodes for edge in node.incomingEdges}
        # the policy the occurrence gives, which ends inside its layer
        policy = _policy_ports(occurrence.stage, hypergraphs[address])
        for node in view.nodes:
            if node.id == BOUNDARY_IDS[0]:
                for port in node.outputsMetadata:
                    if (address, port.id) not in supplied:
                        boundary(address, port, True)
                # a wire a join supplies that no node reads ends at the
                # occurrence's own `Inputs`, so that the join is drawn
                unread = [
                    port
                    for port in node.outputsMetadata
                    if (address, port.id) in supplied and port.id not in reads
                ]
                if unread:
                    nodes.append(
                        graph_builder.GraphNode(
                            id=f"{address}/{BOUNDARY_IDS[0]}",
                            label="Inputs",
                            namespace=address,
                            incomingEdges=edges(address, [port.id for port in unread]),
                            inputsMetadata=[port_item(address, port) for port in unread],
                            style=NODE_STYLE,
                        )
                    )
            elif node.id == BOUNDARY_IDS[1]:
                given = [port for port in node.inputsMetadata if (address, port.id) not in read]
                for port in given:
                    if port.id not in policy:
                        boundary(address, port, False)
                # the policy ends at the occurrence's own `Outputs`, so that no
                # edge of a policy crosses the periods
                own = [port for port in given if port.id in policy]
                if own:
                    nodes.append(
                        graph_builder.GraphNode(
                            id=f"{address}/{BOUNDARY_IDS[1]}",
                            label="Outputs",
                            namespace=address,
                            incomingEdges=edges(address, [port.id for port in own]),
                            inputsMetadata=[port_item(address, port) for port in own],
                            style=NODE_STYLE,
                        )
                    )
            else:
                nodes.append(
                    dataclasses.replace(
                        node,
                        id=f"{address}/{node.id}",
                        namespace=f"{address}/{node.namespace}" if node.namespace else address,
                        incomingEdges=edges(
                            address, [edge.targetNodeInputId for edge in node.incomingEdges]
                        ),
                        outputsMetadata=[
                            port_item(address, port) for port in node.outputsMetadata
                        ],
                        inputsMetadata=[port_item(address, port) for port in node.inputsMetadata],
                    )
                )
        if unjoined is not None:
            # added after the stage view is read from the cache, so that no
            # cached stage view holds the field ports
            nodes[first:] = _with_field_ports(
                graph_builder, occurrence, nodes[first:], marked, reached, diagrams
            )
    nodes = _with_boundary_nodes(graph_builder, direction, entered, nodes, left)
    left_right = graph_builder.LayoutDirection.LEFT_RIGHT
    top_bottom = graph_builder.LayoutDirection.TOP_BOTTOM
    # one configuration for each level, told apart by the depth of the
    # layer's namespace
    layouts = [
        _layer_config(pattern, layout, colors)
        for pattern, layout, colors in (
            # the periods side by side, as the trellis drawing places them
            # (the pattern matches the graph's root, which is no layer)
            ("^$", left_right, None),
            # a period, its stages in their forward order
            (r"^periods\[\d+\]$", left_right, LAYER_COLORS["period"]),
            # a stage occurrence, its builders as the stage view lays them out
            (r"^periods\[\d+\]/[^/]+$", top_bottom, LAYER_COLORS["stage"]),
            # a builder of an occurrence
            (r"^periods\[\d+\]/[^/]+/[^/]+$", top_bottom, LAYER_COLORS["builder"]),
            # a sub-builder of an occurrence, and every layer within one
            (r"^periods\[\d+\]/[^/]+/[^/]+/", top_bottom, LAYER_COLORS["sub-builder"]),
        )
    ]
    return graph_builder.Graph(
        id=direction,
        nodes=nodes,
        groupNodeAttributes=_trellis_layers(occurrences, views),
        groupNodeConfigs=layouts,
    )


def _join_attributes(graph_builder, feeds, outside, direction):
    """The attributes a port of a trellis graph carries for the joins that
    supply its wire, `feeds`, and those leaving the view, `outside`."""
    attrs = []
    named = dict.fromkeys(supply.label for supplies in feeds.values() for supply in supplies)
    named.update(dict.fromkeys(label for label, _ in outside))
    if named:
        attrs.append(graph_builder.KeyValue(key="join", value="; ".join(named)))
    rules = dict.fromkeys(supply.rule for supplies in feeds.values() for supply in supplies)
    if rules and direction == "backward":
        attrs.append(graph_builder.KeyValue(key="paired by", value="; ".join(rules)))
    statuses = dict.fromkeys(
        supply.status
        for supplies in feeds.values()
        for supply in supplies
        if supply.status != COMPATIBLE
    )
    if statuses:
        attrs.append(graph_builder.KeyValue(key="compatibility", value="; ".join(statuses)))
    if outside:
        places = dict.fromkeys(where for _, where in outside)
        attrs.append(graph_builder.KeyValue(key="outside", value="; ".join(places)))
    return attrs


def _trellis_initial_graph(
    graph_builder, trellis, occurrences, joins, direction, selection, crossing=()
):
    """The initial diagram of a trellis in `direction`: each occurrence's stage
    diagram, its ids prefixed by its address, and the joins as field wires."""
    graph_id = INITIAL_IDS[direction]
    refused, hypergraphs, supplied = _paired_or_refused(
        graph_builder, occurrences, joins, direction, selection, graph_id, "initial"
    )
    if refused is not None:
        return refused
    diagrams = {}
    for occurrence in occurrences:
        key = (_version_key(occurrence.stage), graph_id, SHORT_LABELS)
        stage = occurrence.stage
        # kept as the builders views are, in memory and as an entry of the
        # folder of the views
        diagram = _cached(
            _VIEW_CACHE,
            key,
            lambda: _kept_view(
                graph_builder, key, lambda: _initial_graph(graph_builder, stage, direction)
            ),
        )
        if len(diagram.nodes) == 1 and diagram.nodes[0].id == f"{graph_id}:refused":
            return _refused_graph(
                graph_builder,
                graph_id,
                diagram.nodes[0].label,
                {"refusal": f"{occurrence.address}: {_attribute(diagram.nodes[0], 'refusal')}"},
            )
        diagrams[occurrence.address] = diagram
    # the sorts of the wires the joins carry, by the occurrence's address and
    # the wire's id: the wires its builders graph takes and gives
    sorts = {
        occurrence.address: {
            str(ob.identity): ob
            for ob in (
                *hypergraphs[occurrence.address].dom.inside,
                *hypergraphs[occurrence.address].cod.inside,
            )
        }
        for occurrence in occurrences
    }
    # the name of each occurrence's stage as its field identities spell it
    stage_of = {
        address: next(
            (node.id.split(SEPARATOR)[0] for node in diagram.nodes if _attribute(node, "kind") == "field"),
            None,
        )
        for address, diagram in diagrams.items()
    }

    def prefixed(address, text):
        return f"{address}/{text}"

    nodes = {}
    for occurrence in occurrences:
        address = occurrence.address
        for node in diagrams[address].nodes:
            nodes[prefixed(address, node.id)] = dataclasses.replace(
                node,
                id=prefixed(address, node.id),
                namespace=prefixed(address, node.namespace) if node.namespace else address,
                incomingEdges=[
                    graph_builder.IncomingEdge(
                        sourceNodeId=prefixed(address, edge.sourceNodeId),
                        sourceNodeOutputId=prefixed(address, edge.sourceNodeOutputId),
                        targetNodeInputId=prefixed(address, edge.targetNodeInputId),
                    )
                    for edge in node.incomingEdges
                ],
                outputsMetadata=[
                    graph_builder.MetadataItem(id=prefixed(address, item.id), attrs=list(item.attrs))
                    for item in node.outputsMetadata
                ],
                inputsMetadata=[
                    graph_builder.MetadataItem(id=prefixed(address, item.id), attrs=list(item.attrs))
                    for item in node.inputsMetadata
                ],
            )

    def value_field(address, wire):
        """The node id of the field a function wire `wire` of the occurrence
        at `address` carries, None where the wire is none of its builders
        graph's."""
        sort = sorts[address].get(wire)
        return None if sort is None else prefixed(address, function_field(sort.identity))

    def state_field(address, perch, field):
        """The node id of the state field `field` at `perch` of the
        occurrence at `address`."""
        return prefixed(address, Identity("field", stage=stage_of[address], perch=perch, field=field))

    def port_on(node_id, side, attrs):
        """The port of the field node `node_id` on `side`, `in` or `out`,
        the wire's own id, added with the attributes of the node's other
        port where the stage's diagram gives none, and `attrs` added to
        it."""
        node = nodes[node_id]
        items = node.inputsMetadata if side == "in" else node.outputsMetadata
        found = next((item for item in items if item.id == node_id), None)
        if found is None:
            others = node.outputsMetadata if side == "in" else node.inputsMetadata
            base = list(others[0].attrs) if others else []
            found = graph_builder.MetadataItem(id=node_id, attrs=base)
            items.append(found)
        found.attrs.extend(attrs)

    def wire(source, reader, route, attrs):
        """The wire from the field node `source` into the field node
        `reader`, each carrying its port, the reader's with `attrs`; True
        where the wire is added, False where either node is not drawn or
        the wire stands already."""
        if source not in nodes or reader not in nodes:
            return False
        if any(edge.sourceNodeId == source for edge in nodes[reader].incomingEdges):
            return False
        port_on(source, "out", [])
        port_on(reader, "in", attrs)
        nodes[reader].incomingEdges.append(_trellis_edge(graph_builder, source, source, reader, route))
        return True

    # the entry perch of each occurrence, at which its stage receives the
    # joins (`stage_answers.entry_perch`)
    entries = {occurrence.address: entry_perch(occurrence.stage) for occurrence in occurrences}
    # the label of each join by its two occurrences and its two fields, for
    # a forward pair's port
    labels = {(join.source, join.field, join.target, join.arrival): join.label for join in joins}
    for (address, port), feeds in supplied.items():
        if direction == "backward":
            reader = value_field(address, port)
            if reader is None:
                continue
            attrs = _join_attributes(graph_builder, feeds, [], direction)
            for (writer, supplying), supplies in feeds.items():
                source = value_field(writer, supplying)
                if source is not None and wire(source, reader, supplies[0].route, attrs):
                    attrs = []
            continue
        for (writer, supplying), supplies in feeds.items():
            route = supplies[0].route
            for pair in route.pairs:
                label = labels.get((writer, pair.writing.field, address, pair.reading.field))
                attrs = [graph_builder.KeyValue(key="join", value=label)] if label else []
                wire(
                    state_field(writer, "cntn", pair.writing.field),
                    state_field(address, entries.get(address, "arvl"), pair.reading.field),
                    route,
                    attrs,
                )
    # the joins that leave a restricted view, at the end the view holds: the
    # `outside` node of each occurrence outside the view that they reach,
    # which holds the wires' ports
    entered, left = {}, {}

    def mark(node_id, inside, where, label, entering):
        if node_id not in nodes:
            return
        attrs = [
            graph_builder.KeyValue(key="join", value=label),
            graph_builder.KeyValue(key="outside", value=where),
        ]
        port_on(node_id, "in" if entering else "out", attrs)
        node_id_outside = _boundary_id("outside", inside, where)
        held = entered if entering else left
        found = held.setdefault(node_id_outside, ["outside", where, label, [], []])
        if node_id not in {item.id for item in found[3]}:
            items = nodes[node_id].inputsMetadata if entering else nodes[node_id].outputsMetadata
            port = next(item for item in items if item.id == node_id)
            found[3].append(graph_builder.MetadataItem(id=node_id, attrs=list(port.attrs)))
        edge = graph_builder.IncomingEdge(
            sourceNodeId=node_id_outside if entering else node_id,
            sourceNodeOutputId=node_id,
            targetNodeInputId=node_id,
        )
        if entering:
            nodes[node_id].incomingEdges.append(edge)
        else:
            found[4].append(edge)

    # no `start` and no `end` node is drawn: a field no join reaches stands
    # as the stage's diagram draws it
    roles = JOINED_ROLES[direction]
    routes = _routes_of_joins(selection)
    for join in crossing:
        entry = entries.get(join.target, "arvl")
        if direction == "backward":
            route = routes[(join.source, join.field, join.target, join.arrival)]
            if join.source in sorts:
                for sort in _carried(
                    hypergraphs[join.source].dom.inside, "cntn", join.field, roles, _required(route)
                ):
                    mark(value_field(join.source, str(sort.identity)), join.source, join.target, join.label, True)
            if join.target in sorts:
                for sort in _carried(
                    hypergraphs[join.target].cod.inside, entry, join.arrival, roles,
                    _supplied_names(route),
                ):
                    mark(value_field(join.target, str(sort.identity)), join.target, join.source, join.label, False)
            continue
        if join.target in sorts and stage_of.get(join.target):
            mark(state_field(join.target, entry, join.arrival), join.target, join.source, join.label, True)
        if join.source in sorts and stage_of.get(join.source):
            mark(state_field(join.source, "cntn", join.field), join.source, join.target, join.label, False)
    ordered = _with_boundary_nodes(graph_builder, direction, entered, nodes.values(), left)
    left_right = graph_builder.LayoutDirection.LEFT_RIGHT
    layouts = [
        _layer_config(pattern, left_right, colors)
        for pattern, colors in (
            ("^$", None),
            (r"^periods\[\d+\]$", LAYER_COLORS["period"]),
            (r"^periods\[\d+\]/[^/]+$", LAYER_COLORS["stage"]),
            (r"^periods\[\d+\]/[^/]+/[^/]+$", LAYER_COLORS["builder"]),
        )
    ]
    return graph_builder.Graph(
        id=graph_id,
        nodes=ordered,
        groupNodeAttributes=_trellis_layers(occurrences, diagrams),
        groupNodeConfigs=layouts,
    )


def _paired_or_refused(graph_builder, occurrences, joins, direction, selection, graph_id, level):
    """The refused graph `graph_id` of `level` where an occurrence's graph is
    refused or a join leaves a wire unpaired, else None, with the
    hypergraphs and the supplied wires of the joins' pairing (`_pairing`)."""
    refused, hypergraphs, supplied, undetermined = _pairing(
        occurrences, joins, direction, selection
    )
    if refused is not None:
        address, refusal = refused
        label = _refused_label(direction, refusal, level)
        attributes = {"refusal": f"{address}: {refusal}"}
    elif undetermined:
        label = _unpaired_label(direction, undetermined)
        attributes = _unpaired_attributes(direction, undetermined)
    else:
        return None, hypergraphs, supplied
    return _refused_graph(graph_builder, graph_id, label, attributes), None, None


def _with_boundary_nodes(graph_builder, direction, entered, nodes, left):
    """The nodes of a trellis graph: the boundary nodes `entered`, `nodes`,
    then the boundary nodes `left`, each kept as `[kind, target, label,
    items, edges]`."""
    return [
        *(
            _boundary_node(graph_builder, direction, node_id, *found[:4], None)
            for node_id, found in entered.items()
        ),
        *nodes,
        *(
            _boundary_node(graph_builder, direction, node_id, *found)
            for node_id, found in left.items()
        ),
    ]


def _boundary_id(kind, held, target=None):
    """The id of a boundary node of a trellis graph: `kind`, then `held`, then
    for an `outside` node the address `target` of the occurrence it reaches."""
    # `held` is the id of the wire a `start` or an `end` node marks, and the
    # address of the occurrence whose wires an `outside` node marks
    return f"{kind}:{held}" if target is None else f"{kind}:{held}:{target}"


def _boundary_node(graph_builder, direction, node_id, kind, target, label, items, edges):
    """The boundary node `node_id` at the root of a trellis graph whose ports
    are `items`, outputs where `edges` is None and else inputs with `edges`."""
    words = target if kind == "outside" else f"{BOUNDARY_WORDS[direction][kind]} {label}"
    shown = {"kind": kind, "label": words}
    if target is not None:
        shown["target"] = target
    sides = (
        {"outputsMetadata": list(items)}
        if edges is None
        else {"inputsMetadata": list(items), "incomingEdges": list(edges)}
    )
    return graph_builder.GraphNode(
        id=node_id,
        label=words,
        attrs=_key_values(graph_builder, shown),
        style=NODE_STYLE,
        **sides,
    )


def _trellis_edge(graph_builder, source, output, target, route):
    """An edge of a trellis graph from port `output` of node `source` into port
    `target`, a `_RouteEdge` carrying the record of `route` if not None."""
    if route is None:
        return graph_builder.IncomingEdge(
            sourceNodeId=source, sourceNodeOutputId=output, targetNodeInputId=target
        )
    return _RouteEdge(
        sourceNodeId=source,
        sourceNodeOutputId=output,
        targetNodeInputId=target,
        attrs=[graph_builder.KeyValue(key=ROUTE_KEY, value=_route_record(route))],
    )


# The own node of a stage occurrence on which a field port stands, by the
# end of a join the field is: the node's id among `BOUNDARY_IDS`, its label
# and the side of the node that holds the port. A drag goes from a writing
# port to a reading port, so the continuation field, which writes, stands
# among the outputs of `Outputs` and the field of the entry perch, which
# reads, among the inputs of `Inputs`; the entry perch is the arrival
# perch where the stage declares one and the decision perch otherwise
# (`stage_answers.entry_perch`).
_FIELD_SIDES = {
    "reading": (BOUNDARY_IDS[0], "Inputs", "inputsMetadata"),
    "writing": (BOUNDARY_IDS[1], "Outputs", "outputsMetadata"),
}


def _with_field_ports(graph_builder, occurrence, held, marked, reached, diagrams):
    """The trellis's nodes `held` of one stage occurrence, with a port for each
    of its state fields at its entry and its continuation perch."""
    stage = occurrence.stage
    sources, branched, sorts = _cached(
        diagrams,
        _version_key(stage),
        lambda: (_forward_field_labels(stage), _branch_of(stage), variables(stage)),
    )
    found = list(held)
    for end, (boundary, label, side) in _FIELD_SIDES.items():
        perch = entry_perch(stage) if end == "reading" else "cntn"
        unjoined = set(marked.get((occurrence.address, perch), ()))
        identities = sorted(
            (
                identity
                for identity, sort in sorts.items()
                if sort.perch == perch and sort.role == "state"
            ),
            key=lambda identity: (branched.get(identity, (len(branched), 0, "")), identity.field),
        )
        if not identities:
            continue
        items = [
            _field_item(
                graph_builder,
                occurrence,
                identity,
                sorts[identity],
                sources,
                identity.field in unjoined,
                reached.get((occurrence.h, occurrence.key, identity.field), 0),
                branched.get(identity, (None, None, None))[2],
            )
            for identity in identities
        ]
        node_id = f"{occurrence.address}/{boundary}"
        place = next((n for n, node in enumerate(found) if node.id == node_id), None)
        if place is None:
            found.append(
                graph_builder.GraphNode(
                    id=node_id,
                    label=label,
                    namespace=occurrence.address,
                    style=NODE_STYLE,
                    **{side: items},
                )
            )
        else:
            own = found[place]
            found[place] = dataclasses.replace(own, **{side: [*getattr(own, side), *items]})
    return found


def _forward_field_labels(stage):
    """The label sources of the forward initial diagram of `stage`, kept for
    the version (`kept_answer`); None where the construction refused it."""

    def compute():
        try:
            return label_sources(stage, graph_of(stage, "initial", "forward"))
        except NotConstructed:
            return None

    return kept_answer(stage, "forward field labels", compute)


def _branch_of(stage):
    """For each continuation field a branch of `stage` writes, by identity,
    `(i, j, label)`: the positions of the branch and of the field within it."""
    return {
        identity: (i, j, label)
        for i, (label, written) in enumerate(branches(stage).items())
        for j, identity in enumerate(written)
    }


def _field_item(graph_builder, occurrence, identity, sort, sources, unjoined, count, branch):
    """The metadata item of the port of the state field `identity` of a stage
    occurrence: its label, perch, role, field, and `unjoined` or `sources`."""
    drawn = (
        port_label(sources, identity)
        if sources is not None and identity in sources.sorts
        else wire_label(sort)
    )
    shown = {
        "label": drawn if branch is None else f"{branch}: {drawn}",
        "perch": identity.perch,
        "role": "state",
        "field": identity.field,
    }
    if unjoined:
        shown["unjoined"] = "true"
    elif count:
        shown["sources"] = str(count)
    port_id = (
        f"{occurrence.address}/unjoined:{identity}"
        if unjoined
        else f"{occurrence.address}/joined:{identity}"
    )
    return graph_builder.MetadataItem(id=port_id, attrs=_key_values(graph_builder, shown))


def _trellis_layers(occurrences, views):
    """The attributes of the layers of a trellis graph by namespace: each
    occurrence's `stage` and the layers of its view in `views`, under it."""
    layers = {}
    for occurrence in occurrences:
        # the period's index stands in the layer's name, `periods[1]`, and is
        # not written again
        layers.setdefault(f"periods[{occurrence.h}]", {})
        layers[occurrence.address] = {"stage": _collection_label(occurrence.stage)}
        for namespace, shown in views[occurrence.address].groupNodeAttributes.items():
            layers[f"{occurrence.address}/{namespace}"] = shown
    return layers


def _policy_ports(stage, graph):
    """The port ids of the outputs of the builders graph `graph` of `stage`
    that a policy builder writes; the forward graph holds none."""
    blocks = wire_table(stage).policy_blocks
    given = {ob.identity for ob in graph.cod.inside}
    return {
        str(ob.identity)
        for box in graph.boxes
        if not is_wiring(box) and box_identity(box).block in blocks
        for ob in box.cod.inside
        if ob.identity in given
    }


def _pairing(occurrences, joins, direction, selection):
    """The pairing of the joins in `direction`: the first occurrence refused,
    or each occurrence's builders graph with the answer of `_route_pairs`."""
    # `_trellis_graph` and `unpaired_joins` both pair here, so that the two
    # agree on every refusal
    hypergraphs = {}
    for occurrence in occurrences:
        key = (_version_key(occurrence.stage), direction)
        try:
            hypergraphs[occurrence.address] = _cached(
                _HYPERGRAPH_CACHE,
                key,
                lambda: graph_of(occurrence.stage, "builders", direction, grain="primitive"),
            )
        except NotConstructed as refusal:
            return (occurrence.address, refusal), None, None, None
    supplied, undetermined = _route_pairs(joins, hypergraphs, direction, selection)
    return None, hypergraphs, supplied, undetermined


def _route_pairs(joins, hypergraphs, direction, selection):
    """The wires the joins carry in `direction`, as the routes of `selection`
    establish them, and the joins that leave a wire undetermined."""
    backward, roles = direction == "backward", JOINED_ROLES[direction]
    routes = _routes_of_joins(selection)
    supplied, undetermined = {}, []
    for join in joins:
        route = routes[(join.source, join.field, join.target, join.arrival)]
        unpaired = []
        if backward:
            reader, writer = join.source, join.target
            carried = _carried(
                hypergraphs[reader].dom.inside, "cntn", join.field, roles, _required(route)
            )
            by_name = {str(sort.identity): sort for sort in carried}
            for component in route.components:
                sort = by_name.get(component.required)
                if sort is None:
                    continue
                if component.supplied is None:
                    unpaired.append(sort)
                    continue
                feeds = supplied.setdefault((reader, component.required), {})
                feeds.setdefault((writer, component.supplied), []).append(
                    _Supply(join.label, component.rule, component.status, route)
                )
                # a value at the continuation perch has one source, so a wire
                # that two routes supply is unpaired
                if len(feeds) > 1:
                    unpaired.append(sort)
        else:
            reader, writer = join.target, join.source
            for sort in _carried(
                hypergraphs[reader].dom.inside,
                _entry_perch_of(hypergraphs[reader]),
                join.arrival,
                roles,
            ):
                if route.law is None:
                    unpaired.append(sort)
                    continue
                feeds = supplied.setdefault((reader, str(sort.identity)), {})
                feeds.setdefault((writer, route.law), []).append(
                    _Supply(join.label, LAW_RULE, route.compatibility, route)
                )
        if unpaired:
            undetermined.append((join, unpaired))
    return supplied, undetermined


# One join's supply of a wire: the join's label, the rule by which the wire
# read was paired with the wire written (`PAIRING_RULES`, or `LAW_RULE` for
# a measure), the status of the route's component or law, and the route of
# the selection that holds the join, whose record the edge carries
# (`_route_record`).
_Supply = namedtuple("_Supply", "label rule status route")


def _route_record(route):
    """The record of `route` that each edge it establishes carries under
    `ROUTE_KEY`, every value read from the native `Route`."""
    # lists stand for the route's tuples, so that the record is the same in
    # memory and in the JSON document
    return {
        "branch": route.branch,
        "source": f"periods[{route.source[0]}]/{route.source[1]}",
        "destination": f"periods[{route.destination[0]}]/{route.destination[1]}",
        "source_fields": list(route.source_fields),
        "destination_fields": list(route.destination_fields),
        "pairs": [
            {
                "source_field": pair.writing.field,
                "destination_field": pair.reading.field,
                "origin": pair.origin,
                "address": pair.address,
            }
            for pair in route.pairs
        ],
        "status": route.status,
        "law": route.law,
    }


def _entry_perch_of(forward_graph):
    """The entry perch of the stage of `forward_graph`: `dcsn` where its domain
    holds a wire at the decision perch and none at arrival, else `arvl`."""
    perches = {sort.identity.perch for sort in forward_graph.dom.inside}
    return "dcsn" if "dcsn" in perches and "arvl" not in perches else "arvl"


def _carried(wires, perch, field, roles, named=()):
    """The wires among `wires` at `perch`, of a role in `roles`, whose
    coordinates hold `field`, and the constants among them `named` names."""
    # the fields that a branch's wires are on choose the branch; a constant
    # has no coordinates, so no field of a join chooses it
    return [
        sort
        for sort in wires
        if sort.identity.perch == perch
        and sort.role in roles
        and (
            any(point.perch == perch and point.field == field for point in sort.coordinates)
            or (not sort.coordinates and str(sort.identity) in named)
        )
    ]


def _routes_of_joins(selection):
    """The route of each join of a selection, by the join's two occurrences
    and its two fields: the route whose pairs hold the join."""
    return {
        (
            f"periods[{pair.writing.h}]/{pair.writing.key}",
            pair.writing.field,
            f"periods[{pair.reading.h}]/{pair.reading.key}",
            pair.reading.field,
        ): route
        for route in selection.routes
        for pair in route.pairs
    }


def _required(route):
    """The names of the wires that a route's backward components require
    at the continuation perch of its source."""
    return frozenset(component.required for component in route.components)


def _supplied_names(route):
    """The names of the wires that a route's backward components take
    from the entry perch of its destination."""
    return frozenset(
        component.supplied for component in route.components if component.supplied is not None
    )


def _unpaired_label(direction, undetermined):
    """The label of the node that states the refusal of a trellis graph whose
    joins leave wires unpaired, by the direction and the roles of the wires."""
    roles = dict.fromkeys(sort.role for _, unpaired in undetermined for sort in unpaired)
    words = " and ".join(
        "auxiliary variables" if role == AUXILIARY else f"{role}s" for role in roles
    )
    return f"{direction} trellis graph refused (unpaired {words})"


def _written_name(sort):
    """The name of a wire as the stage file writes it, `dV_f_wk[>]`: the name
    of the field it carries followed by the mark of its perch."""
    return spelled_name(function_wire_name(sort.identity), sort.identity.perch)


class UnpairedWire(namedtuple("UnpairedWire", "occurrence name file line")):
    """One wire a join leaves unpaired: `occurrence`, the address of the
    occurrence that reads it, `periods[1]/retire_choice`; `name`, as the
    stage file writes it, `dV_f_wk[>]`; `file`, the stage file's origin as
    the occurrence's provenance records it; and `line`, the line of the
    header that first lists the field the wire carries (`_listing_lines`),
    None where no header at a position lists it."""

    __slots__ = ()


class UnpairedJoin(namedtuple("UnpairedJoin", "label source target connector wires")):
    """One join that leaves a wire unpaired, the row `join n` of a refusing
    node as a record: `label`, the drawing's text, `inter_connectors[0]
    y_f_wk → y_f_w`; `source` and `target`, the addresses of the occurrences
    it leaves and reaches; `connector`, the address in the trellis of the
    mapping that makes it, `inter_connectors[0]` or
    `periods[0].connectors[0]`, the empty text for an inferred pair;
    and `wires`, each `UnpairedWire` it leaves."""

    __slots__ = ()


def unpaired_joins(trellis, direction="backward", *, periods=None, stages=None, selection=None):
    """The joins of a trellis view that leave a wire unpaired in its graph of
    `direction`, as `UnpairedJoin` records in the order of the refusing
    node's rows `join n` (`_unpaired_attributes`), the view restricted by
    `periods` and `stages` as `to_model_explorer` restricts it and its joins
    paired as its graph pairs them (`_pairing`); none where the graph is
    drawn, or refused for another reason, an occurrence's graph the
    construction refused or a marginal value whose name declares two
    pairings. The trellis's connections are selected once for the answer
    (`connections.trellis_selection`), or reused from `selection` when the
    caller holds the result for this exact trellis version."""
    trellis = at_latest_levels(trellis)
    if selection is None:
        selection = trellis_selection(trellis)
    occurrences, joins, _ = _selection(trellis, periods, stages, selection)
    refused, _, _, undetermined = _pairing(occurrences, joins, direction, selection)
    if refused is not None:
        return ()
    held = {occurrence.address: occurrence.stage for occurrence in occurrences}
    listed, found = {}, []
    for join, unpaired in undetermined:
        # the occurrence that reads the wires: backward the one the join leaves
        reader = join.source if direction == "backward" else join.target
        if reader not in listed:
            listed[reader] = _listing_lines(held[reader])
        wires = tuple(
            UnpairedWire(
                reader,
                _written_name(sort),
                held[reader].provenance.get("origin"),
                getattr(listed[reader].get(function_field(sort.identity)), "number", None),
            )
            for sort in unpaired
        )
        found.append(UnpairedJoin(join.label, join.source, join.target, join.connector, wires))
    return tuple(found)


def _unpaired_attributes(direction, undetermined):
    """The attributes of the node that states why a trellis graph is refused:
    the sentence `refusal`, and a row `join` for each of `undetermined`."""
    count = f"{len(undetermined)} join" + ("s" if len(undetermined) > 1 else "")
    shown = {
        "refusal": (
            f"the {direction} graph of the trellis is not drawn: at {count} a wire one "
            "occurrence reads is paired with no wire the other occurrence writes, or with "
            "two; the selection of the connections pairs the marginal values a source's "
            "branch requires with those the destination supplies first by the coordinates "
            "their names declare, read under the route's coordinate map, then one wire of a "
            "role on each side, then equal names where the route's permutation is the "
            "identity, and a marginal value named `d_<coordinate><value>` declares its "
            "coordinate; a measure is supplied by "
            "the joint law the source's branch writes on the route's state tuple, and "
            "separate marginals supply none"
        )
    }
    shown.update(
        _numbered(
            "join",
            [
                f"{join.label} from {join.source} to {join.target} leaves "
                + ", ".join(_written_name(sort) for sort in unpaired)
                + " unpaired"
                for join, unpaired in undetermined
            ],
        )
    )
    return shown


# --- the view read back: its layers, the place of a node, its wire counts ---


def _document(collection):
    """The view `collection` as the JSON document its graph file holds: a
    `GraphCollection` through `dataclasses.asdict`, a mapping as given."""
    return collection if isinstance(collection, Mapping) else dataclasses.asdict(collection)


def _graph_nodes(document, graph):
    """The nodes of the graph `graph` of a view's document; a name that is no
    graph of the view is refused."""
    graphs = {entry["id"]: entry["nodes"] for entry in document["graphs"]}
    if graph not in graphs:
        raise ValueError(
            f"The view holds the graphs {' and '.join(graphs)}, and none named {graph!r}."
        )
    return graphs[graph]


def layers_to_open(collection, graph, depth):
    """The namespaces of the layers a page opens on the graph `graph` of the
    view `collection`, a `GraphCollection` or the document of its graph file:
    of each node, the first `depth` parts of its namespace joined by "/",
    each once, in the order of the nodes, so that depth 1 names a stage's
    builders and depth 2 a trellis's stage occurrences. A node whose
    namespace has fewer parts adds none, the two boundary nodes among them."""
    parts = [
        node.get("namespace", "").split("/") for node in _graph_nodes(_document(collection), graph)
    ]
    return tuple(
        dict.fromkeys(
            "/".join(split[:depth]) for split in parts if len(split) >= depth and split[0]
        )
    )


class NodePlace(NamedTuple):
    """Where a node of a view stands: `occurrence`, the stage occurrence of a
    trellis view, `periods[0]/cons`, the period alone for a period's layer,
    and the empty text in a stage view; and `block`, the block of the stage
    file the node was born in, the empty text for a boundary node, a
    refusing node and a field."""

    occurrence: str
    block: str


def node_place(collection, graph, node_id):
    """The `NodePlace` of the node `node_id` of the graph `graph` of the view
    `collection`, or of the layer whose id it is, `policy___group___`
    (`LAYER_ID_ENDING`), read from the namespace the view holds and from no
    spelling of an identity: a trellis namespace opens with the period and
    the stage key, `periods[0]/cons/policy`, and a stage namespace with the
    block, `cntn_to_dcsn/risk_ce`. In an initial diagram, whose fields are
    the nodes, a block's node is its own block and a field's node has none.
    A graph the view does not hold is refused with a ValueError, a node it
    does not hold with a KeyError."""
    nodes = _graph_nodes(_document(collection), graph)
    if node_id.endswith(LAYER_ID_ENDING):
        namespace, node = node_id[: -len(LAYER_ID_ENDING)], None
    else:
        node = next((entry for entry in nodes if entry["id"] == node_id), None)
        if node is None:
            raise KeyError(f"the graph {graph!r} holds no node {node_id!r}")
        namespace = node.get("namespace", "")
    segments = namespace.split("/") if namespace else []
    occurrence = ""
    if segments and segments[0].startswith("periods["):
        occurrence, segments = "/".join(segments[:2]), segments[2:]
    if graph in INITIAL_IDS.values():
        # the layers of an initial diagram are the perches and its nodes the
        # fields and the blocks: a block's node is its own block, nothing
        # else has one; in a trellis's initial diagram
        # the occurrence is the address the namespace opens with, and a
        # block's id stands under it, `periods[0]/bequest/cntn_to_dcsn`
        kind = (
            ""
            if node is None
            else next(
                (pair["value"] for pair in node.get("attrs") or [] if pair["key"] == "kind"), ""
            )
        )
        block = node_id[len(occurrence) + 1 :] if occurrence else node_id
        return NodePlace(occurrence, block if kind == "block" else "")
    return NodePlace(occurrence, segments[0] if segments else "")


def wire_counts(collection):
    """The wires of each builders graph of the view `collection`, `backward`
    and `forward`, as distinct wire identities: the distinct ports the
    graph's edges leave from, so that a wire two boxes read counts once, 20
    for `cons.bl` over the two graphs; a refused graph counts none. The two
    initial diagrams, whose nodes are fields and blocks, are not counted."""
    return {
        graph["id"]: len(
            {
                edge["sourceNodeOutputId"]
                for node in graph["nodes"]
                for edge in node.get("incomingEdges") or []
            }
        )
        for graph in _document(collection)["graphs"]
        if graph["id"] in DIRECTIONS
    }


# --- the files and the browser window ---


def write_model_explorer(stage_or_trellis, folder):
    """The view of `stage_or_trellis`, what `to_model_explorer` answers,
    written to two JSON files in `folder`, which is made where it does not
    exist; answers their paths in this order: `<stem>.graph.json`, the
    collection, and `<stem>.edge-overlays.json`, the three perch overlays
    (`perch_overlays`) as one `EdgeOverlaysData` named `perches`. The stem
    is the collection's label with each space written as a hyphen, `cons`,
    `cons-methodized` or `trellis`. Each file holds what the viewer loads:
    the collection is read by the viewer's JSON adapter as a model file, and
    the overlays by the viewer's edge-overlay panel from a file. Each file
    holds ASCII alone, every other character, a mathematical letter among
    them, written as the JSON escape of its code point, since the viewer's
    server reads a file in the system's default encoding, which on some
    machines is not UTF-8. The collection is built once, and the overlays
    are read from it."""
    return _write_view(to_model_explorer(stage_or_trellis), folder)


def _write_view(collection, folder):
    """The two files of the view `collection`, written into `folder` as
    `write_model_explorer` describes; answers their paths."""
    overlays = graph_builder.EdgeOverlaysData(
        name="perches", overlays=_collected_overlays(graph_builder, collection)
    )
    documents = (dataclasses.asdict(collection), dataclasses.asdict(overlays))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = collection.label.replace(" ", "-")
    paths = tuple(folder / f"{stem}{ending}" for ending in FILE_ENDINGS)
    for path, document in zip(paths, documents, strict=True):
        # ASCII alone, each other character as its escape, which the viewer's
        # server reads alike under any code page
        text = json.dumps(document, ensure_ascii=True, indent=1)
        path.write_text(text + "\n", encoding="ascii")
    return paths


def explore(stage_or_trellis, *, folder=None, open_browser=True, port=VIEWER_PORT):
    """Write the view of `stage_or_trellis` to its two files
    (`write_model_explorer`) and open it in the default browser; answers the
    paths of the files and the address of the view, `(paths, url)`. The
    files are written into `folder`, by default `model-explorer/` beside the
    file the stage was elaborated from (`_default_folder`). Where
    `open_browser` is true, the address is the page `serve` answers on the
    viewer's server at `port`, with the top-level layers of the graph
    `backward` opened, a stage's builders or a trellis's periods, and a
    trellis located on the period `LOCATED_PERIOD`, the first after the
    terminal period, where the graph holds it, rather than fitted to the
    row of all its periods; two sentences are printed, the address, `The
    view is at <address>.`, and how to see the mathematical labels
    (`SVG_TEXT_SENTENCE`), and the browser is opened at the address from a
    daemon thread, so that a browser run in the console of a machine without
    a display cannot hold the call. Where `open_browser` is false, nothing is
    served and the address is None. Where `serve` starts a server, it waits
    for the server to answer, for `SERVER_WAIT_SECONDS` and at most one
    second more, and the call returns as soon as `serve` answers."""
    stage_or_trellis = at_latest_levels(stage_or_trellis)
    target = _default_folder(stage_or_trellis) if folder is None else folder
    collection = to_model_explorer(stage_or_trellis)
    paths = _write_view(collection, target)
    if not open_browser:
        return paths, None
    opened = next(graph for graph in collection.graphs if graph.id == OPENED_GRAPH)
    layers = dict.fromkeys(node.namespace.split("/")[0] for node in opened.nodes if node.namespace)
    located = LOCATED_PERIOD if isinstance(stage_or_trellis, Mapping) else None
    url = serve(
        paths[0],
        port=port,
        graph_id=opened.id,
        layers=tuple(layers),
        located=located if located in layers else None,
    )
    print(f"The view is at {url}.")
    print(SVG_TEXT_SENTENCE)
    threading.Thread(
        target=webbrowser.open, args=(url,), name="Model Explorer browser", daemon=True
    ).start()
    return paths, url


def _default_folder(stage_or_trellis):
    """The default folder of a view: `model-explorer/` beside the stage's file
    where one exists, and otherwise in the working directory."""
    source = source_file(stage_or_trellis) if hasattr(stage_or_trellis, "provenance") else None
    if source and Path(source).is_file():
        return Path(source).parent / "model-explorer"
    return Path("model-explorer")


def serve(graph_path, *, port=VIEWER_PORT, graph_id=None, layers=(), located=None):
    """The address of a page on the viewer's server at `port` of this machine
    that shows the graph `graph_id` of the graph file `graph_path`, where
    None is given the graph `OPENED_GRAPH`, the backward builders graph,
    where the file holds it and the file's first graph otherwise, with the
    layers whose namespaces `layers` names opened, `("policy",)` or
    `("periods[0]",)`, and located on the layer whose namespace `located`
    names, `"periods[1]"`, which the page selects and fits to its window;
    fitted to the whole graph where `located` is None.

    The port is asked first whether the viewer's server answers there
    (`_viewer_answers`), whichever process started it; where it does, no
    server is started, since the page names the graph file by its path and
    the server reads it. Where nothing listens at the port, the
    viewer's `visualize_from_config` runs in a daemon thread, which ends with
    the process and opens no browser itself; the call waits until the server
    answers, for `SERVER_WAIT_SECONDS` and at most one second more, the time
    limit of the request in progress when the wait ends
    (`_wait_until_answered`), and returns either way, printing one sentence
    that names the port where the server has not answered, since a slow
    start may still succeed. A port at which another program answers is
    refused.

    The address is the viewer's own, the page followed by the configuration
    as the query parameter `data`, which names the graph file
    (`ModelExplorerConfig.to_url_param_value`), with the state of the page
    added under `uiState`: the graph shown and the label of its collection,
    read from the graph file, the layer `located` selected, each layer by its
    namespace followed by `LAYER_ID_ENDING`, the viewer's id of a layer, and
    the layers opened. The page fits its window to a node selected in this
    state, and to the whole graph where none is."""
    apis, viewer_config = _viewer_server()
    config = viewer_config.ModelExplorerConfig()
    config.add_model_from_path(str(graph_path))
    collection = json.loads(Path(graph_path).read_text(encoding="utf-8"))
    # the host `VIEWER_HOST` is written out, since a colon between two
    # replacement fields is the form of an identity's spelling, which no
    # module but `native/identity.py` assembles
    page = f"http://localhost:{port}/"
    if not _viewer_answers(port):
        threading.Thread(
            target=apis.visualize_from_config,
            kwargs={
                "config": config,
                "host": VIEWER_HOST,
                "port": port,
                "no_open_in_browser": True,
            },
            name=f"Model Explorer server on port {port}",
            daemon=True,
        ).start()
        if not _wait_until_answered(page):
            print(
                f"The viewer's server on port {port} has not answered within "
                f"{SERVER_WAIT_SECONDS} seconds; if the page does not load, reload it once the "
                "server has started."
            )
    data = json.loads(unquote(config.to_url_param_value()))
    ids = [graph["id"] for graph in collection["graphs"]]
    if graph_id is None:
        # the backward builders graph where the file holds it, as a stage
        # file and a trellis file do; otherwise the file's first graph
        graph_id = OPENED_GRAPH if OPENED_GRAPH in ids else ids[0]
    data["uiState"] = {
        "paneStates": [
            {
                "deepestExpandedGroupNodeIds": [f"{layer}{LAYER_ID_ENDING}" for layer in layers],
                "selectedNodeId": "" if located is None else f"{located}{LAYER_ID_ENDING}",
                "selectedGraphId": graph_id,
                "selectedCollectionLabel": collection["label"],
                "widthFraction": 1,
                "flattenLayers": False,
            }
        ]
    }
    return f"{page}?data={quote(json.dumps(data))}"


def _viewer_answers(port):
    """Whether the viewer's server answers at `port`: true where `check_health`
    answers `VIEWER_HEALTH`, false where nothing listens, else refused."""
    if not _port_in_use(port):
        return False
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://localhost:{port}/check_health", timeout=1) as answer:
            if answer.read().decode("utf-8", "replace") == VIEWER_HEALTH:
                return True
    except (OSError, http.client.HTTPException):
        # an error or no answer at all is not the viewer's answer
        pass
    # the viewer's server cannot start at a port another program holds, and,
    # given its default port, would take the next free port without saying so
    raise ValueError(
        f"a program other than the viewer's server listens at the port {port}; give the "
        f"view another port with port=, such as port={port + 1}"
    )


def _port_in_use(port):
    """Whether a server listens at `port` on the viewer's host, which the
    viewer's server checks in the same way before it starts."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        return probe.connect_ex((VIEWER_HOST, port)) == 0


def _wait_until_answered(page):
    """Whether the server at the address `page` answered, asked again every
    tenth of a second until `SERVER_WAIT_SECONDS` have passed."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + SERVER_WAIT_SECONDS
    while time.monotonic() < deadline:
        try:
            with opener.open(page, timeout=1):
                return True
        except urllib.error.HTTPError as answer:
            # a status of error is an answer
            answer.close()
            return True
        except OSError:
            time.sleep(0.1)
    return False
