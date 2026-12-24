"""The added registry files, a trellis file and a connector that the trellis
tests read, copies of model folders that those tests change, and functions
that read the pairs and routes of a trellis."""

import shutil
from pathlib import Path

from application_files import CONS_PORT, PORTFOLIO
from stage_texts import changed

from bellman.trellis import calibrate_trellis, connection_report, elaborate_trellis

# a trellis file of two periods written out, with no inter-period mapping
TWO_PERIOD_TRELLIS_TEXT = "!trellis\nperiods:\n  - stages: [worker]\n  - stages: [worker]\n"

# the six periods of the copies of the portfolio application,
# `applications/portfolio-choice`, and of the cons-port application
SIX_PERIODS = (0, 1, 2, 3, 4, 5)


# the connector of the terminal period of the durables trellis without the
# tenure stage: the continuation variables of the keeper and of the adjuster
# each join the arrival variables a_bq, h_bq and z_bq of the bequest
BEQUEST_CONNECTOR = {
    "a_nxt_kp": "a_bq",
    "h_nxt_kp": "h_bq",
    "z_nxt_kp": "z_bq",
    "a_nxt_adj": "a_bq",
    "h_nxt_adj": "h_bq",
    "z_nxt_adj": "z_bq",
}


def write_files(folder, files):
    """Write the files `files`, each by its path relative to `folder`, under
    `folder`, and return the folder."""
    for relative, text in files.items():
        path = Path(folder) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return Path(folder)


def period_record(stages, connectors=()):
    """One period of the stage occurrences `stages`, by key, with its
    authored connectors."""
    return {"stages": dict(stages), "connectors": list(connectors)}


def selection_of_periods(periods, inter_connectors=()):
    """The selection that the connection report of the elaborated trellis of
    `periods` gives."""
    return connection_report(
        elaborate_trellis({"periods": list(periods), "inter_connectors": list(inter_connectors)})
    ).selection


def printed_pairs(selection):
    """The pairs of a selection as `(writing, reading, address)`, each
    variable printed as `periods[h].key.field`."""
    return [(str(pair.writing), str(pair.reading), pair.address) for pair in selection.pairs]


def candidate_groups(selection):
    """The candidate groups of a selection as `{destination: {source: pairs}}`,
    pairs being a list of `(writing variable, reading variable, branch)`."""
    return {
        group.destination: {
            candidate.source: [(w.field, r.field, w.branch) for w, r in candidate.pairs]
            for candidate in group.candidates
        }
        for group in selection.candidates
    }


def one_route(selection, source, branch, destination):
    """The one route of a selection from `source` on `branch` into
    `destination`."""
    (route,) = [
        route
        for route in selection.routes
        if (route.source, route.branch, route.destination) == (source, branch, destination)
    ]
    return route


def rejected_pairs(selection):
    """The rejected pairs of a selection as `(writing, reading, rule)`,
    sorted."""
    return sorted((str(r.writing), str(r.reading), r.rule) for r in selection.rejected)


def connection_between(earlier, later, calibration=None):
    """The connection report of two periods, the stage texts `earlier` and
    `later`, joined by `{a: k}`, each calibrated at `calibration` if given."""

    def occurrence(text):
        return {
            "stage": {"text": text, "origin": "buffer_stock.bl"},
            "calibration": calibration or {},
            "settings": {},
            "methods": {},
        }

    syntactic = {
        "periods": [
            {"stages": {"bs": occurrence(text)}, "connectors": []} for text in (later, earlier)
        ],
        "inter_connectors": [{"a": "k"}],
    }
    trellis = elaborate_trellis(syntactic)
    if calibration is not None:
        trellis = calibrate_trellis(trellis, syntactic)
    return connection_report(trellis)


# the files that the tests add to the two-node registry of the module
# `bellman.refusal_examples`, `REGISTRY_FILES`, whose one stage is the stage
# `two_nodes` of that module: a range source, a calibration source with a
# parent beside its top key, a replacing selection of the stage `two_nodes`
# beside its addition, and a recipe that names its trellis file, its stage's
# file and two slots, one of them in a range list alone; a methods list takes
# no slot
ADDED_REGISTRY_FILES = {
    "calibration/terminal.yml": "calibration:\n  R: 1.04\n",
    "calibration/child.yml": "parent: calibration/main\ncalibration:\n  R: 1.03\n",
    "stages/two_nodes/methods.other.bl": (
        "@methods: two_nodes\n"
        'n_k : ℕ              :: ["number of candidate levels of the search"]\n'
        "cntn_to_dcsn.method : !valuemax(n_c=n_k)\n"
        'cntn_to_dcsn.handler : "test:other"\n'
    ),
    "spec.yml": (
        "trellis: trellis.yml\nstages:\n  two_nodes:\n"
        "    stage: stages/two_nodes/two_nodes.bl\n"
        "    calibration: {all: [calibration/main, $fill], "
        "'0-0': [calibration/terminal, $terminal]}\n"
        "    settings: {all: [settings/main, $fill]}\n"
        "    methods: {all: [stages/two_nodes/methods.bl]}\n"
    ),
}


def declarations_copy(folder):
    """Copy the declaration folders `PORTFOLIO` and `CONS_PORT` under `folder`,
    and return the first copy and the second's `trellis.port-cons-vfi.yml`."""
    # that trellis file writes each stage as a record, which `load_trellis`
    # reads, and every file that it names stands inside the copied declaration/
    registry = Path(folder) / "applications/portfolio-choice/declaration"
    shutil.copytree(PORTFOLIO, registry)
    declaration = Path(folder) / "applications/cons-port/declaration"
    shutil.copytree(CONS_PORT, declaration)
    return registry, declaration / "trellis.port-cons-vfi.yml"


def rewrite_once(path, old, new):
    """Write the file `path` with its one occurrence of `old` replaced by
    `new`; a file that holds `old` other than once is refused."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        rewritten = changed(text, (old, new))
    except ValueError as refusal:
        raise ValueError(f"{path}: {refusal}") from refusal
    Path(path).write_text(rewritten, encoding="utf-8")


def port_cons_vfi_trellis_file_without_connectors(folder):
    """The copied trellis file of `declarations_copy` under `folder`, with its
    connector `{w: m}` and its inter-period mapping `{disc.a: k}` emptied."""
    _, trellis = declarations_copy(folder)
    rewrite_once(trellis, "- {w: m}", "- {}")
    rewrite_once(trellis, "- {disc.a: k}", "- {}")
    return trellis
