"""The wire table of a stage and the wiring of a graph by the identities of
its wires.

`WireTable` reads one stage, the working stage while it is constructed or a
stage version, with its construction table. `connect` is the one wiring of
every graph of the semgraph.
"""

from __future__ import annotations

import copy
import weakref
from typing import NamedTuple

from discopy.frobenius import Ty

from bellman.distributions.families import (
    EXPONENTIAL,
    FAMILY_ARGUMENTS,
    OPERATIONS,
    is_law_expression,
)
from bellman.fold.block_lines import (
    block_direction,
    blocks,
    header_wire_sorts,
    is_node,
    node_address,
    parameter_sets,
    perches_of,
    wire_sorts,
)
from bellman.fold.conditions import parameters_named
from bellman.fold.stage_names import branches_of, lines_of
from bellman.fold.wire_terms import wires_read
from bellman.native.hypergraphs import BellmanHypergraph
from bellman.native.identity import Identity, piece_identity
from bellman.native.labels import function_field
from bellman.native.records import Sort, with_identity
from bellman.refusals import NotConstructed
from bellman.syntax import terms as T
from bellman.syntax.vocabulary import AUXILIARY, BACKWARD_ROLES, VALUE

# --- the wire table ---

# the roles of the fields that are bound arguments of the functions of the
# backward builders graph, not wires
BOUND_ROLES = ("state", "shock")
# the operator kinds of a forward builder, which the rows of a backward builder
# leave out
MEASURE_KINDS = ("PolicyInsertion", "Pushforward", "ShockDraw")


class WiredRow(NamedTuple):
    """One row of a builder's operators with the identities of the wires it
    reads and writes, in order: an entry of `WireTable.rows`."""

    row: object
    inputs: tuple
    outputs: tuple


class WireTable:
    """The wire table of one stage, read from the stage and its construction
    table: the sort of every wire, the blocks with the direction of each, and
    the rows and the inputs and outputs of each builder. The functions of
    `initial_diagrams.py` and `builders_graphs.py` build the graphs and their
    grains from it, each taking the table as its first argument, `wires`."""

    def __init__(self, stage, table):
        # The wire table is kept in the cache of the version it was made from,
        # so a strong reference here would keep that version alive for as long
        # as the table lives; the reference is weak, so that the version is
        # collected when its last other reference goes. A version made from
        # that one holds the table `for_version` makes, whose reference names
        # it.
        self._stage, self.table = weakref.ref(stage), table
        self.name = stage.name
        self.ports = header_wire_sorts(stage)  # the sort of every field and shock wire
        # every wire's sort, the local aliases included; a produced wire's is
        # added when asked for
        self.sorts = wire_sorts(stage)
        self.parameter_sets = parameter_sets(stage)
        self.roles = {}
        self.blocks, self.refusal = (), None
        try:
            self.blocks = tuple(blocks(stage))
        except NotConstructed as error:
            self.refusal = error
        self.direction, self.refusals = {}, {}
        for box in self.blocks:
            try:
                self.direction[box.name] = block_direction(stage, box, self.ports)
            except NotConstructed as error:
                self.refusals[box.name] = error
        self.box_of = {box.name: box for box in self.blocks}
        # the policy builders: the backward blocks whose outputs are controls
        self.policy_blocks = {
            box.name
            for box in self.blocks
            if any(self.declared_role(ob.identity) == "control" for ob in box.cod.inside)
        }
        self.initial = None
        self.nodes = {}  # block -> {node address: its line addresses}
        for box in self.blocks:
            groups = {}
            for holder, record in lines_of(stage, box):
                if is_node(holder):
                    groups.setdefault(node_address(holder), []).append(record.address)
            self.nodes[box.name] = groups
        # the row that writes each wire: a row of the table, else a row of a
        # closed sub-builder
        self.produced = {o: op for op in table.primitive_rows for o in op.outputs}
        for rows in dict(table.sub_builder_rows).values():
            for op in rows:
                for o in op.outputs:
                    self.produced.setdefault(o, op)
        # the wire that an Evaluation writes from each of its inputs, at the
        # place of that input
        self.evaluated = {
            read: written
            for op in self.produced.values()
            if op.kind == "Evaluation" and len(op.inputs) == len(op.outputs)
            for read, written in zip(op.inputs, op.outputs)
        }
        # the wires that an Argmax reads as its objective
        self.objectives = {
            op.inputs[0] for op in self.produced.values() if op.kind == "Argmax" and op.inputs
        }
        # the wires whose functions take a set of values at each point
        self.correspondences = correspondence_wires(table.primitive_rows)

    def for_version(self, stage, copier):
        """This wire table for `stage`, a version holding the records of the
        one it was made from: every entry made by `copier`, the tables it
        fills as it is read rebuilt as tables of its own, and the weak
        reference naming `stage`. `copier` is the copier of the walk of
        `hypergraphs.copy_native` that made `stage`, so that the entries refer
        to its objects, or the identity where `replace_stage` gave `stage` the
        same records."""
        made = object.__new__(WireTable)
        made.__dict__.update(
            {
                name: _rebuilt(value, copier)
                for name, value in vars(self).items()
                if name != "_stage"
            }
        )
        made._stage = weakref.ref(stage)
        return made

    @property
    def stage(self):
        """The stage this wire table was made from, refused once that stage
        has been collected."""
        stage = self._stage()
        if stage is None:
            raise ReferenceError(
                f"the rendering of the stage {self.name!r} outlived the version it was made from"
            )
        return stage

    # --- the sorts of the wires ---

    def carries_correspondence(self, identity):
        """Whether the function a wire carries takes a set of values at each
        point of its domain, a correspondence `Xa ⇉ ℝ₊₊`, and not one value
        (`correspondence_wires`)."""
        return identity in self.correspondences

    def tensor_of_sorts(self, identities):
        """The DisCoPy type of ordered wires: the tensor of their sorts."""
        return Ty(*(self.sort_of(i) for i in identities))

    def sort_of(self, identity):
        """The sort of a wire: a field's own sort, or the sort of a wire a row
        writes, made once. A function wire carries the role of the value it
        carries and is free in the bound coordinates of the row that writes it
        (`arguments`); a declared input function, which no row writes, is free
        in the states of its perch, and a branch value in the fields of its
        branch, the section its pullback composes with; a measure wire carries
        a measure at its perch."""
        if identity in self.sorts:
            return self.sorts[identity]
        producer = self.produced.get(identity)
        arguments = tuple(getattr(producer, "arguments", ()))
        if identity.kind in ("function", "choice") and identity.perch is not None:
            sort = self._function_sort(identity, producer, arguments)
        elif identity.kind == "measure":
            sort = Sort(identity, "measure", perch=identity.perch, role="measure")
        elif identity.kind == "measure-with-shock":
            sort = Sort(identity, "measure", role="measure")
        elif identity.is_result:
            sort = self._result_sort(identity, producer, arguments)
        else:
            sort = Sort(identity, "field", role="derived")
        self.sorts[identity] = sort
        return sort

    def _function_sort(self, identity, producer, arguments):
        """The sort of a function wire at a perch, with the role of the
        variable it carries and the declared set of the field it carries
        (`field_of`)."""
        declared = self.ports.get(function_field(identity))
        field = declared or self.field_of(identity.stage, identity.perch, identity.field)
        if declared is not None and declared.role in BACKWARD_ROLES and identity.mark is None:
            arguments = declared.coordinates
        elif producer is None:
            arguments = self.perch_states(identity.perch)
        role = self.role_of(identity)
        return Sort(
            identity,
            "function",
            perch=identity.perch,
            role=role,
            domain=field.domain if field is not None else None,
            coordinates=arguments,
            constant=field.constant if field is not None else False,
            # the coordinates in which the writing Evaluation records a stated
            # derivative of the value: the entries whose
            # line names this wire's value, and no entry of another value
            # the Evaluation writes
            derivatives=tuple(
                entry[0]
                for entry in getattr(producer, "derivatives", ())
                if entry[4] == identity
            ),
        )

    def _result_sort(self, identity, producer, arguments):
        """The sort of a result wire: a control of the same name where a policy
        builder writes it, else a function with the role `role_of` gives."""
        field = next(
            (
                field
                for field in self.ports.values()
                if producer is not None
                and producer.builder in self.policy_blocks
                and field.identity.field == identity.field
                and field.role == "control"
            ),
            None,
        )
        return Sort(
            identity,
            "function",
            role=field.role if field else self.role_of(identity),
            perch=field.perch if field else None,
            domain=field.domain if field else None,
            coordinates=arguments,
        )

    def field_of(self, stage_name, perch, name):
        """The sort of the field a function wire carries: the field at the
        wire's perch, else the field of that name at another perch, whose
        function a policy line defines at the wire's perch (`c[>]`, the
        candidate control on the saving grid; `m_d[>]`, the resources there);
        None for a local name."""
        field = self.ports.get(Identity("field", stage=stage_name, perch=perch, field=name))
        if field is None:
            field = next(
                (
                    sort
                    for identity, sort in self.ports.items()
                    if identity.field == name and sort.role != "shock"
                ),
                None,
            )
        return field

    def role_of(self, identity):
        """The role of a produced function wire: the role of the variable it
        carries, or of the variable whose function an Evaluation writes from
        it, or else the role of the wires that the row producing it reads,
        read back to a variable: the value where it reads a value, else the
        auxiliary where it reads one. An objective that reads either is a
        value. A name a policy line defines at a perch that no header
        declares, `c_save[>]`, carries no role, and the function of a local
        auxiliary variable gives its role to no other wire."""
        if identity in self.roles:
            return self.roles[identity]
        field = self.ports.get(identity) or self._evaluated_variable(identity)
        named = False
        if field is None:
            if identity.kind in ("function", "choice") and identity.perch is not None:
                named = True
                # the variable a line of a block writes at the perch has the
                # role `aux`, whatever field of its name another perch holds
                field = self.sorts.get(function_field(identity)) or self.field_of(
                    identity.stage, identity.perch, identity.field
                )
        producer = self.produced.get(identity)
        if field is not None:
            role = field.role
        elif named and producer is not None and producer.builder in self.policy_blocks:
            role = None
        else:
            self.roles[identity] = None  # a cycle reads as no role
            found = {
                self.role_of(i)
                for i in self._value_reads(identity, producer)
                if not self._is_local_auxiliary(i)
            }
            role = next((r for r in BACKWARD_ROLES if r in found), None)
            if role is not None and identity in self.objectives:
                role = VALUE
        self.roles[identity] = role
        return role

    def _evaluated_variable(self, identity):
        """The sort of the declared variable sent backward whose function an
        Evaluation writes from the result `identity`; None for any other
        wire."""
        written = self.evaluated.get(identity)
        declared = self.ports.get(function_field(written)) if written is not None else None
        return declared if declared is not None and declared.role in BACKWARD_ROLES else None

    def _is_local_auxiliary(self, identity):
        """Whether `identity` is the function wire of a local auxiliary
        variable, one that a line of a block defines at a perch and no header
        lists: `c[>]` of the endogenous grid method. The result wire of an
        operation is the function wire of no variable."""
        variable = function_field(identity)
        if variable == identity or variable in self.ports:
            return False
        sort = self.sorts.get(variable)
        return sort is not None and sort.role == AUXILIARY

    def _value_reads(self, identity, producer):
        """The wires whose roles give the role of `identity`, a wire `producer`
        writes: the inputs of the row, or of the result's own component."""
        reads = getattr(producer, "inputs", ())
        kind = getattr(producer, "kind", None)
        if (
            kind == "Aggregation"
            and identity in producer.outputs
            and len(producer.maps) == len(producer.outputs)
        ):
            # an aggregation has one map per output, and each output's role is
            # the role of the wires its own map reads, not of every input of
            # the box
            return wires_read(producer.maps[producer.outputs.index(identity)]) or reads
        if kind == "Pullback" and identity in producer.outputs and not producer.unknowns:
            position = producer.outputs.index(identity)
            return producer.inputs[position:position + 1]
        if kind in ("Expectation", "Evaluation") and identity in producer.outputs:
            # one kernel applied to several functions writes one result for each
            # function it reads, in the order of the functions, so a result's
            # role is the role of the input at its own place and not the union
            # over the box's inputs; otherwise the merged box of the primitive
            # grain would record no role for a wire the other grains carry with
            # its own role
            functions = [
                wire
                for wire in producer.inputs
                if self.role_of(wire) in BACKWARD_ROLES and not self._is_local_auxiliary(wire)
            ]
            if len(functions) == len(producer.outputs):
                return (functions[producer.outputs.index(identity)],)
        return reads

    # --- the rows of a builder and its inputs and outputs ---

    def rows(self, direction, closed=False):
        """(block, [`WiredRow`]) per builder of that direction, in source
        order; with ``closed`` the rows of a backward block with its
        sub-builders closed."""
        out = []
        for box in self.blocks:
            block = box.name
            if block in self.refusals:
                raise self.refusals[block]
            if self.direction[block] != direction:
                continue
            out.append(
                (
                    box,
                    self._forward_rows(box)
                    if direction == "forward"
                    else self._backward_rows(block, closed),
                )
            )
        return out

    def _forward_rows(self, box):
        """The rows of a forward builder, each on the measure wires it reads
        and writes."""
        rows = []
        # each measure wire is a distinct measure on its own coordinates: the
        # states of the source perch, then the control the policy inserts, then
        # each shock an extension adds, parents first; the push-forward through
        # g gives the measure on the states of the target perch
        perch_from, perch_to = perches_of(box, self.ports)
        current = Identity("measure", stage=self.name, perch=perch_from)
        coordinates = self.perch_states(perch_from)
        self.add_measure_sort(current, perch_from, coordinates)
        for op in self.table.by_builder(box.name):
            if op.kind == "PolicyInsertion":
                # the push-forward at a policy refers to the policy from its
                # insertion box and is wired to it at no level: the box reads
                # the measure alone
                coordinates = coordinates + tuple(op.outputs)
                nxt = Identity("measure", stage=self.name, perch=perch_from, mark="with-policy")
                self.add_measure_sort(nxt, perch_from, coordinates)
                rows.append(WiredRow(op, (current,), (nxt,)))
                current = nxt
            elif op.kind == "ShockDraw":
                self.check_distribution(op)
                coordinates = coordinates + tuple(op.inputs)
                # the extension's output is named by its input and the
                # distribution it extends by, `μ≺⊗P_ψ⊗P_ξ`: the input measure
                # is the owner of the new one
                nxt = Identity(
                    "measure",
                    stage=self.name,
                    perch=perch_from,
                    mark="with-shock",
                    subjects=op.identity.subjects,
                    owner=current,
                )
                self.add_measure_sort(nxt, perch_from, coordinates)
                rows.append(WiredRow(op, (current,), (nxt,)))
                current = nxt
            elif op.kind == "Pushforward":
                rows.append(WiredRow(op, (current,), self.measures_written(box, perch_to)))
        return rows

    def _backward_rows(self, block, closed):
        """The rows of a backward builder on the wires they read and write,
        the forward operators left out."""
        return [
            WiredRow(op, op.inputs, op.outputs)
            for op in self.table.by_builder(block, grain="node" if closed else "primitive")
            if op.kind not in MEASURE_KINDS
        ]

    def perch_states(self, perch):
        """The states of a perch in first-listing order: the coordinates of the
        measure at that perch, one tuple for the builder that ends there and
        the builder that starts there."""
        return tuple(
            identity
            for identity, sort in self.ports.items()
            if sort.perch == perch and sort.role == "state"
        )

    def add_measure_sort(self, identity, perch, coordinates):
        """The sort of a measure wire of the forward builders graph, on
        `coordinates` in order and each once, written into the table's
        sorts."""
        self.sorts[identity] = Sort(
            identity,
            "measure",
            perch=perch,
            role="measure",
            coordinates=tuple(dict.fromkeys(coordinates)),
        )

    def check_distribution(self, op):
        """The check that the distribution the extension `op` extends by is a
        law expression (`is_law_expression`): a call of a family, of an
        operation or of a mixture of `FAMILY_ARGUMENTS`, whose result set is
        declared, or `exp` applied to one; any other call is refused under the
        rule `not-constructed`. A call among the family's arguments does not
        change the family: a `LogNormal` component inside a `Mixture` is an
        argument of the mixture, and the mixture is the family."""
        declaration = next(
            (d for d in self.table.definitions if d.identity == op.distribution), None
        )
        for equation in declaration.equations if declaration is not None else ():
            equation = equation.law if isinstance(equation, T.Law) else equation
            if isinstance(equation, T.Call) and not is_law_expression(equation):
                families = ", ".join(name for name in FAMILY_ARGUMENTS if name not in OPERATIONS)
                operations = ", ".join(OPERATIONS)
                written = (
                    "as `exp` applied to a term that is no law"
                    if equation.fun == EXPONENTIAL
                    else f"with the family {equation.fun!r}, whose result set is not declared"
                )
                raise NotConstructed(
                    f"the forward measures are not constructed: the distribution of "
                    f"{', '.join(i.field for i in op.inputs)} is written {written}; "
                    f"the forward measure "
                    f"is constructed only for the families {families}, for the operations "
                    f"{operations} on a law, and for `exp` applied to a law",
                    stage=self.name,
                    address=(
                        declaration.address
                        if declaration is not None and declaration.address
                        else op.identity
                    ),
                    rule="not-constructed",
                    write=(
                        f"Write the distribution of {', '.join(i.field for i in op.inputs)} with "
                        f"one of the families {families}, with one of the operations "
                        f"{operations} on a law, or with `exp` applied to a law, or read the "
                        f"backward builders graph, which does not use it"
                    ),
                )

    def measures_written(self, box, perch):
        """The measures a forward builder writes at `perch`: one on the states
        of the perch, or, where the builder's lines are read at labels, one on
        each label's continuation fields, `μ_keep≻`."""
        found = branches_of(self.stage, box)
        measures = (
            [
                (Identity("measure", stage=self.name, perch=perch, field=label), fields)
                for label, fields in found
            ]
            if found
            else [(Identity("measure", stage=self.name, perch=perch), self.perch_states(perch))]
        )
        for identity, coordinates in measures:
            self.add_measure_sort(identity, perch, coordinates)
        return tuple(identity for identity, _ in measures)

    def builder_inputs_and_outputs(self, box, direction, rows):
        """The declared inputs and outputs of a builder of that direction,
        then the captures: identities its rows consume that nothing inside
        produces and the declaration does not list."""
        if direction == "forward":
            perch_from, perch_to = perches_of(box, self.ports)
            # the measure alone: the push-forward at a policy answers the
            # measure it reads and the measure it writes
            return (
                (Identity("measure", stage=self.name, perch=perch_from),),
                self.measures_written(box, perch_to),
            )
        declared_inputs = tuple(ob.identity for ob in box.dom.inside)
        declared_outputs = tuple(ob.identity for ob in box.cod.inside)
        if direction == "backward":
            # the value functions of the declared fields, the wires of the
            # backward builders graph (`backward_inputs`, `backward_outputs`)
            declared_inputs = self.backward_inputs(declared_inputs)
            declared_outputs = tuple(dict.fromkeys(self.backward_outputs(declared_outputs)))
        produced = {o for _, _, outs in rows for o in outs}
        consumed = [i for _, ins, _ in rows for i in ins]
        return declared_inputs + captures(consumed, produced, declared_inputs), declared_outputs

    def backward_inputs(self, declared):
        """The declared inputs of a backward builder, or of the backward
        builders graph, as the wires that graph carries: the value function of
        each declared field that is not a state, a shock or a control. A
        state or a shock is a bound argument of the functions, and a control
        the header names is the coordinate at which the block is read."""
        return tuple(
            self.to_function(i)
            for i in declared
            if self.declared_role(i) not in BOUND_ROLES + ("control",)
        )

    def backward_outputs(self, declared):
        """The declared outputs of a backward builder, or of the backward
        builders graph, as the wires that graph carries: the value function of
        each declared field that is not a state or a shock, and for a control
        the policy the policy builder returns."""
        return tuple(
            self.policy_output(self.to_function(i))
            for i in declared
            if self.declared_role(i) not in BOUND_ROLES
        )

    def to_function(self, identity):
        """The function wire at the perch of a variable sent backward or of a
        control, and `identity` itself for any other wire."""
        port = self.ports.get(identity)
        if (
            port is not None
            and port.role in BACKWARD_ROLES + ("control",)
            and port.perch in ("cntn", "arvl", "dcsn")
        ):
            return Identity("function", stage=self.name, perch=port.perch, field=identity.field)
        return identity

    def declared_role(self, identity):
        """The role a field's sort declares, and None for a wire that is no
        field."""
        port = self.ports.get(identity)
        return port.role if port is not None else None

    def policy_output(self, identity):
        """The wire of the policy a policy builder returns for the function
        `identity`, the output of the builder's evaluation with the same field
        name, as distinct from the policy function the builder reads;
        `identity` itself where no such output is. The function of a line
        marked `!node` that writes the same name at another perch, the
        candidate `c[>]`, is not the policy."""
        if identity.kind == "function":
            for row in self.table.primitive_rows:
                if row.kind == "Evaluation" and row.builder in self.policy_blocks:
                    for output in row.outputs:
                        if output.field == identity.field and output.perch in (
                            None,
                            identity.perch,
                        ):
                            return output
        return identity

    # --- the parameters ---

    def parameters(self, direction):
        """The sorts of the parameters the retained terms of the builders of
        that direction name, directly or through the functions they call, in
        order of first appearance (`conditions.parameters_named`): the
        parameters the record of a builders graph lists (`semgraph.record`)."""
        rows = [op for _, rows in self.rows(direction) for op, _, _ in rows]
        return tuple(
            self.parameter_sort(Identity("parameter", stage=self.name, field=name))
            for name in parameters_named(self.stage, rows)
        )

    def parameter_sort(self, identity):
        """The sort of a parameter for a graph's list of the parameters its
        equations name: no wire carries it; its declared set is its
        definition's."""
        if identity not in self.sorts:
            self.sorts[identity] = Sort(
                identity, "field", role="parameter", domain=self.parameter_sets.get(identity.field)
            )
        return self.sorts[identity]


def _rebuilt(value, copier):
    """An entry of a wire table for another version: a container rebuilt of
    its entries, a refusal copied without notes, else made by `copier`."""
    if type(value) is dict:
        return {copier(key): _rebuilt(item, copier) for key, item in value.items()}
    if type(value) in (list, set, tuple):
        return type(value)(_rebuilt(item, copier) for item in value)
    # a caller adds a note naming its own position to the refusal it catches,
    # and the copy begins a list of its own
    if isinstance(value, BaseException):
        made = copy.copy(value)
        made.__dict__.pop("__notes__", None)
        return made
    return copier(value)


def captures(consumed, produced, declared):
    """The captures of a builder or of a builders graph: the identities of
    `consumed`, once each and in order, that nothing of `produced` writes and
    `declared`, the declared inputs, does not list."""
    return tuple(dict.fromkeys(i for i in consumed if i not in produced and i not in declared))


# --- the wires that carry a correspondence ---


def correspondence_wires(rows):
    """The wires, among those `rows` write, whose functions take a set of
    values at each point of their domain, a correspondence, and not one
    value. A relational line written with a clause, `c[>] <= 𝑑𝑢𝑖𝑛𝑣(dV[>]) ⟂
    a >= 0`, admits at each saving every value its clause admits, a segment
    where the bound binds, so the one output of its `Aggregation` carries a
    correspondence (`_admits_a_set`). An `Aggregation` or a `Pullback` that
    maps its inputs pointwise and reads such a wire takes at each point the
    values its map gives at the admitted values, so each of its outputs that
    reads one carries a correspondence too, `m_d[>] = a + c[>]` and
    `𝑐≻ ∘ 𝑔≻`. Any other row whose output is its own unknown, the
    identification and a joint solve among them, answers a set of functions
    of its unknowns and carries none. The rows are read until no wire is
    added, since a row may stand before a row it reads in the table's
    order."""
    rows = tuple(rows)
    found, added = set(), True
    while added:
        added = False
        for op in rows:
            for output in _set_valued_outputs(op, found):
                if output not in found:
                    found.add(output)
                    added = True
    return found


def _admits_a_set(op):
    """Whether a row is the `Aggregation` of a relational line written with a
    clause."""
    return (
        op.kind == "Aggregation"
        and bool(op.unknowns)
        and len(op.outputs) == 1
        and len(op.maps) == 1
        and len(op.equations) == 1
        and isinstance(op.equations[0], T.Slack)
    )


def _set_valued_outputs(op, found):
    """The outputs of a row that carry a correspondence, given the wires
    `found` to carry one."""
    if _admits_a_set(op):
        return tuple(op.outputs)
    if op.unknowns or op.kind not in ("Aggregation", "Pullback"):
        return ()
    if op.kind == "Pullback":
        return tuple(o for o, i in zip(op.outputs, op.inputs) if i in found)
    if len(op.maps) == len(op.outputs):
        return tuple(o for o, term in zip(op.outputs, op.maps) if set(wires_read(term)) & found)
    reads = any(set(wires_read(term)) & found for term in op.maps)
    return tuple(op.outputs) if reads else ()


# --- the wiring of a graph ---


class WiredBox(NamedTuple):
    """A box of a graph with the identities of the wires it reads and writes,
    in the order of its inputs and outputs: an entry `connect` wires."""

    box: object
    inputs: tuple
    outputs: tuple


def connect(wires, boxes, *, inputs, outputs):
    """The hypergraph of the `WiredBox` entries `boxes`, with the inputs
    `inputs` and the outputs `outputs`, wired by identity: one spider per
    identity, to which every input and output of a box and of the graph
    with that identity is joined."""
    spiders = {}

    def spider(identity):
        return spiders.setdefault(identity, len(spiders))

    dom_wires = tuple(spider(i) for i in inputs)
    box_wires = tuple(
        (tuple(spider(i) for i in ins), tuple(spider(o) for o in outs)) for _, ins, outs in boxes
    )
    cod_wires = tuple(spider(o) for o in outputs)
    return BellmanHypergraph(
        dom=wires.tensor_of_sorts(inputs),
        cod=wires.tensor_of_sorts(outputs),
        boxes=tuple(b for b, _, _ in boxes),
        wires=(dom_wires, box_wires, cod_wires),
    )


# the default identity of `named_bubble`: an explicit None stays None
_PIECE = object()


def named_bubble(wires, kind, diagram, name, inputs, outputs, *, data=(), identity=_PIECE):
    """The bubble of the class `kind` named `name` around `diagram`, on the
    sorts of the wires `inputs` and `outputs`, carrying `data` and named by
    `identity`, by default the identity of the piece `name` names."""
    made = kind(
        diagram,
        name=name,
        dom=wires.tensor_of_sorts(inputs),
        cod=wires.tensor_of_sorts(outputs),
        data=data,
    )
    return with_identity(made, piece_identity(name) if identity is _PIECE else identity)


def needed(boxes, outputs):
    """The entries of `boxes` on a path to one of `outputs`, in their order:
    the combined grain starts at the declared outputs and follows the wires
    back, and leaves out a box no output depends on."""
    wanted, kept, changed = set(outputs), [], True
    remaining = list(boxes)
    while changed:
        changed = False
        for entry in list(remaining):
            _, ins, outs = entry
            if any(o in wanted for o in outs):
                kept.append(entry)
                remaining.remove(entry)
                wanted.update(ins)
                changed = True
    order = {id(b): i for i, b in enumerate(boxes)}
    return sorted(kept, key=lambda entry: order[id(entry)])


def wired_boxes(graph):
    """The boxes of a hypergraph as `WiredBox` entries, the identities of
    their input and output wires read from the spiders they sit on."""

    def identity(wire):
        return graph.spider_types[wire].inside[0].identity

    return [
        WiredBox(box, tuple(identity(w) for w in ins), tuple(identity(w) for w in outs))
        for box, (ins, outs) in zip(graph.boxes, graph.box_wires)
    ]


def group_inputs_outputs(members, outside, exported):
    """The inputs and outputs of the bubble around a group of boxes or rows,
    `members`, among the other entries of its graph, `outside`: the wires the
    members read that none of them writes, and the wires they write that an
    entry outside reads or the graph exports (`exported`), or every wire they
    write where none is."""
    produced = {o for _, _, outs in members for o in outs}
    read_outside = {i for _, ins, _ in outside for i in ins} | set(exported)
    inputs = tuple(dict.fromkeys(i for _, ins, _ in members for i in ins if i not in produced))
    written = tuple(dict.fromkeys(o for _, _, outs in members for o in outs))
    return inputs, tuple(o for o in written if o in read_outside) or written
