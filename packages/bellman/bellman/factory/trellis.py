"""The operations over the author's trellis diagram, held as a dictionary.

Positions identify occurrences and select recipe bindings; they are not
implicit inputs to the stage operators. A reading places the occurrences,
reconciles the shared parameters' declarations, selects the connections on
the symbolic occurrences, reconciles the values the records supply, binds
the calibration, then the methods, then the settings, appends each period,
and selects again under the bound values, the one reading at which a
comparison reads a value. No dictionary holds a graph or a selection.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from copy import deepcopy
from typing import NamedTuple
from weakref import ref

from bellman.factory.elaboration import (
    construct_stage,
    latest_level,
    settings_files,
    stage_occurrence,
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
from bellman.native.hypergraphs import copy_native
from bellman.native.provenance import binding_provenance, grammar_versions, source_description
from bellman.native.versions import carry_answers, replace_stage, same_records
from bellman.refusals import FactoryError
from bellman.stage.binding_verbs import calibrate, configured_version
from bellman.stage.elaborated import ElaboratedStage
from bellman.stage.levels import addition_records, holds_additions, load_additions
from bellman.stage.results import (
    carry_results,
    discard_at,
    has_results,
    record_trellis_dependencies,
    require_same_run,
    supply_at,
)
from bellman.stage.sources import load_calibration, load_settings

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
    `methodize_trellis`, `configure_trellis` make, in that order, each stage
    occurrence copied once."""
    return specify_trellis(load_recipe(directory, recipe, **fills))


def specify_trellis(syntactic, previous=None, kinds=KINDS):
    """The specified trellis of a syntactic trellis: the trellis that
    `elaborate_trellis(syntactic, previous)` and the trellis verbs of `kinds`
    make, the verbs applied in the order calibrate, methodize, configure
    whatever order `kinds` writes, all three by default. Each stage
    occurrence is copied once, where that route copies it once for the
    elaboration and once for each verb. Each distinct stage text is
    constructed once, or taken from `previous` where the stage it holds at
    the position has the record's digest and origin, as `elaborate_trellis`
    takes it, and placed at each of its positions without a copy. The joins
    of each period are derived, and each inter-period mapping checked,
    before anything is bound, so that a trellis `elaborate_trellis` refuses
    is refused alike, the declarations of the parameters the stages of a
    period share among what is checked. The values the records supply for
    those parameters, and for the settings the stages share, are then
    reconciled (`period_calibrations`, `period_settings`), and each
    occurrence is bound by `_bound_in_order` with the record the syntactic
    trellis holds at its position, its calibration and its settings with
    the period's value for each shared parameter and setting, every
    position under one kind before the next, so that a refusal is the one
    the verbs raise, naming the position
    and the kind. Each occurrence is copied when its period is appended
    (`_accreted`), the copy recording its position, and the connections are
    then selected again under the bound values (`_rechecked`). The order,
    place, reconcile, select, bind, accrete, recheck, is the module's."""
    order = _in_order(kinds)
    found = positions(syntactic)
    mappings = _inter_period_mappings(syntactic)
    inventory, texts = _sorted_positions(found, previous)
    by_period = _placed(inventory, _constructed(texts), grammar_versions() if texts else None)
    _check_periods(syntactic, by_period, mappings)
    supplied = _period_values(order, found, by_period, _trellis_file(syntactic))
    _bound_in_order(order, found, by_period, supplied)
    specified = _accreted(syntactic, by_period, mappings)
    _rechecked(specified, _trellis_file(syntactic))
    # a trellis verb writes `periods` after the other keys of the trellis
    return {
        **{name: value for name, value in specified.items() if name != "periods"},
        "periods": specified["periods"],
    }


def respecify_trellis(specified, before, syntactic, kinds=KINDS):
    """The trellis `specify_trellis(syntactic, None, kinds)` answers, made
    from the trellis `specified` by binding again the positions whose
    record changed alone. `specified` is the trellis
    `specify_trellis(before, None, kinds)` answered for the syntactic
    trellis `before`, or that this function answered for it, with the same
    `kinds`. A
    position whose record `syntactic` writes as `before` writes it, by the
    SHA-256 of each as `repr` writes it, keeps the stage occurrence
    `specified` holds there, the same object; every other position is
    constructed from its record, bound under `kinds` and copied as
    `specify_trellis` constructs, binds and copies it. A record holds the
    text of its stage, its three mappings and the digest of each file read
    for them, and the binding of a position reads nothing else but the
    values the other records of its period supply for the parameters and
    the settings its stage shares with theirs: a position whose record
    is unchanged but whose period now supplies another value for a
    parameter or a setting its stage declares is constructed, bound and
    copied anew as well, so that a kept occurrence is the one
    `specify_trellis` would bind there and a change of one stage's sources
    binds the occurrences of that stage and of the stages that share a
    changed parameter or setting with it in the same period. A position
    whose record is a stage object is kept only where `before` holds the
    same object there. Every other entry of
    the result is copied from `syntactic`, as `specify_trellis` copies it.
    The
    connections of every period are selected, and each inter-period mapping
    checked, by `_check_periods`, which `specify_trellis` calls, before
    anything is bound, and again under the bound values after
    (`_rechecked`); a refusal is the one `specify_trellis` raises, since a
    kept position raised none when `specified` was made.
    Refused under `trellis-file-shape` where the two syntactic trellises
    differ in anything but their records, or `specified` holds other
    positions, and under `record-shape` where a kept occurrence holds the
    bindings of other kinds than `kinds`."""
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
    inventory, texts = _sorted_positions(renewed, None)
    version_record = grammar_versions() if texts else None
    constructed = _constructed(texts)
    placed = _placed(inventory, constructed, version_record)
    by_period = {}
    for place in found:
        stage = placed.get(place.h, {}).get(place.key, kept[place.h, place.key])
        by_period.setdefault(place.h, {})[place.key] = stage
    _check_periods(syntactic, by_period, mappings)
    supplied = _period_values(order, found, by_period, _trellis_file(syntactic))
    # a kept position whose period now supplies another calibration, or
    # other settings, than the occurrence holds, a shared parameter's or
    # setting's value changed in another stage's record, is constructed,
    # bound and copied anew too, its text constructed once where a renewed
    # position constructed it already
    renewed_at = {(place.h, place.key) for place in renewed}
    changed = [
        place
        for place in found
        if (place.h, place.key) not in renewed_at
        and _supplied_changed(kept[place.h, place.key], supplied, (place.h, place.key))
    ]
    if changed:
        more_inventory, more_texts = _sorted_positions(changed, None)
        missing = {key: module for key, module in more_texts.items() if key not in constructed}
        if missing and version_record is None:
            version_record = grammar_versions()
        constructed = {**constructed, **_constructed(missing)}
        for h, stages in _placed(more_inventory, constructed, version_record).items():
            by_period[h].update(stages)
        renewed_at |= {(place.h, place.key) for place in changed}
        renewed = [place for place in found if (place.h, place.key) in renewed_at]
    _bound_in_order(order, renewed, by_period, supplied)
    bound = {(place.h, place.key) for place in renewed}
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
                        key: _at_position(copy_native(stage), h, key)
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
    if not bound and any(has_results(stage) for stage in kept.values()):
        return _carried(result, "respecify_trellis")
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
    """Whether a position's record is unchanged: the very same stage object
    where either is one, and otherwise the same digest."""
    if isinstance(earlier, ElaboratedStage) or isinstance(record, ElaboratedStage):
        return earlier is record
    return _record_digest(earlier) == _record_digest(record)


def _record_digest(record):
    """The SHA-256 of a record as `repr` writes it, in UTF-8."""
    return hashlib.sha256(repr(record).encode("utf-8")).hexdigest()


def _check_kept_kinds(kept, found, renewed, order):
    """Refuses under `record-shape` a kept position whose record is a mapping
    and whose occurrence is no stage or not bound under `order` alone."""
    renewed_at = {(place.h, place.key) for place in renewed}
    # the methods of an occurrence are its construction's and no binding, so
    # the kind `methods` is not compared
    valued = tuple(kind for kind in order if kind in _VERBS)
    for place in found:
        if (place.h, place.key) in renewed_at or isinstance(place.stage, ElaboratedStage):
            continue
        stage = kept[place.h, place.key]
        held = (
            tuple(kind for kind in _VERBS if getattr(stage.bindings, kind) is not None)
            if isinstance(stage, ElaboratedStage)
            else None
        )
        if held != valued:
            raise FactoryError(
                f"{place.address} of the trellis given is not bound under the kinds "
                f"{', '.join(order) or 'none'} alone",
                rule="record-shape",
                address=place.address,
                written=type(stage).__name__ if held is None else ", ".join(held),
                write="the trellis specify_trellis answered with the same kinds",
            )


def _at_position(stage, h, key):
    """`stage` with `position` in its provenance set to `{"h": h, "key":
    key}`, as `accrete` records the position of each occurrence it appends."""
    position = {"h": h, "key": key}
    return replace_stage(stage, provenance=freeze({**stage.provenance, "position": position}))


def elaborate_trellis(syntactic, previous=None):
    """The elaborated trellis of a syntactic trellis, no calibration and no
    settings bound. Each distinct stage text, with the additions its record
    names unioned into it, is constructed once for each origin and each
    selection of additions, and a full copy of its
    stage is placed at each of its positions, its address in its provenance,
    so that no two positions share an object; the connectors therefore read
    the unioned stage, so that an addition which adds a coordinate or an
    arrival builder changes what a connector joins. A position
    that already holds a stage is copied, the copy at its new position. With
    `previous`, a position whose record's text and additions, by their
    digests and origins, are those of the stage `previous` holds at the same
    position is copied from it, so that a changed stage file or selection
    alone is constructed again. Every other key of the argument is copied by
    `deepcopy`. The periods are checked as `specify_trellis` checks them
    (`_check_periods`): each period's shape, the declarations of the
    parameters its stages share, and the one selection of the connections
    over every period, which refuses an entry of no admitted shape and
    leaves semantic connection diagnostics on the draft; a refusal names the
    trellis file where the argument's provenance holds its path. The result
    is then built period by period (`_accreted`). The list
    `inter_connectors` holds one mapping per adjacent pair, as
    `read_trellis_file` writes it; another length is refused."""
    found = positions(syntactic)
    mappings = _inter_period_mappings(syntactic)
    inventory, texts = _sorted_positions(found, previous)
    version_record = grammar_versions() if texts else None
    by_period = _placed(inventory, _constructed(texts), version_record)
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


def _check_periods(syntactic, by_period, mappings):
    """Checks the periods of `syntactic`, with the stage occurrences that
    `by_period` holds, before anything is bound."""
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
    if all(_elaborated(period) for period in periods):
        checked_selection(periods, list(mappings), 0, file, rules=("connector-shape",))


def _rechecked(trellis, file):
    """The selection of the connections of `trellis` under the values its
    occurrences hold, refused as `_check_periods` refuses the symbolic one."""
    checked_selection(
        trellis["periods"],
        trellis["inter_connectors"],
        0,
        file,
        rules=("connector-shape",),
    )


def _elaborated(period):
    """Whether every stage of a period is an `ElaboratedStage`, so that its
    fields are read."""
    return all(isinstance(stage, ElaboratedStage) for stage in period["stages"].values())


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
    """`(h, key, address, stage or record, the key of its text or None)` for
    each position of `found`, and the texts to construct, each once."""
    inventory, texts = [], {}
    for h, key, address, occurrence in found:
        if isinstance(occurrence, ElaboratedStage):
            inventory.append((h, key, address, occurrence, None))
            continue
        try:
            source = stage_text_of(occurrence, address)
        except FactoryError as error:
            error.add_note(f"Stage occurrence: {address}")
            raise
        held = _unchanged_stage_at(previous, h, key, source)
        if held is not None:
            inventory.append((h, key, address, held, None))
            continue
        module = texts.setdefault(
            source.construction,
            {
                "text": source.text,
                "origin": source.origin,
                "additions": source.additions,
                "occurrences": [],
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
        inventory.append((h, key, address, occurrence, source.construction))
    return inventory, texts


def _unchanged_stage_at(previous, h, key, source):
    """The stage `previous` holds at `(h, key)` where it holds one constructed
    from the text and the additions of `source`, else None."""
    if previous is None or h >= len(previous["periods"]):
        return None
    held = previous["periods"][h]["stages"].get(key)
    if isinstance(held, ElaboratedStage) and _construction_of(held) == source.construction:
        return held
    return None


def _construction_of(stage):
    """What the construction of a stage version depended on, as its provenance
    records it, comparable with `StageText.construction`."""
    provenance = stage.provenance
    return (provenance.get("sha256"), provenance.get("origin")) + tuple(
        (addition["sha256"], addition["path"]) for addition in provenance.get("additions", ())
    )


def _constructed(texts):
    """The stage each text of `texts` constructs, by `(digest, origin)`; a
    refusal gains the note naming the stage occurrences of the text."""
    constructed = {}
    for construction, module in texts.items():
        try:
            constructed[construction] = construct_stage(
                module["text"], module["origin"], module["additions"]
            )
        except Exception as error:
            error.add_note("Affected stage occurrences: " + ", ".join(module["occurrences"]))
            raise
    return constructed


def _placed(inventory, constructed, version_record):
    """The stage at each position of `inventory`, by period and key."""
    by_period = {}
    for h, key, address, occurrence, construction in inventory:
        try:
            stage = (
                occurrence
                if construction is None
                else stage_occurrence(
                    occurrence,
                    constructed[construction],
                    address=address,
                    version_record=version_record,
                    position={"h": h, "key": key},
                )
            )
        except Exception as error:
            error.add_note(f"Stage occurrence: {address}")
            raise
        by_period.setdefault(h, {})[key] = stage
    return by_period


def _copy_without(mapping, *names):
    """A mapping of `deepcopy` copies of the entries of `mapping` but those
    under `names`."""
    return {name: deepcopy(value) for name, value in mapping.items() if name not in names}


# --- a period appended to a trellis ---


def accrete(trellis, period, inter_connector=None, *, file=None):
    """The trellis with `period` appended at the end of `periods`, the period
    earlier in time, and `inter_connector`, the mapping from its continuation
    variables to the arrival variables of the period appended before it, written at
    `inter_connectors[len(periods) - 2]`, the entry that joins the appended
    period to the one before it, `{}` when none is given. The terminal period,
    appended first, takes no mapping. In backward evaluation the appended
    period reads variables returned by the period already present.
    The result is a new dictionary: the
    earlier periods' stage objects are the same objects under copied period
    dictionaries, and the appended period is copied, its stages by
    `copy_native`, so that no object of the caller's stands inside the
    trellis; a stage object placed by hand receives its new position on the
    copy. Where every stage of the appended period is an `ElaboratedStage`,
    the declarations of the parameters its stages share are reconciled and
    the connections of the period, and of the mapping given to the period
    before it, are selected (`_checked_joins`): an entry of no admitted
    shape is refused, naming `file`, the trellis file, when one is given.
    Duplicate claims, cycles and unresolved or ambiguous endpoints remain
    as diagnostics of the selection; order and transport operations check
    their own requirements. A period that holds records is checked when
    `elaborate_trellis` constructs it. A `MakeStage` among the stages enters
    as the level it made last. No existing record is rewritten."""
    positions(trellis)
    n = len(trellis["periods"])
    _check_appended_period(period, inter_connector, n)
    # a `MakeStage` enters the period as the level it made last
    stages = {key: latest_level(stage) for key, stage in period["stages"].items()}
    result = _appended(trellis, {**period, "stages": stages}, inter_connector)
    _checked_joins(result, n, file)
    return result


def _appended(trellis, period, inter_connector):
    """`accrete`'s result before its checks: the trellis with `period`
    appended, copied, and `inter_connector`, `{}` where none is given."""
    n = len(trellis["periods"])
    appended = copy_trellis({**period, "connectors": list(period.get("connectors") or [])})
    for key, stage in appended["stages"].items():
        if isinstance(stage, ElaboratedStage):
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
    """Reconciles the shared parameters and selects the connections of
    `periods[n]`, the period appended last, where its stages are elaborated."""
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
    """A new elaborated trellis, each stage occurrence calibrated with
    `syntactic["periods"][h]["stages"][key]["calibration"]`, the one value
    its period supplies standing for each parameter its stage shares with
    another stage of the period (`period_calibrations`), where that mapping
    differs, in the parameters the stage occurrence declares, from the
    calibration it holds, and copied otherwise."""
    return _bind(elaborated, syntactic, ("calibration",))


def methodize_trellis(elaborated, syntactic):
    """A new elaborated trellis, each stage occurrence holding the additions
    its record names under `methods`, which were read with its text when it
    was constructed (`elaborate_trellis`), so that the verb binds nothing and
    copies each position once; a record whose additions differ from those
    the occurrence holds is refused under `record-shape`, since a changed
    selection is constructed again by `elaborate_trellis(syntactic,
    elaborated)` before it is bound."""
    return _bind(elaborated, syntactic, ("methods",))


def configure_trellis(elaborated, syntactic):
    """A new elaborated trellis, each stage occurrence configured with the
    `settings` mapping at its key, the one value its period supplies
    standing for each setting its stage shares with another stage of the
    period (`period_settings`), where that mapping differs from the settings
    it holds, and copied otherwise."""
    return _bind(elaborated, syntactic, ("settings",))


# the operator, or for the settings its inner form `configured_version`,
# that binds each kind of binding source a verb binds at the trellis; each
# returns a new version, which its caller copies once. The methods of an
# occurrence are read at its construction.
# The settings bind with the record's settings files (`_bound_once`).
_VERBS = {
    "calibration": calibrate,
    "settings": configured_version,
}

# the kinds in the order of the layers, parameters, methods, settings, in
# which the operators `calibrate`, `methodize` and `configure` are applied
_ORDER = ("calibration", "methods", "settings")


def _in_order(kinds):
    """The kinds `kinds` names, in the order the bindings are made,
    calibration, methods, settings, whatever order `kinds` writes them in."""
    # the refusal names `kinds` as written, so that a string, read as its
    # characters, is seen
    written, kinds = kinds, tuple(kinds)
    unknown = [kind for kind in kinds if kind not in _ORDER]
    if unknown:
        raise ValueError(
            f"a binding kind is one of {', '.join(_ORDER)}; {written!r} holds {unknown[0]!r}"
        )
    return tuple(kind for kind in _ORDER if kind in kinds)


def _bind(elaborated, syntactic, kinds=KINDS):
    """The trellis with the operators of `kinds` applied at every position
    whose mapping in `syntactic` differs from what its occurrence holds."""
    order = _in_order(kinds)
    found = _stages_with_records(elaborated, syntactic)
    by_period = {}
    for h, key, _, stage, _ in found:
        by_period.setdefault(h, {})[key] = stage
    places = [(h, key, address, record) for h, key, address, _, record in found]
    supplied = _period_values(order, places, by_period, _trellis_file(syntactic))
    _bound_in_order(order, places, by_period, supplied)
    bound = {
        **_copy_without(elaborated, "periods"),
        "periods": [
            {
                **_copy_without(period, "stages"),
                "stages": {key: copy_native(by_period[h][key]) for key in period["stages"]},
            }
            for h, period in enumerate(elaborated["periods"])
        ],
    }
    if "calibration" in order:
        _rechecked(bound, _trellis_file(syntactic))
    return bound


# the kinds whose mappings a period supplies, each by the function that
# answers them
_PERIOD_SUPPLIES = (("calibration", period_calibrations), ("settings", period_settings))


def _period_values(order, found, by_period, file):
    """The mapping to bind at each position of `found`, by kind, for the
    calibration and the settings where `order` binds the kind, else `{}`."""
    return {
        kind: supply(found, by_period, file) if kind in order else {}
        for kind, supply in _PERIOD_SUPPLIES
    }


def _supplied_changed(stage, supplied, position):
    """Whether a mapping, not None, that the period supplies in `supplied` for
    the kept `position` is not `already_bound` in its occurrence `stage`."""
    return any(
        mapping is not None and not already_bound(stage, kind, mapping)
        for kind, mappings in supplied.items()
        for mapping in (mappings.get(position),)
    )


def _bound_in_order(order, found, by_period, supplied):
    """Places in `by_period`, the stage occurrences by period and key, the
    new version that each kind of `order` binds, in turn at every position
    of `found`, no version copied; the methods, read at the construction,
    bind nothing."""
    for kind in order:
        if kind not in _VERBS:
            continue
        bound = {}
        for h, key, address, record in found:
            by_period[h][key] = _bound_occurrence(
                kind, by_period[h][key], record, supplied[kind][h, key], address, bound
            )


def _bound_occurrence(kind, stage, record, mapping, address, bound):
    """The version of `stage` at `address` that binds `mapping` of `kind`, or
    `stage` itself where `mapping` is None or bound already."""
    try:
        if mapping is None or already_bound(stage, kind, mapping):
            return stage
        return _with_source_list(_bound_once(kind, stage, mapping, bound, record), record, kind)
    except Exception as error:
        error.add_note(f"Stage occurrence: {address}")
        error.add_note(f"Binding kind: {kind}")
        raise


def _stages_with_records(elaborated, syntactic):
    """`(h, key, address, stage occurrence, record)` at every position of
    `elaborated`, the record read from `syntactic` by `(h, key)`."""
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
        if not isinstance(occurrence, ElaboratedStage):
            raise FactoryError(
                f"{address} of the first argument is a record, not an elaborated stage",
                rule="record-shape",
                address=address,
                written=type(occurrence).__name__,
                write="elaborate_trellis(syntactic) before the verbs",
            )
        if isinstance(record, ElaboratedStage):
            continue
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
        if source.construction != _construction_of(occurrence):
            raise FactoryError(
                f"{address} of the second argument holds another text, or other additions, than "
                "the version the first holds; a changed stage file is constructed again before "
                "it is bound",
                rule="record-shape",
                address=address,
                written=source.digest,
                write="elaborate_trellis(syntactic, elaborated) before the verbs",
            )
    return [(h, key, address, occurrence, records[h, key]) for h, key, address, occurrence in left]


def already_bound(stage, kind, mapping):
    """Whether `stage` already holds the binding of `kind` that `mapping`
    would make: its calibration by numeric equality
    at each parameter the stage declares (0 and 0.0 equal, and the tuple a
    stage holds for a list-valued parameter equal to the list of the same
    entries), its settings by the equality of the loaded mapping, a numpy
    scalar converted first, and its methods by the additions the source
    names, each by its path and the digest of its text, against those its
    provenance records under `additions`, read with its text or by
    `methodize`."""
    if kind == "methods":
        named = addition_records(load_additions(mapping))
        read = stage.provenance.get("additions", ())
        return [(held["path"], held["sha256"]) for held in named] == [
            (held["path"], held["sha256"]) for held in read
        ]
    held = getattr(stage.bindings, kind)
    if held is None:
        return False
    if kind == "calibration":
        values = plain_python(load_calibration(mapping))
        given = {name: values[name] for name in parameter_sets(stage) if name in values}
        return set(held) == set(given) and all(
            bool(plain_python(held[name]) == given[name]) for name in given
        )
    return plain_python(held) == plain_python(load_settings(mapping))


def _bound_once(kind, stage, mapping, bound, record):
    """The version the operator of `kind` binds of `stage` with `mapping`,
    the operator, or for the settings its inner form, applied once for each key
    of `_pair`."""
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
    """`version` with the record's source list of `kind` added under
    `provenance["source_lists"]`, where the record holds one."""
    lists = record.get("provenance", {}).get("source_lists", {})
    if kind not in lists:
        return version
    return replace_stage(
        version,
        provenance=freeze(
            {
                **version.provenance,
                "source_lists": {**version.provenance.get("source_lists", {}), kind: lists[kind]},
            }
        ),
    )


# --- the positions of a trellis, and its copy ---


def changed_positions(before, after):
    """The positions `(h, key)` whose stage occurrence in `after` is a new
    version of the one in `before`, or stands at a position `before` lacks.
    A verb writes the earlier version into the new
    one's provenance as its parent, a copy of a binding included, and a copy
    of an unchanged stage occurrence keeps its provenance equal, so the two
    provenances are compared."""
    earlier = {(position.h, position.key): position.stage for position in positions(before)}
    return [
        (position.h, position.key)
        for position in positions(after)
        if (position.h, position.key) not in earlier
        or not isinstance(earlier[position.h, position.key], ElaboratedStage)
        or earlier[position.h, position.key].provenance != position.stage.provenance
    ]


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
    """The trellis with the objects of the mapping `objects` attached to
    private occurrences. Each key is `(period, stage key, reading)`, the
    reading as `stage.supply` takes it, read on the stage at that position or
    on another version of it. The input trellis is never updated.

    See `docs/Bellman-Sym/API/factory/trellis-factory.md` §10.
    """
    return _carried(trellis, "supply_trellis", objects, record)


def discard_trellis(trellis, *keys):
    """The trellis with the objects that `keys` name discarded on private
    occurrences, each key `(period, stage key, reading)` as `supply_trellis`
    takes it. The input trellis is never updated.

    See `docs/Bellman-Sym/API/factory/trellis-factory.md` §10.
    """
    result = _carried(trellis, "discard_trellis")
    found = {(place.h, place.key): place for place in positions(result)}
    grouped = _at_trellis_positions(found, dict.fromkeys(keys), "discard_trellis")
    for position, readings in grouped.items():
        discard_at(found[position].stage, readings, verb="discard_trellis")
    return result


def _carried(trellis, verb, objects=None, record=None):
    """The trellis with a private occurrence at each position, which holds the
    run the occurrence there held and the objects `objects` names for that
    position; `verb` is the operation called, which a refusal names."""
    found = {(place.h, place.key): place for place in positions(trellis)}
    grouped = _at_trellis_positions(found, objects, verb)
    stages = {}
    checked = set()
    for key, place in found.items():
        stage = place.stage
        if not isinstance(stage, ElaboratedStage):
            raise FactoryError(
                f"{verb} attaches numerical objects to the occurrences of an elaborated trellis.",
                rule="record-shape",
                address=place.address,
            )
        if grouped:
            require_same_run(stage, record, verb)
        private = _at_position(stage, place.h, place.key)
        if stage.provenance.get("position") == private.provenance["position"]:
            carry_results(stage, private, trellis, checked, verb)
        if key in grouped:
            supply_at(private, grouped[key], record=record, verb=verb)
        stages[key] = private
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

    attached = [stage for stage in stages.values() if has_results(stage)]
    if attached:
        check = _trellis_dependency_check(result, stages)
        for stage in attached:
            record_trellis_dependencies(stage, check)
    return result


def _trellis_dependency_check(trellis, stages):
    """The check for changes to a run's trellis inputs."""
    held = {key: (ref(stage), stage.bindings, stage.provenance) for key, stage in stages.items()}
    within = deepcopy([period["connectors"] for period in trellis["periods"]])
    between = deepcopy(trellis["inter_connectors"])

    def first_change(candidate):
        try:
            return _changed_dependency(candidate, held, within, between)
        except (TypeError, AttributeError, ValueError, RuntimeError):
            return "the trellis structure"

    return first_change


def _changed_dependency(trellis, held, within, between):
    """The first change in the trellis inputs of the run, or None."""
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


def _without_result(stage):
    """The stage with its attachments omitted after a revision."""
    if isinstance(stage, ElaboratedStage) and has_results(stage):
        return copy_native(stage)
    return stage


def copy_trellis(value):
    """A copy of a trellis dictionary or of a part of one: every container
    copied and every stage occurrence a full copy by `copy_native`, so that
    no two positions share an object."""
    if isinstance(value, ElaboratedStage):
        return copy_native(value)
    if isinstance(value, Mapping):
        return {key: copy_trellis(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(copy_trellis(item) for item in value)
    return deepcopy(value)
