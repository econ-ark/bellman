---
title: "Household saving over the life cycle"
audience: developer
type: index
---
# Household saving over the life cycle

Households save against income risk and the possibility of death. A household that dies leaves the assets it brought into the year. A survivor receives an inheritance, observes its income and chooses consumption and saving. The [paper extract](paper/paper-extract.md) gives the equations and their sources in Bardóczy, Shanker and Velásquez-Giraldo (2026), Section 2.

The [household problem in Bellman calculus notation](paper/household-bellman-calculus.md) follows a household through the four stages and derives the annual Bellman equation. It explains why consumption can respond to this year’s income and which assets determine a bequest.

## Timing and age

The [trellis](declaration/trellis.yml) joins 75 annual periods. Each [ordinary year](declaration/period.year.yml) begins with entry, followed by mortality, the productivity draw and consumption. The productivity state has 54 possible labels, one for each combination of three permanent types and 18 income shocks. Only survivors carry productivity and assets into the next year. The [last year](declaration/period.last_year.yml) includes a terminal stage after consumption.

Age travels backward alongside the value function. Every household in a cohort shares the same age index. The terminal stage receives the endpoint 75 and zero future value. Consumption subtracts one from the age it receives and the preceding stages pass the resulting age back. The first retirement year has index 39, corresponding to age 65. At index 74, age 100, survival is zero and the value on entry is the utility of the bequest.

The tables use two different row conventions. At age index `j`, [mortality](declaration/stages/mortality/mortality.bl) reads `ψ_tab[j]` and the [productivity draw](declaration/stages/draw/draw.bl) reads `Π_tab[j]`. [Consumption](declaration/stages/consumption/consumption.bl) receives `j + 1`, so row `j + 1` of `z_tab` must contain productivity at age index `j`. The table has 76 rows. Row 0 is unused, row 1 is for age 26 and row 40 is for age 65.

## Declaration

Matsya used Claude Fable 5.2 for all nine calls in job `f071228672f2440b803e48ac1de04042`. The files here are its first declaration, which retains the stage names in [Matsya’s model description](economics.md). Matsya found the same structure when it wrote the model again from the elaborated trellis. The [recipe](declaration/spec.yml) supplies local paths for the five stage files.

The declaration leaves the parameters symbolic. The terminal inputs, the condition `ψ_tab[74] = 0`, the age tables and the paths of prices, taxes and inheritances must be supplied for a numerical solution. The paper describes backward induction and gives numerical choices for a simplified example in Appendix D. The full model leaves the Bellman-SYM 1.7 methods and settings open.

From the repository root, the following code constructs the trellis and checks its connections.

```python
from pathlib import Path
from bellman.factory.recipe import load_recipe
from bellman.trellis import connection_report, elaborate_trellis

folder = Path("applications/bardoczy-shanker-velasquez-giraldo/declaration")
source = load_recipe(folder, "spec.yml")
trellis = elaborate_trellis(source)
report = connection_report(trellis)
assert len(trellis["periods"]) == 75
assert len(trellis["inter_connectors"]) == 74
assert not report.diagnostics
assert report.counts["certified"] == 300
```
