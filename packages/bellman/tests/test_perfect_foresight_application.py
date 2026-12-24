"""The perfect-foresight consumption application, whose stage file is solved
in two ways: the closed-form solution, by the methods file `methods.bl`, which
types `!explicit`, and the solution by the endogenous grid method, by the
methods file `methods.egm.bl`. The closed-form solution is compared with
independent formulas and with the identities of the model, and the solution
by the endogenous grid method with the closed-form solution. The file also
tests the scalar evaluators of the application's numerical module."""

import math
from types import SimpleNamespace

import numpy as np
import pytest
from application_files import PERFECT_FORESIGHT_CALIBRATION, RETURN_IMPATIENCE_FAILING_CALIBRATION
from stage_builders import closed_form_check, stage_from_text
from two_sets import PERFECT_FORESIGHT_GROUP

from bellman.refusals import ConstructionError
from bellman.stage.binding_verbs import methodize
from bellman.stage.representations import families

# the tests of this module run in one process of a run with -n, with the four
# tests of test_representations.py that read `perfect_foresight_solutions`, so
# that the process computes the solutions once
pytestmark = pytest.mark.xdist_group(PERFECT_FORESIGHT_GROUP)

# a calibration at which the closed form holds although the discount factor
# normalized by growth, βΓ^(1-ρ) = 0.9 × 0.5^(-1) = 1.8, lies above one
CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE = {"β": 0.9, "ρ": 2.0, "R": 1.04, "Γ": 0.5}


# a discount factor one rounding step below its bound R^(ρ-1) = 0.9, at which
# q = (βR)^(1/ρ)/R computes to one
CALIBRATION_ONE_ROUNDING_STEP_BELOW_THE_BOUND = {
    "calibration": {"β": 0.8999999999999999, "ρ": 2.0, "R": 0.9, "Γ": 0.81}
}


# total wealth m - L from 10⁻³ to 100, 201 points spaced evenly in logarithm
TOTAL_WEALTH = np.geomspace(1e-3, 100.0, 201)


# The independent formulas are the closed form derived by hand in the
# application's `economics.md` and written in Python as the functions of the
# application's module whose names begin with `reference_`: the coefficients
# q = (βR)^(1/ρ)/R, κ = 1 - q, h = 1/(1 - Γ/R) and L = 1 - h, and the
# consumption, values and marginal values built from them. No function of the
# module that solves the stage reads them. The closed-form stage is the stage
# that the function `closed_form_stage` of the module binds under
# `methods.bl`, and the gridded stage the stage that `gridded_stage` binds
# under `methods.egm.bl`. The baseline calibration is the file
# `perfect_foresight.yml` of the application, β = 1/1.04, ρ = 2, R = 1.04 and
# Γ = 1.02, at which human wealth is 52. The second calibration is β = 0.90,
# ρ = 2, R = 1.04 and Γ = 1.01, at which human wealth is 1/(1 - 1.01/1.04).


# the three calibrations at which the closed form is compared with the
# independent formulas and its identities are checked, each the name of the
# fixture of its stage; each test that reads this table first checks that the
# calibration of the third row has the normalized discount factor 1.8
CLOSED_FORM_CALIBRATIONS = [
    pytest.param("closed_form_at_the_baseline_calibration", id="baseline-calibration"),
    pytest.param("closed_form_at_the_second_calibration", id="second-calibration"),
    pytest.param(
        "closed_form_with_a_normalized_discount_factor_above_one",
        id="normalized-discount-factor-above-one",
    ),
]


# the four comparisons of the solution by the endogenous grid method, which
# the function `gridded_route` of the application's module computes, with the
# closed-form solution, by their key in the fixture `gridded_comparisons`: on
# grids of 5, 50 and 500 levels of savings from -40 to 60 at the baseline
# calibration, and on 50 levels of savings from -33 to 60 at the second
# calibration
SAVINGS_GRIDS = [
    pytest.param("5 levels of savings", id="5-levels-of-savings"),
    pytest.param("50 levels of savings", id="50-levels-of-savings"),
    pytest.param("500 levels of savings", id="500-levels-of-savings"),
    pytest.param(
        "50 levels of savings at the second calibration",
        id="50-levels-of-savings-at-the-second-calibration",
    ),
]


def normalized_discount_factor(calibration):
    """The discount factor normalized by growth, βΓ^(1-ρ), of a
    calibration."""
    return calibration["β"] * calibration["Γ"] ** (1 - calibration["ρ"])


def bound_stage(application_module, solution, calibration):
    """The stage bound from `calibration` for `solution`: "closed form", by
    `methods.bl`, or "endogenous grid", by `methods.egm.bl`."""
    if solution == "endogenous grid":
        # a grid of 5 levels of savings from -10 to 60: the number of levels
        # n_a, then the bounds a_min and a_max
        return application_module.gridded_stage(5, -10.0, 60.0, calibration)
    return application_module.closed_form_stage(calibration)


@pytest.fixture(scope="module")
def application_module():
    """The numerical module `code/closed_form_check.py` of the
    perfect-foresight application."""
    return closed_form_check()


@pytest.fixture(scope="module")
def baseline_closed_form(application_module, perfect_foresight_solutions):
    """The closed form that the closed-form stage holds at the baseline
    calibration: its coefficients and its five compiled functions."""
    return application_module.closed_form(perfect_foresight_solutions.closed)


@pytest.fixture(scope="module")
def closed_form_at_the_baseline_calibration(perfect_foresight_solutions):
    """The closed-form stage at the baseline calibration, with the 401 levels
    of resources from -30 to 50 at which its identities are checked."""
    return SimpleNamespace(
        stage=perfect_foresight_solutions.closed, resources=perfect_foresight_solutions.resources
    )


@pytest.fixture(scope="module")
def closed_form_at_the_second_calibration(perfect_foresight_solutions):
    """The closed-form stage at the second calibration, at which human wealth
    is 1/(1 - 1.01/1.04), with the 401 levels of resources from -30 to 50."""
    return SimpleNamespace(
        stage=perfect_foresight_solutions.alternative,
        resources=perfect_foresight_solutions.resources,
    )


@pytest.fixture(scope="module")
def closed_form_with_a_normalized_discount_factor_above_one(application_module):
    """The closed-form stage at the calibration whose normalized discount
    factor is 1.8, with 401 levels of resources from 0 to 50."""
    return SimpleNamespace(
        stage=application_module.closed_form_stage(
            {"calibration": CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE}
        ),
        resources=np.linspace(0.0, 50.0, 401),
    )


@pytest.fixture(scope="module")
def gridded_comparisons(perfect_foresight_solutions):
    """The comparisons of the solution by the endogenous grid method with the
    closed-form solution, by the keys of `SAVINGS_GRIDS`."""
    return {
        "5 levels of savings": perfect_foresight_solutions.comparisons[5],
        "50 levels of savings": perfect_foresight_solutions.comparisons[50],
        "500 levels of savings": perfect_foresight_solutions.comparisons[500],
        "50 levels of savings at the second calibration": (
            perfect_foresight_solutions.alternative_comparison
        ),
    }


@pytest.fixture(scope="module")
def gridded_envelope_condition(application_module, perfect_foresight_solutions):
    """The compiled envelope condition D_{m}V = c^(-ρ) of the gridded stage
    on 50 levels of savings, as a function of c, the one argument it reads."""
    gridded = perfect_foresight_solutions.comparisons[50].gridded
    return gridded.builder["cntn", "dcsn"].kernels()["marginal:Derivative:1"].func


@pytest.fixture(scope="module")
def gridded_arrival_marginal_value(
    application_module,
    perfect_foresight_solutions,
    baseline_closed_form,
    gridded_envelope_condition,
):
    """The compiled derivative line of the arrival value on 50 levels of
    savings, its parameters, k and the decision marginal value."""
    gridded = perfect_foresight_solutions.comparisons[50].gridded
    kernels = gridded.builder["dcsn", "arvl"].kernels()
    k = baseline_closed_form.limit + TOTAL_WEALTH
    m = kernels["Pullback"].func(k=k)
    return SimpleNamespace(
        marginal=kernels["marginal:Derivative:1"].func,
        parameters=application_module.parameters(gridded),
        k=k,
        decision_marginal_value=gridded_envelope_condition(c=baseline_closed_form.consumption(m)),
    )


@pytest.fixture(scope="module")
def value_interpolations(application_module, perfect_foresight_solutions):
    """The comparisons of the decision and arrival values of the closed form
    with their Linear and PCHIP evaluators on 5, 50 and 500 nodes."""
    return {
        (word, count): application_module.value_interpolation(
            perfect_foresight_solutions.closed, word, count
        )
        for word in ("Linear", "pchip")
        for count in (5, 50, 500)
    }


@pytest.fixture(scope="module")
def value_evaluators_on_five_nodes(application_module, baseline_closed_form):
    """The Linear and PCHIP evaluators of the decision value of the closed
    form on five nodes of m, by the family's word."""
    nodes = np.linspace(-30.0, 50.0, 5)
    values = baseline_closed_form.value(nodes)
    return {
        "Linear": application_module.Linear(nodes, values, "m"),
        "pchip": application_module.Pchip(nodes, values, "m"),
    }


@pytest.fixture(scope="module")
def near_limit_checks(
    application_module, perfect_foresight_solutions, perfect_foresight_near_route
):
    """The checks of the converged policy of `gridded_route` near the natural
    borrowing limit against the closed form at 61 levels of total wealth."""
    return application_module.near_limit(
        perfect_foresight_solutions.closed,
        perfect_foresight_near_route,
        np.geomspace(1e-3, 1.0, 61),
    )


@pytest.fixture(scope="module")
def perfect_foresight_stage_file(application_module):
    """The text and the origin of the stage file of the application."""
    return application_module.source(application_module.STAGE)


# the methods and the settings of the two methods files


def test_the_closed_form_methods_file_types_three_builders_explicit_with_generated_evaluations(
    perfect_foresight_solutions,
):
    methods = str(perfect_foresight_solutions.closed.methods)
    assert [line.split() for line in methods.splitlines()] == [
        ["cntn_to_dcsn", "!explicit"],
        ["cntn_to_dcsn.evaluate", "!closed_form", "generated", "from", "cntn_to_dcsn.method"],
        ["dcsn_to_arvl", "!explicit"],
        ["dcsn_to_arvl.evaluate", "!closed_form", "generated", "from", "dcsn_to_arvl.method"],
        ["policy", "!explicit"],
        ["policy.evaluate", "!closed_form", "generated", "from", "policy.method"],
    ]


def test_the_closed_form_stage_has_no_settings(perfect_foresight_solutions):
    assert list(perfect_foresight_solutions.closed.settings.list()) == []


def test_the_perfect_foresight_application_holds_no_settings_folder(application_module):
    assert not (application_module.DECLARATION / "settings").exists()


def test_the_endogenous_grid_methods_file_reads_the_consumption_function_from_the_pairs(
    gridded_comparisons,
):
    methods = gridded_comparisons["50 levels of savings"].gridded.methods
    assert (
        methods["policy"].word,
        methods["policy.evaluate"].word,
        methods["policy.evaluate"].source,
    ) == ("!egm", "!Linear", "pairs")


def test_the_gridded_stage_lists_the_three_settings_of_its_grid_of_savings(
    gridded_comparisons,
):
    settings = gridded_comparisons["50 levels of savings"].gridded.settings
    assert {(row["name"], row["by"]) for row in settings.list()} == {
        (name, "!egm") for name in ("n_a", "a_min", "a_max")
    }


# the closed form at the baseline calibration


def test_the_closed_form_stage_lists_its_derived_parameters_after_the_declared_ones(
    perfect_foresight_solutions,
):
    assert list(perfect_foresight_solutions.closed.par)[4:] == ["q", "κ", "h_lim", "L_lim"]


def test_the_closed_form_gives_kappa_h_and_the_natural_borrowing_limit_their_baseline_values(
    baseline_closed_form,
):
    form = baseline_closed_form
    # κ = 1 - (1.04/1.04)^(1/2)/1.04, h = 1/(1 - 1.02/1.04) and L = 1 - h at
    # the baseline calibration
    assert (form.κ, form.h, form.limit) == (
        pytest.approx(0.04 / 1.04),
        pytest.approx(52.0),
        pytest.approx(-51.0),
    )


def test_a_household_with_no_assets_consumes_twice_its_permanent_income(baseline_closed_form):
    form = baseline_closed_form
    assert form.consumption(1.0) == pytest.approx(form.κ * form.h) == pytest.approx(2.0)


def test_the_compiled_consumption_function_is_kappa_times_total_wealth(
    baseline_closed_form, perfect_foresight_solutions
):
    form, resources = baseline_closed_form, perfect_foresight_solutions.resources
    assert np.allclose(
        form.consumption(resources), form.κ * (resources - 1 + form.h), rtol=1e-14, atol=0
    )


# the closed form against the independent formulas, at three calibrations, on
# total wealth from 10⁻³ to 100 at the decision and at the arrival perch


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_closed_form_holds_the_coefficients_of_the_independent_formulas(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    stage = request.getfixturevalue(calibration).stage
    held = application_module.closed_form(stage)
    reference = application_module.reference_coefficients(application_module.parameters(stage))
    assert (held.return_patience, held.κ, held.h, held.limit) == pytest.approx(
        (reference.q, reference.κ, reference.h, reference.L), rel=1e-14
    )


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_compiled_consumption_function_is_the_independent_formula(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    stage = request.getfixturevalue(calibration).stage
    held, p = application_module.closed_form(stage), application_module.parameters(stage)
    points = held.limit + TOTAL_WEALTH
    assert np.allclose(
        held.consumption(points),
        application_module.reference_consumption(p, points),
        rtol=1e-12,
        atol=0,
    )


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_compiled_decision_value_is_the_independent_formula(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    stage = request.getfixturevalue(calibration).stage
    held, p = application_module.closed_form(stage), application_module.parameters(stage)
    points = held.limit + TOTAL_WEALTH
    assert np.allclose(
        held.value(points), application_module.reference_value(p, points), rtol=1e-12, atol=0
    )


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_compiled_arrival_value_is_the_independent_formula(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    stage = request.getfixturevalue(calibration).stage
    held, p = application_module.closed_form(stage), application_module.parameters(stage)
    points = held.limit + TOTAL_WEALTH
    assert np.allclose(
        held.arrival_value(points),
        application_module.reference_arrival_value(p, points),
        rtol=1e-12,
        atol=0,
    )


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_compiled_decision_marginal_value_is_the_independent_formula(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    stage = request.getfixturevalue(calibration).stage
    held, p = application_module.closed_form(stage), application_module.parameters(stage)
    reference = application_module.reference_coefficients(p)
    points = held.limit + TOTAL_WEALTH
    assert np.allclose(
        held.marginal(points),
        reference.κ ** (-p["ρ"]) * (points - reference.L) ** (-p["ρ"]),
        rtol=1e-12,
        atol=0,
    )


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_compiled_arrival_marginal_value_is_the_independent_formula(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    stage = request.getfixturevalue(calibration).stage
    held, p = application_module.closed_form(stage), application_module.parameters(stage)
    reference = application_module.reference_coefficients(p)
    points = held.limit + TOTAL_WEALTH
    m = p["R"] * points / p["Γ"] + 1
    assert np.allclose(
        held.arrival_marginal(points),
        p["R"] * p["Γ"] ** (-p["ρ"]) * reference.κ ** (-p["ρ"]) * (m - reference.L) ** (-p["ρ"]),
        rtol=1e-12,
        atol=0,
    )


# the identities of the closed form, through the compiled kernels of the
# stage file's blocks, on the levels of resources of each calibration


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_closed_form_satisfies_the_bellman_equation_of_the_stage_file(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    row = request.getfixturevalue(calibration)
    assert np.max(np.abs(application_module.bellman_residual(row.stage, row.resources))) < 1e-12


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_closed_form_satisfies_the_arrival_block_of_the_stage_file(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    row = request.getfixturevalue(calibration)
    assert np.max(np.abs(application_module.arrival_residual(row.stage, row.resources))) < 1e-12


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_closed_form_satisfies_the_euler_equation(request, application_module, calibration):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    row = request.getfixturevalue(calibration)
    assert np.max(application_module.euler_residual(row.stage, row.resources)) < 1e-12


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_closed_form_consumption_lies_in_the_feasible_set(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    row = request.getfixturevalue(calibration)
    assert application_module.feasibility(row.stage, row.resources).all()


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_closed_form_meets_the_present_value_budget(request, application_module, calibration):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    row = request.getfixturevalue(calibration)
    reference = application_module.reference_coefficients(application_module.parameters(row.stage))
    periods = math.ceil(math.log(1e-12) / math.log(reference.q))
    budget = application_module.present_value_budget(row.stage, row.resources, periods)
    error = np.abs(budget.present_value + budget.remainder - budget.total_wealth)
    assert np.max(error / budget.total_wealth) < 1e-12


@pytest.mark.parametrize("calibration", CLOSED_FORM_CALIBRATIONS)
def test_the_total_wealth_left_after_n_periods_is_q_to_the_power_n_times_total_wealth(
    request, application_module, calibration
):
    assert normalized_discount_factor(
        CALIBRATION_WITH_A_NORMALIZED_DISCOUNT_FACTOR_ABOVE_ONE
    ) == pytest.approx(1.8)
    row = request.getfixturevalue(calibration)
    reference = application_module.reference_coefficients(application_module.parameters(row.stage))
    periods = math.ceil(math.log(1e-12) / math.log(reference.q))
    budget = application_module.present_value_budget(row.stage, row.resources, periods)
    assert np.allclose(
        budget.remainder / budget.total_wealth, reference.q**periods, rtol=0, atol=1e-15
    )


# the derivative line of the arrival value under the endogenous grid method


def test_the_gridded_arrival_marginal_value_scales_the_decision_marginal_value(
    gridded_arrival_marginal_value,
):
    held, p = (
        gridded_arrival_marginal_value,
        gridded_arrival_marginal_value.parameters,
    )
    assert np.allclose(
        held.marginal(**{"D_{m}V∼": held.decision_marginal_value}),
        p["R"] * p["Γ"] ** (-p["ρ"]) * held.decision_marginal_value,
        rtol=1e-14,
        atol=0,
    )


def test_the_arrival_marginal_value_of_the_gridded_stage_is_the_independent_formula(
    application_module, gridded_arrival_marginal_value
):
    held, p = (
        gridded_arrival_marginal_value,
        gridded_arrival_marginal_value.parameters,
    )
    assert np.allclose(
        held.marginal(**{"D_{m}V∼": held.decision_marginal_value}),
        application_module.reference_arrival_marginal(p, held.k),
        rtol=1e-12,
        atol=0,
    )


# the refusals of a calibration, of a grid of savings and of a point


# each calibration that a declared set refuses: the solution for which it is
# bound, the values it changes in the baseline calibration, and the set or the
# condition that the refusal names. The set ℝ₊₊ of human wealth
# h_lim := 1/(1 - Γ/R), which the closed-form methods file declares, is the
# finite human wealth condition Γ < R. The upper bound R^(ρ-1) of the set of β
# is the return impatience condition.
CALIBRATIONS_OUTSIDE_A_DECLARED_SET = [
    pytest.param(
        "closed form",
        {"Γ": 1.06},
        "of h_lim, which the stage defines as `1/(1 - Γ/R)`, lies outside the declared set ℝ₊₊",
        id="growth-factor-above-r",
    ),
    pytest.param(
        "closed form",
        RETURN_IMPATIENCE_FAILING_CALIBRATION,
        "the condition β < R^(ρ - 1)",
        id="discount-factor-above-its-bound",
    ),
    pytest.param(
        "endogenous grid",
        RETURN_IMPATIENCE_FAILING_CALIBRATION,
        "the condition β < R^(ρ - 1)",
        id="discount-factor-above-its-bound-under-the-endogenous-grid-method",
    ),
    pytest.param("closed form", {"ρ": 1.0}, "(1, inf)", id="risk-aversion-of-one"),
    pytest.param("closed form", {"β": math.nan}, "ℝ₊₊", id="discount-factor-not-a-number"),
    # the bound R^(ρ-1) of the set of β has no value at R = inf, and that
    # refusal also names ℝ₊₊, so the row names the value of R
    pytest.param(
        "closed form",
        {"R": math.inf},
        "the value inf lies outside the declared set ℝ₊₊",
        id="infinite-interest-factor",
    ),
    pytest.param(
        "closed form",
        {"Γ": math.nan},
        "the value nan lies outside the declared set ℝ₊₊",
        id="growth-factor-not-a-number",
    ),
]


@pytest.mark.parametrize(("solution", "changes", "words"), CALIBRATIONS_OUTSIDE_A_DECLARED_SET)
def test_a_calibration_outside_a_declared_set_is_refused_naming_the_set(
    application_module, solution, changes, words
):
    with pytest.raises(ValueError) as refused:
        bound_stage(
            application_module,
            solution,
            {"calibration": {**PERFECT_FORESIGHT_CALIBRATION, **changes}},
        )
    assert words in str(refused.value)


def test_a_growth_factor_equal_to_the_interest_factor_is_refused_since_human_wealth_has_no_value(
    application_module,
):
    with pytest.raises(ConstructionError) as refused:
        bound_stage(
            application_module,
            "closed form",
            {"calibration": {**PERFECT_FORESIGHT_CALIBRATION, "Γ": 1.04}},
        )
    assert refused.value.rule == "derived-parameter"
    assert "the derived parameter h_lim, defined as `1/(1 - Γ/R)`, has no value" in str(
        refused.value
    )


@pytest.mark.parametrize(
    "solution",
    [
        pytest.param("endogenous grid", id="endogenous-grid-method"),
        pytest.param("closed form", id="closed-form"),
    ],
)
def test_a_return_patience_factor_that_computes_to_one_is_refused_by_its_declared_set(
    application_module, solution
):
    with pytest.raises(ValueError) as refused:
        bound_stage(application_module, solution, CALIBRATION_ONE_ROUNDING_STEP_BELOW_THE_BOUND)
    phrases = (
        "derived parameter 'q'",
        "the value 1.0 of q",
        "lies outside the declared set (0, 1) at β = 0.8999999999999999, ρ = 2.0, R = 0.9",
    )
    assert [phrase for phrase in phrases if phrase not in str(refused.value)] == []


def test_gridded_route_refuses_q_of_one_where_its_definition_declares_no_set(
    application_module, perfect_foresight_stage_file
):
    q_with_its_set = "q : (0,1) := "
    assert perfect_foresight_stage_file["text"].count(q_with_its_set) == 1
    stage = stage_from_text(
        perfect_foresight_stage_file["text"].replace(q_with_its_set, "q := "),
        perfect_foresight_stage_file["origin"],
    )
    stage = methodize(stage, application_module.source(application_module.GRIDDED_METHODS))
    stage = stage.bind(CALIBRATION_ONE_ROUNDING_STEP_BELOW_THE_BOUND)
    stage = stage.bind({"settings": {"n_a": 5, "a_min": -10.0, "a_max": 60.0}})
    with pytest.raises(ValueError, match=r"return impatience condition q < 1"):
        application_module.gridded_route(stage)


def test_the_closed_form_refuses_q_of_one_by_the_condition_kappa_above_zero_if_q_declares_no_set(
    application_module, perfect_foresight_stage_file
):
    q_with_its_set = "q : (0,1) := "
    assert perfect_foresight_stage_file["text"].count(q_with_its_set) == 1
    stage = stage_from_text(
        perfect_foresight_stage_file["text"].replace(q_with_its_set, "q := "),
        perfect_foresight_stage_file["origin"],
    )
    stage = methodize(stage, application_module.source(application_module.METHODS))
    # κ = 1 - q computes to zero, and κ ∈ (0, inf] is the condition of the
    # negative power κ^(-ρ)
    with pytest.raises(ValueError, match=r"κ ∈ \(0, inf\]"):
        stage.bind(CALIBRATION_ONE_ROUNDING_STEP_BELOW_THE_BOUND)


def test_gridded_route_refuses_a_grid_of_savings_below_the_natural_borrowing_limit(
    application_module,
):
    # the number of levels of savings n_a, then the bounds a_min and a_max
    stage = application_module.gridded_stage(
        50, -40.0, 60.0, {"calibration": {"β": 0.90, "ρ": 2.0, "R": 1.04, "Γ": 1.01}}
    )
    # L = 1 - 1/(1 - 1.01/1.04), about -33.7, is the natural borrowing limit of
    # the second calibration
    with pytest.raises(ValueError, match="at or below the natural borrowing limit"):
        application_module.gridded_route(stage)


# each function of the closed form of the application's module, with the
# offset from L of a point at which total wealth is not positive: 0 for the
# point L itself, -1 for the point one below L. The test of this table calls
# each function at two points: the resources 0, which lie above the natural
# borrowing limit L = -51, and that point.
NONPOSITIVE_TOTAL_WEALTH = [
    pytest.param("consumption", 0.0, id="consumption-at-the-limit"),
    pytest.param("value", -1.0, id="decision-value-below-the-limit"),
    pytest.param("marginal", 0.0, id="decision-marginal-value-at-the-limit"),
    pytest.param("arrival_value", 0.0, id="arrival-value-at-the-limit"),
    pytest.param("arrival_marginal", -1.0, id="arrival-marginal-value-below-the-limit"),
]


@pytest.mark.parametrize(("function", "offset_from_the_limit"), NONPOSITIVE_TOTAL_WEALTH)
def test_the_applications_closed_form_functions_refuse_a_point_without_positive_total_wealth(
    baseline_closed_form, function, offset_from_the_limit
):
    point = baseline_closed_form.limit + offset_from_the_limit
    with pytest.raises(ValueError, match="total wealth"):
        getattr(baseline_closed_form, function)(np.array([0.0, point]))


# the solution by the endogenous grid method against the closed-form solution


@pytest.mark.parametrize("comparison", SAVINGS_GRIDS)
def test_the_consumption_that_gridded_route_computes_agrees_with_the_closed_form_consumption(
    gridded_comparisons, comparison
):
    assert gridded_comparisons[comparison].difference < 1e-9


@pytest.mark.parametrize("comparison", SAVINGS_GRIDS)
def test_the_comparison_with_the_closed_form_interpolates_each_of_its_401_points(
    gridded_comparisons, comparison
):
    record = gridded_comparisons[comparison]
    assert (record.interpolated, record.extrapolated) == (401, 0)


@pytest.mark.parametrize("comparison", SAVINGS_GRIDS)
def test_gridded_route_converges_below_its_tolerance(gridded_comparisons, comparison):
    assert gridded_comparisons[comparison].route.change < 1e-12


@pytest.mark.parametrize("comparison", SAVINGS_GRIDS)
def test_gridded_route_reports_its_extended_points_at_each_iteration(
    gridded_comparisons, comparison
):
    record = gridded_comparisons[comparison]
    assert len(record.route.extended) == record.iterations


def test_the_record_of_a_comparison_holds_the_fields_n_a_iterations_difference_and_route(
    gridded_comparisons,
):
    record = gridded_comparisons["50 levels of savings"]
    assert {"n_a", "iterations", "difference", "route"} <= set(vars(record))


def test_the_fixed_point_evaluates_resources_inside_its_pairs_by_its_linear_evaluator(
    gridded_comparisons, perfect_foresight_solutions
):
    route, resources = (
        gridded_comparisons["50 levels of savings"].route,
        perfect_foresight_solutions.resources,
    )
    assert np.array_equal(route.evaluate(resources), route.policy(resources))


def test_the_fixed_point_refuses_a_point_beyond_its_pairs_unless_extrapolation_is_asked_for(
    application_module, gridded_comparisons
):
    # the endpoint-secant extension of the application's module continues the
    # secant of the first or the last interval beyond the nodes, on m > L
    # alone, and refuses a value that is not finite or not feasible
    route = gridded_comparisons["50 levels of savings"].route
    beyond = np.array([route.knots[-1] + 10.0])
    with pytest.raises(ValueError, match="outside the pairs"):
        route.evaluate(beyond)
    with pytest.warns(UserWarning, match="endpoint-secant extension gives 1 of the 1 points"):
        extended = route.evaluate(beyond, extrapolate=True)
    assert np.array_equal(
        extended,
        route.policy.extend(beyond, application_module.EndpointSecant(route.limit)).values,
    )


def test_the_fixed_point_refuses_to_extend_its_policy_to_the_natural_borrowing_limit(
    gridded_comparisons,
):
    route = gridded_comparisons["50 levels of savings"].route
    with pytest.raises(ValueError, match="restricted to the economic domain"):
        route.evaluate(np.array([route.limit]), extrapolate=True)


# the Linear and PCHIP evaluators of the application's module for the decision
# value and the arrival value on 5, 50 and 500 nodes from -30 to 50; the
# rounding allowance of each comparison is 64 times the machine epsilon times
# the largest absolute value at the nodes


VALUE_EVALUATORS = [
    pytest.param("Linear", "decision", id="linear-decision-value"),
    pytest.param("Linear", "arrival", id="linear-arrival-value"),
    pytest.param("pchip", "decision", id="pchip-decision-value"),
    pytest.param("pchip", "arrival", id="pchip-arrival-value"),
]


@pytest.mark.parametrize(("word", "value"), VALUE_EVALUATORS)
def test_the_error_of_a_value_evaluator_falls_at_each_refinement_of_its_nodes(
    value_interpolations, word, value
):
    rows = [getattr(value_interpolations[(word, count)], value) for count in (5, 50, 500)]
    assert all(
        fine.error < coarse.error or coarse.error <= coarse.allowance
        for coarse, fine in zip(rows, rows[1:])
    )


@pytest.mark.parametrize(("word", "value"), VALUE_EVALUATORS)
def test_the_record_of_a_value_interpolation_counts_its_1000_points_as_interpolated(
    value_interpolations, word, value
):
    rows = [getattr(value_interpolations[(word, count)], value) for count in (5, 50, 500)]
    assert all((row.interpolated, row.extrapolated) == (1000, 0) for row in rows)


@pytest.mark.parametrize(
    "value",
    [pytest.param("decision", id="decision-value"), pytest.param("arrival", id="arrival-value")],
)
def test_the_error_of_the_linear_value_evaluator_lies_within_its_interpolation_bound(
    value_interpolations, value
):
    rows = [getattr(value_interpolations[("Linear", count)], value) for count in (5, 50, 500)]
    assert all(row.error <= row.bound + row.allowance for row in rows)


# the three-point estimate of the slope at an end node is
# ((2h₀ + h₁)δ₀ - h₀δ₁)/(h₀ + h₁), for the widths h₀ and h₁ and the secants δ₀
# and δ₁ of the two intervals next to that end; at equally spaced nodes it is
# (3δ₀ - δ₁)/2, so (3 × 1 - (-0.5))/2 = 1.75 at the first node of the next test
# and (3 × (-3) - 1.5)/2 = -5.25 at its last


def test_the_applications_pchip_gives_zero_interior_and_three_point_end_slopes_at_six_nodes(
    application_module,
):
    # the secants on the two sides of each interior node differ in sign or one
    # is zero
    evaluator = application_module.Pchip(range(6), [0.0, 1.0, 0.5, 0.5, 2.0, -1.0])
    assert evaluator.slopes.tolist() == [1.75, 0.0, 0.0, 0.0, 0.0, -5.25]


def test_the_applications_pchip_limits_an_end_slope_to_three_times_the_end_secant(
    application_module,
):
    # at the nodes 0, 3, 3.2 and 4 with the values 0, 0.3, -2 and 1, the
    # three-point estimate at the first node,
    # ((2 × 3 + 0.2) × 0.1 - 3 × (-11.5))/3.2 = 10.975, exceeds three times the
    # first secant 0.1, whose sign differs from the sign of the second secant
    # -11.5, so the first slope is 3 × 0.1 = 0.3
    evaluator = application_module.Pchip([0.0, 3.0, 3.2, 4.0], [0.0, 0.3, -2.0, 1.0])
    assert evaluator.slopes[0] == pytest.approx(0.3)


# the nodes, the values, the slopes and the absolute tolerance of each
# comparison at unequally spaced nodes; both rows are the slopes that the
# PchipInterpolator of SciPy 1.14.1 gives. The first row is also derived by
# hand: with the widths 1, 2 and 0.5 and the secants 1, 0.5 and 4, the
# interior slopes are the weighted harmonic means 9/(5/1 + 4/0.5) = 9/13 and
# 7.5/(3/0.5 + 4.5/4) = 20/19, for the weights 2h_k + h_(k-1) and
# h_k + 2h_(k-1), and the end slopes are the three-point estimates
# ((2 + 2) × 1 - 1 × 0.5)/3 = 7/6 and ((1 + 2) × 4 - 0.5 × 0.5)/2.5 = 4.7
UNEQUALLY_SPACED_NODES = [
    pytest.param(
        [0.0, 1.0, 3.0, 3.5],
        [0.0, 1.0, 2.0, 4.0],
        [7 / 6, 9 / 13, 20 / 19, 4.7],
        None,
        id="slopes-derived-by-hand",
    ),
    pytest.param(
        [0.0, 0.1, 3.0, 4.0],
        [0.0, 0.01, 30.0, 31.0],
        [0.0, 0.15177125506072875, 1.6085073025827212, 0.0],
        1e-15,
        id="end-slopes-set-to-zero",
    ),
]


@pytest.mark.parametrize(
    ("nodes", "values", "slopes", "absolute_tolerance"), UNEQUALLY_SPACED_NODES
)
def test_the_applications_pchip_gives_the_slopes_of_scipys_interpolator_at_unequal_spacing(
    application_module, nodes, values, slopes, absolute_tolerance
):
    assert application_module.Pchip(nodes, values).slopes.tolist() == pytest.approx(
        slopes, rel=1e-12, abs=absolute_tolerance
    )


# the derivatives of the evaluators of the decision value on five nodes, at a
# point 10⁻⁹ left of the node -10 and at the node
POINTS_LEFT_OF_AND_AT_A_NODE = [-10.0 - 1e-9, -10.0]


@pytest.mark.parametrize(
    "word", [pytest.param("Linear", id="linear"), pytest.param("pchip", id="pchip")]
)
def test_a_value_evaluator_offers_the_derivatives_that_its_family_records(
    value_evaluators_on_five_nodes, word
):
    offered = value_evaluators_on_five_nodes[word].derivatives
    assert [
        (derivative.coordinate, derivative.order, derivative.shape) for derivative in offered
    ] == [("m", order, ()) for order in families()[word].derivatives]


def test_the_slope_of_the_linear_evaluator_is_larger_left_of_a_node_than_at_it(
    value_evaluators_on_five_nodes,
):
    left, at_the_node = value_evaluators_on_five_nodes["Linear"].derivative(
        POINTS_LEFT_OF_AND_AT_A_NODE, 1
    )
    # the decision value is concave
    assert left > at_the_node


def test_the_first_derivative_of_the_pchip_evaluator_is_continuous_at_a_node(
    value_evaluators_on_five_nodes,
):
    first = value_evaluators_on_five_nodes["pchip"].derivative(POINTS_LEFT_OF_AND_AT_A_NODE, 1)
    assert np.ptp(first) < 1e-6


def test_the_second_derivative_of_the_pchip_evaluator_jumps_at_a_node(
    value_evaluators_on_five_nodes,
):
    second = value_evaluators_on_five_nodes["pchip"].derivative(POINTS_LEFT_OF_AND_AT_A_NODE, 2)
    assert 1e-6 < np.ptp(second)


def test_the_derivative_of_pchip_on_500_nodes_lies_near_the_authored_envelope_condition(
    application_module, baseline_closed_form, gridded_envelope_condition
):
    nodes, sample = (
        np.linspace(-30.0, 50.0, 500),
        application_module.evaluation_sample(-30.0, 50.0),
    )
    envelope_values = gridded_envelope_condition(c=baseline_closed_form.consumption(sample))
    evaluator = application_module.Pchip(nodes, baseline_closed_form.value(nodes))
    assert np.max(np.abs(evaluator.derivative(sample) - envelope_values) / envelope_values) < 1e-4


# the converged policy near the natural borrowing limit, on total wealth from
# 10⁻³ to 1


# the mark of the three tests of this part, each of which reads the solution
# that `gridded_route` computes on the grid of savings near the natural
# borrowing limit
NEAR_LIMIT_KNOWN_FAILURE = pytest.mark.xfail(
    strict=True,
    reason="The test expects the function `gridded_route` to compute the solution on 50 "
    "levels of savings from L + 10⁻⁴ to L + 2, a grid that lies below zero, as the notebook "
    "of the application, `closed-form-and-grid.ipynb`, does under its heading `Near the "
    "borrowing limit`. Today `gridded_route` takes in the human wealth 0 at its first step, "
    "where its natural borrowing limit is 0 and no level of savings of that grid lies above "
    "it, and it refuses the grid: `!Linear needs at least two nodes; it is given 0`.",
)


@NEAR_LIMIT_KNOWN_FAILURE
@pytest.mark.parametrize(
    ("measure", "bound"),
    [
        pytest.param("policy_error", 1e-8, id="relative-policy-error"),
        pytest.param("euler", 1e-8, id="relative-euler-residual"),
        pytest.param("bellman", 1e-10, id="scaled-bellman-residual"),
    ],
)
def test_near_the_natural_borrowing_limit_the_converged_policy_meets_the_closed_form(
    near_limit_checks, measure, bound
):
    assert getattr(near_limit_checks, measure) < bound


@NEAR_LIMIT_KNOWN_FAILURE
def test_the_record_of_the_near_limit_checks_counts_its_61_points_as_interpolated(
    near_limit_checks,
):
    assert (near_limit_checks.interpolated, near_limit_checks.extrapolated) == (61, 0)


@NEAR_LIMIT_KNOWN_FAILURE
def test_the_converged_policy_near_the_limit_refuses_a_point_below_its_first_pair(
    perfect_foresight_near_route, baseline_closed_form
):
    with pytest.raises(ValueError, match="outside the closed node interval"):
        perfect_foresight_near_route.policy(baseline_closed_form.limit + 1e-5)


# the failures of the endogenous grid iteration


def test_gridded_route_is_refused_when_its_iterations_end_before_it_converges(
    application_module, perfect_foresight_solutions
):
    # the gridded stage on 5 levels of savings from -40 to 60, allowed three
    # iterations
    with pytest.raises(ValueError, match="limit of iterations"):
        application_module.gridded_route(
            perfect_foresight_solutions.comparisons[5].gridded, iterations=3
        )


def test_gridded_route_refuses_a_marginal_value_that_is_not_finite(application_module):
    # the number of levels of savings n_a, then the bounds a_min and a_max
    stage = application_module.gridded_stage(
        5, -40.0, 60.0, {"calibration": {**PERFECT_FORESIGHT_CALIBRATION, "ρ": 400.0}}
    )
    # at ρ = 400 the marginal value underflows
    with pytest.raises(ValueError, match="not finite"):
        application_module.gridded_route(stage)


def test_gridded_route_refuses_an_extension_that_leaves_the_feasible_set(
    application_module,
):
    # the savings from 0.5 to 0.6 lie above the limit of every step
    narrow_savings = np.linspace(0.5, 0.6, 5)
    # the number of levels of savings n_a, then the bounds a_min and a_max
    stage = application_module.gridded_stage(
        5, 0.5, 0.6, {"calibration": {**PERFECT_FORESIGHT_CALIBRATION, "ρ": 2.5}}
    )
    with pytest.raises(ValueError, match="leaves the feasible set"):
        application_module.gridded_route(
            stage, initial=(narrow_savings + 1.0, np.linspace(1.0, 2.0, 5))
        )


def test_gridded_route_computes_human_wealth_step_by_step(application_module):
    record = application_module.comparison(50, -40.0, 60.0, np.linspace(-30.0, 50.0, 401))
    closed = application_module.closed_form_stage()
    assert record.route.human_wealth == pytest.approx(closed.par["h_lim"].value - 1, abs=1e-9)
    assert record.route.limit == pytest.approx(closed.par["L_lim"].value, abs=1e-9)
    assert record.difference < 1e-9 and record.route.change < 1e-12


# the refusals of the scalar evaluators


# each construction that a scalar evaluator of the application refuses, given
# the module, with a phrase of the refusal. An evaluator is constructed from
# its nodes, then its values, and is then called at a point, differentiated at
# a point to an order, or extended to points by the endpoint-secant extension
# whose argument is the natural borrowing limit
EVALUATOR_REFUSALS = [
    pytest.param(
        lambda application_module: application_module.Linear([0.0], [1.0]),
        "at least two nodes",
        id="one-node",
    ),
    pytest.param(
        lambda application_module: application_module.Pchip([0.0, 1.0, 2.0], [1.0, 2.0]),
        "one value aligned with each node",
        id="a-value-missing",
    ),
    pytest.param(
        lambda application_module: application_module.Linear([0.0, 1.0], [[1.0, 2.0], [3.0, 4.0]]),
        "one-dimensional",
        id="values-on-two-coordinates",
    ),
    pytest.param(
        lambda application_module: application_module.Linear([0.0, 2.0, 1.0], [1.0, 2.0, 3.0]),
        "strictly increasing",
        id="nodes-out-of-order",
    ),
    pytest.param(
        lambda application_module: application_module.Pchip([0.0, 1.0, 1.0], [1.0, 2.0, 3.0]),
        "neither sorted nor merged",
        id="a-repeated-node",
    ),
    pytest.param(
        lambda application_module: application_module.Linear([0.0, math.inf], [1.0, 2.0]),
        "not finite",
        id="a-node-that-is-not-finite",
    ),
    pytest.param(
        lambda application_module: application_module.Pchip([0.0, 1.0], [math.nan, 2.0]),
        "not finite",
        id="a-value-that-is-not-finite",
    ),
    # 2^53 + 1 has no floating-point number of its own and converts to 2^53
    pytest.param(
        lambda application_module: application_module.Linear([2**53, 2**53 + 1], [1.0, 2.0]),
        "merges distinct nodes",
        id="nodes-that-the-conversion-merges",
    ),
    pytest.param(
        lambda application_module: application_module.Linear([0.0, 1.0], [1.0, 2.0])(1.5),
        "outside the closed node interval",
        id="a-point-outside-the-nodes",
    ),
    pytest.param(
        lambda application_module: application_module.Pchip([0.0, 1.0, 2.0], [1.0, 2.0, 4.0])(
            -0.5
        ),
        "PCHIP extrapolation is refused",
        id="a-pchip-extrapolation",
    ),
    pytest.param(
        lambda application_module: application_module.Linear([0.0, 1.0], [1.0, 2.0]).derivative(
            0.5, 2
        ),
        "offers the derivatives of orders 1",
        id="a-derivative-order-not-offered",
    ),
    # the point -2 lies below the limit -1
    pytest.param(
        lambda application_module: application_module.Linear([0.0, 1.0], [0.5, 1.0]).extend(
            [-2.0], application_module.EndpointSecant(-1.0)
        ),
        "restricted to the economic domain",
        id="an-extension-below-the-limit",
    ),
    # the secant 1.9 of the first interval gives c = 0.1 - 0.5 × 1.9 < 0 at
    # the point -0.5
    pytest.param(
        lambda application_module: application_module.Linear([0.0, 1.0], [0.1, 2.0]).extend(
            [-0.5], application_module.EndpointSecant(-1.0)
        ),
        "leaves the feasible set",
        id="an-infeasible-extension",
    ),
]


@pytest.mark.parametrize(("construction", "words"), EVALUATOR_REFUSALS)
def test_the_scalar_evaluators_refuse_data_and_points_outside_their_rules(
    application_module, construction, words
):
    with pytest.raises(ValueError) as refused:
        construction(application_module)
    assert words in str(refused.value)
