"""The pieces of a stage, each reached from the piece that contains it.

Each piece is a navigation object: a frozen record holding the version and the
object it addresses, and nothing else, made when it is asked for. Its verbs
forward to module functions, which are the implementation beneath the object
forms. `stage.builder["cntn_to_dcsn"]` selects a builder by the authored
block name. Its ordered pair of perches is read from the block's wires.
"""

from __future__ import annotations

import dataclasses
import keyword
import unicodedata
from collections.abc import Mapping
from types import MappingProxyType

from discopy.frobenius import Bubble

from bellman.display.drawing import drawing_title, to_drawing
from bellman.display.printed_records import (
    BuilderKernels,
    Listing,
    Methods,
    NamedListing,
)
from bellman.distributions.conditionals import conditioning_shocks
from bellman.fold.conditions import numerical_law
from bellman.fold.stage_fold import stage_blocks_of
from bellman.fold.wire_terms import (
    guarded_term_nodes,
    is_wire_symbol,
    symbol_occurrences,
    term_nodes,
)
from bellman.native.hypergraphs import BellmanHypergraph, Block
from bellman.native.labels import is_wiring
from bellman.native.predicates import And
from bellman.native.records import binding_call
from bellman.native.versions import _Handle, store, stored
from bellman.refusals import NotConstructed
from bellman.stage.boxes import (
    box_obligations,
    boxes_inside,
    bubble_at,
    bubble_listing,
    graph_listing,
    handlers,
    level_listing,
    lines_with_no_wire,
    methods_bound_within,
    methods_of_line,
    methods_within,
    piece_word,
    row_of,
    rows_of,
)
from bellman.stage.builder_pairs import (
    BACKWARD_PAIRS,
    DIRECTION_WORDS,
    FORWARD_PAIRS,
    arrow,
    builder_pairs,
)
from bellman.stage.defining_expressions import (
    drawn_laws,
    drawn_wire_names,
    state_choice_measure,
    wire_name,
)
from bellman.stage.denotations import (
    box_signature,
    denotation_of,
    denotation_of_block,
    denotation_of_builder,
    denotation_of_definition,
    denotation_of_graph,
    graph_signature,
)
from bellman.stage.grains import (
    DIRECTIONS,
    block_id_of,
    derived_graph_at_grain,
    graph_of,
    kind_of,
    wire_table,
)
from bellman.stage.grids import grid_records
from bellman.stage.input_requirements import supplied_constants
from bellman.stage.inventory import definitions_listing
from bellman.stage.kernel_records import derivative_kernel
from bellman.stage.kernels import (
    _NamedPiece,
    compile_guards,
    conditioning,
    derivative_kernels,
    derivative_piece,
    derivative_pieces,
    integrated_shocks,
    kernel_of,
)
from bellman.stage.objects import Shocks, at_perch, perch_listing, perch_measure
from bellman.stage.places import places_by_address
from bellman.stage.representations import declared_functions
from bellman.stage.results import supplied_matrix
from bellman.stage.stage_answers import (
    UNBOUND,
    _add_primitive_guard,
    obligations,
    parameter_rows,
    parameters_of,
    primitive_guards,
    setting_rows,
    settings_of,
    settings_readers,
)
from bellman.syntax import terms as T
from bellman.syntax.source import to_source
from bellman.syntax.vocabulary import ARRIVAL, CONTINUATION, DECISION, PERCH_WORD, SHCK

# --- the three stored attributes of a stage ---


class StoredAttribute:
    """One of the five attributes whose stored value is a record of this
    version: `definitions` and `initial`, whose read is a navigation object,
    and `_builders`, `bindings` and `provenance`, whose read
    is the record itself. The
    package reads that record with `stored(stage, "_builders")`, never through
    the attribute, and `stage.builder` is the public attribute that reads the
    builders.

    The record itself holds no reference to the stage: a field pointing back
    at it would be a cycle, which `hypergraphs.copy_native` refuses. The
    descriptor keeps the record under its own name in the object's dictionary
    and, for `definitions` and `initial`, builds the navigation object, which
    holds the version, when the attribute is read. So a version reached
    through a chain, `stage.bind(values).initial.backward`, is read as
    easily as one bound to a name, and nothing outside the object is
    consulted. Code inside the package that wants the record reads it with
    `stored(stage, name)`.
    """

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, stage, owner=None):
        if stage is None:
            # read on the class: the attribute has no default value
            raise AttributeError(self.name)
        return navigation_of(stage, self.name, stored(stage, self.name))

    def __set__(self, stage, value):
        store(stage, self.name, value)


def navigation_of(stage, attribute, record):
    """The navigation object for a stored attribute: the definitions table or
    the initial diagrams; the builders record is stored under `_builders` and
    is read inside the package by `stored(stage, "_builders")`, the public
    attribute that reads it being `stage.builder` (`BuilderPairs`)."""
    if attribute == "definitions":
        return Definitions(stage, record)
    if attribute == "initial":
        return Initial(stage, record)
    return record


@dataclasses.dataclass(frozen=True, eq=False)
class Definitions(Mapping):
    """The version's read-only definitions table, from each identity to the
    handle of its record, in file order. `stage.definitions[identity].math`
    answers a declaration's or an authored line's card, and `list()` groups
    the identities by kind. `version` is the stage whose definitions are
    read. Two tables compare by the records they hold, and a table is not
    hashable.

    See `docs/Bellman-Sym/API/stage/08-definitions.md` §1."""

    version: object
    _table: Mapping

    @property
    def table(self):
        raise AttributeError(
            "the stored table is read inside the package with "
            "versions.stored(stage, 'definitions'); this object answers the handle of a "
            "record by its identity, whose math is the card, and list()"
        )

    def __repr__(self):
        return f"Definitions({self.version.name!r}, {len(self._table)} records)"

    def __eq__(self, other):
        if isinstance(other, Definitions):
            return dict(self._table) == dict(other._table)
        return NotImplemented

    def __getitem__(self, identity):
        """The handle of the record `identity`: its card is `math`, and the
        stored `Definition` is `record`.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""
        return DefinitionHandle(self.version, self._table[identity])

    def __iter__(self):
        return iter(self._table)

    def __len__(self):
        return len(self._table)

    def list(self):
        """The identities grouped by definition kind, in table order, displayed
        with each declaration's map or relation and cited rule.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §1."""
        return definitions_listing(self.version, self._table)

    def denote(self, identity):
        """The card `self[identity].math` answers, which is the read to use.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""
        return self[identity].math


@dataclasses.dataclass(frozen=True, eq=False)
class DefinitionHandle(_Handle):
    """One record of the definitions table of a `version`,
    `stage.definitions[identity]`. `math` answers its card, `sympy` its
    supported equations in SymPy, `identity` and `kind` those of the record,
    and `record` the stored `Definition`.

    See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""

    version: object
    record: object

    def _addresses(self):
        return (self.record.identity,)

    def __repr__(self):
        return f"Definition({self.version.name!r}, {str(self.record.identity)!r})"

    def __str__(self):
        return str(self.math)

    @property
    def identity(self):
        """The identity of the record, its key in the definitions table.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""
        return self.record.identity

    @property
    def kind(self):
        """The definition kind of the record, such as `set` or `line`.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""
        return self.record.kind

    @property
    def sympy(self):
        """The supported equations of the record in declaration order, as
        SymPy expressions. A call of a function that the stage defines is an
        undefined function, also under the name of a function of the language.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""
        from bellman.typing.symbolic import expression

        own = frozenset(declared_functions(self.version))
        return tuple(expression(term, own) for term in self.record.equations)

    @property
    def math(self):
        """The definition's denotation: its positioned declaration, denoted
        objects and cited rules, descriptions, conditions and bindings. An
        authored line answers its statement, tags, control and methods.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""
        return denotation_of_definition(self.version, self.record)

    def denote(self):
        """The card `math` answers, which is the read to use.

        See `docs/Bellman-Sym/API/stage/08-definitions.md` §3."""
        return self.math


# --- the two graphs of a level ---


@dataclasses.dataclass(frozen=True, eq=False)
class Graphs(_Handle):
    """The collection of the two initial diagrams of a `version`, whose one
    subclass is `Initial`, the class of `stage.initial`: `list()` names their
    blocks and `methods` answers the bindings within both directions. The two
    builders graphs form no such collection; they are `stage.builder.bwd` and
    `stage.builder.fwd`.

    See `docs/Bellman-Sym/API/stage/02-initial.md` §1."""

    version: object
    _record: object

    # the attribute that answers the graph of each direction
    MEMBERS = {"backward": "backward", "forward": "forward"}

    @property
    def record(self):
        raise AttributeError(
            "the stored record is read inside the package with versions.stored(stage, name); "
            f"this object answers {', '.join(self.MEMBERS.values())}, list() and methods"
        )

    @property
    def level(self):
        """The level of the graphs this collection holds, `initial`.

        See `docs/Bellman-Sym/API/stage/02-initial.md` §1."""
        return "initial"

    def _addresses(self):
        return (id(self._record),)

    def __repr__(self):
        members = ", ".join(self.MEMBERS.values())
        return f"{type(self._record).__name__}({self.version.name!r}, {members})"

    def list(self):
        """The names of the blocks in the two directions, each with its kind
        and direction.

        See `docs/Bellman-Sym/API/stage/02-initial.md` §1."""
        return level_listing(self._record)

    @property
    def methods(self):
        """The read-only methods mapping for pieces within both directions,
        empty before methodization.

        See `docs/Bellman-Sym/API/stage/07-methods.md` §3."""
        bound = set()
        for direction in self._record.MEMBERS:
            bound |= set(GraphHandle(self.version, self.level, direction).methods)
        return BoundMethods(self.version, methods_bound_within(self.version, bound))


@dataclasses.dataclass(frozen=True, eq=False, repr=False)
class Initial(Graphs):
    """The two initial diagrams of a `version`, `stage.initial`: `backward`
    and `forward` answer the diagrams, and a block is read by its block id as
    a key of the diagram that holds it, `stage.initial.backward["policy"]`.

    See `docs/Bellman-Sym/API/stage/02-initial.md` §1."""

    @property
    def backward(self):
        """The backward initial diagram.

        See `docs/Bellman-Sym/API/stage/02-initial.md` §2."""
        return GraphHandle(self.version, "initial", "backward")

    @property
    def forward(self):
        """The forward initial diagram.

        See `docs/Bellman-Sym/API/stage/02-initial.md` §2."""
        return GraphHandle(self.version, "initial", "forward")


# --- a graph and the pieces inside it ---


@dataclasses.dataclass(frozen=True, eq=False)
class GraphHandle(_Handle):
    """One graph of a `version`, identified by `level`, `direction` and
    `grain`. `graph` answers its DisCoPy hypergraph. The builder grain keeps
    builders closed; `sub_builders` shows the authored decomposition and
    `primitives` opens it. A box of the graph is read by its whole name as a
    key.

    See `docs/Bellman-Sym/API/stage/03-build.md` §3."""

    version: object
    level: str
    direction: str
    grain: str = "builder"

    def _addresses(self):
        return (self.level, self.direction, self.grain)

    def __repr__(self):
        """The short form: the project's word for the graph, read from its
        level, with the stage and the direction, and the grain where it is not
        the builder grain, named by the attribute that
        reaches it, `BuildersGraph('cons', 'backward', sub_builders)`."""
        word = "BuildersGraph" if self.level == "builders" else "InitialDiagram"
        return f"{word}({self.version.name!r}, {self.direction!r}{_grain_named(self.grain)})"

    def __str__(self):
        return str(self.math)

    @property
    def graph(self):
        """The DisCoPy hypergraph at this level, direction and grain.
        A refused graph raises `NotConstructed`.

        See `docs/Bellman-Sym/API/stage/03-build.md` §5."""
        return graph_of(self.version, self.level, self.direction, self.grain)

    def list(self):
        """The graph's pieces in order of application, each under its whole
        name, with the kind column, what it produces and its number: a builder
        its position among the builders, a primitive its position among the
        primitives of its own builder.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return graph_listing(self.version, self.graph)

    @property
    def primitives(self):
        """The same graph with all sub-builders opened and compatible primitive
        operations merged.

        See `docs/Bellman-Sym/API/stage/03-build.md` §4."""
        return GraphHandle(
            version=self.version, level=self.level, direction=self.direction, grain="primitive"
        )

    @property
    def sub_builders(self):
        """The same graph at the authored decomposition, with each `!node`
        retained as a sub-builder.

        See `docs/Bellman-Sym/API/stage/03-build.md` §4."""
        return GraphHandle(
            version=self.version, level=self.level, direction=self.direction, grain="node"
        )

    def diagram(self):
        """The drawing of this graph, separately for each direction.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return _drawing(
            self.version,
            self.graph,
            drawing_title(self.version.name, self.level, self.direction, self.grain),
        )

    def signature(self):
        """The typed inputs and outputs of this graph.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return graph_signature(
            self.version, level=self.level, direction=self.direction, grain=self.grain
        )

    @property
    def math(self):
        """The graph's mathematical record. A builders graph answers its typed
        wires and composed builders; an initial diagram answers its authored
        relation and blocks. A refused graph answers its refusal card.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return denotation_of_graph(
            self.version, level=self.level, direction=self.direction, grain=self.grain
        )

    def denote(self):
        """The record `math` answers, which is the read to use.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return self.math

    def obligations(self):
        """Conditions owned by this graph's builders together with those of the
        whole stage, retaining their statuses and evidence.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return obligations(self.version, self.level, self.direction)

    @property
    def methods(self):
        """The bindings at pieces within this graph and the authored lines they
        represent, as a read-only mapping.

        See `docs/Bellman-Sym/API/stage/07-methods.md` §3."""
        return BoundMethods(
            self.version,
            methods_within(self.version, [box for box in self.graph.boxes if not is_wiring(box)]),
        )

    def handlers(self):
        """The handler entries within this graph.

        See `docs/Bellman-Sym/API/stage/03-build.md` §6."""
        return handlers(self.version, [box for box in self.graph.boxes if not is_wiring(box)])

    def __getitem__(self, key):
        """One box of this graph by its whole name,
        `stage.builder.bwd.primitives["cntn_to_dcsn:Aggregation"]`. At a
        grain that opens the bubbles this is the only route to a box the grain
        merges, which no builder then contains."""
        boxes = [box for box in self.graph.boxes if not is_wiring(box)]
        return _keyed(self.version, None, key, boxes, "this graph")


# the key of `stage.builder` that reads the policy builder
POLICY = "policy"

# the perch each edge leads to, read forward
NEXT_PERCH = {ARRIVAL: DECISION, DECISION: CONTINUATION}


def _no_perch(word):
    """The refusal text for a word that names none of the three perches."""
    return f"{word!r} is no perch; the perches are {', '.join(PERCH_WORD)}"


def _perch_pair(key):
    """The `(source, target)` a key of `stage.builder` names, each a perch
    word; `"policy"` is accepted as the policy builder's own key."""
    if isinstance(key, str) and key == POLICY:
        return POLICY
    if not (isinstance(key, tuple) and len(key) == 2):
        raise KeyError(f"a key of stage.builder is a block name or a pair of perches; got {key!r}")
    for word in key:
        if not isinstance(word, str) or word not in PERCH_WORD:
            raise KeyError(_no_perch(word))
    return key


def _direction_of(pair):
    """The direction whose builders join `pair`, or None for another pair."""
    if pair in FORWARD_PAIRS:
        return "forward"
    return "backward" if pair in BACKWARD_PAIRS else None


def _direction_word(stage, box):
    """`bwd` or `fwd`: the word of the direction the wire table gives the
    block that `box` denotes."""
    return DIRECTION_WORDS[wire_table(stage).direction[box.name]]


def _two_or_more(stage, boxes, what):
    """The refusal of a key that two or more builders answer, `boxes`, each
    named with the key that reads it by its block id."""
    count = "two" if len(boxes) == 2 else len(boxes)
    ids = " and ".join(
        f"stage.builder.{_direction_word(stage, box)}[{box.name!r}]" for box in boxes
    )
    return KeyError(
        f"stage {stage.name!r}: {count} builders {what}, "
        f"{' and '.join(box.name for box in boxes)}; read each by its block id, {ids}"
    )


@dataclasses.dataclass(frozen=True, eq=False)
class BuilderPairs(_Handle, Mapping):
    """The builders of a `version` by block name or ordered pair of perches.
    `stage.builder["cntn", "dcsn"]` is the backward builder
    from continuation to decision, `stage.builder["arvl", "dcsn"]` the
    forward builder from arrival to decision, and `stage.builder.policy` the
    policy builder, which the key `"policy"` also reads. `bwd` and `fwd`
    answer the two builders graphs. A pair no builder joins, or two or more
    builders join, is refused with the reason, and a pair of a direction the
    construction refused raises that refusal. Iteration gives the unambiguous
    perch pairs and policy key. `list()` names every builder.

    See `docs/Bellman-Sym/API/stage/03-build.md` §1."""

    version: object

    def _addresses(self):
        return ("builder",)

    def __repr__(self):
        # the builders `list()` names, which exceed the keys where two or
        # more builders join one pair or write the controls
        return f"Builders({self.version.name!r}, {len(self.list())} by their perches)"

    def _table(self):
        return builder_pairs(self.version)

    def __getitem__(self, key):
        """The builder with the written block name or ordered perch pair.
        The reserved key `"policy"` selects the policy builder.

        See `docs/Bellman-Sym/API/stage/03-build.md` §1."""
        if isinstance(key, str) and key != POLICY:
            wires = wire_table(self.version)
            if key in wires.refusals:
                raise wires.refusals[key]
            direction = wires.direction.get(key)
            if direction is None:
                raise KeyError(
                    f"stage {self.version.name!r}: no builder named {key!r}; "
                    "stage.builder.list() gives the block names"
                )
            return GraphHandle(self.version, "builders", direction)[key]
        pair = _perch_pair(key)
        pairs, policies, refused = self._table()
        if pair == POLICY:
            return self._policy(policies, refused)
        boxes = pairs.get(pair, [])
        if len(boxes) == 1:
            return BubbleHandle(self.version, boxes[0])
        if boxes:
            raise _two_or_more(self.version, boxes, f"join {arrow(pair)}")
        direction = _direction_of(pair)
        if direction in refused:
            raise refused[direction]
        listed = [arrow(p) for p in self._ordered(pairs)] + ([POLICY] if policies else [])
        raise KeyError(
            f"stage {self.version.name!r}: no builder joins {arrow(pair)}; the builders are "
            f"{', '.join(listed) or 'none'}"
        )

    def _policy(self, policies, refused):
        """The policy builder, the one backward builder that writes the
        controls; a refusal where there is none or more than one."""
        if "backward" in refused:
            raise refused["backward"]
        if len(policies) == 1:
            return BubbleHandle(self.version, policies[0])
        if policies:
            raise _two_or_more(self.version, policies, "write the controls")
        raise KeyError(
            f"stage {self.version.name!r}: no backward builder writes the controls, "
            "so there is no policy builder"
        )

    @staticmethod
    def _ordered(pairs):
        """The pairs of `pairs` in the order the listing prints them: the
        forward pairs, the backward pairs, then any other pair."""
        usual = FORWARD_PAIRS + BACKWARD_PAIRS
        return [p for p in usual if p in pairs] + sorted(
            (p for p in pairs if p not in usual), key=str
        )

    def _keys(self):
        """The keys `__getitem__` answers, in the order of the listing."""
        pairs, policies, _ = self._table()
        keys = [
            pair
            for pair in self._ordered(pairs)
            if len(pairs[pair]) == 1 and all(side in PERCH_WORD for side in pair)
        ]
        return keys + ([POLICY] if len(policies) == 1 else [])

    def __iter__(self):
        return iter(self._keys())

    def __len__(self):
        return len(self._keys())

    @property
    def policy(self):
        """The policy builder: the backward builder that writes the controls.

        See `docs/Bellman-Sym/API/stage/03-build.md` §2."""
        try:
            return self[POLICY]
        except KeyError as absent:
            # `hasattr` catches only AttributeError, so a stage with no policy
            # builder, or two or more, would otherwise raise from inside
            # `hasattr`
            raise AttributeError(absent.args[0]) from absent

    @property
    def bwd(self):
        """The backward builders graph, on value functions.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return GraphHandle(self.version, "builders", "backward")

    @property
    def fwd(self):
        """The forward builders graph, on measures.

        See `docs/Bellman-Sym/API/stage/03-build.md` §3."""
        return GraphHandle(self.version, "builders", "forward")

    def list(self):
        """One line per builder, forward pairs first, whose key is the block
        identifier, by which the builder is read from its graph,
        `stage.builder.bwd[identifier]` or `stage.builder.fwd[identifier]`,
        and whose value is the pair, printed `source → target`, by which it
        is read from the mapping, `stage.builder[pair]`, or for the policy
        builder its key, `policy`, with the direction word. The record is a
        `NamedListing`, the section `builder` of `stage.list()`, and prints
        as `cntn_to_dcsn   cntn → dcsn, bwd`.

        See `docs/Bellman-Sym/API/stage/03-build.md` §1."""
        pairs, policies, _ = self._table()
        # a block identifier names one block of the stage, which the
        # construction checks, so no builder shares its key with another
        entries = {
            box.name: (arrow(pair), _direction_word(self.version, box))
            for pair in self._ordered(pairs)
            for box in pairs[pair]
        }
        entries.update({box.name: (POLICY, DIRECTION_WORDS["backward"]) for box in policies})
        return NamedListing(entries)

    def view(self):
        """The listing printed, one line per builder.

        See `docs/Bellman-Sym/API/stage/03-build.md` §1."""
        return str(self.list())

    @property
    def methods(self):
        """The read-only methods mapping for the pieces within both builders
        graphs, empty before methodization; a graph the construction refused
        holds none.

        See `docs/Bellman-Sym/API/stage/07-methods.md` §3."""
        return BoundMethods(self.version, methods_within(self.version, self._builder_boxes()))

    def _builder_boxes(self):
        boxes = []
        for direction in DIRECTIONS:
            try:
                graph = graph_of(self.version, "builders", direction)
            except NotConstructed:
                continue
            boxes += [box for box in graph.boxes if not is_wiring(box)]
        return boxes

    def handlers(self):
        """The handler entries of both builders graphs.

        See `docs/Bellman-Sym/API/stage/03-build.md` §6."""
        return handlers(self.version, self._builder_boxes())


@dataclasses.dataclass(frozen=True, eq=False)
class PerchBuilders(_Handle):
    """The builders of the edge that leaves one perch of a `version`,
    `stage.dcsn.builder`: `fwd` is the forward builder of that edge, `bwd`
    its backward builder, and at the decision perch `policy` is the policy
    builder. `fwd` and `bwd` are each defined as one pair of
    `stage.builder`, and `policy` as its key `"policy"`, so the two forms
    never disagree: `stage.dcsn.builder.bwd` is
    `stage.builder["cntn", "dcsn"]`. No edge of the stage leaves the
    continuation perch, so `stage.cntn.builder` refuses both directions with
    the reason.

    See `docs/Bellman-Sym/API/stage/03-build.md` §2."""

    version: object
    perch: str

    def _addresses(self):
        return ("builder", self.perch)

    def __repr__(self):
        return f"PerchBuilders({self.version.name!r}, {self.perch!r})"

    def _pair(self, word):
        """The pair of `stage.builder` that the path `word`, `fwd` or `bwd`,
        reads at this perch; at continuation, the refusal with the reason."""
        if self.perch == CONTINUATION:
            if word == "fwd":
                raise AttributeError(
                    f"stage {self.version.name!r}: the forward pass leaves the stage at "
                    "continuation, so `stage.cntn.builder.fwd` names no builder; the connector "
                    "identifies the measure at continuation with the next stage's arrival measure"
                )
            raise AttributeError(
                f"stage {self.version.name!r}: no value is built at continuation, so "
                "`stage.cntn.builder.bwd` names no builder; the connector identifies the "
                "continuation value with the next stage's arrival value"
            )
        if self.perch not in NEXT_PERCH:
            raise AttributeError(_no_perch(self.perch))
        following = NEXT_PERCH[self.perch]
        return (self.perch, following) if word == "fwd" else (following, self.perch)

    def _reach(self, word):
        """The builder that the path `word` names, `stage.builder[pair]`; a key
        the mapping refuses is refused as an attribute."""
        pair = self._pair(word)
        try:
            return self.version.builder[pair]
        except KeyError as absent:
            # only a pair that no builder joins has the terminal reason
            joined = pair in builder_pairs(self.version)[0]
            if word == "fwd" and self.perch == DECISION and not joined:
                raise AttributeError(
                    f"stage {self.version.name!r}: no builder joins dcsn → cntn; like a terminal "
                    "stage, the stage writes no forward block from decision to continuation, "
                    "so `stage.dcsn.builder.fwd` names no builder"
                ) from absent
            raise AttributeError(absent.args[0]) from absent

    @property
    def fwd(self):
        """The forward builder of the edge that leaves this perch, which maps
        the measure at this perch to the measure at the next perch.

        See `docs/Bellman-Sym/API/stage/03-build.md` §2."""
        return self._reach("fwd")

    @property
    def bwd(self):
        """The backward builder of the edge that leaves this perch, which
        constructs the value functions at this perch from those at the next
        perch.

        See `docs/Bellman-Sym/API/stage/03-build.md` §2."""
        return self._reach("bwd")

    @property
    def policy(self):
        """The policy builder, at the decision perch alone:
        `stage.builder.policy`.

        See `docs/Bellman-Sym/API/stage/03-build.md` §2."""
        if self.perch not in PERCH_WORD:
            raise AttributeError(_no_perch(self.perch))
        if self.perch != DECISION:
            raise AttributeError(
                f"stage {self.version.name!r}: the policy builder stands at the decision perch, "
                f"`stage.dcsn.builder.policy`, not at {PERCH_WORD[self.perch]}"
            )
        return self.version.builder.policy

    def list(self):
        """The paths of this perch, each with the key of `stage.builder` it
        reads: two at arrival, three at decision with `policy`, and none at
        continuation. The record is a `NamedListing` keyed by the
        path, `stage.dcsn.builder.bwd`, whose value is the pair as
        `source → target` or the key `policy`. A path is listed whether or
        not the stage has the builder it names.

        See `docs/Bellman-Sym/API/stage/03-build.md` §2."""
        entries = {}
        if self.perch in NEXT_PERCH:
            for word in ("fwd", "bwd"):
                entries[f"stage.{self.perch}.builder.{word}"] = arrow(self._pair(word))
        if self.perch == DECISION:
            entries[f"stage.{self.perch}.builder.policy"] = POLICY
        return NamedListing(entries)


@dataclasses.dataclass(frozen=True, eq=False)
class PerchHandle(_Handle):
    """A named stage node with associated information, selected by
    `stage.arvl`, `stage.dcsn` or `stage.cntn`. Its `builder` accessor
    exposes `fwd` and `bwd` at arrival and decision, plus `policy` at
    decision. No within-stage edge leaves continuation.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §2."""

    version: object
    perch: str

    def _addresses(self):
        return ("perch", self.perch)

    def __repr__(self):
        return f"Perch({self.version.name!r}, {self.perch!r})"

    def __getitem__(self, name):
        """The address of the variable `name` at this perch, `stage.cntn["V"]`:
        a name, written with or without the mark of this perch.

        See `docs/Bellman-Sym/API/stage/01a-variables-and-functions.md` §1."""
        return at_perch(self.version, self.perch, name)

    __iter__ = None

    def list(self):
        """The variables of this perch, the states first, each with its role
        and the attachment status of its function, and the shocks drawn
        before this perch.

        See `docs/Bellman-Sym/API/stage/01-the-stage.md` §2."""
        return perch_listing(self.version, self.perch)

    @property
    def dist(self):
        """The joint law of the states of this perch, the measure that the
        forward builders write there, with the rule that gives it;
        `stage.cntn["a"].dist` is its marginal on one state.

        See `docs/Bellman-Sym/API/stage/01a-variables-and-functions.md` §2."""
        return perch_measure(self.version, self.perch)

    @property
    def builder(self):
        """The builders of the edge that leaves this perch, `fwd` and `bwd`,
        and at decision `policy`.

        See `docs/Bellman-Sym/API/stage/03-build.md` §2."""
        return PerchBuilders(self.version, self.perch)


# the attribute of a graph, a builder or a block that opens it at each finer
# grain, by which a short form names the grain
_GRAIN_ATTRIBUTES = {"primitive": "primitives", "node": "sub_builders"}


def _grain_named(grain):
    """`, primitives` or `, sub_builders` for a piece at a finer grain, named
    by the attribute that reaches it; nothing at the builder grain."""
    if grain == "builder":
        return ""
    return f", {_GRAIN_ATTRIBUTES.get(grain, repr(grain))}"


def drawing_arguments(stage, graph) -> dict:
    """The two arguments that the drawing of one graph of `stage` is given
    beside the graph, by the names of `to_drawing`'s parameters: the name the
    stage gives each wire (`wire_names`, `drawn_wire_names`) and the law or
    the aggregator each box applies where the box does not name it (`laws`,
    `drawn_laws`). The drawing of a piece and the interactive view
    (`factory/model_explorer.py`) read the same two."""
    return {"wire_names": drawn_wire_names(stage, graph), "laws": drawn_laws(stage, graph)}


def _forward_pair(stage, box):
    """The pair of perches that `box` joins where it is a builder of the
    forward builders graph, and None for any other box."""
    if isinstance(box, Block):
        return None
    pairs, _, _ = builder_pairs(stage)
    for pair, boxes in pairs.items():
        if pair in FORWARD_PAIRS and any(held is box for held in boxes):
            return pair
    return None


def _drawing(stage, graph, title=None):
    """The `Drawing` of one graph of `stage`, which a graph's or a bubble's
    `diagram()` answers, its wires and its pullbacks named by the stage."""
    return to_drawing(graph, title=title, **drawing_arguments(stage, graph))


def _handle_named(stage, holder, key, choices, where):
    """The one box among `choices` that `key` names, as a handle. `where`
    names the object searched, for the refusal."""
    if not isinstance(key, str):
        # a `for` loop over a handle asks for the key 0, which names no box;
        # the names are what `list()` returns
        raise TypeError(
            f"a key of {where} is a box name, not {type(key).__name__}; "
            f"`list()` gives the names and each of them is a key"
        )
    chosen = [box for box in choices if _matches(box, holder, key)]
    if len(chosen) != 1:
        # a block's authored line that reads no wire is in no graph and is
        # reached by its name from the block, as every other line is, by its
        # key within the block or by its address, the name the listing prints
        wireless = {} if holder is None else lines_with_no_wire(stage, holder)
        found = [line for inner, line in wireless.items() if key in (inner, line.address)]
        if len(chosen) == 0 and len(found) == 1:
            return LineHandle(stage, found[0])
        names = ", ".join(
            [box.name for box in choices]
            + [definition.address for definition in wireless.values()]
        )
        raise KeyError(
            f"stage {stage.name!r}: {key!r} names {len(chosen)} pieces of {where}; "
            f"they are {names or 'none'}"
        )
    box = chosen[0]
    return BubbleHandle(stage, box) if isinstance(box, Bubble) else BoxHandle(stage, box)


def _matches(box, holder, key):
    """Whether `key` names `box`: the whole name exactly, or inside a bubble
    the part after the holder's segment, compared without regard to case."""
    if box.name == key:
        return True
    if holder is None or not isinstance(key, str):
        return False
    held = getattr(box, "identity", None)
    inner = None if held is None else held.key_within(holder.name)
    return inner is not None and inner.lower() == key.lower()


def _keyed(stage, holder, key, choices, where):
    """The handle `key` names among `choices`, a name or a tuple of names that
    walks one level down per element after the first."""
    if not isinstance(key, tuple):
        return _handle_named(stage, holder, key, choices, where)
    if not key:
        raise KeyError("a key is a name or a tuple of names, one per level")
    found = _handle_named(stage, holder, key[0], choices, where)
    for step in key[1:]:
        if not isinstance(found, BubbleHandle):
            raise KeyError(f"{key[0]!r}: {step!r} has no bubble to look inside")
        found = found[step]
    return found


@dataclasses.dataclass(frozen=True, eq=False)
class BubbleHandle(_Handle):
    """A builder, block, sub-builder or node group with an interior.
    `version` is its stage version; `box` is the DisCoPy bubble. Its name
    is the authored block or node name.

    See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""

    version: object
    box: object

    def _addresses(self):
        return (id(self.box),)

    def __repr__(self):
        """The short form: the project's word for the piece, read from the
        class of the box and the kind of its identity, and,
        for a piece opened at a finer grain, the grain it was opened at, named
        by the attribute that reaches it, `Builder('cons', 'cntn_to_dcsn',
        primitives)`."""
        place = derived_graph_at_grain(self.version, self.box)
        grain = _grain_named(place.grain) if place is not None else ""
        return f"{piece_word(self.box)}({self.version.name!r}, {self.box.name!r}{grain})"

    def __str__(self):
        return str(self.math)

    def list(self):
        """The tree of the interior's pieces in order of application, each
        under the key that reaches it from this handle, with the kind column
        and what it produces: a builder's or a sub-builder's
        primitives numbered as the `operations` block of its card numbers
        them, a sub-builder's row unnumbered with its primitives under it;
        `primitives.list()` opens the sub-builders and lists the primitives
        alone with the same numbers; a block's lines, the `!doc` line among
        them, unnumbered: the stage file's lines and the lines an addition
        appends.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""
        return bubble_listing(self.version, self.box)

    @property
    def math(self):
        """This piece's mathematical record, with typed wires and contained
        pieces. An authored block also retains its positioned statements,
        header, control and bindings.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""
        return (
            denotation_of_block(self.version, self.box)
            if isinstance(self.box, Block)
            else denotation_of_builder(self.version, self.box)
        )

    def denote(self):
        """The record `math` answers, which is the read to use.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""
        return self.math

    @property
    def primitives(self):
        """This piece with every sub-builder opened and compatible primitive
        operations merged.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §4."""
        return BubbleHandle(self.version, self._grain("primitive"))

    @property
    def sub_builders(self):
        """This piece at its authored sub-builder decomposition.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §4."""
        return BubbleHandle(self.version, self._grain("node"))

    def _grain(self, grain):
        return bubble_at(self.version, self.box, grain)

    def diagram(self):
        """The drawing of this piece's interior.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""
        return _drawing(self.version, BellmanHypergraph.from_diagram(self.box.arg))

    def signature(self):
        """The typed inputs and outputs of this piece.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""
        return box_signature(self.version, self.box)

    def kernels(self, *, inputs=None):
        """The kernels of this builder as one `BuilderKernels` record, from
        which a numerical operator is constructed with no stage in hand: the
        `Kernel` of each primitive operator in order of application, then of
        each derivative line, with the builder's parameters and their values
        and the sets its kernels are read on; `kernels()[key]` answers the
        kernel whose key is `key`, `kernels()["marginal:Derivative:1"]` among
        them. With `inputs`, the mapping from the function reading of each
        continuation input, `stage.cntn["V"].func`, to its supplied value, the
        builder checks the declared inputs, as `check_inputs` does, and
        constructs grids and laws at its constants. A block of an initial
        diagram applies no kernel and is refused; its builder answers.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §5."""
        return builder_kernels(self.version, self, inputs=inputs)

    @property
    def g(self):
        """The kernel of the law of motion of this forward builder, the
        `Kernel` of its push-forward, which holds the one complete law of
        motion of its edge, `stage.builder["dcsn_to_cntn"].g`. A builder
        that is no forward builder is refused, a backward builder with the
        forward builder whose law its pullbacks read.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §5."""
        if _forward_pair(self.version, self.box) is not None:
            laws = [key for key, kind in self._operations() if kind == "Pushforward"]
            if len(laws) == 1:
                return self[laws[0]].kernel
        table = stored(self.version, "definitions")
        owners = tuple(
            dict.fromkeys(
                table[row.definition].address
                for row in rows_of(self.version, block_id_of(self.box))
                if row.kind == "Pullback"
                and getattr(row, "definition", None) in table
                and table[row.definition].kind == "g"
            )
        )
        reason = (
            f"{self.box.name!r} is no forward builder: its pullbacks read the law of motion "
            f"of the forward builder {', '.join(map(repr, owners))}, which owns it and answers "
            + " and ".join(f'stage.builder["{owner}"].g' for owner in owners)
            if owners
            else f"{self.box.name!r} is no forward builder with one push-forward; the law of "
            "motion of an edge is read at its forward builder, and stage.builder.fwd.list() "
            "names the forward builders"
        )
        raise AttributeError(f"stage {self.version.name!r}: {reason}")

    @property
    def G(self):
        """The kernel of the value aggregator of this backward value builder
        or node, the `Kernel` of its own aggregation,
        `stage.builder["cntn_to_dcsn"].G` and
        `stage.builder["cntn_to_dcsn"]["risk_ce"].G`. The policy builder has
        several kernels and no aggregation of its own, and is refused with
        the keys of its kernels; a forward builder is refused with its read
        `g`.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §5."""
        operations = self._operations()
        if ("Aggregation", "Aggregation") in operations:
            return self["Aggregation"].kernel
        if _forward_pair(self.version, self.box) is not None:
            reason = (
                f"{self.box.name!r} is a forward builder, whose kernel is its law of motion, "
                f'read at stage.builder["{self.box.name}"].g'
            )
        else:
            # the keys of the record of the builder, those of the operations
            # inside a node included
            keys = [piece.key for piece in self.kernels().pieces if piece.name is not None]
            reason = (
                f"{self.box.name!r} has no aggregation of its own; each of its kernels is read "
                "at its operation's kernel, and the keys of its kernels are "
                f"{', '.join(map(repr, keys)) or 'none'}"
            )
        raise AttributeError(f"stage {self.version.name!r}: {reason}")

    def _operations(self):
        """The key and the kind of each primitive operator directly inside
        this builder or node, in order of application."""
        return tuple(
            (entry.key, kind_of(self[entry.key].box))
            for entry in self.list().entries
            if entry.kind == "primitive" and isinstance(entry.key, str)
        )

    @property
    def shocks(self):
        """The shocks drawn on the edge of this forward builder, a read-only
        mapping from the name of each shock, in the order of the draws, to its
        address, with `dist`, their joint law, and `list()`, each shock with
        its declared set; a forward builder that draws no shock answers an
        empty mapping. A backward builder, the policy builder, a sub-builder
        and a block of an initial diagram have no shocks.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""
        pair = _forward_pair(self.version, self.box)
        if pair is None:
            raise AttributeError(
                f"stage {self.version.name!r}: {self.box.name!r} is no forward builder; the "
                "shocks of an edge are read at its forward builder, and "
                "stage.builder.fwd.list() names the forward builders"
            )
        return Shocks(self.version, self.box.name, pair[0])

    @property
    def tmat(self):
        """The numerical transition matrix supplied at this forward builder.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §6.
        """
        return supplied_matrix(self)

    def state_choice_measure(self):
        """The joint measure of state and choice for a forward
        decision builder.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §3.
        """
        return state_choice_measure(self.version, self.box)

    def obligations(self):
        """The stage's authored conditions and type checks concerning
        this piece.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §1.
        """
        return box_obligations(self.version, self.box)

    @property
    def methods(self):
        """Bindings at this piece, inside it, and at the authored lines of the
        block it is built from.

        See `docs/Bellman-Sym/API/stage/07-methods.md` §3."""
        return BoundMethods(self.version, methods_within(self.version, self.box))

    def handlers(self):
        """The handlers within this builder or covering this sub-builder.

        See `docs/Bellman-Sym/API/stage/04-builder.md` §7."""
        return handlers(self.version, self.box)

    def __getitem__(self, key):
        """One box inside it by name, the kind compared without regard to
        case; a tuple of keys walks one level down per element. A piece of a
        block of an initial diagram is read on the version that holds the
        block, as `list()` names it."""
        inside = boxes_inside(self.box)
        return _keyed(self.version, self.box, key, inside, repr(self.box.name))


@dataclasses.dataclass(frozen=True, eq=False)
class BoxHandle(_Handle):
    """A primitive operator or authored line with no interior.
    `version` is its stage version and `box` the retained DisCoPy box.

    See `docs/Bellman-Sym/API/stage/05-piece.md` §1."""

    version: object
    box: object

    def _addresses(self):
        return (id(self.box),)

    def __repr__(self):
        """The short form: the project's word for the piece, read from the
        class of the box and the kind of its identity."""
        return f"{piece_word(self.box)}({self.version.name!r}, {self.box.name!r})"

    def __str__(self):
        return str(self.math)

    def list(self):
        """The pieces below this box: none, since a primitive operator or an
        authored line has no interior, so the listing prints `none`; the same
        verb at every level.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §1."""
        return Listing(())

    @property
    def math(self):
        """This box's mathematical record and card: an operator's mapping,
        typed wires, kernel and conditions, or an authored line's positioned
        statement, tags, control and methods.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §1."""
        return denotation_of(self.version, self.box)

    def denote(self):
        """The record `math` answers, which is the read to use.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §1."""
        return self.math

    @property
    def kernel(self):
        """The kernel this operation applies, as its `Kernel` record, with
        its printed text `math`, its declared sets `sort`, its function
        `func` and its definition records `origins`.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §2."""
        return kernel_of(self.version, self.box)

    def signature(self):
        """The typed inputs and outputs of this box.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §1."""
        return box_signature(self.version, self.box)

    def obligations(self):
        """The conditions this box owns. A box merged across authored lines
        retains the conditions of its member occurrences.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §3."""
        return box_obligations(self.version, self.box)

    @property
    def methods(self):
        """The read-only bindings at this box and the authored lines it
        represents. Merged lines bind one compatible method; conflicts
        refuse methodization.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §3."""
        return BoundMethods(self.version, methods_within(self.version, self.box))

    def handlers(self):
        """The handler entries computing this operation.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §7."""
        return handlers(self.version, self.box)


@dataclasses.dataclass(frozen=True, eq=False)
class LineHandle(_Handle):
    """An authored line that reads no wire, reached by name from its block.
    `version` is its stage version and `definition` its retained line record.
    A `!doc` line has no graph box but retains its statement and annotation.

    See `docs/Bellman-Sym/API/stage/05-piece.md` §4."""

    version: object
    definition: object

    def _addresses(self):
        return (self.definition.identity,)

    def __repr__(self):
        return f"Line({self.version.name!r}, {self.definition.address!r})"

    def __str__(self):
        return str(self.math)

    @property
    def math(self):
        """The authored relation, positioned statement and annotations of this
        line, as the same record a line with a box answers.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §4."""
        return denotation_of_definition(self.version, self.definition)

    def denote(self):
        """The record `math` answers, which is the read to use.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §4."""
        return self.math

    @property
    def methods(self):
        """The read-only methods mapping at this line. It is empty before
        methodization and for a `!doc` line, which no method solves.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §4."""
        return BoundMethods(self.version, methods_of_line(self.version, self.definition))


# --- the kernels of a builder ---


def builder_kernels(stage, builder, *, inputs=None):
    """The `BuilderKernels` record of one builder or sub-builder handle of
    `stage`, which its `kernels()` answers. The pieces are the `Kernel`
    records of the primitive operators its `list()` numbers, in that order,
    each read through its own handle at `kernel`, then those of the
    derivative lines of the builder, each line after the integrands of the
    expectations it holds (`kernels.derivative_kernels`). The parameters of
    the record are those its pieces read, in the order the stage declares
    them (`parameters_of`), with the values the pieces are called with. Its
    grids are the realized grid of each place within the builder that types
    a grid, at the bound settings (`grids.grid_records`). Nothing is stored
    on the stage, and the record refers to no object of the stage."""
    if isinstance(builder.box, Block):
        raise TypeError(
            f"stage {stage.name!r}: {builder.box.name!r} is a block of an initial diagram, "
            "which applies no kernel; the builder of the same name in stage.builder.bwd or "
            "stage.builder.fwd answers kernels()"
        )
    if inputs is not None:
        stage.check_inputs(inputs)
    constants = supplied_constants(stage, inputs)
    block = block_id_of(builder.box)
    native_guards = primitive_guards(stage, block)
    pieces, laws, guards = [], {}, {}
    plan = None
    for entry in builder.list().entries:
        if entry.kind != "primitive":
            continue
        handle = builder[entry.key]
        piece = handle.kernel
        row = row_of(stage, handle.box)
        if row.kind in ("Expectation", "ShockDraw"):
            if plan is None:
                plan = stage_blocks_of(stage)
            integrated = integrated_shocks(stage, row) if row.kind == "Expectation" else None
            given = conditioning(stage, row) if integrated is not None else ()
            law = numerical_law(
                stage,
                builder=row.builder,
                integrated=integrated,
                given=given,
                inputs=inputs,
                plan=plan,
            )
            if law is not None:
                laws[piece.key] = law
        if row.identity in native_guards:
            guards[piece.key] = compile_guards(
                stage, handle.box, row.builder, native_guards[row.identity]
            )
        pieces.append(piece)

    for address in derivative_pieces(stage, builder.box.name):
        owner, entry, aggregation = derivative_piece(stage, address)
        scope = derivative_kernel(stage, owner, entry, aggregation)
        gathered = {}
        parts = (*scope.expectations, scope)
        # the name of each expectation result of the line, which a guard of
        # an integrand reads where the integrand itself does not
        named = {key: part.names[place] for part in parts for key, place in part.index.items()}
        for part, piece in zip(parts, derivative_kernels(stage, owner, entry, aggregation)):
            extracted = part is not scope
            if piece.integrated:
                if plan is None:
                    plan = stage_blocks_of(stage)
                given, history = _derivative_conditioning(plan, part, gathered)
                laws[piece.key] = numerical_law(
                    stage,
                    builder=owner.builder,
                    integrated=piece.integrated,
                    given=given,
                    inputs=inputs,
                    plan=plan,
                )
                if extracted:
                    result = dataclasses.replace(part.segment, mark="result")
                    gathered[result] = (given or (), history | set(piece.integrated))
            selected = _derivative_guards(owner, entry, part, native_guards, extracted=extracted)
            if selected:
                guards[piece.key] = compile_guards(
                    stage,
                    _NamedPiece(piece.address),
                    owner.builder,
                    selected,
                    scope=part,
                    named=named,
                )
            pieces.append(piece)

    manifest = (*pieces, *(guard for records in guards.values() for guard in records))
    bound, unbound = {}, set()
    for piece in manifest:
        if piece.parameter_values is None:
            unbound.update(piece.parameters)
        else:
            bound.update(zip(piece.parameters, piece.parameter_values))
    read = {name for piece in manifest for name in piece.parameters}
    names = tuple(name for name in parameters_of(stage) if name in read)
    grids, factors = grid_records(stage, builder.box.name, constants=constants)
    return BuilderKernels(
        builder=builder.box.name,
        inputs=tuple(wire_name(stage, sort) for sort in builder.box.dom.inside),
        outputs=tuple(wire_name(stage, sort) for sort in builder.box.cod.inside),
        pieces=tuple(pieces),
        parameters=names,
        parameter_values=None if unbound else tuple(bound[name] for name in names),
        sets=_declared_sets(stage, tuple(pair for piece in pieces for pair in piece.sort.inputs)),
        grids=grids,
        grid_factors=factors,
        laws=MappingProxyType(laws),
        guards=MappingProxyType(guards),
    )


def _derivative_conditioning(plan, scope, gathered):
    """Available shocks and completed inner integrations of an integrand."""
    integrated = set(scope.integrated)
    edge = next((edge for edge in plan.edges.values() if integrated <= set(edge.shocks)), None)
    active = {key.field for key in scope.index if key.perch == SHCK}
    references = set(scope.index)
    if scope.activation is not None:
        for name, side in symbol_occurrences(scope.activation):
            if isinstance(name, str):
                identity = plan.ctx.resolve(name, scope.builder, side)
                if identity.perch == SHCK:
                    active.add(identity.field)
        references.update(
            node.symbol.name for node in term_nodes(scope.activation) if is_wire_symbol(node)
        )
    history = set()
    for child in references & gathered.keys():
        given, integrated_child = gathered[child]
        active.update(given)
        history.update(integrated_child)
    return (
        None if edge is None else conditioning_shocks(edge, scope.integrated, active, history),
        history,
    )


def _derivative_guards(owner, entry, scope, native_guards, *, extracted):
    """Activation of the derivative, expectation or continuation reads."""
    value = entry[4]
    active = next(
        (
            (output, predicate)
            for output, predicate in native_guards.get(owner.identity, ())
            if output.field == value.field and output.perch == value.perch
        ),
        None,
    )
    guard = None if active is None else active[1]
    selected = () if active is None else (active,)
    if extracted:
        activation = scope.activation
        if activation is not None:
            guard = activation if guard is None or guard == activation else And(guard, activation)
        selected = () if guard is None else ((scope.segment, guard),)
    needed = {}
    for node, predicate in guarded_term_nodes(scope.terms[0], guard):
        if is_wire_symbol(node):
            identity = node.symbol.name
            if identity.kind == "function" and identity.perch == CONTINUATION:
                _add_primitive_guard(needed, identity, predicate)
    return selected + tuple(
        (identity, predicate) for identity, predicate in needed.items() if predicate is not None
    )


def _declared_sets(stage, arguments):
    """The declared sets the pieces of a builder are read on, as pairs of a
    name and the set's source text, then each named set those sets name."""
    definitions = {
        record.identity.field: record.equations[0]
        for record in stored(stage, "definitions").values()
        if record.kind == "set" and record.equations
    }
    pairs, named, seen = [], [], set()
    for name, declared in arguments:
        if declared is None or name in seen:
            continue
        seen.add(name)
        pairs.append((name, to_source(declared)))
        named.append(declared)
    listed = {}
    while named:
        for node in term_nodes(named.pop(0)):
            if isinstance(node, T.Named) and node.name in definitions and node.name not in listed:
                listed[node.name] = to_source(definitions[node.name])
                named.append(definitions[node.name])
    return tuple(pairs) + tuple(listed.items())


# --- the methods, the parameters and the settings ---


class BoundMethods(Methods):
    """The components typed within one piece of a version, the `Methods`
    record every level's `methods` answers, printed one line to a task. A
    task's components are read by the task as written,
    `methods["policy"]`, `methods["dcsn_to_arvl.evaluate[V[<]]"]`, or by the
    name of the box that realizes the task, `methods["policy:Evaluation"]`,
    where one task is typed at that box (`components_bound_at`). Every
    entry is read from the typing records of the version and none is
    copied.

    See `docs/Bellman-Sym/API/stage/07-methods.md` §2."""

    def __init__(self, version, entries):
        super().__init__(entries)
        self._version = version

    def __getitem__(self, task):
        return components_bound_at(self._version, self._entries, task)


def components_bound_at(stage, bound, place):
    """The `Components` the mapping `bound`, the places typed within one
    piece of `stage`, holds for `place`: the entry at that address, or the
    one entry whose place a box of that name realizes, each address read as
    the place a typing entry there resolves to (`places.places_by_address`),
    so that the entry at `<node>.evaluate` is the one the node's Evaluation,
    `<node>:Evaluation`, answers. A name that names no typed place, or whose
    box realizes several typed places, is refused with the reason as a
    `KeyError`, which a membership test reads as absence."""
    if place in bound:
        return bound[place]
    held = (
        "the components here are typed at " + ", ".join(str(key) for key in bound)
        if bound
        else "no component is typed here"
    )
    if not isinstance(place, str):
        raise KeyError(
            f"stage {stage.name!r}: a task is read by its address as written or by the name of "
            f"the box that realizes it, not by {type(place).__name__}; {held}"
        )
    by_address = places_by_address(stage)
    found = [
        address
        for address in bound
        if address in by_address and any(box == place for box, _ in by_address[address].keys)
    ]
    if len(found) == 1:
        return bound[found[0]]
    if found:
        raise KeyError(
            f"stage {stage.name!r}: the box {place!r} realizes {len(found)} typed tasks, "
            f"{', '.join(found)}; read one by its address"
        )
    raise KeyError(f"stage {stage.name!r}: no component is typed at {place!r}; {held}")


def _is_protocol_name(name):
    """Whether `name` is written as Python writes the names of its own
    protocols, with two underscores before and after it."""
    return name.startswith("__") and name.endswith("__")


def _is_attribute_name(name):
    """Whether `name`, written after a dot in Python source, reaches
    `__getattr__` as written."""
    return (
        isinstance(name, str)
        and name.isidentifier()
        and not keyword.iskeyword(name)
        and not _is_protocol_name(name)
        and unicodedata.normalize("NFKC", name) == name
    )


class _NamedRecords(Mapping):
    """The reading `Parameters` and `Settings` share: a read-only mapping over
    the records `_records_of` reads from the version, by name, printed as the
    table `list()` answers."""

    def __dir__(self):
        """The table's own attributes and the name of each entry that can be
        written after a dot, an identifier that is no keyword of Python and no
        name that Python rewrites when it reads the source, so that completing
        `stage.par.` offers the parameters and `stage.settings.` the settings.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §3."""
        return sorted(
            set(object.__dir__(self))
            | set(filter(_is_attribute_name, self._records_of(self.version)))
        )

    def __iter__(self):
        return iter(self._records_of(self.version))

    def __len__(self):
        return len(self._records_of(self.version))

    def __repr__(self):
        return str(self.list())

    __str__ = __repr__


@dataclasses.dataclass(frozen=True, eq=False, repr=False)
class Parameters(_NamedRecords):
    """The version's parameters, `stage.par`: a read-only mapping from each
    parameter's name, as the file declares it, to its record, in declaration
    order. `stage.par["ρ"]` prints as one line, `ρ = 6.0 : [1, inf)`, or
    `ρ : [1, inf), unbound` where no calibration binds it, and its `value` is
    the number a calibration binds, which `stage.par.ρ` answers alone. Each
    record is read from the parameter's declaration in the definitions table
    and the value in the version's bindings, and none is kept. `list()`
    answers the table the mapping prints.

    See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §1."""

    version: object
    _records_of = staticmethod(parameters_of)

    def __getitem__(self, name):
        found = parameters_of(self.version)
        if name not in found:
            raise KeyError(
                f"stage {self.version.name!r}: {name!r} is no parameter of the stage; a "
                f"parameter is read by the name the file declares, and the parameters are "
                f"{', '.join(found) or 'none'}"
            )
        return found[name]

    def __getattr__(self, name):
        """The value alone of one parameter, read by its name as an attribute,
        `stage.par.ρ`: the `value` of the record `stage.par["ρ"]`, the number
        a calibration binds. The name is looked up as the key is, and a name
        that is no parameter is refused with the key's reason as an
        `AttributeError`, so that `hasattr` and completion read it as absent.
        A parameter that no calibration binds on this version has no value,
        and reading it so is refused, as an `AttributeError` that names the
        record's key and the call `bind`; the record, which prints
        `unbound`, is read by the key. The table's own attributes, `version`,
        `list`, `view`, `keys`, `items`, `values` and `get`, answer before any
        parameter, so a parameter of one of these names is read by the key
        alone, and so is a parameter whose name cannot be written after a dot:
        a keyword of Python, such as `lambda`, or a name that Python rewrites
        when it reads the source, such as `ℓ`, which it reads as `l`.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §3."""
        if "version" not in vars(self) or _is_protocol_name(name):
            raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}")
        try:
            record = self[name]
        except KeyError as refusal:
            raise AttributeError(refusal.args[0]) from None
        if isinstance(record.value, str) and record.value == UNBOUND:
            call = binding_call("parameters", self.version.bindings.settings is not None)
            raise AttributeError(
                f"stage {self.version.name!r}: the parameter {name!r} has no value on this "
                f'version, which no calibration has bound; stage.par["{name}"] answers its '
                f"record, and {call} binds its value"
            )
        return record.value

    def list(self):
        """The parameters as a table, one row each with `name`, `domain`,
        `value`, `describes` and `definition`: the declared set, printed under
        `set`, the bound value or the word `unbound`, and the definition of a
        derived parameter, printed under `set` after the set and ` := `.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §1."""
        return parameter_rows(self.version)

    def view(self):
        """The table of the parameters as printed text.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §1."""
        return str(self)


@dataclasses.dataclass(frozen=True, eq=False, repr=False)
class Settings(_NamedRecords):
    """The version's settings, `stage.settings`: a read-only mapping from each
    setting, by its name, to its record: the settings the methods file
    declares, in declaration order, then the names the settings step bound
    that no file declares, in binding order.
    `stage.settings["n_a"]` prints as one line, `n_a = 800 : ℕ`, with the
    tasks whose components read the setting after it and, where the grid
    typed there reads the setting, as a bound or a count of one of its
    factors or as the declared points of `!Points`, the grid's outer word,
    and its `value` is the bound value, which `stage.settings.n_a`
    answers alone. Each
    record is read from the setting's declaration in the definitions table,
    the bound value in `stage.bindings.settings` and the components
    that name the setting, and none is kept. `list()` answers the table the
    mapping prints.

    See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §2."""

    version: object
    _records_of = staticmethod(settings_of)

    def __getitem__(self, name):
        found = settings_of(self.version)
        if name not in found:
            read = ", ".join(settings_readers(self.version))
            raise KeyError(
                f"stage {self.version.name!r}: {name!r} is no setting of this version; its "
                f"settings are {', '.join(found) or 'none'}; a setting is declared in the "
                f"methods file, and {binding_call('settings')} values it"
                + (f"; the bound methods read {read}" if read else "")
            )
        return found[name]

    def __getattr__(self, name):
        """The value alone of one setting, read by its name as an attribute,
        `stage.settings.n_a`: the `value` of the record
        `stage.settings["n_a"]`, the bound value. The name is looked up
        as the key is, and a name that is no setting of this version is
        refused with the key's reason as an `AttributeError`, so that
        `hasattr` and completion read it as absent. The table's own
        attributes, `version`, `list`, `view`, `keys`, `items`, `values` and
        `get`, answer before any setting, so a setting of one of these names
        is read by the key alone, and so is a setting whose name cannot be
        written after a dot: one that is no Python identifier, such as
        `n-points`, a keyword of Python, a name with two underscores before
        and after it, which Python keeps for its own protocols, or a name
        that Python rewrites when it reads the source.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §3."""
        if "version" not in vars(self) or _is_protocol_name(name):
            raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}")
        try:
            return self[name].value
        except KeyError as refusal:
            raise AttributeError(refusal.args[0]) from None

    def list(self):
        """The settings as a table, one row for each method that reads a
        setting, with `name`, the declared set under `set`, `value`, `read
        at`, `by` and `grid`, the outer word of the task's grid where the
        grid reads the setting, as a bound or a count of one of its factors
        or as the declared points of `!Points`; a setting no method reads has
        one row with the last three empty.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §2."""
        return setting_rows(self.version)

    def view(self):
        """The table of the settings as printed text.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §2."""
        return str(self)
