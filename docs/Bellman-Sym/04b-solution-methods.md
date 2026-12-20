---
title: Solution methods and their equations
audience: user
type: user-guide
topic: [methodization, calculus]
---
# Solution methods and their equations

> [!summary]
> A **solution method** is a method that requires equations of its own. Bellman-SYM has five: `!valuemax`, `!argmax`, `!euler_root`, `!egm` and `!explicit`. This page states, for each, what it gives, the builder at which its entry stands and the equations that a stage must declare for it. A stage is **eligible** for a method when it declares that method's equations, and one stage can be eligible for several. The two methods that work from the Euler equation give the solution of the declared problem only under a condition, which the page states.

> [!info]- Relationship with other documents
> **Builds on** — [Methodization](04-methodization.md): the methods file, the tasks of its entries and the lines that a method brings.
> **Formal account** — [Methods](../bellman-calculus/06-Methods.md) §9 and §10: the methodized stage and the reading of a derivative line.
> **See also** — [Method types](reference/methods.md): the entry of every method, with its declaration and its compatibility; [Handlers](04a-handlers.md): the program that computes a builder under a method.

## 1 Methods that require equations

A [stage](../wiki/stage.md) file states a problem: a value, and the choice that maximizes it. A solution method says which equations are solved to obtain the policy or the value. Different methods solve different equations, so each method is described here by the equations that it requires.

A choice that requires no equation is no solution method. One representation of a shock's distribution in place of another, or one search for a root in place of another, changes no line that a stage declares. Such a choice is written as a method at an operator ([Methodization](04-methodization.md) §2) or is left to the [handler](04a-handlers.md) of its task.

**Table: the solution methods.** A row is one method. Its entry stands at a [builder](../wiki/builder.md) of the stage: the policy builder, which gives the control, or a value builder, which gives a value. The **Bellman statement** of a stage is its declared maximization with the line of its value. The **derivative lines** state the derivative of each value that a later stage or period reads.

| Method | Gives | Entry stands at | Lines that are solved | Required equations |
|---|---|---|---|---|
| [`!valuemax`](reference/methods.md#valuemax) | The maximized value of the declared objective | A value builder | The lines of the stage file | The Bellman statement |
| [`!argmax`](reference/methods.md#argmax) | The maximizing control, a choice among a finite set of alternatives included | The policy builder | The lines of the stage file | The Bellman statement |
| [`!euler_root`](reference/methods.md#euler-root) | The control that solves the Euler equation | The policy builder | The lines of the method | The Euler equation and the derivative lines |
| [`!egm`](reference/methods.md#egm) | The control from the inverted Euler equation | The policy builder | The lines of the method | The inverted Euler equation, the identity that gives the resources at which the control is chosen, and the derivative lines |
| [`!explicit`](reference/methods.md#explicit) | The policy, or a value, in closed form | The policy builder or a value builder | The lines of the method | The closed form |

Each name says what one stage does. Inside a stage nothing iterates: a stage finds a maximized value, a maximizing control or the root of an equation, given the continuation value. The iteration of the literature's value function iteration and time iteration runs over periods, and each applies its method, `!valuemax` or `!euler_root`, once in each period.

The Euler equation is the first-order condition of the Bellman statement. It reads the derivative of the continuation value and not the continuation value itself. The stage file states the Bellman statement all the same: it is the definition of the problem, and the Euler equation is a consequence of it.

## 2 The equations of each method

The examples are the stage `natural` of the application `buffer-stock`, the buffer-stock model with the natural borrowing constraint, and, for the closed form, the stage of the application `consumption-perfect-foresight-crra`. [The buffer-stock example](../examples/buffer-stock/buffer_stock.md) explains the stage.

### 2.1 The Bellman statement

The stage file of the buffer-stock stage declares the value and the maximization:

```bl
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !vlu @ !cnst, c) : !cntn
    -> (V : ℝ @ !vlu, h_min : ℝ₊ @ !vlu @ !cnst) : !dcsn] {
    V     = 𝑢(c) + β*ℒ*V[>]          :: [id=value]
    h_min = ξ_u + h_min[>]           :: [id=minimum_human_wealth, "the least income of the period, ξ_u, added"]
}

[id=policy, (V[>] : ℝ @ !vlu, h_min[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{cp : 𝒞(m)}(𝑢(cp) + β*ℒ*V[>])   :: [id=optimality]
}
```

`!valuemax` and `!argmax` solve these lines as they stand. The stage file states the abstract problem alone: no first-order condition, no marginal utility and no derivative line. A methods file for these two methods adds no line. The application's file for `!argmax`, `methods.argmax.bl`, names the method alone, and a file for `!valuemax` would name `cntn_to_dcsn.method : !valuemax` in the same way; the application holds none:

```bl
@methods: natural

policy.method : !argmax
```

### 2.2 The Euler equation

`!euler_root` solves the first-order condition of the maximization. The application's file for the method, `methods.euler_root.bl`, writes that equation in the block of the policy builder, as the line `euler`, with the marginal utility that the equation calls and the two derivative lines that it reads:

```bl
@methods: natural

𝑑𝑢(c : ℝ₊₊) := c^(-ϱ)   :: [id=marg_util]

[id=policy, policy.method : !euler_root] {
    𝑑𝑢(c) = β*ℒ*D_{a}V[>]   :: [id=euler]
}

[id=cntn_to_dcsn] {
    D_{m}V = 𝑑𝑢(c)   :: [id=marginal]
}

[id=dcsn_to_arvl] {
    D_{k}V[<] = E_{ψ,ξ}(R * (𝒢*ψ)^(-ϱ) * D_{m}V)   :: [id=marginal]
}
```

The equation says that the marginal utility of consumption equals the derivative of the continuation value in savings, discounted by β and by the probability of survival ℒ. The method also reads a derivative line at each value builder, and the file writes the two in blocks that name the value builders by their ids. The first is the envelope condition of the decision value, in the block `cntn_to_dcsn`. The second is the derivative of the arrival value, in the block `dcsn_to_arvl`, which the Euler equation of the period before reads.

The line `euler` stands in the block of the method, so in the methodized stage it is the line of the policy block, and the maximization stays in the block as a documentation line marked `!doc` ([Methodization](04-methodization.md) §5). The operations of the policy builder therefore come from the first-order condition under `!euler_root`, and from the maximization under `!argmax`, whose file adds no line. Where a stage file writes both lines itself, the mark `!doc`, and not the method named, decides which of the two gives the operations.

### 2.3 The inverted Euler equation

`!egm`, the endogenous grid method, solves the same first-order condition from the other side: at a level of savings it inverts the marginal utility to obtain consumption, and then finds the resources at which that consumption is chosen. The method requires three lines in the block of the policy builder. The application's file for it, `methods.egm.bl`, writes them, with marginal utility, the inverse of marginal utility that the first line calls, and the two derivative lines:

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

The first line is the inverted Euler equation. The second is the identity that gives the resources at which the candidate is chosen. The third identifies the chosen consumption with the candidate. The method needs no Euler equation of its own: it applies the inverse of marginal utility to the discounted expected marginal value at each level of savings. It reads the same two derivative lines as in §2.2, which the file states in the same words as `methods.euler_root.bl`: two methods files state the same lines, and each methodized stage holds one copy of them.

`methods.egm.bl` holds these three lines, marginal utility and its inverse, and the two derivative lines, and nothing else. A grid of savings and an interpolation rule are numerical techniques: the method requires neither, and the model's files name none.

### 2.4 The closed form

`!explicit` reads lines that define each output by an expression. The buffer-stock model has no closed form. The perfect-foresight model has one, and the methods file of its application writes it:

```bl
[id=policy, policy.method : !explicit] {
    c = κ*(m - L_lim)                                        :: [id=consumption]
}
```

[Methodization](04-methodization.md) §3.5 gives the form that such a block must have.

## 3 Eligibility

A stage is **eligible** for a method when its files declare the equations that the method requires. The package reads the equations in either file, the stage file or a methods file.

**Table: the eligibility of the buffer-stock stage.** A row is one method, with the equations that it requires in that stage and whether the application's files declare them.

| Method | Required equations in the stage | Declared in the application's files |
|---|---|---|
| `!valuemax`, `!argmax` | The value line and the maximization of §2.1 | Yes, in the stage file; `methods.argmax.bl` names `!argmax` |
| `!euler_root` | The Euler equation and the two derivative lines of §2.2 | Yes, in `methods.euler_root.bl`, which names the method |
| `!egm` | The three lines of §2.3 and the same two derivative lines | Yes, in `methods.egm.bl`, which names the method |
| `!explicit` | A closed form | None exists for this model |

The stage file of the application declares only the abstract problem, the Bellman statement in its maximization form, and each methods file names its method and declares every further equation and condition that the method requires. The Euler equation therefore stands in `methods.euler_root.bl`, and marginal utility and the two derivative lines stand in both `methods.euler_root.bl` and `methods.egm.bl`, in the same words. One methods file is bound for a builder's method, so each methodized stage holds one copy of these lines. The package reads such a line in either file: a stage file that states a derivative line or an Euler equation itself is read in the same way.

A stage's folder may hold several methods files, each with the equations of one method, and a recipe names the file that an occurrence of the stage takes ([Methodization](04-methodization.md) §6). One stage solved under two of its eligible methods tests the declared equations against each other, since both results approach the same solution as the numerical resources grow.

### 3.1 The alternatives of a stage

The methods files beside a stage file are the **alternatives** of the stage. A methods file belongs to the stage when it stands in the folder of the stage file and its first line names the stage, as `@methods: natural` does. The function `alternatives` reads the stage file and those files, and lists each solution method with the file that names it, the task at which the file names it, and whether the stage is eligible for the method. No list of the alternatives is written anywhere: each methods file already says which stage it adds to and which method it names.

```python
from bellman.stage import alternatives

listed = alternatives("applications/buffer-stock/declaration/stages/natural/natural.bl")
print(listed)
print(listed.eligible)
```

```text
Stage natural: alternatives by method

!valuemax               no file                eligible      the stage file declares the maximization at `policy.optimality`
!argmax      at policy  methods.argmax.bl      eligible      the stage file declares the maximization at `policy.optimality`
!euler_root  at policy  methods.euler_root.bl  eligible      methods.euler_root.bl writes 1 line of the method in the block `policy`; the derivative lines stand at `cntn_to_dcsn.marginal`, `dcsn_to_arvl.marginal`
!egm         at policy  methods.egm.bl         eligible      methods.egm.bl writes 3 lines of the method in the block `policy`; the derivative lines stand at `cntn_to_dcsn.marginal`, `dcsn_to_arvl.marginal`
!explicit               no file                not eligible  no methods file beside the stage file names the method
('!valuemax', '!argmax', '!euler_root', '!egm')
```

`listed["!egm"].files` holds the files that are bound for that method, and `listed.additions` the methods files of the folder that name no solution method, such as a file of handler entries. The folder of the stage `natural` holds none, so the listing prints no line for them. An alternative is judged on the stage file and its own file alone.

The test is of the lines that the files write, since an entry binds without the equations of its method: `policy.method : !egm` binds with none of the three lines of §2.3, and `policy.method : !euler_root` binds with no Euler equation. The function binds nothing and refuses no file.

**Table: the lines that make a stage eligible.** A row is one method or one pair of methods.

| Method | The stage is eligible where |
|---|---|
| `!valuemax`, `!argmax` | A file declares a maximization, `c = argmax_{…}(…)` |
| `!euler_root` | The block of the method holds lines, or the stage file writes the Euler equation, and a file holds a derivative line |
| `!egm` | The block of the method holds lines, or the stage file writes the inverted Euler equation, a line `c[>] = …` that reads a derivative of a value, and a file holds a derivative line |
| `!explicit` | The block of the method holds lines |

The test is of the presence of the lines, not of their content: it does not derive the Euler equation from the declared maximization. It reads the files of one stage. The derivative that an Euler equation reads is the derivative of the continuation value, and the stage's own derivative lines state it where the stage is joined to itself, as the buffer-stock stage is. In a period of several stages the stage that follows states it, and the function does not follow the join.

## 4 The condition of the two methods that work from the Euler equation

The equations of `!euler_root` and of `!egm` give the solution of the declared problem only under a condition, which the package names `euler-eligibility`:

> The method's equations give the maximizer of the declared line where the declared objective is concave and continuously differentiable in the control inside the set from which the control is chosen. At a bound of that set the method's equation holds only with its complementarity condition.

The condition is stated for any control: consumption, a portfolio share or another choice. The objective is the expression that the declared line maximizes, and the set is the one that the line names for the control, as `𝒞(m)` in `c = argmax_{cp : 𝒞(m)}(𝑢(cp) + β*ℒ*V[>])`. For a consumption and saving stage the package's sentence goes on to state the condition on the continuation value:

> In a consumption and saving stage this is so where the continuation value is concave and continuously differentiable above the savings bound, with a positive right derivative at the bound, finite or infinite. Where that derivative is infinite, consumption tends to zero at the bound, a point outside a strictly positive consumption domain. Where it is finite, the constraint binds below some level of resources, and the method's equation holds there only with its complementarity condition.

Each part of that case bears on both methods.

- **Concave and continuously differentiable.** The Euler equation is then defined, sufficient for the maximum, and has at most one root.
- **A positive right derivative at the bound.** The equation `𝑑𝑢(c) = β*D_{a}V[>]` can hold only where its right side is positive. As savings fall to the bound, that side tends to the right derivative there, so the derivative at the bound decides whether the equation has a root at low resources.
- **The infinite case.** The equation has a root at every level of resources above the bound, and consumption tends to zero at the bound. The buffer-stock stage `natural` is this case: at its baseline calibration, income is zero with positive probability.
- **The finite case.** Below some level of resources the equation has no root and the constraint binds. The lines of the method then carry the complementarity condition, as the worker's saving stage of the application `pension-retirement` writes: `𝑑𝑢(c) = β*D_{y_f}V[>] ⟂ m_f - c - c_p >= 0`.

A stage bound under `!euler_root` or `!egm` lists the condition among its obligations, as `stage.obligations()` answers them, marked `required`. The package checks nothing of it: the author is responsible for it. `!valuemax` and `!argmax` need no such condition, since they solve the declared statement itself.

## 5 Former names

Three of the methods had other names, which a methods file may still write.

| Former name | Name |
|---|---|
| `!vfi` | `!valuemax` |
| `!max`, `!discrete_choice` | `!argmax` |
| `!time_iteration` | `!euler_root` |

An entry under a former name binds as its row does and stays as written, and its binding gives a warning that names the entry to write ([The layering steps](API/stage/09-binding-verbs.md) §1.5).

## 6 Checks of the package

- **Admission.** A method typed at a task that its row does not admit is refused ([Methodization](04-methodization.md) §2). `!valuemax` stands at a whole builder, so an entry that types it at the Evaluation that closes a builder is refused.
- **A block of formulas under an Euler-based method.** A block that defines every output by an expression and reads no value input is refused under `!egm` or `!euler_root`, and the refusal names `!explicit`.
- **The condition.** `euler-eligibility` is listed and checked by nothing.
- **Eligibility.** `alternatives` reports the methods for which a stage is eligible (§3.1), and no binding refuses an entry whose method's equations are not declared.
- **No solution.** The package solves nothing. A handler computes a builder under its method ([Handlers](04a-handlers.md)).
