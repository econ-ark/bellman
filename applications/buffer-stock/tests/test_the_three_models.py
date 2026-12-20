"""The three models of the folder: the natural borrowing constraint, an
artificial borrowing constraint and the Tractable model. Each has a stage
file, one methods file for each solution method, a calibration file for each
parameterization and a trellis file, and `models.yml` names them all."""

import warnings
from pathlib import Path

import numpy as np
import pytest
import yaml

from bellman.stage import MakeStage, alternatives, load_stage
from bellman.trellis import load_trellis, specify_trellis

FOLDER = Path(__file__).resolve().parents[1]
DECLARATION = FOLDER / "declaration"
MANIFEST = yaml.safe_load((FOLDER / "models.yml").read_text(encoding="utf-8"))
MODELS = MANIFEST["models"]
METHODS = ("argmax", "euler_root", "egm")
CASES = [
    (model, name) for model, entry in MODELS.items() for name in entry["calibrations"]
]


def bound(model, calibration, method):
    """The model's stage with one calibration file and one methods file."""
    entry = MODELS[model]
    stage = MakeStage(load_stage(str(FOLDER / entry["stage"])))
    stage.bind(str(FOLDER / entry["calibrations"][calibration]["file"]))
    stage.bind(str(FOLDER / entry["methods"][method]))
    stage.bind({})
    return stage


def statements(path):
    """The lines of a file that are neither blank nor a comment."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [
        line.strip()
        for line in lines
        if line.strip() and not line.lstrip().startswith("#")
    ]


def test_the_manifest_names_every_file_of_the_three_models():
    named = set()
    for entry in MODELS.values():
        named.add(entry["stage"])
        named.update(entry["methods"].values())
        for calibration in entry["calibrations"].values():
            named.update((calibration["file"], calibration["trellis"]))
    held = set()
    for model in MODELS:
        held.update(DECLARATION.glob(f"stages/{model}/*"))
        held.update(DECLARATION.glob(f"calibration/{model}.*.yml"))
        held.update(DECLARATION.glob(f"trellis.{model}.*.yml"))
    assert named == {path.relative_to(FOLDER).as_posix() for path in held}
    stones = {entry["stone"] for entry in MODELS.values()}
    assert stones == {
        "code/hark_rosetta_buffer_stock_theory.py",
        "code/hark_rosetta_tractable.py",
    }
    assert all((FOLDER / stone).is_file() for stone in stones)
    assert all(
        (FOLDER / document).is_file() for document in MANIFEST["documents"].values()
    )


@pytest.mark.parametrize("model", MODELS)
def test_a_stage_is_eligible_for_every_method_and_holds_one_file_for_each(model):
    listed = alternatives(FOLDER / MODELS[model]["stage"])
    assert listed.eligible == ("!valuemax", "!argmax", "!euler_root", "!egm")
    for method in METHODS:
        assert [Path(file).name for file in listed[f"!{method}"].files] == [
            f"methods.{method}.bl"
        ]
        assert MODELS[model]["methods"][method].endswith(f"/methods.{method}.bl")
    assert [Path(file).name for file in listed.additions] == []


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(("model", "calibration"), CASES)
def test_a_methods_file_binds_under_the_method_that_it_names(
    model, calibration, method
):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        stage = bound(model, calibration, method)
    assert {task: stage.methods[task].method.name for task in stage.methods} == {
        "policy": method
    }
    assert stage.methods["policy"].grid is None
    assert sorted(stage.settings) == []


@pytest.mark.parametrize("model", MODELS)
def test_a_stage_file_declares_the_maximization_and_no_equation_of_a_method(model):
    lines = statements(FOLDER / MODELS[model]["stage"])
    assert sum("argmax" in line for line in lines) == 1
    assert not [line for line in lines if "𝑑𝑢" in line or line.startswith("D_")]
    assert not [line for line in lines if ".method" in line or "method :" in line]


@pytest.mark.parametrize("model", MODELS)
def test_the_methods_file_of_the_maximization_holds_its_name_alone(model):
    assert statements(FOLDER / MODELS[model]["methods"]["argmax"]) == [
        f"@methods: {model}",
        "policy.method : !argmax",
    ]


@pytest.mark.parametrize("model", MODELS)
def test_the_two_euler_based_methods_state_their_shared_lines_alike(model):
    def shared(method):
        """Marginal utility and the two derivative lines of a methods file,
        each without the spaces that align it."""
        lines = statements(FOLDER / MODELS[model]["methods"][method])
        ids = ("[id=marg_util]", "[id=marginal]")
        return [" ".join(line.split()) for line in lines if line.endswith(ids)]

    assert len(shared("egm")) == 3
    assert shared("egm") == shared("euler_root")


@pytest.mark.parametrize(
    ("method", "line"),
    [("argmax", "optimality"), ("euler_root", "euler"), ("egm", "cons_choice")],
)
@pytest.mark.parametrize("model", MODELS)
def test_the_policy_builder_solves_the_equation_of_the_method_named(
    model, method, line
):
    calibration = next(iter(MODELS[model]["calibrations"]))
    operations = list(bound(model, calibration, method).builder.policy.list())
    assert any(operation.startswith(f"{line}:") for operation in operations)
    assert any("Argmax" in operation for operation in operations) == (
        method == "argmax"
    )


@pytest.mark.parametrize(("model", "calibration"), CASES)
def test_a_trellis_file_specifies_its_model_under_the_endogenous_grid_method(
    model, calibration
):
    entry = MODELS[model]["calibrations"][calibration]
    specified = specify_trellis(load_trellis(str(FOLDER / entry["trellis"])))
    stage = specified["periods"][0]["stages"][model]
    assert {task: stage.methods[task].method.name for task in stage.methods} == {
        "policy": "egm"
    }
    given = yaml.safe_load((FOLDER / entry["file"]).read_text(encoding="utf-8"))[
        "calibration"
    ]
    assert {name: stage.par[name].value for name in given} == given


@pytest.mark.parametrize(("model", "calibration"), CASES)
def test_a_calibration_file_gives_the_models_free_parameters_and_no_other(
    model, calibration
):
    file = FOLDER / MODELS[model]["calibrations"][calibration]["file"]
    given = yaml.safe_load(file.read_text(encoding="utf-8"))["calibration"]
    assert sorted(given) == sorted(MODELS[model]["parameters"])


def test_the_two_models_of_the_paper_share_the_shocks_of_its_baseline():
    files = [
        FOLDER / MODELS[model]["calibrations"][calibration]["file"]
        for model, calibration in CASES
        if model != "tractable"
    ]
    shocks = ("μ_ψ", "s_ψ", "ψ_min", "ψ_max", "μ_θ", "s_θ", "θ_min", "θ_max")
    read = [
        yaml.safe_load(file.read_text(encoding="utf-8"))["calibration"]
        for file in files
    ]
    assert all(
        {name: one[name] for name in shocks} == {name: read[0][name] for name in shocks}
        for one in read
    )
    # each bound stands three standard deviations of the log, before truncation, from its location
    one = read[0]
    for location, scale, lowest, highest in (
        ("μ_ψ", "s_ψ", "ψ_min", "ψ_max"),
        ("μ_θ", "s_θ", "θ_min", "θ_max"),
    ):
        np.testing.assert_allclose(
            np.log(one[lowest]), one[location] - 3 * one[scale], rtol=1e-12
        )
        np.testing.assert_allclose(
            np.log(one[highest]), one[location] + 3 * one[scale], rtol=1e-12
        )


def truncated_lognormal(location, scale, lowest, highest):
    """Points and probabilities of the lognormal whose log has the mean
    `location` and the standard deviation `scale` before its truncation to
    the bounds `lowest` and `highest`, by Gauss-Legendre quadrature."""
    nodes, weights = np.polynomial.legendre.leggauss(64)
    low, high = np.log(lowest), np.log(highest)
    logs = (low + high) / 2 + (high - low) / 2 * nodes
    density = np.exp(-(((logs - location) / scale) ** 2) / 2) * weights
    return np.exp(logs), density / density.sum()


@pytest.mark.parametrize(
    ("model", "calibration"), [case for case in CASES if case[0] != "tractable"]
)
def test_each_shock_has_a_mean_of_one_and_the_papers_standard_deviation(
    model, calibration
):
    stage = bound(model, calibration, "egm")
    value = {name: stage.par[name].value for name in stage.par}
    for draw in ("ψ", "θ"):
        points, chances = truncated_lognormal(
            value[f"μ_{draw}"],
            value[f"s_{draw}"],
            value[f"{draw}_min"],
            value[f"{draw}_max"],
        )
        np.testing.assert_allclose(chances @ points, 1.0, rtol=1e-12)
        logs = np.log(points)
        deviation = np.sqrt(chances @ (logs - chances @ logs) ** 2)
        np.testing.assert_allclose(deviation, 0.1, rtol=1e-10)
    # transitory income: the income while unemployed, or the employed draw, scaled
    points, chances = truncated_lognormal(
        value["μ_ξ"], value["s_θ"], value["ξ_emp_min"], value["ξ_emp_max"]
    )
    mean = value["p_zero"] * value["ξ_u"] + (1 - value["p_zero"]) * (chances @ points)
    np.testing.assert_allclose(mean, 1.0, rtol=1e-12)


def test_the_natural_models_derived_parameters_follow_from_the_unemployment_income():
    stage = bound("natural", "positive_unemployment_income", "egm")
    value = {name: stage.par[name].value for name in stage.par}
    p, floor, income = value["p_zero"], value["θ_min"], value["ξ_u"]
    assert income == 0.3
    np.testing.assert_allclose(
        value["ξ_u_sup"], floor / (1 - p * (1 - floor)), rtol=1e-15
    )
    np.testing.assert_allclose(value["ξ_scale"], (1 - p * income) / (1 - p), rtol=1e-15)
    np.testing.assert_allclose(value["ξ_emp_min"], floor * value["ξ_scale"], rtol=1e-15)
    assert income < value["ξ_emp_min"]


def test_the_natural_model_refuses_an_unemployment_income_above_its_bound(tmp_path):
    entry = MODELS["natural"]
    file = FOLDER / entry["calibrations"]["positive_unemployment_income"]["file"]
    given = yaml.safe_load(file.read_text(encoding="utf-8"))
    given["calibration"]["ξ_u"] = 0.8
    refused = tmp_path / "an_unemployment_income_above_the_bound.yml"
    refused.write_text(yaml.safe_dump(given, allow_unicode=True), encoding="utf-8")
    stage = MakeStage(load_stage(str(FOLDER / entry["stage"])))
    with pytest.raises(Exception, match="ξ_u"):
        stage.bind(str(refused))


def test_the_tractable_models_derived_parameters_are_those_of_its_text():
    stage = bound("tractable", "benchmark", "egm")
    value = {name: stage.par[name].value for name in stage.par}
    np.testing.assert_allclose(
        value["G_hfix"], value["G"] / (1 - value["p_unemp"]), rtol=1e-15
    )
    np.testing.assert_allclose(
        value["κ"],
        1 - (value["R"] * value["β"]) ** (1 / value["ρ"]) / value["R"],
        rtol=1e-15,
    )
    # the text's benchmark: the unemployed consume about 0.061 of their resources
    assert round(value["κ"], 3) == 0.061


@pytest.mark.parametrize("model", MODELS)
def test_marginal_utility_is_the_derivative_of_utility_and_its_inverse_inverts_it(
    model,
):
    sympy = pytest.importorskip("sympy")
    calibration = next(iter(MODELS[model]["calibrations"]))
    stage = bound(model, calibration, "egm")
    utility, marginal, inverse = (
        stage.definitions[f"{model}:function:{name}"].sympy[0]
        for name in ("𝑢", "𝑑𝑢", "𝑑𝑢𝑖𝑛𝑣")
    )
    (consumption,) = utility.variables
    derivative = sympy.diff(utility.expr, consumption)
    assert (
        sympy.simplify(
            derivative - marginal.expr.subs(marginal.variables[0], consumption)
        )
        == 0
    )
    (aversion,) = marginal.expr.free_symbols - set(marginal.variables)
    at = {aversion: 2.0}
    points = np.array([0.01, 0.5, 1.0, 5.0, 100.0])
    marginal_at = sympy.lambdify(marginal.variables, marginal.expr.subs(at), "numpy")
    inverse_at = sympy.lambdify(inverse.variables, inverse.expr.subs(at), "numpy")
    np.testing.assert_allclose(inverse_at(marginal_at(points)), points, rtol=1e-12)
