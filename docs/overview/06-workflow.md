---
title: Workflow
tags:
  - bellman-sym
  - user-facing
  - workflow
status: Draft
related:
  - "[[04-methodization]]"
  - "[[08-bellman-factory]]"
date: 2026-09-19
audience: user
type: overview
---

# Workflow

> [!summary]
> Project Bellman's workflow has four steps, from writing the stages to realizing them as code. We set out each step and the call that performs it, and then list the files that make up a project and what each one states. A numerical grid belongs to the methods file and its settings, not to the stage file, because it approximates a function on the domain that the stage file declares. The loaders read each file at the path written for it, and the repository's model folders keep their files in one layout.

## 1 The four steps

| Step | Description | Implemented by |
| --- | --- | --- |
| **Writing the stages** | Write a dynamic problem as stages, and join stages into [periods](../wiki/period.md) and periods into a [trellis](../wiki/trellis.md) ([The stage](02-stage.md), [the language](03-language.md), [periods and trellis](04-periods-and-trellis.md)). | One stage file per stage, and either a Python dictionary that arranges the stages into periods and the periods into a trellis, built one period at a time with `bellman.trellis.accrete`, or a period template, a trellis file and a recipe in a registry ([The Bellman factory](../Bellman-Sym/08-bellman-factory.md)). |
| **Elaboration** | Bellman-SYM reads the stage files and constructs a semantic graph for one stage file, or for every stage occurrence of the trellis ([The stage](../Bellman-Sym/API/stage/01-the-stage.md)). | `bellman.stage.load_stage` and `bellman.stage.elaborate_stage` for one stage file; `bellman.trellis.load_trellis` or `bellman.trellis.load_recipe`, then `bellman.trellis.elaborate_trellis`, for a trellis |
| **Specifying the stages** | For one stage, supply [parameter values](../wiki/calibration.md), attach [numerical methods](../wiki/methodization.md) and supply the [settings](../wiki/settings.md) of those methods, in that order, which the trellis factory also follows ([The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md)). | `bellman.stage.MakeStage` and its three [layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md), each one call `stage.bind(source)`, for one stage; `bellman.trellis.calibrate_trellis`, `bellman.trellis.methodize_trellis` and `bellman.trellis.configure_trellis` for a trellis, each given the dictionary of records it binds with; or the single call `bellman.trellis.assemble_trellis(directory, recipe)` for a registry and its recipe |
| **Realization** | A [numerical routine](../wiki/handler.md) is supplied for each operator, and the routines together perform, for example, value iteration, policy iteration or simulation. | Code that you write, or a toolkit recorded in the Rosetta stone. |

For one stage, `MakeStage(load_stage(path))` holds the stage under one name through its four [levels](../Bellman-Sym/API/stage/09-binding-verbs.md), declared, parameterized, methodized and settingized, and each of its three layering steps keeps the next level and changes no level; each trellis verb returns a new trellis and leaves the trellis it is given unchanged. Realization lies outside Bellman-SYM.

## 2 Structuring a project

| File or source | Contents |
|---|---|
| Stage files (`.bl`) | Declarations, functions, shock laws and equations. |
| Period YAML | Which stage occurrences a period contains and the connectors between them. |
| Trellis YAML, or a trellis assembled in Python as in [Periods and trellis](04-periods-and-trellis.md) | Which periods the model has, each written out or a period template repeated, and which outputs supply the next period’s inputs. |
| Methods file (`methods.bl` beside the stage file) | The methods, grids and handlers typed at the places of the stage, the lines a solution method brings, and the settings they read, declared with their sets. |
| Settings YAML | Numerical options, among them the bounds and numbers of points of the approximation grids. |
| Calibration YAML | Economic parameter values. |
| Recipe YAML (`spec.yml`) | The path of the trellis file and of each stage's file, from the recipe's folder; for each stage and each of the three kinds, the ordered files and slots that supply it, and the periods a file or a stage applies to. |

Recipe ranges select calibration, methods and settings by position, and `periods: [lo, hi]` restricts a stage's occurrences. A [modular model](../bellman-calculus/APPX-H-MODULARITY.md) does not select calibration by position: it keeps the calibration sources of each repeated declaration fixed, receives age through the connections between stages, and reads a fixed age profile at that age. Methods and settings may differ between occurrences.

A finite grid approximates a function on its mathematical domain; it does not replace the domain declared in the stage file.

The files above are kept in a registry, which in a model folder is its subfolder `declaration/`, and one call reads them. `load_recipe(directory, recipe)` of `bellman.trellis` reads the registry through its recipe and returns the [syntactic trellis](../wiki/trellis.md), the model as written: a dictionary of records, in which every adjustment is made, a value that differs by period among them. `elaborate_trellis` and the three trellis verbs, which `bellman.trellis` also holds, then construct the trellis and bind it, and `assemble_trellis(directory, recipe)` of the same module returns in one call the trellis those calls make. A fill, a dictionary passed by keyword to a slot of the recipe, changes parameter values or settings without editing a file, and only the stages whose mapping changed are bound again. [The Bellman factory](../Bellman-Sym/08-bellman-factory.md) is the route through these calls on the durables model, and the [factory API](../Bellman-Sym/API/factory/index.md) lists them. #spec_factory

> [!important] The layout of a model folder
> #syntax-rules #bellman-sym
>
> A model folder keeps every file the language reads in its subfolder `declaration/`, the registry from which its recipe's paths are read, and gives each stage a folder there that holds the stage file, its methods file and its note; Bellman Workbench reads the model from `declaration/`. The loaders themselves require no layout, since they read the paths a recipe or a trellis file writes, and placing the files in one folder does not choose a horizon, connect stages or solve a model. [Model directory layout](../Bellman-Sym/reference/model-directory-layout.md) states the layout and its rules.
