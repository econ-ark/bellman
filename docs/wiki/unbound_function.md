---
slug: unbound_function
title: Unbound function
tags:
- syntax
- stage
description: The name of a function that a stage file calls and that neither a file of the stage nor the package defines. The card of a declared function whose formula depends on the name prints it with the word `unbound`, and the package evaluates nothing that calls it.
wiki_status: canonical
last_reviewed: '2026-12-25'
reviewed_by: Claude (Fable), session of 24 December 2026; checked against the cards, the diagnostics and the refusals that the package prints
sources:
- path: docs/Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md
  class: canonical
  date: '2026-12-24'
- path: docs/Bellman-Sym/API/stage/01-the-stage.md
  class: canonical
  date: '2026-12-24'
- path: docs/Bellman-Sym/reference/forms.md
  class: canonical
  date: '2026-12-24'
- path: docs/Bellman-Sym/reference/refusals.md
  class: canonical
  date: '2026-12-24'
audience: user
type: concept
---

# Unbound function

An **unbound function** is the name of a function that a [[stage|stage file]] calls and that has no definition: no file of the stage defines the name, and the package holds no definition of it. An author writes such a call where the model takes a function as given and its formula is not yet written, as in this line of a stage file:

```bl
f(x : ℝ₊) := f_sym(x)
```

The line declares the function `f` on the set `ℝ₊`. Its formula calls `f_sym`, which is the unbound function. The package holds a definition of `exp`, `log`, `sqrt`, `abs`, `max` and `min` ([Expression forms](../Bellman-Sym/reference/forms.md) §1), so these six names are no unbound functions. A misspelled name is an unbound function, and so is `cosh`, of which the package holds no definition. Two operators of the language, `evaluate` and `upper_env`, are no unbound functions, and neither is a name that stands as the whole law of a shock, as `Invariant` does in `y_n ~ Invariant(P_y, y_grid)` ([Shock distributions](../Bellman-Sym/reference/laws.md) §3.2). `stage.diagnostics()` lists none of these names under `external_calls`, and the card that holds one prints the mark `UNRESOLVED[…; mathematical definition]` in its place.

## Card of the declared function

The package keeps the call as the file writes it. The card of `f`, which `stage.definitions[identity].math` answers at the identity of `f` ([The definitions table](../Bellman-Sym/API/stage/08-definitions.md) §3), names the unbound function after the rule of `f`:

```text
𝑓  : (x : ℝ₊),  x ↦ 𝑓_sym(x),  𝑓_sym unbound
```

The row gives the arguments of `f` in their sets, then the rule of `f`, then each unbound function on which the rule depends, with the word `unbound`. The row gives no set of values, because the package computes the set of values of a declared function from its formula. A rule depends on each unbound function that it calls, and on each unbound function on which a declared function that it calls depends. Beside the line above, the card of `h(x : ℝ₊) := 2*f(x) + 1` therefore prints `ℎ  : (x : ℝ₊),  x ↦ 2 · 𝑓(x) + 1,  𝑓_sym unbound`. The card of a correspondence whose formula calls an unbound function names it in the same way. `unbound` is also the word that `stage.par` prints for a [[parameters|parameter]] without a value ([Parameters and settings](../Bellman-Sym/API/stage/06-par-and-settings.md) §1).

## Computations and refusals

A stage whose formulas call an unbound function is complete as a diagram. The package [[elaborated_stage|elaborates]] the stage, constructs both of its [[semgraph|builders graphs]] and prints every card. The card of a [[builder]] prints a call of `f` as the file writes it: the line `B = f(c)` of a block prints as `𝐵∼(m) = 𝑓(𝑐∼(m))`. The three [layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md) admit the stage. [`stage.diagnostics()`](../Bellman-Sym/API/stage/01-the-stage.md) lists the call of `f_sym` under `external_calls` and answers `False` under `ready_for_interpretation`, and `stage.obligations()` lists a condition on the result of `f_sym`.

The package evaluates nothing that calls an unbound function. The function `func` of a [[operator#Kernels|kernel]] whose formula reaches the call is refused under the rule [`kernel-form`](../Bellman-Sym/reference/refusals.md#kernel-form). The message of the refusal names the unbound function, and ends with the remedy:

```text
the call f_sym(x) of the unbound function f_sym
write the formula of f_sym in the stage file, or read the kernel at its math
```

The entry `f.method : !closed_form` of a methods file ([Method types](../Bellman-Sym/reference/methods.md#closed-form) §2.7) is refused under the rule [`representation-source`](../Bellman-Sym/reference/refusals.md#representation-source), because the formula of `f` names the unbound function `f_sym`.

A call of an unbound function may also stand directly in a line of a block, or inside the law of a shock. The package admits both, and the card of the builder or of the law prints the mark `UNRESOLVED[f_sym; mathematical definition]` in place of the call.

## Place of the formula

The stage file is the place of the formula of an unbound function. The author either replaces the call by the formula, `f(x : ℝ₊) := x^2`, or declares the called name with its formula, `f_sym(x : ℝ₊) := x^2`. The card of `f` then prints its set of values and no word `unbound`, `stage.diagnostics()` lists no external call of the name, and `func` evaluates the kernels that call `f`.
