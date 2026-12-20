---
audience: user
type: example
topic: [applications]
---
# Consumption-Savings with IID Shocks

> [!note] Source
> Application folder: [`applications/consumption-savings-iid/`](https://github.com/econ-ark/bellman/tree/main/applications/consumption-savings-iid), which holds the model's stage file, `declaration/stages/cons_savings_iid/cons_savings_iid.bl`, beside it its methods file, `methods.bl`, an addition to the stage file, in the layout of [Model directory layout](../../Bellman-Sym/reference/model-directory-layout.md). The file of the numerical techniques and the settings file are no part of the model or of the application: they stand with the package's tests, in `packages/bellman/tests/additions/consumption-savings-iid/`. The YAML files shown on this page are the model's earlier dolo-plus form, which is no longer in the repository.

**A single-stage consumption–savings model solved by EGM.**

This example is a complete model in a single stage, which contains both the expectation over income and the maximization over consumption; its methods file selects the endogenous grid method (EGM) for the solution.

## Model Overview

| Feature | Description |
|---------|-------------|
| **Stages** | 1 (self-contained stage with both expectation and maximization) |
| **Shocks** | IID income: zero with probability `p_zero`, otherwise lognormal |
| **Solution** | Endogenous Grid Method (EGM) |
| **State** | Cash on hand `w` at decision; assets `b` at arrival |

## Economic Problem

The stage file states the problem

$$
V_\prec(b) = \mathbb{E}_y \left[ \max_{0 < c \le w} \left\{ u(c) + \beta V_\succ(w - c) \right\} \right], \qquad w = y + bR,
$$

where:
- `b` = assets at arrival (the arrival state)
- `y` = income, drawn independently each period: zero with probability `p_zero`, and otherwise lognormal, with log-mean `μ_y` and log standard deviation `σ_y`
- `w = y + b*R` = cash on hand at decision (the decision state), with `R` the gross return
- `c` = consumption (the control), with $0 < c \le w$
- `a = w - c` = end-of-period assets (the continuation state)
- $u(c) = c^{1-\gamma}/(1-\gamma)$, with $\gamma > 1$, and $V_\succ$ is the value function of the continuation state $a$

The earlier dolo-plus form listed below wrote income as `exp(y)` with `y` normal, had no zero-income draw, and wrote the gross return as `r`.

<a id="adc-stage-structure"></a>

## Stage Structure

```
[ARRIVAL] ───g_ad───▶ [DECISION] ───g_de───▶ [CONTINUATION]
    b          y           w        c            a
              shock       choice
```

- **Arrival → Decision**: Income realized, `w = y + b*R`
- **Decision → Continuation**: Consumption choice, `a = w - c`

## Files

The application folder holds the stage file, its note and its methods file in the stage's folder, and the structural test; the file of numerical techniques and the settings file stand with the package's tests:

| File | Purpose |
|------|---------|
| `declaration/stages/cons_savings_iid/cons_savings_iid.bl` | The stage file: declarations, the values and the maximization |
| `declaration/stages/cons_savings_iid/cons_savings_iid.md` | The stage's note, which explains the stage file and the methods file |
| `declaration/stages/cons_savings_iid/methods.bl` | The methods file, an addition to the stage file: the endogenous grid method on the policy builder and the method's three lines, the inverse Euler line giving candidate consumption at each savings point, the endogenous grid of cash on hand and the identification of consumption at decision with the candidate, and the derivative lines of the two value builders |
| `packages/bellman/tests/additions/consumption-savings-iid/methods.techniques.bl` | The file of numerical techniques, a second addition to the stage file, bound after the methods file: the settings, declared with their sets, the grid of savings, the linear reading of the consumption function, the closed-form inverse of the marginal utility, Gauss–Hermite quadrature at the two expectations over income, and the representations of the arrival value and of its derivative on the grid of the arrival assets |
| `packages/bellman/tests/additions/consumption-savings-iid/settings.yml` | The settings file: the values of the settings the file of numerical techniques declares, the grid of savings, the grid of the arrival assets and the quadrature nodes |
| `tests/test_cons_savings_iid_ast.py` | The structural test, which parses the stage file and compares its terms with terms written by hand |

The earlier dolo-plus form, from which the listings below are taken, kept the model in four YAML files:

| File | Purpose |
|------|---------|
| `stage.yaml` | Stage syntax (symbols, equations) |
| `calibration.yaml` | Parameter values |
| `settings.yaml` | Grid sizes, bounds |
| `methodization.yml` | Solution scheme (EGM recipe) |

## Stage YAML

```yaml
name: consumption_savings_iid_egm_doloplus

symbols:
  spaces:
    Xb: "@def R+"     # prestate assets
    Xw: "@def R+"     # cash-on-hand
    Xa: "@def R+"     # end-of-period assets
    Y:  "@def R"      # income support

  prestate:
    b: "@in Xb"
  exogenous:
    y:
      - "@in Y"
      - "@dist Normal(μ_y, σ_y)"
  states:
    w: "@in Xw"
  poststates:
    a: "@in Xa"
  controls:
    c: "@in R+"

  values:
    V: "@in R"
  values_marginal:
    dV: "@in R+"

  parameters:
    β: "@in (0,1)"
    γ: "@in R+"
    r: "@in R++"
    μ_y: "@in R"
    σ_y: "@in R+"

equations:
  # Half-transition: shock realization
  arvl_to_dcsn_transition: |
    w = exp(y) + b*r

  # Budget constraint
  dcsn_to_cntn_transition: |
    a = w - c

  # Reverse state for EGM
  cntn_to_dcsn_transition: |
    w = a + c

  # Backward builder with EGM sub-equations
  cntn_to_dcsn_opr:
    Bellman: |
      V = max_{c}((c^(1-γ))/(1-γ) + β*V[>])
    InvEuler: |
      c[>] = (β*dV[>])^(-1/γ)
    MarginalBellman: |
      dV = (c)^(-γ)

  # Expectation operator
  dcsn_to_arvl_opr:
    Bellman: |
      V[<] = E_{y}(V)
    MarginalBellman: |
      dV[<] = r * E_{y}(dV)
```

## Key Features

### Single Stage with Both Operators

Unlike the port-with-shocks model (which separates expectation and maximization), this model contains both in one stage:
- `dcsn_to_arvl_opr`: Expectation over income shock
- `cntn_to_dcsn_opr`: Maximization via EGM

### EGM Sub-Equations

The `cntn_to_dcsn_opr` block contains two sub-equations, and the reverse mapping stands beside the block among the equations:
1. `InvEuler`: candidate consumption at each savings point `a`, computed from the marginal continuation value
2. `MarginalBellman`: the envelope condition for the marginal value at decision
3. `cntn_to_dcsn_transition`: the reverse mapping `w = a + c`, which gives the cash on hand at which the candidate is chosen

### Marginal Value Propagation

The `MarginalBellman` in `dcsn_to_arvl_opr`:
```yaml
dV[<] = r * E_{y}(dV)
```
gives the marginal value at arrival as the expected marginal value at decision times the return `r`, the derivative of cash on hand with respect to `b`. The current methods file writes the same line as `D_{b}V[<] = E_{y}(R * D_{w}V)`.
