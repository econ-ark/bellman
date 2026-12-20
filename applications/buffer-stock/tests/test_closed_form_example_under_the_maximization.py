"""The closed-form example of `notebooks/closed_form_example.py` under
`methods.max.bl`, the methods file of the declared maximization: the
example's consumption maximizes the objective that the stage file declares,
and the value line at that consumption gives the example's decision value.
`test_closed_form_example.py` makes the matching claim for the lines of
`methods.bl`, the endogenous grid method. The third methods file,
`methods.euler_root.bl`, states its Euler equation as a relation, of which
the package gives no callable form, so no test evaluates that line."""

import sys
from pathlib import Path

import numpy as np
import pytest

from bellman.stage import elaborate_stage, load_stage

APPLICATION = Path(__file__).resolve().parents[1]
# the folder of the stage, which the package keeps with its tests
DECLARATION = (
    APPLICATION.parents[1] / "packages/bellman/tests/fixtures/buffer-stock/declaration"
)
sys.path.insert(0, str(APPLICATION / "notebooks"))

import closed_form_example as example  # noqa: E402

RESOURCES = np.array([0.5, 1.0, 3.0, 10.0])


@pytest.fixture(scope="module")
def specified():
    """The buffer-stock stage with its calibration and the methods file of
    the maximization bound, and no setting, since the model's files declare
    none."""
    stage = elaborate_stage(
        load_stage(str(DECLARATION / "stages/buffer_stock/buffer_stock.bl"))
    )
    stage = stage.bind(DECLARATION / "calibration/buffer_stock.yml")
    stage = stage.bind(DECLARATION / "stages/buffer_stock/methods.max.bl")
    return stage.bind({"settings": {}})


@pytest.mark.parametrize("m", RESOURCES)
def test_the_examples_consumption_maximizes_the_declared_objective(specified, m):
    objective = specified.builder.policy["optimality:Aggregation"].kernel.func
    # 1,999 feasible levels of consumption, evenly spaced inside (0, m)
    candidates = np.linspace(0.0, m, 2001)[1:-1]
    values = objective(example.continuation_value(m - candidates), m, candidates)
    best = example.consumption(m)
    at_the_best = objective(example.continuation_value(m - best), m, best)
    assert at_the_best >= values.max()
    assert abs(candidates[values.argmax()] - best) <= m / 2000


def test_the_value_line_at_the_examples_consumption_gives_its_decision_value(specified):
    line = specified.builder["cntn_to_dcsn"]["Aggregation"].kernel.func
    best = example.consumption(RESOURCES)
    value, _ = line(example.continuation_value(RESOURCES - best), 0.0, RESOURCES, best)
    np.testing.assert_allclose(value, example.decision_value(RESOURCES), rtol=1e-12)
