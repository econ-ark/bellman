"""The policy builder: the operations its lines form, the properties of a
maximization, the methods it admits, the kernels of its rows, the lines marked
`!doc`, the law of motion at the policy, and the grid lines and systems of its
candidates."""

import functools
import json
import re

import numpy
import pytest
from application_files import ADJUSTER_CONS_WITH_EGM_LINES_FILE, ROOT, STAGE_FILES, stage_file_id
from printed_text import PrintedStage, flat
from snapshot.record import (
    CORPUS_STAGE_FILES,
    ELABORATED_FILES,
    compared_suffixes,
    recording_path,
    term_text,
)
from stage_builders import methodized_by, read_only_printed_text, stage_from_text
from stage_texts import ARGMAX_DOC_LINE, CONS_RISKY_ASSET_PORT_TEXT
from two_sets import one_row_by_default

from bellman.refusal_examples import INVERSE_EULER
from bellman.refusals import ConstructionError
from bellman.stage.binding_verbs import methodize
from bellman.stage.kernels import kernel_of
from bellman.typing.typed_expressions import format_expression, free_identities

# a word that begins with `Selection`, `Inversion` or `Solution`, which no key
# of a row, identity of a box, label or kind of an encoding holds: a row of a
# card is of one of eight kinds of operation, and none of the three words
# names one of them
NOT_A_KIND_OF_OPERATION = re.compile(r"\b(?:Selection|Inversion|Solution)")


# the header of a block, whose id names the builder that its lines form
BLOCK_HEADER = re.compile(r"^\[id=(?P<block>[^,\]\s]+)")


# a line whose right side is an argmax, and the tags of its annotation
ARGMAX_EQUATION = re.compile(r"=\s*argmax_\{.*::\s*\[(?P<tags>[^\]]*)\]")


# five stage files that each write an argmax line not marked `!doc`; the
# construction of the housing-owner stage is refused, and only its text is read
FILES_WITH_AN_OPERATIVE_ARGMAX = [
    ROOT / "applications" / path
    for path in (
        "smooth-ambiguity-savings/declaration/stages/sa_savings/sa_savings.bl",
        "epstein-zin-savings/declaration/stages/ez_savings/ez_savings.bl",
        "durables/declaration/stages/tenure/tenure.bl",
        "retirement-choice/declaration/stages/ret_choice/ret_choice.bl",
        "housing-owner/declaration/stages/housing_choice/housing_choice.bl",
    )
]


def argmax_lines(path):
    """`(line number, block id, line id, doc)` of each argmax line of the stage
    file `path`, `doc` telling whether the annotation marks the line `!doc`."""
    block, found = None, []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        opened = BLOCK_HEADER.match(line)
        block = opened["block"] if opened else block
        written = ARGMAX_EQUATION.search(line)
        if written:
            identity = re.search(r"\bid=([^,\]\s]+)", written["tags"])[1]
            found.append((number, block, identity, "!doc" in written["tags"]))
    return found


@functools.cache
def files_with_an_argmax_line():
    """The stage files that elaborate and write an argmax line, operative or
    marked `!doc`, in the order of `ELABORATED_FILES`."""
    # each of these files has a policy block, and the others have none
    return [stage_file for stage_file in ELABORATED_FILES if argmax_lines(stage_file)]


def pytest_generate_tests(metafunc):
    """Gives each test that the mapping below names its rows `argmax_file`,
    read at collection; the consumption stage's file is in the default set."""
    # the name of each test with these rows, mapped to the function that
    # gives the rows
    rows = dict.fromkeys(
        (
            "test_no_output_of_a_stage_with_a_maximization_writes_selection_inversion_or_solution",
            "test_no_output_of_a_stage_with_a_maximization_writes_the_kind_argmax_with_a_subscript",
            "test_the_argmax_operations_of_a_stage_are_its_argmax_lines_not_marked_doc",
            "test_the_card_of_each_builder_with_an_argmax_line_prints_the_head_argmax",
            "test_no_encoding_of_a_stage_with_a_maximization_holds_an_optimality_obligation",
        ),
        files_with_an_argmax_line,
    ).get(metafunc.function.__name__)
    if rows is not None:
        metafunc.parametrize("argmax_file", one_row_by_default(rows()), ids=stage_file_id)


def printed_outputs(stage):
    """`(what, text)` of everything that `stage` prints or encodes."""
    yield "the stage's card", str(stage.math)
    for direction, graph in (("backward", stage.builder.bwd), ("forward", stage.builder.fwd)):
        for grain in (graph, graph.primitives, graph.sub_builders):
            drawing = grain.diagram()
            yield f"a {direction} listing", str(grain.list())
            yield f"a {direction} drawing", "\n".join(drawing.labels) + "\n" + drawing.source
        for name in graph.list():
            builder = graph[name]
            yield f"the card of {name}", str(builder)
            for key in builder.primitives.list():
                yield f"the card of {name} / {key}", str(builder.primitives[key])
    for direction in ("backward", "forward"):
        drawing = getattr(stage.initial, direction).diagram()
        yield (
            f"the {direction} initial diagram",
            "\n".join(drawing.labels) + "\n" + drawing.source,
        )
    listing = stage.definitions.list()
    for kind in listing:
        for identity in listing[kind]:
            yield f"the card of {identity}", str(stage.definitions[identity].math)
    yield "the encoding", json.dumps(stage.encoding(), ensure_ascii=False)


@pytest.fixture(scope="module")
def application_outputs(read_only_stage_from_file):
    """`application_outputs(stage_file)`: the `printed_outputs` of the stage
    of the stage file `stage_file`, computed once for each file."""
    return functools.cache(
        lambda stage_file: tuple(printed_outputs(read_only_stage_from_file(stage_file)))
    )


def holds_the_optimality_obligation(value):
    """Whether a value of an encoding, at any depth of its dictionaries and
    lists, holds an obligation of the condition `optimality`."""
    if isinstance(value, dict):
        return value.get("condition") == "optimality" or any(
            map(holds_the_optimality_obligation, value.values())
        )
    if isinstance(value, list):
        return any(map(holds_the_optimality_obligation, value))
    return False


@pytest.mark.parametrize(
    "stage_file",
    one_row_by_default(FILES_WITH_AN_OPERATIVE_ARGMAX, default=FILES_WITH_AN_OPERATIVE_ARGMAX[3]),
    ids=stage_file_id,
)
def test_argmax_lines_reports_a_line_not_marked_doc_in_each_of_five_maximizing_files(stage_file):
    lines = argmax_lines(stage_file)
    assert any(not doc for _, _, _, doc in lines)


@pytest.mark.parametrize("stage_file", one_row_by_default(STAGE_FILES), ids=stage_file_id)
def test_no_recording_parsed_term_or_printed_text_writes_selection_inversion_or_solution(
    parsed_source, stage_file
):
    texts = {
        recording_path(stage_file, suffix).name: recording_path(stage_file, suffix).read_text(
            encoding="utf-8"
        )
        for suffix in compared_suffixes(stage_file)
    }
    # the tests store the digests alone of the parsed term of every stage
    # file and of the printed text of a stage file outside the corpus stages
    texts["the parsed term"] = term_text(parsed_source(stage_file).term)
    if stage_file in ELABORATED_FILES and stage_file not in CORPUS_STAGE_FILES:
        texts["the printed text"] = read_only_printed_text(stage_file)
    assert [name for name, text in texts.items() if NOT_A_KIND_OF_OPERATION.search(text)] == []


# rows: one for each stage file of the applications that elaborates and writes
# an argmax line, operative or marked `!doc`, given by `pytest_generate_tests`
def test_no_output_of_a_stage_with_a_maximization_writes_selection_inversion_or_solution(
    argmax_file, application_outputs
):
    printed = application_outputs(argmax_file)
    assert [
        (what, match.group())
        for what, text in printed
        for match in NOT_A_KIND_OF_OPERATION.finditer(text)
    ] == []


# rows: one for each stage file of the applications that elaborates and writes
# an argmax line, operative or marked `!doc`, given by `pytest_generate_tests`
def test_no_output_of_a_stage_with_a_maximization_writes_the_kind_argmax_with_a_subscript(
    argmax_file, application_outputs
):
    printed = application_outputs(argmax_file)
    # a maximization prints with the operator head `argmax`, and `Argmax` is
    # the kind of the row it forms
    assert [what for what, text in printed if "Argmax_{" in text] == []


# rows: one for each stage file of the applications that elaborates and writes
# an argmax line, operative or marked `!doc`, given by `pytest_generate_tests`
def test_the_argmax_operations_of_a_stage_are_its_argmax_lines_not_marked_doc(
    argmax_file, read_only_stage_from_file
):
    lines = argmax_lines(argmax_file)
    stage = read_only_stage_from_file(argmax_file)
    keys = [str(key) for key in stage.builder.bwd.primitives.list()]
    assert sorted(key for key in keys if key.endswith("Argmax")) == sorted(
        f"{block}.{line}:Argmax" for _, block, line, doc in lines if not doc
    )


def test_the_policy_builder_of_a_maximization_with_a_property_lists_four_operations(
    cons_argmax,
):
    policy = cons_argmax.builder.policy
    assert [str(key) for key in policy.primitives.list()] == [
        "Pullback",
        "optimality:Aggregation",
        "optimality:Argmax",
        "Evaluation",
    ]


def test_the_policy_card_prints_the_property_of_an_argmax_under_its_row(cons_argmax):
    card = str(cons_argmax.builder.policy)
    lines = card.splitlines()
    row = next(i for i, line in enumerate(lines) if "optimality:Argmax" in line)
    label = next(i for i, line in enumerate(lines) if "optimality.euler" in line)
    closing = next(i for i, line in enumerate(lines) if i > row and "Evaluation" in line)
    assert row <= label < closing
    assert flat("optimality.euler: 𝑑𝑢(𝑐∼(m_d))") in flat(card)
    assert flat("⟂ m_d − 𝑐∼(m_d) ≥ 0") in flat(card)


def test_the_property_of_an_argmax_is_no_box_and_no_task(cons_argmax):
    backward = cons_argmax.builder.bwd
    policy = cons_argmax.builder.policy
    # the property stands on the stage, and the card of the policy builder
    # prints it
    assert flat("optimality.euler: 𝑑𝑢(𝑐∼(m_d))") in flat(str(policy))
    grains = (
        backward.primitives,
        backward.sub_builders,
        policy.primitives,
        policy.sub_builders,
        cons_argmax.initial.backward.primitives,
    )
    addresses = [str(key) for grain in grains for key in grain.list()]
    task_addresses = [row["address"] for row in cons_argmax.tasks()]
    assert [address for address in addresses + task_addresses if "euler" in address] == []


def test_a_method_typed_at_the_property_of_an_argmax_is_refused(cons_argmax):
    # the property stands on the stage, and the card of the policy builder
    # prints it
    assert flat("optimality.euler: 𝑑𝑢(𝑐∼(m_d))") in flat(str(cons_argmax.builder.policy))
    with pytest.raises(ConstructionError) as refused:
        methodized_by(cons_argmax, "policy.optimality.euler.method : !root_find\n")
    assert refused.value.rule == "name-in-scope"
    assert "policy.optimality.euler" in str(refused.value)


@pytest.mark.parametrize(
    "name", ["cons_argmax", "cons", "cons_obs", "port", "cons_with_egm_lines"]
)
def test_no_obligation_of_a_stage_with_a_maximization_has_the_condition_optimality(request, name):
    stage = request.getfixturevalue(name)
    assert "optimality" not in {item.condition for item in stage.obligations()}


def test_the_inverse_euler_kernel_of_cons_answers_its_explicit_side(cons_methodized):
    ρ = cons_methodized.par["ρ"].value
    inverse = cons_methodized.builder.policy["InvEuler:Aggregation"].kernel.func.compiled
    marginal, saving = numpy.array([2.0, 0.25, 0.8]), numpy.array([0.5, 1.0, 4.0])
    # the kernel's arguments in order: the value 𝑉≻, which the explicit side
    # does not read, the saving a, the marginal value D_{a}𝑉≻ and the
    # parameter ρ
    assert numpy.allclose(
        numpy.asarray(inverse(numpy.zeros_like(saving), saving, marginal, ρ)),
        marginal ** (-1 / ρ),
    )


def test_the_inverse_euler_row_of_cons_keeps_its_clause(cons_methodized):
    row = str(cons_methodized.builder.policy["InvEuler:Aggregation"])
    assert flat("𝑐≻(a) ≤ 𝑑𝑢𝑖𝑛𝑣(D_{a}𝑉≻(a)) ⟂ a ≥ 0") in flat(row)


@pytest.mark.parametrize(
    ("name", "target", "word", "admitted"),
    [
        ("cons_with_egm_lines", "policy", "egm", True),
        ("cons_argmax", "policy.optimality.argmax", "egm", True),
        ("port", "policy", "egm", True),
        ("cons_argmax", "policy.optimality.argmax", "root_find", True),
        ("adjuster_cons_with_egm_lines", "policy.choice.solve", "root_find", True),
        ("cons_argmax", "cntn_to_dcsn", "valuemax", True),
        ("cons_argmax", "policy", "valuemax", True),
        ("cons_argmax", "dcsn_to_arvl", "valuemax", True),
        ("adjuster_cons_with_egm_lines", "cntn_to_dcsn", "valuemax", True),
        ("adjuster_cons_with_egm_lines", "policy", "egm", True),
        ("cons_with_egm_lines", "policy.evaluate", "egm", False),
        ("sa_savings", "policy.objective.argmax", "valuemax", False),
        ("cons_argmax", "policy", "root_find", False),
        ("adjuster_cons_with_egm_lines", "policy.choice.solve", "valuemax", False),
    ],
    ids=[
        "egm-at-the-policy-builder-of-cons_with_egm_lines",
        "egm-at-the-argmax-of-cons_argmax",
        "egm-at-the-policy-builder-of-port",
        "root_find-at-the-argmax-of-cons_argmax",
        "root_find-at-the-form-solve-of-adjuster_cons",
        "valuemax-at-cntn_to_dcsn-of-cons_argmax",
        "valuemax-at-the-policy-builder-of-cons_argmax",
        "valuemax-at-dcsn_to_arvl-of-cons_argmax",
        "valuemax-at-cntn_to_dcsn-of-adjuster_cons",
        "egm-at-the-policy-builder-of-adjuster_cons",
        "refused-egm-at-the-evaluation-of-cons_with_egm_lines",
        "refused-valuemax-at-the-argmax-of-sa_savings",
        "refused-root_find-at-the-policy-builder-of-cons_argmax",
        "refused-valuemax-at-the-form-solve-of-adjuster_cons",
    ],
)
def test_methodize_admits_a_method_word_only_at_a_task_of_its_kind(
    request, name, target, word, admitted
):
    stage = request.getfixturevalue(name)
    if admitted:
        methodized = methodized_by(stage, f"{target}.method : !{word}\n")
        assert methodized.methods[target].word == "!" + word
        return
    with pytest.raises(ConstructionError) as refused:
        methodized_by(stage, f"{target}.method : !{word}\n")
    assert refused.value.rule == "method-admission"
    assert target in str(refused.value)


@pytest.mark.parametrize(
    ("name", "target"),
    [
        ("cons_with_egm_lines", "policy"),
        ("cons_argmax", "policy.optimality.argmax"),
        ("port", "policy"),
    ],
    ids=[
        "the-policy-builder-of-cons_with_egm_lines",
        "the-argmax-of-cons_argmax",
        "the-policy-builder-of-port",
    ],
)
def test_binding_egm_leaves_the_operations_of_the_policy_builder_unchanged(request, name, target):
    stage = request.getfixturevalue(name)
    methodized = methodized_by(stage, f"{target}.method : !egm\n")
    assert methodized.methods[target].word == "!egm"
    assert [str(key) for key in methodized.builder.policy.list()] == [
        str(key) for key in stage.builder.policy.list()
    ]


def test_a_line_whose_dotted_id_names_no_line_of_its_block_is_refused(cons_with_egm_lines_text):
    text = cons_with_egm_lines_text.replace("[id=InvEuler]", "[id=argmax.FOC]")
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, "cons.bl")
    assert "argmax.FOC" in str(refused.value)


def test_a_maximization_with_no_set_ranges_over_the_declared_set_of_its_control(
    cons_with_egm_lines_text,
):
    stage = stage_from_text(
        cons_with_egm_lines_text.replace("argmax_{cp : Γ(m_d)}", "argmax_{c}").replace(
            "𝑢(cp)", "𝑢(c)"
        )
    )
    [declared] = stage.builder.bwd["policy"].math.doc
    statement = format_expression(declared.statement, width=None)
    assert statement == "c∼(m_d) ∈ argmax_{c ∈ ℝ₊₊} [𝑢(c) + V≻(𝑔(m_d, c))]"
    assert "UNRESOLVED" not in statement


@pytest.fixture(scope="module")
def risky_portfolio():
    """The calibrated stage of the portfolio choice with one risky asset, whose
    objective is an expectation over the return shock φ."""
    return stage_from_text(CONS_RISKY_ASSET_PORT_TEXT).bind(
        {"R": 1.03, "φ_mean": 1.08, "σ_φ": 0.2}
    )


def test_the_first_order_condition_of_a_portfolio_choice_reads_the_pullback(risky_portfolio):
    backward = risky_portfolio.builder.bwd
    pullback = backward["policy", "Pullback"].math
    aggregation = backward["policy", "foc:Aggregation:1"].math
    expectation = backward["policy", "foc:Expectation:1"].math
    assert aggregation.inputs[0].identity in {wire.identity for wire in pullback.outputs}
    assert expectation.inputs[0].identity == aggregation.outputs[0].identity


@pytest.mark.parametrize(
    ("target", "point", "value"),
    [
        # the arguments (w_d, ς, φ) = (2, 0.3, 1.2), then the parameter R =
        # 1.03: the law of motion (1.03 + 0.3 × (1.2 − 1.03)) × 2 = 2.162
        ("policy:Pullback", (2.0, 0.3, 1.2), 2.162),
        # the arguments (𝑉≻, w_d, ς, φ, D_{k_next}𝑉≻) = (0, 2, 0.3, 1.2, 4),
        # then R = 1.03: (φ − R) · w_d · D_{k_next}𝑉≻ = 0.17 × 2 × 4 = 1.36
        ("policy.foc:Aggregation:1", (0.0, 2.0, 0.3, 1.2, 4.0), 1.36),
    ],
    ids=["pullback", "first-order-aggregation"],
)
def test_a_policy_kernel_of_a_portfolio_choice_reads_the_share_and_gives_its_value_at_a_point(
    risky_portfolio, target, point, value
):
    assert "ς" in kernel_of(risky_portfolio, target).arguments
    values = kernel_of(risky_portfolio, target).parameter_values
    assert kernel_of(risky_portfolio, target).func.compiled(*point, *values) == pytest.approx(
        value
    )


def test_the_pullbacks_of_the_decision_builder_and_of_the_policy_builder_differ_in_type(
    risky_portfolio,
):
    decision = risky_portfolio.builder.bwd["cntn_to_dcsn", "Pullback"].math
    policy = risky_portfolio.builder.bwd["policy", "Pullback"].math
    assert decision.outputs[0].mathematical_type != policy.outputs[0].mathematical_type


def test_the_listing_of_the_decision_builder_names_each_operation_and_its_output(
    cons_with_egm_lines,
):
    assert str(cons_with_egm_lines.builder.bwd["cntn_to_dcsn"].list()) == (
        "1  Pullback     primitive\n"
        "2  Aggregation  primitive  → 𝑉∼\n"
        "3  Evaluation   primitive  → 𝑉∼"
    )


def test_the_listing_of_the_policy_builder_of_cons_begins_with_the_inverse_euler_row(
    cons_with_egm_lines,
):
    listing = cons_with_egm_lines.builder.bwd["policy"].list()
    assert listing.entries[0][:4] == (
        "InvEuler:Aggregation",
        "policy.InvEuler:Aggregation",
        "primitive",
        "𝑐≻",
    )


def test_the_decision_policy_is_a_function_of_the_decision_state_where_the_candidates_are_nodes(
    benhabib_stage,
):
    # `benhabib_stage` is read from the stage file of the model of Benhabib,
    # Bisin and Luo (2019); the methods file beside the stage file marks the
    # two candidate lines of the endogenous grid method `!node`
    methods = ROOT / "applications/benhabib-2019/declaration/stages/benhabib_bellman/methods.bl"
    policy = methodize(benhabib_stage, methods).dcsn["c"].func.math
    assert str(policy).splitlines()[0] == "𝑐∼ : (m : Xm) → ℝ₊,  𝑐∼(m) ∈ Γ_c(m)"


def test_the_forward_push_forward_reads_the_policy_and_the_law_of_motion_by_identity(cons):
    push_forward = cons.dcsn.builder.fwd["Pushforward"].math
    identities = {str(identity) for identity in free_identities(push_forward.expression)}
    assert {"cons:function:dcsn:c", "cons:g:dcsn_to_cntn"} <= identities
    assert not any(":alias:" in identity for identity in identities)
    assert push_forward.where == ()
    assert "UNRESOLVED" not in str(push_forward.expression)


def test_the_state_choice_measure_reads_the_policy_by_identity(cons):
    choice = cons.dcsn.builder.fwd.state_choice_measure()
    assert "cons:function:dcsn:c" in {str(identity) for identity in free_identities(choice)}
    assert "UNRESOLVED" not in str(choice)


@pytest.fixture(scope="module")
def cons_without_the_doc_line(cons_with_egm_lines_text):
    """The stage `cons` with the lines of the endogenous grid method, and
    without its documentation line, the line marked `!doc`."""
    return stage_from_text(
        cons_with_egm_lines_text.replace(ARGMAX_DOC_LINE, ""), "without_documentation.bl"
    )


def test_the_doc_line_changes_neither_the_inputs_nor_the_rule_of_the_identification(
    cons_with_egm_lines_text, cons_with_egm_lines, cons_without_the_doc_line
):
    assert cons_with_egm_lines_text.count(ARGMAX_DOC_LINE) == 1
    documented = cons_with_egm_lines.builder.bwd["policy", "cons_choice:Pullback"].math
    undocumented = cons_without_the_doc_line.builder.bwd["policy", "cons_choice:Pullback"].math
    assert len(documented.inputs) == 2
    assert documented.inputs == undocumented.inputs
    assert documented.outputs[0].rules == undocumented.outputs[0].rules
    assert len(documented.outputs[0].rules) == 1


def test_the_doc_line_changes_the_set_of_the_output_of_the_identification(
    cons_with_egm_lines, cons_without_the_doc_line
):
    documented = cons_with_egm_lines.builder.bwd["policy", "cons_choice:Pullback"].math
    undocumented = cons_without_the_doc_line.builder.bwd["policy", "cons_choice:Pullback"].math
    assert format_expression(
        documented.outputs[0].mathematical_type.carrier, width=None
    ) != format_expression(undocumented.outputs[0].mathematical_type.carrier, width=None)


def test_the_decision_builder_is_at_the_policy(cons):
    record = cons.builder.bwd["cntn_to_dcsn"].math
    [at] = record.at
    assert at.symbol == "𝑐∼" and str(at.identity) == "cons:function:dcsn:c"
    assert format_expression(at.mathematical_type.carrier, width=None) == (
        "{c ∈ (Xm → ℝ₊₊) | c(m_d) ∈ Γ(m_d)}"
    )


# a law of motion or an aggregator named at the policy by a perch mark
# followed directly by a comma and the policy, a form the package does not
# print
PERCH_MARK_AND_COMMA = re.compile(r"[≺≻],[^\s]")


@pytest.mark.parametrize("name", ["cons", "port"])
def test_no_printed_or_drawn_text_names_the_law_at_the_policy_by_a_perch_mark_and_a_comma(
    request, name
):
    stage = request.getfixturevalue(name)
    texts = [text for _, text, _ in PrintedStage(stage)]
    for graph in (stage.builder.bwd, stage.builder.fwd):
        texts += [graph.diagram().source, graph.primitives.diagram().source]
        for builder_name in graph.list():
            builder = graph[builder_name]
            texts += [
                str(builder.signature()),
                str(builder.primitives.list()),
                builder.diagram().source,
            ]
            texts += [
                str(builder.primitives[key].signature()) for key in builder.primitives.list()
            ]
    found = [match.group(0) for text in texts for match in PERCH_MARK_AND_COMMA.finditer(text)]
    assert found == [], (stage.name, found[:6])


def test_the_signature_of_the_decision_pullback_writes_the_law_with_a_dot(cons):
    pullback = str(cons.builder.bwd["cntn_to_dcsn"]["Pullback"].signature())
    assert "𝑉≻ ∘ 𝑔≻(·, 𝑐∼) : (m_d : Xm) → [−∞, ∞)" in pullback


@pytest.mark.parametrize(
    ("name", "direction", "label"),
    [
        ("cons", "bwd", "𝑉≻ ∘ 𝑔≻(·, 𝑐∼)"),
        ("cons", "bwd", "𝐺(·, ·, 𝑐∼)"),
        ("cons", "bwd", "𝑉≻(𝑔≻(m_d,\\n𝑐∼(m_d)))"),
        ("cons", "fwd", "𝑔≻(·, 𝑐∼)∗μ"),
        ("port", "bwd", "𝑉≻ ∘ 𝑔≻(·, 𝜍∼, ·,\\n·)"),
        ("port", "bwd", "𝐺(·, ·, 𝜍∼)"),
    ],
    ids=[
        "cons-backward-pulled-back-value",
        "cons-backward-aggregator",
        "cons-backward-value-at-the-point-wrapped",
        "cons-forward-push-forward",
        "port-backward-pulled-back-value",
        "port-backward-aggregator",
    ],
)
def test_a_drawing_labels_a_wire_with_the_policy_where_the_law_or_aggregator_reads_the_control(
    request, name, direction, label
):
    graph = getattr(request.getfixturevalue(name).builder, direction)
    assert f'label="{label}"' in graph.diagram().source


def test_the_doc_line_of_cons_forms_no_operation_of_its_policy_builder(cons_with_egm_lines):
    assert list(cons_with_egm_lines.builder.bwd["policy"].primitives.list()) == [
        "InvEuler:Aggregation",
        "endoggrid:Aggregation",
        "cons_choice:Pullback",
        "Evaluation",
    ]


@pytest.mark.parametrize(
    "name", ["port", "risky_portfolio"], ids=["port", "the-portfolio-choice-with-one-risky-asset"]
)
def test_the_doc_line_of_a_portfolio_choice_forms_no_operation_of_its_policy_builder(
    request, name
):
    keys = request.getfixturevalue(name).builder.bwd["policy"].primitives.list()
    assert list(keys) == [
        "Pullback",
        "foc:Aggregation:1",
        "foc:Expectation:1",
        "foc:Aggregation",
        "Evaluation",
    ]


def test_the_policy_builder_holds_its_doc_line_with_its_source(cons_with_egm_lines):
    [declared] = cons_with_egm_lines.builder.bwd["policy"].math.doc
    assert declared.source.address == "policy.optimality" and declared.source.doc
    assert declared.source.text.startswith("c      = argmax_{cp : Γ(m_d)}(𝑢(cp) + V[>])")


@pytest.mark.parametrize(
    ("name", "statement"),
    [
        ("cons_with_egm_lines", "c∼(m_d) ∈ argmax_{cp ∈ Γ(m_d)} [𝑢(cp) + V≻(𝑔(m_d, cp))]"),
        ("port", "ς∼(k_d) ∈ argmax_{ς ∈ Γ_ς(k_d)} [E_{Ψ, θ}[V≻(𝑔(k_d, ς, Ψ, θ))]]"),
        (
            "adjuster_cons_with_egm_lines",
            "(c∼(m, z_d), h_choice∼(m, z_d)) ∈ argmax_{c ∈ Γ_c(m), h_choice ∈ Γ_h(m − c)}"
            " [𝑢(c, h_choice) + β · V≻(𝑔(m, z_d, c, h_choice))]",
        ),
    ],
    ids=["cons", "port", "adjuster_cons_with_egm_lines"],
)
def test_the_doc_statement_writes_the_policy_in_the_argmax_with_the_value_at_the_law_of_motion(
    request, name, statement
):
    [declared] = request.getfixturevalue(name).builder.bwd["policy"].math.doc
    assert format_expression(declared.statement, width=None) == statement


# the grid line and the law of motion of the inverse Euler form of the
# consumption stage, `INVERSE_EULER`, whose policy block writes the grid line
# `m[>] = a + c[>]`
INVERSE_EULER_GRID_LINE = "    m[>] = a + c[>]        :: [id=grid]"
INVERSE_EULER_LAW = "    a = m - c\n"


def changed_grid_line(right):
    """The change of the grid line of the inverse Euler form to the line with
    right side `right`, as a pair `(line written, line that replaces it)`."""
    return (INVERSE_EULER_GRID_LINE, f"    m[>] = {right}    :: [id=grid]")


def with_changes(text, changes):
    """`text` with each pair `(line written, line that replaces it)` of
    `changes` applied in order."""
    for written, changed in changes:
        text = text.replace(written, changed)
    return text


@pytest.fixture(scope="module")
def inverse_euler_text():
    """The inverse Euler form of the consumption stage, `INVERSE_EULER`."""
    return INVERSE_EULER


@pytest.fixture(scope="module")
def adjuster_text():
    """The text of the stage file of the durables adjuster, whose policy block
    holds endogenous grid lines and whose law of motion has several outputs."""
    return (ROOT / ADJUSTER_CONS_WITH_EGM_LINES_FILE).read_text(encoding="utf-8")


# the grid line of the durables adjuster as its stage file writes it
ADJUSTER_GRID_LINE = "m[>]          = a_nxt_adj + c[>] + (1 + τ)*h_nxt_adj"


# Each row: the fixture of the text, its changes, and either the name of the
# stage that the changed text elaborates to, `t` for the inverse Euler form,
# or the address of the refusal with the phrases of its message.
GRID_LINES = [
    pytest.param(
        "inverse_euler_text",
        (changed_grid_line("c[>] + a"),),
        "t",
        None,
        id="a-sum-in-another-order",
    ),
    pytest.param(
        "inverse_euler_text",
        (changed_grid_line("(a + c[>])*1"),),
        "t",
        None,
        id="a-product-with-one",
    ),
    pytest.param(
        "inverse_euler_text",
        (changed_grid_line("2*(a + c[>]) - a - c[>]"),),
        "t",
        None,
        id="a-sum-whose-terms-cancel",
    ),
    # a decimal literal is read as the rational number its spelling denotes,
    # so that 0.9 and 10/9 are reciprocal in the comparison
    pytest.param(
        "inverse_euler_text",
        (changed_grid_line("10*a/9 + c[>]"), (INVERSE_EULER_LAW, "    a = 0.9*(m - c)\n")),
        "t",
        None,
        id="a-decimal-literal-in-the-law-of-motion",
    ),
    # a grid line that agrees with the law of motion only under an identity
    # among declared functions is refused, and the message says so
    pytest.param(
        "inverse_euler_text",
        (changed_grid_line("a + 𝑑𝑢𝑖𝑛𝑣(𝑑𝑢(c[>]))"),),
        None,
        (
            "policy.grid",
            (
                "the grid line m[>] = a + 𝑑𝑢𝑖𝑛𝑣(𝑑𝑢(c[>]))",
                "the law of motion gives m[>] = a + c[>]",
                "it applies the functions 𝑑𝑢, 𝑑𝑢𝑖𝑛𝑣",
                "assumes no identity",
            ),
        ),
        id="refused-an-identity-of-declared-functions",
    ),
    pytest.param(
        "inverse_euler_text",
        (changed_grid_line("a + 2*c[>]"),),
        None,
        (
            "policy.grid",
            (
                "the grid line m[>] = a + 2*c[>]",
                "the law of motion gives m[>] = a + c[>]",
                "does not reduce to",
            ),
        ),
        id="refused-a-candidate-doubled",
    ),
    # a law of motion with several outputs is solved through its other lines:
    # the housing line gives the control without a candidate
    pytest.param("adjuster_text", (), "adjuster_cons", None, id="a-law-of-several-outputs"),
    pytest.param(
        "adjuster_text",
        ((ADJUSTER_GRID_LINE, "m[>]          = a_nxt_adj + c[>] + h_nxt_adj         "),),
        None,
        (
            "policy.endoggrid",
            (
                "the grid line m[>] = a_nxt_adj + c[>] + h_nxt_adj",
                "its lines a_nxt_adj = m - c - (1 + τ)*h_choice and h_nxt_adj = h_choice "
                "solved for m and h_choice at the candidate c[>]",
                "the law of motion gives m[>] = a_nxt_adj + c[>] + (1 + τ)*h_nxt_adj",
                "does not reduce to",
            ),
        ),
        id="refused-a-term-left-out-of-a-law-of-several-outputs",
    ),
    pytest.param(
        "cons_obs_file_text", (), "cons_obs", None, id="the-grid-line-of-the-stage-file-cons_obs"
    ),
]


@pytest.mark.parametrize(("text", "changes", "name", "refusal"), GRID_LINES)
def test_a_grid_line_is_accepted_only_where_the_solved_law_of_motion_gives_it(
    request, text, changes, name, refusal
):
    written = request.getfixturevalue(text)
    assert [line for line, _ in changes if written.count(line) != 1] == []
    changed = with_changes(written, changes)
    if refusal is None:
        assert stage_from_text(changed).name == name
        return
    address, phrases = refusal
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed)
    assert (refused.value.rule, refused.value.address) == ("grid-line-consistency", address)
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


def test_a_law_of_motion_that_is_not_affine_in_the_decision_state_is_not_solved():
    changes = (changed_grid_line("a + 5*c[>]"), (INVERSE_EULER_LAW, "    a = m*m - c\n"))
    assert [line for line, _ in changes if INVERSE_EULER.count(line) != 1] == []
    unsolved_stage = stage_from_text(with_changes(INVERSE_EULER, changes))
    # the grid line is not checked, and no condition is added in place of the
    # check
    assert {item.condition for item in unsolved_stage.obligations()} == {
        item.condition for item in stage_from_text(INVERSE_EULER).obligations()
    }


# a policy block whose one operative statement, the first-order condition,
# has two unknowns, c and h: one equation cannot determine two unknowns, and
# the refusal names both counts and the spelling `solve_{…}`
ONE_STATEMENT_IN_TWO_UNKNOWNS = """@stage: two

Xa := ℝ₊₊

β : (0,1)
γ : (1, inf)

𝑢(c : ℝ₊₊) := c^(1-γ)/(1-γ)
𝑑𝑢(c : ℝ₊₊) := c^(-γ)
Γ(m : ℝ₊₊) := (0, m]

[id=arvl_to_dcsn, (m : ℝ₊₊) : !arvl -> (m_d : ℝ₊₊) : !dcsn] {
    m_d = m
}

[id=dcsn_to_cntn, (m_d, c : ℝ₊₊ @ !ctrl, h : ℝ₊₊ @ !ctrl) : !dcsn -> (a : Xa) : !cntn] {
    a = m_d - c - h
}

[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, c, h) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {
    V = 𝑢(c) + 𝑢(h) + β*V[>]
}

[id=dcsn_to_arvl, V : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    V[<] = V
}

[id=policy, (V[>] : ℝ @ !vlu) : !cntn -> (c : ℝ₊₊ @ !ctrl, h : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{c : Γ(m_d)}(𝑢(c) + β*V[>])   :: [id=optimality, !doc]
    𝑑𝑢(c) + 𝑑𝑢(h) = β*D_{a}V[>]              :: [id=euler]
}
"""


def test_a_system_with_fewer_statements_than_unknowns_is_refused():
    # the one equation of the block mentions the two outputs c and h and no
    # other statement defines either, so the system has one statement and two
    # unknowns and determines neither
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(ONE_STATEMENT_IN_TWO_UNKNOWNS, "two.bl")
    error = refused.value
    assert (error.rule, error.address) == ("not-constructed", "policy.euler")
    assert "1 statement of builder 'policy' (policy.euler) states" in error.message
    assert "a relation in 2 unknowns (c, h)" in error.message
    assert "`c, h = solve_{c, h}(…)`" in error.message
