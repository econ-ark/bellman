"""The fixtures of Bellman Workbench's tests, imported from
`workbench_support.py`, which defines them with the helpers and the
constants the test files read, and the hooks of the two sets, imported from
`two_sets.py` of the package's tests, `packages/bellman/tests`. The helpers
stand in `workbench_support.py` and not in this module, because the root
test run collects this folder together with `packages/bellman/tests`, which
has a `conftest.py` of its own, and the name `conftest` then resolves to one
of the two: a test file imports from `workbench_support`, whose name is
unique."""

import sys
from pathlib import Path

# The hooks of the two sets, the option --complete among them, are imported
# from two_sets.py, as the root folder tests/ imports them: the folder of the
# package's tests stands first on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "bellman" / "tests"))

from two_sets import (  # noqa: E402, F401  (the hooks, found here by pytest)
    pytest_addoption,
    pytest_collection_modifyitems,
    pytest_report_header,
)
from workbench_support import (  # noqa: E402, F401  (the fixtures, found here by pytest)
    browser,
    buffer_stock_application,
    buffer_stock_folder,
    cache_folder,
    cagetti_folder,
    chromium_executable,
    cons,
    cons_file,
    cons_text,
    consport_folder,
    demonstration_folder,
    durables_folder,
    entrepreneur_death,
    git_identity,
    handler_settings_folder,
    lifecycle_folder,
    lifecycle_with_a_refused_backward_graph,
    matsya_durables,
    matsya_stub,
    model_folder,
    no_stage_library,
    node,
    open_in_app,
    original,
    own_cache_folder,
    page,
    pension_folder,
    refused_pension,
    repository,
    retirement_folder,
    scratch_consport,
    scratch_durables,
    scratch_folder,
    scratch_lifecycle,
    scratch_pension,
    server,
    server_on,
    solara_session,
    specify_calls,
)
