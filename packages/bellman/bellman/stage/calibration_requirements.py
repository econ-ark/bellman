"""The check of parameter values against the declared sets of the parameter
definitions, and of each derived parameter's value against the set its
definition declares.

The membership of a value in a declared set is decided from the one table of
the primitive sets, `vocabulary.PRIMITIVE_SETS`, and the endpoints `sets.py`
reads, so that a set has one table and one reading. A value of a collection,
`q : I → A`, is a sequence of one entry per member of `I` in the set's order,
or a mapping keyed by the members. An endpoint, or a side of a condition,
that is a bare name valued at `inf` or `-inf` is read as that infinity."""

import math
import operator
from collections.abc import Mapping, Sequence

from bellman.fold.block_lines import parameter_sets
from bellman.fold.derived_parameters import derived_order, derived_value, derived_value_of
from bellman.fold.stage_names import StageNames
from bellman.native.identity import Identity
from bellman.native.predicates import And, Compare, IsInteger, Member, Not, Or
from bellman.native.records import UNDECLARED_SET, Condition
from bellman.native.versions import StageVersion, stored
from bellman.refusals import ConstructionError
from bellman.syntax import terms as T
from bellman.syntax.source import condition_text, is_infinity, may_hold_infinity, to_source
from bellman.syntax.vocabulary import EXTENDED_REAL, INTEGER, PRIMITIVE_SETS
from bellman.syntax.walk import nodes
from bellman.typing import sets
from bellman.typing.declarations import derived_parameter_fault, derived_parameters_read

# --- the check of the parameter values against their declared sets ---


def calibration_requirements(stage, values):
    """The memberships a calibration leaves to be established: a missing
    value and a value outside its declared set are refused, and a membership
    this module does not decide is answered as a required
    `calibration-domain-membership` obligation.

    The checker reads the retained set terms of the declared parameter
    domains (a reserved glyph, a named set of the definitions table, an
    interval whose endpoints are numbers or valued parameters, a finite set
    of labels, an integer range, a listed set of numbers, a product, a set
    of functions, a union, a difference and a set with conditions, whose
    conditions compare terms of numbers and valued parameters). It does not
    interpret equations, functions or source strings. Every declared
    parameter needs a value. A value for a derived parameter, which its
    definition gives, is refused under `derived-parameter` at the definition.

    Where a set reads another parameter, as a bound or as an endpoint, a
    faulty value is refused at its own parameter and not at the parameter
    whose set reads it, in whatever order the file declares the two
    (`judged`).

    The values are judged in three steps. The declared values are judged
    first, so that a fault they decide alone is refused at its own
    parameter. The derived parameters are then valued (`_derived_values`),
    which refuses a definition that has no value; before a definition is
    evaluated, each value it reads is judged against its own declared set,
    with the values that set reads, so that a value outside its set is
    refused at its own name, and not at a definition that computes with it
    or at a name whose set reads it. Last, at the declared and the derived
    values together, the set each derived parameter's definition declares,
    `q : (0,1) := (β*R)^(1/ρ)/R`, is judged with every membership the
    earlier steps left undecided, such as a bound that reads a derived
    parameter whose own definition reads the bounded parameter; a derived
    value outside its set is refused as a parameter's is, naming the
    definition and the values it reads.

    In each step a set of which a bound has no value at the values, `β : (0,
    1/(R - 2))` at R = 2, is refused at its own name, with the bound, the
    values it reads and the operation that fails. A bound is valued as a
    derived parameter's definition is, so it may call `log`, `exp`, `sqrt`,
    `abs`, `min` and `max` (`_bound_at`), and one that computes with a name
    valued at an infinity, or with the written `inf`, has no value. A bound
    that reads a name without a value yet, an expectation, or a call of a
    function that the stage defines, leaves the membership undecided.
    """
    definitions = dict(stored(stage, "definitions"))
    _refuse_derived_values(stage, definitions, values)
    # a parameter declared without a set lies in the reals
    declared = {name: setexpr or T.Named("ℝ") for name, setexpr in parameter_sets(stage).items()}
    undecided = _undecided(stage, definitions, declared, values)
    derived = _derived_values(stage, definitions, declared, undecided, values)
    if derived:
        declared = _sets_to_judge(definitions, declared, undecided)
        values = {**values, **derived}
        undecided = _undecided(stage, definitions, declared, values)
    return tuple(
        Condition(
            condition="calibration-domain-membership",
            entries=(
                _judged_identity(stage, definitions, name),
                declared_set_reference(stage, setexpr),
            ),
            status="required",
            explanation=f"The value {values[name]!r} of {name} "
            f"must belong to {to_source(setexpr)}.",
        )
        for name, setexpr in declared.items()
        if name in undecided
    )


def _sets_to_judge(definitions, declared, undecided):
    """The sets that the declared values do not decide, by name and in the
    order of the file."""
    return {
        d.identity.field: d.coordinates[0][1]
        if d.kind == "derived_parameter"
        else declared[d.identity.field]
        for d in definitions.values()
        if (d.kind == "derived_parameter" and d.coordinates)
        or (d.kind == "parameter" and d.identity.field in undecided)
    }


def _derived_values(stage, definitions, declared, undecided, values):
    """The value of each derived parameter at `values`, by name and in file
    order, a value judged against its set before a definition reads it."""
    # a definition may compute with a value only where the value lies in its
    # set, as `μ := log(s)` has a value where `s` is positive; every order of
    # evaluation gives each definition the same value
    order = derived_order(stored(stage, "definitions"))
    by_name = {definition.identity.field: definition for definition in order}
    # the sets still to be judged, by name and in the order of the file
    open_sets = _sets_to_judge(definitions, declared, undecided)
    names = {*declared, *by_name}
    set_terms = _set_terms(definitions)
    # the derived parameters that the value of each one needs, itself among
    # them; `order` lists each after those its definition reads
    needs = {}
    for name, definition in by_name.items():
        own = derived_parameters_read(definition.equations[0], by_name)
        needs[name] = {name}.union(*(needs[other] for other in own))
    found, active = {}, set()

    def read_by(setexpr):
        # the names a set reads, also through the sets the file defines by
        # name, as `membership` reads them; each named set is read once
        read, seen, pending = [], set(), [setexpr]
        while pending:
            term = pending.pop()
            read.extend(derived_parameters_read(term, names))
            for node in nodes(term):
                named = isinstance(node, T.Named) and node.name in set_terms
                if named and node.name not in seen:
                    seen.add(node.name)
                    pending.append(set_terms[node.name])
        return read

    def judge(read):
        # the names of `read` whose sets are still to be judged and that
        # have a value, in the order of the file, in which `judged` names
        # the first of several faulty values. Only a value that lies
        # outside its set by itself is refused here; a value that lies
        # outside its set only at the value of a name that is faulty or
        # not yet decided waits for the judgment that follows the last
        # definition, where every value is present
        at = {**values, **found}
        group = {
            name: setexpr for name, setexpr in open_sets.items() if name in read and name in at
        }
        if group:
            still = _undecided(stage, definitions, group, at, by_itself=True)
            for name in group:
                if name not in still:
                    del open_sets[name]

    def value(name):
        if name in found:
            return
        active.add(name)
        # the names the definition reads and, with each whose set is still
        # to be judged, the names that set reads, and so on: `judged`
        # refuses a faulty value at its own name, and not at a name whose
        # set reads it, among the names it is given
        read = list(derived_parameters_read(by_name[name].equations[0], names))
        for other in read:  # the list grows while it is read
            if other in open_sets:
                for more in read_by(open_sets[other]):
                    if more not in read:
                        read.append(more)
            # a derived parameter is valued before it is read or judged. One
            # that a set reads waits where its value needs a derived
            # parameter that is being valued, and that set is judged later;
            # one that the definition reads needs none, since the
            # definitions form no cycle (`derived_order`)
            if other in by_name and not needs[other] & active:
                value(other)
        judge(read)
        found[name] = derived_value_of(stage, by_name[name], {**values, **found})
        active.discard(name)

    for definition in order:
        value(definition.identity.field)
    return {
        d.identity.field: found[d.identity.field]
        for d in stored(stage, "definitions").values()
        if d.kind == "derived_parameter"
    }


def _undecided(stage, definitions, declared, values, by_itself=False):
    """The names of `declared`, each a parameter or a derived parameter with
    its set, whose membership is not decided at `values`."""
    undecided = set()
    for name, status, reason in judged(stage, definitions, declared, values, by_itself=by_itself):
        if status is True:
            continue
        identity = _judged_identity(stage, definitions, name)
        kind = "derived parameter" if identity.kind == "derived" else "parameter"
        # a refusal says where, what happened, why and what to write
        where = (
            f"stage {stage.name!r}, {kind} {name!r} "
            f"(address {_parameter_address(stage, identity)!r})"
        )
        if status is UNVALUED:
            raise ValueError(
                f"{where}: the calibration source supplies no value for it; every declared "
                "parameter is valued when values are bound; "
                f"write `{name}: <value>` in the calibration source"
            )
        if status is UNVALUED_BOUND:
            raise ValueError(f"{where}: {reason}")
        if status is False and identity.kind == "derived":
            raise ValueError(_derived_outside(stage, where, definitions, identity, values, reason))
        if status is False:
            raise ValueError(_outside(where, declared[name], values[name], reason))
        undecided.add(name)
    return undecided


def _judged_identity(stage, definitions, name):
    """The identity of a name whose value is judged: a derived parameter's
    where the stage defines one of that name, a parameter's otherwise."""
    derived = Identity("derived", stage=stage.name, field=name)
    if derived in definitions:
        return derived
    return Identity("parameter", stage=stage.name, field=name)


def judged(stage, definitions, declared, values, settled=None, by_itself=False):
    """The membership of each value in its declared set, as `(name, status,
    reason)` in the order in which a refusal is to be given. `declared` maps
    each name to its set, None for a name with no set to judge; `values`
    holds the value of each name; and `settled` holds the values of an
    earlier binding, the calibration and the derived parameters' values at
    it where settings are judged. The status
    is that of `membership` at all the values, or `UNVALUED` for a name
    `values` does not hold.

    A set may read another name, as a bound or as an endpoint, `β : (0,1) @
    (0, R)`, so a value may lie outside its set only because a value it
    reads is faulty. The faulty names that stand first are therefore those
    without a value and those whose value lies outside its set also when the
    other faulty values are left out, in the order of the file: a faulty
    value is refused at its own name, and not at a name whose set reads it,
    in whatever order the file declares the two. The other
    names follow in the order of the file, so that where every faulty value
    reads another, the first of the file is named. With `by_itself`, a
    faulty value is judged again with the values of the names that are not
    decided left out as well, since one of them may prove faulty where more
    values are present, and a faulty name that does not then stand first is
    answered as not decided: its value lies outside its set only where the
    value of such a name is read.

    A name whose set has a bound without a value at the values, `β : (0,
    1/(R - 2))` at R = 2, has the status `UNVALUED_BOUND`, with the reason
    that names the bound and the values it reads. It is a faulty name, and
    is ordered as the others are. So is a name whose set has a bound that
    computes with the written infinity, `(0, 2*inf)`, except in a stage that
    declares a name `inf`: there a bound reads that name where it has a
    value, as before, and the membership is not decided where it has none."""
    everything = {**(settled or {}), **values}
    declares_inf = any(identity.field == "inf" for identity in definitions)
    # a key `inf` of a calibration source or of a settings source is no name
    # of a stage that declares none, so it gives the written infinity no value
    if not declares_inf:
        everything.pop("inf", None)

    def faulty_status(status):
        return status is False or status is UNVALUED or status is UNVALUED_BOUND

    def judge(name, at):
        if name not in values:
            return UNVALUED, ""
        if declared[name] is None:
            return True, ""
        try:
            return membership(stage, definitions, declared[name], values[name], at)
        except _UnvaluedBound as fault:
            if fault.at_no_values and declares_inf:
                return _UNDECIDED, ""
            return UNVALUED_BOUND, _bound_reason(stage, definitions, declared[name], fault, at)

    answers = {name: judge(name, everything) for name in declared}
    faulty = [name for name, (status, _) in answers.items() if faulty_status(status)]
    # the names whose values are left out when a faulty value is judged
    # again: the faulty ones and, with `by_itself`, those not decided, each
    # of which may prove faulty where more values are present
    doubtful = faulty
    if by_itself:
        doubtful = [name for name, (status, _) in answers.items() if status is not True]
    first = []
    for name in faulty:
        others = {
            read: value
            for read, value in everything.items()
            if read == name or read not in doubtful
        }
        status, reason = judge(name, others)
        if faulty_status(status):
            # the reason names what the value breaks by itself
            answers[name] = (status, reason)
            first.append(name)
    if by_itself:
        for name in faulty:
            if name not in first:
                answers[name] = (_UNDECIDED, "")
    return [
        (name, *answers[name])
        for name in first + [name for name in declared if name not in first]
    ]


def _outside(where, setexpr, value, reason):
    """The sentence that refuses a parameter's value outside its declared
    set: where, why and what to write."""
    declared = "ℝ" if setexpr is None else to_source(setexpr)
    reason = reason or f"the value {value!r} lies outside the declared set {declared}"
    return (
        f"{where}: {reason}; a parameter's value lies in the set its declaration names; "
        f"write a value in {declared}"
    )


def _derived_outside(stage, where, definitions, identity, values, reason):
    """The sentence that refuses a derived parameter's value outside the set
    its definition declares: where, its value, why and what to write."""
    definition = definitions[identity]
    name, term = identity.field, definition.equations[0]
    setexpr = definition.coordinates[0][1]
    declared = to_source(setexpr)
    names = StageNames(stage)
    # the sentence names the declared parameters the definition and the set
    # read, since the calibration supplies their values alone
    named ={held.field for held in names.parameters((term, setexpr))}
    read = [parameter for parameter in parameter_sets(stage) if parameter in named]
    at = ", ".join(f"{parameter} = {values[parameter]!r}" for parameter in read)
    listed = " and ".join(", ".join(read).rsplit(", ", 1))
    if reason and reason != f"the value {values[name]!r} lies outside the declared set {declared}":
        detail = f": {reason}"
    else:
        others = [
            _valued(stage, definitions, other, values[other])
            for other in derived_parameters_read(setexpr, names.derived)
            if other != name and other in values
        ]
        detail = f", where {', '.join(others)}" if others else ""
    return (
        f"{where}: the value {values[name]!r} of {name}, which the stage defines as "
        f"`{to_source(term)}`, lies outside the declared set {declared}"
        + (f" at {at}" if read else "")
        + detail
        + "; a derived parameter's value lies in the set its definition declares; write "
        + (
            f"values of {listed} at which {name} lies in {declared}"
            if read
            else f"a definition of {name} whose value lies in {declared}"
        )
    )


def _valued(stage, definitions, name, value):
    """A name with the value a refusal reads it at, a derived parameter
    followed by its definition."""
    derived = definitions.get(Identity("derived", stage=stage.name, field=name))
    if derived is None:
        return f"{name} = {value!r}"
    return (
        f"{name} = {value!r} (the derived parameter {name} := {to_source(derived.equations[0])})"
    )


def _refuse_derived_values(stage, definitions, values):
    """The refusal, under `derived-parameter` at the definition, of a
    calibration source that supplies a value for a derived parameter."""
    for definition in definitions.values():
        name = definition.identity.field
        if definition.kind != "derived_parameter" or name not in values:
            continue
        raise ConstructionError(
            f"stage {stage.name!r}, derived parameter {name!r}: the calibration source supplies "
            f"the value {values[name]!r} for {name}, which the stage defines as "
            f"`{to_source(definition.equations[0])}`; a derived parameter takes its value from "
            "its definition at the calibration, and the calibration supplies none",
            stage=stage.name,
            address=definition.address,
            rule="derived-parameter",
            write=f"Remove {name} from the calibration source",
        )


def collection_values(stage, values):
    """The calibration values with every collection written as a mapping
    replaced by the sequence of its entries in the order of the members of
    its index set at the values, level by level, so that the version binds
    one representation and a compiled kernel reads an array; a value that
    is no collection, or that the checks have not admitted, is left as it
    is."""
    definitions = dict(stored(stage, "definitions"))
    set_terms = _set_terms(definitions)
    bound = dict(values)
    for name, setexpr in parameter_sets(stage).items():
        if name in bound and setexpr is not None:
            bound[name] = _sequenced(setexpr, bound[name], values, set_terms)
    return bound


def _sequenced(setexpr, value, values, set_terms):
    """A collection's value as nested sequences in member order, where the
    set is a set of functions whose members are decided, else the value."""
    indexed = sets.index_sets(setexpr, set_terms)
    if indexed is None:
        return value
    first, rest = indexed
    members = sets.finite_members(first, values, set_terms)
    if members is None:
        return value
    if isinstance(value, Mapping):
        entries = []
        for member in members:
            key = next((k for k in value if sets.key_position((member,), k) == 0), None)
            if key is None:
                return value
            entries.append(value[key])
    elif isinstance(value, Sequence) and not isinstance(value, str) and len(value) == len(members):
        entries = list(value)
    else:
        return value
    return tuple(_sequenced(rest, entry, values, set_terms) for entry in entries)


# the answer of a membership the module does not decide
_UNDECIDED = object()

# the answer for a name the values do not hold
UNVALUED = object()

# the answer of `judged` for a name whose declared set has a bound without a
# value at the values
UNVALUED_BOUND = object()


class _UnvaluedBound(ValueError):
    """A bound of a declared set that has no value at the values it is read
    at, although every name it reads has a number there. `bound` is the
    bound's term. `reason` is the sentence that names the operation that
    fails, as the evaluator of a derived parameter's definition words it
    (`derived_value`). `at_no_values` is true for a bound that has a value
    at no values, since it computes with the written infinity. `membership`
    raises it, and `judged` answers it as the status `UNVALUED_BOUND`."""

    def __init__(self, bound, reason, at_no_values=False):
        super().__init__(reason)
        self.bound, self.reason, self.at_no_values = bound, reason, at_no_values


class _BoundReason(str):
    """The sentence that refuses a declared set of which a bound has no
    value, with `read`, the names that bound reads, in the order of its
    text. The check of the settings relates its refusal to the key of each
    of them (`binding_verbs`)."""

    def __new__(cls, sentence, read):
        reason = super().__new__(cls, sentence)
        reason.read = tuple(read)
        return reason


def _bound_reason(stage, definitions, setexpr, fault, values):
    """The reason that refuses the declared set `setexpr`, of which the
    bound of `fault` has no value at `values`."""
    written = to_source(fault.bound)
    read = () if fault.at_no_values else derived_parameters_read(fault.bound, values)
    at = ", ".join(_valued(stage, definitions, name, values[name]) for name in read)
    advice = "another bound"
    if at:
        advice = f"values at which `{written}` has a value, or {advice}"
    return _BoundReason(
        f"the bound `{written}` of the declared set {to_source(setexpr)} has no value"
        + (f" at {at}" if at else "")
        + f": {fault.reason}; a declared set is defined at the values only where each of its "
        f"bounds has a value; write {advice}",
        read,
    )


def declared_set_terms(stage):
    """The sets a stage defines by name, through which the predicates decided
    at calibration read a named set."""
    return _set_terms(stored(stage, "definitions"))


def _set_terms(definitions):
    """The sets a stage defines by name, through which a name is read."""
    return {
        identity.field: definition.equations[0]
        for identity, definition in definitions.items()
        if definition.kind == "set" and definition.equations
    }


def membership(stage, definitions, setexpr, value, values, active=frozenset(), path=()):
    """Whether a value lies in a declared set: `(True, "")`, `(False,
    reason)` or `(_UNDECIDED, "")`, which the check of the parameter values
    at calibration and the check of the declared settings at configuration
    (`binding_verbs`) both read. A primitive set is read from its domain,
    a set the file defines through its definition, an interval from its
    endpoints at the values, a finite set of labels from its members, an
    integer range or a listed set from its members at the values, a product
    entry by entry, a set of functions key by key and a set with conditions
    from its base and its conditions at the values (`_conditioned`). A value
    lies in a union where it lies in one member and outside it where it lies
    outside every member; it lies in a difference where it lies in the left
    side and outside the right side, and outside it where it lies outside
    the left side or in the right side; the reason of either refusal names
    the whole set, and a part that is not decided leaves the whole
    undecided where the other parts do not decide it. A set of extended
    reals holds every finite number and the infinities of the sides it
    reaches, `inf` for `ℝ_{+∞}`, `-inf` for `ℝ_{-∞}` and both for `ℝ̄`; a
    value there that is no number is not decided. A set the file does not
    define and any other form are not decided. `values` holds the value of
    each name an endpoint or a side of a condition may read: the declared
    parameters' and, where the caller has computed them, the derived
    parameters' (`calibration_requirements`); an endpoint or a side that
    reads a name `values` does not hold is not decided. `path` names the
    keys that lead to the value inside a collection, for the reason of a
    refusal.

    A bound whose arithmetic has no value at `values`, although every name it
    reads has a number there, `1/(R - 2)` at R = 2, gives none of the three
    answers: the set is no set at those values, and `_UnvaluedBound` is
    raised (`_bound_at`), which `judged` answers as `UNVALUED_BOUND`."""
    set_terms = _set_terms(definitions)
    at = _at(path)

    def outside(declared):
        if path:
            return False, f"the entry{at} {value!r} lies outside {declared}"
        return False, f"the value {value!r} lies outside the declared set {declared}"

    if isinstance(setexpr, T.Space):
        return membership(stage, definitions, setexpr.set, value, values, active, path)
    if isinstance(setexpr, T.Named):
        primitive = PRIMITIVE_SETS.get(setexpr.name)
        if primitive is not None:
            if primitive.kind == EXTENDED_REAL:
                # a finite number lies in every set of extended reals, and
                # an infinity in those that reach its side; the membership
                # of a value that is no number is not decided
                if _is_finite(value):
                    return True, ""
                if not _is_infinity(value):
                    return _UNDECIDED, ""
                held = may_hold_infinity(setexpr, negative=value < 0)
                return (True, "") if held else outside(setexpr.name)
            if primitive.domain is None:
                return _UNDECIDED, ""
            answer = _in_primitive_domain(primitive.domain, value)
            return (answer, "") if answer is not False else outside(setexpr.name)
        identity = Identity("set", stage=stage.name, field=setexpr.name)
        if identity in active:
            return _UNDECIDED, ""
        definition = definitions.get(identity)
        if definition is None or definition.kind != "set":
            return _UNDECIDED, ""
        return membership(
            stage, definitions, definition.equations[0], value, values, active | {identity}, path
        )
    if isinstance(setexpr, T.Interval):
        if not _is_number(value):
            return outside(to_source(setexpr))
        bounds = sets.endpoints(setexpr)
        if bounds is None:
            bounds = _valued_endpoints(setexpr, values, functions_defined(definitions))
        if bounds is None:
            return _UNDECIDED, ""
        return (True, "") if _inside_bounds(value, bounds) else outside(to_source(setexpr))
    if isinstance(setexpr, T.FiniteSet):
        if isinstance(value, bool):
            member = "true" if value else "false"
            return (True, "") if member in setexpr.members else outside(to_source(setexpr))
        if isinstance(value, str) and not isinstance(value, bool) and value in setexpr.members:
            return True, ""
        return outside(to_source(setexpr))
    if isinstance(setexpr, (T.IntegerRange, T.Points)):
        members = sets.finite_members(setexpr, values, set_terms)
        if members is None:
            return _UNDECIDED, ""
        if not sets.is_number(value):
            return False, f"the value{at} {value!r} is no number of {to_source(setexpr)}"
        if sets.key_position(members, value) is None:
            return (
                False,
                f"the value{at} {value!r} is none of the members {_listed(members)} of "
                f"{to_source(setexpr)} at the values",
            )
        return True, ""
    if isinstance(setexpr, T.Product):
        if isinstance(value, str) or not isinstance(value, Sequence):
            return False, (
                f"the value{at} {value!r} is one value where {to_source(setexpr)} has "
                f"{len(setexpr.factors)} coordinates; write one entry per coordinate"
            )
        if len(value) != len(setexpr.factors):
            return False, (
                f"the value{at} has {len(value)} entries where {to_source(setexpr)} has "
                f"{len(setexpr.factors)} coordinates"
            )
        return _entries(
            stage, definitions, setexpr.factors, value, values, active, path, positional=True
        )
    if isinstance(setexpr, T.Functions):
        indexed = sets.index_sets(setexpr, set_terms)
        if indexed is None:
            return (_UNDECIDED, "") if callable(value) else outside(to_source(setexpr))
        first, rest = indexed
        members = sets.finite_members(first, values, set_terms)
        if members is None:
            return _UNDECIDED, ""
        if isinstance(value, Mapping):
            matched, keys = {}, list(value)
            for member in members:
                keys_of_member = [key for key in keys if sets.key_position((member,), key) == 0]
                if not keys_of_member:
                    return False, (
                        f"the value{at} supplies no entry at the key {member!r} of "
                        f"{to_source(first)}, whose members at the values are {_listed(members)}"
                    )
                if len(keys_of_member) > 1:
                    return False, (
                        f"the value{at} supplies the keys {keys_of_member[0]!r} and "
                        f"{keys_of_member[1]!r}, which are "
                        f"one number, the member {member!r} of {to_source(first)}; write one "
                        f"entry per member"
                    )
                matched[member] = value[keys_of_member[0]]
                for key in keys_of_member:
                    keys.remove(key)
            if keys:
                return False, (
                    f"the value{at} supplies an entry at the key {keys[0]!r}, which is no member "
                    f"of {to_source(first)}; the members at the values are {_listed(members)}"
                )
            entries = [matched[member] for member in members]
        elif isinstance(value, Sequence) and not isinstance(value, str):
            if len(value) != len(members):
                return False, (
                    f"the value{at} has {len(value)} entries where {to_source(first)} has "
                    f"{len(members)} members at the values, {_listed(members)}; write one entry "
                    f"per member, in the order of the members"
                )
            entries = list(value)
        else:
            return False, (
                f"the value{at} {value!r} is one value where {to_source(setexpr)} takes one entry "
                f"per member of {to_source(first)}; write a sequence or a mapping"
            )
        return _entries(
            stage, definitions, [rest] * len(members), entries, values, active, path, keys=members
        )
    if isinstance(setexpr, T.Comprehension):
        return _conditioned(stage, definitions, setexpr, value, values, active, path)
    if isinstance(setexpr, (T.SetUnion, T.SetDifference)):
        union = isinstance(setexpr, T.SetUnion)
        parts = setexpr.members if union else (setexpr.left, setexpr.right)
        answers = [
            membership(stage, definitions, part, value, values, active, path)[0]
            for part in parts
        ]
        combined = _combined(union, answers)
        if combined is False:
            return outside(to_source(setexpr))
        return (True, "") if combined else (_UNDECIDED, "")
    return _UNDECIDED, ""


def _combined(union, answers):
    """The answer of a union, where `union` is true, or else of a difference,
    from the `answers` of its parts: True, False, or None where they leave it
    undecided."""
    if union:
        held = True in answers
        excluded = all(answer is False for answer in answers)
    else:
        held = answers[0] is True and answers[1] is False
        excluded = answers[0] is False or answers[1] is True
    return False if excluded else True if held else None


# the comparison of two numbers that each relation of a condition of a set
# states
_COMPARISON_OF_RELATION = {
    T.Lt: operator.lt,
    T.Le: operator.le,
    T.Eq: operator.eq,
    T.Ge: operator.ge,
    T.Gt: operator.gt,
}


def _conditioned(stage, definitions, setexpr, value, values, active, path):
    """The membership of a value in a set with conditions, from its base and
    its conditions at the values."""
    coordinate = _bound_coordinate(setexpr)
    if coordinate is None:
        return _UNDECIDED, ""
    status, reason = membership(stage, definitions, setexpr.base, value, values, active, path)
    if status is False:
        return False, reason
    bound = coordinate.stem
    # the name the set binds is read at the value, also where a parameter has
    # that spelling
    at_value = {**values, bound: value}
    failed, undecided = _conditions_at(setexpr, bound, at_value, functions_defined(definitions))
    if failed is not None:
        named = derived_parameters_read(failed.left, values) + derived_parameters_read(
            failed.right, values
        )
        read = ", ".join(
            _valued(stage, definitions, name, values[name])
            for name in values
            if name in named and name != bound
        )
        where = f" at {read}" if read else ""
        return False, (
            f"the value{_at(path)} {value!r} does not satisfy the condition "
            f"{condition_text(failed)} of the declared set{where}"
        )
    return (_UNDECIDED, "") if undecided or status is _UNDECIDED else (True, "")


def _bound_coordinate(setexpr):
    """The coordinate a set with conditions binds, where it binds one
    coordinate and has a base; None otherwise."""
    coordinates = setexpr.bound.coordinates if isinstance(setexpr.bound, T.Subject) else ()
    if (
        len(coordinates) != 1
        or not isinstance(coordinates[0], T.Coordinate)
        or setexpr.base is None
    ):
        return None
    return coordinates[0]


def _conditions_at(setexpr, bound, at_value, own_functions=frozenset()):
    """The first condition of `setexpr` that compares two numbers and is false
    at `at_value`, or None, and whether one before it is not decided."""
    undecided = False
    for condition in setexpr.conds:
        compare = _COMPARISON_OF_RELATION.get(type(getattr(condition, "op", None)))
        if compare is None:
            undecided = True
            continue
        left, right = (
            _side_at(side, bound, at_value, own_functions)
            for side in (condition.left, condition.right)
        )
        if left is None or right is None:
            undecided = True
        elif not compare(left, right):
            return condition, undecided
    return None, undecided


def _side_at(term, bound, values, own_functions=frozenset()):
    """The number a side of a condition denotes at the values, None where it
    is not decided."""
    if derived_parameters_read(term, (bound,)):
        return _endpoint_at(term, values, math.inf)
    return _bound_at(term, values, math.inf, own_functions)


def _is_infinity(value):
    """Whether a value is the float `inf` or `-inf`."""
    return type(value) is float and math.isinf(value)


def _infinite_value(term, values):
    """The infinity that a bare name `term` is valued at, `inf` or `-inf`,
    where `values` holds an infinite float for it; None otherwise."""
    if not (isinstance(term, T.Sym) and isinstance(term.symbol, T.Constant)):
        return None
    for name in sets.parameters_read(term) or ():
        if _is_infinity(values.get(name)):
            return values[name]
    return None


def _endpoint_at(term, values, infinity):
    """The number an interval endpoint denotes at the values, an infinity
    included, None where it is not decided."""
    # the negation of a name valued at an infinity is no endpoint read here;
    # `_bound_at` answers that it has no value
    named = _infinite_value(term, values)
    if named is not None:
        return named
    if is_infinity(term, negative=False):
        return abs(infinity)
    if is_infinity(term, negative=True):
        return -abs(infinity)
    return sets.number_at(term, values).value


def _bound_at(term, values, infinity, own_functions=frozenset()):
    """The number a bound of a declared set denotes at the values, read as an
    interval endpoint is or else as a derived parameter's definition is. A
    bound that calls one of `own_functions`, the functions that the stage
    defines, is not decided: such a call is no call of a function of the
    language, also where the two carry one name."""
    value = _endpoint_at(term, values, infinity)
    if value is not None:
        return value
    if any(isinstance(node, T.Call) and node.fun in own_functions for node in nodes(term)):
        return None
    valued = {
        name: held for name, held in values.items() if sets.is_number(held) or _is_infinity(held)
    }
    if derived_parameter_fault("", term, valued, (), {}) is not None:
        # the written infinity is the one form that no definition admits
        # here: read as a name valued at an infinity, the bound has no fault
        if (
            "inf" not in valued
            and derived_parameter_fault("", term, {**valued, "inf": math.inf}, (), {}) is None
        ):
            raise _UnvaluedBound(term, _COMPUTES_WITH_THE_INFINITY, at_no_values=True)
        return None
    try:
        return derived_value(term, valued)
    except ValueError as fault:
        raise _UnvaluedBound(term, str(fault)) from None


# why a bound that computes with the written infinity has no value
_COMPUTES_WITH_THE_INFINITY = "it computes with `inf`, and no arithmetic of infinities is defined"


def _entries(
    stage, definitions, sets_of, entries, values, active, path, positional=False, keys=()
):
    """The membership of each entry of a product or a collection in its set,
    decided by the first entry outside its set."""
    undecided = False
    for index, (setexpr, entry) in enumerate(zip(sets_of, entries)):
        key = _Position(index + 1) if positional else keys[index]
        status, reason = membership(
            stage, definitions, setexpr, entry, values, active, path + (key,)
        )
        if status is False:
            return False, reason
        if status is _UNDECIDED:
            undecided = True
    return (_UNDECIDED, "") if undecided else (True, "")


class _Position(int):
    """The position of an entry of a product, counted from one, told apart
    from a key of a collection in the words of a refusal."""

    def __repr__(self):
        return f"position {int(self)}"


def _at(path):
    """The words naming the place of an entry inside a collection: ` at the
    key 2`, ` at position 3`, ` at (1, 2)`, nothing for the value itself."""
    if not path:
        return ""
    if len(path) == 1:
        return f" at {path[0]!r}" if isinstance(path[0], _Position) else f" at the key {path[0]!r}"
    return (
        " at ("
        + ", ".join(repr(int(key)) if isinstance(key, _Position) else repr(key) for key in path)
        + ")"
    )


def _listed(members):
    """The members of a finite set as the file would list them."""
    return "(" + ", ".join(repr(member) for member in members) + ")"


def functions_defined(definitions):
    """The names that a definitions table defines as a function, an alias of
    a function or a correspondence: the names that a term may call."""
    return frozenset(
        identity.field
        for identity, definition in definitions.items()
        if definition.kind in ("function", "function_alias", "correspondence")
    )


def _valued_endpoints(setexpr, values, own_functions=frozenset()):
    """The bounds of an interval whose endpoints name parameters, read at the
    values; None where an endpoint is not decided."""
    bounds = setexpr.bounds
    if not isinstance(bounds, T.Range) or bounds.left is None or bounds.right is None:
        return None
    lower, upper = (
        _bound_at(bounds.lower, values, -math.inf, own_functions),
        _bound_at(bounds.upper, values, math.inf, own_functions),
    )
    if lower is None or upper is None:
        return None
    return sets.Bounds(
        lower=lower,
        lower_closed=isinstance(bounds.left, T.Closed),
        upper=upper,
        upper_closed=isinstance(bounds.right, T.Closed),
    )


def _inside_bounds(point, bounds):
    """Whether a number lies inside `bounds`, a `sets.Bounds`, each end
    compared with its closure."""
    lower = point >= bounds.lower if bounds.lower_closed else point > bounds.lower
    upper = point <= bounds.upper if bounds.upper_closed else point < bounds.upper
    return lower and upper


def _in_primitive_domain(domain, value):
    """Whether a value lies in the domain of a primitive set: True, False, or
    `_UNDECIDED`."""
    if domain == "primitive:boolean":
        return type(value) is bool
    if domain == "primitive:extended-real":
        return _is_number(value)
    if domain == "primitive:real":
        return _is_finite(value)
    if domain == "primitive:positive-real":
        return _is_finite(value) and value > 0
    if domain == "primitive:nonnegative-real":
        return _is_finite(value) and value >= 0
    if domain in ("primitive:integer", "primitive:natural"):
        integral = _is_finite(value) and (type(value) is int or value.is_integer())
        if not integral or domain == "primitive:integer":
            return integral
        return _UNDECIDED if value == 0 else value > 0
    return _UNDECIDED


def _is_number(value):
    """Whether a value is an integer or a float other than NaN."""
    return type(value) in (int, float) and not (type(value) is float and math.isnan(value))


def _is_finite(value):
    """Whether a value is an integer or a finite float."""
    return _is_number(value) and (type(value) is int or math.isfinite(value))


def _parameter_address(stage, identity):
    """The authored address of a parameter's declaration in the definitions
    table of a `StageVersion`; None on a `WorkingStage`."""
    if not isinstance(stage, StageVersion):
        return None
    return getattr(stored(stage, "definitions").get(identity), "address", None)


# --- the declared set an obligation names ---


def declared_set_reference(stage, setexpr):
    """The declared set an obligation names: the identity of a named set the
    stage defines, the retained set term for a primitive set and for every
    other form, and the record of an undeclared set where the declaration names
    none."""
    if setexpr is None:
        return UNDECLARED_SET
    if isinstance(setexpr, T.Named) and setexpr.name not in PRIMITIVE_SETS:
        return Identity("set", stage=stage.name, field=setexpr.name)
    return setexpr


# --- a retained predicate read at parameter values ---


def predicate_value(predicate, values, set_terms=None, own_functions=frozenset()):
    """The `sets.NumberValue` of a retained numeric predicate, its value None
    for unsupported terms. `set_terms` are the sets the stage defines by
    name, through which a named index set is read, and `own_functions` the
    functions the stage defines (`functions_defined`), a call of which in a
    bound leaves the bound undecided.

    Both branches are read before deciding a conjunction or disjunction, so a
    true parameter comparison cannot establish a condition on an unbound field.
    Two numbers are compared through doubles where either is one, as `==`
    compares two keys. The inclusion `A ⊆ B` of two
    finite index sets and the membership of a number in one are decided from
    their members at the values, and the membership of a number in a union
    or a difference from its membership in each part (`_number_in`). The
    membership of a bare name valued at an infinity is decided by whether
    the set holds that infinity (`_infinity_in`), as `membership` decides
    it. Every other term whose parameters all have values and which still
    denotes no number there, a boolean, an undefined value or arithmetic
    that reads an infinite value, makes its predicate false.
    """
    set_terms = set_terms or {}
    if isinstance(predicate, Not):
        operand = predicate_value(predicate.operand, values, set_terms, own_functions)
        return sets.NumberValue(None if operand.value is None else not operand.value, operand.read)
    if isinstance(predicate, (And, Or)):
        left = predicate_value(predicate.left, values, set_terms, own_functions)
        right = predicate_value(predicate.right, values, set_terms, own_functions)
        read = left.read | right.read
        if left.value is None or right.value is None:
            return sets.NumberValue(None, read)
        return sets.NumberValue(
            left.value and right.value
            if isinstance(predicate, And)
            else left.value or right.value,
            read,
        )
    if isinstance(predicate, Compare):
        if predicate.relation == "⊆":
            return _inclusion_value(predicate, values, set_terms)
        left = sets.number_at(predicate.left, values)
        right = sets.number_at(predicate.right, values)
        compare = {
            "=": operator.eq,
            "<": operator.lt,
            "<=": operator.le,
            ">": operator.gt,
            ">=": operator.ge,
        }.get(predicate.relation)
        undecided = left.value is None or right.value is None or compare is None
        if undecided:
            invalid = compare is not None and any(
                sets.invalid_number(term, values) for term in (predicate.left, predicate.right)
            )
            return sets.NumberValue(False if invalid else None, left.read | right.read)
        return sets.NumberValue(compare(left.value, right.value), left.read | right.read)
    if isinstance(predicate, IsInteger):
        operand = sets.number_at(predicate.operand, values)
        if operand.value is None:
            invalid = sets.invalid_number(predicate.operand, values)
            return sets.NumberValue(False if invalid else None, operand.read)
        return sets.NumberValue(sets.integer_valued(operand.value), operand.read)
    if isinstance(predicate, Member):
        infinite = _infinite_value(predicate.subject, values)
        if infinite is not None:
            # a name valued at an infinity lies in a set exactly where the
            # set holds that infinity; a set of which a bound has no value
            # at the values decides nothing here
            try:
                held = _infinity_in(
                    infinite, predicate.set, values, set_terms, own_functions=own_functions
                )
            except _UnvaluedBound:
                held = None
            return sets.NumberValue(held, sets.parameters_read(predicate.subject))
        subject = sets.number_at(predicate.subject, values)
        if subject.value is None:
            invalid = sets.invalid_number(predicate.subject, values)
            return sets.NumberValue(False if invalid else None, subject.read)
        return sets.NumberValue(
            _number_in(subject.value, predicate.set, values, set_terms), subject.read
        )
    return sets.NumberValue(None, frozenset())


def _infinity_in(
    infinite, setterm, values, set_terms, active=frozenset(), own_functions=frozenset()
):
    """Whether a set holds the infinity `infinite`, `inf` or `-inf`, at the
    values: True, False, or None where it is not decided."""
    # the answer is the one `membership` gives for that value, form by form
    if isinstance(setterm, T.Space):
        return _infinity_in(infinite, setterm.set, values, set_terms, active, own_functions)
    if isinstance(setterm, T.Named):
        if setterm.name in PRIMITIVE_SETS:
            return may_hold_infinity(setterm, negative=infinite < 0)
        if setterm.name in active or setterm.name not in set_terms:
            return None
        defined = set_terms[setterm.name]
        return _infinity_in(
            infinite, defined, values, set_terms, active | {setterm.name}, own_functions
        )
    if isinstance(setterm, T.Interval):
        bounds = sets.endpoints(setterm) or _valued_endpoints(setterm, values, own_functions)
        if bounds is None:
            return None
        return _inside_bounds(infinite, bounds)
    if isinstance(setterm, (T.SetUnion, T.SetDifference)):
        union = isinstance(setterm, T.SetUnion)
        parts = setterm.members if union else (setterm.left, setterm.right)
        answers = [
            _infinity_in(infinite, part, values, set_terms, active, own_functions)
            for part in parts
        ]
        return _combined(union, answers)
    if isinstance(setterm, T.Comprehension):
        coordinate = _bound_coordinate(setterm)
        if coordinate is None:
            return None
        held = _infinity_in(infinite, setterm.base, values, set_terms, active, own_functions)
        if held is False:
            return False
        bound = coordinate.stem
        failed, undecided = _conditions_at(
            setterm, bound, {**values, bound: infinite}, own_functions
        )
        if failed is not None:
            return False
        return None if undecided else held
    if isinstance(setterm, (T.IntegerRange, T.Points)):
        # the members of a range or of a list are finite numbers, where
        # they are decided
        members = sets.finite_members(setterm, values, set_terms)
        return None if members is None else False
    if isinstance(setterm, T.Functions):
        first, _ = sets.index_sets(setterm, set_terms)
        return None if sets.finite_members(first, values, set_terms) is None else False
    if isinstance(setterm, (T.FiniteSet, T.Product)):
        return False
    return None


def _number_in(value, setterm, values, set_terms):
    """Whether a number lies in a retained set at the values: True, False, or
    None where it is not decided."""
    declared = sets.defined(setterm, set_terms)
    if isinstance(declared, T.Space):
        declared = sets.defined(declared.set, set_terms)
    if isinstance(declared, (T.SetUnion, T.SetDifference)):
        union = isinstance(declared, T.SetUnion)
        parts = declared.members if union else (declared.left, declared.right)
        return _combined(union, [_number_in(value, part, values, set_terms) for part in parts])
    if isinstance(declared, (T.IntegerRange, T.Points, T.FiniteSet)):
        members = sets.finite_members(declared, values, set_terms)
        return None if members is None else sets.key_position(members, value) is not None
    primitive = sets.primitive_of(declared)
    if primitive is not None and primitive.kind == INTEGER:
        return sets.integer_valued(value) and (primitive.order == 0 or value > 0)
    if primitive is not None and primitive.kind == EXTENDED_REAL:
        # every extended real set holds every finite real number
        return True
    # a ratio is written as its double, the number the interval reads
    point_value = value if isinstance(value, (int, float)) else float(value)
    point = T.Interval(
        T.Range(
            left=T.Closed(),
            lower=T.Number(point_value),
            upper=T.Number(point_value),
            right=T.Closed(),
        )
    )
    return sets.within(point, declared, set_terms)


def _inclusion_value(predicate, values, set_terms):
    """The reading of `A ⊆ B` at the values, for B a finite index set and A
    the set of a key (`_key_members`)."""
    inner = _key_members(predicate.left, values, set_terms)
    outer = sets.finite_members(predicate.right, values, set_terms)
    read = frozenset()
    for term in (predicate.left, predicate.right):
        for bound in _bound_terms(term):
            read = read | sets.number_at(bound, values).read
    if inner is None or outer is None:
        return sets.NumberValue(None, read)
    return sets.NumberValue(
        all(sets.key_position(outer, member) is not None for member in inner), read
    )


def _key_members(setterm, values, set_terms):
    """The members of the set of a key at the values, where they are
    finitely many and decided; None otherwise."""
    declared = sets.defined(setterm, set_terms)
    if isinstance(declared, T.Space):
        declared = sets.defined(declared.set, set_terms)
    if isinstance(declared, T.SetUnion):
        parts = [_key_members(member, values, set_terms) for member in declared.members]
        if any(part is None for part in parts):
            return None
        return tuple(member for part in parts for member in part)
    if isinstance(declared, T.SetDifference):
        left = _key_members(declared.left, values, set_terms)
        if left is None:
            return None
        removed = [_number_in(member, declared.right, values, set_terms) for member in left]
        if any(answer is None for answer in removed):
            return None
        return tuple(member for member, gone in zip(left, removed) if not gone)
    return sets.finite_members(declared, values, set_terms)


def _bound_terms(setterm):
    """The retained terms a set reads numbers from, through the members of a
    union and the sides of a difference."""
    if isinstance(setterm, T.IntegerRange):
        return (setterm.lower, setterm.upper)
    if isinstance(setterm, T.Points):
        return tuple(setterm.members)
    if isinstance(setterm, T.Interval) and isinstance(setterm.bounds, T.Range):
        return (setterm.bounds.lower, setterm.bounds.upper)
    if isinstance(setterm, T.SetUnion):
        return tuple(bound for member in setterm.members for bound in _bound_terms(member))
    if isinstance(setterm, T.SetDifference):
        return _bound_terms(setterm.left) + _bound_terms(setterm.right)
    return ()
