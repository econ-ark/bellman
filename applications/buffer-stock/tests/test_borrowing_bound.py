"""The authored borrowing bound of the buffer-stock stage, read from the
model's files alone."""

from pathlib import Path

import pytest

from bellman.stage import elaborate_text

# the folder of the stage, which the package keeps with its tests
DECLARATION = (
    Path(__file__).resolve().parents[3]
    / "packages/bellman/tests/fixtures/buffer-stock/declaration"
)
CALIBRATION = {
    "R": 1.03,
    "β": 0.96,
    "Γ": 1.03,
    "ρ": 2.0,
    "σ_ψ": 0.1,
    "σ_ξ": 0.1,
    "p_zero": 0.005,
}


def model(*, deviation=0.1, growth=1.03):
    path = DECLARATION / "stages/buffer_stock/buffer_stock.bl"
    stage = elaborate_text(path.read_text(), str(path))
    stage = stage.bind({**CALIBRATION, "σ_ψ": deviation, "Γ": growth})
    return stage.bind(path.with_name("methods.bl"))


def evaluate(kernel, values):
    return kernel.func(*(values[name] for name in kernel.arguments))


# each row elaborates the stage, so the default set keeps one row of each
# branch of the line borrowing_bound of buffer_stock.bl
@pytest.mark.parametrize(
    "deviation, wealth, expected",
    [
        pytest.param(
            0.1, 0, 0, id="a permanent shock and no wealth", marks=pytest.mark.complete_set
        ),
        pytest.param(0.1, 2, 0, id="a permanent shock and positive wealth"),
        # with no permanent shock the line gives Γ h_min / R: growth 1.02,
        # wealth 2 and interest 1.03
        pytest.param(0, 2, 2 * 1.02 / 1.03, id="no permanent shock"),
    ],
)
def test_minimum_human_wealth_uses_the_declared_shock_support(
    deviation, wealth, expected
):
    stage = model(deviation=deviation, growth=1.02)
    records = stage.builder["dcsn_to_arvl"].kernels(
        inputs={stage.cntn["V"].func: lambda a: 0.0, stage.cntn["h_min"].func: wealth}
    )
    assert evaluate(
        records["Aggregation"]["h_min"], {"h_min∼": wealth}
    ) == pytest.approx(expected)
