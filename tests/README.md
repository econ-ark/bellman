# Tests

The workflow `.github/workflows/tests.yml` runs the tests on GitHub, on Ubuntu with Python 3.12. To run them on your machine, first install what the workflow installs, in the activated environment and from the root of the repository:

```bash
python -m pip install -e "packages/bellman[dev,docs,explore,symbolic]"
python -m pip install -e packages/asva
python -m pip install nbformat==5.10.4
```

These lines do not install JAX. The tests that need JAX are skipped, and pytest gives the reason. The last line installs `nbformat` at the version that `requirements.txt` pins, with which the test of the lessons reads their notebooks. Then run the commands of the workflow from the root of the repository:

```bash
python -m pytest packages/bellman/tests -n logical -rfEsxX              # the default set
python -m pytest packages/bellman/tests -n logical --complete -rfEsxX   # the complete set
PYTHONPATH=packages/bellman/tests python -m pytest applications tutorials/tests \
  -p two_sets -n logical -rfEsxX                                        # the applications and the lessons
python -m pytest tests/test_documentation_structure.py tests/test_method_types_page.py \
  tests/test_package_documentation.py tests/test_documented_applications_and_lessons.py \
  tests/test_documentation_content.py tests/test_application_layout.py -n logical -rfEsxX   # the checks of the documentation
```

The default set leaves out each case marked `complete_set`: all rows but one of some tests that run over a table, such as the list of the stage files of the applications, and a few tests that run only in the complete set, such as the elaboration of whole registries. The complete set runs every case. The tests of the applications and the lessons take `--complete` too: neither folder has a `conftest.py` that adds the option, so `-p two_sets` loads the hooks of the two sets from `packages/bellman/tests/two_sets.py`. The checks of the documentation take `--complete` as well, which adds the strict build of the site among other checks. `-n logical` starts one process for each logical processor, and `-rfEsxX` lists each failure, skip and expected failure with its reason. The workflow runs the complete set on a pull request and on a push to `main`, and the default set in a run started by hand on any other branch. A push to a branch other than `main` starts no run.

In a run with `-n`, the cases of one stage file run in one process, and so do the other cases of one test file, except those that the file puts in a named group; a process therefore elaborates a stage file once. The identifier of a case then ends in `@` and the name of its group; a single case is selected by its identifier without that ending.

The workflow does not run the tests of `packages/asva`. `python -m pytest packages/asva/tests -n logical` runs them in the environment that `install-dev.sh` makes. The root folder `tests/` also holds tests other than the six files of the checks of the documentation, and the workflow does not run those tests either.

The workflow `.github/workflows/workbench.yml` runs the tests of Bellman Workbench, `packages/bellman-workbench`, that need no browser. It starts at a push to `main` or a pull request that changes a file that these tests read. One exception holds for now, since 23 December 2026: a change of the code of the language package alone, `packages/bellman/bellman/` or `packages/bellman/pyproject.toml`, starts no run, and a run started by hand tests the Workbench against such a change. Like `tests.yml`, it runs the complete set on a pull request and on a push to `main`. The default set of these tests also leaves out each case marked `complete_set`. To run them on your machine, install the two packages and run the commands of that workflow from the root of the repository:

```bash
python -m pip install -e "packages/bellman[dev]"
python -m pip install -e "packages/bellman-workbench[dev]"
python -m pytest packages/bellman-workbench/tests -n logical -rfEsxX              # the default set
python -m pytest packages/bellman-workbench/tests -n logical --complete -rfEsxX   # the complete set
```
