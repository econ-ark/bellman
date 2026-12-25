"""The construction of a stage from its source record, the mapping
`load_stage` returns, or from a text and its origin; the span table of a
text; and `Stage`, one stage through its four levels.

The methods of a record are its additions, the `.bl` methods files of the
stage, each as its text and its origin.
"""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from copy import copy
from hashlib import sha256
from traceback import clear_frames
from types import MappingProxyType
from typing import NamedTuple

from lark.exceptions import LarkError

from bellman.native.frozen import freeze
from bellman.native.hypergraphs import copy_native
from bellman.native.provenance import grammar_versions, source_description
from bellman.native.versions import replace_stage
from bellman.refusals import ConstructionError, FactoryError
from bellman.stage.binding_verbs import (
    TRELLIS_FUNCTIONS as TRELLIS_FUNCTIONS,
)
from bellman.stage.binding_verbs import (
    bind_in_place_of,
    calibrate,
    configure,
    configured_version,
    former_name,
    methodize,
    refusal_of_layer,
    refuse_trellis_step,
)
from bellman.stage.construction import placed_declarations
from bellman.stage.elaborated import checked_stage
from bellman.stage.levels import (
    addition_records,
    methods_location,
    methods_source,
    supplies_addition,
)
from bellman.stage.places import (
    constants_typed_as_values,
    typings_of_constants_as_values,
    warn_of_constants_typed_as_values,
)
from bellman.stage.sources import LAYERS
from bellman.syntax.lower import parse_with_spans
from bellman.syntax.parse import syntax_refusal
from bellman.syntax.union import union
from bellman.syntax.vocabulary import spelled_name
from bellman.typing.line_unknowns import INPUT

# --- the stage of a record and the symbolic stage of a text ---


def elaborate_stage(record, *, bind=True):
    """The stage of one source record, the mapping `load_stage` returns: its
    text parsed and constructed at its origin and, where `bind` is true, as
    it is by default, every source the record supplies bound: its methods
    with the text, then its parameters, then its settings. The additions
    the record holds under `methods`, each its text and its origin, are
    unioned with the stage text before the construction
    (`construct_stage`), so that the elaborator reads their entries and
    lines as the stage file's own; a non-empty
    `calibration` is bound as `calibrate` binds it and a non-empty `settings`
    as `configure` binds it. An empty source is no source: the record
    `load_stage` returns for a stage file alone, whose calibration and
    settings are `{}` and whose methods are `[]`, answers the symbolic stage,
    and so does any record with `bind=False`, whose additions are left out
    with the other sources. Each binding is made by its operator, and the
    settings by `configured_version`, the inner form of `configure`; each
    returns a new version holding the records of the one before, and the
    last is copied by `copy_native`; its provenance records the additions
    read and the bindings as the operators record them. Reads no file. A
    path string, or a mapping that is no record, is refused under
    `record-shape`; a `bind` that is not True or False is refused; a source
    is refused as its operator refuses it.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §1."""
    if type(bind) is not bool:
        raise TypeError(
            f"elaborate_stage: bind is {bind!r}, which is not True or False; bind says whether "
            "the sources the record supplies are bound; write bind=False for the symbolic "
            "stage, or leave bind out to bind them"
        )
    source = stage_text_of(record)
    additions = source.additions if bind else ()
    version = _initial_level(record, source, additions, with_additions=bind)
    # the construction with additions leaves out the constants of the file
    if additions and constants_typed_as_values(version):
        warn_of_constants_typed_as_values(version, *_parsed(source.text, source.origin))
    if bind:
        # each source the record supplies, by its operator, and the settings
        # by the inner form of `configure`; an empty source binds nothing
        if record["calibration"]:
            version = calibrate(version, record["calibration"])
        if record["settings"]:
            version = configured_version(version, record["settings"], files=settings_files(record))
    return copy_native(version)


def _initial_level(record, source, additions, *, with_additions):
    """The constructed level with the provenance of the supplied record."""
    return stage_occurrence(
        record,
        construct_stage(source.text, source.origin, additions),
        address="record",
        version_record=grammar_versions(),
        with_additions=with_additions,
    )


def settings_files(record):
    """The settings files whose keys supplied a record's merged settings, in
    the order they were merged, each by its path, as the record's provenance
    lists them under `source_lists`. An entry without a path, such as a fill
    given at the call, is left out."""
    lists = record.get("provenance", {}).get("source_lists", {})
    return tuple(entry["path"] for entry in lists.get("settings", ()) if "path" in entry)


def elaborate_text(text, origin):
    """The symbolic stage of a stage text with `origin` recorded as its
    source, as `elaborate_stage` builds it from the record of the text with
    empty calibration, settings and methods sources: the one reader of a text
    that the dossier, the refusal catalogue and the command line elaborate.
    Its methods are the empty list, no addition, described as every empty
    source is described (`levels.methods_source`)."""
    return elaborate_stage(
        {
            "stage": {"text": text, "origin": origin},
            "calibration": {},
            "settings": {},
            "methods": [],
        }
    )


# --- the stage text of a record ---

_REQUIRED = ("stage", "calibration", "settings", "methods")


class Addition(NamedTuple):
    """One addition of a source record: the text of a methods file, its
    origin and the SHA-256 digest of the text."""

    text: str
    origin: str
    digest: str


class StageText(NamedTuple):
    """The stage text of a source record: the text, its origin, the SHA-256
    digest of the text, the provenance entries the record supplies, and the
    additions the record holds under `methods`, in order."""

    text: str
    origin: str
    digest: str
    supplied: Mapping
    additions: tuple = ()

    @property
    def construction(self):
        """What the construction of the record depends on: the digest and the
        origin of the stage text and those of each addition, by which two
        records that construct one stage are told to."""
        return (self.digest, self.origin) + tuple(
            (addition.digest, addition.origin) for addition in self.additions
        )


def stage_text_of(record, address="record"):
    """The `StageText` of a source record, the mapping `load_stage` returns.
    Refused under `record-shape` where the record is a path string or no
    mapping, lacks a field, holds a field of the wrong form, writes its stage
    as a path, supplies a location or a digest that disagrees with its
    source, or holds under `methods` anything but the additions `load_stage`
    reads, each the text and the origin of a methods file."""
    if not isinstance(record, Mapping):
        what = (
            f"the path string {record!r}"
            if isinstance(record, str)
            else f"a {type(record).__name__}"
        )
        raise FactoryError(
            f"{what} is no record; a record is the mapping load_stage returns, holding the "
            "stage's text and origin and its three mappings",
            rule="record-shape",
            address=address,
            written=repr(record)[:80],
            write="elaborate_stage(load_stage(path))",
        )
    missing = sorted(name for name in _REQUIRED if name not in record)
    unknown = sorted(record.keys() - set(_REQUIRED) - {"label", "provenance"})
    if missing or unknown:
        parts = []
        if missing:
            parts.append(
                f"holds no {' or '.join(filter(None, (', '.join(missing[:-1]), missing[-1])))} "
                f"field{'s' if len(missing) > 1 else ''}"
            )
        if unknown:
            parts.append(
                f"holds the field{'s' if len(unknown) > 1 else ''} "
                f"{' and '.join(filter(None, (', '.join(unknown[:-1]), unknown[-1])))}, which no "
                f"record has"
            )
        raise FactoryError(
            f"the record {' and '.join(parts)}",
            rule="record-shape",
            address=address,
            written=", ".join(sorted(record)),
            write="a record with stage, calibration, settings "
            "and methods, and optionally label and provenance",
        )
    for name in ("calibration", "settings", "provenance"):
        if not isinstance(record.get(name, {}), Mapping):
            raise FactoryError(
                f"{name} must be a mapping",
                rule="record-shape",
                address=f"{address}.{name}",
                written=repr(record[name])[:80],
                write=f"{name}: {{...}}",
            )
    # the methods of a record are its additions, read by `load_stage`: a list
    # of them, each its text and its origin, or an empty mapping for none
    methods = record["methods"]
    if isinstance(methods, Mapping) and not methods:
        methods = ()
    if not isinstance(methods, (list, tuple)):
        raise FactoryError(
            "methods holds the additions load_stage read, a list of the text and the origin of "
            "each; a verb of the factory reads no file",
            rule="record-shape",
            address=f"{address}.methods",
            written=repr(record["methods"])[:80],
            write="elaborate_stage(load_stage(path, additions)), or methods: []",
        )
    if "label" in record and not isinstance(record["label"], str):
        raise FactoryError(
            "label must be a string",
            rule="record-shape",
            address=f"{address}.label",
            written=repr(record["label"]),
            write="label: <text>",
        )
    source = record["stage"]
    if isinstance(source, str):
        raise FactoryError(
            f"stage is the path string {source!r}; a verb of the factory reads no file, and the "
            "record holds the text",
            rule="record-shape",
            address=f"{address}.stage",
            written=source,
            write="elaborate_stage(load_stage(path))",
        )
    if (
        not isinstance(source, Mapping)
        or set(source) != {"text", "origin"}
        or not isinstance(source["text"], str)
        or not isinstance(source["origin"], str)
        or not source["origin"]
    ):
        raise FactoryError(
            "stage requires exactly text and origin, both strings",
            rule="record-shape",
            address=f"{address}.stage",
            written=repr(source)[:80],
            write="stage: {text: <the file's text>, origin: <its path>}",
        )
    text, origin = source["text"], source["origin"]
    digest = sha256(text.encode("utf-8")).hexdigest()
    additions = []
    for number, addition in enumerate(methods, 1):
        if (
            not isinstance(addition, Mapping)
            or set(addition) != {"text", "origin"}
            or not isinstance(addition["text"], str)
            or not isinstance(addition["origin"], str)
            or not addition["origin"]
        ):
            raise FactoryError(
                f"addition {number} requires exactly text and origin, both strings",
                rule="record-shape",
                address=f"{address}.methods",
                written=repr(addition)[:80],
                write="methods: [{text: <the methods file's text>, origin: <its path>}]",
            )
        additions.append(
            Addition(
                addition["text"],
                addition["origin"],
                sha256(addition["text"].encode("utf-8")).hexdigest(),
            )
        )
    supplied = record.get("provenance", {})
    location = {name: supplied[name] for name in ("path", "origin") if name in supplied}
    if location and location != {"origin": origin}:
        raise FactoryError(
            f"the supplied module location {location!r} does not match the stage source "
            f'{{"origin": {origin!r}}}',
            rule="record-shape",
            address=f"{address}.provenance",
            written=repr(location),
            write=f"origin: {origin!r}, or no location in the provenance",
        )
    if "sha256" in supplied and supplied["sha256"] != digest:
        raise FactoryError(
            "the supplied module hash disagrees with the text read",
            rule="record-shape",
            address=f"{address}.provenance",
            written=supplied["sha256"],
            write=f"sha256: {digest}, or no sha256 in the provenance",
        )
    return StageText(
        text=text, origin=origin, digest=digest, supplied=supplied, additions=tuple(additions)
    )


# --- the stage occurrence and the construction of a text ---


def stage_occurrence(
    record, initial, *, address, version_record, position=None, with_additions=True
):
    """The version of `initial`, the stage the record's text constructs, whose
    provenance holds the record's own entries (its `source_lists` among them,
    unread), the origin, the text, the digest, the description of each of
    its three sources under `sources`, the `versions` record given, the
    record's `label` and `position` where given, and, where `with_additions`
    is true, the path, the digest and the text of each addition the record
    holds under `additions`, the additions `initial` was constructed with;
    `elaborate_stage(record, bind=False)` constructs the text alone and
    records none. The caller copies it with `copy_native`, so that no two
    positions share a version. The recorded position is an address in the
    trellis diagram, not an input to the stage operator."""
    source = stage_text_of(record, address)
    text, origin, digest, supplied = source.text, source.origin, source.digest, source.supplied
    read = tuple((addition.text, addition.origin) for addition in source.additions)
    sources = {
        name: source_description(
            methods_source(record[name]) if name == "methods" else record[name],
            supplied.get(name) or (methods_location(read) if name == "methods" else None),
        )
        for name in ("methods", "settings", "calibration")
    }
    provenance = {
        **supplied,
        "origin": origin,
        "text": text,
        "sha256": digest,
        "sources": sources,
        "versions": version_record,
    }
    if with_additions and read:
        provenance["additions"] = addition_records(read)
    if position is not None:
        provenance["position"] = position
    if "label" in record:
        provenance["label"] = record["label"]
    return replace_stage(initial, provenance=freeze(provenance))


def construct_stage(text, origin, additions=()):
    """The stage a text constructs at `origin`, with the `additions`, each an
    `Addition`, unioned into it in order, or its refusal: a text the parser
    or the lowering cannot read is refused under `syntax` in its own file,
    the union refuses as `bellman.syntax.union` refuses, and the construction
    reads the one term. With `additions=None` the declared level awaits
    the declarations of the settings that its grids, its method entries and
    its handler entries read, which the methods step checks. With additions,
    the construction does not warn of a constant that the stage file itself
    types `!vlu`: the construction of the declared level warns of it, and
    `elaborate_stage` where it constructs none. An exception of no refusal
    class, a `ValueError` the lowering raises on a defect of its own among
    them, is an internal failure and passes through under no rule. The frames
    of the parser and the construction are cleared, so that no refusal holds
    a parsed AST."""
    parsed = unioned = None
    try:
        files = [(text, origin), *((each.text, each.origin) for each in (additions or ()))]
        parsed = [_parsed(held_text, held_origin) for held_text, held_origin in files]
        try:
            unioned = union(parsed[0], parsed[1:])
            return checked_stage(
                unioned.term,
                unioned.spans,
                pending_settings=additions is None,
                warned=typings_of_constants_as_values(parsed[0].term) if additions else (),
            )
        except ConstructionError as error:
            if error.file is None:
                error.file = origin
            raise
    except Exception as error:
        # Completed parser and builder frames can otherwise retain their ASTs.
        pending, seen = [error], set()
        while pending:
            current = pending.pop()
            if id(current) in seen:
                continue
            seen.add(id(current))
            clear_frames(current.__traceback__)
            pending.extend(
                value for value in (current.__cause__, current.__context__) if value is not None
            )
        raise
    finally:
        parsed = unioned = None


# --- the spans of a text, and the binding of a stage from a record ---


def source_spans(text, origin):
    """The span table of a stage text: a read-only mapping from the address
    of each authored item to its `SourceSpan`, the file as `origin` names
    it, the line and the column of the item's first character and those
    just after its last, counted from one, the column in code points
    (`bellman.syntax.lower.parse_with_spans`). A top-level item is
    addressed by its position among the file's top-level items, counted
    from one, or, where it is a block whose header writes an id, by that
    id. An item inside a block is addressed under the block's address:
    `<block>.<id>` where its annotation or its header writes an id,
    `<block>.<label>` where a nested block's header writes a label and no
    id, and `<block>.<n>` otherwise, n its position in the block's body,
    counted from one (`bellman.syntax.lower.item_addresses`). After the
    authored items, the table holds the place of each side of a block
    header, `<block>.in` and `<block>.out`, each field the side lists,
    `<block>.in.<field>`, and each component of that field's typing,
    `<block>.in.<field>.domain`, `.role` and `.perch`. A text the
    parser or the lowering cannot read is refused as `elaborate_text`
    refuses it, under the rule `syntax` at the refused position, so that an
    editor marks one place for the spans and for the elaboration."""
    return _parsed(text, origin).spans


def _parsed(text, origin):
    """The parsed file of a stage text, its term and its span table; a text the
    parser or the lowering cannot read is refused under the rule `syntax`."""
    try:
        return parse_with_spans(text, filename=origin)
    except (LarkError, ConstructionError) as error:
        refusal = syntax_refusal(error, text, origin)
        clear_frames(error.__traceback__)
    raise refusal from None


class HeaderField(NamedTuple):
    """The field one listing of a block header names: its `identity`, whose
    `perch` is the perch at which the language places the listing, and its
    `role`, as the fields table of the stage gives both."""

    identity: object
    role: str


def header_fields(text, origin):
    """The variable each listing of the block headers of a stage text names: a
    read-only mapping from the address the span table gives the listing,
    `<block>.in.<field>` or `<block>.<label>.out.<field>` (`source_spans`),
    to its `HeaderField`, in the order of the text. The declaration pass
    reads and checks the top-level items and the block headers and places
    each listing, as it does when a stage is constructed
    (`bellman.stage.construction.placed_declarations`); no line of a block
    is typed and no graph is built. A text whose construction is refused in
    a line of a block therefore still answers its headers. A constant that
    a backward block takes in at the continuation perch, and that a forward
    block lists among its inputs, is answered at the continuation perch on
    both headers. A text the parser or the lowering cannot read is refused
    under the rule `syntax`, and a text the declaration pass refuses up to
    the placing of its headers is refused as `elaborate_text` refuses it."""
    term, spans = _parsed(text, origin)
    try:
        declarations, _, _ = placed_declarations(term, spans)
    except ConstructionError as error:
        if error.file is None:
            error.file = origin
        raise
    return MappingProxyType(
        {
            f"{listing.address}.{'in' if listing.side == INPUT else 'out'}."
            f"{spelled_name(listing.stem, listing.mark)}": HeaderField(
                listing.wire_type, declarations.field_roles[listing.stem]
            )
            for listing in declarations.listings
        }
    )


# --- one stage through its four levels ---

# The levels of a stage in the order they are made, and the layer that the
# step to each level after the first binds.
_LEVELS = ("declared", "parameterized", "methodized", "settingized")
_LAYER = dict(zip(_LEVELS[1:], LAYERS))
# the former names of two levels, each with its present name
_FORMER_LEVELS = {"calibrated": "parameterized", "configured": "settingized"}


class Stage:
    """One stage through its levels, `declared`, `parameterized`,
    `methodized` and `settingized`: each an `ElaboratedStage`, and each an
    attribute once it is made. The constructor elaborates the stage text of
    `record`, the mapping `load_stage` or a recipe returns, alone. The
    settings that its grids, its method entries and its handler entries
    read are checked at methodization. The constructor then takes
    every step through the last nonempty source of the record, each by its
    operator. `bind` takes the next step: it binds
    its source to the latest level (`ElaboratedStage.bind`), keeps the stage
    returned as the next level, so that no level is changed, and returns
    this object. The three steps bind the parameters, the methods and the
    settings, in that order, each once, and none is left out: a stage with
    nothing to bind at a step takes the empty source, `bind({})` or
    `bind([])`. Every other read goes to the latest level: `stage.builder`,
    `stage.cntn["V"]`, `stage.par`, `stage.view()`. The former methods of
    the steps, `calibrate`, `methodize` and `configure`, and the former names
    of two levels, `calibrated` and `configured`, answer with a warning.

    See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §1."""

    def __init__(self, record):
        # the three sources of the record, each bound by its operator, and
        # the settings with the files that place a refused setting
        steps = (
            (bool(record["calibration"]), lambda level: calibrate(level, record["calibration"])),
            (
                supplies_addition(record["methods"]),
                lambda level: methodize(level, record["methods"]),
            ),
            (
                bool(record["settings"]),
                lambda level: configured_version(
                    level, record["settings"], files=settings_files(record)
                ),
            ),
        )
        held = [index for index, (supplied, _) in enumerate(steps) if supplied]
        source = stage_text_of(record)
        levels = [copy_native(_initial_level(record, source, None, with_additions=False))]
        for _, step in steps[: held[-1] + 1 if held else 0]:
            levels.append(step(levels[-1]))
        object.__setattr__(self, "_levels", dict(zip(_LEVELS, levels)))

    def bind(self, source, *, files=None):
        """Bind the next layer of a standalone Stage and return the Stage.

        A stored occurrence names the trellis function for its next layer.
        See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §1.
        """
        levels = self._levels
        latest = levels[self._latest()]
        refuse_trellis_step(latest)
        made = latest.bind(source, files=files)
        # a new mapping, so that a copy of this object keeps the levels it was
        # copied with
        object.__setattr__(self, "_levels", {**levels, _LEVELS[len(levels)]: made})
        return self

    def calibrate(self, calibration_source):
        """The parameterization step under its former name: the operator
        `calibrate` on the declared level, with a warning that `bind` is the
        call to write.

        See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §1.5."""
        return self._former_step("parameters", calibrate, calibration_source)

    def methodize(self, additions):
        """The methodization step under its former name: the operator
        `methodize` on the parameterized level, with a warning that `bind`
        is the call to write.

        See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §1.5."""
        return self._former_step("methods", methodize, additions)

    def configure(self, settings_source):
        """The settingization step under its former name: the operator
        `configure` on the methodized level, with a warning that `bind` is
        the call to write.

        See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §1.5."""
        return self._former_step("settings", configure, settings_source)

    def _former_step(self, layer, operator, source):
        """Bind the next layer of a standalone Stage under its former name."""
        levels = self._levels
        latest = levels[self._latest()]
        refuse_trellis_step(latest)
        refused = refusal_of_layer(latest, layer)
        if refused:
            raise ValueError(refused)
        warnings.warn(bind_in_place_of(operator), FutureWarning, stacklevel=3)
        made = operator(latest, source)
        object.__setattr__(self, "_levels", {**levels, _LEVELS[len(levels)]: made})
        return self

    def supply(self, objects=None, *, record=None):
        """Attach the objects to the latest level, as
        `ElaboratedStage.supply` attaches them, and return this object.

        See `docs/Bellman-Sym/11-solutions-at-the-perches.md` §1."""
        self._levels[self._latest()].supply(objects, record=record)
        return self

    def discard(self, *keys):
        """Release supplied objects from the latest level, as
        `ElaboratedStage.discard` releases them, and return this object.

        See `docs/Bellman-Sym/11-solutions-at-the-perches.md` §1."""
        self._levels[self._latest()].discard(*keys)
        return self

    def _latest(self):
        """The name of the level made last."""
        return next(reversed(self._levels))

    def __copy__(self):
        """A standalone Stage whose copied levels have no position."""
        other = object.__new__(type(self))
        levels = {}
        for name, level in self._levels.items():
            copied = copy(level)
            if "position" in copied.provenance:
                provenance = {
                    key: value for key, value in copied.provenance.items() if key != "position"
                }
                copied = replace_stage(copied, provenance=freeze(provenance))
            levels[name] = copied
        object.__setattr__(other, "_levels", levels)
        return other

    def __getattr__(self, name):
        """A level by its name, and any other public name as the latest
        level answers it. A level not made is no attribute. A former name of
        a level, `calibrated` or `configured`, answers as its present name,
        with a warning at the line that reads it where the level is made."""
        if name.startswith("_"):
            raise AttributeError(name)
        former = name if name in _FORMER_LEVELS else None
        name = _FORMER_LEVELS.get(name, name)
        levels, latest = self._levels, self._latest()
        if name not in _LEVELS:
            return getattr(levels[latest], name)
        if name in levels:
            if former:
                warnings.warn(
                    former_name(f"stage.{former}", f"stage.{name}"), FutureWarning, stacklevel=2
                )
            return levels[name]
        formerly = f", formerly {former}" if former else ""
        raise AttributeError(
            f"stage {levels[latest].name!r} holds no {name} level{formerly}; "
            f"stage.bind({_LAYER[name]}) makes it, once the steps before it are taken"
        )

    def __setattr__(self, name, value):
        raise AttributeError(f"Stage.{name} is not assigned: a level is made by bind")

    def __getitem__(self, key):
        """The address of the variable that `key` names on the latest
        level, `stage["V[<]"]`."""
        return self._levels[self._latest()][key]

    # Defining subscription must not enable Python's sequence iteration.
    __iter__ = None

    def __dir__(self):
        """The public names of the latest level and the levels made."""
        return sorted(set(dir(self._levels[self._latest()])) | set(self._levels))

    def __eq__(self, other):
        if not isinstance(other, Stage):
            return NotImplemented
        return self._levels == other._levels

    __hash__ = None

    def __repr__(self):
        """The short form, `Stage('cons', parameterized)`: the stage name
        and the level made last."""
        latest = self._latest()
        return f"Stage({self._levels[latest].name!r}, {latest})"

    def __str__(self):
        """The sheet of the latest level."""
        return str(self._levels[self._latest()])


# The former name allows objects stored under that name to load.
MakeStage = Stage


def latest_level(stage):
    """The level made last of a `Stage`, and any other object as it is:
    what a function that takes a stage object reads of either."""
    return stage._levels[stage._latest()] if isinstance(stage, Stage) else stage


def stage_of_levels(levels) -> Stage:
    """A stage holding a consecutive sequence of levels beginning with
    declared."""
    if not levels:
        raise ValueError("a stage requires a declared level")
    for index, name in enumerate(levels):
        if index >= len(_LEVELS) or name != _LEVELS[index]:
            raise ValueError(f"stage level {name!r} is out of order")
    stage = object.__new__(Stage)
    object.__setattr__(stage, "_levels", dict(levels))
    return stage


def levels_of(stage) -> dict:
    """A new dictionary of the levels of a stage in the order they were
    made."""
    if not isinstance(stage, Stage):
        raise TypeError(f"levels_of requires a Stage, got {type(stage).__name__}")
    return dict(stage._levels)


def at_latest_levels(value):
    """A trellis, period or sequence with each stage read at its latest
    level."""
    if isinstance(value, Stage):
        return latest_level(value)
    if isinstance(value, Mapping):
        if "periods" in value:
            return {**value, "periods": [at_latest_levels(period) for period in value["periods"]]}
        if "stages" in value:
            stages = {key: latest_level(stage) for key, stage in value["stages"].items()}
            return {**value, "stages": stages}
    if isinstance(value, (list, tuple)):
        return [at_latest_levels(item) for item in value]
    return value
