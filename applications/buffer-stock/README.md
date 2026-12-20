---
title: "The buffer-stock models"
audience: developer
type: index
---
# The buffer-stock models

An individual whose income is hit by a permanent and a transitory shock chooses its consumption out of its market resources and saves the rest. This folder states three models of that choice, each as a stage folder under `declaration/stages/`. The file `models.yml` names their files for a program that reads them.

## The models

| Model | Stage | Parameterizations |
|---|---|---|
| the natural borrowing constraint, with the income while unemployed as a parameter | `natural` | `natural.baseline`, the baseline of *Theoretical Foundations of Buffer Stock Saving*, and `natural.positive_unemployment_income` |
| an artificial borrowing constraint above the natural limit | `artificial` | `artificial.restrained_consumer` |
| the Tractable model, for a consumer who is employed | `tractable` | `tractable.benchmark`, the benchmark of *A Tractable Model of Buffer Stock Saving* |

A stage file declares the abstract problem and nothing about its solution: the transitions, the shocks, utility, the feasible set, the value and the maximization. Each solution method has a methods file of its own beside the stage file, which names the method and declares every further equation that the method requires. The file `methods.argmax.bl` names its method and no more, since the maximization stands in the stage file. The file `methods.euler_root.bl` declares the Euler equation, marginal utility and the two derivative lines, which give the derivative of the value at decision and at arrival. The file `methods.egm.bl` declares marginal utility and its inverse, the three lines of the endogenous grid method and the same two derivative lines. It needs no Euler equation: it applies the inverse of marginal utility to the expected marginal value at each level of savings. The two files state marginal utility and the derivative lines in the same words, and a test compares them.

A calibration file `declaration/calibration/<model>.<parameterization>.yml` gives a value for every free parameter of its model. A trellis file `declaration/trellis.<model>.<parameterization>.yml` specifies one period of the model from the stage file, that calibration file and the methods file of the endogenous grid method.

In the first two models each shock is a lognormal that is truncated on both sides, and its lowest value is the point of truncation. The Tractable model's stage states the risk of unemployment with a parameter and writes the expectation out, so it declares no shock. Its names `G_hfix` and `p_unemp` stand for the text's ringed G, the growth factor of the wage with human wealth held fixed, and for ℧, the probability of becoming unemployed; the language reads neither letter as a name.

Two Rosetta stones to HARK stand in `code/`, and `models.yml` names the stone of each model. The module `hark_rosetta_buffer_stock_theory.py` serves the stages `natural` and `artificial` on HARK's class for the buffer-stock model, and `hark_rosetta_tractable.py` serves the stage `tractable` on HARK's class for the Tractable model. Each reads the stage's parameters alone and solves with HARK's own techniques and settings. HARK's class for the buffer-stock model stands on HARK's main branch and in no release, so the tests of the stones are skipped where it is missing.

Two pages state in prose what no stage file states. The page on the [population](population.md) gives the types and their shares, the replacement of those who die, the newborn, the order of events and the stationary population. The page on the [conditions](conditions.md) gives the conditions on the parameters under which a model has a limiting solution, a target and a stationary population.

## Techniques, notebooks and tests

The models' files name no numerical technique, write no grid and declare no setting, and the folder holds no file that does. How the expectation is taken, where a function is computed and how it is read between those points are the choices of the program that solves the model.

Two notebooks show the package on a fourth stage, which the package keeps with its tests in `packages/bellman/tests/fixtures/buffer-stock/`. It is a buffer-stock stage whose two shocks are lognormals without bounds. The [borrowing-bound notebook](notebooks/borrowing-bound.ipynb) checks minimum human wealth at arrival and the first node of a grid of savings, and the [notebook on the stage object](notebooks/semantic-stage-architecture.ipynb) reads each part of the stage and supplies a closed-form example, `notebooks/closed_form_example.py`.

A program run on a model writes its output into `results/`, which git ignores. Run the folder's tests with `python -m pytest applications/buffer-stock/tests`.
