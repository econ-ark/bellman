"""Supplied numerical objects and their run record on a stage."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np

from bellman.native.provenance import package_version
from bellman.native.records import values_equal
from bellman.refusals import ConstructionError
from bellman.stage.grains import graph_of
from bellman.stage.input_requirements import check_input_values, continuation_inputs
from bellman.stage.levels import layers_held
from bellman.stage.objects import _address, refuse_supplied, supplied_object
from bellman.stage.sources import LAYERS, TRELLIS_FUNCTIONS


@dataclass(frozen=True, eq=False)
class PopulationSample:
    """Observations with history identifiers, dates and weights."""

    values: object
    histories: tuple
    time: object
    weights: object
    branch: str | None = None
    path: str | None = None


@dataclass(frozen=True, eq=False)
class TransitionMatrix:
    """A single forward builder's matrix on the stated grids and measure."""

    matrix: object
    source_grid: object
    target_grid: object
    source_fields: tuple
    target_fields: tuple | Mapping
    allocation: str
    orientation: str
    measure: str

    @property
    def source_totals(self):
        """The mass sent from each point of the source grid."""
        return np.asarray(self.matrix).sum(axis=1 if self.orientation == "rows" else 0)


# the four forms of a key of `supply`, each with the object it takes
KEY_FORMS = (
    'V.func, a function or the whole value of a constant; V.d["a"].func, a derivative; '
    "V.var, a PopulationSample; a whole forward builder, "
    'stage.builder["dcsn_to_cntn"], a TransitionMatrix'
)


def supply(stage, objects=None, *, record=None):
    """Attach the objects of the mapping `objects` to this stage, which must
    hold its parameters, its methods and its settings, and return this
    stage. A key is the reading its object fills, as `KEY_FORMS` lists them;
    a key read on another version of the stage is matched by its identity
    and reading. A later supply passes the run record `record` of the first.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §5.2."""
    if stage.provenance.get("position") is not None:
        refuse_supplied(stage, "supply", "Use supply_trellis to attach at a trellis position.")
    return supply_at(stage, objects, record=record, verb="supply")


def supply_at(stage, objects, *, record, verb):
    """Check one submission and attach it to `stage`; `verb` is the operation
    called, which a refusal names."""
    _require_bindings(stage, verb)
    if objects is not None and not isinstance(objects, Mapping):
        refuse_supplied(stage, verb, "Supplied objects must be given in a mapping.")
    entries = {}
    for key, value in (objects or {}).items():
        stored = _stored_key(stage, key, verb)
        _check_object(stage, stored, value)
        if stored in entries:
            refuse_supplied(stage, str(stored[1]), "Two keys in the submission name one item.")
        entries[stored] = value
    if entries:
        _publish(stage, entries, _caller_record(stage, record, verb), verb)
    return stage


def discard(stage, *keys):
    """Release the supplied objects that `keys`, readings as `supply` takes
    them, name from this stage, and return this stage.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §5.2."""
    if stage.provenance.get("position") is not None:
        refuse_supplied(stage, "discard", "Use discard_trellis to discard at a trellis position.")
    discard_at(stage, keys, verb="discard")
    return stage


def discard_at(stage, keys, *, verb):
    """Remove the objects that `keys` name from `stage` and its run record."""
    held, stored = stage._attachments, {_stored_key(stage, key, verb) for key in keys}
    for key in stored:
        supplied_object(stage, key, str(key[1]))
    if stored:
        objects = {key: value for key, value in held["objects"].items() if key not in stored}
        record = MappingProxyType({**held["record"], **_continuation(stage, objects)})
        discarded = held.get("discarded", frozenset()) | stored
        held.update(objects=objects, discarded=discarded, record=record)


def supplied_matrix(builder):
    """Read the matrix of a whole forward builder."""
    key = _forward_key(builder)
    if key is None:
        raise AttributeError("tmat is defined on a whole forward builder")
    return supplied_object(builder.version, key, builder.box.name)


def result_record(stage):
    """The effective bindings and declared dependencies of the attached run.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §5.2."""
    return stage._attachments.get("record")


def carry_results(origin, target, trellis, checked, verb):
    """Give a private version of the same occurrence the run currently held;
    `verb` is the operation called, which a refusal names."""
    held = origin._attachments
    if held:
        check_trellis_results(origin, trellis, checked, verb)
        target._attachments.update(record=held["record"], objects=held["objects"])
        if "discarded" in held:
            target._attachments["discarded"] = held["discarded"]


def check_trellis_results(stage, trellis, checked, verb):
    """Check a supplied run once against the current trellis occurrences."""
    check = stage._attachments.get("check")
    if check is not None and check not in checked:
        change = check(trellis)
        if change is not None:
            refuse_supplied(stage, verb, f"Cannot reuse this run after a change to {change}.")
        checked.add(check)


def has_results(stage):
    """Whether the occurrence holds an attachment."""
    return "record" in stage._attachments


def record_trellis_dependencies(stage, check):
    """Keep the dependency check for carrying this run to another trellis."""
    stage._attachments["check"] = check


def require_same_run(stage, record, verb):
    """Refuse further supply to an occurrence holding a different run."""
    supplied = result_record(stage)
    if supplied is not None:
        _same_run(stage, supplied["submission"], _caller_record(stage, record, verb), verb)


def _require_bindings(stage, verb):
    """Refuse a stage that does not hold its three layers
    (`levels.layers_held`), naming each layer missing with the call that
    binds it, in the order the layers are bound: `stage.bind`, and the
    trellis function of the layer (`TRELLIS_FUNCTIONS`) for a level that
    records a trellis position. A stage that holds its settings takes no
    further layer by `bind`, so its sentence names `Stage(record)`."""
    held = layers_held(stage)
    missing = [layer for layer in LAYERS if layer not in held]
    if not missing:
        return
    message = (
        f"{verb} requires a stage with its parameters, its methods and its settings bound; "
        "this stage lacks"
    )
    if "settings" in held:
        refuse_supplied(
            stage,
            verb,
            f"{message} its {' and its '.join(missing)}, and no layer is bound after its "
            "settings; write Stage(record), which binds the sources of a record in order.",
        )
    if stage.provenance.get("position") is not None:
        calls = [
            f"its {layer} (write {TRELLIS_FUNCTIONS[layer]}(trellis, syntactic))"
            for layer in missing
        ]
    else:
        calls = [f"its {layer} (stage = stage.bind({layer}))" for layer in missing]
    refuse_supplied(stage, verb, f"{message} {' and '.join(calls)}.")


def _caller_record(stage, record, verb):
    """The supplied run metadata, with its containers held read-only."""
    if record is None:
        return None
    if not isinstance(record, Mapping):
        refuse_supplied(stage, verb, "A run record must be a mapping.")
    return _read_only(record)


def _read_only(value):
    """Copy metadata containers and retain the supplied objects."""
    if isinstance(value, Mapping):
        return MappingProxyType({key: _read_only(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(map(_read_only, value))
    return value


def _same_run(stage, prior, new, verb):
    """Refuse a later supply whose run record is not the first supply's."""
    if prior is None:
        message = (
            "The stage holds the objects of a supply that gave no run record, so it admits no "
            "later supply; supply every object in one call, or pass the same record, with a run "
            "name, at each call."
        )
        refuse_supplied(stage, verb, message)
    run = None if new is None else new.get("run")
    if not isinstance(run, str) or not run or not values_equal(prior, new):
        message = "A later supply passes the run record, with a run name, of the first."
        refuse_supplied(stage, verb, message)


def _publish(stage, entries, submitted, verb):
    """Publish the complete checked submission."""
    supplied = stage._attachments
    before = supplied.get("objects", {})
    if supplied:
        _same_run(stage, supplied["record"]["submission"], submitted, verb)
        if supplied.get("discarded", frozenset()) & entries.keys():
            refuse_supplied(stage, verb, "Use a fresh occurrence to replace a discarded result.")
    for key in before.keys() & entries.keys():
        if before[key] is not entries[key]:
            message = "A supplied object cannot replace the run's earlier object."
            refuse_supplied(stage, str(key[1]), message)
    objects = before | entries
    _sample_alignment(stage, objects)
    provenance = stage.provenance
    additions = provenance.get("additions", ())
    record = {
        "stage": stage.name,
        "position": provenance.get("position"),
        "source_digest": provenance.get("sha256"),
        "sources": provenance.get("sources"),
        "versions": provenance.get("versions"),
        "package_version": package_version(),
        "calibration": stage.bindings.calibration,
        "methods": tuple((entry["path"], entry["sha256"]) for entry in additions),
        "settings": stage.bindings.settings,
        **_continuation(stage, objects),
        "value_conditions": _check_values(stage, objects),
        "submission": submitted,
    }
    supplied.update(objects=objects, record=MappingProxyType(record))


def _continuation(stage, objects):
    """The entries `continuation` and `unattached_continuation` of the run
    record of `objects`: the supplied continuation inputs by name and the
    names of the others."""
    names = continuation_inputs(stage)
    held = {
        name: objects[key]
        for name, sort in names.items()
        if (key := ("func", sort.identity, None)) in objects
    }
    absent = tuple(name for name in names if name not in held)
    return {"continuation": MappingProxyType(held), "unattached_continuation": absent}


def _stored_key(stage, key, verb):
    """The stored key, `(reading, identity, coordinates)`, of the reading
    `key`, matched on `stage` by its identity and its reading; for a whole
    forward builder, `("tmat", name, None)`."""
    reading = getattr(key, "reading", None)
    if reading not in ("func", "d", "var"):
        return _matrix_key(stage, key, verb)
    try:
        target = _address(stage, key.identity)
        for point in key.coordinates:
            target = target.d[point.field]
        if reading != "var":
            target.func
    except (AttributeError, KeyError) as error:
        refuse_supplied(stage, str(key.identity), f"The key names nothing on this stage: {error}")
    # a sample is held under `val`, which `.val.num` reads
    return ("val" if reading == "var" else reading), key.identity, key.coordinates or None


def _matrix_key(stage, key, verb):
    """The stored key of the whole forward builder that `key` addresses, read
    on `stage` by the builder's name; any other key is refused."""
    name = getattr(getattr(key, "box", None), "name", None)
    try:
        builder = stage.builder[name]
    except (ConstructionError, KeyError, TypeError):
        message = f"A key of {verb} is the reading its object fills: {KEY_FORMS}. {key!r} is none."
        refuse_supplied(stage, verb, message)
    stored = _forward_key(builder)
    if stored is None:
        refuse_supplied(stage, name, "A transition matrix requires a whole forward builder.")
    return stored


def _forward_key(builder):
    """The identity of a whole builder of the stage's forward graph."""
    try:
        boxes = graph_of(builder.version, "builders", "forward").boxes
    except ConstructionError:
        return None
    if any(box is builder.box for box in boxes):
        return "tmat", builder.box.name, None
    return None


def _check_object(stage, stored, value):
    """Check an object against the reading its stored key names: a callable
    for a derivative, the rows of a sample and the grids of a matrix; a
    function is checked with the run (`_check_values`)."""
    reading, identity, _ = stored
    if reading == "d" and not callable(value):
        refuse_supplied(stage, str(identity), "A supplied derivative requires a callable.")
    if reading == "val":
        _check_sample(stage, str(identity), value)
    if reading == "tmat":
        _check_matrix(stage.builder[identity], value)


def _check_values(stage, objects):
    """Check functions and whole constants against their declarations."""
    values = {identity: value for (kind, identity, _), value in objects.items() if kind == "func"}
    if not values:
        return ()
    fields = stage.variables()
    written = {sort.identity: name for name, sort in continuation_inputs(stage).items()}
    entries, constants = [], {}
    for identity, value in values.items():
        function = _address(stage, identity).func.sort
        declaration = fields.get(identity, function)
        name = written.get(identity, str(identity))
        entries.append((name, declaration, function.coordinates, value))
        if declaration.constant:
            constants[identity] = value
    return check_input_values(stage, entries, constants, refuse=refuse_supplied)


def _check_sample(stage, where, sample):
    """Check that a sample's observations, histories, weights and dates can
    be read as rows: equal row counts and one identifier for each history."""
    if not isinstance(sample, PopulationSample) or sample.time is None:
        refuse_supplied(stage, where, "Supply a PopulationSample with a date.")
    try:
        values = np.asarray(sample.values)
        weights = np.asarray(sample.weights)
        dates = np.asarray(sample.time)
        histories = tuple(sample.histories)
        distinct = len(set(histories))
    except (TypeError, ValueError) as error:
        refuse_supplied(stage, where, f"The sample has invalid rows: {error}")
    if not values.ndim or weights.shape != values.shape[:1] or len(histories) != len(values):
        refuse_supplied(stage, where, "Observations, histories and weights need equal row counts.")
    if dates.ndim > 1 or (dates.ndim == 1 and dates.shape != values.shape[1:2]):
        refuse_supplied(stage, where, "A sequence of dates must match the sample's second axis.")
    if isinstance(sample.histories, (str, bytes)) or distinct != len(histories):
        refuse_supplied(stage, where, "Each observed history must have one distinct identifier.")


def _sample_alignment(stage, objects):
    """Match dates, histories and weights within each path and branch."""
    groups = {}
    for (kind, field, _), current in objects.items():
        if kind != "val":
            continue
        first = groups.setdefault((current.path, current.branch), current)
        if first is current:
            continue
        if not (
            tuple(first.histories) == tuple(current.histories)
            and np.array_equal(first.time, current.time)
            and np.array_equal(first.weights, current.weights)
        ):
            message = "Samples on one path and branch must share dates, history order and weights."
            refuse_supplied(stage, str(field), message)


def _check_matrix(builder, record):
    """Check that a matrix can be read on its builder: its orientation, its
    grids against the measure wires and its shape."""
    stage, where = builder.version, builder.box.name
    if not isinstance(record, TransitionMatrix):
        refuse_supplied(stage, where, "Supply a TransitionMatrix with both grids and its measure.")
    if record.orientation not in ("rows", "columns"):
        refuse_supplied(stage, where, "A matrix orientation must be 'rows' or 'columns'.")
    signature = builder.signature()
    sources = tuple(wire.sort for wire in signature.inputs if wire.sort.kind == "measure")
    targets = tuple(wire.sort for wire in signature.outputs if wire.sort.kind == "measure")
    if len(sources) != 1 or not targets:
        refuse_supplied(stage, where, "A matrix needs one source measure and a target measure.")
    source = _check_grid(stage, where, sources[0], record.source_fields, record.source_grid)
    target = _target_size(stage, where, targets, record)
    try:
        matrix = np.asarray(record.matrix)
    except (TypeError, ValueError) as error:
        refuse_supplied(stage, where, f"The matrix is not rectangular: {error}")
    expected = (source, target) if record.orientation == "rows" else (target, source)
    if matrix.shape != expected:
        refuse_supplied(stage, where, f"The matrix shape must be {expected} for its grids.")


def _target_size(stage, where, targets, record):
    """The size of the target grid or all labelled branch grids."""
    if len(targets) == 1 and targets[0].identity.field is None:
        return _check_grid(stage, where, targets[0], record.target_fields, record.target_grid)
    labels = tuple(target.identity.field for target in targets)
    for table in (record.target_fields, record.target_grid):
        if not isinstance(table, Mapping) or tuple(table) != labels:
            required = ", ".join(map(str, labels))
            refuse_supplied(
                stage,
                where,
                f"Target branch grids and fields require the labels {required} in order.",
            )
    return sum(
        _check_grid(stage, where, target, record.target_fields[label], record.target_grid[label])
        for label, target in zip(labels, targets)
    )


def _check_grid(stage, where, measure, fields, grid):
    """Check a grid's width and its variables, each named at the perch of the
    measure wire, against the coordinates of that wire."""
    coordinates = measure.coordinates
    if isinstance(fields, (str, bytes)):
        refuse_supplied(stage, where, "A matrix grid's variables must be a sequence of names.")
    try:
        given = tuple(getattr(stage, measure.perch)[field].identity for field in fields)
        points = np.asarray(grid)
    except (KeyError, TypeError, ValueError) as error:
        refuse_supplied(stage, where, f"The matrix grid has invalid points or variables: {error}")
    if given != coordinates:
        refuse_supplied(stage, where, "The grid's variables must match the measure coordinates.")
    if points.ndim == 1 and len(coordinates) == 1:
        points = points[:, None]
    if points.ndim != 2 or not len(points) or points.shape[1] != len(coordinates):
        refuse_supplied(stage, where, "A matrix grid needs one coordinate column per variable.")
    return len(points)
