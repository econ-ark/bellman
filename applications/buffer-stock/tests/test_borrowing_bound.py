"""The authored borrowing bound and the endpoint of the endogenous grid."""

from pathlib import Path

import numpy as np
import pytest

from bellman.stage import elaborate_text
from bellman.stage.sources import load_settings

ROOT = Path(__file__).resolve().parents[1]
CALIBRATION = {
    "R": 1.03,
    "β": 0.96,
    "Γ": 1.03,
    "ρ": 2.0,
    "σ_ψ": 0.1,
    "σ_ξ": 0.1,
    "p_zero": 0.005,
}


def model(*, deviation=0.1, extra_grid=0.001, growth=1.03):
    path = ROOT / "declaration/stages/buffer_stock/buffer_stock.bl"
    stage = elaborate_text(path.read_text(), str(path))
    stage = stage.bind({**CALIBRATION, "σ_ψ": deviation, "Γ": growth})
    stage = stage.bind(path.with_name("methods.bl"))
    settings = load_settings(ROOT / "declaration/settings/buffer_stock.yml")
    return stage.bind({**settings, "extra_grid": extra_grid})


def evaluate(kernel, values):
    return kernel.func(*(values[name] for name in kernel.arguments))


@pytest.mark.parametrize("wealth", [0, 2])
def test_savings_grid_starts_at_the_offset_above_the_borrowing_limit(wealth):
    stage = model()
    inputs = {stage.cntn["V"].func: lambda a: -1 / (1 + a), stage.cntn["h_min"].func: wealth}
    stage.check_inputs(inputs)
    grid = stage.dcsn.builder.policy.kernels(inputs=inputs).grids["policy"]
    np.testing.assert_allclose(
        np.array(grid.points, dtype=float)[:, 0], np.linspace(0.001 - wealth, 20, 960)
    )
    assert "a_min" not in stage.settings


@pytest.mark.parametrize(
    "deviation, wealth, expected", [(0.1, 0, 0), (0.1, 2, 0), (0, 2, 2 * 1.02 / 1.03)]
)
def test_minimum_human_wealth_uses_the_declared_shock_support(deviation, wealth, expected):
    stage = model(deviation=deviation, growth=1.02)
    records = stage.builder["dcsn_to_arvl"].kernels(
        inputs={stage.cntn["V"].func: lambda a: 0.0, stage.cntn["h_min"].func: wealth}
    )
    assert evaluate(records["Aggregation"]["h_min"], {"h_min∼": wealth}) == pytest.approx(expected)


def test_zero_offset_computes_the_endpoint_from_infinite_marginal_value():
    stage = model(extra_grid=0)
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
