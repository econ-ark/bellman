"""One version of a stage: the base class `StageVersion`, the answers kept for
a version and those it passes on, the base class of the handles that address
a piece of a version, the accessor of its stored records, the making of the
next version, and `WorkingStage`, the stage while it is constructed.

A version is one `ElaboratedStage`. A binding operator makes a new version
and leaves the version it is called on unchanged.
"""

from __future__ import annotations

import dataclasses
from contextvars import ContextVar
from functools import cached_property
from types import MappingProxyType

from bellman.native.hypergraphs import BellmanHypergraph

# The answers a version passes on to a version made from it, by
# `hypergraphs.copy_native` or by `replace_stage`, named by the first entry of
# the key the query keeps them under. Each is determined by the definitions
# table and the stored graphs, which a change of the bindings or the
# provenance leaves unchanged, and by answers of this set; an answer that
# reads a binding or the provenance is computed again: `obligations` and a
# graph's `record`
# read the calibration, and `spans` the text the provenance holds.
CARRIED = frozenset(
    (
        "table",  # the construction table: `fold_stage` reads the definitions table and the blocks
        "wire_table",  # the wire table: the sorts of the wires, the blocks and the declared sets
        # of the parameters, with the table
        "graph",  # one graph at a grain: the stored graph, or the graph the wire table builds at
        # that grain
        "bubble",  # one piece at a grain: the interior of a box of a graph, which the wire table
        # builds
        "places",  # every box of the graphs at every grain, with where it stands
        "diagnostics",  # nine answers about the completeness of the stage: from the block
        # headers, their lines and the stored builders graphs
        "wire-expression",  # what a wire denotes: its producer's row in the wire table and
        # the definitions
        "wire-rules",  # the rules the operation writing a wire declares on it, from that row
        "wire-lines",  # the lines an unnamed input of a solve is made from, from the rows
        "wire carrier",  # a wire's mathematical carrier: the declared sets of its coordinates
        # and value
        "definition carrier",  # the carrier of a function or of a g or G segment:
        # the declared sets
        "selection",  # the conditional distribution an expectation selects: the declared
        # distributions and the row
    )
)


class StageVersion:
    """The base class of a constructed version of a stage; `ElaboratedStage`
    is its one subclass.

    It holds the cache of the answers a query derived from one version. The
    cache is an attribute of the version, so it is collected with the version
    and holds nothing of another version. It holds what a query reads, the
    construction table, the sorts of the wires, the definitions, the graphs
    of each grain and the conditions, and no object that holds the version,
    so that Python frees a version once nothing refers to it.

    A reader that must tell a constructed version from the stage under
    construction tests against this class.
    """

    @cached_property
    def _kept(self):
        """The answers kept for this version, by the key the query names."""
        # a `cached_property` writes into the instance dictionary, and a frozen
        # dataclass admits that
        return {}

    @cached_property
    def _attachments(self):
        """The supplied objects and run record of this occurrence."""
        return self.__dict__.setdefault("_attachments", {})

    def _carry(self, successor, copier):
        """Give `successor`, which holds the records of this one, the answers
        kept under `CARRIED`, copied by `copier`, the wire table made anew."""
        kept = self.__dict__.get("_kept")
        if not kept:
            return
        successor.__dict__["_kept"] = {
            copier(key): answer.for_version(successor, copier)
            if key == "wire_table"
            else copier(answer)
            for key, answer in kept.items()
            if (key if isinstance(key, str) else key[0]) in CARRIED
        }

    def __copy__(self):
        """A shallow standalone copy of this level without supplied results."""
        state = self.__getstate__()
        provenance = state["provenance"]
        if provenance._single_in_trellis:
            entries = {key: value for key, value in provenance.items() if key != "position"}
            state["provenance"] = type(provenance)(MappingProxyType(entries))
        copied = object.__new__(type(self))
        copied.__dict__.update(state)
        return copied

    def __getstate__(self):
        """What the standard pickle writes of a version and `copy.deepcopy`
        copies: the instance dictionary without kept answers or attachments.
        The wire table holds a weak reference to the version, which no
        pickle writes; the version read back computes its answers again when
        asked. The unpickler writes the dictionary back directly, as a frozen
        dataclass admits, so no `__setstate__` is needed."""
        return {
            name: value
            for name, value in self.__dict__.items()
            if name not in ("_kept", "_attachments")
        }


class _Handle:
    """What every navigation object of a version shares: it is made when it
    is asked for, so two of them for one piece of one version are two objects
    and must compare equal. Equality is the same version — the same object,
    not a stage equal to it — and the same piece of it."""

    def _addresses(self):
        raise NotImplementedError

    def __eq__(self, other):
        if type(self) is not type(other):
            return NotImplemented
        return self.version is other.version and self._addresses() == other._addresses()

    def __hash__(self):
        return hash((type(self).__name__, id(self.version), self._addresses()))


def kept_answer(stage, key, compute):
    """The answer of a query, kept for the version it is asked of, so that a
    query whose cost measurement shows to be high is computed once per
    version and the reader sees the same answer. A `WorkingStage` keeps no
    answer, since its graph changes while the stage is constructed."""
    if not isinstance(stage, StageVersion):
        return compute()
    kept = stage._kept
    if key not in kept:
        kept[key] = compute()
    return kept[key]


@dataclasses.dataclass(frozen=True, kw_only=True)
class WorkingStage:
    """The stage while it is constructed: what the fold, the construction of
    the graphs and the queries read of it before the stage object exists.
    `hypergraph` holds the builder boxes with their working `BlockData`;
    `field_sorts` the sort of every field wire (the fields and the shocks the
    block headers list, in first-listing order) and `sorts` the sort of every
    wire, the local aliases of the builders' interiors included;
    `parameter_sets` the declared set of every parameter as a retained term
    and `setting_sets` that of every setting, a top-level declaration of a
    methods file; `law_terms` every law by its
    subjects; `data` the working annotation, of
    which the constructed stage keeps only what no query answers. It is built
    once, after the typing call, and is read and not written by the fold and
    the construction of the graphs; a working stage exists only inside
    `make_sem_ontology` and is stored nowhere. A reader of a stage below
    `ElaboratedStage` reads it from this or from a `StageVersion`, the base of
    a constructed version."""

    name: str
    kind: str
    hypergraph: BellmanHypergraph
    data: dict
    field_sorts: dict
    sorts: dict
    parameter_sets: dict
    law_terms: dict
    setting_sets: dict = dataclasses.field(default_factory=dict)


# The two attributes holding the stored graphs: `initial`, the
# `InitialDiagrams` record, and `_builders`, the `Builders` record.
GRAPH_RECORDS = ("initial", "_builders")

# The five attributes whose stored value is a record of this version.
# Reading `definitions` or `initial` gives a navigation object of
# `pieces.py`, and reading `_builders`, `bindings` or `provenance` gives the
# record itself; the package reads each record with `stored`.
STORED = ("definitions",) + GRAPH_RECORDS + ("bindings", "provenance")


def stored(stage, attribute):
    """The record held under one of the five attributes of `STORED`: the
    definitions table, the initial diagrams, the builders graphs, the
    bindings or the provenance. Reading
    `definitions` or `initial` gives a navigation object of `pieces.py`, and
    this gives what it was built from; the package reads the builders record
    with this function and never through the attribute `_builders`. A
    `WorkingStage`, which holds its own values, answers with the value it
    holds.

    This is the one accessor of a stored record: the instance dictionary is
    the descriptor's own storage and is read here and nowhere else, and
    `vars` is read nowhere.
    """
    return (
        stage.__dict__[attribute] if isinstance(stage, StageVersion) else getattr(stage, attribute)
    )


def store(stage, attribute, value):
    """Hold `value` under one of the five attributes of `STORED`. The
    descriptor of `pieces.py` writes through this function, so that the
    instance dictionary is written in this module alone, as it is read here
    alone."""
    stage.__dict__[attribute] = value


def replace_stage(stage, **changes):
    """A new version of `stage` differing in the attributes named, built
    through the constructor as `dataclasses.replace` builds it; `stage` is
    left unchanged. The attributes of `STORED` are passed as the records
    `stored` reads under them, since reading `definitions` or `initial`
    gives a navigation object. Where `stage` is a constructed version, the
    constructor holds each record passed as it is, without freezing it again
    (`passed_from_version`). Where the changes name the bindings and the
    provenance alone, the new version holds the same frozen records and
    starts with the same answers of `stage` under the keys of `CARRIED`,
    with a wire table of its own. The new version holds no supplied
    object."""
    held = {name: stored(stage, name) for name in STORED if name not in changes}
    token = _PASSED.set(tuple(held.values()) if isinstance(stage, StageVersion) else ())
    try:
        successor = dataclasses.replace(stage, **held, **changes)
    finally:
        _PASSED.reset(token)
    if changes.keys() <= {"bindings", "provenance"}:
        stage._carry(successor, lambda value: value)
    return successor


# The stored records `replace_stage` passes from a constructed version, held
# while the constructor of the new version runs. It is a `ContextVar`, so
# that two constructions at once, in two threads or two tasks, each read
# their own.
_PASSED = ContextVar("bellman_records_passed", default=())


def passed_from_version(record):
    """Whether `record` is one of the stored records `replace_stage` passes
    from a constructed version to the version whose constructor is running.
    A constructed version holds each stored record in its frozen form, made
    by its constructor (`ElaboratedStage.__post_init__`), by the copier
    (`copy_native`) or read back by the standard pickle, so the record is not
    frozen again."""
    return any(record is held for held in _PASSED.get())


def same_records(left, right):
    """Whether two versions hold the very same stored records: the same two
    graph records, and definitions tables holding the same records under the
    same identities, as every version `replace_stage` makes from one version
    does."""
    if any(stored(left, name) is not stored(right, name) for name in GRAPH_RECORDS):
        return False
    first, second = stored(left, "definitions"), stored(right, "definitions")
    return len(first) == len(second) and all(
        a is b and first[a] is second[b] for a, b in zip(first, second)
    )


def carry_answers(source, version):
    """Give `version` the answers `source` kept under the keys of `CARRIED`,
    in place of those `version` kept, where the two versions hold the very
    same records (`same_records`), as `replace_stage` gives them to the
    version it makes (`StageVersion._carry`): the objects `source` holds, and
    a wire table made again for `version`. Those answers are determined by
    the records, so `version` would compute the same ones."""
    if same_records(source, version):
        source._carry(version, lambda value: value)
