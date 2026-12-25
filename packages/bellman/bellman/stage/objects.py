"""The address of a variable of an elaborated stage, read at its perch,
`stage.cntn["V"]`, or at the stage, `stage["V[>]"]`, its readings `.func`,
`.dist`, `.var` and `.d["a"]`, each an object answering its own verbs alone,
the law of the states of a perch, the shocks drawn on the edge of a forward
builder, and the supplied objects that the readings read."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import ClassVar

from bellman.display.cards import PolicyFunction, PrintedCondition, Rule, Wire
from bellman.display.math_latex import math_latex
from bellman.display.printed_records import DisplaySymbol, NamedListing, PerchListing
from bellman.distributions.families import law_tree
from bellman.fold.block_lines import fields_of, header_wire_sorts, perches_of, wire_sorts
from bellman.fold.conditions import distribution_formal_fields
from bellman.fold.stage_names import StageNames
from bellman.fold.wire_terms import term_nodes
from bellman.native.identity import Identity
from bellman.native.labels import function_name
from bellman.native.predicates import Compare, Member
from bellman.native.records import Sort
from bellman.native.versions import _Handle, kept_answer, stored
from bellman.refusals import ConstructionError, NotConstructed
from bellman.stage.carriers import coordinate_domain, wire_type
from bellman.stage.construction import placed_declarations
from bellman.stage.defining_expressions import EVENT, wire_name
from bellman.stage.denotations import wire_record, wire_records
from bellman.stage.grains import DIRECTIONS, graph_of
from bellman.stage.input_requirements import continuation_inputs
from bellman.stage.kernel_records import derivative_term_of_field, edge_mark
from bellman.stage.kernels import derivative_kernels, stated_derivative
from bellman.stage.stage_answers import notes_of, parameters_of, parsed_source
from bellman.stage.term_operations import reference_term, restrict, tuple_term
from bellman.syntax import terms as T
from bellman.syntax.source import to_source
from bellman.syntax.vocabulary import (
    AUXILIARY,
    DECISION,
    MULTIPLIER,
    PERCH_MARK,
    PERCH_WORD,
    PERCHES,
    ROLE_IN_LISTING,
    SHCK,
    SHOCK,
    STATE,
    VALUE_ROLES,
    WRITTEN_MARK,
    spelled_name,
)
from bellman.typing import typed_expressions as S
from bellman.typing.declarations import without_decision_marks
from bellman.typing.primitive_definitions import bound_variable, measurable_sets


def _wires(stage, level, direction, grain="builder"):
    """The sorts of the wires of one graph of the stage at a grain; the
    refusal `NotConstructed` where the construction refused the graph."""
    for typ in graph_of(stage, level, direction, grain).spider_types:
        yield from typ.inside


def _declared(stage):
    """What `stage.variables()` answers, kept for the version: the sort of
    every declared variable by identity, and the edge of each shock."""
    return kept_answer(stage, "declared variables", lambda: fields_of(stage))


def _fields(stage):
    """The sort of every variable of the stage by identity: the wires of the
    block headers in the initial diagrams, then the wires the lines of a
    block write at a perch, which stand inside its box, then each shock that
    no header lists, which has no wire and the sort that `variables()` gives
    it."""

    def compute():
        fields = {}
        for direction in DIRECTIONS:
            try:
                sorts = tuple(_wires(stage, "initial", direction))
            except NotConstructed:
                # a stage with no block of a direction has no initial
                # diagram of that direction
                continue
            for sort in sorts:
                if sort.kind == "field":
                    fields.setdefault(sort.identity, sort)
        for identity, sort in wire_sorts(stage).items():
            if sort.kind == "field" and identity.kind == "field":
                fields.setdefault(identity, sort)
        for identity, sort in _declared(stage)[0].items():
            if sort.role == SHOCK:
                fields.setdefault(identity, sort)
        return fields

    return kept_answer(stage, "variable-wires", compute)


def _shock_edge(stage, identity):
    """The pair of perches of the edge that draws the shock `identity`, the
    edge that `stage.variables()` prints (`shock_edges`); None for a name
    that no forward block draws."""
    return _declared(stage)[1].get(identity)


def _shock_builder(stage, identity):
    """The forward builder that draws the shock `identity`: the name of the
    block of the forward initial diagram that joins the edge of the shock;
    None for a name that no forward block draws."""
    edge = _shock_edge(stage, identity)
    if edge is None:
        return None
    ports = header_wire_sorts(stage)
    for box in graph_of(stage, "initial", "forward").boxes:
        if perches_of(box, ports) == edge:
            return box.name
    return None


def _shock_read(stage, identity):
    """The read of the shock `identity` at the forward builder that draws it,
    as a caller writes it, `stage.builder["arvl_to_dcsn"].shocks["ψ"]`; None
    for a name that no forward block draws."""
    builder = _shock_builder(stage, identity)
    if builder is None:
        return None
    return f'stage.builder["{builder}"].shocks["{identity.field}"]'


def _address(stage, identity):
    """The address of the initial wire `identity` of `stage`; `KeyError`
    where the stage has no such wire."""
    if identity not in _fields(stage):
        raise KeyError(identity)
    return ObjectHandle(stage, identity)


def _bare_name(key):
    """The name `key` written without the mark of a perch, and the perch of
    that mark; the perch is None for a name written without a mark."""
    if isinstance(key, str):
        for perch, mark in WRITTEN_MARK.items():
            if key.endswith(mark):
                return key[: -len(mark)], perch
    return key, None


def name_reads(stage, key, perch=None):
    """The clause of a refusal of the key `key` that gives the reads of its
    name written without a mark: for a shock, the read at the forward builder
    that draws it, and for a variable, its read at each perch,
    `; 'c' is read at its own perch, stage.dcsn["c"], stage.cntn["c"]`. The
    refusal of a read at the perch `perch` leaves out the variable of that
    perch, and for a key written with the mark of another perch keeps the
    variable of that perch alone. The clause is empty for a name that the
    stage does not declare."""
    bare, marked = _bare_name(key)
    found = [
        identity
        for identity in _fields(stage)
        if identity.field == bare
        and (
            perch is None or (identity.perch != perch and marked in (None, perch, identity.perch))
        )
    ]
    shocks = [identity for identity in found if identity.perch == SHCK]
    if shocks:
        read = _shock_read(stage, shocks[0])
        return (
            f"; {bare!r} is a shock, which stands at an edge and not at a perch, and is "
            "read at the forward builder that draws it" + (f", {read}" if read else "")
        )
    if found:
        reads = ", ".join(f'stage.{identity.perch}["{identity.field}"]' for identity in found)
        return f"; {bare!r} is read at its own perch, {reads}"
    return ""


def at_perch(stage, perch, key):
    """The address of the variable `key` at `perch`, `stage.cntn["V"]`: the
    initial wire of that perch whose name is `key`, written with or without
    the mark of that perch, `stage.dcsn["m[~]"]` as `stage.dcsn["m"]`."""
    fields = _fields(stage)
    bare, marked = _bare_name(key)
    if marked in (None, perch) and isinstance(bare, str) and bare:
        try:
            identity = Identity("field", stage=stage.name, perch=perch, field=bare)
        except ValueError:
            identity = None
        if identity in fields:
            return ObjectHandle(stage, identity)
    here = ", ".join(found.field for found in fields if found.perch == perch) or "none"
    message = (
        f"stage {stage.name!r}: a variable is read at its own perch by its name, with or "
        f"without the mark of that perch; {key!r} names no variable at "
        f"{PERCH_WORD[perch]}, whose variables are {here}"
    )
    raise KeyError(
        f"{message}{name_reads(stage, key, perch)}; stage.variables() lists every declared name"
    )


def variable_names(stage):
    """The names by which the stage reads a variable, `stage["V[>]"]`, each
    with the identities that it names, one at each perch at which the name
    stands.

    A variable that a block header lists has the name of each listing, with
    the mark that the header writes: `V[>]`, `a`. A variable that no header
    lists, a local auxiliary variable or a multiplier, has its name with the mark
    of its perch, and with none at decision, as its defining line writes it:
    `c[>]`. Every variable also has its name with the mark of its perch:
    `V[~]`, `c[~]`, `a[>]`. The listings are read by the declaration pass
    from the parsed text of the version
    (`bellman.stage.stage_answers.parsed_source`); on a stage that retains
    no text, a variable other than a local auxiliary variable or a multiplier
    has its name without a mark. Computed once per version and kept for it
    (`kept_answer`); the stage gains no stored attribute."""
    return _names_and_kept(stage)[0]


def _names_and_kept(stage):
    """`variable_names(stage)` with the identities that a block keeps from
    its other side, each with the identity that it is kept from: an output
    that a block header lists without a mark and without a set, under a name
    that the header also lists among its inputs, and that no line of the
    block defines (`Declarations.kept_fields`). Both are read in one
    declaration pass, as the construction of the stage runs it; a stage that
    retains no text answers no kept identity."""

    def compute():
        fields = _fields(stage)
        names = {}

        def add(name, identity):
            held = names.setdefault(name, [])
            if identity not in held:
                held.append(identity)

        listed, kept = set(), {}
        parsed = parsed_source(stage)
        if parsed is not None:
            term, spans = parsed
            declarations, _, _ = placed_declarations(without_decision_marks(term), spans)
            for block_id, _ in declarations.blocks:
                for source, target in declarations.kept_fields(block_id).items():
                    kept[target] = source
            for listing in declarations.listings:
                identity = listing.wire_type
                if identity in fields and identity.perch in WRITTEN_MARK:
                    mark = WRITTEN_MARK[listing.mark] if listing.mark else ""
                    add(listing.stem + mark, identity)
                    listed.add(identity)
        headers = header_wire_sorts(stage)
        for identity, sort in fields.items():
            if identity.perch not in WRITTEN_MARK:
                continue
            if sort.role == MULTIPLIER or (sort.role == AUXILIARY and identity not in headers):
                add(spelled_name(identity.field, identity.perch), identity)
            elif identity not in listed:
                add(identity.field, identity)
            add(identity.field + WRITTEN_MARK[identity.perch], identity)
        named = MappingProxyType({name: tuple(held) for name, held in names.items()})
        return named, MappingProxyType(kept)

    return kept_answer(stage, "variable names", compute)


def _answered(named, kept):
    """The identity that a name answers among the identities `named` that it
    names (`variable_names`). One identity is the answer. Of several, the
    answer is the one identity that is not in `kept`, the identities that a
    block keeps from its other side: the variable at the perch where the file
    types it, which the blocks keep at the others. Where the file types the
    name at more than one perch, as for two variables of one name, the name
    answers the variable at the decision perch, at the perch where the file
    types that variable, and None where no variable of the name stands at
    decision."""
    if len(named) == 1:
        return named[0]
    typed = [identity for identity in named if identity not in kept]
    if len(typed) == 1:
        return typed[0]
    found = next((identity for identity in named if identity.perch == DECISION), None)
    while found in kept:
        found = kept[found]
    return found


def at_stage(stage, key):
    """The address of the variable that `key` names on the stage,
    `stage["V[<]"]`: the variable that the stage writes under that name, or
    the variable of that name at the perch of its mark, `stage["c[~]"]`.
    Where blocks keep a variable at further perches, its name without a mark
    answers the address at the perch where the file types it: `stage["age"]`
    reads at continuation where the file lists `age` with its type among the
    continuation inputs, and equals `stage["age[>]"]`. The address is the one
    that the read at the perch answers, `stage.arvl["V"]`.

    A key that answers no address is refused with `KeyError`. The refusal
    gives each key under which the stage reads a variable of that name, the
    read of a shock at its forward builder, or the read of a parameter. Three
    keys of a declared name are refused: a name with the mark of a perch at
    which no variable of that name stands, a name without the mark that the
    stage writes on it at every perch, and a name that the stage types at
    several perches and not at decision."""
    names, kept = _names_and_kept(stage)
    named = names.get(key, ()) if isinstance(key, str) else ()
    found = _answered(named, kept) if named else None
    if found is not None:
        return ObjectHandle(stage, found)
    closing = "; stage.variables() lists every declared name"
    if named:
        perches = " and ".join(PERCH_WORD[identity.perch] for identity in named)
        reads = ", ".join(
            f'stage["{identity.field}{WRITTEN_MARK[identity.perch]}"]' for identity in named
        )
        raise KeyError(
            f"stage {stage.name!r}: {key!r} names a variable at {perches} and none at "
            f"decision; each is read by its name with the mark of its perch, {reads}{closing}"
        )
    bare, marked = _bare_name(key)
    # each variable of that name, with the first key that answers it
    reads = []
    for identity in _fields(stage):
        if identity.field == bare and identity.perch in WRITTEN_MARK:
            read = next(
                (name for name, held in names.items() if _answered(held, kept) == identity),
                identity.field + WRITTEN_MARK[identity.perch],
            )
            reads.append(f'at {PERCH_WORD[identity.perch]} as stage["{read}"]')
    if reads and marked is None:
        raise KeyError(
            f"stage {stage.name!r}: {key!r} names no variable, since the stage writes this "
            f"name with a mark alone; it is read {', '.join(reads)}{closing}"
        )
    clause = f"; {bare!r} is read {', '.join(reads)}" if reads else name_reads(stage, key)
    if not clause and isinstance(bare, str) and bare in stage.par:
        clause = f'; {bare!r} is a parameter, read at stage.par["{bare}"]'
    where = PERCH_WORD[marked] if marked in PERCH_WORD else "a perch"
    raise KeyError(f"stage {stage.name!r}: {key!r} names no variable at {where}{clause}{closing}")


def perch_listing(stage, perch):
    """The variables of one perch by name, the states first, each with its
    role and the attachment status of its function, and the shocks drawn
    before the perch, in the order of their draws."""
    fields = _fields(stage)
    here = sorted(
        (identity for identity in fields if identity.perch == perch),
        key=lambda identity: fields[identity].role != STATE,
    )
    entries = {}
    for identity in here:
        role = fields[identity].role or "no role"
        status = (
            function_status(stage, identity) if _found(_function_sort, stage, identity) else None
        )
        entries[identity.field] = (ROLE_IN_LISTING.get(role, role), status)
    drawn = tuple(
        identity.field
        for source in PERCHES[: PERCHES.index(perch)]
        for identity in _drawn_shocks(stage, source)
    )
    return PerchListing(entries, shocks=drawn)


@dataclass(frozen=True, eq=False)
class _Reading(_Handle):
    """An address or one of its readings: the stage version, the identity of
    an initial wire and, for a derivative, its coordinates in order, by which
    two of them compare."""

    version: object
    identity: Identity
    coordinates: tuple = ()

    def _addresses(self):
        return (self.identity, self.coordinates)


@dataclass(frozen=True, eq=False)
class ObjectHandle(_Reading):
    """The address of an initial wire, a declared variable or a name a line
    writes, at its perch, `stage.cntn["V"]`, with the readings `func`,
    `dist`, `var` and `d`; `val.num` reads a supplied population sample, and
    `describes` the note that the stage file writes for the variable.

    See `docs/Bellman-Sym/API/stage/01a-variables-and-functions.md`."""

    @property
    def sort(self):
        """The sort of the initial wire."""
        return _fields(self.version)[self.identity]

    @property
    def name(self):
        """The mathematical name of the variable."""
        return wire_name(self.version, self.sort)

    @property
    def math(self):
        """The initial wire with its definitions."""
        return wire_record(self.version, self.sort, with_definitions=True, name=self.name)

    @property
    def describes(self):
        """The note of the variable: the entries that the declaration line of
        its name writes, joined by `; `, one note for the name at every perch;
        the empty text for a name without a note and on a stage that retains
        no text. The notes are read from the parsed text of the version once
        and kept for it (`bellman.stage.stage_answers.notes_of`).

        See `docs/Bellman-Sym/API/stage/01a-variables-and-functions.md` §2."""
        return "; ".join(notes_of(self.version).get(self.identity.field, ()))

    def denote(self):
        """The record `math` answers, which is the read to use."""
        return self.math

    @property
    def val(self):
        """This address, whose `num` reads the supplied population sample."""
        return self

    @property
    def num(self):
        """The population sample supplied at this address."""
        return supplied_object(self.version, ("val", self.identity, None), str(self.identity))

    @property
    def var(self):
        """The population variable at this address, defined before sampling."""
        return PopulationVariable(self.version, self.identity)

    @property
    def func(self):
        """The representing function or the joint policy wire; a shock has
        none."""
        _function_sort(self.version, self.identity)
        return FunctionReading(self.version, self.identity)

    @property
    def dist(self):
        """The law of a state or a shock: the marginal on this coordinate of
        the measure of its perch, or for a shock of the measure after the
        draws of its edge."""
        measure = _measure_sort(self.version, self.identity)
        return MeasureReading(self.version, measure.identity, (self.identity,))

    @property
    def args(self):
        """The addresses of the coordinates of the representing function, in
        declared order."""
        coordinates = _function_sort(self.version, self.identity).coordinates
        return tuple(_address(self.version, coordinate) for coordinate in coordinates)

    @property
    def d(self):
        """The derivatives of the value function, by the name of each of its
        coordinates, as `V.d["m"]` for a value function of `m`."""
        return _derivatives(self.version, self.identity, ())

    def list(self):
        """The available readings and their requirements."""
        items = {"var": "Population variable"}
        role, at = self.sort.role, (self.version, self.identity)
        if role in (*VALUE_ROLES, "control", AUXILIARY) and _found(_function_sort, *at):
            items["func"] = function_status(*at)
            items["args"] = "Ordered coordinates of the declared function or policy"
            if role in VALUE_ROLES and _function_sort(*at).coordinates:
                items["d"] = "Derivative by coordinate, where authored or required"
        if role in (STATE, SHOCK) and _found(_measure_sort, *at):
            items["dist"] = "The marginal law of this coordinate"
        return items


@dataclass(frozen=True, eq=False)
class FunctionReading(_Reading):
    """The representing function of a variable, `stage.cntn["V"].func`,
    called with the supplied function's arguments; a constant is called with
    none and answers its whole value."""

    # the reading of a supplied object, which `supply` reads from its key
    reading: ClassVar[str] = "func"

    @property
    def sort(self):
        """The stored sort of the function wire."""
        return _function_sort(self.version, self.identity)

    @property
    def name(self):
        """The mathematical name of the function."""
        sort = self.sort
        if sort.role == "control":
            return function_name(self.identity.field, self.identity.perch)
        return wire_name(self.version, sort)

    @property
    def math(self):
        """The function wire's record with its definitions, a policy for a
        control."""
        wire = wire_record(self.version, self.sort, with_definitions=True, name=self.name)
        return PolicyFunction(wire, self.identity) if wire.controls else wire

    def denote(self):
        """The record `math` answers, which is the read to use."""
        return self.math

    @property
    def disp(self):
        """The italic symbol of the function in LaTeX and in SymPy."""
        return DisplaySymbol(math_latex(self.name), lambda: self.math.sympy.func)

    def __call__(self, *args, **kwargs):
        """Evaluate the supplied function, or answer a supplied constant."""
        read = _function_read(self.identity)
        key = ("func", self.identity, None)
        value = supplied_object(self.version, key, read, supplied_under=read)
        if _fields(self.version)[self.identity].constant:
            if args or kwargs:
                raise TypeError(f"{self.identity} takes no state arguments.")
            return value
        return value(*args, **kwargs)

    @property
    def supplied(self):
        """The object supplied under this reading: after
        `stage.supply({V.func: v})`, `V.func.supplied is v`."""
        where = f"{_function_read(self.identity)}.supplied"
        return supplied_object(self.version, ("func", self.identity, None), where)


@dataclass(frozen=True, eq=False)
class MeasureReading(_Reading):
    """A law read from the measure wire `identity` of the forward builders
    graph: its marginal on `coordinates`, in order, or with no coordinates
    the whole measure. `stage.cntn.dist` is the joint law of the states of a
    perch, `stage.cntn["a"].dist` its marginal on one state, and
    `.shocks["ψ"].dist` the marginal on one shock of the measure after the
    draws of its edge. The package computes no marginal: the record states
    the marginal as a rule on the measure, and a law that one declaration
    states alone, reading no state and no other shock, prints that
    declaration."""

    @property
    def sort(self):
        """The sort of the law: the stored sort of the measure wire for the
        whole measure, and otherwise a sort of kind `measure` on the
        coordinates of the marginal, which no graph holds."""
        return _law_sort(self.version, self.identity, self.coordinates)

    @property
    def name(self):
        """The name of the law: `μ≻` for the whole measure of a perch, `μ_a≻`
        or `μ_{a_3}≻` for a marginal, the law of the shocks of one edge with
        the mark of that edge, which its law of motion carries, `μ_{ν, Ψ}≻`,
        and the symbol of its declaration, `P_ψ`, for a law that one
        declaration states alone."""
        declared = _declared_alone(self.version, self.coordinates)
        if declared is not None:
            return S.declared_distribution_symbol(declared.equations[0].subjects)
        wire = _measure_wire(self.version, self.identity)
        if not self.coordinates:
            return S.printed_name(wire.identity)
        names = ", ".join(point.field for point in self.coordinates)
        if wire.identity.field:
            names = f"{names}; {wire.identity.field}"
        alone = len(self.coordinates) == 1 and len(names) == 1
        builders = {_shock_builder(self.version, point) for point in self.coordinates}
        mark = (
            edge_mark(self.version, next(iter(builders)))
            if len(builders) == 1 and None not in builders
            else PERCH_MARK.get(wire.perch, "")
        )
        return f"μ_{names if alone else '{' + names + '}'}{mark}"

    @property
    def math(self):
        """The record of the law: the measure wire's record with its
        definitions where the law is the whole measure, `stage.cntn.dist`;
        the record of the declaration where one declaration states the law
        alone; the law of every coordinate of the measure, as of the one state
        of a perch, under its own name with the one rule that it is the
        measure, `μ_a≻ = μ≻`; and otherwise the marginal, typed on its
        coordinates, with the rule that gives it from the measure."""
        declared = _declared_alone(self.version, self.coordinates)
        if declared is not None:
            return self.version.definitions[declared.identity].math
        wire, sort = _measure_wire(self.version, self.identity), self.sort
        if not self.coordinates:
            return wire_record(self.version, wire, with_definitions=True, name=self.name)
        if sort.coordinates == wire.coordinates:
            rule = Rule(Compare(T.Sym(T.Constant(self.name)), "=", reference_term(wire.identity)))
        else:
            rule = _marginal_rule(self.version, wire, sort, self.name)
        return Wire(
            self.name,
            wire.identity,
            sort,
            mathematical_type=wire_type(self.version, sort),
            rules=(rule,),
        )

    @property
    def tree(self):
        """The tree of a law that one declaration states alone, the law whose
        record `math` is the record of that declaration: the right side of
        the line as nested nodes, each the triple of a name (a family, an
        operation, `exp` or `Mixture`), its arguments as the package prints
        them, and their numbers at the values of the parameters that the
        stage holds. `law_tree` gives the tree, at no values on a stage with
        no calibration. None for every other law, a marginal that no one
        declaration states: the law of a shock declared jointly with
        another, or by a line that reads a state, another shock or a field
        supplied on its edge. None also for a right side that is no law
        expression. Computed at each read and kept nowhere."""
        declared = _declared_alone(self.version, self.coordinates)
        if declared is None:
            return None
        values = (
            None
            if self.version.bindings.calibration is None
            else {name: held.value for name, held in parameters_of(self.version).items()}
        )
        return law_tree(declared.equations[0].law, values)

    def denote(self):
        """The record `math` answers, which is the read to use."""
        return self.math

    @property
    def disp(self):
        """The symbol of the measure in LaTeX; its SymPy form, which the
        package does not write, raises `NotImplementedError`."""
        return DisplaySymbol(math_latex(self.name), lambda: self.math.sympy)


@dataclass(frozen=True, eq=False, repr=False)
class PopulationVariable(_Reading):
    """The population variable at an address, `stage.cntn["V"].var`: the
    variable evaluated at each outcome in a compatible realization, a
    measurable map from the population space Ω into the declared set. It
    takes no call."""

    reading: ClassVar[str] = "var"

    @property
    def sort(self):
        """The sort of kind `var` of the variable, with the perch, the role and
        the declared set of its initial wire."""
        return _variable_sort(self.version, self.identity)

    @property
    def name(self):
        """The mathematical name of the variable, in roman."""
        return wire_name(self.version, _fields(self.version)[self.identity])

    @property
    def math(self):
        """The variable's record: its map from Ω into the declared set and the
        perch it is known at."""
        return wire_record(self.version, self.sort, with_definitions=True, name=self.name)

    def denote(self):
        """The record `math` answers, which is the read to use."""
        return self.math

    @property
    def disp(self):
        """The roman symbol of the variable in LaTeX and in SymPy."""
        address = ObjectHandle(self.version, self.identity)
        return DisplaySymbol(math_latex(self.name, upright=True), lambda: address.math.sympy)

    def __repr__(self):
        return f"{self.name} (!var)"


@dataclass(frozen=True, eq=False)
class DerivativeAddress(_Reading):
    """The derivative of a value function in its coordinates, in order,
    `V.d["m"]`; `V.d["m"].d["m"]` is the second derivative, and `func` is the
    supplied derivative."""

    @property
    def name(self):
        """The mathematical name of the derivative, as `D_{m}𝑉∼` for the
        derivative of the decision value in `m`."""
        operators = "".join(f"D_{{{point.field}}}" for point in reversed(self.coordinates))
        return operators + FunctionReading(self.version, self.identity).name

    @property
    def math(self):
        """The authored derivative rule, or the requirement of a derivative
        that a backward line reads and no line states."""
        if len(self.coordinates) == 1:
            (coordinate,) = self.coordinates
            rule = _authored_derivative(self.version, self.identity, coordinate)
            if rule is not None:
                return rule
            if _requires_derivative(self.version, self.identity, coordinate):
                return PrintedCondition(
                    "continuation-input",
                    (self.identity, coordinate),
                    status="required",
                    explanation=self._unstated(),
                )
        raise AttributeError(self._unstated())

    def _unstated(self):
        """The sentence saying that no line states this derivative: that a
        backward line reads it, so that it is supplied with the input, or
        that no line authors it."""
        if len(self.coordinates) == 1 and _requires_derivative(
            self.version, self.identity, self.coordinates[0]
        ):
            function = FunctionReading(self.version, self.identity).name
            return (
                f"A line reads the derivative {self.name} of the continuation input "
                f"{function} in {self.coordinates[0].field}, and no line states it, so it is "
                "supplied with the input."
            )
        points = ", ".join(map(str, self.coordinates))
        return f"No authored derivative of {self.identity} in {points}."

    def denote(self):
        """The record `math` answers, which is the read to use."""
        return self.math

    @property
    def disp(self):
        """The symbol of the derivative in LaTeX and in SymPy, as
        `D_{a}V_{\\succ}` and `Derivative(V_succ(a), a)` for the derivative of
        a continuation value in `a`."""
        return DisplaySymbol(
            math_latex(self.name),
            lambda: _derivative_symbol(self.version, self.identity, self.coordinates),
        )

    @property
    def func(self):
        """The supplied derivative."""
        return DerivativeFunction(self.version, self.identity, self.coordinates)

    @property
    def kernel(self):
        """The kernel of the derivative line that states this derivative,
        `stage.dcsn["V"].d["m"].kernel`: the `Kernel` whose arguments are
        those the right side of the line reads, `(c)` for `D_{m}V = 𝑑𝑢(c)`.
        A derivative that no line states has no kernel, and its read is
        refused in the words of `math`."""
        stated = stated_derivative(self.version, self.identity, self.coordinates)
        if stated is not None:
            return derivative_kernels(self.version, *stated)[-1]
        raise AttributeError(f"{self._unstated()} It has no kernel.")

    @property
    def d(self):
        """The next derivative, by the name of a coordinate of the value
        function."""
        return _derivatives(self.version, self.identity, self.coordinates)


@dataclass(frozen=True, eq=False)
class DerivativeFunction(_Reading):
    """The supplied derivative of a value function, `V.d["m"].func`, called
    with the arguments of the supplied derivative."""

    reading: ClassVar[str] = "d"

    @property
    def name(self):
        """The mathematical name of the derivative."""
        return DerivativeAddress(self.version, self.identity, self.coordinates).name

    @property
    def math(self):
        """The derivative rule or requirement."""
        return DerivativeAddress(self.version, self.identity, self.coordinates).math

    def __call__(self, *args, **kwargs):
        """Evaluate the supplied derivative."""
        read = _function_read(self.identity, self.coordinates)
        key = ("d", self.identity, self.coordinates)
        return supplied_object(self.version, key, read, supplied_under=read)(*args, **kwargs)

    @property
    def supplied(self):
        """The derivative supplied under this reading: after
        `stage.supply({V.d["a"].func: dv})`, `V.d["a"].func.supplied is dv`."""
        where = f"{_function_read(self.identity, self.coordinates)}.supplied"
        return supplied_object(self.version, ("d", self.identity, self.coordinates), where)


def _found(sort_of, stage, identity):
    """Whether `sort_of` finds the wire of a reading of `identity`."""
    try:
        sort_of(stage, identity)
    except (AttributeError, KeyError, NotConstructed):
        return False
    return True


class _ByCoordinate(dict):
    """The derivative addresses of one value function by coordinate name; a
    key that names no coordinate is refused with the names of the
    coordinates."""

    def __init__(self, entries, *, stage, function):
        super().__init__(entries)
        self.stage, self.function = stage, function

    def __missing__(self, key):
        raise KeyError(
            f"stage {self.stage!r}: a derivative is read by the name of a coordinate of its "
            f"function; {key!r} is no coordinate of {self.function}, whose coordinates are "
            f"{', '.join(self)}"
        )


def _derivatives(stage, identity, coordinates):
    """The derivative addresses after `coordinates`, by the name of each
    coordinate of the value function of `identity`."""
    function = _function_sort(stage, identity)
    if _fields(stage)[identity].role not in VALUE_ROLES or not function.coordinates:
        raise AttributeError(f"{identity} has no value derivative coordinates.")
    extended = ((point, (*coordinates, point)) for point in function.coordinates)
    return MappingProxyType(
        _ByCoordinate(
            {p.field: DerivativeAddress(stage, identity, c) for p, c in extended},
            stage=stage.name,
            function=FunctionReading(stage, identity).name,
        )
    )


def _function_sort(stage, identity):
    """The sort of the wire of the representing function of `identity`: the
    policy output of a control, the function wire of any other variable; a
    shock has none."""
    role = _fields(stage)[identity].role
    if role == SHOCK:
        read = _shock_read(stage, identity)
        raise AttributeError(
            f"stage {stage.name!r}: {identity.field!r} is a shock, and a shock has no "
            "representing function in general" + (f"; its law is {read}.dist" if read else "")
        )
    if role == "control":
        outputs = stage.builder.policy.signature().outputs
        candidates = [wire for wire in outputs if identity in wire.controls]
        named = [wire for wire in candidates if wire.identity.field == identity.field]
        # the output of an explicit policy lists no control and carries the
        # control's name at the control's perch or at none; a candidate of the
        # same name at another perch, `c[>]`, is not the policy
        matches = (
            named
            or candidates
            or [
                wire
                for wire in outputs
                if wire.identity.field == identity.field
                and wire.identity.perch in (None, identity.perch)
            ]
        )
        if len(matches) == 1:
            for sort in _wires(stage, "builders", "backward"):
                if sort.identity == matches[0].identity:
                    return sort
    else:
        function = Identity(
            "function", stage=identity.stage, perch=identity.perch, field=identity.field
        )
        # the function of a local auxiliary variable, which no header lists, is
        # a wire inside the builder whose lines write it
        local = role == AUXILIARY and identity not in header_wire_sorts(stage)
        grain = "node" if local else "builder"
        for sort in _wires(stage, "builders", "backward", grain):
            if sort.identity == function:
                return sort
    raise AttributeError(f"No representing function wire carries {identity}.")


def _variable_sort(stage, identity):
    """The sort of the population variable of the variable `identity`, named
    as its function wire is, `buffer_stock:var:cntn:V`: of kind `var`, with
    the perch, the role and the declared set of the variable, the perch of a
    shock being the perch that its edge reaches, at which it is known. No
    graph holds a wire of this sort."""

    def compute():
        wire = _fields(stage)[identity]
        variable = Identity(
            "var", stage=identity.stage, perch=identity.perch, field=identity.field
        )
        edge = _shock_edge(stage, identity) if wire.role == SHOCK else None
        perch = wire.perch if edge is None else edge[1]
        return Sort(variable, "var", perch=perch, role=wire.role, domain=wire.domain)

    return kept_answer(stage, ("variable sort", identity), compute)


def _derivative_symbol(stage, identity, coordinates):
    """The SymPy derivative of the function of `identity` in `coordinates`, in
    order, each read as the argument of the function it is."""
    import sympy as sp

    function = FunctionReading(stage, identity)
    applied, points = function.math.sympy, function.sort.coordinates
    return sp.Derivative(
        applied, *(applied.args[points.index(point)] for point in coordinates), evaluate=False
    )


def _measure_sort(stage, identity):
    """The sort of the one forward measure wire whose coordinates hold the
    state or the shock `identity`: for a state the unmarked measure wire of
    its perch, and for a shock the measure wire after the last draw of its
    edge."""
    role = _fields(stage)[identity].role
    if role == SHOCK:
        edge = _shock_edge(stage, identity)
        wire = None if edge is None else _after_the_draws(stage, edge[0])
        if wire is not None:
            return wire
        raise AttributeError(f"No measure wire after the draws of an edge carries {identity}.")
    if role != STATE:
        raise AttributeError(f"{identity} is not a state coordinate of a joint measure.")
    matches = [
        sort for sort in _perch_measures(stage, identity.perch) if identity in sort.coordinates
    ]
    if len(matches) == 1:
        return matches[0]
    if matches:
        choices = ", ".join(str(sort.identity) for sort in matches)
        raise AttributeError(f"{identity} belongs to several measure wires: {choices}.")
    raise AttributeError(f"No forward measure wire carries {identity}.")


def _perch_measures(stage, perch):
    """The sorts of the unmarked measure wires of `perch` in the forward
    builders graph: one, or one for each branch that reaches the perch."""
    found = {
        sort.identity: sort
        for sort in _wires(stage, "builders", "forward")
        if sort.kind == "measure" and sort.perch == perch and sort.identity.mark is None
    }
    return list(found.values())


def _measure_wire(stage, identity):
    """The sort of the measure wire `identity` of the forward builders graph,
    read at the grain of the primitives, at which the wires after the draws
    stand."""
    for sort in _wires(stage, "builders", "forward", "primitive"):
        if sort.identity == identity:
            return sort
    raise AttributeError(f"No forward measure wire is named {identity}.")


def _after_the_draws(stage, perch):
    """The sort of the measure wire after the last draw on the edge that
    leaves `perch`, which no later draw extends; None where that edge draws
    no shock."""

    def compute():
        drawn = {
            sort.identity: sort
            for sort in _wires(stage, "builders", "forward", "primitive")
            if sort.kind == "measure"
            and sort.perch == perch
            and sort.identity.mark == "with-shock"
        }
        extended = {sort.identity.owner for sort in drawn.values()}
        last = [sort for identity, sort in drawn.items() if identity not in extended]
        return last[0] if len(last) == 1 else None

    return kept_answer(stage, ("measure after the draws", perch), compute)


def _drawn_shocks(stage, perch):
    """The identities of the shocks drawn on the edge that leaves `perch`:
    the shocks whose edge `_shock_edge` gives, in the order of their draws,
    which is the order of the coordinates of the measure after the last draw
    in the forward builders graph. The builders graph gives that order and
    nothing else, and is read only where the edge draws a shock."""
    here = [identity for identity, edge in _declared(stage)[1].items() if edge[0] == perch]
    if not here:
        return ()
    wire = _after_the_draws(stage, perch)
    order = () if wire is None else wire.coordinates
    return tuple(sorted(here, key=lambda c: order.index(c) if c in order else len(order)))


def _law_sort(stage, identity, coordinates):
    """The sort of the law of `coordinates` read from the measure wire
    `identity`: the wire's own sort where the coordinates are none or all of
    the wire's, and otherwise a sort of kind `measure` with the wire's
    identity, perch and role on those coordinates."""
    wire = _measure_wire(stage, identity)
    if not coordinates or tuple(coordinates) == wire.coordinates:
        return wire
    return Sort(
        wire.identity, "measure", perch=wire.perch, role=wire.role, coordinates=tuple(coordinates)
    )


def _declared_alone(stage, coordinates):
    """The definition of the distribution declaration whose subjects are the
    shocks `coordinates`, in order, where its law reads no state, no other
    shock and no field supplied on its edge; None otherwise."""
    if not coordinates or any(point.perch != SHCK for point in coordinates):
        return None
    subjects = tuple(point.field for point in coordinates)
    for definition in stored(stage, "definitions").values():
        if definition.kind == "distribution" and definition.equations[0].subjects == subjects:
            reads = definition.coordinates or distribution_formal_fields(stage, definition)
            return None if reads else definition
    return None


def _marginal_rule(stage, wire, sort, name):
    """The rule giving the marginal `name` on the coordinates of `sort` from
    the measure wire `wire`: the mass of an event `B` is the mass that the
    measure gives the points whose selected coordinates lie in `B`,
    `μ_{a_3}≻(B) = μ≻({z_3, a_3 ∈ Z × Xa | a_3 ∈ B})`."""
    ctx, owner = StageNames(stage), wire.identity
    target = coordinate_domain(ctx, sort.coordinates, owner)
    event = bound_variable(owner, "B", measurable_sets(target, owner), EVENT)
    held = reference_term(event.variable.identity)
    selected = tuple_term(reference_term(point) for point in sort.coordinates)
    points = restrict(
        wire.coordinates,
        coordinate_domain(ctx, wire.coordinates, owner),
        (Member(selected, held),),
    )
    return Rule(
        Compare(
            S.Apply(T.Sym(T.Constant(name)), (held,)),
            "=",
            S.Apply(reference_term(wire.identity), (points,)),
        )
    )


def perch_measure(stage, perch):
    """The joint law of the states of `perch`, `stage.cntn.dist`: the
    reading of the whole unmarked measure wire of the perch. A perch that
    holds one measure for each branch is refused with the measures, since the
    law of a state is then read at the state."""
    measures = _perch_measures(stage, perch)
    if len(measures) == 1:
        return MeasureReading(stage, measures[0].identity, ())
    if measures:
        names = ", ".join(S.printed_name(sort.identity) for sort in measures)
        state = measures[0].coordinates[0].field
        raise AttributeError(
            f"stage {stage.name!r}: the {PERCH_WORD[perch]} perch holds one measure for each "
            f"branch, {names}, and no single joint law; the law of a state is read at the state, "
            f'as stage.{perch}["{state}"].dist'
        )
    raise AttributeError(
        f"stage {stage.name!r}: no measure of the forward builders graph stands at the "
        f"{PERCH_WORD[perch]} perch"
    )


@dataclass(frozen=True, eq=False, repr=False)
class Shocks(_Handle, Mapping):
    """The shocks drawn on the edge of one forward builder,
    `stage.builder["arvl_to_dcsn"].shocks`: a read-only mapping from the
    name of each shock, in the order of the draws, to its address, an
    `ObjectHandle`. `dist` is the joint law of the shocks, and `list()`
    prints each shock with its declared set. A forward builder that draws no
    shock answers an empty mapping."""

    version: object
    builder: str
    perch: str

    def _addresses(self):
        return ("shocks", self.builder)

    def _drawn(self):
        return _drawn_shocks(self.version, self.perch)

    def __getitem__(self, name):
        """The address of the shock `name` of this edge, with the readings
        `var`, its population variable, and `dist`, its law; a name that is no
        shock of the edge is refused with the shocks of the edge."""
        for identity in self._drawn():
            if identity.field == name:
                return ObjectHandle(self.version, identity)
        stage = self.version
        message = (
            f"stage {stage.name!r}: a shock is read at the forward builder that draws it; "
            f"{name!r} is no shock drawn by {self.builder}, whose shocks are "
            f"{', '.join(self) or 'none'}"
        )
        other = [
            _shock_read(stage, identity)
            for identity, sort in _fields(stage).items()
            if sort.role == SHOCK and identity.field == name
        ]
        if any(other):
            message += f"; {name!r} is drawn by the builder of the other edge, {other[0]}"
        raise KeyError(message)

    def __iter__(self):
        return iter(identity.field for identity in self._drawn())

    def __len__(self):
        return len(self._drawn())

    def __repr__(self):
        return str(self.list())

    @property
    def dist(self):
        """The joint law of the shocks of the edge: the marginal on the shocks
        of the measure after the last draw."""
        drawn = self._drawn()
        if not drawn:
            raise AttributeError(
                f"stage {self.version.name!r}: {self.builder} draws no shock, so no law of "
                "shocks is read there"
            )
        wire = _after_the_draws(self.version, self.perch)
        return MeasureReading(self.version, wire.identity, drawn)

    def list(self):
        """Each shock of the edge with its declared set, in the order of the
        draws."""
        fields = _fields(self.version)
        return NamedListing(
            {
                identity.field: ""
                if fields[identity].domain is None
                else to_source(fields[identity].domain)
                for identity in self._drawn()
            }
        )


def _authored_derivative(stage, identity, coordinate):
    """The authored rule `D_{x}V = …` of the function wire of `identity` in
    `coordinate`; None where no line states it, since a method may add an
    authored line without adding another wire."""
    try:
        sort = _function_sort(stage, identity)
    except AttributeError:
        return None
    (wire,) = wire_records(stage, (sort,), with_definitions=False)
    for rule in wire.rules:
        statement = rule.statement
        if (
            isinstance(statement, Compare)
            and isinstance(statement.left, T.Operator)
            and statement.left.head == "D"
            and isinstance(statement.left.args[0], S.Apply)
        ):
            point = statement.left.args[0].args[0]
            arguments = point.items if isinstance(point, T.Tuple) else (point,)
            argument = arguments[sort.coordinates.index(coordinate)]
            if statement.left.subs == (T.Var(S.variable_identity(argument)),):
                return rule
    return None


def _requires_derivative(stage, field, coordinate):
    """Whether a line reads the derivative of the continuation input `field`
    in `coordinate`."""
    if not any(sort.identity == field for sort in continuation_inputs(stage).values()):
        return False
    ctx = StageNames(stage)
    for definition in stored(stage, "definitions").values():
        if definition.kind != "line":
            continue
        block = definition.identity.block
        for node in term_nodes(definition.equations):
            if not derivative_term_of_field(node) or node.subs[0].name != coordinate.field:
                continue
            symbol = node.args[0].symbol
            at = getattr(symbol, "when", None)
            if ctx.resolve(symbol.name, block, getattr(at, "side", None)) == field:
                return True
    return False


def _function_read(identity, coordinates=()):
    """The read of the supplied function of the variable `identity`, or of
    its derivative in `coordinates`, as a caller writes it:
    `stage.dcsn["c"].func`, or `stage.dcsn["V"].d["m"].func` for the
    derivative in `m`."""
    steps = "".join(f'.d["{point.field}"]' for point in coordinates)
    return f'stage.{identity.perch}["{identity.field}"]{steps}.func'


def supplied_object(stage, key, where, *, supplied_under=None):
    """The object supplied to `stage` under the stored key `key`, `(reading,
    identity, coordinates)`; refused, naming `where`, where none was supplied
    or it was discarded. Where `supplied_under` is a read as a caller writes
    it, the refusal of an object never supplied also names the call that
    supplies the object and its key: `stage.supply` with that read as the
    key, and for a stage at a position of a trellis, which `stage.supply`
    refuses, `supply_trellis` with the key `(period, stage key, read)` of
    that position, `(0, "buffer_stock", stage.cntn["V"].func)`."""
    held = stage._attachments
    if key in held.get("discarded", ()):
        refuse_supplied(stage, where, "The supplied numerical object at this item was discarded.")
    if key not in held.get("objects", {}):
        message = "No numerical object was supplied at this item."
        if supplied_under is not None:
            position = stage.provenance.get("position")
            if position is None:
                call, under = "stage.supply", supplied_under
            else:
                call = "supply_trellis"
                under = f'({position["h"]}, "{position["key"]}", {supplied_under})'
            message += f" The object is supplied by {call}, with {under} as the key."
        refuse_supplied(stage, where, message)
    return held["objects"][key]


def function_status(stage, identity):
    """The attachment status of the function of `identity`: `filled`,
    `discarded` or `never supplied`."""
    key, held = ("func", identity, None), stage._attachments
    if key in held.get("discarded", ()):
        return "discarded"
    return "filled" if key in held.get("objects", {}) else "never supplied"


def refuse_supplied(stage, where, message):
    """Refuse a missing or inadmissible supplied object under the rule
    `supplied-result`."""
    origin = stage.provenance.get("origin")
    raise ConstructionError(
        message, stage=stage.name, file=origin, address=where, rule="supplied-result"
    )
