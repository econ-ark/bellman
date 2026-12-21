"""The components typed at the places of a stage, checked against the rows
of the catalogue: at binding, once the typing entries of a stage file and
its additions are resolved to their places (`places.typings`), and at
configuration, at the settings `configure` binds.

The records of the grid constructors, the checks of a grid that read them
and the domain a grid discretizes (`grid_domain`) stand in `stage/grids.py`;
the checks of the data a function representation reads stand in
`stage/representation_checks.py`. The checks here call both.
"""

from __future__ import annotations

import dataclasses
import math

from bellman.fold.block_lines import blocks_of, header_of, setting_sets
from bellman.fold.stage_names import StageNames
from bellman.fold.wire_terms import term_nodes
from bellman.native.identity import Identity
from bellman.native.records import grid_factors, refuse_at_entry, setting_names, typing_text
from bellman.native.versions import stored
from bellman.refusals import ConstructionError
from bellman.stage.grains import construction_table
from bellman.stage.grids import (
    SETTING,
    SPACING,
    calibration_values,
    check_grid_at_binding,
    check_grid_at_configuration,
    expectation_names,
    factor_form_of,
    grid_domain,
    grid_expression_operands,
    grid_setting_pending,
    parameters_read_at,
    place_row,
    point_in_declared_set,
)
from bellman.stage.kernels import kernel_of
from bellman.stage.method_rows import KEYWORD_DOMAINS
from bellman.stage.places import components_by_place, typings
from bellman.stage.representation_checks import (
    assigned_components,
    check_sources,
    check_table_supports,
)
from bellman.stage.representations import EXPLICIT, bound_row
from bellman.syntax import terms as T
from bellman.syntax.source import to_source
from bellman.syntax.vocabulary import spelled_name

# --- the components at binding ---


def check_components(stage, *, occupied_names=None):
    """The check of the components typed at every place of `stage` against
    the rows of the catalogue, made where the stage is constructed and
    where an addition is read into it: first the compiled kernel of each
    output of every builder whose method is `!explicit`
    (`_check_explicit_kernels`); then the required keywords, and the
    coordinates and the names of each grid, a grid at the Evaluation of a
    `!node` line read with the representation typed at the node's line
    (`representation_checks.assigned_components`); then the data source of
    every function representation (`representation_checks.check_sources`).
    Each refusal stands at the position of the entry, with the place as its
    address. A row is the one the version reads
    (`representations.bound_row`). At declaration, `occupied_names` holds
    the names unavailable to a later setting. None checks a complete union."""
    _check_explicit_kernels(stage)
    for place, held, records in _typed_places(stage):
        row = bound_row(stage, held.method.name) if held.method is not None else None
        # a generated method, the closed form at an `!explicit` builder's
        # Evaluation, has no entry and writes no keyword
        if row is not None and "method" in records:
            _check_keywords(stage, place, held, row, records["method"], occupied_names)
        if held.handler_settings:
            _check_handler_settings(stage, place, held, records["handler"], occupied_names)
        if held.grid is not None:
            assigned = assigned_components(stage, place, held)
            assigned_row = (
                bound_row(stage, assigned.method.name) if assigned.method is not None else None
            )
            _check_grid(
                stage, place, assigned, assigned_row, records["grid"], occupied_names
            )
    check_sources(stage)


def _check_explicit_kernels(stage):
    """The refusal under `explicit-solution` of an output of an `!explicit`
    builder of `stage` that no row computes or whose row does not compile."""
    for typing in typings(stage):
        if typing.component != "method" or typing.place.kind != "builder":
            continue
        if typing.value.name != EXPLICIT:
            continue
        block, record = typing.place.address, typing.record
        box = next(held for held in blocks_of(stage) if held.name == block)
        ctx = StageNames(stage)
        outputs = tuple(sort.identity for sort in header_of(box).outputs)
        wires = {ctx.function_wire(identity): identity for identity in outputs}
        rows = construction_table(stage).by_builder(block)
        for wire, identity in wires.items():
            found = [
                row
                for row in rows
                if row.kind in ("Aggregation", "Pullback")
                and any(_carries(output, wire) for output in row.outputs)
            ]
            spelled = spelled_name(identity.field, identity.perch)
            if not found:
                refuse_at_entry(
                    stage,
                    block,
                    record,
                    "explicit-solution",
                    f"no row of the builder {block!r} computes its output {spelled} "
                    "from the block's lines, so the output has no kernel to compile",
                    write=f"Write the line `{spelled} = <expression>` in the block {block!r}",
                    kind="builder",
                )
            for row in found:
                try:
                    kernel_of(stage, str(row.identity)).func
                except ConstructionError as error:
                    refuse_at_entry(
                        stage,
                        block,
                        record,
                        "explicit-solution",
                        f"the output {spelled} has no executable compiled kernel: the row "
                        f"{row.identity} is refused under {error.rule}, "
                        f"{error.message.split('; ')[0]}",
                        write="Write the output as an expression the kernel compiler writes",
                        kind="builder",
                    )


def _carries(output, wire):
    """Whether a row's output is the function wire `wire`, or the result a
    row names for it."""
    if output == wire:
        return True
    return (
        isinstance(output, Identity)
        and getattr(output, "field", None) == wire.field
        and getattr(output, "mark", None) == "result"
    )


def _typed_places(stage):
    """Each typed place of the stage with its `Components` and the typing
    records of its components by component name, in the order of the places."""
    by_place = components_by_place(stage)
    records = {}
    for typing in typings(stage):
        records.setdefault(typing.place.address, (typing.place, {}))[1][typing.component] = (
            typing.record
        )
    return tuple(
        (place, by_place[address], held) for address, (place, held) in records.items()
    )


def _check_keywords(stage, place, held, row, record, occupied_names):
    """The check that every keyword the row requires is written, and that no
    argument of the word is a number or an undeclared name, at every depth.
    At declaration, a name outside `occupied_names` waits for the methods
    step (`grid_setting_pending`)."""
    declared = setting_sets(stage)
    for argument in _word_arguments(held.method):
        if isinstance(argument, T.Literal):
            refuse_at_entry(
                stage,
                place.address,
                record,
                "method-setting-declared",
                f"the entry `{typing_text(record)}` writes the number {to_source(argument)} "
                "among the arguments of its method; a number that a method reads is a "
                "setting declared in the methods file and valued in the settings file",
                write="Declare a setting with its set in the methods file, write the "
                "setting's name in place of the number, and give the number in the "
                "settings file",
            )
        if (
            isinstance(argument, T.Name)
            and argument.name not in declared
            and not grid_setting_pending(argument.name, occupied_names)
        ):
            refuse_at_entry(
                stage,
                place.address,
                record,
                "name-in-scope",
                f"the entry `{typing_text(record)}` reads the setting {argument.name!r}, "
                "which no methods file declares",
                write=f"Declare {argument.name!r} with its set in an addition, or quote "
                "the value if it is literal text",
            )
    written = {keyword.key for keyword in held.method.arguments}
    missing = tuple(
        dict.fromkeys(
            name
            for box in place.boxes
            for name, keyword in keywords_at(stage, row, box).items()
            if keyword.required and name not in written
        )
    )
    if missing:
        refuse_at_entry(
            stage,
            place.address,
            record,
            "method-admission",
            f"the entry `{typing_text(record)}` names `!{held.method.name}` without the "
            f"keyword{'' if len(missing) == 1 else 's'} {', '.join(missing)}, which its row of "
            f"the catalogue requires; write every required keyword using the names shown by "
            f"method_types of bellman.stage",
        )


def _check_handler_settings(stage, place, held, record, occupied_names):
    """The check that each setting written after a handler's program is the
    name of a setting a methods file declares. A number, a quoted text, a
    tuple, a !-word or an expression in its place is refused, and so is a
    name that no methods file declares. The program's own name for the
    argument, left of the `=`, is not checked. At declaration, a name
    outside `occupied_names` waits for the methods step
    (`grid_setting_pending`)."""
    declared = setting_sets(stage)
    for keyword in held.handler_settings:
        value = keyword.value
        if not isinstance(value, T.Name):
            refuse_at_entry(
                stage,
                place.address,
                record,
                "handler-setting-declared",
                f"the entry `{typing_text(record)}` gives the argument {keyword.key!r} of its "
                f"handler the value {to_source(value)}; a value that a handler reads is a "
                "setting declared in the methods file and valued in the settings file",
                write="Declare a setting with its set in the methods file, write the "
                f"setting's name after `{keyword.key}=`, and give the value in the "
                "settings file",
            )
        if value.name not in declared and not grid_setting_pending(
            value.name, occupied_names
        ):
            refuse_at_entry(
                stage,
                place.address,
                record,
                "name-in-scope",
                f"the entry `{typing_text(record)}` reads the setting {value.name!r}, "
                "which no methods file declares",
                write=f"Declare {value.name!r} with its set in an addition",
            )


def _check_grid(stage, place, held, row, record, occupied_names):
    """The checks before configuration of the grid of `held` at `place`, under
    `grid-coordinate`, `grid-setting-declared` and the grid constructors."""
    # an entry that names no method word binds its grid as the discretized
    # domain of the place, which the handler reads
    if row is not None and row.grid is None:
        refuse_at_entry(
            stage,
            place.address,
            record,
            "grid-coordinate",
            f"!{held.method.name} reads no grid, and the task writes the grid "
            f"{to_source(held.grid)}; a grid is read by a representation, by a solution "
            f"method on the states of a perch and by a handler; remove the grid entry",
            write=f"Remove the grid entry of `{place.address}`",
        )
    check_grid_at_binding(
        stage, place, held, row, record, occupied_names=occupied_names
    )
    for box in place.boxes:
        _check_grid_coordinates(
            stage, place, record, held.grid, grid_domain(stage, box, place.block, row)
        )
    _check_grid_names(stage, place, record, held.grid, occupied_names)


def _check_grid_coordinates(stage, place, record, grid, domain):
    """The rule `grid-coordinate` at the box whose domain is `domain`: a
    feasible factor names a control, a quadrature one a shock, any other a
    coordinate of the box's function."""
    coordinates = ", ".join(domain.states) or "none"
    for factor in grid_factors(grid):
        name = factor.coordinate
        if isinstance(factor, T.Feasible):
            if name not in domain.controls:
                refuse_at_entry(
                    stage,
                    place.address,
                    record,
                    "grid-coordinate",
                    f"the factor {to_source(factor)} of the grid names {name!r} as a control, "
                    f"and the controls of the stage are "
                    f"{', '.join(domain.controls) or 'none'}; a feasible factor is written for "
                    f"a control, its feasible set with a count",
                )
        elif isinstance(factor, T.Listed) and factor.nodes in domain.expectations:
            if name not in domain.shocks:
                refuse_at_entry(
                    stage,
                    place.address,
                    record,
                    "grid-coordinate",
                    f"the factor {to_source(factor)} of the grid takes the nodes of the "
                    f"expectation {factor.nodes} for {name!r}, which is no shock of the stage; "
                    f"a quadrature factor is written for a shock, "
                    f"{', '.join(domain.shocks) or 'of which the stage has none'}",
                )
        elif name not in domain.states:
            # the edit is established where the function has one coordinate
            state = next(iter(domain.states)) if len(domain.states) == 1 else None
            refuse_at_entry(
                stage,
                place.address,
                record,
                "grid-coordinate",
                f"the factor {to_source(factor)} of the grid names {name!r}, which is no "
                f"coordinate of the function at {place.address}; the coordinates are "
                f"{coordinates}; a factor names one of them, keyed by its name, and a "
                f"coordinate no factor names takes the default",
                write=(
                    f"Write the factor for {state}, "
                    f"`{to_source(dataclasses.replace(factor, coordinate=state))}`"
                    if state is not None
                    else None
                ),
            )


def _check_grid_names(stage, place, record, grid, occupied_names):
    """The rule `grid-setting-declared`: every name a factor writes is a
    declared setting, a defined node set or an expectation, never a number."""
    declared = set(setting_sets(stage))
    defined = _defined_sets(stage)
    expectations = expectation_names(stage)

    def refuse(factor, reason, write):
        refuse_at_entry(
            stage,
            place.address,
            record,
            "grid-setting-declared",
            f"the factor {to_source(factor)} of the grid {reason}; {write}",
        )

    for factor in grid_factors(grid):
        for argument in _factor_arguments(factor):
            if isinstance(argument, T.ExpressionArgument):
                if (
                    grid_expression_operands(
                        stage, place, argument, occupied_names=occupied_names
                    )
                    is None
                ):
                    refuse(
                        factor,
                        f"writes the expression {to_source(argument)}",
                        "write one scalar constant supplied at continuation, named as in the "
                        "block header, and one scalar setting declared in the methods file, "
                        "joined by + or -",
                    )
                continue
            if isinstance(argument, T.Literal):
                refuse(
                    factor,
                    f"writes the number {to_source(argument)}",
                    "a bound and a count are settings declared in the methods file and valued "
                    "in the settings file; write the setting's name",
                )
            if argument.name not in declared and not grid_setting_pending(
                argument.name, occupied_names
            ):
                refuse(
                    factor,
                    f"names {argument.name!r}, which no methods file declares as a setting",
                    f"declare it with its set, `{argument.name} : ℕ` or "
                    f"`{argument.name} : <the coordinate's set>`, at file level",
                )
        if isinstance(factor, T.Listed):
            nodes = factor.nodes
            if not (
                nodes in defined
                or nodes in expectations
                or nodes in declared
                or grid_setting_pending(nodes, occupied_names)
            ):
                refuse(
                    factor,
                    f"names {nodes!r}, which is no setting the methods file declares, no set the "
                    "stage defines and no expectation operator of the stage",
                    "write a declared setting valued by the nodes, a set defined by its "
                    "members, or the expectation whose quadrature nodes the coordinate takes",
                )
        if isinstance(factor, T.Feasible) and factor.set not in defined:
            refuse(
                factor,
                f"names {factor.set!r} as a feasible set, which the stage does not define",
                "write the correspondence or the set of the control, as the stage names it",
            )


def _defined_sets(stage):
    """The names of the sets and the correspondences the stage defines."""
    return {
        definition.identity.field
        for definition in stored(stage, "definitions").values()
        if definition.kind in ("set", "correspondence")
    }


def _factor_arguments(factor):
    """The arguments of a factor that name a setting or write a number: its
    `setting` parts and the keyword arguments of its spacing word."""
    found = []
    for name, option in factor_form_of(factor).arguments.items():
        value = getattr(factor, name)
        if option.kind == SETTING:
            found.append(value)
        elif option.kind == SPACING and value is not None:
            found.extend(_word_arguments(value))
    return tuple(found)


def _word_arguments(word):
    """The `Name` and `Literal` arguments a word's keywords write, at every
    depth of its tuples and nested words."""

    def of(value):
        if isinstance(value, (T.Name, T.Literal)):
            yield value
        elif isinstance(value, T.Values):
            for item in value.items:
                yield from of(item)
        elif isinstance(value, T.Nested):
            yield from _word_arguments(value.word)

    return tuple(found for keyword in word.arguments for found in of(keyword.value))


# --- the keyword arguments at a place ---


def keywords_at(stage, row, box):
    """The keyword arguments the row `row` reads at the box `box`, by name,
    each its `MethodOption`: the row's keywords, a keyword written
    `n_<shock>` expanded to one per shock the expectation at the box
    integrates, `n_ψ`, `n_ξ`."""
    found = {}
    for name, keyword in row.keywords.items():
        if "<shock>" in name:
            for shock in _integrated_shocks(stage, box):
                found[name.replace("<shock>", shock)] = keyword
        else:
            found[name] = keyword
    return found


def _integrated_shocks(stage, box):
    """The names of the shocks the expectation at `box` integrates, from the
    retained operator row `box` names or else from the line `box` names."""
    row = place_row(stage, box)
    held = tuple(getattr(shock, "field", shock) for shock in row.integrated) if row else ()
    if row is not None and row.identity == box:
        return held
    # the expectation of a derivative line stands in no row of its own
    address = getattr(box, "address", None)
    occurrence = getattr(box, "occurrence", None)
    if address is None:
        return held
    record = next(
        (
            d
            for d in stored(stage, "definitions").values()
            if d.kind == "line" and d.address == address
        ),
        None,
    )
    if record is None or not record.equations:
        return held
    core = record.equations[0]
    core = core.core if isinstance(core, T.Slack) else core
    expectations = [
        node for node in term_nodes(core) if isinstance(node, T.Operator) and node.head == "E"
    ]
    position = 0 if occurrence is None else max(int(occurrence) - 1, 0)
    if position >= len(expectations):
        return held
    return tuple(getattr(sub, "name", sub) for sub in expectations[position].subs)


# --- the configured values: the keywords and the grids at the settings ---


def check_bound_values(stage, values):
    """The check of every place's keyword arguments and grid at the settings
    `values`, which `configure` makes: a name a keyword or a factor writes
    that the settings do not value is refused under `setting-unvalued`; a
    keyword's value outside the domain its row names under
    `method-option-value`; and a grid whose bounds are out of order or
    outside the coordinate's declared set, whose count is below two or whose
    node set is not strictly increasing, under `grid-bounds` (the grid note
    §3); then the optional grid beside each authored table, whose finite
    support equals the table's where both are given exactly
    (`representation_checks.check_table_supports`). A set the stage defines
    and an expectation operator, which a listed factor may name, need no
    value. A row is the one the version reads (`representations.bound_row`),
    so that a family registered or removed after binding leaves the check as
    the version was bound."""
    expectations = expectation_names(stage)
    defined = _defined_sets(stage)
    declared = setting_sets(stage)
    for place, held, _ in _typed_places(stage):
        row = bound_row(stage, held.method.name) if held.method is not None else None
        for name in dict.fromkeys(setting_names(held, declared=declared)):
            if name not in values and name not in defined and name not in expectations:
                named = (
                    f"the method !{held.method.name} at that task names"
                    if held.method is not None
                    else "the entry at that task names"
                )
                raise ConstructionError(
                    f"stage {stage.name!r}, task {place.address!r}: the settings source "
                    f"supplies no value for {name!r}, which {named}; every setting a bound "
                    f"method names is valued when settings are bound; write `{name}: <value>` "
                    f"in the settings source",
                    stage=stage.name,
                    file=stage.provenance.get("origin"),
                    address=place.address,
                    rule="setting-unvalued",
                )
        if row is not None:
            written = {keyword.key: keyword.value for keyword in held.method.arguments}
            for box in place.boxes:
                for name, keyword in keywords_at(stage, row, box).items():
                    if name in written:
                        _check_domain(
                            stage, place, held, name, keyword, _valued(written[name], values)
                        )
        if held.grid is not None:
            for box in place.boxes:
                _check_grid_bounds(
                    stage, place, held, values, grid_domain(stage, box, place.block, row)
                )
    check_table_supports(stage, values)


def _valued(argument, values):
    """A keyword argument or a factor's argument at the settings `values`, a
    setting's name replaced by its value, a word as written for its handler."""
    if isinstance(argument, T.Name):
        return values.get(argument.name, argument.name)
    if isinstance(argument, T.Literal):
        return argument.value
    if isinstance(argument, T.Quoted):
        return argument.text
    if isinstance(argument, T.Values):
        return tuple(_valued(item, values) for item in argument.items)
    return argument


# what to write for a value outside each domain of a keyword's value, one
# entry for each kind of `method_rows.KEYWORD_DOMAINS`
_WRITE = {
    "positive integer": "write an integer greater than zero",
    "positive real": "write a finite value greater than zero",
    "seed": "write a nonnegative integer",
}


def _check_domain(stage, place, held, name, keyword, value):
    """The refusal of a keyword's value outside the domain its row names,
    under `method-option-value`."""
    if keyword.kind not in KEYWORD_DOMAINS:
        raise RuntimeError(f"unknown keyword domain {keyword.kind!r}")
    reason = KEYWORD_DOMAINS[keyword.kind](value)
    if reason is None:
        return
    raise ConstructionError(
        f"stage {stage.name!r}, task {place.address!r}, method !{held.method.name}, keyword "
        f"{name!r}: {reason}; settingization requires the value to lie in the domain the "
        f"method's row names; {_WRITE[keyword.kind]}",
        stage=stage.name,
        file=stage.provenance.get("origin"),
        address=place.address,
        rule="method-option-value",
    )


def _check_grid_bounds(stage, place, held, values, domain):
    """The rule `grid-bounds` for the grid of `held` at the settings `values`,
    then the checks of the grid constructors at those settings."""
    # a declared set that reads a parameter, `Xa := [a_Art, inf)`, is read at
    # the calibration that is bound; before one is bound the point is refused
    calibration = calibration_values(stage)

    def refuse(factor, reason, write):
        raise ConstructionError(
            f"stage {stage.name!r}, task {place.address!r}, grid {to_source(held.grid)}: the "
            f"factor {to_source(factor)} {reason}; settingization requires the bounds of a "
            f"factor in order and inside the coordinate's declared set, its count at least two "
            f"and a node set strictly increasing; {write}",
            stage=stage.name,
            file=stage.provenance.get("origin"),
            address=place.address,
            rule="grid-bounds",
        )

    def inside(factor, point, declared):
        if declared is None:
            return
        member = point_in_declared_set(stage, point, declared, calibration)
        if member is not True:
            word = "lies outside" if member is False else "is not decidably inside"
            refuse(
                factor,
                f"writes the point {point!r}, which {word} the declared set "
                f"{to_source(declared)} of {factor.coordinate}"
                f"{parameters_read_at(stage, declared, calibration)}",
                "write points inside the declared set",
            )

    for factor in grid_factors(held.grid):
        declared = domain.states.get(factor.coordinate)
        if isinstance(factor, T.Spaced):
            lower, upper = (
                None if isinstance(part, T.ExpressionArgument) else _valued(part, values)
                for part in (factor.lower, factor.upper)
            )
            known = tuple(
                point for part, point in zip((factor.lower, factor.upper), (lower, upper))
                if not isinstance(part, T.ExpressionArgument)
            )
            if not all(_finite_real(point) for point in known) or (
                len(known) == 2 and lower >= upper
            ):
                refuse(
                    factor,
                    f"has the bounds {lower!r} and {upper!r}, which are not two finite reals in "
                    "order",
                    "write a lower bound below the upper bound",
                )
            if not isinstance(factor.count, T.ExpressionArgument):
                count = _valued(factor.count, values)
                if not _positive_integer(count) or count < 2:
                    refuse(
                        factor, f"has the count {count!r}", "write an integer count of at least two"
                    )
            for point in known:
                inside(factor, point, declared)
        elif isinstance(factor, T.Listed) and factor.nodes in values:
            points = values[factor.nodes]
            increasing = (
                isinstance(points, (list, tuple))
                and len(points) >= 2
                and all(_finite_real(point) for point in points)
                and all(lower < upper for lower, upper in zip(points, points[1:]))
            )
            if not increasing:
                refuse(
                    factor,
                    f"takes the node set {factor.nodes} = {points!r}, which is no strictly "
                    "increasing sequence of at least two finite reals",
                    "write the nodes in increasing order",
                )
            for point in points:
                inside(factor, point, declared)
        elif isinstance(factor, T.Feasible) and not isinstance(
            factor.count, T.ExpressionArgument
        ):
            count = _valued(factor.count, values)
            if not _positive_integer(count) or count < 2:
                refuse(factor, f"has the count {count!r}", "write an integer count of at least two")
    check_grid_at_configuration(stage, place, held, values, domain)


def _positive_integer(value):
    return type(value) is int and value > 0


def _finite_real(value):
    return type(value) is int or type(value) is float and math.isfinite(value)
