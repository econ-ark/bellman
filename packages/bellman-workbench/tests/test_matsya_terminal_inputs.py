"""External terminal continuation inputs of a returned declaration."""

import shutil

import pytest
from workbench_support import ROOT

from bellman_workbench import model, returned


@pytest.mark.parametrize(
    ("application", "inputs"),
    [
        pytest.param("pension-retirement", ("V[>] · terminal",), id="a-value"),
        pytest.param(
            "benhabib-2019", ("V[>] · bequest", "age[>] · bequest"), id="a-value-and-an-age"
        ),
    ],
)
def test_a_constructed_returned_model_lists_only_its_external_terminal_input(
    tmp_path, application, inputs
):
    copy = f"{model.OUTPUT_FOLDER}/{application}"
    shutil.copytree(
        ROOT / f"applications/{application}/declaration",
        tmp_path / copy / "declaration",
    )

    inspection = returned.inspect(model.open_folder(tmp_path), copy)

    assert inspection.shown is not None
    assert inspection.missing == inspection.construction == ()
    assert inspection.terminal_inputs == inputs
