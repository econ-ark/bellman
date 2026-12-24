---
title: "The portfolio-consumption application"
tags:
  - application
date: 2026-10-28
audience: developer
type: index
---

# The portfolio-consumption application

A household consumes out of its resources and divides its savings between a safe asset and a risky one, choosing the share before the risky return and next year's income are drawn. This folder is the model: its consumption and portfolio [[stage|stages]] are written with the maximization alone, each stage file stating the utility, the laws of motion, the feasible set and the argmax, and no marginal value. The numerical method is chosen in the [[methodization|methods files]], each a `.bl` file beside its stage file and an addition to it, written in the language of the stage files: `declaration/stages/cons/methods.bl` computes the consumption policy by the endogenous grid method (Carroll 2006), `declaration/stages/port/methods.bl` computes the risky share from its first-order condition, and each states the derivative of the value of its stage; a stage that takes other methods at other occurrences has a replacing selection beside it, `methods.<variant>.bl`.

Two recipes join the stages in the two orders of a [[period]]. The consumption-first recipe, `declaration/spec.cons-port.yml`, uses three periods as specified in `declaration/trellis.cons-port.yml`. The portfolio-first recipe, `declaration/spec.port-cons.yml`, uses six periods as specified in `declaration/trellis.port-cons.yml`.

The command `bellman-workbench applications/cons-port` opens the folder in the Workbench, on the trellis of the recipe `declaration/spec.cons-port.yml`; a click on `declaration/stages/cons/cons.bl` in the tree, or the address `http://localhost:8765/?file=declaration/stages/cons/cons.bl`, shows the consumption stage with the builders of the stage as declared, and the switch `Operative builders` at the foot of the graph shows the builders of the methodized stage, in which the lines of its methods file are the lines of their blocks. The desktop application opens the consumption stage from the link `bellman://open?folder=<absolute path>&file=declaration/stages/cons/cons.bl&line=1`, with the folder's absolute path URL-encoded in place of `<absolute path>`.

A program run on this model writes its output into `results/`, which git ignores. The application's acceptance test writes its comparison with the fixed reference into `code/tests/evidence/`, a record kept on purpose.

## The notebooks

The model's three lessons are in the [tutorials collection](../../tutorials/README.md), under Model walkthroughs:

- [`tutorials/models/cons-port/01-two-stages-two-orders.ipynb`](../../tutorials/models/cons-port/01-two-stages-two-orders.ipynb) shows how connecting the [[field|state variables]] of the consumption and portfolio stages determines their order in a [[period]]. Authored [[connector|connectors]] take precedence over inferred connections. A cycle in the authored connections is refused.
- [`tutorials/models/cons-port/02-a-life-cycle-built-backwards.ipynb`](../../tutorials/models/cons-port/02-a-life-cycle-built-backwards.ipynb): six stationary periods composed backwards from an empty [[trellis]], the ordered collection of a model's periods. The lesson constructs the trellis and checks supplied terminal data. Positions do not supply age or change calibration.
- [`tutorials/models/cons-port/03-solving-the-two-orders.ipynb`](../../tutorials/models/cons-port/03-solving-the-two-orders.ipynb): both orders solved with a method chosen for each stage, each order's value recovered from the other's, and the method of one stage changed.

The five lessons of Getting started, from [The stage as an object](../../tutorials/getting-started/01-the-stage.ipynb) to [Periods and trellises](../../tutorials/getting-started/05-periods-and-trellises.ipynb), are written on the portfolio-consumption model, and the fourth and fifth read this folder's calibration, methods, settings and recipe files.

The notebook `notebooks/declared-and-operative.ipynb`, recorded on the additions beside the stage files, shows what a method does to a stage: for the consumption and portfolio stages, the builders of the stage as declared, the stage that `elaborate_stage` returns from the stage file alone, and those of the methodized stage, which `elaborate_stage` returns from the stage file and its methods file together, and the derivative each order of the trellis requires, met and then unmet. The folder `notebooks/port-cons/` keeps the earlier reference notebook, one of the recorded sources of the fixed reference described below.

## The folders

`declaration/` holds the files the language reads: `declaration/stages/<key>/<key>.bl`, the stage files, each with its note `<key>.md` and its methods files beside it, `methods.bl` and the replacing selections `methods.<variant>.bl`; `declaration/calibration/portfolio.yml`, the parameter values, one mapping for every stage; `declaration/settings/`, the numbers the methods read, the bounds and counts of the grids among them; the two recipes and their trellis files; and the trellis files of records, which name every file of a stage occurrence themselves and are read with no recipe: `trellis.port-cons-vfi.yml`, portfolio first with consumption chosen by a grid search, and the five `trellis.reference-<name>.yml` of the fixed reference. `tests/` holds the tests of the folder's stages, recipes and the solve of both orders; `code/tests/` holds the acceptance tests of the fixed reference and the recorded comparison.

## Connections between stages

Both the consumption and discount stages call their end-of-stage savings `a`. In the consumption stage, `cons.a` is resources less consumption. The discount stage passes those savings through unchanged as `disc.a`. In the backward calculation, the discount stage multiplies continuation value and any stored marginal value by `β`.

The connector `{disc.a: k}` uses savings from the discount stage as the capital available for the portfolio choice. The qualifier `disc.` identifies which stage supplies `a`. Only the portfolio stage receives `k`. This connection is within the period when consumption comes first and between periods when the portfolio choice comes first. The connector `{w: m}` takes resources after the portfolio return and income draws as the resources available for consumption.

## The tool

[`code/cons_port_tool.py`](code/cons_port_tool.py) is the model's numerical tool. It carries the model's name because it belongs to this application and not to the package: the package constructs the stages and binds their values, methods and settings, and the tool solves the specified trellis. A methods file names, beside each method, its [[handler]], the function of the tool that carries the method out; the tool refuses a handler it does not realize, and every equation it evaluates is one the package compiles from a stage file and the methods file added to it.

Construction follows the order elaboration, parameterization, methodization, settingization ([the layering steps](../../docs/Bellman-Sym/API/stage/09-binding-verbs.md)), the order in which `assemble_trellis` binds each stage occurrence; each step returns a new stage. `solve_trellis(model, {"V[>]": terminal})` receives the complete declared input mapping, keyed by the name of each variable at the continuation perch. `terminal_value` computes utility from consuming the terminal resources and preserves its marginal value. Before constructing kernels, grids or numerical operators, `stage_operator` keys that mapping by the reading of each input's representing function, `stage.cntn["V"].func`, and calls `stage.check_inputs` with it.

The returned kernel records contain `grids`, `grid_factors` and `laws`: finite grids, bound data for grids placed by a handler, and selected probability laws. Numerical operators read these detached records and retain no stage. Unresolved callable conditions remain in each result's `input_conditions`; the supplied function's domain is not certified by numerical solution.

The consumption search compares feasible candidates with endpoint inset `min(1e-6, 1e-6 × interval width)`. The bounded inset keeps the search feasible at resources of 1e-10. Exponential spacing sets the last point to the declared upper endpoint before validating the points. The ordinary portfolio handler chooses the actual finite maximum, including values below −1e10.

## The fixed reference

[`reference/legacy/port_cons_h5.npz`](reference/legacy/port_cons_h5.npz) holds 360 arrays that the earlier implementation of the model computed once, five configurations over horizons 0 to 5, described by [its manifest](reference/legacy/port_cons_h5.manifest.json). The five trellis files `declaration/trellis.reference-<name>.yml` reproduce them to 10⁻¹² in four configurations and in structure in the fifth, the grid-search run (the tests `test_the_reference_structure_is_reproduced` and `test_the_reference_values_are_reproduced_to_1e_12` of [`code/tests/test_cons_port_acceptance.py`](code/tests/test_cons_port_acceptance.py)). The one exception is the portfolio share at a level of capital where its objective takes the same value at two adjacent shares: the grid search then chooses between them by the rounding of a sum, which differs with the library numpy uses for linear algebra (OpenBLAS under Python 3.12, Apple's Accelerate under Python 3.14 on macOS), and the second of these tests accepts a share one step of the grid from the reference's where the objective at the two shares agrees to 10⁻¹⁴ of its size. The portfolio stage of the reference trellis files reads [`declaration/stages/port/methods.reference.bl`](declaration/stages/port/methods.reference.bl), whose two handlers repeat the reference's departures from `port.bl`: its quadrature added the mean of the logarithms of the shocks twice, and its marginal value was the difference quotient of the values; the consumption stage reads `declaration/stages/cons/methods.reference.bl` or `methods.vfi_reference.bl`, the same methods on the evenly spaced grids the reference used.

The reference's recorded sources are not changed: the earlier notebook `notebooks/port-cons/solve_port_cons_ffp.ipynb`, its helper `code/ffp_utils.py`, and the stages, their methods files, the calibration and the settings in the earlier YAML form under `reference/legacy/syntax/`. The one exception is the notebook's first cell, a markdown cell, whose last two lines, a citation of an unpublished research note, were removed on 28 September 2026; no code cell and no output changed. [`code/tests/test_legacy_reference.py`](code/tests/test_legacy_reference.py) checks their digests, the notebook's as it stands since that edit. The test `test_the_reference_structure_is_reproduced` of [`code/tests/test_cons_port_acceptance.py`](code/tests/test_cons_port_acceptance.py) checks the digest of the reference file.

The fifth configuration, `beginning_vfi`, is an invalid historical value comparator. Its fixed inset generated negative consumption near zero resources. The handler `cons-port:share_search_reference` retains the historical −1e10 floor and clipping of future resources to the current capital grid. That floor is not a maximum when every candidate value lies below it. The historical handler is retained for comparison only. Ordinary portfolio values and derivatives evaluate the supplied continuation at the law's actual outcomes, using the continuation's own extension beyond its grid.

The acceptance fixture `corrected_vfi` uses `trellis.reference-port-cons-vfi.yml` and its unchanged grids, replacing the portfolio selections with `cons-port:share_search` and `cons-port:gauss_hermite`. All six periods have finite values and feasible policies. Independent maximization checks cover the narrow consumption interval and interior points. The saved arrays remain unchanged; the corrected fifth run differs by up to 2.49 × 10⁴⁹, as the comparison record reports explicitly.

The other four configurations retain their 10⁻¹² tolerance and existing share-tie rule. Their largest absolute difference is 5.68 × 10⁻¹⁴, from floating-point arithmetic. The recorded comparison also reports 1,752 tied share entries, counted across the repeated arrays, under the unchanged 10⁻¹⁴ objective criterion.
