"""The operations over the author's trellis diagram, held as a dictionary.

Positions identify occurrences and select recipe bindings; they are not
implicit inputs to the stage operators. A reading places a `Stage` at its
declared level at each position, reconciles the declarations of the shared
parameters, and selects the connections on the declared levels. It then
reconciles the parameter values that the stages of a period share and binds
the parameters, binds the methods, reconciles the shared settings, which the
methods files declare, and binds the settings. After each step it selects
the connections again on the latest levels. No dictionary holds a graph or a
selection.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from copy import deepcopy
from typing import NamedTuple
from weakref import ref

from bellman.factory.elaboration import (
    _LEVELS,
    TRELLIS_FUNCTIONS,
    Stage,
    construct_stage,
    latest_level,
    levels_of,
    settings_files,
    stage_occurrence,
    stage_of_levels,
    stage_text_of,
)
from bellman.factory.joins import checked_selection
from bellman.factory.loading import KINDS, SOURCE_READERS, plain_python
from bellman.factory.period_parameters import (
    period_calibrations,
    period_settings,
    shared_parameters,
)
from bellman.factory.recipe import load_recipe
from bellman.fold.block_lines import parameter_sets
from bellman.native.frozen import freeze
from bellman.native.hypergraphs import copy_levels, copy_native
from bellman.native.provenance import binding_provenance, grammar_versions, source_description
from bellman.native.records import Provenance
from bellman.native.versions import carry_answers, replace_stage, same_records
from bellman.refusals import FactoryError
from bellman.stage.binding_verbs import (
    calibrate,
    configured_version,
    methodized_on,
    methods_provenance,
)
from bellman.stage.calibration_requirements import collection_values
from bellman.stage.components import check_components
from bellman.stage.elaborated import ElaboratedStage
from bellman.stage.levels import addition_records, holds_additions, layers_held, load_additions
from bellman.stage.results import (
    carry_results,
    check_trellis_results,
    discard_at,
    has_results,
    record_trellis_dependencies,
    require_same_run,
    supply_at,
)
from bellman.stage.sources import LAYERS, load_calibration, load_settings

__all__ = [
    "TrellisPosition",
    "accrete",
    "assemble_trellis",
    "calibrate_trellis",
    "changed_positions",
    "configure_trellis",
    "copy_trellis",
    "discard_trellis",
    "elaborate_trellis",
    "already_bound",
    "methodize_trellis",
    "positions",
    "respecify_trellis",
    "specify_trellis",
    "supply_trellis",
]


# --- the assembly and the elaboration of a trellis ---


def assemble_trellis(directory, recipe, /, **fills):
    """The specified trellis of a registry and a recipe,
    `specify_trellis(load_recipe(directory, recipe, **fills))`: the trellis
    the calls `load_recipe`, `elaborate_trellis`, `calibrate_trellis`,
    `methodize_trellis`, `configure_trellis` make, in that order: a `Stage`
    with its four levels at each key."""
    return specify_trellis(load_recipe(directory, recipe, **fills))


def specify_trellis(syntactic, previous=None, kinds=KINDS):
    """The specified trellis of a syntactic trellis: the trellis that
    `elaborate_trellis(syntactic, previous)` and the trellis verbs of `kinds`
    make, `kinds` an initial segment of the kinds, all three by default.

    Select connections on the declared levels and again after the last step.
    A matching level in `previous` supplies a construction. Each position
    receives new levels with its own provenance and one copy of its Stage.
    """
    order = _in_order(kinds)
    found = positions(syntactic)
    mappings = _inter_period_mappings(syntactic)
    inventory, texts = _sorted_positions(found, previous)
    by_period = _placed(inventory, _constructed(texts), grammar_versions() if texts else None)
    _check_periods(syntactic, by_period, mappings)
    _bound_in_order(order, found, by_period, _trellis_file(syntactic), previous=previous)
    specified = _accreted(syntactic, by_period, mappings)
    _rechecked(specified, _trellis_file(syntactic))
    # a trellis verb writes `periods` after the other keys of the trellis
    return {
        **{name: value for name, value in specified.items() if name != "periods"},
        "periods": specified["periods"],
    }


def respecify_trellis(specified, before, syntactic, kinds=KINDS):
    """The trellis that `specify_trellis(syntactic, kinds=kinds)` returns, made
    from `specified` by making anew the stage occurrences whose records
    changed.

    Reuse matching stage files and methods unions from `specified`. A
    changed record, or a changed value supplied by its period, makes a
    fresh occurrence through the requested initial segment of layers.
    Unchanged positions keep their stage objects. A revision invalidates
    their supplied results. Select the connections on the final levels.
    """
    order = _in_order(kinds)
    found, earlier, held = positions(syntactic), positions(before), positions(specified)
    _check_same_frame(before, syntactic)
    if [(place.h, place.key) for place in held] != [(place.h, place.key) for place in found]:
        raise FactoryError(
            "the trellis given holds other positions than the syntactic trellis it was made from",
            rule="trellis-file-shape",
            address="periods",
            written=repr([(place.h, place.key) for place in held])[:80],
            write="the trellis specify_trellis answered for the first syntactic trellis",
        )
    kept = {(place.h, place.key): place.stage for place in held}
    renewed = [
        place for place, old in zip(found, earlier) if not _same_record(old.stage, place.stage)
    ]
    _check_kept_kinds(kept, found, renewed, order)
    mappings = _inter_period_mappings(syntactic)
    file = _trellis_file(syntactic)
    by_period = {h: dict(period["stages"]) for h, period in enumerate(specified["periods"])}

    def place_declared(records):
        """Place the changed records at their declared levels."""
        if not records:
            return
        inventory, texts = _sorted_positions(records, specified)
        declared = _placed(inventory, _constructed(texts), grammar_versions() if texts else None)
        for h, stages in declared.items():
            by_period[h].update(stages)

    place_declared(renewed)
    declarations = {
        h: {
            key: by_period[h][key].declared if isinstance(record, Mapping) else by_period[h][key]
            for key, record in period["stages"].items()
        }
        for h, period in enumerate(syntactic["periods"])
    }
    _check_periods(syntactic, declarations, mappings, select=False)
    bound = {(place.h, place.key) for place in renewed}

    def changed_supplies(kind, values):
        """The kept positions whose period supplies a different value."""
        changed_periods = {h for h, _ in bound}
        neighbours = [
            p
            for p in found
            if p.h in changed_periods
            and (p.h, p.key) not in bound
            and values[p.h, p.key] is not None
        ]
        if not neighbours:
            return []
        periods = {p.h for p in neighbours}
        previous = [p for p in earlier if p.h in periods]
        previous_levels = {}
        level = "declared" if kind == "calibration" else "methodized"
        for h, key, _, record in previous:
            old = kept[h, key]
            previous_levels.setdefault(h, {})[key] = (
                getattr(old, level) if isinstance(record, Mapping) else old
            )
        old_values = _period_values(kind, previous, previous_levels, file)
        return [
            p
            for p in neighbours
            if _supplied_changed(kind, old_values[p.h, p.key], values[p.h, p.key])
        ]

    if "calibration" in order:
        calibration = _period_values("calibration", found, declarations, file)
        changed = changed_supplies("calibration", calibration)
        place_declared(changed)
        bound.update((p.h, p.key) for p in changed)
        renewed = [p for p in found if (p.h, p.key) in bound]
        _bound_step("calibration", renewed, by_period, file, supplied=calibration)
    if "methods" in order:
        _bound_step("methods", renewed, by_period, file, previous=specified)
    if "settings" in order:
        settings = _period_values("settings", found, by_period, file)
        changed = changed_supplies("settings", settings)
        if changed:
            place_declared(changed)
            _bound_step("calibration", changed, by_period, file, supplied=calibration)
            _bound_step("methods", changed, by_period, file, previous=specified)
            bound.update((p.h, p.key) for p in changed)
            renewed = [p for p in found if (p.h, p.key) in bound]
        _bound_step("settings", renewed, by_period, file, supplied=settings)
    periods = []
    for h, period in enumerate(syntactic["periods"]):
        # the entries in the order `accrete` writes them: the period's own,
        # `stages`, then `connectors` where the period writes none
        entry = {**_without(period, "stages"), "stages": None}
        entry = {**entry, "connectors": list(period.get("connectors") or [])}
        stages = by_period.get(h, {})
        periods.append(
            {
                name: (
                    {
                        key: _at_position(copy_trellis(stage), h, key)
                        if (h, key) in bound
                        else _without_result(stage)
                        if bound
                        else stage
                        for key, stage in stages.items()
                    }
                    if name == "stages"
                    else copy_trellis(value)
                )
                for name, value in entry.items()
            }
        )
    inter_connectors = [{} if mapping is None else deepcopy(dict(mapping)) for mapping in mappings]
    # the keys in the order `specify_trellis` writes them: the other keys of
    # the trellis, `inter_connectors`, then `periods`
    rest = _copy_without(syntactic, "periods", "inter_connectors")
    result = {**rest, "inter_connectors": inter_connectors, "periods": periods}
    _rechecked(result, _trellis_file(syntactic))
    if not bound:
        checked = set()
        for stage in kept.values():
            level = latest_level(stage)
            if has_results(level):
                check_trellis_results(level, result, checked, "respecify_trellis")
    return result


def _check_same_frame(before, syntactic):
    """Refuses under `trellis-file-shape` two syntactic trellises that differ
    in anything but the records at their positions."""

    def frame(trellis):
        return {
            **_without(trellis, "periods"),
            **{
                f"periods[{h}]": {**_without(period, "stages"), "stages": list(period["stages"])}
                for h, period in enumerate(trellis["periods"])
            },
        }

    first, second = frame(before), frame(syntactic)
    differing = [
        name
        for name in dict.fromkeys([*first, *second])
        if repr(first.get(name)) != repr(second.get(name))
    ]
    if differing:
        raise FactoryError(
            f"the two syntactic trellises differ at {differing[0]}; only a record may differ",
            rule="trellis-file-shape",
            address=differing[0],
            written=repr(second.get(differing[0]))[:80],
            write="specify_trellis(syntactic) for a trellis whose periods or connectors changed",
        )


def _without(mapping, *names):
    """The entries of `mapping` but those under `names`, not copied."""
    return {name: value for name, value in mapping.items() if name not in names}


def _same_record(earlier, record):
    """Compare a hand-placed stage by identity and a record by digest."""
    if isinstance(earlier, (Stage, ElaboratedStage)) or isinstance(
        record, (Stage, ElaboratedStage)
    ):
        return earlier is record
    return _record_digest(earlier) == _record_digest(record)


def _record_digest(record):
    """The SHA-256 of a record as `repr` writes it, in UTF-8."""
    return hashlib.sha256(repr(record).encode("utf-8")).hexdigest()


def _check_kept_kinds(kept, found, renewed, order):
    """Require a kept record's Stage to hold the requested levels."""
    renewed_at = {(place.h, place.key) for place in renewed}
    expected = _LEVELS[: len(order) + 1]
    for place in found:
        if (place.h, place.key) in renewed_at or isinstance(place.stage, (Stage, ElaboratedStage)):
            continue
        stage = kept[place.h, place.key]
        held = tuple(levels_of(stage)) if isinstance(stage, Stage) else None
        if held != expected:
            raise FactoryError(
                f"{place.address} of the trellis given is not bound under the kinds "
                f"{', '.join(order) or 'none'} alone",
                rule="record-shape",
                address=place.address,
                written=type(stage).__name__ if held is None else ", ".join(held),
                write="the trellis specify_trellis answered with the same kinds",
            )


def _at_position(stage, h, key):
    """Place a Stage or a hand-placed single level at its position."""
    if isinstance(stage, Stage):
        return stage_of_levels(
            {
                name: _placed_level(level, h, key, single=False)
                for name, level in levels_of(stage).items()
            }
        )
    return _placed_level(stage, h, key, single=True)


def _placed_level(level, h, key, *, single):
    """Record whether a level stands alone at its position in a trellis."""
    position = {"h": h, "key": key}
    provenance = level.provenance
    if provenance.get("position") == position and provenance._single_in_trellis == single:
        return level
    entries = freeze({**provenance, "position": position})
    return replace_stage(level, provenance=Provenance(entries, _single_in_trellis=single))


def elaborate_trellis(syntactic, previous=None):
    """The elaborated trellis of a syntactic trellis: a `Stage` at each key,
    holding the level `declared`, and the connections selected.

    Each distinct stage file supplies one construction. A matching declared
    level in `previous` can supply it. Each output occurrence is a separate
    copy, including a stage placed by hand.
    """
    found = positions(syntactic)
    mappings = _inter_period_mappings(syntactic)
    inventory, texts = _sorted_positions(found, previous)
    by_period = _placed(inventory, _constructed(texts), grammar_versions() if texts else None)
    _check_periods(syntactic, by_period, mappings)
    return _accreted(syntactic, by_period, mappings)


def _accreted(syntactic, by_period, mappings):
    """The trellis built period by period from the stage occurrences that
    `by_period` holds and the mappings `mappings` between adjacent periods."""
    # each period was checked, and the connections selected, by
    # `_check_periods` before, so no period is checked or selected again here
    result = {
        **_copy_without(syntactic, "periods", "inter_connectors"),
        "periods": [],
        "inter_connectors": [],
    }
    for h, period in enumerate(syntactic["periods"]):
        built = {**_copy_without(period, "stages"), "stages": by_period.get(h, {})}
        mapping = None if h == 0 else mappings[h - 1]
        result = _appended(result, built, mapping)
    return result


def _check_periods(syntactic, by_period, mappings, *, select=True):
    """Check period shapes and shared declarations on the given Stage levels.
    Select the connections unless respecification will select them at the end.
    """
    # `elaborate_trellis`, `specify_trellis` and `respecify_trellis` check
    # their periods here, so that the three refuse a trellis alike
    file = _trellis_file(syntactic)
    periods = []
    for h, period in enumerate(syntactic["periods"]):
        appended = {
            "stages": by_period.get(h, {}),
            "connectors": list(period.get("connectors") or []),
        }
        mapping = None if h == 0 else mappings[h - 1]
        _check_appended_period(appended, mapping, h)
        if _elaborated(appended):
            shared_parameters(appended["stages"], f"periods[{h}]", file)
        periods.append(appended)
    if select and all(_elaborated(period) for period in periods):
        checked_selection(periods, list(mappings), 0, file, rules=("connector-shape",))


def _rechecked(trellis, file):
    """Select connections on the latest Stage levels with the values they
    hold."""
    checked_selection(
        trellis["periods"],
        trellis["inter_connectors"],
        0,
        file,
        rules=("connector-shape",),
    )


def _elaborated(period):
    """Whether every occurrence is a Stage or an ElaboratedStage."""
    return all(isinstance(stage, (Stage, ElaboratedStage)) for stage in period["stages"].values())


def _trellis_file(syntactic):
    """The path of the trellis file the provenance of `syntactic` names, or
    None where it names none."""
    provenance = (
        syntactic.get("provenance") if isinstance(syntactic.get("provenance"), Mapping) else {}
    )
    return (
        provenance.get("trellis", {}).get("path")
        if isinstance(provenance.get("trellis"), Mapping)
        else None
    )


def _inter_period_mappings(syntactic):
    """The list `inter_connectors` of a syntactic trellis, refused under
    `trellis-file-shape` unless it has one entry for each adjacent pair."""
    mappings, pairs = syntactic["inter_connectors"], max(len(syntactic["periods"]) - 1, 0)
    if len(mappings) != pairs:
        raise FactoryError(
            f"{len(mappings)} inter-period mappings for {len(syntactic['periods'])} periods",
            rule="trellis-file-shape",
            address="inter_connectors",
            written=repr(mappings)[:60],
            write=f"{pairs} mappings, one for each adjacent pair",
        )
    return mappings


def _sorted_positions(found, previous):
    """Group the records for each declared Stage by the digest and origin of
    its file."""
    inventory, texts = [], {}
    for h, key, address, occurrence in found:
        if isinstance(occurrence, (Stage, ElaboratedStage)):
            inventory.append((h, key, address, occurrence, None))
            continue
        try:
            source = stage_text_of(occurrence, address)
        except FactoryError as error:
            error.add_note(f"Stage occurrence: {address}")
            raise
        construction = (source.digest, source.origin)
        module = _module_at(texts, construction, source, None, address)
        if module["previous"] is None:
            module["previous"] = _unchanged_stage_at(previous, h, key, source)
        inventory.append((h, key, address, occurrence, construction))
    return inventory, texts


def _module_at(texts, construction, source, additions, address):
    """Collect each address of a Stage construction under its digest and
    origins."""
    module = texts.setdefault(
        construction,
        {
            "text": source.text,
            "origin": source.origin,
            "additions": additions,
            "occurrences": [],
            "previous": None,
        },
    )
    if module["text"] != source.text:
        raise FactoryError(
            f"{address}: distinct module texts have the same SHA-256",
            rule="record-shape",
            address=address,
            written=source.digest,
            write="one text per digest",
        )
    module["occurrences"].append(address)
    return module


def _unchanged_stage_at(previous, h, key, source):
    """The declared level of the previous Stage at this position if its stage
    file matches."""
    if previous is None or h >= len(previous["periods"]):
        return None
    held = previous["periods"][h]["stages"].get(key)
    if isinstance(held, Stage):
        provenance = held.declared.provenance
        if (provenance.get("sha256"), provenance.get("origin")) == (source.digest, source.origin):
            return held.declared
    return None


def _construction_of(stage):
    """The stage file and ordered additions of a Stage level, by digest and
    origin."""
    provenance = stage.provenance
    return (provenance.get("sha256"), provenance.get("origin")) + tuple(
        (addition["sha256"], addition["path"]) for addition in provenance.get("additions", ())
    )


def _constructed(texts):
    """Construct each distinct Stage text or union once, naming its occurrences
    on refusal."""
    constructed = {}
    for construction, module in texts.items():
        try:
            stage = module["previous"]
            if stage is None:
                stage = construct_stage(module["text"], module["origin"], module["additions"])
            elif module["additions"] == ():
                # With no additions, the declared level is the complete union.
                check_components(stage)
            constructed[construction] = stage
        except Exception as error:
            error.add_note("Affected stage occurrences: " + ", ".join(module["occurrences"]))
            raise
    return constructed


def _placed(inventory, constructed, version_record):
    """Place a Stage at its declared level for each record, keeping hand-placed
    stages."""
    by_period = {}
    for h, key, address, occurrence, construction in inventory:
        stage = occurrence
        if construction is not None:
            try:
                level = stage_occurrence(
                    occurrence,
                    constructed[construction],
                    address=address,
                    version_record=version_record,
                    position={"h": h, "key": key},
                    with_additions=False,
                )
                stage = stage_of_levels({"declared": level})
            except Exception as error:
                error.add_note(f"Stage occurrence: {address}")
                raise
        by_period.setdefault(h, {})[key] = stage
    return by_period


def _method_constructions(found, by_period, previous=None):
    """The Stage construction for each methods step, reused for each distinct
    union."""
    texts, unions, fresh = {}, {}, {}
    for h, key, address, record in found:
        source = stage_text_of(record, address)
        if source.additions:
            union = source.construction
            _module_at(texts, union, source, source.additions, address)
            unions[h, key] = union
        else:
            level = by_period[h][key].declared
            fresh[h, key] = level
            module = _module_at(texts, source.construction, source, (), address)
            module["previous"] = level
    if previous is not None and texts:
        for place in positions(previous):
            if isinstance(place.stage, Stage) and "methodized" in levels_of(place.stage):
                level = place.stage.methodized
                module = texts.get(_construction_of(level))
                if module is not None and module["previous"] is None:
                    module["previous"] = level
    try:
        constructed = _constructed(texts)
    except Exception as error:
        error.add_note("Binding kind: methods")
        raise
    fresh.update({position: constructed[key] for position, key in unions.items()})
    return fresh


def _copy_without(mapping, *names):
    """A mapping of `deepcopy` copies of the entries of `mapping` but those
    under `names`."""
    return {name: deepcopy(value) for name, value in mapping.items() if name not in names}


# --- a period appended to a trellis ---


def accrete(trellis, period, inter_connector=None, *, file=None):
    """The trellis with a copy of `period` appended at the end of `periods`,
    the period earlier in time, and `inter_connector` written at
    `inter_connectors[len(periods) - 2]`, `{}` when none is given.

    Each hand-placed Stage keeps its levels. A single ElaboratedStage
    remains a single level. Every copied level records its position.
    The earlier periods keep their stage objects unless a result is
    invalidated by the revision. The connections and shared parameter
    declarations are checked on the latest levels.
    """
    positions(trellis)
    n = len(trellis["periods"])
    _check_appended_period(period, inter_connector, n)
    result = _appended(trellis, period, inter_connector)
    _checked_joins(result, n, file)
    return result


def _appended(trellis, period, inter_connector):
    """Append a copied period, with the position on every level of each
    Stage."""
    n = len(trellis["periods"])
    appended = copy_trellis({**period, "connectors": list(period.get("connectors") or [])})
    for key, stage in appended["stages"].items():
        if isinstance(stage, (Stage, ElaboratedStage)):
            appended["stages"][key] = _at_position(stage, n, key)
    # the earlier periods' dictionaries, their `stages` mappings and their
    # `connectors` lists are copied, so that a write into the result changes no
    # argument; the stage objects they hold are the same objects
    earlier = [
        {
            **held,
            "stages": {key: _without_result(stage) for key, stage in held["stages"].items()},
            "connectors": list(held["connectors"]),
        }
        for held in trellis["periods"]
    ]
    result = {
        **trellis,
        "periods": [*earlier, appended],
        "inter_connectors": list(trellis["inter_connectors"]),
    }
    if trellis["periods"]:
        result["inter_connectors"].append(
            {} if inter_connector is None else deepcopy(dict(inter_connector))
        )
    return result


def _checked_joins(trellis, n, file):
    """Check the appended period and its connector on the latest levels."""
    periods = trellis["periods"]
    appended = periods[n]
    if not _elaborated(appended):
        return
    shared_parameters(appended["stages"], f"periods[{n}]", file)
    if n > 0 and _elaborated(periods[n - 1]):
        checked_selection(
            [periods[n - 1], appended],
            [trellis["inter_connectors"][n - 1]],
            n - 1,
            file,
            rules=("connector-shape",),
        )
    else:
        checked_selection([appended], [], n, file, rules=("connector-shape",))


def _check_appended_period(period, inter_connector, n):
    """Refuses under `trellis-file-shape` a period to be appended at index
    `n`, or its `inter_connector`, of no admitted shape."""
    if not isinstance(period, Mapping) or not isinstance(period.get("stages"), Mapping):
        raise FactoryError(
            "a period is a mapping with its stage occurrences "
            "under `stages` and a list `connectors`",
            rule="trellis-file-shape",
            address=f"periods[{n}]",
            written=repr(period)[:80],
            write='{"stages": {<key>: <record or stage>}, "connectors": []}',
        )
    if period.get("connectors") is not None and not isinstance(period["connectors"], list):
        raise FactoryError(
            f"periods[{n}].connectors is a {type(period['connectors']).__name__}, not a list",
            rule="trellis-file-shape",
            address=f"periods[{n}].connectors",
            written=repr(period["connectors"])[:80],
            write="connectors: []",
        )
    if n == 0 and inter_connector is not None:
        raise FactoryError(
            "the terminal period, the first appended, joins no later period; give no "
            "inter_connector with it",
            rule="trellis-file-shape",
            address="inter_connectors",
            written=repr(inter_connector),
            write="no inter_connector with the terminal period",
        )
    if inter_connector is not None and not isinstance(inter_connector, Mapping):
        raise FactoryError(
            "an inter-period connector is a mapping from continuation fields to arrival fields",
            rule="trellis-file-shape",
            address="inter_connectors",
            written=repr(inter_connector),
            write="{<continuation field>: <arrival field>}",
        )


# --- the three trellis verbs ---


def calibrate_trellis(elaborated, syntactic):
    """A new trellis with each record's parameters bound on its declared
    `Stage`. The period supplies the values of shared parameters. A stage
    already holding the same values keeps its levels in the copy."""
    return _bind(elaborated, syntactic, "calibration")


def methodize_trellis(elaborated, syntactic):
    """A new trellis with the methods of each record bound on its
    parameterized `Stage`. An empty methods source makes a methodized
    level. A stage already holding the same methods keeps its levels."""
    return _bind(elaborated, syntactic, "methods")


def configure_trellis(elaborated, syntactic):
    """A new trellis with each record's settings bound on its methodized
    `Stage`. The period supplies the values of shared settings. A stage
    already holding the same settings keeps its levels in the copy."""
    return _bind(elaborated, syntactic, "settings")


# The two operators that bind mappings. Methodization uses the union of
# the stage file with the methods files.
_VERBS = {"calibration": calibrate, "settings": configured_version}

_ORDER = tuple("calibration" if layer == "parameters" else layer for layer in LAYERS)
_LAYER_OF = dict(zip(_ORDER, LAYERS))
_LEVEL_OF = dict(zip(_ORDER, _LEVELS[1:]))


def _in_order(kinds):
    """The initial segment of the `Stage` layers selected by the given
    kinds."""
    written, kinds = kinds, tuple(kinds)
    unknown = [kind for kind in kinds if kind not in _ORDER]
    if unknown:
        raise ValueError(
            f"a binding kind is one of {', '.join(_ORDER)}; {written!r} holds {unknown[0]!r}"
        )
    order = tuple(kind for kind in _ORDER if kind in kinds)
    for expected, actual in zip(_ORDER, order):
        if expected != actual:
            raise ValueError(
                f"the kinds are bound in the order {', '.join(_ORDER)}, "
                f"and {written!r} leaves out {expected!r}"
            )
    return order


def _bind(elaborated, syntactic, kind):
    """Bind one layer at each record's `Stage`, copy each occurrence and
    check the connections on the latest levels."""
    found = _stages_with_records(elaborated, syntactic)
    by_period = {}
    for h, key, _, stage, _ in found:
        by_period.setdefault(h, {})[key] = stage
    places = [(h, key, address, record) for h, key, address, _, record in found]
    file = _trellis_file(syntactic)
    _bound_step(kind, places, by_period, file)
    bound = {
        **_copy_without(elaborated, "periods"),
        "periods": [
            {
                **_copy_without(period, "stages"),
                "stages": {key: copy_trellis(by_period[h][key]) for key in period["stages"]},
            }
            for h, period in enumerate(elaborated["periods"])
        ],
    }
    _rechecked(bound, file)
    return bound


_PERIOD_SUPPLIES = {"calibration": period_calibrations, "settings": period_settings}


def _period_values(kind, found, by_period, file):
    """The mappings a period supplies at the current `Stage` levels,
    before parameterization or after methodization."""
    return _PERIOD_SUPPLIES[kind](found, by_period, file)


def _supplied_changed(kind, before, after):
    """Whether the period supplies another mapping to a kept occurrence: the
    calibration compared by the digest that the provenance of a parameterized
    level records for its calibration source (`source_description`), which
    sorts the keys of a mapping, and the settings in their written order,
    which the settings binding keeps."""
    if kind == "calibration":
        return (
            source_description(load_calibration(before))["sha256"]
            != source_description(load_calibration(after))["sha256"]
        )
    load = SOURCE_READERS[kind]
    return repr(plain_python(load(before))) != repr(plain_python(load(after)))


def _calibration_as_bound(level, mapping):
    """The calibration `mapping` in the form that the parameterization of
    `level` binds: each collection written as a mapping replaced by the
    sequence of its entries in the order of its index set
    (`collection_values`), and written by `plain_python`. A value that the
    parameterization does not admit is left as written, and the binding
    step refuses it."""
    return plain_python(collection_values(level, load_calibration(mapping)))


def _bound_in_order(order, found, by_period, file, *, previous=None):
    """Bind each kind at every record's `Stage` before taking the next step."""
    for kind in order:
        _bound_step(kind, found, by_period, file, previous=previous)


def _bound_step(kind, found, by_period, file, *, previous=None, supplied=None):
    """Bind one layer at the record positions of `found`. The period
    supplies values from the latest `Stage` levels, unless given in
    `supplied`. A previous trellis supplies constructions alone."""
    layer = _LAYER_OF[kind]
    needed = []
    for h, key, address, record in found:
        if not isinstance(record, Mapping):
            continue
        held = layers_held(latest_level(by_period[h][key]))
        if layer not in held:
            due = next(other for other in LAYERS if other not in held)
            if due != layer:
                error = ValueError(
                    f"{address}: the {due} are bound before the {layer}; write "
                    f"{TRELLIS_FUNCTIONS[due]}(trellis, syntactic) first"
                )
                error.add_note(f"Stage occurrence: {address}")
                error.add_note(f"Binding kind: {kind}")
                raise error
            needed.append((h, key, address, record))

    constructions = {}
    if kind == "methods":
        constructions = _method_constructions(needed, by_period, previous)
    elif supplied is None:
        supplied = _period_values(kind, found, by_period, file)

    bound = {}
    for h, key, address, record in found:
        if isinstance(record, Mapping):
            mapping = record["methods"] if kind == "methods" else supplied[h, key]
            by_period[h][key] = _bound_occurrence(
                kind,
                by_period[h][key],
                record,
                mapping,
                address,
                bound,
                constructions.get((h, key)),
            )


def _bound_occurrence(kind, stage, record, mapping, address, bound, fresh=None):
    """The `Stage` at `address` with its next level, or the same stage
    where the layer is bound from the same source."""
    try:
        latest = latest_level(stage)
        name = _LEVEL_OF[kind]
        levels = levels_of(stage)
        if name in levels:
            if already_bound(levels[name] if kind == "methods" else stage, kind, mapping):
                return stage
            raise ValueError(
                f"{address} holds its {_LAYER_OF[kind]}, and each layer is bound once; write "
                "respecify_trellis(trellis, before, syntactic) or specify_trellis(syntactic) "
                "to bind another source"
            )
        level = _bound_once(kind, latest, mapping, bound, record, fresh)
        return stage_of_levels({**levels, name: _with_source_list(level, record, kind)})
    except Exception as error:
        error.add_note(f"Stage occurrence: {address}")
        error.add_note(f"Binding kind: {kind}")
        raise


def _stages_with_records(elaborated, syntactic):
    """Match each trellis position to its record and `Stage`. A record's
    stage file must be the file of the declared level. A position whose
    source is a hand-placed stage takes no layering step."""
    left, right = positions(elaborated), positions(syntactic)
    held = {(position.h, position.key) for position in left}
    given = {(position.h, position.key) for position in right}
    if held != given:
        raise FactoryError(
            "the elaborated trellis and the syntactic trellis given as the second argument hold "
            "different positions",
            rule="trellis-file-shape",
            address="periods",
            written=f"{sorted(held)!r} against {sorted(given)!r}",
            write="the syntactic trellis the elaborated one "
            "was made from, or one of the same periods and keys",
        )
    # the order of the keys of a period carries no meaning
    records = {(position.h, position.key): position.stage for position in right}
    for h, key, address, occurrence in left:
        record = records[h, key]
        if isinstance(record, (Stage, ElaboratedStage)) and isinstance(
            occurrence, (Stage, ElaboratedStage)
        ):
            continue
        if not isinstance(occurrence, Stage):
            raise FactoryError(
                f"{address} of the first argument holds a {type(occurrence).__name__}; "
                "the trellis functions require a Stage at a record position",
                rule="record-shape",
                address=address,
                written=type(occurrence).__name__,
                write="elaborate_trellis(syntactic) before the trellis functions",
            )
        if not isinstance(record, Mapping) or any(kind not in record for kind in KINDS):
            raise FactoryError(
                f"{address} of the second argument holds no record; a verb reads its mapping from "
                "the syntactic trellis",
                rule="record-shape",
                address=address,
                written=type(record).__name__,
                write="the syntactic trellis, whose record at each key holds the three mappings",
            )
        for kind_name in _VERBS:
            if not isinstance(record[kind_name], Mapping):
                raise FactoryError(
                    f"{address}.{kind_name} of the second argument is a "
                    f"{type(record[kind_name]).__name__}, not a mapping",
                    rule="record-shape",
                    address=f"{address}.{kind_name}",
                    written=repr(record[kind_name])[:80],
                    write=f"{kind_name}: {{...}}",
                )
        source = stage_text_of(record, address)
        if (source.digest, source.origin) != _construction_of(occurrence.declared)[:2]:
            raise FactoryError(
                f"{address} of the second argument holds another text than the declared level "
                "of the first; a changed stage file is constructed again before it is bound",
                rule="record-shape",
                address=address,
                written=source.digest,
                write="elaborate_trellis(syntactic, elaborated) before the verbs",
            )
    return [(h, key, address, occurrence, records[h, key]) for h, key, address, occurrence in left]


def already_bound(stage, kind, mapping):
    """Whether the latest level of a Stage, or a single level given alone,
    holds the binding of `kind` from `mapping`: calibration by equality
    at each parameter the stage declares, `mapping` read in the form that
    the parameterization of the declared level binds (`_calibration_as_bound`:
    0 and 0.0 equal, a collection written as a mapping read in the order of
    its index set, and the tuple a stage holds for a list-valued parameter
    equal to the list of the same entries), its settings by the equality of
    the loaded mapping, a numpy scalar converted first, and its methods by
    the additions the source names, each by its path and the digest of its
    text, against those its provenance records under `additions`, read with
    its text or by `methodize`."""
    declared = stage.declared if isinstance(stage, Stage) else stage
    stage = latest_level(stage)
    if kind == "methods":
        return addition_records(load_additions(mapping)) == stage.provenance.get("additions", ())
    held = getattr(stage.bindings, kind)
    if held is None:
        return False
    if kind == "calibration":
        values = _calibration_as_bound(declared, mapping)
        given = {name: values[name] for name in parameter_sets(stage) if name in values}
        return set(held) == set(given) and all(
            bool(plain_python(held[name]) == given[name]) for name in given
        )
    return plain_python(held) == plain_python(load_settings(mapping))


def _bound_once(kind, stage, mapping, bound, record, fresh=None):
    """The next level of a Stage, applying its operator once per pair of
    level and source. Each position records its own provenance."""
    if kind == "methods":
        read = load_additions(mapping)
        pair = _pair(stage, read)
        if pair in bound:
            return replace_stage(bound[pair], provenance=methods_provenance(stage, read))
        bound[pair] = methodized_on(stage, fresh, read)
        return bound[pair]
    loaded = SOURCE_READERS[kind](mapping)
    pair = _pair(stage, loaded)
    if pair in bound:
        first = bound[pair]
        provenance = binding_provenance(stage, first.provenance["operation"], mapping, loaded)
        return replace_stage(first, provenance=provenance)
    # the occurrences of one stage text hold its construction's records, so
    # the answers its graphs determine are computed once for the text and
    # not once for each key
    earlier = next((version for version in bound.values() if same_records(version, stage)), None)
    if earlier is not None:
        # the answers are given to a version this call makes, which holds
        # the records of `stage`; `stage` can be an object of the caller's
        stage = replace_stage(stage)
        carry_answers(earlier, stage)
    # the settings bind with the record's settings files, so that a setting
    # refused outside its set carries its key's position in its file and an
    # unvalued setting its files
    options = {"files": settings_files(record)} if kind == "settings" else {}
    bound[pair] = _VERBS[kind](stage, mapping, **options)
    return bound[pair]


def _pair(stage, loaded):
    """The key of a version and the loaded mapping an operator binds to it,
    under which `_bound_once` applies the operator once."""
    # two versions of one key hold the same graphs and bindings written alike,
    # so the operator makes of both the same version, apart from provenance
    recorded = {
        name: stage.provenance.get(name) for name in ("sha256", "origin", "versions", "sources")
    }
    # `repr` keeps the order of each mapping's keys and the type of each value;
    # a version prints each binding in the order its keys are written
    written = written_bindings(stage) + [plain_python(loaded)]
    return source_description(recorded)["sha256"], repr(written)


def written_bindings(stage):
    """The three bindings of a version as `plain_python` writes them, in
    the order of `KINDS`: its calibration, its settings, and for its methods
    the additions read into it, with its text or by `methodize`, each by its
    path and the digest of its text, or None where none was read."""
    additions = (
        [(held["path"], held["sha256"]) for held in stage.provenance["additions"]]
        if holds_additions(stage)
        else None
    )
    return [
        plain_python(stage.bindings.calibration),
        plain_python(stage.bindings.settings),
        additions,
    ]


def _with_source_list(version, record, kind):
    """Record the source list of this Stage level when the list differs."""
    lists = record.get("provenance", {}).get("source_lists", {})
    if kind not in lists:
        return version
    held = version.provenance.get("source_lists", {})
    if kind in held and held[kind] == freeze(lists[kind]):
        return version
    return replace_stage(
        version,
        provenance=freeze(
            {
                **version.provenance,
                "source_lists": {**held, kind: lists[kind]},
            }
        ),
    )


# --- the positions of a trellis, and its copy ---


def changed_positions(before, after):
    """The list of positions `(h, key)` of `after` at which the two trellises
    differ: those that `before` lacks, and those whose latest level differs
    from the latest level in `before` in its provenance or in its written
    bindings.

    The provenance names the sources of each binding and the level it was
    made from. The written bindings (`written_bindings`) are compared by
    their repr, which keeps the order of an indexed setting as written, an
    order that the provenance digest sorts."""
    earlier = {(p.h, p.key): latest_level(p.stage) for p in positions(before)}
    return [
        (p.h, p.key)
        for p in positions(after)
        if not isinstance(earlier.get((p.h, p.key)), ElaboratedStage)
        or _level_changed(earlier[p.h, p.key], latest_level(p.stage))
    ]


def _level_changed(earlier, later):
    """Whether two levels differ in their provenance or in the repr of
    their written bindings."""
    return earlier.provenance != later.provenance or repr(written_bindings(earlier)) != repr(
        written_bindings(later)
    )


class TrellisPosition(NamedTuple):
    """One position of a trellis: the period's index `h`, the stage's key, the
    address of the position, `periods[h].stages['<key>']`, and what the
    position holds, a source record in a syntactic trellis and a stage
    occurrence in an elaborated one."""

    h: int
    key: str
    address: str
    stage: object


def positions(trellis):
    """The `TrellisPosition` of every position of a trellis, in order. The
    shape is refused under `trellis-file-shape`: a list `periods` and a list
    `inter_connectors`, a list `solutions` where present, each period a
    mapping with `stages` and a list `connectors`, each key a nonempty
    string."""
    for name in ("periods", "inter_connectors"):
        if not isinstance(trellis, Mapping) or not isinstance(trellis.get(name), list):
            raise FactoryError(
                f"the trellis has no list {name!r}",
                rule="trellis-file-shape",
                address=name,
                written=type(trellis).__name__,
                write='{"periods": [...], "inter_connectors": [...]}',
            )
    if "solutions" in trellis and not isinstance(trellis["solutions"], list):
        raise FactoryError(
            "solutions must be a list when present",
            rule="trellis-file-shape",
            address="solutions",
            written=type(trellis["solutions"]).__name__,
            write="solutions: []",
        )
    found = []
    for h, period in enumerate(trellis["periods"]):
        where = f"periods[{h}]"
        if not isinstance(period, Mapping) or not isinstance(period.get("stages"), Mapping):
            raise FactoryError(
                f"{where}.stages must be a mapping",
                rule="trellis-file-shape",
                address=where,
                written=repr(period)[:80],
                write='{"stages": {...}, "connectors": []}',
            )
        if not isinstance(period.get("connectors"), list):
            raise FactoryError(
                f"{where}.connectors must be a list",
                rule="trellis-file-shape",
                address=f"{where}.connectors",
                written=repr(period.get("connectors"))[:80],
                write="connectors: []",
            )
        for key, occurrence in period["stages"].items():
            if not isinstance(key, str) or not key:
                raise FactoryError(
                    f"{where}.stages requires nonempty string keys",
                    rule="trellis-file-shape",
                    address=where,
                    written=repr(key),
                    write="a stage key such as 'cons'",
                )
            found.append(
                TrellisPosition(h=h, key=key, address=f"{where}.stages[{key!r}]", stage=occurrence)
            )
    return found


def supply_trellis(trellis, objects=None, *, record=None):
    """The trellis with the objects of the mapping `objects` attached to a
    private copy of the latest level of each `Stage` named.
    Each key is `(period, stage key, reading)`. The reading can come from
    the stage at that position or another version, as in `stage.supply`.
    Earlier levels keep their identities.

    See `docs/Bellman-Sym/API/factory/trellis-factory.md` §10.
    """
    return _carried(trellis, "supply_trellis", objects, record)


def discard_trellis(trellis, *keys):
    """The trellis with the objects that `keys` name discarded on a private
    copy of the latest level of each `Stage` named.
    Earlier levels keep their identities.
    Each key is `(period, stage key, reading)`, as in `supply_trellis`.

    See `docs/Bellman-Sym/API/factory/trellis-factory.md` §10.
    """
    result = _carried(trellis, "discard_trellis")
    found = {(place.h, place.key): place for place in positions(result)}
    grouped = _at_trellis_positions(found, dict.fromkeys(keys), "discard_trellis")
    for position, readings in grouped.items():
        discard_at(latest_level(found[position].stage), readings, verb="discard_trellis")
    return result


def _carried(trellis, verb, objects=None, record=None):
    """Give each Stage a private latest level carrying its run at this
    position. Earlier levels retain their identities. A single level stays
    a single level."""
    found = {(place.h, place.key): place for place in positions(trellis)}
    grouped = _at_trellis_positions(found, objects, verb)
    stages = {}
    attached = []
    checked = set()
    for key, place in found.items():
        level = latest_level(place.stage)
        if not isinstance(level, ElaboratedStage):
            raise FactoryError(
                f"{verb} attaches numerical objects to the occurrences of an elaborated trellis.",
                rule="record-shape",
                address=place.address,
            )
        if grouped:
            require_same_run(level, record, verb)
        if level.provenance.get("position") == {"h": place.h, "key": place.key}:
            private = replace_stage(level)
            carry_results(level, private, trellis, checked, verb)
        else:
            private = _placed_level(
                level, place.h, place.key, single=not isinstance(place.stage, Stage)
            )
        if key in grouped:
            supply_at(private, grouped[key], record=record, verb=verb)
        stages[key] = _with_latest_level(place.stage, private)
        if has_results(private):
            attached.append(private)
    result = {
        **_copy_without(trellis, "periods"),
        "periods": [
            {
                **_copy_without(period, "stages"),
                "stages": {key: stages[h, key] for key in period["stages"]},
            }
            for h, period in enumerate(trellis["periods"])
        ],
    }

    if attached:
        check = _trellis_dependency_check(result, stages)
        for level in attached:
            record_trellis_dependencies(level, check)
    return result


def _trellis_dependency_check(trellis, stages):
    """Record the latest Stage levels and the connections used by the run."""
    held = {}
    for key, stage in stages.items():
        level = latest_level(stage)
        held[key] = ref(level), level.bindings, level.provenance
    within = deepcopy([period["connectors"] for period in trellis["periods"]])
    between = deepcopy(trellis["inter_connectors"])

    def first_change(candidate):
        try:
            return _changed_dependency(candidate, held, within, between)
        except (TypeError, AttributeError, ValueError, RuntimeError):
            return "the trellis structure"

    return first_change


def _changed_dependency(trellis, held, within, between):
    """The first changed connection or latest Stage level of the run."""
    periods = trellis.get("periods", ())
    if len(periods) != len(within):
        return "the number of periods"
    if trellis.get("inter_connectors") != between:
        return "the inter-period connectors"
    seen = set()
    for h, period in enumerate(periods):
        if period.get("connectors") != within[h]:
            return f"the connectors in period {h}"
        for key, current in period.get("stages", {}).items():
            position = (h, key)
            seen.add(position)
            entry = held.get(position)
            where = f"stage {key!r} in period {h}"
            if entry is None:
                return f"an added {where}"
            stage, bindings, provenance = entry
            current = latest_level(current)
            if current is None or current is not stage():
                return f"the occurrence of {where}"
            if current.bindings.calibration != bindings.calibration:
                return f"the calibration of {where}"
            if current.bindings.settings != bindings.settings:
                return f"the settings of {where}"
            if current.provenance.get("additions") != provenance.get("additions"):
                return f"the methods of {where}"
            if current.bindings is not bindings or current.provenance is not provenance:
                return f"the binding record of {where}"
    missing = next((position for position in held if position not in seen), None)
    if missing is not None:
        h, key = missing
        return f"the missing stage {key!r} in period {h}"
    return None


def _at_trellis_positions(found, objects, verb):
    """The objects of the mapping `objects` grouped by position, each group a
    mapping from the reading to its object."""
    grouped = {}
    if objects is None:
        return grouped
    if not isinstance(objects, Mapping):
        raise FactoryError(
            f"{verb} takes the supplied objects in a mapping.",
            rule="record-shape",
            address=verb,
        )
    for key, value in objects.items():
        if (
            not isinstance(key, tuple)
            or len(key) != 3
            or type(key[0]) is not int
            or key[:2] not in found
        ):
            raise FactoryError(
                f"{verb} finds no trellis position at {key!r}; a key is "
                "(period, stage key, reading).",
                rule="record-shape",
                address=verb,
            )
        grouped.setdefault(key[:2], {})[key[2]] = value
    return grouped


def _with_latest_level(stage, level):
    """Replace the latest level of a Stage, or return a single level."""
    if isinstance(stage, Stage):
        levels = levels_of(stage)
        levels[next(reversed(levels))] = level
        return stage_of_levels(levels)
    return level


def _without_result(stage):
    """Keep a Stage's earlier levels and omit results after a revision."""
    level = latest_level(stage)
    if isinstance(level, ElaboratedStage) and has_results(level):
        if isinstance(stage, Stage):
            return _with_latest_level(stage, replace_stage(level))
        return copy_native(level)
    return stage


def copy_trellis(value):
    """Copy every container and each Stage, preserving sharing among the levels
    of one occurrence."""
    if isinstance(value, Stage):
        return stage_of_levels(copy_levels(levels_of(value)))
    if isinstance(value, ElaboratedStage):
        return copy_native(value)
    if isinstance(value, Mapping):
        return {key: copy_trellis(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(copy_trellis(item) for item in value)
    return deepcopy(value)
