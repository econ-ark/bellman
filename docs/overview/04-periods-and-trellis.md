---
title: Periods and trellis
tags:
  - bellman-sym
  - user-facing
  - period
  - trellis
  - connector
status: Draft
related:
  - "[[06-period]]"
  - "[[07-trellis]]"
  - "[[08-periods-and-trellis]]"
date: 2026-09-19
audience: user
type: overview
---

# Periods and trellis

> [!summary]
> A period connects stage outputs to stage inputs; a trellis is a diagram of periods joined by connections. We introduce the consumption, discounting and portfolio stages, then inspect a runnable reference variant with a portfolio stage and a discount stage in each of six periods.

A model with more than one decision is several stage files joined by connectors. The portfolio–consumption model of the repository's application `applications/cons-port` joins three stage files, in either order of the two choices.

| Stage file | Contents |
|---|---|
| `cons.bl` | Chooses consumption from resources `m` and leaves assets `a`. |
| `disc.bl` | Discounts value and passes assets through. |
| `port.bl` | Chooses the risky share `ς` on capital `k` before the risky return `Ψ` and income `θ` are drawn, and produces resources `w` at continuation. |

Names in a stage file are local to that stage. Consumption's continuation assets `a` and discounting's arrival assets `a` are distinct declarations. The package can match them by name when they are the unique compatible, globally consistent pair. An authored **connector** selects an output and an input whether their names agree or differ: the entry `{disc.a: k}` of the trellis file `trellis.cons-port.yml` pairs discounting's continuation assets with the portfolio stage's arrival capital. The stage-key prefix identifies the source when several stages have an outgoing `a`; both declarations keep their local names. [Periods](../Bellman-Sym/06-period.md#2-connectors) gives the complete rule.

Between periods, `inter_connectors[h]` joins the outputs of period `h+1` to the inputs of period `h`, where `h` counts backwards from the terminal period, `h = 0`.

The position `h` is an address in that diagram. It is not an input to a stage and supplies no age or parameter value. A model that needs age declares age as a variable and computes it from supplied terminal data. Repeating the same declarations and calibration sources follows [modularity](../bellman-calculus/APPX-H-MODULARITY.md); positional recipe bindings remain available without imposing that condition.

The checked reference variant below contains a portfolio stage and a discount stage in each of six periods. It shows one connection within the terminal period and one from the period before it. Its trellis file carries each stage's source and bindings, so `load_trellis` reads the model as written and `specify_trellis` elaborates, calibrates, methodizes and configures every occurrence. `connection_report` reads the selected connections; `periods=[0]` keeps pairs touching the terminal period. Run this listing from the repository root:

```python
from bellman.trellis import connection_report, load_trellis, specify_trellis

source = load_trellis("applications/cons-port/declaration/trellis.reference-port-only.yml")
model = specify_trellis(source)
report = connection_report(model, periods=[0])

print(len(model["periods"]), len(report.pairs), len(report.routes), len(report.diagnostics))
for pair in report.pairs:
    print(f"{pair.writing} -> {pair.reading} ({pair.origin}, {pair.compatibility})")
```

```text
6 2 2 0
periods[0].port.w -> periods[0].disc.a (authored, compatible)
periods[1].disc.a -> periods[0].port.k (authored, compatible)
```

The first pair joins the portfolio stage to discounting inside the terminal period. The second joins the preceding period's discount stage to the terminal period's portfolio stage. The stage keys and period indices identify both declarations; the pair changes neither stage's local name. The report also checks complete routes of the states and of the variables sent backward, including the forward joint law, as [Periods](../Bellman-Sym/06-period.md#2-connectors) explains. The four numbers and the two pair lines above are what the package prints for the listing, and the documentation's check of its listings reports any difference.

A trellis is also built one period at a time. `bellman.trellis.accrete(trellis, period, inter_connector=None, *, file=None)` appends a period, the one earlier in time, to a trellis that starts as `{"periods": [], "inter_connectors": []}`, the terminal period first. A hand-written trellis can use `accrete` once for the terminal period and again for each earlier period, passing that pair's inter-period connector with the later call; `file`, the trellis file, is named in a refusal when one is given. [Periods](../Bellman-Sym/06-period.md) and [Trellises](../Bellman-Sym/07-trellis.md) explain the unjoined inputs and outputs of a period and the terminal data the user supplies for every required backward input when realizing the model.
