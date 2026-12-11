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
> In the buffer-stock model, income shocks determine the resources available for consumption and saving. The stage file states the laws of motion, the value equations and the consumption choice. The methods file specifies how to compute the consumption policy on a grid.

## 1 The stage syntax

[The stage](02-stage.md) introduced a simple model with assets `b` and one income draw `y`. The [buffer-stock application](../examples/buffer-stock/buffer_stock.md) writes arrival assets as `k` and distinguishes a permanent income shock `ψ` from a transitory shock `ξ`. The individual observes market resources `m` before choosing consumption `c` and saving the remainder `a`.

### 1.1 Typing

#type

A colon introduces a type. For example, `β : (0,1)` gives the discount factor its declared set, the interval strictly between zero and one.

#type #classifier #type/join

The symbol `@` combines the parts of a type. In `c : ℝ₊₊ @ !ctrl`, the set requires positive consumption and the role identifies consumption as the control the individual chooses. [Stages](../Bellman-Sym/01-stage.md) gives the typing rules.

## 2 The buffer-stock stage file

#bl-file #preamble

### 2.1 Preamble

The preamble of `buffer_stock.bl` names the sets `Xm` for resources and `Xa` for assets and savings. The symbol `~` assigns each income shock its probability law. Definitions begin with `:=`, including those for utility, marginal utility, inverse marginal utility and the set of feasible consumption choices `Γ_c`.

```bl
@stage: buffer_stock

Xm := ℝ
Xa := ℝ

β : (0,1)        :: ["discount factor"]
ρ : (1, inf)     :: ["coefficient of relative risk aversion, greater than one"]
R : ℝ₊₊          :: ["gross interest rate"]
Γ : ℝ₊₊          :: ["deterministic permanent income growth factor"]
σ_ψ : ℝ₊         :: ["standard deviation of the log permanent shock"]
σ_ξ : ℝ₊         :: ["standard deviation of the log transitory shock, conditional on a positive draw"]
p_zero : (0,1)   :: ["probability ℘ of a zero transitory draw"]
μ_ξ := -log(1 - p_zero) - σ_ξ^2/2   :: ["log-mean of the positive transitory draw, at which E[ξ] = 1"]

ψ : ℝ₊₊
ψ ~ LogNormal(-(σ_ψ^2)/2, σ_ψ)
ξ : ℝ₊
ξ ~ Mixture((p_zero, 0), (1 - p_zero, LogNormal(μ_ξ, σ_ξ)))

𝑢(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)         :: [id=util]
𝑑𝑢(c : ℝ₊₊) := c^(-ρ)               :: [id=marg_util]
𝑑𝑢𝑖𝑛𝑣(v : ℝ₊₊) := v^(-1/ρ)     :: [id=inv_marg_util]

Γ_c(x : Xm) := {c : ℝ₊₊ | c < x + h_min[>]}   :: [id=feasible_consumption]
```

At market resources `m`, the last line requires positive consumption below `m + h_min[>]`, where `h_min[>]` is minimum human wealth at continuation. Savings must therefore exceed `−h_min[>]`, the borrowing limit. In the stationary application, future income can be zero in each period, so minimum human wealth and the borrowing limit are both zero. Feasible savings then satisfy $0<a<m$, although `Xa` is the whole real line. The simple model of [The stage](02-stage.md) §1 admits `c = m`; this set does not.

### 2.2 Blocks

A **block** has a header in square brackets and equations in braces. A forward header lists the states, shocks and controls used to compute the next state. The first forward block takes assets at arrival (`!arvl`) to resources at decision (`!dcsn`).

```bl
[id=arvl_to_dcsn, (k : Xa, ψ, ξ) : !arvl -> (m : Xm) : !dcsn] {
    m = R*k/(Γ*ψ) + ξ               :: [id=market_resources]
}

[id=dcsn_to_cntn, (m, c : ℝ₊₊ @ !ctrl) : !dcsn -> (a : Xa) : !cntn] {
    a = m - c                       :: [id=savings]
}
```

A perch name on one side of a header applies to the states there. The shocks `ψ` and `ξ` belong to no perch and are drawn between arrival and decision. Arrival assets `k` are in units of the previous period’s permanent income. Permanent income grows by the factor `Γ*ψ`, so `R*k/(Γ*ψ)` expresses the asset return in current units. Adding `ξ` gives resources in those units. The second block subtracts consumption to obtain savings at continuation (`!cntn`).

#annotations

The `id` names a block or an equation within it. A methods file can refer to a block by its name, such as `dcsn_to_arvl`, or to a particular equation within the block. The marks `[<]`, `[~]` and `[>]` identify arrival, decision and continuation within the same stage at any date. The decision mark is usually omitted in the file, and the package prints it, `𝑉∼` and `𝑐∼`.

```bl
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !vlu @ !cnst, c) : !cntn -> (V : ℝ @ !vlu, h_min : ℝ₊ @ !vlu @ !cnst) : !dcsn] {
    V = 𝑢(c) + β*V[>]               :: [id=value]
    h_min = h_min[>]                 :: [id=minimum_human_wealth]
}

[id=dcsn_to_arvl, (V, h_min) : !dcsn -> (V[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !vlu @ !cnst) : !arvl] {
    V[<] = E_{ψ,ξ}((Γ*ψ)^(1-ρ) * V)     :: [id=value]
    h_min[<] = if σ_ψ > 0 then 0 else Γ*h_min/R :: [id=borrowing_bound]
}
```

A backward value header lists the values read and written and any control at which its equations are evaluated. The state at the output perch is the argument of the resulting value function and is omitted from the header. At decision the individual receives current utility plus discounted continuation value. At arrival the stage averages decision value over the two shocks. Value is measured in units of permanent income raised to $1-\rho$, hence the factor `(Γ*ψ)^(1-ρ)`. The decision block carries minimum human wealth back from continuation. The arrival block sets it to zero when `σ_ψ > 0`, as in the application’s calibration.

```bl
[id=policy, (V[>] : ℝ @ !vlu, h_min[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{cp : Γ_c(m)}(𝑢(cp) + β*V[>])     :: [id=optimality]
}
```

For each feasible trial consumption `cp`, the objective evaluates the continuation value function at savings `m − cp`. The `argmax` identifies the set of maximizers. A solution method selects a consumption policy from that set when several policies attain the maximum. For the stationary buffer-stock continuation value, the maximizer is unique at each positive level of resources. [Appendix C, rules R7–R8](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md#r7-the-operations-a-line-writes) gives the general interpretation.

## 3 The methods file

The accompanying `methods.bl` identifies the same `policy` block and assigns the **endogenous grid method** (`!egm`). The method fixes savings points $a_j$ and computes the corresponding resource levels. The first savings point is `extra_grid` above the borrowing limit, or 0.001 in the stationary application.

```bl
[id=policy, policy.method : !egm | policy.grid : !Cartesian(a=(extra_grid - h_min[>], a_max, n_a))
    | policy.evaluate.method : !Linear] {
    c[>] = (β*D_{a}V[>])^(-1/ρ)       :: [id=InvEuler]
    m[>] = a + c[>]                 :: [id=g_cntn_to_dcsn]
    c[~] = c[>]                     :: [id=cons_choice]
}
```

The first line computes candidate consumption $f(a)$ from marginal continuation value. The second gives the resources $\varphi(a)=a+f(a)$ required to save $a$ and consume $f(a)$. The third states the relation to the consumption policy, $\pi(\varphi(a))=f(a)$. [Appendix C §4.6](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md#46-the-endogenous-grid-policy-with-and-without-its-final-line) gives the conditions under which these pairs identify the policy.

The header assigns linear interpolation (`!Linear`) to `policy.evaluate`, the operation that evaluates the policy between the computed resource levels. The methods file gives no rule for resources below the first such level. At the smallest arrival asset point in the stationary application, a zero transitory draw can put resources in this interval. Extending the first positive consumption value as a constant would make consumption exceed resources near zero.

```bl
[id=cntn_to_dcsn] {
    D_{m}V = 𝑑𝑢(c)                                  :: [id=marginal]
}

[id=dcsn_to_arvl
    | E_ψ_ξ.method : !gauss_hermite(n_ψ=n_ψ_nodes, n_ξ=n_ξ_nodes)
    | evaluate.method : !Linear
    | evaluate.grid : !Cartesian(k=(k_min, k_max, n_k))] {
    D_{k}V[<] = E_{ψ,ξ}(R * (Γ*ψ)^(-ρ) * D_{m}V)    :: [id=marginal]
}
```

The remaining two entries add derivatives to the decision and arrival value equations. The arrival entry uses quadrature to approximate the expectation over the income shocks and linear interpolation on a grid of assets `k` to represent arrival value and its derivative. [Methodization](../Bellman-Sym/04-methodization.md) describes how methods are assigned to a [builder](../wiki/builder.md), the operation defined by a block, or to a [function to represent numerically](08-fields-evaluation-and-methods.md).
