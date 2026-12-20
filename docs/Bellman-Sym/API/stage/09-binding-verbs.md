---
title: The layering steps
tags:
  - docs/api
  - calibration
  - methodization
date: 2026-09-28
audience: user
type: api
topic: [stage-object]
---

# The layering steps

> [!summary]
> A stage takes three **layers** after its stage file is read: the values of its parameters, its numerical methods, and the settings that those methods read. One call, `stage.bind(source)`, binds a layer: it reads from the source which layer the source holds, and binds the first layer that the stage does not yet hold. The three **layering steps**, parameterization, methodization and settingization, are taken once each and in that order. `MakeStage(record)` keeps one stage under one name through its four levels, declared, parameterized, methodized and settingized, each an `ElaboratedStage`; other values, methods or settings are bound on a new `MakeStage`. Every listing is printed by the package from `applications/portfolio-choice/declaration/stages/cons/cons.bl`, with the parameter values of `applications/portfolio-choice/declaration/calibration/portfolio.yml`, the methods of `applications/portfolio-choice/declaration/stages/cons/methods.bl`, the addition beside the stage file, and the settings of `applications/portfolio-choice/declaration/settings/cons.yml`; the listing of §2 binds the calibration `{"ρ": 2.0}` on a second `MakeStage`.

> [!info]- Relationship with other documents
> **Builds on** — [The stage](01-the-stage.md): the symbolic stage that the steps bind.
> **Used by** — [Parameters and settings](06-par-and-settings.md) and [Methods and tasks](07-methods.md): the tables that read the bindings.
> **See also** — [The trellis factory](../factory/trellis-factory.md): the three functions that bind every stage of a trellis; [Solutions at the perches](../../11-solutions-at-the-perches.md): numerical supply and copying.

A **source** is the argument of `bind`, and `bind` reads one layer from it. The parameters and the settings are each given as the path of a YAML file or as a mapping of the same content, and the methods as the path of a `.bl` addition or as a list of additions. **Parameterization** binds a value to every declared parameter. **Methodization** reads the additions with the stage file and gives the methodized stage, which holds the methods their entries type at their tasks. **Settingization** binds the settings those methods read. The order is parameters, methods, settings: the parameter values complete the economic problem before the numerical choices are made, and the settings are read against the methods that name them. `MakeStage` holds the stage through that order: it takes the record that `load_stage` returns and keeps the stage of the stage file alone as its declared **level**.

```python
from bellman.stage import MakeStage, load_stage

stage = MakeStage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
```

## 1 The three steps in order

A **layering step** is one call of `bind`. On a `MakeStage`, the call binds its source to the level made last, keeps the stage that results as the next level, and returns the object, so that one name holds the stage throughout. The short form of the object names the level made last. Each level is read by its name, `stage.declared`, `stage.parameterized`, `stage.methodized` and `stage.settingized`, and every other read, such as `stage.par`, `stage.builder` or `stage.cntn["V"]`, goes to the level made last.

```python
print(repr(stage))
stage.bind("applications/portfolio-choice/declaration/calibration/portfolio.yml")
print(repr(stage))
stage.bind("applications/portfolio-choice/declaration/stages/cons/methods.bl")
print(repr(stage))
stage.bind("applications/portfolio-choice/declaration/settings/cons.yml")
print(repr(stage))
print(repr(stage.declared), repr(stage.parameterized), repr(stage.methodized), repr(stage.settingized))
print(stage.par["ρ"], "|", stage.declared.par["ρ"])
```

```text
MakeStage('cons', declared)
MakeStage('cons', parameterized)
MakeStage('cons', methodized)
MakeStage('cons', settingized)
ElaboratedStage('cons', symbolic) ElaboratedStage('cons', calibrated) ElaboratedStage('cons', methodized) ElaboratedStage('cons', specified)
ρ = 6.0 : [1, inf) | ρ : [1, inf), unbound
```

No step changes a level: the declared level is still symbolic after the three steps, and each later level is a further stage, which the package prints as `calibrated`, `methodized` and `specified`. A step that is refused adds no level. The parameterized level keeps the graphs of the declared level, and the settingized level those of the methodized level. The methodized level is the stage of the union of the stage file and its addition, elaborated anew: its initial diagrams, its builders graphs and its definitions table are those of that union, in which the lines of a solution method are the lines of their block and each line of the stage file that they replace stays in the block as a line marked `!doc` ([Methods and tasks](07-methods.md) §3). The names those lines write, such as the candidate consumption `c[>]`, are auxiliary variables at the continuation perch of the methodized stage, since no block header lists them and no declaration introduces them ([Kinds and sorts](../../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §5); each is read there as every variable is, `stage.cntn["c"]`, and the declared level, `stage.declared`, has no such variable:

```python
print(stage.parameterized.initial.backward.graph == stage.declared.initial.backward.graph)
print(stage.methodized.initial.backward.graph == stage.parameterized.initial.backward.graph)
print(stage.settingized.initial.backward.graph == stage.methodized.initial.backward.graph)
print(stage.cntn["c"].math)
```

```text
True
False
True
c≻ : !aux @ !cntn
```

### 1.1 Layer of a source

`bind` reads the layer of a source from the form of the source. Each row of the table gives one form and the layers that a source of that form shows.

| Form of the source | Layers shown |
|---|---|
| the path of a `.bl` file, an addition that a record holds (a mapping with the keys `text` and `origin`), or a list of these, the empty list included | the methods |
| a mapping or a YAML file with a section `calibration:` or `parameters:` | the parameters |
| a mapping or a YAML file with a section `settings:` | the settings |
| a mapping or a YAML file with both sections, or with flat values beside `settings:` | the parameters and the settings |
| a flat mapping, such as `{"ρ": 2.0}` or `{}` | the parameters and the settings |

A flat mapping names no layer, and a source with both sections holds two. The order of the steps decides what `bind` reads from either: the parameters while the stage does not hold them, and the settings once the stage holds its parameters and its methods. One file with both sections therefore serves both steps. At the settings step a flat mapping that holds the name of a parameter of the stage is refused, since the order alone reads its layer: the settings are then written under a section `settings:`, and other parameter values are bound on a new `MakeStage`.

### 1.2 Order of the steps

The three steps are taken in the order parameterization, methodization, settingization, each once, and none is left out: a stage that declares no parameter takes `stage.bind({})`, and a stage with no methods file takes `stage.bind([])`. A source of a later layer is refused until the steps before it are taken. A source of a layer that the stage holds is refused, since a level made is not changed; other values, other methods or other settings are bound on a new `MakeStage`. Each refusal says what to write:

```python
unbound = MakeStage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
try:
    unbound.bind("applications/portfolio-choice/declaration/settings/cons.yml")
except ValueError as refusal:
    print(refusal)
try:
    stage.bind({"ρ": 2.0})
except ValueError as refusal:
    print(refusal)
```

```text
stage 'cons': the parameters are bound before the settings; write stage.bind(parameters) first
stage 'cons' holds its parameters, its methods and its settings, and each layer is bound once; write MakeStage(record) to bind another source
```

A level not yet made is no attribute of the object, and the refusal of its read names the step that makes it. A supplied result is attached through the same name, `stage.supply(...)`, which returns the object; the result belongs to the settingized level, since `supply` requires the three layers ([Solutions at the perches](../../11-solutions-at-the-perches.md)).

### 1.3 Sources of a record

A record may hold the three sources itself, the calibration and the settings as mappings and the methods as the texts of its additions, and `MakeStage(record)` then takes the steps of those sources at once: every step up to the last one whose source is not empty, so that a record whose sources are empty, such as the one `load_stage(path)` returns, gives the declared level alone. An addition is read into the record by `load_stage`, given its path beside the stage file's:

```python
from bellman.stage.sources import load_calibration, load_settings

record = load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl",
                    ["applications/portfolio-choice/declaration/stages/cons/methods.bl"])
record["calibration"] = load_calibration("applications/portfolio-choice/declaration/calibration/portfolio.yml")
record["settings"] = load_settings("applications/portfolio-choice/declaration/settings/cons.yml")
in_one_call = MakeStage(record)
print(repr(in_one_call), in_one_call.bindings == stage.bindings)
```

```text
MakeStage('cons', settingized) True
```

`elaborate_stage(record)` returns the stage of a record in one call, with every source of the record bound, and the trellis factory builds its stages by it ([The stage](01-the-stage.md) §1).

### 1.4 Steps on a level

Each level is an `ElaboratedStage` ([The stage](01-the-stage.md)), and that class has the same call: `level.bind(source)` returns a new stage that holds one layer more, and leaves the stage it is called on unchanged. `MakeStage` calls it for its steps. A new stage holds no supplied result, and the stage holding supplied results keeps them. The call follows the same order, and binds the first layer that its stage does not hold: a stage that `elaborate_stage` makes from a record with a methods file and no other source holds its methods, and takes its parameters and then its settings. No layer is bound after the settings. A stage that `elaborate_stage` makes from a record with settings and no calibration, or with settings and no methods file, therefore takes no step; the refusal names `MakeStage(record)`, which binds the sources of a record in order, and the sheet of that stage prints the same call beside a layer it lacks. The listing binds a calibration to the declared level, which stays symbolic:

```python
level = stage.declared.bind({"ρ": 2.0})
print(repr(level), repr(stage.declared))
```

```text
ElaboratedStage('cons', calibrated) ElaboratedStage('cons', symbolic)
```

### 1.5 Former names

Each step once had a method of its own: `calibrate` for the parameters, `methodize` for the methods and `configure` for the settings. Two levels of a `MakeStage` had other names, `calibrated` for `parameterized` and `configured` for `settingized`. Code written with those names still runs: each former method takes its step, each former level name answers its level, and every use gives a `FutureWarning` that says what to write. On a level, a former method binds its layer in any order, as it always did, where `bind` keeps the order of the steps. On a `MakeStage`, a former method takes its step where that step comes next, and is refused elsewhere as `bind` refuses a source of its layer. New code writes `bind`. A later release removes the former names.

Four solution methods have former names as well: `!vfi` for `!valuemax`, `!max` and `!discrete_choice` for `!argmax`, and `!time_iteration` for `!euler_root`. A methods file that writes one still binds: the entry reads the row of the revised name and stays as written, and its binding gives a `FutureWarning` that names the revised name, the position of the entry and the entry to write. A read of the stage warns of nothing. [Method types](../../reference/methods.md) holds each method's entry.

## 2 Parameterization

Parameterization requires a value for every declared parameter, in the set the file declares it on; a name the stage does not declare is not bound, except the name of a [derived parameter](../../../wiki/parameters.md), `h := 1/(1 - Γ/R)`, whose value is refused, since parameterization computes it from the definition at the bound values before it decides the conditions below. Parameterization judges the values in three parts. First it judges each declared value against its declared set, reading each parameter that the set names at its value, and refuses a value outside its set. Second it computes the value of each derived parameter from its definition at the declared values, and refuses a definition that has no value there, such as one that divides by zero. Third, at the declared and the derived values together, it judges the value of each derived parameter against the set its definition declares, as `q : (0,1) := (β*R)^(1/ρ)/R` declares `(0,1)`, and every membership the first part left undecided, such as that of a parameter declared on `(0, h)`. A derived value outside its set is refused with a sentence that names the derived parameter, its definition, the set and the values of the parameters read. A bound of a declared set whose arithmetic has no value at the calibration, such as `1/(R - 2)` at `R = 2`, refuses the calibration. Where the three parts do not decide a membership, as for a parameter declared on a set whose bound holds an expectation over a shock `y`, `(0, E_{y}(y))`, the package binds the value given, and `stage.obligations()` lists the membership as the condition `calibration-domain-membership`, which stays required. The value must still lie in the set. The package does not yet check this ([Appendix C](../../appendices/14-appendix-c-syntax-to-semantics.md) §5.3). A refused calibration raises `ValueError`. A refusal that names a rule, such as that of a value given for a derived parameter under `derived-parameter`, raises `ConstructionError`, which is a `ValueError`, so `except ValueError` catches every refusal of the step.

A parameter declared on the functions from a finite integer or label set, `δ : L_J → ℝ`, takes a sequence with one entry per member in the members' order, nested for a product of index sets, or a mapping keyed by those integers or labels. The entries may be real-valued; the integer keys identify the entries and are not their values. The version holds the sequence, and a wrong count, a key the set does not hold or an entry outside the entries' set is refused naming the declaration and the key.

Parameterization then decides every condition of the stage that involves parameters and numbers alone: a condition that holds becomes established, with the values as its evidence, and a condition that fails refuses the calibration. So the calibration `{"ρ": 1.0}` is refused, since the utility `c^(1-ρ)/(1-ρ)` divides by `1 - ρ`, while at `ρ = 2.0` that condition is established, as the listing below shows; a condition that involves a [variable](01a-variables-and-functions.md), a function the file does not declare or an expression that parameterization cannot evaluate stays as the construction left it, and is never turned into a claim of proof. A source may be a mapping as well as a file. The listing binds that value on a second `MakeStage`, made from the record of §1.3 with its calibration replaced:

```python
at_rho_2 = MakeStage({**record, "calibration": {"ρ": 2.0}})
print(repr(at_rho_2), at_rho_2.par["ρ"])
print(at_rho_2.obligations())
```

```text
MakeStage('cons', settingized) ρ = 2.0 : [1, inf)
arithmetic-definedness               ¬(1 − ρ = 0)   [established]
finite-real-arithmetic               ¬(𝑢(cp) ∈ [∞, ∞] ∧ V≻ ∈ [−∞, −∞])
aggregation-admissibility            V∼(m_d) ∈ [−∞, ∞)
marginal-reading                     the right side of each derivative line equals the derivative, in the named coordinate, of the value the builder writes, under the envelope conditions: concavity of the continuation value, interiority of the maximizer or the multiplier's term at a binding constraint, differentiability of the reward in the control, a measurable selection of the policy, and differentiability of the value at the point read; listed and not checked
aggregation-admissibility            V≺(m) ∈ ℝ
aggregation-admissibility            m_d≻(a) ∈ Xm
range-compatibility                  m_d − c∼(m_d) ∈ Xa   [established]
range-compatibility                  V≺(m, l) ∈ ℝ
function-argument-domain-inclusion   The argument for x of cons:function:𝑑𝑢𝑖𝑛𝑣 at policy.InvEuler, from ℝ, must belong to ℝ₊₊.
euler-eligibility                    the method's equations give the maximizer of the declared line where the declared objective is concave and continuously differentiable in the control inside the set from which the control is chosen; at a bound of that set the method's equation holds only with its complementarity condition; in a consumption and saving stage this is so where the continuation value 𝑉≻ is concave and continuously differentiable above the savings bound, with a positive right derivative at the bound, finite or infinite; where that derivative is infinite, consumption tends to zero at the bound, a point outside a strictly positive consumption domain; where it is finite, the constraint binds below some level of resources, and the method's equation holds there only with its complementarity condition
evaluation-domain                    The representation is evaluated inside the interval its nodes span, or outside it through an identified extension; the node interval does not replace the domain of the represented function.
continuation-input                   The representing function for V[>] must be measurable on its declared domain, depend only on (a) in that order, and take values in [-inf, inf).
```

## 3 Methodization and settingization

Methodization holds each entry of an addition at the task its path names: a method must admit the kind of task it is typed at, and an unknown method word, a path that names no task and a method at a task it does not admit are each refused. Settingization requires a value for every setting the methods files declare and for every name a bound method writes, and judges each value against its declared set, reading each parameter that the set names at its calibrated value, and each derived parameter at the value its definition takes at the calibration. A value outside its declared set is refused under `setting-outside-set`, and a declared setting with no value under `setting-unvalued`. Settingization then judges the values where the methods read them, so that a value inside its declared set can still be refused. A keyword's value outside the domain the method's row names is refused under `method-option-value`, as `tol_v : ℝ` valued at `-1.0` is for `!valuemax(tol=tol_v)`. A grid whose bounds are out of order or outside the coordinate's declared set, whose count is below two or whose node set is not strictly increasing is refused under `grid-bounds`. A requirement written after `require=` that the grid built at the bound values does not meet is refused under `grid-requirement`. A grid beside an authored table is refused under `representation-source` where its points and the table's knots are both known exactly at the settings step and differ ([Settings](../../../wiki/settings.md) §2; [Refusals](../../reference/refusals.md)).

Where the methods step took the empty list, no methods file declares a setting: settingization then judges no value, and binds the values of its source as names that no declaration holds, which `stage.settings` lists with no set. Where a record merges the settings of several files into one mapping, the keyword `files=` of `bind` names those files, so that a refusal cites the file and the line of a setting; the keyword is given at the settings step alone.

No step changes a level, and the lines of a solution method are lines of the methodized level (§1); nothing in the package executes a method: a method records how a piece is to be computed, and the routine that computes it is supplied outside the package. [Methods and tasks](07-methods.md) reads the bound methods, and [Parameters and settings](06-par-and-settings.md) the bound values.
