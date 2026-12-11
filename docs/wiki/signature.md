---
slug: signature
title: Signature
tags:
- foundations
- type
wiki_status: canonical
last_reviewed: '2026-11-23'
reviewed_by: Codex (Astra); source-checked
sources:
- path: docs/bellman-calculus/APPX-D-KINDS-AND-SORTS.md
  class: canonical
  date: '2026-11-11'
- path: docs/bellman-calculus/11-abstract-grammar.md
  class: canonical
  date: '2026-09-07'
- path: docs/bellman-calculus/APPX-C-STAGE-TERM.md
  class: canonical
  date: '2026-09-07'
- reference: "Goguen, J. A., Thatcher, J. W., Wagner, E. G. and Wright, J. B. (1977). Initial Algebra Semantics and Continuous Algebras. Journal of the ACM 24(1): 68–95. §2, p. 70."
  class: external
  date: '2026-09-07'
audience: user
type: concept
---

# Signature

A **signature** names [[sort|sorts]] and operations. Each operation symbol has a [[rank]], its ordered input sorts and its output sort. An interpretation assigns a set to each sort and a map from the product of the input sets to the output set for each operation. See [Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §3.

Goguen, Thatcher, Wagner and Wright (1977), *Initial Algebra Semantics and Continuous Algebras*, §2, p. 70, call the pair of the input sorts and the output sort the symbol's *type*. They reserve *rank* for the number of inputs. The entry [[rank]] gives the convention used here.

<a id="builder-signatures-and-mathematical-signatures"></a>

## Builder signatures

A [block header](../Bellman-Sym/01-stage.md#3-builder-blocks) names the inputs and outputs of the written equations and assigns them sets, roles and [[perch]] types. The [[builder]] constructed from those equations acts on functions or measures. Its signature gives the types of its input and output [[semgraph|wires]]. The record returned by `signature()` has `inputs` and `outputs`. After a method is bound, `components` also records any methods or grids attached to the builder itself. See [A builder](../Bellman-Sym/API/stage/04-builder.md).

In the [buffer-stock model](../examples/buffer-stock/buffer_stock.md), `stage.builder["cntn_to_dcsn"].signature()` lists two functions at continuation and two at decision. At each perch one represents value and the other minimum human wealth, a constant. The block header also lists consumption. A supplied consumption policy fixes consumption at each decision state, so the builder needs no separate control or policy wire. Market resources are the argument of the decision value function and are omitted from the backward header. See [Appendix C, rule R1](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md#r1-blocks-and-their-headers).

The **mathematical signature** of the continuation value function names its state coordinate and the declared sets for its argument and result. With `value = stage.cntn["V"]`, `value.func.math` displays `𝑉≻ : (a : Xa) → ℝ`, the continuation value function from savings `a` to the real line; the signature names each argument in its declared set. The model requires a finite continuation value at feasible savings, strictly above the borrowing limit $-h_{\min}^{\succ}$. The **numerical signature** of a supplied implementation describes the argument types and shapes it accepts and the results it returns. For instance, an implementation may also accept an array of savings levels and return an array with one value per entry. See [Variables and functions](../Bellman-Sym/API/stage/01a-variables-and-functions.md).

## Signatures of a stage

The **state signature** of a [[stage]] names the state spaces of its perches and the transitions between them. Each transition has a [[operator#Kernels|law of motion]] and a shock law. The decision transition has an index $(E,\pi)$, a measurable set of decision states and a measurable rule on it which takes the transition into the continuation state space almost surely. For a supplied continuation tuple, such an index is a stage policy when its domain is the admissible decision set and its choice value exceeds $-\infty$ throughout that set. See [Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md#6-the-operators-of-a-stage) §6.

The **operator signature** names two sorts at each perch, one for tuples of representing functions and one for measures on the state space, and a sort for policies. Its operations comprise the backward and forward builders on each transition, the policy builder and evaluation at the selected policy. A builder's typed inputs and outputs give the rank of its operation symbol.

A **term** in the indexed transition graph is a path, possibly empty, whose successive edges have matching state sorts. In the free category on this graph the sorts are objects, the paths are arrows and composition joins matching paths. Their interpretations compose on the domains where the successive operations are defined. [The stage term](../bellman-calculus/APPX-C-STAGE-TERM.md) gives the formal account. The syntax of stage files is specified in [Abstract grammar](../bellman-calculus/11-abstract-grammar.md).

Matching inputs and outputs permits composition at the level of types. Evaluating an expectation requires integrability, and selecting an optimal policy requires an attained maximum and a measurable selection. A numerical method has its own conditions of applicability, described under [[methodization|methodization]]. See [[sort]], [[syntax]] and [[expression]].
