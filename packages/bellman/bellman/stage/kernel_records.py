"""The kernels of the laws of motion and of the value aggregators, as records:
the kernel a pullback, a push-forward or an aggregation applies, with its
argument names, its output names, the retained term of each output, the
declared sets and the printed lines.
"""

from __future__ import annotations

import collections
import dataclasses
from itertools import zip_longest

from bellman.fold.block_lines import header_of, perches_of
from bellman.fold.stage_fold import law_of_motion_equations
from bellman.fold.stage_names import StageNames, branches_of, lines_of
from bellman.fold.wire_terms import (
    case_guards,
    expectation_nodes,
    is_wire_symbol,
    label_case,
    symbol_occurrences,
    term_nodes,
    term_of_name,
    wire_symbol,
)
from bellman.native.identity import OPERATOR_KINDS, SEPARATOR, Identity
from bellman.native.labels import italic, wire_spelling
from bellman.native.provenance import source_file
from bellman.native.versions import kept_answer, stored
from bellman.refusals import construction_error
from bellman.stage.boxes import builder_rows_of
from bellman.stage.grains import wire_table
from bellman.stage.places import block_box
from bellman.stage.term_operations import relation_of
from bellman.syntax import terms as T
from bellman.syntax.source import to_source
from bellman.syntax.vocabulary import (
    ALIAS,
    ARRIVAL,
    BACKWARD_ROLES,
    CONTINUATION,
    DECISION,
    PERCH_MARK,
    SHCK,
)
from bellman.typing.ranges import substituted
from bellman.typing.typed_expressions import Unresolved, format_expression

# --- the kernel records of g and G ---


@dataclasses.dataclass(frozen=True, eq=False)
class _KernelRecord:
    """A kernel as the package records it before it makes its `Kernel`,
    made when asked for and stored nowhere: its letter (`g` or `G`), its
    title and the segment it is, the definition it belongs to and the address
    it comes from, the builder whose names its terms resolve in, the argument
    names and the position of each wire or coordinate identity among the
    arguments, the output names, the retained term of each output, the
    printed lines and the parts they are written from, the address of the
    statement or line that defines each output, and the declared set of each
    argument and of each output, None where none is declared.

    `parts` holds what the printed lines say — the rule, the arguments no
    component reads and what each component reads — so that a sheet asks the
    kernel for a part and never cuts a printed line again. `name` is the
    printed name of the kernel (`kernel_name`), and `targets` the identity of
    each output of a law of motion or an aggregation, in the order of
    `outputs`."""

    letter: str
    title: str
    segment: str
    identity: Identity
    address: str
    builder: str
    names: tuple
    index: dict
    outputs: tuple
    terms: tuple
    lines: tuple
    sources: tuple
    argument_sets: tuple
    output_sets: tuple
    parts: "_KernelParts"
    # what each argument stands for, which the names line of the Python text
    # pairs with the argument's name: for an expectation's result its
    # authored sub-expression, and for every other argument its name
    shown: tuple = ()
    # the shocks a derivative piece's rule is integrated over, where the
    # derivative line's right side is one expectation
    integrated: tuple = ()
    # the derivative terms of value wires the terms read, each with the key
    # of the argument that stands for it, `(node, key)`
    derivative_terms: tuple = ()
    boolean: bool = False
    activation: object = None
    expectations: tuple = ()
    fallback: "_KernelRecord | None" = None
    name: str = ""
    targets: tuple = ()


@dataclasses.dataclass(frozen=True)
class _KernelParts:
    """The parts of a printed kernel: the rule
    `𝐺≻(V≻, m_d, c) = (𝑢(c) + V≻, 𝑑𝑢(c))`; its output names; the arguments
    no component reads; what each component reads, where the components read
    different arguments; and whether the outputs are named at all, which a `g`
    of one output does not do."""

    rule: str
    outputs: tuple
    unused: tuple
    per_output: tuple
    named_outputs: bool


def kernel_record(stage, row):
    """The `_KernelRecord` of a law of motion or a value aggregator the box of
    a row applies; None where its kernel is neither. The one dispatch on the
    kind of a row, which `kernel` and the denotation of an operator read."""
    if row.kind in ("Pullback", "Pushforward"):
        return (
            law_of_motion_kernel(stage, row.definition)
            if getattr(row, "definition", None) in stored(stage, "definitions")
            else None
        )
    return aggregator_kernel(stage, row) if row.kind == "Aggregation" else None


def law_of_motion_kernel(stage, identity, label=None, letter=None):
    """The complete law of motion g of a forward builder:
    its arguments the builder's listed states and controls and the shocks its
    equations read, in header order, and a branching law its label
    coordinate; one output for each state it produces, in the declared order,
    each an expression in those arguments with the builder's local
    definitions substituted.

    With `label`, a label of a branching law, the law read at that label, its
    section, whose name `letter` gives, `𝑔_keep≻`
    (`defining_expressions.section_identity`): the law's title and argument
    names, its arguments the law's but the label coordinate, as the card's
    `Where` section defines the section, and its outputs the fields the
    branch writes, in the declared order, each with the law's own component.
    A constant is an argument of the section where one of those components
    reads it. The other unused arguments and the reads are the section's."""
    ctx = StageNames(stage)
    table = stored(stage, "definitions")
    record = table[identity]
    block = record.address
    box = block_box(stage, block)
    declared_in, declared_out = header_of(box)
    outputs = tuple(ob.identity for ob in declared_out)
    found, lines = {}, {}
    equations = law_of_motion_equations(
        ctx, block, tuple(table[address].equations[0] for address in record.equations)
    )
    for core, address in zip_longest(equations, record.equations, fillvalue=block):
        equation = relation_of(core)
        defined = ctx.defined(equation, block)
        if defined and defined[0] in outputs:
            found[defined[0]] = equation.rhs
            lines[defined[0]] = address
    produced = tuple(output for output in outputs if output in found)
    terms = tuple(found[output] for output in produced)
    read = {
        ctx.resolve(name, block, side) for term in terms for name, side in symbol_occurrences(term)
    }
    read.update(
        ctx.resolve(node.fun, block)
        for term in terms
        for node in term_nodes(term)
        if isinstance(node, T.Call) and isinstance(node.fun, str)
    )
    # a shock is an argument where a line reads it, and the shock that selects
    # a branch where none does, the branch's section being g at its label
    keys = tuple(
        dict.fromkeys(
            ob.identity
            for ob in declared_in
            if ctx.role(ob.identity) in ("state", "control")
            or (
                ctx.role(ob.identity) == "shock"
                and (ob.identity in read or ctx.labels(ob.identity))
            )
            or (ob.identity in read and getattr(ctx.ports.get(ob.identity), "constant", False))
        )
    )
    shared = _shared_fields(keys + produced)
    names = _argument_names(
        [(key, argument_name(ctx, key, shared)) for key in keys], ctx.parameter_names
    )
    if label is not None:
        # The section fixes the label and includes only its own constant inputs.
        written = dict(branches_of(stage, box))[label]
        chosen = tuple(position for position, output in enumerate(produced) if output in written)
        produced = tuple(produced[position] for position in chosen)
        terms = tuple(terms[position] for position in chosen)
        used = set().union(*(_names_read(term, names, ctx, block) for term in terms))
        keys = tuple(
            key for key in keys
            if not ctx.labels(key) and (not ctx.ports[key].constant or key in used)
        )
    displayed = tuple(_displayed(term, names, ctx, block) for term in terms)
    reads = tuple(_names_read(term, names, ctx, block) for term in terms)
    output_names = tuple(coordinate_name(output, shared) for output in produced)
    title = f"{italic('g')} of {block}"
    name = letter or kernel_name(stage, "g", block)
    parts = _kernel_parts(name, keys, names, output_names, displayed, reads, always_outputs=False)
    return _KernelRecord(
        letter="g",
        title=title,
        segment=block,
        identity=identity,
        address=block,
        builder=block,
        names=tuple(names[key] for key in keys),
        index={key: position for position, key in enumerate(keys)},
        outputs=output_names,
        terms=terms,
        lines=_formula_lines(title, parts),
        sources=tuple(lines[output] for output in produced),
        argument_sets=tuple(ctx.declared_set(key) for key in keys),
        output_sets=tuple(ctx.declared_set(output) for output in produced),
        parts=parts,
        name=name,
        targets=produced,
    )


def aggregator_kernel(stage, row):
    """The G segment an aggregation row applies: its value
    arguments named by `_value_argument_names`, an expectation's result by its
    authored sub-expression and a sub-builder's output by its declared name,
    then its coordinates; one output per component, in the row's order."""
    from bellman.stage.carriers import result_set

    ctx = StageNames(stage)
    block = row.builder
    rows_open, rows_closed = builder_rows_of(stage, block)
    node_outputs = {
        output
        for other in rows_open + rows_closed
        if other.kind == "Evaluation" and other.node is not None
        for output in other.outputs
    }
    inputs = tuple(row.inputs)
    controls = tuple(
        Identity("field", stage=stage.name, perch=policy.perch, field=policy.field)
        for policy in row.policy
    )
    coordinates = (
        tuple(i for i in row.arguments if i.perch != SHCK)
        + controls
        + tuple(i for i in row.arguments if i.perch == SHCK)
    )
    ordinary = [wire for wire in inputs if wire not in node_outputs]
    # the coordinate names the author wrote, which a chosen letter must
    # not take
    written = tuple(coordinate.field for coordinate in coordinates if coordinate not in inputs)
    rendering = wire_table(stage)
    letters = _value_argument_names(rendering, ordinary, written)
    # the output of a node is a value at its perch and carries the perch mark,
    # `CE∼`, as every value argument does
    given = [
        (wire, marked_field(wire) if wire in node_outputs else letters[wire]) for wire in inputs
    ]
    points = tuple(coordinate for coordinate in coordinates if coordinate not in inputs)
    shared = _shared_fields(points)
    given += [(coordinate, coordinate_name(coordinate, shared)) for coordinate in points]
    names = _argument_names(given, ctx.parameter_names)
    keys = tuple(key for key, _ in given)
    # an argument that is an expectation's result is named by its letter on
    # every printed line, `w`; the names line of the Python text pairs that
    # letter with the authored sub-expression
    shown = _shown_arguments(stage, keys, names)
    terms = tuple(row.maps)
    # a derivative term of a value the row reads, `D_{a}V≻`, is one more
    # argument of the kernel, named by the term's printed form, whose value
    # the caller supplies; nothing is differentiated
    keys, names, shown, terms, derivative_terms = _derivative_arguments(
        stage, keys, names, shown, terms, ctx, block
    )
    displayed = tuple(_displayed(term, names, ctx, block) for term in terms)
    reads = tuple(_names_read(term, names, ctx, block) for term in terms)
    # an output without a name of its own, an integrand or the objective of a
    # policy, is its printed expression in the names of the kernel's own
    # arguments, `(Γ · ψ)^(1 − ρ) · V∼`
    outputs = tuple(
        output_name(
            stage, output, displayed[place if len(displayed) == len(row.outputs) else 0]
        )
        for place, output in enumerate(row.outputs)
    )
    letter = italic("G")
    name = aggregation_kernel_name(stage, row)
    title = (
        f"{letter} of {block}"
        if row.identity == Identity("Aggregation", address=block)
        else f"{letter} of {block}, segment {row.identity}"
    )
    address = row.statements[0] if row.statements else block
    # an output is defined by the statement in its position when the row
    # represents one statement per output
    sources = (
        tuple(row.statements)
        if len(row.statements) == len(row.outputs)
        else (address,) * len(row.outputs)
    )
    parts = _kernel_parts(name, keys, names, outputs, displayed, reads, always_outputs=True)
    input_sets = {
        key: result_set(ctx, sort) if key.kind == "Expectation" else sort.domain
        for key in inputs
        if (sort := rendering.sort_of(key)) is not None
    }
    # an expectation whose result set is not derived is given no set here
    input_sets = {
        key: None if isinstance(found, Unresolved) else found for key, found in input_sets.items()
    }
    return _KernelRecord(
        letter="G",
        title=title,
        segment=row.identity,
        identity=row.definition or Identity("G", stage=stage.name, address=block),
        address=address,
        builder=block,
        names=tuple(names[key] for key in keys),
        index={key: position for position, key in enumerate(keys)},
        outputs=outputs,
        terms=terms,
        lines=_formula_lines(title, parts),
        sources=sources,
        argument_sets=tuple(
            input_sets[key]
            if key in input_sets
            else None
            if key.kind == "function"
            else ctx.declared_set(key)
            for key in keys
        ),
        output_sets=tuple(_evaluated_output_set(ctx, rendering, output) for output in row.outputs),
        parts=parts,
        shown=tuple(shown[key] for key in keys),
        derivative_terms=derivative_terms,
        name=name,
        targets=tuple(row.outputs),
    )


def output_record(stage, record, position):
    """The kernel record of the output at `position` of the kernel record
    `record`, with the arguments that output reads and no other; `record`
    itself where it has that one output and the output reads every
    argument."""
    ctx = StageNames(stage)
    term = record.terms[position]
    keys = tuple(sorted(record.index, key=record.index.get))
    names = dict(zip(keys, record.names))
    shown = dict(zip(keys, record.shown or record.names))
    read = _names_read(term, names, ctx, record.builder)
    selected = tuple(key for key in keys if key in read)
    if len(record.terms) == 1 and selected == keys:
        return record
    output = (record.outputs[position],)
    displayed = (_displayed(term, names, ctx, record.builder),)
    parts = _kernel_parts(
        record.name,
        selected,
        names,
        output,
        displayed,
        (read,),
        always_outputs=record.parts.named_outputs,
    )
    return dataclasses.replace(
        record,
        names=tuple(names[key] for key in selected),
        index={key: position for position, key in enumerate(selected)},
        outputs=output,
        targets=record.targets[position : position + 1],
        terms=(term,),
        lines=_formula_lines(record.title, parts),
        sources=(record.sources[position],),
        argument_sets=tuple(record.argument_sets[record.index[key]] for key in selected),
        output_sets=(record.output_sets[position],),
        parts=parts,
        shown=tuple(shown[key] for key in selected),
    )


def guard_kernel_record(stage, builder, subject, predicate, term, scope, named=None):
    """An explicit Boolean kernel on the coordinates the guard reads; `named`
    names the result of each expectation of a derivative line, `w`, which a
    guard of one of its integrands reads by that name."""
    ctx = StageNames(stage)
    table = wire_table(stage)
    known = {} if scope is None else scope.index
    named = named or {}
    arguments = {}
    for node in term_nodes(term):
        if is_wire_symbol(node):
            key = node.symbol.name
        elif isinstance(node, T.Sym) and isinstance(node.symbol, (T.Constant, T.Variable)):
            key = _argument_identity(node, ctx, builder)
        elif isinstance(node, T.Call):
            key = node.fun if isinstance(node.fun, Identity) else ctx.resolve(node.fun, builder)
        elif isinstance(node, T.Key):
            key = ctx.resolve(node.at, builder)
        else:
            continue
        retained_expectation = (
            scope is not None and isinstance(key, Identity)
            and _expectation_source(stage, key) is not None
        )
        if key in known or key in ctx.ports or key in table.produced or retained_expectation:
            arguments[key] = (
                scope.names[known[key]]
                if key in known
                else named.get(key)
                or (argument_name(ctx, key) if key in ctx.ports else key.field)
                or str(key)
            )
    names = _argument_names(tuple(arguments.items()), ctx.parameter_names)
    keys = tuple(names)
    shown = names
    keys, names, shown, terms, _ = _derivative_arguments(
        stage, keys, names, shown, (term,), ctx, builder
    )
    read = _names_read(terms[0], names, ctx, builder)
    keys = tuple(key for key in keys if key in read)
    title = f"guard of {subject}"
    return _KernelRecord(
        letter="guard",
        title=title,
        segment=subject,
        identity=subject,
        address=builder,
        builder=builder,
        names=tuple(names[key] for key in keys),
        index={key: position for position, key in enumerate(keys)},
        outputs=("active",),
        terms=terms,
        lines=(title, format_expression(predicate, width=None)),
        sources=(builder,),
        argument_sets=tuple(
            scope.argument_sets[known[key]] if key in known else table.sort_of(key).domain
            for key in keys
        ),
        output_sets=(None,),
        parts=None,
        boolean=True,
    )


def derivative_term_of_field(node):
    """Whether a node is a derivative term of one field, `D_{m_next}V[>]`: the
    operator `D` with one subscript and one argument that is a field symbol."""
    return (
        isinstance(node, T.Operator)
        and node.head == "D"
        and len(node.subs) == 1
        and len(node.args) == 1
        and isinstance(node.subs[0], T.Var)
        and isinstance(node.args[0], T.Sym)
        and isinstance(node.args[0].symbol, (T.Variable, T.Constant))
    )


_SIDE_OF_PERCH = {"arvl": T.Arrival(), "cntn": T.Continuation()}


def _derivative_source(stage, block, term, address):
    """A derivative with local aliases resolved and expectations identified."""
    aliases = {}
    for _, line in lines_of(stage, block_box(stage, block)):
        if line.role != ALIAS or not isinstance(line.core, T.Equation):
            continue
        left = line.core.lhs
        if isinstance(left, T.Sym) and isinstance(left.symbol, T.Constant):
            aliases[left.symbol.name] = (line.address, line.core.rhs)
    order = {
        id(node): Identity("Expectation", address=place, occurrence=number)
        for place, body in ((address, term), *aliases.values())
        for number, node in enumerate(expectation_nodes(body), 1)
    }
    identities = {}

    def expand(node, active=frozenset()):
        if isinstance(node, T.Sym) and isinstance(node.symbol, T.Constant):
            name = node.symbol.name
            if name in aliases and name not in active:
                return expand(aliases[name][1], active | {name})
        if isinstance(node, tuple):
            return tuple(expand(item, active) for item in node)
        if not dataclasses.is_dataclass(node) or isinstance(node, type):
            return node
        resolved = dataclasses.replace(
            node,
            **{field.name: expand(getattr(node, field.name), active)
               for field in dataclasses.fields(node)},
        )
        if id(node) in order:
            identities[id(resolved)] = order[id(node)]
        return resolved

    return expand(term), identities


def _derivative_expectation_terms(term, identities):
    """The derivative's integrands and the terms reading their results."""
    from bellman.stage.stage_answers import _add_primitive_guard

    scopes, guards = {}, {}

    def read(node, guard=None):
        if isinstance(node, T.Operator) and node.head == "E":
            integrand = read(node.args[0], guard)
            occurrence = identities[id(node)]
            result = dataclasses.replace(occurrence, mark="result")
            shocks = tuple(sub.var if isinstance(sub, T.In) else sub.name for sub in node.subs)
            fallback = _without_expectations(node.args[0])
            scopes.setdefault(occurrence, (result, shocks, integrand, fallback))
            _add_primitive_guard(guards, occurrence, guard)
            return wire_symbol(result)
        if isinstance(node, T.Conditional):
            test = read(node.test, guard)
            then, otherwise = case_guards(test, guard)
            return T.Conditional(test, read(node.then, then), read(node.otherwise, otherwise))
        if dataclasses.is_dataclass(node) and not isinstance(node, type):
            return dataclasses.replace(
                node,
                **{field.name: read(getattr(node, field.name), guard)
                   for field in dataclasses.fields(node)},
            )
        if isinstance(node, tuple):
            return tuple(read(item, guard) for item in node)
        return node

    value = read(term)
    return value, tuple(
        (occurrence, result, shocks, integrand, guards[occurrence], fallback)
        for occurrence, (result, shocks, integrand, fallback) in scopes.items()
    )


def _without_expectations(term):
    """The derivative where its local expectations are inactive."""
    if not expectation_nodes(term):
        return term
    if not isinstance(term, T.Conditional) or expectation_nodes(term.test):
        return None
    then, otherwise = _without_expectations(term.then), _without_expectations(term.otherwise)
    if then is None:
        return otherwise
    if otherwise is None:
        return then
    return T.Conditional(term.test, then, otherwise)


def derivative_kernel(stage, evaluation, entry, aggregation):
    """The stated derivative, with separate records for distinct expectations.

    The kernel of the line takes the arguments its right side reads, `(c)`
    for `D_{m}V = 𝑑𝑢(c)`, and is named by the line, `𝐺_marginal≻`; its output
    is the derivative the line states, `D_{m}V∼`. A sole expectation at the
    root keeps the existing integrand calling convention. Other expectations
    have their original occurrence identities, and their results are
    arguments to the terms that read them; the kernel of each integrand is
    named under the line, `𝐺_marginal:1≻`.
    """
    coordinate, term, address, source, value = entry
    base = aggregator_kernel(stage, aggregation)
    ctx = StageNames(stage)
    block = evaluation.builder
    base_keys = tuple(sorted(base.index, key=base.index.get))
    declared = dict(zip(base_keys, base.argument_sets))
    names = dict(zip(base_keys, base.names))
    shown = dict(zip(base_keys, base.shown or base.names))
    term, identities = _derivative_source(stage, block, term, address)
    expectations = expectation_nodes(term)
    fused = len(expectations) == 1 and expectations[0] is term
    shocks, extracted = (), ()
    if fused:
        shocks = tuple(sub.var if isinstance(sub, T.In) else sub.name for sub in term.subs)
        rule = term.args[0]
    elif expectations:
        rule, extracted = _derivative_expectation_terms(term, identities)
    else:
        rule = term
    replacements = {
        term_of_name(key.field, _SIDE_OF_PERCH.get(key.perch)): wire_symbol(key)
        for key in aggregation.inputs
        if key in base.index and key.field
    }
    derivative_keys = []
    for node in term_nodes(term):
        if not derivative_term_of_field(node) or node in replacements:
            continue
        name, side = spelling(node.args[0])
        perch = ctx.resolve(name, block, side).perch
        key, printed = _derivative_argument(stage, node, name, perch)
        derivative_keys.append(key)
        names[key] = shown[key] = printed
        declared[key] = None
        replacements[node] = wire_symbol(key)

    def coordinate_key(name, side=None):
        key = ctx.resolve(name, block, side)
        if key not in names:
            names[key] = shown[key] = argument_name(ctx, key) if key in ctx.ports else name
            declared[key] = ctx.declared_set(key)
        return key

    if extracted:
        for node in term_nodes(term):
            if isinstance(node, T.Sym) and isinstance(node.symbol, (T.Constant, T.Variable)):
                name, side = spelling(node)
                if isinstance(name, str) and ctx.resolve(name, block, side) in ctx.ports:
                    coordinate_key(name, side)
        # the result of an expectation is named as in an aggregation, `w`, or
        # `w_1` and `w_2` where the line holds several, a name the line's
        # other arguments do not take; its integrand writes that name
        results = tuple(result for _, result, _, _, _, _ in extracted)
        letters = (
            ("w",) if len(results) == 1 else tuple(f"w_{n}" for n in range(1, len(results) + 1))
        )
        chosen = _argument_names(tuple(zip(results, letters)), tuple(names.values()))
        for result in results:
            names[result] = chosen[result]
            shown[result] = _expectation_source(stage, result) or names[result]
            declared[result] = None
    elif fused:
        for name in shocks:
            coordinate_key(name)

    def record(source_term, output, segment, printed_name, integrated=(), *, activation=None):
        source_term = substituted(source_term, replacements)
        shock_keys = tuple(coordinate_key(shock) for shock in integrated)
        read = _names_read(source_term, names, ctx, block)
        # the arguments are those the right side reads: its points and
        # values, then the shocks it is integrated over, then the derivatives
        keys = tuple(key for key in names if key in read and key not in shock_keys)
        arguments = (
            tuple(key for key in keys if key not in derivative_keys)
            + shock_keys
            + tuple(key for key in derivative_keys if key in read)
        )
        displayed = (_displayed(source_term, names, ctx, block),)
        title = f"derivative of {block} stated at {address}"
        if integrated:
            title += f", the integrand over {', '.join(integrated)}"
        parts = _kernel_parts(
            printed_name, arguments, names, (output,), displayed, (read,), always_outputs=True
        )
        lines = _formula_lines(title, parts)
        if integrated:
            lines += (f"integrated over {', '.join(integrated)}",)
        return _KernelRecord(
            letter="D",
            title=title,
            segment=segment,
            identity=base.identity,
            address=address,
            builder=block,
            names=tuple(names[key] for key in arguments),
            index={key: position for position, key in enumerate(arguments)},
            outputs=(output,),
            terms=(source_term,),
            lines=lines,
            sources=(address,),
            argument_sets=tuple(declared[key] for key in arguments),
            output_sets=(None,),
            parts=parts,
            shown=tuple(shown[key] for key in arguments),
            integrated=integrated,
            activation=None if activation is None else substituted(activation, replacements),
            name=printed_name,
        )

    # the derivative the line states, with the mark of the perch of its value
    output = f"D_{{{coordinate.field}}}{marked_field(value)}"
    line = address.split(".", 1)[-1]
    named = kernel_name(stage, "G", block, line)
    outer = record(rule, output, evaluation.identity, named, shocks)
    if not extracted:
        return outer
    parts = []
    for occurrence, result, integrated, integrand, activation, fallback in extracted:
        # an integrand is named under the line: the line, the place of the
        # expectation where an alias of the block holds it, and its number
        place = line if occurrence.address == address else (
            f"{line}.{occurrence.address.split('.', 1)[-1]}"
        )
        held = kernel_name(stage, "G", block, f"{place}{SEPARATOR}{occurrence.occurrence}")
        part = record(
            integrand, names[result], occurrence, held, integrated, activation=activation
        )
        if fallback is not None:
            # A fallback is meaningful only for an integrand that reads a child result.
            if any(key.kind == "Expectation" for key in part.index):
                part = dataclasses.replace(
                    part, fallback=record(fallback, names[result], occurrence, held)
                )
        parts.append(part)
    fallback = _without_expectations(term)
    return dataclasses.replace(
        outer,
        expectations=tuple(parts),
        fallback=(
            None if fallback is None else record(fallback, output, evaluation.identity, named)
        ),
    )


def _derivative_arguments(stage, keys, names, shown, terms, ctx, block):
    """The keys, names, shown names and terms of a kernel with an argument for
    each derivative term of a value wire its terms read, and those terms."""
    # a derivative of a declared function, `D_{c}(𝑢)`, is no such term and
    # stays as written, for the writer to refuse under `kernel-form`
    keys, names, shown = list(keys), dict(names), dict(shown)
    replacements = {}
    for term in terms:
        for node in term_nodes(term):
            if (
                node in replacements
                or not derivative_term_of_field(node)
                or not is_wire_symbol(node.args[0])
            ):
                continue
            wire = node.args[0].symbol.name
            key, printed = _derivative_argument(stage, node, wire.field, wire.perch)
            keys.append(key)
            names[key] = shown[key] = printed
            replacements[node] = wire_symbol(key)
    pairs = tuple((node, symbol.symbol.name) for node, symbol in replacements.items())
    if not replacements:
        return tuple(keys), names, shown, terms, pairs
    return (
        tuple(keys), names, shown, tuple(substituted(term, replacements) for term in terms), pairs
    )


def _derivative_argument(stage, node, field, perch):
    """The identity and the name of the argument standing for the derivative
    term `node` of the value `field` at `perch`, `D_{a}V[>]`: the derivative
    with the printed mark of the perch, `D_{a}V≻`, whose value the caller
    supplies, and an identity whose field is that name."""
    name = f"D_{{{', '.join(sub.name for sub in node.subs)}}}{field}{PERCH_MARK.get(perch, '')}"
    return Identity("function", stage=stage.name, perch=perch, field=name), name


def _kernel_parts(name, keys, names, outputs, displayed, reads, *, always_outputs):
    """The parts of a printed kernel: the rule `name(arguments) = value`, the
    outputs, the arguments no component reads and what each component reads."""
    values = tuple(to_source(term) for term in displayed)
    value = values[0] if len(values) == 1 else "(" + ", ".join(values) + ")"
    rule = f"{name}({', '.join(names[key] for key in keys)}) = {value}"
    unused = tuple(names[key] for key in keys if not any(key in read for read in reads))
    taken = [tuple(names[key] for key in keys if key in read) for read in reads]
    per_output = tuple(zip(outputs, taken)) if len(outputs) > 1 and len(set(taken)) > 1 else ()
    return _KernelParts(
        rule=rule,
        outputs=tuple(outputs),
        unused=unused,
        per_output=per_output,
        named_outputs=bool(always_outputs or len(outputs) != 1),
    )


def _formula_lines(title, parts):
    """The printed kernel, written from its parts: the title and the rule, then
    the outputs, the unused arguments and what each component reads."""
    lines = [f"{title}: {parts.rule}"]
    said = []
    if parts.named_outputs:
        said.append(
            f"output {parts.outputs[0]}"
            if len(parts.outputs) == 1
            else f"outputs ({', '.join(parts.outputs)})"
        )
    if parts.unused:
        said.append(f"unused {', '.join(parts.unused)}")
    for output, read in parts.per_output:
        said.append(f"{output} reads {', '.join(read)}" if read else f"{output} reads no argument")
    if said:
        lines.append("; ".join(said))
    return tuple(lines)


# --- the names of the kernels ---

# the words of the operations, which the place of an operation leaves out in
# the name of its kernel: the place of `value:Aggregation:1` is `value:1`
_OPERATION_WORDS = frozenset(OPERATOR_KINDS) | {"Derivative"}


def kernel_name(stage, letter, block, place=None):
    """The printed name of a kernel: the italic letter of its family, the
    place of its operation as a subscript, and the mark of the edge of the
    builder `block` (`edge_mark`). The place is the key of the operation in
    its builder without the words of the operations: `𝐺_value:1≺` for the
    integrand `value:Aggregation:1`, `𝐺_risk_ce:1≻` for an integrand of the
    node `risk_ce`, `𝐺_marginal≻` for the derivative line `marginal`. A
    kernel of the policy builder starts with the name of that builder,
    `𝐺_policy.InvEuler≻`. The law of motion of a forward builder and the
    aggregation of a value builder have no subscript: `𝑔≺`, `𝐺≻`."""
    words = [part for part in (place or "").split(SEPARATOR) if part not in _OPERATION_WORDS]
    subscript = SEPARATOR.join(part for part in words if part)
    if block in wire_table(stage).policy_blocks:
        subscript = f"{block}.{subscript}" if subscript else block
    return italic(letter) + (f"_{subscript}" if subscript else "") + edge_mark(stage, block)


def law_names(stage):
    """The printed name of each law of motion of `stage`, the name of its
    kernel (`kernel_name`), `𝑔≺` or `𝑔≻`, as the pairs `(identity, name)` by
    which a printed term names the law."""
    return kept_answer(
        stage,
        "law names",
        lambda: tuple(
            (definition.identity, kernel_name(stage, "g", definition.address))
            for definition in stored(stage, "definitions").values()
            if definition.kind == "g"
        ),
    )


def aggregation_kernel_name(stage, row):
    """The printed name of the kernel an aggregation row applies, read from
    the key of the row in its builder (`kernel_name`)."""
    return kernel_name(stage, "G", row.builder, row.identity.key_within(row.builder))


def edge_mark(stage, block):
    """The mark of the edge of the builder `block`, the perch it reads or
    writes beside the decision perch: `≺` for the arrival perch and `≻` for
    the continuation perch; empty where it reads and writes neither."""
    box = wire_table(stage).box_of.get(block)
    if box is None:
        return ""
    perches = perches_of(box, StageNames(stage).ports)
    return next((PERCH_MARK[perch] for perch in perches if perch in (ARRIVAL, CONTINUATION)), "")


# --- the names of the arguments ---


def _shared_fields(coordinates):
    """The names two or more of the coordinates `coordinates` of one kernel
    carry, at different perches."""
    counted = collections.Counter(identity.field for identity in set(coordinates))
    return {field for field, count in counted.items() if count > 1}


def coordinate_name(identity, shared=()):
    """The name a coordinate carries as an argument or an output of a
    kernel: its bare name, `a`, and, where two coordinates of the kernel carry
    that name (`shared`), the name with the mark of its perch, `w∼` and
    `w≻`."""
    if identity.field in shared and identity.perch in PERCH_MARK:
        return identity.field + PERCH_MARK[identity.perch]
    return identity.field


def argument_name(ctx, identity, shared=()):
    """The name a port of a block header carries as an argument of a kernel:
    a kept constant, which is a value at a perch, by its field with the mark
    of its perch, `age≻`, as an aggregation names it; a state, a control or a
    shock by `coordinate_name`."""
    port = ctx.ports.get(identity)
    if port is not None and port.constant:
        return marked_field(identity)
    return coordinate_name(identity, shared)


def _argument_names(pairs, reserved=()):
    """The display names of ordered arguments: each its given name, and a name
    already taken the first free one of `name_1`, `name_2`, …"""
    used, names = set(reserved), {}
    for key, name in pairs:
        chosen, suffix = name, 0
        while chosen in used:
            suffix += 1
            chosen = f"{name}_{suffix}"
        used.add(chosen)
        names[key] = chosen
    return names


def _displayed(term, names, ctx, block):
    """A retained term with every wire symbol and every renamed or marked
    argument written by its display name."""
    if is_wire_symbol(term):
        return T.Sym(T.Constant(names[term.symbol.name]))
    if isinstance(term, T.Call):
        identity = term.fun if isinstance(term.fun, Identity) else ctx.resolve(term.fun, block)
        function = names.get(identity, term.fun)
        return T.Call(function, tuple(_displayed(arg, names, ctx, block) for arg in term.args))
    if isinstance(term, T.Key):
        identity = ctx.resolve(term.at, block)
        return T.Key(names.get(identity, term.at))
    if isinstance(term, T.Sym):
        identity = _argument_identity(term, ctx, block)
        if identity in names and (names[identity], None) != spelling(term):
            return T.Sym(T.Constant(names[identity]))
        return term
    if dataclasses.is_dataclass(term) and not isinstance(term, type):
        return type(term)(
            *(
                _displayed(getattr(term, f.name), names, ctx, block)
                for f in dataclasses.fields(term)
            )
        )
    if isinstance(term, tuple):
        return tuple(_displayed(item, names, ctx, block) for item in term)
    return term


def _argument_identity(node, ctx, block):
    """The identity a symbol of a kernel's term reads, or None for a
    parameter or a function name."""
    name, side = spelling(node)
    if side is None and (name in ctx.parameter_names or name in ctx.function_names):
        return None
    return ctx.resolve(name, block, side)


def spelling(symbol):
    """(name, side or None) of a retained symbol term."""
    s = symbol.symbol
    return s.name, (
        s.when.side if isinstance(s, T.Variable) and isinstance(s.when, T.At) else None
    )


def _names_read(term, names, ctx, block):
    """The wires and coordinates among a kernel's arguments that a term
    reads."""
    found = set()
    for node in term_nodes(term):
        if isinstance(node, T.Operator) and node.head == "E":
            case = label_case(ctx, node, block)
            if case is not None:
                found |= _names_read(case, names, ctx, block)
        if is_wire_symbol(node):
            found.add(node.symbol.name)
        elif isinstance(node, T.Call):
            identity = node.fun if isinstance(node.fun, Identity) else ctx.resolve(node.fun, block)
            if identity in names:
                found.add(identity)
        elif isinstance(node, T.Key):
            identity = ctx.resolve(node.at, block)
            if identity in names:
                found.add(identity)
        elif isinstance(node, T.Sym) and isinstance(node.symbol, (T.Constant, T.Variable)):
            identity = _argument_identity(node, ctx, block)
            if identity in names:
                found.add(identity)
    return found


# the letter that an argument sent backward takes in a printed kernel, by the
# role of the variable its wire carries: a kernel on two such arguments then
# reads `G(v, w, b, y) = (v, R*w)` and not `G(w_1, w_2, b, y)`, so that a
# reader does not have to match a numbered placeholder to a wire line
_VALUE_LETTERS = dict.fromkeys(BACKWARD_ROLES, "v")


def _value_argument_names(rendering, ordinary, taken=()):
    """The name of each value argument of a printed kernel: a wire that carries
    a field of the file takes that field's own name with its perch mark."""
    named = {wire: _value_field_name(wire) for wire in ordinary}
    ordinary = tuple(wire for wire in ordinary if named[wire] is None)
    found = {wire: name for wire, name in named.items() if name is not None}
    if not ordinary:
        return found
    taken = tuple(taken) + tuple(found.values())
    if len(ordinary) == 1:
        found[ordinary[0]] = "w"
        return found
    roles = {
        wire: _VALUE_LETTERS.get(getattr(rendering.sort_of(wire), "role", None))
        for wire in ordinary
    }
    # a letter that would take a name the author already wrote is not used: on
    # a stage that declares a shock `z`, a value named `z` would push the
    # author's shock to `z_1`, a name that stands in no stage file
    if any(letter is None for letter in roles.values()) or set(roles.values()) & set(taken):
        found.update({wire: f"w_{place + 1}" for place, wire in enumerate(ordinary)})
        return found
    held = {}
    for wire, letter in roles.items():
        held.setdefault(letter, []).append(wire)
    found.update(
        {
            wire: letter if len(wires) == 1 else f"{letter}_{wires.index(wire) + 1}"
            for letter, wires in held.items()
            for wire in wires
        }
    )
    return found


def _value_field_name(identity):
    """The name a value or function wire carries as an argument of a printed
    kernel, its field with its perch mark; None where it carries no field."""
    if identity.kind in ("function", "choice") and identity.perch is not None:
        return marked_field(identity)
    return None


def kernel_field_name(identity):
    """The name the text of a relation writes for an unknown it solves for:
    the field with the mark of its perch, `c≻` for a candidate, and a control
    of the decision perch by its field alone, `c`, as a kernel names a
    coordinate."""
    if identity.perch == DECISION:
        return identity.field
    return wire_spelling(identity)


def marked_field(identity):
    """The field of a wire with the mark of its perch, as the text of a
    kernel writes a function or a choice at a perch."""
    return identity.field + PERCH_MARK.get(identity.perch, "")


def _shown_arguments(stage, keys, names):
    """The printed name of each argument of a value aggregator: its own letter,
    or the authored sub-expression of an expectation's result, if unique."""
    authored = {key: _expectation_source(stage, key) for key in keys}
    authored = {
        key: text
        for key, text in authored.items()
        if text is not None and text not in set(names.values())
    }
    counted = collections.Counter(authored.values())
    return {
        key: authored[key] if counted.get(authored.get(key)) == 1 else names[key] for key in keys
    }


def _expectation_source(stage, identity):
    """The authored sub-expression of an expectation's result, `E_{y}(R*dV)`,
    read from the statement the occurrence stands in, or None."""
    if identity.kind != "Expectation" or identity.mark != "result":
        return None
    if identity.address not in stored(stage, "definitions"):
        return None
    equations = stored(stage, "definitions")[identity.address].equations
    if not equations:
        return None
    nodes = expectation_nodes(equations[0])
    # the occurrence's position among the `E` operators of the statement, in
    # the order the construction numbers them
    place = (identity.occurrence or 1) - 1
    return to_source(nodes[place]) if 0 <= place < len(nodes) else None


# --- the names of the outputs ---


def own_output_name(stage, identity):
    """The name of its own that an output of an aggregation's kernel
    carries: a value at a perch by its field with the mark of the perch,
    `V∼`, which is a function or a choice at a perch, or a result that an
    Evaluation writes as a function at a perch, the declared output of a node
    `CE∼` among them; another result the file names by its field. None for
    an unnamed result of an aggregation, an integrand or the objective of a
    policy, which the stage names nowhere."""
    # a kernel's arguments are points, in roman, so that no italic function
    # applied at a point stands beside a roman argument it reads
    written = _written_function(stage, identity)
    if written is not None:
        return marked_field(written)
    if identity.is_result and identity.field:
        return identity.field
    if identity.kind in ("function", "choice") and identity.perch is not None:
        return marked_field(identity)
    return None


def output_name(stage, identity, displayed):
    """The name of an output of an aggregation's kernel: its own name
    (`own_output_name`), and for an unnamed result the printed expression of
    its term `displayed`, written in the names of the kernel's arguments,
    `(Γ · ψ)^(1 − ρ) · V∼`. Another wire is refused as `kernel_output_name`
    refuses it."""
    own = own_output_name(stage, identity)
    if own is not None:
        return own
    if not identity.is_result:
        return kernel_output_name(stage, identity)
    return format_expression(displayed, width=None)


def kernel_output_name(stage, identity):
    """The name of an output of an aggregation's kernel as a key: its own
    name (`own_output_name`), and an unnamed result of an aggregation by the
    map its row writes, as the file spells it. The fold writes no other
    output of an aggregation (`fold/backward.py`, `fold/policy.py`); another
    wire is refused under `kernel-target`."""
    if not is_kernel_output(stage, identity):
        raise construction_error(
            f"stage {stage.name!r}: the wire {identity} is no output of the kernel G of an "
            "aggregation, which names as its outputs a result by its field, a function or a "
            "choice at a perch by its field and perch mark, and an unnamed result of an "
            "aggregation by the map its row writes (rule kernel-target); "
            "name another wire by the name the stage gives it, `wire_name`",
            stage=stage.name,
            address=identity.address,
            span=None,
            rule="kernel-target",
            file=source_file(stage),
        )
    own = own_output_name(stage, identity)
    if own is not None:
        return own
    # read here and not through the display's expression query, which reads
    # this kernel in its turn
    row = wire_table(stage).produced[identity]
    position = row.outputs.index(identity) if len(row.maps) == len(row.outputs) else 0
    return to_source(_wires_named(row.maps[position], {}))


def _written_function(stage, identity):
    """The function at a perch that an Evaluation writes from the result
    `identity` (`carriers.written_name`), `function:dcsn:V` for the result of
    the aggregation that computes `V = 𝑢(c) + β*V[>]`; None where `identity`
    is no such result."""
    if not identity.is_result:
        return None
    from bellman.stage.carriers import written_name

    written = written_name(stage, identity)
    if written is None or written.kind not in ("function", "choice") or written.perch is None:
        return None
    return written


def is_kernel_output(stage, identity):
    """Whether the wire `identity` is of the three kinds an aggregation's
    kernel names as outputs: a result the file names by its field, a function
    or a choice at a perch, and an unnamed result of an aggregation whose row
    writes a map."""
    if identity.is_result and identity.field:
        return True
    if identity.kind in ("function", "choice") and identity.perch is not None:
        return True
    if identity.kind == "Aggregation" and identity.is_result:
        row = wire_table(stage).produced.get(identity)
        return row is not None and bool(row.maps)
    return False


def _wires_named(term, names):
    """`term` with each wire symbol replaced by the constant that names it:
    its name in `names` where `names` gives one, and its own name otherwise."""
    if is_wire_symbol(term):
        identity = term.symbol.name
        return T.Sym(T.Constant(names.get(identity) or _wire_symbol_name(identity)))
    if isinstance(term, T.Call) and isinstance(term.fun, Identity):
        return T.Call(
            _wire_symbol_name(term.fun), tuple(_wires_named(arg, names) for arg in term.args)
        )
    if isinstance(term, tuple):
        return tuple(_wires_named(t, names) for t in term)
    if dataclasses.is_dataclass(term) and not isinstance(term, type):
        fields = dataclasses.fields(term)
        return dataclasses.replace(
            term, **{f.name: _wires_named(getattr(term, f.name), names) for f in fields}
        )
    return term


def _wire_symbol_name(identity):
    """The name a wire symbol is written by in a kernel's text without any
    display query."""
    if identity.kind in ("function", "choice") and identity.perch is not None and identity.field:
        return marked_field(identity)
    if identity.field:
        return identity.field
    return str(identity)


def _evaluated_output_set(ctx, rendering, output):
    """The declared result of an evaluated expression or maximand."""
    from bellman.stage.carriers import policy_objective_field

    value = rendering.sort_of(output).domain
    if value is not None:
        return value
    evaluation = next(
        (
            row
            for row in rendering.table.primitive_rows
            if row.kind == "Evaluation" and output in row.inputs
        ),
        None,
    )
    if evaluation is not None:
        return rendering.sort_of(evaluation.outputs[evaluation.inputs.index(output)]).domain
    return ctx.declared_set(policy_objective_field(ctx, rendering, output))


# --- the names of a point and the arguments of a distribution ---


def stems_of(identities):
    """The coordinate names of ordered identities, in roman."""
    return tuple(identity.stem for identity in identities)


def distribution_arguments(definition):
    """The state, control and shock arguments of a distribution declaration,
    its record's coordinates, in order of first occurrence."""
    return tuple(name for name, _ in definition.coordinates)
