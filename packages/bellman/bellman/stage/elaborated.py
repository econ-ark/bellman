"""One stage's elaborated object: its definitions, its four graphs and its
bindings.

A stage is the unit a modeler writes in Bellman-SYM: one modular Bellman
operator with its three information sets — arrival, decision, continuation —
and the laws of motion, the value recursion, and the policy between them.
`ElaboratedStage` is the object built for one occurrence of a stage in one
period. Every mapping attribute is a `types.MappingProxyType` over a private
dict built fresh for the object, its values frozen recursively by `freeze`.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bellman.fold.block_lines import _distribution_subjects, fields_of
from bellman.native.frozen import check_frozen_mapping, freeze
from bellman.native.hypergraphs import comparison_answered_once, freeze_native
from bellman.native.identity import RESERVED_TAILS
from bellman.native.records import (
    Bindings,
    Builders,
    Definition,
    InitialDiagrams,
    Metadata,
    Provenance,
    Refusal,
    canonical_text,
    values_equal,
)
from bellman.native.versions import (
    GRAPH_RECORDS,
    STORED,
    StageVersion,
    passed_from_version,
    stored,
)

# the class body below binds a function of each of these modules as a method
from bellman.stage import binding_verbs, denotations, stage_answers
from bellman.stage.components import check_components
from bellman.stage.encoding import encoding
from bellman.stage.input_requirements import check_inputs
from bellman.stage.inventory import stage_sheet, version_word
from bellman.stage.levels import construct
from bellman.stage.objects import at_stage
from bellman.stage.pieces import (
    BoundMethods,
    BuilderPairs,
    Parameters,
    PerchHandle,
    Settings,
    StoredAttribute,
)
from bellman.stage.places import (
    components_by_place,
    places,
    tasks,
    typings,
    warn_of_constants_typed_as_values,
    warn_of_former_names,
    warn_of_nested_handlers,
)
from bellman.stage.results import discard, result_record, supply
from bellman.syntax.union import file_definition_names
from bellman.syntax.vocabulary import ARRIVAL, CONTINUATION, DECISION


@dataclasses.dataclass(frozen=True, eq=False, kw_only=True)
class ElaboratedStage(StageVersion):
    """One version of a stage, with its declarations, graphs and bindings.

    `name` is the authored stage name and `metadata` its authored annotations.
    `definitions` is the read-only table of declarations and authored lines.
    `initial` gives the two initial diagrams, `backward` and `forward`, and
    `_builders` holds the record of the two builders graphs, which the
    property `builder` reads. `builder["cntn_to_dcsn"]` selects that block's
    builder, `builder.policy` the policy builder, and
    `builder.bwd` and `builder.fwd` the two builders graphs. The perches
    `arvl`, `dcsn` and `cntn` reach the builders of the edge that leaves
    each, `dcsn.builder.bwd`, and read each variable of their own perch by
    its name, `cntn["V"]`; the stage reads the same variable by its written
    name, `stage["V[>]"]`. `bindings` holds the calibration, the settings
    and the representation families; `provenance` records the source and
    the bindings that produced this version. These seven attributes are
    retained; queries compute their answers without storing another model.

    `view()` prints the inventory; `math` answers the two builders graphs'
    denotations, and every piece below the stage answers its own record by
    `math`. `list()` names the contents and `encoding()` supplies this
    version's machine-readable record. `par`, `settings` and `methods`
    are the tables of the parameters, the settings and the bound methods, each
    read by its key, `par["ρ"]`. `bind` returns a new stage holding one more
    layer, the parameters, the methods or the settings in that order, and
    leaves the stage it is called on unchanged; the new stage holds no
    supplied object. `supply` and `discard` attach objects to the stage they
    are called on and return that stage.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §2."""

    name: str
    metadata: Mapping
    definitions: Mapping = StoredAttribute()
    initial: object = StoredAttribute()
    _builders: object = StoredAttribute()
    bindings: object = StoredAttribute()
    provenance: Mapping = StoredAttribute()

    def __getitem__(self, key):
        """The address of the variable that `key` names, `stage["V[<]"]`: its
        name as the stage file writes it, or its name with the mark of its
        perch, `stage["c[~]"]`. The read at the perch answers the same
        address, `stage.arvl["V"]`. The name of a variable that blocks
        keep at further perches answers the address at the perch where the
        file types it, `stage["age"]` at continuation where the file writes
        `age` among the continuation inputs. A key that names no variable is
        refused, and the refusal gives the keys under which the stage reads
        that name."""
        return at_stage(self, key)

    # Defining subscription must not enable Python's sequence iteration.
    __iter__ = None

    # --- the verbs the stage answers ---

    def view(self):
        """The stage inventory as a printed sheet: its perches, variables, blocks,
        definitions, graphs, bindings and directions. Below the stage, read a
        piece's record by its `math`.

        See `docs/Bellman-Sym/API/stage/01-the-stage.md` §3."""
        return str(self)

    def list(self):
        """The blocks of the two initial diagrams under `initial`, each with
        its kind and direction, and the builders under `builder`, each by its
        block identifier with the pair of perches it joins and its direction
        word, the listing that `builder.list()` answers.

        See `docs/Bellman-Sym/API/stage/01-the-stage.md` §4."""
        return stage_answers.stage_listing(self)

    @property
    def methods(self):
        """The components typed at the tasks of this version, by task, as
        a read-only mapping, `methods["policy"]`: the method word with its
        arguments, the grid and the handler the typing entries at the task
        give it. The answer is empty for a stage whose signatures carry no
        component; each piece answers the components within it.

        See `docs/Bellman-Sym/API/stage/07-methods.md` §2."""
        return BoundMethods(self, dict(components_by_place(self)))

    @property
    def par(self):
        """The parameters of this version, a read-only mapping from each
        parameter's name, as the file declares it, to its record, `par["ρ"]`,
        whose `value` is the number a calibration binds.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §1."""
        return Parameters(self)

    @property
    def settings(self):
        """The settings bound to this version, a read-only mapping from each
        setting's name to its record, `settings["n_a"]`, with its bound
        value and the methods that read it; empty before the settings are
        bound.

        See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §2."""
        return Settings(self)

    @property
    def builder(self):
        """The builders by written block name or ordered pair of perches.
        `stage.builder["cntn_to_dcsn"]` selects the named builder. The two
        builders graphs are at `bwd` and `fwd`.

        See `docs/Bellman-Sym/API/stage/03-build.md` §1."""
        return BuilderPairs(self)

    @property
    def arvl(self):
        """The arrival perch: `stage.arvl.builder.fwd` is the forward builder
        from arrival.

        See `docs/Bellman-Sym/API/stage/01-the-stage.md` §2."""
        return PerchHandle(self, ARRIVAL)

    @property
    def dcsn(self):
        """The decision perch: `stage.dcsn.builder.bwd` is the backward
        decision builder, `stage.dcsn.builder.policy` the policy builder.

        See `docs/Bellman-Sym/API/stage/01-the-stage.md` §2."""
        return PerchHandle(self, DECISION)

    @property
    def cntn(self):
        """The continuation perch, the last of the stage: no edge of the
        stage leaves it, so its `builder` refuses both directions with the
        reason.

        See `docs/Bellman-Sym/API/stage/01-the-stage.md` §2."""
        return PerchHandle(self, CONTINUATION)

    # --- the questions the stage answers and the layering call ---
    # Each name is the module function itself, so that the method and the
    # function are one object. Nothing binds them by `setattr`.

    variables = stage_answers.variables
    obligations = stage_answers.obligations
    diagnostics = stage_answers.diagnostics
    check_inputs = check_inputs
    math = property(denotations.denotation_of_stage)
    encoding = encoding
    tasks = tasks
    places = places

    bind = binding_verbs.bind
    supply = supply
    discard = discard
    result_record = property(result_record)

    # The former methods of the three layering steps. Each applies the
    # operator of its name and warns that `bind` is the call to write.
    calibrate = binding_verbs.former_method(binding_verbs.calibrate, __module__, __qualname__)
    methodize = binding_verbs.former_method(binding_verbs.methodize, __module__, __qualname__)
    configure = binding_verbs.former_method(binding_verbs.configure, __module__, __qualname__)

    def denote(self):
        """The record `math` answers, which is the read to use.

        See `docs/Bellman-Sym/API/stage/05-piece.md` §1."""
        return self.math

    def __dir__(self):
        """What a reader who completes `stage.` sees: the attributes and the
        public names of the class
        body, the verbs `view` and `list`, the tables `methods`, `par` and
        `settings`, the mapping `builder` and the three perches, the questions
        the stage answers about itself and the layering call `bind`, with
        Python's own protocol names beside them, as inspection lists them for
        every object. The stored record `_builders` is left out, as every
        private name is, and so are `denote`, the alternative of `math`,
        `places`, the former name of `tasks`, and the former methods of the
        layering steps, `calibrate`, `methodize` and `configure`."""
        protocol = {name for name in object.__dir__(self) if name.startswith("__")}
        unlisted = ("denote", *FORMER_QUERY_METHODS, *binding_verbs.FORMER_METHODS)
        return sorted(
            {field.name for field in dataclasses.fields(self) if not field.name.startswith("_")}
            | {
                name
                for name in vars(ElaboratedStage)
                if not name.startswith("_") and name not in unlisted
            }
            | protocol
        )

    # --- the printed description ---

    def __repr__(self):
        """The short form: `ElaboratedStage('cons', symbolic)` for a
        version with no binding; the stopping-point word `calibrated`,
        `methodized` or `specified` where the bindings present are an initial
        segment of the order calibration, methods, settings; else the bindings
        present in that order, `ElaboratedStage('cons', methods)`."""
        return f"ElaboratedStage({self.name!r}, {version_word(self)})"

    def __str__(self):
        """The stage's sheet (`inventory.stage_sheet`), in this order: the
        stage name and its source; the perches with the fields at each; the
        fields by role; the blocks in file order with their inputs and outputs
        as the author wrote them; the definitions table by kind; the two
        initial diagrams and the two builders graphs as present or refused,
        with a refusal's rule; one status line per binding, an absent binding
        naming the call that supplies it; and the directions of the two
        initial diagrams."""
        return stage_sheet(self)

    def __hash__(self):
        values = [
            (
                field.name,
                _comparable_graphs(stored(self, field.name))
                if field.name in GRAPH_RECORDS
                else _compared_value(self, field.name),
            )
            for field in dataclasses.fields(self)
        ]
        return hash(canonical_text(tuple(values)))

    @comparison_answered_once
    def __eq__(self, other):
        if type(self) is not type(other):
            return NotImplemented
        for field in dataclasses.fields(self):
            left, right = _compared_value(self, field.name), _compared_value(other, field.name)
            if field.name in GRAPH_RECORDS:
                left, right = _comparable_graphs(left), _comparable_graphs(right)
            if not values_equal(left, right):
                return False
        return True

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name:
            raise TypeError(f"ElaboratedStage.name must be a non-empty string; got {self.name!r}")
        for attribute, expected in (("initial", InitialDiagrams), ("_builders", Builders)):
            if not isinstance(stored(self, attribute), expected):
                raise TypeError(
                    f"ElaboratedStage.{attribute} must be a {expected.__name__} record holding "
                    f"{' and '.join(expected.MEMBERS)}; got "
                    f"{type(stored(self, attribute)).__name__}"
                )
        table = stored(self, "definitions")
        if not isinstance(table, Mapping) or not all(
            isinstance(value, Definition) and key == value.identity for key, value in table.items()
        ):
            raise TypeError(
                "ElaboratedStage.definitions must be an ordered "
                "mapping from each identity to its Definition record"
            )
        if not isinstance(self.bindings, Bindings):
            raise TypeError(
                "ElaboratedStage.bindings must be a Bindings "
                f"record; got {type(self.bindings).__name__}"
            )
        # A record `replace_stage` passes from a constructed version is held
        # as it is. A constructed version holds each stored record in its
        # frozen form, made by its constructor (`ElaboratedStage.__post_init__`),
        # by the copier (`copy_native`) or read back by the standard pickle, so
        # the record is not frozen again.
        for attribute in GRAPH_RECORDS:
            record = stored(self, attribute)
            if not passed_from_version(record):
                object.__setattr__(self, attribute, freeze_native(record))
        # A definitions table so passed is held as a new read-only mapping
        # of the same records.
        object.__setattr__(
            self,
            "definitions",
            MappingProxyType(dict(table))
            if passed_from_version(table)
            else freeze_native(dict(table)),
        )
        for attribute in _MAPPINGS:
            held = getattr(self, attribute)
            # a version built from another version is given that version's own
            # provenance and metadata records, whose mappings are
            # already frozen
            check_frozen_mapping(attribute, _frozen_mapping_of(held))
        # The stored mapping is `freeze` of the argument: a fresh proxy over a
        # fresh dict, so the dict beneath the attribute is private to this
        # object. A frozen dataclass assigns a field during construction
        # through `object.__setattr__`, the form the dataclasses module itself
        # uses in the `__init__` it generates. `provenance` is then held as the
        # record that prints its path and its digest and holds its six keys, so
        # that a bare `stage.provenance` does not print the stage file.
        for attribute in _MAPPINGS:
            held = getattr(self, attribute)
            frozen = freeze(_frozen_mapping_of(held))
            if attribute == "provenance":
                single = isinstance(held, Provenance) and held._single_in_trellis
                record = Provenance(frozen, _single_in_trellis=single)
            else:
                record = Metadata(frozen)
            object.__setattr__(self, attribute, record)


def make_sem_ontology(term, spans):
    """The `ElaboratedStage` of the stage that `term`, the parsed AST of a
    stage file or of its union with its additions, describes, with the span
    table `spans` of its parse, or None for a decoded term: the stage with the
    attributes `construction.stage_fields` constructs, which states the pipeline
    and its refusals, read by `levels.construct`, with every typing entry
    resolved to its task (`places.typings`) and the
    components checked against the catalogue's rows
    (`components.check_components`), so that an entry that names no task,
    types a component twice, omits a keyword its row requires or writes a
    grid the task does not admit is refused where the stage is made. A
    handler entry inside the task of another handler is bound with a warning
    (`places.warn_of_nested_handlers`), and so are a method entry that writes a
    former name (`places.warn_of_former_names`) and a constant that a header
    types `!vlu` (`places.warn_of_constants_typed_as_values`)."""
    return checked_stage(term, spans, pending_settings=False)


def checked_stage(term, spans, *, pending_settings, warned=()):
    """Construct the level and check its entries at the given step. With
    `pending_settings`, a setting that a grid, a method entry or a handler
    entry reads may still be declared by a methods file, unless the stage
    file already uses its name, and the methods step checks it. A handler
    entry inside the task of another handler is bound with a warning, once
    for each construction (`places.warn_of_nested_handlers`), and so are a
    method entry that writes a former name (`places.warn_of_former_names`)
    and a constant that a header types `!vlu`, except the names in `warned`
    (`places.warn_of_constants_typed_as_values`)."""
    stage = ElaboratedStage(**construct(ElaboratedStage, term, spans))
    entries = typings(stage, spans)
    warn_of_nested_handlers(stage, entries, spans)
    warn_of_former_names(stage, entries, spans)
    warn_of_constants_typed_as_values(stage, term, spans, warned=warned)
    occupied_names = None
    if pending_settings and any(
        entry.component in ("grid", "method", "handler") for entry in entries
    ):
        fields, _ = fields_of(stage)
        # A law declares each of its shocks even when no builder draws it.
        shocks = {name for subjects in _distribution_subjects(stage) for name in subjects}
        occupied_names = file_definition_names(term).union(
            RESERVED_TAILS, shocks, (identity.field for identity in fields)
        )
    check_components(stage, occupied_names=occupied_names)
    return stage


# The questions the stage answers about itself, each a method of the same
# name; a question about one piece, a query that takes a box among them, is a
# method of that piece and of no stage.
QUERY_METHODS = (
    "variables",
    "obligations",
    "diagnostics",
    "tasks",
    "encoding",
)


# The former name of a question the stage answers about itself, which still
# answers with a warning: `places`, for `tasks`.
FORMER_QUERY_METHODS = ("places",)


# the two verbs of the stage itself, its record `math`, and its three tables,
# read as properties: the bound methods, the parameters and the settings; and
# the layering call
STAGE_VERBS = ("view", "list", "math", "methods", "par", "settings")
BINDING_VERBS = ("bind",)


# The entries of a refusal's diagnostic that place it in a file; two stages
# built from one text, with and without positions, are equal.
_POSITION = ("file", "line", "column", "end_line", "end_column")


def _comparable_graphs(record):
    """The members of a stored graph record as equality reads them: a refusal
    without its position."""
    return {
        name: (
            Refusal(
                reason=value.reason,
                diagnostic={
                    key: item for key, item in value.diagnostic.items() if key not in _POSITION
                },
            )
            if isinstance(value, Refusal)
            else value
        )
        for name in record.MEMBERS
        for value in (getattr(record, name),)
    }


def _compared_value(stage, attribute):
    """The value of one attribute as equality and hashing read it: the record
    for the three of `STORED`, the attribute itself for the rest."""
    return stored(stage, attribute) if attribute in STORED else getattr(stage, attribute)


# The mapping attributes of a stage, always a read-only mapping.
_MAPPINGS = ("metadata", "provenance")


def _frozen_mapping_of(held):
    """The read-only mapping beneath one of the two mapping attributes: the
    `entries` of a `Provenance` or `Metadata` record, and otherwise `held`."""
    return held.entries if isinstance(held, (Provenance, Metadata)) else held
