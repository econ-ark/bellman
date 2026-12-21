---
title: Solutions at the perches
tags:
  - perch
date: 2026-11-23
audience: user
type: user-guide
---

# Solutions at the perches

> [!summary]
> A solver can attach numerical results to a stage that holds its three bindings, a calibration, its methods and its settings, and read them at the variables or builders they describe. A variable's address at its perch, `stage.cntn["V"]`, gives access to a function, a derivative or a sample along histories, and the reading that an object fills is the object's key in `supply`. A forward builder reads the matrix for its own transition. In a trellis, a period index and a stage key select the stage occurrence holding the result.

> [!info]- Relationship with other documents
> **Builds on** — [Variables and functions](API/stage/01a-variables-and-functions.md) and [A builder](API/stage/04-builder.md), which describe the symbolic records for each result.
> **See also** — [The layering steps](API/stage/09-binding-verbs.md), which describe the binding of the parameters, the methods and the settings.
> **See also** — [The trellis factory](API/factory/trellis-factory.md), which describes stage occurrences.

## 1 Supplied functions

A stage occurrence is a stage at one position in a [trellis](07-trellis.md). `supply` attaches results only to a stage that holds its three bindings: bind the parameters, the methods and the settings, in that order, before attaching results, since a supplied solution is computed under those bindings. The listing makes the stage by a [`Stage`](API/stage/01-the-stage.md#1-making-a-stage) and takes its three [layering steps](API/stage/09-binding-verbs.md), each by one call of `stage.bind`. Each step keeps a new [level](API/stage/09-binding-verbs.md) of the stage, a new level holds no supplied object, and the results are attached to the settingized level, the latest level ([The layering steps](API/stage/09-binding-verbs.md) §1). The solver can keep its results externally or pass them to the stage.

The example supplies the continuation value `V[>]` of a consumption stage and its derivative in savings, which the line of the endogenous grid method in the methods file reads as `D_{a}V[>]`. The function takes savings `a` and returns the assumed next-period value. The variable is read at its perch, `stage.cntn["V"]`, and each object is keyed by the reading it fills: `.func` for the function and `.d["a"].func` for its derivative in `a` ([Variables and functions](API/stage/01a-variables-and-functions.md)). The example first checks the full continuation input mapping, which has one variable for this stage and takes the same keys. A check can leave conditions a caller must still establish ([Supplied continuation variables](API/stage/01-the-stage.md#51-supplied-continuation-variables)).

```python
from bellman.stage import Stage, load_stage

folder = "applications/portfolio-choice/declaration/"
stage = Stage(load_stage(folder + "stages/cons/cons.bl"))
stage.bind(folder + "calibration/portfolio.yml")
stage.bind(folder + "stages/cons/methods.bl")
stage.bind(folder + "settings/cons.yml")

def continuation_value(a):
    return -1 / (1 + a)

def continuation_derivative(a):
    return 1 / (1 + a)**2

value = stage.cntn["V"]
conditions = stage.check_inputs({value.func: continuation_value})
stage.supply(
    {value.func: continuation_value, value.d["a"].func: continuation_derivative},
    record={"run": "continuation example"},
)
print(value.func(1.0))
print(value.d["a"].func(1.0))
```

```text
-0.5
0.25
```

`supply` attaches the objects already computed by the caller to the settingized level of `stage`, and returns `stage`. Read the equation and its requirements independently of the attached function. Call a constant's function with no arguments to retrieve the whole supplied value, including a scalar, table or callable. [Variables and functions](API/stage/01a-variables-and-functions.md)

## 2 Population samples

A sample gives a variable's value on specified histories. Supply the corresponding history identifiers, times and weights, keyed by the population variable of the address, `value.var`. Use one time for a snapshot or give the times along the second axis of the observations. Samples with the same path and branch use the same times, ordered histories and weights. A sample of a value at a perch and its function at state coordinates are supplied separately. A sample of a shock is supplied in the same way, keyed by the population variable of the shock at the forward builder that draws it, `stage.builder["arvl_to_dcsn"].shocks["ψ"].var` ([A builder](API/stage/04-builder.md) §1). Continue the same run with its original record and a nonempty `run` identifier.

```python
from bellman.stage import PopulationSample

sample = PopulationSample(
    values=[-0.5, -0.25],
    histories=("first", "second"),
    time=0,
    weights=[0.5, 0.5],
)
stage.supply({value.var: sample}, record={"run": "continuation example"})
print(value.val.num.values)
```

```text
[-0.5, -0.25]
```

The displayed values are read from the stage: `value.val.num` answers the supplied sample. The population variable `value.var` is defined before supply, and takes no call. The table in §6 gives the earlier read for observations attached to an occurrence.

## 3 Transition matrices

A transition matrix discretizes the law of motion of one forward builder at a specified policy and measure. The builder takes one source measure. For a builder with labelled destinations, give `target_fields` and `target_grid` as mappings in the builder's output order. The matrix's destination axis concatenates the grids in that order. With one row per source grid point and one column per destination grid point, multiply the row of source masses by the matrix on the right. The source and destination grids may have different sizes. Use `orientation="columns"` for a column of source masses multiplied by the matrix on the left. The key of the matrix in `supply` is the whole forward builder, `stage.builder["dcsn_to_cntn"]`, and the builder's `.tmat` attribute reads the supplied record. [A builder](API/stage/04-builder.md)

If the individual consumes half its resources, the declared law `a = m_d - c` sends source resources 2 and 4 to savings 1 and 2. On the target grid 0, 1 and 2, a unit of mass from either source point reaches the corresponding savings point. The policy and the law stay with the solver; the record holds the matrix, its grids and their variables, and the stated allocation, orientation and measure.

```python
from bellman.stage import TransitionMatrix

transition = TransitionMatrix(
    matrix=((0, 1, 0), (0, 0, 1)),
    source_grid=[2, 4],
    target_grid=[0, 1, 2],
    source_fields=("m_d",),
    target_fields=("a",),
    allocation="all mass at the matching grid point",
    orientation="rows",
    measure="probability",
)
stage.supply(
    {stage.builder["dcsn_to_cntn"]: transition},
    record={"run": "continuation example"},
)
print(stage.builder["dcsn_to_cntn"].tmat.matrix)
```

```text
((0, 1, 0), (0, 0, 1))
```

Supply checks that the orientation is `rows` or `columns`, that the variables of each grid are the coordinates of the builder's measure wire, and that the shape of the matrix matches the two grids in that orientation. It does not check the values of the entries. A solver checking the matrix against the model compares where unit mass from each source point goes under the law and the policy.

## 4 Trellis occurrences

A trellis counts periods backward from the last period at index zero. Read the stage with `model["periods"][h]["stages"][key]`, a [`Stage`](API/stage/01-the-stage.md#1-making-a-stage), and read its variables at their perches in the same way as at a standalone stage. `assemble_trellis` returns occurrences that hold their three bindings. Supply to a trellis with `supply_trellis`, whose keys are `(period, stage key, reading)`, the reading as `supply` takes it, and read the attached results in the returned trellis. [The trellis factory](API/factory/trellis-factory.md)

```python
from bellman.trellis import assemble_trellis, supply_trellis

model = assemble_trellis("applications/cons-port/declaration", "spec.cons-port.yml")
cons = model["periods"][0]["stages"]["cons"]
with_results = supply_trellis(
    model,
    {(0, "cons", cons.cntn["V"].func): continuation_value},
    record={"run": "period zero example"},
)
occurrence = with_results["periods"][0]["stages"]["cons"]
print(occurrence.cntn["V"].func(1.0))
```

```text
-0.5
```

The trellis operation `discard_trellis(with_results, (0, "cons", cons.cntn["V"].func))` returns a trellis with that occurrence’s numerical continuation function discarded. The previous trellis still holds its function, and `model`, the trellis given to `supply_trellis`, holds none.

## 5 Bindings and copies

A stage holding results has taken its three steps, so that other values are bound on a new `Stage`, which holds no supplied object, and the stage holding the results is unchanged. A copy made by `copy.copy` or `copy.deepcopy`, and a stage saved by `pickle`, keep the declaration and the bindings and drop the supplied results, for a `Stage` as for one of its levels: a numerical read on either is refused until the results are supplied again. The stage's encoding records the specification and no supplied object. The package holds the supplied objects by reference. Keep the objects and their numerical behavior fixed while attached. `stage.result_record` gives the effective bindings and supplied run metadata. It also identifies unattached continuation inputs and conditions left open by numerical type checks.

Read `stage.cntn.list()` to list the variables of the continuation perch, the attachment status of each function and the shocks drawn before the perch ([Variables and functions](API/stage/01a-variables-and-functions.md) §1). On a standalone stage, `stage.discard(value.func, value.d["a"].func)`, which takes the keys that `supply` takes, releases those two numerical attachments and returns the stage. The function’s mathematical signature stays available at `stage.cntn["V"].func.math`. A discarded result is not supplied again to the same stage, and a fresh occurrence holds a new one. A solver can record its name and version in the run record and supply the numerical object at its variable address.

A missing numerical read raises `ConstructionError` under the [supplied-result](reference/refusals.md#supplied-result) rule. The argument `record` of `supply` is optional. It is a mapping that describes the run that computed the objects, with the name of the run under the key `"run"`. A later supply to the same stage passes the record of the first supply. After a first supply that gives no record, the stage admits no later supply, so the objects of such a run are supplied in one call. A submission that tries to replace an existing object or fails validation leaves the existing results in place.

```python
from copy import copy

from bellman.refusals import ConstructionError

other = Stage(load_stage(folder + "stages/cons/cons.bl"))
other.bind({"ρ": 2.0})
other.bind(folder + "stages/cons/methods.bl")
other.bind(folder + "settings/cons.yml")
print(float(other.par["ρ"].value))
print(float(stage.par["ρ"].value))
print(stage.cntn["V"].func(1.0))
try:
    copy(stage).cntn["V"].func(1.0)
except ConstructionError as refusal:
    print(refusal)
```

```text
2.0
6.0
-0.5
applications/portfolio-choice/declaration/stages/cons/cons.bl: address 'stage.cntn["V"].func': No numerical object was supplied at this item. The object is supplied by stage.supply, with stage.cntn["V"].func as the key. (rule supplied-result)
```

The stage `other` holds the new calibration and no supplied object, and the stage `stage` keeps its calibration and its results. The copy holds the bindings of `stage` and none of its results, so its read is refused.

### 5.1 Second simulation of one policy

The three layering steps come before any result, for the solution and for the simulation together. One methods file types the method of a forward builder beside the methods of the backward builders, and no layer is bound on a stage that holds its three layers. A second simulation of one policy therefore takes a second stage, by one of two routes. Under the same forward method and settings, a copy of the stage holds the bindings and no result, and takes the policy and the new sample. Under other forward settings, a new `Stage` of the same stage file is bound with the other settings and takes the same policy object. The listing follows both routes on the portfolio stage, whose forward builder `dcsn_to_cntn` draws `n_sim` paths by Monte Carlo.

```python
from bellman.stage.sources import load_settings

def share(k_d):
    return 0.5 + 0 * k_d

def draws(values):
    return PopulationSample(values=values, histories=("first", "second"), time=0, weights=[0.5, 0.5])

port = Stage(load_stage(folder + "stages/port/port.bl"))
port.bind(folder + "calibration/portfolio.yml")
port.bind(folder + "stages/port/methods.bl")
port.bind(folder + "settings/port.yml")
port.supply(
    {port.dcsn["ς"].func: share, port.cntn["m_next"].var: draws([1.0, 2.0])},
    record={"run": "first simulation"},
)

same = copy(port)
same.supply(
    {same.dcsn["ς"].func: share, same.cntn["m_next"].var: draws([3.0, 4.0])},
    record={"run": "second simulation"},
)

fewer = Stage(load_stage(folder + "stages/port/port.bl"))
fewer.bind(folder + "calibration/portfolio.yml")
fewer.bind(folder + "stages/port/methods.bl")
fewer.bind({**load_settings(folder + "settings/port.yml"), "n_sim": 500})
fewer.supply(
    {fewer.dcsn["ς"].func: share, fewer.cntn["m_next"].var: draws([5.0, 6.0])},
    record={"run": "simulation of 500 paths"},
)

for simulation in (port, same, fewer):
    print(simulation.settings["n_sim"])
    print(simulation.cntn["m_next"].val.num.values, simulation.dcsn["ς"].func(2.0))
```

```text
n_sim = 10000 : ℕ, read at dcsn_to_cntn by !monte_carlo
[1.0, 2.0] 0.5
n_sim = 10000 : ℕ, read at dcsn_to_cntn by !monte_carlo
[3.0, 4.0] 0.5
n_sim = 500 : ℕ, read at dcsn_to_cntn by !monte_carlo
[5.0, 6.0] 0.5
```

Each of the three stages holds its own sample, and all three read the one policy function. `supply` holds each object by reference and computes no result. It does not check that a policy was computed under the backward methods and settings of the stage that receives it, which the caller's run record states.

The rule is the same in a trellis (§4). The trellis that `calibrate_trellis`, `methodize_trellis` or `configure_trellis` returns holds no supplied result at any position, and the trellis given to the call keeps its results. Under the same forward method and settings, a second call of `supply_trellis` on the trellis that holds no result returns a second trellis, which takes the policy and the new sample. Under other forward settings, the trellis bound with those settings holds no result, and `supply_trellis` gives it the same policy object.

## 6 Existing solver dictionaries

A solver using a plain dictionary per stage occurrence can retain that representation. In the legacy trellis list, `solutions[h][key]` identifies a stage occurrence, and each occurrence dictionary uses `arvl`, `dcsn` and `cntn` for the arrival, decision and continuation perches. Keep the grid or history metadata with the arrays.

To attach a grid-based value as a function, supply an interpolant that accepts the declared coordinates. To attach values along histories, supply the value array and its history metadata as a population sample. A whole constant can use the scalar, table or function already kept by the solver. The lesson `tutorials/topics/kernels.ipynb` in the repository shows how a solver can compute the arrays using compiled kernels. [The kernels of a builder](API/stage/04-builder.md#5-the-kernels-of-a-builder)

The table translates calls from earlier interfaces. In it, `value` is the address `stage.cntn["V"]` of the continuation value, and a supplied panel contains observations of a population variable.

| Earlier call | Access in this version |
|---|---|
| `stage["V[>]"]`, a read at the stage | The same call, which answers the address that `stage.cntn["V"]` answers; a key at the perch may carry the mark of its perch, `stage.cntn["V[>]"]`. |
| `addresses(model)[h][key]["V[>]"]` | `model["periods"][h]["stages"][key].cntn["V"]` |
| `QuantityHandle` of `bellman.stage.quantities`, the class of an address | `ObjectHandle` of `bellman.stage.objects` |
| `value.func.num(a)` | `value.func(a)` after supply. |
| `value.d["a"].num(a)` and `value.d["a"](a)` | `value.d["a"].func(a)` after supply. `value.d["a"]` is itself an address. |
| `value.vals` for a sample | `value.val.num` reads an attached panel. `value.var` denotes the population variable. |
| `value.d` | `value.d["a"]` for a derivative in savings. |
| `value.tmat` | `stage.builder["dcsn_to_cntn"].tmat` for the decision-to-continuation matrix. |
| `stage["L[>]"].func.num`, the borrowing bound `L[>]` of buffer stock | `stage.cntn["h_min"].func()`, minimum human wealth `h_min[>]`. The borrowing bound is −`h_min[>]`. |
| `value.denote()` | `value.math`, the read to use; `denote()` still answers the same record. On the bare address `value.math` prints the declaration, `V≻ : ℝ @ !vlu @ !cntn` in buffer stock; `value.func.math` prints the function. |
| `stage.definitions.denote(identity)` | `stage.definitions[identity].math`, the read to use; the earlier call still answers the same card. |
| `stage["u"]` for authored utility | `stage.definitions["cons:function:𝑢"]` on the consumption stage. |
| `stage.supply(inputs, derivatives={("V[>]", "a"): dv}, samples={"V[>]": sample}, matrices={("dcsn", "cntn"): matrix})` | `stage.supply({value.func: v, value.d["a"].func: dv, value.var: sample, stage.builder["dcsn_to_cntn"]: matrix}, record=…)`: one mapping keyed by readings. `discard` takes the same keys, and `check_inputs` takes the function reading of each continuation input. |
| `stage.check_inputs({"V[>]": v})` | `stage.check_inputs({value.func: v})` |
| `supplied(...)` for a separate result container | `stage.supply(...)` on a standalone stage that holds its three bindings, or `supply_trellis(model, ...)` on a trellis. |
| `TransitionMatrix(..., policy=policy, law=law)` | `TransitionMatrix(...)` without the fields `policy` and `law`. |
| The methods `calibrate`, `methodize` and `configure` of a stage | `stage.bind(source)`, one call for each of the three layering steps, in the order parameters, methods, settings; `bind` reads the layer from the form of its source. On a `Stage` it keeps the next level beside the levels before it, changes no level and returns the `Stage`. On an `ElaboratedStage`, `level = level.bind(source)` returns a new stage ([The layering steps](API/stage/09-binding-verbs.md) §1). The earlier methods still run, each with a `FutureWarning` (§1.5 of that page). |
| The levels `calibrated` and `configured` of a `Stage` | `stage.parameterized` and `stage.settingized`. |
| `stage.declared`, the stage file's builders | On a `Stage`, `stage.declared` is the declared level, the stage as declared ([Methodization](04-methodization.md) §5). An `ElaboratedStage` has no such attribute: keep the stage that holds no methods, or construct it again from the stage file, `elaborate_stage(load_stage(path))`. |
