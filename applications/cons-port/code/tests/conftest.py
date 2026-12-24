"""The fixtures of the acceptance of the cons-port application: the fixed reference, read and never regenerated;
the five configurations of the reference, built from this application's trellis files and solved once per
session by the model's tool; and the two orders the notebooks present."""
from __future__ import annotations

import json

import numpy as np
import pytest
from bellman.stage import elaborate_stage, load_stage
from bellman.stage.binding_verbs import methodize

from .cons_port_files import (CONFIGURATIONS, DECLARATION, OPENED, REFERENCE, STAGES, TERMINAL, specified,
                              stage_file, tool)


@pytest.fixture(scope="session")
def manifest():
    return json.loads((REFERENCE / "port_cons_h5.manifest.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def archive():
    with np.load(REFERENCE / "port_cons_h5.npz", allow_pickle=False) as held:
        return {key: held[key] for key in held.files}


@pytest.fixture(scope="session")
def ending():
    """The consumption stage, calibrated and with its methods file stages/cons/methods.bl read into it, whose
    aggregation gives the terminal value: the stage file writes no marginal value, and the envelope line of the
    methods file states the marginal value beside the value (decision SD-33)."""
    return elaborate_stage(load_stage(str(stage_file("cons")))).bind(
        str(DECLARATION / "calibration" / "portfolio.yml")).bind(str(STAGES / "cons" / "methods.bl"))


@pytest.fixture(scope="session")
def reference_runs(ending):
    """(model, solutions) for each configuration of the reference, and the files opened while they were built and solved."""
    start = len(OPENED)
    runs = {}
    for name, (file, grid) in CONFIGURATIONS.items():
        model = specified(file)
        # two configurations take the terminal value from the model's own consumption stage, which holds settings, as
        # lesson 03 does; the other three take it from a stage without settings
        last = model["periods"][0]["stages"]["cons"] if name in ("beginning_egm", "end_returns") else ending
        runs[name] = (model, tool.solve_trellis(model, {"V[>]": tool.terminal_value(last, TERMINAL[grid])}))
    return runs, OPENED[start:]


@pytest.fixture(scope="session")
def orders():
    """The two orders the notebooks present, specified."""
    return {name: specified(f"spec.{name}.yml") for name in ("port-cons", "cons-port")}


@pytest.fixture(scope="session")
def corrected_vfi(ending):
    """Six periods on the fifth configuration's grids, with ordinary portfolio handlers."""
    model = specified("reference-port-cons-vfi")
    path = STAGES / "port" / "methods.reference.bl"
    text = path.read_text(encoding="utf-8")
    text = text.replace('"cons-port:share_search_reference"', '"cons-port:share_search"')
    text = text.replace('"cons-port:gauss_hermite_reference"', '"cons-port:gauss_hermite"')
    for period in model["periods"]:
        stages = period["stages"]
        # methodize applies to one level: the settingized level of the occurrence
        stages["port"] = methodize(stages["port"].settingized,
                                   {"text": text, "origin": str(path) + " (ordinary handlers)"})
    terminal = tool.terminal_value(ending, TERMINAL["a"])
    return model, tool.solve_trellis(model, {"V[>]": terminal}), terminal
