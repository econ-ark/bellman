---
audience: user
type: example
topic: [applications]
---
# Buffer-stock consumption

> [!note] Source
> Application folder: [`applications/buffer-stock/`](https://github.com/econ-ark/bellman/tree/main/applications/buffer-stock), which holds the model's stage file, `declaration/stages/buffer_stock/buffer_stock.bl`, beside it its methods file, `methods.bl`, an addition to the stage file, and its settings file, `declaration/settings/buffer_stock.yml`, in the layout of [Model directory layout](../../Bellman-Sym/reference/model-directory-layout.md). A related single-stage model, whose income is drawn independently each period and has no permanent component, is the application [`applications/consumption-savings-iid/`](https://github.com/econ-ark/bellman/tree/main/applications/consumption-savings-iid).

This example presents the buffer stock saving model (Carroll, 2024) in its normalized (ratio) form. Normalizing by permanent income reduces the state from two variables $(\mathbf{m}, \mathbf{P})$ to one $(m = \mathbf{m}/\mathbf{P})$, yielding a stationary single-stage problem suitable for EGM.

> [!note] Source
> Based on Carroll (2024), "Theoretical Foundations of Buffer Stock Saving," Problem $\mathscr{P}_N$.

## Model Overview

| Feature | Description |
|---------|-------------|
| **Stages** | 1 (consumption-savings with expectation and maximization) |
| **Shocks** | Permanent ($\psi$) and transitory ($\xi$), IID |
| **Solution** | Endogenous Grid Method (EGM) |
| **State** | Normalized market resources $m$ |
| **Horizon** | Infinite (stationary) |

## Bellman Equation

$$
v(m) = \max_{0 < c < m} \left\{ \frac{c^{1-\rho}}{1-\rho} + \beta \,\mathbb{E}\!\left[(\Gamma \psi')^{1-\rho}\, v\!\left(\frac{R\,(m - c)}{\Gamma \psi'} + \xi'\right)\right] \right\}
$$

The equation uses the zero minimum human wealth of the stationary example. The transition equations are

$$
\begin{aligned}
a &= m - c \\
m' &= \frac{R}{\Gamma \psi'}\, a + \xi'
\end{aligned}
$$

Variables and parameters. Market resources, consumption, end-of-period assets and transitory income are ratios to permanent income $P_t$:

- $m$ = market resources
- $c$ = consumption
- $a$ = end-of-period assets
- $\psi$ = permanent income shock ($\mathbb{E}[\psi] = 1$, $\psi > 0$)
- $\xi$ = transitory income shock ($\mathbb{E}[\xi] = 1$; equals zero with probability $\wp > 0$)
- $R$ = gross interest rate
- $\Gamma$ = deterministic permanent income growth factor
- $\beta$ = discount factor
- $\rho$ = coefficient of relative risk aversion ($\rho > 1$)

The weighting factor $(\Gamma \psi)^{1-\rho}$ arises from normalizing the value function: $v(m) \;=\; \mathbf{V}(\mathbf{m}, \mathbf{P})\,/\,\mathbf{P}^{1-\rho}$.

## First-Order Conditions

**Euler equation:**

$$
c^{-\rho} = R\,\beta\,\mathbb{E}\!\left[(\Gamma \psi')^{-\rho}\, c'(m')^{-\rho}\right]
$$

**Envelope condition:**

$$
v'(m) = c(m)^{-\rho}
$$

## State-Space Diagram

```
(k) ──shocks (ψ, ξ)──▶ (m) ──c──▶ (a)
```

A single stage per period: the arrival state $k$, the assets carried from the previous period, is transformed by two shocks into market resources $m$; consumption $c$ determines the end-of-period assets $a = m - c$.

## Stage File

The stage file states the income laws, utility, feasible consumption and the forward and backward equations. The stage takes nonnegative minimum human wealth `h_min[>]` as a constant continuation input. Its negative is the natural borrowing limit on end-of-period assets. The policy block maximizes the stated decision value.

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

[id=arvl_to_dcsn, (k : Xa, ψ, ξ) : !arvl -> (m : Xm) : !dcsn] {
    m = R*k/(Γ*ψ) + ξ               :: [id=market_resources]
}

[id=dcsn_to_cntn, (m, c : ℝ₊₊ @ !ctrl) : !dcsn -> (a : Xa) : !cntn] {
    a = m - c                       :: [id=savings]
}

[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, h_min[>] : ℝ₊ @ !vlu @ !cnst, c) : !cntn -> (V : ℝ @ !vlu, h_min : ℝ₊ @ !vlu @ !cnst) : !dcsn] {
    V = 𝑢(c) + β*V[>]               :: [id=value]
    h_min = h_min[>]                 :: [id=minimum_human_wealth]
}

[id=dcsn_to_arvl, (V, h_min) : !dcsn -> (V[<] : ℝ @ !vlu, h_min[<] : ℝ₊ @ !vlu @ !cnst) : !arvl] {
    V[<] = E_{ψ,ξ}((Γ*ψ)^(1-ρ) * V)     :: [id=value]
    h_min[<] = if σ_ψ > 0 then 0 else Γ*h_min/R :: [id=borrowing_bound]
}

[id=policy, (V[>] : ℝ @ !vlu, h_min[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {
    c = argmax_{cp : Γ_c(m)}(𝑢(cp) + β*V[>])     :: [id=optimality]
}
```

### Arrival Transition

The arrival block `arvl_to_dcsn` writes $m = R\,k/(\Gamma\psi) + \xi$, which combines two steps from the levels problem:

1. **Bank balances**: $b = R\,k/(\Gamma\psi)$, where the denominator $\Gamma\psi$ is the realized permanent income growth factor.
2. **Market resources**: $m = b + \xi$, adding transitory income.

### Builders

- `cntn_to_dcsn`, the decision value builder: $V = u(c) + \beta V^{>}$, at the consumption the policy chooses. The decision value of minimum human wealth equals its incoming value.
- `policy`, the policy builder: the maximization of $u(c') + \beta V^{>}$ over consumption $0<c'<m+h_{\min}^{>}$, given minimum human wealth at continuation.
- `dcsn_to_arvl`, the arrival value builder: $V^{<} = \mathbb{E}_{\psi,\xi}[(\Gamma\psi)^{1-\rho}\, V]$, the decision value read at $m = R\,k/(\Gamma\psi) + \xi$.

The stage file authors marginal utility and its inverse in closed form. It states no value derivative and no numerical method: the methods file beside it states the derivatives and selects the methods, as the next section shows.

## Methods and Settings

The methods file adds numerical choices and equations to the stage file ([Methodization](../../Bellman-Sym/04-methodization.md)). It chooses the endogenous grid method, `!egm`, on `policy`. Its savings grid is `!Cartesian(a=(extra_grid - h_min[>], a_max, n_a))`.

Three policy lines state the inverted Euler equation, the inverse transition and the chosen consumption. In the methodized stage, the stage that methodization gives, these three lines are the lines of the policy block, and the maximization of the stage file stays in the block as a documentation line marked `!doc` ([Methodization](../../Bellman-Sym/04-methodization.md) §5). The candidate `c[>]` and the implied resources `m[>]` are auxiliary variables at the continuation perch, read as `stage.cntn["c"]` and `stage.cntn["m"]`; the candidate is not the control `c`. Linear interpolation at `policy.evaluate` uses the computed pairs. At the default savings grid, the first implied resource level is positive. The methods file leaves consumption below that level unspecified. Extending the first consumption value as a constant would exceed resources for sufficiently small positive resources.

Each value builder gains an authored derivative equation. At the decision, marginal value equals marginal utility. At arrival, the expectation has weight $R(\Gamma\psi)^{-\rho}$, from the forward transition and value normalization.

Gauss–Hermite quadrature evaluates the income expectation with one node count per shock. Linear interpolation represents the arrival value and derivative on `!Cartesian(k=(k_min, k_max, n_k))`. The eight settings declare their counts, bounds and the nonnegative offset `extra_grid`; the settings file supplies their values.

```bl
@methods: buffer_stock
# The methods of the buffer-stock stage, an addition to buffer_stock.bl, the
# stage file beside this one. The endogenous grid method stands on the policy
# builder with its exogenous grid of savings a; its three lines, the inverted
# Euler equation, the inverted law of motion and the identification of the
# chosen consumption with the candidate, stand in place of the maximization
# when the stage is solved, and the maximization remains the stage's
# statement of the choice. The consumption function is read by linear
# interpolation at the policy builder's Evaluation, between the pairs the
# method computes, and that Evaluation takes no grid of its own, since the
# pairs give its nodes. Each value builder gains its derivative line: the
# envelope condition of the decision value, and the derivative of the
# arrival value, whose weight R*(Γ*ψ)^(-ρ) inside the
# expectation comes from the law m = R*k/(Γ*ψ) + ξ and the normalization
# (Γ*ψ)^(1-ρ) of the value. At the arrival builder the expectation over the
# two income shocks is taken by Gauss-Hermite quadrature with one node count
# per shock, the point mass of the transitory shock at zero exact, and the
# arrival value and its derivative are represented together, by linear
# interpolation on the grid of assets k, named once at that builder's
# Evaluation. The settings the entries read are declared first, with their
# sets: a count in ℕ, a bound a point of Xa, the set the stage declares for
# the savings and the assets, and extra_grid in ℝ₊, the distance from the
# borrowing limit, minus incoming minimum human wealth, to the first savings
# point. The grid starts at extra_grid - h_min[>]. Their values are recorded in
# declaration/settings/buffer_stock.yml and are those of the HARK solution of
# this model in the QuantEcon community library
# (projects/HARK/buffer-stock/tutorial.ipynb, HARK 0.17.1): seven nodes per
# shock and 960 points from 0.001 to 20 for the assets and, where the bound
# incoming minimum human wealth is 0, for the savings.
# HARK's seven values per shock are equiprobable conditional means and its
# grid is exponentially nested; here the rule is Gauss-Hermite and each grid
# is stated by its bounds and its count.

n_a : ℕ              :: ["number of points of the savings grid"]
extra_grid : ℝ₊     :: ["distance from the borrowing bound to the first savings point"]
a_max : Xa           :: ["upper bound of the savings grid"]
n_k : ℕ              :: ["number of points of the asset grid"]
k_min : Xa           :: ["lower bound of the asset grid"]
k_max : Xa           :: ["upper bound of the asset grid"]
n_ψ_nodes : ℕ        :: ["quadrature nodes of the permanent shock"]
n_ξ_nodes : ℕ        :: ["quadrature nodes of the transitory shock"]

[id=policy, policy.method : !egm | policy.grid : !Cartesian(a=(extra_grid - h_min[>], a_max, n_a))
    | policy.evaluate.method : !Linear] {
    c[>] = (β*D_{a}V[>])^(-1/ρ)       :: [id=InvEuler]
    m[>] = a + c[>]                 :: [id=g_cntn_to_dcsn]
    c[~] = c[>]                     :: [id=cons_choice]
}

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

The settings file, `declaration/settings/buffer_stock.yml`, gives the numbers of quadrature nodes of the two shocks, the exogenous grid of savings and the grid of assets:

```yaml
# The buffer-stock stage's numerical settings: the quadrature nodes of the two
# income shocks at the arrival builder's expectation, the exogenous grid of
# savings a of the endogenous grid method, and the grid of assets k on which
# the arrival value and its derivative are represented. The values are those
# of the HARK solution of this model in the QuantEcon community library
# (projects/HARK/buffer-stock/tutorial.ipynb): seven points per shock, and 960
# asset points from 0.001 to 20, one grid in that solution for savings and for
# assets.
settings:
  n_ψ_nodes: 7
  n_ξ_nodes: 7
  n_a: 960
  extra_grid: 0.001
  a_max: 20.0
  n_k: 960
  k_min: 0.001
  k_max: 20.0
```

The example makes the stage by `MakeStage` and takes its three [layering steps](../../Bellman-Sym/API/stage/09-binding-verbs.md), parameterization, methodization and settingization. Each step keeps a new [level](../../Bellman-Sym/API/stage/09-binding-verbs.md) of the stage and changes no level, and every read on `stage` goes to the settingized level, the level made last. The call to `check_inputs` checks the supplied continuation value and minimum human wealth before the policy grid is constructed; each input is keyed by the reading of its representing function at the continuation perch, `stage.cntn["V"].func` or `stage.cntn["h_min"].func` ([Variables and functions](../../Bellman-Sym/API/stage/01a-variables-and-functions.md) §2).

```python
from pathlib import Path
from bellman.stage import MakeStage, load_stage

application = Path("applications/buffer-stock")
path = application / "declaration/stages/buffer_stock/buffer_stock.bl"
stage = MakeStage(load_stage(path))
stage.bind({
    "R": 1.03, "β": 0.96, "Γ": 1.03, "ρ": 2.0,
    "σ_ψ": 0.1, "σ_ξ": 0.1, "p_zero": 0.005,
})
stage.bind(path.with_name("methods.bl"))
stage.bind(application / "declaration/settings/buffer_stock.yml")
inputs = {
    stage.cntn["V"].func: lambda a: -1 / (1 + a),
    stage.cntn["h_min"].func: 0.0,
}
conditions = stage.check_inputs(inputs)
policy = stage.builder["policy"].kernels(inputs=inputs)
print(stage.settings)
```

```text
name        set  value  read at                by              grid
n_a         ℕ    960    policy                 !egm            !Cartesian
extra_grid  ℝ₊   0.001  policy                 !egm            !Cartesian
a_max       Xa   20.0   policy                 !egm            !Cartesian
n_k         ℕ    960    dcsn_to_arvl.evaluate  !Linear         !Cartesian
k_min       Xa   0.001  dcsn_to_arvl.evaluate  !Linear         !Cartesian
k_max       Xa   20.0   dcsn_to_arvl.evaluate  !Linear         !Cartesian
n_ψ_nodes   ℕ    7      dcsn_to_arvl.E_ψ_ξ     !gauss_hermite
n_ξ_nodes   ℕ    7      dcsn_to_arvl.E_ψ_ξ     !gauss_hermite
```

The table lists each setting with its declared set, its value and the place that reads it. The returned conditions retain any property of the supplied value function that the package cannot decide. The callable above is an illustrative continuation value, not a solved stationary value.

## Period and trellis

The application’s `declaration/trellis.yml` specifies one period. Repeating this period in the stationary interpretation identifies end-of-period savings $a$ with the next period’s arrival capital $k$. A stationary solution requires a fixed point for the value function and minimum human wealth. A finite recursion starts with terminal data. [Trellises](../../Bellman-Sym/07-trellis.md)

## Endogenous grid method

The Endogenous Grid Method solves this model by inverting the Euler equation:

1. **Start** with the continuation marginal value $dV^{>}(a)$ on an exogenous grid of end-of-period assets $\{a_1, \dots, a_n\}$.
2. **InvEuler**: $c_i = (\beta \cdot dV^{>}(a_i))^{-1/\rho}$.
3. **Endogenous grid** (`g_cntn_to_dcsn`): $m_i = a_i + c_i$.
4. **Envelope** (the derivative line of `cntn_to_dcsn`): $dV(m) = c(m)^{-\rho}$, where the policy $c(m)$ is read by linear interpolation between the pairs $(m_i, c_i)$.
5. **Expectation** (the derivative line of `dcsn_to_arvl`): $dV^{<}(k) = R\,\mathbb{E}_{\psi,\xi}[(\Gamma\psi)^{-\rho}\, dV(Rk/(\Gamma\psi) + \xi)]$.
6. **Iterate**: savings $a$ are the next period's arrival capital $k$, so the arrival marginal value of step 5 is the continuation marginal value with which the next iteration starts, $dV^{>}(a) = dV^{<}(a)$. Repeat until convergence.

The pairs $(m_i, c_i)$ determine the policy at the $m_i$ where implied resources increase strictly with savings, as they do for a concave continuation value with positive marginal value ([Appendix C §4.6](../../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md#46-the-endogenous-grid-policy-with-and-without-its-final-line)). The stage lists these conditions as the obligation `egm-eligibility` and checks none of them.

Because the transitory shock is zero with positive probability, step 5 evaluates $dV$ at resources $Rk/(\Gamma\psi)$. At the first savings node of the stationary example these lie below the first implied resource level $m_1 = a_1 + c_1$ whenever $\psi \ge R/\Gamma$. The methods file states no policy below $m_1$ (Methods and Settings), so the iteration needs an extension there. With `extra_grid = 0` and zero minimum human wealth the first pair is the limit $(0, 0)$ ([Borrowing-bound check](#borrowing-bound-check)).

The normalization weight $(\Gamma\psi)^{-\rho}$ in the marginal-value expectation (step 5) is the key difference from a model without permanent income growth.

## Calibration (Baseline)

The worked calculation on this page uses `R` = 1.03, `β` = 0.96, `Γ` = 1.03, `ρ` = 2, `σ_ψ` = 0.1, `σ_ξ` = 0.1 and `p_zero` = 0.005. The numerical settings come from the settings file above. The calibration in `declaration/calibration/buffer_stock.yml` for comparison with HARK uses `Γ = 1.01` and `p_zero = 0.05`.

The log-mean of the positive transitory draw, `μ_ξ := -log(1 - p_zero) - σ_ξ^2/2`, is a derived parameter: a constant that the stage file defines from its parameters with `:=`, which takes the value of that definition at each calibration. The calibration supplies no value for it, and a calibration that does is refused under [`derived-parameter`](../../Bellman-Sym/reference/refusals.md#derived-parameter). The definition makes the mean of the transitory draw one at every calibration, since the positive draw, `LogNormal(μ_ξ, σ_ξ)`, has mean $\exp(\mu_\xi + \sigma_\xi^2/2)$:

$$
\mathbb{E}[\xi] = \wp \cdot 0 + (1 - \wp)\, \exp\!\left(\mu_\xi + \tfrac{\sigma_\xi^2}{2}\right) = (1 - \wp)\, \exp\!\left(-\log(1 - \wp)\right) = 1 .
$$

At $\sigma_\xi = 0$ the positive draw is the point mass at $\exp(\mu_\xi) = 1/(1 - \wp)$, and the declared set $(0, 1)$ of `p_zero` keeps that point finite. `stage.par` lists the derived parameter after the declared ones, with its definition and, once the parameters are bound, its value, here read on the parameterized level of the stage above:

```python
print(stage.parameterized.par)
```

```text
name    set                         value                   describes
β       (0, 1)                      0.96                    discount factor
ρ       (1, inf)                    2.0                     coefficient of relative risk aversion, greater than one
R       ℝ₊₊                         1.03                    gross interest rate
Γ       ℝ₊₊                         1.03                    deterministic permanent income growth factor
σ_ψ     ℝ₊                          0.1                     standard deviation of the log permanent shock
σ_ξ     ℝ₊                          0.1                     standard deviation of the log transitory shock, conditional on a positive draw
p_zero  (0, 1)                      0.005                   probability ℘ of a zero transitory draw
μ_ξ     -log(1 - p_zero) - σ_ξ^2/2  1.2541823544285312e-05  log-mean of the positive transitory draw, at which E[ξ] = 1
```

## Key Features

### Permanent Income Normalization

Dividing by $P_t$ (for monetary variables) and $P_t^{1-\rho}$ (for the value function) eliminates the permanent income state. The cost is a growth-adjusted arrival transition and a normalization weight $(\Gamma\psi)^{1-\rho}$ inside the expectation operator.

### Natural Borrowing Constraint

Minimum human wealth is the present value of future income along the least favorable income history. The natural borrowing limit is its negative. The stage declares savings on $X_a=\mathbb R$. At resources $m$ and incoming minimum human wealth $h_{\min}^{>}$, positive consumption and the borrowing limit restrict feasible savings to $-h_{\min}^{>}<a<m$, equivalently $0<c<m+h_{\min}^{>}$. For the stated calibration the permanent shock can approach zero, and transitory income is zero with positive probability. The stationary minimum human wealth and borrowing limit are both zero, giving $0<c<m$.

In the stationary problem, the continuation value falls to minus infinity as savings approach zero. On a zero-income draw, next period’s consumption can be at most the resources provided by savings. With $\rho>1$, utility on that event falls without bound as savings vanish. At the other end of the feasible interval, current utility tends to minus infinity as consumption falls to zero. With continuation value finite and concave for positive savings, strict concavity of utility therefore gives one interior maximizer at each $m>0$. The resulting consumption policy is continuous.

A terminal stage requires a separate specification. With zero minimum human wealth and continuation value identically zero, the objective is strictly increasing in consumption on $(0,m)$. Its supremum $u(m)$ is unattained. A terminal rule of consuming all resources requires a feasible set that admits $c=m$.

### Weighted Expectations in the Arrival Builder

The arrival builder `dcsn_to_arvl` writes the value, and its derivative line in the methods file states its derivative, each as a $(\Gamma\psi)$-weighted expectation. This weight is an artifact of the normalization, not an economic primitive: in the levels problem, the arrival builder would be a plain expectation $V^{<} = \mathbb{E}[V]$.

## Borrowing-bound check

For incoming minimum human wealth $H=h_{\min}^{>}\geq0$, the decision passes $H$ through. At arrival, minimum human wealth is the infimum of $\Gamma\psi(\xi+H)/R$ over the two shocks’ joint support. The stage file declares the two shocks separately, so their joint law is the product of their laws, and its support the product of their supports. The transitory shock can be zero. If $\sigma_\psi>0$, the positive permanent shock can approach zero, giving an infimum of zero. If $\sigma_\psi=0$, the permanent shock equals one and the infimum is $\Gamma H/R$.

At `h_min[>] = 0`, the default `extra_grid = 0.001` gives 960 savings nodes from 0.001 to 20. With incoming minimum human wealth of 2, the natural borrowing limit is −2 and the first node is −1.999. Setting both incoming minimum human wealth and `extra_grid` to zero places the first node at zero. The power written in the Euler line maps an infinite marginal value to consumption zero. The named inverse marginal utility `𝑑𝑢𝑖𝑛𝑣` is declared on the positive real numbers and has no value at an infinite marginal value. The inverse transition gives resources zero. This interpolation endpoint lies on the boundary of the open feasible set.

The executed notebook `applications/buffer-stock/notebooks/borrowing-bound.ipynb` shows the four construction steps, the retained input conditions, both bound cases, and the endpoint calculation. It leaves space for the reader's observations.
