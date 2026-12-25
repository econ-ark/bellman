"""The records a query answers with that print their own lines: the fields,
the diagnostics and the methods of a stage, and the listings, signatures,
obligations and tables of rows the stage and its pieces answer.

A mapping writes its content one entry to a line, the label in a left column
and the content in a right one; a listing and a table write their columns, a
signature the word and the typed wire of each entry. That is the form the
content takes outside a sheet; the stage sheet, written in
`stage/inventory.py`, sets the stage's fields and bindings inside one.
"""

from __future__ import annotations

import dataclasses
import os
import warnings
from collections import namedtuple
from collections.abc import Mapping
from types import MappingProxyType

from bellman.display import sheets
from bellman.native.records import Refusal, handler_settings_text, handler_text
from bellman.refusals import ConstructionError, Diagnostic
from bellman.syntax import layout
from bellman.syntax import terms as T
from bellman.syntax.source import to_source, typing_text
from bellman.syntax.vocabulary import PERCH_MARK, ROLE_IN_LISTING, VALUE_ROLES, WRITTEN_MARK
from bellman.typing import typed_expressions as S
from bellman.typing.typed_expressions import format_expression

# --- the read-only mappings that print their own lines ---


class _PrintedMapping(Mapping):
    """A read-only mapping that prints its own lines, which each record of this
    module that is a mapping writes (`_lines`). Its keys keep the order they
    were given in. Its representation is its lines, so that a reader who writes
    the bare expression sees the answer rather than a constructor call. A
    record with no entry prints the word `none`, as `Rows` and `Listing` do."""

    def __init__(self, entries):
        self._entries = dict(entries)

    def __getitem__(self, key):
        return self._entries[key]

    def __iter__(self):
        return iter(self._entries)

    def __len__(self):
        return len(self._entries)

    def _lines(self):
        raise NotImplementedError

    def __str__(self):
        return "\n".join(self._lines()) if self._entries else "none"

    __repr__ = __str__


class Variables(_PrintedMapping):
    """A read-only mapping from field identities to sorts, printed with each
    field's perch, role and declared set. A shock belongs to no perch:
    `edges` maps it to the pair of perches of the transition that draws it.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §5."""

    def __init__(self, entries, edges=()):
        super().__init__(entries)
        self._edges = dict(edges)

    # the edge that draws each shock, as the pair of perch words of the block
    # that draws it; the stage sheet writes its own sentences from these pairs
    edges = property(lambda self: dict(self._edges))

    def _lines(self):
        entries = []
        for identity, sort in self._entries.items():
            role = ROLE_IN_LISTING.get(sort.role, sort.role) or "no role"
            said = [self._at(identity, sort), role]
            if sort.constant:
                said.append("constant")
            if sort.domain is not None:
                said.append(f"in {to_source(sort.domain)}")
            entries.append((identity, "  ".join(said)))
        return _two_columns(entries)

    def _at(self, identity, sort):
        """The second column of one line: the perch mark and the word of the
        perch for a field, and the edge for a shock."""
        edge = self._edges.get(identity)
        if edge is not None:
            return "→".join(PERCH_MARK[perch] for perch in edge)
        if sort.perch in PERCH_MARK:
            return f"{PERCH_MARK[sort.perch]} {sort.perch}"
        return sort.perch or "no perch"


def _two_columns(entries):
    """Label and content in two columns with no wrapping, each label in a
    column as wide as the widest and three spaces after it."""
    width = max(len(str(label)) for label, _ in entries) + 3
    return [f"{label!s:<{width}}{text}".rstrip() for label, text in entries]


class Diagnostics(_PrintedMapping):
    """The nine diagnostics of a stage's construction, `stage.diagnostics()`,
    displayed one per line: whether its inputs and outputs are complete, the
    missing builders, the exposed inputs, the unused outputs, the forward
    maps, the builder choices, the external calls, the value inputs a
    backward header lists and no line of its block reads, each as the block
    and the diagnostic's sentence, and whether it is ready for
    interpretation. A sequence displays its members, and an empty one `none`.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §5."""

    def _lines(self):
        def item_text(item):
            if isinstance(item, Diagnostic):
                return f"{item.address}: {item.message}"
            return str(item)

        def text(value):
            if isinstance(value, (tuple, list)):
                return ", ".join(item_text(item) for item in value) if value else "none"
            return str(value)

        return _two_columns([(key, text(value)) for key, value in self._entries.items()])


class Methods(_PrintedMapping):
    """The read-only mapping from places to the components typed at them,
    empty where no signature carries a component. Each printed entry names
    the place and its components, the method word with its arguments, the
    grid and the handler; a piece answers only the places within it.

    See `docs/Bellman-Sym/API/stage/07-methods.md` §2."""

    def _lines(self):
        width = max(len(str(place)) for place in self._entries) + 3
        return [f"{place!s:<{width}}{held}" for place, held in self._entries.items()]


# --- the tables, the listings and the conditions ---


# The folder of the package, so that a warning stands at the line of the read
# outside the package.
_PACKAGE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "")


class RowUnderFormerKeys(Mapping):
    """A read-only row that also answers the former name of a key. `former`
    maps each former key to the key that holds its cell; a read by a former
    key warns, at the line of the read outside the package, that the key is
    a former name. The row lists and prints its present keys alone."""

    def __init__(self, cells, former):
        self._cells = MappingProxyType(dict(cells))
        self._former = MappingProxyType(dict(former))

    def __getitem__(self, key):
        present = self._former.get(key)
        if present is not None:
            # binding_verbs reads this module through the stage
            from bellman.stage.binding_verbs import former_name

            warnings.warn(
                former_name(f"the key {key!r} of this row", repr(present)),
                FutureWarning,
                skip_file_prefixes=(_PACKAGE,),
            )
            key = present
        return self._cells[key]

    def __iter__(self):
        return iter(self._cells)

    def __len__(self):
        return len(self._cells)

    def __repr__(self):
        return repr(dict(self._cells))


class Rows(tuple):
    """A tuple of read-only rows displayed as a table, with retained terms
    written as source. `heads` may supply a displayed heading different from
    the key: a parameter's `domain` key prints under `set`. `joined` names
    each key that has no column of its own, with the key whose column prints
    it and the sign written between the two cells: a derived parameter's
    `definition` prints under `set`, after the set and ` := `, and alone
    where the row holds no set.

    See `docs/Bellman-Sym/API/stage/06-par-and-settings.md` §§1-2."""

    def __new__(cls, rows, heads=None, joined=None):
        made = super().__new__(cls, rows)
        made._heads = dict(heads or {})
        made._joined = dict(joined or {})
        return made

    def _printed(self, row, key):
        """The cell `row` prints under `key`: its own cell, then the cell of
        each key joined to that column, after the sign where both hold text;
        a row without a joined key prints nothing for it."""
        text = _cell(row[key])
        for other, (column, sign) in self._joined.items():
            joined = _cell(row.get(other)) if column == key else ""
            if joined:
                text = f"{text}{sign}{joined}" if text else joined
        return text

    def __str__(self):
        if not self:
            return "none"
        keys = [key for key in self[0] if key not in self._joined]
        heads = [self._heads.get(key, key) for key in keys]
        cells = [[self._printed(row, key) for key in keys] for row in self]
        widths = [
            max([len(head)] + [len(row[index]) for row in cells])
            for index, head in enumerate(heads)
        ]
        lines = [heads] + cells
        return "\n".join(
            "  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)).rstrip()
            for row in lines
        )

    __repr__ = __str__


class HandlerSettings(Mapping):
    """The settings a handler's entry names, as a read-only mapping from the
    program's own name for each argument to the setting it reads, in written
    order (`Components.handler_setting_names`). It prints as the entry writes
    the settings after its program, `(PermShkCount=n_ψ_nodes)`, so that a row
    of `handlers()` prints them after the program.

    See `docs/Bellman-Sym/API/stage/03-build.md` §6."""

    def __init__(self, components):
        self._names = MappingProxyType(dict(components.handler_setting_names))
        self._keywords = tuple(components.handler_settings)

    def __getitem__(self, key):
        return self._names[key]

    def __iter__(self):
        return iter(self._names)

    def __len__(self):
        return len(self._names)

    def __str__(self):
        return handler_settings_text(self._keywords)

    def __repr__(self):
        return repr(dict(self._names))


def _cell(value):
    """One cell of a printed table: a retained term as its source, None as an
    empty cell, anything else as it prints."""
    if value is None:
        return ""
    if hasattr(value, "__dataclass_fields__"):
        return to_source(value)
    return str(value)


ListingEntry = namedtuple("ListingEntry", "key name kind produced depth number")


class Listing(tuple):
    """The keys of the pieces inside a graph or a bubble, in order of
    application, printed as a tree with a kind column. Indexing
    returns the key; `entries` returns the records the display is printed
    from, one `(key, name, kind, produced, depth, number)` per row.

    `key` is what the handle that answered the listing accepts: the whole name
    at a graph, the part of the name after the holder's segment inside a
    bubble, and, for a piece inside a sub-builder, the tuple of keys that walks
    to it, one per level. `name` is the whole name of the box. `kind` is the
    kind column: `builder`, `block`, `sub-builder`, `primitive` or `line`.
    `produced` is what the piece produces, by name, or the empty string.
    `depth` is the depth in the tree. `number` is the position of a primitive
    in order of application among the primitives of its builder, the
    sub-builders opened, which is the number of its entry in the `Operations`
    section of the builder's card, or the position of a builder among the
    builders of its graph; a sub-builder, a block and a line carry none.

    The display prints the number right-aligned, the key indented two columns
    per level, the kind column and `→ produced` where there is one, each
    column sized to its longest entry plus two, as a card's columns are.

    See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""

    def __new__(cls, entries):
        entries = tuple(ListingEntry(*entry) for entry in entries)
        made = super().__new__(cls, tuple(entry.key for entry in entries))
        made._entries = entries
        return made

    entries = property(lambda self: self._entries)

    # the whole name of each box, which the key reaches
    names = property(lambda self: tuple(entry.name for entry in self._entries))

    def __str__(self):
        if not self._entries:
            return "none"
        numbers = [str(entry.number) for entry in self._entries if entry.number is not None]
        width = max((len(number) for number in numbers), default=0)
        labels = ["  " * entry.depth + _key_text(entry.key) for entry in self._entries]
        at = max(len(label) for label in labels) + 2
        kinds = max(len(entry.kind) for entry in self._entries) + 2
        lines = []
        for entry, label in zip(self._entries, labels):
            number = "" if entry.number is None else str(entry.number)
            head = f"{number:>{width}}  " if width else ""
            arrow = f"→ {entry.produced}" if entry.produced else ""
            lines.append((head + f"{label:<{at}}" + f"{entry.kind:<{kinds}}" + arrow).rstrip())
        return "\n".join(lines)

    __repr__ = __str__


def _key_text(key):
    """The text a listing prints for a key: the key itself, or the last of a
    tuple of keys, whose earlier members are the rows it stands under."""
    return key[-1] if isinstance(key, tuple) else key


class NamedListing(_PrintedMapping):
    """A read-only mapping listing pieces by name, displayed one name to a
    line with what the listing holds for it: a block of the initial diagrams
    with its kind and direction, `block, backward`; a builder with the pair
    of perches it joins, or `policy`, and its direction word,
    `cntn → dcsn, bwd`, which `stage.builder.list()` answers; or a path of
    one perch with the pair it reads, `cntn → dcsn`, or `policy`, which
    `stage.dcsn.builder.list()` answers. The definitions table's listing,
    which prints as the definitions sheet, is `inventory.DefinitionsListing`,
    a record of this class that holds the stage.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §4."""

    def _lines(self):
        width = max(len(str(key)) for key in self._entries) + 3

        def text(value):
            if isinstance(value, tuple):
                return ", ".join(str(item) for item in value)
            return str(value)

        return [f"{key:<{width}}{text(value)}".rstrip() for key, value in self._entries.items()]


class PerchListing(_PrintedMapping):
    """The variables of one perch, `stage.cntn.list()`: a read-only mapping
    from the name of each variable to the pair of its role and the
    attachment status of its function, None for a variable with no function,
    such as a state. `shocks` holds the names of the shocks drawn before the
    perch, in the order of their draws. It prints one variable to a line, in
    three columns, and then a line naming those shocks.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §2."""

    def __init__(self, entries, shocks=()):
        super().__init__(entries)
        self.shocks = tuple(shocks)

    def _lines(self):
        width = max(len(str(key)) for key in self._entries) + 3
        roles = max(len(role) for role, _ in self._entries.values()) + 2
        lines = [
            f"{name:<{width}}{role:<{roles}}{status or ''}".rstrip()
            for name, (role, status) in self._entries.items()
        ]
        if self.shocks:
            lines.append("shocks drawn before this perch: " + ", ".join(self.shocks))
        return lines


class SectionedListing(_PrintedMapping):
    """The stage's read-only mapping from each direction heading to that
    level's own listing, displayed one heading and listing after another.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §4."""

    def _lines(self):
        blocks = []
        for heading, listing in self._entries.items():
            body = "\n".join("  " + line for line in str(listing).splitlines())
            blocks.append(f"{heading}\n{body}")
        return blocks


class Obligations(tuple):
    """The ordered tuple of conditions, retaining identities, explanation,
    status and evidence. The display pairs the name of each condition with
    its term, or with its sentence where it holds no term, and shows the
    status when it is not `required`.

    See `docs/Bellman-Sym/API/stage/01-the-stage.md` §5."""

    def __str__(self):
        if not self:
            return "none"
        entries = []
        for item in self:
            status = "" if item.status == "required" else f"   [{item.status}]"
            # a condition prints as the term it holds; one that holds none
            # prints its sentence, since this listing is the complete record
            # of the stage's conditions
            text = (
                format_expression(item.predicate, width=None)
                if item.predicate is not None
                else item.explanation
            )
            entries.append((item.condition, text + status))
        return "\n".join(_two_columns(entries))

    __repr__ = __str__


# --- the symbol of an object ---


@dataclasses.dataclass(frozen=True)
class DisplaySymbol:
    """The symbol of an object of a stage, which `.disp` answers: `latex`, its
    LaTeX text, and `sympy`, its SymPy object, which `made`, a function of no
    argument, makes when `sympy` is read, since SymPy is an optional extra of
    the package. Two symbols are equal when their LaTeX texts are. It prints
    as its LaTeX text.

    See `docs/Bellman-Sym/API/stage/01a-variables-and-functions.md` §4."""

    latex: str
    made: object = dataclasses.field(repr=False, compare=False)

    @property
    def sympy(self):
        """The SymPy object of the symbol."""
        return self.made()

    def __str__(self):
        return self.latex

    __repr__ = __str__


# --- the signature ---


# The words of a signature's two sides, its inputs and its outputs, as the
# listing of a signature and every card print them.
SIDE_WORDS = {"in": "in", "out": "out"}


class Signature(tuple):
    """The immutable typed inputs and outputs of a piece, as two tuples of
    wires, with the components typed at the piece after them, `components`,
    the pairs of a place's address and its `Components`. Each wire unpacks as
    identity and type. The display writes value bundles as bundles, omits
    empty parts, and after the field component prints each method, grid and
    handler on a line of its own,
    with the object it is typed for where the place names one,
    `method   !Linear  [V[<]]`. A decision builder's signature is that of its
    operator at a policy; its free policy is typed at the policy builder's
    output. The same record is returned at each level. Equality and hashing
    compare the typed components as well as the wires; unpacking returns the
    two wire tuples alone.

    See `docs/Bellman-Sym/API/stage/04-builder.md` §1."""

    def __new__(cls, inputs=(), outputs=(), components=()):
        made = super().__new__(cls, (tuple(inputs), tuple(outputs)))
        object.__setattr__(made, "components", tuple(components))
        return made

    def __setattr__(self, name, value):
        raise AttributeError("a signature answer is immutable")

    def __delattr__(self, name):
        raise AttributeError("a signature answer is immutable")

    def __eq__(self, other):
        if isinstance(other, Signature):
            return tuple.__eq__(self, other) and self.components == other.components
        return False if isinstance(other, tuple) else NotImplemented

    def __ne__(self, other):
        equal = self.__eq__(other)
        return NotImplemented if equal is NotImplemented else not equal

    def __hash__(self):
        return hash((tuple(self), self.components))

    inputs = property(lambda self: self[0])
    outputs = property(lambda self: self[1])
    # each printed line as its word and its typed wire, so that a sheet setting
    # the signature in two columns takes the two parts rather than cutting the
    # line at its first space
    entries = property(
        lambda self: tuple(_wire_entries(self.inputs, self.outputs))
        + tuple(component_entries(self.components))
    )

    def __str__(self):
        return "\n".join(sheets.label_columns(self.entries, indent=0))

    __repr__ = __str__


def _wire_entries(inputs, outputs):
    """The `in` and `out` entries of a piece, one per bundle, each a word and a
    typed wire, with no column for the wire's identity."""
    sides = ((SIDE_WORDS["in"], inputs), (SIDE_WORDS["out"], outputs))
    return [
        (word, line)
        for word, wires in sides
        for group in wires_by_value_bundle(wires)
        for line in _bundle_lines(group)
    ]


def component_entries(components):
    """The printed entries of the components typed at a piece, after its
    wires: for each place, as `(address, Components)` pairs, its method, its
    grid and its handler where typed, each as the word of the component and
    its text, the object the place names after it in brackets where the
    place is one object of an Evaluation, `dcsn_to_arvl.evaluate[V[<]]`. A
    generated method is followed by the entry it is generated from,
    `!closed_form  generated from policy.method`, and a handler by the
    settings its entry names, `"hark:income"(PermShkCount=n_ψ_nodes)`."""
    entries = []
    for address, held in components:
        suffix = "  " + address[address.index("[") :] if "[" in address else ""
        if held.method is not None:
            text = to_source(T.Method(held.method)) + (
                f"  generated from {held.generated_from}"
                if held.generated_from is not None
                else ""
            )
            entries.append(("method", sheets.SetsLine(text + suffix)))
        if held.grid is not None:
            entries.append(("grid", sheets.SetsLine(to_source(T.Grid(held.grid)) + suffix)))
        if held.handler is not None:
            entries.extend(_handler_entries(held, suffix))
    return entries


def _handler_entries(held, suffix):
    """The entries of the handler typed at a place: its program with the
    settings its entry names (`handler_text`), on one line where the line
    fits beside the label column of a signature, and otherwise with the
    settings on a line of their own below the program, so that no break
    divides them inside their parentheses."""
    text = handler_text(held.handler, held.handler_settings) + suffix
    if not held.handler_settings or layout.LABEL_COLUMN + len(text) <= layout.WIDTH:
        return [("handler", sheets.SetsLine(text))]
    return [
        ("handler", sheets.SetsLine(handler_text(held.handler))),
        ("", sheets.SetsLine(handler_settings_text(held.handler_settings) + suffix)),
    ]


def _bundle_lines(group):
    """The typed lines of `group`: one line where its wires are functions on
    one domain or carry one object under several names, else one per wire.
    The signature of a function names its arguments (`signature_arguments`)."""
    notes = ", ".join(dict.fromkeys(wire.note for wire in group if wire.note))
    carrier = _bundle_carrier(group)
    if carrier is not None:
        text = signature_text(carrier, signature_arguments(group[0]), width=None)
        return [
            sheets.SetsLine(f"{bundle_name(group)} : {text}" + (", " + notes if notes else ""))
        ]
    carriers = tuple(wire.mathematical_type.carrier for wire in group)
    if len(group) > 1 and all(
        S.alpha_equivalent(carrier, carriers[0]) for carrier in carriers[1:]
    ):
        text = signature_text(carriers[0], signature_arguments(group[0]))
        return [
            sheets.SetsLine(f"{bundle_name(group)} : {text}" + (", " + notes if notes else ""))
        ]
    return [
        sheets.SetsLine(
            f"{wire.name} : "
            + (
                declared_typing(wire)
                or signature_text(wire.mathematical_type.carrier, signature_arguments(wire))
            )
            + (", " + wire.note if wire.note else "")
        )
        for wire in group
    ]


# the word after the signature of the function of a constant, which says that
# its value does not depend on the states of its perch
CONSTANT = "constant"

# the word of a parameter or a setting to which no layering step gives a
# value, and of an unbound function, a function that a formula calls and
# that neither a file nor the package defines
UNBOUND = "unbound"


def signature_arguments(record):
    """The arguments that the printed signature of the function a wire or a
    policy carries names in its domain, `(names, domain)`: the names of the
    coordinates of its sort, with `domain` None, since the carrier's own
    domain holds their sets; for the function of a constant, the states that
    the record holds as `perch_states` and their domain. None for a record
    that carries no function."""
    sort = getattr(getattr(record, "mathematical_type", None), "sort", None)
    if not sort or sort[0] != "function":
        return None
    held = getattr(record, "perch_states", None)
    if held is not None:
        states, domain = held
        return tuple(state.field for state in states), domain
    if sort[2]:
        return tuple(point.field or point.stem for point in sort[2]), None
    return None


def signature_text(carrier, arguments, *, width=78):
    """The text of the carrier of a function with its arguments named, as
    `typed_expressions.named_carrier_document` writes it, and after the
    function of a constant `,  constant`; the carrier as `format_expression`
    writes it where `arguments` is None or names no argument of it."""
    document = (
        S.named_carrier_document(carrier, arguments[0], domain=arguments[1])
        if arguments is not None
        else None
    )
    if document is None:
        return format_expression(carrier, width=width)
    text = layout.flat(document) if width is None else layout.render(document, width=width)
    return text + (",  " + CONSTANT if arguments[1] is not None else "")


def named_type_text(record):
    """The carrier of the function a wire or a policy carries, on one line,
    with its arguments named in its domain (`signature_arguments`),
    `(a : Xa) → ℝ`, and after the function of a constant `,  constant`;
    None for a record that carries no function, or whose domain is not one
    set for each argument."""
    arguments = signature_arguments(record)
    if arguments is None:
        return None
    carrier = record.mathematical_type.carrier
    if S.named_carrier_document(carrier, arguments[0], domain=arguments[1]) is None:
        return None
    return signature_text(carrier, arguments, width=None)


def declared_typing(wire):
    """The typing of the declared name a field wire carries, as a block header
    writes it, `ℝ @ !vlu @ !cntn`: its declared set, where one is written, as
    a carrier prints it; its role word; `!cnst` for a constant; and its perch
    word, which a shock lacks (`source.typing_text`). None for a wire that
    carries no declared name."""
    if getattr(wire.identity, "kind", None) != "field" or wire.sort is None:
        return None
    sort = wire.sort
    # the last component of the wire type's sort is its result set, the
    # declared set as the file writes it
    declared = (
        format_expression(wire.mathematical_type.sort[4], width=None)
        if sort.domain is not None
        else None
    )
    perch = sort.perch if sort.perch in PERCH_MARK else None
    return typing_text(declared, sort.role, constant=sort.constant, perch=perch)


def _bundle_carrier(group):
    """The carrier of two or more wires, all functions or all measurable maps
    on one domain: one map into the product of their codomains; else None."""
    carriers = tuple(wire.mathematical_type.carrier for wire in group)
    if (
        len(group) > 1
        and all(isinstance(carrier, (S.FunctionSet, S.MeasurableMapSet)) for carrier in carriers)
        and all(
            type(carrier) is type(carriers[0])
            and S.alpha_equivalent(carrier.domain, carriers[0].domain)
            for carrier in carriers[1:]
        )
    ):
        return type(carriers[0])(
            carriers[0].domain, T.Product(tuple(item.codomain for item in carriers))
        )
    return None


def wires_by_value_bundle(wires):
    """The wires of one side grouped into the value bundles they form, as
    `sorts_by_value_bundle` groups their sorts."""
    groups, place = [], 0
    for group in sorts_by_value_bundle(tuple(wire.sort for wire in wires)):
        groups.append(tuple(wires[place : place + len(group)]))
        place += len(group)
    return tuple(groups)


def sorts_by_value_bundle(sorts) -> list:
    """The sorts of one side's wires grouped into the bundles they form: two or
    more value functions next to each other at the same coordinates stand
    together, and so do the controls of one joint choice, which are one
    policy."""
    made = []
    for sort in sorts:
        role = getattr(sort, "role", None)
        previous = getattr(made[-1][-1], "role", None) if made else None
        together = (role in VALUE_ROLES and previous in VALUE_ROLES) or (
            role == "control" and previous == "control"
        )
        bundled = (
            made
            and getattr(sort, "kind", None) == "function"
            and together
            and getattr(made[-1][-1], "coordinates", None) == getattr(sort, "coordinates", None)
        )
        made[-1].append(sort) if bundled else made.append([sort])
    return made


def bundle_name(group):
    """The name of one bundle, a single wire's own name and a bundle's
    tuple."""
    return tuple_text(tuple(wire.name for wire in group))


def tuple_text(names):
    """One name bare, several in parentheses, none as `()`."""
    return names[0] if len(names) == 1 else "(" + ", ".join(names) + ")"


# --- the kernels of a builder ---


class Kernel(
    namedtuple(
        "Kernel",
        "key address name kind arguments outputs parameters parameter_values python math sort "
        "origins reads writes relation integrated fallback section func components",
    )
):
    """The kernel of one operation of a builder, the pointwise function the
    operation applies, as plain data that refers to no stage. Every read of a
    kernel answers this record: `builder.g` of a forward builder,
    `builder.G` of a backward value builder and of a node, the read `kernel`
    of an operation and of a derivative that a line states,
    `stage.dcsn["V"].d["m"].kernel`, and the entry `builder.kernels()[key]`.

    `key` is the key that reaches the operation from its builder, the tuple
    of one key for each level inside a node, `("risk_ce", "Aggregation:1")`,
    as the builder's `list()` gives it; `address` is the whole name of the
    operation in the stage, `cntn_to_dcsn:Aggregation`, which for a
    derivative line also carries the builder,
    `cntn_to_dcsn.marginal:Derivative:1`; `kind` is the kind of the
    operation, `Pullback`, `Aggregation` or `Derivative` among them. `name`
    is the printed name of the kernel, `𝐺≻` or `𝑔≺`, which the operations
    applying one law of motion share, and None for an operation that applies
    no function: a shock draw, an expectation, an evaluation, a choice and a
    relation with no explicit side.

    `math` is the printed text of the kernel. For a function whose outputs
    all have a declared set it is two lines: the signature, each argument
    named in its declared set, with the feasibility of a control after it,
    and the rule, with the outputs on its left:

        𝑔≻ : (m : Xm, c : ℝ₊₊) → Xa,  c ∈ Γ_c(m)
        a = 𝑔≻(m, c) = m − c

    An argument whose set no declaration gives stands without a set. Where
    an output has no declared set, `math` is one line, the rule followed by
    the sets of the arguments that have one,
    `D_{m}V∼ = 𝐺_marginal≻(c) = 𝑑𝑢(c),  c ∈ ℝ₊₊`. An output without a name
    of its own, the result of an integrand or the objective of a policy, is
    named by its printed expression, and the rule has no left side:
    `𝐺_value:1≺(V∼, k, ψ, ξ) = (Γ · ψ)^(1 − ρ) · V∼`, whose output is
    `(Γ · ψ)^(1 − ρ) · V∼`. A call of `max` or `min` in the rule prints as
    written, `max(Θ≻, b)`.
    For an operation that applies no function, `math` is the law, the
    identity or the relation the operation applies. `sort` holds the
    arguments and the outputs, each as the pair of its name and the term of
    its declared set, None where none is declared, in the record
    `DeclaredSides` of `fold/block_lines.py`. `arguments` and `outputs` name
    them in order; `parameters` names the parameters the function reads, in
    declaration order, and `parameter_values` holds their values at the
    calibration of the stage, None on a stage with no calibration.

    `func` evaluates the kernel at the calibration of the stage. It takes the
    arguments in the order of `arguments`, or by name; a name is matched as a
    key at a perch is, by its printed name `V≻`, its written name `V[>]`, or
    its bare name `V` where one argument alone carries it. A parameter takes
    its value at the calibration, and a keyword with the parameter's name
    gives another value, `g.func(k, ψ, ξ, R=1.03)`. A call may leave out an
    argument that no output reads. A name that matches no argument and no
    parameter is refused with a `TypeError`, as Python refuses it, and a
    parameter with no value and none given is refused as the read of an
    unbound parameter is. It returns one value for one output and a tuple for
    several. `func.compiled` is the plain Python function behind it, which
    takes the arguments and then the parameters, `(V_cntn, h_min_cntn, m, c,
    β, ρ)`, and whose name is read from `name` as an argument's is, the mark
    as the word of the perch and every other sign as `_`, `G_cntn` for
    `𝐺≻`; `python` is the source text that function is made from, which
    standard `pickle` saves where it cannot save a function made in memory.
    Where the operation applies no function, or the function holds a form the
    text cannot write, the read `func` is refused under `kernel-target` or
    `kernel-form`, and `python` is None.

    `K["V"]` is the kernel of the one output `V`, the name matched as in a
    call, with the arguments that output reads and no other:
    `G["V"].arguments` is `("V≻", "c")`. `components` holds the kernel of
    each output in the order of `outputs`, and is empty where the kernel has
    one output that reads every argument, so that this record is its own
    component.

    `origins` holds the definition records of the kernel, and for an
    aggregation of several lines the record of each line; `reads` and
    `writes` name the wires the operation reads and writes, as the stage
    names them, so that the composition of a builder's operations can be read
    from its records. `relation` holds the printed relation of an operation
    that states a relation with no explicit side, the identification of the
    policy with its candidate among them, and is None for every other
    operation. `integrated` names the shocks over which the integrand of a
    derivative line is integrated, and is empty for every other kernel.
    `fallback` is the kernel of the region where the expectations of a
    derivative line are all inactive, or None. `section` is the kernel of the
    section of a branching law that a pullback of one branch composes with,
    `𝑔_keep≻`, or None.

    See `docs/Bellman-Sym/API/stage/05-piece.md` §2."""

    __slots__ = ()

    @property
    def func(self):
        """The kernel evaluated at the calibration of the stage, its arguments
        given by position or by name, with the plain function behind it at
        `func.compiled`; refused under `kernel-target` or `kernel-form` where
        the operation applies no function that its text can write. See
        `docs/Bellman-Sym/API/stage/05-piece.md` §2."""
        held = tuple.__getitem__(self, _FUNCTION_PLACE)
        if isinstance(held, Refusal):
            raise ConstructionError(held.reason, **held.diagnostic)
        return held

    @property
    def sort(self):
        """The declared sets of the kernel, a `DeclaredSides` record: each
        argument and each output as the pair of its name and the term of its
        declared set, None where none is declared. See
        `docs/Bellman-Sym/API/stage/05-piece.md` §2."""
        return tuple.__getitem__(self, _SORT_PLACE)

    def __getitem__(self, name):
        """The kernel of the one output `name`, the name matched as in a call,
        with the arguments that this output reads and no other."""
        if isinstance(name, (int, slice)):
            return tuple.__getitem__(self, name)
        position = matched_name(name, self.outputs)
        if position is None:
            raise KeyError(
                f"{name!r} names no output of the kernel of {self.address}, whose outputs are "
                f"{', '.join(self.outputs) or 'none'}; an output is read by its printed name, its "
                "written name, or its bare name where one output alone carries it"
            )
        return self.components[position] if self.components else self

    def __str__(self):
        return "\n".join(_kernel_lines(self))

    __repr__ = __str__


# the place of `func` among the fields of a `Kernel`, which its property
# reads past the refusal it may hold
_FUNCTION_PLACE = Kernel._fields.index("func")
# the place of `sort` among the fields of a `Kernel`, which its property reads
_SORT_PLACE = Kernel._fields.index("sort")


def matched_name(name, names):
    """The position among `names`, the printed names of the arguments or the
    outputs of a kernel, of the one that `name` names, as a key at a perch is
    matched: the printed name, `V≻`; the written name, `V[>]`, whose mark the
    printed name carries; or the bare name, `V`, where one name alone carries
    it. None where `name` names none."""
    if not isinstance(name, str):
        return None
    if name in names:
        return names.index(name)
    for perch, mark in WRITTEN_MARK.items():
        if name.endswith(mark) and name[: -len(mark)] + PERCH_MARK[perch] in names:
            return names.index(name[: -len(mark)] + PERCH_MARK[perch])
    if name[-1:] in _MARKS:
        return None
    bare = [place for place, held in enumerate(names) if held[-1:] in _MARKS and held[:-1] == name]
    return bare[0] if len(bare) == 1 else None


# the printed marks of the three perches
_MARKS = frozenset(PERCH_MARK.values())


def kernel_function(compiled, name, arguments, required, parameters, values, stage, call):
    """The function `func` of a kernel: `compiled`, the plain function of its
    text, called with the arguments given by position or by name and then the
    parameters, each at its value in `values`, the values at the calibration
    of the stage `stage`, or at the value a keyword with its name gives.
    `required` holds the positions of the arguments that an output reads; an
    argument at another position may be left out. Its messages name the
    kernel by its printed name `name`, and the refusal of a parameter without
    a value names `call`, the call that binds the parameters of the stage
    (`records.binding_call`). It holds no stage."""
    count = len(arguments)

    def func(*given, **named):
        if len(given) > count:
            raise TypeError(
                f"{name}() takes the {count} arguments of its kernel, "
                f"{', '.join(arguments) or 'none'}, and {len(given)} were given"
            )
        held, chosen = dict(enumerate(given)), {}
        for given_name, value in named.items():
            if given_name in parameters:
                chosen[given_name] = value
                continue
            place = matched_name(given_name, arguments)
            if place is None:
                raise TypeError(
                    f"{name}() got an unexpected keyword argument {given_name!r}; its "
                    f"arguments are {', '.join(arguments) or 'none'} and its parameters "
                    f"{', '.join(parameters) or 'none'}"
                )
            if place in held:
                raise TypeError(
                    f"{name}() got multiple values for the argument "
                    f"{arguments[place]!r}"
                )
            held[place] = value
        missing = [arguments[place] for place in required if place not in held]
        if missing:
            raise TypeError(
                f"{name}() is missing the arguments {', '.join(missing)}, which an "
                "output of its kernel reads"
            )
        bound = []
        for place, parameter in enumerate(parameters):
            if parameter in chosen:
                bound.append(chosen[parameter])
            elif values is None:
                raise AttributeError(
                    f"stage {stage!r}: the parameter {parameter!r} has no value on this version, "
                    f"which no calibration has bound; the keyword {parameter}= gives its value, "
                    f"and {call} binds its value"
                )
            else:
                bound.append(values[place])
        return compiled(*(held.get(place) for place in range(count)), *bound)

    func.__name__ = func.__qualname__ = compiled.__name__
    func.compiled = compiled
    return func


class KernelGuard(
    namedtuple("KernelGuard", "subject predicate function arguments parameters parameter_values")
):
    """A predicate and callable selecting the points where a subject is needed.

    The subject is a native output or a derivative piece's explicit argument.
    The function takes the ordered arguments followed by the parameters and
    returns Boolean values. No field holds the stage.
    """

    __slots__ = ()


class BuilderKernels(
    namedtuple(
        "BuilderKernels",
        "builder inputs outputs pieces parameters parameter_values sets grids "
        "laws guards grid_factors",
        defaults=(None, None, None, None),
    )
):
    """What a builder's `kernels()` answers: the record from which a
    numerical operator is constructed with no stage in hand.

    `builder` is the name of the builder's box, the block id the file gives
    it, or the dotted name of a sub-builder, `cntn_to_dcsn.risk_ce`. `inputs`
    and `outputs` name the wires of the builder's signature.
    `pieces` holds one `Kernel` for each primitive operator of the builder in
    order of application, numbered as the builder's `list()` numbers them,
    its sub-builders opened, then one for each derivative line, the
    integrand of each expectation the line holds before it; `kernels()[key]`
    answers the `Kernel` whose `key` is `key`. `parameters` names the
    parameters the pieces read, in declaration order, and `parameter_values`
    holds the values the calibration of the version binds to them, in the
    same order, None on a symbolic version. `sets` pairs each argument of a
    piece's function with the set the stage declares for it, as the file
    writes it, and then each named set those sets name with its definition.
    `grids` is a read-only mapping from the address of each place within the
    builder that types a grid to its realized grid at the bound settings, a
    `RealizedGrid` of `stage/grids.py` with its coordinates and its finite
    points, or, where the construction cannot establish its points and every
    property it requires, the `Refusal` that says why; None on a version with
    no bound settings. `laws` and `guards` give the distribution records and
    conditional guards by piece key. `grid_factors` holds detached inputs for
    supported handler-owned grids by place. The handler places their points
    and checks the result.

    The record holds strings, tuples, numbers and functions made from source
    text in a namespace that holds NumPy alone, and no stage: cloudpickle
    saves it and loads it in another process, and standard `pickle` saves the
    source texts `python` of its pieces.

    See `docs/Bellman-Sym/API/stage/04-builder.md` §5."""

    __slots__ = ()

    def __getitem__(self, key):
        if isinstance(key, (int, slice)):
            return tuple.__getitem__(self, key)
        for piece in self.pieces:
            if piece.key == key:
                return piece
        raise KeyError(
            f"{key!r} is the key of no kernel of {self.builder}; its keys are "
            + ", ".join(repr(piece.key) for piece in self.pieces)
        )

    def __str__(self):
        head = f"kernels of {self.builder}: {', '.join(self.inputs)} → {', '.join(self.outputs)}"
        width = len(str(len(self.pieces)))
        lines = [head]
        for number, piece in enumerate(self.pieces, start=1):
            first, *rest = _kernel_lines(piece)
            lines.append(f"{number:>{width}}  {first}")
            lines.extend(" " * (width + 2) + line for line in rest)
        lines.extend(
            _two_columns(
                [
                    ("parameters", _parameter_text(self.parameters, self.parameter_values)),
                    ("sets", _sets_text(self)),
                    *_grids_rows(self.grids),
                ]
            )
        )
        return "\n".join(lines)

    __repr__ = __str__


# the labels of the lines under one kernel of a builder's kernels, set in one
# column as wide as the longest of them and two spaces
_PIECE_LABELS = ("function", "relation", "kernel", "wires")
_PIECE_LABEL_WIDTH = max(len(label) for label in _PIECE_LABELS) + 2


def _kernel_lines(piece):
    """The lines of the kernel `piece`: its key, then under it its function,
    or its printed relation or kernel, then the wires it reads and writes."""
    if piece.python is not None:
        called = ", ".join(piece.arguments) + (
            f"; {', '.join(piece.parameters)}" if piece.parameters else ""
        )
        said = ("function", f"{piece.name}({called}) → {', '.join(piece.outputs)}")
    elif piece.relation is not None:
        said = ("relation", "; ".join(piece.relation.splitlines()))
    else:
        said = ("kernel", "; ".join(piece.math.splitlines()))
    wires = ("wires", f"{', '.join(piece.reads)} → {', '.join(piece.writes)}")
    key = piece.key if isinstance(piece.key, str) else ":".join(piece.key)
    return [key] + [
        f"  {label:<{_PIECE_LABEL_WIDTH}}{text}".rstrip() for label, text in (said, wires)
    ]


def _parameter_text(names, values):
    """The parameters of a builder's kernels with the values bound to them,
    `ρ = 6.0`, or their names and the words that no value is bound."""
    if not names:
        return "none"
    if values is None:
        return f"{', '.join(names)}; no values bound"
    return ", ".join(f"{name} = {value}" for name, value in zip(names, values))


def _grids_rows(grids):
    """The rows of the realized grids `grids`, one per place, each the address
    and the grid or the reason its construction is refused."""
    rows = []
    for address, grid in (grids or {}).items():
        shown = f"not constructed: {grid.reason}" if isinstance(grid, Refusal) else str(grid)
        rows.append(("grids" if not rows else "", f"{address}  {shown}"))
    return rows


def _sets_text(record):
    """The declared sets of a builder's kernels on one line: an argument with
    its set, `m_d ∈ Xm`, and a named set with its definition, `Xm := ℝ₊₊`."""
    arguments = {name for piece in record.pieces for name in piece.arguments}
    return (
        ", ".join(
            f"{name} {'∈' if name in arguments else ':='} {text}" for name, text in record.sets
        )
        or "none"
    )
