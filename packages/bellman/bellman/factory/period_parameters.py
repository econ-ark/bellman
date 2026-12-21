"""The parameters, and the settings, the stages of one period share.

A parameter name that two or more stage occurrences of one period declare
names one parameter of that period, whatever stage declares it; the same
spelling in another period names another. Its declarations are reconciled
and its value is supplied once for the period, and a setting that two or
more occurrences declare in their methods files is shared in the same way.
The declarations are reconciled with no value read, so that the symbolic
elaboration identifies the shared parameters without borrowing a calibration.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import NamedTuple

from bellman.factory.elaboration import latest_level
from bellman.factory.loading import SOURCE_READERS, plain_python
from bellman.fold.block_lines import parameter_sets, setting_sets
from bellman.native.identity import Identity
from bellman.native.versions import stored
from bellman.refusals import FactoryError
from bellman.stage.elaborated import ElaboratedStage
from bellman.syntax import terms as T
from bellman.syntax.source import to_source
from bellman.typing import sets

__all__ = ["SharedParameter", "period_calibrations", "period_settings", "shared_parameters"]

RULE = "period-parameter-agreement"


class SharedParameter(NamedTuple):
    """One parameter, or one setting, two or more stages of a period declare:
    its `name`, the `keys` of the stages that declare it, in the period's
    order, the `domain`, the one retained set term the declarations agree
    on, and its `kind`, `parameter` or `setting`, the same in every
    declaring stage. A setting two stages of one period declare is one
    setting of the period, as a parameter is one parameter."""

    name: str
    keys: tuple
    domain: object
    kind: str = "parameter"


class _Declaration(NamedTuple):
    """One stage's declaration of a parameter: the stage's `key`, the
    `stage`, the set `resolved` through the sets the stage defines by name,
    the reals where the declaration names none, and the set as `written`."""

    key: str
    stage: ElaboratedStage
    resolved: object
    written: str


# --- the declarations of one period reconciled ---


def shared_parameters(stages, address="periods[?]", file=None):
    """The `SharedParameter` of each parameter name two or more of the stage
    occurrences `stages`, by key, declare, by name. The declared sets are
    read through the sets each stage defines by name; sets that are one
    term agree, and sets the package reads meet in their intersection
    (`sets.meet`). Refused under `period-parameter-agreement`, at
    `address`, where two declarations meet in no nonempty set the package
    reads; a refusal names `file`, the trellis file, where one is given."""
    stages = {key: latest_level(stage) for key, stage in stages.items()}
    declared = {}
    kinds = {}
    for key, stage in stages.items():
        definitions = _set_definitions(stage)
        for kind, declarations in (
            ("parameter", parameter_sets(stage)),
            ("setting", setting_sets(stage)),
        ):
            for name, setterm in declarations.items():
                resolved = T.Named("ℝ") if setterm is None else sets.resolved(setterm, definitions)
                written = "ℝ" if setterm is None else to_source(setterm)
                declared.setdefault(name, []).append(_Declaration(key, stage, resolved, written))
                kinds.setdefault(name, set()).add(kind)
    shared = {}
    for name, sites in declared.items():
        if len(sites) < 2:
            continue
        if len(kinds[name]) > 1:
            # a name one stage declares as a parameter of the model and
            # another as a setting of a methods file names two things
            raise FactoryError(
                f"the stages {_stages(sites)} of the period declare {name!r} as a parameter "
                "in one and as a setting in another; a name two stages of one period declare "
                "names one parameter or one setting of the period",
                rule=RULE,
                file=file,
                address=address,
                written="; ".join(f"{name} : {site.written} in {site.key}" for site in sites),
                write=f"{name!r} declared as a parameter in every stage of the period, or as "
                "a setting in every methods file, or distinct names",
            )
        terms = [site.resolved for site in sites]
        if all(term == terms[0] for term in terms):
            domain = terms[0]
        else:
            readable = all(sets.endpoints(term) is not None for term in terms)
            domain = sets.meet(terms) if readable else None
            if domain is None:
                differing = sites
                reason = (
                    "which have no nonempty intersection"
                    if readable
                    else "and the package reads no intersection of them, since one is neither "
                    "a real set nor an interval with numeric endpoints"
                )
                raise FactoryError(
                    f"the stages {_stages(differing)} of the period declare the parameter "
                    f"{name!r} with the sets {_sets(differing)}, {reason}; a parameter name "
                    "names one parameter of the period, shared by the stages that declare "
                    "it, so their declared sets agree",
                    rule=RULE,
                    file=file,
                    address=address,
                    written="; ".join(f"{name} : {site.written} in {site.key}" for site in sites),
                    write=f"one set for {name!r} in every stage of the period, or sets the "
                    "package reads whose intersection is not empty, or distinct names for "
                    "distinct parameters",
                )
        shared[name] = SharedParameter(
            name, tuple(site.key for site in sites), domain, next(iter(kinds[name]))
        )
    return shared


def _set_definitions(stage):
    """The sets a stage defines by name, each by its retained term, through
    which a declared set is read."""
    return {
        definition.identity.field: definition.equations[0]
        for definition in stored(stage, "definitions").values()
        if definition.kind == "set" and definition.equations
    }


def _stages(sites):
    """The stages of the declarations `sites` in words, each by its key and
    the address of its declaration."""
    return " and ".join(
        f"{site.key} ({_declaration_address(site.stage, site.key)})" for site in sites
    )


def _sets(sites):
    """The sets of the declarations `sites` in words, each as written and
    followed by the set its stage reads it as where the two differ."""
    read = [to_source(site.resolved) for site in sites]
    words = [
        site.written if text == site.written else f"{site.written}, read in {site.key} as {text}"
        for site, text in zip(sites, read)
    ]
    return (" and " if words == [site.written for site in sites] else ", and ").join(words)


def _declaration_address(stage, name):
    """The address of a stage's declaration of the parameter or the setting
    `name`, as its definitions table records it, else the stage's origin."""
    definition = stored(stage, "definitions").get(
        Identity("parameter", stage=stage.name, field=name)
    ) or stored(stage, "definitions").get(Identity("setting", stage=stage.name, field=name))
    address = getattr(definition, "address", None)
    return address or stage.provenance.get("origin") or stage.name


# --- the values of one period reconciled ---

# for each binding kind whose values a period supplies: the kind of the
# shared names it values; the reader of a record's source is that of
# `SOURCE_READERS`
_SUPPLIED = {"calibration": "parameter", "settings": "setting"}


def period_calibrations(found, by_period, file=None):
    """The calibration mapping to bind at each position `(h, key)` of
    `found`, the positions `(h, key, address, record)` with the record the
    syntactic trellis holds at each, given `by_period`, the stage
    occurrences placed at the positions, by period and key, every position
    of each period among them: the record's own mapping where the period
    supplies nothing beyond it, the same object; a flat mapping of the
    record's values with the period's value for each shared parameter the
    record does not supply or supplies otherwise; and None for a position
    whose record is a stage object, which has no mapping to bind. The
    suppliers of a shared parameter are the records of its declaring stages
    and the calibration a stage object among them holds. Refused under
    `period-parameter-agreement` where two suppliers' values differ, or a
    supplied value decidably lies outside a declaring stage's set, and as
    `shared_parameters` refuses the declarations; a refusal of a value
    carries the notes `Stage occurrence: <address>` and `Binding kind:
    calibration`."""
    found, by_period = _period_levels(found, by_period)
    return _period_values(found, by_period, file, "calibration")


def period_settings(found, by_period, file=None):
    """The settings mapping to bind at each position of `found`, as
    `period_calibrations` answers the calibration mapping, for the settings
    two or more stages of a period declare in their methods files: the
    record's own mapping where the period
    supplies nothing beyond it, the same object; a flat mapping of the
    record's values with the period's value for each shared setting the
    record does not supply or supplies otherwise; and None for a position
    whose record is a stage object. The suppliers of a shared setting are
    the records of its declaring stages and the settings a stage object
    among them holds; two suppliers whose values differ are refused under
    `period-parameter-agreement`, the refusal carrying the notes `Stage
    occurrence: <address>` and `Binding kind: settings`."""
    found, by_period = _period_levels(found, by_period)
    return _period_values(found, by_period, file, "settings")


def _period_levels(found, by_period):
    """The records and placed stages with each stage read at its latest
    level."""
    positions = [(h, key, address, latest_level(record)) for h, key, address, record in found]
    stages = {
        h: {key: latest_level(stage) for key, stage in period.items()}
        for h, period in by_period.items()
    }
    return positions, stages


def _period_values(found, by_period, file, kind):
    """The mapping of the binding `kind` to bind at each position of `found`,
    as `period_calibrations` and `period_settings` answer it."""
    word, load = _SUPPLIED[kind], SOURCE_READERS[kind]
    effective = {}
    by_h = {}
    for h, key, address, record in found:
        by_h.setdefault(h, []).append((key, address, record))
    for h, places in by_h.items():
        where = f"periods[{h}]"
        shared = {
            name: parameter
            for name, parameter in shared_parameters(by_period[h], where, file).items()
            if parameter.kind == word
        }
        supplied = {}
        for key, address, record in places:
            if isinstance(record, ElaboratedStage):
                held = getattr(record.bindings, kind)
                supplied[key] = (dict(held) if held is not None else {}, address)
                effective[h, key] = None
            else:
                mapping = record[kind]
                try:
                    values = plain_python(load(mapping)) if mapping else {}
                except Exception as error:
                    # a source the reader refuses is a refused binding, as
                    # the operator's refusal of it is noted
                    error.add_note(f"Stage occurrence: {address}")
                    error.add_note(f"Binding kind: {kind}")
                    raise
                supplied[key] = (values, address)
                effective[h, key] = mapping
        period = {}
        for name, parameter in shared.items():
            suppliers = [
                (key, supplied[key][0][name])
                for key in parameter.keys
                if key in supplied and name in supplied[key][0]
            ]
            if not suppliers:
                continue
            first, value = suppliers[0]
            for key, other in suppliers[1:]:
                if not _equal(other, value):
                    _refuse_value(
                        f"the stages {first} and {key} of the period supply the {word} "
                        f"{name!r} with the values {value!r} and {other!r}; a {word} name "
                        f"names one {word} of the period, shared by the stages that declare "
                        f"it, so their sources supply it one value",
                        where,
                        file,
                        written=f"{name}: {value!r} ({_sources(first, places, kind)}); "
                        f"{other!r} ({_sources(key, places, kind)})",
                        write=f"one value of {name!r} in the sources of "
                        f"{', '.join(parameter.keys)}, or distinct names for distinct {word}s",
                        position=supplied[key][1],
                        kind=kind,
                    )
            for key in parameter.keys:
                declared = _declared_set(by_period[h][key], name, word)
                if _outside(value, declared):
                    _refuse_value(
                        f"the value {value!r} of the {word} {name!r}, supplied by {first}, "
                        f"lies outside the set {to_source(declared)} that {key} declares it "
                        f"with; a {word} name names one {word} of the period, so its "
                        f"value lies in the set every declaring stage writes",
                        where,
                        file,
                        written=f"{name}: {value!r} ({_sources(first, places, kind)}); "
                        f"{name} : {to_source(declared)} in {key}",
                        write=f"a value of {name!r} in {to_source(declared)}, or a declared set "
                        f"of {name!r} in every stage that holds the value",
                        position=supplied[first][1],
                        kind=kind,
                    )
            period[name] = value
        for key, address, record in places:
            if effective[h, key] is None:
                continue
            own = supplied[key][0]
            added = {
                name: value
                for name, value in period.items()
                if key in shared[name].keys and (name not in own or not _equal(own[name], value))
            }
            if added:
                effective[h, key] = {**own, **added}
    return effective


def _refuse_value(message, address, file, *, written, write, position, kind):
    """Raise the refusal of a supplied value, with the notes of a refused
    binding of `kind` at `position`."""
    error = FactoryError(
        message, rule=RULE, file=file, address=address, written=written, write=write
    )
    error.add_note(f"Stage occurrence: {position}")
    error.add_note(f"Binding kind: {kind}")
    raise error


def _declared_set(stage, name, word):
    """The set `stage` declares `name` with, the reals where it names none,
    read through the sets the stage defines by name."""
    declarations = parameter_sets(stage) if word == "parameter" else setting_sets(stage)
    setterm = declarations.get(name)
    return T.Named("ℝ") if setterm is None else sets.resolved(setterm, _set_definitions(stage))


def _outside(value, declared):
    """Whether a numeric value decidably lies outside a declared set, by
    `sets.within`; False where it is no finite number or is not decided."""
    # a value not decided here is read by the stage's own calibration
    if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
        return False
    point = T.Interval(
        T.Range(left=T.Closed(), lower=T.Number(value), upper=T.Number(value), right=T.Closed())
    )
    return sets.within(point, declared, {}) is False


def _equal(left, right):
    """Whether two supplied values are equal, as `already_bound` compares a
    held value with a given one."""
    try:
        return bool(plain_python(left) == plain_python(right))
    except (TypeError, ValueError):
        return False


def _sources(key, places, kind):
    """The sources of the binding of `kind` at the position `key` of
    `places`, in words."""
    record = next(record for other, _, record in places if other == key)
    if isinstance(record, ElaboratedStage):
        source = record.provenance.get("sources", {}).get(kind, {})
        return "its binding from " + str(source.get("path") or source.get("origin") or "memory")
    entries = []
    if isinstance(record.get("provenance"), Mapping):
        entries = record["provenance"].get("source_lists", {}).get(kind, [])
    names = [
        entry.get("source") or (f"${entry['slot']}" if entry.get("slot") else None)
        for entry in entries
    ]
    names = [name for name in names if name]
    return ", ".join(names) if names else "its record"
