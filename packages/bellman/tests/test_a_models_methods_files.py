"""The methods files of a model name no grid, no numerical technique and no
handler, declare no setting and write no argument at a solution method's
entry: the rule of Amendment 1 of specification 1.7, application by
application. The applications whose files do not yet follow the rule are
listed, so that the list shrinks as each is brought to it."""

import pytest
from application_files import ROOT

from bellman.factory.alternatives import SOLUTION_METHODS
from bellman.stage.method_rows import FORMER_NAMES
from bellman.syntax import terms as T
from bellman.syntax.lower import ToAst
from bellman.syntax.parse import build_parser
from bellman.syntax.typing_entries import typing_entries

# the applications whose methods files hold a solution method's entry and its
# equations alone, and which hold no file of techniques and no settings file
FOLLOWING = (
    "buffer-stock",
    "consumption-savings-iid",
    "housing-owner",
)


# the applications whose methods files under `declaration/` still hold a
# grid, a technique's name, a handler entry, a setting or an argument at a
# solution method's entry
NOT_YET_FOLLOWING = (
    "benhabib-2019",
    "cagetti-denardi-2006",
    "cons-port",
    "consumption-perfect-foresight-crra",
    "durables",
    "epstein-zin-savings",
    "housing-frictions",
    "housing-renting",
    "life-cycle",
    "pension-retirement",
    "portfolio-choice",
    "retirement-choice",
    "smooth-ambiguity-savings",
)


def methods_files(application):
    """The methods files of the model `application`: the additions under
    its folder `declaration/stages/`, in the order of their paths."""
    folder = ROOT / "applications" / application / "declaration" / "stages"
    return sorted(
        path
        for path in folder.glob("*/*.bl")
        if path.read_text(encoding="utf-8").startswith("@methods:")
    )


def solution_method(value):
    """Whether the value of a `.method` entry names a solution method."""
    word = value[1:].split("(", 1)[0].replace("_", "-")
    return value.startswith("!") and FORMER_NAMES.get(word, word) in SOLUTION_METHODS


def departures(application):
    """What the methods files of `application` hold that the rule takes out of
    a model's files, one sentence each."""
    found = []
    for path in methods_files(application):
        text = path.read_text(encoding="utf-8")
        name = path.relative_to(ROOT / "applications").as_posix()
        for item in ToAst().transform(build_parser().parse(text)).items:
            if (
                isinstance(item, T.Declare)
                and not isinstance(item.declaration.subject, T.Path)
                and item.declaration.value is None
            ):
                found.append(f"{name} declares a setting")
        for address, entry in typing_entries(text, str(path)).items():
            if address.endswith(".grid"):
                found.append(f"{name} writes the grid {address}")
            elif address.endswith(".handler"):
                found.append(f"{name} writes the handler entry {address}")
            elif address.endswith(".method") and not solution_method(entry.value):
                found.append(f"{name} names the technique {entry.value} at {address}")
            elif address.endswith(".method") and "(" in entry.value:
                found.append(f"{name} writes arguments at the solution method's entry {address}")
    return found


@pytest.mark.parametrize("application", FOLLOWING)
def test_a_models_methods_files_hold_a_solution_method_and_its_equations_alone(
    application,
):
    assert departures(application) == []


@pytest.mark.parametrize("application", NOT_YET_FOLLOWING)
def test_an_application_listed_as_not_yet_following_still_departs_from_the_rule(
    application,
):
    assert departures(application) != []


def test_every_application_with_a_methods_file_is_in_one_of_the_two_lists():
    held = {
        path.relative_to(ROOT / "applications").parts[0]
        for path in (ROOT / "applications").glob("*/declaration/stages/*/*.bl")
        if path.read_text(encoding="utf-8").startswith("@methods:")
    }
    assert held == set(FOLLOWING) | set(NOT_YET_FOLLOWING)
    assert not set(FOLLOWING) & set(NOT_YET_FOLLOWING)
