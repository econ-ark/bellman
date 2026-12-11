"""The two sets of cases. A plain run of pytest runs the default set and skips
each case marked complete_set; a run with --complete runs every case.
`one_row_by_default` puts one row of a table in the default set. In a run
with -n, the cases of one stage file run in one process, and so do the other
cases of one test file, except those that the file puts in a named group."""

import functools
from pathlib import Path

import pytest
from application_files import CORPUS, ROOT


def one_row_by_default(rows, default=None):
    """The rows of a table as the cases of `pytest.mark.parametrize`, every row
    but the default one marked `complete_set`."""
    rows = list(rows)
    if not rows:
        return []
    if default is None:
        consumption = ("cons", CORPUS["cons"], ROOT / CORPUS["cons"])
        default = next((row for row in rows if row in consumption), rows[0])
    elif default not in rows:
        raise ValueError(f"the default row {default!r} is not a row of the table")
    # no case has an id of its own, so that the test id of a row is the id that
    # the `ids` argument of `parametrize`, or pytest itself, makes of the row
    return [
        pytest.param(row, marks=() if row == default else pytest.mark.complete_set) for row in rows
    ]


# the mark of a case that runs only with --complete
COMPLETE_SET_MARK = "complete_set"


# the reason that pytest gives for each case of the complete set it skips
SKIP_REASON = "in the complete set alone; run pytest with --complete"


# The hooks below act once in a run, however many conftest.py files import
# them: pytest calls a hook once for each conftest.py that holds it, and the
# root folder `tests/` and the folder of the package's tests each have one.
# The option stands in a group of its own, where the hook finds it; the run
# records in its stash, by these three keys, that the skips are given, that
# the groups of the cases are given and that the line at the start of the run
# is written.
OPTION_GROUP = "two sets"


SKIPS_GIVEN = pytest.StashKey[bool]()


GROUPS_GIVEN = pytest.StashKey[bool]()


HEADER_WRITTEN = pytest.StashKey[bool]()


# In a run with -n, pytest-xdist sends the cases to its processes, and each
# process that runs a case of a stage file elaborates the file and computes
# its graphs and cards again, as it builds again each fixture of a module or of
# the session that its cases read. In such a run each case therefore carries
# the mark `xdist_group`, and the scheduler `loadgroup` of pytest-xdist sends
# all cases of one group to one process: a case whose parameter is the path of
# a stage file is in the group of that file, named by its path from the root,
# and every other case is in the group of its test file, unless its test or
# its module carries the mark already.
GROUP_MARK = "xdist_group"


# A process of pytest-xdist reads the command line, not the options of the
# run that starts it, so the run tells each process by this key of its input
# that the scheduler is `loadgroup`.
LOADGROUP_INPUT = "two_sets_loadgroup"


# the groups that test files give by name, each to the cases that read one
# fixture of the session that costs seconds: the durables trellis of
# `assembled_durables_trellis`, the refusal catalogue of `catalogue_entries`
# and the solutions of `perfect_foresight_solutions`
ASSEMBLED_DURABLES_GROUP = "assembled-durables"


REFUSAL_CATALOGUE_GROUP = "refusal-catalogue"


PERFECT_FORESIGHT_GROUP = "perfect-foresight-solutions"


@functools.cache
def stage_file_at(value):
    """The path from the root of the stage file at `value`, a path absolute or
    from the root; None where no stage file of the repository stands there."""
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        return None
    if not path.read_text(encoding="utf-8").startswith("@stage:"):
        return None
    return path.relative_to(ROOT).as_posix()


def group_of_case(item):
    """The group of the case `item`: the first stage file that a parameter of
    the case names, or else the case's test file."""
    values = item.callspec.params.values() if hasattr(item, "callspec") else ()
    paths = (str(value) for value in values if isinstance(value, (str, Path)))
    files = (stage_file_at(path) for path in paths if path.endswith(".bl"))
    return next((file for file in files if file is not None), item.nodeid.split("::")[0])


def pytest_configure(config):
    """The scheduler loadgroup in place of load in a run with -n and in its
    processes; the mark xdist_group known where pytest-xdist is not."""
    if getattr(config.option, "dist", None) == "load":
        config.option.dist = "loadgroup"
    if getattr(config, "workerinput", {}).get(LOADGROUP_INPUT, False):
        config.option.loadgroup = True
    if not config.pluginmanager.hasplugin("xdist"):
        config.addinivalue_line("markers", f"{GROUP_MARK}(name): the group of a case")


# a hook of pytest-xdist, which a run without it does not call
@pytest.hookimpl(optionalhook=True)
def pytest_configure_node(node):
    """The input of a process of pytest-xdist that says whether the run sends
    its cases to the processes by group."""
    node.workerinput[LOADGROUP_INPUT] = node.config.getvalue("dist") == "loadgroup"


def pytest_addoption(parser):
    """The option --complete, added by the first conftest.py of the run that
    imports this hook."""
    group = parser.getgroup(OPTION_GROUP, "the default set and the complete set of cases")
    if any("--complete" in option.names() for option in group.options):
        return
    group.addoption(
        "--complete",
        action="store_true",
        default=False,
        help=f"run every case: the default set and the cases marked {COMPLETE_SET_MARK}",
    )


# first among the hooks, so that the hook of a process of pytest-xdist, which
# adds the group to the case's identifier, finds the mark
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    """The group mark of each case in a run with -n, and a skip for each case
    marked complete_set unless the run has --complete; each given once."""
    grouped = getattr(config.option, "loadgroup", False) or (
        getattr(config.option, "dist", None) == "loadgroup"
    )
    if grouped and not config.stash.get(GROUPS_GIVEN, False):
        config.stash[GROUPS_GIVEN] = True
        for item in items:
            if item.get_closest_marker(GROUP_MARK) is None:
                item.add_marker(pytest.mark.xdist_group(group_of_case(item)))
    if config.getoption("--complete") or config.stash.get(SKIPS_GIVEN, False):
        return
    config.stash[SKIPS_GIVEN] = True
    skip = pytest.mark.skip(reason=SKIP_REASON)
    for item in items:
        if item.get_closest_marker(COMPLETE_SET_MARK) is not None:
            item.add_marker(skip)


def pytest_report_header(config):
    """The line at the start of a run that says which set runs, written once
    in the run."""
    if config.stash.get(HEADER_WRITTEN, False):
        return None
    config.stash[HEADER_WRITTEN] = True
    if config.getoption("--complete"):
        return "the complete set: every case runs"
    return (
        f"the default set: cases marked {COMPLETE_SET_MARK} are skipped; --complete runs "
        "every case"
    )
