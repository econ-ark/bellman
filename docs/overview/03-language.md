---
title: The Bellman-SYM language
tags:
  - bellman-sym
  - user-facing
  - syntax
  - type
status: Draft
related:
  - "[[01-stage]]"
  - "[[12-equation-parsing-rules]]"
  - "[[13-perch-tagging-rules]]"
date: 2026-09-19
audience: user
type: overview
---

# The Bellman-SYM language

> [!summary]
> In the buffer-stock model, income shocks determine the resources available for consumption and saving. The stage file states the laws of motion, the value equations and the consumption choice. The methods file of the endogenous grid method states the equations by which that method computes the consumption policy.

## 1 The stage syntax

[The stage](02-stage.md) introduced a simple model with assets `b` and one income draw `y`. The [buffer-stock application](../examples/buffer-stock/buffer_stock.md), in its model with the natural borrowing constraint, writes arrival assets as `k` and distinguishes a permanent income shock `ψ` from a transitory shock `ξ`. The individual observes market resources `m` before choosing consumption `c` and saving the remainder `a`.

### 1.1 Typing

#type

A colon introduces a type. For example, `β : (0,1)` gives the discount factor its declared set, the interval strictly between zero and one.

#type #classifier #type/join

The symbol `@` combines the parts of a type. In `c : ℝ₊₊ @ !ctrl`, the set requires positive consumption and the role identifies consumption as the control the individual chooses. [Stages](../Bellman-Sym/01-stage.md) gives the typing rules.

## 2 The buffer-stock stage file

#bl-file #preamble

### 2.1 Preamble

The preamble of `natural.bl` names the sets `Xm` for resources and `Xa` for assets and savings. It declares the parameters, among them four numbers for each income shock, and five derived parameters, each defined with `:=` from the parameters. The symbol `~` assigns each income shock its probability distribution: the permanent shock is a lognormal truncated on both sides, and the transitory shock a mixture of the income while unemployed and such a lognormal. Definitions begin with `:=`, including those for utility and the set of feasible consumption choices `𝒞`.

```bl
@stage: natural

Xm := ℝ
Xa := ℝ

β     : ℝ₊₊          :: ["discount factor of the type"]
ℒ     : (0,1]        :: ["probability of surviving into the next period, perpetual youth"]
ϱ     : (1, inf)     :: ["coefficient of relative risk aversion, greater than one as in Buffer Stock Theory"]
R     : ℝ₊₊          :: ["gross return on assets, earned by survivors, with no annuity market"]
𝒢     : ℝ₊₊          :: ["growth factor of permanent income"]
μ_ψ   : ℝ            :: ["location of log ψ before truncation, set so that E[ψ] = 1"]
s_ψ   : ℝ₊₊          :: ["scale of log ψ before truncation"]
# ψ's floor is positive and otherwise free. The constraint is the natural one, a > −h_min[>], where h_min[>] is
# the present value of the least future income on the path of lowest permanent shocks. The stage takes it in and
# adds the least income of its own period, ξ_u. At ξ_u = 0, the paper's baseline, h_min = 0 at any growth of
# permanent income: the present value of nothing. Where ξ_u is positive, growth at ψ's floor below the return,
# 𝒢*ψ_min < R, is the condition for that present value to stay bounded as the horizon recedes.
ψ_min  : ℝ₊₊          :: ["the lower bound of ψ, strictly positive"]
ψ_max  : ℝ₊₊          :: ["the upper bound of ψ, finite"]
μ_θ   : ℝ            :: ["location of log θ before truncation, set so that E[θ] = 1"]
s_θ   : ℝ₊₊          :: ["scale of log θ before truncation"]
θ_min  : ℝ₊₊          :: ["the lower bound of θ, strictly positive"]
θ_max  : ℝ₊₊          :: ["the upper bound of θ, finite"]
p_zero : (0,1)       :: ["probability ℘ of the unemployment event, positive"]
ξ_u   : ℝ₊ @ [0, ξ_u_sup)   :: ["income ξ_u while unemployed, as a ratio to permanent income, below the lowest employed income"]

ξ_u_sup   : ℝ₊₊ := θ_min/(1 - p_zero*(1 - θ_min))   :: ["the bound of ξ_u: below it the unemployment income is the lowest income"]
ξ_scale   : ℝ₊₊ := (1 - p_zero*ξ_u)/(1 - p_zero)   :: ["the employed draw's scale in ξ, (1 − ℘ξ_u)/(1 − ℘), so that E[ξ] = 1"]
μ_ξ       : ℝ   := μ_θ + log(ξ_scale)   :: ["location of log ξ's employed component before truncation"]
ξ_emp_min : ℝ₊₊ := θ_min*ξ_scale      :: ["the lower bound of ξ's employed component"]
ξ_emp_max : ℝ₊₊ := θ_max*ξ_scale      :: ["the upper bound of ξ's employed component"]

ψ : ℝ₊₊
ψ ~ Truncated(LogNormal(μ_ψ, s_ψ), ψ_min, ψ_max)   :: ["permanent shock, E[ψ] = 1"]
ξ : ℝ₊
ξ ~ Mixture((p_zero, PointMass(ξ_u)), (1 - p_zero, Truncated(LogNormal(μ_ξ, s_θ), ξ_emp_min, ξ_emp_max)))   :: ["transitory income, E[ξ] = 1: ξ_u when unemployed, with probability p_zero, else θ(1 − ℘ξ_u)/(1 − ℘); independent of ψ"]

𝑢(c : ℝ₊₊) := c^(1-ϱ)/(1-ϱ)       :: [id=util]
𝒞(x : Xm) := (0, x + h_min[>])   :: [id=feasible, "consumption below resources plus h_min[>]: a > −h_min[>]"]
```

At market resources `m`, the last line requires positive consumption below `m + h_min[>]`, where `h_min[>]` is minimum human wealth at continuation. Savings must therefore exceed `−h_min[>]`, the borrowing limit. At the baseline calibration the income while unemployed `ξ_u` is zero, so future income can be zero in each period, and minimum human wealth and the borrowing limit are both zero. Feasible savings then satisfy $0<a<m$, although `Xa` is the whole real line. The simple model of [The stage](02-stage.md) §1 admits `c = m`; this set does not.

### 2.2 Blocks

A **block** has a header in square brackets and equations in braces. A forward header lists the states, shocks and controls used to compute the next state. The first forward block takes assets at arrival (`!arvl`) to resources at decision (`!dcsn`).

```bl
[id=arvl_to_dcsn, (k : Xa, ψ, ξ) : !arvl -> (m : Xm) : !dcsn] {
    m = R*k/(𝒢*ψ) + ξ                                   :: [id=market_resources, "a survivor's resources; k is last period's a"]
}

[id=dcsn_to_cntn, (m, c : ℝ₊₊ @ !ctrl) : !dcsn -> (a : Xa) : !cntn] {
    a = m - c                         :: [id=savings]
}
```

A perch name on one side of a header applies to the states there. The shocks `ψ` and `ξ` belong to no perch and are drawn between arrival and decision. Arrival assets `k` are in units of the previous period’s permanent income. Permanent income grows by the factor `𝒢*ψ`, so `R*k/(𝒢*ψ)` expresses the asset return in current units. Adding `ξ` gives resources in those units. The second block subtracts consumption to obtain savings at continuation (`!cntn`).

#annotations

The `id` names a block or an equation within it. A methods file can refer to a block by its name, such as `dcsn_to_arvl`, or to a particular equation within the block. The marks `[<]`, `[~]` and `[>]` identify arrival, decision and continuation within the same stage at any date. The decision mark is usually omitted in the file, and the package prints it, `𝑉∼` and `𝑐∼`.

```bl
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !aux @ !cnst, c) : !cntn
    -> (V : ℝ @ !vlu, h_min : ℝ₊ @ !aux @ !cnst) : !dcsn] {
    V     = 𝑢(c) + β*ℒ*V[>]          :: [id=value]
    h_min = ξ_u + h_min[>]           :: [id=minimum_human_wealth, "the least income of the period, ξ_u, added"]
}

[id=dcsn_to_arvl, (V, h_min) : !dcsn -> (V[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !aux @ !cnst) : !arvl] {
    V[<]     = E_{ψ,ξ}((𝒢*ψ)^(1-ϱ) * V)               :: [id=value]
    h_min[<] = (𝒢*ψ_min/R)*h_min                      :: [id=minimum_human_wealth, "on the path of lowest ψ"]
}
```

A backward header lists the values (`!vlu`), any other variables sent backward (`!aux`) and any control at which its equations are evaluated. The state at the output perch is the argument of the resulting value function and is omitted from the header. At decision the individual receives current utility plus continuation value, discounted by `β` and by the probability of survival `ℒ`. At arrival the stage averages decision value over the two shocks. Value is measured in units of permanent income raised to $1-\varrho$, hence the factor `(𝒢*ψ)^(1-ϱ)`. The decision block adds the income while unemployed, the least income of the period, to minimum human wealth at continuation. The arrival block discounts it along the path of the lowest permanent shock, by the factor `𝒢*ψ_min/R`.

```bl
[id=policy, (V[>] : ℝ @ !vlu, h_min[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{cp : 𝒞(m)}(𝑢(cp) + β*ℒ*V[>])   :: [id=optimality]
}
```

For each feasible trial consumption `cp`, the objective evaluates the continuation value function at savings `m − cp`. The `argmax` identifies the set of maximizers. A solution method selects a consumption policy from that set when several policies attain the maximum. For the stationary buffer-stock continuation value, the maximizer is unique at each positive level of resources. The stage file states no first-order condition: it declares the abstract problem alone, and the Euler equation and the derivatives of the values stand in the methods files of the methods that read them (§3). [Appendix C, rules R7–R8](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md#r7-the-operations-a-line-writes) gives the general interpretation.

## 3 The methods file

The accompanying `methods.egm.bl` identifies the same `policy` block and assigns the **endogenous grid method** (`!egm`). It also defines marginal utility, `𝑑𝑢`, and its inverse, `𝑑𝑢𝑖𝑛𝑣`, which the method's first line calls; the stage file defines neither. The method fixes savings points $a_j$ and computes the corresponding resource levels.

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

The first line computes candidate consumption $f(a)$ from marginal continuation value. The second gives the resources $\varphi(a)=a+f(a)$ required to save $a$ and consume $f(a)$. The third states the relation to the consumption policy, $\pi(\varphi(a))=f(a)$. [Appendix C §4.6](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md#46-the-endogenous-grid-policy-with-and-without-its-final-line) gives the conditions under which these pairs identify the policy.

The model's files name no numerical technique, write no grid and declare no setting. The grid of savings, the interpolation of the policy between the computed resource levels and the quadrature of the expectation over the income shocks are choices of the program that solves the model. The methods file gives no rule for resources below the first computed level. At the baseline, a zero transitory draw at the smallest arrival asset point can put resources in this interval. Extending the first positive consumption value as a constant would make consumption exceed resources near zero.

The method reads the derivatives of the decision and arrival values, which the last two blocks of the methods file state, each a derivative line added to the value block of the same id: at decision, marginal value equals marginal utility; at arrival, the expectation carries the factor `R*(𝒢*ψ)^(-ϱ)` of the law of motion and of the normalization of value. The package reads a derivative line in either file, and this stage file writes none. [Methodization](../Bellman-Sym/04-methodization.md) describes how methods are assigned to a [builder](../wiki/builder.md), the operation defined by a block, or to a [function to represent numerically](08-fields-evaluation-and-methods.md).
