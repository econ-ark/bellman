"""The graphs of a stage and their grains.

One stored graph is read by its level, `initial` or `builders`, and its
direction, `backward` or `forward`; a finer grain is derived from the
construction table by the wire table and kept for the version. The kind of a
box, the builder that holds it, the primitive operators of a direction and
the reading of a row beyond its kind are read here, since each is a question
about a graph; what one box says of itself is `boxes`, and what the stage
says is `stage_answers`.
"""

from __future__ import annotations

import dataclasses
from typing import NamedTuple

from discopy.frobenius import Bubble

from bellman.fold.block_lines import require_stage
from bellman.fold.stage_fold import fold_stage
from bellman.fold.stage_names import StageNames
from bellman.fold.wire_terms import term_nodes
from bellman.graphs.builders_graphs import builders_graph_by_grain
from bellman.graphs.initial_diagrams import GRAINS, initial_diagram_grains
from bellman.graphs.wire_sorts import WireTable
from bellman.native.hypergraphs import freeze_native
from bellman.native.identity import box_identity
from bellman.native.records import Refusal
from bellman.native.versions import StageVersion, kept_answer, stored
from bellman.refusals import NotConstructed
from bellman.stage.term_operations import relation_of
from bellman.syntax import terms as T

# --- the graphs of a stage and their grains ---

LEVELS = ("initial", "builders")
DIRECTIONS = ("backward", "forward")


# the documented spelling of the grain at which sub-builders are closed, and
# its code token
GRAIN_SPELLINGS = {"sub-builder": "node"}


def graph_of(stage, level, direction, grain="builder"):
    """One graph of the stage at a grain. `level` is `initial`
    or `builders`, `direction` `backward` or `forward`, `grain` one of
    `builder`, `primitive`, `sub-builder` (the code token `node`, the two
    being one value), `combined` and `factored`. At the builder grain the
    answer is the stored graph itself; a finer grain opens the bubbles — of a
    builders graph by the fold of the definitions table, a sub-builder's
    adjacent pointwise segments merging when it is opened, of an initial
    diagram by the stored statement graphs — and the combined grain keeps the
    boxes an output depends on. Memoized on the stage. A graph the
    construction refused raises its `Refusal` as `NotConstructed`."""
    require_stage(stage)
    level, direction = stored_graph_name(level, direction)
    grain = grain_token(grain)

    def compute():
        held = _stored_graph(stage, level, direction)
        if isinstance(held, Refusal):
            raise NotConstructed(held.reason, **held.diagnostic)
        if grain == "builder":
            return held
        derived = (
            builders_graph_by_grain(wire_table(stage), direction, grains=(grain,))[grain]
            if level == "builders"
            else initial_diagram_grains(
                wire_table(stage), direction, grains=(grain,), systems=jointly_solved(stage)
            )[grain]
        )
        return freeze_native(derived)

    return kept_answer(stage, ("graph", level, direction, grain), compute)


def jointly_solved(stage):
    """The lines that one row of the construction table solves jointly, by the
    identity of that row: the addresses of each relation that a row holds
    with several statements, as the builders graph holds them in one box."""
    return {
        row.identity: tuple(row.statements)
        for row in construction_table(stage).primitive_rows
        if is_relation(row) and len(row.statements) > 1
    }


def stored_graph_name(level, direction):
    """One stored graph named: the level `initial`, the initial diagrams, or
    `builders`, the builders graphs, and the direction `backward` or
    `forward`."""
    if level not in LEVELS:
        raise ValueError(f"level must be 'initial' or 'builders'; got {level!r}")
    if direction not in DIRECTIONS:
        raise ValueError(
            f"the {level} graphs require direction='forward' or 'backward'; got {direction!r}"
        )
    return level, direction


def grain_token(grain):
    """The code token of a grain: `sub-builder`, the documented spelling of
    the grain at which sub-builders are closed, is the
    token `node`; the two are one value."""
    grain = GRAIN_SPELLINGS.get(grain, grain)
    if grain not in GRAINS:
        raise ValueError(
            f"grain must be one of {GRAINS!r}; 'sub-builder' is the spelling of 'node'"
        )
    return grain


def wire_table(stage):
    """The wire table of the stage from its construction table, made once per
    stage."""
    return kept_answer(stage, "wire_table", lambda: WireTable(stage, construction_table(stage)))


def construction_table(stage):
    """The construction table of the stage, the rows its blocks fold to
    (`stage_fold.fold_stage`), folded once per stage."""
    return kept_answer(stage, "table", lambda: fold_stage(stage))


def graph_refusal(stage, level, direction):
    """The `Refusal` held in the place of one graph of the stage, or None where
    the graph was constructed. `level` and `direction` name the graph as
    `graph_of` names it. This is the question a printed sheet asks before it
    reads a graph: a sheet states a refusal it finds, and reads the held
    record to find it rather than calling `graph_of` and catching what it
    raises. The held record is a `Refusal`."""
    require_stage(stage)
    level, direction = stored_graph_name(level, direction)
    held = _stored_graph(stage, level, direction)
    return held if isinstance(held, Refusal) else None


def stored_graph(stage, level, direction):
    """The stored graph of one level and direction, read from the version's
    own record and kept nowhere, or None where the construction refused it.
    A place is looked for in the stored graphs before any grain is derived, so
    that asking one box where it stands derives no graph of another
    direction."""
    held = _stored_graph(stage, level, direction)
    return None if isinstance(held, Refusal) else held


def _stored_graph(stage, level, direction):
    """What the version holds in the place of one graph: the graph, or the
    `Refusal` the construction left there."""
    return getattr(stored(stage, "_builders" if level == "builders" else "initial"), direction)


# --- the boxes of a graph ---


def kind_of(box):
    """The kind segment of a box's identity or, for a wiring box, of the
    first wire's identity. A primitive operator therefore gives
    `Pullback`, `Aggregation`, `Expectation`, `Evaluation`, `Argmax`,
    `ShockDraw`, `PolicyInsertion` or `Pushforward`; None for a
    builder, a sub-builder or a statement box; a wiring box may give a
    qualifier such as `arvl` or `function`."""
    identity = getattr(box, "identity", None)
    if identity is None:
        # a box of the wiring — a spider, a swap, a cup, a cap — which DisCoPy
        # names after the wires it joins and not after an identity; its kind
        # is the second segment of its first wire's identity
        wires = tuple(box.dom.inside) + tuple(box.cod.inside)
        return wires[0].identity.second_segment if wires else None
    return None if identity.kind in ("block", "line") else identity.kind


def block_id_of(box):
    """The block a box belongs to: the block its identity is rooted at, and for
    a box born of a line the block of the line's address."""
    return box_identity(box).block


def operators_of(stage, direction=None):
    """The primitive operator boxes of the builders graphs in dependency order:
    with no direction those of the backward
    graph and then of the forward graph, a graph the construction refused being
    skipped; with `'backward'` or `'forward'` those of that one graph, whose
    refusal is raised. Any other argument is refused. A box's kind is
    `kind_of(box)`, its builder `block_id_of(box)`, its wires `box.dom` and
    `box.cod`, its references `box.data`."""
    require_stage(stage)
    if direction is not None and direction not in DIRECTIONS:
        raise ValueError(
            f"operators_of reads no direction, 'backward' or 'forward'; got {direction!r}; the "
            "boxes of one builder are those whose block_id_of(box) names it"
        )
    boxes = []
    for selected in DIRECTIONS if direction is None else (direction,):
        try:
            graph = graph_of(stage, "builders", selected, "primitive")
        except NotConstructed:
            if direction is not None:
                raise
            continue
        boxes.extend(box for box in graph.boxes if is_primitive_operator(box))
    return tuple(boxes)


def is_primitive_operator(box):
    """Whether a box is a primitive operator: a box, not a bubble, whose data
    are references and whose name carries an operator kind."""
    return (
        not isinstance(box, Bubble)
        and isinstance(getattr(box, "data", None), tuple)
        and kind_of(box) is not None
    )


# --- the reading of a row beyond its kind ---


def is_relation(row):
    """Whether a row's output is its own unknown: the row states a relation
    its output satisfies, and does not map its inputs to its output. Such a
    row carries the unknowns its relation is solved for, `row.unknowns`: an
    inequality or a complementarity on a candidate, `c[>] <= 𝑑𝑢𝑖𝑛𝑣(dV[>])
    ⟂ a >= 0`; a line holding its output on both sides, `𝑑𝑢(c) = dV[>]`; a
    joint solve; the identification of the policy with its candidate,
    `c = c[>]`. A row of an explicit line carries none. An `Argmax` row
    carries its controls and is no relation: it is read by its own
    definition, and every query that reads a row by its kind tests the kind
    `Argmax` first, then this predicate, then the other kinds."""
    return bool(row.unknowns) and row.kind != "Argmax"


def explicit_side(stage, row):
    """The explicit function a relation holds, as the side of its line that
    stands against the output's name alone: `𝑑𝑢𝑖𝑛𝑣(dV[>])` of
    `c[>] <= 𝑑𝑢𝑖𝑛𝑣(dV[>]) ⟂ a >= 0`, with or without the clause. The row
    is a relation (`is_relation`) of kind `Aggregation`, which reads its
    inputs at the point of its own output, with one output, one authored
    line and one map, the map being that side folded; one side of the line
    is the output's name alone and the other is closed: it names no unknown
    of the row and holds no `solve` and no `argmax`. None where no side is
    explicit: the identification, a `Pullback`, reads the policy at the
    grid point and not at its own point; a joint solve names its unknowns
    under `solve`; a line holding its output on both sides, `𝑑𝑢(c) =
    dV[>]`, has no closed side. The relation itself, its clause included,
    is the row's rule; this function is the part of it an operator computes,
    the function `func` of its kernel (`kernels.kernel_of`)."""
    if (
        not is_relation(row)
        or row.kind != "Aggregation"
        or len(row.outputs) != 1
        or len(row.maps) != 1
        or len(row.statements) != 1
        or row.statements[0] not in stored(stage, "definitions")
    ):
        return None
    line = stored(stage, "definitions")[row.statements[0]]
    if not line.equations:
        return None
    relation = relation_of(line.equations[0])
    if not isinstance(relation, (T.Equation, T.Inequality)):
        return None
    ctx = StageNames(stage)
    unknowns = set(row.unknowns)

    def alone(side):
        return isinstance(side, T.Sym) and set(ctx.mentioned(side, row.builder)) == unknowns

    def closed(side):
        return not (set(ctx.mentioned(side, row.builder)) & unknowns) and not any(
            isinstance(node, T.Operator) and node.head in ("solve", "argmax")
            for node in term_nodes(side)
        )

    for name, other in ((relation.lhs, relation.rhs), (relation.rhs, relation.lhs)):
        if alone(name) and closed(other):
            return other
    return None


def answers_function_set(stage, row):
    """Whether a row answers the set of the functions of its unknowns that
    its statement admits, and not one function: an `Argmax` row, whose
    answer is the set of the maximizers, and a relation with no explicit
    side (`explicit_side`), whose answer is the set of the solutions of its
    relation. A relation with an explicit side answers that function, and
    its relation holds on the function as its rule."""
    return row.kind == "Argmax" or (is_relation(row) and explicit_side(stage, row) is None)


def answering_row(stage, identity):
    """The row that answers a wire: the row that writes it, or, where that
    row is an `Evaluation`, which names what the operation before it made,
    the row that answers the wire the Evaluation reads; None where no row
    writes the wire. The fold makes of the identification line marked
    `!node`, `c = c[>] :: [id=cons_choice, !node]`, an Evaluation of the
    node whose output the builder's closing Evaluation reads; the row that
    answers both is the identification's `Pullback`. Where this row answers
    a set of functions (`answers_function_set`), its unknowns are the
    controls by which an Evaluation's rule names the policy
    (`defining_expressions.output_rules`) and which a card's wire lists
    (`denotations.wire_records`)."""
    rendering = wire_table(stage)
    row = rendering.produced.get(identity)
    while row is not None and row.kind == "Evaluation":
        identity = row.inputs[tuple(row.outputs).index(identity)]
        row = rendering.produced.get(identity)
    return row


@dataclasses.dataclass(frozen=True)
class GraphAtGrain:
    """One graph of a version at a grain: its level, `initial` or `builders`,
    its direction, `backward` or `forward`, and the grain it is read at. A
    bubble `bubble_at` derives carries the one it was derived at; a frozen
    record, which the copy of a version copies with the bubble."""

    level: str
    direction: str
    grain: str


def derived_graph_at_grain(stage, box):
    """The `GraphAtGrain` of a bubble `bubble_at` made, or None for
    anything else. A derived bubble stands in no stored graph, so
    `piece_and_place` refuses it; it carries the place it was derived at, which
    `bubble_at` writes on it, and nothing is searched for. A `WorkingStage`
    holds no derived bubble, only a `StageVersion` does."""
    if not isinstance(stage, StageVersion) or not hasattr(box, "arg"):
        return None
    return getattr(box, "_bellman_place", None)


# --- the order of the pieces of a composite ---


def chain_order(pieces):
    """The order in which the pieces of a composite are applied where they form
    a chain, and None where they do not (§3 rule 3): each piece's outputs are
    the next piece's inputs, the same wires in the same order, and no wire is
    copied. The query reads the graph's wires and never `list()` or a printed
    name. It stands beside the other queries and is reached through the verb
    alone."""
    if not pieces:
        return None
    reads = {box: tuple(sort.identity for sort in box.dom.inside) for box in pieces}
    writes = {box: tuple(sort.identity for sort in box.cod.inside) for box in pieces}
    taken = [identity for box in pieces for identity in reads[box]]
    if len(taken) != len(set(taken)):
        return None  # a wire two pieces read is copied
    written = {writes[box] for box in pieces}
    opening = [box for box in pieces if reads[box] not in written]
    if len(opening) != 1:
        return None
    by_input = {}
    for box in pieces:
        by_input.setdefault(reads[box], []).append(box)
    order = [opening[0]]
    while len(order) < len(pieces):
        following = by_input.get(writes[order[-1]], ())
        if len(following) != 1 or following[0] in order:
            return None
        order.append(following[0])
    return tuple(order)


class ApplicationOrder(NamedTuple):
    """The pieces of a composite in an order of application, and its kind:
    `application` where the wiring orders them, `listing` where the graph is
    not causal and the order of `list()` stands."""

    pieces: tuple
    kind: str


def pieces_in_dependency_order(pieces):
    """The pieces of a composite that form no chain, in an order of
    application: each piece after every piece that writes a wire it
    reads, ties broken by the order of `list()`, and that order alone where the
    graph is not causal. The dependency counts the wires alone, so a free name,
    which is no wire, orders no piece. The query reads the
    graph's wires and never `list()` alone or a printed name. It stands beside
    `chain_order` and is reached through the read `math`."""
    pieces = list(pieces)
    writes = {}
    for place, box in enumerate(pieces):
        for sort in box.cod.inside:
            writes.setdefault(sort.identity, set()).add(place)
    needs = [
        {
            other
            for sort in box.dom.inside
            for other in writes.get(sort.identity, ())
            if other != place
        }
        for place, box in enumerate(pieces)
    ]
    order, taken = [], set()
    while len(order) < len(pieces):
        ready = [
            place for place in range(len(pieces)) if place not in taken and needs[place] <= taken
        ]
        if not ready:
            return ApplicationOrder(tuple(pieces), "listing")
        order.append(ready[0])
        taken.add(ready[0])
    return ApplicationOrder(tuple(pieces[place] for place in order), "application")
