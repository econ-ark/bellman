---
audience: user
type: example
topic: [applications]
---
# Buffer-stock consumption

> [!note] Source
> Application folder: [`applications/buffer-stock/`](https://github.com/econ-ark/bellman/tree/main/applications/buffer-stock), which holds the stage file of the model with the natural borrowing constraint, `declaration/stages/natural/natural.bl`, and beside it one methods file for each solution method, each an addition to the stage file: `methods.egm.bl`, `methods.euler_root.bl` and `methods.argmax.bl`, in the layout of [Model directory layout](../../Bellman-Sym/reference/model-directory-layout.md). The folder also states a model with an artificial borrowing constraint and the Tractable model, which this page does not show. The model's files name no numerical technique, write no grid and declare no setting. A related single-stage model, whose income is drawn independently each period and has no permanent component, is the application [`applications/consumption-savings-iid/`](https://github.com/econ-ark/bellman/tree/main/applications/consumption-savings-iid).

This example presents the buffer stock saving model (Carroll, 2024) in its normalized (ratio) form. Normalizing by permanent income reduces the state from two variables $(\mathbf{m}, \mathbf{P})$ to one $(m = \mathbf{m}/\mathbf{P})$, yielding a stationary single-stage problem suitable for EGM.

> [!note] Source
> Based on Carroll (2024), "Theoretical Foundations of Buffer Stock Saving," Problem $\mathscr{P}_N$.

## Model Overview

| Feature | Description |
|---------|-------------|
| **Stages** | 1 (consumption-savings with expectation and maximization) |
| **Shocks** | Permanent ($\psi$) and transitory ($\xi$), IID, each a lognormal truncated on both sides; $\xi$ equals the income while unemployed with a small probability |
| **Solution** | Endogenous Grid Method (EGM), with the Euler equation and the maximization as alternatives |
| **State** | Normalized market resources $m$ |
| **Horizon** | Infinite (stationary) |

## Bellman Equation

$$
v(m) = \max_{0 < c < m} \left\{ \frac{c^{1-\varrho}}{1-\varrho} + \beta \mathcal{L} \,\mathbb{E}\!\left[(\mathcal{G} \psi')^{1-\varrho}\, v\!\left(\frac{R\,(m - c)}{\mathcal{G} \psi'} + \xi'\right)\right] \right\}
$$

The equation uses the zero minimum human wealth of the baseline calibration, at which income while unemployed is zero. The transition equations are

$$
\begin{aligned}
a &= m - c \\
m' &= \frac{R}{\mathcal{G} \psi'}\, a + \xi'
\end{aligned}
$$

Variables and parameters. Market resources, consumption, end-of-period assets and transitory income are ratios to permanent income $P_t$:

- $m$ = market resources
- $c$ = consumption
- $a$ = end-of-period assets
- $\psi$ = permanent income shock ($\mathbb{E}[\psi] = 1$, $0 < \psi_{\min} \le \psi \le \psi_{\max}$)
- $\xi$ = transitory income shock ($\mathbb{E}[\xi] = 1$; equals the income while unemployed $\xi_u \ge 0$ with probability $\wp > 0$)
- $R$ = gross interest rate
- $\mathcal{G}$ = growth factor of permanent income
- $\beta$ = discount factor
- $\mathcal{L}$ = probability of surviving into the next period
- $\varrho$ = coefficient of relative risk aversion ($\varrho > 1$)

The weighting factor $(\mathcal{G} \psi)^{1-\varrho}$ arises from normalizing the value function: $v(m) \;=\; \mathbf{V}(\mathbf{m}, \mathbf{P})\,/\,\mathbf{P}^{1-\varrho}$.

## First-Order Conditions

**Euler equation:**

$$
c^{-\varrho} = R\,\beta \mathcal{L}\,\mathbb{E}\!\left[(\mathcal{G} \psi')^{-\varrho}\, c'(m')^{-\varrho}\right]
$$

**Envelope condition:**

$$
v'(m) = c(m)^{-\varrho}
$$

The stage file states neither, since it declares only the abstract problem. The methods file `methods.euler_root.bl` states the first-order condition as the line `euler` of its policy block, and that file and `methods.egm.bl` both state the envelope condition as the line `marginal` of the decision value block ([Methods Files](#methods-files)).

## State-Space Diagram

```
(k) ──shocks (ψ, ξ)──▶ (m) ──c──▶ (a)
```

A single stage per period: the arrival state $k$, the assets carried from the previous period, is transformed by two shocks into market resources $m$; consumption $c$ determines the end-of-period assets $a = m - c$.

## Stage File

The stage file declares the abstract problem: the income distributions, utility, feasible consumption, the forward and backward equations and the maximization. The stage takes nonnegative minimum human wealth `h_min[>]` as a constant continuation input. Its negative is the natural borrowing limit on end-of-period assets. The policy block maximizes the stated decision value.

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

[id=arvl_to_dcsn, (k : Xa, ψ, ξ) : !arvl -> (m : Xm) : !dcsn] {
    m = R*k/(𝒢*ψ) + ξ                                   :: [id=market_resources, "a survivor's resources; k is last period's a"]
}

[id=dcsn_to_cntn, (m, c : ℝ₊₊ @ !ctrl) : !dcsn -> (a : Xa) : !cntn] {
    a = m - c                         :: [id=savings]
}

[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !aux @ !cnst, c) : !cntn
    -> (V : ℝ @ !vlu, h_min : ℝ₊ @ !aux @ !cnst) : !dcsn] {
    V     = 𝑢(c) + β*ℒ*V[>]          :: [id=value]
    h_min = ξ_u + h_min[>]           :: [id=minimum_human_wealth, "the least income of the period, ξ_u, added"]
}

[id=dcsn_to_arvl, (V, h_min) : !dcsn -> (V[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !aux @ !cnst) : !arvl] {
    V[<]     = E_{ψ,ξ}((𝒢*ψ)^(1-ϱ) * V)               :: [id=value]
    h_min[<] = (𝒢*ψ_min/R)*h_min                      :: [id=minimum_human_wealth, "on the path of lowest ψ"]
}

[id=policy, (V[>] : ℝ @ !vlu, h_min[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{cp : 𝒞(m)}(𝑢(cp) + β*ℒ*V[>])   :: [id=optimality]
}
```

### Arrival Transition

The arrival block `arvl_to_dcsn` writes $m = R\,k/(\mathcal{G}\psi) + \xi$, which combines two steps from the levels problem:

1. **Bank balances**: $b = R\,k/(\mathcal{G}\psi)$, where the denominator $\mathcal{G}\psi$ is the realized permanent income growth factor.
2. **Market resources**: $m = b + \xi$, adding transitory income.

### Builders

- `cntn_to_dcsn`, the decision value builder: $V = u(c) + \beta \mathcal{L} V^{>}$, at the consumption the policy chooses. The decision value of minimum human wealth adds the income while unemployed, $\xi_u$, the least income of the period, to its incoming value.
- `policy`, the policy builder: the maximization of $u(c') + \beta \mathcal{L} V^{>}$ over consumption $0<c'<m+h_{\min}^{>}$, given minimum human wealth at continuation. Its first-order condition, $u'(c) = \beta \mathcal{L}\, D_a V^{>}$, is a line of the methods file `methods.euler_root.bl`.
- `dcsn_to_arvl`, the arrival value builder: $V^{<} = \mathbb{E}_{\psi,\xi}[(\mathcal{G}\psi)^{1-\varrho}\, V]$, the decision value read at $m = R\,k/(\mathcal{G}\psi) + \xi$, and minimum human wealth on the path of the lowest permanent shock, $h_{\min}^{<} = (\mathcal{G}\psi_{\min}/R)\, h_{\min}$.

The stage file authors utility in closed form and states no derivative of a value. It names no method: each methods file beside it names one and declares the further equations that the method requires, as the next section shows.

## Methods Files

Each solution method has a methods file of its own beside the stage file, which names the method and declares every further equation and condition that the method requires ([Methodization](../../Bellman-Sym/04-methodization.md)). `methods.egm.bl` chooses the endogenous grid method, `!egm`, on `policy`, and defines marginal utility, `𝑑𝑢`, and its inverse, `𝑑𝑢𝑖𝑛𝑣`. The method needs no Euler equation: it applies the inverse of marginal utility to the discounted expected marginal value at each level of savings.

Three policy lines state the inverted Euler equation, the inverse transition and the chosen consumption. In the methodized stage, the stage that methodization gives, these three lines are the lines of the policy block, and the maximization of the stage file stays in the block as a documentation line marked `!doc` ([Methodization](../../Bellman-Sym/04-methodization.md) §5). The candidate `c[>]` and the implied resources `m[>]` are auxiliary variables at the continuation perch, read as `stage["c[>]"]` and `stage["m[>]"]`; the candidate is not the control `c`. The methods file names no grid of savings and no interpolation: a program that solves the model chooses both. Where its grid of savings starts above the borrowing limit, the first implied resource level is positive, and the methods file leaves consumption below that level unspecified. Extending the first consumption value as a constant would exceed resources for sufficiently small positive resources.

The methods file also states a derivative line for each value builder, in a block that names the builder by its id. At the decision, marginal value equals marginal utility. At arrival, the expectation has weight $R(\mathcal{G}\psi)^{-\varrho}$, from the forward transition and value normalization.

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

The model's files name no numerical technique, write no grid and declare no setting. How the expectation over the two shocks is taken, where a function is computed and how it is read between those points are the choices of the program that solves the model. The application's Rosetta stone to HARK, `code/hark_rosetta_buffer_stock_theory.py`, solves the model with HARK's own techniques and settings.

The example makes the stage by a [`Stage`](../../Bellman-Sym/API/stage/01-the-stage.md#1-making-a-stage) and takes its three [layering steps](../../Bellman-Sym/API/stage/09-binding-verbs.md), parameterization, methodization and settingization. Each step keeps a new [level](../../Bellman-Sym/API/stage/09-binding-verbs.md) of the stage and changes no level, and every read on `stage` goes to the settingized level, the latest level. The files declare no setting, so settingization binds the empty mapping. The call to `check_inputs` checks the supplied continuation value and minimum human wealth before any routine computes the policy; each input is keyed by the reading of its representing function at the continuation perch, `stage["V[>]"].func` or `stage["h_min[>]"].func` ([Variables and functions](../../Bellman-Sym/API/stage/01a-variables-and-functions.md) §2).

```python
from pathlib import Path
from bellman.stage import Stage, load_stage

application = Path("applications/buffer-stock")
path = application / "declaration/stages/natural/natural.bl"
stage = Stage(load_stage(path))
stage.bind(application / "declaration/calibration/natural.baseline.yml")
stage.bind(path.with_name("methods.egm.bl"))
stage.bind({})
inputs = {
    stage["V[>]"].func: lambda a: -1 / (1 + a),
    stage["h_min[>]"].func: 0.0,
}
conditions = stage.check_inputs(inputs)
policy = stage.builder["policy"].kernels(inputs=inputs)
print(stage.methods)
print(stage.settings)
```

```text
policy   !egm
none
```

`stage.methods` lists the one method that the files bind, the endogenous grid method at the policy builder, and `stage.settings` lists no setting. The returned conditions retain any property of the supplied value function that the package cannot decide. The callable above is an illustrative continuation value, not a solved stationary value.

## Period and trellis

The application’s `declaration/trellis.natural.baseline.yml` specifies one period at the baseline calibration, with the methods file of the endogenous grid method. Repeating this period in the stationary interpretation identifies end-of-period savings $a$ with the next period’s arrival capital $k$. A stationary solution requires a fixed point for the value function and minimum human wealth. A finite recursion starts with terminal data. [Trellises](../../Bellman-Sym/07-trellis.md)

## Endogenous grid method

The Endogenous Grid Method solves this model by inverting the Euler equation:

1. **Start** with the continuation marginal value $dV^{>}(a)$ on an exogenous grid of end-of-period assets $\{a_1, \dots, a_n\}$.
2. **InvEuler**: $c_i = (\beta \mathcal{L} \cdot dV^{>}(a_i))^{-1/\varrho}$.
3. **Endogenous grid** (`endoggrid`): $m_i = a_i + c_i$.
4. **Envelope** (the derivative line of `cntn_to_dcsn`): $dV(m) = c(m)^{-\varrho}$, where the policy $c(m)$ is read by linear interpolation between the pairs $(m_i, c_i)$.
5. **Expectation** (the derivative line of `dcsn_to_arvl`): $dV^{<}(k) = R\,\mathbb{E}_{\psi,\xi}[(\mathcal{G}\psi)^{-\varrho}\, dV(Rk/(\mathcal{G}\psi) + \xi)]$.
6. **Iterate**: savings $a$ are the next period's arrival capital $k$, so the arrival marginal value of step 5 is the continuation marginal value with which the next iteration starts, $dV^{>}(a) = dV^{<}(a)$. Repeat until convergence.

The pairs $(m_i, c_i)$ determine the policy at the $m_i$ where implied resources increase strictly with savings, as they do for a concave continuation value with positive marginal value ([Appendix C §4.6](../../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md#46-the-endogenous-grid-policy-with-and-without-its-final-line)). The stage lists these conditions as the obligation `euler-eligibility` and checks none of them.

At the baseline calibration the transitory shock is zero with positive probability, and step 5 evaluates $dV$ at resources $Rk/(\mathcal{G}\psi)$. Where the grid of savings starts above zero, at arrival assets equal to its first node these lie below the first implied resource level $m_1 = a_1 + c_1$ whenever $\psi \ge R/\mathcal{G}$. The methods file states no policy below $m_1$ ([Methods files](#methods-files)), so the iteration needs an extension there. With a grid that starts at zero and zero minimum human wealth the first pair is the limit $(0, 0)$ ([Borrowing-bound check](#borrowing-bound-check)).

The normalization weight $(\mathcal{G}\psi)^{-\varrho}$ in the marginal-value expectation (step 5) is the key difference from a model without permanent income growth.

## Solution from the Euler equation

The methods file `methods.euler_root.bl`, an alternative to `methods.egm.bl`, names `!euler_root` and declares the Euler equation of the section on first-order conditions as the line `euler` of its policy block: under the method the policy solves that equation for consumption. In the methodized stage the line `euler` is the line of the policy block, and the maximization stays in the block as a documentation line.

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

The file declares marginal utility and the two derivative lines that the equation reads, in the same words as `methods.egm.bl`: two methods files state the same lines, and each methodized stage holds one copy of them. A third file, `methods.argmax.bl`, names `!argmax`, which solves the maximization as the stage file declares it and needs no line of its own:

```bl
@methods: natural

policy.method : !argmax
```

Neither file names a grid, a numerical technique or a setting. `models.yml` names the methods file of each solution method, and a trellis names the one that its period takes. The application holds no program that solves the stage from the Euler equation; its program solves the stage by the endogenous grid method. [Solution methods and their equations](../../Bellman-Sym/04b-solution-methods.md) states what each method requires of a stage.

## Calibration (Baseline)

The worked calculation on this page uses the calibration `declaration/calibration/natural.baseline.yml`, the baseline of *Theoretical Foundations of Buffer Stock Saving*: `β` = 0.96, `ℒ` = 1, `ϱ` = 2, `R` = 1.04, `𝒢` = 1.03, `p_zero` = 0.005 and `ξ_u` = 0. Each shock is a lognormal truncated at three standard deviations of its log before truncation, whose log has a standard deviation of 0.1 after truncation and whose mean is one; its four numbers are its location, its scale and its two bounds. The calibration `natural.positive_unemployment_income.yml` differs in one value, an income while unemployed of `ξ_u` = 0.3.

The stage file defines five derived parameters, constants that it defines from its parameters with `:=` and that take the value of their definitions at each calibration. The calibration supplies no value for them, and a calibration that does is refused under [`derived-parameter`](../../Bellman-Sym/reference/refusals.md#derived-parameter). The scale of the employed draw, `ξ_scale := (1 - p_zero*ξ_u)/(1 - p_zero)`, makes the mean of the transitory draw one at every calibration at which the mean of the employed draw θ is one, since the employed component of ξ is θ times `ξ_scale`:

$$
\mathbb{E}[\xi] = \wp\, \xi_u + (1 - \wp)\, \frac{1 - \wp\, \xi_u}{1 - \wp}\, \mathbb{E}[\theta] = \wp\, \xi_u + (1 - \wp\, \xi_u) = 1 .
$$

The location `μ_ξ` and the bounds `ξ_emp_min` and `ξ_emp_max` of the employed component are those of θ scaled by `ξ_scale`, and `ξ_u_sup` bounds `ξ_u`, so that the income while unemployed is the lowest income. The declared set $(0, 1)$ of `p_zero` keeps `ξ_scale` finite. `stage.par` lists the derived parameters after the declared ones, each with its definition and, once the parameters are bound, its value, here read on the parameterized level of the stage above:

```python
print(stage.parameterized.par)
```

```text
name       set                                    value                   describes
β          ℝ₊₊                                    0.96                    discount factor of the type
ℒ          (0, 1]                                 1.0                     probability of surviving into the next period, perpetual youth
ϱ          (1, inf)                               2.0                     coefficient of relative risk aversion, greater than one as in Buffer Stock Theory
R          ℝ₊₊                                    1.04                    gross return on assets, earned by survivors, with no annuity market
𝒢          ℝ₊₊                                    1.03                    growth factor of permanent income
μ_ψ        ℝ                                      -0.004999286685676656   location of log ψ before truncation, set so that E[ψ] = 1
s_ψ        ℝ₊₊                                    0.10136041976422071     scale of log ψ before truncation
ψ_min      ℝ₊₊                                    0.7341216370993559      the lower bound of ψ, strictly positive
ψ_max      ℝ₊₊                                    1.3486201688530763      the upper bound of ψ, finite
μ_θ        ℝ                                      -0.004999286685676656   location of log θ before truncation, set so that E[θ] = 1
s_θ        ℝ₊₊                                    0.10136041976422071     scale of log θ before truncation
θ_min      ℝ₊₊                                    0.7341216370993559      the lower bound of θ, strictly positive
θ_max      ℝ₊₊                                    1.3486201688530763      the upper bound of θ, finite
p_zero     (0, 1)                                 0.005                   probability ℘ of the unemployment event, positive
ξ_u        ℝ₊ @ [0, ξ_u_sup)                      0.0                     income ξ_u while unemployed, as a ratio to permanent income, below the lowest employed income
ξ_u_sup    ℝ₊₊ := θ_min/(1 - p_zero*(1 - θ_min))  0.7350988715220077      the bound of ξ_u: below it the unemployment income is the lowest income
ξ_scale    ℝ₊₊ := (1 - p_zero*ξ_u)/(1 - p_zero)   1.0050251256281406      the employed draw's scale in ξ, (1 − ℘ξ_u)/(1 − ℘), so that E[ξ] = 1
μ_ξ        ℝ := μ_θ + log(ξ_scale)                1.3255137867537042e-05  location of log ξ's employed component before truncation
ξ_emp_min  ℝ₊₊ := θ_min*ξ_scale                   0.7378106905521163      the lower bound of ξ's employed component
ξ_emp_max  ℝ₊₊ := θ_max*ξ_scale                   1.3553971546262074      the upper bound of ξ's employed component
```

## Key Features

### Permanent Income Normalization

Dividing by $P_t$ (for monetary variables) and $P_t^{1-\varrho}$ (for the value function) eliminates the permanent income state. The cost is a growth-adjusted arrival transition and a normalization weight $(\mathcal{G}\psi)^{1-\varrho}$ inside the expectation operator.

### Natural Borrowing Constraint

Minimum human wealth is the present value of future income along the least favorable income history. The natural borrowing limit is its negative. The stage declares savings on $X_a=\mathbb R$. At resources $m$ and incoming minimum human wealth $h_{\min}^{>}$, positive consumption and the borrowing limit restrict feasible savings to $-h_{\min}^{>}<a<m$, equivalently $0<c<m+h_{\min}^{>}$. At the baseline calibration transitory income is zero with positive probability, and the stationary minimum human wealth and borrowing limit are both zero, giving $0<c<m$. Where the income while unemployed $\xi_u$ is positive and $\mathcal{G}\psi_{\min} < R$, the stationary minimum human wealth at continuation is $\xi_u \mathcal{G}\psi_{\min}/(R - \mathcal{G}\psi_{\min})$, and the borrowing limit is its negative.

In the stationary problem at the baseline, the continuation value falls to minus infinity as savings approach zero. On a zero-income draw, next period’s consumption can be at most the resources provided by savings. With $\varrho>1$, utility on that event falls without bound as savings vanish. At the other end of the feasible interval, current utility tends to minus infinity as consumption falls to zero. With continuation value finite and concave for positive savings, strict concavity of utility therefore gives one interior maximizer at each $m>0$. The resulting consumption policy is continuous.

A terminal stage requires a separate specification. With zero minimum human wealth and continuation value identically zero, the objective is strictly increasing in consumption on $(0,m)$. Its supremum $u(m)$ is unattained. A terminal rule of consuming all resources requires a feasible set that admits $c=m$.

### Weighted Expectations in the Arrival Builder

The arrival builder `dcsn_to_arvl` writes the value, and the derivative line that the methods files add to its block states its derivative, each as a $(\mathcal{G}\psi)$-weighted expectation. This weight is an artifact of the normalization, not an economic primitive: in the levels problem, the arrival builder would be a plain expectation $V^{<} = \mathbb{E}[V]$.

## Borrowing-bound check

For incoming minimum human wealth $H=h_{\min}^{>}\geq0$, the decision adds the least income of the period, $h_{\min} = \xi_u + H$. At arrival, minimum human wealth is the infimum of $\mathcal{G}\psi(\xi+H)/R$ over the two shocks’ joint support. The stage file declares the two shocks separately, so their joint distribution is the product of their distributions, and its support the product of their supports. The lowest value of the transitory shock is $\xi_u$, and that of the permanent shock is $\psi_{\min} > 0$, so the infimum is $\mathcal{G}\psi_{\min}(\xi_u + H)/R$, the line `minimum_human_wealth` of `dcsn_to_arvl`. At $\xi_u = 0$ and $H = 0$ it is zero.

The model's files write no grid of savings. A grid that starts at the borrowing limit, at zero where incoming minimum human wealth is zero, reads an infinite marginal value at its first node. The inverse of marginal utility `𝑑𝑢𝑖𝑛𝑣` of `methods.egm.bl` is declared on the positive real numbers and has no value at an infinite marginal value; its limit there is consumption zero, and the inverse transition then gives resources zero. This interpolation endpoint lies on the boundary of the open feasible set.
