"""A handler entry that names its settings,
`"hark:income"(PermShkCount=n_ψ_nodes)`: the settings read back at the task,
in the table of settings, in a builder's signature and in the listing of
handlers, and the refusals."""

import warnings

import pytest
from application_files import BUFFER_STOCK_DECLARATION, ROOT

from bellman.refusals import ConstructionError
from bellman.stage import Stage, load_stage

DECLARATION = ROOT / BUFFER_STOCK_DECLARATION
STAGE = DECLARATION / "stages/buffer_stock/buffer_stock.bl"
CALIBRATION = DECLARATION / "calibration/buffer_stock.yml"
EXPECTATION = "dcsn_to_arvl.value.E_ψ_ξ"
SOLVER = "hark:BufferStockConsumerType.solve"
INCOME = "hark:construct_lognormal_income_process_unemployment"
DECLARED = (
    "@methods: buffer_stock\n"
    "n_ψ_nodes : ℕ\n"
    "n_ξ_nodes : ℕ\n"
    "policy_interpolation : {linear, cubic}\n"
)
ENTRIES = (
    DECLARED
    + f'policy.handler : "{SOLVER}"(CubicBool=policy_interpolation)\n'
    + f'{EXPECTATION}.handler : "{INCOME}"(PermShkCount=n_ψ_nodes, TranShkCount=n_ξ_nodes)\n'
)
VALUES = {"n_ψ_nodes": 7, "n_ξ_nodes": 5, "policy_interpolation": "linear"}


def buffer_stock_stage(entries, values=None):
    """The buffer-stock stage with its parameters and the methods text
    `entries` bound, and with the settings `values` where they are given."""
    stage = Stage(load_stage(str(STAGE)))
    stage.bind(str(CALIBRATION))
    stage.bind({"text": entries, "origin": "methods.bl"})
    if values is not None:
        stage.bind({"settings": values})
    return stage


@pytest.fixture(scope="module")
def methodized():
    return buffer_stock_stage(ENTRIES).methodized


def test_a_handler_entry_names_its_settings_by_the_argument_names_of_the_program(methodized):
    solver, income = methodized.methods["policy"], methodized.methods[EXPECTATION]
    assert (solver.handler, income.handler) == (SOLVER, INCOME)
    assert solver.handler_setting_names == {"CubicBool": "policy_interpolation"}
    assert income.handler_setting_names == {
        "PermShkCount": "n_ψ_nodes",
        "TranShkCount": "n_ξ_nodes",
    }


def test_the_components_of_the_task_print_the_handler_with_its_settings(methodized):
    assert str(methodized.methods["policy"]) == f'"{SOLVER}"(CubicBool=policy_interpolation)'


def test_the_signature_of_a_builder_prints_its_handler_with_its_settings(methodized):
    lines = str(methodized.builder["policy"].signature()).splitlines()
    # the program and its settings are wider together than a line, so the
    # settings stand below the program
    assert lines[-2:] == [
        f'handler    "{SOLVER}"',
        "           (CubicBool=policy_interpolation)",
    ]


def test_a_row_of_handlers_holds_the_settings_its_entry_names(methodized):
    assert {row["task"]: dict(row["settings"]) for row in methodized.builder.bwd.handlers()} == {
        EXPECTATION: {"PermShkCount": "n_ψ_nodes", "TranShkCount": "n_ξ_nodes"},
        "policy": {"CubicBool": "policy_interpolation"},
    }


def test_the_listing_of_handlers_prints_the_settings_after_each_program(methodized):
    assert str(methodized.builder.bwd.handlers()).splitlines() == [
        "task                      handler",
        f"{EXPECTATION}  {INCOME}(PermShkCount=n_ψ_nodes, TranShkCount=n_ξ_nodes)",
        f"policy                    {SOLVER}(CubicBool=policy_interpolation)",
    ]


def test_the_table_of_settings_names_the_handler_that_reads_each(methodized):
    assert methodized.settings["n_ψ_nodes"].readers == ((EXPECTATION, f'"{INCOME}"', ""),)
    assert methodized.settings["policy_interpolation"].readers == (("policy", f'"{SOLVER}"', ""),)


def test_the_values_of_the_settings_of_a_handler_are_read_back_once_bound():
    settings = buffer_stock_stage(ENTRIES, VALUES).settingized.settings
    assert {name: settings[name].value for name in VALUES} == VALUES


@pytest.mark.parametrize("written", ["7", '"cubic"', "(n_ψ_nodes, n_ξ_nodes)"])
def test_a_value_that_is_no_name_of_a_setting_is_refused(written):
    with pytest.raises(ConstructionError) as refusal:
        buffer_stock_stage(DECLARED + f'policy.handler : "{SOLVER}"(Count={written})\n')
    assert refusal.value.rule == "handler-setting-declared"
    assert "the argument 'Count'" in str(refusal.value)


def test_a_setting_that_no_methods_file_declares_is_refused():
    with pytest.raises(ConstructionError) as refusal:
        buffer_stock_stage(DECLARED + f'policy.handler : "{SOLVER}"(Count=n_missing)\n')
    assert refusal.value.rule == "name-in-scope"
    assert "'n_missing'" in str(refusal.value)


def test_a_word_outside_the_declared_set_is_refused_when_the_settings_are_bound():
    with pytest.raises(ConstructionError) as refusal:
        buffer_stock_stage(ENTRIES, {**VALUES, "policy_interpolation": "quadratic"})
    assert refusal.value.rule == "setting-outside-set"


def test_an_entry_without_settings_binds_as_before_and_warns_of_nothing():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        stage = buffer_stock_stage(
            f'@methods: buffer_stock\npolicy.handler : "{SOLVER}"\n'
        ).methodized
    held = stage.methods["policy"]
    assert (held.handler, held.handler_setting_names, str(held)) == (SOLVER, {}, f'"{SOLVER}"')
