"""Methods files: the conditions that a solution method adds and the graphs
and equations that it leaves unchanged, the rows of a solution method and the
line marked `!doc` that each replaced line becomes, the union of a stage file
with its additions, and the additions and refusals files of the applications
and of two models written for the tests."""

import functools
import json
from pathlib import Path

import pytest
from application_files import (
    BUFFER_STOCK_FILE,
    BUFFER_STOCK_METHODS,
    BUFFER_STOCK_PENSION_FOLDER,
    CONS_METHODS,
    CORPUS,
    FIXTURES_FOLDER,
    RETIREMENT_CHOICE_PENSION_FOLDER,
    ROOT,
)
from printed_text import parse_card
from stage_builders import differing_graph_triples, stage_addresses, stage_from_text
from stage_graphs import wire_sorts
from stage_texts import (
    addition_of_text,
    buffer_stock_methods_text_with_derivative_lines,
    line_of,
    methods_addition,
)
from two_sets import one_row_by_default

from bellman.refusals import ConstructionError
from bellman.stage import ElaboratedStage, elaborate_stage, load_stage
from bellman.stage.binding_verbs import configure, methodize
from bellman.syntax.lower import parse_with_spans
from bellman.syntax.union import union

# the folder of the additions written for the tests: the refusals files and
# further methods and settings files of the applications and of the
# buffer-stock stage of the folder `tests/fixtures`, and the stage files and
# additions of two models written for the tests
ADDITIONS = ROOT / "packages/bellman/tests/additions"


# the folder of a retirement choice, a model written for the tests, with an
# addition that adds a pension balance and two builders
RETIREMENT_WITH_PENSION_FOLDER = ROOT / RETIREMENT_CHOICE_PENSION_FOLDER


# the durables stage `Port2`, whose decision builder takes `!valuemax`
PORT2_FILE = "applications/durables/declaration/stages/Port2/Port2.bl"


@functools.cache
def recorded_runs():
    """The runs that `additions/expected.json` records, one for each stage file
    and the additions read into it, each under the name of its model folder."""
    return json.loads((ADDITIONS / "expected.json").read_text(encoding="utf-8"))


def run_id(run):
    """The id of a recorded run: the name of its model folder, the stage's
    name and the additions in the order read."""
    additions = " + ".join(Path(addition).name for addition in run["additions"])
    return f"{run['model_folder']}: {Path(run['stage']).stem}: {additions}"


def pytest_generate_tests(metafunc):
    """Gives a test that reads `run` one row for each recorded run, the run of
    the consumption stage in the default set, the rest in the complete set."""
    # the file of the runs is read when pytest collects the tests, and not
    # when it imports this module
    if "run" in metafunc.fixturenames:
        runs = recorded_runs()
        default = next(run for run in runs if run["stage"] == CORPUS["cons"])
        metafunc.parametrize("run", one_row_by_default(runs, default=default), ids=run_id)


def application_stage_file(stage_path):
    """The stage file `<application>/<stage>/<file>` of an application."""
    application, key, name = stage_path.split("/")
    return ROOT / "applications" / application / "declaration/stages" / key / name


@pytest.fixture(scope="module")
def stage_with_additions():
    """`stage_with_additions(path, additions)`: the stage of the stage file at
    `path` with the additions read in order, made once for each pair."""

    @functools.cache
    def read(path, additions=()):
        return elaborate_stage(load_stage(path, list(additions)))

    return read


# The methodized stage: its entries, conditions, card sections, rows,
# signatures, initial diagrams, derivative lines and graphs


@pytest.fixture(scope="module")
def cons_with_egm(cons):
    """`cons` with `!egm` and a handler typed on its policy builder, and no
    lines of the method."""
    return methodize(
        cons, methods_addition("cons", "policy.method : !egm", 'policy.handler : "test:egm"')
    )


@pytest.fixture(scope="module")
def cons_obs_with_egm(cons_obs):
    """`cons_obs` with `!egm`, its handler and its grid typed on its policy
    builder, whose block writes the grid line."""
    return methodize(
        cons_obs,
        methods_addition(
            "cons_obs",
            "a_min : ℝ₊",
            "a_max : ℝ₊",
            "n_a : ℕ",
            "policy.method : !egm",
            'policy.handler : "cons-port:egm"',
            "policy.grid : !Cartesian(a=(a_min, a_max, n_a))",
        ),
    )


@pytest.fixture(scope="module")
def port_with_egm(port):
    """The portfolio stage `port` with `!egm` typed on its policy builder,
    whose block writes the maximization and none of the lines of the method."""
    return methodize(port, methods_addition("port", "policy.method : !egm"))


@pytest.mark.parametrize(
    "stage_name, methodized_name",
    [
        pytest.param("cons", "cons_with_egm", id="cons"),
        pytest.param(
            "cons_obs", "cons_obs_with_egm", id="cons_obs-whose-policy-writes-the-grid-line"
        ),
        pytest.param(
            "port", "port_with_egm", id="port-whose-policy-writes-none-of-the-lines-of-egm"
        ),
    ],
)
def test_egm_on_the_policy_builder_adds_the_condition_euler_eligibility_and_no_other(
    request, stage_name, methodized_name
):
    stage = request.getfixturevalue(stage_name)
    methodized = request.getfixturevalue(methodized_name)
    conditions = [item.condition for item in methodized.obligations()]
    # the position of the condition of the method in the list is not
    # compared, since the conditions on the variables that the stage takes in
    # at its continuation perch are listed after the conditions of a method
    assert [name for name in conditions if name != "euler-eligibility"] == [
        item.condition for item in stage.obligations()
    ]
    assert conditions.count("euler-eligibility") == 1


def test_a_quadrature_typed_at_an_expectation_adds_no_condition(port, port_with_one_node_count):
    quadrature = port_with_one_node_count
    assert quadrature.obligations() == port.obligations()


def test_egm_adds_its_condition_and_its_section_to_the_policy_card_of_cons_obs(
    cons_obs, cons_obs_with_egm
):
    before = parse_card(str(cons_obs.builder.policy))
    after = parse_card(str(cons_obs_with_egm.builder.policy))
    assert after["sections"]["Operations"] == before["sections"]["Operations"]
    held = before["sections"]["Conditions"]
    assert after["sections"]["Conditions"][: len(held)] == held
    assert "euler-eligibility" in "".join(after["sections"]["Conditions"][len(held) :])
    last = before["order"].index("Conditions") + 1
    assert after["order"] == before["order"][:last] + ["Method"] + before["order"][last:]
    assert "!Cartesian(a=(a_min, a_max, n_a))" in "".join(after["sections"]["Method"])


def test_egm_on_a_policy_block_that_writes_none_of_its_lines_keeps_the_rows_of_the_policy_builder(
    port, port_with_egm
):
    methodized = port_with_egm
    assert str(methodized.methods["policy"]) == "!egm"
    assert list(methodized.builder.policy.list()) == list(port.builder.policy.list())


# a solution method typed on a builder with no rows of its own, with its grid
# where the method needs one, and a representation typed at the Evaluation of
# the decision builder
METHODS_AND_REPRESENTATIONS = {
    "egm-on-the-policy-builder": ("policy", "egm", "Linear"),
    "valuemax-on-the-decision-builder": ("cntn_to_dcsn", "valuemax", "pchip"),
}


@pytest.fixture(scope="module")
def cons_with_methods(cons):
    """`cons_with_methods(methods)`: the settingized version of `cons` with
    `METHODS_AND_REPRESENTATIONS[methods]` typed, made once for each key."""

    @functools.cache
    def settingized_version(methods):
        target, solver, representation = METHODS_AND_REPRESENTATIONS[methods]
        grid = (
            "a_min : ℝ₊\na_max : ℝ₊\nn_a : ℕ\npolicy.grid : !Cartesian(a=(a_min, a_max, n_a))\n"
            if solver == "egm"
            else ""
        )
        text = (
            f"@methods: cons\n{target}.method : !{solver}\n{grid}"
            "m_min : ℝ₊\nm_max : ℝ₊\nn_m : ℕ\n"
            f"cntn_to_dcsn.evaluate.method : !{representation}\n"
            "cntn_to_dcsn.evaluate.grid : !Cartesian(m_d=(m_min, m_max, n_m))\n"
        )
        settings = {"n_m": 8, "m_min": 0.1, "m_max": 10.0, "n_a": 8, "a_min": 0.1, "a_max": 10.0}
        methodized = methodize(cons, {"text": text, "origin": "cons.methods.bl"})
        return configure(methodized, {"settings": settings})

    return settingized_version


@pytest.mark.parametrize("methods", list(METHODS_AND_REPRESENTATIONS))
def test_a_solution_method_and_a_representation_leave_the_graphs_of_the_stage_unchanged(
    cons, cons_with_methods, methods
):
    version = cons_with_methods(methods)
    assert differing_graph_triples(version, cons) == []


@pytest.mark.parametrize("kind", ["Pullback", "Aggregation", "Evaluation"])
@pytest.mark.parametrize("methods", list(METHODS_AND_REPRESENTATIONS))
def test_a_solution_method_and_a_representation_keep_the_equation_and_types_of_each_primitive(
    cons, cons_with_methods, methods, kind
):
    version = cons_with_methods(methods)
    before = cons.builder.bwd["cntn_to_dcsn", kind].math
    after = version.builder.bwd["cntn_to_dcsn", kind].math
    assert after.expression == before.expression
    assert tuple(w.mathematical_type for w in after.inputs + after.outputs) == tuple(
        w.mathematical_type for w in before.inputs + before.outputs
    )


@pytest.mark.parametrize(
    "methods, conditions",
    [
        ("egm-on-the-policy-builder", ["euler-eligibility", "evaluation-domain"]),
        ("valuemax-on-the-decision-builder", ["evaluation-domain"]),
    ],
    ids=("egm-on-the-policy-builder", "valuemax-on-the-decision-builder"),
)
def test_a_solution_method_and_a_representation_add_their_conditions_and_no_other(
    cons, cons_with_methods, methods, conditions
):
    held = [item.condition for item in cons_with_methods(methods).obligations()]
    # the position of the added conditions among those of the stage file is
    # not compared, since the conditions on the variables that the stage takes
    # in at its continuation perch are listed after the conditions of a method
    assert [name for name in held if name not in conditions] == [
        item.condition for item in cons.obligations()
    ]
    assert [name for name in held if name in conditions] == conditions


# the entries and the lines of an addition to the buffer-stock stage of the
# folder `tests/fixtures`, with the declarations of the settings that its
# grids read
BUFFER_STOCK_ADDITION = """@methods: buffer_stock
n_ψ_nodes : ℕ
n_ξ_nodes : ℕ
a_min : ℝ₊
a_max : ℝ₊
n_a : ℕ
k_min : ℝ₊
k_max : ℝ₊
n_k : ℕ

[id=policy, policy.method : !egm | policy.grid : !Cartesian(a=(a_min, a_max, n_a))
    | evaluate.method : !Linear] {
    c[>] = 𝑑𝑢𝑖𝑛𝑣(β*D_{a}V[>])       :: [id=InvEuler]
    m[>] = a + c[>]                 :: [id=g_cntn_to_dcsn]
    c[~] = c[>]                     :: [id=cons_choice]
}

[id=cntn_to_dcsn] {
    D_{m}V = 𝑑𝑢(c)                                  :: [id=marginal]
}

[id=dcsn_to_arvl
    | E_ψ_ξ.method : !gauss_hermite(n_ψ=n_ψ_nodes, n_ξ=n_ξ_nodes)
    | evaluate.method : !Linear
    | evaluate.grid : !Cartesian(k=(k_min, k_max, n_k))] {
    D_{k}V[<] = E_{ψ,ξ}(R * (Γ*ψ)^(-ρ) * D_{m}V)    :: [id=marginal]
}
"""


@pytest.fixture(scope="module")
def buffer_stock(buffer_stock_without_derivative_lines):
    """The buffer-stock stage without the derivative lines of its stage file,
    which the additions of this module write."""
    return buffer_stock_without_derivative_lines


@pytest.fixture(scope="module")
def buffer_stock_with_egm(buffer_stock):
    """The buffer-stock stage with `BUFFER_STOCK_ADDITION`."""
    return methodize(buffer_stock, addition_of_text(BUFFER_STOCK_ADDITION))


def test_the_buffer_stock_addition_binds_each_entry_at_its_task_with_its_components(
    buffer_stock_with_egm,
):
    stage = buffer_stock_with_egm
    assert list(stage.methods) == [
        "dcsn_to_arvl.E_ψ_ξ",
        "dcsn_to_arvl.evaluate",
        "policy",
        "policy.evaluate",
    ]
    assert str(stage.methods["policy"]) == "!egm   !Cartesian(a=(a_min, a_max, n_a))"
    assert (
        str(stage.methods["dcsn_to_arvl.E_ψ_ξ"]) == "!gauss_hermite(n_ψ=n_ψ_nodes, n_ξ=n_ξ_nodes)"
    )
    assert str(stage.methods["dcsn_to_arvl.evaluate"]) == (
        "!Linear   !Cartesian(k=(k_min, k_max, n_k))"
    )
    assert str(stage.methods["policy.evaluate"]) == "!Linear"


def test_a_quadrature_typed_at_the_operator_of_a_block_is_held_by_its_box_and_its_builder(
    buffer_stock_with_egm,
):
    arrival = buffer_stock_with_egm.builder["dcsn", "arvl"]
    expectation = arrival.primitives["value:Expectation:1"]
    assert list(expectation.methods) == ["dcsn_to_arvl.E_ψ_ξ"]
    assert list(arrival.methods) == ["dcsn_to_arvl.E_ψ_ξ", "dcsn_to_arvl.evaluate"]


def test_the_policy_signature_prints_the_typed_components_of_the_methods_file(
    buffer_stock, buffer_stock_with_egm
):
    printed = str(buffer_stock_with_egm.builder.policy.signature()).splitlines()
    assert printed[-2:] == [
        "method     !egm",
        "grid       !Cartesian(a=(a_min, a_max, n_a))",
    ]
    assert "method" not in str(buffer_stock.builder.policy.signature())


def test_the_lines_of_egm_are_the_rows_of_the_policy_builder_and_the_maximization_a_doc_line(
    buffer_stock, buffer_stock_with_egm
):
    stage = buffer_stock_with_egm
    # the candidate line `c[>] = …` is an alias and forms no row of its own:
    # the package substitutes it into the row of the line `m[>] = a + c[>]`,
    # so the three lines of the method form two rows and the Evaluation
    assert [key for key in stage.builder.policy.list()] == [
        "g_cntn_to_dcsn:Aggregation",
        "cons_choice:Pullback",
        "Evaluation",
    ]
    assert [key for key in buffer_stock.builder.policy.list()] == [
        "Pullback",
        "optimality:Aggregation",
        "optimality:Argmax",
        "Evaluation",
    ]
    (line,) = (
        held.record
        for held in stage.definitions.values()
        if held.record.address == "policy.optimality"
    )
    assert "!doc" in line.tags
    assert [
        item.condition for item in stage.obligations() if item.condition == "euler-eligibility"
    ]


def test_the_initial_diagram_holds_the_names_of_the_methods_file_as_auxiliary_wires(
    buffer_stock_methodized, read_only_stage_from_file
):
    names = ("buffer_stock:cntn:c", "buffer_stock:cntn:m")
    # the methodized stage is compared with the symbolic stage of its own
    # stage file, which reads no methods file
    roles = [
        {
            str(sort.identity): sort.role
            for sort in wire_sorts(stage.initial.backward.primitives.graph)
            if str(sort.identity) in names
        }
        for stage in (buffer_stock_methodized, read_only_stage_from_file(BUFFER_STOCK_FILE))
    ]
    assert roles == [dict.fromkeys(names, "aux"), {}]


def test_no_reading_of_a_methodized_stage_builds_a_second_stage(buffer_stock, monkeypatch):
    # the claim concerns the first computation of each answer, and a shared
    # stage keeps the answers that earlier tests computed, so this test
    # methodizes a stage version of its own
    methods_text = buffer_stock_methods_text_with_derivative_lines()
    stage = methodize(buffer_stock, addition_of_text(methods_text, BUFFER_STOCK_METHODS))
    built = []
    constructor = ElaboratedStage.__post_init__
    monkeypatch.setattr(
        ElaboratedStage, "__post_init__", lambda version: built.append(constructor(version))
    )
    stage.view()
    stage.math
    for perch in (stage.arvl, stage.dcsn, stage.cntn):
        # the listing gives a status to each variable that has a function
        for name in [name for name, (_, status) in perch.list().items() if status]:
            perch[name].func.math
    assert built == []


def test_an_appended_derivative_line_stands_in_the_decision_builder_of_the_methodized_stage(
    buffer_stock, buffer_stock_with_egm
):
    methodized = buffer_stock_with_egm.builder["cntn", "dcsn"]
    declared = buffer_stock.builder["cntn", "dcsn"]
    assert [key for key in methodized.list()] == ["Pullback", "Aggregation", "Evaluation"]
    assert "D_{m}𝑉∼(m) = 𝑑𝑢(𝑐∼(m))" in str(methodized.math)
    assert [key for key in declared.list()] == ["Pullback", "Aggregation", "Evaluation"]
    assert "D_{m}𝑉(m)" not in str(declared.math)


def test_a_block_of_the_initial_diagram_lists_the_derivative_line_an_addition_appends(
    buffer_stock,
):
    methods_text = buffer_stock_methods_text_with_derivative_lines()
    stage = methodize(buffer_stock, addition_of_text(methods_text, BUFFER_STOCK_METHODS))
    block = stage.initial.backward["cntn_to_dcsn"]
    assert list(block.list().names) == [
        "cntn_to_dcsn.value",
        "cntn_to_dcsn.minimum_human_wealth",
        "cntn_to_dcsn.marginal",
    ]
    number = line_of(methods_text, "D_{m}V = 𝑑𝑢(c)")
    appended = f"Source  methods.bl\n  {number}  D_{{m}}V = 𝑑𝑢(c)"
    assert appended in str(block["marginal"].math)
    card = str(block.math)
    # the value line stands on line 35 of buffer_stock.bl
    assert "Source  buffer_stock.bl\n  35  V = 𝑢(c) + β*V[>]" in card and appended in card


# the entries and the derivative line of the addition to the durables stage
# `Port2`, whose decision builder takes `!valuemax` and gains a derivative line
PORT2_ADDITION = """@methods: Port2
n_Ψ_nodes : ℕ
n_θ_nodes : ℕ
k_min : ℝ₊
k_max : ℝ₊
n_k : ℕ

[id=cntn_to_dcsn] {
    D_{k_d}V = E_{Ψ,θ}(D_{m_next}V[>]*(ς*Ψ + (1-ς)*R))   :: [id=marginal]
}

cntn_to_dcsn.method : !valuemax
cntn_to_dcsn.handler : "cons-port:share_search"
cntn_to_dcsn.grid : !Cartesian(k_d=(k_min, k_max, n_k, !expmult))
cntn_to_dcsn.value.E_Ψ_θ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)
cntn_to_dcsn.marginal.E_Ψ_θ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)
cntn_to_dcsn.evaluate[V].method : !Linear
cntn_to_dcsn.evaluate[V].grid : !Cartesian(k_d=(k_min, k_max, n_k, !expmult))
"""


@pytest.fixture(scope="module")
def port2():
    """The durables stage `Port2`."""
    return stage_from_text((ROOT / PORT2_FILE).read_text(encoding="utf-8"), PORT2_FILE)


def test_valuemax_with_no_rows_leaves_the_rows_of_the_decision_builder_unchanged(port2):
    methodized = methodize(port2, addition_of_text(PORT2_ADDITION, "methods.Port2.bl"))
    assert str(methodized.methods["cntn_to_dcsn"]) == (
        '!valuemax   !Cartesian(k_d=(k_min, k_max, n_k, !expmult))   "cons-port:share_search"'
    )
    assert list(methodized.builder["cntn", "dcsn"].list()) == list(
        port2.builder["cntn", "dcsn"].list()
    )


# The union of a stage file with its additions, and the additions written for
# the tests


def test_an_addition_read_into_one_stage_file_under_two_spellings_of_its_path_binds_alike():
    # an addition's lines record the positions of their own file and not the
    # path of the stage file
    folder = ROOT / FIXTURES_FOLDER
    plain, roundabout = folder / "cons.bl", folder / ".." / folder.name / "cons.bl"
    stages = [
        methodize(elaborate_stage(load_stage(str(path))), str(CONS_METHODS))
        for path in (plain, roundabout)
    ]
    assert stages[0].provenance["origin"] != stages[1].provenance["origin"]
    assert str(stages[0].methods) == str(stages[1].methods)
    assert str(stages[0].builder.policy.math) == str(stages[1].builder.policy.math)


def test_the_additions_of_a_recorded_run_create_the_tasks_that_the_run_records(
    stage_with_additions, run
):
    source = ROOT / run["stage"]
    stage = stage_with_additions(source, tuple(ROOT / name for name in run["additions"]))
    alone = stage_with_additions(source)
    assert "additions" in stage.provenance and "additions" not in alone.provenance
    found, before = stage_addresses(stage), stage_addresses(alone)
    assert sorted(set(found) - set(before)) == sorted(run["created"])
    assert len(found) == run["tasks"]


# the refusals file of each application: its stage, the rule under which its
# first refusal stands, the words of the refusal, and the file whose position
# the refusal names beside the refused item's own; `benhabib-2019` holds the
# model of Benhabib, Bisin and Luo (2019), and `cagetti-denardi-2006` the
# model of Cagetti and De Nardi (2006)
APPLICATION_REFUSALS = [
    (
        "benhabib-2019",
        "benhabib-2019/benhabib_bellman/benhabib_bellman.bl",
        "declared-twice",
        ("`method : !egm`", "`policy.method : !valuemax`"),
        "refusals.bl",
    ),
    (
        "cagetti-denardi-2006",
        "cagetti-denardi-2006/retiree/retiree.bl",
        "type-conflict",
        ("'V'", "`ℝ @ !vlu`", "`ℝ₊ @ !vlu`"),
        "retiree.bl",
    ),
    ("cons-port", "cons-port/cons/cons.bl", "declared-twice", ("'Xa'",), "cons.bl"),
    (
        "consumption-savings-iid",
        "consumption-savings-iid/cons_savings_iid/cons_savings_iid.bl",
        "declared-twice",
        ("'𝑑𝑢𝑖𝑛𝑣'",),
        "cons_savings_iid.bl",
    ),
    (
        "durables",
        "durables/tenure/tenure.bl",
        "type-conflict",
        ("'a_d'", "`ℝ₊`", "`ℝ₊₊`"),
        "tenure.bl",
    ),
    (
        "epstein-zin-savings",
        "epstein-zin-savings/ez_savings/ez_savings.bl",
        "label-not-in-parent",
        ("`policy.evaluate.method`", "'cntn_to_dcsn'", "'policy'"),
        "ez_savings.bl",
    ),
    (
        "housing-frictions",
        "housing-frictions/house_choice/house_choice.bl",
        "declared-twice",
        ("'choice'", "'policy'"),
        "house_choice.bl",
    ),
    (
        "housing-owner",
        "housing-owner/consumption_choice/consumption_choice.bl",
        "label-not-in-parent",
        ("`cntn_to_dcsn.evaluate[D_{w_d}(V)].method`", "'policy'"),
        "consumption_choice.bl",
    ),
    (
        "housing-renting",
        "housing-renting/tenure_choice/tenure_choice.bl",
        "declared-twice",
        ("'value'", "'dcsn_to_arvl'"),
        "tenure_choice.bl",
    ),
    (
        "pension-retirement",
        "pension-retirement/worker_saving/worker_saving.bl",
        "type-conflict",
        ("'c_p'", "`ℝ₊ @ !ctrl`", "`ℝ₊₊ @ !ctrl`"),
        "worker_saving.bl",
    ),
    (
        "portfolio-choice",
        "portfolio-choice/cons/cons.bl",
        "declared-twice",
        (
            "`grid`",
            "`grid : !Cartesian(a=(a_min, a_max, n_a))`",
            "`policy.grid : !Cartesian(a=(m_min, m_max, n_m))`",
        ),
        "refusals.bl",
    ),
    (
        "retirement-choice",
        "retirement-choice/ret_choice/ret_choice.bl",
        "label-not-in-parent",
        ("`policy.evaluate.method`", "'dcsn_to_arvl'"),
        "ret_choice.bl",
    ),
    (
        "smooth-ambiguity-savings",
        "smooth-ambiguity-savings/sa_savings/sa_savings.bl",
        "type-conflict",
        ("'V[>]'", "`ℝ₊₊ @ !vlu`", "`ℝ @ !vlu`"),
        "sa_savings.bl",
    ),
]


@pytest.mark.parametrize(
    "application, stage_path, rule, words, other",
    APPLICATION_REFUSALS,
    ids=[row[0] for row in APPLICATION_REFUSALS],
)
def test_the_refusals_file_of_an_application_is_refused_naming_both_positions(
    application, stage_path, rule, words, other
):
    with pytest.raises(ConstructionError) as refused:
        elaborate_stage(
            load_stage(
                application_stage_file(stage_path), [ADDITIONS / application / "refusals.bl"]
            )
        )
    error = refused.value
    assert error.rule == rule
    assert Path(error.file).name == "refusals.bl" and error.line is not None
    assert [word for word in words if word not in error.message] == []
    assert f"{other}:" in error.message


def test_two_additions_read_in_order_form_the_union_with_one_file_holding_both():
    stage = (
        ROOT
        / "applications/consumption-savings-iid/declaration/stages"
        / "cons_savings_iid/cons_savings_iid.bl"
    )
    first = ADDITIONS / "consumption-savings-iid/methods.bl"
    second = ADDITIONS / "consumption-savings-iid/methods.additions.bl"
    parsed = parse_with_spans(stage.read_text(encoding="utf-8"), str(stage))
    two = union(
        parsed,
        [
            parse_with_spans(first.read_text(encoding="utf-8"), str(first)),
            parse_with_spans(second.read_text(encoding="utf-8"), str(second)),
        ],
    )
    # one file holding both additions, the second's line `@methods:` left out
    both = first.read_text(encoding="utf-8") + "".join(
        line
        for line in second.read_text(encoding="utf-8").splitlines(keepends=True)
        if not line.startswith("@methods:")
    )
    one = union(parsed, [parse_with_spans(both, "both.bl")])
    assert two.term == one.term
    assert {span.file for span in two.spans.values()} == {str(stage), str(first), str(second)}


def test_a_third_addition_that_types_the_policy_method_again_is_refused_at_its_line():
    folder = ROOT / BUFFER_STOCK_PENSION_FOLDER
    with pytest.raises(ConstructionError) as refused:
        elaborate_stage(
            load_stage(
                folder / "stage/buffer_stock.bl",
                [
                    folder / "additions/pension.bl",
                    folder / "additions/egm.bl",
                    folder / "additions/conflict_slot.bl",
                ],
            )
        )
    error = refused.value
    # the conflicting line is the second item of its file, on its seventh line
    assert (error.rule, error.address, Path(error.file).name) == (
        "declared-twice",
        "2",
        "conflict_slot.bl",
    )
    assert error.line == 7
    phrases = ("egm.bl:", "`policy.method : !egm`", "`policy.method : !valuemax`")
    assert [phrase for phrase in phrases if phrase not in error.message] == []


@pytest.fixture(scope="module")
def retirement_with_pension(stage_with_additions):
    """The retirement choice in `RETIREMENT_WITH_PENSION_FOLDER` with the
    addition `pension_choice.bl`."""
    return stage_with_additions(
        RETIREMENT_WITH_PENSION_FOLDER / "stage/choice.bl",
        (RETIREMENT_WITH_PENSION_FOLDER / "additions/pension_choice.bl",),
    )


def test_an_addition_adds_its_balance_to_the_domain_of_a_branching_block_and_its_branches(
    retirement_with_pension,
):
    signature = str(retirement_with_pension.builder["dcsn", "cntn"].signature())
    assert signature.count("finite measure on ℝ₊ × Xp") == 3


def test_the_two_builders_that_an_addition_adds_whole_are_blocks_of_the_initial_diagrams(
    retirement_with_pension,
):
    pension = retirement_with_pension
    assert list(pension.initial.backward["dcsn_to_arvl"].list().names) == [
        "dcsn_to_arvl.survival_value",
        "dcsn_to_arvl.marginal_assets",
        "dcsn_to_arvl.marginal_pension",
    ]
    assert list(pension.initial.forward["arvl_to_dcsn"].list().names) == [
        "arvl_to_dcsn.assets",
        "arvl_to_dcsn.pension",
    ]
