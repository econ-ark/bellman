---
title: Perch and information set
slug: perch
description: The three named nodes of a stage and the information available at each.
wiki_status: canonical
last_reviewed: '2026-11-23'
reviewed_by: Codex (Astra); source-checked
sources:
- docs/Bellman-Sym/appendices/13-perch-tagging-rules.md
- docs/bellman-calculus/03-Stages and perches.md
tags: []
audience: user
type: concept
---

# Perch and information set

A **perch** is a named node of a [[stage]]. Each node has an associated information set describing what is known there. In a discussion of information, “at a perch” refers to this associated information set. The three nodes occur in arrival–decision–continuation order, abbreviated **ADC**.

- **Arrival** receives the incoming state before this stage’s shocks and actions.
- **Decision** carries the information on which the policy can depend. The policy must be measurable with respect to this information.
- **Continuation** follows this stage’s shocks and actions. Its declared continuation state is available for the connection to the next stage.

## Information and state coordinates

A value function **at a perch** is attached to that node. Its arguments are the state coordinates at the node. For example, a continuation value function can take savings as its argument. A policy at decision takes the decision state as its argument, so two individuals with the same decision state choose the same action under a fixed deterministic policy.

In a probabilistic model, a **sigma-algebra** describes which events can be distinguished with the available information. The individual’s observed history grows from arrival to decision to continuation, so the three information sets are nested: $\mathcal F_\prec\subseteq\mathcal F_\sim\subseteq\mathcal F_\succ$. Equality is possible when no new information arrives, and two perches with equal information sets remain distinct nodes of the stage: neither an equality of information sets nor an isomorphism of the chosen state representations identifies their roles. The current state can retain only part of that history. Representing a variable as a function of that state requires it to be measurable with respect to the information the state itself carries.

For example, beginning assets are known before an income draw. At decision, resources determine feasible consumption. Continuation savings are the state passed forward. The decision history includes both beginning assets and income. Their total need not identify either component. Thus the successive state coordinates need not retain all the information in the individual’s history. [Stages and perches](../bellman-calculus/03-Stages%20and%20perches.md)

## Written marks and declarations

The **perch type**, written `!arvl`, `!dcsn` or `!cntn`, is the perch at which a listing or a name stands, and it carries the meaning. The perch word of a side of a [block](../Bellman-Sym/01-stage.md#3-builder-blocks) header, or a perch word in a listing's own type, gives the perch type of each state and variable sent backward listed there ([Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §5, Step 2). A mark in the spelling of a name gives the perch type by a convention of spelling: `V[<]` names the value at the arrival perch and `V[>]` the value at the continuation perch, and names that differ in these marks name different variables. `V[~]` and the bare `V` name one variable, the decision value where its declaration and expression context establish that reading. For other bare names the declaration and the header listing determine the perch type.

A control retains its decision role when listed as an argument beside continuation inputs. A shock used by a transition is not thereby known at the input perch. Its conditional distribution, scope, and use determine which uncertainty is integrated out.

Perch marks do not invert transitions, infer missing state sufficiency, or make an unobserved shock observable. [[branch|Branch]] labels distinguish alternatives within the continuation interface; they do not add a fourth perch. [Perch tagging rules](../Bellman-Sym/appendices/13-perch-tagging-rules.md) gives the precise syntax and examples.
