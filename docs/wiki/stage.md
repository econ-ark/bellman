---
title: Stage
slug: stage
description: A module of a Bellman problem with arrival, decision and continuation perches.
wiki_status: canonical
last_reviewed: '2026-09-07'
reviewed_by: Codex (Astra); source-checked
sources:
- docs/Bellman-Sym/01-stage.md
- docs/Bellman-Sym/03-field-equations.md
tags: []
audience: user
type: concept
---

# Stage

A **stage** is a module of a Bellman problem with three named nodes called [[perch|perches]]. Arrival receives the incoming state, decision supplies the information for a choice, and continuation provides the state for a connection. The stage declares the variables relevant there and the equations for state transitions, value calculations, and policy relations. Its source is a `.bl` **stage file** in [[sym|Bellman-SYM]], and in Python it is the [[elaborated_stage|elaborated stage]] that `elaborate_stage` of `bellman.stage` makes of the file.

<a id="a-consumption-example"></a>

## Consumption example

An individual begins with assets $b$, observes income $y$, and chooses consumption $c$ from resources $w=Rb+y$, leaving savings $a=w-c$. Arrival information precedes income, decision information includes observed income, and continuation information includes the consumption choice. Assume resources suffice for the consumption decision and savings suffice for continuation value; the individual’s history retains both assets and observed income, even when resources and savings suffice for the decisions.

For an admissible continuation function $W$, the objective is $Q(w,c)=u(c)+\beta W(w-c)$. A policy selects a feasible maximizer, and arrival value averages the resulting decision value over income. Existence of that maximizer, measurability, and finiteness of the expectation are assumptions to check. The [complete walkthrough](../Bellman-Sym/01-stage.md) states domains, a conditional distribution of income, and sufficient conditions.

A stage may take several variables from its continuation: its value, typed `!vlu`, and age, human wealth or a bound, typed `!aux`. Its backward equations compute variables for the preceding stage. A variable typed `!cnst` is constant across states of its perch; its supplied value may still differ between periods. The [variable entry](field.md) distinguishes a variable from its representing function.

<a id="a-stage-file-and-its-stage-occurrences"></a>

## Stage files and occurrences

A **stage occurrence** is one use of the stage file in a [[period]] at a particular position in the model: the file elaborated there, with its own three bindings. Its [[field|variables]], policy and numerical choices remain local to that occurrence. A parameter name declared by two stages of the same period, however, names one [[parameters|period parameter]] with one reconciled declaration and value; the same name in another period names another parameter. The construction gives each stage occurrence its own semgraph and specification, prints the file's declared name for every one, and records the position in the occurrence's provenance. A **stage version** is the stage occurrence as it stands after elaboration or after one of its bindings ([Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §6): each [layering step](../Bellman-Sym/API/stage/09-binding-verbs.md) returns a new stage version and leaves the stage it is applied to unchanged.

In a [modular model](../bellman-calculus/APPX-H-MODULARITY.md), repeated declarations share their operators and calibration sources. Their supplied inputs may differ, and methods and settings remain separate numerical choices. A stage occurrence's position is an address in the trellis, not an input to its equations.

The stage's [[semgraph|semgraph (semantic graph)]] retains its interpreted equations and definitions. Whole [[builder|builders]], named Bellman operations, and authored `!node` computations provide its inspection [[semgraph|grains]]. Scalar arithmetic inside a state transition or [[aggregation|value aggregator]] is not a further grain of that semgraph.

The [stage-equation tutorial](../Bellman-Sym/03-field-equations.md) develops consumption as a separate stage file, which can then be joined to discounting and portfolio choice through compatible [[connector|connectors]].
