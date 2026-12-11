---
slug: calibration
title: Calibration
tags:
- parameters
- stage-lifecycle
wiki_status: canonical
last_reviewed: '2026-09-07'
reviewed_by: Codex (Astra); source-checked
sources:
- path: docs/Bellman-Sym/API/factory/stage-factory.md
  class: canonical
  date: '2026-09-07'
- path: docs/Bellman-Sym/API/factory/spec-factory.md
  class: canonical
  date: '2026-09-07'
audience: user
type: concept
---

# Calibration

A **calibration** supplies a value for each of the model's declared economic [[parameters]], and **parameterization** is the step that binds a calibration to a stage, the first of the three [layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md). A calibration is distinct from the [[settings]], which are numerical choices of the methods. Declaring risk aversion in a `.bl` [[stage|stage file]] fixes its name and its declared set; supplying a particular value calibrates that declaration. The parameter lines of a file together define one admissible set of parameter vectors, and each line adds one condition: a declaration adds that the parameter's value lies in its declared set, which may name other parameters, as `Γ : (0, R)` does, and the definition of a [[parameters|derived parameter]] adds that its formula has a value in the set the definition declares, which is `ℝ` where it declares none. The values a calibration supplies are one vector of that set ([Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §4).

For one stage the call is `stage.bind(calibration_source)`, with a source path or mapping; `calibrate_trellis(elaborated, syntactic)` binds, at every position of a [[trellis]], the calibration the [[trellis|syntactic trellis]] holds there. Parameterization requires a value for every declared parameter and refuses a value for a [[parameters|derived parameter]]. It judges the values in three parts. First it judges each declared value against the parameter's declared set and refuses a value outside it. Second it evaluates each derived parameter's definition at the declared values, and refuses a definition that has no value there. Third, at the declared and the derived values together, it judges each derived parameter's value against the set its definition declares, and every membership the first part left undecided, such as that of a set that names a derived parameter, and again refuses a value outside its set. Where the three parts do not decide a membership, as for a parameter declared on a set whose bound holds an expectation over a shock `y`, `(0, E_{y}(y))`, the value is bound and `stage.obligations()` lists the membership as a condition that stays required ([The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md) §2). The checks of distributions and supports follow, and read the derived values as well. On a `MakeStage`, the object holding one stage through its levels, the call is the first [layering step](../Bellman-Sym/API/stage/09-binding-verbs.md): it keeps the [[stage|stage version]] holding the values, with the mapping among its bindings, as the parameterized [level](../Bellman-Sym/API/stage/09-binding-verbs.md) and changes no level, while the same call on a level returns that stage version and leaves the stage it is called on unchanged; `stage.par["ρ"]` then answers the parameter's record, whose `value` is the number bound. Parameter names remain symbolic in retained equations. Additional shared-source keys can remain in the mapping without creating new declarations. In a trellis, a parameter name two stages of one [[period]] declare is one [[parameters|parameter]] of the period: `calibrate_trellis` supplies it once, from the sources of the stages that declare it, and refuses two sources that give it two values or a value outside a declaring stage's set ([The trellis factory](../Bellman-Sym/API/factory/trellis-factory.md) §4).

The three layering steps of a stage are taken in the order parameterization, [[methodization]], settingization, each once, which is also the order of the trellis factory. A stage refuses a second calibration, and other values are bound on a new `MakeStage` ([The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md) §1.2). `calibrate_trellis` applied again returns a new trellis whose stage occurrences hold the new values, and leaves the earlier trellis as it was. A refused calibration returns no stage, and the [[stage|stage version]] it was called on keeps its earlier values. A subsequent connection report on that earlier trellis reads the values it still holds, not values from the refused request. See [[specified_stage|specified stage]] for the complete lifecycle.

In a [modular model](../bellman-calculus/APPX-H-MODULARITY.md), repeated declarations share their operators and calibration sources. Their supplied inputs may differ, and methods and settings remain separate numerical choices. A stage occurrence's position is an address in the trellis, not an input to its equations. The recipe may nevertheless select different calibration sources by position; the package accepts such models without asserting modularity.

A recipe can combine baseline and overriding parameter sources before any stage is bound: the syntactic trellis holds the merged mappings, and `calibrate_trellis` binds them. The merge and parent-source rules are those of the [[wiki/spec_factory|specification factory]]. Merging source mappings does not itself validate stage mathematics or produce a numerical solution. A calibrated stage still needs the applicable analytic assumptions, compatible methods and continuation data.

See [Stage functions](../Bellman-Sym/API/factory/stage-factory.md) and [Recipe functions](../Bellman-Sym/API/factory/spec-factory.md).
