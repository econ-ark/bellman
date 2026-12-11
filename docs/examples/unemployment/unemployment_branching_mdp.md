---
audience: user
type: example
topic: [applications]
---
# Formal MDP: Unemployment Branching Portfolio-Consumption

> Source: the folder of stage files `unemployment_branching_doloplus/` of the [earlier dolo-plus YAML design](../index.md); the folder is no longer in the repository.

## Model

An agent enters the period with investable assets $k \in \mathbb{R}_{++}$. Employment status is then realized exogenously:

- with probability $p_e$, the agent is employed and enters the `worker_port` stage,
- with probability $1-p_e$, the agent is unemployed and enters the `unemployed_port` stage.

In the employed branch, the agent chooses a risky portfolio share $\varsigma \in [0,1]$ before the joint shocks $(\Psi_w, \theta_w)$ are realized. Cash-on-hand is

$$
m = k\bigl(\varsigma \Psi_w + (1-\varsigma)R\bigr) + \theta_w.
$$

In the unemployed branch, the agent chooses a risky portfolio share $\varsigma \in [0,1]$ before a single placeholder return shock $\Psi_u$ is realized. There is no labor-income shock in this branch, so cash-on-hand is

$$
m = k\bigl(\varsigma \Psi_u + (1-\varsigma)R\bigr).
$$

After either branch, the period fans in to a common consumption stage. The agent chooses consumption $c \in (0,m]$, end-of-period assets are

$$
a = m - c,
$$

and the next period is reached via the inter-period connector

$$
\tau : a \mapsto k.
$$

The connector pairs current savings `a` with investable assets `k` at arrival next period. Each stage keeps its own name.

Preferences are CRRA:

$$
u(c) = \frac{c^{1-\rho}}{1-\rho},
$$

with discount factor $\beta \in (0,1)$ and risk-aversion parameter $\rho > 0$.

<a id="perch-value-bellman-factorization"></a>

## Bellman Equation

Let $v_{\prec}^{+}(k)$ denote the next-period arrival value function. Under the inter-period connector $\tau : a \mapsto k$, the continuation value entering the current consumption stage is

$$
v_{\succ}(a) \coloneqq (\tau^{*}v_{\prec}^{+})(a) = v_{\prec}^{+}(\tau(a)).
$$

This is the pullback of the next period's arrival value along the connector: the current consumption stage reads a continuation value $v_{\succ}$, and the next period supplies the arrival value $v_{\prec}^{+}$.

Let $v_{\mathrm{cons}}$, $v_{\mathrm{worker}}$, and $v_{\mathrm{unemployed}}$ denote the decision value functions of the three non-trivial stages. Then:

$$
v_{\mathrm{cons}}(m)
= \max_{0 < c \le m} \left\{ \frac{c^{1-\rho}}{1-\rho} + \beta v_{\succ}(a) \right\},
\qquad a = m-c.
$$

$$
v_{\mathrm{worker}}(k)
= \max_{\varsigma \in [0,1]} \mathbb{E}_{\Psi_w,\theta_w}\left[v_{\mathrm{cons}}\!\left(k(\varsigma \Psi_w + (1-\varsigma)R) + \theta_w\right)\right].
$$

$$
v_{\mathrm{unemployed}}(k)
= \max_{\varsigma \in [0,1]} \mathbb{E}_{\Psi_u}\left[v_{\mathrm{cons}}\!\left(k(\varsigma \Psi_u + (1-\varsigma)R)\right)\right].
$$

$$
v(k)
= p_e\, v_{\mathrm{worker}}(k) + (1-p_e)\, v_{\mathrm{unemployed}}(k).
$$

## Stage Decomposition

### Employment status

This is a nature-controlled branching stage with arrival state $x_{\prec} = \{k\}$, decision state $x = \{k\}$, and branch-keyed continuation states

$$
x_{\succ,\mathrm{worker}} = \{k_w\}, \qquad x_{\succ,\mathrm{unemployed}} = \{k_u\}.
$$

In the reading of the stage file, the equations of its forward blocks implicitly define

$$
g_{\prec\sim}^{\mathrm{empl}}(k_{\prec}) = k_{\prec}, \qquad
g_{\sim\succ,\mathrm{worker}}^{\mathrm{empl}}(k) = k, \qquad
g_{\sim\succ,\mathrm{unemployed}}^{\mathrm{empl}}(k) = k.
$$

Equivalently, written with perch marks as in a stage file,

$$
k = k[<], \qquad
k_w[>] = k, \qquad
k_u[>] = k.
$$

The branch-specific continuation-value family is
$\left(v_{\succ,\mathrm{worker}}, v_{\succ,\mathrm{unemployed}}\right)$, so the backward builder is the probability-weighted aggregation

$$
v(k)
= p_e\, v_{\succ,\mathrm{worker}}(k)
+ (1-p_e)\, v_{\succ,\mathrm{unemployed}}(k),
\qquad
v_{\prec}(k) = v(k).
$$

In YAML surface syntax, this is the branch family declared by `values.V[>] = {worker: V_worker, unemployed: V_unemployed}`, so the builder reads as `V = p_e*V[>][worker] + (1-p_e)*V[>][unemployed]`.

### Worker portfolio

This stage has arrival state $\{k_w\}$, control $\varsigma$, post-decision shocks $(\Psi_w,\theta_w)$, and continuation state $\{m\}$.

Its transition equalities define the implicit maps

$$
g_{\prec\sim}^{\mathrm{worker}}(k_w) = k_w,
$$

$$
g_{\sim\succ}^{\mathrm{worker}}(k_d,\varsigma,\Psi_w,\theta_w)
= k_d(\varsigma \Psi_w + (1-\varsigma)R) + \theta_w.
$$

Equivalently, the stage equations are $k_d = k_w$ and $m = k_d(\varsigma \Psi_w + (1-\varsigma)R) + \theta_w$.

Because the shocks are realized after the portfolio decision, the expectation is in the backward builder `cntn_to_dcsn`, not in `dcsn_to_arvl`. The backward recursion is

$$
v_{\mathrm{worker}}(k_d)
= \max_{\varsigma \in [0,1]}
\mathbb{E}_{\Psi_w,\theta_w}\left[
v_{\succ}\!\left(g_{\sim\succ}^{\mathrm{worker}}(k_d,\varsigma,\Psi_w,\theta_w)\right)
\right],
\qquad
v_{\prec,\mathrm{worker}}(k_w) = v_{\mathrm{worker}}(k_w).
$$

### Unemployed portfolio

This stage has arrival state $\{k_u\}$, control $\varsigma$, shock $\Psi_u$, and continuation state $\{m\}$.

Its transition equalities define

$$
g_{\prec\sim}^{\mathrm{unemployed}}(k_u) = k_u,
$$

$$
g_{\sim\succ}^{\mathrm{unemployed}}(k_d,\varsigma,\Psi_u)
= k_d(\varsigma \Psi_u + (1-\varsigma)R).
$$

Equivalently, the stage equations are $k_d = k_u$ and $m = k_d(\varsigma \Psi_u + (1-\varsigma)R)$.

Its backward recursion is

$$
v_{\mathrm{unemployed}}(k_d)
= \max_{\varsigma \in [0,1]}
\mathbb{E}_{\Psi_u}\left[
v_{\succ}\!\left(g_{\sim\succ}^{\mathrm{unemployed}}(k_d,\varsigma,\Psi_u)\right)
\right],
\qquad
v_{\prec,\mathrm{unemployed}}(k_u) = v_{\mathrm{unemployed}}(k_u).
$$

### Consumption

This stage has arrival state $\{m\}$, control $c$, and continuation state $\{a\}$.

Its transition equalities define

$$
g_{\prec\sim}^{\mathrm{cons}}(m) = m, \qquad
g_{\sim\succ}^{\mathrm{cons}}(m_d,c) = m_d - c.
$$

Equivalently, the stage equations are $m_d = m$ and $a = m_d - c$.

Its backward builder is

$$
v_{\mathrm{cons}}(m_d)
= \max_{0 < c \le m_d} \left\{ \frac{c^{1-\rho}}{1-\rho} + \beta v_{\succ}(a) \right\},
\qquad
v_{\prec,\mathrm{cons}}(m) = v_{\mathrm{cons}}(m).
$$

The EGM representation uses the marginal continuation value $\partial_a v_{\succ}(a)$ and the inverse map associated with $g_{\sim\succ}^{\mathrm{cons}}$. Candidate consumption at savings $a$ is

$$
\hat{c}(a) = \left(\beta\,\partial_a v_{\succ}(a)\right)^{-1/\rho},
$$

and the resources at which saving $a$ is chosen are

$$
\left(g_{\sim\succ}^{\mathrm{cons}}\right)^{-1}(a,\hat{c}(a)) = a + \hat{c}(a).
$$

The candidate $\hat{c}$ is a function of savings, and the consumption policy is a function of resources $m_d$; at each savings point where the Euler equation holds, the policy at $m_d = a + \hat{c}(a)$ is $\hat{c}(a)$.

## Composition and Wiring

The period wiring is

```text
employment_status -> worker_port      -> cons_stage
employment_status -> unemployed_port  -> cons_stage
```

The branching stage fans out via the distinct continuation states `k_w` and `k_u`. The two portfolio stages then fan in to the shared arrival state `m` of `cons_stage`. Under the rules of [stage composition](../../bellman-calculus/07-stage-composition.md), this is an identity composition on a common arrival space: both upstream stages expose the same continuation name `m`, so no intra-period connector is needed.

The inter-period connector is the pairing

```yaml
{a: k}
```

so the next period starts again from investable assets `k`. This inter-period connector induces the pullback $v_{\succ} = \tau^{*}v_{\prec}^{+}$ used in the Bellman equation above.

## Calibration

| Symbol | Value | Description |
|---|---|---|
| $\beta$ | 0.96 | discount factor |
| $\rho$ | 2.0 | CRRA risk aversion |
| $R$ | 1.02 | gross risk-free return |
| $p_e$ | 0.95 | employment probability |
| $\mu_{\Psi_w}$ | 0.04 | worker risky-return log-mean |
| $\sigma_{\Psi_w}$ | 0.15 | worker risky-return log-std |
| $\mu_{\theta_w}$ | 0.0 | worker labor-income log-mean |
| $\sigma_{\theta_w}$ | 0.10 | worker labor-income log-std |
| $\rho_{\zeta_w}$ | 0.0 | worker shock-correlation placeholder |
| $\mu_{\Psi_u}$ | 0.04 | unemployed risky-return log-mean |
| $\sigma_{\Psi_u}$ | 0.15 | unemployed risky-return log-std |
