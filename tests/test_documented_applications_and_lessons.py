"""The applications and the lesson that the documentation shows, checked
against the package: the stage, the methods files and the example page of
the buffer-stock model with the natural borrowing constraint, the module and
the notebook of the perfect-foresight application, and lesson 04 of the
tutorials."""

import inspect
import json

import pytest
import yaml
from stage_builders import closed_form_check

from bellman.refusals import ConstructionError
from bellman.stage import Stage

# --- the buffer-stock model with the natural borrowing constraint ---

# the folder of the stage `natural` of the buffer-stock application, its stage
# file, its methods file of each solution method, its two calibration files
# and the example page that quotes its files, as paths in the repository
NATURAL_FOLDER = "applications/buffer-stock/declaration/stages/natural"
NATURAL_FILE = f"{NATURAL_FOLDER}/natural.bl"
NATURAL_METHODS = {
    method: f"{NATURAL_FOLDER}/methods.{method}.bl" for method in ("egm", "euler_root", "argmax")
}
NATURAL_CALIBRATIONS = {
    name: f"applications/buffer-stock/declaration/calibration/natural.{name}.yml"
    for name in ("baseline", "positive_unemployment_income")
}
NATURAL_PAGE = "docs/examples/buffer-stock/buffer_stock.md"

# the derived parameters of the stage file, in the order of their definitions
NATURAL_DERIVED = ("ξ_u_sup", "ξ_scale", "μ_ξ", "ξ_emp_min", "ξ_emp_max")


@pytest.fixture(scope="module")
def natural_stage(text_of):
    """`natural_stage(calibration)`: the stage of `natural.bl`, whose origin is
    its path in the repository, parameterized by the mapping `calibration`,
    methodized by the methods file of the endogenous grid method and
    settingized by the empty mapping, as the example page binds it."""

    def stage(calibration):
        record = {
            "stage": {"text": text_of(NATURAL_FILE), "origin": NATURAL_FILE},
            "calibration": {},
            "settings": {},
            "methods": [],
        }
        made = Stage(record)
        made.bind({"calibration": calibration})
        made.bind({"text": text_of(NATURAL_METHODS["egm"]), "origin": NATURAL_METHODS["egm"]})
        made.bind({})
        return made

    return stage


@pytest.fixture(scope="module")
def natural_calibration(text_of):
    """`natural_calibration(name)`: the mapping of parameter values of the
    calibration file `name` of `NATURAL_CALIBRATIONS`."""
    return lambda name: yaml.safe_load(text_of(NATURAL_CALIBRATIONS[name]))["calibration"]


@pytest.mark.parametrize("name", list(NATURAL_CALIBRATIONS))
def test_the_files_of_the_natural_stage_make_a_settingized_stage_at_each_calibration(
    natural_stage, natural_calibration, name
):
    """The stage file, the methods file of the endogenous grid method and
    each calibration file of the stage `natural` make a settingized stage."""
    assert repr(natural_stage(natural_calibration(name))) == "Stage('natural', settingized)"


def test_the_stage_lists_its_five_derived_parameters_last(natural_stage, natural_calibration):
    """`stage.par` lists the five derived parameters of the stage file after
    the declared parameters, each as derived."""
    stage = natural_stage(natural_calibration("baseline"))
    assert tuple(stage.par)[-len(NATURAL_DERIVED):] == NATURAL_DERIVED
    assert all(stage.par[name].derived for name in NATURAL_DERIVED)


def test_a_calibration_that_supplies_a_derived_parameter_is_refused_at_its_definition(
    natural_stage, natural_calibration, text_of
):
    """A calibration that gives ξ_scale a value, even the value of its
    definition, is refused under `derived-parameter` at the line of the
    stage file that defines ξ_scale."""
    calibration = natural_calibration("baseline")
    scale = natural_stage(calibration).par["ξ_scale"].value
    lines = text_of(NATURAL_FILE).split("\n")
    line = next(n for n, written in enumerate(lines, 1) if written.startswith("ξ_scale "))
    with pytest.raises(ConstructionError) as refused:
        natural_stage({**calibration, "ξ_scale": scale})
    assert (refused.value.rule, refused.value.address) == (
        "derived-parameter",
        f"{NATURAL_FILE}:{line}",
    )


@pytest.mark.parametrize("p_zero", [0.0, 1.0], ids=["zero", "one"])
def test_p_zero_is_refused_at_each_bound_of_its_declared_set(
    natural_stage, natural_calibration, p_zero
):
    """A calibration that sets p_zero to a bound of its declared set (0, 1)
    is refused."""
    calibration = natural_calibration("baseline")
    with pytest.raises(ValueError, match=r"lies outside the declared set \(0, 1\)"):
        natural_stage({**calibration, "p_zero": p_zero})


def test_the_methods_file_of_the_endogenous_grid_method_binds_one_method(
    natural_stage, natural_calibration
):
    """The stage holds the one method of its methods file, at its task, as
    the file writes it."""
    stage = natural_stage(natural_calibration("baseline"))
    assert [(str(task), str(method)) for task, method in stage.methods.items()] == [
        ("policy", "!egm")
    ]


@pytest.mark.parametrize(
    "quoted",
    [NATURAL_FILE, *NATURAL_METHODS.values()],
    ids=["stage-file", *(f"methods-file-{method}" for method in NATURAL_METHODS)],
)
def test_the_example_page_quotes_each_file_of_the_natural_stage_as_it_stands(text_of, quoted):
    """The example page of the buffer-stock application quotes the whole text
    of the stage file and of each methods file of the stage `natural`."""
    assert text_of(quoted) in text_of(NATURAL_PAGE)


# --- the module of the perfect-foresight application ---


def test_each_function_of_the_perfect_foresight_module_takes_its_listed_arguments_in_order():
    """Each of the twelve functions of the module of the perfect-foresight
    application, which its notebook imports, takes the arguments listed here,
    in their order."""
    perfect_foresight_module = closed_form_check()
    # `bellman_residual` and `euler_residual` take a `policy`, so that the
    # checks near the natural borrowing limit, `near_limit`, read the
    # converged policy; `gridded_route`, which computes the solution by the
    # endogenous grid method, takes `initial` pairs, so that a test can
    # provoke an extrapolation that leaves the feasible set
    assert {
        name: tuple(inspect.signature(getattr(perfect_foresight_module, name)).parameters)
        for name in (
            "closed_form_stage",
            "gridded_stage",
            "parameters",
            "piece",
            "kernel_text",
            "closed_form",
            "value_kernels",
            "bellman_residual",
            "euler_residual",
            "interpolate",
            "gridded_route",
            "comparison",
        )
    } == {
        "closed_form_stage": ("calibration",),
        "gridded_stage": ("n_a", "a_min", "a_max", "calibration"),
        "parameters": ("stage",),
        "piece": ("record", "key", "values"),
        "kernel_text": ("record", "key"),
        "closed_form": ("stage",),
        "value_kernels": ("stage",),
        "bellman_residual": ("stage", "m", "policy"),
        "euler_residual": ("stage", "m", "policy"),
        "interpolate": ("m", "knots", "values"),
        "gridded_route": ("stage", "tolerance", "iterations", "initial"),
        "comparison": ("n_a", "a_min", "a_max", "m", "tolerance", "calibration"),
    }


def test_the_path_constants_of_the_perfect_foresight_module_name_the_files_of_its_application():
    """The path constants of the module name the application's declaration
    folder, its stage file, the two methods files beside it and its
    calibration, each of the four files standing."""
    perfect_foresight_module = closed_form_check()
    folder = perfect_foresight_module.DECLARATION / "stages" / "perfect_foresight"
    assert (
        perfect_foresight_module.DECLARATION,
        perfect_foresight_module.STAGE,
        perfect_foresight_module.METHODS,
        perfect_foresight_module.GRIDDED_METHODS,
        perfect_foresight_module.CALIBRATION,
    ) == (
        perfect_foresight_module.FOLDER / "declaration",
        folder / "perfect_foresight.bl",
        folder / "methods.bl",
        folder / "methods.egm.bl",
        perfect_foresight_module.DECLARATION / "calibration" / "perfect_foresight.yml",
    )
    assert all(
        path.is_file()
        for path in (
            perfect_foresight_module.STAGE,
            perfect_foresight_module.METHODS,
            perfect_foresight_module.GRIDDED_METHODS,
            perfect_foresight_module.CALIBRATION,
        )
    )


def test_the_closed_form_record_of_the_perfect_foresight_module_holds_its_eleven_fields():
    """The record of the closed-form solution of the perfect-foresight
    application holds exactly its eleven fields: the continuation inputs that
    it supplies, their conditions, and the nine fields of the closed form."""
    perfect_foresight_module = closed_form_check()
    form = perfect_foresight_module.closed_form(perfect_foresight_module.closed_form_stage())
    assert set(vars(form)) == {
        "inputs",
        "input_conditions",
        "return_patience",
        "κ",
        "h",
        "limit",
        "consumption",
        "value",
        "marginal",
        "arrival_value",
        "arrival_marginal",
    }


def test_the_record_of_gridded_route_has_an_evaluation_that_does_not_extrapolate_by_default():
    """The record that `gridded_route` returns holds its knots, its
    consumption, its iterations and `evaluate(m, extrapolate=False)`."""
    perfect_foresight_module = closed_form_check()
    # gridded_stage(n_a, a_min, a_max): a grid of five points of a, from -40
    # to 60
    solution = perfect_foresight_module.gridded_route(
        perfect_foresight_module.gridded_stage(5, -40.0, 60.0)
    )
    assert {"knots", "consumption", "iterations", "evaluate"} <= set(vars(solution))
    assert tuple(inspect.signature(solution.evaluate).parameters) == ("m", "extrapolate")
    assert inspect.signature(solution.evaluate).parameters["extrapolate"].default is False


# --- the notebook of the perfect-foresight application ---

# the notebook of the perfect-foresight application, committed with the
# outputs of its execution
PERFECT_FORESIGHT_NOTEBOOK = (
    "applications/consumption-perfect-foresight-crra/code/closed-form-and-grid.ipynb"
)


# the intended refusal of each cell tagged `raises-exception`: the cell's id,
# the class of the exception and the condition that its message names
INTENDED_REFUSALS = {
    "discount-factor-above-the-return-impatience-bound": (
        "7297042b",
        "ValueError",
        "does not satisfy the condition β < R^(ρ - 1)",
    ),
    "growth-factor-equal-to-the-interest-factor": (
        "3c9d3030",
        "ConstructionError",
        "the derived parameter h_lim, defined as `1/(1 - Γ/R)`, has no value",
    ),
    "consumption-at-the-natural-borrowing-limit": (
        "66c54820",
        "ValueError",
        "total wealth m - L = 0.0 is not positive",
    ),
}


@pytest.fixture(scope="module")
def notebook_code_cells(text_of):
    """The code cells of the committed notebook of the perfect-foresight
    application, with the outputs of their execution."""
    cells = json.loads(text_of(PERFECT_FORESIGHT_NOTEBOOK))["cells"]
    return [cell for cell in cells if cell["cell_type"] == "code"]


def test_the_execution_counts_of_the_code_cells_of_the_notebook_run_in_order_from_one(
    notebook_code_cells,
):
    """Every code cell of the notebook of the perfect-foresight application
    holds an execution count, and the counts run in order from 1."""
    code = notebook_code_cells
    assert [cell["execution_count"] for cell in code] == list(range(1, len(code) + 1))


def test_an_error_output_of_the_notebook_stands_only_in_the_three_cells_tagged_to_raise_one(
    notebook_code_cells,
):
    """The cells of the notebook that hold an error output are exactly the
    three cells tagged `raises-exception`."""
    code = notebook_code_cells
    tagged = {
        cell["id"] for cell in code if "raises-exception" in cell["metadata"].get("tags", [])
    }
    assert tagged == {cell for cell, _, _ in INTENDED_REFUSALS.values()}
    errors = {
        cell["id"]
        for cell in code
        if any(output["output_type"] == "error" for output in cell["outputs"])
    }
    assert errors == tagged


@pytest.mark.parametrize("refusal", INTENDED_REFUSALS)
def test_each_tagged_cell_of_the_notebook_shows_its_intended_refusal(notebook_code_cells, refusal):
    """Each cell of the notebook tagged `raises-exception` holds one error, of
    the intended class, whose message names the condition that the cell
    breaks."""
    cell_id, exception_class, condition = INTENDED_REFUSALS[refusal]
    (error,) = [
        output
        for cell in notebook_code_cells
        if cell["id"] == cell_id
        for output in cell["outputs"]
        if output["output_type"] == "error"
    ]
    assert error["ename"] == exception_class
    assert condition in error["evalue"]


# --- lesson 04 ---

LESSON = "tutorials/getting-started/04-parameters-methods-and-settings.ipynb"


@pytest.fixture(scope="module")
def lesson_cells(text_of):
    """The cells of lesson 04, on parameters, methods and settings, with their
    recorded outputs."""
    return json.loads(text_of(LESSON))["cells"]


def calibrating_cell_index(cells):
    """The index of the first code cell of `cells` whose source calls `Stage`
    and names the calibration `calibration/portfolio.yml`."""
    # the first such cell, since two later cells each make a stage of their
    # own by `Stage` and calibrate it, for the refused addition and for the
    # second methods file; a cell written with the former name of the class
    # also holds the text `Stage(`
    return next(
        index
        for index, cell in enumerate(cells)
        if cell["cell_type"] == "code"
        and "Stage(" in "".join(cell["source"])
        and "calibration/portfolio.yml" in "".join(cell["source"])
    )


def test_lesson_04_introduces_the_stage_calibrated_by_one_call_after_the_symbolic_stage(
    lesson_cells,
):
    constructed = [cell.get("id") for cell in lesson_cells].index("l4-c-describes-stage")
    index = calibrating_cell_index(lesson_cells)
    assert index > constructed and lesson_cells[index - 1]["cell_type"] == "markdown"
    assert "symbolic" in "".join(lesson_cells[index - 1]["source"])


def test_lesson_04_records_the_parameters_of_the_stage_that_one_call_calibrates(
    lesson_cells,
):
    (output,) = lesson_cells[calibrating_cell_index(lesson_cells)]["outputs"]
    # the consumption stage of the cons-port application declares ρ in (1, inf)
    assert "".join(output["data"]["text/plain"]) == (
        "name  set       value  describes\nρ     (1, inf)  6.0    relative risk aversion"
    )
