---
title: "The buffer-stock consumption stage"
audience: developer
type: index
---
# The buffer-stock consumption stage

An individual whose income is hit by a permanent shock and by a transitory shock that is zero with a small probability chooses its consumption out of its market resources and saves the rest.

The stage file `declaration/stages/buffer_stock/buffer_stock.bl` states the model. The methods file `methods.bl` beside it is an addition to the stage file, which selects the numerical methods, and `declaration/settings/buffer_stock.yml` gives the values of the settings those methods read. The file `declaration/trellis.yml` specifies one occurrence of the stage. Elaborate the stage, then bind its parameters, its methods and its settings, in that order. Then supply a continuation value and incoming minimum human wealth `h_min[>]` before constructing the savings grid. Savings have declared domain `Xa := ℝ`. The natural borrowing limit is `-h_min[>]`. The first numerical savings point is `extra_grid - h_min[>]`.

The command `bellman-workbench applications/buffer-stock` opens the model in the Workbench.

A program run on this model writes its output into `results/`, which git ignores.

The executed [borrowing-bound notebook](notebooks/borrowing-bound.ipynb) checks minimum human wealth at arrival for both permanent-shock regimes and verifies the first savings node when the borrowing limit is zero or negative. Run its automated checks with `python -m pytest applications/buffer-stock/tests`.
