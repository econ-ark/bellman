---
title: "The housing model of an owner"
audience: developer
type: index
---
# The housing model of an owner

An owner chooses its housing stock, at a proportional transaction cost when it moves, and then its consumption out of the cash on hand that remains, its income following a discrete Markov law.

The methods files under `declaration/` name no grid, no numerical technique and no setting, and the application holds no file that does: a program that solves a stage chooses its own. A grid of savings for the consumption stage, with the three settings that it reads, stands with the package's tests in `packages/bellman/tests/additions/housing-owner/`, as an optional addition.

The command `bellman-workbench applications/housing-owner` opens the model in the Workbench.

A program run on this model writes its output into `results/`, which git ignores.
