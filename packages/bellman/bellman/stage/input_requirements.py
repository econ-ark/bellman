"""Checks of supplied continuation fields against their declared sorts."""

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

import numpy as np

from bellman.fold.block_lines import blocks_in_file_order, header_of
from bellman.fold.derived_parameters import derived_values
from bellman.native.records import UNDECLARED_SET, Condition
from bellman.native.versions import stored
from bellman.refusals import ConstructionError, NotConstructed
from bellman.stage.calibration_requirements import _UnvaluedBound, membership
from bellman.syntax import terms as T
from bellman.syntax.source import may_hold_infinity, to_source
from bellman.syntax.vocabulary import BACKWARD_ROLES, CONTINUATION, EXTENDED_REAL, PRIMITIVE_SETS
from bellman.typing import sets


def continuation_inputs(stage):
    """External continuation inputs by the names their headers write, in
    header order; the names are printed, and no key is matched against them.

    The headers of the blocks that write a variable sent backward supply the
    names before the headers of the policy blocks and of the forward blocks.
    """
    boxes = blocks_in_file_order(stage)
    produced = {
        output.identity
        for box in boxes
        for inputs, outputs in (header_of(box),)
        for output in outputs
        if output.identity not in {sort.identity for sort in inputs}
    }

    def priority(box):
        outputs = header_of(box).outputs
        if any(sort.role in BACKWARD_ROLES for sort in outputs):
            return 0
        return 1 if any(sort.role == "control" for sort in outputs) else 2

    found, identities = {}, set()
    for box in sorted(boxes, key=priority):
        sorts = header_of(box).inputs
        spellings = box.data.input_spellings
        for index, sort in enumerate(sorts):
            if sort.perch != CONTINUATION or sort.role not in BACKWARD_ROLES:
                continue
            if sort.identity in identities or sort.identity in produced:
                continue
            if len(spellings) != len(sorts):
                raise NotConstructed(
                    "The block has no retained authored names for its continuation inputs.",
                    stage=stage.name,
                    address=box.name,
                    rule="not-constructed",
                )
            found[spellings[index]] = sort
            identities.add(sort.identity)
    return MappingProxyType(found)


def supplied_constants(stage, inputs):
    """Whole constant values by native identity, without copying their data.

    `inputs` maps the function reading of each input to its value. The caller
    validates the mapping with `check_inputs` first.
    """
    if inputs is None:
        return {}
    given = {getattr(key, "identity", None): value for key, value in inputs.items()}
    return {
        sort.identity: given[sort.identity]
        for sort in continuation_inputs(stage).values()
        if sort.constant and sort.identity in given
    }


def input_conditions(stage):
    """Requirements on continuation fields before they are supplied."""
    return tuple(
        _condition(name, sort, sort.coordinates)
        for name, sort in continuation_inputs(stage).items()
    )


def check_inputs(stage, values):
    """Check complete continuation data and return the undecided conditions.

    `values` maps the function reading of each continuation input,
    `stage.cntn["V"].func`, to its value; a key read on another version of
    the stage is matched by its identity. Constants are whole values,
    including tables and fixed functions. Other variables require
    representing functions on their ordered state coordinates. No supplied
    function is evaluated and no stage binding is changed.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §5.1.
    """
    required = continuation_inputs(stage)
    if not isinstance(values, Mapping):
        _refuse(stage, "inputs", "Continuation inputs must be supplied as a mapping.")
    given = {}
    for key, value in values.items():
        if getattr(key, "reading", None) != "func":
            _refuse(
                stage,
                "inputs",
                f"A key of check_inputs is the function reading of an input, "
                f'stage.cntn["V"].func; {key!r} is none.',
            )
        given[key.identity] = value
    identities = {sort.identity for sort in required.values()}
    missing = [sort for sort in required.values() if sort.identity not in given]
    unknown = [identity for identity in given if identity not in identities]
    if missing or unknown:
        details = []
        if missing:
            details.append("missing " + ", ".join(_reading(sort.identity) for sort in missing))
        if unknown:
            details.append("unknown " + ", ".join(map(str, unknown)))
        _refuse(
            stage,
            "inputs",
            "Continuation inputs have "
            + "; ".join(details)
            + ". Supply exactly "
            + (
                ", ".join(_reading(sort.identity) for sort in required.values())
                or "the empty mapping"
            )
            + ".",
        )
    entries = (
        (name, sort, sort.coordinates, given[sort.identity]) for name, sort in required.items()
    )
    return check_input_values(stage, entries, supplied_constants(stage, values))


def _reading(identity):
    """The function reading of a variable as a caller writes it,
    `stage.cntn["V"].func`."""
    return f'stage.{identity.perch}["{identity.field}"].func'


def check_input_values(stage, entries, constants, *, refuse=None):
    """Check supplied values against their declared sets and arguments."""
    if refuse is None:
        refuse = _refuse
    calibration = stage.bindings.calibration
    at = {} if calibration is None else {**calibration, **derived_values(stage, calibration)}
    checked = {identity: _checking_value(value) for identity, value in constants.items()}
    at.update({identity.field: value for identity, value in checked.items()})
    at.update({str(identity): value for identity, value in checked.items()})
    set_terms = {
        d.identity.field: d.equations[0]
        for d in stored(stage, "definitions").values()
        if d.kind == "set" and d.equations
    }
    undecided = []
    for name, sort, coordinates, value in entries:
        if not sort.constant:
            if not callable(value):
                arguments = ", ".join(identity.field for identity in coordinates)
                refuse(
                    stage,
                    name,
                    f"{name} requires a representing function on ({arguments}); "
                    f"the supplied value is {value!r}.",
                )
            undecided.append(_condition(name, sort, coordinates))
            continue
        domain = sets.resolved(sort.domain, set_terms)
        if callable(value) and isinstance(domain, T.Functions):
            undecided.append(_condition(name, sort, coordinates))
            continue
        domain = _checking_domain(domain, constants)
        try:
            answer, reason = membership(
                stage, dict(stored(stage, "definitions")), domain, _checking_value(value), at
            )
        except _UnvaluedBound as error:
            refuse(
                stage, name, f"Continuation input {name} has an undefined declared set: {error}."
            )
        if answer is False:
            refuse(stage, name, f"Continuation input {name}: {reason}.")
        if answer is not True:
            undecided.append(_condition(name, sort, coordinates))
    return tuple(undecided)


def _condition(name, sort, coordinates):
    domain = to_source(sort.domain) if sort.domain is not None else "its declared set"
    if sort.constant:
        explanation = f"The whole constant value of {name} must belong to {domain}."
    else:
        arguments = ", ".join(identity.field for identity in coordinates)
        explanation = (
            f"The representing function for {name} must be measurable on its "
            f"declared domain, depend only on ({arguments}) in that order, "
            f"and take values in {domain}."
        )
    return Condition(
        "continuation-input",
        (sort.identity, sort.domain or UNDECLARED_SET, *coordinates),
        status="required",
        explanation=explanation,
    )


def _checking_value(value):
    """A Python checking view that preserves the supplied NumPy data."""
    if isinstance(value, np.ndarray):
        return _checking_value(value.tolist())
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Mapping):
        return {key: _checking_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return tuple(_checking_value(item) for item in value)
    return value


def _checking_domain(term, constants):
    """Explicit numeric sets and distinct constant names for input checking."""
    if isinstance(term, T.Named):
        primitive = PRIMITIVE_SETS.get(term.name)
        if primitive is not None and primitive.kind == EXTENDED_REAL:
            return sets.set_of_bounds(
                sets.Bounds(
                    -float("inf"),
                    may_hold_infinity(term, negative=True),
                    float("inf"),
                    may_hold_infinity(term, negative=False),
                )
            )
    if (
        isinstance(term, T.Sym)
        and isinstance(term.symbol, T.Variable)
        and isinstance(term.symbol.when, T.At)
        and isinstance(term.symbol.when.side, T.Continuation)
        and not term.symbol.shift
    ):
        for identity in constants:
            if identity.field == term.symbol.name:
                return T.Sym(T.Constant(str(identity)))
    if dataclasses.is_dataclass(term) and not isinstance(term, type):
        return dataclasses.replace(
            term,
            **{
                field.name: _checking_domain(getattr(term, field.name), constants)
                for field in dataclasses.fields(term)
            },
        )
    if isinstance(term, tuple):
        return tuple(_checking_domain(item, constants) for item in term)
    return term


def _refuse(stage, name, reason):
    raise ConstructionError(
        reason,
        stage=stage.name,
        file=stage.provenance.get("origin"),
        address="inputs" if name == "inputs" else f"inputs.{name}",
        rule="continuation-input",
    )
