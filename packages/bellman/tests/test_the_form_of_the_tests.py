"""The form of the test files of this folder: what a test function may hold,
the limits of a test and of a file, the length of a docstring, and where a
shared piece stands. The other test folders of the repository break these
rules of form at most as often as a table of this file records."""

import ast
from pathlib import Path

import pytest
from application_files import ROOT

TESTS = Path(__file__).parent
# the limits of a test function and of a file
LINES_OF_A_TEST = 60
ASSERT_STATEMENTS_OF_A_TEST = 10
LINES_OF_A_FILE = 1500
# the lines of the docstring of a fixture, a helper or a class, and of a module
LINES_OF_A_DOCSTRING = 2
LINES_OF_A_MODULE_DOCSTRING = 10
# the scripts of the folder, whose module docstrings say how to run them
SCRIPTS = ("import_rules.py", "snapshot/record.py", "snapshot/validate_encodings.py")
# the seven rules of form, each the claim of one test of this file
RULES = (
    "no test function has a docstring",
    "no test function exceeds its limits of lines and assert statements",
    "no file exceeds its limit of lines",
    "the docstring of a fixture, a helper or a class has at most two lines",
    "a module docstring has at most ten lines outside the scripts",
    "no file imports from a test file",
    "no two test functions have one name",
)
# the other folders of test files that the suites of the repository run, by
# their paths from the root of the repository
OTHER_TEST_FOLDERS = (
    "applications/benhabib-2019/tests",
    "applications/buffer-stock/tests",
    "applications/cagetti-denardi-2006/tests",
    "applications/cons-port/code/tests",
    "applications/cons-port/tests",
    "applications/consumption-perfect-foresight-crra/tests",
    "applications/durables/tests",
    "applications/housing-owner/tests",
    "applications/housing-renting/tests",
    "applications/life-cycle/tests",
    "applications/portfolio-choice/tests",
    "applications/retirement-choice/tests",
    "packages/asva/tests",
    "packages/bellman-matsya-client/tests",
    "packages/bellman-workbench/tests",
    "packages/matsya/tests",
    "packages/meaning-map-training/tests",
    "tests",
    "tutorials/tests",
)
# the present number of breaches of each rule in each other test folder, in
# the order of the rules above; a number is lowered when breaches of its
# folder are corrected, and no number is raised
RECORDED_BREACHES = {
    "applications/benhabib-2019/tests": (0, 0, 0, 0, 1, 0, 0),
    "applications/buffer-stock/tests": (0, 0, 0, 2, 0, 0, 0),
    "applications/cagetti-denardi-2006/tests": (0, 0, 0, 0, 1, 0, 0),
    "applications/cons-port/code/tests": (2, 2, 0, 3, 0, 0, 0),
    "applications/cons-port/tests": (0, 0, 0, 0, 0, 0, 0),
    "applications/consumption-perfect-foresight-crra/tests": (0, 0, 0, 0, 0, 0, 0),
    "applications/durables/tests": (0, 1, 0, 1, 1, 0, 0),
    "applications/housing-owner/tests": (0, 0, 0, 1, 1, 0, 0),
    "applications/housing-renting/tests": (0, 1, 0, 0, 1, 0, 0),
    "applications/life-cycle/tests": (0, 1, 0, 0, 0, 0, 0),
    "applications/portfolio-choice/tests": (0, 0, 0, 0, 1, 0, 0),
    "applications/retirement-choice/tests": (0, 1, 0, 0, 1, 0, 0),
    "packages/asva/tests": (16, 0, 0, 3, 3, 0, 0),
    "packages/bellman-matsya-client/tests": (64, 35, 2, 32, 12, 1, 0),
    "packages/bellman-workbench/tests": (0, 247, 12, 328, 22, 0, 2),
    "packages/matsya/tests": (93, 86, 1, 81, 15, 2, 0),
    "packages/meaning-map-training/tests": (5, 2, 0, 7, 2, 0, 0),
    "tests": (134, 5, 0, 34, 1, 0, 0),
    "tutorials/tests": (13, 0, 0, 4, 1, 0, 0),
}


def texts_in(folder):
    """The text of each Python file of a folder, by its path in the folder."""
    return {
        path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(folder.rglob("*.py"))
    }


def trees_of(texts):
    """The syntax tree of each text, by the path of its file."""
    return {file: ast.parse(text) for file, text in texts.items()}


@pytest.fixture(scope="module")
def trees():
    """The syntax tree of each Python file of the folder, by its path in it."""
    return trees_of(texts_in(TESTS))


def definitions(tree):
    """Each function and each class of a module, at any depth."""
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return [node for node in ast.walk(tree) if isinstance(node, kinds)]


def docstring_lines(node):
    """The number of lines of the docstring of a module, a class or a
    function, and 0 where it has none."""
    first = node.body[0] if node.body else None
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
        if isinstance(first.value.value, str):
            return first.end_lineno - first.lineno + 1
    return 0


def is_test(node):
    """Whether a definition is a test function."""
    return not isinstance(node, ast.ClassDef) and node.name.startswith("test")


def docstrings_of_test_functions(trees):
    """Each test function with a docstring, by its file and its name."""
    return [
        f"{file}::{node.name}"
        for file, tree in trees.items()
        for node in definitions(tree)
        if is_test(node) and docstring_lines(node)
    ]


def functions_over_the_limits_of_a_test(trees):
    """Each test function with more lines or more assert statements than a
    test may have, with both of its numbers."""
    over = []
    for file, tree in trees.items():
        for node in definitions(tree):
            if not is_test(node):
                continue
            lines = node.end_lineno - node.lineno + 1
            asserts = sum(isinstance(inner, ast.Assert) for inner in ast.walk(node))
            if lines > LINES_OF_A_TEST or asserts > ASSERT_STATEMENTS_OF_A_TEST:
                over.append(f"{file}::{node.name}: {lines} lines, {asserts} assert statements")
    return over


def files_over_the_limit_of_lines(texts):
    """Each file with more lines than a file may have."""
    return [file for file, text in texts.items() if len(text.splitlines()) > LINES_OF_A_FILE]


def docstrings_over_two_lines(trees):
    """Each fixture, helper or class whose docstring has more than two lines,
    with its number of lines."""
    return [
        f"{file}::{node.name}: {docstring_lines(node)} lines"
        for file, tree in trees.items()
        for node in definitions(tree)
        if not is_test(node) and docstring_lines(node) > LINES_OF_A_DOCSTRING
    ]


def module_docstrings_over_ten_lines(trees, scripts=SCRIPTS):
    """Each file outside the scripts whose module docstring has more than ten
    lines, with its number of lines."""
    return [
        f"{file}: {docstring_lines(tree)} lines"
        for file, tree in trees.items()
        if file not in scripts and docstring_lines(tree) > LINES_OF_A_MODULE_DOCSTRING
    ]


def imports_from_test_files(trees):
    """Each import of a module whose dotted name holds a test file, by the
    importing file."""
    imported = []
    for file, tree in trees.items():
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            elif isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            imported += [
                f"{file}: {module}"
                for module in modules
                if any(part.startswith("test_") for part in module.split("."))
            ]
    return imported


def names_shared_by_test_functions(trees):
    """Each name of more than one test function, with the files of those
    functions."""
    places = {}
    for file, tree in trees.items():
        for node in definitions(tree):
            if is_test(node):
                places.setdefault(node.name, []).append(file)
    return {name: files for name, files in places.items() if len(files) > 1}


def breaches_in(folder):
    """The breaches of each rule in the Python files of a folder, by the rule;
    no file of the folder counts as a script."""
    texts = texts_in(folder)
    trees = trees_of(texts)
    found = (
        docstrings_of_test_functions(trees),
        functions_over_the_limits_of_a_test(trees),
        files_over_the_limit_of_lines(texts),
        docstrings_over_two_lines(trees),
        module_docstrings_over_ten_lines(trees, scripts=()),
        imports_from_test_files(trees),
        names_shared_by_test_functions(trees),
    )
    return dict(zip(RULES, found, strict=True))


def test_no_test_function_has_a_docstring(trees):
    # the name of a test states its claim
    with_docstrings = docstrings_of_test_functions(trees)
    assert with_docstrings == []


def test_no_test_function_exceeds_its_limits_of_lines_and_assert_statements(trees):
    over = functions_over_the_limits_of_a_test(trees)
    assert over == []


def test_no_file_exceeds_its_limit_of_lines():
    long_files = files_over_the_limit_of_lines(texts_in(TESTS))
    assert long_files == []


def test_the_docstring_of_a_fixture_a_helper_or_a_class_has_at_most_two_lines(trees):
    long_docstrings = docstrings_over_two_lines(trees)
    assert long_docstrings == []


def test_a_module_docstring_has_at_most_ten_lines_outside_the_scripts(trees):
    long_docstrings = module_docstrings_over_ten_lines(trees)
    assert long_docstrings == []


def test_no_file_imports_from_a_test_file(trees):
    # a piece that two test files read stands in a shared module
    imported = imports_from_test_files(trees)
    assert imported == []


def test_no_two_test_functions_have_one_name(trees):
    # two tests of one name state one claim twice
    shared_names = names_shared_by_test_functions(trees)
    assert shared_names == {}


@pytest.mark.parametrize("folder", OTHER_TEST_FOLDERS)
def test_no_other_test_folder_has_more_breaches_of_a_rule_than_its_recorded_number(folder):
    # a lower number passes, and the table is then lowered to it
    if not (ROOT / folder).is_dir():
        pytest.skip(f"the folder {folder} does not stand in this repository")
    found = breaches_in(ROOT / folder)
    over = [
        f"{folder}: the number of breaches of the rule '{rule}' is {len(found[rule])}, "
        f"and the table records {recorded}: {found[rule]}"
        for rule, recorded in zip(RULES, RECORDED_BREACHES[folder], strict=True)
        if len(found[rule]) > recorded
    ]
    assert over == []
