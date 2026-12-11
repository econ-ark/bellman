"""The perfect foresight trellis solved and simulated by HARK through the
Rosetta stone `code/hark_rosetta_perfect_foresight.py`. HARK's functions and
the two derivatives that `methods.bl` authors are compared with the closed
form that the stage declares under `!explicit`, evaluated through its
compiled kernels; HARK's simulated paths are checked against the stage
file's own blocks; and the supplied objects are read back at their
addresses. HARK is not part of the toolkit; without it these tests are
skipped."""

from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("HARK")

FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FOLDER / "code"))

import closed_form_check as check  # noqa: E402
import hark_rosetta_perfect_foresight as hark_rosetta  # noqa: E402

from bellman.refusals import ConstructionError  # noqa: E402
from bellman.trellis import load_trellis, specify_trellis  # noqa: E402

KEY = hark_rosetta.STAGE_KEY
AGENTS, DATES = 200, 30
# levels of market resources and of capital above the natural borrowing limit L = -51
POINTS = np.linspace(-40.0, 60.0, 21)


@functools.cache
def solved():
    """The specified trellis, its stage and HARK's solved consumer."""
    model = specify_trellis(load_trellis(str(FOLDER / "declaration" / "trellis.yml")))
    consumer = hark_rosetta.agent(model, agents=AGENTS, dates=DATES)
    return model, model["periods"][0]["stages"][KEY], consumer


@functools.cache
def attached():
    """The stage with HARK's functions and simulated paths."""
    model, _, consumer = solved()
    supplied, paths = hark_rosetta.supply(model, consumer)
    return supplied["periods"][0]["stages"][KEY], paths


def test_harks_functions_equal_the_declared_closed_form():
    stage, _ = attached()
    form = check.closed_form(stage)
    closed = {
        stage.dcsn["c"]: form.consumption,
        stage.dcsn["V"]: form.value,
        stage.arvl["V"]: form.arrival_value,
        # the continuation value is the arrival value at k = a
        stage.cntn["V"]: form.arrival_value,
    }
    for address, function in closed.items():
        np.testing.assert_allclose(
            address.func(POINTS),
            function(POINTS),
            rtol=1e-9,
            err_msg=str(address.identity),
        )


def test_harks_derivatives_equal_the_two_authored_derivatives():
    stage, _ = attached()
    form = check.closed_form(stage)
    # both derivatives are authored lines of methods.bl
    assert stage.dcsn["V"].d["m"].math is not None
    assert stage.arvl["V"].d["k"].math is not None
    np.testing.assert_allclose(
        stage.dcsn["V"].d["m"].func(POINTS), form.marginal(POINTS), rtol=1e-9
    )
    np.testing.assert_allclose(
        stage.arvl["V"].d["k"].func(POINTS), form.arrival_marginal(POINTS), rtol=1e-9
    )


def test_harks_simulated_paths_obey_the_stage_files_blocks():
    stage, _ = attached()
    kernels = check.value_kernels(stage)
    form = check.closed_form(stage)
    k, m, c, a, V = (
        getattr(stage, hark_rosetta.PERCHES[name])[name].val.num.values.T
        for name in ("k", "m", "c", "a", "V")
    )
    assert m.shape == (DATES, AGENTS)
    np.testing.assert_allclose(m, kernels.resources(k), rtol=1e-12)
    np.testing.assert_allclose(a, kernels.savings(m, c), rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(k[1:], a[:-1], rtol=1e-12)
    np.testing.assert_allclose(c, form.consumption(m), rtol=1e-9)
    np.testing.assert_allclose(V, stage.dcsn["V"].func(m), rtol=1e-12)


def test_harks_objects_persist_at_their_addresses():
    model, _, consumer = solved()
    stage, held = attached()
    form = check.closed_form(stage)
    for value in (stage.arvl["V"], stage.cntn["V"]):
        np.testing.assert_allclose(
            value.func(POINTS), form.arrival_value(POINTS), rtol=1e-9
        )
    solution = consumer.solution[0]
    np.testing.assert_allclose(stage.dcsn["c"].func(POINTS), solution.cFunc(POINTS))
    np.testing.assert_allclose(stage.dcsn["V"].func(POINTS), solution.vFunc(POINTS))
    np.testing.assert_allclose(
        stage.dcsn["V"].d["m"].func(POINTS), solution.vPfunc(POINTS)
    )
    np.testing.assert_allclose(
        stage.arvl["V"].d["k"].func(POINTS), form.arrival_marginal(POINTS), rtol=1e-9
    )
    for name, perch in hark_rosetta.PERCHES.items():
        sample = getattr(stage, perch)[name].val.num
        assert sample.values.shape == (AGENTS, DATES)
        np.testing.assert_array_equal(sample.values, held[name].T)
        np.testing.assert_allclose(np.sum(sample.weights), 1.0, rtol=1e-12)
    assert stage.result_record["submission"]["supplier"].startswith("HARK")
    # the specified trellis holds no result
    with pytest.raises(ConstructionError, match="supplied"):
        model["periods"][0]["stages"][KEY].dcsn["c"].func(1.0)
