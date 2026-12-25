---
title: Overview
tags:
  - bellman-sym
  - user-facing
status: Draft
related:
  - "[[01-stage]]"
  - "[[01-the-stage]]"
  - "[[06-period]]"
  - "[[07-trellis]]"
date: 2026-09-19
audience: user
type: overview
---

# Overview

> [!summary]
> The overview pages give an informal account of the written Bellman-SYM language and its semantics. We start by reviewing Project Bellman's core concepts and terminology, including the stage, its perches and its variables, and the trellis, a diagram of periods joined by connections. We then turn to how a stage file (a `.bl` file) is written, and to the project workflow. We also describe what elaboration builds from a stage file, how parameter values, methods and settings are attached to a stage, and the functions that represent the variables a stage defines.

> [!info]- Relationship with other documents
> **Used by** — [Stages](../Bellman-Sym/01-stage.md): the line-by-line reading of a stage file like the one used here; [Periods](../Bellman-Sym/06-period.md) and [Trellises](../Bellman-Sym/07-trellis.md): several stages and several periods.
> **See also** — [API](../Bellman-Sym/API/index.md): the constructed object in detail; [Factory API](../Bellman-Sym/API/factory/index.md): the loading and binding calls in full.
> **Formal account** — [Bellman calculus](../bellman-calculus/index.md): the mathematics the graphs represent; [Appendix C](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md): the rules that interpret equations as functions.

| Page                                             | Contents                                                                                                                                                                                                                                                          |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Core concepts](01-concepts.md)                  | Introduces the necessary ideas and terminology to use Bellman-SYM. We cover how a model is written as stages, periods and a trellis, what the stage files mean, how numerical code is built from that meaning, a step outside Bellman-SYM that the Rosetta stone supports, and what follows for the workflow. |
| [The stage](02-stage.md)                         | Using a running example, reviews the components of a stage: perches, variables and kernels.                                                                                                                                                                          |
| [The Bellman-SYM language](03-language.md)       | Shows how a stage is written in a stage file. We read the buffer-stock file and explain how its declarations, variables and functions are typed and how its blocks are written.                                                                                                                 |
| [Periods and trellis](04-periods-and-trellis.md) | Shows how connectors join stage files into periods, and periods into a trellis. We inspect a six-period reference variant from the repository's portfolio application.                                                                                                        |
| [Semantics](05-semantics.md)                     | Describes what elaboration builds from a stage file, on the buffer-stock stage: the table of definitions, the two initial diagrams and the two builders graphs, and how parameter values, methods and settings are then attached. |
| [Workflow](06-workflow.md)                       | Sets out the four steps of the workflow, and lists the files that make up a project and what each one states.                                                                                                                                                                                              |
| [Bellman Workbench](07-workbench.md)             | Describes the Workbench, the editor that shows a model file beside the semantic graph constructed from it, element by element. |
| [Variables, functions and evaluation](08-fields-evaluation-and-methods.md) | Explains which functions a block returns by name, how they can be evaluated and where a numerical method may be assigned. |

> [!note]- Key terminology
> | Term | Meaning |
> |---|---|
> | [Stage](../wiki/stage.md) | One self-contained decision problem, written as one stage file, a `.bl` file ([The stage](02-stage.md)). |
> | [Perch](../wiki/perch.md) | A named node of a stage with associated information. The three perches are arrival, decision and continuation ([The stage](02-stage.md) §1.1). |
> | [Variable](../wiki/field.md) | A name of the economic model with a role and a declared set: a state, a control, a value, a multiplier or an auxiliary variable at a perch, and a shock with its law, drawn on a transition. An auxiliary variable is a variable sent backward that is no value function, such as age, or a local auxiliary variable, a name that only a line of a block introduces, such as the candidate consumption of the endogenous grid method ([The stage](02-stage.md) §1.2). |
> | Policy | A function of the decision state that gives the control chosen at each state, such as consumption as a function of resources; the policy builder of a stage computes it ([Variables, functions and evaluation](08-fields-evaluation-and-methods.md)). |
> | Block | The unit that connects one perch to the next, forward or backward, with typed inputs, outputs and equations ([The Bellman-SYM language](03-language.md) §2.2). |
> | [Semgraph (semantic graph)](../wiki/semgraph.md) | What elaboration builds from the stage files: a typed table of every declaration and four graphs, two initial diagrams of the blocks and two builders graphs of the operators the blocks denote ([Semantics](05-semantics.md) §1). |
> | Elaboration | The step that reads the stage files and constructs the semgraph ([Workflow](06-workflow.md) §1; [The stage](../Bellman-Sym/API/stage/01-the-stage.md)). |
> | Specifying a stage | The three layering steps, [parameterization](../wiki/calibration.md), [methodization](../wiki/methodization.md) and [settingization](../wiki/settings.md), which attach parameter values, methods and settings to a stage, in that order ([Core concepts](01-concepts.md) §3; [The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md)). |
> | Initial diagram | The blocks of one direction with their declared inputs and outputs connected by wires of type `!object`; one diagram for each direction ([The initial diagrams](../Bellman-Sym/API/stage/02-initial.md)). |
> | Builders graph | The same blocks as the operators they denote, on function wires backward and on measure wires forward ([The builders graphs](../Bellman-Sym/API/stage/03-build.md)). |
> | Grain | How far a graph's builders are opened: at the builder grain, one box per block; at the primitive grain, each block opened into its primitive operators ([The builders graphs](../Bellman-Sym/API/stage/03-build.md) §4). |
> | [Builder](../wiki/builder.md) | The operator a block denotes; one box at the builder grain ([A builder](../Bellman-Sym/API/stage/04-builder.md)). |
> | [Connector](../wiki/connector.md) | A mapping that pairs a continuation output of one stage with an arrival input of another ([Periods and trellis](04-periods-and-trellis.md)). |
> | [Period](../wiki/period.md), [trellis](../wiki/trellis.md) | A period joins the stage occurrences of one horizon step; a trellis joins periods across time ([Core concepts](01-concepts.md) §2; [Periods and trellis](04-periods-and-trellis.md)). |
> | [Specified stage](../wiki/specified_stage.md) | A stage that has been elaborated and holds its parameters, its methods and its settings ([Core concepts](01-concepts.md) §3; [The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md)). |
