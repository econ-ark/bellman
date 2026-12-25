---
slug: addition
title: Addition (methods file)
description: A methods file, a stage-grammar file unioned with the stage file on the syntax trees before elaboration, which adds entries and lines to the stage's blocks and removes nothing.
tags:
- methodization
- syntax
wiki_status: budding
last_reviewed: '2026-11-05'
reviewed_by: Claude (Fable), session of 5 November 2026, at AAS's request; written from the decisions of 4 November 2026 on the union of a stage file with its methods files, checked against the Bellman calculus page on methods, and revised after one adversarial review round
sources:
- path: docs/bellman-calculus/06-Methods.md
  class: canonical
  date: '2026-11-05'
- path: docs/Bellman-Sym/04-methodization.md
  class: canonical
  date: '2026-11-05'
audience: user
type: concept
---

# Addition (methods file)

> [!summary]
> An **addition** is a methods file: a `.bl` file read by the stage grammar, whose first line is `@methods: <stage>`, and which is unioned with the [[stage|stage file]] on the two syntax trees before elaboration. The union adds and never replaces: a block of the addition names a block of the stage by its `id` and adds its header entries to that block's header and its lines after that block's lines. The stage file alone states the model, and the stage of the union with its additions is the methodized stage, the stage that methodization makes (§3).

> [!info]- Relationship with other documents
> **Formal account** — [Methods](../bellman-calculus/06-Methods.md) §§8, 9: the erasure of the addition and the methodized stage.
> **Builds on** — [[methods|Methods]] and [[grid|Grid]]: the two components an addition's entries type; [[settings|Settings]]: the declarations an addition carries.
> **Used by** — [Methodization](../Bellman-Sym/04-methodization.md): the written form; [The Bellman factory](../Bellman-Sym/08-bellman-factory.md): the recipe that names the additions of each stage occurrence.

## 1 The form

```bl
@methods: natural

𝑑𝑢(c : ℝ₊₊) := c^(-ϱ)        :: [id=marg_util]
𝑑𝑢𝑖𝑛𝑣(x : ℝ₊₊) := x^(-1/ϱ)   :: [id=inv_marg_util]

[id=policy, policy.method : !egm] {
    c[>] = 𝑑𝑢𝑖𝑛𝑣(β*ℒ*D_{a}V[>])     :: [id=InvEuler]
    m[>] = a + c[>]                 :: [id=endoggrid]
    c[~] = c[>]                     :: [id=cons_choice]
}

[id=cntn_to_dcsn] {
    D_{m}V = 𝑑𝑢(c)   :: [id=marginal]
}

[id=dcsn_to_arvl] {
    D_{k}V[<] = E_{ψ,ξ}(R * (𝒢*ψ)^(-ϱ) * D_{m}V)   :: [id=marginal]
}
```

```bl
@methods: natural

n_a : ℕ              :: ["number of points of the savings grid"]
extra_grid : ℝ₊     :: ["distance from the borrowing bound to the first savings point"]
a_max : Xa           :: ["upper bound of the savings grid"]
n_k : ℕ              :: ["number of points of the asset grid"]
k_min : Xa           :: ["lower bound of the asset grid"]
k_max : Xa           :: ["upper bound of the asset grid"]
n_ψ_nodes : ℕ        :: ["quadrature nodes of the permanent shock"]
n_ξ_nodes : ℕ        :: ["quadrature nodes of the transitory shock"]

[id=policy | policy.grid : !Cartesian(a=(extra_grid - h_min[>], a_max, n_a))
    | policy.evaluate.method : !Linear] {
}

[id=dcsn_to_arvl
    | E_ψ_ξ.method : !quadrature(n_ψ=n_ψ_nodes, n_ξ=n_ξ_nodes)
    | evaluate.method : !Linear
    | evaluate.grid : !Cartesian(k=(k_min, k_max, n_k))] {
}
```

The first file is the methods file of the endogenous grid method of the buffer-stock stage `natural`, `methods.egm.bl` in `applications/buffer-stock/declaration/stages/natural/`. The second is a file of numerical techniques for the same stage, written here as an example, since the model's files name no technique; the two are bound together. The stage declares the savings `a` and the assets `k` on the set `Xa`, and its permanent income growth factor is `𝒢`. The first group of a bracket holds the block's own entries, its `id` and, where the author writes it there, the typing of the block's own method; each later group, opened by `|`, holds one typing entry, either of a component of the block itself by its absolute path, `policy.grid`, or of an [[operator]] inside the block, by its absolute path, `policy.evaluate.method` for the [Evaluation](../Bellman-Sym/reference/operations.md#evaluation) that stores the policy [[builder|builder's]] result, or by a path relative to the block, `evaluate.method` and `E_ψ_ξ.method` in the block `dcsn_to_arvl`, for its Evaluation and for the expectation of its line. A typing entry at file level carries the full path, `policy.evaluate.method : !Linear`, and the union attaches it to the node the path names. A [[handler]] is written as a binding in the same way, `policy.handler : "cons-port:egm"`, with or without a method word. The file declares each setting it reads with its domain ([[settings]]). A mark in the spelling of a name gives the [[perch]] type of the [[field|variable]] it names, by a convention of spelling: `V[>]` is the value at the continuation perch, `V[<]` at the arrival perch, and `c[~]` the consumption at the decision perch, the same variable as `c`. The method’s candidate `c[>]` is an auxiliary variable, which the line `InvEuler` defines, and not the control: it is consumption at the continuation savings `a` ([Kinds and sorts](../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §5, Step 2). The auxiliary variable `m[>]` is the market resources implied by those savings and that candidate consumption, and its representing function is the function 𝑚≻ of savings. Market resources `m` are the decision state, and the consumption policy is a function of resources.

## 2 The rules of the union

The union is defined on the syntax trees and knows no word of the vocabulary: it merges structure, and the elaborator reads the merged term afterwards as if everything had been written in the stage file.

1. **Blocks by id.** A block of the addition whose `id` equals the `id` of a block of the stage merges with it; a block with an id in one file only is kept. Nested blocks, the [[branch|branches]] of a branching stage, merge by their label under their parent, and no branch is added.
2. **Entries by key.** The header entries merge as a keyed collection: a typing by its subject, a `key=value` pair by its key, a tag by its text. A pair or a tag written in both files becomes one where the content is equal and is refused, naming both, where it differs. A component typed by both files is one entry where the two are equal and is refused where they differ, so that each method and each grid of a block has one value.
3. **Signatures coordinate by coordinate.** Within a stage the variable names determine the signature: a coordinate of the addition with the name of a coordinate of the stage is that coordinate, the stage's typing is kept, and a differing type is refused. A coordinate is appended by a partial signature whose arrow says the side: `() -> (h : ℝ₊ @ !ctrl) : !dcsn` appends an output, a control (the role word `!ctrl`) chosen at the decision perch (the perch word `!dcsn`), and `(z : ℝ) : !cntn -> ()` appends an input at the continuation perch. A derivative is never appended as a variable: it is read by the derivative term, `D_{m}V`, and stated by a line. A side of a [[backward_builder|backward block]]'s header, the inputs before the arrow or the outputs after it, admits a variable sent backward or a control and no state, since a state of a perch is a coordinate of the functions the block writes and no input of its own.
4. **Bodies appended.** The lines of the addition stand after the lines of the stage's block; a line id written in both files is refused.
5. **File-level items appended.** Declarations, definitions and laws of the addition are appended; a name defined in both files with different content is refused.
6. **Files in order.** A [[stage|stage occurrence]], one use of a stage file at one position of a [[trellis]], takes the additions its [[wiki/spec_factory|recipe]] names, applied in that order; the union is associative, and the stage file unioned with no addition is the stage file. A change of selection, `!egm` at one occurrence and `!valuemax` at another, is written by naming another file in the recipe, never inside the union.
7. **Provenance kept.** Every item keeps the file and position it was written at, so that the tables of [[parameters]] and settings and the erasure are defined, and a card quotes each line under the name of the file it was written in.

<a id="3-the-two-levels"></a>

## 3 The methodized stage

The stage file and its additions determine two stages ([Methods](../bellman-calculus/06-Methods.md) §9). The **stage as declared** is the stage of the stage file alone; in the package it is the stage object before methodization. The **methodized stage** is the stage of the union, the new stage that methodization returns. It is a stage in the full sense, with its own variables, blocks and graphs, and it is read without reference to the stage as declared, which methodization leaves unchanged.

Where a block's method component holds a solution method and the addition supplies its **rows**, the lines by which the method computes the builder, the rows are the lines of that block in the methodized stage. Each line of the stage file that they replace stays in the block as a documentation line, marked `!doc` ([[statement]]): it states the rule that the rows compute, and no operation reads it. In the buffer-stock stage the three lines of the endogenous grid method above compute the policy, and the maximization `c = argmax_{cp : 𝒞(m)}(𝑢(cp) + β*ℒ*V[>])`, where `𝒞(m)` is the feasible set of consumption at resources `m`, stays in the policy block as its documentation line. The condition under which these rows compute the maximization is an obligation, which `stage.obligations()` lists under `euler-eligibility` and the package does not check.

A derivative line is a line of its block in either file and is never a documentation line. One that the stage file writes stands in both stages; one that the addition appends, as the two derivative lines of the first file of §1 are, stands in the methodized stage alone, recorded at its builder's Evaluation, since the stage as declared holds the stage file's lines alone. A solution method without rows, `!valuemax`, leaves the lines of the stage file as the lines of the block. Where the component holds no solution method, an appended line is an authored line of the block, and a second definition of a variable is refused. Removing every item whose provenance is the addition returns the stage file: the erasure of the addition of [Methods](../bellman-calculus/06-Methods.md) §8.
