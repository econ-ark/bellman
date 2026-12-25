"""The kernel an operation of a builder applies, as one record.

A kernel is the pointwise function one operation of a builder applies: the
complete law of motion of a pullback or a push-forward, the segment of the
value aggregator an aggregation applies, the derivative a derivative line
states. `kernel_of` answers its `Kernel` record, which every read of a kernel
answers, with the printed text of the kernel, its declared sets and the
function that evaluates it. The record of an operation that applies no
function, such as an expectation, holds the distribution it integrates
against, as the text after `applies` in the operation's card writes it.
Where the kernel is an explicit function, its Python text is the source text
of one plain Python function written from the retained terms, never from a
printed line.
"""

from __future__ import annotations

import functools
import itertools
import keyword
import linecache
import math
import re
import unicodedata
import weakref
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import NamedTuple

from bellman.display.cards import Denoted, kernel_text
from bellman.display.printed_records import Kernel, KernelGuard, kernel_function, tuple_text
from bellman.distributions.conditionals import conditional_texts
from bellman.fold.block_lines import DeclaredSides, field_role
from bellman.fold.conditions import conditional_distribution_of, edge_drawing
from bellman.fold.stage_names import StageNames
from bellman.fold.wire_terms import (
    affine_in,
    coordinate_declared_set,
    is_wire_symbol,
    label_case,
    substitute_wires,
    term_nodes,
)
from bellman.native.identity import Identity
from bellman.native.labels import function_field, function_name
from bellman.native.provenance import package_version, source_file
from bellman.native.records import Refusal, binding_call, derived_parameter_text
from bellman.native.versions import kept_answer, stored
from bellman.refusals import ConstructionError, construction_error
from bellman.stage.boxes import (
    bubble_at,
    bubble_listing,
    operator_target,
    origins,
    piece_named,
    row_at,
    rows_of,
)
from bellman.stage.carriers import kernel_type
from bellman.stage.defining_expressions import (
    kernel_expression,
    objective_function_text,
    section_identity,
    wire_name,
    written_extrema,
)
from bellman.stage.grains import (
    answers_function_set,
    block_id_of,
    construction_table,
    explicit_side,
    graph_of,
    is_relation,
    kind_of,
)
from bellman.stage.kernel_records import (
    aggregator_kernel,
    derivative_kernel,
    distribution_arguments,
    guard_kernel_record,
    kernel_field_name,
    kernel_output_name,
    kernel_record,
    law_of_motion_kernel,
    output_record,
    spelling,
    stems_of,
)
from bellman.syntax import terms as T
from bellman.syntax.source import distribution_subject_text, to_source
from bellman.syntax.vocabulary import INTEGER, PERCH_MARK
from bellman.typing import sets
from bellman.typing.declarations import (
    DERIVED_PARAMETER_ELEMENTARY,
    DERIVED_PARAMETER_EXTREMA,
    derived_parameter_call,
)
from bellman.typing.primitive_definitions import is_unbound_function
from bellman.typing.typed_expressions import format_expression

# --- the record of a kernel ---


class _NamedPiece(NamedTuple):
    """The name of a derivative piece, which the writer of a kernel's text
    reads as it reads a box's name."""

    name: str


def derivative_piece(stage, box):
    """The Evaluation row, the entry of its `derivatives` and the Aggregation
    row of the same builder that a derivative piece target names,
    `<line id>:Derivative:1` or `<line address>:Derivative:1`,
    `marginal:Derivative:1` for the line `D_{m_d}V = 𝑑𝑢(c) :: [id=marginal]`;
    None where `box` names no such piece."""
    if not isinstance(box, str):
        return None
    parts = box.rsplit(":", 2)
    if len(parts) != 3 or parts[1] != "Derivative" or parts[2] != "1":
        return None
    wanted = parts[0]
    for row in construction_table(stage).primitive_rows:
        if row.kind != "Evaluation":
            continue
        for entry in row.derivatives:
            address = entry[2]
            if wanted not in (address, address.split(".", 1)[-1]):
                continue
            return row, entry, _aggregation_of(stage, row)
    return None


def stated_derivative(stage, identity, coordinates):
    """The Evaluation row, the entry of its `derivatives` and the Aggregation
    row of the derivative line that states the derivative of the value of
    the variable `identity` in `coordinates`, `D_{m}V = 𝑑𝑢(c)` for
    `stage.dcsn["V"].d["m"]`; None where no line states it."""
    if len(coordinates) != 1:
        return None
    for row in construction_table(stage).primitive_rows:
        if row.kind != "Evaluation":
            continue
        for entry in row.derivatives:
            coordinate, value = entry[0], entry[4]
            if (value.field, value.perch) == (identity.field, identity.perch) and (
                coordinate.field == coordinates[0].field
            ):
                return row, entry, _aggregation_of(stage, row)
    return None


def _aggregation_of(stage, row):
    """The Aggregation row of the builder of the Evaluation row `row` whose
    outputs the Evaluation reads."""
    return next(
        held
        for held in rows_of(stage, row.builder)
        if held.kind == "Aggregation" and set(held.outputs) & set(row.inputs)
    )


def derivative_pieces(stage, builder):
    """The derivative pieces of the builder `builder`, one per entry of its
    Evaluation rows' `derivatives`, in row order, each named by the address
    of its line, `dcsn_to_arvl.marginal:Derivative:1`, which `kernel_of`
    resolves to that line even where a line of another builder has the same
    id."""
    return tuple(
        f"{entry[2]}:Derivative:1"
        for row in rows_of(stage, builder)
        if row.kind == "Evaluation"
        for entry in row.derivatives
    )


def kernel_of(stage, target):
    """The `Kernel` record of the operation `target`, which every read of a
    kernel answers: a primitive operator box of this version or its
    unambiguous name, or the key of a derivative line,
    `marginal:Derivative:1` or `dcsn_to_arvl.marginal:Derivative:1`. Any
    other target is refused under `kernel-target`. The record is made once
    per version, so that every read of one operation, at every grain,
    answers one record.

    The kernel of a pullback or a push-forward is the complete law of motion
    g of the associated forward builder, and the kernel of an aggregation the
    segment of G that the box applies, its value arguments before its
    coordinates. Of a row whose output is its own unknown
    (`grains.is_relation`) the kernel is the segment of G of the explicit
    side where the relation holds one (`grains.explicit_side`), the relation
    remaining the row's rule, and otherwise the relation and its unknowns,
    with no function: the identification, a pullback of the policy along the
    coordinate function of the grid, applies no law of motion. A shock
    draw, an expectation, an evaluation, a policy insertion and an `Argmax`
    apply no function either; the `math` of their record is the law they
    draw or integrate, the identity, or the objective, the choice and the
    feasible set."""
    piece = derivative_piece(stage, target)
    if piece is not None:
        return derivative_kernels(stage, *piece)[-1]
    box, place = operator_target(stage, target, "kernel")
    return kept_answer(stage, ("kernel", box.name), lambda: _operation_kernel(stage, box, place))


def derivative_kernels(stage, evaluation, entry, aggregation):
    """The kernels of one derivative line, made once per version: the
    integrand of each expectation the line holds, keyed and named under the
    line, then the kernel of the line itself, whose address carries the
    builder, `cntn_to_dcsn.marginal:Derivative:1`, and whose arguments are
    those its right side reads, `(c)` for `D_{m}V = 𝑑𝑢(c)`."""
    address = f"{entry[2]}:Derivative:1"

    def compute():
        scope = derivative_kernel(stage, evaluation, entry, aggregation)
        table = stored(stage, "definitions")
        held = (table[scope.identity],) if scope.identity in table else ()
        made = []
        for part in (*scope.expectations, scope):
            extracted = part is not scope
            name = str(part.segment) if extracted else address
            relative = name.split(".", 1)[-1]
            holder = (
                address.split(".", 1)[-1]
                if extracted and part.segment.address != entry[2]
                else None
            )
            made.append(
                _derivative_record(
                    stage,
                    part,
                    name,
                    key=relative if holder is None else (holder, relative),
                    kind="Expectation" if extracted else "Derivative",
                    origins=held,
                )
            )
        return tuple(made)

    return kept_answer(stage, ("derivative kernels", address), compute)


def _derivative_record(stage, spec, name, *, key, kind, origins):
    """The `Kernel` of a derivative line or of one of its integrands, which
    reads and writes the names of its own arguments and outputs."""
    fallback = (
        None
        if spec.fallback is None
        else _derivative_record(stage, spec.fallback, name, key=key, kind=kind, origins=origins)
    )
    return _record(
        stage,
        spec,
        _NamedPiece(name),
        key=key,
        address=name,
        kind=kind,
        origins=origins,
        reads=spec.names,
        writes=spec.outputs,
        integrated=spec.integrated,
        fallback=fallback,
    )


def _operation_kernel(stage, box, place):
    """The `Kernel` of the primitive operator box `box`, standing at
    `place`."""
    row = row_at(stage, box, place)
    spec = _function_record(stage, row)
    fields = dict(
        key=_key_in_builder(stage, box, place),
        address=box.name,
        kind=kind_of(box),
        origins=_kernel_origins(stage, box, row),
        reads=tuple(wire_name(stage, sort) for sort in box.dom.inside),
        writes=tuple(wire_name(stage, sort) for sort in box.cod.inside),
    )
    if spec is None:
        math = "\n".join(_kernel_lines(stage, box, row))
        return Kernel(
            **fields,
            name=None,
            arguments=(),
            outputs=(),
            parameters=(),
            parameter_values=None,
            python=None,
            math=math,
            sort=DeclaredSides((), ()),
            relation=math if is_relation(row) else None,
            integrated=(),
            fallback=None,
            section=None,
            func=_no_function(stage, box, row),
            components=(),
        )
    inputs = tuple(zip((sort.identity for sort in box.dom.inside), fields["reads"]))
    section = None
    if spec.letter == "g" and getattr(row, "section", None) is not None:
        letter = section_identity(StageNames(stage), row.builder, row.section).field
        held = law_of_motion_kernel(stage, row.definition, row.section, letter)
        section = _record(stage, held, box, **fields, inputs=inputs)
    return _record(stage, spec, box, **fields, inputs=inputs, section=section)


def _kernel_origins(stage, box, row):
    """The definition records of the kernel of the operation `box`: those
    the box refers to and, for an aggregation of several lines, the record
    of each line, `policy.InvEuler` and `policy.g_cntn_to_dcsn` beside
    `buffer_stock:G:policy`."""
    found = origins(stage, box)
    statements = tuple(row.statements) if row.kind == "Aggregation" else ()
    if len(statements) < 2:
        return found
    table = stored(stage, "definitions")
    held = {definition.identity for definition in found}
    return found + tuple(
        table[statement]
        for statement in statements
        if statement in table and table[statement].identity not in held
    )


def _record(
    stage,
    spec,
    named,
    *,
    key,
    address,
    kind,
    origins,
    reads,
    writes,
    inputs=(),
    integrated=(),
    fallback=None,
    section=None,
    whole=True,
):
    """The `Kernel` of the kernel record `spec`, a law of motion, a segment of
    a value aggregator or a stated derivative, whose Python text is named by
    `named`, a box or a `_NamedPiece`. `inputs` pairs the identity of each
    wire the operation reads with its name, from which a component reads the
    wires of its own arguments. With `whole`, the record holds the kernel of
    each of its outputs, each made with `whole` false."""
    text, refusal = _text_and_refusal(stage, named, spec)
    parameters = () if text is None else text.parameters
    values = stage.bindings.calibration
    parameter_values = None if values is None else tuple(values[name] for name in parameters)
    components = ()
    if whole:
        parts = tuple(output_record(stage, spec, place) for place in range(len(spec.outputs)))
        if not (len(parts) == 1 and parts[0] is spec):
            components = tuple(
                _record(
                    stage,
                    part,
                    named,
                    key=key,
                    address=address,
                    kind=kind,
                    origins=origins,
                    reads=tuple(name for identity, name in inputs if identity in part.index)
                    or reads,
                    writes=(writes[place],) if len(writes) == len(spec.outputs) else writes,
                    integrated=integrated,
                    whole=False,
                )
                for place, part in enumerate(parts)
            )
    if text is None:
        func = refusal
    else:
        read = (
            sorted({spec.names.index(name) for part in components for name in part.arguments})
            if components
            else range(len(spec.names))
        )
        func = kernel_function(
            _function_of(text),
            spec.name,
            spec.names,
            tuple(read),
            parameters,
            parameter_values,
            stage.name,
            binding_call("parameters", stage.bindings.settings is not None),
        )
    return Kernel(
        key=key,
        address=address,
        name=spec.name,
        kind=kind,
        arguments=spec.names,
        outputs=spec.outputs,
        parameters=parameters,
        parameter_values=parameter_values,
        python=None if text is None else text.source,
        math=kernel_text(
            Denoted(
                symbol=spec.name,
                mathematical_type=kernel_type(stage, spec, spec.identity),
                expression=written_extrema(kernel_expression(stage, spec, spec.identity)),
                cited="",
                identity=spec.identity,
                outputs=spec.outputs,
            )
        ),
        sort=DeclaredSides(
            tuple(zip(spec.names, spec.argument_sets)), tuple(zip(spec.outputs, spec.output_sets))
        ),
        origins=origins,
        reads=reads,
        writes=writes,
        relation=None,
        integrated=integrated,
        fallback=fallback,
        section=section,
        func=func,
        components=components,
    )


def _key_in_builder(stage, box, place):
    """The key that reaches the operation `box` from its builder, as the
    builder's `list()` gives it, `("risk_ce", "Aggregation:1")` for an
    operation inside a node; for a box that stands at the primitive grain
    alone, the key of the builder's `primitives.list()`; the part of its name
    after the builder's where the place is unknown."""
    if place is None:
        return piece_named(box, block_id_of(box))

    def keys():
        graph = graph_of(stage, place.level, place.direction, "builder")
        builder = next((held for held in graph.boxes if held.name == place.builder), None)
        if builder is None:
            return {}
        found = {}
        # the listing of the builder itself is read last, so that its key
        # stands where a box stands at both grains
        for holder in (bubble_at(stage, builder, "primitive"), builder):
            found.update(
                {entry.name: entry.key for entry in bubble_listing(stage, holder).entries}
            )
        return found

    held = kept_answer(
        stage, ("operation keys", place.level, place.direction, place.builder), keys
    )
    return held.get(box.name, piece_named(box, place.builder))


def _text_and_refusal(stage, named, spec):
    """The Python text of the kernel record `spec` and None, or, where the
    kernel holds a form the text cannot write, None and the `kernel-form`
    refusal that the read `func` raises."""
    try:
        return _python_text(stage, named, spec), None
    except ConstructionError as error:
        if error.rule != "kernel-form":
            raise
        return None, _held_refusal(error)


def _held_refusal(error):
    """The refusal `error` as a `Refusal` record, which a `Kernel` holds in
    place of its function and raises when `func` is read."""
    return Refusal(
        error.message,
        {"stage": error.stage, "address": error.address, "rule": error.rule, "file": error.file},
    )


def _no_function(stage, box, row):
    """The `kernel-target` refusal of the read `func` of an operation that
    applies no function, held as a `Refusal`."""
    # a relation refused here can be a pullback or an aggregation, so its
    # remedy names a row that maps its inputs to its output: the first row of
    # the same block whose relation has an explicit side, where the block
    # holds one, and no row otherwise
    if is_relation(row):
        what = (
            f"{box.name!r} states a relation its output satisfies, and no side of the "
            "relation is an explicit function of the row's inputs; its kernel"
        )
        example = next(
            (
                held
                for held in rows_of(stage, block_id_of(box))
                if explicit_side(stage, held) is not None
            ),
            None,
        )
        remedy = "or read the func of a row that maps its inputs to its output"
        if example is not None:
            remedy = f"{remedy}, such as {example.identity}, whose relation has an explicit side"
    else:
        article = "an" if row.kind[:1] in "AEIOU" else "a"
        what = f"{box.name!r} is {article} {row.kind} box whose kernel"
        remedy = "or read the func of a pullback, push-forward or aggregation box"
    return _held_refusal(
        construction_error(
            f"stage {stage.name!r}: the read func evaluates the explicit numerical kernels g and "
            f"G, and {what}, {'; '.join(_applied_lines(stage, box, row))}, has no callable "
            "representation (rule kernel-target); read the operation's kernel at its math, "
            f"{remedy}",
            stage=stage.name,
            address=row.statements[0] if row.statements else row.builder,
            span=None,
            rule="kernel-target",
            file=source_file(stage),
        )
    )


def compile_guards(stage, box, builder, guards, *, scope=None, named=None):
    """The guards compiled on their own arguments and the bound calibration;
    `named` names the results of the expectations of a derivative line
    (`kernel_records.guard_kernel_record`)."""
    from bellman.stage.stage_answers import value_on_guard

    values = stage.bindings.calibration
    found = []
    for subject, predicate in guards:
        term = value_on_guard(T.Number(True), predicate, T.Number(False))
        spec = guard_kernel_record(stage, builder, subject, predicate, term, scope, named)
        written = _python_text(stage, box, spec)
        parameters = written.parameters
        found.append(KernelGuard(
            subject, predicate, _function_of(written), spec.names, parameters,
            None if values is None else tuple(values[name] for name in parameters),
        ))
    return tuple(found)


# --- the lines after `applies`: a box's kernel, its controls' sets ---


def _applied_lines(stage, box, row):
    """The text after `applies` in the printed card of an operator box, line by
    line: its kernel, then its controls' feasible sets with their origins."""
    return _kernel_lines(stage, box, row) + tuple(
        f"{condition}, read from {origin}" for condition, origin in _feasibility_lines(stage, box)
    )


def _kernel_lines(stage, box, row):
    """The kernel of the box's kind, line by line; of a row whose output is its
    own unknown and has no explicit side, its relation and its unknowns."""
    table = stored(stage, "definitions")
    kind = row.kind
    if is_relation(row) and explicit_side(stage, row) is None:
        return _relation_lines(stage, row)
    if kind in ("Pullback", "Pushforward"):
        return law_of_motion_kernel(stage, row.definition).lines
    if kind == "Aggregation":
        return aggregator_kernel(stage, row).lines
    if kind == "Expectation" and row.given is not None:
        return _conditional_expectation_lines(stage, box, row)
    if kind in ("Expectation", "ShockDraw"):
        owners = tuple(table[reference] for reference in row.references if reference in table)
        shocks, given = integrated_shocks(stage, row), conditioning(stage, row)
        subjects = ", ".join(
            name for definition in owners for name in definition.equations[0].subjects
        )
        verb = "integrates" if kind == "Expectation" else "extends the measure by"
        arguments = tuple(
            dict.fromkeys(
                name for definition in owners for name in distribution_arguments(definition)
            )
        )
        if kind == "ShockDraw":
            return (
                f"distribution of {subjects}: "
                f"{'; '.join(_declaration_text(definition, given) for definition in owners)}",
                f"{verb} {subjects}; conditioning arguments {', '.join(arguments) or 'none'}",
            )
        # on an expectation the verb answers the card's own statements, in the
        # card's words and order (§3 rule 5)
        return (
            f"distribution of {tuple_text(shocks)}: "
            f"{'; '.join(_declaration_text(definition, given) for definition in owners)}",
            f"conditioned on {', '.join(given) or 'none declared'}; "
            f"{_drawn_and_integrated(stage, box, row, edge_drawing(stage, shocks), shocks)}; "
            f"declared at {', '.join(str(definition.identity) for definition in owners)}",
        )
    if kind == "Evaluation":
        stems = tuple(i.field for sort in box.cod.inside for i in coordinates_of(sort))
        return (f"identity at {tuple_text(stems)}; no policy is inserted",)
    if kind == "Argmax":
        ctx = StageNames(stage)
        core = table[row.statements[0]].equations[0]
        found = next(
            (
                node
                for node in term_nodes(core)
                if isinstance(node, T.Operator) and node.head == "argmax"
            ),
            None,
        )
        if found is not None and found.subs:
            choices, feasible = [], []
            for position, binder in enumerate(found.subs):
                choice = binder.var if isinstance(binder, T.In) else binder.name
                choices.append(choice)
                target = (
                    row.unknowns[position]
                    if position < len(row.unknowns)
                    else ctx.resolve(choice, row.builder)
                )
                declared = binder.set if isinstance(binder, T.In) else ctx.declared_set(target)
                feasible.append(
                    format_expression(declared, width=None)
                    if declared is not None
                    else "not declared"
                )
            choice = choices[0] if len(choices) == 1 else tuple_text(choices)
            objective = f"objective {format_expression(found.args[0], width=None)}"
            functions = (
                tuple(sort for sort in box.dom.inside if sort.kind == "function")
                if row.maps
                else ()
            )
            if functions:
                objective += "; objective function " + ", ".join(
                    objective_function_text(stage, sort) for sort in functions
                )
            return (f"{objective}; choice {choice}; feasible set {' × '.join(feasible)}",)
    return _relation_lines(stage, row)


def _relation_lines(stage, row):
    """The kernel of a row that states its equations and names its unknowns:
    each equation or relation in mathematics, a name the file writes with
    the mark of a perch with the sign of that perch, `𝑑𝑢(c) = β · D_{a}V≻`,
    an identification of two functions of one field with their printed
    marks, `𝑐∼ = 𝑐≻`, then the unknowns."""
    unknowns = row.unknowns or tuple(function_field(output) for output in row.outputs)
    return tuple(
        f"{'equation' if isinstance(core, T.Equation) else 'relation'} "
        f"{_identification_text(stage, row, core) or format_expression(core, width=None)}"
        for core in row.equations
    ) + (f"unknowns {', '.join(kernel_field_name(unknown) for unknown in unknowns)}",)


def _identification_text(stage, row, core):
    """The equation `core` of two symbols of one field at two perches, the
    identification of a policy with its candidate, `c[~] = c[>]`, written as
    the identification of the two functions, `𝑐∼ = 𝑐≻`; None for any other
    statement."""
    sides = (getattr(core, "lhs", None), getattr(core, "rhs", None))
    if not isinstance(core, T.Equation) or not all(
        isinstance(side, T.Sym) and isinstance(side.symbol, (T.Constant, T.Variable))
        for side in sides
    ):
        return None
    ctx = StageNames(stage)
    identities = tuple(
        ctx.resolve(name, row.builder, at) for name, at in (spelling(side) for side in sides)
    )
    held = tuple(identity for identity in identities if isinstance(identity, Identity))
    if len(held) != 2 or held[0].field != held[1].field or held[0].perch == held[1].perch:
        return None
    return " = ".join(function_name(identity.field, identity.perch) for identity in held)


def _printed_law(term):
    """The term of a declared law in printed mathematics, on one line."""
    return format_expression(term, width=None)


def _conditional_expectation_lines(stage, box, row):
    """The kernel, in the card's words and order, of an expectation whose
    occurrence selects a conditional of the joint distribution of the edge."""
    selection = kept_answer(
        stage,
        ("selection", row.identity, row.integrated, row.given),
        lambda: conditional_distribution_of(stage, row),
    )
    lines = [
        f"distribution of {tuple_text(selection.integrated)}: "
        f"{' · '.join(conditional_texts(selection, law_text=_printed_law))}",
        f"conditioned on {', '.join(selection.given) or 'none declared'}; "
        f"{_drawn_and_integrated(stage, box, row, selection.edge.block, selection.integrated)}; "
        f"declared at {', '.join(str(owner.identity) for owner in selection.declarations)}"
        + (
            f"; marginalizes {', '.join(s for owner in selection.leaves for s in owner.subjects)}"
            if selection.leaves
            else ""
        ),
    ]
    values = stage.bindings.calibration
    if values is not None and any(
        factor.form in ("marginal", "conditional") for factor in selection.factors
    ):
        numeric = conditional_texts(selection, dict(values), law_text=_printed_law)
        if numeric is not None:
            lines.append("at the calibration: " + " · ".join(numeric))
    return tuple(lines)


def _drawn_and_integrated(stage, box, row, edge, shocks):
    """The clause of an expectation's kernel line that names the edge that
    draws its shocks and the builder that integrates them."""
    drawn = f"drawn on the edge {edge}" if edge is not None else "drawn on no forward edge"
    return (
        f"{drawn}; in {row.builder} at each point of "
        f"{tuple_text(_side_points(box.cod.inside))}, integrates {', '.join(shocks)}"
    )


def _side_points(sorts):
    """The coordinate names one side of a box is written in, once and in order:
    the point an operator acting pointwise ranges over."""
    return stems_of(
        tuple(dict.fromkeys(identity for sort in sorts for identity in coordinates_of(sort)))
    )


def coordinates_of(sort):
    """The coordinate identities of a wire as its sort retains them: a
    function's coordinates, the coordinates a measure is on, a field wire's
    own identity."""
    if sort.kind in ("function", "measure"):
        return tuple(sort.coordinates)
    return (sort.identity,)


def integrated_shocks(stage, row):
    """The shocks an expectation integrates or an extension draws, from the row
    where it holds them and from the declarations it names otherwise."""
    return tuple(row.integrated) or tuple(
        name
        for reference in row.references
        if reference in stored(stage, "definitions")
        for name in stored(stage, "definitions")[reference].equations[0].subjects
    )


def conditioning(stage, row):
    """The names a row's distribution is conditioned on, from the row where it
    holds them and from the declarations it names otherwise. A name the row
    itself integrates is no conditioning of the selection it takes: a joint
    draw of (s, η, θ) in which θ is declared given (η, s) is conditioned on
    nothing outside the draw."""
    if row.given:
        return tuple(row.given)
    integrated = set(integrated_shocks(stage, row))
    return tuple(
        dict.fromkeys(
            name
            for reference in row.references
            if reference in stored(stage, "definitions")
            for name in distribution_arguments(stored(stage, "definitions")[reference])
            if name not in integrated
        )
    )


def _declaration_text(definition, given=()):
    """A distribution declaration as the card of its definition prints it:
    its subjects, the names it is conditioned on, `given`, where there are
    any, `~` and its family call in mathematics, `ψ ~ LogNormal(−σ_ψ²/2,
    σ_ψ)`, a point mass of a mixture by its point, `(p_zero, 0)`."""
    law = definition.equations[0]
    written = distribution_subject_text(list(law.subjects)) + (
        f" | {', '.join(given)}" if given else ""
    )
    return f"{written} ~ {format_expression(law.law, width=None)}"


def _feasibility_lines(stage, box):
    """The feasibility conditions the wires of a box carry, each as the pair
    `(condition, origin)`."""
    return [
        (f"{identity.field} ∈ {text}", where)
        for identity, (text, where) in _feasible_controls(stage, box)
    ]


def _feasible_controls(stage, box):
    """The controls the wires of a box carry that declare a correspondence,
    each with its feasible set and the place the set was read from."""
    found = []
    for identity in dict.fromkeys(
        identity for sort in box.dom.inside + box.cod.inside for identity in coordinates_of(sort)
    ):
        if field_role(stage, identity) != "control":
            continue
        feasible = _feasible_set_and_origin(stage, identity)
        if feasible is not None:
            found.append((identity, feasible))
    return tuple(found)


def _feasible_set_and_origin(stage, control):
    """The declared feasibility correspondence of a control, as its text and
    where it was read from, or None; a line not documentary is read first."""
    # a documentary line is where the economist states the control's feasible
    # set; excluding it would leave the feasibility on no line of the builder
    # that applies the policy; the line that a method binds is read before it
    ctx = StageNames(stage)
    name = control.field
    declared = ctx.declared_set(control)
    if isinstance(declared, T.Call):
        return to_source(declared), None
    documentary = None
    for definition in stored(stage, "definitions").values():
        if definition.kind != "line":
            continue
        # one rule on both kinds of line: the binder of the control's own
        # name, or the single binder of a line whose left side is the control,
        # which is how an author binds a letter of his own,
        # `c = argmax_{cp : Γ(k_d)}(…)`
        if "!doc" in getattr(definition, "tags", ()):
            documentary = documentary or _binder_of(definition, name)
            continue
        operative = _binder_of(definition, name)
        if operative is not None:
            return operative
    return documentary


def _binder_of(definition, name):
    """The subscript of the `argmax` binding the control `name` on one line,
    as its source text and the line it was read from, or None."""
    defines, positions = False, []
    for equation in definition.equations:
        if not isinstance(equation, T.Equation):
            continue
        left = equation.lhs
        if getattr(getattr(left, "symbol", None), "name", None) == name:
            defines = True
        items = getattr(left, "items", None)
        if items is None:
            continue
        written = [getattr(getattr(item, "symbol", None), "name", None) for item in items]
        if name in written:
            positions.append((written.index(name), len(written)))
    for node in term_nodes(definition.equations):
        if not (isinstance(node, T.Operator) and node.head == "argmax"):
            continue
        binders = [binder for binder in node.subs if isinstance(binder, T.In)]
        for binder in binders:
            if binder.var == name:
                return to_source(binder.set), definition.address
        if defines and len(binders) == 1:
            return to_source(binders[0].set), definition.address
        for index, width in positions:
            if len(binders) == width:
                return to_source(binders[index].set), definition.address
    return None


# --- an aggregation across the expectation ---


def affine(stage, box):
    """Whether the map of an aggregation box is affine in its value inputs:
    on the retained term, every value input enters only through terms of
    degree at most one, with coefficients free of every value input.
    A query; never a condition of construction. `box`
    is a primitive box of this version or its unambiguous name, resolved as
    `kernel` resolves it; a formal value input its map does not read is affine
    trivially.

    A box that writes one component answers `True` or `False`. A box on a value
    bundle answers per component, as a read-only mapping from the name of each
    output to its own answer, since one component of an arrival operator can be
    affine in the value while another is not. A relation
    with no explicit side (`grains.explicit_side`) maps nothing and is
    refused as a box of another kind is."""
    target, entry = operator_target(stage, box, "affine")
    row = row_at(stage, target, entry)
    if row.kind != "Aggregation" or answers_function_set(stage, row):
        what = "states a relation its output satisfies" if is_relation(row) else f"is a {row.kind}"
        raise TypeError(f"affine answers for an aggregation box; {target.name!r} {what}")
    answers = tuple(affine_in(term, row.inputs) for term in row.maps)
    if len(row.outputs) < 2 or len(answers) != len(row.outputs):
        return all(answers)
    # one key per output: the field it defines where it defines one, else the
    # wire identity, so that no two components share a key
    printed = [kernel_output_name(stage, output) for output in row.outputs]
    keys = [
        name if printed.count(name) == 1 else output for name, output in zip(printed, row.outputs)
    ]
    return MappingProxyType(dict(zip(keys, answers)))


# --- the kernel as the source text of one Python function ---

# the precedence of a written Python expression, lowest first: a comparison,
# a sum or a difference, a product or a quotient, a negation, a power, and a
# name, a number, a call or a subscript
_COMPARISON, _SUM, _PRODUCT, _NEGATION, _POWER, _ATOM = range(6)

# the Python sign and the precedence of each arithmetic operation of a
# retained term
_OPERATIONS = {
    T.Add: (" + ", _SUM),
    T.Sub: (" - ", _SUM),
    T.Mul: ("*", _PRODUCT),
    T.Div: ("/", _PRODUCT),
    T.Pow: ("**", _POWER),
}

# the perch a mark at the end of a printed name stands for, `cntn` for `≻`
_MARKED_PERCH = {mark: perch for perch, mark in PERCH_MARK.items() if mark}

# the texts made into functions in this process, counted, so that each text
# is entered in `linecache` under a name of its own
_MADE = itertools.count(1)


# the Python sign of each relation a conditional's test writes
_COMPARISON_SIGNS = {T.Lt: "<", T.Le: "<=", T.Eq: "==", T.Ge: ">=", T.Gt: ">"}


class _Written(NamedTuple):
    """One written Python expression: its text, the precedence of its
    outermost operation, the number of axes its value has at a point, and
    whether its value can carry the axes of the evaluation points, and
    whether it is a callable rather than an array value."""

    text: str
    precedence: int
    axes: int
    batched: bool
    is_callable: bool = False


class _Text(NamedTuple):
    """The Python text of one kernel: the source, the name of the one
    function it defines, and the parameters that function takes after the
    kernel's arguments, by the names the file declares, in declaration
    order."""

    source: str
    name: str
    parameters: tuple


class _Function(NamedTuple):
    """An inner function of a kernel's text: its Python name, its definition
    as lines without their indentation, the number of axes its value has at a
    point, and the names the file writes for it, its own and an alias's."""

    name: str
    lines: tuple
    axes: int
    written: tuple


class _Names:
    """The Python names of one text or of one inner function, each taken
    once: a printed name as Python reads it (`_python_name`), or the fallback
    where it reads none, and where that name is a keyword or already taken,
    the first free one of `name_1`, `name_2`, … . `np` is taken from the
    start, since the text reaches NumPy by it."""

    def __init__(self, taken=()):
        self.taken = {"np", *taken}

    def take(self, written, fallback):
        base = _python_name(written) or fallback
        chosen, suffix = base, 0
        while chosen in self.taken or keyword.iskeyword(chosen):
            suffix += 1
            chosen = f"{base}_{suffix}"
        self.taken.add(chosen)
        return chosen


def _python_name(written):
    """The name the printed name `written` takes in Python, a perch mark at
    its end written as the perch, and a subscript in braces as its letters
    and an underscore, so that the derivative `D_{a}V≻` is `D_a_V_cntn`;
    None where the result is no identifier."""
    text = str(written)
    for mark, perch in _MARKED_PERCH.items():
        if text.endswith(mark):
            text = f"{text[: -len(mark)]}_{perch}"
    text = re.sub(r"\{([^{}]*)\}", r"\1_", text)
    # the result as Python reads an identifier (NFKC, PEP 3131): `𝑢` is `u`
    text = unicodedata.normalize("NFKC", text)
    return text if text.isidentifier() else None


def _function_record(stage, row):
    """The kernel record of the one explicit function a row applies, from
    which its text is written; None where the row applies none."""
    if is_relation(row):
        return aggregator_kernel(stage, row) if explicit_side(stage, row) is not None else None
    return kernel_record(stage, row)


def _python_text(stage, box, spec):
    """The source text of one plain Python function of a kernel: a header of
    comments, then `import numpy as np` and the function."""
    # the text holds no date and no value, so that two elaborations of one
    # file and two calibrations of one version give the same text
    writer = _Writer(stage, box, spec)
    values = []
    for position, term in enumerate(spec.terms):
        writer.position = position
        values.append(writer.expression(term, {}, {}))
    writer.position = None
    read = tuple(name for name in writer.ctx.parameter_sets if name in writer.read)
    outputs = tuple(writer.names.take(name, "result") for name in spec.outputs)
    arguments = tuple(written.text for written in writer.arguments)
    parameters = tuple(writer.parameters[name].text for name in read)
    functions = tuple(writer.functions[key] for key in writer.order)
    renamed = dict.fromkeys(
        (python, written)
        for python, written in (
            *zip(arguments, spec.shown or spec.names),
            *zip(parameters, read),
            *((function.name, name) for function in functions for name in function.written),
            *((held.text, name) for name, held in writer.derived.items()),
        )
        if python != written
    )
    renamed.update(
        dict.fromkeys(
            (python, f"the output {written}")
            for python, written in zip(outputs, spec.outputs)
            if python != written
        )
    )
    declared = writer.ctx.parameter_sets
    source = source_file(stage)
    lines = [
        f"# bellman kernel of {stage.name}, {box.name}; "
        f"{PurePosixPath(str(source)).name if source else 'no file'} sha256 "
        f"{stage.provenance.get('sha256') or 'not recorded'}; bellman {_package_version()}",
        *(f"# {line}" for line in spec.lines),
        "# parameters: "
        + (
            "; ".join(
                name if declared.get(name) is None else f"{name} ∈ {to_source(declared[name])}"
                for name in read
            )
            or "none"
        ),
        "# names: "
        + (
            "; ".join(f"{python} is {written}" for python, written in renamed)
            or "as in the stage file"
        ),
        # each derived parameter the kernel writes, as its definition writes
        # it, with the set the definition declares
        *(
            f"# derived parameter: {derived_parameter_text(held)}"
            for name, held in writer.ctx.derived.items()
            if name in writer.derived
        ),
        "import numpy as np",
        "",
        f"def {writer.function}({', '.join(arguments + parameters)}):",
        *(f"    {line}" for function in functions for line in function.lines),
        *(f"    {line}" for line in writer.derived_lines),
        *(f"    {name} = {value.text}" for name, value in zip(outputs, values)),
        f"    return {', '.join(outputs)}",
    ]
    return _Text("\n".join(lines) + "\n", writer.function, read)


def _function_of(text):
    """The function a kernel's text defines, made by executing the text in a
    fresh namespace."""
    filename = f"<bellman kernel {text.name} {next(_MADE)}>"
    namespace = {}
    exec(compile(text.source, filename, "exec"), namespace)
    function = namespace.pop(text.name)
    # the text is entered in `linecache` with no modification time, so that
    # `inspect.getsource` prints the function's definition
    linecache.cache[filename] = (
        len(text.source),
        None,
        text.source.splitlines(keepends=True),
        filename,
    )
    weakref.finalize(function, linecache.cache.pop, filename, None)
    return function


@functools.cache
def _package_version():
    """The version of the package that writes the texts, read once."""
    return package_version()


def _function_name(spec):
    """The Python name of a kernel's function, read from the printed name of
    the kernel by the rule that names an argument: the letters as Python
    reads them, the mark as the word of the perch, and every other sign as
    `_`, so that `𝐺_value:1≺` is `G_value_1_arvl` and `𝑔≻` is `g_cntn`; a
    guard, which has no printed name, is `guard_` and its builder."""
    if not spec.name:
        return f"{spec.letter}_{spec.builder}"
    text = spec.name
    for mark, perch in _MARKED_PERCH.items():
        if text.endswith(mark):
            text = f"{text[: -len(mark)]}_{perch}"
    return re.sub(r"\W", "_", unicodedata.normalize("NFKC", text))


class _Writer:
    """The writing of one kernel's text: the stage, the box and its kernel
    record; the names of the stage; the Python names of the text, with the
    function's own name, the kernel's arguments, the parameters and the named
    functions taken in that order; the written argument of each position and
    of each parameter; the inner functions written, in the order a caller
    reads them, and those being written; the parameters read; and the
    position of the output whose term is being written, None between
    terms."""

    def __init__(self, stage, box, spec):
        self.stage, self.box, self.spec = stage, box, spec
        self.ctx = StageNames(stage)
        self.function = _function_name(spec)
        self.names = _Names((self.function,))
        self.arguments = tuple(
            _Written(
                self.names.take(name, "argument"),
                _ATOM,
                len(_declared_shape(declared, self.ctx.set_terms) or ()),
                True,
                sets.callable_set(declared, self.ctx.set_terms) is not None,
            )
            for name, declared in zip(spec.names, spec.argument_sets)
        )
        self.parameters = {
            name: _Written(
                self.names.take(name, "parameter"),
                _ATOM,
                len(_declared_shape(declared, self.ctx.set_terms) or ()),
                False,
                sets.callable_set(declared, self.ctx.set_terms) is not None,
            )
            for name, declared in self.ctx.parameter_sets.items()
        }
        # one selection helper for each declared number of collection axes
        self.entry_helpers = {}
        self.function_names = {
            name: self.names.take(name, "function")
            for name in self.ctx.functions
            if name not in self.ctx.derived
        }
        self.functions, self.order, self.writing = {}, [], set()
        # the derived parameters written, each one assignment of the text, by
        # name and in the order a reader meets them, and those being written
        self.derived, self.derived_lines, self.writing_derived = {}, [], set()
        self.read = set()
        self.position = None
        self.case_argument = None

    def expression(self, term, env, domains):
        """The Python expression of `term`; `env` holds the written
        parameters of the inner function being written, by the name its
        definition gives them, and `domains` their declared sets."""
        if isinstance(term, T.Number):
            return _number(term.value)
        if isinstance(term, T.Sym):
            return self._symbol(term, env)
        if isinstance(term, tuple(_OPERATIONS)):
            return self._arithmetic(term, env, domains)
        if isinstance(term, T.Neg):
            # `-a*b` and `-a/b`, which Python reads as `(-a)*b` and `(-a)/b`,
            # equal the negated product and quotient exactly, so a product
            # or a quotient takes no brackets after the sign
            operand = self.expression(term.operand, env, domains)
            kept = _unsigned(operand) and operand.precedence >= _PRODUCT
            return _Written(
                f"-{operand.text if kept else f'({operand.text})'}",
                _NEGATION,
                operand.axes,
                operand.batched,
            )
        if isinstance(term, T.Tuple):
            return self._stacked(term, env, domains)
        if isinstance(term, T.Select) and isinstance(term.sel, T.Pos):
            return self._position(term, env, domains)
        if isinstance(term, T.Select) and isinstance(term.sel, (T.Key, T.Term)):
            return self._key(term, env, domains)
        if isinstance(term, T.Call):
            return self._call(term, env, domains)
        if isinstance(term, T.Conditional) and not self.writing:
            return self._conditional(term, env, domains)
        case = label_case(self.ctx, term, self.spec.builder)
        if case is not None:
            return self.expression(case, env, domains)
        self._refuse(f"the form {self._printed(term)}")

    def _symbol(self, term, env):
        """A name written as a kernel argument, a parameter of the kernel or of
        the inner function, a derived parameter or infinity; else refused."""
        spec, ctx = self.spec, self.ctx
        if is_wire_symbol(term):
            written = self.arguments[spec.index[term.symbol.name]]
        else:
            name, side = spelling(term)
            if side is None and name in env:
                written = env[name]
            elif side is None and name in ("inf", "∞"):
                return _Written("np.inf", _ATOM, 0, False)
            elif side is None and name in ctx.parameter_names:
                self.read.add(name)
                written = self.parameters[name]
            elif side is None and name in ctx.derived:
                written = self._derived_parameter(name)
            else:
                position = spec.index.get(ctx.resolve(name, spec.builder, side))
                if position is None:
                    self._refuse(
                        f"the name {self._printed(term)}, which is neither "
                        "an argument of the kernel nor a parameter"
                    )
                written = self.arguments[position]
        return written if self.case_argument is None else self.case_argument(written)

    def _derived_parameter(self, name):
        """A derived parameter written through its definition: one assignment
        of the text, written once, after the derived parameters it reads."""
        if name in self.derived:
            return self.derived[name]
        if name in self.writing_derived:
            self._refuse(f"the derived parameter {name}, whose definition reaches itself")
        case_argument = self.case_argument
        self.case_argument = None
        self.writing_derived.add(name)
        try:
            value = self.expression(self.ctx.derived[name].equations[0], {}, {})
        finally:
            self.case_argument = case_argument
            self.writing_derived.discard(name)
        python = self.names.take(name, "derived")
        self.derived_lines.append(f"{python} = {value.text}")
        self.derived[name] = _Written(python, _ATOM, value.axes, False)
        return self.derived[name]

    def _arithmetic(self, term, env, domains):
        """A sum, a difference, a product, a quotient or a power of two
        written operands, their axes at a point aligned."""
        sign, precedence = _OPERATIONS[type(term)]
        first, second = (
            (term.base, term.exponent) if isinstance(term, T.Pow) else (term.left, term.right)
        )
        left = self.expression(first, env, domains)
        right = self.expression(second, env, domains)
        axes = max(left.axes, right.axes)
        left, right = _aligned(left, axes), _aligned(right, axes)
        if precedence == _POWER:
            text = f"{_bracketed(left, _ATOM)}**{_bracketed(right, _ATOM)}"
        else:
            # a right operand of the same precedence keeps its brackets, so
            # that the function evaluates in the order the retained term does
            kept = _unsigned(right) and right.precedence > precedence
            text = (
                f"{_bracketed(left, precedence)}{sign}{right.text if kept else f'({right.text})'}"
            )
        return _Written(text, precedence, axes, left.batched or right.batched)

    def _stacked(self, term, env, domains):
        """The entries of a tuple as one array, stacked along a new axis before
        the axes each has at a point."""
        entries = [self.expression(item, env, domains) for item in term.items]
        counts = {entry.axes for entry in entries}
        if len(counts) != 1:
            self._refuse(
                f"the tuple {self._printed(term)}, whose entries have different shapes at a point"
            )
        count = counts.pop()
        if self.case_argument is not None and count == 0:
            components = "".join(f"{entry.text}, " for entry in entries)
            declared = self.spec.output_sets[self.position]
            dtype = (
                ", dtype=object"
                if _case_value_dtype(declared, self.ctx.set_terms) == "object"
                else ""
            )
            return _Written(f"np.asarray(({components}){dtype})", _ATOM, 1, False)
        return _Written(
            f"np.stack(np.broadcast_arrays({', '.join(entry.text for entry in entries)}), "
            f"axis={-(count + 1)})",
            _ATOM,
            count + 1,
            any(entry.batched for entry in entries),
        )

    def _position(self, term, env, domains):
        """The component of a product value its 1-based position selects,
        along the first axis at a point unless the value is a written tuple."""
        at = term.sel.at
        if isinstance(term.family, T.Tuple):
            if not 1 <= at <= len(term.family.items):
                self._refuse(
                    f"the selection {self._printed(term)}, outside the "
                    f"{len(term.family.items)} entries of its tuple"
                )
            return self.expression(term.family.items[at - 1], env, domains)
        return _component(self._selected_family(term, env, domains), at - 1)

    def _selected_family(self, term, env, domains):
        """The family of the selection `term` written, refused where it has
        no components at a point."""
        family = self.expression(term.family, env, domains)
        if family.axes < 1:
            self._refuse(
                f"the selection {self._printed(term)}, whose family has no components at a point"
            )
        return family

    def _key(self, term, env, domains):
        """The entry of a collection, or the component of a product value, that
        a key selects."""
        ctx = self.ctx
        key_term = term.sel.at if isinstance(term.sel, T.Term) else T.Sym(T.Constant(term.sel.at))
        key = self.expression(key_term, env, domains)
        if key.axes:
            self._refuse(f"the selection {self._printed(term)}, whose key is no label at a point")
        indexed = sets.index_sets(self._family_set(term.family, domains), ctx.set_terms)
        # a key equal to no member, or outside the range, gives no value
        if indexed is not None:
            first = sets.defined(indexed[0], ctx.set_terms)
            family = self._selected_family(term, env, domains)
            if isinstance(first, T.IntegerRange):
                lower = self._index_expression(first.lower, env, domains)
                upper = self._index_expression(first.upper, env, domains)
                return _Written(
                    f"{self._entry_helper(family.axes)}({family.text}, {key.text}, {lower.text}, "
                    f"{upper.text})",
                    _ATOM,
                    family.axes - 1,
                    True,
                )
            if isinstance(first, T.Points):
                match = self._integer_match_helper()
                conditions = tuple(
                    f"{match}({key.text}, {self._index_expression(member, env, domains).text})"
                    for member in first.members
                )
            elif isinstance(first, T.FiniteSet):
                conditions = tuple(
                    f"np.asarray({key.text}) == {str(label)!r}" for label in first.members
                )
            else:
                self._refuse(
                    f"the selection {self._printed(term)}, whose collection is declared on "
                    f"{to_source(indexed[0])}, which is no finite index set"
                )
            components = [_component(family, index) for index in range(len(conditions))]
            return self._cases(conditions, components, by_label=isinstance(first, T.FiniteSet))
        domain = sets.defined(self._family_set(key_term, domains), ctx.set_terms)
        if not isinstance(domain, T.FiniteSet):
            self._refuse(
                f"the selection {self._printed(term)}, whose key has no declared finite set "
                "of labels"
            )
        labels = tuple(str(label) for label in domain.members)
        if isinstance(term.family, T.Tuple):
            if len(term.family.items) != len(labels):
                self._refuse(
                    f"the selection {self._printed(term)}, whose {len(term.family.items)} entries "
                    f"are not one for each of its {len(labels)} labels"
                )
            components = [self.expression(item, env, domains) for item in term.family.items]
        else:
            family = self._selected_family(term, env, domains)
            components = [_component(family, index) for index in range(len(labels))]
        return self._cases(
            tuple(f"np.asarray({key.text}) == {label!r}" for label in labels),
            components,
            by_label=True,
        )

    def _index_expression(self, term, env, domains):
        """An integer bound or member, with closed arithmetic evaluated exactly
        and parameter arithmetic checked for machine-integer overflow."""
        value = sets.number_at(term, {}).value
        if value is not None and sets.integer_valued(value):
            return _number(int(value))
        if isinstance(term, T.Div):
            if sets.number_at(term.right, {}).value == 1:
                return self._index_expression(term.left, env, domains)
            self._refuse(
                f"the integer index expression {self._printed(term)}, whose division "
                "has no exact compiled form; declare its integer result as a separate parameter"
            )
        if isinstance(term, (T.Add, T.Sub, T.Mul, T.Pow, T.Neg)):
            if isinstance(term, T.Neg):
                kind, parts = T.Sub, (T.Number(0), term.operand)
            elif isinstance(term, T.Pow):
                kind, parts = T.Pow, (term.base, term.exponent)
            else:
                kind, parts = type(term), (term.left, term.right)
            operands = tuple(self._index_expression(part, env, domains) for part in parts)
            helper = self._integer_arithmetic_helper(kind)
            return _Written(f"{helper}({operands[0].text}, {operands[1].text})", _ATOM, 0, False)
        return self.expression(term, env, domains)

    def _integer_arithmetic_helper(self, kind):
        """The checked machine-integer operation `kind` used in an index
        expression; invalid operands or overflow refuse evaluation."""
        key = ("integer_arithmetic", kind)
        if key not in self.functions:
            integer = self._integer_key_helper()
            name = self.names.take(f"index_{kind.__name__.lower()}", "function")
            lines = [
                f"def {name}(left, right):",
                f"    a, a_valid = {integer}(left)",
                f"    b, b_valid = {integer}(right)",
                "    if not (a_valid.item() and b_valid.item()):",
                (
                    "        raise ValueError('compiled index arithmetic requires signed 64"
                    "-bit integer operands')"
                ),
            ]
            if kind is T.Pow:
                multiply = self._integer_arithmetic_helper(T.Mul)
                lines.extend(
                    (
                        "    exponent = b.item()",
                        "    if exponent < 0:",
                        (
                            "        raise ValueError('compiled index arithmetic requi"
                            "res a nonnega"
                            "tive integer exponent')"
                        ),
                        "    result = np.ones(np.shape(a), dtype=np.int64)",
                        "    while exponent > 0:",
                        "        if exponent % 2:",
                        f"            result = {multiply}(result, a)",
                        "        exponent = exponent // 2",
                        "        if exponent > 0:",
                        f"            a = {multiply}(a, a)",
                        "    return result",
                    )
                )
            else:
                sign = _OPERATIONS[kind][0]
                lines.append(f"    result = np.asarray(a {sign.strip()} b)")
                if kind is T.Add:
                    lines.append(
                        "    valid = ((b >= 0) & (result >= a)) | ((b < 0) & (result < a))"
                    )
                elif kind is T.Sub:
                    lines.append(
                        "    valid = ((b >= 0) & (result <= a)) | ((b < 0) & (result > a))"
                    )
                else:
                    lines.extend(
                        (
                            "    minimum = -9223372036854775808",
                            "    special = (a == -1) & (b == minimum)",
                            (
                                "    divisor = np.where((a == 0) | ((result == minimum"
                                ") & (a == -1)), 1"
                                ", a)"
                            ),
                            "    valid = ((a == 0) | (result // divisor == b)) & ~special",
                        )
                    )
                lines.extend(
                    (
                        "    if not np.asarray(valid).item():",
                        (
                            "        raise ValueError('compiled index arithmetic excee"
                            "ds signed 64-"
                            "bit integers')"
                        ),
                        "    return result",
                    )
                )
            self.functions[key] = _Function(name, tuple(lines), 0, ())
            self.order.append(key)
        return self.functions[key].name

    def _integer_key_helper(self):
        """The inner function converting a numerical key to a machine integer
        with a mask that excludes noninteger and Boolean values."""
        key = ("integer_key",)
        if key not in self.functions:
            name = self.names.take("integer_key", "function")
            self.functions[key] = _Function(
                name,
                (
                    f"def {name}(value):",
                    "    value = np.asarray(value)",
                    (
                        "    if (value.dtype == np.dtype('complex64')) or (value.dtype == np.dt"
                        "ype('complex128')):"
                    ),
                    (
                        "        return np.zeros(value.shape, dtype=np.int64), np.zeros(value.s"
                        "hape, dtype=np.bool_)"
                    ),
                    "    if value.dtype == np.dtype('uint64'):",
                    "        integer = value.astype(np.int64)",
                    "        valid = value <= np.uint64(9223372036854775807)",
                    "        return integer, np.asarray(valid)",
                    "    number = value",
                    "    finite = np.isfinite(number)",
                    (
                        "    if number.dtype == np.dtype('float64') or number.dtype == np.dtype"
                        "('float32'):"
                    ),
                    (
                        "        finite = finite & (number >= -9223372036854775808.0) & (number"
                        " < 9223372036854775808.0)"
                    ),
                    "    integer = np.where(finite, number, 0).astype(np.int64)",
                    (
                        "    excluded = (value.dtype == np.dtype('bool')) or (value.dtype == np"
                        ".dtype('complex64')) or (value.dtype == np.dtype('complex128'))"
                    ),
                    "    valid = finite & (number == integer) & (not excluded)",
                    "    return integer, np.asarray(valid)",
                ),
                0,
                (),
            )
            self.order.insert(0, key)
        return self.functions[key].name

    def _conditional(self, term, env, domains):
        """Choose a branch at each point, or once for a derived parameter."""
        left = self.expression(term.test.left, env, domains)
        right = self.expression(term.test.right, env, domains)
        if not self.writing_derived:
            test = f"{left.text} {_COMPARISON_SIGNS[type(term.test.op)]} {right.text}"
            return self._conditional_on_line(term, test, env, domains)
        then = self.expression(term.then, env, domains)
        otherwise = self.expression(term.otherwise, env, domains)
        written = (left, right, then, otherwise)
        return _Written(
            f"{self._by_cases_helper()}({left.text} {_COMPARISON_SIGNS[type(term.test.op)]} "
            f"{right.text}, lambda: {then.text}, lambda: {otherwise.text})",
            _ATOM,
            max(part.axes for part in written),
            any(part.batched for part in written),
        )

    def _conditional_on_line(self, term, test, env, domains):
        """The branches as functions of their inputs at selected points."""
        outside = self.case_argument
        arguments = {}

        def at_point(written):
            value = outside(written) if outside is not None else written
            if value not in arguments:
                arguments[value] = self.names.take("point", "point")
            return value._replace(text=arguments[value])

        self.case_argument = at_point
        try:
            consequent = self.expression(term.then, env, domains)
            alternative = self.expression(term.otherwise, env, domains)
        finally:
            self.case_argument = outside
        if consequent.is_callable != alternative.is_callable:
            self._refuse(f"the branches of {self._printed(term)} have different value kinds")
        if consequent.axes != alternative.axes:
            self._refuse(f"the branches of {self._printed(term)} have different shapes at a point")
        key = ("line_cases", len(self.functions))
        name = self.names.take("line_cases", "function")
        values = tuple(argument.text for argument in arguments)
        call = f"{name}({', '.join((test, *values))})"
        if consequent.is_callable:
            parameters = ", ".join(("_test", *arguments.values()))
            lines = (
                f"def {name}({parameters}):",
                "    if np.ndim(_test) != 0:",
                "        raise ValueError('a case that returns a function requires a scalar test')",
                f"    return {consequent.text} if _test else {alternative.text}",
            )
            self.functions[key] = _Function(name, lines, 0, ())
            self.order.append(key)
            return _Written(call, _ATOM, 0, False, True)
        parameters, conversions, broadcasts, bindings = [], [], [], []
        shapes = ["_guard.shape"]
        for argument, point in arguments.items():
            if argument.is_callable:
                parameters.append(point)
                continue
            array = f"_{point}"
            parameters.append(array)
            conversions.append(f"    {array} = np.asarray({array})")
            rank = argument.axes
            if rank:
                shapes.append(f"{array}.shape[:-{rank}]")
                shape = f"_shape + {array}.shape[-{rank}:]"
            else:
                shapes.append(f"{array}.shape")
                shape = "_shape"
            broadcasts.append(f"    {array} = np.broadcast_to({array}, {shape})")
            bindings.append(f"        {point} = {array}[_index]")
        axes = consequent.axes
        declared = self.spec.output_sets[self.position]
        declared_shape = _declared_shape(declared, self.ctx.set_terms)
        dtype = (
            "np.bool_" if self.spec.boolean else _case_value_dtype(declared, self.ctx.set_terms)
        )
        point_shape = (
            declared_shape
            if declared_shape is not None and len(declared_shape) == axes
            else (0,) * axes
        )
        initial = tuple(size or 0 for size in point_shape)
        lines = [
            f"def {name}({', '.join(('_test', *parameters))}):",
            "    _guard = np.asarray(_test)",
            *conversions,
            f"    _shape = np.broadcast_shapes({', '.join(shapes)})",
            "    _guard = np.broadcast_to(_guard, _shape)",
            *broadcasts,
            f"    _result = np.empty(_shape + {initial!r}, dtype={dtype})",
        ]
        if axes:
            lines.append("    _first = True")
        lines.extend(("    for _index in np.ndindex(_shape):", *bindings))
        if axes:
            lines.extend(
                (
                    "        if _guard[_index]:",
                    f"            _value = np.asarray({consequent.text}, dtype={dtype})",
                    "        else:",
                    f"            _value = np.asarray({alternative.text}, dtype={dtype})",
                    "        if _first:",
                    f"            _result = np.empty(_shape + np.shape(_value), dtype={dtype})",
                    "            _first = False",
                )
            )
        else:
            lines.append(
                f"        _value = {consequent.text} if _guard[_index] else {alternative.text}"
            )
        lines.extend(("        _result[_index] = _value", "    return _result[()]"))
        self.functions[key] = _Function(name, tuple(lines), axes, ())
        self.order.append(key)
        return _Written(call, _ATOM, axes, True)

    def _by_cases_helper(self):
        """The inner function of a definition by cases; a branch the test
        chooses at no entry is evaluated only if a compiler traces the test."""
        # it multiplies by 1.0 so that the result is a float, as a value of
        # the calibration is; `jax.numpy`, which may run a kernel's text in
        # place of NumPy, has no `errstate`
        key = ("by_cases",)
        if key not in self.functions:
            name = self.names.take("by_cases", "function")
            self.functions[key] = _Function(
                name,
                (
                    f"def {name}(test, then, otherwise):",
                    "    try:",
                    "        holds = bool(test)",
                    "    except (TypeError, ValueError):",
                    "        pass",
                    "    else:",
                    "        return 1.0*(then() if holds else otherwise())",
                    "    try:",
                    "        some, every = bool(np.any(test)), bool(np.all(test))",
                    "    except (TypeError, ValueError):",
                    "        return 1.0*np.where(test, then(), otherwise())",
                    "    if every:",
                    "        return np.where(test, then(), np.nan)",
                    "    if not some:",
                    "        return np.where(test, np.nan, otherwise())",
                    "    if not hasattr(np, 'errstate'):",
                    "        return 1.0*np.where(test, then(), otherwise())",
                    "    with np.errstate(all='ignore'):",
                    "        return 1.0*np.where(test, then(), otherwise())",
                ),
                0,
                (),
            )
            self.order.insert(0, key)
        return self.functions[key].name

    def _integer_match_helper(self):
        """The inner function comparing integer keys after conversion, with no
        floating comparison between the two keys."""
        key = ("integer_match",)
        if key not in self.functions:
            integer = self._integer_key_helper()
            name = self.names.take("same_integer", "function")
            self.functions[key] = _Function(
                name,
                (
                    f"def {name}(left, right):",
                    f"    left_integer, left_valid = {integer}(left)",
                    f"    right_integer, right_valid = {integer}(right)",
                    "    return left_valid & right_valid & (left_integer == right_integer)",
                ),
                0,
                (),
            )
            self.order.append(key)
        return self.functions[key].name

    def _cases(self, conditions, components, by_label=False):
        """One `np.where`, or with `by_label` a selection by a label, for each
        member of a finite index set, and no value if the key equals none."""
        axes = max(component.axes for component in components)
        where = self._label_helper() if by_label else "np.where"
        text = "np.nan"
        for condition, component in reversed(tuple(zip(conditions, components))):
            written = _Written(condition, _COMPARISON, 0, True)
            text = (
                f"{where}({_aligned(written, axes).text}, "
                f"{_aligned(component, axes).text}, {text})"
            )
        return _Written(text, _ATOM, axes, True)

    def _label_helper(self):
        """The name of the inner function of a selection by a label, written
        once before the first output that selects by one."""
        # where `np.where` refuses a value JAX is tracing and the key is one
        # label, the function returns the component the label selects, at the
        # shape `where` gives, so that the kernel can be traced
        key = ("label_case",)
        if key not in self.functions:
            name = self.names.take("where_label", "function")
            self.functions[key] = _Function(
                name,
                (
                    f"def {name}(condition, value, otherwise):",
                    "    try:",
                    "        return np.where(condition, value, otherwise)",
                    "    except TypeError:",
                    "        if np.size(condition) != 1:",
                    "            raise",
                    "    chosen = value if np.all(condition) else otherwise",
                    "    operands = condition, value, otherwise",
                    "    shape = np.broadcast_shapes(*map(np.shape, operands))",
                    "    if np.shape(chosen) == shape:",
                    "        return chosen",
                    "    return chosen*np.ones(shape, dtype=bool)",
                ),
                0,
                (),
            )
            self.order.append(key)
        return self.functions[key].name

    def _family_set(self, family, domains):
        """The declared set of the family a selection reads; of a nested
        selection, the set its entries lie in once the outer key is fixed."""
        ctx, spec = self.ctx, self.spec
        if isinstance(family, T.Select):
            indexed = sets.index_sets(self._family_set(family.family, domains), ctx.set_terms)
            return None if indexed is None else indexed[1]
        if not isinstance(family, T.Sym):
            return None
        if is_wire_symbol(family):
            return spec.argument_sets[spec.index[family.symbol.name]]
        name, side = spelling(family)
        if side is None and name in domains:
            return domains[name]
        if side is None and name in ctx.parameter_names:
            return ctx.declared_set(Identity("parameter", stage=ctx.stage_name, field=name))
        return ctx.declared_set(ctx.resolve(name, spec.builder, side))

    def _entry_helper(self, axes):
        """The name of the inner function that reads the entry of a collection
        at an integer key along the first of its `axes` axes at a point."""
        if axes not in self.entry_helpers:
            name = self.names.take(f"entry_at_{axes}", "function")
            self.entry_helpers[axes] = name
            integer = self._integer_key_helper()
            self.functions[("entry", name)] = _Function(
                name,
                (
                    f"def {name}(F, k, lo, hi):",
                    "    F = np.asarray(F)",
                    f"    key, key_valid = {integer}(k)",
                    f"    lower, lower_valid = {integer}(lo)",
                    f"    upper, upper_valid = {integer}(hi)",
                    (
                        "    valid = np.asarray(key_valid & lower_valid & upper_valid & (key >="
                        " lower) & (key <= upper))"
                    ),
                    "    j = np.asarray(np.where(valid, key, lower) - lower).astype(np.intp)",
                    f"    shape = np.shape(j) + {(1,) * axes!r}",
                    "    shape = np.broadcast_shapes(np.shape(F), shape)",
                    "    F_b = np.broadcast_to(F, shape)",
                    "    j_b = np.broadcast_to(np.reshape(j, np.shape(j) + "
                    f"{(1,) * axes!r}), shape)",
                    f"    out = np.take(np.take_along_axis(F_b, j_b, axis={-axes}), "
                    f"0, axis={-axes})",
                    f"    mask = np.reshape(valid, np.shape(valid) + {(1,) * (axes - 1)!r})",
                    "    return np.where(mask, out, np.nan)",
                ),
                0,
                (),
            )
            self.order.append(("entry", name))
        return self.entry_helpers[axes]

    def _call(self, term, env, domains):
        """A call written as a call of the inner function of its closed-form
        function, or as NumPy's `log`, `exp`, `sqrt`, `abs`, `minimum` or
        `maximum`."""
        on_a_line = (
            not self.writing_derived
            and not self.writing
            and term.fun in DERIVED_PARAMETER_EXTREMA
            and term.fun not in self.ctx.functions
        )
        if derived_parameter_call(term) and (self.writing_derived or on_a_line):
            operands = term.args
            if on_a_line and len(operands) == 1 and isinstance(operands[0], T.Tuple):
                operands = operands[0].items
            written = [self.expression(argument, env, domains) for argument in operands]
            if on_a_line and len(written) == 1 and written[0].axes == 1:
                declared = sets.defined(
                    self._family_set(operands[0], domains), self.ctx.set_terms
                )
                if isinstance(declared, T.Product):
                    written = [_component(written[0], i) for i in range(len(declared.factors))]
            if on_a_line and any(argument.axes for argument in written):
                self._refuse(
                    f"the call {self._printed(term)} with an argument that is no single "
                    "number, a tuple or a collection"
                )
            if term.fun in DERIVED_PARAMETER_EXTREMA:
                function = "np.minimum" if term.fun == "min" else "np.maximum"
                # NumPy's least or greatest of integers is a NumPy integer,
                # which refuses a negative integer power
                if len(written) > 1 and not any(map(_surely_float, operands)):
                    first = written[0]
                    written[0] = _Written(
                        f"1.0*{_bracketed(first, _POWER)}", _PRODUCT, first.axes, first.batched
                    )
                text = written[0].text
                for argument in written[1:]:
                    text = f"{function}({text}, {argument.text})"
                return _Written(
                    text,
                    _ATOM if len(written) > 1 else written[0].precedence,
                    max(argument.axes for argument in written),
                    any(argument.batched for argument in written),
                )
            argument = written[0]
            text = argument.text
            # NumPy's absolute value of an integer is a NumPy integer, which
            # refuses a negative integer power
            if term.fun == "abs" and not _surely_float(operands[0]):
                text = f"1.0*{_bracketed(argument, _POWER)}"
            return _Written(f"np.{term.fun}({text})", _ATOM, argument.axes, argument.batched)
        callee = T.Sym(T.Constant(term.fun))
        declared = sets.callable_set(self._family_set(callee, domains), self.ctx.set_terms)
        if declared is not None:
            function = self.expression(callee, env, domains)
            arguments = [self.expression(argument, env, domains) for argument in term.args]
            return _Written(
                f"{function.text}({', '.join(argument.text for argument in arguments)})",
                _ATOM,
                len(_declared_shape(declared.codomain, self.ctx.set_terms) or ()),
                any(argument.batched for argument in arguments),
                sets.callable_set(declared.codomain, self.ctx.set_terms) is not None,
            )
        definition, core = self._closed_form(term)
        if len(term.args) != len(core.params):
            self._refuse(
                f"the call {self._printed(term)} of {definition.identity} with {len(term.args)} "
                f"arguments, whose definition takes {len(core.params)}"
            )
        arguments = [self.expression(argument, env, domains) for argument in term.args]
        function = self._function(definition, core, term.fun)
        return _Written(
            f"{function.name}({', '.join(argument.text for argument in arguments)})",
            _ATOM,
            function.axes,
            any(argument.batched for argument in arguments),
        )

    def _function(self, definition, core, called):
        """The inner function of a closed-form definition, written once and
        before the output that first calls it."""
        key = definition.identity
        if key in self.functions:
            known = self.functions[key]
            if called not in known.written:
                known = known._replace(written=known.written + (called,))
                self.functions[key] = known
            return known
        if key in self.writing:
            self._refuse(f"the call of {definition.identity}, whose definition reaches itself")
        self.writing.add(key)
        # its parameters may take the names of the kernel's arguments, which
        # the body does not read, and never those of a parameter or a named
        # function, which it may
        local = _Names(
            (
                *(written.text for written in self.parameters.values()),
                *self.function_names.values(),
            )
        )
        env, domains, names = {}, {}, []
        for param in core.params:
            declared = coordinate_declared_set(param)
            name = local.take(param.stem, "x")
            names.append(name)
            env[param.stem] = _Written(
                name,
                _ATOM,
                len(_declared_shape(declared, self.ctx.set_terms) or ()),
                True,
            )
            domains[param.stem] = declared
        outside = self.case_argument
        self.case_argument = None
        try:
            body = self.expression(core.body, env, domains)
        finally:
            self.case_argument = outside
        name = self.function_names[definition.identity.field]
        function = _Function(
            name,
            (f"def {name}({', '.join(names)}):", f"    return {body.text}"),
            body.axes,
            tuple(dict.fromkeys((definition.identity.field, called))),
        )
        self.writing.discard(key)
        self.functions[key] = function
        self.order.append(key)
        return function

    def _closed_form(self, term):
        """The definition a call reaches and its function term, an alias of a
        function's name followed to the function it names."""
        functions = self.ctx.functions
        name, seen = term.fun, []
        while True:
            definition = functions.get(name)
            if definition is None:
                if is_unbound_function(name):
                    self._refuse(
                        f"the call {self._printed(term)} of the unbound function {name}",
                        f"write the formula of {name} in the stage file",
                    )
                self._refuse(
                    f"the call {self._printed(term)} of a function no definition of the stage "
                    "declares"
                )
            core = definition.equations[0]
            if isinstance(core, T.FuncDef):
                return definition, core
            seen.append(name)
            if (
                definition.kind == "function_alias"
                and isinstance(core, T.Sym)
                and isinstance(core.symbol, T.Constant)
                and core.symbol.name in functions
                and core.symbol.name not in seen
            ):
                name = core.symbol.name
                continue
            text = (
                f"{name} := {to_source(core)}"
                if definition.kind == "function_alias"
                else to_source(core)
            )
            self._refuse(
                f"the call {self._printed(term)} of {text} "
                f"({definition.identity}), which is not a closed-form function"
            )

    def _printed(self, term):
        """The source text of a term a refusal names, each wire symbol written
        by the name of the kernel's argument it is, `𝑑𝑢𝑖𝑛𝑣(dV≻)`."""

        def name_of(identity):
            position = self.spec.index.get(identity)
            return self.spec.names[position] if position is not None else str(identity)

        return to_source(_with_wire_names(term, name_of))

    def _refuse(self, what, remedy="define that function in closed form"):
        """The `kernel-form` refusal of a form the text cannot write, naming
        the output whose term holds it and the statement defining it, and
        stating `remedy`, what the author writes in place of that form."""
        stage, box, spec, position = self.stage, self.box, self.spec, self.position
        address = spec.address if position is None else spec.sources[position]
        where = (
            f"the component {spec.outputs[position]} ({address}) of the kernel of {box.name!r}"
            if position is not None and len(spec.outputs) > 1
            else f"the kernel of {box.name!r}"
        )
        raise construction_error(
            f"stage {stage.name!r}: {where} ({spec.identity}) contains {what}; the function "
            "func of a kernel evaluates retained arithmetic and calls to closed-form named "
            "functions and selects no numerical method, so no function evaluates this kernel "
            f"(rule kernel-form); {remedy}, or read the kernel at its math",
            stage=stage.name,
            address=address,
            span=None,
            rule="kernel-form",
            file=source_file(stage),
        )


def _number(value):
    """A number of a retained term as a Python literal; an unbounded value as
    `np.inf`."""
    if isinstance(value, float) and not math.isfinite(value):
        text = "np.nan" if math.isnan(value) else ("-np.inf" if value < 0 else "np.inf")
    else:
        text = repr(value)
    return _Written(text, _NEGATION if text.startswith("-") else _ATOM, 0, False)


def _surely_float(term):
    """Whether a term of a derived parameter's definition has a float value
    whatever numbers its names hold."""
    if isinstance(term, T.Number):
        return isinstance(term.value, float)
    if isinstance(term, T.Div):
        return True
    if isinstance(term, T.Neg):
        return _surely_float(term.operand)
    if isinstance(term, T.Pow):
        return _surely_float(term.base) or _surely_float(term.exponent)
    if isinstance(term, (T.Add, T.Sub, T.Mul)):
        return _surely_float(term.left) or _surely_float(term.right)
    if isinstance(term, T.Call):
        return term.fun in DERIVED_PARAMETER_ELEMENTARY or any(map(_surely_float, term.args))
    return False


def _bracketed(written, least):
    """The text of an operand, in brackets where its precedence is below
    `least`."""
    return written.text if written.precedence >= least else f"({written.text})"


def _unsigned(written):
    """Whether a written operand begins with no minus sign, so that it may
    stand after a sign or a negation without brackets."""
    return written.precedence != _NEGATION and not written.text.startswith("-")


def _aligned(written, axes):
    """An operand with axes of length one inserted before its axes at a
    point, up to `axes`, where it can carry the evaluation points' axes."""
    if written.axes >= axes or not written.batched:
        return written
    positions = tuple(range(-axes, -written.axes))
    where = str(positions[0]) if len(positions) == 1 else str(positions)
    return _Written(f"np.expand_dims({written.text}, {where})", _ATOM, axes, True)


def _with_wire_names(term, name_of):
    """`term` with each wire symbol replaced by the constant that `name_of`
    gives its wire."""
    return substitute_wires(
        term,
        {
            node.symbol.name: T.Sym(T.Constant(name_of(node.symbol.name)))
            for node in term_nodes(term)
            if is_wire_symbol(node)
        },
    )


def _component(family, index):
    """The component at the 0-based `index` along the first axis at a point
    of a product value."""
    rest = ", :" * (family.axes - 1)
    return _Written(
        f"np.asarray({family.text})[..., {index}{rest}]", _ATOM, family.axes - 1, family.batched
    )


def _case_value_dtype(declared, definitions):
    """The case result's array dtype, including labels and exact integers."""
    declared = sets.defined(declared, definitions)
    if isinstance(declared, T.Space):
        return _case_value_dtype(declared.set, definitions)
    if isinstance(declared, T.Comprehension):
        return _case_value_dtype(declared.base, definitions)
    if isinstance(declared, T.Functions):
        return _case_value_dtype(declared.codomain, definitions)
    if isinstance(declared, T.Product):
        dtypes = {_case_value_dtype(part, definitions) for part in declared.factors}
        if "object" in dtypes:
            return "object"
        if dtypes == {"np.int64"}:
            return "np.int64"
    if isinstance(declared, T.FiniteSet):
        return "object"
    primitive = sets.primitive_of(declared)
    if isinstance(declared, (T.IntegerRange, T.Points)) or (
        primitive is not None and primitive.kind == INTEGER
    ):
        return "np.int64"
    return "np.float64"


def _declared_shape(declared, declared_sets=None):
    """The shape one value of a declared set has at a point, with None for a
    length the calibration alone decides; None where no set is declared."""
    declared = sets.defined(declared, declared_sets or {})
    if declared is None:
        return None
    if isinstance(declared, T.Product):
        return (len(declared.factors),)
    if isinstance(declared, T.Comprehension):
        return _declared_shape(declared.base, declared_sets)
    if sets.index_factors(declared, declared_sets or {}) is not None:
        domain = sets.defined(declared.domain, declared_sets or {})
        axes = len(domain.factors) if isinstance(domain, T.Product) else 1
        return (None,) * axes + tuple(_declared_shape(declared.codomain, declared_sets) or ())
    return ()
