"""Backward blocks that write a second variable of value type, written `Θ`,
beside the value: the cards and the kernels of their lines, the derivatives
that their lines state and read, and the refusals of their lines; with them,
two tests of stages without `Θ`, the rule on the card of the Aggregation of
`growth.bl` and the refusal of a control written `c = c`."""

import shutil

import pytest
from application_files import CONTROL_BRANCHING_STAGE_FILES, COPIED_FILES_FOLDER, HOUSING, ROOT
from printed_text import card_section_lines, flat
from stage_builders import stage_from_text
from stage_texts import buffer_stock_text, changed, corpus_text, line_of

from bellman.refusals import ConstructionError
from bellman.trellis import derivative_missing, load_recipe, specify_trellis

# the two backward blocks of the buffer-stock stage file
BUFFER_STOCK_DECISION_BLOCK = (
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !aux @ !cnst, c) : !cntn"
    " -> (V : ℝ @ !vlu, h_min : ℝ₊ @ !aux @ !cnst) : !dcsn] {\n"
    "    V = 𝑢(c) + β*V[>]               :: [id=value]\n"
    "    D_{m}V = 𝑑𝑢(c)                  :: [id=marginal]\n"
    "    h_min = h_min[>]                 :: [id=minimum_human_wealth]\n"
    "}"
)


BUFFER_STOCK_ARRIVAL_BLOCK = (
    "[id=dcsn_to_arvl, (V, h_min) : !dcsn -> (V[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !aux @ !cnst)"
    " : !arvl] {\n"
    "    V[<] = E_{ψ,ξ}((Γ*ψ)^(1-ρ) * V)     :: [id=value]\n"
    "    D_{k}V[<] = E_{ψ,ξ}(R * (Γ*ψ)^(-ρ) * D_{m}V)    :: [id=marginal]\n"
    "    h_min[<] = if σ_ψ > 0 then 0 else Γ*h_min/R :: [id=borrowing_bound]\n"
    "}"
)


# the headers of the two backward blocks of the stage with `Θ`: the
# buffer-stock stage whose two backward blocks also list and write `Θ` after
# the value. The remaining input is minimum human wealth, which the stage
# carries from continuation to decision.
VALUE_HEADER_WITH_THETA = (
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, Θ[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !aux @ !cnst, c)"
    " : !cntn -> (V : ℝ @ !vlu, Θ : ℝ @ !vlu, h_min : ℝ₊ @ !aux @ !cnst) : !dcsn] {\n"
)


ARRIVAL_HEADER_WITH_THETA = (
    "[id=dcsn_to_arvl, (V, Θ, h_min) : !dcsn"
    " -> (V[<] : ℝ @ !vlu, Θ[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !aux @ !cnst) : !arvl] {\n"
)


# the line of the arrival block that writes the bound `h_min[<]`
ARRIVAL_LINE_OF_THE_BOUND = "h_min[<] = if σ_ψ > 0 then 0 else Γ*h_min/R"


# the two blocks of the stage with `Θ`, their lines carrying ids
DECISION_BLOCK_WITH_THETA = (
    VALUE_HEADER_WITH_THETA + "    V = 𝑢(c) + β*V[>]               :: [id=value]\n"
    "    Θ = Θ[>]                        :: [id=limit]\n"
    "    h_min = h_min[>]                 :: [id=minimum_human_wealth]\n"
    "}"
)


ARRIVAL_BLOCK_WITH_THETA = (
    ARRIVAL_HEADER_WITH_THETA + "    V[<] = E_{ψ,ξ}((Γ*ψ)^(1-ρ) * V)     :: [id=value]\n"
    "    Θ[<] = E_{ψ,ξ}(Θ)               :: [id=limit]\n"
    f"    {ARRIVAL_LINE_OF_THE_BOUND} :: [id=borrowing_bound]\n"
    "}"
)


# the name of the file that the tests of refusals give the buffer-stock
# stage, with `Θ` or without it
BUFFER_STOCK_ORIGIN = "buffer_stock.bl"


RET_CHOICE_FILE = CONTROL_BRANCHING_STAGE_FILES["ret_choice"]


def buffer_stock_text_with_theta(*changes):
    """The text of the stage with `Θ`, whose lines carry ids, with each
    pair (text as written, text as changed) of `changes` replaced once."""
    return changed(
        buffer_stock_text(),
        (BUFFER_STOCK_DECISION_BLOCK, DECISION_BLOCK_WITH_THETA),
        (BUFFER_STOCK_ARRIVAL_BLOCK, ARRIVAL_BLOCK_WITH_THETA),
        *changes,
    )


def buffer_stock_text_with_theta_and_given_lines(*value_lines, arrival="Θ[<] = E_{ψ,ξ}(Θ)"):
    """The stage text with `Θ`, no line with an id, whose block `cntn_to_dcsn`
    writes `value_lines` and arrival block `Θ[<]` by `arrival`."""
    value_lines = (*value_lines, "h_min = h_min[>]")
    decision_block = (
        VALUE_HEADER_WITH_THETA + "".join(f"    {line}\n" for line in value_lines) + "}"
    )
    arrival_lines = ["V[<] = E_{ψ,ξ}((Γ*ψ)^(1-ρ) * V)", arrival, ARRIVAL_LINE_OF_THE_BOUND]
    arrival_block = (
        ARRIVAL_HEADER_WITH_THETA + "".join(f"    {line}\n" for line in arrival_lines) + "}"
    )
    return changed(
        buffer_stock_text(),
        (BUFFER_STOCK_DECISION_BLOCK, decision_block),
        (BUFFER_STOCK_ARRIVAL_BLOCK, arrival_block),
    )


@pytest.fixture(scope="module")
def stage_stating_the_derivative_of_v_and_reading_that_of_theta():
    """The stage with `Θ` whose block `cntn_to_dcsn` also states the derivative
    `D_{m}V = 𝑑𝑢(c)` and whose arrival line reads the derivative of `Θ`."""
    text = buffer_stock_text_with_theta_and_given_lines(
        "V = 𝑢(c) + β*V[>]", "Θ = Θ[>]", "D_{m}V = 𝑑𝑢(c)", arrival="Θ[<] = E_{ψ,ξ}(D_{m}Θ)"
    )
    return stage_from_text(text, "two_fields.bl")


@pytest.fixture(scope="module")
def stage_stating_the_derivative_of_theta():
    """The stage with `Θ` whose block `cntn_to_dcsn` also states the derivative
    `D_{m}Θ = 0`."""
    text = buffer_stock_text_with_theta_and_given_lines(
        "V = 𝑢(c) + β*V[>]", "Θ = Θ[>]", "D_{m}Θ = 0"
    )
    return stage_from_text(text, "two_fields.bl")


def test_the_card_of_the_decision_builder_prints_the_rule_of_v_first_where_theta_is_stated_first():
    stage = stage_from_text(
        buffer_stock_text_with_theta_and_given_lines("Θ = Θ[>]", "V = 𝑢(c) + β*V[>]"),
        "two_fields.bl",
    )
    card = str(stage.builder["cntn", "dcsn"].math)
    assert (
        "     rule: 𝑉∼(m) = 𝑢(𝑐∼(m)) + β · 𝑉≻(𝑔≻(m, 𝑐∼(m)))\n           𝛩∼(m) = 𝛩≻(𝑔≻(m, 𝑐∼(m)))\n"
        "           h_min∼ = h_min≻\n\n"
    ) in card


def test_the_rule_on_the_card_of_an_aggregation_is_the_value_line_and_not_a_local_definition(
    read_only_stage_from_file,
):
    growth = read_only_stage_from_file(ROOT / COPIED_FILES_FOLDER / "rendahl-2015" / "growth.bl")
    aggregation = str(growth.builder["cntn", "dcsn"].primitives["Aggregation"].math)
    rule = flat("\n".join(card_section_lines(aggregation, "Rule")[1:]))
    # how the card prints the local name `c` inside the rule is not compared
    assert rule.startswith("𝑉∼=𝑢(") and "+β·𝑉≻(𝑔≻(k_d,z_d,𝑘_nxt∼))" in rule
    # a term of the local definition `c = z_d*𝑓(k_d) + (1-δ)*k_d - k_nxt`
    assert "z_d·𝑓(k_d)" not in rule


@pytest.mark.parametrize(
    "stage_name, rule",
    [
        pytest.param(
            "stage_stating_the_derivative_of_v_and_reading_that_of_theta",
            "     rule: 𝑉∼ : (m : Xm) → ℝ\n           D_{m}𝑉∼(m) = 𝑑𝑢(𝑐∼(m))\n"
            "           𝛩∼ : (m : Xm) → ℝ\n           ℎ_min∼ : (m : Xm) → ℝ₊,  constant\n\n",
            id="the derivative of V",
        ),
        pytest.param(
            "stage_stating_the_derivative_of_theta",
            "     rule: 𝑉∼ : (m : Xm) → ℝ\n           𝛩∼ : (m : Xm) → ℝ\n"
            "           D_{m}𝛩∼(m) = 0\n           ℎ_min∼ : (m : Xm) → ℝ₊,  constant\n\n",
            id="the derivative of Θ",
        ),
    ],
)
def test_the_card_prints_a_derivative_line_under_the_value_that_its_left_side_names(
    stage_name, rule, request
):
    builder = request.getfixturevalue(stage_name).builder["cntn", "dcsn"]
    assert rule in str(builder.math)


@pytest.mark.parametrize(
    "stage_name, value_coordinates, second_coordinates",
    [
        pytest.param(
            "stage_stating_the_derivative_of_v_and_reading_that_of_theta",
            ["buffer_stock:dcsn:m"],
            [],
            id="the derivative of V",
        ),
        pytest.param(
            "stage_stating_the_derivative_of_theta",
            [],
            ["buffer_stock:dcsn:m"],
            id="the derivative of Θ",
        ),
    ],
)
def test_the_sort_of_a_value_holds_the_coordinate_of_a_derivative_that_a_line_states_of_it(
    stage_name, value_coordinates, second_coordinates, request
):
    builder = request.getfixturevalue(stage_name).builder["cntn", "dcsn"]
    # the third output is the bound h_min, which the stage keeps
    value, second, _ = builder.signature().outputs
    assert [str(coordinate) for coordinate in value.sort.derivatives] == value_coordinates
    assert [str(coordinate) for coordinate in second.sort.derivatives] == second_coordinates


def test_a_reading_of_the_derivative_of_a_value_that_no_line_states_is_a_diagnostic(
    stage_stating_the_derivative_of_v_and_reading_that_of_theta,
):
    (missing,) = stage_stating_the_derivative_of_v_and_reading_that_of_theta.diagnostics()[
        "derivative_missing"
    ]
    assert (
        "the block 'dcsn_to_arvl' reads `D_{m}Θ`, and the value `Θ` carries no derivative in m"
    ) in missing.message


@pytest.mark.parametrize(
    "stage_name, outputs",
    [
        pytest.param(
            "stage_stating_the_derivative_of_v_and_reading_that_of_theta",
            ("D_{m}V∼",),
            id="the derivative of V",
        ),
        pytest.param(
            "stage_stating_the_derivative_of_theta", ("D_{m}Θ∼",), id="the derivative of Θ"
        ),
    ],
)
def test_the_kernel_of_a_derivative_line_writes_the_derivative_that_its_left_side_names(
    stage_name, outputs, request
):
    builder = request.getfixturevalue(stage_name).builder["cntn", "dcsn"]
    assert builder.kernels().pieces[-1].outputs == outputs


# the changes by which the two backward blocks of the terminal stage of the
# housing-frictions application also list and write `Θ`
CHANGES_TO_ADD_THETA_TO_THE_TERMINAL_STAGE = (
    (
        "(V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n",
        "(V[>] : ℝ @ !vlu, Θ[>] : ℝ @ !vlu) : !cntn"
        " -> (V : ℝ @ !vlu, Θ : ℝ @ !vlu) : !dcsn] {\n"
        "    Θ = Θ[>]\n",
    ),
    (
        "(V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n",
        "(V, Θ) : !dcsn -> (V[<] : ℝ @ !vlu, Θ[<] : ℝ @ !vlu) : !arvl] {\n    Θ[<] = Θ\n",
    ),
)


def test_the_derivative_of_a_value_passes_through_a_block_writing_a_second_variable_of_value_type(
    tmp_path,
):
    registry = tmp_path / "declaration"
    shutil.copytree(HOUSING, registry)
    terminal = registry / "stages" / "terminal" / "terminal.bl"
    text = changed(
        terminal.read_text(encoding="utf-8"), *CHANGES_TO_ADD_THETA_TO_THE_TERMINAL_STAGE
    )
    terminal.write_text(text, encoding="utf-8")
    # the derivatives that V[<] carries are those that the methods file of the
    # terminal stage states
    assert derivative_missing(specify_trellis(load_recipe(registry, "spec.yml"))) == ()


# the line of `V` of the block `cntn_to_dcsn` of `ret_choice.bl`, which the
# policy's maximand matches, and a line of `Θ` that the label `d` selects
CHOICE_VALUE_LINE = "    V = (V_w[>] - δ, V_r[>])[d]                   :: [id=choice_value]\n"


CHOICE_SECOND_LINE = "    Θ = (Θ_w[>], Θ_r[>])[d]                       :: [id=choice_limit]\n"


# the changes by which the two backward blocks of `ret_choice.bl` also list
# `Θ`, with the arrival line that writes `Θ[<]`
CHANGES_TO_ADD_THETA_TO_RET_CHOICE = (
    (
        "(V_w[>] : [-inf, inf) @ !vlu, V_r[>] : [-inf, inf) @ !vlu, d) : !cntn"
        " -> (V : [-inf, inf) @ !vlu) : !dcsn] {\n",
        "(V_w[>] : [-inf, inf) @ !vlu, V_r[>] : [-inf, inf) @ !vlu,"
        " Θ_w[>] : ℝ @ !vlu, Θ_r[>] : ℝ @ !vlu, d) : !cntn"
        " -> (V : [-inf, inf) @ !vlu, Θ : ℝ @ !vlu) : !dcsn] {\n",
    ),
    (
        "(V) : !dcsn -> (V[<] : [-inf, inf) @ !vlu) : !arvl] {\n"
        "    V[<] = V                                  :: [id=value]\n",
        "(V, Θ) : !dcsn -> (V[<] : [-inf, inf) @ !vlu, Θ[<] : ℝ @ !vlu) : !arvl] {\n"
        "    V[<] = V                                  :: [id=value]\n"
        "    Θ[<] = Θ                                  :: [id=limit]\n",
    ),
)


@pytest.fixture(scope="module")
def ret_choice_text_with_theta():
    """The text of `ret_choice.bl` whose two backward blocks also list `Θ`,
    before a line of the block `cntn_to_dcsn` writes it."""
    text = (ROOT / RET_CHOICE_FILE).read_text(encoding="utf-8")
    return changed(text, *CHANGES_TO_ADD_THETA_TO_RET_CHOICE)


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(CHOICE_VALUE_LINE + CHOICE_SECOND_LINE, id="the line of Θ after"),
        pytest.param(CHOICE_SECOND_LINE + CHOICE_VALUE_LINE, id="the line of Θ before"),
    ],
)
def test_the_value_line_of_a_choice_is_the_line_whose_tuple_the_policy_maximizes(
    lines, ret_choice_text_with_theta
):
    ordered = changed(ret_choice_text_with_theta, (CHOICE_VALUE_LINE, lines))
    stage = stage_from_text(ordered, RET_CHOICE_FILE)
    assert flat(str(stage.builder["cntn", "dcsn"].signature())) == flat(
        "in   𝑉_w≻ : (a_w : ℝ₊) → [−∞, ∞)\n"
        "in   𝑉_r≻ : (a_r : ℝ₊) → [−∞, ∞)\n"
        "in   𝛩_w≻ : (a_w : ℝ₊) → ℝ\n"
        "in   𝛩_r≻ : (a_r : ℝ₊) → ℝ\n"
        "out  (𝑉∼, 𝛩∼) : (a_d : ℝ₊) → [−∞, ∞) × ℝ"
    )
    maximand = ("argmax_{d}(V_w[>] - δ, V_r[>])", "argmax_{d}(V_r[>], V_w[>] - δ)")
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed(ordered, maximand), RET_CHOICE_FILE)
    refusal = refused.value
    assert (refusal.rule, refusal.address) == (
        "branch-tuple-mismatch",
        "cntn_to_dcsn.choice_value",
    )
    assert refusal.message == (
        "the value line selects from (V_w[>] - δ, V_r[>]) by 'd', and the policy line "
        "policy.choice maximizes over (V_r[>], V_w[>] - δ); write the policy's maximand "
        "as the value line's tuple, in its order"
    )


@pytest.mark.parametrize(
    "block, written, bare",
    [
        pytest.param(
            "dcsn_to_arvl",
            ARRIVAL_BLOCK_WITH_THETA,
            changed(
                ARRIVAL_BLOCK_WITH_THETA,
                ("Θ[<] : ℝ @ !vlu", "Θ : ℝ @ !vlu"),
                ("    Θ[<] = E_{ψ,ξ}(Θ)    ", "    Θ = Θ                "),
            ),
            id="the arrival block",
        ),
        pytest.param(
            "cntn_to_dcsn",
            DECISION_BLOCK_WITH_THETA,
            changed(
                DECISION_BLOCK_WITH_THETA,
                ("Θ[>] : ℝ @ !vlu", "Θ : ℝ @ !vlu"),
                ("    Θ = Θ[>]   ", "    Θ = Θ      "),
            ),
            id="the decision block",
        ),
    ],
)
def test_a_backward_line_whose_two_sides_are_one_bare_name_is_refused_as_a_cycle(
    block, written, bare
):
    text = buffer_stock_text_with_theta((written, bare))
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, BUFFER_STOCK_ORIGIN)
    refusal = refused.value
    assert (refusal.rule, refusal.address) == ("definition-order", f"{block}.limit")
    assert (refusal.file, refusal.line) == (BUFFER_STOCK_ORIGIN, line_of(text, "Θ = Θ "))
    advice = (
        "Write `Θ = Θ[>]` where the line reads the field at the continuation perch, or "
        "`Θ[<] = …` where it writes the field at the arrival perch, and list the field with "
        "that mark in the header of the block"
    )
    assert refusal.message == (
        f"the two sides of this line of block {block!r} are the one name Θ, so the line "
        "defines Θ by itself, the cycle Θ → Θ; a mark tells the fields of one name at two "
        "perches apart: `Θ[>]` is the field at the continuation perch and `Θ[<]` the field "
        f"at the arrival perch. {advice}"
    )
    assert refusal.write == advice


def test_a_backward_line_that_defines_a_control_by_itself_is_refused_with_its_reason_alone():
    text = changed(
        buffer_stock_text(),
        (
            BUFFER_STOCK_DECISION_BLOCK,
            BUFFER_STOCK_DECISION_BLOCK.replace(
                ":: [id=value]\n",
                ":: [id=value]\n    c = c                           :: [id=by_itself]\n",
            ),
        ),
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, BUFFER_STOCK_ORIGIN)
    refusal = refused.value
    assert (refusal.rule, refusal.address) == ("definition-order", "cntn_to_dcsn.by_itself")
    assert (refusal.file, refusal.line) == (BUFFER_STOCK_ORIGIN, line_of(text, "c = c "))
    assert refusal.message == (
        "the two sides of this line of block 'cntn_to_dcsn' are the one name c, so the line "
        "defines c by itself, the cycle c → c; c is a control, and the lines of a backward "
        "block are read at the controls that its header lists"
    )
    # a backward header lists no marked control
    assert refusal.write is None
    assert [marked for marked in ("c[>]", "c[<]") if marked in str(refusal)] == []


@pytest.fixture(scope="module")
def tenure_text():
    """The text of `tenure.bl` of the durables application, whose headers
    list the variable `V_kp` as `V_kp[>]` alone."""
    return corpus_text("tenure")


@pytest.fixture(scope="module")
def buffer_stock_listing_theta_with_a_mark():
    """The text of the buffer-stock stage whose block `cntn_to_dcsn` also lists
    `Θ[>]`."""
    return changed(
        buffer_stock_text(),
        ("(V[>] : ℝ @ !vlu, h_min[>] : ℝ₊", "(V[>] : ℝ @ !vlu, Θ[>] : ℝ @ !vlu, h_min[>] : ℝ₊"),
    )


# a definition that reads bare a variable that the headers list with a mark
# alone: the fixture that gives the text, the stage, the text as written and
# as changed, the definition, and the sentence of the refusal, whose last
# clause is the action that the refusal carries
BARE_VARIABLE_READINGS = [
    pytest.param(
        "tenure_text",
        "tenure",
        "@stage: tenure\n",
        "@stage: tenure\nXV := {x : ℝ | x > V_kp}\n",
        "XV := {x : ℝ | x > V_kp}",
        "the definition of the set 'XV' reads the name 'V_kp' in the set "
        "`{x : ℝ | x > V_kp}`, and the headers of the stage list the field V_kp with a "
        "mark alone, as `V_kp[>]`; a bare name reads the field that a header lists "
        "without a mark. Write `V_kp[>]` in place of `V_kp`",
        id="a set of tenure",
    ),
    pytest.param(
        "buffer_stock_listing_theta_with_a_mark",
        "buffer_stock",
        "Xm := ℝ",
        "Xm := {x : ℝ | x > Θ}",
        "Xm := {x : ℝ | x > Θ}",
        "the definition of the set 'Xm' reads the name 'Θ' in the set `{x : ℝ | x > Θ}`, "
        "and the headers of the stage list the field Θ with a mark alone, as `Θ[>]`; a "
        "bare name reads the field that a header lists without a mark. Write `Θ[>]` in "
        "place of `Θ`",
        id="the set of resources of buffer_stock",
    ),
    pytest.param(
        "buffer_stock_listing_theta_with_a_mark",
        "buffer_stock",
        "@stage: buffer_stock\n",
        "@stage: buffer_stock\n𝑓(x : ℝ) := x - Θ\n",
        "𝑓(x : ℝ) := x - Θ",
        "the definition of '𝑓' mentions 'Θ', and the headers of the stage list the field "
        "Θ with a mark alone, as `Θ[>]`; a bare name reads the field that a header lists "
        "without a mark. Write `Θ[>]` in place of `Θ`",
        id="a function of buffer_stock",
    ),
]


@pytest.mark.parametrize(
    "text_fixture, stage, written, replacement, definition, sentence", BARE_VARIABLE_READINGS
)
def test_a_set_or_a_function_that_reads_bare_a_variable_listed_with_a_mark_alone_is_refused(
    text_fixture, stage, written, replacement, definition, sentence, request
):
    text = changed(request.getfixturevalue(text_fixture), (written, replacement))
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, f"{stage}.bl")
    refusal = refused.value
    # a definition is addressed by its place among the items of the file, the
    # `@stage` line being the first
    assert (refusal.rule, refusal.address) == ("name-in-scope", "2")
    assert (refusal.file, refusal.line) == (f"{stage}.bl", line_of(text, definition))
    assert refusal.message == sentence
    assert refusal.write == sentence.rsplit(". ", 1)[1]


def test_the_refusal_of_an_arrival_line_with_no_expectation_names_every_shock_of_its_edge():
    as_written = "    Θ[<] = E_{ψ,ξ}(Θ)               :: [id=limit]\n"
    text = buffer_stock_text_with_theta(
        (as_written, "    Θ[<] = Θ                        :: [id=limit]\n")
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(text, BUFFER_STOCK_ORIGIN)
    refusal = refused.value
    assert (refusal.rule, refusal.address) == ("shock-observed", "dcsn_to_arvl.limit")
    advice = "Write the expectation over every shock of that edge, `E_{ψ,ξ}(…)`"
    assert refusal.message == (
        "the line is read at the arvl perch and mentions Θ, a variable at the dcsn perch; the "
        "edge from the arvl perch to the dcsn perch draws the shock ξ, ψ, so the value of Θ "
        f"is not known at the arvl perch. {advice}"
    )
    assert refusal.write == advice
    assert (
        stage_from_text(buffer_stock_text_with_theta(), BUFFER_STOCK_ORIGIN).name == "buffer_stock"
    )
