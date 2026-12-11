---
title: Variables, functions and evaluation
tags:
  - bellman-sym
  - user-facing
  - field
  - semantics
  - methodization
status: Draft
related:
  - "[[02-stage]]"
  - "[[04-methodization]]"
  - "[[14-appendix-c-syntax-to-semantics]]"
date: 2026-09-21
audience: user
type: overview
---

<a id="fields-evaluation-and-methods"></a>

# Variables, functions and evaluation

> [!summary]
> Consumption is an economic variable. A consumption policy represents it as a function of the resources available at the decision. An individual with resources $m_i$ consumes $c(m_i)$. This page explains which functions a block returns by name, what evaluation does, and where a numerical method can approximate a function.

> [!info]- Relationship with other documents
> **Builds on** — [The stage](02-stage.md): perches, variables and blocks.
> **Formal account** — [From source to semantics](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md): the interpretation of stage equations at a policy.
> **Used by** — [Methodization](../Bellman-Sym/04-methodization.md): how a methods file names a place of the stage.

We use the consumption stage `applications/portfolio-choice/declaration/stages/cons/cons.bl`. The decision state $\mathrm m_d$, cash on hand, lies in $\mathsf X_m = \mathbb R_{++}$, and saving $\mathrm a$ lies in $\mathsf X_a = \mathbb R_+$. A consumption value $\mathrm c$ is feasible at $\mathrm m_d$ when $\mathrm c \in \Gamma(\mathrm m_d) = (0, \mathrm m_d]$. The law of motion is $g_\succ(\mathrm m_d, \mathrm c) = \mathrm m_d - \mathrm c$, utility is $u$, and the continuation value function is $V_\succ : \mathsf X_a \to [-\infty, \infty)$. A policy is a measurable function $c : \mathsf X_m \to \mathbb R_{++}$ with $c(\mathrm m_d) \in \Gamma(\mathrm m_d)$ for every $\mathrm m_d$. Roman $\mathrm c$ is a consumption value and italic $c$ is a policy.

## 1 A value function at a policy

The block `cntn_to_dcsn` holds the line `V = 𝑢(c) + V[>]`. The equation relates current utility and continuation value to decision value. The line holds no discount factor: in this model a separate stage, `disc`, applies it, `V = β*V[>]`. At a policy $c$, consumption is $c(\mathrm m_d)$ and saving is $\mathrm m_d - c(\mathrm m_d)$, so the line defines the decision value function

$$V(\mathrm m_d) = u(c(\mathrm m_d)) + V_\succ(\mathrm m_d - c(\mathrm m_d)) \qquad (\mathrm m_d \in \mathsf X_m).$$

The function $V$ has the single argument $\mathrm m_d$, and the policy is no argument of it. The policy enters wherever the control appears, in the reward and in the law of motion alike, and we write the two at the policy as

$$G_{\succ, c}(\mathrm m_d, \mathrm w) = u(c(\mathrm m_d)) + \mathrm w, \qquad g_{\succ, c}(\mathrm m_d) = g_\succ(\mathrm m_d, c(\mathrm m_d)),$$

so that $V(\mathrm m_d) = G_{\succ, c}\big(\mathrm m_d, (V_\succ \circ g_{\succ, c})(\mathrm m_d)\big)$. The convention follows Sargent and Stachurski, who set $r_\sigma(x) = r(x, \sigma(x))$ and $P_\sigma(x, x') = P(x, \sigma(x), x')$, and their policy operator is $(T_\sigma v)(x) = r(x, \sigma(x)) + \beta \sum_{x'} v(x') P(x, \sigma(x), x')$, a function of the state alone; Hernández-Lerma et al. abbreviate $c(x, f(x))$ and $F(x, f(x))$ to $c(x, f)$ and $F(x, f)$.

A function of the state and a consumption value together, $(\mathrm m_d, \mathrm c) \mapsto u(\mathrm c) + V_\succ(g_\succ(\mathrm m_d, \mathrm c))$, is needed in one place only: inside a maximization, where $\mathrm c$ is the variable that the maximization ranges over. The line `c = argmax_{cp : Γ(m_d)}(𝑢(cp) + V[>])` of the policy block is such a place. A policy found by inverting an Euler equation forms no such function.

<a id="2-which-fields-are-evaluated"></a>

## 2 Named functions

The **header** of a block is its bracketed first line, which lists the block's inputs and outputs with their perches. A backward or policy builder returns a function by name in two cases.

1. The name is an output in the block header. The header `[id=cntn_to_dcsn, (V[>], c) : !cntn -> (V) : !dcsn]`, written here without its types, returns $V$; a derivative line of the block, `D_{m_d}V = 𝑑𝑢(c)`, states the derivative of that value in the decision coordinate without declaring another output. The policy block returns the consumption policy $c$. The value input of the header, $V_\succ$, is evaluated by the stage that follows. The control `c`, which the header also lists, is the coordinate in which the block's lines are written and no input wire of the block ([Semantics](05-semantics.md) §3); the policy that stands in its place is evaluated by the policy block.
2. The name is on the left side of a line marked `!node`. In `applications/smooth-ambiguity-savings/declaration/stages/sa_savings/sa_savings.bl` the line `CE = E_{Ψ}(V[>]^(1-γ))^(1/(1-γ)) :: [id=risk_ce, !node]` returns the certainty equivalent $CE$.

For an unmarked intermediate line such as `W = β*V[>]`, the expression of $W$ is substituted wherever $W$ is used, and the stage returns no function under that name. A block defines a symbol once.

## 3 Evaluation

**Evaluation** takes the defining expression for a named output, such as $x \mapsto f(g(h(x, l(x))))$, and returns a function $p$ with $p(x)$ equal to the expression at every $x$. In the exact mathematics $p$ is the expression computed at each $x$, and evaluation changes nothing. Numerically, $p$ may be an approximation, such as an interpolant of the expression's values on a grid. The approximation is a different function, with mathematics of its own, which the stage does not describe: the stage records the method, its options and what it requires.

<a id="4-where-a-method-stands"></a>

## 4 The place of a method

A methods file, the `.bl` file beside the stage file that the package reads with it, types numerical methods at places of the stage ([Methodization](../Bellman-Sym/04-methodization.md)). The smooth-ambiguity savings stage's file, `applications/smooth-ambiguity-savings/declaration/stages/sa_savings/methods.bl`, writes among its entries, in the bracket of its block `cntn_to_dcsn`:

```bl
    | risk_ce.E_Ψ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes)
```

```bl
    | risk_ce.evaluate.method : !Linear
    | risk_ce.evaluate.grid : !Cartesian(m_d=(m_min, m_max, n_m), ν=E_ν)
```

A method that computes an operation stands on the operator. Gauss–Hermite quadrature is a rule for one integral against a normal or lognormal distribution, and `risk_ce.E_Ψ` names the expectation in the line `risk_ce`. A method that stores a function stands where a function has a name: `!Linear` holds $CE$ by its values on a grid and reads it between them by linear interpolation, and `risk_ce.evaluate` names the Evaluation of the line that returns $CE$. The grid is the place's own entry, `!Cartesian`, a product of one set of points per coordinate: the resources `m_d` from a lower bound to an upper bound with a count, the three names declared settings, and the ambiguity coordinate `ν` on the quadrature nodes of the expectation `E_ν`. A method of one kind is refused at a place of the other. Quadrature says how the expectation inside the line is computed and says nothing about how $CE$ is held, so the package refuses it on the line itself. An entry `risk_ce.method : !gauss_hermite(n_Ψ=n_Ψ_nodes)` in that bracket is refused under the rule `method-admission`, and the refusal names the line of the methods file and says: “the entry `cntn_to_dcsn.risk_ce.method : !gauss_hermite(n_Ψ=n_Ψ_nodes)` types `cntn_to_dcsn.risk_ce`, a place of the kind node, with `!gauss_hermite`, whose row of the catalogue admits operator E; write the word at a place of a kind it admits, or a word that admits this place”.

A keyword argument a method requires is written beside its word, its value the name of a declared setting, and [settingization](../Bellman-Sym/API/stage/09-binding-verbs.md) refuses a value outside the setting's declared set.

The places a stage admits are its own answer, `stage.places()`, with the kind of each. A method for storing a function can be assigned to a named intermediate result, a declared function or a builder’s output. For a builder’s output, it stands at the [Evaluation](../Bellman-Sym/reference/operations.md#evaluation) that closes the builder, which the methods file names by the builder's id: `policy.evaluate` for the policy function, and `cntn_to_dcsn.evaluate` for a value function and the derivative of it that a derivative line states together, or `cntn_to_dcsn.evaluate[V]` and `cntn_to_dcsn.evaluate[D_{m_d}V]` for each apart. A method that computes an operation admits the operator. A function that the file does not name, such as $V_\succ \circ g_\succ$, is no place at all: an author who wants it stored writes it on a line of its own and marks the line `!node`.

## References

Hernández-Lerma, O., Laura-Guarachi, L. R., Mendoza-Palacios, S. and González-Sánchez, D. (2022). *An Introduction to Optimal Control Theory: The Dynamic Programming Approach*. Springer. Remark 2.19.

Sargent, T. J. and Stachurski, J. (2025). *Dynamic Programming, Volume II: General States*. Chapter 1, equations (1.16) and (1.18).
