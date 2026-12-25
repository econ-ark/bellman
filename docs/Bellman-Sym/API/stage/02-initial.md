---
title: The initial diagrams
tags:
  - docs/api
  - stage
date: 2026-09-28
audience: user
type: api
topic: [stage-object]
---

# The initial diagrams

> [!summary]
> The two initial diagrams record which variables each authored block reads and writes. `stage.initial.backward` and `stage.initial.forward` select the direction. Read a block by its identifier and a line within the block by a second key. The examples use the consumption stage in the portfolio application.

> [!info]- Relationship with other documents
> **Builds on** — [The stage](01-the-stage.md): the object `stage` below.
> **Used by** — [The builders graphs](03-build.md): the same blocks as the operators they denote.
> **See also** — [API](../index.md) §2.4: every path of the stage object in one table.

An **initial diagram** records the connections between the blocks of a stage file. A box stands for an authored block. Its **ports** are its ordered inputs and outputs. A **wire** connects ports that refer to the same declared variable. On an initial diagram a wire has the type `!object`: it identifies one declared variable, and a signature prints it as the variable's declaration, with its name, its declared set, its role and its perch, `V≻ : [−∞, ∞) @ !vlu @ !cntn` for the continuation value. For example, the wire `a≻` stands for continuation savings with its declared set, role and perch. Its interpretation as a population variable is read at `stage.cntn["a"].var`. [Variables and functions](01a-variables-and-functions.md)

The backward initial diagram records blocks producing variables sent backward or controls. The forward initial diagram records blocks producing states at a later [perch](../../../wiki/perch.md). Each direction also has a builders graph giving the operations those blocks denote. The two kinds of graph, initial diagrams and builders graphs, each in two directions, are the four graphs that a stage holds. [The builders graphs](03-build.md)

The listings hold the consumption stage under one name, `stage`, by a [`Stage`](01-the-stage.md#1-making-a-stage). Its reads answer the declared **level**, the stage of the stage file alone, until §3 takes the **layering steps** of parameterization and methodization ([The layering steps](09-binding-verbs.md)).

```python
from bellman.stage import Stage, load_stage

stage = Stage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
```

## 1 The two diagrams

`stage.initial` answers the two diagrams, `stage.initial.backward` and `stage.initial.forward`. Its `list()` names the blocks of both directions, and its `methods` the methods bound within them, empty before [methodization](07-methods.md).

```python
print(repr(stage.initial))
print(stage.initial.list())
```

```text
InitialDiagrams('cons', backward, forward)
cntn_to_dcsn   block, backward
dcsn_to_arvl   block, backward
policy         block, backward
arvl_to_dcsn   block, forward
dcsn_to_cntn   block, forward
```

## 2 One diagram

`stage.initial.backward.list()` names each block and its outputs. On the same diagram, `signature()` gives the diagram’s inputs and outputs, and `.math` shows each block with its authored lines. Use `diagram()` for the notebook drawing and its `svg()` representation. The `graph` attribute holds the underlying DisCoPy hypergraph. Its `wires` entries index the wire sorts in `spider_types` within that graph. A sort records an identity, role, perch and domain.

```python
print(repr(stage.initial.backward))
print(stage.initial.backward.list())
print(stage.initial.backward.signature())
```

```text
InitialDiagram('cons', 'backward')
cntn_to_dcsn  block  → V∼
dcsn_to_arvl  block  → V≺
policy        block  → c∼
in         V≻ : [−∞, ∞) @ !vlu @ !cntn
out        V≺ : ℝ @ !vlu @ !arvl
out        c∼ : ℝ₊₊ @ !ctrl @ !dcsn
```

The printed record identifies the variables supplied to and produced by each block. For instance, the authored line `cntn_to_dcsn.marginal` states the derivative `D_{m_d}V = 𝑑𝑢(c)`. The block produces the variable `V`. The line reads the control coordinate `c` and introduces no additional output wire. The following records show the two directions.

```python
print(stage.initial.backward.math)
```

```text
STAGE cons / BACKWARD INITIAL DIAGRAM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   V≻  : [−∞, ∞) @ !vlu @ !cntn
       ────────────────────────────────────────
  out  V≺  : ℝ @ !vlu @ !arvl
       c∼  : ℝ₊₊ @ !ctrl @ !dcsn

Operations
  cntn_to_dcsn
  in: V≻                                out: V∼

  dcsn_to_arvl
  in: V∼                                out: V≺

  policy
  in: V≻                                out: c∼
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  backward  ≺ V≺  ←  ∼ V∼  ←  ≻ V≻
  policy    ∼ c∼  ←  ≻ V≻
  21        V        = 𝑢(c) + V[>]                       :: [id=value]
  22        D_{m_d}V = 𝑑𝑢(c)                             :: [id=marginal]
  26        V[<] = V                                     :: [id=value]
  30        c      = argmax_{cp : Γ(m_d)}(𝑢(cp) + V[>])  :: [id=optimality]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

```python
print(stage.initial.forward.math)
```

```text
STAGE cons / FORWARD INITIAL DIAGRAM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   m≺  : Xm @ !state @ !arvl
       l≺  : ℝ₊ @ !state @ !arvl
       ──────────────────────────────────────────
  out  a≻  : Xa @ !state @ !cntn

Operations
  arvl_to_dcsn
  in: m≺, l≺                            out: m_d∼

  dcsn_to_cntn
  in: m_d∼                              out: a≻
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  forward  ≺ m≺, l≺  →  ∼ m_d∼  →  ≻ a≻
  13       m_d = m
  17       a = m_d - c

Definitions referenced
  Xm    cons:set:Xm
  Xa    cons:set:Xa
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

> [!note]
> DisCoPy's own class `Diagram` names something else, the interior of one box. These pages write "DisCoPy `Diagram`" for the class and "initial diagram" for the graph of a stage’s declared connections.

## 3 A block and its lines

A block is read by its id, as a key of the diagram that holds it. It answers `list()`, the lines it holds, and `.math`, its wires, its conditions and the lines of the file it holds. A control that a block lists among its inputs is the coordinate its lines are written in and no wire, so the block's `signature()` does not list it: `cntn_to_dcsn` lists `c` among its inputs, and its only input wire is `V≻`.

```python
block = stage.initial.backward["cntn_to_dcsn"]
print(repr(block))
print(block.list())
print(block.signature())
```

```text
Block('cons', 'cntn_to_dcsn')
value     line  → V∼
marginal  line
in         V≻ : [−∞, ∞) @ !vlu @ !cntn
out        V∼ : [−∞, ∞) @ !vlu @ !dcsn
```

The block's printed record, its card, gives its wires, the conditions on its outputs and the lines of the file it holds:

```python
print(block.math)
```

```text
STAGE cons / BACKWARD BLOCK cntn_to_dcsn
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   V≻  : [−∞, ∞) @ !vlu @ !cntn
       ────────────────────────────
  out  V∼  : [−∞, ∞) @ !vlu @ !dcsn

Conditions
  𝑉∼(m_d) ∈ [−∞, ∞)
  marginal-reading: the right side of each derivative line equals the
    derivative, in the named coordinate, of the value the builder writes,
    under the envelope conditions: concavity of the continuation value,
    interiority of the maximizer or the multiplier's term at a binding
    constraint, differentiability of the reward in the control, a measurable
    selection of the policy, and differentiability of the value at the point
    read; listed and not checked   [required]
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  21  V        = 𝑢(c) + V[>]  :: [id=value]
  22  D_{m_d}V = 𝑑𝑢(c)        :: [id=marginal]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

A line of a block is read by a second key, its id, and answers `.math`, the statement the file writes with its position, `signature()`, `obligations()` and `methods`. A line marked `!doc` is a **documentation line**: it states the rule that the other lines of its block compute, and no operation reads it, so it has no box in the diagram, forms no operation of the builder and answers `.math` and `methods` alone. The builder's card prints it under `Declared`, with the constructed output substituted, and the line as the file writes it under `Source` ([The builders graphs](03-build.md) §3). It is still read by its key. The consumption stage file marks no line so, and its maximization `optimality` forms an operation:

```python
line = stage.initial.backward["cntn_to_dcsn", "value"]
print(repr(line))
print(line.math)
print(repr(stage.initial.backward["policy", "optimality"]))
```

```text
Line('cons', 'cntn_to_dcsn.value')
STAGE cons / BACKWARD BLOCK cntn_to_dcsn / value
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Conditions
  𝑉∼(m_d) ∈ [−∞, ∞)
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  21  V        = 𝑢(c) + V[>]  :: [id=value]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Line('cons', 'policy.optimality')
```

In the methodized stage, the level that methodization makes from the stage file and its methods file, the three lines of the endogenous grid method are lines of the policy block, and the maximization `optimality` that they replace stays in the block as a documentation line, with no wire after it in the block's listing ([Methodization](../../04-methodization.md) §5). The portfolio stage `port.bl` of the same application marks its maximization `objective` with `!doc` in the stage file itself. The listing takes the two steps on `stage`, whose reads then answer the methodized level:

```python
stage.bind({"ρ": 6.0})
stage.bind("applications/portfolio-choice/declaration/stages/cons/methods.bl")
print(stage.initial.backward["policy"].list())
```

```text
optimality      line
InvEuler        line  → c≻
grid            line  → m_d≻
identification  line  → c∼
```

A key that names no block, or a line the block does not hold, is refused with a `KeyError` that names the keys the diagram or the block holds.
