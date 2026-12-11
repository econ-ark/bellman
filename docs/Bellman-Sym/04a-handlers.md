---
title: Handlers
audience: user
type: user-guide
topic: [methodization, interoperability]
---
# Handlers

> [!summary]
> A **handler** is the program that computes an operator of a stage, with everything inside that operator. A methods file names the handler at the operator's place. A builder may have one handler, or separate handlers for its parts; a handler named inside another handler's place binds with a warning. The package records these names and answers which handler covers a piece, but imports and calls no handler.

> [!info]- Relationship with other documents
> **Builds on** — [Methodization](04-methodization.md): the methods file, its places, method words, grids and settings.
> **Formal account** — [Methods](../bellman-calculus/06-Methods.md) §7 and [Appendix B](../bellman-calculus/APPX-B-INITIAL-ALGEBRA.md) §5: a numerical routine and its agreement with the operator it computes.
> **Used by** — [The builders graphs](API/stage/03-build.md) §6, [A builder](API/stage/04-builder.md) §7 and [A piece](API/stage/05-piece.md) §7: the read `handlers()`; [Asva](../asva/index.md) §3: numerical routines named by applications.

## 1 A handler and its entry

A **place** is an address at which a methods file writes an entry, as `stage.places()` lists them. A handler belongs to the place of an [operator](../wiki/operator.md), not to a method. Its entry is a path ending in `handler`, a colon and a quoted string:

```bl
policy.handler : "cons-port:share_search"
```

Inside a block's bracket the path may be relative to that block. The following entry names the same handler:

```bl
[id=policy, handler : "cons-port:share_search"] {
    ς = solve_{ς}(E_{Ψ,θ}(D_{w}V[>]*(Ψ - R)))       :: [id=euler]
}
```

An entry may stand at a [builder](../wiki/builder.md), a line, an operation or a definition, with or without a method word. A derivative operator alone takes no handler. At an [Evaluation](reference/operations.md#evaluation), which stores a function, separate entries may name handlers for separate stored objects, such as `cntn_to_dcsn.evaluate[V]` and `cntn_to_dcsn.evaluate[D_{k}V]`.

By convention a name has two parts, a package and a function, joined by a colon. The package may be an installed toolkit, application code or an adapter. A name can be a key in a solving program's table of routines, or a record of another toolkit's procedure. The package checks no form of the name; the function part names a callable where the code has one. `stage.methods["policy"].handler` returns the name written at `policy` ([Methods and places](API/stage/07-methods.md) §2).

## 2 Handlers of a builder and its parts

A handler **covers** its place and everything inside it. A builder's handler computes every line and operation of the builder; a line's handler computes every operation of that line. Name no handler inside a place that already names one: choose one of two forms.

**One handler for a builder.** The consumption stage of cons-port, under `methods.vfi.bl`, names `cons-port:consumption_search` at `cntn_to_dcsn`. The representation at `cntn_to_dcsn.evaluate` has a method and a grid, but no handler of its own. The builder's handler reads those entries.

**Separate handlers for parts.** The worker's consumption stage of retirement-choice names no handler at `policy`. The three lines constructing candidates name `asva:make_egm_1d`; the upper envelope names `dcsmm:EGM_UE`:

```bl
[id=policy, method : !egm | grid : !Cartesian(b=(a_min, a_max, n_a))
    | InvEuler.handler : "asva:make_egm_1d" | endoggrid.handler : "asva:make_egm_1d"
    | cand_value.handler : "asva:make_egm_1d"
    | upper_env.method : !FUES(m_bar=m_bar) | upper_env.handler : "dcsmm:EGM_UE"] {
    c[>] <= 𝑑𝑢𝑖𝑛𝑣(β*D_{b}V[>])                 :: [id=InvEuler]
    w[>] = b + c[>]                            :: [id=endoggrid]
    v[>] = 𝑢(c[>]) + β*V[>]                    :: [id=cand_value]
    c    = upper_env(w[>], c[>], v[>])          :: [id=envelope]
}
```

`make_egm_1d` returns a function that computes candidate controls, values and grid points before the upper envelope. The separate envelope handler selects among those candidates. The [retirement-choice example](../examples/retirement/retirement_choice.md) supplies the complete methods file and its declarations.

The portfolio stage of cons-port uses both forms: one handler at the expectation of `cntn_to_dcsn`, and one at the whole policy builder. The three layering steps bind parameters, methods and settings in that order; the handler names are already available after methodization:

```python
from bellman.stage import MakeStage, load_stage

base = "applications/cons-port/declaration"
stage = MakeStage(load_stage(f"{base}/stages/port/port.bl"))
stage.bind(f"{base}/calibration/portfolio.yml")
stage.bind(f"{base}/stages/port/methods.bl")
print(stage.builder.handlers())
```

```text
place               handler
cntn_to_dcsn.E_Ψ_θ  cons-port:gauss_hermite
policy              cons-port:share_search
```

For the consumption stage with `methods.vfi.bl`, the same read gives:

```text
place         handler
cntn_to_dcsn  cons-port:consumption_search
```

`handlers()` also answers on one graph, one builder and one operation. A piece answers entries within it; if it has none, it answers the entry at the line or builder around it. A piece without a handler within or around it answers an empty listing. Definitions lie outside builders: their handlers remain available through `stage.methods["<definition>"].handler` and are absent from the builders' listing.

A place can refer to several pieces. An address without a builder, such as `E_Ψ_θ`, can name expectations in two builders, each covered by its own handler. One box of the [semgraph](../wiki/semgraph.md) can also realize two lines, each with its own handler; the box then answers both entries. Separate stored objects of one Evaluation can likewise have different handlers.

The cover records the assignments in the methods file. The handler's documentation records everything its program computes, which can extend beyond its named place. A method without a handler is left to the solving program; an absent entry has no prescribed computational meaning. Different valid assignments for one operator should produce results agreeing to the stated accuracy of their methods; the package checks no such numerical agreement.

**A handler inside another handler's place.** A methods file that names a handler inside a place already naming one still binds, with a warning:

```text
UserWarning: the handler entry at `policy.E_Ψ_θ` stands inside `policy`, which names a handler; the handler at `policy` computes everything inside its place, and the entry at `policy.E_Ψ_θ` is kept as written
```

The outer handler computes that part. The inner entry stays as written: the builder's listing holds both entries, and the inner operation answers its own entry. The warning also gives the positions of the two entries in the methods file. Removing one of the two entries ends the warning.

## 3 Settings read by a handler

Every numerical option read by a handler is a declared [setting](../wiki/settings.md). A method's keyword argument names the setting, for example `!gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)`. Two places may use the same method with different settings. A keyword argument that the package does not read is kept for the handler ([Methodization](04-methodization.md) §3.1).

Entries inside a handler's place may type methods, grids and settings. Those entries configure the handler; they name no further handler. A handler's treatment of each kind of covered entry is documented as in §5.

## 4 Inputs and result

A handler reads five things from its operator and stage:

1. The objects of `signature().inputs`: functions at a backward operator and distributions at a forward operator.
2. The builder's record of [kernels](API/stage/04-builder.md#5-the-kernels-of-a-builder), `kernels()`: each operation's rule, with the inputs and outputs it reads and writes.
3. The grid at each covered place.
4. The settings named at each covered place, including any random seed.
5. The parameter values.

A handler of a whole operator returns one object for each member of `signature().outputs`, on that output's declared set: a function at a backward operator or a distribution at a forward operator. The [signature](../wiki/signature.md) states the mathematical objects; the handler chooses their Python representation. No common Python argument list is prescribed.

Some named routines supply data for a method instead of returning an operator's output. `cons-port:gauss_hermite` returns quadrature nodes and weights; the program of cons-port computes the expectation from those data. The documentation of such a routine states the remaining computation.

An **adapter** converts the inputs into another toolkit's form, calls the toolkit and converts the result back. Data needed for the last conversion, such as a grid or the order of points, stays inside the handler and is documented there. The three steps together must compute the operator, exactly or to a stated accuracy. The handler's documentation states the region and tolerance of that agreement.

## 5 Limits and covered entries

A handler preserves the model stated by the stage.

| Subject | Requirement |
|---|---|
| Equations | Read each rule from the kernels. Keep no copy of a stage equation in an adapter or its description. |
| Law of motion | Use the stage's law. A toolkit routine with built-in equations is suitable only where those equations equal the stage's equations under stated argument values. |
| Declared sets | Change no declared set. A grid approximates a set and does not replace its declaration. |
| Randomness | Draw only from a seed declared as a setting. |
| State between calls | Changes to toolkit objects during one call must not affect a later call. |
| Results | Return each output in its declared set. |
| One step | Compute the operator once. An iterative toolkit routine needs an adapter that runs one step. |

For each kind of entry inside its place, the handler's documentation states which of four treatments applies:

| Treatment | Consequence |
|---|---|
| The handler carries out the entry | The method, grid or setting controls that part of the computation. |
| The handler uses its own fixed procedure | The entry is ignored; the documentation states the procedure. |
| The handler cannot compute the part | The handler cannot stand at the surrounding place. Name handlers for the parts instead. |
| The handler has no such part | The entry has no effect; a finite-state lookup, for example, has no interpolation. |

The methods file records none of these treatments. The handler's documentation also records toolkit versions, conversions, any factors applied outside the call and the evidence for agreement with the operator. A methods file specifies no factorization of an operator for a toolkit.

## 6 Toolkits solving a whole model

A routine solving a whole model stands at no place of a stage and takes no handler entry. Supply its results to the trellis with [`supply_trellis`](API/factory/trellis-factory.md#10-numerical-supply), as `applications/buffer-stock/code/hark_rosetta_buffer_stock.py` does for HARK. The stage handler computes one operator; iteration over stages or periods belongs to the program solving the model.

## 7 Checks of the package

The package checks the written form of the entry, its place and its relation to other entries ([Refusals](reference/refusals.md)). A path must end in `handler` and name an admitted place. An entry inside a block names no other block. Two entries reaching the same piece through different addresses are refused. A handler entry inside another handler's place is bound with a warning (§2). A derivative operator alone admits no entry.

The quoted name must be nonempty; an empty name raises `TypeError`. No package-and-function naming form is enforced. The package does not import a named program, verify its existence, call it, check the limits of §5 or compare numerical results. Those checks belong to the solving program and to the handler's documented evidence.
