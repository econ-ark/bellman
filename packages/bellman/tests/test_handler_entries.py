"""The read `handlers()` of the builders of a stage, of one builders graph,
of one builder and of one operator: the handler entries of a methods file,
each as a row of its task and its handler; and the warning for a handler
entry inside the task of another handler."""

import warnings

import pytest
from application_files import BUFFER_STOCK_DECLARATION, CONS_PORT, ROOT
from stage_builders import methodized_by
from two_sets import one_row_by_default

from bellman.stage import Stage, elaborate_stage, load_stage

PORT = CONS_PORT / "stages/port/port.bl"
PORT_CALIBRATION = CONS_PORT / "calibration/portfolio.yml"
BUFFER_STOCK = ROOT / BUFFER_STOCK_DECLARATION


def methodized(stage_file, calibration, entries):
    """The stage of `stage_file` with the parameters of `calibration` and the
    methods text `entries` bound."""
    stage = Stage(load_stage(str(stage_file)))
    stage.bind(str(calibration))
    stage.bind({"text": entries, "origin": "methods.bl"})
    return stage.methodized


def listed(rows):
    """The rows of a listing of `handlers()` as `(task, handler)` pairs."""
    return [(row["task"], row["handler"]) for row in rows]


@pytest.fixture(scope="module")
def port_with_three_handlers():
    """The portfolio stage `port` of the cons-port application, with a handler
    at two backward tasks and at the forward builder."""
    return methodized(
        PORT,
        PORT_CALIBRATION,
        "@methods: port\n"
        'policy.handler : "example:policy"\n'
        'cntn_to_dcsn.E_Ψ_θ.handler : "example:quadrature"\n'
        'dcsn_to_cntn.handler : "example:forward"\n',
    )


def test_the_builders_list_each_task_with_a_handler_in_both_builders_graphs(
    port_with_three_handlers,
):
    assert listed(port_with_three_handlers.builder.handlers()) == [
        ("cntn_to_dcsn.E_Ψ_θ", "example:quadrature"),
        ("policy", "example:policy"),
        ("dcsn_to_cntn", "example:forward"),
    ]


def test_a_row_of_handlers_answers_its_former_key_with_one_warning(port_with_three_handlers):
    row = port_with_three_handlers.builder.handlers()[0]
    with pytest.warns(FutureWarning) as caught:
        former = row["place"]
    assert [str(warning.message) for warning in caught] == [
        "the key 'place' of this row is a former name, which a later release removes; write 'task'"
    ]
    assert former == row["task"] and list(row) == ["task", "handler"]


def test_one_builder_lists_only_the_handlers_named_at_it_and_inside_it(
    port_with_three_handlers,
):
    builder = port_with_three_handlers.builder
    assert listed(builder["policy"].handlers()) == [("policy", "example:policy")]
    assert listed(builder["cntn_to_dcsn"].handlers()) == [
        ("cntn_to_dcsn.E_Ψ_θ", "example:quadrature")
    ]


def test_an_operator_with_no_entry_answers_the_handler_at_the_nearest_task_around_it(
    port_with_three_handlers,
):
    expectation = port_with_three_handlers.builder["policy"]["objective:Expectation:1"]
    assert listed(expectation.handlers()) == [("policy", "example:policy")]


def test_a_handler_at_an_address_without_a_builder_is_listed_at_each_builder_holding_its_boxes():
    stage = methodized(PORT, PORT_CALIBRATION, '@methods: port\nE_Ψ_θ.handler : "example:q"\n')
    assert listed(stage.builder["cntn_to_dcsn"].handlers()) == [("E_Ψ_θ", "example:q")]
    assert listed(stage.builder["policy"].handlers()) == [("E_Ψ_θ", "example:q")]
    assert listed(stage.builder.handlers()) == [("E_Ψ_θ", "example:q")]


def test_a_handler_named_at_a_definition_is_listed_at_no_piece_of_the_builders():
    stage = methodized(PORT, PORT_CALIBRATION, '@methods: port\nΓ_ς.handler : "example:f"\n')
    assert stage.methods["Γ_ς"].handler == "example:f"
    assert listed(stage.builder.handlers()) == []


def test_an_operation_realizing_two_lines_answers_one_row_for_the_handler_of_each_line():
    stage = methodized(
        BUFFER_STOCK / "stages/buffer_stock/buffer_stock.bl",
        BUFFER_STOCK / "calibration/buffer_stock.yml",
        "@methods: buffer_stock\n"
        'cntn_to_dcsn.value.handler : "example:value"\n'
        'cntn_to_dcsn.minimum_human_wealth.handler : "example:bound"\n',
    )
    aggregation = stage.builder.bwd.primitives["cntn_to_dcsn:Aggregation"]
    assert listed(aggregation.handlers()) == [
        ("cntn_to_dcsn.value", "example:value"),
        ("cntn_to_dcsn.minimum_human_wealth", "example:bound"),
    ]


# --- a handler entry inside the task of another handler ---

NESTED = (
    "@methods: port\n"
    'policy.handler : "example:policy"\n'
    'policy.E_Ψ_θ.handler : "example:quadrature"\n'
)


@pytest.fixture(scope="module")
def port_with_a_nested_handler():
    """The portfolio stage with a handler inside the task of a handler,
    and the warnings of the call that bound the two entries."""
    with warnings.catch_warnings(record=True) as warned:
        warnings.simplefilter("always")
        stage = methodized(PORT, PORT_CALIBRATION, NESTED)
    return stage, warned


@pytest.mark.parametrize(
    "case",
    one_row_by_default(
        [
            (
                "cntn_to_dcsn",
                "cntn_to_dcsn.first",
                "cntn_to_dcsn.first.handler",
                'cntn_to_dcsn.handler : "outer"\ncntn_to_dcsn.first.handler : "inner"',
            ),
            (
                "cntn_to_dcsn",
                "cntn_to_dcsn.first",
                "cntn_to_dcsn.first.handler",
                'cntn_to_dcsn.first.handler : "inner"\ncntn_to_dcsn.handler : "outer"',
            ),
            (
                "cntn_to_dcsn",
                "E_y_z",
                "14",
                'cntn_to_dcsn.handler : "outer"\nE_y_z.handler : "inner"',
            ),
            (
                "cntn_to_dcsn.first",
                "cntn_to_dcsn.first.E_y_z",
                "cntn_to_dcsn.first.E_y_z.handler",
                'cntn_to_dcsn.first.handler : "outer"\ncntn_to_dcsn.first.E_y_z.handler : "inner"',
            ),
            (
                "cntn_to_dcsn.first",
                "cntn_to_dcsn.first.evaluate",
                "cntn_to_dcsn.first.evaluate.handler",
                'cntn_to_dcsn.first.handler : "outer"\n'
                'cntn_to_dcsn.first.evaluate.handler : "inner"',
            ),
            (
                "cntn_to_dcsn",
                "cntn_to_dcsn.evaluate[V]",
                "cntn_to_dcsn.evaluate[V].handler",
                'cntn_to_dcsn.handler : "outer"\ncntn_to_dcsn.evaluate[V].handler : "inner"',
            ),
            (
                "policy.objective",
                "policy.objective.E_y_z",
                "policy.objective.E_y_z.handler",
                'policy.objective.handler : "outer"\npolicy.objective.E_y_z.handler : "inner"',
            ),
        ]
    ),
    ids=[
        "builder before node",
        "node before builder",
        "unqualified expectation",
        "expectation inside node",
        "evaluation inside node",
        "stored object inside builder",
        "expectation inside line",
    ],
)
def test_a_handler_inside_the_task_of_a_handler_binds_with_one_warning_naming_both_entries(
    two_nodes_stage,
    case,
):
    outer, inner, address, entries = case
    with pytest.warns(UserWarning) as warned:
        methodized_by(two_nodes_stage, entries)
    (warning,) = warned
    text = str(warning.message)
    assert f"(address {address!r})" in text
    assert f"the handler entry at `{inner}` stands inside `{outer}`" in text
    assert f"the handler at `{outer}` computes everything inside its task" in text
    assert f"the entry at `{inner}` is kept as written" in text
    assert f"(address '{outer}.handler')" in text.split("outer entry: ")[1]


def test_the_warning_of_a_nested_handler_stands_at_the_line_of_the_call_outside_the_package(
    port_with_a_nested_handler,
):
    _, warned = port_with_a_nested_handler
    (warning,) = warned
    assert warning.category is UserWarning
    assert warning.filename == __file__


def test_a_builder_lists_a_nested_handler_entry_as_written_and_its_operation_answers_it(
    port_with_a_nested_handler,
):
    stage, _ = port_with_a_nested_handler
    policy = stage.builder["policy"]
    assert listed(policy.handlers()) == [
        ("policy", "example:policy"),
        ("policy.E_Ψ_θ", "example:quadrature"),
    ]
    assert listed(policy["objective:Expectation:1"].handlers()) == [
        ("policy.E_Ψ_θ", "example:quadrature")
    ]


def test_a_read_of_a_stage_holding_a_nested_handler_warns_of_nothing(port_with_a_nested_handler):
    stage, _ = port_with_a_nested_handler
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert stage.methods["policy"].handler == "example:policy"
        assert stage.builder.handlers()


def test_the_factory_warns_of_a_nested_handler_where_it_constructs_the_stage():
    record = load_stage(str(PORT), [{"text": NESTED, "origin": "methods.bl"}])
    with pytest.warns(UserWarning, match="stands inside `policy`"):
        elaborate_stage(record)
