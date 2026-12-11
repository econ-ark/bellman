"""The construction of a stage from its tree and the reading of an addition.

A stage is elaborated from one tree, the stage file's own or its union with
its additions, and every item of the tree carries the file it was written in.
In a block whose method component holds a solution method and to which an
addition appends lines that are not derivative lines, the appended lines are
the method's rows, and each line of the stage file that they replace stays in
the block marked `!doc`: a documentation line, recorded in the definitions
table and read by no operation. A derivative line of either file is a row.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from bellman.fold.wire_terms import stated_derivative
from bellman.native.records import refuse_at_entry
from bellman.refusals import ConstructionError
from bellman.stage.construction import stage_fields
from bellman.stage.explicit import check_addition, check_explicit, formula_only, method_entry
from bellman.stage.method_table import is_solution_method
from bellman.stage.representations import bound_families
from bellman.stage.sources import LAYERS
from bellman.syntax import terms as T
from bellman.syntax.lower import item_addresses
from bellman.syntax.vocabulary import DOC

__all__ = (
    "addition_records",
    "construct",
    "holds_additions",
    "layers_held",
    "load_additions",
    "loaded_methods_source",
    "methods_bound",
    "methods_location",
    "methods_source",
    "names_additions",
    "read_addition",
    "source_texts",
    "supplies_addition",
)


# --- the construction ---


def construct(cls, term, spans):
    """The fields of the stage of `term`, of the class `cls`. `spans` is the
    span table of the tree, whose files tell an appended line from one of
    the stage file, or None for a decoded term, which holds no appended line.

    In a top-level block whose method component holds a solution method and
    to which an addition appends rows, the rows stand in the block and each
    row of the stage file stays as a line marked `!doc` (`_methodized_tree`).
    The bindings keep the record of each representation family the typing
    entries name, as it stands now (`representations.bound_families`). A
    builder whose method is `!explicit` is checked for the lines an addition
    appends to the block of its id (`explicit.check_addition`) on the stage
    file's tree without those lines, built for that check alone and kept
    nowhere; its lines are then checked as an explicit solution, each
    refusal at the position of the line at fault (`explicit.check_explicit`).
    A builder whose method is `!egm` or `!time_iteration` and whose rows are
    a complete formula-only block is refused under `explicit-solution`,
    naming `!explicit`."""
    files = _files(term, spans)
    rows = _appended_rows(term, files)
    if rows and _explicit_blocks(term):
        declared = stage_fields(*_declared_tree(term, spans, files, rows))
        for block, word in _builder_methods(declared["definitions"]).items():
            if word == "explicit":
                check_addition(cls(**declared), block, _rows_of(term, files, block, rows))
    tree = _methodized_tree(term, spans, files, rows)
    fields = stage_fields(*tree, replaced=rows)
    fields["bindings"] = dataclasses.replace(
        fields["bindings"], families=bound_families(fields["definitions"])
    )
    methods = _builder_methods(fields["definitions"])
    if not methods:
        return fields
    stage = cls(**fields)
    if not rows:
        for block, word in methods.items():
            if word == "explicit":
                check_addition(stage, block, ())
    _check_solutions(stage, methods, tree[1])
    return fields


# the solution methods whose lines iterate on a value input, under which a
# block of explicit formulas alone is the block of `!explicit`
_ITERATIVE = ("egm", "time-iteration")


def _builder_methods(definitions):
    """The builders whose method component is `!explicit`, `!egm` or
    `!time_iteration`, each with the word written there, in table order."""
    return {
        str(record.identity.address): record.equations[0].name
        for record in definitions.values()
        if record.kind == "typing"
        and record.identity.field == "method"
        and isinstance(record.equations[0], T.Word)
        and record.equations[0].name.replace("_", "-") in ("explicit", *_ITERATIVE)
        and "." not in str(record.identity.address)
    }


def _check_solutions(reading, methods, spans):
    """The checks of the builders `methods` names on `reading`, whose span
    table is `spans`."""
    for block, word in methods.items():
        if word == "explicit":
            check_explicit(reading, block, spans)
        elif formula_only(reading, block):
            _refuse_formula_only(reading, block, word)


def _rows_of(term, files, block, rows):
    """The rows an addition appends to the top-level block `block` of the
    tree, in their order; empty where the block is not among `rows`."""
    if block not in rows:
        return ()
    held = next(
        item for address, item in item_addresses(term)
        if address == block and isinstance(item, T.Block)
    )
    return tuple(line for line in held.body if _is_row(line) and _appended(line, files))


def _refuse_formula_only(stage, block, word):
    """The refusal of a builder under `!egm` or `!time_iteration` whose rows
    define every output explicitly and read no value input."""
    refuse_at_entry(
        stage,
        block,
        method_entry(stage, block),
        "explicit-solution",
        f"the block of the builder under !{word} defines every output by an explicit "
        f"expression of its states and parameters and reads no value input, so it states an "
        f"explicit solution, on which !{word} has nothing to iterate; type !explicit on the "
        f"builder for such a block, or write the lines !{word} solves, which read the "
        "continuation value or its derivative",
        write=f"Type `{block}.method : !explicit` in place of `{block}.method : !{word}`",
        kind="builder",
    )


def _files(term, spans):
    """The file each item of the tree was written in, by the item, and under
    the key `None` the stage file's, the file of the `@stage` line."""
    if spans is None:
        return {}
    files = {}
    for address, item in item_addresses(term):
        span = spans.get(address)
        if span is not None:
            files[id(item)] = span.file
            if isinstance(item, T.Metadata) and item.key == "stage":
                files[None] = span.file
    return files


def _appended(line, files):
    """Whether a line of a block's body was written in a file other than the
    stage file's."""
    return bool(files) and files.get(id(line), files.get(None)) != files.get(None)


def _is_row(line):
    """Whether a line of a body may be a solution method's row: a statement
    that is no derivative line."""
    return isinstance(line, T.Statement) and stated_derivative(line.core) is None


def _appended_rows(term, files):
    """The top-level blocks whose method component holds a solution method
    and to which an addition appends a row, each with the method's word."""
    rows = {}
    for address, item in item_addresses(term):
        if not isinstance(item, T.Block) or "." in address:
            continue
        word = _solution_word(item, address)
        if word is not None and any(
            _is_row(line) and _appended(line, files) for line in item.body
        ):
            rows[address] = word
    return rows


def _solution_word(block, address):
    """The word of the block's own method component where it names a
    solution method, in the entry `<id>.method : !word` or `method : !word`."""
    for entry in block.tag.entries:
        if not isinstance(entry, T.Typer) or not isinstance(entry.typing, T.Declaration):
            continue
        subject = entry.typing.subject
        if not isinstance(subject, T.Path) or any(s.selectors for s in subject.segments):
            continue
        if tuple(s.name for s in subject.segments) not in (("method",), (address, "method")):
            continue
        classifier = entry.typing.classifiers[0]
        if isinstance(classifier, T.Method) and is_solution_method(classifier.m.name):
            return classifier.m.name
    return None


def _explicit_blocks(term):
    """The top-level blocks of the tree whose method component is
    `!explicit`."""
    return tuple(
        address
        for address, item in item_addresses(term)
        if isinstance(item, T.Block)
        and "." not in address
        and _solution_word(item, address) == "explicit"
    )


def _declared_tree(term, spans, files, rows):
    """The tree and its span table with the appended rows of each block of
    `rows` removed: the stage file's own lines of those blocks."""
    return _rebuilt(term, spans, lambda address, line: None if (
        address in rows and _is_row(line) and _appended(line, files)
    ) else line)


def _methodized_tree(term, spans, files, rows):
    """The tree and its span table with each row of the stage file in a block
    of `rows` marked `!doc`, so that the appended rows are the block's rows
    and the replaced lines document it; the tree as it is where `rows` is
    empty."""
    if not rows:
        return term, spans
    return _rebuilt(term, spans, lambda address, line: _documented(line) if (
        address in rows and _is_row(line) and not _appended(line, files)
    ) else line)


def _documented(line):
    """The statement `line` with the tag `!doc` in its annotation."""
    entries = tuple(line.annot.entries) if line.annot is not None else ()
    if any(isinstance(entry, T.Tag) and entry.tag == f"!{DOC}" for entry in entries):
        return line
    return dataclasses.replace(line, annot=T.Annotation(entries=(*entries, T.Tag(f"!{DOC}"))))


def _rebuilt(term, spans, line_of):
    """The tree with each statement of a top-level block replaced by what
    `line_of` answers for it, the statement itself, another statement or
    None to remove it, and its span table at the kept items' addresses."""
    # each item's span is found again by the item itself, since the position
    # of an unnamed line in its block changes with the lines before it
    by_item = {id(item): spans.get(address) for address, item in item_addresses(term)}
    addresses = {id(item): address for address, item in item_addresses(term)}
    items = []
    for item in term.items:
        if isinstance(item, T.Block):
            address = addresses[id(item)]
            body = []
            for line in item.body:
                held = line_of(address, line) if isinstance(line, T.Statement) else line
                if held is None:
                    continue
                by_item.setdefault(id(held), by_item.get(id(line)))
                body.append(held)
            rebuilt_block = dataclasses.replace(item, body=tuple(body))
            by_item[id(rebuilt_block)] = by_item.get(id(item))
            item = rebuilt_block
        items.append(item)
    rebuilt = dataclasses.replace(term, items=tuple(items))
    table = {}
    for address, item in item_addresses(rebuilt):
        span = by_item.get(id(item))
        if span is not None:
            table[address] = span
    was_item = set(addresses.values())
    for key, span in spans.items():
        if key not in was_item:
            table.setdefault(key, span)
    return rebuilt, MappingProxyType(table)


# --- the additions a methods source names ---


def read_addition(source):
    """One addition as `(text, origin)`: the path of a `.bl` file, whose text
    is read and whose origin is the path as written, or a mapping `{"text":
    …, "origin": …}` holding the text of an addition, as a source record
    carries it. A path that names no `.bl` file, or a file that cannot be
    read as UTF-8 text, is refused under `readable-form`, and any other
    source with a TypeError. The one reader of an addition: the verbs, the
    stage loader, the trellis file and the recipe read through it."""
    if isinstance(source, (str, Path)):
        if Path(source).suffix != ".bl":
            raise ConstructionError(
                f"the addition {source} is no `.bl` file; an addition is a `.bl` file of typing "
                f"entries and lines, read by its path or as a mapping holding its text and its "
                f"origin",
                file=str(source),
                rule="readable-form",
            )
        try:
            return Path(source).read_text(encoding="utf-8"), str(source)
        except OSError as error:
            raise ConstructionError(
                f"the addition {source} cannot be read: {error.strerror}; an addition is read by "
                f"its path, or as a mapping holding its text and its origin",
                file=str(source),
                rule="readable-form",
            ) from None
        except UnicodeDecodeError:
            raise ConstructionError(
                f"the addition {source} is not UTF-8 text; an addition is a `.bl` file saved as "
                f"UTF-8 text",
                file=str(source),
                rule="readable-form",
            ) from None
    if _holds_text(source):
        return source["text"], source["origin"]
    raise TypeError(
        "an addition is the path of a `.bl` file or a mapping {text, origin} holding its text; "
        f"got {type(source).__name__}"
    )


def _holds_text(source):
    """Whether a source is a mapping `{text, origin}` holding the text of an
    addition and its origin, both strings."""
    return (
        isinstance(source, Mapping)
        and set(source) == {"text", "origin"}
        and all(isinstance(source[key], str) for key in ("text", "origin"))
    )


def names_additions(source):
    """Whether a source has the form of a methods source: a list or a tuple
    of additions, the empty one included; the path of a `.bl` file; or a
    mapping `{text, origin}` holding the text of one addition. `bind` reads
    the methods of a stage from a source of this form and from no other."""
    if isinstance(source, (list, tuple)):
        return True
    if isinstance(source, (str, Path)):
        return Path(source).suffix == ".bl"
    return _holds_text(source)


def load_additions(source):
    """The additions a methods source names, each as `(text, origin)`, in
    order: none for an empty source (None, an empty mapping or an empty
    sequence), one for a path or a `{text, origin}` mapping
    (`read_addition`), and each of a list or tuple of them, the form a
    source record holds under `methods`."""
    if source is None or (isinstance(source, (Mapping, list, tuple)) and not source):
        return ()
    if isinstance(source, (list, tuple)):
        return tuple(read_addition(held) for held in source)
    return (read_addition(source),)


def methods_source(source):
    """The mapping a methods source is described and digested by
    (`provenance.source_description`): the empty mapping where the source
    names no addition, so that a stage elaborated from its file alone
    describes its methods as every empty source is described, and
    otherwise `{"additions": [{"path": origin, "text": text}, ...]}`, the
    additions the source names with their texts, so that two sources naming
    the same files with the same texts have one digest."""
    return loaded_methods_source(load_additions(source))


def loaded_methods_source(read):
    """The mapping `methods_source` answers for a source whose additions are
    `read`, the `(text, origin)` pairs `load_additions` loaded."""
    if not read:
        return {}
    return {"additions": [{"path": origin, "text": text} for text, origin in read]}


def methods_location(read):
    """Where a methods source stands, for its description: the path of the
    one addition `read` holds, the origins of several joined by commas under
    `origin`, and None where it holds none, which the description names
    `in-memory`."""
    if not read:
        return None
    if len(read) == 1:
        return {"path": read[0][1]}
    return {"origin": ", ".join(origin for _, origin in read)}


def addition_records(read):
    """The record of each addition of `read`, `(text, origin)` pairs, as the
    provenance of a version holds them under `additions`: its path, the
    SHA-256 digest of its text and the text, from which the union of the
    files is made again."""
    return tuple(
        {"path": origin, "sha256": sha256(text.encode("utf-8")).hexdigest(), "text": text}
        for text, origin in read
    )


def supplies_addition(source):
    """Whether a methods source names at least one addition, so that the
    constructor of `MakeStage` applies the operator `methodize` to it; an
    empty source binds nothing."""
    return bool(load_additions(source))


def holds_additions(stage):
    """Whether additions have been read into the stage, with its text at its
    construction or by `methodize`, which its provenance records under
    `additions`."""
    return bool(stage.provenance.get("additions"))


def methods_bound(stage):
    """Whether the methods of the stage are bound: its provenance has the
    key `additions`. `methodize` writes the key for every source, the empty
    one included, and the construction writes it where a record's text is
    read with its additions. A stage may hold the key and carry no method
    component, where its methods file types none (`places.is_methodized`)."""
    return "additions" in stage.provenance


def layers_held(stage):
    """The layers `stage` holds, among `sources.LAYERS` and in their order:
    the parameters where a calibration is bound, the empty one included; the
    methods where they are bound (`methods_bound`); the settings where
    settings are bound. `bind` adds the first layer not held, and `supply`
    requires all three."""
    held = (
        stage.bindings.calibration is not None,
        methods_bound(stage),
        stage.bindings.settings is not None,
    )
    return tuple(layer for layer, present in zip(LAYERS, held) if present)


def source_texts(stage):
    """The stage file's text with its origin and each addition's text with
    its origin, as the provenance records them, from which the parsed union
    of the files is made again."""
    text = stage.provenance.get("text")
    origin = stage.provenance.get("path") or stage.provenance.get("origin")
    additions = tuple(
        (held["text"], held["path"]) for held in stage.provenance.get("additions", ())
    )
    return text, origin, additions
