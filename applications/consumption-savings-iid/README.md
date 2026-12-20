---
title: "The consumption–savings stage with independent income"
audience: developer
type: index
---
# The consumption–savings stage with independent income

A household chooses its consumption out of its cash on hand and saves the rest at a fixed return, its income drawn independently each period and zero with a small probability.

The stage file `declaration/stages/cons_savings_iid/cons_savings_iid.bl` states the model. The methods file `methods.bl` beside it is an addition to the stage file, which names the endogenous grid method and writes its lines and the derivative lines of the two values; it names no grid, no numerical technique and no setting, and the application holds no file that does: a program that solves the stage chooses its own. The folder holds no recipe, so `load_stage` is given the stage file and the methods file together. A file of numerical techniques for this stage, with its settings, stands with the package's tests in `packages/bellman/tests/additions/consumption-savings-iid/`, as an optional addition.

The command `bellman-workbench applications/consumption-savings-iid` opens the model in the Workbench.

A program run on this model writes its output into `results/`, which git ignores.
