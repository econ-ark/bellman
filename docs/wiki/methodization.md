---
slug: methodization
title: Methodization
tags:
- method
- methodization
wiki_status: canonical
last_reviewed: '2026-11-05'
reviewed_by: Codex (Astra); source-checked. Revised by Claude (Fable), session of 5 November 2026, at AAS's request, for the methods written as components of the operators' signatures in a methods file that is an addition to the stage file, checked against the Bellman calculus page on methods
sources:
- path: docs/bellman-calculus/06-Methods.md
  class: canonical
  date: '2026-11-05'
- path: docs/Bellman-Sym/API/factory/stage-factory.md
  class: canonical
  date: '2026-09-07'
- path: docs/Bellman-Sym/04-methodization.md
  class: canonical
  date: '2026-09-07'
audience: user
type: concept
---


# Methodization

**Methodization** binds numerical methods to the operators of a [[stage]]. A [[methods|method]] names a technique and is a label on the [[operator]] it serves, beside the operator's [[signature|inputs and outputs]], written as a typing of the operator's name; a [[handler]] identifies the routine that performs it; the [[settings]] are the declared names whose values the methods read. None supplies a missing model equation or proves that a computed policy is optimal.

The methods of a stage are written in its methods file, the [[addition]] to the stage file: a `.bl` file read by the stage grammar and unioned with the stage file before elaboration. An addition to the buffer-stock stage `natural` that binds the endogenous grid method on the policy [[builder]], with a grid of savings for the method, and piecewise linear interpolation on the Evaluation that stores the policy, reads as follows. The application's own methods file, `methods.egm.bl`, holds the method, marginal utility and its inverse, the three lines and the two derivative lines that the method reads, and no technique, since the model's files name none:

```bl
@methods: natural

n_a : ℕ              :: ["number of points of the savings grid"]
extra_grid : ℝ₊     :: ["distance from the borrowing bound to the first savings point"]
a_max : Xa           :: ["upper bound of the savings grid"]

𝑑𝑢𝑖𝑛𝑣(x : ℝ₊₊) := x^(-1/ϱ)        :: [id=inv_marg_util]

[id=policy, policy.method : !egm | policy.grid : !Cartesian(a=(extra_grid - h_min[>], a_max, n_a))
    | policy.evaluate.method : !Linear] {
    c[>] = 𝑑𝑢𝑖𝑛𝑣(β*ℒ*D_{a}V[>])     :: [id=InvEuler]
    m[>] = a + c[>]                 :: [id=endoggrid]
    c[~] = c[>]                     :: [id=cons_choice]
}
```

The method stands on the policy builder, `policy`: the block of the addition names the stage's block by its `id`, its entry `policy.method : !egm` types the builder's method component, its entry `policy.grid : !Cartesian(a=(extra_grid - h_min[>], a_max, n_a))` types the builder's [[grid]] component, whose lower bound is the difference between the numerical offset `extra_grid` and incoming minimum human wealth `h_min[>]`, the group `| policy.evaluate.method : !Linear` types the Evaluation inside the block by its absolute path, and its three lines are the rows by which the method computes the policy in the methodized stage, the stage that methodization makes, where the stage file's maximization stays in the policy block as a documentation line marked `!doc` ([[addition]] §3). The definition of `𝑑𝑢𝑖𝑛𝑣` at file level is the inverse of marginal utility, which the first line calls and the stage file does not define. The first two lines define auxiliary variables, which no header lists and no declaration introduces ([Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §5, Step 2): candidate consumption `c[>]` at the savings `a`, which is not the control, and the market resources `m[>]` implied by those savings and that consumption. The third line identifies the control `c[~]`, consumption at the decision perch, with the candidate: at the resources `m[>]` the policy takes the value `c[>]`, so that the consumption policy is a function of resources. `stage.methods["policy"]` answers the method by the place it binds at. A handler is written as a binding in the same form, `policy.handler : "cons-port:egm"`, with or without a method word. The settings the entries name are declared in the addition with their domains and valued in the settings file.

<a id="where-a-method-stands"></a>

## The tasks of a stage

A method type states the kinds of [[task|tasks]] it admits and the keyword arguments it reads ([method types](../Bellman-Sym/reference/methods.md)). The path before `.method` identifies the computation. The table shows paths for a builder, its [Evaluation](../Bellman-Sym/reference/operations.md#evaluation), a named [[statement]], an operator within a line and a declared function.

| Path | Task |
|---|---|
| Block id, `policy` | The builder the block denotes, where a solution method such as `!egm` or `!valuemax` stands. |
| Block id and `evaluate`, `cntn_to_dcsn.evaluate` | The Evaluation that closes the builder, where a representation stands: one entry for everything the Evaluation stores, or one entry per stored object, `evaluate[V[<]]` for the value and `evaluate[D_{k}V[<]]` for the derivative a derivative line states, each with its own grid. |
| Block id and line id, `cntn_to_dcsn.risk_ce` | One authored line, marked `!node` here, whose result a representation can store at its Evaluation. |
| Block id and operator, `dcsn_to_arvl.E_ψ_ξ` | Every occurrence of that operator in the block; the operator alone at file level, `E_ψ_ξ`, every occurrence in the stage. |
| Block id, line id and operator, `dcsn_to_arvl.value.E_ψ_ξ` | One occurrence. |
| Function name, `𝑢` | A declared function, where a representation can store it. |

`stage.tasks()` lists the addresses and kinds the stage exposes. A solver may perform further tasks within each computation. A [[term_address|term address]] can be inspectable without admitting a method; the derivative operator `D` admits none. Interpolation or an upper-envelope routine does not create an authored equation. The constrained part of the policy must be declared, as the clause on the candidate line of the consumption stage's methods file declares the corner, or an added numerical boundary segment identified as an extension outside the interior equality ([Constraints](../Bellman-Sym/10-constraints.md) §4.3).

## Specification contract

For one stage the call is `stage.bind(methods_source)`, the second of the three [layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md), taken once the stage holds its parameters. It returns the methodized stage, elaborated anew from the union of the stage file with its additions, which carries the method and grid components and the handlers the additions type; the stage it is called on, a stage as declared, is left unchanged. In a [[trellis]], `elaborate_trellis` reads at every position the additions the [[wiki/spec_factory|recipe]] names for the [[stage|stage occurrence]], in order, with the stage text, and `methodize_trellis` binds nothing more. A component typed by two files with different content is refused, an unknown method word and an unresolved path are refused, and a method at a task of a kind it does not admit is refused naming the task.

The entry [[specified_stage|specified stage]] states the order of the bindings. The [[wiki/spec_factory|specification factory]] states how the recipe combines its sources, and it creates no mathematical object. Whether a handler can carry a method out requires checks of the implementation in addition to the declared contract. See [Methodization](../Bellman-Sym/04-methodization.md) and [Stage functions](../Bellman-Sym/API/factory/stage-factory.md).
