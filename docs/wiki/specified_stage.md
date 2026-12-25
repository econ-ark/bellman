---
slug: specified_stage
title: Specified stage
tags:
- stage-lifecycle
- stage
wiki_status: canonical
last_reviewed: '2026-09-07'
reviewed_by: Codex (Astra); source-checked
sources:
- path: docs/Bellman-Sym/API/factory/stage-factory.md
  class: canonical
  date: '2026-09-07'
- path: docs/Bellman-Sym/API/factory/index.md
  class: canonical
  date: '2026-09-07'
audience: user
type: concept
---

# Specified stage

A **specified stage** is a constructed [[stage]] with its parameter values, its methods and its numerical settings supplied, the version that [Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §6 lists as configured. The name distinguishes the resulting [[stage|stage occurrence]] from the [[wiki/spec_factory|recipe]] and partial source mappings used to prepare them. It is not a synonym for a solved model or a callable numerical implementation.

## Specification order

A stage takes three **layers** after its stage file is read: the values of its parameters, its numerical methods and the settings that those methods read. A **layering step** binds one layer, by one call `stage.bind(source)`, which reads from the source the layer that the source holds ([The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md)). For one stage, the examples make the stage by [`Stage(load_stage(path))`](../Bellman-Sym/API/stage/01-the-stage.md#1-making-a-stage), which elaborates it, and take the three layering steps in their order:

```text
elaboration → parameterization → methodization → settingization
```

**Parameterization** requires a value for every declared parameter and refuses values at which it finds a condition of the parameter lines or of the definitions of [[parameters|derived parameters]] to fail ([[calibration]]). **Methodization** reads the stage's methods files: the methods, grids and handlers they type and the lines they add ([[methodization]]). **Settingization** values the settings those files declare and checks each value against its declared set and the methods that read it, so it follows methodization ([[settings]]). Each step keeps the [[stage|stage version]] holding its binding as the next [level](../Bellman-Sym/API/stage/09-binding-verbs.md) of the stage, under the one name, and changes no level; the steps are taken once each, and the settingized level is the specified stage ([The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md) §1). Each level is an `ElaboratedStage`, on which the same call returns a new stage version, in the same order ([The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md) §1.4).

The trellis factory uses the same order. Its four stopping points, the trellis that `elaborate_trellis` returns and the trellis after each verb, are the results of the four calls: `elaborate_trellis`, then `calibrate_trellis`, `methodize_trellis` and `configure_trellis`, each reading its mapping from the [[trellis|syntactic trellis]] given as its second argument. Each layering step with its source held fixed is a **binding map**, written $\mathcal C_c$, $M_m$ and $K_s$ in [Appendix G](../bellman-calculus/APPX-G-FUNCTIONAL-PROGRAMMING.md) §7, so that a specified stage is $K_s\,M_m\,\mathcal C_c(S)$.

## Meaning and numerical execution

A method word typed without a handler leaves the routine unspecified even when the required mappings exist. Numerical use additionally needs compatible [[handler|handlers]], representations, supplied data for every variable that the stage takes in at continuation, feasible boundary treatment and accuracy checks. The user supplies terminal data at realization; the trellis file holds none. Analytic assumptions are not supplied by settings or calibration.

The [[wiki/spec_factory|specification factory]] resolves inputs to these operations; the syntactic trellis it returns is a dictionary of bindings, not the stage's mathematical graph. The entries [[symbolic_stage|symbolic stage]], [[methodization]], [[settings]], [[calibration]] and [[parameters]] explain the individual concepts. Exact signatures and the behavior at the tasks are in [Stage functions](../Bellman-Sym/API/factory/stage-factory.md).
