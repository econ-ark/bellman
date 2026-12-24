"""The rows that the side panel of Model Explorer shows for a node and for a
layer of a builders graph in the view of a stage: the rows read from the
card of a primitive, the signature of a builder, the methods, the local
abbreviations, the parameters, the settings and the feasible sets; and the
sections of a card, from which those rows are read."""

import re

import pytest
from application_files import ROOT
from model_explorer_views import (
    attributes,
    builders_graphs,
    direction_rows,
    graph_named,
    needs_viewer,
    stage_rows,
)
from stage_builders import stage_from_text
from stage_graphs import operator_boxes
from stage_texts import corpus_text

from bellman.display.cards import WORDS, SourceLine
from bellman.factory.model_explorer import piece_handle
from bellman.native.identity import box_identity
from bellman.stage import box_attributes, card_sections, source_lines
from bellman.stage.binding_verbs import methodize
from bellman.stage.kernels import kernel_of

# the durables keeper's consumption stage, and the methods file beside it
KEEPER_CONS_FILE = "applications/durables/declaration/stages/keeper_cons/keeper_cons.bl"
KEEPER_CONS_METHODS_FILE = "applications/durables/declaration/stages/keeper_cons/methods.bl"

# the methods file beside the stage file of the house choice
HOUSE_CHOICE_METHODS = "applications/housing-frictions/declaration/stages/house_choice/methods.bl"


# the stages on whose rows the numbering of several values is checked
NUMBERED_STAGES = (
    "cons",
    "cons_obs",
    "port",
    "ret_choice",
    "house_choice",
    "house_choice_methodized",
    "sa_savings",
    "adjuster_saving",
    "keeper_cons_methodized",
    "cons_methodized_without_calibration",
    "cons_specified",
)


def box_named(stage, direction, name):
    """The primitive box of one builders graph that has this whole name."""
    return next(box for box in operator_boxes(stage, direction) if box.name == name)


def boxes_before(stage, direction, box):
    """The primitive boxes of the builders graph of `direction` that write a
    wire `box` reads."""
    read = {wire.identity for wire in box.dom.inside}
    return [
        other
        for other in operator_boxes(stage, direction)
        if read & {wire.identity for wire in other.cod.inside}
    ]


def printed_side(signature, word):
    """One side of a signature as it prints it, its entries separated by
    `, `."""
    return ", ".join(str(line) for side, line in signature.entries if side == word)


def printed_sections(card):
    """The sections of a printed card, each its heading line and its rows,
    read from its text as a reader reads it."""
    lines = card.splitlines()
    heavy = [index for index, line in enumerate(lines) if line.startswith("━")]
    found = []
    for line in lines[heavy[0] + 1 : heavy[-1]]:
        if not line.strip() or line.startswith("─"):
            continue
        if not line.startswith(" "):
            found.append((line, []))
        else:
            found[-1][1].append(line)
    sections = []
    for heading, content in found:
        column = min((len(line) - len(line.lstrip(" ")) for line in content), default=0)
        rows = []
        for line in content:
            if not rows or len(line) - len(line.lstrip(" ")) == column:
                rows.append([line])
            else:
                rows[-1].append(line)
        sections.append((heading, tuple(tuple(row) for row in rows)))
    return sections


def one_line(row):
    """A row of a printed card on one line: its lines without their
    indentation, joined by one space."""
    return " ".join(line.strip() for line in row)


def with_single_spaces(text):
    """A text with every run of spaces written as one space, so that two
    texts are compared apart from the columns a card aligns them in."""
    return " ".join(text.split())


def printed_rules(card):
    """The rules of a printed card's `Rule` section as a reader reads them,
    each on one line with single spaces."""
    rules = []
    for heading, rows in printed_sections(card):
        if heading != "Rule":
            continue
        for row in rows:
            text = with_single_spaces(one_line(row))
            if text.startswith("on ") and rules:
                rules[-1] = f"{rules[-1]} {text}"
            else:
                rules.append(text)
    return rules


def quoted_lines(card):
    """The file and the line numbers of the printed card's `Source` section,
    or None where the card prints no `Source` section."""
    for heading, rows in printed_sections(card):
        if heading.startswith("Source"):
            return heading[len("Source") :].strip(), [int(row[0].split()[0]) for row in rows]
    return None


def named_lines(lines):
    """The file and the line numbers that a row `lines` names, each run such
    as `18–19` written out, or None for the empty text."""
    if not lines:
        return None
    file, _, runs = lines.partition(" ")
    numbers = []
    for run in runs.split(", "):
        first, _, last = run.partition("–")
        numbers.extend(range(int(first), int(last or first) + 1))
    return file, numbers


def values_of(shown, word):
    """The values of the row `word` of a node or of a layer, in order, read
    from the rows `word 1`, `word 2`, … where it has several."""
    if word in shown:
        return [shown[word]]
    return [shown[key] for key in shown if re.fullmatch(rf"{word} \d+", key)]


def words_numbered_wrongly(shown):
    """The words of the numbered rows of a node or a layer whose numbers do
    not run 1, 2, …, number one value alone, or stand beside a row `word`."""
    numbers = {}
    for key in shown:
        found = re.fullmatch(r"(.+) (\d+)", key)
        if found:
            numbers.setdefault(found[1], []).append(int(found[2]))
    return [
        word
        for word, word_numbers in numbers.items()
        if word_numbers != list(range(1, len(word_numbers) + 1))
        or len(word_numbers) == 1
        or word in shown
    ]


@pytest.fixture(scope="module")
def keeper_cons_methodized():
    """The durables keeper's consumption stage methodized by its methods file,
    whose lines of the endogenous grid method replace its maximization."""
    stage = stage_from_text(
        (ROOT / KEEPER_CONS_FILE).read_text(encoding="utf-8"), KEEPER_CONS_FILE
    )
    return methodize(stage, ROOT / KEEPER_CONS_METHODS_FILE)


@pytest.fixture(scope="module")
def house_choice_methodized(house_choice):
    """The house choice methodized by its methods file, whose derivative lines
    name the continuation coordinates of the keep branch."""
    return methodize(house_choice, ROOT / HOUSE_CHOICE_METHODS)


# The signature of a builder on its layer


@needs_viewer
def test_a_builders_layer_shows_first_the_signature_that_the_builder_prints(cons, view_of):
    signature = cons.builder.bwd["policy"].signature()
    shown = graph_named(view_of(cons), "backward").groupNodeAttributes["policy"]
    assert list(shown) == ["inputs", "outputs", "feasible set", "parameter"]
    assert {side: shown[side] for side in ("inputs", "outputs")} == {
        "inputs": printed_side(signature, "in"),
        "outputs": printed_side(signature, "out"),
    }
    assert shown["inputs"] == "𝑉≻ : (a : Xa) → [−∞, ∞)"


@needs_viewer
def test_the_nodes_inputs_and_outputs_show_the_signature_of_the_whole_graph(cons, view_of):
    nodes = {n.id: n for n in graph_named(view_of(cons), "backward").nodes}
    whole = cons.builder.bwd.signature()
    assert attributes(nodes["GraphInputs"]) == {"inputs": printed_side(whole, "in")}
    assert attributes(nodes["GraphOutputs"]) == {"outputs": printed_side(whole, "out")}
    assert attributes(nodes["GraphInputs"]) == {"inputs": "𝑉≻ : (a : Xa) → [−∞, ∞)"}


@needs_viewer
def test_a_sub_builders_layer_shows_the_outputs_that_the_sub_builder_prints(sa_savings, view_of):
    shown = graph_named(view_of(sa_savings), "backward").groupNodeAttributes
    risk = sa_savings.builder.bwd["cntn_to_dcsn"]["risk_ce"].signature()
    assert shown["cntn_to_dcsn/risk_ce"]["outputs"] == printed_side(risk, "out")


@needs_viewer
def test_a_sub_builders_layer_shows_its_signature_alone(sa_savings, view_of):
    layers = graph_named(view_of(sa_savings), "backward").groupNodeAttributes
    # sa_savings has two sub-builders, its authored nodes
    assert any("/" in namespace for namespace in layers)
    for namespace, shown in layers.items():
        if "/" in namespace:
            assert list(shown) == ["inputs", "outputs"], namespace


@needs_viewer
def test_a_layer_shows_a_signature_that_the_printing_breaks_on_one_line(adjuster_saving, view_of):
    signature = adjuster_saving.builder.bwd["policy"].signature()
    printed = [str(line) for side, line in signature.entries if side == "out"]
    # the printing breaks the outputs over several lines
    assert any("\n" in line for line in printed)
    layers = graph_named(view_of(adjuster_saving), "backward").groupNodeAttributes
    assert layers["policy"]["outputs"] == ", ".join(one_line(line.split("\n")) for line in printed)


@pytest.mark.parametrize(("name", "direction"), direction_rows("cons", "port", "ret_choice"))
def test_no_row_of_a_primitive_holds_a_line_break(name, direction, request):
    stage = request.getfixturevalue(name)
    for box in operator_boxes(stage, direction):
        shown = box_attributes(stage, direction, box)
        assert all("\n" not in value for value in shown.values()), box.name


@needs_viewer
@pytest.mark.parametrize(
    "name", stage_rows("cons_methodized_without_calibration", "adjuster_saving")
)
def test_no_row_of_a_node_a_port_or_a_layer_of_the_view_holds_a_line_break(name, request, view_of):
    for graph in view_of(request.getfixturevalue(name)).graphs:
        for node in graph.nodes:
            items = [node, *node.inputsMetadata, *node.outputsMetadata]
            assert all("\n" not in pair.value for item in items for pair in item.attrs), node.id
        for shown in (graph.groupNodeAttributes or {}).values():
            assert all("\n" not in value for value in shown.values())


# The rows of a primitive


@needs_viewer
def test_the_row_kind_of_a_node_is_the_kind_of_its_box(
    cons_methodized_without_calibration, view_of
):
    nodes = {
        n.id: n
        for n in graph_named(view_of(cons_methodized_without_calibration), "backward").nodes
    }
    for box in operator_boxes(cons_methodized_without_calibration, "backward"):
        node = nodes[str(box_identity(box))]
        assert attributes(node)["kind"] == box_identity(box).kind, box.name


@needs_viewer
def test_the_node_of_an_operator_stated_at_a_policy_shows_the_policy_in_its_row_policy(
    cons_methodized_without_calibration, view_of
):
    nodes = {
        n.id: n
        for n in graph_named(view_of(cons_methodized_without_calibration), "backward").nodes
    }
    assert attributes(nodes["cntn_to_dcsn:Pullback"])["policy"] == "𝑐∼"


@pytest.mark.parametrize(("name", "direction"), direction_rows("cons", "port", "ret_choice"))
def test_the_kernel_rows_of_a_primitive_are_the_lines_that_its_kernel_prints(
    name, direction, request
):
    stage = request.getfixturevalue(name)
    for box in operator_boxes(stage, direction):
        shown = box_attributes(stage, direction, box)
        assert "\n".join(values_of(shown, "kernel")) == kernel_of(stage, box).math, box.name


@pytest.mark.parametrize(("name", "direction"), direction_rows("cons", "port", "ret_choice"))
def test_the_rule_rows_of_a_primitive_are_the_rules_of_its_card(name, direction, request):
    stage = request.getfixturevalue(name)
    for box in operator_boxes(stage, direction):
        identity = box_identity(box)
        expected = printed_rules(str(piece_handle(stage, direction, box).math))
        if identity.kind == "Evaluation":
            before = {
                rule
                for other in boxes_before(stage, direction, box)
                for rule in printed_rules(str(piece_handle(stage, direction, other).math))
            }
            expected = [rule for rule in expected if rule not in before]
        rules = values_of(box_attributes(stage, direction, box), "rule")
        assert ["".join(rule.split()) for rule in rules] == [
            "".join(rule.split()) for rule in expected
        ], identity


@pytest.mark.parametrize(
    ("name", "direction"),
    direction_rows(
        "cons", "port", "ret_choice", "cons_methodized_without_calibration", "house_choice"
    ),
)
def test_the_row_lines_names_the_file_and_the_lines_that_the_card_quotes(name, direction, request):
    stage = request.getfixturevalue(name)
    for box in operator_boxes(stage, direction):
        card = str(piece_handle(stage, direction, box).math)
        shown = box_attributes(stage, direction, box)
        assert named_lines(shown.get("lines")) == quoted_lines(card), box.name


@pytest.mark.parametrize(
    ("name", "direction"), direction_rows("cons_methodized_without_calibration", "house_choice")
)
def test_source_lines_answers_the_file_and_the_lines_that_the_printed_card_quotes(
    name, direction, request
):
    stage = request.getfixturevalue(name)
    for box in operator_boxes(stage, direction):
        record = piece_handle(stage, direction, box).math
        quoted = quoted_lines(str(record))
        if quoted is not None:
            file, numbers = quoted
            assert source_lines(record) == tuple(SourceLine(file, n) for n in numbers)


@pytest.mark.parametrize(("name", "direction"), direction_rows("ret_choice", "house_choice"))
def test_a_primitive_shows_no_row_where(name, direction, request):
    stage = request.getfixturevalue(name)
    cards = [
        str(piece_handle(stage, direction, box).math) for box in operator_boxes(stage, direction)
    ]
    # the cards of the primitives print a `Where` section
    assert any(heading == "Where" for card in cards for heading, _ in printed_sections(card))
    for box in operator_boxes(stage, direction):
        assert not values_of(box_attributes(stage, direction, box), "where"), box.name


@pytest.mark.parametrize(("name", "direction"), direction_rows("cons", "port", "ret_choice"))
def test_a_primitive_shows_no_call_that_prints_its_card(name, direction, request):
    stage = request.getfixturevalue(name)
    for box in operator_boxes(stage, direction):
        assert "card" not in box_attributes(stage, direction, box), box.name


@pytest.mark.parametrize("name", stage_rows("cons", "port", "ret_choice"))
def test_a_primitive_shows_none_of_the_conditions_that_its_card_prints(name, request):
    stage = request.getfixturevalue(name)
    conditions = 0
    for box in operator_boxes(stage, "backward"):
        shown = box_attributes(stage, "backward", box)
        assert not [key for key in shown if key.startswith("condition")], box.name
        card = str(piece_handle(stage, "backward", box).math)
        conditions += sum(
            len(rows)
            for heading, rows in printed_sections(card)
            if heading.split("  ")[0] == "Conditions"
        )
    # the cards print conditions, which the view leaves out
    assert conditions > 0


def test_an_evaluation_omits_the_rule_of_the_box_before_it_though_their_cards_differ_in_its_region(
    cons_obs,
):
    box = box_named(cons_obs, "backward", "policy:Evaluation")
    evaluation = box_attributes(cons_obs, "backward", box)
    assert values_of(evaluation, "rule") == ["𝑐∼ : (m_d : Xm) → ℝ₊₊,  𝑐∼(m_d) ∈ Γ(m_d)"]


def test_the_decision_aggregation_of_cons_shows_its_rows_in_reading_order_with_their_values(
    cons,
):
    aggregation = box_named(cons, "backward", "cntn_to_dcsn:Aggregation")
    shown = box_attributes(cons, "backward", aggregation)
    # the order an economist reads: what the box is, the policy it is
    # stated at, the rules it states, the function it computes, and the
    # lines; a method bound within the box stands before the lines
    assert list(shown) == ["kind", "policy", "rule", "kernel 1", "kernel 2", "lines"]
    assert shown["kind"] == "Aggregation"
    assert values_of(shown, "kernel") == [
        "𝐺≻ : (V≻ : [−∞, ∞), m_d : Xm, c : ℝ₊₊) → [−∞, ∞),  c ∈ Γ(m_d)",
        "V∼ = 𝐺≻(V≻, m_d, c) = 𝑢(c) + V≻",
    ]
    assert values_of(shown, "rule") == [
        "𝑉∼(m_d) = 𝑢(𝑐∼(m_d)) + 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d)))",
    ]
    assert shown["lines"] == "cons.bl 21"


def test_a_rule_that_the_card_breaks_over_several_lines_is_one_row(ret_choice):
    pushforward = box_named(ret_choice, "forward", "dcsn_to_cntn:Pushforward")
    shown = box_attributes(ret_choice, "forward", pushforward)
    assert values_of(shown, "rule") == [
        "μ_work≻(B) = μ∼({a_d ∈ ℝ₊ | 𝑑∼(a_d) = work ∧ 𝑔_work≻(a_d) ∈ B})",
        "μ_retire≻(B) = μ∼({a_d ∈ ℝ₊ | 𝑑∼(a_d) = retire ∧ 𝑔_retire≻(a_d) ∈ B})",
    ]


def test_a_section_of_one_row_or_a_kernel_of_one_line_is_named_by_its_word_alone(ret_choice):
    argmax = box_named(ret_choice, "backward", "policy.choice:Argmax")
    shown = box_attributes(ret_choice, "backward", argmax)
    assert shown["rule"] == (
        "𝑑∼(a_d) ∈ argmax_{d ∈ {work, retire}} [(𝑉_w≻(𝑔_work≻(a_d)) − δ, 𝑉_r≻(𝑔_retire≻(a_d)))[d]]"
    )
    assert shown["kernel"] == kernel_of(ret_choice, argmax).math
    assert not {"rule 1", "kernel 1"} & set(shown)


def test_a_primitive_whose_card_prints_no_rule_shows_no_rule(keeper_cons_methodized):
    stage = keeper_cons_methodized
    # the identification `c = c[>]` is the one primitive of the stages of the
    # applications whose card prints no `Rule` section
    box = box_named(stage, "backward", "policy.cons_choice:Pullback")
    # the card prints no `Rule` section
    assert printed_rules(str(piece_handle(stage, "backward", box).math)) == []
    assert not values_of(box_attributes(stage, "backward", box), "rule")


def test_an_identification_shows_the_equation_and_the_unknowns_of_its_kernel(
    keeper_cons_methodized,
):
    stage = keeper_cons_methodized
    box = box_named(stage, "backward", "policy.cons_choice:Pullback")
    shown = box_attributes(stage, "backward", box)
    assert values_of(shown, "kernel") == ["equation 𝑐∼ = 𝑐≻", "unknowns c"]


@pytest.mark.parametrize(("name", "direction"), direction_rows(*NUMBERED_STAGES))
def test_several_values_of_one_row_of_a_primitive_are_numbered_from_one(name, direction, request):
    stage = request.getfixturevalue(name)
    shown = [box_attributes(stage, direction, box) for box in operator_boxes(stage, direction)]
    assert [words for words in map(words_numbered_wrongly, shown) if words] == []


@needs_viewer
@pytest.mark.parametrize("name", stage_rows(*NUMBERED_STAGES))
def test_several_values_of_one_row_of_a_layer_are_numbered_from_one(name, request, view_of):
    view = view_of(request.getfixturevalue(name))
    shown = [
        rows for graph in builders_graphs(view) for rows in graph.groupNodeAttributes.values()
    ]
    assert [words for words in map(words_numbered_wrongly, shown) if words] == []


@pytest.mark.parametrize(
    "name",
    [
        *stage_rows("cons", "port", "ret_choice", "cons_methodized_without_calibration"),
        pytest.param("sa_savings", id="sa_savings, whose decision builder holds sub-builders"),
    ],
)
def test_card_sections_answers_the_sections_that_the_card_prints(name, request):
    stage = request.getfixturevalue(name)
    records = [stage.math]
    for word in ("bwd", "fwd"):
        graph = getattr(stage.builder, word)
        for builder in graph.list():
            records.append(graph[builder].math)
            pieces = graph[builder].primitives
            records.extend(pieces[key].math for key in pieces.list())
    for record in records:
        sections = card_sections(record)
        assert [(s.heading, s.rows) for s in sections] == printed_sections(str(record))
        assert all(s.heading.startswith(WORDS[s.label]) for s in sections)


# The methods of a bound version


@needs_viewer
@pytest.mark.parametrize("name", stage_rows("cons", "port", "ret_choice"))
def test_no_node_of_a_symbolic_version_shows_a_method_a_grid_or_a_handler(name, request, view_of):
    view = view_of(request.getfixturevalue(name))
    assert all(
        not {"method", "handler", "grid"} & set(attributes(n))
        for graph in view.graphs
        for n in graph.nodes
    )


@needs_viewer
def test_a_method_bound_within_a_primitive_stands_in_the_rows_of_its_node(
    cons_methodized_without_calibration, view_of
):
    nodes = {
        n.id: n
        for n in graph_named(view_of(cons_methodized_without_calibration), "backward").nodes
    }
    evaluation = attributes(nodes["cntn_to_dcsn:Evaluation"])
    assert evaluation["method"] == "!Linear"
    assert evaluation["grid"] == "!Cartesian(m_d=(m_min, m_max, n_m))"
    assert evaluation["handler"] == "cons-port:_make_interp"
    assert values_of(evaluation, "setting") == [
        str(cons_methodized_without_calibration.settings[name])
        for name in ("m_min", "m_max", "n_m")
    ]


@needs_viewer
def test_a_method_bound_at_a_builder_stands_on_its_layer_and_not_on_its_evaluation(
    cons_methodized_without_calibration, view_of
):
    backward = graph_named(view_of(cons_methodized_without_calibration), "backward")
    nodes = {n.id: n for n in backward.nodes}
    policy = backward.groupNodeAttributes["policy"]
    assert (policy["method"], policy["handler"], policy["grid"]) == (
        "!egm",
        "cons-port:egm",
        "!Cartesian(a=(a_min, a_max, n_a))",
    )
    assert "method" not in attributes(nodes["policy:Evaluation"])


@needs_viewer
def test_a_handler_bound_with_no_method_word_stands_on_its_layer_alone(
    cons_methodized_without_calibration, view_of
):
    forward = graph_named(
        view_of(cons_methodized_without_calibration), "forward"
    ).groupNodeAttributes
    assert forward["dcsn_to_cntn"]["handler"] == "cons-port:transition_fwd"
    assert "method" not in forward["dcsn_to_cntn"]


# The rows `where` of a builder's layer


@needs_viewer
@pytest.mark.parametrize(("name", "direction"), direction_rows("ret_choice", "house_choice"))
def test_a_builders_layer_shows_the_where_rows_of_the_builders_card(
    name, direction, request, view_of
):
    stage = request.getfixturevalue(name)
    layers = graph_named(view_of(stage), direction).groupNodeAttributes
    word = "bwd" if direction == "backward" else "fwd"
    expected = {
        namespace: [
            one_line(row)
            for heading, rows in printed_sections(
                str(getattr(stage.builder, word)[namespace].math)
            )
            if heading == "Where"
            for row in rows
        ]
        for namespace in layers
    }
    # the card of a builder prints a `Where` section
    assert any(expected.values())
    for namespace, shown in layers.items():
        assert values_of(shown, "where") == expected[namespace], namespace


@needs_viewer
@pytest.mark.parametrize(("name", "direction"), direction_rows("ret_choice", "house_choice"))
def test_every_where_row_of_a_primitives_card_stands_on_the_layer_of_its_builder(
    name, direction, request, view_of
):
    stage = request.getfixturevalue(name)
    layers = graph_named(view_of(stage), direction).groupNodeAttributes
    boxes = operator_boxes(stage, direction)
    cards = {box.name: str(piece_handle(stage, direction, box).math) for box in boxes}
    # the cards of the primitives print a `Where` section
    assert any(
        heading == "Where" for card in cards.values() for heading, _ in printed_sections(card)
    )
    for box in boxes:
        card = cards[box.name]
        layer_where_rows = {
            with_single_spaces(row) for row in values_of(layers[box_identity(box).block], "where")
        }
        for heading, rows in printed_sections(card):
            if heading == "Where":
                assert {with_single_spaces(one_line(row)) for row in rows} <= layer_where_rows, (
                    box.name
                )


@needs_viewer
def test_the_continuation_coordinates_of_a_branch_stand_once_under_the_row_of_its_law(
    house_choice_methodized, view_of
):
    layers = graph_named(view_of(house_choice_methodized), "backward").groupNodeAttributes
    assert values_of(layers["cntn_to_dcsn"], "where") == [
        "𝑔_keep≻    : (m_f : ℝ₊₊, m_h : ℝ₊₊) → ℝ₊₊ × ℝ₊₊, 𝑔_keep≻(m_f, m_h) = 𝑔≻(m_f, m_h, keep)",
        "(w_kp, h_kp) = 𝑔_keep≻(m_f, m_h)",
        "𝑔_adjust≻  : (m_f : ℝ₊₊, m_h : ℝ₊₊) → ℝ₊₊, 𝑔_adjust≻(m_f, m_h) = 𝑔≻(m_f, m_h, adjust)",
    ]


# The parameters, the settings and the feasible sets of a builder's layer


@needs_viewer
def test_a_builders_layer_lists_the_parameter_that_its_primitives_read(cons, view_of):
    layers = graph_named(view_of(cons), "backward").groupNodeAttributes
    # the decision builder and the policy builder read ρ through 𝑢 and 𝑑𝑢
    assert layers["cntn_to_dcsn"]["parameter"] == str(cons.par["ρ"]) == "ρ : [1, inf), unbound"
    assert layers["policy"]["parameter"] == str(cons.par["ρ"])
    # the rule of the arrival builder is the identity V[<] = V
    assert not values_of(layers["dcsn_to_arvl"], "parameter")


@needs_viewer
def test_a_layer_lists_the_parameters_of_a_law_of_motion_and_a_distribution_in_the_files_order(
    house_choice, view_of
):
    layers = graph_named(view_of(house_choice), "backward").groupNodeAttributes
    assert values_of(layers["dcsn_to_arvl"], "parameter") == [
        "r : ℝ₊, unbound",
        "W : ℝ₊₊, unbound",
        "η_lo : ℝ₊₊, unbound",
        "η_hi : ℝ₊₊, unbound",
    ]


@needs_viewer
def test_no_layer_of_a_symbolic_version_lists_a_setting(cons, view_of):
    layers = graph_named(view_of(cons), "backward").groupNodeAttributes
    assert not [namespace for namespace, shown in layers.items() if values_of(shown, "setting")]


@needs_viewer
def test_the_layer_of_a_calibrated_version_lists_the_value_of_its_parameter(
    cons_specified, view_of
):
    layers = graph_named(view_of(cons_specified), "backward").groupNodeAttributes
    assert layers["cntn_to_dcsn"]["parameter"] == str(cons_specified.par["ρ"])
    assert layers["cntn_to_dcsn"]["parameter"] == "ρ = 6.0 : [1, inf)"


@needs_viewer
def test_every_builders_layer_of_a_specified_version_lists_every_setting_it_binds(
    cons_specified, view_of
):
    view = view_of(cons_specified)
    settings = [str(cons_specified.settings[name]) for name in cons_specified.settings]
    # a setting that no method names
    assert "n_k = 800" in settings
    # the layer `arvl_to_dcsn`, whose builder has a method bound at it, lists
    # no setting of its own
    forward = graph_named(view, "forward")
    assert forward.groupNodeAttributes["arvl_to_dcsn"]["method"] == "!deterministic"
    for graph in builders_graphs(view):
        for namespace, shown in graph.groupNodeAttributes.items():
            assert values_of(shown, "setting") == settings, namespace


@needs_viewer
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        pytest.param("cons", ["Γ(x : ℝ₊₊) := (0, x]"], id="cons, one control"),
        pytest.param(
            "adjuster_saving",
            ["Γ_c(x : ℝ₊₊) := (0, x]", "Γ_h(x : ℝ₊) := (0, x/(1 + τ)]"],
            id="adjuster_saving, two controls",
        ),
        pytest.param("house_choice", [], id="house_choice, a choice over a finite set"),
    ],
)
def test_the_policy_layer_lists_the_definition_of_each_feasible_set_that_its_policy_names(
    name, expected, request, view_of
):
    backward = graph_named(view_of(request.getfixturevalue(name)), "backward")
    assert values_of(backward.groupNodeAttributes["policy"], "feasible set") == expected


@needs_viewer
def test_the_feasible_set_of_cons_is_listed_as_its_stage_file_writes_it(cons, view_of):
    layers = graph_named(view_of(cons), "backward").groupNodeAttributes
    source = corpus_text("cons")
    assert layers["policy"]["feasible set"] in source.splitlines()


@needs_viewer
def test_only_the_layer_of_the_policy_builder_lists_a_feasible_set(cons, view_of):
    layers = graph_named(view_of(cons), "backward").groupNodeAttributes
    assert [namespace for namespace, shown in layers.items() if "feasible set" in shown] == [
        "policy"
    ]
