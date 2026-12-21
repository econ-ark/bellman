---
title: Method types
tags:
  - docs/reference
  - catalogue
  - methodization
audience: user
type: reference
---

# Method types

> [!summary]
> A **method type** is a numerical method that a methods file can type at a task of a stage, such as `!egm` or `!gauss_hermite`, and a **grid constructor** is a word that writes the grid of a task, such as `!Cartesian`. This page holds one entry for each method type the package admits, registered representation families included, and one for each grid constructor: what it is, how a methods file declares it and where, its arguments, what it is compatible with, an example, whether a numerical implementation is identified, and its links. The entries are printed from the records the package's checks read, so that an entry and the checks cannot differ, and an entry that names a word absent from them is refused.

> [!info]- Relationship with other documents
> **Builds on** — [Methodization](../04-methodization.md): how a methods file types a method, a grid and a handler at a task of a stage and declares its settings.
> **Formal account** — [Methods](../../bellman-calculus/06-Methods.md): the method and the grid as components of an operator's signature; [Operators](../../bellman-calculus/catalogues/operators.md): the operations the methods realize.
> **See also** — [Handlers](../04a-handlers.md): the programs named at operator tasks and their cover of the parts; [Expression forms](forms.md): the forms a stage file writes, among them the operators `E`, `argmax` and `solve` at which a method may be typed; [Refusals](refusals.md): the rules `method-admission`, `method-setting-declared`, `component-typed-twice`, `grid-coordinate`, `grid-setting-declared`, `grid-bounds` and `method-option-value`; the wiki entries [methods](../../wiki/methods.md) and [grid](../../wiki/grid.md).

<a id="1-reading-the-table"></a>

## 1 Reading an entry

Each entry has the same parts in the same order.

- **Declaration** is the entry a methods file writes, `<task>.method : !word` or `<task>.grid : !Word(…)`, with the tasks at which it may stand. The task is written as [Methodization](../04-methodization.md) §2 writes it, in the bracket of the block that holds the operator or at file level with the full path. A word with a hyphen, `!gauss-hermite`, is written in a methods file with an underscore, `!gauss_hermite`, and the package reads the two as one word. The kinds of task are those `stage.tasks()` prints ([Methods and tasks](../API/stage/07-methods.md) §1): a whole [builder](../../wiki/builder.md), named by the id of its [block](symbols-conventions.md#5-equations-and-nodes); a line marked `!node` or any other line with an id, named `<block id>.<line id>`; a defined function; and the occurrences of an operator, named by its head in one line, in a block or in the whole stage. The head `evaluate` names the [Evaluation](operations.md#evaluation) that closes a builder, `cntn_to_dcsn.evaluate`, and each object it stores, `cntn_to_dcsn.evaluate[V]`.
- **Type parameters** index the type, such as the domain X of a grid; the task supplies each one, and none is a keyword a methods file writes.
- **Arguments** are the keyword arguments the package reads, each with the kind of value it takes, what leaving it out means, its restrictions and its meaning. A number that a keyword takes is written as the name of a declared setting, so that the number stands in the settings file, and an entry that writes the number itself is refused ([Methodization](../04-methodization.md) §3.1). A keyword the entry does not list is admitted and kept for the [handler](../../wiki/handler.md) that carries the method out, which reads it or refuses it.
- **Compatibility** names the grid or the data the method reads, the conditions [settingization](../API/stage/09-binding-verbs.md) checks once the settings have values, and the obligations listed before numerical use; `stage.obligations()` lists a method's condition, and the package does not check it.
- **Example** is a small declaration with its meaning.
- **Availability** states the language's admission and, separately, whether a numerical implementation is identified. Admission alone establishes no numerical support.
- **Links** give the formal definition, the section of [Appendix E.3](../../bellman-calculus/catalogues/operators.md) that defines the object the method realizes where its tasks name an operator, the related entries, and the location of the definition in the package with its public link, or the statement that no exported revision holds it yet.

An entry that names a word absent from the records is refused (`syntax`), and so is a word typed at a task of a kind its entry does not admit (`method-admission`), one component written twice with different content (`declared-twice`) or typed at one task by two paths (`component-typed-twice`), and a typing of the derivative operator `D` (`no-method-for-derivative`). Settingization checks the values: a keyword's value outside the set its entry names is refused under `method-option-value`, and a grid's bounds out of order, outside the declared set or with a count below two under `grid-bounds` ([Refusals](refusals.md)). A method's entry that writes a number among its arguments is refused under `method-setting-declared`. A factor that writes a number, or names a setting no methods file declares, is refused under `grid-setting-declared`, and a factor keyed by a name that is no coordinate of the function at the task, or a grid written at a task whose method reads none, under `grid-coordinate`. A task without a grid entry, and a coordinate that no factor names, take the default, the product over the states of the perch the method's entry names, with no number supplied.

> [!note] Grids and the model's sets
> A grid is a numerical object, the finite set of points at which a function is computed and between which it is interpolated. Changing it changes the approximation and leaves the model as it was. A finite set of alternatives the household chooses from is part of the model and is declared in the stage file, and the scalars that define it are parameters.

<!-- reference-table -->

<a id="2-the-table"></a>

## 2 The methods

Each method stands at the tasks this index names; the entries follow it in the order of the method table.

| site | methods |
|---|---|
| operator `E` | [`!gauss-hermite`](#gauss-hermite), [`!quadrature`](#quadrature), [`!exact`](#exact), [`!exact-markov`](#exact-markov), [`!markov`](#markov), [`!markov-expectation`](#markov-expectation), [`!sum`](#sum), [`!tauchen`](#tauchen), [`!monte-carlo`](#monte-carlo) |
| operator `argmax` | [`!egm`](#egm), [`!argmax`](#argmax), [`!golden_section`](#golden-section), [`!scipy-bounded`](#scipy-bounded), [`!root-find`](#root-find) |
| operator `evaluate` | [`!Linear`](#linear), [`!pchip`](#pchip), [`!closed-form`](#closed-form) |
| operator `solve` | [`!euler-root`](#euler-root), [`!root-find`](#root-find), [`!newton`](#newton), [`!analytic-inverse`](#analytic-inverse) |
| operator `upper_env` | [`!FUES`](#fues) |
| a defined function | [`!Linear`](#linear), [`!pchip`](#pchip), [`!closed-form`](#closed-form), [`!analytic-inverse`](#analytic-inverse) |
| a line marked `!node` | [`!euler-root`](#euler-root), [`!Linear`](#linear), [`!pchip`](#pchip), [`!closed-form`](#closed-form), [`!analytic-inverse`](#analytic-inverse), [`!FUES`](#fues) |
| a whole builder | [`!egm`](#egm), [`!valuemax`](#valuemax), [`!euler-root`](#euler-root), [`!explicit`](#explicit), [`!deterministic`](#deterministic), [`!transition-matrix`](#transition-matrix), [`!identity`](#identity), [`!monte-carlo`](#monte-carlo), [`!argmax`](#argmax) |

<a id="egm"></a>

### 2.1 `!egm`

In the endogenous grid method, the lines of the method's block invert the first-order condition on a grid of end-of-period savings to give the policy pairs, each a choice and the decision state at which it is chosen.

**Declaration.** `<task>.method : !egm`, at a whole builder and an occurrence of the operator `argmax`.

**Type parameters.** `X` is inferred from the attachment site. It is the set of states on which the method's grid lies; the task and the method's row determine it. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** Its grid lies on the states of the continuation perch; the grid constructors its task admits are [`!Cartesian`](#cartesian) and [`!Points`](#points). The obligation `euler-eligibility` states that the method's equations give the maximizer of the declared line where the declared objective is concave and continuously differentiable in the control inside the set from which the control is chosen; at a bound of that set the method's equation holds only with its complementarity condition; in a consumption and saving stage this is so where the continuation value 𝑉≻ is concave and continuously differentiable above the savings bound, with a positive right derivative at the bound, finite or infinite; where that derivative is infinite, consumption tends to zero at the bound, a point outside a strictly positive consumption domain; where it is finite, the constraint binds below some level of resources, and the method's equation holds there only with its complementarity condition. Its grid lies on the continuation states, written by the builder's grid entry or taken as the default product over those states. Its block's lines stand in place of the declared lines, which stay in the block marked `!doc`. A representation at the builder's closing Evaluation reads the pairs it selects and takes no grid there. A block of explicit formulas that reads no value input is refused, naming `!explicit`. The condition `euler-eligibility` is listed among the obligations and checked by nothing.

**Example.**

```text
policy.method : !egm
policy.grid : !Cartesian(a=(a_min, a_max, n_a))
```

The policy builder is solved by the endogenous grid method on `n_a` evenly spaced savings from `a_min` to `a_max`.

**Availability.** Admission: a row of the method table, admitted at a whole builder and an occurrence of the operator `argmax`. Numerical implementation: Application handlers realize it, such as `cons-port:egm` of the consumption-portfolio application and `asva:make_egm_1d` of the asva package; the package itself solves nothing.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#9-the-methodized-stage); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!explicit`](#explicit), [`!euler-root`](#euler-root), [`!valuemax`](#valuemax) and [`!Linear`](#linear); source `stage/method_rows.py`, `ROWS_BEFORE`, line 183; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"egm"`.

<a id="valuemax"></a>

### 2.2 `!valuemax`

<a id="vfi"></a>The value of a backward builder is the maximum of the declared objective over the control at each point of its grid, given the continuation value. The literature's value function iteration applies the method once in each period.

**Declaration.** `<task>.method : !valuemax`, at a whole builder.

**Type parameters.** `X` is inferred from the attachment site. It is the set of states on which the method's grid lies; the task and the method's row determine it. A type parameter is no source keyword.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `tol` | positive real | Optional: when it is left out, the numerical handler chooses. | none | The tolerance at which the iteration of the value stops. |
| `n_c` | positive integer | Optional: when it is left out, the numerical handler chooses. | none | The number of candidate levels of the control the search compares at each point of the grid. |

A keyword the record does not list is retained for the numerical handler.

**Compatibility.** Its grid lies on the states of the perch at which the function the task holds stands; the grid constructors its task admits are [`!Cartesian`](#cartesian), [`!Points`](#points) and [`!Fibred`](#fibred). Its grid lies on the states of the builder's output perch and may write a feasible factor for the control it searches over; where no grid is written the default product over those states stands. The values of `tol` and `n_c` are checked at settingization. A methods file may still write the former name `!vfi`, which reads this row; its binding then warns and names `!valuemax`.

**Example.**

```text
cntn_to_dcsn.method : !valuemax(n_c=n_c)
```

The value of the decision value builder is the maximum over the control, found by comparing `n_c` candidate levels of the control at each point.

**Availability.** Admission: a row of the method table, admitted at a whole builder. Numerical implementation: Application handlers realize it, such as `cons-port:share_search`; the package itself solves nothing.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); related entries [`!egm`](#egm), [`!euler-root`](#euler-root) and [`!argmax`](#argmax); source `stage/method_rows.py`, `ROWS_BEFORE`, line 225; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"valuemax"`.

<a id="euler-root"></a>

### 2.3 `!euler-root`

<a id="time-iteration"></a>The policy solves, at each point of its grid, the Euler equation that the method's lines write, which reads the derivative of the continuation value. The literature calls the method time iteration. It is used inside a stage, and no calendar time is thought of as elapsing during the solution of a stage, so the name says what is solved.

**Declaration.** `<task>.method : !euler_root`, at a whole builder, a line marked `!node` and an occurrence of the operator `solve`.

**Type parameters.** `X` is inferred from the attachment site. It is the set of states on which the method's grid lies; the task and the method's row determine it. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** Its grid lies on the states of the perch at which the function the task holds stands; the grid constructors its task admits are [`!Cartesian`](#cartesian), [`!Points`](#points) and [`!Fibred`](#fibred). The obligation `euler-eligibility` states that the method's equations give the maximizer of the declared line where the declared objective is concave and continuously differentiable in the control inside the set from which the control is chosen; at a bound of that set the method's equation holds only with its complementarity condition; in a consumption and saving stage this is so where the continuation value 𝑉≻ is concave and continuously differentiable above the savings bound, with a positive right derivative at the bound, finite or infinite; where that derivative is infinite, consumption tends to zero at the bound, a point outside a strictly positive consumption domain; where it is finite, the constraint binds below some level of resources, and the method's equation holds there only with its complementarity condition. Its grid lies on the states of the output perch, or takes the default product over them. On a builder its block's lines stand in place of the declared lines, which stay in the block marked `!doc`. A block of explicit formulas that reads no value input is refused, naming `!explicit`. The condition `euler-eligibility` is listed among the obligations and checked by nothing. A methods file may still write the former name `!time_iteration`, which reads this row; its binding then warns and names `!euler_root`.

**Example.**

```text
policy.method : !euler_root
```

The policy of the policy builder solves the Euler equation that its appended lines state.

**Availability.** Admission: a row of the method table, admitted at a whole builder, a line marked `!node` and an occurrence of the operator `solve`. Numerical implementation: Application handlers realize it, such as `cons-port:share_search`; the package itself solves nothing.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#9-the-methodized-stage); denotes [E.3 §7 Implicit and auxiliary operations](../../bellman-calculus/catalogues/operators.md#implicit-and-auxiliary-operators); related entries [`!egm`](#egm), [`!explicit`](#explicit) and [`!root-find`](#root-find); source `stage/method_rows.py`, `ROWS_BEFORE`, line 276; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"euler-root"`.

<a id="explicit"></a>

### 2.4 `!explicit`

In the explicit solution of a policy or backward value builder, the lines of the method's block define every output by an authored expression of the states of the output perch, the parameters and earlier local names.

**Declaration.** `<task>.method : !explicit`, at a whole builder.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method admits the policy builder and backward value builders and refuses a forward builder and a grid. Each line defines one name by `name = expression`, reads no value input or its derivative, states no relation, applies no `argmax`, `solve` or `upper_env`, and defines or reads no variable at another perch; every output has such a line and a compiled kernel. The declared optimization problem stays in the block as a line marked `!doc`. The builder's Evaluation takes the closed form generated from this entry unless an entry names another representation there.

**Example.**

```text
[id=policy, policy.method : !explicit] {
    c = (1 - (R*β)^(1/ρ)/R)*(m - 1 + 1/(1 - Γ/R))    :: [id=consumption]
}
```

Consumption is the authored expression of resources and the parameters, which stands in place of the declared maximization in the methodized stage.

**Availability.** Admission: a row of the method table, admitted at a whole builder. Numerical implementation: The compiled kernels of the block's lines evaluate the solution; compiling establishes an evaluator and no optimality.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#9-the-methodized-stage); related entries [`!closed-form`](#closed-form), [`!egm`](#egm) and [`!euler-root`](#euler-root); source `stage/method_rows.py`, `ROWS_BEFORE`, line 321; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"explicit"`.

<a id="linear"></a>

### 2.5 `!Linear`

The family represents a function on one real coordinate by continuous piecewise linear interpolation through strictly increasing nodes and the values aligned with them.

**Declaration.** `<task>.method : !Linear`, at a line marked `!node`, a defined function and an occurrence of the operator `evaluate`.

**Type parameters.** `X` is inferred from the attachment site. It is the domain of the represented function, whose coordinates are those of the task in their declared order. `Y` is inferred from the attachment site. It is the set of the represented function's values. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** Its grid lies on the states of the perch at which the function the task holds stands; the grid constructors its task admits are [`!Cartesian`](#cartesian), [`!Points`](#points) and [`!Fibred`](#fibred). The derivatives it evaluates are the first derivative, piecewise constant between its nodes and so a step function, which an inverse Euler step that reads it turns into a step candidate; the second derivative is zero and is not offered. The family reads an authored table `evaluate(knots, values, x)`, the policy pairs `!egm` selects at the closing Evaluation of its builder, where a grid is refused, or its own nodes on the grid of its task, the default product over the function's coordinates where no grid is written. An optional grid beside a table discretizes the coordinates at which the table is evaluated, written as a name or as a tuple of names in the order of the grid's coordinates, and has exactly the table's finite support, compared at settingization where both are given exactly and otherwise before numerical preparation. Numerical use needs at least two finite strictly increasing nodes with aligned finite values, and an identified extension outside the node interval.

**Stored data.** The values at the nodes, aligned with the nodes in increasing order.

**Example.**

```text
cntn_to_dcsn.evaluate.method : !Linear
cntn_to_dcsn.evaluate.grid : !Cartesian(m=(m_min, m_max, n_m))
```

The decision value is represented by linear interpolation between its values at `n_m` evenly spaced points of cash on hand from `m_min` to `m_max`.

**Availability.** Admission: a registered representation family; registration alone establishes no numerical support, admitted at a line marked `!node`, a defined function and an occurrence of the operator `evaluate`. Numerical implementation: The scalar evaluator `consumption-perfect-foresight-crra:Linear`, the class `Linear` of the perfect-foresight application's module `code/closed_form_check.py`, evaluates it and its first derivative and refuses a point outside the node interval; the package itself supplies no evaluator.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#5-the-grid-as-the-discretized-domain); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!pchip`](#pchip), [`!closed-form`](#closed-form) and [`!egm`](#egm); source `stage/representations.py`, `register`, line 602; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"Linear"`.

<a id="pchip"></a>

### 2.6 `!pchip`

The family represents a function on one real coordinate by piecewise cubic Hermite interpolation, with the shape-preserving slopes of PCHIP, through strictly increasing nodes and the values aligned with them.

**Declaration.** `<task>.method : !pchip`, at a line marked `!node`, a defined function and an occurrence of the operator `evaluate`.

**Type parameters.** `X` is inferred from the attachment site. It is the domain of the represented function, whose coordinates are those of the task in their declared order. `Y` is inferred from the attachment site. It is the set of the represented function's values. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** Its grid lies on the states of the perch at which the function the task holds stands; the grid constructors its task admits are [`!Cartesian`](#cartesian), [`!Points`](#points) and [`!Fibred`](#fibred). The derivatives it evaluates are the first derivative, continuous across its nodes, and the second derivative between its nodes, which may jump at a node. The family reads the same data as `!Linear`: an authored table, the policy pairs of an `!egm` builder's closing Evaluation, where a grid is refused, or its own nodes on the grid of its task. Numerical use needs at least two finite strictly increasing nodes with aligned finite values; evaluation outside the node interval is refused.

**Stored data.** The values at the nodes, aligned with the nodes in increasing order.

**Example.**

```text
dcsn_to_arvl.evaluate.method : !pchip
dcsn_to_arvl.evaluate.grid : !Cartesian(k=(k_min, k_max, n_k))
```

The arrival value is represented by the shape-preserving cubic between its values at `n_k` evenly spaced points of assets from `k_min` to `k_max`.

**Availability.** Admission: a registered representation family; registration alone establishes no numerical support, admitted at a line marked `!node`, a defined function and an occurrence of the operator `evaluate`. Numerical implementation: The scalar evaluator `consumption-perfect-foresight-crra:Pchip`, the class `Pchip` of the perfect-foresight application's module `code/closed_form_check.py`, evaluates it and its first and second derivatives with the slopes that SciPy's `PchipInterpolator` defines and refuses a point outside the node interval; the package itself supplies no evaluator.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#5-the-grid-as-the-discretized-domain); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!Linear`](#linear) and [`!closed-form`](#closed-form); source `stage/representations.py`, `register`, line 655; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"pchip"`.

<a id="closed-form"></a>

### 2.7 `!closed-form`

The family represents a function by its complete authored expression, evaluated through the compiled kernel of that expression at the calibration.

**Declaration.** `<task>.method : !closed_form`, at a line marked `!node`, a defined function and an occurrence of the operator `evaluate`.

**Type parameters.** `X` is inferred from the attachment site. It is the domain of the represented function, whose coordinates are those of the task in their declared order. `Y` is inferred from the attachment site. It is the set of the represented function's values. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The derivatives it evaluates are no derivative of its own: a derivative is offered only where an authored expression or an identified evaluator states it, and nothing is differentiated automatically. The family reads a complete authored expression with an explicit kernel: the lines of an `!explicit` builder at its closing Evaluation, where it stands by default, or the expression of a `!node` line or a declared function. It refuses a representation grid, a table and the pairs of `!egm`. The expression owes its stated conditions on the domain where the function is evaluated.

**Stored data.** The authored expression, with its parameters read at the calibration.

**Example.**

```text
policy.evaluate.method : !closed_form
```

The consumption function is read from the expression the lines of the `!explicit` policy builder write, with no grid and no fitted data.

**Availability.** Admission: a registered representation family; registration alone establishes no numerical support, admitted at a line marked `!node`, a defined function and an occurrence of the operator `evaluate`. Numerical implementation: The function of the kernel of the authored expression, `kernel.func` of the operation that holds it, evaluates the function; no other procedure is needed.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#5-the-grid-as-the-discretized-domain); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!explicit`](#explicit), [`!Linear`](#linear) and [`!pchip`](#pchip); source `stage/representations.py`, `register`, line 703; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"closed-form"`.

<a id="gauss-hermite"></a>

### 2.8 `!gauss-hermite`

In Gauss-Hermite quadrature, the expectation over normally or lognormally distributed shocks is approximated by weighted values at quadrature nodes.

**Declaration.** `<task>.method : !gauss_hermite`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `n_<shock>` | positive integer | Required: an entry that leaves it out is refused. | none | The number of quadrature nodes for the shock named after `n_`, one keyword for each shock the expectation at the task integrates. |

A keyword the record does not list is retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation and takes no grid. It requires one node count `n_<shock>` for each shock the expectation integrates, a positive integer checked at settingization; a point mass of a mixture is carried exactly.

**Example.**

```text
E_ψ_ξ.method : !gauss_hermite(n_ψ=n_ψ_nodes, n_ξ=n_ξ_nodes)
```

The expectation over the shocks ψ and ξ uses `n_ψ_nodes` and `n_ξ_nodes` quadrature nodes.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: Application handlers realize it, such as `cons-port:gauss_hermite`; the package computes no nodes or weights.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!quadrature`](#quadrature) and [`!monte-carlo`](#monte-carlo); source `stage/method_rows.py`, `ROWS_AFTER`, line 372; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"gauss-hermite"`.

<a id="quadrature"></a>

### 2.9 `!quadrature`

In a quadrature rule for an expectation, the integral is approximated by weighted values of the integrand, by a rule the method does not name.

**Declaration.** `<task>.method : !quadrature`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation and takes no grid; the handler identifies the rule and its nodes.

**Example.**

```text
E_y.method : !quadrature
```

The expectation over the shock y is computed by a quadrature rule.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!gauss-hermite`](#gauss-hermite); source `stage/method_rows.py`, `ROWS_AFTER`, line 401; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"quadrature"`.

<a id="exact"></a>

### 2.10 `!exact`

The method evaluates an expectation exactly where the law of the shocks allows it and names no further numerical rule.

**Declaration.** `<task>.method : !exact`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation and takes no grid.

**Example.**

```text
E_y.method : !exact
```

The expectation over the shock y is evaluated exactly.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!sum`](#sum) and [`!exact-markov`](#exact-markov); source `stage/method_rows.py`, `ROWS_AFTER`, line 423; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"exact"`.

<a id="exact-markov"></a>

### 2.11 `!exact-markov`

The method computes the expectation exactly under the declared Markov transition probabilities of the shocks.

**Declaration.** `<task>.method : !exact_markov`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation and takes no grid.

**Example.**

```text
E_z.method : !exact_markov
```

The expectation over the Markov state z sums its transition probabilities exactly.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!markov`](#markov) and [`!markov-expectation`](#markov-expectation); source `stage/method_rows.py`, `ROWS_AFTER`, line 440; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"exact-markov"`.

<a id="markov"></a>

### 2.12 `!markov`

The method computes the expectation under a Markov law of the shocks and names no further numerical rule.

**Declaration.** `<task>.method : !markov`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation and takes no grid.

**Example.**

```text
E_z.method : !markov
```

The expectation over the Markov state z uses its Markov law.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!exact-markov`](#exact-markov) and [`!markov-expectation`](#markov-expectation); source `stage/method_rows.py`, `ROWS_AFTER`, line 460; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"markov"`.

<a id="markov-expectation"></a>

### 2.13 `!markov-expectation`

The method computes the expectation under a Markov law of the shocks and names no further numerical rule; its word is distinct from `!markov`, with the same admission.

**Declaration.** `<task>.method : !markov_expectation`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation and takes no grid.

**Example.**

```text
E_z.method : !markov_expectation
```

The expectation over the Markov state z uses its Markov law.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!markov`](#markov) and [`!exact-markov`](#exact-markov); source `stage/method_rows.py`, `ROWS_AFTER`, line 477; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"markov-expectation"`.

<a id="sum"></a>

### 2.14 `!sum`

The method computes the expectation as the probability-weighted sum over the points of a finite law of the shocks.

**Declaration.** `<task>.method : !sum`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation over shocks with a finite law and takes no grid.

**Example.**

```text
E_d.method : !sum
```

The expectation over the discrete shock d sums its values weighted by their probabilities.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!exact`](#exact); source `stage/method_rows.py`, `ROWS_AFTER`, line 495; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"sum"`.

<a id="tauchen"></a>

### 2.15 `!tauchen`

In Tauchen's method, a Gaussian autoregressive law of a shock is approximated by a finite-state Markov chain.

**Declaration.** `<task>.method : !tauchen`, at an occurrence of the operator `E`.

**Type parameters.** `Z` is inferred from the attachment site. It stands for the shocks that the expectation at the task integrates. A type parameter is no source keyword.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `n_states` | positive integer | Optional: when it is left out, the numerical handler chooses. | none | The number of states of the approximating Markov chain. |
| `n_income_states` | positive integer | Optional: when it is left out, the numerical handler chooses. | none | The number of states of the chain of the income process, where the handler reads it apart from `n_states`. |
| `n_std` | positive real | Optional: when it is left out, the numerical handler chooses. | none | The number of standard deviations the states of the chain span on each side of the mean. |
| `min_prob` | positive real | Optional: when it is left out, the numerical handler chooses. | none | The smallest transition probability the chain keeps. |

A keyword the record does not list is retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an expectation and takes no grid; the values of its keywords are checked at settingization.

**Example.**

```text
E_ε.method : !tauchen(n_states=n_ε)
```

The expectation over the autoregressive shock ε uses a Markov chain of `n_ε` states.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!markov`](#markov); source `stage/method_rows.py`, `ROWS_AFTER`, line 518; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"tauchen"`.

<a id="deterministic"></a>

### 2.16 `!deterministic`

The method pushes a measure forward through the law of motion of a forward builder without sampling and names no further numerical rule.

**Declaration.** `<task>.method : !deterministic`, at a whole builder.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at a builder and takes no grid.

**Example.**

```text
arvl_to_dcsn.method : !deterministic
```

The measure of the arrival states is pushed forward through the law of motion to the decision states.

**Availability.** Admission: a row of the method table, admitted at a whole builder. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); related entries [`!transition-matrix`](#transition-matrix) and [`!monte-carlo`](#monte-carlo); source `stage/method_rows.py`, `ROWS_AFTER`, line 572; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"deterministic"`.

<a id="transition-matrix"></a>

### 2.17 `!transition-matrix`

<a id="histogram"></a>The method pushes a measure forward through a forward builder by a transition matrix, the discretization of the builder's law of motion on a grid of the states of its output perch.

**Declaration.** `<task>.method : !transition_matrix`, at a whole builder.

**Type parameters.** `X` is inferred from the attachment site. It is the set of states on which the method's grid lies; the task and the method's row determine it. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** Its grid lies on the states of the perch at which the function the task holds stands; the grid constructors its task admits are [`!Cartesian`](#cartesian), [`!Points`](#points) and [`!Fibred`](#fibred). The method is written at a forward builder, and the package admits the word at every builder. Its grid lies on the states of the builder's output perch, written by the builder's grid entry or taken as the default product over those states. A methods file may still write the former name `!histogram`, which reads this row; its binding then warns and names `!transition_matrix`.

**Example.**

```text
arvl_to_dcsn.method : !transition_matrix
arvl_to_dcsn.grid : !Cartesian(m=(m_min, m_max, n_m))
```

The measure of the arrival states is pushed forward to the decision states by a transition matrix on `n_m` evenly spaced points from `m_min` to `m_max`.

**Availability.** Admission: a row of the method table, admitted at a whole builder. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#5-the-grid-as-the-discretized-domain); related entries [`!deterministic`](#deterministic) and [`!monte-carlo`](#monte-carlo); source `stage/method_rows.py`, `ROWS_AFTER`, line 592; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"transition-matrix"`.

<a id="identity"></a>

### 2.18 `!identity`

The method `!identity` computes a forward measure and names no further numerical rule; the word is distinct from the identity label of an unassigned component.

**Declaration.** `<task>.method : !identity`, at a whole builder.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at a builder and takes no grid.

**Example.**

```text
arvl_to_dcsn.method : !identity
```

The forward builder's measure is computed by the method `!identity`.

**Availability.** Admission: a row of the method table, admitted at a whole builder. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); related entries [`!deterministic`](#deterministic); source `stage/method_rows.py`, `ROWS_AFTER`, line 625; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"identity"`.

<a id="monte-carlo"></a>

### 2.19 `!monte-carlo`

In the Monte Carlo method, random draws approximate an expectation, or simulate the forward outcomes of a builder.

**Declaration.** `<task>.method : !monte_carlo`, at a whole builder and an occurrence of the operator `E`.

**Type parameters.** None.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `n_paths` | positive integer | Optional: when it is left out, the numerical handler chooses. | none | The number of simulated draws or paths. |
| `seed` | seed | Optional: when it is left out, the numerical handler chooses. | none | The seed of the random number generator, a nonnegative integer. |

A keyword the record does not list is retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at a builder or an expectation and takes no grid. An entry may write the word alone, and the numerical handler then chooses the number of paths. An entry may also name the settings of the number of paths and of the seed, `dcsn_to_cntn.method : !monte_carlo(n_paths=n_sim, seed=sim_seed)`; the values of its keywords are checked at settingization.

**Example.**

```text
dcsn_to_cntn.method : !monte_carlo
```

The forward builder's measure is simulated by random paths.

**Availability.** Admission: a row of the method table, admitted at a whole builder and an occurrence of the operator `E`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!deterministic`](#deterministic), [`!transition-matrix`](#transition-matrix) and [`!gauss-hermite`](#gauss-hermite); source `stage/method_rows.py`, `ROWS_AFTER`, line 645; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"monte-carlo"`.

<a id="argmax"></a>

### 2.20 `!argmax`

<a id="max"></a><a id="discrete-choice"></a>The policy is the maximizing control of the declared objective, a choice among a finite set of alternatives included. The method names no search rule.

**Declaration.** `<task>.method : !argmax`, at a whole builder and an occurrence of the operator `argmax`.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at a builder or an `argmax` and takes no grid. A methods file may still write the former names `!max` and `!discrete_choice`, which read this row; the binding then warns and names `!argmax`.

**Example.**

```text
policy.method : !argmax
```

The policy is the maximizing control the handler selects.

**Availability.** Admission: a row of the method table, admitted at a whole builder and an occurrence of the operator `argmax`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!golden_section`](#golden-section) and [`!valuemax`](#valuemax); source `stage/method_rows.py`, `ROWS_AFTER`, line 681; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"argmax"`.

<a id="golden-section"></a>

### 2.21 `!golden_section`

The method is golden-section search for a scalar maximum on an interval.

**Declaration.** `<task>.method : !golden_section`, at an occurrence of the operator `argmax`.

**Type parameters.** None.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `n_sections` | positive integer | Optional: when it is left out, the numerical handler chooses. | none | The number of golden-section steps of the search. |

A keyword the record does not list is retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an `argmax` and takes no grid; the value of `n_sections` is checked at settingization.

**Example.**

```text
policy.argmax.method : !golden_section(n_sections=n_sections)
```

The maximization over the control narrows its interval by `n_sections` golden-section steps.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `argmax`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!scipy-bounded`](#scipy-bounded) and [`!argmax`](#argmax); source `stage/method_rows.py`, `ROWS_AFTER`, line 702; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"golden_section"`.

<a id="scipy-bounded"></a>

### 2.22 `!scipy-bounded`

The method is a bounded scalar search for a maximum within finite bounds, as SciPy's bounded `minimize_scalar` performs it.

**Declaration.** `<task>.method : !scipy_bounded`, at an occurrence of the operator `argmax`.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at an `argmax` and takes no grid.

**Example.**

```text
policy.argmax.method : !scipy_bounded
```

The maximization over the control is a bounded scalar search between the bounds of its feasible set.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `argmax`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §4 Constituent operations](../../bellman-calculus/catalogues/operators.md#primitive-operators); related entries [`!golden_section`](#golden-section) and [`!argmax`](#argmax); source `stage/method_rows.py`, `ROWS_AFTER`, line 728; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"scipy-bounded"`.

<a id="root-find"></a>

### 2.23 `!root-find`

The method finds a root of the residual equations a `solve` or a first-order condition writes, at each point of a grid of the output perch's states, and names no particular algorithm.

**Declaration.** `<task>.method : !root_find`, at an occurrence of the operator `solve` and an occurrence of the operator `argmax`.

**Type parameters.** `X` is inferred from the attachment site. It is the set of states on which the method's grid lies; the task and the method's row determine it. A type parameter is no source keyword.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** Its grid lies on the states of the perch at which the function the task holds stands; the grid constructors its task admits are [`!Cartesian`](#cartesian), [`!Points`](#points) and [`!Fibred`](#fibred). The method stands at a `solve` or an `argmax`; its grid lies on the states of the output perch, or takes the default product over them.

**Example.**

```text
policy.solve.method : !root_find
```

The residual equations of the policy's `solve` are solved by a root finder at each point of the default grid.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `solve` and an occurrence of the operator `argmax`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §7 Implicit and auxiliary operations](../../bellman-calculus/catalogues/operators.md#implicit-and-auxiliary-operators); related entries [`!newton`](#newton) and [`!euler-root`](#euler-root); source `stage/method_rows.py`, `ROWS_AFTER`, line 749; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"root-find"`.

<a id="newton"></a>

### 2.24 `!newton`

In Newton's method, the residual equations of a `solve` are solved by successive local linear approximations.

**Declaration.** `<task>.method : !newton`, at an occurrence of the operator `solve`.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at a `solve` and takes no grid.

**Example.**

```text
policy.solve.method : !newton
```

The residual equations of the policy's `solve` are solved by Newton's method.

**Availability.** Admission: a row of the method table, admitted at an occurrence of the operator `solve`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §7 Implicit and auxiliary operations](../../bellman-calculus/catalogues/operators.md#implicit-and-auxiliary-operators); related entries [`!root-find`](#root-find); source `stage/method_rows.py`, `ROWS_AFTER`, line 774; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"newton"`.

<a id="analytic-inverse"></a>

### 2.25 `!analytic-inverse`

The method uses an analytic inverse to solve a defining equation at a `!node` line, a declared function or a `solve`.

**Declaration.** `<task>.method : !analytic_inverse`, at a line marked `!node`, a defined function and an occurrence of the operator `solve`.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at a `!node` line, a declared function or a `solve` and takes no grid.

**Example.**

```text
𝑑𝑢𝑖𝑛𝑣.method : !analytic_inverse
```

The inverse of the marginal utility, declared as `Inv(𝑑𝑢)`, is evaluated by its analytic inverse.

**Availability.** Admission: a row of the method table, admitted at a line marked `!node`, a defined function and an occurrence of the operator `solve`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §7 Implicit and auxiliary operations](../../bellman-calculus/catalogues/operators.md#implicit-and-auxiliary-operators); related entries [`!newton`](#newton); source `stage/method_rows.py`, `ROWS_AFTER`, line 792; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"analytic-inverse"`.

<a id="fues"></a>

### 2.26 `!FUES`

In the fast upper-envelope scan, competing policy candidates are scanned to construct their upper value envelope.

**Declaration.** `<task>.method : !FUES`, at a line marked `!node` and an occurrence of the operator `upper_env`.

**Type parameters.** None.

**Arguments.** No registered arguments; unlisted keywords are retained for the numerical handler.

**Compatibility.** It reads no grid. The method stands at a `!node` line or an `upper_env` and takes no grid.

**Example.**

```text
policy.upper_env.method : !FUES
```

The upper envelope of the policy's candidates is constructed by the fast upper-envelope scan.

**Availability.** Admission: a row of the method table, admitted at a line marked `!node` and an occurrence of the operator `upper_env`. Numerical implementation: No numerical implementation is identified: the package solves nothing, and the handler a methods file names realizes the method.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#4-the-method-as-a-type-over-the-kind-of-operator); denotes [E.3 §6 Branch values and envelopes](../../bellman-calculus/catalogues/operators.md#branching-operators); related entries [`!egm`](#egm); source `stage/method_rows.py`, `ROWS_AFTER`, line 814; public link unavailable until an exported revision holds the definition; read from `stage/method_table.py`, `METHOD_TYPES`, `"FUES"`.

## 3 The grid

A method that reads a grid takes it from the grid entry of its task, `<task>.grid : !Cartesian(…)`, a typing beside the method's. The language admits these grid constructors:

| constructor | declaration |
|---|---|
| [`!Cartesian`](#cartesian) | `<task>.grid : !Cartesian(<coordinate>=<factor form>, …)` |
| [`!Points`](#points) | `<task>.grid : !Points(nodes=<declared points>)`<br>`<task>.grid : !Points` |
| [`!Fibred`](#fibred) | `<task>.grid : !Fibred(base=<!Points or !Cartesian term>, fibre=!Cartesian(<control>=(<feasible set>, <count>), …))` |

Each constructor may end with `require=`, one predicate word or a tuple of them, a condition on the resulting grid:

| predicate | meaning |
|---|---|
| `!Empty` | The grid holds no point. |
| `!Cartesian` | The grid is nonempty and holds every combination of its projected coordinate values. |
| `!NonCartesian` | The grid is nonempty and misses some combination of its projected coordinate values. |
| `!UniformCartesian` | The grid is Cartesian on at least one real coordinate, with at least two distinct, equally spaced values in every coordinate. |

<a id="cartesian"></a>

### 3.1 `!Cartesian`

The product of one finite node set per coordinate of the task, holding every combination of the coordinates' nodes.

**Declaration.** `<task>.grid : !Cartesian(<coordinate>=<factor form>, …)`; at the grid of [`!egm`](#egm), [`!valuemax`](#valuemax), [`!euler-root`](#euler-root), [`!Linear`](#linear), [`!pchip`](#pchip), [`!transition-matrix`](#transition-matrix) and [`!root-find`](#root-find), and at a task whose entries name no method word, for its handler. Each factor names a coordinate of the task, a control of the stage for a feasible-control factor or a shock for an expectation factor. The predicate words of `require` are written last.

**Type parameters.** `X` is inferred from the attachment site. It is the domain of the grid, whose coordinates are those of the function the task holds, in their declared order, or the continuation states for !egm. A type parameter is no source keyword.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `<coordinate>` | factor | Optional: when it is left out, no value is supplied and the core records none. | names a coordinate of the task, a control of the stage for a feasible-control factor or a shock for an expectation factor; written in one of the four factor forms; at least one factor is written, and a coordinate no factor names keeps its obligation | At most one factor per coordinate, keyed by the coordinate's name. |
| `require` | predicate words | Optional: when it is left out, no value is supplied and the core records none. | one of !Empty, !Cartesian, !NonCartesian and !UniformCartesian, or a tuple of them, of which no two contradict each other | The properties the resulting grid satisfies, decided at settingization where the bound values decide them and established before numerical use; inside the fibre of !Fibred they concern each fibre. |

**Factor forms.** Each factor takes one of these forms:

| form | meaning | parts |
|---|---|---|
| `a=(a_min, a_max, n_a)` | Equally spaced nodes from the lower bound to the upper bound, both included; with a spacing word written as a fourth item, `a=(a_min, a_max, n_a, !expmult)`, the nodes that word's handler places between the bounds. | `lower`: setting, Required: an entry that leaves it out is refused.<br>`upper`: setting, Required: an entry that leaves it out is refused.<br>`count`: setting, Required: an entry that leaves it out is refused.<br>`spacing`: spacing word, Optional: when it is left out, no value is supplied and the core records none. |
| `m=M_nodes` | The listed nodes, in their order. | `nodes`: node set, Required: an entry that leaves it out is refused. |
| `ν=E_ν` | The quadrature nodes of the expectation operator that integrates the shock coordinate. | `nodes`: expectation operator, Required: an entry that leaves it out is refused. |
| `c=(Γ_c, n_c)` | A grid of the control's feasible set at each state, a family of grids indexed by the states; `!Fibred` pairs it with the states of a base to make one joint grid. | `set`: feasible set, Required: an entry that leaves it out is refused.<br>`count`: setting, Required: an entry that leaves it out is refused. |

**Compatibility.** Stands at the grid of a representation, of a solution method on the states of its output perch, of !egm on the continuation states, and of a task with no method word for its handler. Bounds, counts and listed nodes are settings; settingization checks the bounds in order and inside the coordinate's declared set, each count at least two, listed nodes strictly increasing, and the requirements the bound values decide. A coordinate no factor names keeps its obligation, which numerical construction reports before the grid is used.

**Example.**

```text
policy.grid : !Cartesian(a=(a_min, a_max, n_a), require=!UniformCartesian)
```

The grid of savings of !egm: n_a equally spaced points from a_min to a_max, both included, required to be uniform, which the construction establishes.

**Availability.** Admission: a grid constructor of the language, admitted by the lowering and the grid checks. Numerical implementation: The core constructs equally spaced and listed nodes at the bound settings, which a builder's `kernels().grids` holds. A spacing word is retained for its handler, of which the cons-port application implements the argument-free !expmult, and quadrature nodes come from the expectation's handler.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#5-the-grid-as-the-discretized-domain); related entries [`!Points`](#points) and [`!Fibred`](#fibred); source `stage/grids.py`, `_DEFINED`, line 338; public link unavailable until an exported revision holds the definition; read from `stage/grids.py`, `GRID_CONSTRUCTORS`, `"Cartesian"`.

<a id="points"></a>

### 3.2 `!Points`

The finite support of declared points of the task's domain, each point given in the domain's declared coordinate order; !Points alone is the empty grid.

**Declaration.** `<task>.grid : !Points(nodes=<declared points>)`<br>`<task>.grid : !Points`; at the grid of [`!egm`](#egm), [`!valuemax`](#valuemax), [`!euler-root`](#euler-root), [`!Linear`](#linear), [`!pchip`](#pchip), [`!transition-matrix`](#transition-matrix) and [`!root-find`](#root-find), and at a task whose entries name no method word, for its handler. The points lie in the domain of the task, in its declared coordinate order. The predicate words of `require` are written last.

**Type parameters.** `X` is inferred from the attachment site. It is the domain of the grid, whose coordinates are those of the function the task holds, in their declared order, or the continuation states for !egm. A type parameter is no source keyword.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `nodes` | declared points | Optional: when it is left out, no value is supplied and the core records none. | a set the stage defines by its finite members, or a setting declared on a fixed finite product of points of the task's domain; each point has one coordinate for each coordinate of the domain, in its declared order, each a finite real inside the coordinate's declared set | The name of the declared points; when it is left out, the grid is empty. |
| `require` | predicate words | Optional: when it is left out, no value is supplied and the core records none. | one of !Empty, !Cartesian, !NonCartesian and !UniformCartesian, or a tuple of them, of which no two contradict each other | The properties the resulting grid satisfies, decided at settingization where the bound values decide them and established before numerical use; inside the fibre of !Fibred they concern each fibre. |

**Compatibility.** Stands where !Cartesian stands. The points are a set the stage defines by its finite members, or a setting declared on a fixed finite product of points, `X2 := ℝ × ℝ` and `P : X2 × X2 × X2`; settingization checks each point's shape, its finite real coordinates, its membership of the coordinates' declared sets where that is decided, and the requirements. Repeated points collapse in the support, and an interpolation procedure may still require at least two nodes.

**Example.**

```text
policy.grid : !Points(nodes=A_points)
```

The grid of savings of !egm is the set of the points bound to the setting A_points, declared `A_points : ℝ₊ × ℝ₊ × ℝ₊`: three points of the one coordinate a.

**Availability.** Admission: a grid constructor of the language, admitted by the lowering and the grid checks. Numerical implementation: The core constructs the support at the bound settings, which a builder's `kernels().grids` holds.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#5-the-grid-as-the-discretized-domain); related entries [`!Cartesian`](#cartesian) and [`!Fibred`](#fibred); source `stage/grids.py`, `_DEFINED`, line 394; public link unavailable until an exported revision holds the definition; read from `stage/grids.py`, `GRID_CONSTRUCTORS`, `"Points"`.

<a id="fibred"></a>

### 3.3 `!Fibred`

Each state of a finite base paired with the finite feasible grid of the control at that state: a grid of feasible pairs of states and controls.

**Declaration.** `<task>.grid : !Fibred(base=<!Points or !Cartesian term>, fibre=!Cartesian(<control>=(<feasible set>, <count>), …))`; at the grid of [`!valuemax`](#valuemax), [`!euler-root`](#euler-root), [`!Linear`](#linear), [`!pchip`](#pchip), [`!transition-matrix`](#transition-matrix) and [`!root-find`](#root-find), and at a task whose entries name no method word, for its handler. The domain of the occurrence is the product of the base's states and the fibre's controls; a task of any other coordinate domain refuses. The predicate words of `require` are written last.

**Type parameters.** `X` is inferred from the attachment site. It is the set of states of the occurrence, on which the base lies. `C` is inferred from the attachment site. It is the declared set of the fibre's control; the grid lies in the graph of the control's feasible set, a subset of X × C. A type parameter is no source keyword.

**Arguments.**

| argument | type | when left out | restrictions | meaning |
|---|---|---|---|---|
| `base` | grid word | Required: an entry that leaves it out is refused. | !Points or a !Cartesian term without feasible-control factors, on the states of the occurrence; complete before numerical construction; a state no factor names keeps its obligation | The grid of the states at which the control's feasible set is sampled. |
| `fibre` | grid word | Required: an entry that leaves it out is refused. | a !Cartesian term whose factors are feasible-control factors, `c=(Γ_c, n_c)`; one control in the numerical construction; several controls or a coupled restriction report unsupported joint sampling | The grid of the control at each base state, sampled from its feasible set. |
| `require` | predicate words | Optional: when it is left out, no value is supplied and the core records none. | one of !Empty, !Cartesian, !NonCartesian and !UniformCartesian, or a tuple of them, of which no two contradict each other | The properties the resulting grid satisfies, decided at settingization where the bound values decide them and established before numerical use; inside the fibre of !Fibred they concern each fibre. |

**Compatibility.** Stands at a solution method whose grid lies on the states of its output perch; such a method chooses or solves over the task's states and the stage's controls. Fibred stands at a representation or at a task with no method word only for a function whose coordinates are the base's states followed by the fibre's controls, and a representation of a function of states alone refuses it. The base is !Points or a !Cartesian term without feasible-control factors and must be complete before numerical construction; the fibre is a !Cartesian term of feasible-control factors. An outer requirement concerns the joint grid, and a requirement inside the fibre concerns each fibre.

**Example.**

```text
cntn_to_dcsn.grid : !Fibred(base=!Points(nodes=B), fibre=!Cartesian(c=(Γ_c, n_c)))
```

With B = {1, 2}, Γ_c(m) = [0, m] and n_c = 2, the grid of value function iteration is the four pairs (1, 0), (1, 1), (2, 0) and (2, 2).

**Availability.** Admission: a grid constructor of the language, admitted by the lowering and the grid checks. Numerical implementation: The core constructs the case of one control: at each base state it evaluates the control's feasible interval at the arguments the stage applies it to and places the declared count of equally spaced points, both closed finite endpoints included. An open or unbounded interval reports an unresolved numerical requirement, and several controls or a coupled restriction report unsupported joint sampling.

**Links.** [formal definition](../../bellman-calculus/06-Methods.md#5-the-grid-as-the-discretized-domain); related entries [`!Points`](#points) and [`!Cartesian`](#cartesian); source `stage/grids.py`, `_DEFINED`, line 444; public link unavailable until an exported revision holds the definition; read from `stage/grids.py`, `GRID_CONSTRUCTORS`, `"Fibred"`.

<!-- /reference-table -->
