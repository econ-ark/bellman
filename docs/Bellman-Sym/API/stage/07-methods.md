---
title: Methods and tasks
tags:
  - docs/api
  - method
date: 2026-09-28
audience: user
type: api
topic: [stage-object]
---

# Methods and tasks

> [!summary]
> `stage.tasks()` lists the addresses and kinds of [tasks](../../../wiki/task.md) exposed by the stage. A solver may carry out several computations under one address. `methods`, asked of the stage, a graph, a builder or an operation, answers the components typed within it, each read by its task's path as the methods file writes it, `stage.methods["policy"]`. Typing a method changes no equation of the model and runs no computation. Where a method brings lines, methodization makes the methodized stage, in which those lines are the lines of their block and each line of the stage file that they replace stays in the block as a documentation line marked `!doc`; the stage as declared is the stage object before methodization. Every listing is printed by the package from `applications/portfolio-choice/declaration/stages/cons/cons.bl` and its methods file `methods.bl`, the addition beside it.

> [!info]- Relationship with other documents
> **Builds on** — [The stage](01-the-stage.md): the object `stage` below; [The layering steps](09-binding-verbs.md): methodization, which reads the methods file with the stage file.
> **Used by** — [Parameters and settings](06-par-and-settings.md): the settings the typed methods read.
> **See also** — [Handlers](../../04a-handlers.md): the rules for a handler entry and the read of the handlers at the builders; [Method types](../../reference/methods.md): every method word, the kinds of task it admits and the keyword arguments the package reads; [Methodization](../../04-methodization.md): the methods file; [API](../index.md) §2.4: every path of the stage object in one table.

A [method](../../../wiki/methods.md) names a numerical procedure for one operator of a stage, such as the endogenous grid method for the policy builder, a [grid](../../../wiki/grid.md) the points at which the function at the operator is stored, and a [handler](../../../wiki/handler.md) the program computing the operator and everything inside it. The methods file names a task by its path. A path can refer to a [block](../../01-stage.md#3-builder-blocks), the Evaluation that stores its result, an operation within a line, a named line or a definition. The method and the grid are components of the operator's signature and the handler a binding beside them; the signature of a builder prints the three beside the functions it reads and writes, and nothing in the package executes them.

The listings hold the consumption stage under one name, `stage`, by a [`Stage`](01-the-stage.md#1-making-a-stage), and bind it by its three **layering steps**, parameterization, methodization and settingization. Each step makes a further **level** of the stage, and every read on `stage` answers the settingized level, the latest level ([The layering steps](09-binding-verbs.md)).

```python
from bellman.stage import Stage, load_stage

stage = Stage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
stage.bind("applications/portfolio-choice/declaration/calibration/portfolio.yml")
stage.bind("applications/portfolio-choice/declaration/stages/cons/methods.bl")
stage.bind("applications/portfolio-choice/declaration/settings/cons.yml")
```

## 1 The tasks

`stage.tasks()` gives one row per address. The first column, `address`, gives the path as a methods file writes it. The second gives the kind of task. A block id names a builder. The path `<block>.<line>` names a line of kind `node` for a line marked `!node` and `statement` otherwise. The path `<block>.<line>.<operator>` selects an operation within that line. The shorter `<block>.<operator>` selects its occurrences throughout the block, and the operator’s name alone selects its occurrences throughout the stage. A definition has its own name.

After the lines of the policy builder and of each backward value builder stand the tasks of the [Evaluation](../../reference/operations.md#evaluation) that closes it, of the kind `operator evaluate`, where a representation of what the builder stores is typed: `policy.evaluate` and its one object, the policy, `policy.evaluate[c]`, for the policy builder, and for a backward value builder the Evaluation as a whole, `cntn_to_dcsn.evaluate`, and each object it stores, `cntn_to_dcsn.evaluate[V]` for the value function and `cntn_to_dcsn.evaluate[D_{m_d}V]` for the derivative of it that the stage's derivative line states, so that the value and its derivative may be represented together or each on a grid of its own ([Methodization](../../04-methodization.md) §2). A representation is typed at these tasks and at no builder. The consumption stage writes no line marked `!node`. The kinds are read from the objects of the stage, whatever is typed at them; the derivative operator `D` is listed and admits no method. The listing reads the settingized level, which holds the methods of the methodized level, so the three lines of the methods file's block `policy` stand among the tasks after the stage file's maximization, `policy.optimality`, which the methodized stage keeps as a line marked `!doc`. A line so marked forms no operation, so the maximization's `argmax` is no task of the methodized stage.

```python
print(stage.tasks())
```

```text
address                          kind
arvl_to_dcsn                     builder
dcsn_to_cntn                     builder
cntn_to_dcsn                     builder
cntn_to_dcsn.value               statement
cntn_to_dcsn.marginal            statement
cntn_to_dcsn.evaluate            operator evaluate
cntn_to_dcsn.evaluate[V]         operator evaluate
cntn_to_dcsn.evaluate[D_{m_d}V]  operator evaluate
dcsn_to_arvl                     builder
dcsn_to_arvl.value               statement
dcsn_to_arvl.evaluate            operator evaluate
dcsn_to_arvl.evaluate[V[<]]      operator evaluate
policy                           builder
policy.optimality                statement
policy.InvEuler                  statement
policy.InvEuler.D                operator D
policy.grid                      statement
policy.identification            statement
policy.D                         operator D
policy.evaluate                  operator evaluate
policy.evaluate[c]               operator evaluate
D                                operator D
𝑢                                definition
𝑑𝑢                               definition
Γ                                definition
𝑑𝑢𝑖𝑛𝑣                            definition
```

A path that names no task is refused when the methods file is read, as is an unknown method word and a known word at a task of a kind its row does not admit: a quadrature rule, for instance, belongs to an expectation and not to the policy builder. [Method types](../../reference/methods.md) states the kinds of task each word admits, and `admitted_methods(stage, address)` of `bellman.stage` answers the words admitted at one task. Typing a method runs nothing; where the method's row names a condition, such as `euler-eligibility` of the endogenous grid method, the stage records it among the builder's conditions, and the package does not check it (§3).

## 2 The methods typed at a stage

`stage.methods` answers every task at which a component is typed, one line each: the task, the method word with its keyword arguments, the grid where the task has one, and the handler, a quoted string, where one is named, followed by the settings its entry names, `"hark:income"(PermShkCount=n_ψ_nodes)`; `stage.methods[task].handler_setting_names` returns those pairs, the program's name for each argument with the setting it reads ([Handlers](../../04a-handlers.md) §3). The Evaluation of an [`!explicit`](../../reference/methods.md#explicit) builder at which no entry names a representation is listed with the closed form generated from the builder's entry, printed with that entry, `generated from policy.method` for the policy builder. Before methodization it is empty and prints `none`, as the declared level, `stage.declared`, the stage elaborated from `cons.bl` alone, shows: no step changes a level made before it.

```python
print(stage.declared.methods)
print(stage.methods)
```

```text
none
arvl_to_dcsn            !deterministic
dcsn_to_cntn            "cons-port:transition_fwd"
cntn_to_dcsn.evaluate   !Linear   !Cartesian(m_d=(m_min, m_max, n_m))   "cons-port:_make_interp"
policy                  !egm   !Cartesian(a=(a_min, a_max, n_a))   "cons-port:egm"
```

The methods file types four tasks:

```python
from pathlib import Path

print(Path("applications/portfolio-choice/declaration/stages/cons/methods.bl").read_text(encoding="utf-8"), end="")
```

```text
@methods: cons
# The methods of the consumption stage, written as an addition to cons.bl
# beside this file: the endogenous grid method on the policy builder, with its
# grid of savings and the function egm of cons-port as its handler, and the
# three lines of the method, the inverted Euler equation with its Kuhn-Tucker
# clause, the inverted law of motion and the identification c = c[>], which
# are lines of the policy block in the methodized stage, where the
# maximization of cons.bl stays in the block as a line marked !doc; one linear
# representation of the decision value and of its stated derivative on the
# grid of resources; the deterministic arrival builder; and the handler of the
# forward decision builder, which takes no method word. The block `policy`
# carries no signature, since it adds no coordinate. The entries that add no
# line are file-level lines, each routed to its task by its path, since an
# empty body is refused. Each grid is its own typing entry at its task, one
# factor per coordinate keyed by the coordinate's name, and every setting a
# grid reads is declared above the blocks and lines with its set, a bound as
# a point of the set its coordinate is declared on, a count in ℕ.

𝑑𝑢𝑖𝑛𝑣(x : ℝ₊₊) := x^(-1/ρ)

n_a : ℕ        :: ["number of points of the savings grid"]
a_min : Xa     :: ["lower bound of the savings grid"]
a_max : Xa     :: ["upper bound of the savings grid"]
n_m : ℕ        :: ["number of points of the grid of resources"]
m_min : Xm     :: ["lower bound of the grid of resources"]
m_max : Xm     :: ["upper bound of the grid of resources"]

[id=policy, method : !egm | grid : !Cartesian(a=(a_min, a_max, n_a)) | handler : "cons-port:egm"] {
    c[>]   <= 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>]) ⟂ a >= 0    :: [id=InvEuler]
    m_d[>] = a + c[>]                        :: [id=grid]
    c      = c[>]                            :: [id=identification]
}

cntn_to_dcsn.evaluate.method : !Linear
cntn_to_dcsn.evaluate.grid : !Cartesian(m_d=(m_min, m_max, n_m))
cntn_to_dcsn.evaluate.handler : "cons-port:_make_interp"
arvl_to_dcsn.method : !deterministic
dcsn_to_cntn.handler : "cons-port:transition_fwd"
```

The block `policy` of the methods file names the stage's policy block by its id. Its bracket types the policy builder's method, `method : !egm`, its grid of savings, `grid : !Cartesian(a=(a_min, a_max, n_a))`, and its handler, `handler : "cons-port:egm"`, by paths relative to the block, and its three lines are the lines of the endogenous grid method. In the methodized stage they are the lines of the policy block, and the maximization of `cons.bl` stays in that block as a line marked `!doc` (§3). The five entries after it stand at file level, each with the full path of its task: the representation of the decision value and of its stated derivative at the decision builder's Evaluation, one entry for both, with its grid of resources and its handler; the method of the forward builder from arrival to decision; and the handler of the forward builder from decision to continuation, which has no method word. The settings the two grids name are declared above the block with their sets ([Parameters and settings](06-par-and-settings.md) §2).

One task is read by its path as the methods file writes it: `stage.methods["policy"]` answers the components typed at the policy builder and `stage.methods["cntn_to_dcsn.evaluate"]` those at the decision builder's Evaluation. The answer is the task's record, which prints the word with its arguments, the grid as written and the handler, and holds each under `word`, `grid` and `handler`, with `source`, the data a representation reads, `table`, `pairs`, `expression` or `own nodes` ([Methods](../../../bellman-calculus/06-Methods.md) §5), and `generated_from`, the entry a generated method comes from; a task at which no component is typed is refused with a `KeyError` that names the typed tasks.

```python
print(repr(stage.methods["policy"]))
print(repr(stage.methods["cntn_to_dcsn.evaluate"]))
print(stage.methods["policy"].handler, stage.methods["dcsn_to_cntn"].word == "")
try:
    stage.methods["cntn_to_dcsn"]
except KeyError as refusal:
    print(refusal)
```

```text
!egm   !Cartesian(a=(a_min, a_max, n_a))   "cons-port:egm"
!Linear   !Cartesian(m_d=(m_min, m_max, n_m))   "cons-port:_make_interp"
cons-port:egm True
"stage 'cons': no component is typed at 'cntn_to_dcsn'; the components here are typed at arvl_to_dcsn, dcsn_to_cntn, cntn_to_dcsn.evaluate, policy"
```

The signature of a builder prints the components beside its inputs and outputs: the policy builder's method, grid and handler, and the forward builder's handler alone.

```python
print(stage.builder.policy.signature())
print(stage.builder["dcsn", "cntn"].signature())
```

```text
in         𝑉≻ : (a : Xa) → [−∞, ∞)
out        𝑐∼(m_d) : 𝒫({c ∈ ((m_d : Xm) → ℝ₊₊) | c(m_d) ∈ Γ(m_d)})
method     !egm
grid       !Cartesian(a=(a_min, a_max, n_a))
handler    "cons-port:egm"
in         μ∼ : finite measure on Xm
out        μ≻ : finite measure on Xa
handler    "cons-port:transition_fwd"
```

## 3 Methods at every level

Every piece answers `methods`, the components typed at it or inside it, read from the typing entries of the stage; no piece keeps a copy. A [builders graph](03-build.md), the backward graph `stage.builder.bwd` or the forward graph `stage.builder.fwd`, answers the components typed within it, and `stage.builder` those typed within both; a builder answers those typed at it or inside it, among them the representation at its Evaluation, which the builder holds under the key `"evaluation"`; and an operation or a line answers the components typed at it.

```python
print(stage.builder.bwd.methods)
print()
print(stage.dcsn.builder.bwd.methods)
print()
print(stage.dcsn.builder.bwd["evaluation"].methods)
print()
print(stage.builder.fwd.methods)
```

```text
cntn_to_dcsn.evaluate   !Linear   !Cartesian(m_d=(m_min, m_max, n_m))   "cons-port:_make_interp"
policy                  !egm   !Cartesian(a=(a_min, a_max, n_a))   "cons-port:egm"

cntn_to_dcsn.evaluate   !Linear   !Cartesian(m_d=(m_min, m_max, n_m))   "cons-port:_make_interp"

cntn_to_dcsn.evaluate   !Linear   !Cartesian(m_d=(m_min, m_max, n_m))   "cons-port:_make_interp"

arvl_to_dcsn   !deterministic
dcsn_to_cntn   "cons-port:transition_fwd"
```

A solution method that brings lines gives its block those lines. The policy builder of the declared level, `stage.declared`, the stage as declared, holds the maximization of the stage file as three operations and its Evaluation. The policy builder of `stage`, read on its settingized level, a methodized stage, holds the three lines of the endogenous grid method as its operations; the maximization stays in the policy block as a line marked `!doc`, which no operation reads and which the builder's card prints under `Declared` ([The builders graphs](03-build.md) §1; [Methodization](../../04-methodization.md) §5). The card, the printed record that `.math` answers, prints the components typed within the builder under `Method`, before the source lines of both files and the definitions the builder refers to.

```python
print(stage.declared.builder.policy.list())
print()
print(stage.builder.policy.list())
print()
print(stage.builder.policy.math)
```

```text
1  Pullback                primitive
2  optimality:Aggregation  primitive
3  optimality:Argmax       primitive  → 𝑐∼
4  Evaluation              primitive  → 𝑐∼

1  InvEuler:Aggregation     primitive  → 𝑐≻
2  grid:Aggregation         primitive  → 𝑚_d≻
3  identification:Pullback  primitive  → 𝑐∼
4  Evaluation               primitive  → 𝑐∼

STAGE cons / POLICY BUILDER policy
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   𝑉≻  : (a : Xa) → [−∞, ∞)
       ──────────────────────────────────────────
  out  𝑐∼  : (m_d : Xm) → ℝ₊₊,  𝑐∼(m_d) ∈ Γ(m_d)

Declared
  𝑐∼(m_d) ∈ argmax_{cp ∈ Γ(m_d)} [𝑢(cp) + 𝑉≻(𝑔≻(m_d, cp))]

Operations
  1  InvEuler:Aggregation
     in: 𝑉≻                             out: 𝑐≻
     ────────────────────────────────────────────
     rule: 𝑐≻(a) ≤ 𝑑𝑢𝑖𝑛𝑣(D_{a}𝑉≻(a)) ⟂ a ≥ 0

  2  grid:Aggregation
     in: 𝑐≻                             out: 𝑚_d≻
     ────────────────────────────────────────────
     rule: 𝑚_d≻(a) = a + 𝑐≻(a)

  3  identification:Pullback
     in: 𝑐≻, 𝑚_d≻                       out: 𝑐∼
     ────────────────────────────────────────────
     rule: 𝑐∼(m_d) = 𝑐≻(a)                            at m_d = 𝑚_d≻(a), a ∈ Xa

  4  Evaluation
     in: 𝑐∼                             out: 𝑐∼
     ────────────────────────────────────────────
     rule: 𝑐∼ : (m_d : Xm) → ℝ₊₊,  𝑐∼(m_d) ∈ Γ(m_d)

Conditions
  grid:Aggregation   𝑚_d≻(a) ∈ Xm
  policy.optimality  ¬(𝑢(cp) ∈ [∞, ∞] ∧ V≻ ∈ [−∞, −∞])
  policy             euler-eligibility: the method's equations give the
                       maximizer of the declared line where the declared
                       objective is concave and continuously differentiable in
                       the control inside the set from which the control is
                       chosen; at a bound of that set the method's equation
                       holds only with its complementarity condition; in a
                       consumption and saving stage this is so where the
                       continuation value 𝑉≻ is concave and continuously
                       differentiable above the savings bound, with a positive
                       right derivative at the bound, finite or infinite;
                       where that derivative is infinite, consumption tends to
                       zero at the bound, a point outside a strictly positive
                       consumption domain; where it is finite, the constraint
                       binds below some level of resources, and the method's
                       equation holds there only with its complementarity
                       condition   [required]

Method
  !egm   !Cartesian(a=(a_min, a_max, n_a))   "cons-port:egm"            policy
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  30  c      = argmax_{cp : Γ(m_d)}(𝑢(cp) + V[>])  :: [id=optimality]

Source  methods.bl
  29  c[>]   <= 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>]) ⟂ a >= 0          :: [id=InvEuler]
  30  m_d[>] = a + c[>]                            :: [id=grid]
  31  c      = c[>]                                :: [id=identification]

Definitions referenced
  Xm     cons:set:Xm
  Xa     cons:set:Xa
  𝑢      cons:function:𝑢
  Γ      cons:correspondence:Γ
  𝑑𝑢𝑖𝑛𝑣  cons:function:𝑑𝑢𝑖𝑛𝑣  methods.bl:19
  𝑔≻     cons:g:dcsn_to_cntn
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```
