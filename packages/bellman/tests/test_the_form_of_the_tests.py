"""The form of the test files of this folder: what a test function may hold,
the limits of a test and of a file, the length of a docstring, and where a
shared piece stands."""

import ast
from pathlib import Path

import pytest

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


@pytest.fixture(scope="module")
def trees():
    """The syntax tree of each Python file of the folder, by its path in it."""
    return {
        path.relative_to(TESTS).as_posix(): ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(TESTS.rglob("*.py"))
    }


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


def test_no_test_function_has_a_docstring(trees):
    # the name of a test states its claim
    assert [
        f"{file}::{node.name}"
        for file, tree in trees.items()
        for node in definitions(tree)
        if is_test(node) and docstring_lines(node)
    ] == []


def test_no_test_function_exceeds_its_limits_of_lines_and_assert_statements(trees):
    over = []
    for file, tree in trees.items():
        for node in definitions(tree):
            if not is_test(node):
                continue
            lines = node.end_lineno - node.lineno + 1
            asserts = sum(isinstance(inner, ast.Assert) for inner in ast.walk(node))
            if lines > LINES_OF_A_TEST or asserts > ASSERT_STATEMENTS_OF_A_TEST:
                over.append(f"{file}::{node.name}: {lines} lines, {asserts} assert statements")
    assert over == []


def test_no_file_exceeds_its_limit_of_lines():
    assert [
        path.relative_to(TESTS).as_posix()
        for path in sorted(TESTS.rglob("*.py"))
        if len(path.read_text(encoding="utf-8").splitlines()) > LINES_OF_A_FILE
    ] == []


def test_the_docstring_of_a_fixture_a_helper_or_a_class_has_at_most_two_lines(trees):
    assert [
        f"{file}::{node.name}: {docstring_lines(node)} lines"
        for file, tree in trees.items()
        for node in definitions(tree)
        if not is_test(node) and docstring_lines(node) > LINES_OF_A_DOCSTRING
    ] == []


def test_a_module_docstring_has_at_most_ten_lines_outside_the_scripts(trees):
    assert [
        f"{file}: {docstring_lines(tree)} lines"
        for file, tree in trees.items()
        if file not in SCRIPTS and docstring_lines(tree) > LINES_OF_A_MODULE_DOCSTRING
    ] == []


def test_no_file_imports_from_a_test_file(trees):
    # a piece that two test files read stands in a shared module
    imported = []
    for file, tree in trees.items():
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            elif isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            imported += [f"{file}: {module}" for module in modules if module.startswith("test_")]
    assert imported == []


def test_no_two_test_functions_have_one_name(trees):
    # two tests of one name state one claim twice
    places = {}
    for file, tree in trees.items():
        for node in definitions(tree):
            if is_test(node):
                places.setdefault(node.name, []).append(file)
    assert {name: files for name, files in places.items() if len(files) > 1} == {}
