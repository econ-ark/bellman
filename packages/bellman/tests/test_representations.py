"""Representations of a function: the families and their registry, the data
that a task supplies, authored tables and their grids, and the preparation
of each data source for numerical use."""

import numpy as np
import pytest
from application_files import PERFECT_FORESIGHT_CALIBRATION, PERFECT_FORESIGHT_ORIGIN
from stage_builders import (
    closed_form_check,
    construction_refusal,
    methodized_by,
    stage_from_text,
)
from stage_texts import (
    EXPLICIT_GRID_SETTINGS,
    GROWTH_LINE,
    RESOURCES_LINE,
    TWO_STATE_GRID_STAGE,
    changed,
    explicit_policy_with_entries,
    perfect_foresight_text,
)
from two_sets import PERFECT_FORESIGHT_GROUP

from bellman.native.records import MethodOption
from bellman.refusals import ConstructionError
from bellman.stage import admitted_methods, method_types
from bellman.stage.binding_verbs import calibrate, configure, methodize
from bellman.stage.representations import RepresentationFamily, families, register, unregister

# --- the texts and the stages that the tests read ---

# the endogenous grid method at the policy builder of the consumption-savings
# stage with independent income: its grid of savings and its three lines,
# with no representation at the policy builder's Evaluation, and the envelope
# condition of the decision value
ENDOGENOUS_GRID_METHOD = """n_a : ℕ
a_min : ℝ₊
a_max : ℝ₊
[id=policy, method : !egm | policy.grid : !Cartesian(a=(a_min, a_max, n_a))] {
    c[>] = 𝑑𝑢𝑖𝑛𝑣(β*D_{a}V[>])       :: [id=InvEuler]
    w[>] = a + c[>]                 :: [id=g_cntn_to_dcsn]
    c[~] = c[>]                     :: [id=cons_choice]
}
[id=cntn_to_dcsn] {
    D_{w}V = 𝑑𝑢(c)                  :: [id=marginal]
}
"""


# the settings and the grid on the decision state w of a representation at
# the policy builder's Evaluation of that stage
POLICY_EVALUATION_GRID = """n_w : ℕ
w_min : ℝ₊
w_max : ℝ₊
policy.evaluate.grid : !Cartesian(w=(w_min, w_max, n_w))
"""


def policy_evaluation_entries(word, grid=True):
    """The entries typing the family `!word` at the policy builder's Evaluation
    of the consumption-savings stage, with the grid on w if `grid` is true."""
    return f"policy.evaluate.method : !{word}\n" + (POLICY_EVALUATION_GRID if grid else "")


# the closed form typed at the Evaluation of the `!explicit` policy builder
# of the perfect-foresight stage of `bellman.refusal_examples`
CLOSED_FORM_ENTRY = "policy.evaluate.method : !closed_form"


# the values of the knots K and of the values Y of an authored table of
# three knots, beside the calibration of the perfect-foresight stage
TABLE_CALIBRATION = {**PERFECT_FORESIGHT_CALIBRATION, "K": [0.0, 1.0, 2.0], "Y": [1.0, 2.0, 4.0]}


# the representation of the closed-form decision value by `!pchip`,
# piecewise cubic Hermite interpolation, on its own grid of resources: an
# addition read with the methods file of the perfect-foresight application,
# which overrides the closed form that `!explicit` generates at the
# Evaluation of `cntn_to_dcsn`
PCHIP_ON_ITS_OWN_GRID = """n_m : ℕ
m_lo : Xm
m_hi : Xm
cntn_to_dcsn.evaluate.method : !pchip
cntn_to_dcsn.evaluate.grid : !Cartesian(m=(m_lo, m_hi, n_m))
"""


# The perfect-foresight stage whose forward builder `arvl_to_dcsn` defines
# cash on hand m by an authored table on a `!node` line, evaluated at k. The
# builder has one operation, the push-forward through its law of motion,
# whose kernel holds the line of the node, and it closes with no Evaluation;
# so no operation of the builder stands at the Evaluation of the node, the
# task `arvl_to_dcsn.market_resources.evaluate`, and a grid typed there
# discretizes the states of the builder's output perch, (m).
FORWARD_NODE_TEXT = perfect_foresight_text(
    ("@stage: perfect_foresight\n", "@stage: forward_node\n"),
    (GROWTH_LINE, GROWTH_LINE + "K : ℝ × ℝ × ℝ\nY : ℝ × ℝ × ℝ\n"),
    (
        RESOURCES_LINE + "\n",
        "    m = evaluate(K, Y, k)           :: [id=market_resources, !node]\n",
    ),
)


def stage_with_a_node(lines, objective):
    """The perfect-foresight stage with the parameters K and Y of a table, and
    `lines` and `objective` in place of its value line and its objective."""
    # `objective` is the right side of the decision value that `lines` define
    value = "    V = 𝑢(c) + β*V[>]               :: [id=value]\n"
    return stage_from_text(
        perfect_foresight_text(
            (GROWTH_LINE, GROWTH_LINE + "K : ℝ × ℝ × ℝ\nY : ℝ × ℝ × ℝ\n"),
            (value, lines),
            ("(𝑢(cp) + β*V[>])", f"({objective})"),
        ),
        "perfect_foresight.bl",
    )


# the head and the Evaluation of the node `table` of the decision builder
NODE_HEAD = "cntn_to_dcsn.table"
NODE_EVALUATION = "cntn_to_dcsn.table.evaluate"


def settingized_then_calibrated(stage, settings, calibration):
    """`stage` settingized with `settings` and then calibrated with
    `calibration`."""
    return calibrate(configure(stage, {"settings": settings}), {"calibration": calibration})


# the representation of the authored table of the arrival block by `!Linear`
# on the grid `KN` of its knots
LINEAR_ON_THE_KNOTS = (
    "KN : ℝ × ℝ × ℝ\n"
    "dcsn_to_arvl.table.evaluate.method : !Linear\n"
    "dcsn_to_arvl.table.evaluate.grid : !Cartesian(k=KN)\n"
)


def application_stage_with_a_table(entries):
    """The stage file of the perfect-foresight application with the table line
    `W = evaluate(K, Y, k)` in its arrival block, methodized by `entries`."""
    check = closed_form_check()
    source = check.source(check.STAGE)
    value = "    V[<] = Γ^(1-ρ) * V              :: [id=value]\n"
    text = changed(
        source["text"],
        ("Xa := ℝ\n", "Xa := ℝ\nK : ℝ × ℝ × ℝ\nY : ℝ × ℝ × ℝ\n"),
        (value, value + "    W = evaluate(K, Y, k)            :: [id=table]\n"),
    )
    return methodized_by(stage_from_text(text, source["origin"]), entries)


@pytest.fixture(scope="module")
def authored_table_stage():
    """The perfect-foresight stage whose arrival block reads the authored table
    `W = evaluate(K, Y, k)`, represented by `!Linear` on the grid `KN`."""
    table = stage_from_text(perfect_foresight_text(table=True), PERFECT_FORESIGHT_ORIGIN)
    return methodized_by(table, LINEAR_ON_THE_KNOTS)


@pytest.fixture(scope="module")
def application_table_stage():
    """The stage of `application_stage_with_a_table` with its table represented
    by `!Linear` on the grid `KN` of its knots."""
    return application_stage_with_a_table(LINEAR_ON_THE_KNOTS)


@pytest.fixture(scope="module")
def pairs_stage(cons_savings_iid):
    """The consumption-savings stage with `!Linear` and no grid at the policy
    builder's Evaluation, under the endogenous grid method."""
    return methodized_by(
        cons_savings_iid,
        policy_evaluation_entries("Linear", grid=False),
        ENDOGENOUS_GRID_METHOD,
    )


@pytest.fixture(scope="module")
def own_nodes_stage(cons_savings_iid):
    """The consumption-savings stage with `!Linear` on a grid of b at the
    Evaluation of its arrival value."""
    return methodized_by(
        cons_savings_iid,
        "n_b : ℕ\nb_min : ℝ₊\nb_max : ℝ₊\n"
        "dcsn_to_arvl.evaluate[V[<]].method : !Linear\n"
        "dcsn_to_arvl.evaluate[V[<]].grid : !Cartesian(b=(b_min, b_max, n_b))\n",
    )


@pytest.fixture(scope="module")
def closed_form_utility_stage(cons_savings_iid):
    """The consumption-savings stage with the closed form typed at its declared
    utility function 𝑢."""
    return methodized_by(cons_savings_iid, "𝑢.method : !closed_form\n")


@pytest.fixture(scope="module")
def two_state_grid_stage():
    """The stage `grids`, whose decision states are m and z."""
    return stage_from_text(TWO_STATE_GRID_STAGE, "grids.bl")


@pytest.fixture(scope="module")
def forward_node_stage():
    """The perfect-foresight stage whose forward builder `arvl_to_dcsn`
    defines cash on hand by an authored table on a `!node` line."""
    return stage_from_text(FORWARD_NODE_TEXT, PERFECT_FORESIGHT_ORIGIN)


@pytest.fixture(scope="module")
def table_node_stage():
    """The perfect-foresight stage whose decision value is defined by the
    authored table alone, on the `!node` line `table`."""
    return stage_with_a_node(
        "    V = evaluate(K, Y, m)    :: [id=table, !node]\n", "evaluate(K, Y, m)"
    )


@pytest.fixture(scope="module")
def summand_node_stage():
    """The perfect-foresight stage whose `!node` line `table` adds the
    authored table to the discounted continuation value."""
    return stage_with_a_node(
        "    W = β*V[>] + evaluate(K, Y, m)    :: [id=table, !node]\n"
        "    V = 𝑢(c) + W                      :: [id=value]\n",
        "𝑢(cp) + (β*V[>] + evaluate(K, Y, m))",
    )


@pytest.fixture
def nodal_family():
    """The representation family `!nodal`, registered for one test, which
    accepts only its own nodes and so samples a function on its grid."""
    family = register(
        RepresentationFamily(
            "nodal",
            {},
            ("own nodes",),
            derivatives=(),
            stored="The values at the nodes of its grid.",
        )
    )
    yield family
    if "nodal" in families():
        unregister("nodal")


@pytest.fixture
def spline_family():
    """A representation family registered for the duration of one test,
    `!spline`, whose argument `degree`, a positive integer, is required."""
    family = register(
        RepresentationFamily(
            "spline",
            {
                "degree": MethodOption(
                    "positive integer", required=True, description="The degree of the spline."
                )
            },
            ("own nodes",),
            derivatives=(),
            stored="The coefficients of the spline.",
        )
    )
    yield family
    unregister(family.word)


@pytest.fixture
def kinked_record():
    """The record of the family `kinked`, with the typed argument `n_knots`,
    not registered; removed at the test's end where the test registered it."""
    yield RepresentationFamily(
        "kinked",
        {"n_knots": MethodOption("positive integer", description="The number of knots.")},
        ("table", "own nodes"),
        derivatives=(1,),
        stored="The values at the knots.",
    )
    if "kinked" in families():
        unregister("kinked")


@pytest.fixture
def kinked_family(kinked_record):
    """The family `kinked`, registered for the duration of one test."""
    return register(kinked_record)


# --- the registry of representation families ---


def test_the_registry_holds_the_three_families_of_the_package_first_in_order():
    assert list(families())[:3] == ["Linear", "pchip", "closed-form"]


@pytest.mark.parametrize(
    "tag", ["!Linear", "!pchip", "!closed_form"], ids=["Linear", "pchip", "closed-form"]
)
def test_each_family_of_the_package_is_a_representation_row_of_the_method_table_with_no_keywords(
    tag,
):
    assert method_types[tag].kind == "representation" and dict(method_types[tag].keywords) == {}


@pytest.mark.parametrize(
    ("word", "sources"),
    [
        pytest.param("Linear", ("table", "pairs", "own nodes"), id="Linear"),
        pytest.param("pchip", ("table", "pairs", "own nodes"), id="pchip"),
        pytest.param("closed-form", ("expression",), id="closed-form"),
    ],
)
def test_each_family_of_the_package_accepts_its_data_sources(word, sources):
    assert families()[word].sources == sources


def test_register_returns_the_family_it_adds_last_in_the_order_of_registration(kinked_record):
    assert register(kinked_record) is kinked_record
    assert list(families())[-1] == "kinked"


def test_the_row_of_a_registered_family_holds_its_typed_arguments_its_tasks_and_its_grid(
    kinked_family,
):
    row = method_types["!kinked"]
    assert (row.kind, dict(row.keywords), row.admits, row.grid) == (
        "representation",
        {"n_knots": kinked_family.parameters["n_knots"]},
        kinked_family.admits,
        "output",
    )


def test_a_family_is_refused_a_second_registration_while_its_word_is_registered(nodal_family):
    with pytest.raises(ValueError, match="already names a registered"):
        register(nodal_family)


@pytest.mark.parametrize(
    ("word", "method"),
    [
        pytest.param("egm", "!egm", id="word-of-a-method-type"),
        pytest.param(
            "golden-section", "!golden_section", id="word-of-a-method-type-written-with-a-hyphen"
        ),
        pytest.param("vfi", "!valuemax", id="former-name-of-a-method-type"),
    ],
)
def test_a_family_whose_word_names_a_method_type_is_refused(word, method):
    with pytest.raises(ValueError, match=f"names the method {method}"):
        register(RepresentationFamily(word, {}, ("own nodes",), derivatives=(), stored="nodes"))


def test_the_registry_is_a_read_only_mapping_that_refuses_an_assignment(kinked_family):
    with pytest.raises(TypeError):
        families()["other"] = kinked_family


def test_unregister_removes_a_family_with_its_row_and_refuses_its_word_a_second_time(
    kinked_record, cons
):
    register(kinked_record)
    assert "!kinked" in admitted_methods(cons, "cntn_to_dcsn.evaluate")
    assert unregister("kinked") is kinked_record
    assert "!kinked" not in method_types and "!kinked" not in admitted_methods(
        cons, "cntn_to_dcsn.evaluate"
    )
    with pytest.raises(KeyError, match="names no registered"):
        unregister("kinked")


def test_register_refuses_a_record_that_is_no_family():
    with pytest.raises(TypeError):
        register("Linear")


def test_a_family_that_accepts_its_own_nodes_and_reads_no_grid_is_refused():
    with pytest.raises(ValueError, match="accepts its own nodes reads a grid"):
        RepresentationFamily(
            "gridless", {}, ("own nodes",), derivatives=(), stored="nodes", grid=None
        )


def test_a_family_that_accepts_none_of_the_four_data_sources_is_refused():
    with pytest.raises(ValueError, match="at least one data source"):
        RepresentationFamily("fitted", {}, ("weights",), derivatives=(), stored="weights")


def test_register_refuses_an_argument_of_a_kind_that_settingization_does_not_check():
    with pytest.raises(ValueError, match="configure checks the kinds"):
        register(
            RepresentationFamily(
                "odd",
                {"shape": MethodOption("matrix")},
                ("own nodes",),
                derivatives=(),
                stored="nodes",
            )
        )


# --- the data source that each task supplies ---


@pytest.mark.parametrize(
    ("stage_name", "address", "source"),
    [
        pytest.param(
            "authored_table_stage", "dcsn_to_arvl.table.evaluate", "table", id="authored-table"
        ),
        pytest.param(
            "pairs_stage", "policy.evaluate", "pairs", id="pairs-of-the-endogenous-grid-method"
        ),
        pytest.param(
            "perfect_foresight_explicit",
            "policy.evaluate",
            "expression",
            id="expression-of-an-explicit-policy-builder",
        ),
        pytest.param(
            "closed_form_utility_stage", "𝑢", "expression", id="expression-of-a-declared-function"
        ),
        pytest.param(
            "own_nodes_stage",
            "dcsn_to_arvl.evaluate[V[<]]",
            "own nodes",
            id="own-nodes-of-the-family",
        ),
    ],
)
def test_a_representation_reads_the_data_source_that_its_task_supplies(
    request, stage_name, address, source
):
    assert request.getfixturevalue(stage_name).methods[address].source == source


@pytest.mark.usefixtures("spline_family")
def test_a_typing_entry_is_refused_without_the_required_argument_of_its_family(cons_savings_iid):
    refused = construction_refusal(
        lambda: methodized_by(cons_savings_iid, "dcsn_to_arvl.evaluate.method : !spline\n")
    )
    assert refused.rule == "method-admission" and "degree" in refused.message
    methodized_by(cons_savings_iid, "d : ℤ\ndcsn_to_arvl.evaluate.method : !spline(degree=d)\n")


@pytest.mark.usefixtures("spline_family")
def test_settingization_checks_the_value_of_a_typed_argument_of_a_family(cons_savings_iid):
    methodized = methodized_by(
        cons_savings_iid, "d : ℤ\ndcsn_to_arvl.evaluate.method : !spline(degree=d)\n"
    )
    assert construction_refusal(lambda: configure(methodized, {"settings": {"d": 0}})).rule == (
        "method-option-value"
    )
    methodized = configure(methodized, {"settings": {"d": 3}})


@pytest.mark.parametrize(
    ("stage_name", "additions", "phrase"),
    [
        pytest.param(
            "authored_table_stage",
            ("dcsn_to_arvl.table.evaluate.method : !closed_form\n",),
            "accepts no table",
            id="evaluation-of-an-authored-table",
        ),
        pytest.param(
            "table_node_stage",
            (f"{NODE_EVALUATION}.method : !closed_form\n",),
            "accepts no table",
            id="evaluation-of-a-node-defined-by-a-table",
        ),
        pytest.param(
            "cons_savings_iid",
            ("cntn_to_dcsn.evaluate.method : !closed_form\n",),
            "supplies none",
            id="evaluation-that-closes-the-decision-builder",
        ),
        pytest.param(
            "cons_savings_iid",
            (policy_evaluation_entries("closed_form", grid=False), ENDOGENOUS_GRID_METHOD),
            "!egm selects policy pairs",
            id="policy-evaluation-under-the-endogenous-grid-method",
        ),
    ],
)
def test_the_closed_form_is_refused_at_a_task_that_supplies_no_expression(
    request, closed_form_utility_stage, stage_name, additions, phrase
):
    assert closed_form_utility_stage.methods["𝑢"].source == "expression"
    stage = request.getfixturevalue(stage_name)
    refused = construction_refusal(lambda: methodized_by(stage, *additions))
    assert refused.rule == "representation-source" and phrase in refused.message


def test_a_node_takes_a_representation_at_its_head_or_at_its_evaluation_but_not_at_both(
    two_nodes_stage,
):
    addresses = ("cntn_to_dcsn.first", "cntn_to_dcsn.first.evaluate")
    assert {
        address: methodized_by(two_nodes_stage, f"{address}.method : !Linear\n")
        .methods[address]
        .source
        for address in addresses
    } == {"cntn_to_dcsn.first": "own nodes", "cntn_to_dcsn.first.evaluate": "own nodes"}
    refused = construction_refusal(
        lambda: methodized_by(
            two_nodes_stage,
            "cntn_to_dcsn.first.method : !Linear\ncntn_to_dcsn.first.evaluate.method : !pchip\n",
        )
    )
    assert (
        refused.rule == "component-typed-twice"
        and "the node `cntn_to_dcsn.first`" in refused.message
    )


# --- representations under the endogenous grid method ---


@pytest.mark.usefixtures("nodal_family")
def test_a_family_that_accepts_only_its_own_nodes_keeps_its_grid_with_and_without_egm(
    cons_savings_iid,
):
    nodal_egm = (policy_evaluation_entries("nodal"), ENDOGENOUS_GRID_METHOD)
    stage_read_together = methodized_by(cons_savings_iid, *nodal_egm)
    stage_read_in_two_steps = methodized_by(cons_savings_iid, policy_evaluation_entries("nodal"))
    stage_read_in_two_steps = methodized_by(stage_read_in_two_steps, *nodal_egm)
    assert str(stage_read_together.methods) == str(stage_read_in_two_steps.methods)
    assert (
        stage_read_together.methods["policy.evaluate"].source,
        str(stage_read_together.methods["policy.evaluate"]),
    ) == ("own nodes", "!nodal   !Cartesian(w=(w_min, w_max, n_w))")
    stage_read_in_two_steps = methodized_by(
        stage_read_in_two_steps, policy_evaluation_entries("nodal")
    )
    assert stage_read_in_two_steps.methods["policy.evaluate"].source == "own nodes"


@pytest.mark.parametrize(
    "representation_first",
    [
        pytest.param(False, id="read-together"),
        pytest.param(True, id="representation-read-first"),
    ],
)
def test_a_family_that_reads_the_pairs_refuses_a_grid_under_the_endogenous_grid_method(
    cons_savings_iid, pairs_stage, representation_first
):
    assert pairs_stage.methods["policy.evaluate"].source == "pairs"
    linear_egm = (policy_evaluation_entries("Linear"), ENDOGENOUS_GRID_METHOD)
    stage = cons_savings_iid
    if representation_first:
        stage = methodized_by(cons_savings_iid, policy_evaluation_entries("Linear"))
    refused = construction_refusal(lambda: methodized_by(stage, *linear_egm))
    assert refused.rule == "grid-coordinate" and "reads the policy pairs" in refused.message


def test_linear_without_a_grid_reads_its_own_nodes_once_the_endogenous_grid_method_is_removed(
    pairs_stage,
):
    assert pairs_stage.methods["policy.evaluate"].source == "pairs"
    stage_without_egm = methodized_by(pairs_stage, policy_evaluation_entries("Linear", grid=False))
    assert stage_without_egm.methods["policy.evaluate"].source == "own nodes"


def test_a_version_keeps_the_family_it_was_methodized_with_after_the_family_is_removed(
    nodal_family, cons_savings_iid
):
    methodized = methodized_by(
        cons_savings_iid, policy_evaluation_entries("nodal"), ENDOGENOUS_GRID_METHOD
    )
    unregister(nodal_family.word)
    assert (
        "!nodal" not in method_types
        and methodized.methods["policy.evaluate"].source == "own nodes"
    )
    methodized = configure(
        methodized,
        {"settings": {"n_w": 5, "w_min": 0.1, "w_max": 5.0, "n_a": 5, "a_min": 0.0, "a_max": 5.0}},
    )


def test_a_family_removed_from_the_registry_is_refused_in_a_new_addition(
    nodal_family, cons_savings_iid
):
    nodal_egm = (policy_evaluation_entries("nodal"), ENDOGENOUS_GRID_METHOD)
    methodized_by(cons_savings_iid, *nodal_egm)
    unregister(nodal_family.word)
    assert (
        construction_refusal(lambda: methodized_by(cons_savings_iid, *nodal_egm)).rule == "syntax"
    )


# --- authored tables and their grids ---


def test_settingization_compares_an_authored_table_with_its_grid_exactly(authored_table_stage):
    table_stage = authored_table_stage.bind({"calibration": TABLE_CALIBRATION})
    support = [
        (item.condition, item.status)
        for item in table_stage.obligations()
        if item.condition == "table-grid-support"
    ]
    assert support == [("table-grid-support", "required")]
    # `-0.0` and `0.0` are one point
    table_stage = table_stage.bind({"settings": {"KN": [-0.0, 1.0, 2.0]}})
    assert [
        item.status for item in table_stage.obligations() if item.condition == "table-grid-support"
    ] == ["established"]
    refused = construction_refusal(
        lambda: configure(table_stage, {"settings": {"KN": [0.0, 1.0, 3.0]}})
    )
    assert refused.rule == "representation-source" and "exactly the table's finite support" in (
        refused.message
    )


# an authored table on the two decision states of the stage `grids`, read at
# the tuple (m, z), and its representation
TABLE_ON_TWO_COORDINATES = (
    "K2 : X2 × X2 × X2 × X2\nY2 : ℝ × ℝ × ℝ × ℝ\n[id=cntn_to_dcsn] {\n"
    "    W = evaluate(K2, Y2, (m, z))    :: [id=table]\n}\n"
    "cntn_to_dcsn.table.evaluate.method : !Linear\n"
)


@pytest.mark.parametrize(
    ("grid", "declared", "settings"),
    [
        pytest.param(
            "!Cartesian(z=ZN, m=MN)",
            "MN : ℝ × ℝ\nZN : ℝ × ℝ\n",
            {"MN": [1.0, 2.0], "ZN": [-1.0, 1.0]},
            id="cartesian-grid-with-its-factors-in-another-order",
        ),
        pytest.param(
            "!Points(nodes=P2)",
            "P2 : X2 × X2 × X2 × X2\n",
            {"P2": [[2.0, 1.0], [2.0, -1.0], [1.0, 1.0], [1.0, -1.0]]},
            id="points-grid-with-the-knots-in-reverse-order",
        ),
    ],
)
def test_a_table_on_two_coordinates_beside_a_grid_on_them_is_compared_exactly(
    two_state_grid_stage, grid, declared, settings
):
    knots = [[1.0, -1.0], [1.0, 1.0], [2.0, -1.0], [2.0, 1.0]]
    methodized = methodize(
        two_state_grid_stage,
        {
            "text": f"@methods: grids\n{declared}{TABLE_ON_TWO_COORDINATES}"
            f"cntn_to_dcsn.table.evaluate.grid : {grid}\n",
            "origin": "table.bl",
        },
    )
    assert methodized.methods["cntn_to_dcsn.table.evaluate"].source == "table"
    settingized = configure(
        methodized, {"settings": {"K2": knots, "Y2": [1.0, 2.0, 3.0, 4.0], **settings}}
    )
    assert [
        item.status for item in settingized.obligations() if item.condition == "table-grid-support"
    ] == ["established"]
    # the last node of each factor, or the last point, becomes 9
    changed = {
        name: [*value[:-1], [9.0, 9.0] if name == "P2" else 9.0]
        for name, value in settings.items()
    }
    with pytest.raises(ConstructionError) as refused:
        configure(methodized, {"settings": {"K2": knots, "Y2": [1.0, 2.0, 3.0, 4.0], **changed}})
    assert refused.value.rule == "representation-source"
    assert "exactly the table's finite support" in refused.value.message


@pytest.mark.parametrize(
    ("stage_name", "address", "source"),
    [
        pytest.param("table_node_stage", NODE_HEAD, "table", id="head-of-a-node-table"),
        pytest.param(
            "table_node_stage", NODE_EVALUATION, "table", id="evaluation-of-a-node-table"
        ),
        pytest.param(
            "table_node_stage",
            "cntn_to_dcsn.evaluate",
            "own nodes",
            id="evaluation-that-closes-the-builder-of-a-node-table",
        ),
        pytest.param(
            "summand_node_stage",
            NODE_HEAD,
            "own nodes",
            id="head-of-a-node-with-a-table-as-one-term",
        ),
        pytest.param(
            "summand_node_stage",
            NODE_EVALUATION,
            "own nodes",
            id="evaluation-of-a-node-with-a-table-as-one-term",
        ),
    ],
)
def test_only_the_tasks_of_a_node_that_a_table_alone_defines_read_the_table_as_their_data(
    request, stage_name, address, source
):
    methodized = methodized_by(
        request.getfixturevalue(stage_name), f"{address}.method : !Linear\n"
    )
    assert methodized.methods[address].source == source


def test_the_methods_answer_an_entry_at_the_evaluation_of_a_node_by_its_address_and_by_its_box(
    table_node_stage,
):
    methodized = methodized_by(
        table_node_stage,
        f"P : ℝ × ℝ × ℝ\n{NODE_EVALUATION}.method : !Linear\n"
        f"{NODE_EVALUATION}.grid : !Points(nodes=P)\n",
    )
    assert (
        methodized.methods["cntn_to_dcsn.table:Evaluation"] is methodized.methods[NODE_EVALUATION]
    )
    assert NODE_HEAD not in methodized.methods


@pytest.mark.parametrize(
    ("stage_name", "nodes", "grid", "source", "settings", "statuses", "different"),
    [
        pytest.param(
            "table_node_stage",
            "P : ℝ × ℝ × ℝ",
            "!Points(nodes=P)",
            "table",
            {"P": [0.0, 1.0, 2.0]},
            ["established"],
            {"P": [0.0, 1.0, 3.0]},
            id="points-grid-beside-a-node-table",
        ),
        pytest.param(
            "table_node_stage",
            "KN : ℝ × ℝ × ℝ",
            "!Cartesian(m=KN)",
            "table",
            {"KN": [0.0, 1.0, 2.0]},
            ["established"],
            {"KN": [0.0, 1.0, 3.0]},
            id="cartesian-grid-beside-a-node-table",
        ),
        # five points beside a table of three knots that is one term of the
        # node's line, so that no comparison is made and no support refused
        pytest.param(
            "summand_node_stage",
            "KN : ℝ × ℝ × ℝ × ℝ × ℝ",
            "!Cartesian(m=KN)",
            "own nodes",
            {"KN": [0.0, 0.5, 1.0, 1.5, 2.0]},
            [],
            None,
            id="five-point-grid-beside-a-table-that-is-one-term-of-a-node",
        ),
    ],
)
def test_a_grid_at_the_evaluation_of_a_node_is_compared_only_with_a_table_alone_defining_the_node(
    request, stage_name, nodes, grid, source, settings, statuses, different
):
    methodized = methodized_by(
        request.getfixturevalue(stage_name),
        f"{nodes}\n{NODE_EVALUATION}.method : !Linear\n{NODE_EVALUATION}.grid : {grid}\n",
    )
    assert methodized.methods[NODE_EVALUATION].source == source
    methodized = methodized.bind({"calibration": TABLE_CALIBRATION})
    specified = methodized.bind({"settings": settings})
    assert [
        item.status for item in specified.obligations() if item.condition == "table-grid-support"
    ] == statuses
    if different is not None:
        with pytest.raises(ConstructionError) as refused:
            methodized.bind({"settings": different})
        assert refused.value.rule == "representation-source"
        assert "exactly the table's finite support" in refused.value.message


def test_a_representation_at_the_head_of_a_node_and_a_grid_at_its_evaluation_are_one_assignment(
    table_node_stage,
):
    methodized = methodized_by(
        table_node_stage,
        f"P : ℝ × ℝ × ℝ\n{NODE_HEAD}.method : !Linear\n"
        f"{NODE_EVALUATION}.grid : !Points(nodes=P)\n",
    )
    assert methodized.methods[NODE_HEAD].source == "table"
    assert str(methodized.methods["cntn_to_dcsn.table:Evaluation"]) == "!Points(nodes=P)"
    methodized = methodized.bind({"calibration": TABLE_CALIBRATION})
    specified = methodized.bind({"settings": {"P": [0.0, 1.0, 2.0]}})
    assert [
        item.status for item in specified.obligations() if item.condition == "table-grid-support"
    ] == ["established"]
    with pytest.raises(ConstructionError) as refused:
        methodized.bind({"settings": {"P": [0.0, 1.0, 3.0]}})
    assert (refused.value.rule, refused.value.address) == (
        "representation-source",
        NODE_EVALUATION,
    )
    assert "exactly the table's finite support" in refused.value.message


# --- declared functions; the closed form at an `!explicit` policy builder ---


def test_a_representation_takes_a_grid_only_at_a_function_or_alias_that_names_a_coordinate(
    cons_savings_iid,
):
    # the alias `𝑑𝑢 := D_{c}(𝑢)` has the coordinate of 𝑢, and the inverse
    # `𝑑𝑢𝑖𝑛𝑣 := Inv(𝑑𝑢)` names no coordinate
    declared = "c_min : ℝ\nc_max : ℝ\nn_c : ℕ\n"
    entries = (
        "".join(
            f"{name}.method : !Linear\n{name}.grid : !Cartesian(c=(c_min, c_max, n_c))\n"
            for name in ("𝑢", "𝑑𝑢")
        )
        + "𝑑𝑢𝑖𝑛𝑣.method : !Linear\n"
    )
    version = methodize(
        cons_savings_iid,
        {
            "text": "@methods: cons_savings_iid\n" + declared + entries,
            "origin": "functions.methods.bl",
        },
    )
    assert {address: str(held) for address, held in version.methods.items()} == {
        "𝑢": "!Linear   !Cartesian(c=(c_min, c_max, n_c))",
        "𝑑𝑢": "!Linear   !Cartesian(c=(c_min, c_max, n_c))",
        "𝑑𝑢𝑖𝑛𝑣": "!Linear",
    }
    with pytest.raises(ConstructionError) as refused:
        methodize(
            cons_savings_iid,
            {
                "text": "@methods: cons_savings_iid\n"
                + declared
                + "𝑑𝑢𝑖𝑛𝑣.method : !Linear\n𝑑𝑢𝑖𝑛𝑣.grid : !Cartesian(c=(c_min, c_max, n_c))\n",
                "origin": "functions.methods.bl",
            },
        )
    assert (refused.value.rule, refused.value.address) == ("grid-coordinate", "𝑑𝑢𝑖𝑛𝑣")


def test_the_closed_form_authored_at_an_explicit_policy_builder_reads_its_expression_and_no_grid(
    perfect_foresight,
):
    methodized = methodized_by(perfect_foresight, explicit_policy_with_entries(CLOSED_FORM_ENTRY))
    held = methodized.methods["policy.evaluate"]
    assert (held.word, held.source, held.generated_from) == ("!closed_form", "expression", None)
    gridded = EXPLICIT_GRID_SETTINGS + explicit_policy_with_entries(
        f"{CLOSED_FORM_ENTRY} | policy.evaluate.grid : !Cartesian(m=(lo, hi, n))"
    )
    refused = construction_refusal(lambda: methodized_by(perfect_foresight, gridded))
    assert refused.rule == "grid-coordinate" and "!closed_form reads no grid" in refused.message


def test_the_closed_form_at_an_explicit_policy_builder_given_empty_settings_lists_no_setting(
    perfect_foresight,
):
    methodized = methodized_by(perfect_foresight, explicit_policy_with_entries(CLOSED_FORM_ENTRY))
    held = methodized.methods["policy.evaluate"]
    assert (held.word, held.source, held.generated_from) == ("!closed_form", "expression", None)
    methodized = configure(methodized, {"settings": {}})
    assert list(methodized.settings.list()) == []


# --- the obligations of a representation on its domain ---


def test_an_authored_expression_owes_the_condition_that_it_is_defined_where_it_is_evaluated(
    perfect_foresight_explicit,
):
    domain = {
        item.explanation
        for item in perfect_foresight_explicit.obligations()
        if item.condition == "evaluation-domain"
    }
    assert domain == {
        "The authored expression is defined, with its stated conditions, at every "
        "point of the represented function's domain at which the function is "
        "evaluated."
    }


@pytest.mark.usefixtures("nodal_family")
def test_a_family_sampled_from_the_pairs_owes_evaluation_domain_and_then_pair_reconstruction(
    cons_savings_iid,
):
    methodized = methodized_by(
        cons_savings_iid, policy_evaluation_entries("nodal"), ENDOGENOUS_GRID_METHOD
    )
    assert [
        item.condition
        for item in methodized.obligations()
        if item.condition in ("evaluation-domain", "pair-reconstruction")
    ] == ["evaluation-domain", "pair-reconstruction"]


def test_a_representation_on_its_own_nodes_owes_evaluation_domain_naming_an_identified_extension(
    own_nodes_stage,
):
    assert any(
        "identified extension" in item.explanation
        for item in own_nodes_stage.obligations()
        if item.condition == "evaluation-domain"
    )


# --- the preparation of each data source for numerical use ---


def test_preparation_compares_a_table_with_a_grid_settingized_before_its_calibration_exactly(
    application_table_stage,
):
    check = closed_form_check()
    stage_with_a_different_support = settingized_then_calibrated(
        application_table_stage, {"KN": [0.0, 1.0, 3.0]}, TABLE_CALIBRATION
    )
    with pytest.raises(ValueError) as refused:
        check.prepare_table(
            stage_with_a_different_support, "dcsn_to_arvl.table.evaluate", "K", "Y"
        )
    assert "exactly the table's finite support" in str(refused.value)
    # `-0.0` and `0.0` are one point
    stage_with_an_equal_support = settingized_then_calibrated(
        application_table_stage, {"KN": [-0.0, 1.0, 2.0]}, TABLE_CALIBRATION
    )
    prepared = check.prepare_table(
        stage_with_an_equal_support, "dcsn_to_arvl.table.evaluate", "K", "Y"
    )
    assert (prepared.word, prepared.source) == ("!Linear", "table")
    # the piecewise linear function through the knots and values (0, 1),
    # (1, 2) and (2, 4)
    assert prepared.evaluator([0.0, 0.5, 1.5, 2.0]).tolist() == [1.0, 1.5, 3.0, 4.0]


def test_preparation_compares_an_evenly_spaced_grid_with_a_table_through_its_exact_nodes():
    check = closed_form_check()
    evenly_spaced_grid_stage = application_stage_with_a_table(
        "k_lo : ℝ\nk_hi : ℝ\nn_k : ℕ\n"
        "dcsn_to_arvl.table.evaluate.method : !Linear\n"
        "dcsn_to_arvl.table.evaluate.grid : "
        "!Cartesian(k=(k_lo, k_hi, n_k))\n",
    )
    # the middle of three nodes from 0.1 to 0.2, the exact midpoint
    # 10808639105689191/72057594037927936 of the floating-point numbers 0.1
    # and 0.2, is no floating-point number, and the knot 0.15000000000000002
    # is its nearest one
    stage_with_an_inexact_knot = settingized_then_calibrated(
        evenly_spaced_grid_stage,
        {"k_lo": 0.1, "k_hi": 0.2, "n_k": 3},
        {
            **PERFECT_FORESIGHT_CALIBRATION,
            "K": [0.1, 0.15000000000000002, 0.2],
            "Y": [1.0, 2.0, 4.0],
        },
    )
    with pytest.raises(ValueError) as refused:
        check.prepare_table(stage_with_an_inexact_knot, "dcsn_to_arvl.table.evaluate", "K", "Y")
    assert (
        "the node 10808639105689191/72057594037927936 (nearest floating-point number "
        "0.15000000000000002) of the grid and the knot 0.15000000000000002 of the table"
    ) in str(refused.value)
    # the three nodes from 0 to 1, which are 0, 0.5 and 1, are floating-point
    # numbers
    stage_with_exact_knots = settingized_then_calibrated(
        evenly_spaced_grid_stage,
        {"k_lo": 0.0, "k_hi": 1.0, "n_k": 3},
        {**PERFECT_FORESIGHT_CALIBRATION, "K": [0.0, 0.5, 1.0], "Y": [1.0, 2.0, 4.0]},
    )
    prepared = check.prepare_table(stage_with_exact_knots, "dcsn_to_arvl.table.evaluate", "K", "Y")
    # the piecewise linear function through the knots and values (0, 1),
    # (0.5, 2) and (1, 4)
    assert prepared.evaluator([0.0, 0.25, 1.0]).tolist() == [1.0, 1.5, 4.0]


@pytest.mark.xdist_group(PERFECT_FORESIGHT_GROUP)
def test_preparation_of_the_pairs_of_the_endogenous_grid_method_gives_the_linear_policy(
    perfect_foresight_solutions,
):
    check = perfect_foresight_solutions.check
    exact = check.closed_form(perfect_foresight_solutions.closed)
    resources = perfect_foresight_solutions.resources
    held = perfect_foresight_solutions.comparisons[50]
    pairs = check.prepare_pairs(held.gridded, "policy.evaluate", held.route)
    assert (pairs.word, pairs.source) == ("!Linear", "pairs")
    assert np.array_equal(pairs.nodes, held.route.knots)
    difference = pairs.evaluator(resources) - exact.consumption(resources)
    assert np.max(np.abs(difference)) < 1e-9


@pytest.mark.xdist_group(PERFECT_FORESIGHT_GROUP)
def test_preparation_of_a_closed_form_gives_the_compiled_kernel_of_its_expression(
    perfect_foresight_solutions,
):
    check = perfect_foresight_solutions.check
    expression = check.prepare_expression(perfect_foresight_solutions.closed, "policy.evaluate")
    assert (expression.word, expression.source, expression.nodes) == (
        "!closed_form",
        "expression",
        None,
    )
    # the consumption is κ·(m − L_lim), with L_lim = 1 − h_lim the natural
    # borrowing limit, so κ·h_lim at m = 1; at the application's calibration,
    # R = 1.04, Γ = 1.02 and Rβ = 1 with ρ = 2, the marginal propensity to
    # consume is κ = 1 − (Rβ)^(1/ρ)/R = 1 − 1/1.04 and human wealth
    # h_lim = 1/(1 − Γ/R) = 52, so κ·h_lim = (0.04/1.04)·52 = 2
    assert expression.evaluator(np.array([1.0])).tolist() == pytest.approx([2.0])


@pytest.mark.xdist_group(PERFECT_FORESIGHT_GROUP)
def test_preparation_samples_a_pchip_representation_on_its_own_grid_unless_two_nodes_merge(
    perfect_foresight_solutions,
):
    check = perfect_foresight_solutions.check
    exact = check.closed_form(perfect_foresight_solutions.closed)
    own_grid_stage = methodized_by(
        check.elaborated(), check.source(check.METHODS), PCHIP_ON_ITS_OWN_GRID
    )
    own_grid_stage = own_grid_stage.bind(check.CALIBRATION).bind(
        {"settings": {"n_m": 9, "m_lo": -30.0, "m_hi": 50.0}}
    )
    sampled = check.prepare_own_nodes(
        own_grid_stage, "cntn_to_dcsn.evaluate", check.closed_form(own_grid_stage).value
    )
    assert (sampled.word, sampled.source) == ("!pchip", "own nodes")
    # nine nodes from -30 to 50, ten apart
    assert sampled.nodes.tolist() == [-30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 40.0, 50.0]
    assert np.array_equal(sampled.values, exact.value(sampled.nodes))
    assert np.array_equal(sampled.evaluator(sampled.nodes), sampled.values)
    # three nodes from 1 to 1.0000000000000002, the first two of which have
    # the nearest floating-point number 1.0
    own_grid_stage = configure(
        own_grid_stage, {"settings": {"n_m": 3, "m_lo": 1.0, "m_hi": 1.0000000000000002}}
    )
    with pytest.raises(ValueError) as merged:
        check.prepare_own_nodes(
            own_grid_stage, "cntn_to_dcsn.evaluate", check.closed_form(own_grid_stage).value
        )
    assert (
        "the grid of 'cntn_to_dcsn.evaluate' holds the distinct exact nodes m = 1 and "
        "m = 9007199254740993/9007199254740992, whose nearest floating-point number is the "
        "same, 1.0; numerical preparation converts the exact nodes of a grid to "
        "floating-point numbers and refuses a conversion that merges distinct nodes"
    ) == str(merged.value)


@pytest.mark.xdist_group(PERFECT_FORESIGHT_GROUP)
@pytest.mark.usefixtures("nodal_family")
def test_preparation_samples_own_nodes_under_the_endogenous_grid_method_from_reconstructed_pairs(
    perfect_foresight_solutions,
):
    check = perfect_foresight_solutions.check
    exact = check.closed_form(perfect_foresight_solutions.closed)
    written = "\n    | policy.evaluate.method : !Linear]"
    text = check.GRIDDED_METHODS.read_text(encoding="utf-8")
    assert text.count(written) == 1
    text = text.replace(
        written,
        "\n    | policy.evaluate.method : !nodal"
        "\n    | policy.evaluate.grid : !Cartesian(m=(m_lo, m_hi, n_m))]",
    )
    version = methodize(
        check.elaborated(),
        {"text": text + "n_m : ℕ\nm_lo : Xm\nm_hi : Xm\n", "origin": "nodal.bl"},
    )
    version = version.bind(check.CALIBRATION).bind(
        {
            "settings": {
                "n_a": 50,
                "a_min": -40.0,
                "a_max": 60.0,
                "n_m": 11,
                "m_lo": -30.0,
                "m_hi": 50.0,
            }
        }
    )
    assert version.methods["policy.evaluate"].source == "own nodes"
    assert "pair-reconstruction" in [item.condition for item in version.obligations()]
    egm_solution = check.gridded_route(version)
    reconstructed = check.prepare_own_nodes(
        version, "policy.evaluate", lambda nodes: check.reconstruct(egm_solution, nodes)
    )
    assert (reconstructed.word, reconstructed.source, reconstructed.evaluator) == (
        "!nodal",
        "own nodes",
        None,
    )
    # eleven nodes from -30 to 50, eight apart
    assert reconstructed.nodes.tolist() == [-30.0 + 8.0 * n for n in range(11)]
    assert np.max(np.abs(reconstructed.values - exact.consumption(reconstructed.nodes))) < 1e-9


# --- refusals at the line of the entry ---

# each refused addition: the fixture of its stage, its entries, the rule, the
# address and the line of the addition that the refusal names, and phrases
# that its message holds; line 1 of each addition is `@methods: <stage>`, and
# each declaration, typing entry and line of a block after it takes one line,
# so that a block of one line takes three: its header, its line and its brace
REFUSED_ENTRIES = [
    pytest.param(
        "perfect_foresight",
        "n : ℕ\nlo : Xm\nhi : Xm\n[id=policy, policy.method : !explicit "
        "| policy.evaluate.method : !closed_form "
        "| policy.evaluate.grid : !Cartesian(m=(lo, hi, n))] {\n"
        "    c = (1 - (R*β)^(1/ρ)/R)*(m - 1 + 1/(1 - Γ/R))    :: [id=consumption]\n}\n",
        "grid-coordinate",
        "policy.evaluate",
        5,  # the block's header, after three declarations
        ("!closed_form reads no grid", "remove the grid entry"),
        id="closed-form-with-a-grid-at-an-explicit-policy-builder",
    ),
    pytest.param(
        "cons_savings_iid",
        "n_a : ℕ\na_min : ℝ₊\na_max : ℝ₊\n[id=policy, method : !egm "
        "| policy.grid : !Cartesian(a=(a_min, a_max, n_a)) | evaluate.method : !closed_form] {\n"
        "    c[>] = 𝑑𝑢𝑖𝑛𝑣(β*D_{a}V[>])       :: [id=InvEuler]\n"
        "    w[>] = a + c[>]                 :: [id=g_cntn_to_dcsn]\n"
        "    c[~] = c[>]                     :: [id=cons_choice]\n}\n",
        "representation-source",
        "policy.evaluate",
        5,  # the block's header, after three declarations
        ("!egm selects policy pairs", "accepts neither"),
        id="closed-form-at-the-pairs-of-the-endogenous-grid-method",
    ),
    pytest.param(
        "cons_savings_iid",
        "n_a : ℕ\na_min : ℝ₊\na_max : ℝ₊\nn_w : ℕ\nw_min : ℝ₊\nw_max : ℝ₊\n"
        "[id=policy, method : !egm | policy.grid : !Cartesian(a=(a_min, a_max, n_a)) "
        "| evaluate.method : !Linear | evaluate.grid : !Cartesian(w=(w_min, w_max, n_w))] {\n"
        "    c[>] = 𝑑𝑢𝑖𝑛𝑣(β*D_{a}V[>])       :: [id=InvEuler]\n"
        "    w[>] = a + c[>]                 :: [id=g_cntn_to_dcsn]\n"
        "    c[~] = c[>]                     :: [id=cons_choice]\n}\n",
        "grid-coordinate",
        "policy.evaluate",
        8,  # the block's header, after six declarations
        ("reads the policy pairs", "the grid of !egm"),
        id="linear-with-a-grid-at-the-pairs-of-the-endogenous-grid-method",
    ),
    pytest.param(
        "cons_savings_iid",
        "𝑑𝑢.method : !closed_form\n",
        "representation-source",
        "𝑑𝑢",
        2,  # the entry, the one line after `@methods`
        ("complete authored expression", "supplies none"),
        id="closed-form-at-a-function-defined-as-a-derivative",
    ),
    # a grid beside an authored table evaluated at an expression of the
    # task's coordinate, whose knots are points of that expression and not
    # of the coordinate the grid discretizes
    pytest.param(
        "perfect_foresight",
        "K : ℝ × ℝ × ℝ\nY : ℝ × ℝ × ℝ\nKN : ℝ × ℝ × ℝ\n[id=dcsn_to_arvl] {\n"
        "    W = evaluate(K, Y, R*k/Γ + 1)    :: [id=table]\n}\n"
        "dcsn_to_arvl.table.evaluate.method : !Linear\n"
        "dcsn_to_arvl.table.evaluate.grid : !Cartesian(k=KN)\n",
        "representation-source",
        "dcsn_to_arvl.table.evaluate",
        9,  # the grid entry, after three declarations, the block and the method entry
        ("is evaluated at `R*k/Γ + 1`", "!Cartesian(k=KN) discretizes (k)"),
        id="cartesian-grid-beside-a-table-read-at-an-expression",
    ),
    pytest.param(
        "perfect_foresight",
        "K : ℝ × ℝ × ℝ\nY : ℝ × ℝ × ℝ\nP : ℝ × ℝ × ℝ\n[id=dcsn_to_arvl] {\n"
        "    W = evaluate(K, Y, R*k/Γ + 1)    :: [id=table]\n}\n"
        "dcsn_to_arvl.table.evaluate.method : !Linear\n"
        "dcsn_to_arvl.table.evaluate.grid : !Points(nodes=P)\n",
        "representation-source",
        "dcsn_to_arvl.table.evaluate",
        9,  # the grid entry, after three declarations, the block and the method entry
        ("is evaluated at `R*k/Γ + 1`", "!Points(nodes=P) discretizes (k)"),
        id="points-grid-beside-a-table-read-at-an-expression",
    ),
    pytest.param(
        "two_state_grid_stage",
        "MN : ℝ × ℝ\nZN : ℝ × ℝ\nK2 : X2 × X2 × X2 × X2\nY2 : ℝ × ℝ × ℝ × ℝ\n"
        "[id=cntn_to_dcsn] {\n    W = evaluate(K2, Y2, (z, m))    :: [id=table]\n}\n"
        "cntn_to_dcsn.table.evaluate.method : !Linear\n"
        "cntn_to_dcsn.table.evaluate.grid : !Cartesian(m=MN, z=ZN)\n",
        "representation-source",
        "cntn_to_dcsn.table.evaluate",
        10,  # the grid entry, after four declarations, the block and the method entry
        (
            "is evaluated at `(z, m)`",
            "discretizes (m, z)",
            "in the order of the grid's coordinates",
        ),
        id="grid-on-two-coordinates-in-another-order-than-the-table",
    ),
    pytest.param(
        "perfect_foresight",
        "𝑓(x : ℝ₊₊) := log(x)    :: [id=f]\n𝑓.method : !closed_form\n",
        "representation-source",
        "𝑓",
        3,  # the method entry, after the declared function
        ("the declared function '𝑓'", "the call `log(x)` names a function no definition"),
        id="closed-form-at-a-function-that-calls-an-undeclared-function",
    ),
    pytest.param(
        "perfect_foresight",
        "𝑓(x : ℝ₊₊) := f_sym(x)    :: [id=f]\n𝑓.method : !closed_form\n",
        "representation-source",
        "𝑓",
        3,  # the method entry, after the declared function
        ("the declared function '𝑓'", "the call `f_sym(x)` names the unbound function f_sym"),
        id="closed-form-at-a-function-that-calls-an-unbound-function",
    ),
    pytest.param(
        "perfect_foresight",
        "𝑓(x : Xm) := Γ_c(x)    :: [id=f]\n𝑓.method : !closed_form\n",
        "representation-source",
        "𝑓",
        3,  # the method entry, after the declared function
        ("the call `Γ_c(x)` names Γ_c", "whose definition is no expression in closed form"),
        id="closed-form-at-a-function-that-calls-a-correspondence",
    ),
    # the closed form typed at the head of a node and a grid typed at the
    # Evaluation of the node, the two entries one assignment to the function
    # of the node
    pytest.param(
        "perfect_foresight",
        "n : ℕ\nlo : Xm\nhi : Xm\n[id=cntn_to_dcsn] {\n"
        "    W = β*V[>]    :: [id=discounted, !node]\n}\n"
        "cntn_to_dcsn.discounted.method : !closed_form\n"
        "cntn_to_dcsn.discounted.evaluate.grid : !Cartesian(m=(lo, hi, n))\n",
        "grid-coordinate",
        "cntn_to_dcsn.discounted.evaluate",
        9,  # the grid entry, after three declarations, the block and the method entry
        ("!closed_form reads no grid",),
        id="closed-form-at-a-node-with-a-grid-at-its-evaluation",
    ),
    # a grid beside the table of a forward node, which has no Evaluation of
    # its own: the grid discretizes the states of the output perch, (m)
    pytest.param(
        "forward_node_stage",
        "P : ℝ × ℝ × ℝ\narvl_to_dcsn.market_resources.evaluate.method : !Linear\n"
        "arvl_to_dcsn.market_resources.evaluate.grid : !Points(nodes=P)\n",
        "representation-source",
        "arvl_to_dcsn.market_resources.evaluate",
        4,  # the grid entry, after a declaration and the method entry
        ("is evaluated at `k`", "!Points(nodes=P) discretizes (m)"),
        id="grid-beside-the-table-of-a-forward-node",
    ),
    # a representation at an address that names no stored function: a named
    # line not marked `!node`, a line marked `!doc` and a correspondence
    pytest.param(
        "cons_savings_iid",
        "cntn_to_dcsn.value.method : !closed_form\n",
        "method-admission",
        "cntn_to_dcsn.value.method",
        2,  # the entry, the one line after `@methods`
        ("`cntn_to_dcsn.value` is a line not marked `!node`", "at a declared function"),
        id="representation-at-a-line-not-marked-node",
    ),
    pytest.param(
        "perfect_foresight",
        "[id=cntn_to_dcsn] {\n    W = β*V[>]    :: [id=discounted, !doc]\n}\n"
        "cntn_to_dcsn.discounted.method : !Linear\n",
        "method-admission",
        "cntn_to_dcsn.discounted.method",
        5,  # the method entry, after the block
        ("`cntn_to_dcsn.discounted` is a line not marked `!node`",),
        id="representation-at-a-line-marked-doc",
    ),
    pytest.param(
        "perfect_foresight",
        "Γ_c.method : !Linear\n",
        "method-admission",
        # the entry's term address in the constructed term, where the union
        # orders a file-level typing entry after the blocks
        "17",
        2,  # the entry, the one line after `@methods`
        ("`Γ_c` is a correspondence, whose body is a set and not a function",),
        id="representation-at-a-correspondence",
    ),
]


@pytest.mark.parametrize(
    ("stage_name", "entries", "rule", "address", "line", "phrases"), REFUSED_ENTRIES
)
def test_a_typing_entry_that_its_task_cannot_read_is_refused_at_its_line_in_the_addition(
    request, stage_name, entries, rule, address, line, phrases
):
    stage = request.getfixturevalue(stage_name)
    with pytest.raises(ConstructionError) as refused:
        methodize(stage, {"text": f"@methods: {stage.name}\n{entries}", "origin": "entries.bl"})
    error = refused.value
    assert (error.rule, error.address, error.file, error.line) == (
        rule,
        address,
        "entries.bl",
        line,
    )
    assert error.write
    assert [phrase for phrase in phrases if phrase not in error.message] == []
