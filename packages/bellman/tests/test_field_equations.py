"""Stage equations: the law of motion g and the value aggregator G of a stage,
function aliases and named functions, and the law that each pullback refers
to."""

from collections import defaultdict

import pytest
from application_files import CORPUS, stage_file_id
from discopy.frobenius import Box, Hypergraph
from printed_text import rule_text
from snapshot.record import ELABORATED_FILES
from stage_builders import stage_from_file, stage_from_text
from stage_graphs import GRAINS, boxes_with_wires, graphs_inside, graphs_of, wire_sorts
from stage_texts import ARGMAX_DOC_LINE, corpus_text, two_nodes_text_with_changes
from two_sets import one_row_by_default

from bellman.refusals import ConstructionError, NotConstructed
from bellman.stage.grains import kind_of
from bellman.typing.typed_expressions import Unresolved, obligation_entry

# three backward lines of the stage text of `two_nodes_text_with_changes`, a
# stage with two shocks y and z, in which a second node, a line marked `!node`,
# is equal to the first and the value is the second node
NODE_CHAIN = (
    "    N1 = E_{y,z}(V[>]) :: [id=first, !node]\n    N2 = N1 :: [id=second, !node]\n    V = N2\n"
)


# the two stage files of the model of Cagetti and De Nardi (2006) in which a
# household dies, whose forward builders graph the construction refuses: the
# distribution of a shock is written with the family `Invariant`, whose set
# of results is not declared, so that neither stage holds a push-forward
NO_FORWARD_GRAPH = (
    "cagetti-denardi-2006/declaration/stages/entrepreneur_death/entrepreneur_death.bl",
    "cagetti-denardi-2006/declaration/stages/retiree_death/retiree_death.bl",
)


# the stage files that elaborate with both builders graphs
FILES_WITH_BOTH_GRAPHS = [
    stage_file
    for stage_file in ELABORATED_FILES
    if stage_file_id(stage_file) not in NO_FORWARD_GRAPH
]


def laws_of_motion(box):
    """The references of kind g, the laws of motion, among a box's data."""
    return {reference for reference in box.data if getattr(reference, "kind", None) == "g"}


def push_forward_laws(forward):
    """For each perch, the laws of motion of the push-forwards of the forward
    builders graph `forward` that write their measure at that perch."""
    laws = defaultdict(set)
    for _, graph_or_interior in graphs_inside(forward, "forward"):
        sorts = wire_sorts(graph_or_interior)
        for box, _, written in boxes_with_wires(graph_or_interior):
            if kind_of(box) == "Pushforward":
                for wire in written:
                    laws[sorts[wire].perch] |= laws_of_motion(box)
    return laws


def pullback_laws(backward, name):
    """`(where, box, perches, law)`: the name of a graph in `backward`, bubbles
    included, a pullback in it, the perches it reads and a law it refers to."""
    for where, graph_or_interior in graphs_inside(backward, name):
        sorts = wire_sorts(graph_or_interior)
        for box, read, _ in boxes_with_wires(graph_or_interior):
            if kind_of(box) == "Pullback":
                # a constant is the same at every state of its perch
                perches = sorted({sorts[wire].perch for wire in read if not sorts[wire].constant})
                for law in laws_of_motion(box):
                    yield where, box, perches, law


def laws_without_a_push_forward(backward, forward, name):
    """Each law of motion that a pullback of `backward` refers to and to which
    no push-forward of `forward` into the perch the pullback reads refers."""
    # the two graphs are of one grain; `backward_block` gives each pullback
    # the law of motion of the forward builder that writes the perch of its
    # value inputs, the law to which the push-forward of that builder refers
    laws_into = push_forward_laws(forward)
    return [
        f"{where}: {box.name} reads a function at {perch} and refers to {law}, "
        f"to which no push-forward into {perch} refers"
        for where, box, perches, law in pullback_laws(backward, name)
        for perch in perches
        if law not in laws_into[perch]
    ]


def laws_without_a_record(backward, definitions, name):
    """Each law of motion that a pullback of `backward` refers to and for which
    `definitions`, the definitions of the stage, hold no record of kind g."""
    # the package takes the law of motion of a pullback from the record of
    # kind g of the forward builder writing the perch of the pullback's value
    # inputs (the method `law_of_motion` in `bellman/fold/stage_fold.py`)
    violations = []
    for where, box, _, law in pullback_laws(backward, name):
        record = definitions.get(law)
        if record is None or record.kind != "g":
            violations.append(
                f"{where}: {box.name} refers to {law}, for which the definitions "
                "hold no record of kind g"
            )
    return violations


# a documentation line, a line marked `!doc`, states the rule that the lines
# of a solution method compute; in `cons` it is the maximization, whose
# binder declares the feasible set Γ(m_d) of the control c
@pytest.fixture(scope="module")
def stage_without_documentation_line(cons_with_egm_lines_text):
    """The stage `cons` with the lines of the endogenous grid method less its
    documentation line, whose file declares no correspondence of c."""
    return stage_from_text(
        cons_with_egm_lines_text.replace(ARGMAX_DOC_LINE, ""), "cons_without_documentation.bl"
    )


@pytest.fixture(scope="module")
def stage_with_a_node_chain():
    """The stage of the text of `two_nodes_text_with_changes` with the backward
    lines `NODE_CHAIN`, whose value the policy maximizes."""
    return stage_from_text(
        two_nodes_text_with_changes(backward=NODE_CHAIN, objective="E_{y,z}(V[>])")
    )


def test_without_a_documentation_line_the_domain_of_the_law_is_the_preimage_of_its_target(
    cons_with_egm_lines_text, stage_without_documentation_line
):
    # the documentation line stands once in the stage text, so that its
    # removal takes effect
    assert cons_with_egm_lines_text.count(ARGMAX_DOC_LINE) == 1
    stage = stage_without_documentation_line
    [law] = stage.definitions["cons:g:dcsn_to_cntn"].math.denoted
    domain = str(law.mathematical_type)
    assert "𝑔(m_d, c) ∈ Xa" in domain
    assert "(m_d − c)" not in domain and "Γ" not in domain


def test_without_a_documentation_line_the_range_of_the_law_is_established_by_its_output_set(
    cons_with_egm_lines_text, stage_without_documentation_line
):
    # the documentation line stands once in the stage text, so that its
    # removal takes effect
    assert cons_with_egm_lines_text.count(ARGMAX_DOC_LINE) == 1
    stage = stage_without_documentation_line
    [condition] = [
        item
        for item in stage.obligations()
        if item.condition == "range-compatibility" and str(item.entries[0]) == "dcsn_to_cntn.1"
    ]
    assert condition.status == "established"
    assert condition.evidence == (
        "restriction to the declared output set in D_g at dcsn_to_cntn.1",
    )


def test_without_a_documentation_line_the_compiled_push_forward_computes_the_law_of_motion(
    cons_with_egm_lines_text,
):
    # the documentation line stands once in the stage text, so that its
    # removal takes effect
    assert cons_with_egm_lines_text.count(ARGMAX_DOC_LINE) == 1
    stage = stage_from_text(
        cons_with_egm_lines_text.replace(ARGMAX_DOC_LINE, ""), "cons_without_documentation.bl"
    )
    calibrated = stage.bind({"ρ": 2.0})
    law = calibrated.builder.fwd["dcsn_to_cntn"]["pushforward"].kernel.func.compiled
    # the arguments are m_d and c
    assert law(2.0, 1.0) == 1.0
    assert law(1.0, 2.0) == -1.0


def test_the_kernel_of_a_pullback_holds_the_record_of_the_law_of_motion_that_it_applies(cons):
    pullback = cons.dcsn.builder.bwd["pullback"]
    assert [record.identity for record in pullback.kernel.origins] == ["cons:g:dcsn_to_cntn"]


def test_the_conditions_of_a_function_body_stand_once_on_the_definition_that_carries_the_body():
    source = corpus_text("cons").replace(
        "𝑢(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)", "base(x : ℝ₊₊) := x^(1-ρ)/(1-ρ)\n𝑢 := base"
    )
    stage = stage_from_text(source)
    # the entries of a condition are the identity at which it stands, the
    # condition and then the node; the first two identify the condition here
    conditions = [
        tuple(obligation_entry(entry) for entry in obligation.entries[:2])
        for obligation in stage.obligations()
        if obligation.condition == "arithmetic-definedness"
    ]
    assert ("cons:function:base", "¬(1 - ρ = 0)") in conditions
    assert all(entries[0] == "cons:function:base" for entries in conditions)
    # the card of the aggregation that applies the function repeats none of
    # the conditions of its body
    card = str(stage.builder.bwd["cntn_to_dcsn"]["aggregation"].math)
    assert "1 - ρ = 0" not in card and "x^(1 - ρ)" not in card


@pytest.mark.parametrize(
    "grain", ["sub_builders", "primitives"], ids=["the sub-builder grain", "the primitive grain"]
)
def test_a_chain_of_nodes_adds_no_input_that_no_builder_supplies(grain, stage_with_a_node_chain):
    inputs = getattr(stage_with_a_node_chain.builder.bwd, grain).signature().inputs
    assert [str(wire.identity) for wire in inputs] == ["two_nodes:function:cntn:V"]
    # the signature writes "supplied by no builder" in the note of such an
    # input, which is no part of the identity and the type that a wire
    # unpacks into
    assert [str(wire) for wire in inputs if "supplied by no builder" in wire.note] == []


def test_the_kernel_of_the_aggregation_after_a_chain_of_nodes_reads_the_last_node(
    stage_with_a_node_chain,
):
    aggregation = stage_with_a_node_chain.builder.bwd["cntn_to_dcsn"]["aggregation"]
    assert aggregation.kernel.math.splitlines()[1] == "V∼ = 𝐺≻(N2∼, k_d, c) = N2∼"


def test_an_alias_of_a_function_to_the_inverse_of_another_is_denoted_by_its_rule_as_written(
    cons_with_egm_lines_text,
):
    source = cons_with_egm_lines_text
    written = "𝑑𝑢𝑖𝑛𝑣(x : ℝ₊₊) := x^(-1/ρ)"
    assert source.count(written) == 1
    source = source.replace(written, "𝑑𝑢𝑖𝑛𝑣 := Inv(𝑑𝑢)")
    stage = stage_from_text(source, "function_alias.bl")
    answer = stage.definitions["cons:function:𝑑𝑢𝑖𝑛𝑣"].math
    [denoted] = answer.denoted
    # the package does not derive this alias of a function as an expression
    assert denoted.rule == "Inv(𝑑𝑢) [textual]"


def test_the_line_solve_of_the_durables_adjuster_is_one_aggregation_whose_outputs_are_its_unknowns(
    adjuster_cons_with_egm_lines,
):
    aggregation = adjuster_cons_with_egm_lines.builder.bwd["policy"]["choice:Aggregation"].math
    *residuals, solve_line = aggregation.outputs[0].rules
    assert rule_text(solve_line) == "(c, h_choice) = solve_{c, h_choice}(r₁, r₂)"
    assert aggregation.outputs[1].rules == aggregation.outputs[0].rules
    assert not [wire for wire in aggregation.inputs if wire.residuals]
    assert [rule_text(line) for line in residuals] == [
        "r₁ = c − c≻(a_nxt_adj, h_nxt_adj, z_nxt_adj)",
        "r₂ = (1 + τ) · 𝑢_c(c) − 𝑢_h(h_choice) − β · D_{h_nxt_adj}V≻(a_nxt_adj, h_nxt_adj, "
        "z_nxt_adj)  on (m, z_d, c, h_choice) ∈ ℝ₊₊ × ℝ₊₊ × ℝ₊₊ × ℝ₊₊",
    ]


def test_the_definition_of_the_policy_of_the_pension_worker_is_unresolved(worker_saving):
    policy_record = worker_saving.builder.bwd["policy"].math
    # the two complementarity lines of the worker form one system, whose
    # primitive definition the package does not resolve
    assert isinstance(policy_record.outputs[0].definition, Unresolved)


@pytest.mark.parametrize(
    "stage_file", one_row_by_default(FILES_WITH_BOTH_GRAPHS), ids=stage_file_id
)
def test_a_pullback_refers_to_the_law_of_motion_of_the_push_forward_into_its_perch(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    graphs = {
        (level, direction, grain): graph for level, direction, grain, graph in graphs_of(stage)
    }
    compared = []
    violations = []
    for grain in GRAINS:
        backward = graphs["builders", "backward", grain]
        forward = graphs["builders", "forward", grain]
        if isinstance(backward, NotConstructed) or isinstance(forward, NotConstructed):
            continue
        name = f"builders backward {grain}"
        compared += [
            perch for _, _, perches, _ in pullback_laws(backward, name) for perch in perches
        ]
        violations += laws_without_a_push_forward(backward, forward, name)
    # some pullback refers to a law of motion and reads a function at a perch,
    # so that the row compares one perch
    assert compared != []
    assert violations == []


def test_laws_without_a_push_forward_reports_a_pullback_along_another_law():
    stage = stage_from_file(CORPUS["cons"])
    backward = stage.builder.bwd.primitives.graph
    boxes = {box.name: box for box in backward.boxes}
    pullback = boxes["cntn_to_dcsn:Pullback"]
    other_law = boxes["dcsn_to_arvl:Pullback"].data
    changed = Box(pullback.name, pullback.dom, pullback.cod, data=other_law)
    # `kind_of` reads the kind of a box from the box's identity
    changed.identity = pullback.identity
    rewired = Hypergraph(
        backward.dom,
        backward.cod,
        tuple(changed if box is pullback else box for box in backward.boxes),
        backward.wires,
    )
    forward = stage.builder.fwd.primitives.graph
    assert laws_without_a_push_forward(rewired, forward, "changed") == [
        "changed: cntn_to_dcsn:Pullback reads a function at cntn and refers to "
        "cons:g:arvl_to_dcsn, to which no push-forward into cntn refers"
    ]


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_the_definitions_hold_a_record_of_kind_g_for_each_law_of_a_pullback(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    compared = []
    violations = []
    for level, direction, grain, graph in graphs_of(stage):
        if (level, direction) != ("builders", "backward") or isinstance(graph, NotConstructed):
            continue
        name = f"builders backward {grain}"
        compared += list(pullback_laws(graph, name))
        violations += laws_without_a_record(graph, stage.definitions, name)
    # some pullback refers to a law of motion, so that the row compares one
    assert compared != []
    assert violations == []


def test_laws_without_a_record_reports_a_law_of_motion_missing_from_the_definitions():
    stage = stage_from_file(CORPUS["cons"])
    backward = stage.builder.bwd.primitives.graph
    definitions = {
        identity: record
        for identity, record in stage.definitions.items()
        if str(identity) != "cons:g:arvl_to_dcsn"
    }
    assert laws_without_a_record(backward, definitions, "changed") == [
        "changed: dcsn_to_arvl:Pullback refers to cons:g:arvl_to_dcsn, for which the "
        "definitions hold no record of kind g"
    ]


def test_a_written_zero_divisor_in_a_function_body_is_refused_at_the_definition():
    # the example of `divisor-nonzero` in the catalogue of refusals divides in
    # a line of a block; a function body is refused at the file position of
    # its definition record
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            "@stage: t\n𝑓(x : ℝ₊) := x/0\n"
            "[id=b, (v : ℝ₊) : !arvl -> (w : ℝ) : !dcsn] {\n    w = 𝑓(v)\n}\n"
        )
    error = refused.value
    # the address is the origin t.bl and line 2, which is also the line; the
    # column is 1
    assert (error.rule, error.address, error.line, error.column) == (
        "divisor-nonzero",
        "t.bl:2",
        2,
        1,
    )
    assert "`x/0` divides by zero" in error.message
