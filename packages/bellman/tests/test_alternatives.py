"""The alternatives of a stage, `alternatives(<stage file>)`: the methods
files beside the stage file by the solution method each names, and the
solution methods for which the stage is eligible."""

from pathlib import Path

import pytest
from application_files import BUFFER_STOCK_DECLARATION, ROOT
from stage_texts import buffer_stock_text_without_derivative_lines

from bellman.stage import MakeStage, alternatives, load_stage

APPLICATIONS = ROOT / "applications"
DECLARATION = ROOT / BUFFER_STOCK_DECLARATION
STAGE = DECLARATION / "stages/buffer_stock/buffer_stock.bl"
CALIBRATION = DECLARATION / "calibration/buffer_stock.yml"
PORTFOLIO = APPLICATIONS / "portfolio-choice/declaration/stages"
PERFECT_FORESIGHT = (
    APPLICATIONS
    / "consumption-perfect-foresight-crra/declaration/stages"
    / "perfect_foresight/perfect_foresight.bl"
)
HEAD = "@methods: buffer_stock\n"
EGM = (
    "[id=policy, policy.method : !egm] {\n"
    "    c[>] = (β*D_{a}V[>])^(-1/ρ)    :: [id=InvEuler]\n"
    "    m[>] = a + c[>]    :: [id=g_cntn_to_dcsn]\n"
    "    c[~] = c[>]    :: [id=cons_choice]\n}\n"
)
EULER = "[id=policy, policy.method : !euler_root] {\n    𝑑𝑢(c) = β*D_{a}V[>]    :: [id=euler]\n}\n"
MAXIMIZATION = "cntn_to_dcsn.method : !valuemax\npolicy.method : !argmax\n"
# One methods file for each method beside a copy of the buffer-stock stage
# file, which holds the two derivative lines, a file that names no solution
# method, and a file of another stage.
LAYOUT = {
    "methods.egm.bl": HEAD + EGM,
    "methods.euler_root.bl": HEAD + EULER,
    "methods.max.bl": HEAD + MAXIMIZATION,
    "methods.handlers.bl": HEAD + 'dcsn_to_arvl.handler : "example:arrival"\n',
    "other.bl": "@methods: another_stage\npolicy.method : !egm\n",
}


def folder(directory, files, stage=None):
    """The path of the buffer-stock stage file written in `directory`, or of
    the text `stage`, with the methods files `files`, texts by their names."""
    for name, text in files.items():
        (directory / name).write_text(text, encoding="utf-8")
    path = directory / STAGE.name
    path.write_text(stage or STAGE.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def names(paths):
    return [Path(path).name for path in paths]


@pytest.fixture(scope="module")
def layout(tmp_path_factory):
    return alternatives(folder(tmp_path_factory.mktemp("layout"), LAYOUT))


def test_a_stage_is_eligible_for_the_method_whose_lines_its_methods_file_writes():
    held = alternatives(STAGE)["!egm"]
    assert held.eligible and names(held.files) == ["methods.bl"]


def test_a_stage_that_declares_a_maximization_is_eligible_for_it_with_no_methods_file(tmp_path):
    (entry,) = alternatives(folder(tmp_path, {}))["!argmax"].entries
    assert entry.eligible and entry.file is None and entry.place is None


def test_a_stage_is_not_eligible_for_a_method_whose_equation_no_file_declares():
    (entry,) = alternatives(PERFECT_FORESIGHT)["!euler_root"].entries
    assert not entry.eligible and "Euler equation" in entry.missing[0]


def test_each_methods_file_beside_the_stage_file_stands_under_the_method_it_names(layout):
    assert layout.eligible == ("!valuemax", "!argmax", "!euler_root", "!egm")
    assert {method: names(held.files) for method, held in layout.items()} == {
        "!valuemax": ["methods.max.bl"],
        "!argmax": ["methods.max.bl"],
        "!euler_root": ["methods.euler_root.bl"],
        "!egm": ["methods.egm.bl"],
        "!explicit": [],
    }


def test_a_file_that_names_no_solution_method_is_listed_apart_and_one_of_another_stage_nowhere(
    layout,
):
    assert names(layout.additions) == ["methods.handlers.bl"]
    assert "other.bl" not in str(layout)


@pytest.mark.parametrize(
    ("text", "method", "missing"),
    [
        (HEAD + "policy.method : !egm\n", "!egm", "writes no line of the method"),
        (HEAD + EGM, "!egm", "holds a derivative line"),
        (HEAD + EULER, "!euler_root", "holds a derivative line"),
    ],
    ids=["egm-without-lines", "egm-without-derivative-lines", "euler-without-derivative-lines"],
)
def test_an_entry_binds_without_the_equations_of_its_method_and_the_stage_is_not_eligible(
    tmp_path, text, method, missing
):
    stage_file = folder(
        tmp_path, {"methods.bl": text}, buffer_stock_text_without_derivative_lines()
    )
    stage = MakeStage(load_stage(str(stage_file)))
    stage.bind(str(CALIBRATION))
    stage.bind(str(tmp_path / "methods.bl"))
    (entry,) = alternatives(stage_file)[method].entries
    assert not entry.eligible and missing in " ".join(entry.missing)


@pytest.mark.parametrize(
    ("stage", "method"),
    [("cons_obs/cons_obs.bl", "!egm"), ("port/port.bl", "!euler_root")],
    ids=["inverted-euler-equation", "euler-equation"],
)
def test_an_equation_of_a_method_in_the_stage_file_makes_the_stage_eligible(stage, method):
    held = alternatives(PORTFOLIO / stage)[method]
    assert held.eligible and [entry.file for entry in held.entries] == [None]


def test_each_eligible_alternative_binds_under_the_method_that_names_it(layout):
    for held in layout.values():
        for entry in held.entries:
            if not entry.eligible:
                continue
            stage = MakeStage(load_stage(layout.file))
            stage.bind(str(CALIBRATION))
            stage.bind(entry.file)
            assert f"!{stage.methodized.methods[entry.place].method.name}" == entry.method


def test_a_method_is_read_by_its_name_without_the_mark_and_by_its_former_name(layout):
    assert layout["egm"] is layout["!egm"]
    assert layout["!vfi"].method == "!valuemax"
    with pytest.raises(KeyError):
        layout["!gauss_hermite"]


def test_the_printed_record_has_a_heading_and_one_line_for_each_alternative(layout):
    lines = str(layout).splitlines()
    assert lines[0] == "Stage buffer_stock: alternatives by method"
    assert [line.split()[0] for line in lines[2:7]] == list(layout)
