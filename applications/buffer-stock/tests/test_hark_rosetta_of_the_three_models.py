"""The three models solved by HARK through their Rosetta stones:
`code/hark_rosetta_buffer_stock_theory.py`, for the natural and the
artificial borrowing constraint on HARK's class for the buffer-stock model,
and `code/hark_rosetta_tractable.py`, for the Tractable model on HARK's
class for it. HARK's solutions are checked against the lines of each stage
and of its methods files, and against numbers that the models' texts report.
HARK is not part of the toolkit; without it, or without its class for the
buffer-stock model, which stands on HARK's main branch and in no release,
these tests are skipped."""

from __future__ import annotations

import functools
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest
import yaml

pytest.importorskip("HARK")
pytest.importorskip("HARK.ConsumptionSaving.ConsBufferStockModel")

FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FOLDER / "code"))

import hark_rosetta_buffer_stock_theory as theory  # noqa: E402
import hark_rosetta_tractable as tractable  # noqa: E402

from bellman.trellis import load_trellis, specify_trellis  # noqa: E402

MODELS = yaml.safe_load((FOLDER / "models.yml").read_text(encoding="utf-8"))["models"]
AGENTS, DATES = 300, 40
PAPER = [
    ("natural", "baseline"),
    ("natural", "positive_unemployment_income"),
    ("artificial", "restrained_consumer"),
]


@functools.cache
def specified(model, calibration):
    """The trellis of one parameterization, specified."""
    file = FOLDER / MODELS[model]["calibrations"][calibration]["trellis"]
    return specify_trellis(load_trellis(str(file)))


@functools.cache
def solved(model, calibration):
    """The specified trellis, its stage and HARK's solved consumer."""
    trellis = specified(model, calibration)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if model == "tractable":
            consumer = tractable.agent(trellis)
        else:
            consumer = theory.agent(trellis, agents=AGENTS, dates=DATES)
    return trellis, trellis["periods"][0]["stages"][model], consumer


def stable(consumer):
    """The target and the pseudo-target of market resources that HARK's
    class finds for a solved consumer of the buffer-stock model."""
    consumer.calc_stable_points()
    solution = consumer.solution[0]
    return float(solution.mNrmTrg), float(solution.mNrmStE)


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_harks_consumer_holds_the_stages_shocks_and_patience_factors(
    model, calibration
):
    trellis, _, consumer = solved(model, calibration)
    assert theory.checked(trellis, consumer) is consumer


def test_harks_solution_of_the_baseline_has_the_papers_target_and_pseudo_target():
    _, _, consumer = solved("natural", "baseline")
    target, pseudo_target = stable(consumer)
    # the paper's appendix on positive minimum income reports 1.392 and 1.378
    assert (round(target, 3), round(pseudo_target, 3)) == (1.392, 1.378)
    assert float(consumer.solution[0].mNrmMin) == 0.0


def test_minimum_human_wealth_follows_from_the_income_while_unemployed():
    _, stage, consumer = solved("natural", "positive_unemployment_income")
    value = {name: stage.par[name].value for name in ("𝒢", "ψ_min", "R", "ξ_u")}
    ratio = value["𝒢"] * value["ψ_min"] / value["R"]
    # the stage's two lines for h_min at the stationary join: h = ratio*(ξ_u + h)
    expected = ratio * value["ξ_u"] / (1 - ratio)
    trellis = specified("natural", "positive_unemployment_income")
    supplied = theory.functions(trellis, consumer)[0, "natural", stage["h_min[>]"].func]
    np.testing.assert_allclose(supplied, expected, rtol=1e-10)


def test_the_restrained_consumers_constraint_binds_below_a_level_of_resources():
    _, stage, consumer = solved("artificial", "restrained_consumer")
    policy = consumer.solution[0].cFunc
    limit = stage.par["a_Art"].value
    resources = np.linspace(0.05, 3.0, 600)
    saved = resources - policy(resources)
    assert np.all(saved >= limit - 1e-12)
    bound = resources[np.isclose(saved, limit, atol=1e-10)]
    # below the point at which the constraint begins to bind, all resources are consumed
    assert 0.9 < bound.max() < 1.0
    assert np.all(saved[resources > 1.0] > limit)


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_harks_marginal_value_satisfies_the_derivative_line_at_the_decision(
    model, calibration
):
    trellis, stage, consumer = solved(model, calibration)
    marginal = theory.derivatives(trellis, consumer)[
        0, model, stage["V[~]"].d["m"].func
    ]
    lowest = float(consumer.solution[0].mNrmMin)
    resources = lowest + np.linspace(0.05, 20.0, 200)
    consumption = consumer.solution[0].cFunc(resources)
    # D_{m}V = 𝑑𝑢(c)
    np.testing.assert_allclose(
        marginal(resources), consumption ** (-stage.par["ϱ"].value), rtol=1e-10
    )


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_harks_policy_satisfies_the_first_order_condition(model, calibration):
    trellis, stage, consumer = solved(model, calibration)
    supplied = theory.derivatives(trellis, consumer)
    continuation = supplied[0, model, stage["V[>]"].d["a"].func]
    discount = stage.par["β"].value * stage.par["ℒ"].value
    aversion = stage.par["ϱ"].value
    lowest = float(consumer.solution[0].mNrmMin)
    # HARK's own gridpoints of resources, where its policy is exact for its expectation
    resources = np.asarray(consumer.solution[0].cFunc.functions[0].x_list)
    resources = resources[resources > lowest + 1e-6]
    consumption = consumer.solution[0].cFunc(resources)
    saved = resources - consumption
    slack = (
        saved > (stage.par["a_Art"].value if model == "artificial" else -np.inf) + 1e-9
    )
    # 𝑑𝑢(c) = β*ℒ*D_{a}V[>] where the constraint does not bind
    np.testing.assert_allclose(
        consumption[slack] ** (-aversion),
        discount * continuation(saved[slack]),
        rtol=1e-6,
    )


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_harks_simulated_paths_obey_the_stages_two_forward_blocks(model, calibration):
    trellis, stage, consumer = solved(model, calibration)
    paths = theory.histories(trellis, consumer)
    interest, growth = stage.par["R"].value, stage.par["𝒢"].value
    # m = R*k/(𝒢*ψ) + ξ and a = m - c
    np.testing.assert_allclose(
        paths["m"],
        interest * paths["k"] / (growth * paths["ψ"]) + paths["ξ"],
        rtol=1e-10,
    )
    np.testing.assert_allclose(
        paths["a"], paths["m"] - paths["c"], rtol=1e-10, atol=1e-12
    )
    assert paths["m"].shape == (DATES, AGENTS)


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_harks_objects_stand_at_their_addresses(model, calibration):
    trellis, _, consumer = solved(model, calibration)
    supplied, paths = theory.supply(trellis, consumer)
    held = supplied["periods"][0]["stages"][model]
    resources = float(consumer.solution[0].mNrmMin) + np.array([0.5, 1.0, 5.0])
    np.testing.assert_allclose(
        held["c[~]"].func(resources), consumer.solution[0].cFunc(resources), rtol=1e-12
    )
    assert set(paths) == {"k", "m", "c", "a", "ξ", "ψ", "V"}


@functools.cache
def transition(model, calibration):
    """HARK's transition matrix and its stationary distribution."""
    trellis = specified(model, calibration)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return theory.transition_path(trellis, theory.transition_agent(trellis))


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_the_transition_matrix_has_rows_of_probabilities_and_stationary_masses(
    model, calibration
):
    path = transition(model, calibration)
    n = len(path.grid)
    assert path.matrix.shape == (n, n) and np.all(path.matrix >= 0)
    np.testing.assert_allclose(path.matrix.sum(axis=1), 1.0, rtol=0, atol=1e-10)
    np.testing.assert_allclose(path.masses.sum(), 1.0, rtol=1e-10)
    np.testing.assert_allclose(
        path.masses @ path.matrix, path.masses, rtol=0, atol=1e-10
    )
    # the grid is long enough: almost no permanent income stands at its last point
    assert path.masses[-1] < 1e-4


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_a_row_of_the_matrix_follows_from_the_stages_two_forward_blocks(
    model, calibration
):
    _, stage, _ = solved(model, calibration)
    path = transition(model, calibration)
    interest, growth = stage.par["R"].value, stage.par["𝒢"].value
    i = int(np.argmax(path.masses))
    # m = R*k/(𝒢*ψ) + ξ and a = m - c, under the weights of the neutral measure
    resources = interest * path.grid[i] / (growth * path.ψ) + path.ξ
    saved = resources - path.policy(resources)
    np.testing.assert_allclose(path.weights.sum(), 1.0, rtol=1e-10)
    # a lottery between neighboring points keeps the mean of the savings
    np.testing.assert_allclose(
        path.matrix[i] @ path.grid, path.weights @ saved, rtol=1e-8
    )


@pytest.mark.parametrize(("model", "calibration"), PAPER)
def test_the_two_aggregates_satisfy_the_aggregate_budget(model, calibration):
    _, stage, _ = solved(model, calibration)
    path = transition(model, calibration)
    # C + A = (R/𝒢)*A + 1, as ratios to aggregate permanent income, which grows by 𝒢
    ratio = stage.par["R"].value / stage.par["𝒢"].value
    np.testing.assert_allclose(
        path.aggregate_c + path.aggregate_a, ratio * path.aggregate_a + 1.0, rtol=1e-3
    )


def test_the_tractable_models_target_and_mpcs_are_those_of_its_text():
    _, _, consumer = solved("tractable", "benchmark")
    points = tractable.stable_points(consumer)
    # the text's benchmark: a target of about 5.48 with consumption of about 1.11
    assert (round(points.m, 2), round(points.c, 2)) == (5.48, 1.11)
    np.testing.assert_allclose(
        (points.m, points.c, points.mpc, points.mpc_at_zero),
        (5.475853, 1.108528, 0.110278, 0.476742),
        atol=5e-7,
    )
    np.testing.assert_allclose(
        consumer.solution[0].cFunc(points.m), points.c, rtol=1e-9
    )


def test_harks_tractable_policy_satisfies_the_first_order_condition():
    trellis, stage, consumer = solved("tractable", "benchmark")
    supplied = tractable.derivatives(trellis, consumer)
    continuation = supplied[0, "tractable", stage["V[>]"].d["a"].func]
    points = tractable.stable_points(consumer)
    # from resources of 2 to twice the target, where HARK's class solves
    resources = np.linspace(2.0, 2 * points.m, 200)
    consumption = consumer.solution[0].cFunc(resources)
    # 𝑑𝑢(c) = β*D_{a}V[>]
    np.testing.assert_allclose(
        consumption ** (-stage.par["ρ"].value),
        stage.par["β"].value * continuation(resources - consumption),
        rtol=2e-4,
    )


def test_the_tractable_stones_objects_stand_at_their_addresses():
    trellis, _, consumer = solved("tractable", "benchmark")
    held = tractable.supply(trellis, consumer)["periods"][0]["stages"]["tractable"]
    resources = np.array([1.0, 2.0, 5.0, 10.0])
    np.testing.assert_allclose(
        held["c[~]"].func(resources), consumer.solution[0].cFunc(resources), rtol=1e-12
    )
