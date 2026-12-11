#!/bin/bash
# Installs the development environment of this repository into venv/: the
# packages of requirements.txt, then four packages of the repository,
# bellman, asva, bellman-workbench and meaning-map-training, in editable
# mode. Run it from the repository root, with
# python3 being Python 3.12 or later; to build the environment on another
# Python, delete venv/ first.
set -e
python3 -m venv venv
venv/bin/python -m pip install --upgrade pip
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -m pip install -e packages/bellman
venv/bin/python -m pip install -e packages/asva
# Bellman Workbench, whose page imports bellman
venv/bin/python -m pip install -e packages/bellman-workbench
# meaning-map-training, whose tests pytest.ini collects; its pyproject.toml
# pins sympy, which its comparator imports
venv/bin/python -m pip install -e packages/meaning-map-training
