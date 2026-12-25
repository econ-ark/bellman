---
title: A piece
tags:
  - docs/api
  - operator
date: 2026-09-28
audience: user
type: api
topic: [stage-object]
---

# A piece

> [!summary]
> A piece with no interior is either an operation inside a builder, one [primitive operator](../../../wiki/operator.md), or an authored line inside a [block](../../01-stage.md#3-builder-blocks). Each is read by its name from the piece that holds it and answers its printed record, its inputs and outputs, its conditions and its methods; an operation also answers the kernel it applies, a record of class `Kernel` that evaluates the kernel and holds it as a Python function. §5 states the conventions by which every card is read, and §6 the types a [wire](02-initial.md) and an operation answer. Every listing is printed by the package from `applications/portfolio-choice/declaration/stages/cons/cons.bl`, and those of §2 from the buffer-stock stage.

> [!info]- Relationship with other documents
> **Builds on** — [A builder](04-builder.md): the builder whose operations are read here; [The initial diagrams](02-initial.md): the blocks whose lines are read here.
> **Formal account** — [Operators and builders](../../../bellman-calculus/05-Operators%20and%20builders.md): the operators a kind of operation realizes.
> **See also** — [Operations](../../reference/operations.md): the kinds an operation can be; [API](../index.md) §2.4: every path of the stage object in one table.

The listings hold the consumption stage under one name, `stage`, by a [`Stage`](01-the-stage.md#1-making-a-stage). Its reads answer the declared **level**, the stage of the stage file alone ([The layering steps](09-binding-verbs.md)).

```python
from bellman.stage import Stage, load_stage

stage = Stage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
```

A variable's address gives access to its representing function and derivatives. For example, `stage.dcsn["V"].d["m_d"]` reads the decision value's derivative in resources, whose rule belongs to the evaluation. [Variables and functions](01a-variables-and-functions.md)

## 1 An operation

An operation is read from its builder by its name after the builder's own, `stage.dcsn.builder.bwd["pullback"]`, or from a graph at the primitive grain by its whole name, `stage.builder.bwd.primitives["cntn_to_dcsn:Pullback"]`. Its `.math` answers its card: the functions it reads and writes with their types, the law of motion at the policy where the operation reads one, the rule it applies, the conditions the construction has not established, the line of the file it realizes and the records of the definitions table the card names. `print(pullback)` prints the same card.

```python
pullback = stage.dcsn.builder.bwd["pullback"]
print(repr(pullback))
print(pullback.math)
```

```text
Operator('cons', 'cntn_to_dcsn:Pullback')
STAGE cons / BACKWARD BUILDER cntn → dcsn (cntn_to_dcsn) / Pullback
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   𝑉≻  : (a : Xa) → [−∞, ∞)
       ──────────────────────────
  out  𝑉≻ ∘ 𝑔≻(·, 𝑐∼)
           : (m_d : Xm) → [−∞, ∞)

Rule
  (𝑉≻ ∘ 𝑔≻(·, 𝑐∼))(m_d) = 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d)))
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  17  a = m_d - c

Definitions referenced
  Xm    cons:set:Xm
  Xa    cons:set:Xa
  𝑔≻    cons:g:dcsn_to_cntn
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

A card has its title over a heavy line; then its sections, each opening with its heading at the left margin, its content two columns in and a blank line between two sections; then a light line, the sections `Source` and `Definitions referenced`, and a heavy line that closes it. No line passes column 78, and a section with nothing to print is not printed. An operation's card has, in this order: `Signature`, its input wires under `in` and its output wires under `out`, each with its type, and a short line between the two; `Where`, the local names its rules use, each stated once: the law of motion at the policy where the operation reads one, with its type and its rule at a point, the law of motion read at one label of a branching block, the outputs of a law named by their coordinates, and the set of admitted pairs of a block that declares a multiplier ([Constraints](../../10-constraints.md) §4.2); `Rule`, the rule the operation applies; `Conditions`, the memberships the rule needs that the construction has not established; on the methodized stage, `Method`, the method bound within the piece with its handler and, at the right margin, the task it is bound at, and `Options`, the method's options with the values of the settings they name; `Source`, which names the file once and gives each line the operation realizes, as the author wrote it, after its line number, with a section for each file where the lines stand in the stage file and its methods file; and `Definitions referenced`, the key of each declared name the card writes, followed by the file and the line where the methods file defines the name. A line of the file stands once on a card, under `Source`, and what it denotes stands in the sections above; the identity of a wire is on the record and in no column of the card.

Read along the wires of the decision builder: the continuation value 𝑉≻ is a function of savings `a`; the pullback composes it with the law of motion, so that 𝑉≻ ∘ 𝑔≻ is a function of `(m_d, c)`; the aggregation applies 𝐺; the policy indexes the pullback, the aggregation or the conditional distribution in which it occurs; and the evaluation returns 𝑉∼ under its variable name as a function of `m_d` alone, with the derivative that the line `cntn_to_dcsn.marginal` states, `D_{m_d}𝑉∼(m_d) = 𝑑𝑢(𝑐∼(m_d))`, recorded beside it.

`.math` is the one attribute below the stage that answers a piece's record, whose printed form is the piece's card and which states the piece's **denotation**, the mathematical object that the piece denotes: an operation, a builder, a sub-builder, a builders graph at any grain, an initial diagram, a block and a line each answer it. The stage itself answers it ([The stage](01-the-stage.md) §4), and so do the address of a variable and its readings ([Variables and functions](01a-variables-and-functions.md) §2); the definitions table answers it for one of its records, `stage.definitions[identity].math` ([The definitions table](08-definitions.md) §3). The record holds the mathematical structure of what the piece denotes: the typed wires, the image, the kernel with the statements it denotes and the objects they denote, the hypotheses, the conditions and, on the methodized stage, the method bound within the piece; an aggregation's record also states, under `affine`, in which of its value inputs the map is affine, `V in V≻` on the decision builder. It displays itself, so `print(piece)` and `print(piece.math)` write the same card, and the card is that record printed, never made by taking a printed line apart. The method `denote()` still answers the same record on every piece; these pages use `.math`.

`signature()` answers the operation's inputs and outputs, the same wires with their types that the card's `Signature` section names; the identity of each wire stands on the record it answers, under `.inputs` and `.outputs`, and in no printed column. `list()` answers an empty listing, since an operation has no interior, and `box` answers the DisCoPy box, an object of the diagram library the package keeps its graphs in ([The initial diagrams](02-initial.md) §2).

```python
print(pullback.signature())
print(pullback.list())
```

```text
in         𝑉≻ : (a : Xa) → [−∞, ∞)
out        𝑉≻ ∘ 𝑔≻(·, 𝑐∼) : (m_d : Xm) → [−∞, ∞)
none
```

Two kinds of operation are the two actions of one law of motion 𝑔. A **pullback** composes a function with 𝑔, $V \mapsto V \circ g$; a **push-forward** carries a measure through the same 𝑔, $\mu \mapsto g_\# \mu$, the measure that gives a set $B$ the value $\mu(g^{-1}(B))$. With the pairing $\langle \mu, V \rangle = \int V \, \mathrm d\mu$ the two satisfy $\langle g_\# \mu, V \rangle = \langle \mu, V \circ g \rangle$: the average of 𝑉 under the measure the law of motion produces is the average, under the original measure, of 𝑉 at the law of motion's output. That change-of-variables identity holds for bounded measurable 𝑉 and wherever the two integrals are absolutely finite ([Operators and builders](../../../bellman-calculus/05-Operators%20and%20builders.md) §3), and it is why one word is used backward and the other forward. It is the deterministic statement: where a block reads a shock, the integral over that shock is a separate box on each side, an expectation in the backward graph and a **shock draw** in the forward graph, the box that extends the measure by the law of the shock. The consumption stage declares no shock, so neither box appears in its graphs. The push-forward's card:

```python
print(stage.dcsn.builder.fwd["pushforward"].math)
```

```text
STAGE cons / FORWARD BUILDER dcsn → cntn (dcsn_to_cntn) / Pushforward
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   μ∼  : finite measure on Xm
       ──────────────────────────
  out  μ≻  : finite measure on Xa

Forward interpretations
  !var → !var
    map  Apply the law of motion to each realized input.
    in   m_d∼
    out  a≻
  !measure → !measure
    map  Push the joint law forward.
    in   μ∼ on m_d∼
    out  μ≻ on a≻

Rule
  μ≻(B) = μ∼({m_d ∈ Xm | 𝑔≻(m_d, 𝑐∼(m_d)) ∈ B})
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  17  a = m_d - c

Definitions referenced
  Xm    cons:set:Xm
  Xa    cons:set:Xa
  𝑔≻    cons:g:dcsn_to_cntn
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## 2 The kernel

A **kernel** is the pointwise function that one operation applies: the law of motion 𝑔 of a pullback or a push-forward, the aggregator 𝐺 of an aggregation, and the stated derivative of a derivative line ([Operators and builders](../../../bellman-calculus/05-Operators%20and%20builders.md) §3). The card's `Where` and `Rule` sections are written from it. A kernel is one record of class `Kernel`, plain data that refers to no stage, and every read of a kernel answers that record:

| Read | Kernel |
|---|---|
| `stage.builder["dcsn_to_cntn"].g` | the law of motion of a forward builder, the kernel of its push-forward |
| `stage.builder["cntn_to_dcsn"].G` | the aggregator of a backward builder, or of a node, `stage.builder["cntn_to_dcsn"]["risk_ce"].G` (§4 of [A builder](04-builder.md)) |
| `stage.builder["dcsn_to_arvl"]["value:Aggregation:1"].kernel` | the kernel of one operation |
| `stage.dcsn["V"].d["m"].kernel` | the kernel of the derivative line that states this derivative |
| `stage.builder["cntn_to_dcsn"].kernels()["Aggregation"]` | the kernel of one operation, read from the record of the kernels of its builder ([A builder](04-builder.md) §5) |

A forward builder has no `.G`, a backward builder no `.g`, and each refusal names the read to write. The policy builder applies several kernels and has no aggregation of its own, so its `.G` is refused with the keys of its kernels. The listings of this section read the buffer-stock stage with the natural borrowing constraint, `applications/buffer-stock/declaration/stages/natural/natural.bl`, under the name `bs`, parameterized and methodized: its decision builder writes two outputs, the value and minimum human wealth, and its block states the derivative of the value in a line of its own.

```python
folder = "applications/buffer-stock/declaration/"
bs = Stage(load_stage(folder + "stages/natural/natural.bl"))
bs.bind(folder + "calibration/natural.baseline.yml")
bs.bind(folder + "stages/natural/methods.egm.bl")
G = bs.builder["cntn_to_dcsn"].G
print(G.name)
print(G.math)
print(G.arguments, G.outputs)
print(G.parameters, G.parameter_values)
print([record.identity for record in G.origins])
print(G == bs.dcsn.builder.bwd["aggregation"].kernel == bs.builder["cntn_to_dcsn"].kernels()["Aggregation"])
```

```text
𝐺≻
𝐺≻ : (V≻ : ℝ, h_min≻ : ℝ₊, m : Xm, c : ℝ₊₊) → ℝ × ℝ₊,  c ∈ 𝒞(m)
(V∼, h_min∼) = 𝐺≻(V≻, h_min≻, m, c) = (𝑢(c) + β · ℒ · V≻, ξ_u + h_min≻)
('V≻', 'h_min≻', 'm', 'c') ('V∼', 'h_min∼')
('β', 'ℒ', 'ϱ', 'ξ_u') (0.96, 1.0, 2.0, 0.0)
['natural:G:cntn_to_dcsn', 'cntn_to_dcsn.value', 'cntn_to_dcsn.minimum_human_wealth']
True
```

`.name` is the printed name of the kernel: the letter of its family, `𝑔` or `𝐺`, and the mark of its edge, `≻` for the edge between decision and continuation. The aggregation of a value builder itself takes no subscript, and every other kernel takes as its subscript the place of its operation below the value builder of its edge: the integrand of the line `value` of the arrival builder is `𝐺_value:1≺`, the aggregation of a node `risk_ce` is `𝐺_risk_ce≻`, and a kernel of the policy builder is `𝐺_policy.InvEuler≻`. The operations that apply one law of motion share its name, and no two other kernels of one stage print under one name. Where every output has a declared set, `.math` prints two lines: the signature, which names each argument in its declared set and gives the constraint of the control, and the rule, which writes the outputs on its left. Where an output has no declared set, `.math` prints one line, the rule followed by the sets of the arguments, `D_{m}V∼ = 𝐺_marginal≻(c) = 𝑑𝑢(c),  c ∈ ℝ₊₊`. An output that the stage names nowhere, the result of an integrand or the objective of a policy, is named by its printed expression, and the rule then has no left side: `𝐺_value:1≺(V∼, k, ψ, ξ) = (𝒢 · ψ)^(1 − ϱ) · V∼`. A coordinate, a state, a control or a shock, is written bare, `m` and `c`; a value carries the mark of its perch, `V≻` for the continuation value the aggregator reads and `V∼` for the decision value it writes, and so does a kept constant, `age≻` for `age[>]`, in the law of motion as in the aggregator. `.arguments` and `.outputs` hold these names in order, `.sort` holds the same arguments and outputs each with the term of its declared set, `.parameters` the parameters the kernel reads with their values under `.parameter_values`, and `.origins` the records of the definitions table the kernel is read from, with the record of each line for an aggregation of several lines ([The definitions table](08-definitions.md)). The last line of the listing compares three reads of the aggregator, and they answer one record.

`.func` evaluates the kernel at the calibration of the stage. It takes the arguments in the order of `.arguments`, or by name, and takes the value of each parameter from the calibration; a keyword named for a parameter gives that parameter another value. Given numbers it answers a number, or a tuple of numbers where the kernel has several outputs, and given NumPy arrays it answers arrays. `K["V"]` is the **component** of one output, the kernel of that output alone, which lists only the arguments its output reads:

```python
g = bs.builder["dcsn_to_cntn"].g
print(g.math)
print(g.func(2.0, 0.5))
print(G.func(10.0, 0.0, 2.0, 0.5))
print(G.func(10.0, 0.0, 2.0, 0.5, β=0.9))
print(G["V"].math)
print(G["V"].func(V=10.0, c=0.5))
```

```text
𝑔≻ : (m : Xm, c : ℝ₊₊) → Xa,  c ∈ 𝒞(m)
a = 𝑔≻(m, c) = m − c
1.5
(7.6, 0.0)
(7.0, 0.0)
𝐺≻ : (V≻ : ℝ, c : ℝ₊₊) → ℝ
V∼ = 𝐺≻(V≻, c) = 𝑢(c) + β · ℒ · V≻
7.6
```

`g.func(2.0, 0.5)` evaluates the law of motion at `m = 2` and `c = 0.5` and returns the saving. `G.func(10.0, 0.0, 2.0, 0.5)` evaluates the aggregator at the continuation value 10, minimum human wealth 0, `m = 2` and `c = 0.5`, with `β = 0.96`, `ℒ = 1`, `ϱ = 2` and `ξ_u = 0` from the calibration: the decision value is `𝑢(0.5) + 0.96 · 1 · 10 = −2 + 9.6 = 7.6`, and minimum human wealth adds `ξ_u = 0` to its incoming value; with `β = 0.9` the decision value is `7.0`. A name in a call is matched as a key at a perch is matched: the printed name `V≻`, the written name `V[>]`, and the bare name `V` where one argument alone carries that name. A call by name may leave out an argument that no output reads. A call is refused where a name matches no argument and no parameter, and where a parameter has no value and the call gives none, as on a stage without a calibration, whose `.parameter_values` is `None`.

`.func.compiled` is the plain Python function behind `.func`, attached to no stage, whose arguments are the kernel's own, in the printed order, followed by each parameter the kernel reads, in the order of the declarations. A [derived parameter](../../../wiki/parameters.md) is no argument, since the function assigns it from its definition, and the declared parameters that definition reads are arguments in its place. `.python` holds the source text of that function, which the package executes in a namespace holding NumPy alone:

```python
import inspect

print(inspect.signature(G.func.compiled))
print(G.python)
```

```text
(V_cntn, h_min_cntn, m, c, β, L, ρ, ξ_u)
# bellman kernel of natural, cntn_to_dcsn:Aggregation; natural.bl sha256 0836e20c9ad4542f169b7408c8fbb2c6f2885077cf1466217c58355401cc019a; bellman 0.1.7
# 𝐺 of cntn_to_dcsn: 𝐺≻(V≻, h_min≻, m, c) = (𝑢(c) + β*ℒ*V≻, ξ_u + h_min≻)
# outputs (V∼, h_min∼); unused m; V∼ reads V≻, c; h_min∼ reads h_min≻
# parameters: β ∈ ℝ₊₊; ℒ ∈ (0, 1]; ϱ ∈ (1, inf); ξ_u ∈ ℝ₊ @ [0, ξ_u_sup)
# names: V_cntn is V≻; h_min_cntn is h_min≻; L is ℒ; ρ is ϱ; u is 𝑢; V_dcsn is the output V∼; h_min_dcsn is the output h_min∼
import numpy as np

def G_cntn(V_cntn, h_min_cntn, m, c, β, L, ρ, ξ_u):
    def u(c):
        return c**(1 - ρ)/(1 - ρ)
    V_dcsn = u(c) + β*L*V_cntn
    h_min_dcsn = ξ_u + h_min_cntn
    return V_dcsn, h_min_dcsn

```

The comment lines of the text name the stage, the operation, the stage file with the digest of its text, the package's version, the printed rule, the outputs and the arguments each output reads, the declared set of each parameter and the Python name given to each name of the file. They hold no date and no value, so the text of an unchanged model does not change. A value takes the word of its perch in Python, `V_cntn` and `V_dcsn`, and a derivative `D_{a}V≻` becomes `D_a_V_cntn`. The function is named from `.name` by the same rule, the mark as the word of the perch and every other sign as `_`, so that `𝐺≻` is `G_cntn` and `𝐺_value:1≺` is `G_value_1_arvl`, and no two kernels of a stage share a Python name. The function 𝑢 that the rule calls is written inside the function, so `numba.njit(G.func.compiled)` compiles it in one call, `inspect.getsource` prints its definition and cloudpickle saves it. The standard `pickle` and Numba's cache refuse a function made in memory; for them, write the text to a file of your choosing and import the function from that file.

The kernel of a derivative line is read at the derivative that the line states, and its arguments are those that the right side of the line reads, `c` alone for the line `D_{m}V = 𝑑𝑢(c)` of the methods file. Its output is the derivative it states, `D_{m}V∼`, and its address names the builder of the line:

```python
marginal = bs.dcsn["V"].d["m"].kernel
print(marginal.address)
print(marginal.math)
print(marginal.func(0.5))
```

```text
cntn_to_dcsn.marginal:Derivative:1
D_{m}V∼ = 𝐺_marginal≻(c) = 𝑑𝑢(c),  c ∈ ℝ₊₊
4.0
```

An operation that applies no function, such as a shock draw, an expectation, an evaluation, a choice or a relation with no explicit side, answers a record of the same class at `.kernel`. Its `.math` prints the law, the identity or the relation that the operation applies, its `.name` is `None`, and its `.func` is refused with a `ConstructionError` under the rule `kernel-target`. The identification `c = c[>]` of a policy block is such a relation. An authored line refuses `.kernel` (§4). `.func` is refused under the rule `kernel-form` where the kernel calls a function that the stage file defines by a derivative or an inverse, `𝑑𝑢 := D_{c}(𝑢)` or `𝑑𝑢𝑖𝑛𝑣 := Inv(𝑑𝑢)`, and the refusal names the call. A row that reads a derivative term has a function, the term standing among its arguments: the candidate line `InvEuler` of the consumption stage's methods file reads `D_{a}V[>]`, and its kernel `𝐺_policy.InvEuler≻` takes the arguments `(V≻, a, D_{a}V≻)`, since `𝑑𝑢𝑖𝑛𝑣` is defined in closed form ([Expression forms](../../reference/forms.md) §3).

In a [branching](../../05-branching.md) block, a pullback of one branch applies the complete law of motion, so its kernel prints the components of every branch, the coordinate whose value selects the branch, the label coordinate, among its arguments. The record's attribute `section` holds the kernel of that law read at the branch's label, the map that the card's `Where` section defines, `𝑔_keep≻` for the branch `keep` of the durables model's `tenure.bl`: a `Kernel` with a function of its own, whose arguments are those that the branch reads, without the label coordinate. `section` is `None` on every other operation.

A builder answers the kernels of all its operations as one record, `kernels()`, from which a numerical operator is built with no stage in hand ([A builder](04-builder.md) §5).

## 3 Conditions and methods

`obligations()` answers every condition the operation owns, each with its status; a condition that the declarations or the calibration settle is marked `[established]`, as the one below is. `methods` answers the method bound at the operation, empty before [methodization](07-methods.md).

```python
pushforward = stage.dcsn.builder.fwd["pushforward"]
print(repr(pushforward))
print(pushforward.obligations())
print(pushforward.methods)
```

```text
Operator('cons', 'dcsn_to_cntn:Pushforward')
range-compatibility   m_d − c∼(m_d) ∈ Xa   [established]
continuation-input    The representing function for V[>] must be measurable on its declared domain, depend only on (a) in that order, and take values in [-inf, inf).
none
```

The one condition here is established: the declared sets decide that the law of motion at the policy takes its values in `Xa`, and the declaration is its evidence.

## 4 An authored line

A line of a block is read from its block by its id, `stage.initial.backward["cntn_to_dcsn", "value"]`, and answers `.math`, `signature()`, `obligations()` and `methods`; [The initial diagrams](02-initial.md) §3 prints one. A line states a relation and applies no rule, so its `.kernel` is refused: the operation that realizes it is the piece that applies a rule. A line marked `!doc` has no box and answers `.math` and `methods` alone. The consumption stage file marks none, and its maximization `optimality` is a line with a box, whose card prints the line as the file writes it; in the methodized stage the same line is a documentation line, which states the rule that the lines of the endogenous grid method compute ([The initial diagrams](02-initial.md) §3).

```python
optimality = stage.initial.backward["policy", "optimality"]
print(repr(optimality))
print(optimality.math)
```

```text
Line('cons', 'policy.optimality')
STAGE cons / POLICY BLOCK policy / optimality
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Conditions
  ¬(𝑢(cp) ∈ [∞, ∞] ∧ V≻ ∈ [−∞, −∞])
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  30  c      = argmax_{cp : Γ(m_d)}(𝑢(cp) + V[>])  :: [id=optimality]

Definitions referenced
  𝑢     cons:function:𝑢
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## 5 Reading a card

These conventions are read across every card and every printed signature, and written on none of them.

- `x ↦ e` binds the point, and an operator acting pointwise writes its image as `x ↦ …`.
- `↦` maps a point to its image in a `Defines` line and in a rule; the file's `:=` and its ids stand only in the lines of `Source`, as the author wrote them.
- The policy is a free name: there is one operator for each policy, and that policy indexes the pullback, the aggregation or the conditional distribution in which it occurs. A decision builder's card names it under `At`, never as a parameter or as an input wire.
- An evaluation is the identity on a function, or on a set of feasible policies, into its declared carrier.
- Under `Operations` the pieces stand in the order of application, each after every piece that writes a wire it reads, and `∘` applies its right factor first.
- A card's `Conditions` section carries no status word: the words `required`, `assumed` and `established`, and the evidence of a condition the declarations settle, stand on `obligations()` (§3).
- A set written `{f ∈ … | ∀ a ∈ Xa, x ∈ 𝑐≻(a): …}`, as the identification's `signature()` prints it ([A builder](04-builder.md) §2), is the set of the functions that satisfy the rule at every admitted pair, possibly empty, with no selection made.
- A push-forward's rule gives the image measure at a set `B`, `μ≻(B) = μ∼({m_d ∈ Xm | 𝑔≻(m_d, 𝑐∼(m_d)) ∈ B})`, the measure of the points the law of motion at the policy sends into `B`; and `λ⊗P` is the measure after the draw of a shock, the extension of a measure `λ` by the declared distribution `P` of the shock, whose rule integrates `P` against `λ`.
- A mark at the right margin of a line is the region note `on …` of a rule, the set on which the rule holds, or the address at which a method is bound; `undeclared` in a type is a set the file does not declare; and `⇉` marks a correspondence.
- `Method` names the numerical method bound within the piece, which is part of what the piece denotes on the stage asked; the cards of the stage before methodization print none.

## 6 Types and defining expressions

A wire's type is derived from the declarations when it is asked for and stored nowhere. The continuation input of the decision builder goes through seven steps from the file to the printed type:

1. The file declares `V[>] : [-inf, inf) @ !vlu`.
2. The declaration introduces continuation value, a variable at the continuation perch with declared set `[-inf, inf)`.
3. The builders graph has a wire for that input, whose `Sort` keeps the wire's identity and the declared role, perch and set.
4. The wire's mathematical type is derived from the declared sets of its ordered coordinates and its declared value set; where a control is among the coordinates, its feasibility correspondence also restricts the domain of the arguments. Here the type is the set of measurable functions from the savings set `Xa`, declared `ℝ₊`, to `[-inf, inf)`.
5. The query answers a structured carrier expression, which denotes that set of functions.
6. The set itself is the carrier, and no object of the package is that set.
7. The printed type, `(a : Xa) → [−∞, ∞)`, the wire's `type`, is the printed form of the carrier expression, the argument named by its coordinate.

The wire `stage.dcsn.builder.bwd.signature().inputs[0]` answers the derived type through `.mathematical_type`, a `WireType` with two attributes: `.sort`, the representation, the classification of the declared variable where there is one, the ordered identities of the coordinates, the domain of the arguments and the result set; and `.carrier`, the structured carrier expression. The wire's `.identity` names the continuation input; neither the type nor the carrier identifies that particular input. An initial wire has type `!object` and identifies one declared variable, printed as its declaration, `V≻ : [−∞, ∞) @ !vlu @ !cntn`; a wire of the forward graph is typed by the finite measures on the states of its perch.

An operation's record answers its typed defining expression, `stage.dcsn.builder.bwd["Pullback"].math.expression`, the composition with the stage's law of motion, whose `.bindings` and `.body` are expression objects and not fragments of the printed card; `.math.kernel.denoted[0]` answers the `.mathematical_type` and the `.expression` of the law of motion itself. The definitions of a utility or an aggregator answer the same queries where their data determine them, and a component the package cannot resolve names the mathematical data it lacks rather than being assumed real-valued. `Denoted.type` and `Denoted.rule` are the printed forms of the carrier and of the defining expression, each computed from the object beside it, `mathematical_type` and `expression`, so that the card, the structured answer and the encoding present one object and never two readings of it. A set marked `!categories` ([Symbol conventions](../../reference/symbols-conventions.md) §9.3) denotes a second object, its category map, and its card, `stage.definitions[identity].math`, holds a second `Denoted`, whose `expression` is the set's `CategoryCodes` record, `Definition.categories` ([The definitions table](08-definitions.md) §2), and whose `rule` is the map as `bellman.typing.category_codes.describe` writes it, `0 ↦ newborn, 1 ↦ old (categories household_status)`, or `(categories local to HouseholdStatus)` where the marker names no identifier. Every record of `.math` whose definitions include the set holds both objects. A declaration of one real shock by `N`, `LogNormal`, `Uniform`, `TruncatedNormal` or `TypeIExtremeValue` likewise denotes a second object, its measure at the written arguments under the symbol `P_y` ([Shock distributions](../../reference/laws.md) §1); the records of `.math` of the other pieces that read the declaration list it by its law alone, the measure standing on the declaration's own card, and the cards of the expectations and shock draws that read it print the law as written alone; the forward builder's card also names the measure `P_y` that the rule of its shock draw reads.

A printed carrier, a function belonging to the set it denotes and a numerical representation of that function are three different objects. Methodization leaves the carriers unchanged, and a declared carrier says where an object must lie: it proves no measurability, finiteness or feasibility, and no numerical method's correctness. The restricted domains of the defining expressions state those requirements.

A wire that is the output of a joint choice answers two more attributes. `Wire.controls` names the declared controls of the policy, in the order the block writes them, and is empty on every other wire. `Wire.component(name)` answers the set-valued type of one of them, the set of functions of the decision state that agree, coordinate by coordinate, with some member of the joint set; it creates no wire, selects no policy, and raises `KeyError` for a name that is no control of the wire. A wire holds the carrier its query derived and no reference to its stage, which is how a card or an encoding is written away from the version it came from.

On a [branching stage](../../05-branching.md) the continuation state space is the disjoint union of the branches' state spaces, $\mathsf X_\succ = \bigsqcup_j \mathsf X_{\succ,j}$, one set for each label, named by the variables its branch writes. A function on it is the tuple $(Q_j)_j$ of functions, one on each branch's set, and a finite measure on it the tuple of measures, $\operatorname{Meas}(\bigsqcup_j \mathsf X_{\succ,j}) \cong \prod_j \operatorname{Meas}(\mathsf X_{\succ,j})$, writing $\operatorname{Meas}(\mathsf X)$ for the finite measures on $\mathsf X$. Each branch value is therefore typed on its own branch's set, `V_w[>]` of the retirement choice on the set of `a_w`, and the forward builder writes one measure for each branch.

## 7 Handlers of an operation

An operation's `handlers()` answers the handler entry at its task, or the entry at the line or builder around it. A **handler** computes its whole operator, including the operations inside it ([Handlers](../../04a-handlers.md)). For the portfolio stage of cons-port, the expectation `stage.builder["policy"]["euler:Expectation:1"].handlers()` therefore answers the entry at `policy`, whose program is `cons-port:share_search`.

The answer is a `Rows` listing with columns `task` and `handler`, and an empty listing prints `none`. One operation may realize two authored lines with different handlers; its answer then holds both entries. An Evaluation storing several objects may likewise answer several entries, one for each separately named object. The listing preserves the task where each handler was written. `methods` continues to answer only the components typed at the operation, so an inherited handler appears in `handlers()` without changing those components.
