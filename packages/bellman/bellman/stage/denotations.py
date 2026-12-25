"""What a stage and each of its pieces denote: the dispatch, which reads what a
piece is and answers the record its card prints; the signature of a piece; and
the records themselves, made clause by clause in the order a card prints them.

A record is derived from the constructed stage and is independent of it once
made. Each record is kept for the version it was asked of, and so are the
identities each term of a record reads and the objects each identity reaches:
a version is immutable, so a card printed again is printed from the record
made the first time.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Mapping
from dataclasses import replace
from typing import NamedTuple

from discopy.frobenius import Bubble

from bellman.display import sheets
from bellman.display.cards import (
    AuthoredCard,
    BlockDenoted,
    Composite,
    Declared,
    DefinitionCard,
    Denoted,
    ImageAtPoint,
    ImageByName,
    ImageSet,
    KernelClause,
    MethodClause,
    OperatorCard,
    Piece,
    Rule,
    StageDenotation,
    Statement,
    Textual,
    TitleBlock,
    Wire,
)
from bellman.display.printed_records import SIDE_WORDS, Signature
from bellman.fold.block_lines import (
    block_coordinates,
    blocks_of,
    doc_lines,
    field_role,
    header_wire_sorts,
)
from bellman.fold.derived_parameters import derived_values
from bellman.fold.stage_names import StageNames, branches_of
from bellman.fold.wire_terms import term_nodes
from bellman.native.hypergraphs import Block
from bellman.native.identity import Identity, box_identity, piece_identity
from bellman.native.labels import (
    box_label,
    function_name,
    is_wiring,
    italic,
    value_aggregations_of,
)
from bellman.native.predicates import Compare
from bellman.native.records import DEFINITION_KIND_WORDS, Definition, typing_text
from bellman.native.versions import kept_answer, stored
from bellman.refusals import METHOD_CONDITIONS, NotConstructed, TargetError
from bellman.stage.boxes import (
    box_obligations,
    boxes_inside,
    builder_rows_of,
    methods_bound_within,
    methods_of_line,
    methods_within,
    piece_and_place,
    piece_named,
    row_at,
    row_of,
)
from bellman.stage.builder_pairs import arrow, builder_pairs
from bellman.stage.carriers import (
    coordinate_domain,
    declared_set_term,
    definition_kernel,
    definition_type,
    perch_states_of_constant,
    policy_carrier,
    product,
    wire_type,
)
from bellman.stage.defining_expressions import (
    bound_point,
    declared_statement,
    definition_expression,
    definition_measure,
    distribution_symbol,
    law_outputs_read,
    law_outputs_rule,
    observable_set,
    observable_set_rule,
    operator_expression,
    section_identity,
    term_by_reference,
    wire_expression,
    wire_name,
    wire_residual_rules,
    wire_rules,
)
from bellman.stage.grains import (
    ApplicationOrder,
    answering_row,
    answers_function_set,
    block_id_of,
    chain_order,
    derived_graph_at_grain,
    graph_of,
    graph_refusal,
    is_relation,
    kind_of,
    pieces_in_dependency_order,
    stored_graph_name,
    wire_table,
)
from bellman.stage.inventory import address_of, block_arrow, direction_entries
from bellman.stage.kernel_records import (
    aggregator_kernel,
    kernel_record,
    law_of_motion_kernel,
)
from bellman.stage.kernels import affine, conditioning, coordinates_of, integrated_shocks
from bellman.stage.levels import source_texts
from bellman.stage.places import block_box, components_of_box
from bellman.stage.stage_answers import descriptions, obligations, source_spans, variables
from bellman.stage.term_operations import reference_term, tuple_term
from bellman.syntax import terms as T
from bellman.syntax.source import to_source
from bellman.syntax.vocabulary import ARRIVAL, BACKWARD_ROLES, CONTINUATION, DECISION
from bellman.typing import typed_expressions as S
from bellman.typing.primitive_definitions import primitive_definition
from bellman.typing.typed_expressions import WireType

# --- the answers kept for the version ---


def _kept_for(stage, key, held, compute):
    """The answer `compute` gives, kept for this version under `key` and the
    `id` of each object of `held`."""
    # each object is kept beside its answer, so that no other object takes its
    # `id`; no key is among `versions.CARRIED`, since a card prints the
    # bindings and the source of its own version
    return kept_answer(stage, key + tuple(id(item) for item in held), lambda: (held, compute()))[1]


# --- the denotation of a stage and of a piece ---


def denotation_of_stage(stage):
    """The stage's backward and forward builders-graph denotations, under those
    two direction names, which `stage.math` answers. A refused direction
    carries its refusal instead. The printed answer is the same mathematical
    record a caller reads, made from the cards of the two graphs, which the
    version keeps.

    See `docs/Bellman-Sym/API/stage/05-piece.md` §1."""

    def compute():
        shown = []
        for word in ("backward", "forward"):
            held = graph_refusal(stage, "builders", word)
            if held is not None:
                # the graph answers the record whose printed form is its
                # REFUSED sheet, and the stage's own answer is one line that
                # names the rule and points to GRAPHS
                shown.append((word, f"refused under {held.diagnostic['rule']}; see GRAPHS"))
                continue
            try:
                shown.append((word, denotation_of_graph(stage, level="builders", direction=word)))
            except NotConstructed as refusal:
                shown.append((word, str(refusal)))
        return with_definitions_and_source(
            stage,
            StageDenotation(
                directions=tuple(shown), stage=stage.name, conditions=tuple(obligations(stage))
            ),
        )

    return compute()


def card(stage, box):
    """The printed card of a box or a definition of this version, as a string:
    the title block of the piece and, beneath it under no
    label, the statement of what it denotes. It is the printed form of the
    record `math` answers, `str(denotation_of(stage, box))`, and is
    the implementation beneath the card, bound as no method of the stage.

    `box` is a box or a definition record of this version, or the unambiguous
    name of one; a box or record of another version, a name that names nothing
    and an ambiguous name are refused as `TargetError`. Computed from the
    retained definitions and the native graphs; the record is kept for the
    version, and the card is printed from it at each call."""
    return str(denotation_of(stage, box))


def denotation_of(stage, box):
    """What one box or definition of this version denotes, as the record
    whose printed form is its card: an `OperatorCard` for a
    primitive operator, a `Composite` for a builder or a sub-builder, an
    `AuthoredCard` for a block, an authored line or an initial diagram, and
    a `DefinitionCard` for another record of the definitions table. Every
    handle's `math` and `__str__` pass through this function or through
    the one for its own level."""
    derived = derived_graph_at_grain(stage, box)
    if derived is not None:
        return denotation_of_builder(stage, box)
    target, entry = piece_and_place(stage, box)
    if isinstance(target, Definition):
        return denotation_of_definition(stage, target)
    if isinstance(target, Bubble):
        return (
            denotation_of_block(stage, target)
            if isinstance(target, Block)
            else denotation_of_builder(stage, target)
        )
    if kind_of(target) is None:
        return denotation_of_definition(stage, stored(stage, "definitions")[target.name], target)
    return denotation_of_operator(stage, target, entry)


def denotation_of_operator(stage, box, entry=None):
    """What a primitive operator denotes, as the `OperatorCard` record:
    the mapping with its image, the typed wires, the
    feasibility, the kernel with the statements it denotes and the objects
    they denote, the hypotheses, the conditions and, on a methodized version,
    the method bound within the piece. The record's printed form is the
    piece's card, and `operator_card` builds it."""
    if entry is None:
        # the place the box stands in, as `card` resolves it: a box of two
        # folds is read at the grain its own card names
        box, entry = piece_and_place(stage, box)
    return operator_card(stage, box, placement=entry)


def denotation_of_builder(stage, box):
    """What a builder or a sub-builder denotes, as the `Composite` record,
    built by `_composite` from its pieces' own records and
    the wiring; kept for the version by the bubble."""

    def compute():
        return _composite(
            stage,
            box_signature(stage, box),
            list(boxes_inside(box)),
            holder=box.name,
            header=_header_of_bubble(stage, box),
            coordinate=_coordinate_answer(stage, _card_coordinate_names(stage, box)),
            title=_title_of_bubble(stage, box),
            bound=methods_within(stage, box),
            # the lines marked `!doc` of the block are the conditions on the
            # constructed output, held on `doc` and printed there, not among
            # the conditions
            doc=_declared(stage, box.name),
            conditions=tuple(box_obligations(stage, box)),
            declarations=_declarations(stage, box.name),
            free=(),
        )

    return _kept_for(stage, ("builder card",), (box,), compute)


def denotation_of_block(stage, box):
    """What a block or a sub-block of an initial diagram denotes, as the
    `AuthoredCard` record: its typed wires, its authored
    lines with their file positions, its header, the control it is read at,
    the method clause and the conditions; kept for the version by the
    bubble. The statements are the lines the box holds
    (`_statements_of_block`), each read as `denote_line` reads it."""

    def compute():
        signature = box_signature(stage, box)
        statements = []
        for address in _statements_of_block(stage, box):
            record = stored(stage, "definitions")[address]
            doc = _WORDS["doc"] in (getattr(record, "tags", ()) or ())
            statements.append(_line_statement(stage, address, doc=doc, no_wire=doc))
        return with_definitions_and_source(
            stage,
            AuthoredCard(
                kind="block",
                inputs=_card_wires(stage, signature.inputs),
                outputs=_card_wires(stage, signature.outputs),
                statements=tuple(statements),
                tags=tuple(held.address for held in statements if held.doc),
                header=_header_of_bubble(stage, box),
                coordinate=_coordinate_answer(stage, _coordinate_sorts(stage, box)),
                method=_method_clause(stage, methods_within(stage, box)),
                conditions=tuple(box_obligations(stage, box)),
                title=_title_of_bubble(stage, box),
            ),
        )

    return _kept_for(stage, ("block card",), (box,), compute)


def _record_stamp(kind):
    """The word of a record's kind in capitals, as the stamp of a sheet prints
    it, `BLOCK LINE` for an authored line."""
    return "BLOCK LINE" if kind == "line" else DEFINITION_KIND_WORDS.get(kind, kind).upper()


def denotation_of_definition(stage, definition, box=None):
    """What one record of the definitions table denotes: the `AuthoredCard`
    record of an authored line, and the `DefinitionCard` of a set, a parameter,
    a function, a correspondence, a distribution, a law of motion or a value
    aggregator. `box` is the line box the record is read at,
    where the record is reached as a box of an initial diagram. Kept for the
    version by the record and the box."""
    return _kept_for(
        stage,
        ("definition card",),
        (definition, box),
        lambda: (
            denote_line(stage, definition, box)
            if definition.kind == "line"
            else typing_card(stage, definition)
            if definition.kind == "typing"
            else definition_card(stage, definition)
        ),
    )


def denotation_of_graph(stage, *, level=None, direction=None, grain="builder"):
    """What a graph denotes: for a builders graph the `Composite` record,
    holding its pieces' own records in their order of application and, on the
    backward graph, the free name the notation cannot carry; for an initial
    diagram the `AuthoredCard` record of its blocks; and for a graph the
    construction refused the record whose printed form is the REFUSED sheet.
    Kept for the version by the level, the direction and
    the grain as they are written."""

    def compute():
        refusal = graph_refusal(stage, level, direction)
        if refusal is not None:
            return denote_refusal(stage, level, direction, grain, refusal)
        if level == "initial":
            return denote_diagram(stage, level, direction, grain)
        held = graph_of(stage, level, direction, grain)
        signature = graph_signature(stage, level=level, direction=direction, grain=grain)
        inside = [part for part in held.boxes if not is_wiring(part)]
        return _composite(
            stage,
            signature,
            inside,
            holder=None,
            header=(),
            coordinate=(),
            title=graph_title(stage, level, direction, grain),
            bound=methods_within(stage, inside),
            doc=(),
            conditions=tuple(obligations(stage)),
            declarations=(),
            free=(
                _free_name(stage, inside) if (level, direction) == ("builders", "backward") else ()
            ),
        )

    return _kept_for(stage, ("graph card", level, direction, grain), (), compute)


# --- the signature of a piece ---


def box_signature(stage, box):
    """The inputs and the outputs of one box, as the `Signature` record,
    read from the sorts of its wires. One function serves
    `signature()` at both levels of the navigation, a bubble and a primitive
    box. A bubble is a builder, a block or a sub-builder: a
    block of an initial diagram answers with its field wires, the control it is
    read at among none of them, and the builder of the same name answers with
    the wires of its own graph, functions or measures. A primitive box's
    answer prints the value bundles as bundles:

        in          (𝑉∼, 𝑑𝑉∼) : (m_d : Xm, c : ℝ₊₊) → [−∞, ∞) × (0, ∞]
        out         (𝑉∼, 𝑑𝑉∼) : (m_d : Xm) → [−∞, ∞) × (0, ∞]

    so that a reader sees that the two wires are one object into a product and
    does not assemble that from the card's `wire in` and `wire out` lines. A
    decision builder's signature is the signature of the operator at the
    policy, and a box held at a policy names the policy on its `applies` and
    `operator` lines and on no line of its signature; the policy is typed on
    the output of the policy builder. After the field component stand the
    components typed at the piece: a builder's or a block's own,
    `policy.method : !egm`, and a primitive operator's, the Evaluation's
    with the object each is typed for.

    Each wire's identity stands on the record, not on the printed line. A
    primitive operator's lines are set as its card sets them under
    DENOTATION, so that `str(signature())` is that contiguous block of
    `str(math)`. A bubble's and a line's are set as `Signature.__str__`
    of `display/printed_records.py` sets the same entries."""
    if isinstance(box, Bubble):
        components = tuple(
            (place.address, held) for place, held in components_of_box(stage, box.name)
        )
    else:
        components = tuple(methods_within(stage, box).items())
    return Signature(
        wire_records(stage, box.dom.inside, with_definitions=False),
        wire_records(stage, box.cod.inside, with_definitions=False),
        components,
    )


def graph_signature(stage, *, level, direction=None, grain="builder"):
    """The inputs and the outputs of one graph, as the `Signature` record.
    An input the source supplies among the stage's declared
    inputs is listed by its type alone; an input some builder consumes that
    nothing produces and no header declares carries the words `supplied by no
    builder`. In the backward builders graph every input and output is a
    function; a state, a control or a shock is a bound argument of those
    functions and is not listed. The policy is an output of the backward graph,
    written by the policy builder, and is an input of no graph."""
    graph = graph_of(stage, level, direction, grain)
    level, direction = stored_graph_name(level, direction)
    inputs, outputs = tuple(graph.dom.inside), tuple(graph.cod.inside)
    declared = getattr(stored(stage, "initial"), direction if level == "initial" else "backward")
    declared_in = {ob.identity for ob in declared.dom.inside}
    if (level, direction) == ("builders", "backward"):
        declared_in = {
            Identity("function", stage=stage.name, perch=i.perch, field=i.field)
            if field_role(stage, i) in BACKWARD_ROLES
            else i
            for i in declared_in
        }
    if (level, direction) == ("builders", "forward"):
        declared_in = {
            p.identity for p in inputs if p.role == "measure"
        }  # the measure no forward builder produces
    given = tuple(
        Wire(
            wire.name,
            wire.identity,
            wire.sort,
            mathematical_type=wire.mathematical_type,
            note="" if wire.identity in declared_in else "supplied by no builder",
            controls=wire.controls,
            rules=wire.rules,
            residuals=wire.residuals,
            perch_states=wire.perch_states,
        )
        for wire in wire_records(stage, inputs, with_definitions=False)
    )
    return Signature(given, wire_records(stage, outputs, with_definitions=False))


# --- the records a card prints ---

# the operator kinds in the terminology's words, as the
# stamp of a sheet prints them
_KIND_STAMP = {
    "ShockDraw": "SHOCK DRAW",
    "PolicyInsertion": "POLICY INSERTION",
}


# The words of a card this module reads by their keys.
_WORDS = {
    # the words an authored piece's card carries
    "doc": "!doc",
    "rule": "rule",
    "address": "address",
    "reason": "reason",
    "no rule": "no rule named",
    "of": "of",
    "none": "none",
    "no value input": "no value input",
}


def operator_card(stage, box, *, placement=None):
    """The operator's expression, typed data and existing stage conditions,
    read at the row that produced the box at `placement`, the `Place` its card
    names, and where no place is given at the row of the place the box stands
    at (`boxes.row_of`); kept for the version by the box and by the level and
    the grain of the place."""

    def compute():
        row = row_of(stage, box) if placement is None else row_at(stage, box, placement)
        ins, outs = tuple(box.dom.inside), tuple(box.cod.inside)
        kind = box_identity(box).kind
        expression = operator_expression(stage, box, row)
        body = expression.body if isinstance(expression, S.Lambda) else expression
        if isinstance(expression, S.Lambda) and len(expression.bindings) == 1:
            names = tuple(T.Sym(T.Constant(sort.identity)) for sort in ins)
            argument = names[0] if len(names) == 1 else T.Tuple(names)
            body = S.substitute(body, {expression.bindings[0][0].identity: argument})
        image = (
            ImageAtPoint(body)
            if isinstance(body, S.Lambda)
            else ImageSet(body)
            if isinstance(body, T.Comprehension)
            else ImageByName(body)
        )
        kernel = _kernel_clause(stage, row)
        conditions = card_conditions(tuple(box_obligations(stage, box)))
        inputs, outputs = wire_records(stage, ins), wire_records(stage, outs)
        return with_definitions_and_source(
            stage,
            OperatorCard(
                kind=kind,
                policies=tuple(_policies_within(stage, box)),
                inputs=inputs,
                outputs=outputs,
                image=image,
                feasible=(),
                affine=_affine_text(stage, box, row),
                kernel=kernel,
                required=(),
                coordinate=_coordinate_answer(stage, _card_coordinates(stage, box, row)),
                conditions=conditions,
                method=_method_clause(stage, methods_within(stage, box)),
                title=_title_block(
                    stage,
                    address_of(stage, f"OPERATOR {box.name}"),
                    subtitle=box_label(
                        box, _value_aggregations(stage) if kind == "Aggregation" else frozenset()
                    ),
                    stamp=sheets.stamp("KIND", _KIND_STAMP.get(row.kind, row.kind.upper())),
                    identity=box_identity(box),
                    level=placement.level if placement is not None else "builders",
                    grain=placement.grain if placement is not None else "builder",
                ),
                expression=expression,
                at=_policy_denoted(stage, row.policy, row.identity),
                where=_local_abbreviations(
                    stage, box, row, _referenced_aliases(inputs + outputs, conditions)
                ),
            ),
        )

    # the two parts of the place the record reads: the level and the grain
    # its title names, the grain choosing the fold the row is read from
    place = None if placement is None else (placement.level, placement.grain)
    return _kept_for(stage, ("operator card", place), (box,), compute)


def _value_aggregations(stage):
    """The identities of the value aggregations of the stage, read from its
    backward builders graph at the primitive grain and kept for the version."""
    # an aggregation has one identity at every grain, so the answer serves a
    # box of any grain
    return kept_answer(
        stage,
        "value aggregations",
        lambda: value_aggregations_of(graph_of(stage, "builders", "backward", "primitive")),
    )


def _composite(
    stage,
    signature,
    inside,
    *,
    holder,
    header,
    coordinate,
    title,
    bound,
    doc,
    conditions,
    declarations,
    free,
):
    """The `Composite` record of a builder, a sub-builder or a builders graph,
    built from its pieces' own records and the wiring."""
    # `holder` is the name of the bubble a piece's key is read from, None for a
    # graph
    order = chain_order(inside)
    ordered, order_kind = (
        ApplicationOrder(order, "application")
        if order is not None
        else pieces_in_dependency_order(inside)
    )
    pieces = tuple(
        Piece(piece_named(part, holder), str(box_identity(part)), _record_of(stage, part))
        for part in ordered
    )
    # the policy the builder is at and the local abbreviations its pieces
    # introduce, each once
    policies = tuple(
        dict.fromkeys(
            identity for box in inside for identity in _policy_identities_within(stage, box)
        )
    )
    where = []
    for piece in pieces:
        for item in getattr(piece.record, "where", ()):
            if item not in where:
                where.append(item)
    return with_definitions_and_source(
        stage,
        Composite(
            policies=tuple(
                dict.fromkeys(
                    function_name(identity.field, identity.perch) for identity in policies
                )
            ),
            inputs=_card_wires(stage, signature.inputs),
            outputs=_card_wires(stage, signature.outputs),
            pieces=pieces,
            chain=order is not None,
            order=tuple(piece.key for piece in pieces),
            order_kind=order_kind,
            free=free,
            header=header,
            coordinate=coordinate,
            conditions=conditions,
            method=_method_clause(stage, bound),
            title=title,
            at=_policy_denoted(stage, policies),
            where=tuple(where),
            doc=doc,
            declarations=declarations,
        ),
    )


def _record_of(stage, part):
    """The record of one piece of a composite: its own `OperatorCard` where it
    is a primitive operator, its own `Composite` where it is a bubble."""
    if isinstance(part, Bubble):
        return denotation_of_builder(stage, part)
    return operator_card(stage, part)


def denote_line(stage, definition, box=None):
    """What one authored line of a block denotes (§3.5): its statement with its
    address in the label column and its file position at the right margin, then
    `tags`, the control it is read at where it reads no wire, `describes` and
    `method`."""
    return with_definitions_and_source(
        stage,
        AuthoredCard(
            kind="line",
            statements=(_line_statement(stage, definition.address),),
            tags=_marks(definition),
            coordinate=_coordinate_answer(stage, _line_coordinates(stage, definition, box)),
            describes=descriptions(definition),
            method=_method_clause(stage, methods_of_line(stage, definition)),
            title=_title_block(
                stage,
                address_of(stage, f"LINE {definition.address}"),
                subtitle=f"line of {definition.address.split('.', 1)[0]}",
                stamp=sheets.stamp("KIND", _record_stamp("line")),
                identity=definition.identity,
                level="initial",
            ),
            conditions=_definition_conditions(stage, definition),
        ),
    )


def definition_card(stage, definition):
    """What one record of the definitions table denotes (§3.5): the declaration
    as the file writes it under its own label, the object it denotes as
    `↦ symbol : type := rule` with the rule that constructs it cited by number,
    the descriptions the author wrote, the parameters the declaration names and
    the bindings within the record.

    A declaration cites Appendix C §2.1; a law of motion cites R1 and a value
    aggregator R5, which are the numbers their kernel's clause cites, so that
    the definition card, the operator's card and the listing state one fact one
    way."""
    kind = definition.kind
    denoted = (
        _kernel_denoted(stage, definition)
        if kind in ("g", "G")
        else _declared_denoted(stage, definition)
    )
    return with_definitions_and_source(
        stage,
        DefinitionCard(
            kind=kind,
            statement=_definition_statements(stage, definition),
            denoted=denoted,
            hypotheses=(),
            describes=descriptions(definition),
            conditions=_definition_conditions(stage, definition),
            method=_method_clause(stage, methods_bound_within(stage, {definition.identity})),
            title=_title_block(
                stage,
                address_of(stage, f"DEFINITION {definition.identity}"),
                subtitle=_definition_subtitle(stage, definition),
                stamp=sheets.stamp("KIND", _record_stamp(kind)),
                identity=definition.identity,
                level="definition",
            ),
        ),
    )


def typing_card(stage, definition):
    """What a typing record denotes: the entry as the file writes it under
    its own label, `policy.method : !egm`, and the place and the component
    it types."""
    return DefinitionCard(
        kind=definition.kind,
        statement=Statement(
            definition.identity.address, typing_text(definition), definition.address
        ),
        denoted=(),
        hypotheses=(),
        describes=(),
        conditions=(),
        method=(),
        title=_title_block(
            stage,
            address_of(stage, f"DEFINITION {definition.identity}"),
            subtitle=f"the {definition.identity.field} component of {definition.identity.address}",
            stamp=sheets.stamp("KIND", _record_stamp("typing")),
            identity=definition.identity,
            level="definition",
        ),
    )


def denote_diagram(stage, level, direction, grain):
    """What an initial diagram denotes (§3.5): its `in` wires, one record per
    block, its `out` wires, and the directions of the diagram, which its
    DIRECTIONS section prints. Its card keeps one section per block, the one
    card below the stage that holds more than a statement."""
    graph = graph_of(stage, level, direction, grain)
    signature = graph_signature(stage, level=level, direction=direction, grain=grain)
    return with_definitions_and_source(
        stage,
        AuthoredCard(
            kind="initial diagram",
            inputs=_card_wires(stage, signature.inputs),
            outputs=_card_wires(stage, signature.outputs),
            pieces=tuple(
                Piece(_arrowed(stage, box), box.name, denotation_of_block(stage, box))
                for box in graph.boxes
                if not is_wiring(box)
            ),
            statements=tuple(
                Statement(word, text, "") for word, text in direction_entries(stage, direction)
            ),
            title=graph_title(stage, level, direction, grain),
        ),
    )


def denote_refusal(stage, level, direction, grain, refusal):
    """What a graph the construction refused answers (§2.1): the record whose
    printed form is the REFUSED sheet, holding the rule, the authored item
    responsible with the file and line it was written at, and the sentence the
    refusal states. The stage sheet's GRAPHS section names the same refusal in
    one line."""
    diagnostic = refusal.diagnostic
    written, line = diagnostic.get("file"), diagnostic.get("line")
    statements = [Statement(_WORDS["rule"], diagnostic.get("rule") or _WORDS["no rule"], "")]
    if diagnostic.get("address"):
        # a refusal of a term decoded from a saved AST carries no position and
        # the line holds the address alone
        statements.append(
            Statement(
                _WORDS["address"],
                diagnostic["address"],
                f"{written.rsplit('/', 1)[-1]}:{line}" if written and line is not None else "",
            )
        )
    statements.append(Statement(_WORDS["reason"], refusal.reason, ""))
    return with_definitions_and_source(
        stage,
        AuthoredCard(
            kind="refusal",
            statements=tuple(statements),
            title=graph_title(stage, level, direction, grain),
        ),
    )


# --- the title of a card ---


def _pair_of(stage, block):
    """`cntn → dcsn` for the block id of a backward or a forward builder; `""`
    for a block the mapping does not classify, such as the policy builder."""
    pairs, _, _ = builder_pairs(stage)
    return next(
        (arrow(pair) for pair, boxes in pairs.items() if any(box.name == block for box in boxes)),
        "",
    )


def _title_block(
    stage,
    address,
    *,
    subtitle="",
    stamp="",
    identity=None,
    level="builders",
    direction="",
    grain="builder",
):
    """The title block of a card: its address, subtitle and stamp, and the
    native components of the address, never recovered from display text."""
    keys = ()
    pair = ""
    if identity is not None:
        block = identity.block
        if level != "definition" and block is not None:
            rendering = wire_table(stage)
            direction = (
                "policy"
                if block in rendering.policy_blocks
                else rendering.direction.get(block, direction)
            )
            keys = (block,) + ((identity.key_within(block),) if identity.key_within(block) else ())
            # the pair is the builder's identity, so every title at the
            # builders level names it by the pair, whatever grain
            if level == "builders":
                pair = _pair_of(stage, block)
    return TitleBlock(
        address=address,
        subtitle=subtitle,
        stamp=stamp,
        stage=stage.name,
        identity=identity,
        level=level,
        direction=direction,
        keys=keys,
        grain=grain,
        pair=pair,
    )


def _title_of_bubble(stage, bubble):
    """The title block of a builder, a sub-builder, a block or a sub-block: its
    address, the stamp of its grain or its wires, and a node's label."""
    derived = derived_graph_at_grain(stage, bubble)
    grain = derived.grain if derived is not None else "builder"
    # the level is read from the box and the kind of its identity, never from
    # a name's text: a nested block, `dcsn_to_cntn.keep`, is a block
    block = isinstance(bubble, Block)
    node = box_identity(bubble).kind == "line"
    word = "BLOCK" if block else "BUILDER"
    address = address_of(
        stage, f"{'SUB-' if node else ''}{word} {bubble.name if node else _arrowed(stage, bubble)}"
    )
    stamp = sheets.stamp("WIRES", "!object") if block else _grain_stamp(grain)
    return _title_block(
        stage,
        address,
        subtitle=box_label(bubble, frozenset()) if node else "",
        stamp=stamp,
        identity=box_identity(bubble),
        level="initial" if block else "builders",
        grain=grain,
    )


def graph_title(stage, level, direction, grain):
    """The title block of a graph's card: its address, with the stamp of its
    grain on a builders graph and of its wires on an initial diagram."""
    word = "BUILDERS" if level == "builders" else "INITIAL DIAGRAM"
    stamp = _grain_stamp(grain) if level == "builders" else sheets.stamp("WIRES", "!object")
    return _title_block(
        stage,
        address_of(stage, f"{direction.upper()} {word}"),
        stamp=stamp,
        level=level,
        direction=direction,
        grain=grain,
    )


def _header_of_bubble(stage, bubble):
    """The authored builder header and its retained file position."""
    if bubble.name not in {box.name for box in blocks_of(stage)}:
        return ()
    return (_authored_header(stage, bubble.name), written_at(stage, bubble.name) or "")


# --- the wires of a card ---


def wire_records(stage, sorts, *, with_definitions=True) -> tuple:
    """The wire answers of `sorts`, in order, each with the carrier `wire_type`
    derives, its controls, its rules and its residual lines; with its defining
    expressions (`expression`, `definition`) unless `with_definitions` is
    False, which a signature passes, since a signature prints no defining
    expression."""
    return tuple(wire_record(stage, sort, with_definitions=with_definitions) for sort in sorts)


def wire_record(stage, sort, *, with_definitions=True, name=None):
    """The mathematical record of a selected native wire."""
    return Wire(
        wire_name(stage, sort) if name is None else name,
        sort.identity,
        sort,
        mathematical_type=wire_type(stage, sort),
        expression=wire_expression(stage, sort) if with_definitions else None,
        definition=wire_expression(stage, sort, expand=True) if with_definitions else None,
        controls=_wire_controls(stage, sort),
        rules=wire_rules(stage, sort),
        residuals=wire_residual_rules(stage, sort),
        perch_states=perch_states_of_constant(stage, sort),
    )


def _card_wires(stage, wires):
    """The wires of a card: each wire of a signature with its annotations,
    controls, rules and residuals kept and its expression and definition
    derived."""
    return tuple(
        Wire(
            wire.name,
            wire.identity,
            wire.sort,
            mathematical_type=wire.mathematical_type,
            note=wire.note,
            expression=wire_expression(stage, wire.sort),
            definition=wire_expression(stage, wire.sort, expand=True),
            controls=wire.controls,
            rules=wire.rules,
            residuals=wire.residuals,
            perch_states=wire.perch_states,
        )
        for wire in wires
    )


def _wire_controls(stage, sort):
    """The controls whose joint policies the set `sort` holds: the unknowns of
    the row that answers it, where that row answers a set of functions."""
    row = answering_row(stage, sort.identity)
    return tuple(row.unknowns) if row is not None and answers_function_set(stage, row) else ()


# --- the kernel of a card ---


def _kernel_clause(stage, row):
    """The definitions and supplied policy data that determine
    this operator."""
    table = stored(stage, "definitions")
    denoted, statements = [], list(_statements_of(stage, row))
    identity, symbol, owner = "", "", ""
    if answers_function_set(stage, row):
        # an argmax or a relation with no explicit side applies no law of
        # motion and no aggregator: the identification, a pullback, composes
        # with none
        word = "relation"
    elif row.kind in ("Pullback", "Pushforward", "Aggregation"):
        spec = kernel_record(stage, row)
        if spec is not None:
            identity, symbol, owner = spec.identity, italic(spec.letter), _spec_owner(spec)
            denoted.append(
                _denoted_definition(
                    stage,
                    table[identity],
                    row,
                    symbol=symbol,
                    cited="R1" if spec.letter == "g" else "R5",
                )
            )
        word = "law of motion" if row.kind != "Aggregation" else "value aggregator"
    elif row.kind in ("Expectation", "ShockDraw"):
        identity = row.identity
        symbol = distribution_symbol(integrated_shocks(stage, row), conditioning(stage, row))
        for reference in row.references:
            if reference in table:
                statements.append(_declared_statement(stage, table[reference]))
        # the law by reference: the declaration the row integrates against,
        # as the distribution's own card holds it first, the one place the
        # law is written; its measure at the written
        # parameters stands on the distribution's own card alone
        for reference in row.references:
            if reference in table and table[reference].kind == "distribution":
                denoted.append(_distribution_denoted(stage, table[reference])[0])
        word = "shock probability distribution"
    else:
        word = "policy" if row.policy else ""
    # the policy the box is at stands on the record's `at`, and the law of
    # motion or the aggregator at that policy on its `where`
    if not word and not statements:
        return None
    return KernelClause(
        kind=word,
        symbol=symbol,
        owner=owner,
        identity=identity,
        statements=tuple(statements),
        denoted=tuple(denoted),
    )


def _spec_owner(spec):
    """The owner of a law of motion or a value aggregator: its defining block,
    with the segment where an aggregation applies one of several."""
    if spec.letter == "g":
        return spec.builder
    whole = Identity("Aggregation", address=spec.builder)
    return spec.builder if spec.segment == whole else f"{spec.builder}, segment {spec.segment}"


def _statements_of(stage, row):
    """The authored lines a kernel denotes, as `Statement` records: the row's
    lines, or the law of motion's equations where the row composes with one."""
    table = stored(stage, "definitions")
    # a derivative line stands at the Evaluation of the value builder that
    # writes the value, so the Evaluation's card quotes it
    written = (
        tuple(getattr(row, "statements", ()))
        + tuple(getattr(row, "properties", ()))
        + tuple(entry[2] for entry in getattr(row, "derivatives", ()))
    )
    addresses = [address for address in written if address in table]
    # the identification, a pullback whose output is its own unknown, composes
    # with no law and denotes its own line
    if (
        row.kind in ("Pullback", "Pushforward")
        and not is_relation(row)
        and getattr(row, "definition", None) in table
    ):
        addresses = [address for address in table[row.definition].equations if address in table]
    return tuple(
        _line_statement(
            stage, address, doc=_WORDS["doc"] in (getattr(table[address], "tags", ()) or ())
        )
        for address in addresses
    )


def _declared_statement(stage, definition):
    """One declaration as a statement a kernel denotes: its label, its text as
    the file writes it, and its file position."""
    written = written_at(stage, definition.address)
    # the address of a record written at the top level is its position, which
    # the span table does not key
    if written is None and not str(definition.address).isdigit():
        written = str(definition.address)
    return Statement(
        _declared_label(definition), _authored_text(stage, definition.address), written or ""
    )


def _declared_label(definition):
    """The label a declaration stands under: the `id` its annotation gives, or
    else its own name, or the subjects its law declares for a distribution."""
    for mark in definition.tags or ():
        if mark.startswith("id="):
            return mark[len("id=") :]
    if definition.identity.field is not None:
        return definition.identity.field
    law = definition.equations[0]
    return ", ".join(getattr(law, "subjects", ())) or str(definition.address)


def _affine_text(stage, box, row):
    """In which value inputs an aggregation is affine, or `no value input`;
    empty for another row or for a relation with no explicit side."""
    if row.kind != "Aggregation" or answers_function_set(stage, row):
        return ""
    inputs = ", ".join(name for name, _ in _value_inputs(stage, box, row))
    if not inputs:
        return _WORDS["no value input"]
    answer = affine(stage, box)
    if isinstance(answer, Mapping):
        held = [output for output, yes in answer.items() if yes]
    else:
        outputs = aggregator_kernel(stage, row).parts.outputs
        held = list(outputs) if answer else []
    return f"{', '.join(held) or _WORDS['none']} {SIDE_WORDS['in']} {inputs}"


def _value_inputs(stage, box, row):
    """The value arguments of an aggregator, each as its name and the wire that
    carries it, in the order of the aggregator's own signature."""
    spec = aggregator_kernel(stage, row)
    held = {sort.identity: sort for sort in box.dom.inside}
    return tuple(
        (spec.shown[spec.index[key]], held[key])
        for key in sorted(spec.index, key=spec.index.get)
        if key in held
    )


# --- the at and where clauses of a card ---


def _policy_denoted(stage, policies, owner=None):
    """The policies a piece or a builder is at, as `Denoted` records: one for
    each, or one for several held together, typed by their joint carrier."""
    policies = tuple(policies)
    rendering = wire_table(stage)
    if len(policies) <= 1:
        return tuple(
            Denoted(
                symbol=wire_name(stage, rendering.sort_of(policy)),
                mathematical_type=wire_type(stage, rendering.sort_of(policy)),
                expression=None,
                cited="",
                identity=policy,
            )
            for policy in policies
        )
    ctx = StageNames(stage)
    coordinates = tuple(rendering.sort_of(policies[0]).coordinates)
    controls = tuple(
        Identity("field", stage=stage.name, perch=policy.perch, field=policy.field)
        for policy in policies
    )
    row = next((op for op in rendering.table.primitive_rows if tuple(op.policy) == policies), None)
    holder = (
        owner
        if owner is not None
        else (row.identity if row is not None else piece_identity(stage.name))
    )
    carrier = policy_carrier(ctx, coordinates, controls, holder)
    # the joint policy is held by its type and its components' feasibility,
    # as one policy is, and by no map
    expression = None
    declarations = tuple(
        dict.fromkeys(
            entry
            for policy in policies
            for entry in wire_type(stage, rendering.sort_of(policy)).declarations
        )
    )
    functions = carrier.base.factors if isinstance(carrier.base, T.Product) else (carrier.base,)
    mathematical_type = WireType(
        (
            "function",
            None,
            coordinates,
            functions[0].domain,
            product(function.codomain for function in functions),
        ),
        carrier,
        declarations,
    )
    return (
        Denoted(
            symbol="(" + ", ".join(function_name(p.field, p.perch) for p in policies) + ")",
            mathematical_type=mathematical_type,
            expression=expression,
            cited="",
            identity=None,
        ),
    )


def _policies_within(stage, box):
    """The policies a box, or a box inside it at any depth, is held at: the row
    of an evaluation or an insertion whose kernel is the policy (§3.4)."""
    return tuple(
        dict.fromkeys(
            function_name(held.field, held.perch)
            for held in _policy_identities_within(stage, box)
        )
    )


def _policy_identities_within(stage, box):
    """The identities of the policies a box, or a box inside it at any depth,
    is held at (§2.2, the field `free`)."""
    if isinstance(box, Bubble):
        return tuple(
            held for part in boxes_inside(box) for held in _policy_identities_within(stage, part)
        )
    rows = [
        row
        for fold in builder_rows_of(stage, block_id_of(box))
        for row in fold
        if row.identity == box.name
    ]
    return tuple(rows[0].policy) if rows else ()


def _free_name(stage, inside):
    """The free name of a backward graph holding an evaluation at a policy and
    a policy builder: its name, reader, identity and writer, or ()."""
    at, writes, identity = None, None, None
    for box in inside:
        held = _policy_identities_within(stage, box)
        if held and at is None:
            at, identity = box_identity(box).block, held[0]
        if any(getattr(sort, "role", None) == "control" for sort in box.cod.inside):
            writes = box_identity(box).block
    if at is None or writes is None or at == writes:
        return ()
    return (function_name(identity.field, identity.perch), at, identity, writes)


def _local_abbreviations(stage, box, row, referenced=()):
    """The `where` entries of a piece: the outputs and sections of the laws of
    motion it reads, and the abbreviations of its builder in `referenced`."""
    # the law of motion and the aggregator at the policy have no abbreviation
    # and no entry: a term reads them written out, `𝑔≻(m_d, 𝑐∼(m_d))`
    outputs, inputs = tuple(box.cod.inside), tuple(box.dom.inside)
    ctx = StageNames(stage)
    rendering = wire_table(stage)
    found = []

    def add(item):
        if item is not None and item not in found:
            found.append(item)

    def abbreviations(held, held_outputs, held_inputs):
        if answers_function_set(stage, held):
            # an argmax or a relation with no explicit side, the
            # identification among them, composes with no law of motion
            return
        labels = (
            (held.section,)
            if held.kind == "Pullback" and held.section is not None
            else tuple(
                sort.identity.field
                for sort in held_outputs
                if held.kind == "Pushforward"
                and sort.identity.kind == "measure"
                and sort.identity.field
            )
        )
        if labels:
            # a row that reads the law at a label reads its section, stated
            # once under `where` with the outputs it writes, and no law at
            # the policy
            source = (
                held_outputs[0].coordinates
                if held.kind == "Pullback"
                else held_inputs[0].coordinates
            )
            for label in labels:
                add(section_denoted(stage, held, label))
                add(law_outputs_rule(ctx, held, tuple(source), label))
            return
        if (
            held.kind in ("Pullback", "Pushforward")
            and held_outputs
            and held_inputs
            and not (held.kind == "Pullback" and held.builder in named)
        ):
            source = (
                held_outputs[0].coordinates
                if held.kind == "Pullback"
                else held_inputs[0].coordinates
            )
            add(law_outputs_rule(ctx, held, tuple(source)))

    # the builders a row of which reads the outputs of its law by name: there
    # that row states the law's line once, at the point its rules read it,
    # and a pullback's line, at the pullback's own point, would state the
    # same names a second time with another reading
    named = {
        other.builder
        for other in rendering.table.primitive_rows
        if other.builder == row.builder and law_outputs_read(stage, other) is not None
    }
    add(law_outputs_read(stage, row))
    if row.kind == "Evaluation":
        # an Evaluation's output holds the rules of the operation before it
        # (`wire_rules`), so it states the names those rules read as well
        for identity in row.inputs:
            answering = answering_row(stage, identity)
            if answering is not None:
                add(law_outputs_read(stage, answering))
                if row.derivatives:
                    for producer, producer_inputs, producer_outputs in _producers_of_inputs(
                        stage, answering
                    ):
                        abbreviations(producer, producer_outputs, producer_inputs)
    abbreviations(row, outputs, inputs)
    for producer, producer_inputs, producer_outputs in _producers_of_inputs(stage, row):
        abbreviations(producer, producer_outputs, producer_inputs)
    referenced = set(referenced)
    if referenced:
        # the sections of the other Pullbacks of the row's builder that the
        # piece's terms refer to, `𝑔_keep≻` on an Evaluation
        for held in rendering.table.primitive_rows:
            if held.identity == row.identity or held.builder != row.builder:
                continue
            if held.kind == "Pullback" and held.section is not None:
                item = section_denoted(stage, held, held.section)
                if item.identity in referenced:
                    add(item)
    if observable_set(ctx, row.builder) in referenced:
        # the defining line of the block's observable set, on the grid of the
        # input the row reads on it, or of the output it
        # writes there, whose rule names its point in that set
        # (`card-redesign.md` §2, change 4)
        grid = next(
            (
                sort.coordinates
                for sort in inputs + outputs
                if any(ctx.role(identity) == "multiplier" for identity in sort.coordinates)
            ),
            None,
        )
        if grid is not None:
            add(observable_set_rule(ctx, row.builder, grid))
    return tuple(found)


def section_denoted(stage, row, label):
    """The law of motion read at one label, stated once under `where`:
    `𝑔_keep≻ : X∼ → X_keep, 𝑔_keep≻(a_d, h_d, z_d) = 𝑔≻(a_d, h_d, z_d, keep)`,
    the label in roman. A section that omits an unused constant is defined
    by the retained equations of its branch."""
    ctx = StageNames(stage)
    identity = section_identity(ctx, row.builder, label)
    whole = law_of_motion_kernel(stage, row.definition)
    section = law_of_motion_kernel(stage, row.definition, label=label)
    coordinates = tuple(section.index)
    fields = dict(branches_of(stage, block_box(stage, row.definition.address)))[label]
    point, points = bound_point(ctx, identity, coordinates)
    if any(i not in points and not ctx.labels(i) for i in whole.index):
        body = tuple_term(
            term_by_reference(ctx, term, identity, section.builder, points, declared=True)
            for term in section.terms
        )
    else:
        arguments = tuple(points.get(i, T.Sym(T.Constant(label))) for i in whole.index)
        body = S.Apply(reference_term(row.definition), (tuple_term(arguments),))
    expression = S.Lambda(point, body)
    carrier = S.MeasurableMapSet(
        coordinate_domain(ctx, coordinates, identity), coordinate_domain(ctx, fields, identity)
    )
    mathematical_type = WireType(
        ("measurable", None, coordinates, carrier.domain, carrier.codomain), carrier, ()
    )
    return Denoted(
        symbol=identity.field,
        mathematical_type=mathematical_type,
        expression=_defining_relation(identity, expression),
        cited="R1",
        identity=identity,
        specializes=row.definition,
    )


def _defining_relation(identity, expression):
    """The abbreviation `identity` applied to the coordinates `expression`
    binds and equated with its body; `expression` itself where it is no map."""
    if not isinstance(expression, S.Lambda):
        return expression
    point = tuple_term(reference_term(variable.identity) for variable, _ in expression.bindings)
    return Compare(S.Apply(reference_term(identity), (point,)), "=", expression.body)


def _referenced_aliases(wires, conditions):
    """The identities of the aliases free in the expressions, rules and
    residual lines of `wires` and in the terms of `conditions`."""
    terms = []
    for wire in wires:
        terms.append(wire.expression)
        for rule in (*wire.rules, *wire.residuals):
            terms.extend((rule.statement, *rule.where, rule.on))
    terms.extend(condition.predicate for condition in conditions)
    found = set()
    for term in terms:
        if term is None or isinstance(term, Textual):
            continue
        found.update(
            identity
            for identity in S.free_identities(term)
            if isinstance(identity, Identity) and identity.kind == "alias"
        )
    return found


def _producers_of_inputs(stage, row):
    """The rows of `row`'s builder that produce one of its inputs as a Pullback
    or a Pushforward that is no relation, with their input and output sorts."""
    rendering = wire_table(stage)
    found = []
    for other in rendering.table.primitive_rows:
        if (
            other.identity != row.identity
            and other.builder == row.builder
            and other.kind in ("Pullback", "Pushforward")
            and not is_relation(other)
            and set(other.outputs) & set(row.inputs)
        ):
            found.append(
                (
                    other,
                    tuple(rendering.sort_of(i) for i in other.inputs),
                    tuple(rendering.sort_of(i) for i in other.outputs),
                )
            )
    return found


# --- the coordinate, the method and the declarations of a card ---


def _coordinate_answer(stage, sorts):
    """Bound coordinates with their declared scalar or product sets."""
    ctx, result = StageNames(stage), []
    for sort in sorts:
        domain = declared_set_term(ctx, ctx.declared_set(sort.identity), sort.identity)
        value_type = WireType(("scalar", None, (), T.Product(()), domain), domain)
        result.append(
            Denoted(
                symbol=sort.identity.field,
                mathematical_type=value_type,
                expression=None,
                cited="",
                identity=sort.identity,
            )
        )
    return tuple(result)


def _card_coordinates(stage, box, row):
    """The coordinates a box's card names: the controls its block is read at
    that the box's own terms mention."""
    block = getattr(row, "builder", None)
    if not block or block not in {b.name for b in blocks_of(stage)}:
        return ()
    coordinates = block_coordinates(block_box(stage, block), header_wire_sorts(stage))
    reads = {identity for sort in box.dom.inside for identity in coordinates_of(sort)}
    reads |= {identity for sort in box.cod.inside for identity in coordinates_of(sort)}
    table = variables(stage)
    return tuple(
        table[identity] for identity in coordinates if identity in reads and identity in table
    )


def _printed_arguments(value):
    """`value`, a bound method's keyword arguments, with each term among their
    values printed as the stage file writes it, at every depth."""
    if dataclasses.is_dataclass(value):
        return to_source(value)
    if isinstance(value, Mapping):
        return {key: _printed_arguments(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return tuple(_printed_arguments(item) for item in value)
    return value


def _method_clause(stage, bound):
    """The components within a piece as the `method` clause prints them, one
    `MethodClause` per place of `bound`."""
    values = stage.bindings.settings or {}
    return tuple(
        MethodClause(
            address=address,
            method=held.method,
            grid=held.grid,
            handler=held.handler,
            written=str(held),
            options=tuple(
                (keyword.key, _option_value(keyword.value, values))
                for keyword in (held.method.arguments if held.method is not None else ())
            ),
        )
        for address, held in bound.items()
    )


def _option_value(value, values):
    """A keyword argument's value as a card prints it: the bound value of the
    setting it names, or else the argument as written."""
    if isinstance(value, T.Name) and value.name in values:
        return repr(values[value.name])
    return to_source(value)


def _declarations(stage, block):
    """The lines of `block` that declare its multipliers, each as a `Statement`
    of the line as the file writes it and its position."""
    return tuple(
        _line_statement(stage, record.address)
        for record in stored(stage, "definitions").values()
        if record.kind == "multiplier" and record.address.split(".", 1)[0] == block
    )


def _declared(stage, block):
    """The `!doc` lines of a block as `Declared` records."""
    return tuple(
        Declared(
            _line_statement(stage, definition.address, doc=True),
            declared_statement(stage, definition),
        )
        for definition in doc_lines(stage, block)
    )


# --- the cards of the definitions ---


def _denoted_definition(stage, definition, row=None, *, symbol=None, cited=""):
    """A named definition with its carrier and defining expression
    already derived; a law of motion and a segment of a value aggregator by
    the name of its kernel (`kernel_records.kernel_name`), `𝑔≻` and
    `𝐺_value:1≺`, with the outputs its rule writes."""
    spec = definition_kernel(stage, definition, row) if definition.kind in ("g", "G") else None
    return Denoted(
        symbol=(
            spec.name
            if spec is not None
            else symbol
            if symbol is not None
            else definition.identity.field
        ),
        mathematical_type=definition_type(stage, definition, row),
        expression=definition_expression(stage, definition, row),
        cited=cited,
        identity=definition.identity,
        outputs=() if spec is None else spec.outputs,
    )


def _definition_subtitle(stage, definition):
    """The subtitle of a definition's card: its kind with its own name, or with
    the owner of a law of motion or a value aggregator."""
    kind, name = definition.kind, definition.identity.field
    if kind == "g":
        return law_of_motion_kernel(stage, definition.identity).title
    if kind == "G":
        return f"{italic('G')} {_WORDS['of']} {definition.address}"
    if kind == "distribution":
        return f"distribution of {', '.join(definition.equations[0].subjects)}"
    return f"{kind.replace('_', ' ')} {name}"


def _definition_statements(stage, definition):
    """A definition card's statement: a law of motion's or aggregator's lines,
    or its declaration, and for a correspondence the lines using it."""
    table = stored(stage, "definitions")
    if definition.kind in ("g", "G"):
        addresses = [address for address in definition.equations if address in table]
        return tuple(_line_statement(stage, address) for address in addresses)
    if definition.kind == "correspondence":
        statements = [_declared_statement(stage, definition)]
        for line in table.values():
            if line.kind != "line":
                continue
            used = any(
                isinstance(node, T.Operator)
                and node.head == "argmax"
                and any(
                    isinstance(binder, T.In)
                    and isinstance(binder.set, T.Call)
                    and binder.set.fun == definition.identity.field
                    for binder in node.subs
                )
                for node in term_nodes(line.equations)
            )
            if used:
                statements.append(
                    _line_statement(stage, line.address, doc="!doc" in (line.tags or ()))
                )
        return tuple(statements)
    return _declared_statement(stage, definition)


def _kernel_denoted(stage, definition):
    """The objects a law of motion or a value aggregator denotes, which the
    kernel clause of an operator's card prints, one per segment of a G."""
    rows = [None] if definition.kind == "g" else _segments(stage, definition.address)
    specs = (
        [law_of_motion_kernel(stage, definition.identity)]
        if definition.kind == "g"
        else [aggregator_kernel(stage, row) for row in rows]
    )
    denoted = []
    for spec, row in zip(specs, rows):
        denoted.append(
            _denoted_definition(
                stage,
                definition,
                row,
                symbol=italic(spec.letter),
                cited="R1" if definition.kind == "g" else "R5",
            )
        )
    return tuple(denoted)


def _segments(stage, address):
    """The rows of the segments of the value aggregator of the block `address`:
    its Aggregation rows, the sub-builders closed, that answer no function
    set."""
    return [
        row
        for row in builder_rows_of(stage, address).closed
        if row.kind == "Aggregation" and not answers_function_set(stage, row)
    ]


def _declared_denoted(stage, definition):
    """The objects a declaration denotes as `Denoted` records, a parameter's
    with its value on a calibrated version; none where nothing is declared."""
    kind, name = definition.kind, definition.identity.field
    identity = definition.identity

    def denoted(expression, mathematical_type=None, *, symbol=name, cited="§2.1"):
        return Denoted(
            symbol=symbol,
            mathematical_type=mathematical_type,
            expression=expression,
            cited=cited,
            identity=identity,
        )

    def scalar(declared):
        return WireType(("scalar", None, (), T.Product(()), declared), declared)

    if kind in ("parameter", "setting"):
        # a parameter's value is bound by the calibration, a setting's by
        # the configuration
        values = stage.bindings.calibration if kind == "parameter" else stage.bindings.settings
        declared = declared_set_term(
            StageNames(stage), definition.equations[0] if definition.equations else None, identity
        )
        mathematical_type = scalar(declared)
        expression = T.Number(values[name]) if values is not None and name in values else None
        return (denoted(expression, mathematical_type),)
    if kind == "derived_parameter":
        # a constant of the stage, written roman as a parameter is, a point of
        # the reals: its definition, and on a calibrated version, as its second
        # object, the value its definition takes there; where its definition
        # declares a set, its record's one
        # coordinate, a point of that set, as a parameter is of its own
        declared = (
            declared_set_term(StageNames(stage), definition.coordinates[0][1], identity)
            if definition.coordinates
            else T.Named("ℝ")
        )
        mathematical_type = scalar(declared)
        values = stage.bindings.calibration
        held = (definition.equations[0],)
        if values is not None:
            held += (T.Number(derived_values(stage, values)[name]),)
        return tuple(denoted(expression, mathematical_type) for expression in held)
    if kind == "set":
        held = (definition.equations[0],)
        if definition.categories is not None:
            held += (definition.categories,)
        return tuple(denoted(expression) for expression in held)
    if kind in ("correspondence", "function"):
        return (
            _denoted_definition(
                stage,
                definition,
                symbol=italic(name) if kind == "function" else name,
                cited="§2.1",
            ),
        )
    if kind == "function_alias":
        return (
            denoted(
                symbol=italic(name),
                mathematical_type=definition_type(stage, definition),
                expression=Textual(to_source(definition.equations[0])),
            ),
        )
    if kind == "distribution":
        return _distribution_denoted(stage, definition)
    if kind == "multiplier":
        # the multiplier of a bound declared in a block body, a point of its
        # declared set, and its declaration with the clause as written (§5)
        declared = declared_set_term(StageNames(stage), definition.coordinates[0][1], identity)
        mathematical_type = scalar(declared)
        return (
            denoted(Textual(to_source(definition.equations[0])), mathematical_type, cited="R10"),
        )
    return ()


def _distribution_denoted(stage, definition):
    """A declared distribution by its declared law, and by its measure at the
    written parameters where `definition_measure` gives one."""
    law = definition.equations[0]
    given = tuple(n for n, _ in definition.coordinates)
    subjects = tuple(law.subjects)
    symbol = (
        distribution_symbol(subjects, given)
        if given or isinstance(law, T.ParameterizedLaw)
        else subjects[0]
        if len(subjects) == 1
        else "(" + ", ".join(subjects) + ")"
    )
    first = _denoted_definition(stage, definition, symbol=symbol, cited="§2.1")
    measure = definition_measure(stage, definition)
    if measure is None:
        return (first,)
    second = Denoted(
        symbol=symbol if given else S.declared_distribution_symbol(subjects),
        mathematical_type=first.mathematical_type,
        expression=measure,
        cited="§2.1",
        identity=definition.identity,
    )
    return first, second


def _definition_conditions(stage, definition):
    """The parameters and conditions a declaration names, which its `where`
    clause prints, one conjunct to a line (§3.5)."""
    identities = {definition.identity}
    if definition.kind in ("g", "G"):
        identities.update(
            stored(stage, "definitions")[address].identity
            for address in definition.equations
            if address in stored(stage, "definitions")
        )
    return tuple(
        item
        for item in obligations(stage)
        if any(
            identity in identities for identity in item.entries if isinstance(identity, Identity)
        )
    )


# --- the last step on every record ---


def with_definitions_and_source(stage, answer):
    """A detached answer with its free declarations and its source
    information resolved."""
    if hasattr(answer, "conditions"):
        answer = replace(answer, conditions=card_conditions(answer.conditions))
    kernel = getattr(answer, "kernel", None)
    if kernel is not None:
        statements = list(kernel.statements)
        for condition in answer.conditions:
            for subject in condition.named_identities:
                definition = stored(stage, "definitions").get(subject.address)
                if definition is not None and definition.kind == "line":
                    statement = _line_statement(
                        stage, definition.address, doc="!doc" in (definition.tags or ())
                    )
                    if not any(item.address == statement.address for item in statements):
                        statements.append(statement)
        answer = replace(answer, kernel=replace(kernel, statements=tuple(statements)))
    return replace(
        answer,
        definitions=_with_block_files(stage, supporting_definitions(stage, answer)),
        source=stage.provenance.get("path") or stage.provenance.get("origin") or "",
    )


def _with_block_files(stage, denoted):
    """The objects `denoted`, each that an addition defines as a `BlockDenoted`
    with the addition's file name and line, `methods.bl:3`."""
    _, _, additions = source_texts(stage)
    files = {origin: origin.rpartition("/")[2] for _, origin in additions}
    if not files:
        return denoted
    table = stored(stage, "definitions")
    found = []
    for item in denoted:
        record = table.get(item.identity)
        path, _, line = str(getattr(record, "address", "") or "").rpartition(":")
        if path in files and line.isdigit():
            item = BlockDenoted(
                **{name: getattr(item, name) for name in item.__dataclass_fields__},
                written_at=f"{files[path]}:{line}",
            )
        found.append(item)
    return tuple(found)


def card_conditions(items):
    """The conditions a card prints: exactly the items that hold a predicate
    and that the analysis has not discharged, a condition being a term or no
    condition. The
    stage retains every item: the sentence-only ones and the established
    ones, each with its evidence, on `obligations()`."""
    return tuple(
        item
        for item in items
        if item.status != "established"
        and (
            # the condition a bound method requires holds no term and prints
            # by its name
            item.condition in METHOD_CONDITIONS
            or item.predicate is not None
            # a condition whose term holds an unresolved marker is no term
            # a reader can check: it stays on `obligations()` as a gap and
            # prints on no card
            and not any(isinstance(node, S.Unresolved) for node in term_nodes(item.predicate))
        )
    )


def supporting_definitions(stage, answer):
    """The declared objects reached by free references in this answer.

    References of a declared object's type and expression are followed once.
    No callable is executed and no mathematical property is inferred. The
    identities a term reads and what an identity reaches are kept for the
    version (`_identities_read`, `_reached`).
    """
    parts = list(_mathematical_parts(answer))
    for denoted in (
        *getattr(answer, "denoted", ()),
        *getattr(getattr(answer, "kernel", None), "denoted", ()),
    ):
        definition = stored(stage, "definitions").get(denoted.identity)
        if definition is not None and definition.kind in ("function_alias", "derived_parameter"):
            parts.append(definition.equations)
    found, seen = [], set()

    def reach(identities):
        for identity in identities:
            if identity in seen:
                continue
            seen.add(identity)
            reached = _reached(stage, identity)
            found.extend(reached.denoted)
            parts.extend(reached.terms)

    kernel = getattr(answer, "kernel", None)
    if kernel is not None and getattr(kernel.identity, "kind", None) == "g":
        reach((kernel.identity,))

    # the multiplier each line under `declarations` declares, a line the card
    # prints in its `source` block: its record, found by the line's address,
    # from which `_declarations` formed the line
    lines = {statement.address for statement in getattr(answer, "declarations", ())}
    reach(
        definition.identity
        for definition in stored(stage, "definitions").values()
        if definition.kind == "multiplier" and definition.address in lines
    )
    while parts:
        term = parts.pop(0)
        if term is None or isinstance(term, Textual):
            continue
        reach(_identities_read(stage, term))
    order = _definition_order(stage)
    found.sort(key=lambda denoted: order.get(denoted.identity, len(order)))
    return tuple(found)


def _definition_order(stage):
    """The place of each identity in the stage's definitions table, the order a
    card's `definitions` block lists them in."""
    return {identity: place for place, identity in enumerate(stored(stage, "definitions"))}


def _declarations_by_field(stage):
    """The declaration of each name a term can read free, by the name, lines,
    laws of motion and value aggregators left out."""
    return {
        definition.identity.field: definition
        for definition in stored(stage, "definitions").values()
        if definition.identity.field is not None and definition.kind not in ("line", "g", "G")
    }


def _laws_by_subject(stage):
    """The distribution declaring each shock, by the shock's name, its field's
    name and the joint variable `(Ψ, θ)`."""
    laws = {}
    for definition in stored(stage, "definitions").values():
        if definition.kind == "distribution":
            subjects = definition.identity.subjects
            joint = "(" + ", ".join(subjects) + ")" if len(subjects) > 1 else None
            for subject in (*subjects, definition.identity.field, joint):
                if subject:
                    laws.setdefault(subject, definition)
    return laws


def _identities_read(stage, term):
    """The identities `term` reads: free names by their declarations, a shock's
    law before a coordinate named after it, then the laws of bound shocks."""

    def read():
        declarations, laws = _declarations_by_field(stage), _laws_by_subject(stage)
        for identity in sorted(S.free_identities(term), key=str):
            if isinstance(identity, str) and identity in declarations:
                identity = declarations[identity].identity
            # a coordinate named after a shock read free, `Ψ` in the
            # condition `𝑉≻(𝑔≻(m_d, 𝑐∼(m_d), Ψ))^(1 − γ) ∈ ℝ₊₊` at the point,
            # writes the shock's name as a bound one does
            if (
                isinstance(identity, Identity)
                and identity.kind == "function-parameter"
                and identity.field in laws
            ):
                yield laws[identity.field].identity
            yield identity
        for bound in S.bound_domains(term):
            # a variable a primitive definition binds, `z` of the measure of
            # `N(0, 1)`, is the definition's own and names no shock
            owner = getattr(bound, "owner", None)
            rule = primitive_definition(owner.field) if isinstance(owner, Identity) else None
            if rule is not None and rule.identity == owner:
                continue
            # an authored binder, `E_{Ψ}`, is bound by its name alone
            subjects = (
                (bound,)
                if isinstance(bound, str)
                else (*getattr(bound, "subjects", ()), getattr(bound, "field", None))
            )
            for subject in subjects:
                if subject in laws:
                    yield laws[subject].identity

    # a `Named` term is kept by its name and not by its `id`, since
    # `_semantic_type_parts` makes a new one for each declared set at each call
    if isinstance(term, T.Named):
        return kept_answer(stage, ("identities read", term), lambda: tuple(read()))
    return _kept_for(stage, ("identities read",), (term,), lambda: tuple(read()))


class _Reached(NamedTuple):
    """What reaching one identity adds to the supporting definitions: the
    objects its declaration denotes, and the terms whose references are
    followed in turn."""

    denoted: tuple
    terms: tuple


def _reached(stage, identity):
    """The `_Reached` of one identity: the objects its declaration denotes and
    their terms; nothing for an authored line or an identity not declared."""

    def compute():
        if identity not in stored(stage, "definitions"):
            return _Reached((), ())
        definition = stored(stage, "definitions")[identity]
        if definition.kind == "line":
            return _Reached((), ())
        terms = (
            [definition.equations]
            if definition.kind in ("function_alias", "derived_parameter")
            else []
        )
        denoted = (
            _kernel_denoted(stage, definition)
            if definition.kind in ("g", "G")
            else _declared_denoted(stage, definition)
        )
        for item in denoted:
            terms.append(item.expression)
            if item.mathematical_type is not None:
                terms.extend(_semantic_type_parts(item.mathematical_type))
        if definition.kind == "distribution":
            # another record reaches the law as written alone; the measure
            # at the written parameters stands on the distribution's own card
            # alone
            denoted = denoted[:1]
        return _Reached(tuple(denoted), tuple(terms))

    return kept_answer(stage, ("reached", identity), compute)


def _mathematical_parts(answer):
    """Expressions and carriers whose free names a card must resolve."""
    for wire in (*getattr(answer, "inputs", ()), *getattr(answer, "outputs", ())):
        yield wire.expression
        yield wire.definition
        yield from _semantic_type_parts(wire.mathematical_type)
        for rule in (*getattr(wire, "rules", ()), *getattr(wire, "residuals", ())):
            yield from _rule_parts(rule)
    for held in (
        *getattr(answer, "denoted", ()),
        *getattr(answer, "coordinate", ()),
        *getattr(getattr(answer, "kernel", None), "denoted", ()),
        *getattr(answer, "at", ()),
        *getattr(answer, "where", ()),
    ):
        if isinstance(held, Rule):
            yield from _rule_parts(held)
            continue
        yield held.expression
        if held.mathematical_type is not None:
            yield from _semantic_type_parts(held.mathematical_type)
    for held in getattr(answer, "doc", ()):
        yield held.statement
    yield getattr(answer, "expression", None)
    for condition in getattr(answer, "conditions", ()):
        yield condition.entries
    for part in getattr(answer, "pieces", ()):
        yield from _mathematical_parts(part.record)
    for _, part in getattr(answer, "directions", ()):
        if not isinstance(part, str):
            yield from _mathematical_parts(part)


def _semantic_type_parts(mathematical_type):
    """A carrier and the declared set names retained with it."""
    yield mathematical_type.carrier
    yield from (T.Named(name) for name, _ in mathematical_type.declarations)


def _rule_parts(rule):
    """The terms of a `Rule`: its statement, its clauses and the set it
    holds on."""
    yield rule.statement
    yield from rule.where
    yield rule.on


# --- the source text of a line ---


def _authored_text(stage, address):
    """The original excerpt; no equation is reconstructed for a
    source quotation."""
    span = _span_of(stage, address)
    if span is not None:
        quoted = _spanned_lines(stage, span)
        if span.end_column is not None:
            quoted[-1] = quoted[-1][: span.end_column - 1]
        quoted[0] = quoted[0][(span.column or 1) - 1 :]
        return "".join(quoted).rstrip("\r\n")
    definition = stored(stage, "definitions").get(address)
    if definition is None:
        return "source not retained [textual]"
    return str(Textual(to_source(definition.equations[0])))


def _line_statement(stage, address, **flags):
    """The `Statement` of one authored line: its address, its text as the file
    writes it and its file position."""
    return Statement(
        address, _authored_text(stage, address), written_at(stage, address) or "", **flags
    )


def _authored_header(stage, address):
    """The header of a block as the file writes it, between the comma after its
    name and the brace of its body; else the block's excerpt."""
    span = _span_of(stage, address)
    if span is not None:
        excerpt = "".join(_spanned_lines(stage, span))
        # the grammar admits `::` between the header and the brace of its body
        closing = re.search(r"\]\s*(?:::\s*)?\{", excerpt)
        if closing is not None:
            return excerpt[excerpt.index(",") + 1 : closing.start()].strip()
    return _authored_text(stage, address)


def _span_of(stage, address):
    """The source span of an authored item, by its address or the file and line
    it names; None where the version retains no text or no span with a line."""
    spans = source_spans(stage)
    span = spans.get(address)
    if span is None:
        span = next(
            (item for item in spans.values() if f"{item.file}:{item.line}" == str(address)), None
        )
    if stage.provenance.get("text") and span is not None and span.line is not None:
        return span
    return None


def _spanned_lines(stage, span):
    """The lines, with their endings, that `span` covers in the stage file's
    text or in the text of the addition whose file it names."""
    held, _, additions = source_texts(stage)
    text = next((text for text, origin in additions if origin == span.file), held)
    lines = text.splitlines(keepends=True)
    return lines[span.line - 1 : span.end_line or span.line]


# --- the words, the titles and the coordinates of a card ---


def written_at(stage, address):
    """Where an authored item was written,
    `applications/portfolio-choice/declaration/stages/cons/cons.bl:12`, or
    None where the version retains no text. A card prints it beside the term
    address, so that a reader need not count lines."""
    span = source_spans(stage).get(address)
    if span is None or span.line is None:
        return None
    return f"{span.file}:{span.line}" if span.file else f"line {span.line}"


def _card_coordinate_names(stage, bubble):
    """The coordinates a block or builder is read at: the controls its header
    names, or else those its `!doc` line mentions."""
    if bubble.name not in {box.name for box in blocks_of(stage)}:
        return ()
    # a builder's box carries no retained header, so the coordinates are read
    # from the block of the same name; the builder is read at the same
    # coordinate as the block it is built from
    return _coordinate_sorts(stage, block_box(stage, bubble.name))


def _doc_coordinates(stage, box):
    """The sorts of the coordinates a policy block is read at, read off the
    states its `!doc` lines mention."""
    # a policy header lists the value functions alone, and without the `!doc`
    # line the block's card would print no argument of the policy
    table, found = variables(stage), []
    for address in _statements_of_block(stage, box):
        definition = stored(stage, "definitions")[address]
        if "!doc" not in (getattr(definition, "tags", ()) or ()):
            continue
        for node in term_nodes(definition.equations):
            name = getattr(getattr(node, "symbol", None), "name", None)
            if name is None:
                continue
            for perch in (DECISION, ARRIVAL, CONTINUATION):
                identity = Identity("field", stage=stage.name, perch=perch, field=name)
                sort = table.get(identity)
                if sort is not None and sort.role == "state" and sort not in found:
                    found.append(sort)
    return tuple(found)


def _arrowed(stage, part):
    """The name of a block or a builder with the arrow of the block its
    identity is rooted at; the name alone for a box of no block."""
    name, block = part.name, box_identity(part).block
    try:
        box = block_box(stage, block)
    except TargetError:
        return name
    arrow = block_arrow(stage, box)
    return f"{arrow} {name}" if arrow.strip() else name


def _grain_stamp(grain):
    return sheets.stamp(
        "GRAIN",
        {"builder": "BUILDERS", "node": "SUB-BUILDERS", "primitive": "PRIMITIVES"}.get(
            grain, grain.upper()
        ),
    )


def _statements_of_block(stage, box):
    """The addresses of the authored lines of one block of an initial diagram,
    in file order, read from the definitions table; of the box of lines that
    one row solves jointly, the lines it holds."""
    # a sub-block's own statement is the line of its name, marked `!node`:
    # without it the card of a named quantity does not say what it is
    held = (
        {inner.name for inner in boxes_inside(box)}
        if box_identity(box).kind not in ("block", "line")
        else set()
    )
    return tuple(
        definition.address
        for definition in stored(stage, "definitions").values()
        if definition.kind == "line"
        and (
            definition.address.split(".", 1)[0] == box.name
            or definition.address == box.name
            or definition.address in held
        )
    )


def _coordinate_sorts(stage, box):
    """The sorts of the coordinates a block is read at: the controls its header
    names, or else the states its `!doc` line mentions."""
    table = variables(stage)
    named = tuple(
        table[identity]
        for identity in block_coordinates(box, header_wire_sorts(stage))
        if identity in table
    )
    return named or _doc_coordinates(stage, box)


def _marks(definition):
    """The tags of a record less its descriptions: `id=…`, `!doc`, `!node` and
    any other bare tag, which the card prints under `tags`."""
    return tuple(tag for tag in definition.tags if not (tag.startswith('"') and tag.endswith('"')))


def _line_coordinates(stage, definition, box):
    """The sorts of the controls a line box reading no wire is read at: those
    its block's header names that the line mentions; empty otherwise."""
    # a line whose only field input is such a control would otherwise print a
    # card that says it reads nothing
    if box is None or box.dom.inside or "." not in definition.address:
        return ()
    block = definition.address.split(".", 1)[0]
    if block not in {b.name for b in blocks_of(stage)}:
        return ()
    coordinates = block_coordinates(block_box(stage, block), header_wire_sorts(stage))
    named = {
        node.symbol.name
        for node in term_nodes(definition.equations)
        if isinstance(node, T.Sym) and getattr(node.symbol, "name", None) is not None
    }
    table = variables(stage)
    return tuple(
        table[identity]
        for identity in coordinates
        if identity.field in named and identity in table
    )
