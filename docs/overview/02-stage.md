---
title: The stage
tags:
  - bellman-sym
  - user-facing
  - stage
  - perch
  - field
status: Draft
related:
  - "[[01-stage]]"
  - "[[03-Stages and perches]]"
date: 2026-09-19
audience: user
type: overview
---
# The stage

#stage

> [!summary]
> We use a simple buffer-stock model to introduce the structure of a stage, a self-contained decision problem with three named perches. Each has associated information. Two laws of motion relate the states at arrival, decision and continuation. A value aggregator combines current utility with continuation value. The stage file states this theoretical model alone, as a **symbolic stage**.

A **stage** is a self-contained decision problem whose description uses no information or notation from elsewhere in the model. It can be viewed as a description of a **Bellman operator**, expressed through declarations, variables and functions typed according to the **Bellman calculus**, Project Bellman’s type system. These types are general enough to represent any Bellman operator of a recursive decision process.

## 1 Structure of a stage

To make this concrete, consider a consumption–saving problem with i.i.d. income and no borrowing, the simplest buffer-stock model. The normalized buffer-stock model adds permanent shocks and income growth; here, the sequence within the stage is:

1. The individual arrives with assets `b`.
2. Income `y` is drawn from a lognormal distribution, giving the individual market resources `m = R*b + y`, where `R` is the gross return.
3. The individual chooses consumption `c`, subject to `0 < c ≤ m`.
4. The individual carries savings `a = m - c` into the next stage.

Stage utility is `𝑢(c) = c^(1-ρ)/(1-ρ)`, with constant relative risk aversion `ρ > 1`. The timing of the income draw determines what the individual knows at each perch.

### 1.1 Perches

#perch

A **[perch](../wiki/perch.md)** is a named node of the stage. At **arrival** the incoming state is given, before this stage’s shocks or actions. At **decision** the policy can depend only on what is known when the choice is made. At **continuation**, after the stage’s shocks and actions, the declared state is available to the next stage through its connection. Two perches can carry the same information.

In our example, step 1 is the arrival perch, where `b` is known. Steps 2 and 3 give the individual resources `m` at the decision perch, where consumption `c` is chosen, while step 4 is the continuation perch, where savings `a` are known.

The perch indices are `<` ($\prec$) for arrival, `>` ($\succ$) for continuation and `~` ($\sim$) for decision. A stage file usually omits the decision mark, and the package prints the mark of every perch, `𝑉∼` and `𝑐∼` at decision.

<a id="12-fields"></a>

### 1.2 Variables

#fields

In this example assets, market resources and savings are the **state variables** at arrival, decision and continuation. Consumption is the control at decision. The same symbol can denote a variable across individuals or its value for one individual, depending on the context.[^1]

A declaration gives a variable its **role** and **declared set**, the set in which its values lie. The roles are state, control, shock, value and [constraint multiplier](../Bellman-Sym/10-constraints.md). A sixth role, **auxiliary**, belongs to a variable sent backward that is no value function, such as age, and to a [local auxiliary variable](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md#5-variables-and-the-objects-of-a-stage), such as the candidate consumption that the endogenous grid method defines in a methods file ([Methodization](../Bellman-Sym/04-methodization.md) §5). Each variable has a perch except a shock, which belongs to a transition. Together with the stage equations, these types determine the [semantic graph](../wiki/semgraph.md).

The file writes value as `V[<]` at arrival, `V` at decision and `V[>]` at continuation. The value function at each perch gives value as a function of its state. Parameters such as `β` and `R` have their own declared sets and receive values at [parameterization](../wiki/calibration.md).

| Variable | Perch | Role | Declared set |
|---|---|---|---|
| `b`, assets | arrival | state | $\mathbb R_+$ |
| `y`, income | drawn between arrival and decision | shock (lognormal) | $\mathbb R_{++}$ |
| `m`, resources | decision | state | $\mathbb R_{++}$ |
| `c`, consumption | decision | control | $\mathbb R_{++}$ with `c ≤ m` |
| `a`, savings | continuation | state | $\mathbb R_+$ |
| `V[<]`, `V`, `V[>]` | arrival, decision, continuation | value | $\mathbb R$ |

### 1.3 Kernels

#kernels

The value functions at the three perches satisfy the Bellman equation

$$
V(m) = \max_{0 < c \le m}
\bigl\{u(c) + \beta V_{\succ}(m-c)\bigr\},
\qquad
V_{\prec}(b) = \mathbb E_y\bigl[V(Rb+y)\bigr],
$$

where $V_{\succ}$ is the continuation value function supplied to the stage. The conditions under which the maximum is attained and the expectation is finite are given in [Stages](../Bellman-Sym/01-stage.md) §4.

These equations combine maximization with four relations between variables at adjacent perches. Three are given by **kernels**, the pointwise functions used by the stage’s operations: two **laws of motion** and a **value aggregator**.

- The arrival law of motion, `m = R*b + y`, gives the decision state from arrival assets and realized income.
- The decision law of motion, `a = m - c`, gives the continuation state from resources and the consumption choice.
- The value aggregator, `V = 𝑢(c) + β*V[>]`, combines current utility with discounted continuation value.

The fourth relation, `V[<] = E_{y}(V)`, takes the expectation over income to obtain the arrival value from the decision value; its aggregator is the identity. The Bellman calculus denotes the two laws of motion by $g_{\prec}$ and $g_{\succ}$, and the value aggregator by $G$.

**The elements of a stage**

Together with the perches, variables and kernels described above, the buffer-stock stage declares its parameters, shock law and choice:

- Its **parameters** are `β` (the discount factor), `ρ` (relative risk aversion), `R` (the gross return), and `μ_y` and `σ_y` (the mean and standard deviation of log income). Each is declared with its set and receives a value at parameterization.
- Its **shock** is income `y`, declared with its lognormal distribution.
- Its **choice** is stated in the policy block as `c = argmax_{c}(𝑢(c) + β*V[>])`, with maximization over feasible consumption, `0 < c ≤ m`.

The stage file brings these declarations, variables and functions together and declares how the kernels combine with operations such as maximization and expectation. It states only the theoretical model, which elaborates as a **[symbolic stage](../wiki/symbolic_stage.md)**. Parameter values, methods and settings are attached afterwards to produce a **[specified stage](../wiki/specified_stage.md)** ([Core concepts](01-concepts.md) §3).

[^1]: Sussman, G. J. and Wisdom, J. (2014). *Structure and Interpretation of Classical Mechanics*, second edition, MIT Press, preface: “Symbols have ambiguous meanings that depend on context, and often even change within a given context.”