"""The places of a stage and the components typed at them.

A place is the written address of an operator of the stage: a builder by its
block id, `policy`; a line by its address, `policy.InvEuler`; the occurrences
of an operator head in a line, a block or the whole stage, `E_ψ_ξ`; the
Evaluation that closes a builder, `policy.evaluate`, and each object it
stores, `policy.evaluate[c]`; and a definition by its name. A typing entry,
`policy.method : !egm`, is a record of the definitions table of kind `typing`
whose identity names the place and the component.

The package's messages, the listing `stage.tasks()` and the pages call a
place a task. The names of this module keep the earlier word.
"""

from __future__ import annotations

import dataclasses
import os
import warnings
from types import MappingProxyType

from bellman.display.printed_records import Rows
from bellman.fold.block_lines import (
    blocks_in_file_order,
    blocks_of,
    header_wire_sorts,
    property_owners,
    require_stage,
)
from bellman.fold.stage_names import lines_of
from bellman.fold.wire_terms import derivative_text, stated_derivative
from bellman.native.identity import Identity, piece_identity
from bellman.native.records import Components, entry_position, typing_text
from bellman.native.versions import kept_answer, stored
from bellman.refusals import (
    TARGET_NOT_FOUND,
    ConstructionError,
    Location,
    TargetError,
    location,
)
from bellman.stage.grains import construction_table
from bellman.stage.method_rows import FORMER_NAMES
from bellman.stage.method_table import METHOD_TYPES
from bellman.stage.representations import (
    CLOSED_FORM,
    EXPLICIT,
    bound_family,
    bound_row,
    evaluation_of_builder,
    selected_source,
)
from bellman.syntax import terms as T
from bellman.syntax.lower import _subject_text, file_position, item_addresses, span_at
from bellman.syntax.source import to_source
from bellman.syntax.union import _stems, _typing_text
from bellman.syntax.vocabulary import DOC, NODE, VALUE, spelled_name

# the operator written as the Evaluation of a builder or of a node
EVALUATE = "evaluate"

# the derivative operator, whose places admit no typing
DERIVATIVE = "D"


@dataclasses.dataclass(frozen=True)
class Place:
    """One place of a stage: its `address` as written, its `kind` as the
    listing prints it (`builder`, `node`, `statement`, `operator <head>`,
    `definition`), the `block` that holds it or None, the operator `head`
    where it is an operator place, and `keys`, the pairs of the box that
    realizes it and the object stored there: `(box, None)` for every place
    but an Evaluation, `(box, <object>)` for each object the Evaluation
    stores, so that the whole of an Evaluation and one of its objects share
    a key and an operator head shares the keys of its occurrences."""

    address: str
    kind: str
    block: str | None
    keys: tuple
    head: str | None = None

    @property
    def admission_kind(self):
        """The kind as the `admits` column of a catalogue row writes it:
        the pair `("operator", <head>)` for an operator place, the kind
        word otherwise."""
        return ("operator", self.head) if self.head is not None else self.kind

    @property
    def boxes(self):
        """The boxes that realize the place, each once."""
        return tuple(dict.fromkeys(box for box, _ in self.keys))


@dataclasses.dataclass(frozen=True)
class Typing:
    """One typing entry resolved: the `record` of the definitions table, the
    `place` it types, the `component` and its `value`, the method word, the
    grid or the handler's program; and `settings`, the keywords written after
    a handler's program, empty for every other entry."""

    record: object
    place: Place
    component: str
    value: object
    settings: tuple = ()


# --- the places ---


def block_box(stage, block_id):
    """The box of the block named `block_id`, or a `TargetError` naming the
    blocks the stage has."""
    for box in blocks_of(stage):
        if box.name == block_id:
            return box
    names = tuple(box.name for box in blocks_of(stage))
    raise TargetError(
        target=block_id,
        stage=stage.name,
        rule=TARGET_NOT_FOUND,
        candidates=names,
        message=f"stage {stage.name!r}: {block_id!r} is the id of no block; the blocks are "
        f"{', '.join(names) or 'none'}",
    )


def inventory(stage):
    """Every place of the stage in source order, each a `Place`: each
    builder; its named lines, a line without an id passed over and a
    property of a line with it; the occurrences of each operator head in a
    named line; the Evaluation of a `!node` line; the occurrences of each
    head in the block; the Evaluation of the builder and each object it
    stores; then each operator head of the stage, in first-occurrence order;
    then each definition. Kept for the version."""
    require_stage(stage)
    return kept_answer(stage, "place inventory", lambda: tuple(_inventory(stage)))


def tasks(stage):
    """The tasks of the stage as read-only address and kind rows, the
    listing `stage.tasks()` prints, bound as the method `tasks` of the
    stage. A task is what the names of this module call a place: an address
    of the stage that a methods file can write.

    See `docs/Bellman-Sym/API/stage/07-methods.md` §1."""
    return Rows(
        [
            MappingProxyType({"address": place.address, "kind": place.kind})
            for place in inventory(stage)
        ]
    )


def places(stage):
    """The listing `tasks` under its former name, bound as the method
    `places` of the stage. It warns, at the line of the call outside the
    package, that `stage.tasks()` is the call to write.

    See `docs/Bellman-Sym/API/stage/07-methods.md` §1."""
    # binding_verbs imports this module
    from bellman.stage.binding_verbs import former_name

    warnings.warn(
        former_name("stage.places()", "stage.tasks()"),
        FutureWarning,
        skip_file_prefixes=(_PACKAGE,),
    )
    return tasks(stage)


def _inventory(stage):
    table = construction_table(stage)
    heads = {}  # stage-wide head -> keys, in first-occurrence order
    for box in blocks_in_file_order(stage):
        block = box.name
        yield Place(block, "builder", block, ((block, None),))
        lines = lines_of(stage, box)
        properties = property_owners(record.address for _, record in lines)
        in_block = {}
        for holder, record in lines:
            if record.address in properties:
                continue
            named = _has_id(record)
            by_head = {}
            for position, occurrence in enumerate(record.operators):
                key = (_occurrence_box(table, block, record, position, occurrence), None)
                by_head.setdefault(occurrence.stage_wide_name, []).append(key)
                heads.setdefault(occurrence.stage_wide_name, []).append(key)
                in_block.setdefault(occurrence.stage_wide_name, []).append(key)
            if not named:
                continue
            kind = "node" if record.role == NODE else "statement"
            yield Place(record.address, kind, block, ((piece_identity(record.address), None),))
            for name, keys in by_head.items():
                yield Place(
                    f"{record.address}.{name}",
                    f"operator {_head_of(name)}",
                    block,
                    tuple(dict.fromkeys(keys)),
                    head=_head_of(name),
                )
            if record.role == NODE:
                evaluation = Identity("Evaluation", address=record.address)
                yield Place(
                    f"{record.address}.{EVALUATE}",
                    f"operator {EVALUATE}",
                    block,
                    ((evaluation, None),),
                    head=EVALUATE,
                )
        for name, keys in in_block.items():
            yield Place(
                f"{block}.{name}",
                f"operator {_head_of(name)}",
                block,
                tuple(dict.fromkeys(keys)),
                head=_head_of(name),
            )
        objects = _stored_objects(stage, table, box)
        if objects:
            evaluation = Identity("Evaluation", address=block)
            yield Place(
                f"{block}.{EVALUATE}",
                f"operator {EVALUATE}",
                block,
                tuple((evaluation, written) for written in objects),
                head=EVALUATE,
            )
            for written in objects:
                yield Place(
                    f"{block}.{EVALUATE}[{written}]",
                    f"operator {EVALUATE}",
                    block,
                    ((evaluation, written),),
                    head=EVALUATE,
                )
    for name, keys in heads.items():
        yield Place(
            name,
            f"operator {_head_of(name)}",
            None,
            tuple(dict.fromkeys(keys)),
            head=_head_of(name),
        )
    for definition in stored(stage, "definitions").values():
        if definition.kind in ("function", "function_alias", "correspondence"):
            yield Place(
                definition.identity.field, "definition", None, ((definition.identity, None),)
            )


def _head_of(name):
    """The operator head of a stage-wide name: `E` of `E_ψ_ξ`, the name
    itself for every other operator."""
    return "E" if name == "E" or name.startswith("E_") else name


def _has_id(record):
    """Whether the line carries `[id=…]`, so that its address is its id and
    not its position."""
    return any(tag.startswith("id=") for tag in record.tags)


def _occurrence_box(table, block, record, position, occurrence):
    """The identity of the box that realizes an occurrence: an expectation row,
    the one row with unknowns of a `solve` or an `argmax`, or else the line."""
    if occurrence.head == "E":
        # the box into which the fold merges the expectations of several lines
        for row in table.by_builder(block):
            if (
                row.kind == "Expectation"
                and len(row.statements) > 1
                and record.address in row.statements
            ):
                return row.identity
        n = 1 + sum(1 for other in record.operators[:position] if other.head == "E")
        return Identity("Expectation", address=record.address, occurrence=n)
    if occurrence.head in ("solve", "argmax"):
        own = [
            row
            for row in table.by_builder(block)
            if row.identity.address == record.address and row.unknowns
        ]
        if len(own) == 1:
            return own[0].identity
    # `evaluate`, `upper_env` and `D` the fold carries inside the line's map
    return piece_identity(record.address)


def _stored_objects(stage, table, box):
    """The objects the Evaluation of a builder stores, each as the stage file
    writes it, `V[<]` or `D_{m_d}V`; none for a builder with no Evaluation."""
    evaluation = next(
        (
            row
            for row in table.by_builder(box.name)
            if row.identity == Identity("Evaluation", address=box.name)
        ),
        None,
    )
    if evaluation is None:
        return ()
    objects = []
    for output in evaluation.outputs:
        if output.kind == "Evaluation":
            objects.append(output.field)
        else:
            objects.append(spelled_name(output.field, output.perch))
    for _, record in lines_of(stage, box):
        if record.role == DOC or record.core is None:
            continue
        parts = stated_derivative(record.core)
        if parts is not None and parts[0] in objects:
            core = record.core.core if isinstance(record.core, T.Slack) else record.core
            objects.append(derivative_text(core.lhs))
    return tuple(dict.fromkeys(objects))


# --- the typing entries resolved ---


def typings(stage, spans=None):
    """Every typing record of the definitions table resolved to its place,
    as `Typing` records in table order. A record that
    names no place, one at the derivative operator, a method word the
    catalogue does not hold, a word at a place its row does not admit, and a
    component typed twice are refused here, so that a stage holds no typing
    entry its signatures do not carry. `spans`, the span
    table of the parse the stage was constructed from, is given by the
    construction (`make_sem_ontology`, `methodize`), so that a refusal is
    positioned at the range of its entry and names the entry's term address.
    The components of the version, which read it, are kept
    (`components_by_place`)."""
    require_stage(stage)
    return tuple(_typings(stage, spans))


def _typings(stage, spans):
    by_address = places_by_address(stage)
    resolved = []
    for record in stored(stage, "definitions").values():
        if record.kind != "typing":
            continue
        place = by_address.get(record.identity.address)
        if place is None:
            _refuse_no_place(stage, record, by_address, spans)
        component = record.identity.field
        value = record.equations[0]
        if place.head == DERIVATIVE:
            _refuse(
                stage,
                record,
                "no-method-for-derivative",
                f"the entry `{typing_text(record)}` types the {component} component of the "
                f"derivative operator `D`, which admits no typing: nothing is differentiated by "
                f"a method, and a definition by `D` is an authored expression or a handler's; "
                f"remove the entry",
                spans=spans,
                write=f"Remove the entry `{typing_text(record)}`",
            )
        if component == "method":
            _check_admission(stage, record, place, value, spans, by_address)
        settings = tuple(record.equations[1:]) if component == "handler" else ()
        resolved.append(Typing(record, place, component, value, settings))
    _check_typed_once(stage, resolved, spans)
    return resolved


def _check_admission(stage, record, place, word, spans, by_address):
    """Refuse a method word `word` that no row of the catalogue holds, a
    function representation at a place that stores no function
    (`_stores_no_function`), or a word whose row does not admit the kind of
    `place`."""
    row = bound_row(stage, word.name)
    if row is None:
        _refuse(
            stage,
            record,
            "syntax",
            f"the entry `{typing_text(record)}` names the method `!{word.name}`, which no row "
            f"of the catalogue holds; the methods are "
            f"{', '.join('!' + tag for tag in METHOD_TYPES)}",
            spans=spans,
        )
    family = bound_family(stage, word.name)
    reason = _stores_no_function(stage, place) if family is not None else None
    if reason is not None:
        neighbour = _admitted_neighbour(place, row, by_address)
        _refuse(
            stage,
            record,
            "method-admission",
            f"the entry `{typing_text(record)}` types `{place.address}` with the function "
            f"representation `!{word.name}`, and `{place.address}` is {reason}; a representation "
            f"stores a function where the function is evaluated: at a `!node` line, at the "
            f"Evaluation that closes a builder, at an `evaluate` occurrence or at a declared "
            f"function",
            spans=spans,
            write=(
                f"Write the entry at `{neighbour.address}`, `{neighbour.address}."
                f"{record.identity.field} : {to_source(T.Method(word))}`, at a `!node` line or at "
                f"a declared function, or remove the entry"
                if neighbour is not None
                else "Write the entry at a `!node` line, at the Evaluation that closes a builder "
                "or at a declared function, or remove the entry"
            ),
        )
    if place.admission_kind not in row.admits:
        admitted = ", ".join(
            " ".join(kind) if isinstance(kind, tuple) else kind for kind in row.admits
        )
        named = (
            " ".join(place.admission_kind)
            if isinstance(place.admission_kind, tuple)
            else place.admission_kind
        )
        neighbour = _admitted_neighbour(place, row, by_address)
        retyped = f"give `{place.address}` a word that admits the kind {named}"
        _refuse(
            stage,
            record,
            "method-admission",
            f"the entry `{typing_text(record)}` types `{place.address}`, a task of the kind "
            f"{named}, with `!{word.name}`, whose row of the catalogue admits {admitted}; write "
            f"the word at a task of a kind it admits, or a word that admits this task",
            spans=spans,
            write=(
                f"Write the entry at `{neighbour.address}`, `{neighbour.address}."
                f"{record.identity.field} : {to_source(T.Method(word))}`, or {retyped}"
                if neighbour is not None
                else f"Write the entry at a task of a kind `!{word.name}` admits, or {retyped}"
            ),
        )


def _stores_no_function(stage, place):
    """The words that say why `place` stores no function, which the refusal
    of a function representation there prints: a named line not marked
    `!node`, a line marked `!doc` among them, and a correspondence; None for
    every other place."""
    if place.kind == "statement":
        return "a line not marked `!node`, which has no Evaluation of its own"
    if (
        place.kind == "definition"
        and stored(stage, "definitions")[place.boxes[0]].kind == "correspondence"
    ):
        return "a correspondence, whose body is a set and not a function"
    return None


def _admitted_neighbour(place, row, by_address):
    """The place of the block of `place` that `row` admits, the Evaluation that
    closes the block or else the builder; None where there is none."""
    if place.block is None:
        return None
    for address in (f"{place.block}.{EVALUATE}", place.block):
        other = by_address.get(address)
        if other is not None and other is not place and other.admission_kind in row.admits:
            return other
    return None


def _check_typed_once(stage, resolved, spans):
    """Refuse a component typed twice at one box and object, by any two of the
    typings `resolved`, naming both entries."""
    held = {}
    for typing in resolved:
        for key in _typed_keys(stage, typing):
            first = held.setdefault((typing.component, key), typing)
            if first is typing:
                continue
            _, written = key
            if first.place.address != typing.place.address and "node" in (
                first.place.kind,
                typing.place.kind,
            ):
                node = first.place if first.place.kind == "node" else typing.place
                message = (
                    f"the {typing.component} component is typed twice, by "
                    f"`{typing_text(first.record)}` at {first.record.address} and by "
                    f"`{typing_text(typing.record)}` here, at `{first.place.address}` and at "
                    f"`{typing.place.address}`, which both type the representation of the "
                    f"function the node `{node.address}` computes, held by its Evaluation "
                    f"`{node.address}.{EVALUATE}`; a component is typed by one entry; remove one "
                    f"of the two"
                )
            else:
                # the places that share a key are an operator head's and its
                # occurrences' or an Evaluation's and its objects', so one of
                # the pair names a head; both may be stage-wide places, `E_y_z`
                # beside `E_y` on one merged box, so the block is read from the
                # place of the block that holds the key
                pair = (first.place, typing.place)
                head = next(place.head for place in pair if place.head is not None)
                block = _block_of_key(stage, pair, key)
                operator = f"the operator `{head}` of block {block!r}"
                where = (
                    f"at `{first.place.address}`"
                    if first.place.address == typing.place.address
                    else f"at `{first.place.address}` and at `{typing.place.address}`, which "
                    f"both reach "
                    + (f"the object `{written}` stored at {operator}" if written else operator)
                )
                message = (
                    f"the {typing.component} component is typed twice, by "
                    f"`{typing_text(first.record)}` at {first.record.address} and by "
                    f"`{typing_text(typing.record)}` here, {where}; a component is typed by "
                    f"one entry; remove one of the two"
                )
            _refuse(
                stage,
                typing.record,
                "component-typed-twice",
                message,
                spans=spans,
                related=(_entry_location(first.record, spans),),
                write=(
                    f"Remove one of the two entries, `{typing_text(first.record)}` or "
                    f"`{typing_text(typing.record)}`"
                ),
            )


def key_ancestry(stage):
    """Each place key with its containing lines and builder, nearest first.

    Merged operations retain every line they realize. Evaluation keys keep
    the stored object, so two objects at one Evaluation remain distinct.
    """
    table = construction_table(stage)
    rows = (*table.primitive_rows, *(row for _, group in table.sub_builder_rows for row in group))
    by_identity = {}
    for row in rows:
        by_identity.setdefault(row.identity, []).append(row)
    blocks = {}
    for place in inventory(stage):
        if place.kind == "definition":
            continue
        for key in place.keys:
            blocks.setdefault(key, place.block)
            if place.block is not None:
                blocks[key] = place.block
    for row in rows:
        blocks.setdefault((row.identity, None), row.builder)
    ancestry = {}
    for key, block in blocks.items():
        identity, _ = key
        own_rows = by_identity.get(identity, ())
        lines = []
        if isinstance(identity, Identity) and identity.kind not in ("block", "line"):
            if identity.statement is not None:
                lines.append(identity.address)
            for row in own_rows:
                lines.extend(row.statements)
                if row.node is not None:
                    lines.append(row.node)
        parents = [key, *((piece_identity(line), None) for line in lines)]
        if block is not None:
            parents.append((block, None))
        ancestry[key] = tuple(dict.fromkeys(parents))
    return ancestry


def _nested_handlers(stage, resolved):
    """The handler entries of `resolved` that stand inside the place of another
    handler, each paired with the nearest handler entry around it."""
    entries = [typing for typing in resolved if typing.component == "handler"]
    if len(entries) < 2:
        return ()
    ancestry = key_ancestry(stage)
    by_key = {key: typing for typing in entries for key in typing.place.keys}
    pairs = {}
    for inner in entries:
        for key in inner.place.keys:
            around = (by_key.get(parent) for parent in ancestry.get(key, (key,))[1:])
            outer = next((held for held in around if held is not None and held is not inner), None)
            if outer is not None:
                pairs.setdefault(inner.record.identity, (inner, outer))
    return tuple(pairs.values())


# The folder of the package, so that a warning stands at the line of the call
# outside the package whichever call binds the entries.
_PACKAGE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "")


def warn_of_nested_handlers(stage, resolved, spans):
    """Warn of each handler entry of `resolved`, the typings of `stage`, that
    stands inside the place of another handler. A handler computes everything
    inside its place, so the handler of the outer place computes that part;
    the inner entry is bound and stays as written. The warning, a
    `UserWarning`, names the positions of the two entries and stands at the
    line of the call outside the package. The constructions of a stage call
    this once (`make_sem_ontology`, `methodize`), with the span table `spans`
    of the parse; a read of the stage warns of nothing."""
    for inner, outer in _nested_handlers(stage, resolved):
        warnings.warn(
            f"the handler entry at `{inner.place.address}` stands inside "
            f"`{outer.place.address}`, which names a handler; the handler at "
            f"`{outer.place.address}` computes everything inside its task, and the entry at "
            f"`{inner.place.address}` is kept as written"
            f"\n  {_entry_location(inner.record, spans, 'inner entry')}"
            f"\n  {_entry_location(outer.record, spans, 'outer entry')}"
            f"\n  write: Remove one of the two entries, `{typing_text(inner.record)}` or "
            f"`{typing_text(outer.record)}`, to end the warning",
            UserWarning,
            skip_file_prefixes=(_PACKAGE,),
        )


def warn_of_former_names(stage, resolved, spans):
    """Warn of each method entry of `resolved`, the typings of `stage`, whose
    word is a former name of a method (`method_rows.FORMER_NAMES`). The entry
    is bound as the row of the revised name and stays as written. The
    warning, a `FutureWarning` in the sentence of `binding_verbs.former_name`,
    names the revised name, the position of the entry and the entry to write,
    and stands at the line of the call outside the package. The constructions
    of a stage call this once (`make_sem_ontology`, `methodize`), with the
    span table `spans` of the parse; a read of the stage warns of nothing."""
    # binding_verbs imports this module
    from bellman.stage.binding_verbs import former_name

    for typing in resolved:
        if typing.component != "method":
            continue
        written = typing.value.name
        revised = FORMER_NAMES.get(written.replace("_", "-"))
        if revised is None:
            continue
        revised = revised.replace("-", "_")
        entry = typing_text(typing.record)
        warnings.warn(
            f"stage {stage.name!r}, task {typing.place.address!r}: "
            + former_name(f"the method `!{written}`", f"`!{revised}`")
            + f"\n  {_entry_location(typing.record, spans, 'entry')}"
            + f"\n  write: `{entry.replace(f'!{written}', f'!{revised}', 1)}`",
            FutureWarning,
            skip_file_prefixes=(_PACKAGE,),
        )


# the classifiers that the role words `!vlu` and `!aux` write
_VALUE_WORD, _AUXILIARY_WORD = T.Role(T.Value(0)), T.Role(T.Auxiliary())


def constants_typed_as_values(stage):
    """The names of the constants that the headers of `stage` type `!vlu`, in
    the order of first listing. A name that another listing types `!vlu`
    without `!cnst` is a value function and is left out."""
    sorts = tuple(header_wire_sorts(stage).values())
    functions = {s.identity.field for s in sorts if s.role == VALUE and not s.constant}
    return dict.fromkeys(
        s.identity.field
        for s in sorts
        if s.role == VALUE and s.constant and s.identity.field not in functions
    )


def _typed_parts(subject, classifiers=()):
    """The parts of `subject` that a typing follows, each with the classifiers
    of that typing: the whole of it, with `classifiers`, then each tuple and
    each single name typed inside its parentheses."""
    if classifiers:
        yield subject, classifiers
    for each in subject.coordinates:
        if isinstance(each, T.Group):
            yield from _typed_parts(each.inner, each.classifiers)
        elif each.classifiers:
            yield T.Subject((each,)), each.classifiers


def _typings_of_names(term):
    """The typings of names that `term` writes, in textual order, each its
    address, the names it types as a subject and its classifiers: those of the
    declarations at file level and those of the listings of the block headers.
    A tuple in a header has the address of its side."""
    for address, item in item_addresses(term):
        if isinstance(item, T.Declare) and isinstance(item.declaration, T.Declaration):
            held = item.declaration
            if isinstance(held.subject, T.Subject):
                for names, classifiers in _typed_parts(held.subject, held.classifiers):
                    yield address, names, classifiers
        for entry in item.tag.entries if isinstance(item, T.Block) else ():
            if not (isinstance(entry, T.Typer) and isinstance(entry.typing, T.Signature)):
                continue
            for side, subject in (("in", entry.typing.source), ("out", entry.typing.target)):
                for names, classifiers in _typed_parts(subject):
                    place = f"{address}.{side}"
                    if len(names.coordinates) == 1:
                        place += f".{_subject_text(names)}"
                    yield place, names, classifiers


def typings_of_constants_as_values(term):
    """The names that `term` types `!vlu` and `!cnst`, in one typing or in two,
    each with the first typing that writes `!vlu`: its address, the names it
    types as a subject, and its classifiers."""
    found, constants = {}, set()
    for address, subject, classifiers in _typings_of_names(term):
        for stem in _stems(subject):
            if _VALUE_WORD in classifiers:
                found.setdefault(stem, (address, subject, classifiers))
            if T.Constancy() in classifiers:
                constants.add(stem)
    return {name: typing for name, typing in found.items() if name in constants}


def warn_of_constants_typed_as_values(stage, term, spans, *, warned=()):
    """Warn of each constant of `stage` that `term` types `!vlu` and `!cnst`,
    except the names in `warned`. The variable is elaborated as a value and
    stays as written. The warning, a `FutureWarning`, says which variables
    `!vlu` and `!aux` type, gives the position of the first listing that writes
    `!vlu` for the variable and the same listing with `!aux`, and stands at the
    line of the call outside the package. Where the listing is a tuple that
    also types a value function, the warning says to type the constant outside
    the tuple. The constructions of a stage call this (`checked_stage`,
    `methodize`, `elaborate_stage`), with a parsed `term` and its span table
    `spans`, and warn of each constant once; a read of the stage warns of
    nothing."""
    constants = constants_typed_as_values(stage)
    if not constants:
        return
    listings = typings_of_constants_as_values(term)
    for name in constants:
        if name in warned or name not in listings:
            continue
        address, subject, classifiers = listings[name]
        typing = _typing_text(_AUXILIARY_WORD if c == _VALUE_WORD else c for c in classifiers)
        write = (
            f"`{_subject_text(subject)} : {typing}`"
            if constants.keys() >= set(_stems(subject))
            else f"Type {name} outside the tuple `{_subject_text(subject)}`, with `!aux` in "
            f"place of `!vlu`"
        )
        warnings.warn(
            f"stage {stage.name!r}, variable {name!r}: the file types the variable `!vlu` and "
            f"`!cnst`; `!vlu` types a value function, and a variable sent backward that is no "
            f"value function takes `!aux` in each listing that types it"
            f"\n  {location('first listing', address=address, span=span_at(address, spans))}"
            f"\n  write: {write}",
            FutureWarning,
            skip_file_prefixes=(_PACKAGE,),
        )


def _typed_keys(stage, typing):
    """The keys a typing is checked under: its node's Evaluation's key for a
    function representation at a `!node` line, its place's keys otherwise."""
    # a function representation typed at a `!node` line concerns the function
    # the node computes, which its Evaluation holds
    place = typing.place
    if (
        place.kind == "node"
        and typing.component == "method"
        and bound_family(stage, typing.value.name) is not None
    ):
        return ((Identity("Evaluation", address=place.address), None),)
    return place.keys


def _block_of_key(stage, pair, key):
    """The block that holds the box of `key`, read from the places of `pair`
    and then of the inventory."""
    # one exists, since every key of a stage-wide place is a key of an
    # occurrence in a block
    return next(
        place.block
        for place in (*pair, *inventory(stage))
        if place.block is not None and key in place.keys
    )


def _refuse_no_place(stage, record, by_address, spans):
    """The refusal of an entry whose path names no place, naming what the
    first segment is and the places that stand under it."""
    address = record.identity.address
    first = address.split("[", 1)[0].split(".", 1)[0]
    blocks = [box.name for box in blocks_in_file_order(stage)]
    written = typing_text(record)
    if first in blocks:
        rest = address[len(first) + 1 :].split("[", 1)[0].split(".", 1)[0]
        if rest in blocks:
            reason = (
                f"the entry `{written}`, written inside the block {first!r}, names the block "
                f"{rest!r}; a subject inside a block names a line, an operator or the "
                f"Evaluation of that block, and an entry for another block is written at file "
                f"level or inside that block"
            )
        else:
            under = [place for place in by_address if place.startswith(first + ".")]
            reason = (
                f"the entry `{written}` names `{address}`, which is no task of the block "
                f"{first!r}; the tasks of the block are {', '.join(under) or 'none'}"
            )
    else:
        heads = [
            place for place in by_address if place.split("[", 1)[0] == place and "." not in place
        ]
        available = ", ".join(name for name in heads if name not in blocks) or "none"
        reason = (
            f"the entry `{written}` names `{address}`, and {first!r} is no block, no definition "
            f"and no operator of the stage; the blocks are {', '.join(blocks)}, and the "
            f"operators and definitions {available}"
        )
    _refuse(stage, record, "name-in-scope", reason, spans=spans)


def _refuse(stage, record, rule, message, *, spans, related=(), write=None):
    """Raise the refusal of a typing record under `rule`, at the range and term
    address of its entry where `spans` holds them."""
    file, line, column, end_line, end_column, address = _entry_position(record, spans)
    raise ConstructionError(
        message,
        stage=stage.name,
        file=file,
        line=line,
        column=column,
        end_line=end_line,
        end_column=end_column,
        address=address,
        rule=rule,
        related=related,
        write=write,
    )


def _entry_location(record, spans, role="original declaration"):
    """The `Location` of a typing record's entry under `role`: `original
    declaration` for the first of the two entries a refusal names, `inner
    entry` and `outer entry` for the two entries a warning names."""
    file, line, column, end_line, end_column, address = _entry_position(record, spans)
    return Location(role, file, line, column, end_line, end_column, address)


def _entry_position(record, spans):
    """The position of a typing record's entry, its end and its term address,
    the last two read from the span of `spans` at that position, if any."""
    file, line, column = entry_position(record.address)
    for key, span in (spans or {}).items():
        if f"{file_position(span)}:{span.column}" == record.address:
            return file, line, column, span.end_line, span.end_column, key
    return file, line, column, None, None, record.address


# --- the components read off the typing entries ---


def components_by_place(stage):
    """The components typed at each place, by the place's address in the
    order of the inventory, as a read-only mapping from address to
    `Components`; a place with no entry has no row. Where the method is a
    function representation, the record holds the data it reads,
    `representations.selected_source`; and at the Evaluation of a builder
    whose method is `!explicit`, where no method is typed, the closed form
    generated from that entry stands, with the entry's address as its
    provenance and beside a grid or a handler typed there, so that removing
    `!explicit`, or typing a
    representation there, removes it. The source is selected at the place
    the typing entries at the address resolve to (`places_by_address`).
    Kept for the version."""

    def compute():
        held = {}
        for typing in typings(stage):
            held.setdefault(typing.place.address, {})[typing.component] = typing.value
            if typing.settings:
                held[typing.place.address]["handler_settings"] = typing.settings
        for address, entry in _generated_closed_forms(stage, held).items():
            held.setdefault(address, {}).update(
                method=T.Word(CLOSED_FORM_WORD), generated_from=entry
            )
        by_address = places_by_address(stage)
        order = {place.address: n for n, place in enumerate(inventory(stage))}
        made = {}
        for address in sorted(held, key=lambda a: order.get(a, len(order))):
            components = Components(**held[address])
            source = (
                selected_source(stage, by_address[address], components)
                if address in by_address
                else None
            )
            made[address] = (
                dataclasses.replace(components, source=source)
                if source is not None
                else components
            )
        return MappingProxyType(made)

    return kept_answer(stage, "components", compute)


def places_by_address(stage):
    """Each place of the inventory of `stage` by its address, in the order of
    the inventory, as a read-only mapping: the place a typing entry written
    at that address resolves to. Two places share an address where
    `evaluate` occurs in a line: `<node>.evaluate` names the occurrences in
    a `!node` line and the node's Evaluation, and `<block>.evaluate` the
    occurrences in the block and the Evaluation that closes the builder.
    The Evaluation, which the inventory lists after those occurrences,
    stands for the address, since a representation typed there concerns the
    function the Evaluation holds. The resolution of the typing entries
    (`typings`),
    the selection of the source and the checks of the representations read
    this one map."""
    return MappingProxyType({place.address: place for place in inventory(stage)})


def _generated_closed_forms(stage, held):
    """The closed forms generated at the Evaluation of each `!explicit` builder
    where no method is typed, as entry addresses by Evaluation address."""
    generated = {}
    for typing in typings(stage):
        if typing.component != "method" or typing.place.kind != "builder":
            continue
        if typing.value.name != EXPLICIT:
            continue
        block = typing.place.address
        evaluations = [
            place
            for place in inventory(stage)
            if place.block == block and evaluation_of_builder(place)
        ]
        if not evaluations or any(
            "method" in held.get(place.address, {}) for place in evaluations
        ):
            continue
        whole = f"{block}.{EVALUATE}"
        if any(place.address == whole for place in evaluations):
            generated[whole] = f"{block}.method"
    return generated


# the method word of the closed form as a stage file writes it,
# `!closed_form`, which the closed form generated at an `!explicit` builder's
# Evaluation carries: the family's word `representations.CLOSED_FORM` with
# its hyphen written as an underscore
CLOSED_FORM_WORD = CLOSED_FORM.replace("-", "_")


def is_methodized(stage):
    """Whether the version is methodized: an operator's signature carries a
    method component. A grid or a
    handler typed alone leaves the version symbolic, since neither names a
    method. The stage sheet and the version word (`inventory.py`) and the
    collection label of Model Explorer read this one answer."""
    return any(held.method is not None for held in components_by_place(stage).values())


def components_of_box(stage, box_name):
    """The places realized by the box named `box_name`, the name of a builder
    or the identity of a row, with the components typed at each, as
    `(Place, Components)` pairs; the whole of an Evaluation and each object
    typed at it among them."""
    by_place = components_by_place(stage)
    return tuple(
        (place, by_place[place.address])
        for place in inventory(stage)
        if place.address in by_place and any(box == box_name for box, _ in place.keys)
    )


def admitted_methods(stage, address):
    """The method words of the catalogue, in its order, that a typing entry
    may name at the task `address`, each spelled as a `.bl` entry writes
    it, `!gauss_hermite` for the catalogue's `gauss-hermite`: each method
    whose row admits the kind of the task, save a function representation
    at a line not marked `!node` or at a correspondence; none at the
    derivative operator. A name that is no task is refused with the tasks
    the stage has. The Methods tab of Bellman Workbench offers these words at
    a task."""
    place = next((held for held in inventory(stage) if held.address == address), None)
    if place is None:
        raise TargetError(
            target=address,
            stage=stage.name,
            rule=TARGET_NOT_FOUND,
            candidates=tuple(held.address for held in inventory(stage)),
            message=f"stage {stage.name!r}: {address!r} is no task of the stage; "
            f"stage.tasks() lists them",
        )
    if place.head == DERIVATIVE:
        return ()
    unstored = _stores_no_function(stage, place) is not None
    return tuple(
        f"!{tag.replace('-', '_')}"
        for tag, row in METHOD_TYPES.items()
        if place.admission_kind in row.admits
        and not (unstored and bound_family(stage, tag) is not None)
    )
