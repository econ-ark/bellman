---
title: Variable
slug: field
description: The economic variable, its representing function, its value for an individual and the historical term field.
wiki_status: budding
last_reviewed: '2026-11-23'
reviewed_by: "AAS session, 12 September 2026 (calculus and Stokey and Lucas); Codex, 23 November 2026 (terminology)"
sources:
- docs/bellman-calculus/04-fields, functions and types.md
- docs/bellman-calculus/03-Stages and perches.md
- docs/bellman-calculus/APPX-D-KINDS-AND-SORTS.md
- docs/bellman-calculus/08-periods-and-trellis.md
- docs/Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md
- docs/Bellman-Sym/appendices/13-perch-tagging-rules.md
- docs/Bellman-Sym/01-stage.md
- "Stokey, N. L. and Lucas, R. E., Jr., with Prescott, E. C. (1989). Recursive Methods in Economic Dynamics. Harvard University Press. Chapter 9, §9.1."
tags:
- field
- semantics
- foundations
audience: user
type: concept
---

<a id="field"></a>

# Variable

Market resources, consumption and savings are economic **variables**. A [[stage]] declares a variable’s set of possible values and its role. Resources are a state at decision, consumption is a control, and savings are a state at continuation. A shock such as income is drawn on a transition. [The buffer-stock stage](../overview/03-language.md)

<a id="1-what-the-word-replaces"></a>
<a id="1-the-word-variable"></a>
<a id="4-what-the-word-buys"></a>
<a id="4-consequences"></a>

## Population variables and representing functions

In a compatible realization, a *population variable* is a random variable on the underlying population space. The information available to an individual grows from arrival through decision to continuation. A variable at a [[perch]] is measurable with respect to that history. It admits a **representing function** of the current state when the state contains the information needed for the variable. [Stages and perches](../bellman-calculus/03-Stages%20and%20perches.md#3-an-information-view)

For example, $v_\succ(a)$ gives continuation value at savings $a$. If individual $i$ has savings $a_i$, that individual’s value is $\mathrm V_{\succ,i}=v_\succ(a_i)$, almost surely under the population law. The stage exposes the function at `stage.cntn["V"].func` and the population variable at `stage.cntn["V"].var`. A simulation supplies observations from a particular population. [Variables and functions](../Bellman-Sym/API/stage/01a-variables-and-functions.md)

<a id="5-classification"></a>

## Declarations and diagram types

A declaration names a state, control, value, auxiliary variable, shock or constraint multiplier. Its name is local to a stage occurrence. For example, a [[connector]] can pair an outgoing state with the next stage’s incoming state even when their names differ. A variable typed `!cnst`, such as supplied age, is constant across states of its perch. [Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md#5-variables-and-the-objects-of-a-stage)

In an initial diagram, a wire of type `!object` identifies a declaration. Its population interpretation has type `!var`. A backward value builder acts on representing functions (`!function`). A forward builder updates individual states and propagates their joint measure (`!measure`). [Semgraph](semgraph.md)

<a id="2-why-the-word-is-field"></a>
<a id="2-the-word-field"></a>
<a id="3-two-senses-the-word-does-not-have"></a>
<a id="3-other-meanings"></a>

## Historical terminology

Earlier documentation used *field* for a stage declaration. The spelling survives in the stored kind of an initial wire. The economic distinction concerns what the individual knows. Stokey and Lucas define a plan by its initial choice and subsequent choices measurable with respect to the observed shock history. A Markov policy expresses the choice using the current state (*Recursive Methods in Economic Dynamics*, 1989, §9.1, pp. 242–243). [Perch tagging rules](../Bellman-Sym/appendices/13-perch-tagging-rules.md)
