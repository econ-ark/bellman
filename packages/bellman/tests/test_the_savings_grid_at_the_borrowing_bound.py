"""The grid of savings that the file of techniques for the buffer-stock stage
writes, `additions/buffer-stock/methods.techniques.bl`: it starts at its
offset above the borrowing limit, and at a zero offset the endogenous grid
method computes the endpoint from an infinite marginal value. No application
holds that file; the tests keep it beside them."""

import numpy as np
import pytest
from application_files import (
    BUFFER_STOCK_BASELINE_CALIBRATION,
    BUFFER_STOCK_FILE,
    BUFFER_STOCK_METHODS,
    BUFFER_STOCK_SETTINGS,
    BUFFER_STOCK_TECHNIQUES,
    ROOT,
)
from two_sets import one_row_by_default

from bellman.stage import elaborate_text
from bellman.stage.sources import load_settings


def gridded_stage(extra_grid=0.001):
    """The buffer-stock stage with its methods file and the file of
    techniques, its settings bound with this offset of the grid."""
    path = ROOT / BUFFER_STOCK_FILE
    stage = elaborate_text(path.read_text(encoding="utf-8"), str(path))
    stage = stage.bind(BUFFER_STOCK_BASELINE_CALIBRATION)
    stage = stage.bind([ROOT / BUFFER_STOCK_METHODS, ROOT / BUFFER_STOCK_TECHNIQUES])
    settings = load_settings(ROOT / BUFFER_STOCK_SETTINGS)
    return stage.bind({**settings, "extra_grid": extra_grid})


def evaluate(kernel, values):
    """The value of a kernel at the named values of its arguments."""
    return kernel.func(*(values[name] for name in kernel.arguments))


@pytest.mark.parametrize(
    "wealth",
    one_row_by_default([0, 2], default=2),
    ids=["a borrowing limit of zero", "a borrowing limit of minus two"],
)
def test_savings_grid_starts_at_the_offset_above_the_borrowing_limit(wealth):
    stage = gridded_stage()
    inputs = {stage.cntn["V"].func: lambda a: -1 / (1 + a), stage.cntn["h_min"].func: wealth}
    stage.check_inputs(inputs)
    grid = stage.dcsn.builder.policy.kernels(inputs=inputs).grids["policy"]
    # The file of techniques writes the savings grid from extra_grid minus the
    # incoming minimum human wealth to a_max in n_a points; the offset is
    # 0.001, and settings.yml gives a_max = 20 and n_a = 960.
    np.testing.assert_allclose(
        np.array(grid.points, dtype=float)[:, 0], np.linspace(0.001 - wealth, 20, 960)
    )
    assert "a_min" not in stage.settings


def test_zero_offset_computes_the_endpoint_from_infinite_marginal_value():
    stage = gridded_stage(extra_grid=0)
    records = stage.dcsn.builder.policy.kernels(
        inputs={
            stage.cntn["V"].func: lambda a: 2 * np.sqrt(np.maximum(a, 0.0)),
            stage.cntn["h_min"].func: 0.0,
        }
    )
    assert records.grids["policy"].points[0] == (0,)
    candidate = records["g_cntn_to_dcsn:Aggregation"]
    values = {"D_{a}V≻": np.inf}
    consumption = evaluate(candidate["c"], values)
    assert consumption == 0
    assert evaluate(candidate["m"], {"a": 0, **values}) == 0
