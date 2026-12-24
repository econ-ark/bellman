---
title: Variables and functions
tags:
  - docs/api
  - field
date: 2026-11-23
audience: user
type: api
topic: [stage-object]
---

<a id="quantities"></a>

# Variables and functions

> [!summary]
> A variable of a stage is read at its perch by its name: `stage.cntn["V"]` reads the value at the continuation perch. The read answers the variable's **address**, an object of class `ObjectHandle`, whose readings select the objects that the variable stands for: `.var` the population variable, `.func` the representing function, `.dist` the law of a state and `.d["a"]` a derivative. A perch answers the joint law of its states, `stage.cntn.dist`, and the listing of its variables, `stage.cntn.list()`. `.math` prints the mathematical signature of each reading before any numerical object exists, and `.disp` gives its symbol in LaTeX and in SymPy. A numerical call evaluates an implementation that a caller supplies.

> [!info]- Relationship with other documents
> **Builds on** — [The stage](01-the-stage.md) and [The initial diagrams](02-initial.md), which explain the stage object and the connections between its variables.
> **Formal account** — [Kinds and sorts](../../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md), which defines the types used by the diagrams and, in its §6, the population variable of each declared name.
> **See also** — [Solutions at the perches](../../11-solutions-at-the-perches.md), which shows how to attach and read results.

## 1 Written names

A **perch** is a named node of the stage with an associated information set: the arrival, decision and continuation perches are `stage.arvl`, `stage.dcsn` and `stage.cntn` ([Perch](../../../wiki/perch.md)). A variable is read at its perch by its name: `stage.cntn["V"]` reads the value at the continuation perch, and `stage.dcsn["V"]` the value at the decision perch. Both reads give read-only views. A key may also carry the mark of its perch as the stage file writes the name, so that `stage.cntn["V[>]"]` reads the same variable; these pages write the key without the mark. In a stage file `[>]` marks continuation, `[~]` marks decision and `[<]` marks arrival, and `stage.dcsn["m[~]"]` reads the decision state. A mark is a convention of spelling: the perch at which a name is read states where its variable stands.

The examples read the buffer-stock stage with the natural borrowing constraint, `applications/buffer-stock/declaration/stages/natural/natural.bl`, held under one name by a [`Stage`](01-the-stage.md#1-making-a-stage) and bound by its three **layering steps** in their order, parameterization, methodization and settingization ([The layering steps](09-binding-verbs.md)). The model's files declare no setting, so settingization binds the empty mapping `{}`. Each step makes a further **level** of the stage. Every read on `stage` answers the settingized level, the latest level, and the declared level, `stage.declared`, stays as it was elaborated.

The stage also reads a variable by the name that the stage file writes, mark included, and answers the address that the read at the perch answers: `stage["V[<]"]` equals `stage.arvl["V"]`, and `stage["a"]` reads savings at continuation, which the file writes without a mark. The stage reads every variable by its name with the mark of its own perch as well. Savings stand at continuation, so that `stage["a[>]"]` equals `stage["a"]`, and consumption stands at decision, so that `stage["c[~]"]` equals `stage["c"]`. A name with the mark of another perch is another variable or none: the discounting stage of the portfolio-choice application writes `a` at arrival and `a[>]` at continuation, and each key reads its own variable.

A block may keep a variable unchanged, and the variable then stands at more than one perch under one name ([Kinds and sorts](../../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §5, Step 2). The file types a name where a block header lists it with its set or its type, as `age : Ages @ !vlu @ !cnst`, and the name without a mark is read at that perch. The mortality stage of the life-cycle application types `age` at continuation, and each backward block keeps it, so that `stage["age"]` equals `stage["age[>]"]`, and `stage["age[~]"]` and `stage["age[<]"]` read it at decision and at arrival. Where a file types one name for two variables, one of them at decision, the name is read at decision. These pages write the read at the perch, which states where the variable stands.

The stage refuses a key that names no variable: a name with the mark of a perch at which no variable of that name stands, as `stage["c[<]"]`; a name without the mark that the file writes on it at every perch; and a name that the file types for two variables, at arrival and at continuation, and for none at decision. A parameter is refused as well, and is read at `stage.par["β"]`. A shock, which stands at an edge and at no perch, is refused at the stage and at every perch, and is read at the forward builder that draws it, `stage.builder["arvl_to_dcsn"].shocks["ψ"]` ([A builder](04-builder.md) §1). Each refusal of a declared name names the read to write instead:

```python
from bellman.stage import Stage, load_stage

folder = "applications/buffer-stock/declaration/"
stage = Stage(load_stage(folder + "stages/natural/natural.bl"))
stage.bind(folder + "calibration/natural.baseline.yml")
stage.bind(folder + "stages/natural/methods.egm.bl")
stage.bind({})
value = stage.cntn["V"]
print(repr(stage))
print(type(value).__name__, value == stage.cntn["V[>]"])
print(stage["V[>]"] == value, stage["c[~]"] == stage["c"] == stage.dcsn["c"])
for read in (lambda: stage["c[<]"], lambda: stage.arvl["ψ"]):
    try:
        read()
    except KeyError as refusal:
        print(refusal.args[0])
```

```text
Stage('natural', settingized)
ObjectHandle True
True True
stage 'natural': 'c[<]' names no variable at arrival; 'c' is read at decision as stage["c"], at continuation as stage["c[>]"]; stage.variables() lists every declared name
stage 'natural': a variable is read at its own perch by its name, with or without the mark of that perch; 'ψ' names no variable at arrival, whose variables are V, h_min, k; 'ψ' is a shock, which stands at an edge and not at a perch, and is read at the forward builder that draws it, stage.builder["arvl_to_dcsn"].shocks["ψ"]; stage.variables() lists every declared name
```

Within a perch, a name belongs to a declaration of the stage file or, on the methodized stage, to a name that a line of the methods file writes. Two perches can use one name for different variables: `stage.cntn["V"]` and `stage.dcsn["V"]` are the values at continuation and at decision, which the stage file writes as `V[>]` and `V`. Each function has its own ordered arguments and codomain, and a function attached at one perch can return a value in the state space of another perch. In the mathematical notation, italic letters denote functions and roman letters denote population variables.

In buffer stock, `stage["h_min[>]"]` reads incoming minimum human wealth, a constant at the continuation perch; `check_inputs` and `supply` take its value under the key `stage["h_min[>]"].func`. Minimum human wealth at decision adds the income while unemployed to its continuation input, by the line `h_min = ξ_u + h_min[>]`, and is read as `stage["h_min"]`; at arrival it is read as `stage["h_min[<]"]`. The borrowing bound on savings is −`h_min[>]`, minus incoming minimum human wealth, as the feasible set of consumption `𝒞(x : Xm) := (0, x + h_min[>])` of the stage file states.

`stage.variables()` lists every declared name, the shocks among them, and also the declarations without a wire in an initial diagram, such as a multiplier that a block declares in its body. Use the definitions table for an authored function such as utility and the parameter table for a parameter. [The stage](01-the-stage.md) · [The definitions table](08-definitions.md) · [Parameters and settings](06-par-and-settings.md)

A perch lists its own variables: `stage.cntn.list()` prints each variable of the continuation perch with its role, the state first, then the status of each function, `never supplied` until `supply` fills it, and last the shocks drawn before the perch. On the methodized stage the auxiliary variables that the lines of the methods file write stand among them (§2).

```python
print(stage.cntn.list())
```

```text
a       state
V       value      never supplied
h_min   value      never supplied
c       auxiliary  never supplied
m       auxiliary  never supplied
shocks drawn before this perch: ψ, ξ
```

<a id="2-field-and-function"></a>

## 2 Variable and function

The read at a perch answers the variable's **address**, an object of class `ObjectHandle`. Two reads of one name on one stage compare equal, with or without the mark. The address answers `name`, `sort`, `args` and `list()`, and four readings, each an object of its own that answers its own verbs:

| Reading | Object | Callable |
|---|---|---|
| `value.var` | population variable | never |
| `value.func` | representing function | once a function is supplied |
| `stage.cntn["a"].dist` | law of a state, the marginal of the measure of its perch | never |
| `value.d["a"]` | derivative in a coordinate, itself an address (§3) | through its `.func` |

The address also answers `describes`, the note that the stage file writes for the variable: the quoted entries of the declaration line of its name, joined by `; `, as `stage.par["β"].describes` joins those of a parameter ([Stage syntax](../../01-stage.md) §2). One note stands for a name at every perch, so that `stage["V[<]"]`, `stage["V"]` and `stage["V[>]"]` answer one text. A shock without a note on the line of its set answers the note of the line of its law: on the natural stage, `stage.builder["arvl_to_dcsn"].shocks["ψ"].describes` answers `permanent shock, E[ψ] = 1`. A name without a note, and a stage built without its text, answer the empty text.

The **population variable** is the variable taken across the individuals of a population: a random variable on the population space Ω, whose outcomes stand for the histories of individuals, with values in the declared set ([Kinds and sorts](../../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §6). It exists before any simulation and takes no call. The **representing function** gives the variable's value at the state coordinates on which that value depends; `value.args` gives those coordinates in order. A supplied sample records observations of a population variable with individual identifiers, dates and weights, and §5 gives its read ([Population samples](../../11-solutions-at-the-perches.md#2-population-samples)).

`.math` of a reading prints its mathematical signature and needs no numerical object: it answers before `supply` and after `discard`, the verb that releases a supplied object. `.math` of the address itself prints the declaration of the variable: its name, its declared set, its role and its perch. A **sort** records the classification of a wire: the identity of the variable, the kind of the wire, its perch, its role and its declared set. `value.sort` is the sort of the initial wire, and `value.var.sort` and `value.func.sort` are the sorts of its two images, as a population variable and as a function. The supplier of a function determines which Python arguments, array shapes and return values its callable supports.

```python
print(value.math)
print(value.var.math)
print(value.func.math)
print(value.func.math.latex)
print([coordinate.name for coordinate in value.args])
print(value.sort, value.var.sort, value.func.sort, sep="\n")
```

```text
V≻ : ℝ @ !vlu @ !cntn
V≻ : Ω → ℝ,  known at the continuation perch
𝑉≻ : (a : Xa) → ℝ
V_{\succ} : (a : Xa) \to  \mathbb{R}
['a≻']
natural:cntn:V
natural:var:cntn:V
natural:function:cntn:V
```

A state coordinate has no representing function, and `stage.cntn["a"].func` is refused. The perch itself answers the joint law of its states, `stage.cntn.dist`, the measure of the perch. Where a forward builder of the stage writes that measure, its `.math` prints the rule of the push-forward that gives it, here the law of motion at the policy carrying the measure at decision forward; the measure at arrival is an input of the stage and prints no rule. The reading `.dist` of a state is the law of that state alone, the marginal, on its coordinate, of the measure of its perch ([Kinds and sorts](../../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §6). Savings is the one state of the continuation perch, so its law is the whole measure:

```python
print(stage.cntn.dist.math)
print(stage.cntn["a"].dist.math)
```

```text
μ≻ : finite measure on Xa
μ≻(B) = μ∼({m ∈ Xm | 𝑔≻(m, 𝑐∼(m)) ∈ B})
μ_a≻ : finite measure on Xa
μ_a≻ = μ≻
```

Where a perch has two state coordinates, the reading `.dist` of each answers its own marginal, and its `.math` states the marginal as a rule on the measure of the perch; the package computes no marginal. The arrival perch of the consumption stage of the portfolio application has the states `m` and `l`, and the listing prints the joint law and the marginal on `l`:

```python
portfolio = Stage(load_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl"))
print(portfolio.arvl.dist.math)
print(portfolio.arvl["l"].dist.math)
```

```text
μ≺ : finite measure on Xm × ℝ₊
μ_l≺ : finite measure on ℝ₊
μ_l≺(B) = μ≺({m, l ∈ Xm × ℝ₊ | l ∈ B})
```

For example, in the life-cycle stage the decision policy takes both productivity and cash on hand. At continuation the value function takes productivity and savings, while the age constant takes no state arguments. [Life-cycle declaration](https://github.com/econ-ark/bellman/blob/main/applications/life-cycle/declaration/stages/consumption/consumption.bl)

In the buffer-stock stage, the decision state is cash on hand m and the continuation state is savings a.

| Stage read | Meaning |
|---|---|
| `stage.dcsn["m"]` | Decision cash on hand m, written `m` in the stage file. |
| `stage.dcsn["c"].func` | The consumption policy 𝑐∼, a function of decision cash on hand m. |
| `stage.cntn["c"].func` | The endogenous grid method's candidate consumption function 𝑐≻, a function of savings a. |
| `stage.cntn["m"].func` | The method's map 𝑚≻ from savings to implied decision cash on hand, 𝑚≻(a) = a + 𝑐≻(a). |

Two reads of variables on this page need the methods file, and so the methodized stage: `stage.cntn["c"]` and `stage.cntn["m"]`, which read the names `c[>]` and `m[>]` that the lines of the endogenous grid method write. The stage reads them as `stage["c[>]"]` and `stage["m[>]"]`, which differ from the control `stage["c"]` and the decision state `stage["m"]`. On the declared level, `stage.declared`, both are refused with a `KeyError`. The derivative `stage.dcsn["V"].d["m"]` needs the methodized stage too, since the derivative line `D_{m}V = 𝑑𝑢(c)` that it reads stands in the methods file (§3): on the declared level the read answers the address, and its `.math` is refused, since no line of the stage file states the derivative. The names `c[>]` and `m[>]` are **auxiliary variables**: a line of the methods file defines each, no block header lists it and no declaration introduces it ([Kinds and sorts](../../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md) §5, Step 2). The methods file introduces `m[>]` on its second line, `m[>] = a + c[>]`, and evaluating 𝑚≻ at a saving gives a value in the decision state space. [Buffer-stock method](../../04-methodization.md)

```python
print(stage.cntn["c"].func.math)
print(stage.cntn["m"].func.math)
print(stage.dcsn["c"].func.math)
```

```text
𝑐≻ : (a : Xa) → ℝ₊₊
𝑐≻(a) = 𝑑𝑢𝑖𝑛𝑣(β · ℒ · D_{a}𝑉≻(a))
𝑚≻ : (a : Xa) → Xm
𝑚≻(a) = a + 𝑐≻(a)
𝑐∼ : (m : Xm) → ℝ₊₊,  𝑐∼(m) ∈ 𝒞(m)
𝑐∼(m) = 𝑐≻(a)                                             at m = 𝑚≻(a), a ∈ Xa
```

The rule printed under the policy is the method's identification line, `c[~] = c[>]`: the policy at the implied cash on hand `m = 𝑚≻(a)` of each saving `a` in `Xa` equals the candidate there, and the rule names the decision state `m` as the argument of the policy. The function of an auxiliary name takes as its codomain the declared set of the variable of the same name at another perch: `𝑐≻` takes `ℝ₊₊` from the control `c`, and `𝑚≻` takes `Xm` from the state `m`. The population variable of an auxiliary name, `stage.cntn["c"].var.math`, prints `UNRESOLVED[c; result set]` in place of a set, since no declaration gives the auxiliary variable itself a set.

For a joint decision, each control's `.func.math` gives its component function, its range and its feasibility condition. A component is feasible when some choice of the other components completes a feasible joint policy. The policy builder's output wire retains the set of joint policies. [Policy components](05-piece.md#6-types-and-defining-expressions)

## 3 Derivatives

A derivative belongs to a representing function and one of its coordinates. `.d["a"]` reads it as an address of its own: its `.func` is its one callable, its `.math` prints its rule or its requirement, and its `.d` reads a derivative of higher order, so that `value.d["a"].d["a"]` is the address of the second derivative in savings, whose `.math` is refused where no line states or reads it. In buffer stock, `stage.dcsn["V"].d["m"]` reads the derivative of decision value in cash on hand, which the derivative line of the methods file states, and `stage.cntn["V"].d["a"]` reads the derivative of continuation value in savings, which the endogenous grid method reads and no line states. That derivative is supplied beside the continuation value, under the key `stage.cntn["V"].d["a"].func` of `supply`. It is no key of `check_inputs`, which takes the function reading of each continuation input alone. For the decision derivative `.math` gives the retained equation, and for the continuation derivative it gives the requirement. The kernel of the derivative line, a function of the arguments that its right side reads, is read at `stage.dcsn["V"].d["m"].kernel` ([A piece](05-piece.md) §2). [A piece](05-piece.md) · [Solutions at the perches](../../11-solutions-at-the-perches.md)

```python
print(stage.dcsn["V"].d["m"].math)
print(value.d["a"].math)
```

```text
D_{m}𝑉∼(m) = 𝑑𝑢(𝑐∼(m))
continuation-input: A line reads the derivative D_{a}𝑉≻ of the continuation
  input 𝑉≻ in a, and no line states it, so it is supplied with the input.
  [required]
```

`stage.dcsn["V"].d["m"].math.sympy` gives the decision equation with 𝑉∼ differentiated in its own argument m. The arrival equation reads this marginal value at the resources given by the transition, and the factor from differentiating the transition stands in the authored arrival line, `D_{k}V[<] = E_{ψ,ξ}(R * (𝒢*ψ)^(-ϱ) * D_{m}V)`.

## 4 Symbolic rules

`.latex` renders a signature or a retained rule independently of the numerical results, and `.disp` gives the symbol of a reading alone, in LaTeX and in SymPy: the italic 𝑉≻ for the function, the roman V≻ for the population variable and the derivative of the function for a derivative. The `symbolic` installation extra supplies SymPy for `.sympy` reads. An unsupported symbolic form raises `NotImplementedError`, as the SymPy symbol of a measure does.

```python
for reading in (value.func, value.var, value.d["a"]):
    print(reading.disp.latex, "|", reading.disp.sympy)
```

```text
V_{\succ} | V_succ
\mathrm{V}_{\succ} | V_succ
D_{a}V_{\succ} | Derivative(V_succ(a), a)
```

The table gives the symbolic objects for the continuation function and the two forms of the decision equation.

| Query on the buffer-stock stage | Symbolic object |
|---|---|
| `stage.cntn["V"].func.math.sympy` | The continuation function applied to savings, `V_succ(a)`. |
| `stage.definitions["cntn_to_dcsn.value"].sympy` | A tuple containing the retained equation at a point, with continuation value and consumption as inputs. |
| `stage.builder["cntn_to_dcsn"].signature().outputs[0].rules[0].sympy` | The declared equation at the policy, with the continuation function applied to the law of motion. |

```python
print(stage.cntn["V"].func.math.sympy)
print(stage.definitions["cntn_to_dcsn.value"].sympy)
print(stage.builder["cntn_to_dcsn"].signature().outputs[0].rules[0].sympy)
```

```text
V_succ(a)
(Eq(V, V_succ*(L*β) + u(c)),)
Eq(V_sim(m), (L*β)*V_succ(g(m, c_sim(m))) + u(c_sim(m)))
```

The authored utility function is available as `stage.definitions["natural:function:𝑢"].sympy[0]`. Where a methods file gives decision value by an explicit expression, as the `!explicit` method of the perfect-foresight application does, the expression is a line of the block `cntn_to_dcsn` of the methodized stage, and its kernel is the aggregator `stage.builder["cntn_to_dcsn"].G`, whose component `G["V"]` is the kernel of the value alone ([A piece](05-piece.md) §2). [The definitions table](08-definitions.md) · [A builder](04-builder.md)

## 5 Numerical reads

`supply` attaches numerical objects to a stage that holds its parameters, its methods and its settings, each object under the reading it fills; on `stage` that stage is the settingized level, and `supply` returns the object it is called on ([Solutions at the perches](../../11-solutions-at-the-perches.md) §1). A numerical read then calls the reading:

```python
continuation = lambda a: -1 / (1 + a)
stage.supply(
    {
        value.func: continuation,
        value.d["a"].func: lambda a: 1 / (1 + a) ** 2,
        stage.cntn["h_min"].func: 0.0,
    },
    record={"run": "example"},
)
print(value.func(1.7), value.d["a"].func(1.7), stage.cntn["h_min"].func())
print(value.func.supplied is continuation)
print(stage.cntn.list())
```

```text
-0.37037037037037035 0.1371742112482853 0.0
True
a       state
V       value      filled
h_min   value      filled
c       auxiliary  never supplied
m       auxiliary  never supplied
shocks drawn before this perch: ψ, ξ
```

| Read | Result when supplied |
|---|---|
| `value.func(1.7)` | Continuation value at savings of 1.7. |
| `value.d["a"].func(1.7)` | The continuation derivative at savings of 1.7. |
| `stage.cntn["h_min"].func()` | The whole supplied value of the constant. |
| `value.func.supplied` | The object supplied under `value.func` itself, here the function `continuation`. |
| `value.val.num` | Compatibility read for the supplied sample of continuation values, indexed by history. |

Call a constant's function with no arguments to obtain the entire supplied value, including a table or a function. `value.func.supplied` answers the supplied object itself, and `value.d["a"].func.supplied` the object supplied for the derivative, so that a solver reads back the interpolant or the table it supplied; the listing of the perch marks each supplied function `filled`. Calling a control's function evaluates the supplied policy component at the decision state. A numerical read before `supply`, or after `discard` has released the object, is refused under the rule `supplied-result`, and the signature stays readable at `.math`. A supplied object belongs to the stage occurrence it was supplied to: a copy and a saved stage hold none of the supplied objects ([The stage](01-the-stage.md) §5), and in a trellis `supply_trellis` attaches results to the occurrence at a position ([Solutions at the perches](../../11-solutions-at-the-perches.md) §4).
