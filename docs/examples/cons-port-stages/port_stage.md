---
audience: user
type: example
topic: [applications]
---
# port_stage
#no-port-cons
> Source: an earlier form of the stage file `port-with-shocks/library/port_stage.yaml` of the [earlier dolo-plus YAML design](../index.md), with the file's word `mover` written as `builder`; the file is no longer in the repository. The last form of that file, and the recorded YAML of the fixed reference, `applications/cons-port/reference/legacy/syntax/stages/port/port_stage.yaml`, declare the two shocks through a joint normal vector `ζ` whose covariance contains the correlation `ρ_ζ`. The current stage file, `applications/cons-port/declaration/stages/port/port.bl`, begins at the decision perch with capital `k` and draws `(Ψ, θ)` from a joint lognormal law with that correlation.

**Portfolio allocation stage with shocks drawn after the decision.**

This stage states a portfolio choice in which the agent allocates wealth between a risky and a risk-free asset *before* the shocks are realized.

## Stage Overview

| Feature | Description |
|---------|-------------|
| **Arrival state** | `k` (investable assets) |
| **Control** | `ς` (risky share ∈ [0,1]) |
| **Shocks** | `(Ψ, θ)`, drawn after the decision |
| **Continuation state** | `m` (cash on hand) |

<a id="adc-structure"></a>

## Stage Structure

```
[ARRIVAL] ───g_ad───▶ [DECISION] ───g_de───▶ [CONTINUATION]
    k                   k_d, ς       Ψ,θ           m
              identity          portfolio+shocks
```

- **Arrival → Decision**: Identity transition `k_d = k`
- **Decision → Continuation**: Portfolio return with shocks realized

## Economic Problem

The portfolio stage solves:
$$
V(k) = \max_{\varsigma} \mathbb{E}_{\Psi,\theta} \left[ V_{\succ}(m) \right]
$$

where $V_{\succ}$ is the continuation value function and cash on hand after the portfolio choice and the realization of the shocks is:
$$
m = k \cdot (\varsigma \Psi + (1-\varsigma) R) + \theta
$$

- `ς` = risky share (fraction in risky asset)
- `Ψ` = risky return shock (log-normal)
- `θ` = transitory income shock (log-normal)
- `R` = risk-free gross return

## Stage YAML

```yaml
name: port_stage

symbols:
  spaces:
    Xk: "@def R++"
    Xm: "@def R++"
    Π:  "@def [0,1]"
    Rp: "@def R++"
    Θ:  "@def R++"

  prestate:
    k: "@in Xk"

  states:
    k_d: "@in Xk"

  controls:
    ς: "@in Π"

  # Shocks realized after the portfolio decision (post-decision timing)
  exogenous:
    Ψ:
      - "@in Rp"
      - "@dist LogNormal(μ_Ψ, σ_Ψ)"
    θ:
      - "@in Θ"
      - "@dist LogNormal(μ_θ, σ_θ)"

  poststates:
    m: "@in Xm"

  values:
    V[<]: "@in R"
    V: "@in R"
    V[>]: "@in R"

  parameters:
    R: "@in R++"
    μ_Ψ: "@in R"
    σ_Ψ: "@in R+"
    μ_θ: "@in R"
    σ_θ: "@in R+"
    ρ_ζ: "@in [-1,1]"   # correlation parameter

equations:
  # No shocks between arrival and decision
  arvl_to_dcsn_transition: |
    k_d = k

  # Joint post-decision shocks realized in dcsn→cntn
  dcsn_to_cntn_transition: |
    m = k_d*(ς*Ψ + (1-ς)*R) + θ

  # Decision value: max-over-expectation (post-decision shocks)
  cntn_to_dcsn_builder:
    Bellman: |
      V = max_{ς}(E_{Ψ,θ}(V[>]))
      ς = argmax_{ς}(E_{Ψ,θ}(V[>]))

  # No expectation at arrival (deterministic arvl→dcsn)
  dcsn_to_arvl_builder:
    Bellman: |
      V[<] = V
```

## Key Features

### Post-Decision Shock Timing

Unlike the noport stage, which has no decision, this stage has a decision, the portfolio share `ς`, made *before* the shocks are realized. The shocks appear in the `dcsn_to_cntn_transition`, meaning:

1. Agent observes `k` at arrival
2. Agent chooses portfolio allocation `ς`
3. Shocks `(Ψ, θ)` are then realized
4. Cash-on-hand `m` is computed

### Max-over-Expectation Structure

The Bellman equation has the form:
```
V = max_{ς}(E_{Ψ,θ}(V[>]))
```

This is a max-over-expectation (rather than expectation-over-max), which is characteristic of portfolio problems where the decision must be made before uncertainty resolves.

<a id="joint-correlated-shocks"></a>

### Shock Correlation

The YAML above declares the correlation parameter `ρ_ζ` but draws `Ψ` (risky return) and `θ` (income) from two separate lognormal laws, so `ρ_ζ` enters no equation and the two shocks are independent. In the forms named at the head of this page, `ρ_ζ` is the correlation of the logarithms of the two shocks; the calibration of the fixed reference sets it to zero.

## Period Usage

This stage is used in:

- **port_cons_period**: `port → cons` (portfolio choice, then consumption)
- **cons_port_period**: `cons → port` (consumption first, then portfolio)

See [Port-with-Shocks](port_with_shocks.md) for composition details.
