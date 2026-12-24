"""The files of the cons-port application that its acceptance
reads, the five configurations of the fixed reference, and the functions that
build a stage or a trellis from those files."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from bellman.stage import elaborate_stage, load_stage
from bellman.trellis import (
    calibrate_trellis,
    configure_trellis,
    elaborate_trellis,
    load_recipe,
    load_trellis,
    methodize_trellis,
)

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "applications" / "cons-port"
# the folder of the files the language reads: the trellis files, the
# calibration, the methods and the settings
DECLARATION = APP / "declaration"
# the folder of the stage folders, each holding a stage file written with the
# maximization alone and the methods file beside it, the addition that opens
# its policy builder
STAGES = DECLARATION / "stages"
sys.path.insert(0, str(APP / "code"))

import cons_port_tool as tool  # noqa: E402

REFERENCE = APP / "reference" / "legacy"
ARCHIVE_SHA256 = "1fa1264cfe37297c59a9cf209374d5a340157393fdc675f9552ac8b668ea0ecc"
EVIDENCE = APP / "code" / "tests" / "evidence"
# the sources of the earlier implementation, none of which the comparison may
# open
LEGACY_SOURCES = tuple(str(path) for path in (APP / "code" / "capture_legacy_reference.py", APP / "code" / "ffp_utils.py",
                                              APP / "code" / "ffp_plots.py", APP / "reference" / "legacy" / "syntax",
                                              APP / "notebooks" / "port-cons"))
# each configuration of the reference: the name of its trellis file,
# declaration/trellis.<name>.yml, and the grid its terminal value stands on
CONFIGURATIONS = {"cons_only": ("reference-cons-only", "a"), "beginning_egm": ("reference-port-cons", "a"),
                  "beginning_vfi": ("reference-port-cons-vfi", "a"), "end_returns": ("reference-cons-port", "m"),
                  "port_only": ("reference-port-only", "k")}
# the grids the reference placed its terminal values on: savings and capital
# multi-exponential, resources linear
TERMINAL = {"a": tool.expmult_grid(100.0, 800), "k": tool.expmult_grid(1000.0, 800), "m": np.linspace(0.01, 2000.0, 8000)}
# the backward order of each period: the reference's, with the discount stage
# where the variables place it
BACKWARD = {"cons_only": ["disc", "cons", "noport"], "beginning_egm": ["disc", "cons", "port"],
            "beginning_vfi": ["disc", "cons", "port"], "end_returns": ["port", "disc", "cons"], "port_only": ["disc", "port"]}

# the path of every file that this process opens, so that a test can show
# that the runs of the reference open none of the earlier sources
OPENED = []
sys.addaudithook(lambda event, args: OPENED.append(os.fsdecode(args[0]))
                 if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)) else None)


def stage_file(key):
    """The stage file that the trellis files and the recipes name for the
    stage `key`, in its folder under STAGES."""
    return STAGES / key / f"{key}.bl"


def consumption_stage():
    """A consumption stage elaborated from stage_file("cons") and calibrated,
    for a test that binds methods on it."""
    return elaborate_stage(load_stage(str(stage_file("cons")))).bind(str(DECLARATION / "calibration" / "portfolio.yml"))


def specified(name):
    """The trellis of `declaration/trellis.<name>.yml`, or of the recipe
    `name` that begins with `spec.`, elaborated and given its three layers."""
    syntactic = (load_recipe(DECLARATION, name) if name.startswith("spec.")
                 else load_trellis(str(DECLARATION / f"trellis.{name}.yml")))
    return configure_trellis(methodize_trellis(calibrate_trellis(
        elaborate_trellis(syntactic), syntactic), syntactic), syntactic)
