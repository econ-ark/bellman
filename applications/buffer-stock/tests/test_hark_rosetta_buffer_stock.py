"""The buffer-stock trellis solved and simulated by HARK through the Rosetta
stone `code/hark_rosetta_buffer_stock.py`. HARK's functions are checked
against the stage's feasible set and the methods file's marginal line; the
paths of HARK's Monte Carlo simulation and HARK's transition matrix are
checked against the stage file's own blocks through their compiled kernels;
and the supplied objects are read back at their addresses. HARK is not part
of the toolkit; without it these tests are skipped."""

from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("HARK")

FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FOLDER / "code"))

import hark_rosetta_buffer_stock as hark_rosetta  # noqa: E402

from bellman.refusals import ConstructionError  # noqa: E402
from bellman.trellis import load_trellis, specify_trellis  # noqa: E402

KEY = hark_rosetta.STAGE_KEY
AGENTS, DATES = 300, 40
RESOURCES = np.linspace(0.05, 20.0, 200)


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


@functools.cache
def transition():
    """HARK's composite transition on its grid of `m`."""
    model, _, _ = solved()
    return hark_rosetta.transition_path(model, hark_rosetta.transition_agent(model))


def _evaluate(kernel, named):
    """A compiled kernel at its arguments by printed name, each taken from
    the mapping `named`."""
    return kernel.func(*(named[name] for name in kernel.arguments))


def forward(stage, key):
    """The law of motion of the forward builder `key`, `stage.builder[key].g`,
    as a function of its arguments by printed name."""
    return stage.builder[key].g.func


def marginal_piece(stage, key):
    """The derivative kernel of the specified builder."""
    # the supplied continuation value and minimum human wealth, each under its
    # own reading
    continuation, limit = stage.cntn["V"].func, stage.cntn["h_min"].func
    inputs = {continuation: continuation, limit: limit()}
    (piece,) = [
        piece
        for piece in stage.builder[key].kernels(inputs=inputs).pieces
        if piece.kind == "Derivative"
    ]
    return piece


def resources(stage):
    """The stage's law `m = R*k/(Γ*ψ) + ξ` by position."""
    law = forward(stage, "arvl_to_dcsn")
    return lambda k, ψ, ξ: law(k=k, ψ=ψ, ξ=ξ)


def savings(stage):
    """The stage's line `a = m - c` by position."""
    law = forward(stage, "dcsn_to_cntn")
    return lambda m, c: law(m=m, c=c)


def test_harks_consumption_function_is_feasible():
    stage, _ = attached()
    c = stage.dcsn["c"].func(RESOURCES)
    minimum_wealth = stage.cntn["h_min"].func()
    assert (
        np.all(c > 0)
        and np.all(c < RESOURCES + minimum_wealth)
        and np.all(np.diff(c) > 0)
    )


def test_policy_agrees_with_the_candidate_on_harks_endogenous_grid():
    stage, _ = attached()
    _, _, consumer = solved()
    savings_grid = np.asarray(consumer.aXtraGrid) + consumer.solution[0].mNrmMin
    c = stage.cntn["c"].func(savings_grid)
    m = stage.cntn["m"].func(savings_grid)
    np.testing.assert_allclose(m, savings_grid + c)
    assert np.all(np.diff(m) > 0)
    np.testing.assert_allclose(stage.dcsn["c"].func(m), c, atol=2e-5, rtol=0)


def test_harks_marginal_value_satisfies_the_methods_files_decision_line():
    stage, _ = attached()
    c = stage.dcsn["c"].func(RESOURCES)
    value = stage.cntn["V"].func
    minimum_wealth = stage.cntn["h_min"].func()
    piece = marginal_piece(stage, "cntn_to_dcsn")
    continuation = value(savings(stage)(RESOURCES, c))
    expected = _evaluate(
        piece, {"V≻": continuation, "h_min≻": minimum_wealth, "m": RESOURCES, "c": c}
    )
    derivative = stage.dcsn["V"].d["m"]
    assert "𝑑𝑢" in str(derivative.math)
    np.testing.assert_allclose(derivative.func(RESOURCES), expected, rtol=1e-10)


def test_harks_arrival_marginal_satisfies_the_methods_files_arrival_line():
    _, _, consumer = solved()
    stage, _ = attached()
    ψ, ξ = consumer.IncShkDstn[0].atoms
    weights = consumer.IncShkDstn[0].pmv
    following = resources(stage)(RESOURCES[:, None], ψ, ξ)
    decision_marginal = stage.dcsn["V"].d["m"].func(following)
    piece = marginal_piece(stage, "dcsn_to_arvl")
    expected = (
        _evaluate(piece, {"ψ": ψ, "ξ": ξ, "D_{m}V∼": decision_marginal}) @ weights
    )
    derivative = stage.arvl["V"].d["k"]
    assert "E_{ψ, ξ}" in str(derivative.math)
    np.testing.assert_allclose(derivative.func(RESOURCES), expected, rtol=1e-12)


def test_harks_inverse_marginal_utility_matches_the_authored_function():
    from HARK.rewards import CRRAutilityP_inv

    sympy = pytest.importorskip("sympy")
    _, stage, consumer = solved()
    authored = stage.definitions["buffer_stock:function:𝑑𝑢𝑖𝑛𝑣"].sympy[0]
    body = authored.expr.subs({"ρ": stage.par["ρ"].value})
    inverse = sympy.lambdify(authored.variables, body, "numpy")
    marginal = np.array([0.01, 0.5, 1.0, 5.0, 100.0])
    np.testing.assert_allclose(
        inverse(marginal), CRRAutilityP_inv(marginal, consumer.CRRA), rtol=1e-12
    )


def test_harks_simulated_paths_obey_the_stage_files_blocks():
    stage, _ = attached()
    k, m, c, a, V = (
        getattr(stage, hark_rosetta.PERCHES[name])[name].val.num.values.T
        for name in ("k", "m", "c", "a", "V")
    )
    shocks = stage.builder["arvl_to_dcsn"].shocks
    ψ, ξ = (shocks[name].val.num.values.T for name in ("ψ", "ξ"))
    assert m.shape == (DATES, AGENTS)
    np.testing.assert_allclose(m, resources(stage)(k, ψ, ξ), rtol=1e-12)
    np.testing.assert_allclose(a, savings(stage)(m, c), rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(k[1:], a[:-1], rtol=1e-12)
    np.testing.assert_allclose(c, stage.dcsn["c"].func(m), rtol=1e-12)
    np.testing.assert_allclose(V, stage.dcsn["V"].func(m), rtol=1e-12)
    # the shocks lie in their declared sets, ψ in ℝ₊₊ and ξ in ℝ₊
    assert np.all(ψ > 0) and np.all(ξ >= 0)


def test_the_transition_matrix_is_oriented_by_rows():
    path = transition()
    n = len(path.grid)
    assert path.matrix.shape == (n, n)
    assert np.all(path.matrix >= 0)
    # HARK's columns, the adapter's rows, each sum to one
    np.testing.assert_allclose(path.hark_matrix.sum(axis=0), 1.0, rtol=0, atol=1e-12)
    np.testing.assert_allclose(path.matrix.sum(axis=1), 1.0, rtol=0, atol=1e-12)
    # a unit mass at point i moves to the row i of the adapter's matrix
    i = int(np.argmax(path.masses))
    np.testing.assert_array_equal(np.eye(n)[i] @ path.matrix, path.hark_matrix[:, i])


def test_the_masses_are_stationary_and_the_grid_obeys_the_stage():
    _, stage, _ = solved()
    path = transition()
    assert path.supplier.startswith("HARK") and "transition matrix" in path.supplier
    np.testing.assert_allclose(path.masses.sum(), 1.0, rtol=1e-12)
    np.testing.assert_allclose(
        path.masses @ path.matrix, path.masses, rtol=0, atol=1e-12
    )
    np.testing.assert_allclose(path.c, path.policy(path.grid), rtol=1e-12)
    np.testing.assert_allclose(
        path.a, savings(stage)(path.grid, path.c), rtol=1e-12, atol=1e-12
    )


def _lottery(points, weights, grid):
    """Linear allocation of `weights` at `points` to the two neighboring
    points of `grid`, all of it to an end point beyond the grid."""
    held = np.zeros(len(grid))
    points = np.clip(points, grid[0], grid[-1])
    upper = np.clip(np.searchsorted(grid, points, side="right"), 1, len(grid) - 1)
    lower = upper - 1
    share = (points - grid[lower]) / (grid[upper] - grid[lower])
    np.add.at(held, lower, weights * (1 - share))
    np.add.at(held, upper, weights * share)
    return held


def test_one_source_row_follows_from_the_neutral_draws_and_the_stage_laws():
    # The largest ergodic mass selects a point inside the effective stationary support.
    _, stage, _ = solved()
    path = transition()
    i = int(np.argmax(path.masses))
    m = path.grid[i]
    a = savings(stage)(m, path.policy(m))
    following = resources(stage)(np.full_like(path.ψ, a), path.ψ, path.ξ)
    np.testing.assert_allclose(path.weights.sum(), 1.0, rtol=1e-12)
    np.testing.assert_allclose(
        path.matrix[i], _lottery(following, path.weights, path.grid), rtol=0, atol=1e-12
    )
    # The law that divides bank balances by the innovation alone, without growth.
    without_growth = _lottery(
        stage.par["R"].value * a / path.ψ + path.ξ, path.weights, path.grid
    )
    if path.native_matrix_has_growth:
        # HARK's default matrix is the matrix checked above, and does not follow that law.
        assert np.shares_memory(path.native_matrix, path.matrix)
        assert np.max(np.abs(path.native_matrix[i] - without_growth)) > 1e-3
        return
    # HARK 0.17.2's default matrix follows it, and differs from the matrix with growth.
    np.testing.assert_allclose(path.native_matrix[i], without_growth, rtol=0, atol=1e-12)
    assert np.max(np.abs(path.native_matrix[i] - path.matrix[i])) > 1e-3


def test_harks_objects_persist_at_their_addresses():
    model, _, consumer = solved()
    stage, held = attached()
    solution = consumer.solution[0]
    np.testing.assert_allclose(
        stage.dcsn["c"].func(RESOURCES), solution.cFunc(RESOURCES)
    )
    np.testing.assert_allclose(
        stage.dcsn["V"].func(RESOURCES), solution.vFunc(RESOURCES)
    )
    np.testing.assert_allclose(
        stage.dcsn["V"].d["m"].func(RESOURCES), solution.vPfunc(RESOURCES)
    )
    shocks = stage.builder["arvl_to_dcsn"].shocks
    reads = {
        name: getattr(stage, perch)[name]
        for name, perch in hark_rosetta.PERCHES.items()
    }
    reads.update({name: shocks[name] for name in ("ψ", "ξ")})
    # every path that HARK simulates is supplied, the paths of the two shocks included
    assert set(reads) == set(held)
    for name, address in reads.items():
        read = address.val.num
        assert read.values.shape == (AGENTS, DATES)
        np.testing.assert_array_equal(read.values, held[name].T)
    assert stage.result_record["submission"]["supplier"].startswith("HARK")
    with pytest.raises(ConstructionError, match="supplied"):
        model["periods"][0]["stages"][KEY].dcsn["c"].func(1.0)
