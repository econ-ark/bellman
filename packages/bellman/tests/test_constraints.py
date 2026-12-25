"""Constraints on the cards and in the syntax: the complementary-slackness
clause on the candidate line and on the first-order condition, the declared
multiplier, the Kuhn–Tucker condition of a clause, the law of motion under
`Where`, the grid line, the refusals of a malformed clause, and feasibility
correspondences."""

import functools
import json
import re

import pytest
from application_files import COPIED_FILES_FOLDER, ROOT
from printed_text import card_section_lines, flat, operations_entries
from stage_builders import stage_from_text
from stage_texts import (
    ARGMAX_DOC_LINE,
    BUDGET_SET_LINE,
    BUFFER_STOCK_READING_THE_SECOND_VARIABLE,
    BUFFER_STOCK_WRITING_THE_SECOND_VARIABLE,
    BUNDLES,
    CHANGES_TO_READ_THE_SECOND_VARIABLE,
    JOINT_CHOICE,
    buffer_stock_text,
    changed,
)

from bellman.refusal_examples import INVERSE_EULER
from bellman.refusals import ConstructionError
from bellman.stage.binding_verbs import methodize
from bellman.stage.boxes import kind_of
from bellman.stage.stage_answers import obligations, variables
from bellman.stage.term_operations import kuhn_tucker
from bellman.syntax import terms
from bellman.syntax.decode import from_json
from bellman.syntax.lower import item_addresses, parse_with_spans, to_json
from bellman.syntax.source import to_source
from bellman.typing import typed_expressions

# the relation that the identification's `signature()` answers, without its
# white space: the saving over Xa, each value that the candidate admits
# there, and the grid line read at that value; one quantifier or two, the
# parentheses of its statement written or not
RELATION_OVER_THE_ADMITTED_PAIRS = re.compile(r"∀a∈Xa,(∀)?x∈𝑐≻\(a\):\(?f\(a\+x\)=x\)?")


# a methods file that binds a representation of the policy, `!Linear`, at the
# Evaluation, the last operator of the policy builder of `cons_kt`
LINEAR_EVALUATION = {
    "text": "@methods: cons_kt\npolicy.evaluate.method : !Linear\n",
    "origin": "cons_kt.methods.bl",
}


# the terms of the slack and of the Kuhn–Tucker condition: the bounded
# expression x, the bound b, and the left and the right side of a line
X, BOUND, LEFT, RIGHT = (terms.Sym(terms.Constant(name)) for name in ("x", "b", "l", "r"))


ZERO = terms.Number(0)


# the declaration of the multiplier in `cons_obs.bl` and the clause of the
# first-order condition of `cons_kt`, as each file writes it
DECLARED_MULTIPLIER = "μ[>]   : ℝ₊ ⟂ a >= 0"


FIRST_ORDER_CLAUSE = "⟂ m_d - c >= 0"


def malformed_multiplier(written, rule, name):
    """A row of `MALFORMED_MULTIPLIERS_AND_CLAUSES` that writes the declared
    multiplier of `cons_obs.bl` as `written`."""
    return pytest.param("cons_obs_file_text", DECLARED_MULTIPLIER, written, rule, id=name)


def malformed_clause(written, name):
    """A row of `MALFORMED_MULTIPLIERS_AND_CLAUSES` that writes the clause of
    the first-order condition of `cons_kt` as `written`."""
    return pytest.param("cons_kt_text", FIRST_ORDER_CLAUSE, written, "readable-form", id=name)


# the malformed declarations of a multiplier and the malformed clauses: each
# row gives the fixture of the stage text, the text as written, the text as
# changed, and the rule under which the package refuses it. A clause of the
# first-order condition with its one bound written with the number first is
# refused under `readable-form`, since its Kuhn–Tucker condition would take
# the reversed sign.
MALFORMED_MULTIPLIERS_AND_CLAUSES = [
    malformed_multiplier("μ[>]   : ℝ₊", "syntax", "multiplier-without-its-clause"),
    malformed_multiplier(
        "μ[>]   : ℝ₊ ⟂ 0 <= a <= 1", "multiplier-declaration", "multiplier-with-two-bounds"
    ),
    malformed_multiplier(
        "μ[<]   : ℝ₊ ⟂ a >= 0", "multiplier-declaration", "multiplier-at-the-arrival-perch"
    ),
    malformed_multiplier(
        "μ      : ℝ₊ ⟂ a >= 0", "multiplier-declaration", "multiplier-without-a-mark"
    ),
    malformed_multiplier(
        "μ[>]   : ℝ₊ ⟂ c >= 0", "multiplier-declaration", "multiplier-bounding-the-control"
    ),
    malformed_multiplier(
        "μ[>]   : ℝ₊ ⟂ m_d >= 0", "multiplier-declaration", "multiplier-bounding-a-decision-state"
    ),
    malformed_multiplier(
        "μ[>]   : ℝ₊ ⟂ a >= 0\n    μ[>]   : ℝ₊ ⟂ a >= 0",
        "multiplier-declaration",
        "multiplier-declared-twice",
    ),
    malformed_multiplier(
        "μ[>]   : ℝ₊ ⟂ 0 <= a", "readable-form", "multiplier-bound-with-the-number-first"
    ),
    pytest.param(
        "cons_obs_file_text",
        "inf) @ !vlu) : !cntn ->",
        "inf) @ !vlu, μ[>] : ℝ₊) : !cntn ->",
        "multiplier-declaration",
        id="multiplier-listed-on-the-header",
    ),
    malformed_clause("⟂ 1 >= a >= 0", "descending-chain"),
    malformed_clause("⟂ 0 < a <= 1", "strict-chain"),
    malformed_clause("⟂ 0 <= a >= 1", "mixed-chain"),
    malformed_clause("⟂ 0 <= a", "one-bound-with-the-number-first"),
]


# the word of each direction in the ids of the rows of `WHERE_CARDS`
DIRECTION_WORDS = {"bwd": "backward", "fwd": "forward"}


def where_row(name, direction, default=False):
    """A row of `WHERE_CARDS`, marked `complete_set` unless it is a row of
    the default set."""
    marks = () if default else pytest.mark.complete_set
    return pytest.param(name, direction, id=f"{name}-{DIRECTION_WORDS[direction]}", marks=marks)


# the builders of one direction of a stage whose cards have a section `Where`
# that names the law of motion or its sections at the branch labels, by the
# fixture of the stage and the direction. The rows of `tenure` are in the
# default set: three of its builder cards have a section `Where`, while no
# card of the consumption stage `cons` has one.
WHERE_CARDS = [
    where_row("tenure", "bwd", default=True),
    where_row("tenure", "fwd", default=True),
    where_row("retiree_death", "bwd"),
    where_row("keeper_saving", "bwd"),
    where_row("adjuster_saving", "bwd"),
    where_row("adjuster_cons_with_egm_lines", "bwd"),
    where_row("adjuster_cons_with_clause_on_candidate_line", "bwd"),
    where_row("ret_choice", "bwd"),
    where_row("ret_choice", "fwd"),
    where_row("house_choice", "bwd"),
    where_row("house_choice", "fwd"),
    where_row("young_choice", "bwd"),
    where_row("young_choice", "fwd"),
    where_row("old_choice", "bwd"),
    where_row("old_choice", "fwd"),
    where_row("worker_ageing", "bwd"),
    where_row("worker_ageing", "fwd"),
    where_row("entrepreneur_death", "bwd"),
    where_row("entrepreneur_ageing", "bwd"),
    where_row("entrepreneur_ageing", "fwd"),
    where_row("fecundity", "bwd"),
    where_row("fecundity", "fwd"),
]


# the feasible set of a joint choice that is the product `[0, z] × ℝ₊`
PRODUCT_LINE = "Γ(z : ℝ₊) := [0, z] × ℝ₊"


# the annotation that an author writes on the line of a feasible set
ANNOTATION = ' :: [id=feasible, "the authored set"]'


# the stage of a joint choice of the coordinates of `u` whose feasible set is
# the product, which the binder of the maximization statement names at the
# decision state
JOINT_CHOICE_ON_A_PRODUCT = (
    JOINT_CHOICE.replace("@stage: joint_choice", "@stage: joint_choice\n" + PRODUCT_LINE)
    .replace("x : ℝ", "x : ℝ₊")
    .replace("x_d : ℝ", "x_d : ℝ₊")
    .replace("u : ℝ × ℝ", "u : ℝ₊ × ℝ₊")
    .replace("argmax_{u}", "argmax_{u : Γ(x_d)}")
)


# the same stage with three coordinates of `u` and the budget set
# `BUDGET_SET_LINE`
JOINT_CHOICE_ON_A_BUDGET_SET = JOINT_CHOICE_ON_A_PRODUCT.replace(
    PRODUCT_LINE, BUDGET_SET_LINE
).replace("u : ℝ₊ × ℝ₊", "u : ℝ₊ × ℝ₊ × ℝ₊")


def annotated(text):
    """`text` with `ANNOTATION` on the line of its feasible set."""
    return text.replace("\n[id=arvl", ANNOTATION + "\n[id=arvl", 1)


def text_with_the_feasible_set_unused(text):
    """`text` with the bare binder `argmax_{u}`, so that no line names the
    feasible set."""
    return text.replace("argmax_{u : Γ(x_d)}", "argmax_{u}")


def stage_after_integer_declarations(body):
    """The stage of a product with its feasible set unused and written as
    `body`, after the declarations of the integers `J` and `κ`."""
    feasible = "J : ℕ\nκ : ℤ\nΓ(z : ℝ₊) := " + body
    return text_with_the_feasible_set_unused(
        JOINT_CHOICE_ON_A_PRODUCT.replace(PRODUCT_LINE, feasible)
    )


FEASIBLE_SETS = {
    "product": JOINT_CHOICE_ON_A_PRODUCT,
    "comprehension": JOINT_CHOICE_ON_A_BUDGET_SET,
    "comprehension-with-an-inequality": JOINT_CHOICE_ON_A_BUDGET_SET.replace(
        "= z}", "= z, q[3] <= z}"
    ),
    "comprehension-at-a-state-named-q": JOINT_CHOICE_ON_A_BUDGET_SET.replace("x_d", "q"),
    "annotated-product": annotated(JOINT_CHOICE_ON_A_PRODUCT),
    "annotated-comprehension": annotated(JOINT_CHOICE_ON_A_BUDGET_SET),
    "integer-range": stage_after_integer_declarations("{0, …, J} × ℝ₊"),
    "list-of-integers": stage_after_integer_declarations("{0, κ} ⊂ ℤ × ℝ₊"),
    "unused-product": text_with_the_feasible_set_unused(JOINT_CHOICE_ON_A_PRODUCT),
    "comprehension-on-a-bounded-base": text_with_the_feasible_set_unused(
        JOINT_CHOICE_ON_A_BUDGET_SET.replace("q : ℝ₊ × ℝ₊ × ℝ₊", "q : [0, z] × ℝ₊ × ℝ₊")
    ),
    "interval-and-labels": text_with_the_feasible_set_unused(
        JOINT_CHOICE_ON_A_PRODUCT.replace("[0, z] × ℝ₊", "(0, z) × {low, high}")
    ),
}


# the stages whose maximization statement names the feasible set
NAMED_FEASIBLE_SETS = [
    "product",
    "comprehension",
    "comprehension-with-an-inequality",
    "comprehension-at-a-state-named-q",
]


# declarations whose body decides what they define: a tuple or a formula after
# `:=` defines a function, an interval or a comprehension a correspondence
DECLARATIONS = [
    pytest.param("f(z : ℝ) := (z, z + 1)", terms.FuncDef, id="tuple"),
    pytest.param("Γ(z : ℝ) := (0, z]", terms.CorrDef, id="interval-open-below"),
    pytest.param("Γ(z : ℝ) := [0, z)", terms.CorrDef, id="interval-open-above"),
    pytest.param("Γ(z : ℝ) := [0, z]", terms.CorrDef, id="closed-interval"),
    pytest.param("Γ(z : ℝ) := {q : ℝ | q < z}", terms.CorrDef, id="comprehension"),
    pytest.param("f(z : ℝ) := z + 1", terms.FuncDef, id="formula"),
]


def operations_of(card):
    """The section `Operations` of a printed card, as one text."""
    return "\n".join(card_section_lines(card, "Operations"))


def cards_with_a_where_section(stage, direction):
    """Pairs `(builder, card)` for each builder of `stage` in `direction`
    (`bwd` or `fwd`) whose card has a Where section."""
    graph = getattr(stage.builder, direction)
    cards = [(graph[name], str(graph[name])) for name in graph.list()]
    return [(builder, card) for builder, card in cards if card_section_lines(card, "Where")]


def first_statement(text):
    """The statement that the first line of a stage text after its header
    parses to."""
    parsed = parse_with_spans(text).term
    return next(item.core for item in parsed.items if isinstance(item, terms.Statement))


def domain_of(body):
    """The product that the body of a feasible set ranges over: the body
    itself where it is a product, the base of a comprehension otherwise."""
    return body if isinstance(body, terms.Product) else body.base


@pytest.fixture(scope="module")
def inverse_euler_example():
    """The example stage of the package whose candidate line, with its
    clause, inverts the Euler equation on the saving `a ∈ ℝ₊`."""
    return stage_from_text(INVERSE_EULER, "t.bl")


@pytest.fixture(scope="module")
def cons_kt_with_a_linear_evaluation(cons_kt):
    """`cons_kt` methodized with `LINEAR_EVALUATION`, which binds
    the representation `!Linear` at the Evaluation of the policy builder."""
    return methodize(cons_kt, LINEAR_EVALUATION)


@pytest.fixture(scope="module")
def two_bound_clause_text(cons_kt_text):
    """`cons_kt` with the clause of its first-order condition written with
    two bounds, `⟂ 0 <= m_d - c <= 1`."""
    return changed(cons_kt_text, (FIRST_ORDER_CLAUSE, "⟂ 0 <= m_d - c <= 1"))


@pytest.fixture(scope="module")
def constraint_texts(cons_obs_file_text, two_bound_clause_text):
    """The texts of a declared multiplier, a two-bound clause and two annotated
    feasible sets, by the row ids of the test of their JSON encoding."""
    return {
        "declared-multiplier": cons_obs_file_text,
        "two-bound-clause": two_bound_clause_text,
        "annotated-product": FEASIBLE_SETS["annotated-product"],
        "annotated-comprehension": FEASIBLE_SETS["annotated-comprehension"],
    }


@pytest.fixture(scope="module")
def worker_saving_with_its_methods(worker_saving):
    """The pension worker's saving stage methodized with its methods file,
    whose first-order conditions carry the clauses of both controls."""
    return methodize(
        worker_saving,
        ROOT / "applications/pension-retirement/declaration/stages/worker_saving/methods.bl",
    )


@pytest.fixture(scope="module")
def buffer_stock_with_the_feasible_set_reading_theta():
    """The buffer-stock stage whose feasible set `Γ_c` also reads `Θ[>]`, an
    auxiliary variable, written `Θ`, listed in the policy header."""
    return stage_from_text(BUFFER_STOCK_READING_THE_SECOND_VARIABLE, "buffer_stock.bl")


@pytest.fixture(scope="module")
def buffer_stock_with_the_backward_blocks_also_writing_theta():
    """The buffer-stock stage whose feasible set reads `Θ[>]` and whose two
    backward blocks also write `Θ` as they write the value."""
    return stage_from_text(
        changed(BUFFER_STOCK_WRITING_THE_SECOND_VARIABLE, *CHANGES_TO_READ_THE_SECOND_VARIABLE),
        "buffer_stock.bl",
    )


@pytest.fixture(scope="module")
def buffer_stock_with_theta_listed_and_unread():
    """The buffer-stock stage whose policy block lists `Θ[>]` in its header,
    and whose feasible set and other lines do not read it."""
    _, listed = CHANGES_TO_READ_THE_SECOND_VARIABLE
    return stage_from_text(changed(buffer_stock_text(), listed), "buffer_stock.bl")


@pytest.fixture(scope="module")
def cons_without_the_maximization_statement(cons_with_egm_lines_text):
    """`cons.bl` with the lines of the endogenous grid method and without its
    maximization statement, so no line names a feasibility correspondence."""
    return stage_from_text(
        changed(cons_with_egm_lines_text, (ARGMAX_DOC_LINE, "")), "cons_law_image.bl"
    )


@pytest.fixture(scope="module")
def accumulation_stage_of_mckenzie_1976():
    """The accumulation stage of the model of McKenzie (1976), whose feasible
    set holds the terminal stocks at which its undefined utility exceeds −∞."""
    path = f"{COPIED_FILES_FOLDER}/mckenzie-1976/accumulation.bl"
    return stage_from_text((ROOT / path).read_text(encoding="utf-8"), path)


@pytest.fixture(scope="module")
def bundles_stage():
    """The stage `BUNDLES`, whose maximization statement binds the bound
    variable `cp` over the correspondence `Γ(k_d)`."""
    return stage_from_text(BUNDLES, "bundles.bl")


@pytest.fixture(scope="module")
def feasible_set_stage():
    """`feasible_set_stage(name)`: the stage of the text
    `FEASIBLE_SETS[name]`, elaborated once for the module."""
    return functools.cache(lambda name: stage_from_text(FEASIBLE_SETS[name], f"{name}.bl"))


@pytest.fixture(scope="module")
def feasible_set_encoding():
    """`feasible_set_encoding(name)`: the encoding of the stage of the text
    `FEASIBLE_SETS[name]` cut before its block `dcsn_to_cntn`."""
    # the cut text is small: it holds the feasible set and the forward block
    # `arvl_to_dcsn`

    def encoding(name):
        text = FEASIBLE_SETS[name]
        return stage_from_text(text[: text.index("[id=dcsn_to_cntn")], f"{name}.bl").encoding()

    return functools.cache(encoding)


@pytest.mark.parametrize(
    "name, key, correspondence",
    [
        pytest.param(
            "cons_with_egm_lines",
            "InvEuler:Aggregation",
            "𝑐≻ : (a : Xa) ⇉ ℝ₊₊",
            id="cons-candidate",
        ),
        pytest.param(
            "cons_with_egm_lines",
            "endoggrid:Aggregation",
            "𝑚_d≻ : (a : Xa) ⇉ Xm",
            id="cons-cash-on-hand",
        ),
        pytest.param(
            "inverse_euler_example",
            "InvEuler:Aggregation",
            "𝑐≻ : (a : ℝ₊) ⇉ ℝ₊₊",
            id="example-candidate",
        ),
        pytest.param(
            "inverse_euler_example",
            "grid:Aggregation",
            "𝑚≻ : (a : ℝ₊) ⇉ ℝ₊",
            id="example-cash-on-hand",
        ),
    ],
)
def test_with_its_clause_a_candidate_and_its_cash_on_hand_are_typed_as_correspondences(
    request, name, key, correspondence
):
    policy = request.getfixturevalue(name).builder.policy
    operation = policy[key]
    assert flat("out " + correspondence) in flat(str(operation))
    assert flat("out " + correspondence) in flat(str(operation.signature()))
    signatures = flat(
        "".join(str(policy[str(other)].signature()) for other in policy.primitives.list())
    )
    assert flat(correspondence.replace("⇉", "→")) not in signatures


def test_the_identification_relates_the_policy_and_the_candidate_over_the_admitted_pairs(
    cons_with_egm_lines,
):
    relation = flat(str(cons_with_egm_lines.builder.policy["cons_choice:Pullback"].signature()))
    assert RELATION_OVER_THE_ADMITTED_PAIRS.search(relation), relation
    assert "f(𝑚_d≻(a))" not in relation


def test_a_clause_on_an_inequality_keeps_the_sign_that_the_candidate_line_writes(
    cons_with_egm_lines,
):
    card = str(cons_with_egm_lines.builder.policy)
    assert "     rule: 𝑐≻(a) ≤ 𝑑𝑢𝑖𝑛𝑣(D_{a}𝑉≻(a)) ⟂ a ≥ 0\n" in card


def test_a_first_order_condition_with_its_clause_forms_one_aggregation_read_at_the_decision_state(
    cons_kt,
):
    policy = cons_kt.builder.policy
    assert [str(key) for key in policy.primitives.list()] == [
        "Pullback",
        "euler:Aggregation",
        "Evaluation",
    ]
    printed = "\n".join(card_section_lines(str(policy), "Operations"))
    assert flat("𝑑𝑢(𝑐∼(m_d))") in flat(printed)
    assert flat("⟂ m_d − 𝑐∼(m_d) ≥ 0") in flat(printed)
    clause = next(line for line in printed.splitlines() if "⟂" in line)
    assert clause.rstrip().endswith("on Xm") and card_section_lines(str(policy), "Where") == []


def test_the_stage_cons_kt_records_its_arithmetic_aggregation_marginal_and_input_conditions(
    cons_kt,
):
    held = [item.condition for item in obligations(cons_kt)]
    # the count of the conditions of the ranges is the claim of the next test
    assert sorted(name for name in held if name != "range-compatibility") == sorted(
        [
            "arithmetic-definedness",
            "aggregation-admissibility",
            "marginal-reading",
            "aggregation-admissibility",
            "continuation-input",
        ]
    )


@pytest.mark.xfail(
    strict=True,
    reason="The test expects the membership of the arrival value in ℝ to be recorded once, "
    "at the Aggregation of `dcsn_to_arvl`, since the arrival value depends on `m` alone. "
    "Today the package records it a second time under `range-compatibility` at the line "
    "`dcsn_to_arvl.value`, written on both arrival states as `V≺(m, l) ∈ ℝ`.",
)
def test_the_stage_cons_kt_records_two_conditions_of_range_compatibility(cons_kt):
    held = [item.condition for item in obligations(cons_kt)]
    assert held.count("range-compatibility") == 2


def test_a_representation_bound_at_the_evaluation_changes_no_rule_of_the_policy_builder(
    cons_kt, cons_kt_with_a_linear_evaluation
):
    methodized = cons_kt_with_a_linear_evaluation
    # the representation is bound at the Evaluation
    assert [box for box, method in methodized.methods.items() if method.word == "!Linear"] == [
        "policy.evaluate"
    ]
    printed = "\n".join(card_section_lines(str(cons_kt.builder.policy), "Operations"))
    assert "\n".join(card_section_lines(str(methodized.builder.policy), "Operations")) == printed


def test_a_representation_bound_at_the_evaluation_adds_the_condition_evaluation_domain(
    cons_kt, cons_kt_with_a_linear_evaluation
):
    held = [item.condition for item in obligations(cons_kt_with_a_linear_evaluation)]
    # the place of the added condition in the list is not compared, since the
    # conditions on the variables that the stage takes in at its continuation
    # perch are listed after the conditions of a representation
    assert [name for name in held if name != "evaluation-domain"] == [
        item.condition for item in obligations(cons_kt)
    ]
    assert held.count("evaluation-domain") == 1


def test_with_a_multiplier_the_candidate_and_cash_on_hand_are_functions_on_admitted_pairs(
    cons_obs,
):
    aggregation = str(cons_obs.builder.policy.primitives["endoggrid:Aggregation"])
    assert "𝑉≻" in aggregation
    assert aggregation.count("{a, μ ∈ Xa × ℝ₊ | a ≥ 0 ∧ μ · a = 0} → ") == 2


def test_with_a_multiplier_the_identification_quantifies_once_over_the_admitted_pairs(cons_obs):
    relation = typed_expressions.format_expression(
        cons_obs.builder.policy.primitives["cons_choice:Pullback"].math.expression, width=None
    )
    assert "∀ (a, μ) ∈ {a, μ ∈ Xa × ℝ₊ | a ≥ 0 ∧ μ · a = 0}, x ∈ " in relation
    assert "∈ Xa × ℝ₊:" not in relation and "μ ∈ ℝ₊:" not in relation


def test_a_declared_multiplier_has_a_definition_that_prints_its_line(cons_obs):
    assert [str(i) for i in cons_obs.definitions.list()["multiplier"]] == ["cons_obs:multiplier:μ"]
    assert "μ[>]   : ℝ₊ ⟂ a >= 0" in str(cons_obs.definitions["cons_obs:multiplier:μ"].math)


def test_a_declared_multiplier_is_no_wire_of_the_policy_builder(cons_obs):
    # the stage declares the multiplier, a variable of its continuation perch
    assert variables(cons_obs)["cons_obs:cntn:μ"].role == "multiplier"
    policy = cons_obs.builder.policy
    wires = [str(w.identity) for w in policy.signature().inputs + policy.signature().outputs]
    assert "cons_obs:cntn:μ" not in wires


def test_a_two_bound_clause_parses_to_a_chain_and_prints_as_written(two_bound_clause_text):
    core = dict(item_addresses(parse_with_spans(two_bound_clause_text, "t.bl").term))[
        "policy.euler"
    ].core
    assert isinstance(core.bound, terms.Between)
    assert to_source(core) == "𝑑𝑢(c) = D_{a}V[>] ⟂ 0 <= m_d - c <= 1"
    assert typed_expressions.format_expression(core.bound) == "0 ≤ m_d − c ≤ 1"


@pytest.mark.parametrize(
    "name",
    ["declared-multiplier", "two-bound-clause", "annotated-product", "annotated-comprehension"],
)
def test_a_constraint_read_back_from_the_json_encoding_of_its_syntax_is_the_term_written(
    constraint_texts, name
):
    parsed = parse_with_spans(constraint_texts[name], "t.bl").term
    assert from_json(json.loads(json.dumps(to_json(parsed)))) == parsed


@pytest.mark.parametrize(
    "core, bound, system",
    [
        pytest.param(
            terms.Equation(LEFT, RIGHT),
            terms.Rel(X, terms.Ge(), ZERO),
            "l − r ≥ 0 ∧ x ≥ 0 ∧ (l − r) · x = 0",
            id="equation-lower-bound",
        ),
        pytest.param(
            terms.Equation(LEFT, RIGHT),
            terms.Rel(X, terms.Le(), BOUND),
            "l − r ≤ 0 ∧ b − x ≥ 0 ∧ (l − r) · (b − x) = 0",
            id="equation-upper-bound",
        ),
        pytest.param(
            terms.Equation(LEFT, RIGHT),
            terms.Between(ZERO, terms.Le(), X, terms.Le(), BOUND),
            "x ≥ 0 ∧ b − x ≥ 0 ∧ (l − r) · x ≤ 0 ∧ (l − r) · (b − x) ≥ 0",
            id="equation-two-bounds",
        ),
        pytest.param(
            terms.Inequality(LEFT, terms.Le(), RIGHT),
            terms.Rel(X, terms.Ge(), ZERO),
            "l − r ≤ 0 ∧ x ≥ 0 ∧ (l − r) · x = 0",
            id="inequality-lower-bound",
        ),
    ],
)
def test_kuhn_tucker_pairs_the_residual_with_the_slack_of_each_kind_of_bound(core, bound, system):
    assert typed_expressions.format_expression(kuhn_tucker(core, bound), width=None) == system


@pytest.mark.parametrize("text, written, malformed, rule", MALFORMED_MULTIPLIERS_AND_CLAUSES)
def test_a_malformed_multiplier_declaration_or_clause_is_refused_under_its_rule(
    request, text, written, malformed, rule
):
    stage_text = request.getfixturevalue(text)
    assert stage_text.count(written) == 1
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(stage_text.replace(written, malformed), "malformed.bl")
    assert refused.value.rule == rule


@pytest.mark.parametrize("name, direction", WHERE_CARDS)
def test_on_a_card_with_a_where_section_only_a_pullback_writes_the_law_of_motion(
    request, name, direction
):
    cards = cards_with_a_where_section(request.getfixturevalue(name), direction)
    # the direction has at least one card with a Where section
    assert cards
    written = []
    for builder, card in cards:
        # the kind of each entry, read from the builder and not from the
        # printed key
        kinds = {
            str(key): kind_of(builder.primitives[str(key)].box)
            for key in builder.primitives.list()
        }
        for entry in operations_entries(card_section_lines(card, "Operations")[1:]):
            if kinds.get(entry["key"]) != "Pullback" and "𝑔≻(" in "\n".join(entry["lines"]):
                written.append((card.splitlines()[0], entry["key"]))
    assert written == []


def test_the_pension_worker_card_writes_the_law_once_under_where(worker_saving_with_its_methods):
    where = "\n".join(
        card_section_lines(str(worker_saving_with_its_methods.builder.policy), "Where")
    )
    assert flat(where) == flat("Where (y_f, y_p) = 𝑔≻(m_f, m_p, w_d, 𝑐∼, 𝑐_p∼)")


def test_the_first_clause_of_the_pension_worker_reads_the_controls_with_no_projection(
    worker_saving_with_its_methods,
):
    card = str(worker_saving_with_its_methods.builder.policy)
    assert flat("⟂ m_f − 𝑐∼ − 𝑐_p∼ ≥ 0") in flat(operations_of(card)) and "[1]" not in card


def test_the_two_conditions_of_the_pension_worker_form_one_aggregation(
    worker_saving_with_its_methods,
):
    policy = worker_saving_with_its_methods.builder.policy
    keys = [str(key) for key in policy.primitives.list()]
    assert [key for key in keys if key.startswith("euler")] == ["euler_financial:Aggregation"]
    assert not any(key.endswith(("Inversion", "Solution")) for key in keys)


def test_the_pension_worker_card_prints_each_clause_once_in_one_conjunction(
    worker_saving_with_its_methods,
):
    operations = operations_of(str(worker_saving_with_its_methods.builder.policy))
    assert operations.count("⟂") == 2 and "∧" in operations


def test_the_two_bound_clause_of_the_pension_worker_reads_the_controls_bare_at_the_point(
    worker_saving_with_its_methods,
):
    operations = operations_of(str(worker_saving_with_its_methods.builder.policy))
    assert flat("⟂ 0 ≤ 𝑐_p∼ ≤ w_d") in flat(operations)
    assert flat("on (m_f, m_p, w_d) ∈ ℝ₊₊ × Xp × ℝ₊₊") in flat(operations)


def test_the_durables_card_names_the_law_outputs_once_and_its_residuals_read_them(
    adjuster_cons_with_clause_on_candidate_line,
):
    card = str(adjuster_cons_with_clause_on_candidate_line.builder.policy)
    assert flat("\n".join(card_section_lines(card, "Where"))) == flat(
        "Where (a_nxt_adj, h_nxt_adj, z_nxt_adj) = 𝑔≻(m, z_d, c, h_choice)"
    )
    operations = flat(operations_of(card))
    assert flat("c ∈ 𝑐≻(a_nxt_adj, h_nxt_adj, z_nxt_adj)") in operations
    assert flat("D_{h_nxt_adj}𝑉≻(a_nxt_adj, h_nxt_adj, z_nxt_adj)") in operations


@pytest.mark.parametrize(
    "name, inputs",
    [
        pytest.param(
            "buffer_stock_with_the_feasible_set_reading_theta",
            "in   𝑉≻ : (a : Xa) → ℝ\nin   𝛩≻ : (a : Xa) → ℝ,  constant\n"
            "in   ℎ_min≻ : (a : Xa) → ℝ₊,  constant",
            id="feasible-set-reads-it",
        ),
        pytest.param(
            "buffer_stock_with_the_backward_blocks_also_writing_theta",
            "in   𝑉≻ : (a : Xa) → ℝ\nin   𝛩≻ : (a : Xa) → ℝ,  constant\n"
            "in   ℎ_min≻ : (a : Xa) → ℝ₊,  constant",
            id="backward-blocks-also-write-it",
        ),
        pytest.param(
            "buffer_stock_with_theta_listed_and_unread",
            "in   𝑉≻ : (a : Xa) → ℝ\nin   ℎ_min≻ : (a : Xa) → ℝ₊,  constant",
            id="no-line-reads-it",
        ),
    ],
)
def test_the_policy_signature_lists_a_header_variable_only_where_the_feasible_set_reads_it(
    request, name, inputs
):
    stage = request.getfixturevalue(name)
    assert flat(str(stage.dcsn.builder.policy.signature())) == flat(
        inputs + "\nout  𝑐∼(m) : 𝒫({c ∈ ((m : Xm) → ℝ₊₊) | c(m) ∈ Γ_c(m)})"
    )


@pytest.mark.parametrize(
    "name, unread",
    [
        pytest.param(
            "buffer_stock_with_the_feasible_set_reading_theta", [], id="feasible-set-reads-it"
        ),
        pytest.param(
            "buffer_stock_with_the_backward_blocks_also_writing_theta",
            [],
            id="backward-blocks-also-write-it",
        ),
        pytest.param(
            "buffer_stock_with_theta_listed_and_unread",
            [("unread-input", "policy", ("buffer_stock:cntn:Θ",))],
            id="no-line-reads-it",
        ),
    ],
)
def test_a_header_variable_is_an_unread_input_unless_the_feasible_set_reads_it(
    request, name, unread
):
    diagnostics = request.getfixturevalue(name).diagnostics()["unread_inputs"]
    assert [(item.rule, item.address, item.candidates) for item in diagnostics] == unread


def test_the_evaluation_holds_the_type_rules_and_definition_of_the_identification(
    cons_with_egm_lines,
):
    policy = cons_with_egm_lines.builder.policy
    identification = policy["cons_choice:Pullback"].math.outputs[0]
    evaluation = policy["Evaluation"].math.outputs[0]
    assert identification.mathematical_type == evaluation.mathematical_type
    assert evaluation.rules[: len(identification.rules)] == identification.rules
    assert identification.definition == evaluation.definition


@pytest.mark.parametrize(
    "name, policies",
    [
        pytest.param(
            "cons_with_egm_lines",
            "𝒫({c ∈ (Xm → ℝ₊₊) | c(m_d) ∈ Γ(m_d)})",
            id="named-correspondence",
        ),
        pytest.param(
            "cons_without_the_maximization_statement",
            "𝒫({c ∈ (Xm → ℝ₊₊) | 𝑔(m_d, c(m_d)) ∈ Xa})",
            id="image-of-the-law",
        ),
    ],
)
def test_the_policy_is_feasible_by_the_named_correspondence_or_by_the_image_of_the_law(
    request, name, policies
):
    identification = request.getfixturevalue(name).builder.policy["cons_choice:Pullback"]
    carrier = identification.math.outputs[0].mathematical_type.carrier
    assert typed_expressions.format_expression(carrier, width=None) == policies


def test_a_feasible_set_whose_condition_reads_minus_infinity_bounds_the_policy(
    accumulation_stage_of_mckenzie_1976,
):
    signature = flat(
        "\n".join(
            card_section_lines(
                str(accumulation_stage_of_mckenzie_1976.builder.policy), "Signature"
            )
        )
    )
    assert flat("out 𝑦∼ : (k_d : Xk) → Xk, 𝑦∼(k_d) ∈ Γ(k_d)") in signature
    card = flat(
        str(accumulation_stage_of_mckenzie_1976.definitions["accumulation:correspondence:Γ"].math)
    )
    assert flat("Γ : Xk ⇉ Xk") in card and flat("> −∞}") in card


def test_a_correspondence_denotes_its_interval_at_each_argument(bundles_stage):
    [correspondence] = bundles_stage.definitions["bundles:correspondence:Γ"].math.denoted
    assert str(correspondence.mathematical_type) == "ℝ ⇉ ℝ₊₊"
    assert str(correspondence.expression) == "k ↦ (0, 1]"


@pytest.mark.parametrize(
    "name, body, written, factors",
    [
        pytest.param("product", terms.Product, "[0, z] × ℝ₊", 2, id="product"),
        pytest.param(
            "comprehension",
            terms.Comprehension,
            "{q : ℝ₊ × ℝ₊ × ℝ₊ | q[1] + q[2] = z}",
            3,
            id="comprehension",
        ),
    ],
)
def test_a_feasible_set_written_as_a_product_or_a_comprehension_keeps_its_factors(
    feasible_set_stage, name, body, written, factors
):
    core = (
        feasible_set_stage(name).definitions["joint_choice:correspondence:Γ"].record.equations[0]
    )
    assert isinstance(core, terms.CorrDef)
    assert isinstance(core.body, body)
    assert core.params[0].stem == "z"
    assert to_source(core.body) == written
    assert len(domain_of(core.body).factors) == factors


@pytest.mark.parametrize(
    "name, binder",
    [
        pytest.param("product", "Γ(x_d)", id="product"),
        pytest.param("comprehension", "Γ(x_d)", id="comprehension"),
        pytest.param("comprehension-with-an-inequality", "Γ(x_d)", id="with-an-inequality"),
        pytest.param("comprehension-at-a-state-named-q", "Γ(q)", id="at-a-state-named-q"),
    ],
)
def test_the_maximization_of_a_joint_choice_binds_the_correspondence_at_its_state(
    feasible_set_stage, name, binder
):
    choice = feasible_set_stage(name).definitions["policy.choice"].record.equations[0].rhs
    assert isinstance(choice.subs[0], terms.In)
    assert to_source(choice.subs[0].set) == binder


@pytest.mark.parametrize("name", NAMED_FEASIBLE_SETS)
def test_the_policy_builder_of_a_joint_choice_has_one_output(feasible_set_stage, name):
    assert len(feasible_set_stage(name).builder.policy.signature().outputs) == 1


@pytest.mark.parametrize("name", list(FEASIBLE_SETS))
def test_every_answer_of_a_stage_with_a_feasible_set_is_resolved(feasible_set_stage, name):
    stage = feasible_set_stage(name)
    card = stage.definitions["joint_choice:correspondence:Γ"].math
    answers = {
        "stage": stage.math,
        "policy builder": stage.builder.policy.math,
        "card": card,
        "record": card.denoted[0],
    }
    assert [answer for answer, held in answers.items() if "UNRESOLVED" in str(held)] == []


@pytest.mark.parametrize(
    "name, phrases",
    [
        pytest.param("comprehension", ["q[1] + q[2] = z", "ℝ₊ × ℝ₊ × ℝ₊"], id="comprehension"),
        pytest.param(
            "comprehension-with-an-inequality",
            ["q[1] + q[2] = z", "ℝ₊ × ℝ₊ × ℝ₊", "q[3] ≤ z"],
            id="with-an-inequality",
        ),
        pytest.param(
            "comprehension-at-a-state-named-q",
            ["q[1] + q[2] = z", "ℝ₊ × ℝ₊ × ℝ₊"],
            id="at-a-state-named-q",
        ),
    ],
)
def test_the_card_of_a_feasible_set_prints_its_domain_and_every_condition(
    feasible_set_stage, name, phrases
):
    printed = str(feasible_set_stage(name).definitions["joint_choice:correspondence:Γ"].math)
    assert [phrase for phrase in phrases if phrase not in printed] == []


@pytest.mark.parametrize("name", ["annotated-product", "annotated-comprehension"])
def test_the_encoding_of_a_stage_with_a_feasible_set_validates_against_its_schema(
    feasible_set_encoding, encoding_validator, name
):
    # the test fails where `validate` raises
    encoding_validator.validate(json.loads(json.dumps(feasible_set_encoding(name))))


@pytest.mark.parametrize("name", ["annotated-product", "annotated-comprehension"])
def test_the_encoding_holds_a_feasible_set_as_the_json_term_of_its_syntax(
    feasible_set_encoding, name
):
    core = first_statement(FEASIBLE_SETS[name])
    encoded = next(
        record
        for record in feasible_set_encoding(name)["definitions"]
        if record["kind"] == "correspondence"
    )
    assert encoded["equations"][0]["term"] == to_json(core)


@pytest.mark.parametrize(
    "name, letter",
    [
        pytest.param("integer-range", "J", id="integer-range"),
        pytest.param("list-of-integers", "κ", id="list-of-integers"),
    ],
)
def test_a_factor_over_the_integers_is_held_as_the_first_factor_of_the_product(
    feasible_set_stage, name, letter
):
    answer = feasible_set_stage(name).definitions["joint_choice:correspondence:Γ"].math
    record = answer.denoted[0]
    assert "z" not in str(record.mathematical_type)
    assert "ℤ × ℝ₊" in str(record.mathematical_type)
    factors = record.expression.body.factors
    assert len(factors) == 2 and factors[1] == terms.Named("ℝ₊")
    assert isinstance(factors[0], (terms.IntegerRange, terms.Points))
    assert letter in str(factors[0])


@pytest.mark.parametrize(
    "name, expression",
    [
        pytest.param("unused-product", "[0, z] × ℝ₊", id="product"),
        pytest.param(
            "comprehension-on-a-bounded-base", "[0, z] × ℝ₊ × ℝ₊", id="comprehension-base"
        ),
    ],
)
def test_a_bound_that_reads_the_argument_stands_in_the_expression_and_not_the_type(
    feasible_set_stage, name, expression
):
    record = feasible_set_stage(name).definitions["joint_choice:correspondence:Γ"].math.denoted[0]
    assert "z" not in str(record.mathematical_type)
    assert expression in str(record.expression)


@pytest.mark.parametrize("declaration, kind", DECLARATIONS)
def test_a_declaration_is_read_as_a_function_or_a_correspondence_by_its_body(declaration, kind):
    core = first_statement("@stage: declarations\n" + declaration + "\n")
    assert isinstance(core, kind)


@pytest.mark.parametrize(
    "declaration",
    [
        *(row.values[0] for row in DECLARATIONS),
        PRODUCT_LINE + ANNOTATION,
        BUDGET_SET_LINE + ANNOTATION,
    ],
    ids=[*(row.id for row in DECLARATIONS), "annotated-product", "annotated-comprehension"],
)
def test_the_printed_source_of_a_declaration_parses_to_the_same_term(declaration):
    core = first_statement("@stage: declarations\n" + declaration + "\n")
    assert (
        parse_with_spans("@stage: declarations\n" + to_source(core) + "\n").term.items[1].core
        == core
    )


# the line and the column of each refusal: the line of the feasible set or of
# the declaration, at its first column, and for the comma, at its own column
@pytest.mark.parametrize(
    "text, rule, position",
    [
        pytest.param(
            JOINT_CHOICE_ON_A_BUDGET_SET.replace("q[2] = z", "q[4] = z"),
            "family-selection",
            (2, 1),
            id="selection-beyond-the-coordinates",
        ),
        pytest.param(
            JOINT_CHOICE_ON_A_BUDGET_SET.replace("q[2] = z", "q[2] = missing"),
            "name-in-scope",
            (2, 1),
            id="undeclared-name",
        ),
        pytest.param(
            JOINT_CHOICE_ON_A_BUDGET_SET.replace("q[1] + q[2]", "q[0] + q[2]"),
            "family-selection",
            (2, 1),
            id="selection-before-the-first-coordinate",
        ),
        pytest.param(
            JOINT_CHOICE_ON_A_PRODUCT.replace(
                "@stage: joint_choice", "@stage: joint_choice\nθ : ℝ, = 1"
            ),
            "syntax",
            (2, 6),
            id="comma-after-a-type",
        ),
    ],
)
def test_a_malformed_feasible_set_or_declaration_is_refused_under_its_rule_at_its_position(
    text, rule, position
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, "invalid_set.bl")
    error = refused.value
    assert error.rule == rule
    assert error.file == "invalid_set.bl" and (error.line, error.column) == position
