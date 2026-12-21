---
title: A builder
tags:
  - docs/api
  - builder
date: 2026-09-28
audience: user
type: api
topic: [stage-object]
---

# A builder

> [!summary]
> A builder is the operator one [block](../../01-stage.md#3-builder-blocks) denotes, reached from the [perch](../../../wiki/perch.md) its edge leaves, the edge being the step from that perch to the next ([The builders graphs](03-build.md) §2): `stage.dcsn.builder.bwd`, the perch path for `stage.builder["cntn_to_dcsn"]`. It answers the operations inside it, its inputs and outputs, its printed record, its drawing and its kernels, a forward builder also the shocks drawn on its edge, and it opens to a finer grain by an attribute; an operation inside it is read by its name as a key. The consumption-stage listings use `applications/portfolio-choice/declaration/stages/cons/cons.bl`, the listing of the shocks in §1 the buffer-stock stage, and §4 the stage of `applications/smooth-ambiguity-savings/declaration/stages/sa_savings/sa_savings.bl`; §2 binds the parameters and the methods of the consumption stage, and §5 binds the settings of the portfolio application.

> [!info]- Relationship with other documents
> **Builds on** — [The builders graphs](03-build.md): the pairs and the perch paths that reach the builders, and the graphs that hold them.
> **Used by** — [A piece](05-piece.md): what an operation inside a builder answers.
> **Formal account** — [Operators and builders](../../../bellman-calculus/05-Operators%20and%20builders.md): the operator a builder denotes.
> **See also** — [API](../index.md) §2.4: every path of the stage object in one table.

A [builder](../../../wiki/builder.md) is one box of a builders graph at the builder grain. Inside it stand the **operations** it applies in order, each a primitive operator such as a pullback, an aggregation or an evaluation; [Operations](../../reference/operations.md) lists the kinds. Where a line of the block is tagged `!node`, marking a named computation of its own, the builder also holds a **sub-builder**, a box that keeps that computation closed.

The listings hold the consumption stage under one name, `stage`, by a [`Stage`](01-the-stage.md#1-making-a-stage). Its reads answer the declared **level**, the stage of the stage file alone, until §2 binds its parameters and its methods ([The layering steps](09-binding-verbs.md)).

```python
from bellman.stage import Stage, elaborate_stage, load_stage

stage = Stage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
```

## 1 Reads of a builder

`list()` names the operations inside the builder in order of application, each under the key that reaches it, with its kind and the function it writes. `signature()` answers the functions the builder reads and writes, each with its type: the value functions alone, each on its own [wire](02-initial.md), while a derivative the file states for a value stands at the builder's evaluation and on no wire; for the decision builder it is the signature of the operator at a policy, and it names no policy.

```python
decision = stage.dcsn.builder.bwd
print(repr(decision))
print(decision.list())
print(decision.signature())
```

```text
Builder('cons', 'cntn_to_dcsn')
1  Pullback     primitive
2  Aggregation  primitive  → 𝑉∼
3  Evaluation   primitive  → 𝑉∼
in         𝑉≻ : (a : Xa) → [−∞, ∞)
out        𝑉∼ : (m_d : Xm) → [−∞, ∞)
```

A **builder at a policy** is a backward builder or a push-forward stated at the policy function: wherever its lines are written in the control, the policy stands in place of that coordinate. There is one such operator for each policy, all with the same inputs and outputs, which is why the calculus writes the policy as a subscript on the decision operator, and why policy iteration, which holds the policy fixed while it computes the value under that policy, can be stated at all. Its `signature()` therefore says nothing about the policy, whose type is printed on the policy's own wire, the output of the policy builder (§2), and on no line of the builder at a policy. The name the builder uses for the policy is a free name, declared by no header of the builder: the elaboration resolves it to the line of the policy block that defines it, and the function that stands in its place in a computation is supplied later, by the method or by the realization, the later step in which a numerical routine is supplied for each operator, as calibration supplies the value of a parameter. The policy is not a parameter of the model, one of the declared constants that `stage.par` lists ([Parameters and settings](06-par-and-settings.md)).

`.math` answers the builder's printed record, its **card**: the functions it reads and writes, the policy it is stated at, the law of motion it reads, the operations within it with their rules, the conditions the construction has not established, and the lines of the file it realizes. `print(decision)` prints the same card.

```python
print(decision.math)
```

```text
STAGE cons / BACKWARD BUILDER cntn → dcsn (cntn_to_dcsn)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   𝑉≻  : (a : Xa) → [−∞, ∞)
       ────────────────────────────────────────────────────
  out  𝑉∼  : (m_d : Xm) → [−∞, ∞)

At
  𝑐∼  : (m_d : Xm) → ℝ₊₊,  𝑐∼(m_d) ∈ Γ(m_d)

Operations
  1  Pullback
     in: 𝑉≻                             out: 𝑉≻ ∘ 𝑔≻(·, 𝑐∼)
     ──────────────────────────────────────────────────────
     rule: (𝑉≻ ∘ 𝑔≻(·, 𝑐∼))(m_d) = 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d)))

  2  Aggregation
     in: (1)                            out: 𝑉∼
     ──────────────────────────────────────────────────────
     rule: 𝑉∼(m_d) = 𝑢(𝑐∼(m_d)) + 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d)))

  3  Evaluation
     in: 𝑉∼                             out: 𝑉∼
     ──────────────────────────────────────────────────────
     rule: 𝑉∼ : (m_d : Xm) → [−∞, ∞)
           D_{m_d}𝑉∼(m_d) = 𝑑𝑢(𝑐∼(m_d))

Conditions
  Aggregation  𝑉∼(m_d) ∈ [−∞, ∞)
──────────────────────────────────────────────────────────────────────────────
Source  cons.bl
  21  V        = 𝑢(c) + V[>]  :: [id=value]
  22  D_{m_d}V = 𝑑𝑢(c)        :: [id=marginal]

Definitions referenced
  Xm    cons:set:Xm
  Xa    cons:set:Xa
  𝑢     cons:function:𝑢
  𝑑𝑢    cons:function:𝑑𝑢
  Γ     cons:correspondence:Γ
  𝑔≻    cons:g:dcsn_to_cntn
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

The card's title names the stage, the builder's direction and the builder by the pair of perches it joins, `cntn → dcsn`, with the id of its block in brackets, while the policy builder's card is titled by its key, `POLICY BUILDER policy` ([The builders graphs](03-build.md) §1). The card's `Operations` section lists the operations within the builder, one entry each, with a blank line between two entries. An entry opens with its number and its name; the next line gives its inputs after `in:` and its outputs after `out:`, `out:` standing at column 40, or on the next line where the inputs or the outputs leave it no room there; a short line follows, and every short line of a card ends at the same column; then the rule the operation applies stands after `rule:`, with the set on which it holds, `on …`, at the right margin or under the rule; on an evaluation, a derivative the file states for the value stands after `derivative:`, with the line that states it and its condition `marginal-reading`. The lines state the wiring: the name after `out:` in one entry is the name after `in:` in the entry that reads it, and an output the file does not name is written, in the entry that reads it, as the number of the entry that produced it, `(1)`, as a paper cites an equation by its number. Where the operations form a chain, each one's outputs being the next one's inputs, the same wires in the same order, the entries stand in the order they are applied; otherwise each stands after every entry that writes a wire it reads. On a builders graph's card each builder is an entry with no number, and its operations stand beneath it, numbered and set further in ([The builders graphs](03-build.md) §3).

`diagram()` answers the drawing of the builder's interior, a `Drawing`; `obligations()` the conditions of its operations and of the lines it realizes; `methods` the methods bound at it or inside it, empty before [methodization](07-methods.md); and `box` the DisCoPy box itself, an object of the diagram library the package keeps its graphs in ([The initial diagrams](02-initial.md) §2). In the drawing an aggregation is labeled `Value aggregation 𝐺` where it produces value functions at a perch, as in the two backward builders, and `Apply 𝐺` otherwise, as in the policy builder; where one builder holds several aggregations, as the policy builder of the methodized stage does with the lines of the endogenous grid method, the label names the statement each aggregates, `Apply 𝐺 of the statement InvEuler`, so that the two aggregations are told apart. The names of the operations carry the same distinction (§2). A pullback is labeled by the function it pulls back and the map it pulls back along: `Pullback of 𝑉≻ along 𝑔≻ at 𝑐∼` in the decision builder, and `Pullback of 𝑐∼ along 𝑚_d≻` for the identification of the methodized policy builder, which pulls the policy back along the map from each saving to its cash on hand and not along the law of motion (§2). A stage's two builders graphs, of which each builder is a box, are also read interactively in Google's Model Explorer, where each builder opens to its operations and a selected operation shows the rows of its card; the drawing remains the figure of this page ([The view in Model Explorer](10-model-explorer.md)).

A forward builder also answers `shocks`, the shocks drawn on its edge. A shock stands at an edge and not at a perch: it is a further input of the forward block of that edge, and the forward builder of the edge is where every read of the shock starts. `shocks` is a read-only mapping from the name of each shock, in the order of the draws, to the shock's address, an `ObjectHandle` with the readings `.var` and `.dist` ([Variables and functions](01a-variables-and-functions.md) §2); `shocks.dist` is the joint law of the shocks of the edge, and `shocks.list()` prints each shock with its declared set. The consumption stage draws no shock, and each of its forward builders answers an empty mapping, so the listing reads the buffer-stock stage with the natural borrowing constraint, whose builder from arrival to decision draws the permanent shock ψ and the transitory shock ξ:

```python
folder = "applications/buffer-stock/declaration/"
bs = elaborate_stage(load_stage(folder + "stages/natural/natural.bl"))
shocks = bs.builder["arvl_to_dcsn"].shocks
print(shocks.list())
print(shocks["ψ"].var.math)
print(shocks.dist.math)
print(shocks["ψ"].dist.math)
print(shocks["ψ"].dist.tree)
```

```text
ψ   ℝ₊₊
ξ   ℝ₊
ψ : Ω → ℝ₊₊,  known at the decision perch
μ_{ψ, ξ}≺ : finite measure on ℝ₊₊ × ℝ₊
μ_{ψ, ξ}≺(B) = μ≺⊗P_ψ⊗P_ξ({k, ψ, ξ ∈ Xa × ℝ₊₊ × ℝ₊ | (ψ, ξ) ∈ B})
STAGE natural / DISTRIBUTION ψ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Defines
  ψ    ~ Truncated(LogNormal(μ_ψ, s_ψ), ψ_min, ψ_max)
  P_ψ  = measure on (0, ∞) given by
           B
             ↦ ∫_{z ∈
                 {z ∈ ℝ |
                   exp(μ_ψ + s_ψ · z) ∈ B
                     ∧ ψ_min ≤ exp(μ_ψ + s_ψ · z)
                     ∧ exp(μ_ψ + s_ψ · z) ≤ ψ_max}}
                 [exp(−z²/2)/(2 · pi)^(1/2)] Lebesgue(dz)/∫_{z ∈
                           {z ∈ ℝ |
                           ψ_min ≤ exp(μ_ψ + s_ψ · z)
                           ∧ exp(μ_ψ + s_ψ · z) ≤ ψ_max}}
                           [exp(−z²/2)/(2 · pi)^(1/2)] Lebesgue(dz)
──────────────────────────────────────────────────────────────────────────────
Source  natural.bl
  34  ψ ~ Truncated(LogNormal(μ_ψ, s_ψ), ψ_min, ψ_max)
        :: ["permanent shock, E[ψ] = 1"]

Definitions referenced
  μ_ψ    natural:parameter:μ_ψ
  s_ψ    natural:parameter:s_ψ
  ψ_min  natural:parameter:ψ_min
  ψ_max  natural:parameter:ψ_max
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
('Truncated', ('LogNormal(μ_ψ, s_ψ)', 'ψ_min', 'ψ_max'), (('LogNormal', ('μ_ψ', 's_ψ'), (None, None)), None, None))
```

`.var.math` names the perch that the edge reaches, at which the shock is known. The law of a shock is the marginal, on that shock, of the measure that the draws of its edge give ([Kinds and sorts](../../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §6). For a shock declared alone, with a law reading no state and no other shock, `.dist.math` prints the declaration, here the truncated lognormal distribution of ψ on its own card; otherwise it prints the marginal as a rule on that measure, and the package computes no marginal. A shock has no representing function, and its `.func` is refused. A name that is no shock of the edge is refused with the shocks of the edge, and for a shock of the other edge the refusal names the builder that draws it. `.dist.tree` gives the right side of the declaring line as nested nodes, where one declaration states the distribution of the shock alone: the line declares that one shock and reads no state, no other shock and no field supplied on its edge. Each node is a triple. Its first entry is a name: a family, an operation, `exp` or `Mixture`. Its second entry gives each argument as the package prints it, so that the file's `Truncated(LogNormal(μ_ψ, s_ψ), ψ_min, ψ_max)` prints as the node `Truncated` with the arguments `LogNormal(μ_ψ, s_ψ)`, `ψ_min` and `ψ_max`. Its third entry gives, for each argument, its number, or its node where the argument is a distribution, or for a component of a mixture the pair of the number of its weight and the node of the component. A number is `None` where the argument is not arithmetic on numbers and on parameters that have values: a parameter while the stage holds no value of it, as here, an argument that reads a state or a shock, or a call of a function such as `exp(-0.005)`. A distribution written with operations, such as `Truncated(LogNormal(μ, σ), l, u)`, gives one node inside another, and so does a truncated family, as here. For a shock declared jointly with another, `(Ψ, θ) ~ …`, and for a shock whose line reads a parent shock, `Ψ ~ LogNormal(ν, σ_Ψ)`, the read answers `None`. A right side that is no distribution leaves the forward builders graph unconstructed, and the shock then has no read at all. A sample of a shock is supplied under the key `shocks["ψ"].var` ([Solutions at the perches](../../11-solutions-at-the-perches.md) §2). A backward builder, the policy builder and a sub-builder have no `shocks`.

## 2 The policy builder

`stage.dcsn.builder.policy` is the policy builder, the builder whose outputs are the controls. Its `signature()` carries the policy's type, the set of feasible policies where the file declares a feasibility correspondence, `Γ` here, beside the value functions it reads. The clause `c(m_d) ∈ Γ(m_d)` is the feasibility condition: the consumption the policy chooses lies in the feasible set that the correspondence `Γ(x) := (0, x]` of the file gives. On the symbolic stage the builder holds the maximization of the stage file's line `optimality` as three operations, the pullback of the continuation value along the law of motion, the aggregation of the objective and the maximization itself, and then its Evaluation:

```python
print(repr(stage.dcsn.builder.policy))
print(stage.dcsn.builder.policy.signature())
print(stage.dcsn.builder.policy.list())
```

```text
Builder('cons', 'policy')
in         𝑉≻ : (a : Xa) → [−∞, ∞)
out        𝑐∼(m_d) : 𝒫({c ∈ ((m_d : Xm) → ℝ₊₊) | c(m_d) ∈ Γ(m_d)})
1  Pullback                primitive
2  optimality:Aggregation  primitive
3  optimality:Argmax       primitive  → 𝑐∼
4  Evaluation              primitive  → 𝑐∼
```

The methods file beside the stage file, `methods.bl`, types the endogenous grid method on this builder, with its grid of savings and its handler, and writes the three lines by which the method computes the policy ([Methodization](../../04-methodization.md) §1). In the methodized stage, the level that methodization makes, the policy builder holds those lines as its operations, each named here by the id of its line, and the maximization stays in the policy block as a documentation line marked `!doc`, which forms no operation and which the card prints under `Declared` ([Methods and tasks](07-methods.md) §3); the signature gains the method, the grid and the handler. In the file of this page the first line carries a complementarity condition, and each of the three lines forms its own operation. Adjacent explicit equations of a policy block form one operation, named by the id of the last of them: in the methods file `methods.egm.bl` of the buffer-stock stage `natural` the lines `InvEuler` and `endoggrid` form the operation `endoggrid:Aggregation`, which writes the candidate and the implied cash on hand ([Stage equations](../../03-field-equations.md) §3). The listing binds the parameters of `stage` and then its methods, so that its reads answer the methodized level for the rest of the page; the symbolic stage of §1 stays as the declared level, `stage.declared`:

```python
stage.bind("applications/portfolio-choice/declaration/calibration/portfolio.yml")
stage.bind("applications/portfolio-choice/declaration/stages/cons/methods.bl")
policy = stage.dcsn.builder.policy
print(policy.signature())
for name in policy.list():
    print(name)
```

```text
in         𝑉≻ : (a : Xa) → [−∞, ∞)
out        𝑐∼(m_d) : 𝒫({c ∈ ((m_d : Xm) → ℝ₊₊) | c(m_d) ∈ Γ(m_d)})
method     !egm
grid       !Cartesian(a=(a_min, a_max, n_a))
handler    "cons-port:egm"
InvEuler:Aggregation
grid:Aggregation
identification:Pullback
Evaluation
```

The four operations state the policy as the lines of the methods file's block `policy` write it, and [Operations](../../reference/operations.md) §4 states how each such line is read. `InvEuler:Aggregation` is formed by the **candidate line** `c[>] <= 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>]) ⟂ a >= 0`, which states the candidate consumption at each saving from the derivative term `D_{a}V[>]`, the derivative of the continuation value in savings. Its clause `⟂ a >= 0`, the complementary-slackness condition of the borrowing constraint, admits the interior value `𝑑𝑢𝑖𝑛𝑣(D_{a}𝑉≻(a))` alone at a positive saving and every positive value up to it at zero saving, so the operation's output is typed as a correspondence, a map to sets, `(a : Xa) ⇉ ℝ₊₊` ([Constraints](../../10-constraints.md) §4.3). `grid:Aggregation` is formed by the **grid line** `m_d[>] = a + c[>]`, the cash on hand at each saving and each value admitted there. `identification:Pullback` is formed by the **identification** `c = c[>]`: it reads the policy at that cash on hand and equates it with the candidate, a relation that must hold at every saving and every value admitted there, and its `signature()` answers the set of the feasible policies that satisfy it, which may be empty or hold several. `Evaluation` tasks that set in its declared carrier and selects no member; the handler of the method, `cons-port:egm`, stores its numerical representation of the function and asserts nothing about the set ([Methods and tasks](07-methods.md) §2; [Methodization](../../04-methodization.md) §5).

```python
print(policy["InvEuler:Aggregation"].signature())
print(policy["identification:Pullback"].signature())
```

```text
in         𝑉≻ : (a : Xa) → [−∞, ∞)
out        𝑐≻ : (a : Xa) ⇉ ℝ₊₊
in         𝑐≻ : (a : Xa) ⇉ ℝ₊₊
in         𝑚_d≻ : (a : Xa) ⇉ Xm
out        {f ∈ {c ∈ ((m_d : Xm) → ℝ₊₊) | c(m_d) ∈ Γ(m_d)} |
           ∀ a ∈ Xa, x ∈ 𝑐≻(a): (f(a + x) = x)} :
           𝒫({c ∈ ((m_d : Xm) → ℝ₊₊) | c(m_d) ∈ Γ(m_d)})
```

A line marked `!doc` forms no operation: the maximization `optimality` of the methodized stage above is one, and so is the maximization `objective` of the portfolio stage `applications/portfolio-choice/declaration/stages/port/port.bl`, which its stage file marks. An `argmax` line that is not marked `!doc` forms an operation of the kind `Argmax`, whose output is the set of maximizing policies, as `optimality:Argmax` does above and `choice:Argmax` does in the policy builder of `applications/retirement-choice/declaration/stages/ret_choice/ret_choice.bl`.

## 3 A forward builder at a policy

`stage.dcsn.builder.fwd` carries the measure at decision forward through the law of motion at the policy. It answers the same verbs, and `state_choice_measure()` besides: the joint measure of the decision state and the control under the policy the builder is stated at, the measure against which a simulated moment of a control is an integral.

```python
print(stage.dcsn.builder.fwd.list())
print(stage.dcsn.builder.fwd.state_choice_measure())
```

```text
1  Pushforward  primitive  → μ≻
mu
  ↦ measure on {m_d, c ∈ Xm × ℝ₊₊ | c ∈ Γ(m_d)} given by
    B ↦ mu({m_d ∈ Xm | (m_d ↦ (m_d, c∼(m_d)))(m_d) ∈ B})
```

A forward builder’s `.math` shows two readings. Under `!var → !var`, the law of motion updates each individual’s state, using the realized shocks and the policy at that state. Under `!measure → !measure`, the same transition maps the incoming joint distribution to the outgoing distribution. The ordinary `signature()` gives the measure inputs and outputs.

In the [buffer-stock model](../../../examples/buffer-stock/buffer_stock.md), `stage.builder["arvl_to_dcsn"].math` shows the whole transition from incoming assets to market resources. The primitive `stage.builder["arvl_to_dcsn"]["ShockDraw:ψ"].math` shows where the permanent shock enters. Its variable input is assets $k$ and its output is the pair $(k,\psi)$ with the realized shock. Its measure input is the law of assets. Extending that law by the model’s shock law gives the joint law of assets and the shock. The final push-forward then takes assets and both realized shocks to market resources, and their joint law to the resource distribution.

## 4 Grains and keys

`primitives` answers the builder with every sub-builder opened and `sub_builders` the builder with each `!node` line kept as a box; each answers the same verbs. An operation is read by its name after the builder's own, the kind compared without regard to case, `decision["pullback"]`, or by the whole name. A tuple of keys reads one level further down per element: the first names a sub-builder, the next an operation inside it. The consumption stage writes no `!node` line, so this section reads the smooth-ambiguity savings stage, whose decision builder computes a risk certainty equivalent `risk_ce` and an ambiguity certainty equivalent `ambiguity_ce`, each marked `!node`.

```python
sa = elaborate_stage(load_stage("applications/smooth-ambiguity-savings/declaration/stages/sa_savings/sa_savings.bl"))
print(sa.dcsn.builder.bwd.list())
print(repr(sa.dcsn.builder.bwd["risk_ce"]))
print(repr(sa.dcsn.builder.bwd["risk_ce", "expectation:1"]))
print(repr(sa.dcsn.builder.bwd.primitives))
```

```text
    risk_ce          sub-builder  → 𝐶𝐸∼(m_d, ν)
 1    Pullback       primitive
 2    Aggregation:1  primitive
 3    Expectation:1  primitive
 4    Aggregation    primitive
 5    Evaluation     primitive    → 𝐶𝐸∼
    ambiguity_ce     sub-builder  → 𝐴𝑀𝐵∼(m_d)
 6    Aggregation:1  primitive
 7    Expectation:1  primitive
 8    Aggregation    primitive
 9    Evaluation     primitive    → 𝐴𝑀𝐵∼
10  Aggregation      primitive    → 𝑉∼
11  Evaluation       primitive    → 𝑉∼
SubBuilder('sa_savings', 'cntn_to_dcsn.risk_ce')
Operator('sa_savings', 'cntn_to_dcsn.risk_ce:Expectation:1')
Builder('sa_savings', 'cntn_to_dcsn', primitives)
```

A key that names no operation, or two, is refused with a `KeyError` that names the keys the builder holds.

A sub-builder is one named intermediate result: the construction keeps the operations of a line marked `!node` inside a box of their own, named `<block id>.<line id>`, and the two sub-builders are the first two boxes inside the decision builder. In this stage the gross return `Ψ` is lognormal with an uncertain log mean `ν`, and `γ` is risk aversion. Each sub-builder has its own card:

```python
print(sa.dcsn.builder.bwd["risk_ce"].math)
```

```text
STAGE sa_savings / BACKWARD BUILDER cntn → dcsn (cntn_to_dcsn) / risk_ce
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   𝑉≻   : (a : ℝ₊₊) → ℝ₊₊
       ───────────────────────────────────────────────────────────────────
  out  𝐶𝐸∼  : (m_d : ℝ₊₊, ν : ℝ) → ℝ₊₊

At
  𝑐∼  : (m_d : ℝ₊₊) → ℝ₊₊,  𝑐∼(m_d) ∈ Γ(m_d)

Operations
  1  Pullback
     in: 𝑉≻                             out: 𝑉≻ ∘ 𝑔≻(·, 𝑐∼, ·)
     ─────────────────────────────────────────────────────────────────────
     rule: (𝑉≻ ∘ 𝑔≻(·, 𝑐∼, ·))(m_d, Ψ) = 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d), Ψ))

  2  Aggregation:1
     in: (1)
     out: (m_d, Ψ) ↦ 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d), Ψ))^(1 − γ)
     ─────────────────────────────────────────────────────────────────────
     rule: (m_d, Ψ) ↦ 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d), Ψ))^(1 − γ)

  3  Expectation:1
     in: (2)                            out: (m_d, ν) ↦ E_{Ψ}[(2)(m_d, Ψ)]
     ─────────────────────────────────────────────────────────────────────
     rule: (3)(m_d, ν) = E_{Ψ}[(2)(m_d, Ψ)]

  4  Aggregation
     in: (3)                            out: 𝐶𝐸∼
     ─────────────────────────────────────────────────────────────────────
     rule: 𝐶𝐸∼ = E_{Ψ}[𝑉≻(𝑔≻(m_d, 𝑐∼(m_d), Ψ))^(1 − γ)]^(1/(1 − γ))
           on (m_d, ν) ∈ ℝ₊₊ × ℝ

  5  Evaluation
     in: 𝐶𝐸∼                            out: 𝐶𝐸∼
     ─────────────────────────────────────────────────────────────────────
     rule: 𝐶𝐸∼ : (m_d : ℝ₊₊, ν : ℝ) → ℝ₊₊
──────────────────────────────────────────────────────────────────────────────
Source  sa_savings.bl
  23  CE = E_{Ψ}(V[>]^(1-γ))^(1/(1-γ))  :: [id=risk_ce, !node]

Definitions referenced
  γ     sa_savings:parameter:γ
  ν     sa_savings:distribution:ν
  Ψ     sa_savings:distribution:Ψ
  Γ     sa_savings:correspondence:Γ
  𝑔≻    sa_savings:g:dcsn_to_cntn
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

An output the file does not name is written as what produced it: an aggregation's result as the map it computes, `(m_d, Ψ) ↦ 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d), Ψ))^(1 − γ)`, and an expectation's as the expectation of the result it reads, named by the box that wrote it. The expectation symbol `E` is an operator symbol and stays roman, while the functions beside it are italic, and the type on the same line gives the sets the function is defined on. The expectation box is where the shock is integrated: the backward graph takes the expectation over `Ψ` here, and the forward graph's corresponding box extends the measure by the same declared distribution ([A piece](05-piece.md) §1). A pair of keys reaches the operation, the first naming the sub-builder and the rest resolved inside it:

```python
print(sa.dcsn.builder.bwd["risk_ce", "expectation:1"].math)
```

```text
STAGE sa_savings / BACKWARD BUILDER cntn → dcsn (cntn_to_dcsn)
  / risk_ce:Expectation:1
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Signature
  in   (m_d, Ψ) ↦ 𝑉≻(𝑔≻(m_d, 𝑐∼(m_d), Ψ))^(1 − γ)
         : (m_d : ℝ₊₊, Ψ : ℝ₊₊) → ℝ₊₊
       ───────────────────────────────────────────────
  out  (m_d, ν) ↦ E_{Ψ}[risk_ce:Aggregation:1(m_d, Ψ)]
         : (m_d : ℝ₊₊, ν : ℝ) → ℝ₊₊

Rule
  risk_ce:Expectation:1(m_d, ν) = E_{Ψ}[risk_ce:Aggregation:1(m_d, Ψ)]
──────────────────────────────────────────────────────────────────────────────
Source  sa_savings.bl
  14  Ψ ~ LogNormal(ν, σ_Ψ)
  23  CE = E_{Ψ}(V[>]^(1-γ))^(1/(1-γ))  :: [id=risk_ce, !node]

Definitions referenced
  γ     sa_savings:parameter:γ
  ν     sa_savings:distribution:ν
  Ψ     sa_savings:distribution:Ψ
  𝑔≻    sa_savings:g:dcsn_to_cntn
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## 5 The kernels of a builder

`builder.kernels(inputs=values)` accepts the complete mapping checked by [`stage.check_inputs(values)`](01-the-stage.md#51-supplied-continuation-fields), keyed by the function reading of each input. With a mapping, the builder repeats decidable checks and refuses missing, unknown or incompatible inputs. Keep the conditions returned by `check_inputs` beside the numerical calculation. Calibration and settings are separate bindings. A call without `inputs` remains available. Where a grid or law needs an unsupplied constant, its entry is a `Refusal` under `grid-requirement` or `law-requirement`.

```python
from bellman.trellis import assemble_trellis

trellis = assemble_trellis("applications/life-cycle/declaration", "spec.yml")
mortality = trellis["periods"][1]["stages"]["mortality"]
values = {mortality.cntn["V"].func: lambda z, a: 0.0, mortality.cntn["age"].func: 1}
conditions = mortality.check_inputs(values)
kernels = mortality.builder["dcsn_to_cntn"].kernels(inputs=values)
draw = kernels.laws["ShockDraw:s"]
```

The supplied age selects the survival probabilities for this occurrence. The representing function of the continuation value still leaves conditions for the caller, even though this forward builder uses only the age.

`kernels()` answers one record of the builder's kernels, of class `BuilderKernels`, from which a numerical operator is built with no stage in hand: the `Kernel` of each operation in the order it is applied, then of each derivative line, with the wires each reads and writes; then the parameters with their values and the declared sets its operations are read on. `kernels()[key]` answers the `Kernel` whose key is `key`, as `kernels()["InvEuler:Aggregation"]`, and `kernels().pieces` holds every `Kernel` of the builder in order. An entry whose kernel is an explicit function prints the kernel by its name with the names of its arguments, its parameters after the semicolon and its outputs, a derivative term the row reads standing among the arguments, `𝐺_policy.InvEuler≻(V≻, a, D_{a}V≻; ρ) → c≻` for the candidate line `InvEuler`. An entry for a row that states a relation with no explicit side, such as the identification of a policy block, prints its relation, and its `.func` is refused under `kernel-target` ([A piece](05-piece.md) §2). The record refers to no stage, so cloudpickle saves it and another process reads it. The endogenous-grid step of the portfolio–consumption application is built from two such records of the settingized level by one call of `asva`, the numerical toolkit installed beside the package, `asva.egm(stage.dcsn.builder.policy.kernels(), stage.dcsn.builder.bwd.kernels(), savings, evaluation)`, the caller reading the savings grid and the evaluation grid from the settings ([Numerical steps](../../../asva/01-numerical-steps.md) §6 states the two grids and the records that `egm` admits). The lesson `tutorials/topics/kernels.ipynb` of the repository composes one step of the decision builder from its two kernels, compiles them with Numba and passes the values of a second calibration without compiling again; [Solutions at the perches](../../11-solutions-at-the-perches.md) shows how to attach and read what a solver computes.

A builder also answers the kernel it owns. A forward builder answers `g`, the `Kernel` of its push-forward, which holds the one complete law of motion of its edge; each pullback of the backward builder of the same edge applies that law and has a record of its own under the same name. A backward value builder and a node answer `G`, the `Kernel` of their own aggregation. [A piece](05-piece.md) §2 gives the refusals of `g` and `G` and the reads of the record `Kernel`, its evaluation `.func` among them. The listing reads `stage` at the methodized level of §2:

```python
print(stage.dcsn.builder.fwd.g.math)
print(stage.dcsn.builder.bwd.G.math)
kernels = stage.dcsn.builder.policy.kernels()
print(kernels["InvEuler:Aggregation"])
print(kernels["identification:Pullback"])
```

```text
𝑔≻ : (m_d : Xm, c : ℝ₊₊) → Xa,  c ∈ Γ(m_d)
a = 𝑔≻(m_d, c) = m_d − c
𝐺≻ : (V≻ : [−∞, ∞), m_d : Xm, c : ℝ₊₊) → [−∞, ∞),  c ∈ Γ(m_d)
V∼ = 𝐺≻(V≻, m_d, c) = 𝑢(c) + V≻
InvEuler:Aggregation
  function  𝐺_policy.InvEuler≻(V≻, a, D_{a}V≻; ρ) → c≻
  wires     𝑉≻ → 𝑐≻
identification:Pullback
  relation  equation 𝑐∼ = 𝑐≻; unknowns c
  wires     𝑐≻, 𝑚_d≻ → {f ∈ {c ∈ ((m_d : Xm) → ℝ₊₊) | c(m_d) ∈ Γ(m_d)} | ∀ a ∈ Xa, x ∈ 𝑐≻(a): (f(a + x) = x)}
```

`kernels().grids` holds the realized grid of each task within the builder that types a grid, by the address of the task: the grid's points at the bound settings and calibration, a `RealizedGrid` with the word of its outer constructor, its coordinates in their declared order and its finite points in the order they are constructed, a repeated point held once ([Methodization](../../04-methodization.md) §3.2 gives the grid entry). For a sub-builder it holds the tasks of the sub-builder's own node, and a grid typed at a declared function, outside every builder, stands in the record of no builder. On a version with no bound settings `grids` is `None`, since the counts and the bounds of a grid are settings. Where the construction cannot establish a grid's points and every property the grid requires, the task holds instead the `Refusal` that says why, under the rule [`grid-requirement`](../../reference/refusals.md#grid-requirement) and at the position of the entry, and the record prints it after `not constructed:`. Among the reasons are a coordinate of the task that no factor names; a factor of a feasible control written in `!Cartesian` without `!Fibred`, which is a family of grids, one at each state, and no one grid; and a fibre of two controls, whose joint sampling is unsupported. The construction supplies no default in any of these cases. The listing reads `stage` at the methodized level of §2, which holds no settings, then binds its settings and reads the settingized level:

```python
print(stage.dcsn.builder.bwd.kernels().grids)
stage.bind("applications/portfolio-choice/declaration/settings/cons.yml")
for builder in (stage.dcsn.builder.policy, stage.dcsn.builder.bwd):
    for address, grid in builder.kernels().grids.items():
        print(f"{address:<22} {grid}")
```

```text
None
policy                 !Cartesian on (a), 800 points: (1e-06,), (0.12515744430538173,), (0.2503138886107635,), …, (100,)
cntn_to_dcsn.evaluate  !Cartesian on (m_d), 100 points: (0.01,), (0.11090909090909092,), (0.21181818181818182,), …, (10,)
```

The grid of savings of the endogenous grid method, `!Cartesian(a=(a_min, a_max, n_a))`, is the 800 equally spaced points from `a_min` to `a_max` that the settings give, and the grid of resources at the decision builder's Evaluation, `!Cartesian(m_d=(m_min, m_max, n_m))`, is the 100 equally spaced points from `m_min` to `m_max`; a coordinate prints as an integer where its value is one.

### 5.1 Detached numerical data

| Record attribute | Contents |
|---|---|
| `grids` | Realized points or a refusal, by the address of the grid entry. |
| `grid_factors` | Operands, coordinate domain and requirements for a supported one-factor grid whose points a handler places. A feasible factor also includes its bound feasibility correspondence. The handler checks its points against these data. |
| `laws` | The conditional law of each expectation, including a separately recorded derivative integrand, and the joint law of each shock draw. Entries use the piece's key. |
| `guards` | Predicates and compiled Boolean functions that select where a piece output or derivative argument is needed. Entries use the piece's key and then identify each guarded object. An output without a guard is used unconditionally. |
| `pieces` | The `Kernel` of each operation in order of application, then of each derivative line; `kernels()[key]` reads one by its key, and `K["V"]` the component of one output, which reads only the arguments of that output. |

The law records substitute bound parameters and the supplied constants. They retain any state, control or parent-shock coordinates still needed by the law. If a supplied table or callable still needs such an argument, the detached declaration retains its value and declared set in `bindings`. A numeric handler may [specialize the declaration](../../reference/laws.md) at those coordinates.

When evaluating a formula by cases, the handler uses the guard before evaluating a continuation function or starting an expectation. A pullback guard uses the coordinates before the law of motion. A guard within an expectation selects integrand values at the shock points under the original law. The handler keeps the original weights. An extracted expectation's result is an argument of the enclosing kernel, and `Kernel.fallback` supplies the part valid where its local expectations are inactive. [A piece](05-piece.md) §2 gives the order of the arguments of the plain function `Kernel.func.compiled`.

## 6 Forward transition matrices

`stage.builder["dcsn_to_cntn"].tmat` reads the matrix supplied for the forward builder from decision to continuation. The matrix has one row per source grid point and one column per destination grid point. A row of masses at the source advances by multiplication on the right.

The record identifies the source and destination coordinates and grids, the policy and law of motion, the rule allocating mass to grid points, and the measure used for the transition. A matrix for an entire period also depends on the intermediate builders and their connections. [Transition matrices](../../11-solutions-at-the-perches.md#3-transition-matrices)

## 7 Handlers of a builder

`stage.builder["policy"].handlers()` lists the handler entries at the policy builder or its parts. A **handler** computes its whole operator ([Handlers](../../04a-handlers.md)), so a methods file names either one handler at the builder or handlers at its parts. Methods, grids and settings may still be typed inside a handler's task.

The answer is a `Rows` listing with columns `task` and `handler`. A sub-builder answers its own entries, or the entry at a surrounding line or builder when no handler is named within it. With no handler within or around the builder, the listing is empty and prints `none`. Each row names the task where the handler was written; the read does not copy a builder's entry to every inner address. The [graphs](03-build.md#6-handlers-of-the-graphs) and [operations](05-piece.md#7-handlers-of-an-operation) answer the same read at their levels.
