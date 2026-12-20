---
title: "The buffer-stock models: conditions for a solution"
audience: developer
type: model-note
topic: [applications]
---
# The buffer-stock models: conditions for a solution

> [!summary]
> This page states the conditions on the parameters under which the models of this folder have a solution at an infinite horizon, a target of market resources and a stationary population, and the exact consequences of the parameters for the solution. The stage files of the natural and the artificial models check none of them. The stage file of the Tractable model checks one: it declares κ, the marginal propensity to consume of the unemployed, in (0, 1), so that a calibration that breaks return impatience is refused. The notation is that of the page on the [population](population.md).

## Notation

For one type, with the discount factor β and the survival probability ℒ:

- the absolute patience factor is Þ = (R β ℒ)^(1/ϱ);
- the return patience factor is Þ_R = Þ/R, and the growth patience factor is Þ_𝒢 = Þ/𝒢;
- the limiting marginal propensity to consume is κ_min = max(0, 1 − Þ_R);
- ξ_min and ψ_min are the lowest values of transitory income and of the permanent shock;
- p_worst is the probability that income, the product ξ ψ, takes its lowest value, ξ_min ψ_min.

Where ξ_u = 0 in the model with the natural constraint, income is zero whatever ψ is, so p_worst = ℘. Where the lowest income is positive, p_worst = 0, since the permanent shock has no point mass at its lowest value.

## Conditions on the parameters

A parameterization outside the domains of the page on the [population](population.md) is no buffer-stock model of this folder. One inside them has a solution at every finite horizon. Whether a limiting solution exists as the horizon recedes depends on the conditions of the next section:

- **the natural constraint with ξ_u = 0:** the finite value of autarky and weak return impatience, by the paper's theorem for its own model;
- **the natural constraint with ξ_u > 0:** the finite value of autarky and finite minimum human wealth, by the theorem "Existence When the Borrowing Limit Can Be Reached" of the paper's appendix "Positive Minimum Income";
- **the artificial constraint, for the restrained consumer** (℘ = 0 and a_Art = 0): the finite value of autarky, by the same theorem. Its second condition asks nothing there, since a consumer who may not borrow has no use for minimum human wealth;
- **the artificial constraint at a_Art = 0 with an unemployment event:** Ma, Stachurski and Toda (2020) give existence under the finite value of autarky and a condition of their own on the discounted return, for a permanent shock with a finite number of values. The stated shock is continuous, so their theorem covers a toolkit's discretized problem and not the stated one. The paper's appendix covers ξ_u > 0, under an assumption that gives the permanent shock a point mass at its lowest value, which the stated shock has not;
- **the artificial constraint at a_Art < 0:** this page cites no theorem for it.

Weak return impatience asks nothing where p_worst = 0.

Where ξ_u > 0 and minimum human wealth is not finite, the limiting solution of the model with the natural constraint is degenerate. Such a parameterization is still one of the model, and it has no limiting solution that a toolkit could compute.

## The conditions

| Condition | Inequality | Consequence |
|---|---|---|
| absolute impatience (AIC) | Þ < 1 | the growth factor of consumption is below one as m → ∞ |
| return impatience (RIC) | Þ_R < 1 | the marginal propensity to consume tends to 1 − Þ_R > 0 as m → ∞ |
| weak return impatience (WRIC) | p_worst^(1/ϱ) Þ_R < 1 | existence at ξ_u = 0; the marginal propensity to consume at the natural limit is 1 − p_worst^(1/ϱ) Þ_R |
| finite human wealth (FHWC) | 𝒢/R < 1 | human wealth is finite |
| finite minimum human wealth | 𝒢 ψ_min/R < 1 | the natural limit is finite where ξ_min > 0 |
| finite value of autarky (FVAC) | β ℒ 𝒢^(1−ϱ) E[ψ^(1−ϱ)] < 1 | the value of consuming income in every period is finite |
| growth impatience (GIC) | Þ_𝒢 < 1 | the pseudo-target of m exists |
| strong growth impatience (GIC-Mod) | Þ_𝒢 E[ψ^(−1)] < 1 | the target of m exists |
| log growth impatience (Szeidl) | log Þ_𝒢 < E[log ψ] | at ℒ = 1, the stationary population exists under the population measure |
| Harmenberg's condition | log Þ_𝒢 < E[ψ log ψ] | at ℒ = 1, the stationary population exists under the income measure |
| mortality-adjusted growth impatience (GIC-Liv) | ℒ Þ_𝒢 < 1 | aggregate growth is balanced when the assets of those who die are destroyed and the newborn enter at the trend of permanent income |

The consequences for the pseudo-target and the target are stated for a consumer who is return impatient. In these models a newborn enters with a permanent income of one and not at its trend, so the last condition is that of a related economy. Each expectation is under the stated distribution of ψ. A toolkit that computes with a finite number of values of ψ has slightly different expectations, and so a slightly different target.

## Consequences for the solution

- **The limiting marginal propensity to consume.** It tends to 1 − Þ_R as m → ∞ under return impatience, and to zero otherwise.
- **The marginal propensity to consume at the natural limit.** It is 1 − ℘^(1/ϱ) Þ_R at ξ_u = 0. Where the lowest income is positive it tends to one as m falls to the limit, and it is below one above the limit.
- **The marginal propensity to consume under a binding artificial constraint.** It is one at every m below the point at which the constraint begins to bind.
- **The natural limit.** It is zero at ξ_u = 0, at any growth of permanent income, and −ξ_min ψ_min 𝒢/(R − 𝒢 ψ_min) where ξ_min > 0 and minimum human wealth is finite.
- **The lowest resources of a newborn.** They are θ_min (1 − ℘ ξ_u)/(1 − ℘).

## The Tractable model

The letters are those of `tractable.bl` and its text: G is the growth factor of the wage and ρ relative risk aversion, where the other two models write 𝒢 and ϱ. Write 𝐺̊ for the growth factor `G_hfix` = G/(1 − `p_unemp`), and Þ for (R β)^(1/ρ), since no one dies.

- **The unemployed consumer** consumes the share κ = 1 − Þ/R of resources, which is positive under return impatience, Þ/R < 1.
- **The employed consumer's consumption function** exists under return impatience and ρ > 1, whatever the growth conditions.
- **The target.** Given return impatience, a target of m exists if and only if Þ/𝐺̊ < 1.
- **A weaker condition,** (Þ/𝐺̊)(1 − `p_unemp`)^(1/ρ) < 1, makes the locus of constant consumption exist and slope upward. Between the two conditions there is no target, and the wealth ratio of a consumer who stays employed grows forever.

A toolkit that solves by shooting backward from the target, as HARK's class for this model does, needs the target to exist.

## References

- Carroll, C. D. *Theoretical Foundations of Buffer Stock Saving*, with its appendix "Positive Minimum Income". <https://llorracc.github.io/BufferStockTheory/>
- Carroll, C. D. *A Tractable Model of Buffer Stock Saving*, with its appendix. <https://llorracc.github.io/TractableBufferStock/>
- Harmenberg, K. (2021). "Aggregating Heterogeneous-Agent Models with Permanent Income Shocks." *Journal of Economic Dynamics and Control* 129.
- Ma, Q., Stachurski, J., and Toda, A. A. (2020). "The Income Fluctuation Problem and the Evolution of Wealth." *Journal of Economic Theory* 187.
- Szeidl, A. (2013). "Stable Invariant Distribution in Buffer-Stock Saving and Stochastic Growth Models." Manuscript, Central European University.
