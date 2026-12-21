---
title: Parameters and settings
tags:
  - docs/api
  - parameters
  - settings
date: 2026-09-28
audience: user
type: api
topic: [stage-object]
---

# Parameters and settings

> [!summary]
> `stage.par` answers a table of the parameters of a stage, the derived parameters the stage defines from them standing after the declared ones, and `stage.settings` a table of its settings; each entry is read by the name the file declares, `stage.par["ρ"]` and `stage.settings["n_a"]`, and neither table can be edited. A parameter is part of the economic problem and is declared in the stage file; a setting is a numerical choice of a method, declared with its set in the methods file and valued by settingization. Every listing is printed by the package from `applications/portfolio-choice/declaration/stages/cons/cons.bl`, with the parameter values of `applications/portfolio-choice/declaration/calibration/portfolio.yml`, the methods of `applications/portfolio-choice/declaration/stages/cons/methods.bl`, the methods file beside the stage file, and the settings of `applications/portfolio-choice/declaration/settings/cons.yml`. The declarations of the methods file fill the settings table's `set` column, and its entries fill the last three columns: the task at which each setting is read, the method there and, where the setting is a bound or a count of that task's grid, the grid's kind. The listings of §1.1 read instead the perfect-foresight stage file, `applications/consumption-perfect-foresight-crra/declaration/stages/perfect_foresight/perfect_foresight.bl`, which defines the return patience factor, with the parameter values of `applications/consumption-perfect-foresight-crra/declaration/calibration/perfect_foresight.yml`.

> [!info]- Relationship with other documents
> **Builds on** — [The stage](01-the-stage.md): the object `stage` below; [The layering steps](09-binding-verbs.md): parameterization and settingization, which make the levels holding the values these tables read.
> **Used by** — [Methods and tasks](07-methods.md): the methods that read the settings.
> **See also** — [API](../index.md) §2.4: every path of the stage object in one table; [Methodization](../../04-methodization.md) §4: the declaration of a setting and the settings file.

[Parameters](../../../wiki/parameters.md) are the declared constants of the model, such as the risk aversion `ρ`, each declared in the stage file on a set and given a value by parameterization, which binds a [calibration](../../../wiki/calibration.md); change one and the economic problem changes. [Settings](../../../wiki/settings.md) are the numerical choices of the methods, such as the bounds and the count of a grid, each declared in the methods file on a set and given a value by settingization; none of them is an assertion of the model. The two tables are queries: each reads the one place the stage holds what it answers, and neither keeps a copy.

The listings hold the consumption stage under one name, `stage`, by a [`Stage`](01-the-stage.md#1-making-a-stage), and bind it by its three **layering steps**, parameterization in §1, then methodization and settingization in §2. Each step makes a further **level** of the stage, and every read on `stage` answers the latest level ([The layering steps](09-binding-verbs.md)).

```python
from bellman.stage import Stage, load_stage

stage = Stage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
```

## 1 The parameters

`stage.par` answers one row per declared parameter, with the set it is declared on, its value or, before parameterization, the word `unbound`, and the description the file gives, and then one row per derived parameter (§1.1). `stage.par["ρ"]` answers the record of one parameter, keyed by its name as the file declares it, which prints on one line; its `value` is the number the calibration binds. `list()` answers the rows, a record that prints as the table, and `view()` the table as text. Parameterization, the call `stage.bind(source)`, makes the parameterized level, which holds the value, and leaves the declared level, `stage.declared`, unchanged:

```python
print(stage.par)
stage.bind("applications/portfolio-choice/declaration/calibration/portfolio.yml")
print(stage.par)
print(stage.par["ρ"])
print(stage.par["ρ"].value, stage.declared.par["ρ"].value)
```

```text
name  set       value    describes
ρ     [1, inf)  unbound
name  set       value  describes
ρ     [1, inf)  6.0
ρ = 6.0 : [1, inf)
6.0 unbound
```

The record is read from the parameter's declaration in the stage file and from the value the calibration binds. The key is the name the file declares, and no other spelling is a key:

```python
try:
    stage.par["rho"]
except KeyError as refusal:
    print(refusal)
```

```text
"stage 'cons': 'rho' is no parameter of the stage; a parameter is read by the name the file declares, and the parameters are ρ"
```

### 1.1 Derived parameters

A **derived parameter** is a constant defined from calibrated parameters without arguments. The perfect-foresight stage defines the return patience factor `q : (0,1) := (β*R)^(1/ρ)/R`. [Equation parsing rules](../../appendices/12-equation-parsing-rules.md) §2 states the allowed definitions and their evaluation order.

`stage.par` lists derived parameters after the declared ones. Each row gives the definition, declared set, description, and current value. Before parameterization the value is `unbound`. The table evaluates a derived definition when queried; it stores no duplicate value.

The stage's human wealth is a variable sent backward. Its closed-form methods file, `methods.bl` beside the stage file, instead defines the stationary constants `h_lim`, `L_lim`, and `κ` ([The definitions table](08-definitions.md) §3). Those derived parameters appear only on the methodized level made with that methods file. The listing holds the perfect-foresight stage under its own name, `derived`, by a [`Stage`](01-the-stage.md#1-making-a-stage), and binds its parameters:

```python
derived = Stage(load_stage(
    "applications/consumption-perfect-foresight-crra/declaration/stages/perfect_foresight/perfect_foresight.bl"))
print(derived.par)
derived.bind(
    "applications/consumption-perfect-foresight-crra/declaration/calibration/perfect_foresight.yml")
print(derived.par)
print(derived.par["q"])
```

```text
name  set                      value    describes
β     ℝ₊₊ @ (0, R^(ρ - 1))     unbound  discount factor; its upper bound R^(ρ-1) is the return impatience condition, q < 1
ρ     (1, inf)                 unbound  coefficient of relative risk aversion, greater than one
R     ℝ₊₊                      unbound  gross interest factor
Γ     ℝ₊₊                      unbound  permanent income growth factor
q     (0, 1) := (β*R)^(1/ρ)/R  unbound  the return patience factor; the return impatience condition is q < 1
name  set                      value               describes
β     ℝ₊₊ @ (0, R^(ρ - 1))     0.9615384615384616  discount factor; its upper bound R^(ρ-1) is the return impatience condition, q < 1
ρ     (1, inf)                 2.0                 coefficient of relative risk aversion, greater than one
R     ℝ₊₊                      1.04                gross interest factor
Γ     ℝ₊₊                      1.02                permanent income growth factor
q     (0, 1) := (β*R)^(1/ρ)/R  0.9615384615384615  the return patience factor; the return impatience condition is q < 1
q = 0.9615384615384615 : (0, 1) := (β*R)^(1/ρ)/R
```

A calibration supplies no value for a derived parameter. A source that supplies `q` is refused under `derived-parameter`. A definition with no value at the calibration is also refused. For example, the closed-form definition of `h_lim` divides by zero when `Γ = R`.

## 2 The settings

`stage.settings` answers one row per setting, with the setting's name, the set the methods file declares it on, its bound value or the word `unbound`, the task at which it is read, the method typed there and, where the setting is a bound or a count of a factor of that task's grid, the grid's kind. Where a handler's entry names the setting and no method or grid of the task does, the handler's name in quotes stands under `by` ([Handlers](../../04a-handlers.md) §3). The settings the methods file declares come first, in declaration order; a key of the settings file that no declaration names follows, with its value and the other columns empty, since it binds nothing (the last listing of this section). A method reads a setting by its name: here the grid of the representation at the decision builder's Evaluation, `cntn_to_dcsn.evaluate.grid : !Cartesian(m_d=(m_min, m_max, n_m))`, reads `n_m`, `m_min` and `m_max` as the count and the bounds of its grid of resources, and the grid of the endogenous grid method on the policy builder, `grid : !Cartesian(a=(a_min, a_max, n_a))`, reads `n_a`, `a_min` and `a_max` as its grid of savings ([Methodization](../../04-methodization.md) §3.2). `stage.settings["n_m"]` answers the record of one setting, and its `value` is the bound value. The listing binds the methods and the settings of `stage`, and reads the settingized level:

```python
stage.bind("applications/portfolio-choice/declaration/stages/cons/methods.bl")
stage.bind("applications/portfolio-choice/declaration/settings/cons.yml")
print(stage.settings)
print(stage.settings["n_m"])
print(stage.settings["n_m"].value)
```

```text
name   set  value  read at                by       grid
n_a    ℕ    800    policy                 !egm     !Cartesian
a_min  Xa   1e-06  policy                 !egm     !Cartesian
a_max  Xa   100.0  policy                 !egm     !Cartesian
n_m    ℕ    100    cntn_to_dcsn.evaluate  !Linear  !Cartesian
m_min  Xm   0.01   cntn_to_dcsn.evaluate  !Linear  !Cartesian
m_max  Xm   10.0   cntn_to_dcsn.evaluate  !Linear  !Cartesian
n_m = 100 : ℕ, read at cntn_to_dcsn.evaluate by !Linear for its grid !Cartesian
100
```

Each record is read from the setting's declaration in the methods file, the value settingization binds and the entries that name the setting. The declared level, `stage.declared`, the stage elaborated from its stage file alone, which no step has changed, holds no setting, and a key the stage does not hold is refused with the reason:

```python
print(len(stage.declared.settings))
try:
    stage.declared.settings["n_a"]
except KeyError as refusal:
    print(refusal)
```

```text
0
"stage 'cons': 'n_a' is no setting of this version; its settings are none; a setting is declared in the methods file, and stage = stage.bind(settings) values it"
```

Before settingization a declared setting stands in the table with the value `unbound`, as a parameter does before parameterization, with the task that reads it; settingization refuses a value outside the declared set, under `setting-outside-set`, and a declared setting that its source does not value, under `setting-unvalued` ([The layering steps](09-binding-verbs.md) §3; [Refusals](../../reference/refusals.md#setting-unvalued)). The listing reads the methodized level, which holds its parameters and no settings:

```python
print(stage.methodized.settings)
```

```text
name   set  value    read at                by       grid
n_a    ℕ    unbound  policy                 !egm     !Cartesian
a_min  Xa   unbound  policy                 !egm     !Cartesian
a_max  Xa   unbound  policy                 !egm     !Cartesian
n_m    ℕ    unbound  cntn_to_dcsn.evaluate  !Linear  !Cartesian
m_min  Xm   unbound  cntn_to_dcsn.evaluate  !Linear  !Cartesian
m_max  Xm   unbound  cntn_to_dcsn.evaluate  !Linear  !Cartesian
```

A settings source may hold the values of other stages of the application as well, so a stage can be given values that none of its declarations names. Settingization binds such a value, and `stage.settings` lists it after the declared settings, with no set and no task that reads it, which is where a misspelled key shows. The settings of a stage are bound once ([The layering steps](09-binding-verbs.md) §1.2), so the listing makes a second `Stage` of the consumption stage, `wider`, and binds as its settings one mapping that holds the settings of two files, those of the consumption stage and those of the portfolio stage, `applications/portfolio-choice/declaration/settings/port.yml`. The table lists the keys of the second file, among them `n_k`, `n_Ψ_nodes` and `n_θ_nodes`, the grid and quadrature sizes of the portfolio stage:

```python
from bellman.stage.sources import load_settings

wider = Stage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
wider.bind("applications/portfolio-choice/declaration/calibration/portfolio.yml")
wider.bind("applications/portfolio-choice/declaration/stages/cons/methods.bl")
wider.bind({
    **load_settings("applications/portfolio-choice/declaration/settings/cons.yml"),
    **load_settings("applications/portfolio-choice/declaration/settings/port.yml"),
})
print(wider.settings)
```

```text
name       set  value   read at                by       grid
n_a        ℕ    800     policy                 !egm     !Cartesian
a_min      Xa   1e-06   policy                 !egm     !Cartesian
a_max      Xa   100.0   policy                 !egm     !Cartesian
n_m        ℕ    100     cntn_to_dcsn.evaluate  !Linear  !Cartesian
m_min      Xm   0.01    cntn_to_dcsn.evaluate  !Linear  !Cartesian
m_max      Xm   10.0    cntn_to_dcsn.evaluate  !Linear  !Cartesian
n_k             800
k_min           1e-10
k_max           1000.0
n_Ψ_nodes       7
n_θ_nodes       7
n_ς             50
n_sim           10000
sim_seed        12345
```

## 3 One value by its name

Each table also answers one value alone, read by its name as an attribute: `stage.par.ρ` answers the number `stage.par["ρ"].value` holds and `stage.settings.n_a` the bound value of `n_a`, except that a parameter or a setting whose name is one of the table's own attributes, such as `list`, `view` or `values`, is read by its key alone.

```python
print(stage.par.ρ)
print(stage.settings.n_a)
```

```text
6.0
800
```
