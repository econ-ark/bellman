"""The grids of a stage: the grid entry of a task and the shapes of its
factors, the settings that a grid names, the construction of a grid at the
settings that settingization binds, the requirements of a grid, the realized
grids that the kernels of a builder hold, the exact comparison of two grids,
and the bounds of a grid decided at the calibration."""

import pickle
from fractions import Fraction

import numpy
import pytest
from application_files import (
    BUFFER_STOCK_BASELINE_CALIBRATION,
    BUFFER_STOCK_SETTINGS,
    ROOT,
)
from stage_builders import method_argument, stage_from_text
from stage_texts import (
    EGM_STAGE,
    GRID_STAGE,
    GRID_VALUES,
    SAVINGS_GRID_SETTINGS,
    SAVINGS_GRID_VALUES,
    TWO_NODES_CALIBRATION,
    TWO_STATE_GRID_STAGE,
    ZERO_DRAW_PROBABILITY_LINE,
    buffer_stock_methods_text,
    buffer_stock_text,
    buffer_stock_text_with_changes,
    changed,
)

from bellman.native.records import Refusal
from bellman.refusal_examples import INVERSE_EULER, TWO_NODES
from bellman.refusals import ConstructionError
from bellman.stage import method_types, to_source
from bellman.stage.binding_verbs import calibrate, configure, methodize
from bellman.stage.grids import RealizedGrid, same_grid
from bellman.stage.representations import supports_equal
from bellman.stage.sources import load_settings
from bellman.trellis import elaborate_trellis, specify_trellis

# The stage texts of the grid stage are `GRID_STAGE` and
# `TWO_STATE_GRID_STAGE`; the fixture `grid_stage_with_one_addition` unions one
# of them with a methods file whose first line is its header and whose next
# seven lines declare the settings of `GRID_VALUES`: two points of the
# control's feasible set (n_c = 2), m from 1 to 2 in two points and z from -1
# to 1 in two points.

# the entry that types value function iteration at the backward decision
# builder `cntn_to_dcsn` of the grid stage
VFI = "cntn_to_dcsn.method : !valuemax\n"


# the fibred grid of the methodization page: each state m of the base
# B = {1, 2} paired with n_c points of the feasible set Γ_c(m) = [0, m]
FIBRED = "!Fibred(base=!Points(nodes=B), fibre=!Cartesian(c=(Γ_c, n_c)))"


# three grids of the other two grid constructors, each with a requirement that
# it satisfies: evenly spaced points of m, written by `!Cartesian`, and the
# points P and no points, each written by `!Points`
SPACED_GRID = "!Cartesian(m=(m_lo, m_hi, n_m), require=!UniformCartesian)"


LISTED_GRID = "!Points(nodes=P, require=!UniformCartesian)"


EMPTY_GRID = "!Points(require=!Empty)"


# the entries of a product of factors of m and z at the `!valuemax` builder and
# of the points P at its Evaluation, the declaration of P on pairs, and the
# settings that list the four points of the product in another order
PRODUCT_AND_POINTS_ON_M_AND_Z = (
    VFI + "cntn_to_dcsn.grid : !Cartesian(m=(m_lo, m_hi, n_m), z=(z_lo, z_hi, n_z))\n"
    "cntn_to_dcsn.evaluate.method : !Linear\n"
    "cntn_to_dcsn.evaluate.grid : !Points(nodes=P)\n"
)


P_ON_FOUR_PAIRS = "P : X2 × X2 × X2 × X2\n"


PRODUCT_IN_ANOTHER_ORDER = {
    **GRID_VALUES,
    "P": [[2.0, 1.0], [1.0, -1.0], [2.0, -1.0], [1.0, 1.0]],
}


# the declaration of P on a product of four nonnegative reals
P_ON_FOUR_REALS = "P : ℝ₊ × ℝ₊ × ℝ₊ × ℝ₊\n"


# the entries of `!valuemax` at the builder with the fibred grid, and the same
# entries with a feasible factor written without `!Fibred` at the builder's
# Evaluation
VFI_ON_FIBRED = VFI + f"cntn_to_dcsn.grid : {FIBRED}\n"


FIBRED_AND_A_FAMILY = (
    VFI_ON_FIBRED + "cntn_to_dcsn.evaluate.method : !Linear\n"
    "cntn_to_dcsn.evaluate.grid : !Cartesian(c=(Γ_c, n_c))\n"
)


# The inverse Euler form is the text `INVERSE_EULER` of
# `bellman.refusal_examples`, the consumption stage whose policy block writes
# the candidate, the grid line and the identification. Here it is named
# `grids`, as the methods file of `grid_stage_with_one_addition` is, with the
# base A and the feasible set Γ_c that a fibred grid at its policy reads.
INVERSE_EULER_WITH_A_FIBRE = changed(
    INVERSE_EULER, ("@stage: t\n", "@stage: grids\nA := {1, 2}\nΓ_c(x : ℝ₊) := [0, x]\n")
)


# A choice of two controls, c on [0, m] and h on [0, m - c], whose joint
# feasible set is coupled, in the form of the durables application's
# adjuster_cons stage.
TWO_CONTROL_GRID_STAGE = """@stage: grids
B := {1, 2}
Xm := ℝ₊
Γ_c(m : Xm) := [0, m]
Γ_h(x : ℝ₊) := [0, x]
𝑢(c : ℝ₊, h : ℝ₊) := c + h
[id=dcsn_to_cntn, (m : Xm, c : ℝ₊ @ !ctrl, h : ℝ₊ @ !ctrl) : !dcsn -> (a : ℝ₊) : !cntn] {
    a = m - c - h
}
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, c, h) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {
    V = 𝑢(c, h) + V[>]
}
[id=policy, (V[>] : ℝ @ !vlu) : !cntn -> (c : ℝ₊ @ !ctrl, h : ℝ₊ @ !ctrl) : !dcsn] {
    (c, h) = argmax_{c : Γ_c(m), h : Γ_h(m - c)}(𝑢(c, h) + V[>]) :: [id=optimality]
}
"""


# The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
# whose decision value is the sum of two authored nodes, `first` and `second`,
# each the expectation E_{y,z} of the discounted continuation value. In
# `TWO_NODES_STAGE_TEXT` its backward decision builder is typed in its header:
# value function iteration on a grid of evenly spaced points of the decision
# state k_d and of points of the feasible set Γ of the control c; linear
# interpolation at the authored node `first` on a grid of the node set
# `K_nodes` of k_d and of the quadrature nodes of the shock y; and
# Gauss-Hermite quadrature for the expectation, with one node count for each
# shock.
TWO_NODES_STAGE_TEXT = changed(
    TWO_NODES,
    (
        "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {",
        "[id=cntn_to_dcsn, method : !valuemax(tol=tol_v), "
        "(V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn\n"
        "    | grid : !Cartesian(k_d=(k_min, k_max, n_k), c=(Γ, n_c))\n"
        "    | first.evaluate.method : !Linear"
        " | first.evaluate.grid : !Cartesian(k_d=K_nodes, y=E_y_z)\n"
        "    | E_y_z.method : !gauss_hermite(n_y=n_y_nodes, n_z=n_z_nodes)] {",
    ),
)


TWO_NODES_SETTINGS = """@methods: two_nodes
tol_v : ℝ₊₊          :: ["tolerance of value function iteration"]
k_min : ℝ            :: ["lower bound of the capital grid"]
k_max : ℝ            :: ["upper bound of the capital grid"]
n_k : ℕ              :: ["number of points of the capital grid"]
n_c : ℕ              :: ["number of candidate shares"]
n_y_nodes : ℕ        :: ["quadrature nodes of the first shock"]
n_z_nodes : ℕ        :: ["quadrature nodes of the second shock"]
K_nodes : ℝ × ℝ × ℝ  :: ["the nodes of the first node's capital grid"]
"""


TWO_NODES_VALUES = {
    "tol_v": 1e-6,
    "k_min": -1.0,
    "k_max": 2.0,
    "n_k": 12,
    "n_c": 5,
    "n_y_nodes": 7,
    "n_z_nodes": 5,
    "K_nodes": [-0.5, 0.5, 1.5],
}


# A stage `two` whose block `cntn_to_dcsn` writes, for the decision value V of
# the two states x_d and y_d, a derivative line in each state. The header of
# its backward decision builder types the value and each derivative apart, each
# by an entry of its own; the settings that the grid of D_{x_d}V names are
# declared by the methods file `TWO_DERIVATIVES_SETTINGS`.
TWO_DERIVATIVES = """@stage: two
β : (0,1)
[id=arvl_to_dcsn, (x : ℝ, y : ℝ) : !arvl -> (x_d : ℝ, y_d : ℝ) : !dcsn] {
    x_d = x
    y_d = y
}
[id=dcsn_to_cntn, (x_d, y_d) : !dcsn -> (a : ℝ, b : ℝ) : !cntn] {
    a = x_d
    b = y_d
}
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn
    | evaluate[V].method : !Linear
    | evaluate[D_{x_d}V].method : !pchip
    | evaluate[D_{x_d}V].grid : !Cartesian(x_d=(x_min, x_max, n_x), y_d=(y_min, y_max, n_y))
    | evaluate[D_{y_d}V].method : !Linear] {
    V = β*V[>]
    D_{x_d}V = β*D_{a}V[>]
    D_{y_d}V = β*D_{b}V[>]
}
[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    V[<] = V
}
"""


TWO_DERIVATIVES_SETTINGS = (
    "@methods: two\nx_min : ℝ\nx_max : ℝ\nn_x : ℕ\ny_min : ℝ\ny_max : ℝ\nn_y : ℕ\n"
)


# the stage `two` without the grid entry of D_{x_d}V, and a grid entry with no
# method word at the Evaluation of its backward decision builder
TWO_DERIVATIVES_WITHOUT_A_GRID = changed(
    TWO_DERIVATIVES,
    (
        "    | evaluate[D_{x_d}V].grid : "
        "!Cartesian(x_d=(x_min, x_max, n_x), y_d=(y_min, y_max, n_y))\n",
        "",
    ),
)


GRID_WITHOUT_A_METHOD = "cntn_to_dcsn.evaluate.grid : !Cartesian(x_d=(x_min, x_max, n_x))\n"


GRID_WITHOUT_A_METHOD_ADDITION = {
    "text": TWO_DERIVATIVES_SETTINGS + GRID_WITHOUT_A_METHOD,
    "origin": "methods.bl",
}


# the stage file `noport.bl` of the portfolio application,
# `applications/portfolio-choice`, with no portfolio share
NOPORT = "applications/portfolio-choice/declaration/stages/noport/noport.bl"


# the methods file that types linear interpolation, with the handler
# "factory", on a grid of wealth at the Evaluation of the backward decision
# builder of noport.bl, and declares the three settings that its factor names
NOPORT_GRID = {
    "text": "@methods: noport\n"
    "wealth_min : ℝ\nwealth_max : ℝ\nwealth_points : ℕ\n"
    "cntn_to_dcsn.evaluate.method : !Linear\n"
    'cntn_to_dcsn.evaluate.handler : "factory"\n'
    "cntn_to_dcsn.evaluate.grid : !Cartesian(k_d=(wealth_min, wealth_max, wealth_points))\n",
    "origin": "noport.methods.bl",
}


# the declaration of the lower bound of the grid of assets in the methods
# file of the buffer-stock application, on the set Xa of savings and assets,
# and the same declaration on the reals, a wider set, so that the check of
# the grid alone decides the bound; the two texts have one length, so that
# the columns of the file stay aligned
LOWER_BOUND_ON_XA = "k_min : Xa "


LOWER_BOUND_ON_THE_REALS = "k_min : ℝ  "


# the grid stage on the set Xm := [m_Low, inf), whose lower endpoint is a
# parameter, and the settings that list the points 0.5, 1 and 2 of m
LOWER_BOUNDED_GRID_STAGE = changed(GRID_STAGE, ("Xm := ℝ₊\n", "m_Low : ℝ₊\nXm := [m_Low, inf)\n"))


THREE_LISTED_VALUES = {**GRID_VALUES, "P": [0.5, 1.0, 2.0]}


# the entries of `!valuemax` at the builder `cntn_to_dcsn` with a grid of the
# points P, and with a grid of evenly spaced points of m
VFI_ON_THE_POINTS_P = VFI + "cntn_to_dcsn.grid : !Points(nodes=P)\n"


VFI_ON_SPACED_POINTS = VFI + "cntn_to_dcsn.grid : !Cartesian(m=(m_lo, m_hi, n_m))\n"


# the declaration of P on a product of three reals
P_ON_THREE_REALS = "P : ℝ × ℝ × ℝ\n"


# a realized grid (constructor, coordinates, points) of three points on m,
# one of them the integer 2**53 + 1, which no floating-point number equals
GRID_WITH_A_LARGE_INTEGER = RealizedGrid("Points", ("m",), ((0.0,), (1,), (2**53 + 1,)))


def buffer_stock_with_a_borrowing_limit(methods):
    """The buffer-stock stage methodized by `methods`, on the set of savings
    `Xa := [a_Art, inf)` of an artificial borrowing limit `a_Art`."""
    text = buffer_stock_text_with_changes(
        ("Xa := ℝ", "Xa := [a_Art, inf)"),
        (ZERO_DRAW_PROBABILITY_LINE, ZERO_DRAW_PROBABILITY_LINE + "a_Art : (-inf, 0]\n"),
    )
    stage = stage_from_text(text, "buffer_stock.bl")
    return methodize(stage, {"text": methods, "origin": "methods.bl"})


# the baseline calibration of the buffer-stock stage,
# `BUFFER_STOCK_BASELINE_CALIBRATION`, is R = 1.03, β = 0.96, Γ = 1.03, ρ = 2,
# σ_ψ = σ_ξ = 0.1 and p_zero = 0.005
def calibration_at(limit):
    """The baseline calibration of the buffer-stock stage with the artificial
    borrowing limit `a_Art` at `limit`."""
    return {"calibration": {**BUFFER_STOCK_BASELINE_CALIBRATION, "a_Art": limit}}


@pytest.fixture(scope="module")
def buffer_stock_methods():
    """The text of the two additions of the buffer-stock application."""
    return buffer_stock_methods_text()


@pytest.fixture(scope="module")
def buffer_stock_settings():
    """The settings file of the buffer-stock application as a mapping, with
    960 points of the assets k from 0.001 to 20."""
    return load_settings(ROOT / BUFFER_STOCK_SETTINGS)


@pytest.fixture(scope="module")
def noport_text():
    """The text of the stage file noport.bl."""
    return (ROOT / NOPORT).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def noport_with_a_grid(noport_text):
    """The stage of noport.bl with the methods file `NOPORT_GRID` read into
    it; the tests only query it."""
    return methodize(stage_from_text(noport_text, NOPORT), NOPORT_GRID)


@pytest.fixture(scope="module")
def fibred_stage(grid_stage_with_one_addition):
    """The grid stage with the fibred grid `FIBRED` at its `!valuemax` builder,
    settingized at `GRID_VALUES`; the tests only query it."""
    return configure(grid_stage_with_one_addition(VFI_ON_FIBRED), GRID_VALUES)


@pytest.fixture(scope="module")
def stage_with_a_grid_and_a_family(grid_stage_with_one_addition):
    """The grid stage with the entries `FIBRED_AND_A_FAMILY`, settingized at
    `GRID_VALUES`; the tests only query it."""
    return configure(grid_stage_with_one_addition(FIBRED_AND_A_FAMILY), GRID_VALUES)


@pytest.fixture(scope="module")
def stage_with_a_derived_share(grid_stage_with_one_addition):
    """The grid stage with the derived parameter s := q/2 in its feasible set,
    parameterized and settingized; the tests only query it."""
    text = changed(
        GRID_STAGE, ("Γ_c(m : Xm) := [0, m]\n", "q : ℝ₊₊\ns := q/2\nΓ_c(m : Xm) := [0, s*m]\n")
    )
    stage = grid_stage_with_one_addition(VFI_ON_FIBRED, text=text)
    stage = stage.bind({"calibration": {"q": 4.0}})
    return stage.bind({"settings": GRID_VALUES})


@pytest.fixture(scope="module")
def two_nodes_with_grids(stage_with_one_addition):
    """The stage `TWO_NODES_STAGE_TEXT` with the methods file
    `TWO_NODES_SETTINGS`; the tests only query it."""
    return stage_with_one_addition(TWO_NODES_STAGE_TEXT, TWO_NODES_SETTINGS)


@pytest.fixture(scope="module")
def settingized_two_nodes(stage_with_one_addition):
    """The stage `TWO_NODES_STAGE_TEXT` settingized at `TWO_NODES_VALUES`; the
    tests only query it."""
    stage = stage_with_one_addition(TWO_NODES_STAGE_TEXT, TWO_NODES_SETTINGS)
    return configure(stage, {"settings": TWO_NODES_VALUES})


@pytest.fixture(scope="module")
def two_derivatives_typed_apart(stage_with_one_addition):
    """The stage `TWO_DERIVATIVES` with the methods file of its settings; the
    tests only query it."""
    return stage_with_one_addition(TWO_DERIVATIVES, TWO_DERIVATIVES_SETTINGS)


@pytest.mark.parametrize(
    ("grid", "declarations"),
    [
        pytest.param(FIBRED, "", id="a fibred grid"),
        pytest.param(SPACED_GRID, "", id="evenly spaced points with a requirement"),
        pytest.param(LISTED_GRID, P_ON_FOUR_REALS, id="listed points with a requirement"),
        pytest.param(EMPTY_GRID, "", id="no points"),
    ],
)
def test_the_methods_of_a_stage_print_a_grid_of_each_constructor_as_it_is_written(
    grid_stage_with_one_addition, grid, declarations
):
    stage = grid_stage_with_one_addition(VFI + f"cntn_to_dcsn.grid : {grid}\n", declarations)
    assert str(stage.methods["cntn_to_dcsn"]) == f"!valuemax   {grid}"


# the four shapes of a factor: evenly spaced points of a state, points of a
# feasible set, a node set of a state, and the quadrature nodes of a shock
@pytest.mark.parametrize(
    ("address", "word", "grid"),
    [
        pytest.param(
            "cntn_to_dcsn",
            "!valuemax",
            "!Cartesian(k_d=(k_min, k_max, n_k), c=(Γ, n_c))",
            id="evenly spaced points of a state and points of a feasible set",
        ),
        pytest.param(
            "cntn_to_dcsn.first.evaluate",
            "!Linear",
            "!Cartesian(k_d=K_nodes, y=E_y_z)",
            id="a node set of a state and the quadrature nodes of a shock",
        ),
    ],
)
def test_a_factor_of_each_of_the_four_shapes_is_held_in_the_grid_of_its_task_as_written(
    two_nodes_with_grids, address, word, grid
):
    components = two_nodes_with_grids.methods[address]
    assert (components.word, to_source(components.grid)) == (word, grid)


def test_a_quadrature_typed_in_the_header_of_a_block_is_held_at_its_expectation(
    two_nodes_with_grids,
):
    components = two_nodes_with_grids.methods["cntn_to_dcsn.E_y_z"]
    assert str(components) == "!gauss_hermite(n_y=n_y_nodes, n_z=n_z_nodes)"


def test_the_row_of_a_method_names_the_states_on_which_its_grid_lies():
    # the table `method_types` writes `!gauss-hermite` with a hyphen; a methods
    # file writes the same word with an underscore, `!gauss_hermite`
    assert (
        method_types["!egm"].grid,
        method_types["!Linear"].grid,
        method_types["!gauss-hermite"].grid,
    ) == ("cntn", "output", None)
    assert "on the states of the continuation perch" in str(method_types["!egm"])


def test_the_grid_of_the_endogenous_grid_method_is_held_at_the_policy_with_its_handler(
    egm_stage_with_savings_grid_settings,
):
    egm = egm_stage_with_savings_grid_settings.methods["policy"]
    assert (egm.word, egm.handler, to_source(egm.grid)) == (
        "!egm",
        "cons-port:egm",
        "!Cartesian(a=(a_min, a_max, n_a, !expmult(nest=grid_phi)))",
    )


def test_the_grid_of_the_endogenous_grid_method_stands_at_the_policy_and_not_at_its_evaluation(
    egm_stage_with_savings_grid_settings,
):
    policy_grid = to_source(egm_stage_with_savings_grid_settings.methods["policy"].grid)
    assert policy_grid == "!Cartesian(a=(a_min, a_max, n_a, !expmult(nest=grid_phi)))"
    assert egm_stage_with_savings_grid_settings.methods["policy.evaluate"].grid is None


def test_the_evaluation_of_a_value_holds_the_grid_and_the_keyword_of_its_header(
    egm_stage_with_savings_grid_settings,
):
    value = egm_stage_with_savings_grid_settings.methods["cntn_to_dcsn.evaluate"]
    assert (value.word, to_source(value.grid)) == ("!Linear", "!Cartesian(m=(m_min, m_max, n_m))")
    assert method_argument(value, "extrap") == '"clamp"'


def test_a_task_typed_in_a_methods_file_holds_its_method_its_grid_and_its_handler(
    noport_with_a_grid,
):
    components = noport_with_a_grid.methods["cntn_to_dcsn.evaluate"]
    assert str(components) == (
        '!Linear   !Cartesian(k_d=(wealth_min, wealth_max, wealth_points))   "factory"'
    )
    assert (components.word, components.handler) == ("!Linear", "factory")


def test_a_smolyak_grid_is_refused_as_a_constructor_reserved_by_name_and_not_built():
    with pytest.raises(ConstructionError, match="reserved by name and not built") as refused:
        stage_from_text(changed(EGM_STAGE, ("!Cartesian(a=", "!Smolyak(a=")))
    assert refused.value.rule == "syntax"


def test_each_function_that_an_evaluation_types_apart_has_a_task_with_its_own_entries(
    two_derivatives_typed_apart,
):
    methods = two_derivatives_typed_apart.methods
    assert list(methods) == [
        "cntn_to_dcsn.evaluate[V]",
        "cntn_to_dcsn.evaluate[D_{x_d}V]",
        "cntn_to_dcsn.evaluate[D_{y_d}V]",
    ]
    assert str(methods["cntn_to_dcsn.evaluate[D_{x_d}V]"]) == (
        "!pchip   !Cartesian(x_d=(x_min, x_max, n_x), y_d=(y_min, y_max, n_y))"
    )
    assert str(methods["cntn_to_dcsn.evaluate[D_{y_d}V]"]) == "!Linear"


def test_the_tasks_of_a_stage_list_the_evaluation_and_each_function_that_it_represents(
    two_derivatives_typed_apart,
):
    listed = [
        row["address"]
        for row in two_derivatives_typed_apart.tasks()
        if row["address"].startswith("cntn_to_dcsn.evaluate")
    ]
    assert listed == [
        "cntn_to_dcsn.evaluate",
        "cntn_to_dcsn.evaluate[V]",
        "cntn_to_dcsn.evaluate[D_{x_d}V]",
        "cntn_to_dcsn.evaluate[D_{y_d}V]",
    ]


def test_the_signature_of_an_evaluation_prints_the_method_and_the_grid_of_each_function(
    two_derivatives_typed_apart,
):
    builder = two_derivatives_typed_apart.builder["cntn", "dcsn"]
    evaluation = builder.primitives["cntn_to_dcsn:Evaluation"]
    # the first two lines of this signature are its input, `in`, and its
    # output, `out`
    assert str(evaluation.signature()).splitlines()[2:] == [
        "method     !Linear  [V]",
        "method     !pchip  [D_{x_d}V]",
        "grid       !Cartesian(x_d=(x_min, x_max, n_x), y_d=(y_min, y_max, n_y))",
        "           [D_{x_d}V]",
        "method     !Linear  [D_{y_d}V]",
    ]


def test_a_grid_without_a_method_is_admitted_on_the_coordinates_of_its_task_alone():
    stage = stage_from_text(TWO_DERIVATIVES_WITHOUT_A_GRID, "two.bl")
    stage = methodize(stage, GRID_WITHOUT_A_METHOD_ADDITION)
    assert str(stage.methods["cntn_to_dcsn.evaluate"]) == "!Cartesian(x_d=(x_min, x_max, n_x))"
    absent = changed(GRID_WITHOUT_A_METHOD, ("x_d=", "absent="))
    with pytest.raises(ConstructionError) as refused:
        methodize(stage, {"text": TWO_DERIVATIVES_SETTINGS + absent, "origin": "methods.bl"})
    assert (refused.value.rule, refused.value.address) == (
        "grid-coordinate",
        "cntn_to_dcsn.evaluate",
    )


def test_a_grid_typed_at_an_evaluation_leaves_the_method_typed_at_one_of_its_derivatives():
    stage = stage_from_text(TWO_DERIVATIVES_WITHOUT_A_GRID, "two.bl")
    stage = methodize(stage, GRID_WITHOUT_A_METHOD_ADDITION)
    grid = to_source(stage.methods["cntn_to_dcsn.evaluate"].grid)
    assert grid == "!Cartesian(x_d=(x_min, x_max, n_x))"
    assert str(stage.methods["cntn_to_dcsn.evaluate[D_{x_d}V]"]).startswith("!pchip")


def test_a_grid_typed_at_a_builder_is_held_at_the_builder_and_at_no_task_of_its_evaluation(
    fibred_stage,
):
    assert to_source(fibred_stage.methods["cntn_to_dcsn"].grid) == FIBRED
    assert "cntn_to_dcsn.evaluate" not in fibred_stage.methods


def test_the_signature_of_a_builder_prints_the_method_and_the_grid_typed_at_it(
    fibred_stage,
):
    assert str(fibred_stage.builder["cntn", "dcsn"].signature()).splitlines()[-2:] == [
        "method     !valuemax",
        f"grid       {FIBRED}",
    ]


def test_a_setting_of_a_grid_prints_its_value_and_the_task_that_reads_it(
    noport_text,
):
    stage = methodize(stage_from_text(noport_text, NOPORT), NOPORT_GRID)
    stage = configure(stage, {"wealth_points": 3, "wealth_min": 0.5, "wealth_max": 2.0})
    assert [str(stage.settings[name]) for name in ("wealth_min", "wealth_points")] == [
        "wealth_min = 0.5 : ℝ, read at cntn_to_dcsn.evaluate by !Linear for its grid !Cartesian",
        "wealth_points = 3 : ℕ, read at cntn_to_dcsn.evaluate by !Linear for its grid !Cartesian",
    ]


def test_the_settings_list_the_counts_of_a_grid_as_read_by_it_and_a_tolerance_by_no_grid(
    settingized_two_nodes,
):
    rows = {
        (row["name"], row["read at"], row["grid"]) for row in settingized_two_nodes.settings.list()
    }
    assert ("n_c", "cntn_to_dcsn", "!Cartesian") in rows
    assert ("n_k", "cntn_to_dcsn", "!Cartesian") in rows
    assert ("tol_v", "cntn_to_dcsn", "") in rows


@pytest.mark.parametrize(
    ("name", "value", "words"),
    [
        pytest.param("n_c", 1, "count 1", id="a count of one"),
        pytest.param("K_nodes", [0.5, -0.5, 1.5], "strictly increasing", id="nodes out of order"),
    ],
)
def test_configure_refuses_a_count_of_one_and_a_node_set_out_of_order_under_grid_bounds(
    stage_with_one_addition, name, value, words
):
    stage = stage_with_one_addition(TWO_NODES_STAGE_TEXT, TWO_NODES_SETTINGS)
    stage = configure(stage, {"settings": TWO_NODES_VALUES})
    with pytest.raises(ConstructionError, match=words) as refused:
        configure(stage, {"settings": {**TWO_NODES_VALUES, name: value}})
    assert refused.value.rule == "grid-bounds"


def test_a_setting_of_the_grid_of_the_endogenous_grid_method_is_read_at_the_policy(
    stage_with_one_addition,
):
    stage = stage_with_one_addition(EGM_STAGE, SAVINGS_GRID_SETTINGS)
    stage = configure(stage, {"settings": SAVINGS_GRID_VALUES})
    assert str(stage.settings["grid_phi"]) == (
        "grid_phi = 3.0 : ℝ₊₊, read at policy by !egm for its grid !Cartesian"
    )


def test_a_setting_of_a_fibred_grid_is_listed_as_read_at_its_builder_by_its_method(
    fibred_stage,
):
    assert [
        (row["read at"], row["by"], row["grid"])
        for row in fibred_stage.settings.list()
        if row["name"] == "n_c"
    ] == [("cntn_to_dcsn", "!valuemax", "!Fibred")]


@pytest.mark.parametrize(
    ("grid", "declarations", "settings", "points"),
    [
        pytest.param(SPACED_GRID, "", {}, ((1,), (2,)), id="two evenly spaced points from 1 to 2"),
        pytest.param(
            LISTED_GRID,
            P_ON_FOUR_REALS,
            {"P": [3.0, 1.0, 2.0, 1.0]},
            ((3,), (1,), (2,)),
            id="listed points in their order with a repeated point held once",
        ),
        pytest.param(EMPTY_GRID, "", {}, (), id="no points"),
    ],
)
def test_the_kernels_of_a_builder_hold_the_points_that_the_constructor_of_its_grid_gives(
    grid_stage_with_one_addition, grid, declarations, settings, points
):
    stage = grid_stage_with_one_addition(VFI + f"cntn_to_dcsn.grid : {grid}\n", declarations)
    stage = configure(stage, {**GRID_VALUES, **settings})
    assert stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"].points == points


def test_a_fibred_grid_whose_feasible_set_reads_a_derived_parameter_is_built_at_its_value(
    stage_with_a_derived_share,
):
    grid = stage_with_a_derived_share.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    assert (grid.coordinates, grid.points) == (("m", "c"), ((1, 0), (1, 2), (2, 0), (2, 4)))


def test_the_calibration_keeps_the_declared_parameter_alone_once_a_grid_reads_a_derived_one(
    stage_with_a_derived_share,
):
    grid = stage_with_a_derived_share.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    assert grid.points == ((1, 0), (1, 2), (2, 0), (2, 4))
    assert dict(stage_with_a_derived_share.bindings.calibration) == {"q": 4.0}


def test_a_feasible_factor_written_without_fibred_is_a_family_of_grids_and_no_one_grid(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(
        VFI + "cntn_to_dcsn.grid : !Cartesian(m=(m_lo, m_hi, n_m), c=(Γ_c, n_c))\n"
    )
    stage = configure(stage, GRID_VALUES)
    (report,) = stage.builder["cntn", "dcsn"].kernels().grids.values()
    assert report.diagnostic["rule"] == "grid-requirement"
    words = "a family of grids of the control c, one at each state, and no one grid"
    assert words in report.reason


@pytest.mark.parametrize(
    "entries",
    [
        pytest.param(
            "cntn_to_dcsn.evaluate.method : !Linear\n"
            "cntn_to_dcsn.evaluate.grid : !Cartesian(m=(m_lo, m_hi, n_m), "
            "require=!UniformCartesian)\n",
            id="a grid of the evaluation",
        ),
        pytest.param(
            VFI + "cntn_to_dcsn.grid : !Fibred(base=!Cartesian(m=(m_lo, m_hi, n_m)), "
            "fibre=!Cartesian(c=(Γ_c, n_c)))\n",
            id="the base of a fibred grid of the builder",
        ),
    ],
)
def test_a_grid_that_names_no_factor_for_a_state_is_admitted_and_reported_by_its_construction(
    grid_stage_with_one_addition, entries
):
    stage = grid_stage_with_one_addition(entries, text=TWO_STATE_GRID_STAGE)
    stage = configure(stage, GRID_VALUES)
    (report,) = stage.builder["cntn", "dcsn"].kernels().grids.values()
    assert report.diagnostic["rule"] == "grid-requirement"
    assert "no factor for the coordinate z" in report.reason


def test_the_construction_reports_the_joint_sampling_of_a_fibre_of_two_controls_as_unsupported(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(
        VFI + "cntn_to_dcsn.grid : !Fibred(base=!Points(nodes=B), "
        "fibre=!Cartesian(c=(Γ_c, n_c), h=(Γ_h, n_c)))\n",
        text=TWO_CONTROL_GRID_STAGE,
    )
    stage = configure(stage, GRID_VALUES)
    (report,) = stage.builder["cntn", "dcsn"].kernels().grids.values()
    assert "joint sampling is unsupported" in report.reason


@pytest.mark.parametrize(
    ("admitted_grid", "points", "refused_grid", "phrases"),
    [
        pytest.param(
            "!Fibred(base=!Points(nodes=B), fibre=!Cartesian(c=(Γ_c, n_c)), "
            "require=!NonCartesian)",
            ((1, 0), (1, 1), (2, 0), (2, 2)),
            "!Fibred(base=!Points(nodes=B), fibre=!Cartesian(c=(Γ_c, n_c)), require=!Cartesian)",
            ["does not satisfy !Cartesian", "{1, 2} × {0, 1, 2}, holds (1, 2)"],
            id="four pairs that miss the pair (1, 2)",
        ),
        pytest.param(
            "!Fibred(base=!Points, fibre=!Cartesian(c=(Γ_c, n_c)), require=!Empty)",
            (),
            "!Fibred(base=!Points, fibre=!Cartesian(c=(Γ_c, n_c)), require=!NonCartesian)",
            ["does not satisfy !NonCartesian", "it holds no point"],
            id="an empty base",
        ),
    ],
)
def test_an_outer_requirement_of_a_fibred_grid_is_decided_on_its_joint_grid(
    grid_stage_with_one_addition, admitted_grid, points, refused_grid, phrases
):
    stage = grid_stage_with_one_addition(VFI + f"cntn_to_dcsn.grid : {admitted_grid}\n")
    stage = configure(stage, GRID_VALUES)
    assert stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"].points == points
    stage = grid_stage_with_one_addition(VFI + f"cntn_to_dcsn.grid : {refused_grid}\n")
    with pytest.raises(ConstructionError) as refused:
        configure(stage, GRID_VALUES)
    error = refused.value
    assert (error.rule, error.address, error.file) == (
        "grid-requirement",
        "cntn_to_dcsn",
        "methods.bl",
    )
    assert [phrase for phrase in phrases if phrase not in error.message] == []


def test_a_requirement_inside_the_fibre_of_a_fibred_grid_is_decided_on_each_fibre(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(
        VFI + "cntn_to_dcsn.grid : !Fibred(base=!Points(nodes=B), "
        "fibre=!Cartesian(c=(Γ_c, n_c), require=!UniformCartesian))\n"
    )
    stage = configure(stage, {**GRID_VALUES, "n_c": 3})
    assert stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"].points == (
        (1, 0),
        (1, 0.5),
        (1, 1),
        (2, 0),
        (2, 1),
        (2, 2),
    )
    stage = grid_stage_with_one_addition(
        VFI + "cntn_to_dcsn.grid : !Fibred(base=!Points(nodes=B), "
        "fibre=!Cartesian(c=(Γ_c, n_c), require=!NonCartesian))\n"
    )
    with pytest.raises(ConstructionError) as refused:
        configure(stage, GRID_VALUES)
    assert (refused.value.rule, refused.value.address, refused.value.file) == (
        "grid-requirement",
        "cntn_to_dcsn",
        "methods.bl",
    )
    assert "its fibre at the base state m = 1 does not satisfy !NonCartesian" in (
        refused.value.message
    )


@pytest.mark.parametrize(
    ("requirement", "phrases"),
    [
        pytest.param("!Bogus", ["is no predicate word"], id="a word that is no predicate"),
        pytest.param(
            "(!Empty, !Cartesian)",
            ["contradict each other"],
            id="the empty and the cartesian grid",
        ),
        pytest.param(
            "(!Cartesian, !NonCartesian)",
            ["!Cartesian and !NonCartesian", "contradict each other"],
            id="the cartesian and the non-cartesian grid",
        ),
    ],
)
def test_a_requirement_that_is_no_predicate_word_or_contradicts_another_is_refused_where_written(
    grid_stage_with_one_addition, requirement, phrases
):
    with pytest.raises(ConstructionError) as refused:
        grid_stage_with_one_addition(
            VFI + f"cntn_to_dcsn.grid : !Points(nodes=B, require={requirement})\n"
        )
    error = refused.value
    # the grid entry is line 10 of the methods file: its header, the seven
    # settings of `GRID_VALUES` and the method entry stand before it
    assert (error.rule, error.address, error.file, error.line) == (
        "grid-requirement",
        "cntn_to_dcsn",
        "methods.bl",
        10,
    )
    assert [phrase for phrase in phrases if phrase not in error.message] == []


# Grids that the record of their constructor does not admit. Each row gives the
# stage text; the typing entries and the declarations of the methods file; the
# settings that settingization binds beside `GRID_VALUES`, so that a refusal of
# their values is reached; the rule, the address and the file that the refusal
# names; and the phrases of its message. The entries of a builder that `!egm`
# methodizes stand in the stage text once the methods file is unioned with it,
# so that their refusal names the stage file.
REFUSED_GRIDS = [
    pytest.param(
        INVERSE_EULER_WITH_A_FIBRE,
        "policy.method : !egm\n"
        "policy.grid : !Fibred(base=!Points(nodes=A), fibre=!Cartesian(c=(Γ_c, n_c)))\n",
        "",
        {},
        ("grid-coordinate", "policy", "grids.bl"),
        [
            "on the states of the continuation perch",
            "a task of any other coordinate domain refuses",
        ],
        id="a fibred grid as the grid of the endogenous grid method at the policy",
    ),
    pytest.param(
        GRID_STAGE,
        f"cntn_to_dcsn.evaluate.method : !Linear\ncntn_to_dcsn.evaluate.grid : {FIBRED}\n",
        "",
        {},
        ("grid-coordinate", "cntn_to_dcsn.evaluate", "methods.bl"),
        ["reads a grid on (m)", "constructs pairs on (m, c)"],
        id="a fibred grid at the evaluation of a function of the states alone",
    ),
    pytest.param(
        GRID_STAGE,
        VFI + "cntn_to_dcsn.grid : !Fibred(base=!Cartesian(c=(Γ_c, n_c)), "
        "fibre=!Cartesian(c=(Γ_c, n_c)))\n",
        "",
        {},
        ("grid-coordinate", "cntn_to_dcsn", "methods.bl"),
        ["the base of !Fibred is !Points or a !Cartesian term without feasible-control factors"],
        id="a base of feasible factors",
    ),
    pytest.param(
        GRID_STAGE,
        VFI + "cntn_to_dcsn.grid : !Fibred(base=!Points(nodes=B), fibre=!Points(nodes=B))\n",
        "",
        {},
        ("grid-coordinate", "cntn_to_dcsn", "methods.bl"),
        ["the fibre of !Fibred is a !Cartesian term whose factors are feasible-control factors"],
        id="a fibre of listed points",
    ),
    pytest.param(
        GRID_STAGE,
        VFI + "cntn_to_dcsn.grid : !Points(nodes=Z)\n",
        "",
        {},
        ("grid-setting-declared", "cntn_to_dcsn", "methods.bl"),
        ["'Z' as its points", "no setting a methods file declares and no set the stage defines"],
        id="points that no file declares",
    ),
    pytest.param(
        TWO_STATE_GRID_STAGE,
        "cntn_to_dcsn.evaluate.method : !Linear\ncntn_to_dcsn.evaluate.grid : !Points(nodes=P)\n",
        "P : ℝ × ℝ × ℝ\n",
        {},
        ("grid-coordinate", "cntn_to_dcsn.evaluate", "methods.bl"),
        ["whose points have 1 coordinate each", "the coordinates (m, z)", "`X2 := ℝ × ℝ`"],
        id="points of one coordinate at a task of two",
    ),
    pytest.param(
        GRID_STAGE,
        VFI + "cntn_to_dcsn.grid : !Points(nodes=Q)\n",
        "Q : ℝ × ℝ\n",
        {"Q": [-1.0, 1.0]},
        ("grid-bounds", "cntn_to_dcsn", "grids.bl"),
        ["the point (-1.0,)", "lies outside the declared set Xm"],
        id="a listed point outside the declared set",
    ),
]


@pytest.mark.parametrize(
    ("text", "entries", "declarations", "settings", "rule_address_and_file", "phrases"),
    REFUSED_GRIDS,
)
def test_a_grid_the_record_of_its_constructor_does_not_admit_is_refused_under_its_rule(
    grid_stage_with_one_addition,
    text,
    entries,
    declarations,
    settings,
    rule_address_and_file,
    phrases,
):
    with pytest.raises(ConstructionError) as refused:
        configure(
            grid_stage_with_one_addition(entries, declarations, text=text),
            {**GRID_VALUES, **settings},
        )
    error = refused.value
    assert (error.rule, error.address, error.file) == rule_address_and_file
    assert [phrase for phrase in phrases if phrase not in error.message] == []


def test_the_kernels_of_a_builder_hold_no_grids_before_settingization(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(FIBRED_AND_A_FAMILY)
    assert stage.builder["cntn", "dcsn"].kernels().grids is None


def test_the_kernels_hold_the_refusal_of_a_grid_that_is_not_constructed(
    stage_with_a_grid_and_a_family,
):
    grids = stage_with_a_grid_and_a_family.builder["cntn", "dcsn"].kernels().grids
    family = grids["cntn_to_dcsn.evaluate"]
    assert isinstance(family, Refusal) and family.diagnostic["rule"] == "grid-requirement"
    assert "a family of grids of the control c, one at each state" in family.reason
    # the grid entry of the Evaluation is line 12 of the methods file: its
    # header, the seven settings of `GRID_VALUES` and three entries stand
    # before it
    assert (family.diagnostic["file"], family.diagnostic["line"]) == ("methods.bl", 12)


def test_the_printed_kernels_of_a_builder_end_with_a_row_for_the_grid_of_each_task(
    stage_with_a_grid_and_a_family,
):
    record = stage_with_a_grid_and_a_family.builder["cntn", "dcsn"].kernels()
    printed = str(record).splitlines()
    assert printed[-2] == (
        "grids        cntn_to_dcsn  !Fibred on (m, c), 4 points: (1, 0), (1, 1), (2, 0), (2, 2)"
    )
    assert printed[-1].startswith("             cntn_to_dcsn.evaluate  not constructed: stage")


def test_the_grids_of_the_kernels_of_a_builder_are_read_back_equal_from_a_pickle(
    stage_with_a_grid_and_a_family,
):
    grids = stage_with_a_grid_and_a_family.builder["cntn", "dcsn"].kernels().grids
    assert grids["cntn_to_dcsn"].points == ((1, 0), (1, 1), (2, 0), (2, 2))
    back = pickle.loads(pickle.dumps(grids))
    assert back["cntn_to_dcsn"] == grids["cntn_to_dcsn"]
    family, read = grids["cntn_to_dcsn.evaluate"], back["cntn_to_dcsn.evaluate"]
    assert (read.reason, read.diagnostic) == (family.reason, family.diagnostic)


def test_the_kernels_of_a_builder_none_of_whose_tasks_types_a_grid_hold_no_grid(
    stage_with_a_grid_and_a_family,
):
    stage = stage_with_a_grid_and_a_family
    backward = stage.builder["cntn", "dcsn"].kernels().grids
    assert list(backward) == ["cntn_to_dcsn", "cntn_to_dcsn.evaluate"]
    assert stage.builder["dcsn", "cntn"].kernels().grids == {}


def test_two_grids_at_two_tasks_are_the_same_grid_where_they_hold_the_same_points(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(
        PRODUCT_AND_POINTS_ON_M_AND_Z, P_ON_FOUR_PAIRS, text=TWO_STATE_GRID_STAGE
    )
    stage = configure(stage, PRODUCT_IN_ANOTHER_ORDER)
    found = stage.builder["cntn", "dcsn"].kernels().grids
    assert found["cntn_to_dcsn"].points == ((1, -1), (1, 1), (2, -1), (2, 1))
    assert same_grid(found["cntn_to_dcsn"], found["cntn_to_dcsn.evaluate"])
    # the point (1, 1) listed as a second (2, 1), so that three points remain
    stage = configure(stage, {"P": [[2.0, 1.0], [1.0, -1.0], [2.0, -1.0], [2.0, 1.0]]})
    found = stage.builder["cntn", "dcsn"].kernels().grids
    assert not same_grid(found["cntn_to_dcsn"], found["cntn_to_dcsn.evaluate"])


def test_same_grid_refuses_two_constructed_grids_that_share_only_their_first_coordinate(
    grid_stage_with_one_addition, fibred_stage
):
    stage = grid_stage_with_one_addition(
        PRODUCT_AND_POINTS_ON_M_AND_Z, P_ON_FOUR_PAIRS, text=TWO_STATE_GRID_STAGE
    )
    stage = configure(stage, PRODUCT_IN_ANOTHER_ORDER)
    product = stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    joint = fibred_stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    with pytest.raises(ValueError, match="common valid context"):
        same_grid(product, joint)


def test_a_spaced_grid_is_not_the_grid_of_the_nearest_floating_point_numbers_to_its_points(
    grid_stage_with_one_addition,
):
    spaced = grid_stage_with_one_addition(VFI_ON_SPACED_POINTS)
    spaced = configure(spaced, {**GRID_VALUES, "m_lo": 0.1, "m_hi": 0.2, "n_m": 3})
    listed = grid_stage_with_one_addition(VFI_ON_THE_POINTS_P, "P : ℝ₊ × ℝ₊ × ℝ₊\n")
    listed = configure(listed, {**GRID_VALUES, "P": [0.1, 0.15000000000000002, 0.2]})
    spaced_grid = spaced.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    listed_grid = listed.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    assert [float(point[0]) for point in spaced_grid.points] == [0.1, 0.15000000000000002, 0.2]
    # the middle of the three evenly spaced points is their exact mean, which
    # no floating-point number equals
    assert not same_grid(spaced_grid, listed_grid)


def test_the_points_of_a_spaced_factor_stay_distinct_where_one_float_is_nearest_to_two(
    grid_stage_with_one_addition,
):
    realized = {}
    for n_m in (3, 2):
        stage = grid_stage_with_one_addition(VFI_ON_SPACED_POINTS)
        # 1.0000000000000002 is the next floating-point number after 1
        stage = configure(
            stage, {**GRID_VALUES, "m_lo": 1.0, "m_hi": 1.0000000000000002, "n_m": n_m}
        )
        realized[n_m] = stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    assert len({point[0] for point in realized[3].points}) == 3
    assert len({float(point[0]) for point in realized[3].points}) == 2
    assert not same_grid(realized[3], realized[2])


def test_a_listed_grid_keeps_two_integers_that_round_to_one_float_as_two_points(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(VFI_ON_THE_POINTS_P, "P : ℝ₊ × ℝ₊\n")
    stage = configure(stage, {**GRID_VALUES, "P": [2**53, 2**53 + 1]})
    points = stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"].points
    assert points == ((2**53,), (2**53 + 1,))


# each realized grid below is written (constructor, coordinates, points)
@pytest.mark.parametrize(
    ("other", "same"),
    [
        pytest.param(
            RealizedGrid("Cartesian", ("m",), ((2**53 + 1,), (-0.0,), (1.0,))),
            True,
            id="the same points in another order by another constructor with a signed zero",
        ),
        pytest.param(
            RealizedGrid("Points", ("m",), ((0,), (1,), (2**53,))),
            False,
            id="a large integer one less",
        ),
    ],
)
def test_same_grid_compares_the_points_of_two_realized_grids_as_exact_numbers(other, same):
    assert same_grid(GRID_WITH_A_LARGE_INTEGER, other) is same


@pytest.mark.parametrize(
    ("other", "error", "words"),
    [
        pytest.param(
            RealizedGrid("Points", ("z",), ((0,),)),
            ValueError,
            "common valid context",
            id="a grid on another coordinate",
        ),
        pytest.param(
            Refusal(
                reason="no grid",
                diagnostic={"stage": "t", "address": "b", "rule": "grid-requirement"},
            ),
            ValueError,
            "valid in no context",
            id="a refused grid",
        ),
        pytest.param(((0,), (1,)), TypeError, None, id="points that are no realized grid"),
    ],
)
def test_same_grid_refuses_a_second_grid_that_is_not_valid_in_the_context_of_the_first(
    other, error, words
):
    with pytest.raises(error, match=words):
        same_grid(GRID_WITH_A_LARGE_INTEGER, other)


@pytest.mark.parametrize(
    ("first", "second", "equal"),
    [
        pytest.param(
            [0.0, 1.0, 2.0],
            [2, 1, -0.0, 1.0],
            True,
            id="the same points in another order, one repeated, an integer and a signed zero",
        ),
        pytest.param([0.1], [numpy.float64(0.1)], True, id="a float and the same NumPy float"),
        pytest.param(
            [0.1], [Fraction(1, 10)], False, id="a float and the fraction that it rounds"
        ),
        pytest.param([2**60 + 1], [2**60], False, id="two large integers"),
        pytest.param(
            [2**53 + 1], [float(2**53 + 1)], False, id="an integer and its nearest float"
        ),
        pytest.param([numpy.int64(3)], [3.0], True, id="a NumPy integer and the float it equals"),
        pytest.param(
            [(0.0, 1.0), (1.0, 2.0)],
            numpy.array([[1.0, 2.0], [0.0, 1.0]]),
            True,
            id="pairs and an array of the same pairs in another order",
        ),
        pytest.param([(0.0, 1.0)], [0.0], False, id="points of two dimensions"),
        pytest.param([], (), True, id="two empty sets of points"),
    ],
)
def test_supports_equal_compares_two_finite_supports_as_exact_numbers(first, second, equal):
    assert supports_equal(first, second) is equal


@pytest.mark.parametrize(
    ("coordinate", "words"),
    [
        pytest.param(float("nan"), "is not finite", id="not a number"),
        pytest.param(float("-inf"), "is not finite", id="minus infinity"),
        pytest.param("1.0", "is not a real number", id="a string"),
        pytest.param(True, "is not a real number", id="a truth value"),
        pytest.param(1j, "is not a real number", id="a complex number"),
    ],
)
def test_supports_equal_refuses_a_coordinate_that_is_not_a_finite_real_number(coordinate, words):
    with pytest.raises(ValueError, match=words):
        supports_equal([coordinate], [1.0])


@pytest.mark.parametrize(
    ("limit", "lower_bounds", "first_and_last_points"),
    [
        pytest.param(
            0.0, {}, (0.001, 20.0), id="the settings of the application at a limit of zero"
        ),
        pytest.param(
            -0.5,
            {"k_min": -0.4},
            (-0.4, 20.0),
            id="a lower bound of assets between a negative limit and zero",
        ),
    ],
)
def test_a_grid_whose_bounds_lie_in_its_set_at_the_calibration_is_built_on_them(
    buffer_stock_methods, buffer_stock_settings, limit, lower_bounds, first_and_last_points
):
    stage = buffer_stock_with_a_borrowing_limit(buffer_stock_methods)
    stage = stage.bind(calibration_at(limit))
    stage = stage.bind({"settings": {**buffer_stock_settings, **lower_bounds}})
    grid = stage.builder["dcsn", "arvl"].kernels().grids["dcsn_to_arvl.evaluate"]
    assert (grid.word, grid.coordinates, len(grid.points)) == ("Cartesian", ("k",), 960)
    assert (float(grid.points[0][0]), float(grid.points[-1][0])) == first_and_last_points


def test_a_bound_declared_on_the_set_of_savings_is_decided_by_its_own_check_at_the_calibration(
    buffer_stock_methods, buffer_stock_settings
):
    outside = {**buffer_stock_settings, "k_min": -1.0}
    stage = buffer_stock_with_a_borrowing_limit(buffer_stock_methods)
    with pytest.raises(ConstructionError) as refused:
        stage.bind(calibration_at(0.0)).bind({"settings": outside})
    assert refused.value.rule == "setting-outside-set"
    assert "the value -1.0 lies outside the declared set [a_Art, inf)" in refused.value.message
    # at a limit below the lower bound of assets
    stage = stage.bind(calibration_at(-2.0)).bind({"settings": outside})


def test_a_bound_declared_on_the_reals_is_decided_by_the_check_of_its_grid_at_the_calibration(
    buffer_stock_methods, buffer_stock_settings
):
    wide = changed(buffer_stock_methods, (LOWER_BOUND_ON_XA, LOWER_BOUND_ON_THE_REALS))
    outside = {**buffer_stock_settings, "k_min": -1.0}
    stage = buffer_stock_with_a_borrowing_limit(wide)
    with pytest.raises(ConstructionError) as refused:
        stage.bind(calibration_at(0.0)).bind({"settings": outside})
    assert (refused.value.rule, refused.value.address) == ("grid-bounds", "dcsn_to_arvl.evaluate")
    assert (
        "the factor k=(k_min, k_max, n_k) writes the point -1.0, which lies outside the "
        "declared set Xa of k at a_Art = 0.0"
    ) in refused.value.message
    # at a limit below the lower bound of assets
    stage = stage.bind(calibration_at(-2.0)).bind({"settings": outside})


def test_before_a_calibration_a_bound_is_decided_only_on_a_set_that_reads_no_parameter(
    buffer_stock_methods, buffer_stock_settings
):
    stage = buffer_stock_with_a_borrowing_limit(buffer_stock_methods)
    with pytest.raises(ConstructionError) as refused:
        configure(stage, {"settings": buffer_stock_settings})
    assert refused.value.rule == "grid-bounds"
    assert (
        "writes the point 0.001, which is not decidably inside the declared set Xa of k;"
    ) in refused.value.message
    # the stage file as written, settingized before its parameterization and
    # parameterized after it
    stage = stage_from_text(buffer_stock_text(), "buffer_stock.bl")
    stage = methodize(stage, {"text": buffer_stock_methods, "origin": "methods.bl"})
    stage = configure(stage, {"settings": buffer_stock_settings})
    stage = calibrate(stage, {"calibration": BUFFER_STOCK_BASELINE_CALIBRATION})
    grid = stage.builder["dcsn", "arvl"].kernels().grids["dcsn_to_arvl.evaluate"]
    assert len(grid.points) == 960


def test_a_bound_on_a_set_whose_lower_endpoint_has_no_value_at_the_calibration_is_refused():
    stage = stage_from_text(
        "@stage: t\nXk := [1/k_lo, inf)\nk_lo : ℝ\n"
        "[id=arvl_to_dcsn, (k : Xk) : !arvl -> (m : ℝ) : !dcsn] { m = k }\n"
        "[id=dcsn_to_arvl, (V : ℝ @ !vlu) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] { V[<] = V }\n"
    )
    stage = stage.bind({"k_lo": 0.0}).bind(
        {
            "text": "@methods: t\nn_k : ℕ\nk_min : ℝ\nk_max : ℝ\n"
            "dcsn_to_arvl.evaluate.method : !Linear\n"
            "dcsn_to_arvl.evaluate.grid : !Cartesian(k=(k_min, k_max, n_k))\n",
            "origin": "methods.bl",
        }
    )
    with pytest.raises(ConstructionError) as refused:
        stage.bind({"n_k": 5, "k_min": 1.0, "k_max": 2.0})
    assert refused.value.rule == "grid-bounds"
    assert "which is not decidably inside the declared set Xk of k" in refused.value.message


@pytest.mark.parametrize(
    "bind",
    [
        pytest.param(lambda stage, methods, settings: configure(stage, settings), id="configure"),
        pytest.param(
            lambda stage, methods, settings: methodize(
                stage, {"text": methods, "origin": "methods.bl"}
            ),
            id="methodize",
        ),
    ],
)
def test_settingization_or_methodization_decides_the_bounds_of_a_grid_at_the_latest_calibration(
    buffer_stock_methods, buffer_stock_settings, bind
):
    wide = changed(buffer_stock_methods, (LOWER_BOUND_ON_XA, LOWER_BOUND_ON_THE_REALS))
    settings = {"settings": {**buffer_stock_settings, "k_min": -1.0}}
    stage = buffer_stock_with_a_borrowing_limit(wide)
    stage = stage.bind(calibration_at(-2.0)).bind(settings)
    # at the limit -0.5, which lies above the lower bound of assets, -1
    stage = calibrate(stage, calibration_at(-0.5))
    with pytest.raises(ConstructionError) as refused:
        bind(stage, wide, settings)
    assert refused.value.rule == "grid-bounds"
    assert "lies outside the declared set Xa of k at a_Art = -0.5" in refused.value.message
    # at the limit -2 again, which lies below that bound
    stage = calibrate(stage, calibration_at(-2.0))
    stage = configure(stage, settings)


def test_a_listed_point_is_judged_at_the_calibrated_lower_endpoint_of_its_set(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(
        VFI_ON_THE_POINTS_P, P_ON_THREE_REALS, text=LOWER_BOUNDED_GRID_STAGE
    )
    with pytest.raises(ConstructionError) as refused:
        stage.bind({"m_Low": 0.75}).bind(THREE_LISTED_VALUES)
    assert refused.value.rule == "grid-bounds"
    assert (
        "whose coordinate m = 0.5 lies outside the declared set Xm at m_Low = 0.75"
    ) in refused.value.message
    stage = grid_stage_with_one_addition(
        VFI_ON_THE_POINTS_P, P_ON_THREE_REALS, text=LOWER_BOUNDED_GRID_STAGE
    )
    stage = stage.bind({"m_Low": 0.25}).bind(THREE_LISTED_VALUES)
    points = stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"].points
    assert [float(point[0]) for point in points] == [0.5, 1.0, 2.0]


def test_before_a_calibration_the_kernels_report_a_listed_point_not_decidably_inside_its_set(
    grid_stage_with_one_addition,
):
    stage = grid_stage_with_one_addition(
        VFI_ON_THE_POINTS_P, P_ON_THREE_REALS, text=LOWER_BOUNDED_GRID_STAGE
    )
    stage = configure(stage, THREE_LISTED_VALUES)
    report = stage.builder["cntn", "dcsn"].kernels().grids["cntn_to_dcsn"]
    assert "its node m = 0.5 is not decidably inside the declared set Xm" in report.reason


def two_nodes_recipe_of(stage_text, methods):
    """A trellis of one period holding a record of `stage_text` with the
    methods files `methods` and the values of the two-node stage."""
    record = {
        "stage": {"text": stage_text, "origin": "two_nodes.bl"},
        "calibration": dict(TWO_NODES_CALIBRATION),
        "methods": methods,
        "settings": dict(TWO_NODES_VALUES),
    }
    return {
        "periods": [{"stages": {"two_nodes": record}, "connectors": []}],
        "inter_connectors": [],
    }


TWO_NODES_METHODS_FILE = {"text": TWO_NODES_SETTINGS, "origin": "methods.bl"}


@pytest.mark.parametrize(
    "stage_text",
    [
        TWO_NODES_STAGE_TEXT,
        changed(
            TWO_NODES,
            (
                "[id=cntn_to_dcsn, (V[>]",
                "[id=cntn_to_dcsn, method : !valuemax(tol=tol_v), (V[>]",
            ),
        ),
    ],
    ids=["with-grid-entries", "method-entry-alone"],
)
def test_a_trellis_reads_a_method_keyword_that_the_methods_file_declares(stage_text):
    recipe = two_nodes_recipe_of(stage_text, [TWO_NODES_METHODS_FILE])
    elaborated = elaborate_trellis(recipe)["periods"][0]["stages"]["two_nodes"]
    specified = specify_trellis(recipe)["periods"][0]["stages"]["two_nodes"]
    assert repr(elaborated) == "Stage('two_nodes', declared)"
    assert specified.settings["tol_v"].value == TWO_NODES_VALUES["tol_v"]


@pytest.mark.parametrize(
    ("stage_text", "methods"),
    [
        (TWO_NODES_STAGE_TEXT.replace("tol=tol_v", "tol=tol_w"), [TWO_NODES_METHODS_FILE]),
        (TWO_NODES_STAGE_TEXT, []),
    ],
    ids=["misspelt", "no-methods-file"],
)
def test_a_method_keyword_that_no_methods_file_declares_is_refused_at_the_methods_step(
    stage_text, methods
):
    recipe = two_nodes_recipe_of(stage_text, methods)
    elaborated = elaborate_trellis(recipe)["periods"][0]["stages"]["two_nodes"]
    assert repr(elaborated) == "Stage('two_nodes', declared)"
    with pytest.raises(ConstructionError) as refused:
        specify_trellis(recipe)
    assert refused.value.rule == "name-in-scope"
    assert "Binding kind: methods" in refused.value.__notes__


def two_nodes_with_a_handler_reading(setting):
    """The two-node stage text whose builder `cntn_to_dcsn` names a handler
    that reads `setting`."""
    return changed(
        TWO_NODES,
        (
            "[id=cntn_to_dcsn, (V[>]",
            f'[id=cntn_to_dcsn, handler : "prog:solve"(Tol={setting}), (V[>]',
        ),
    )


def test_a_trellis_reads_a_handler_setting_that_the_methods_file_declares():
    stage_text = two_nodes_with_a_handler_reading("tol_v")
    recipe = two_nodes_recipe_of(stage_text, [TWO_NODES_METHODS_FILE])
    elaborated = elaborate_trellis(recipe)["periods"][0]["stages"]["two_nodes"]
    specified = specify_trellis(recipe)["periods"][0]["stages"]["two_nodes"]
    assert repr(elaborated) == "Stage('two_nodes', declared)"
    assert specified.methods["cntn_to_dcsn"].handler_setting_names == {"Tol": "tol_v"}


def test_a_handler_setting_that_no_methods_file_declares_is_refused_at_the_methods_step():
    stage_text = two_nodes_with_a_handler_reading("tol_w")
    recipe = two_nodes_recipe_of(stage_text, [TWO_NODES_METHODS_FILE])
    elaborated = elaborate_trellis(recipe)["periods"][0]["stages"]["two_nodes"]
    assert repr(elaborated) == "Stage('two_nodes', declared)"
    with pytest.raises(ConstructionError) as refused:
        specify_trellis(recipe)
    assert refused.value.rule == "name-in-scope"
    assert "Binding kind: methods" in refused.value.__notes__
