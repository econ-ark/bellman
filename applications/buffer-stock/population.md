---
title: "The buffer-stock models: population, income and timing"
audience: developer
type: model-note
topic: [applications]
---
# The buffer-stock models: population, income and timing

> [!summary]
> This page states in prose what the stage files `natural.bl` and `artificial.bl` of this folder leave out: the population of types, the replacement of those who die, the newborn, the order of events and the stationary population. A stage file states one period of the problem of one type. The last section says what holds for `tractable.bl`.

The two models are those of *Theoretical Foundations of Buffer Stock Saving* (Carroll), with types that differ in their discount factor, a constant probability of survival, and an income while unemployed that may be positive. The notation is the paper's. The companion page gives the [conditions for a solution](conditions.md).

## Notation

| Symbol | In the stage files | Meaning |
|---|---|---|
| ψ, ψ_min, ψ_max | `ψ`, `ψ_min`, `ψ_max` | the permanent shock, E[ψ] = 1, and its lowest and highest values |
| θ, θ_min, θ_max | `θ_min`, `θ_max` | the draw of transitory income while employed, E[θ] = 1, and its lowest and highest values |
| ξ, ξ_min | `ξ` | transitory income, the ratio of income to permanent income, E[ξ] = 1, and its lowest value |
| ℘ | `p_zero` | the probability of the unemployment event |
| ξ_u | `ξ_u` | income while unemployed, as a ratio to permanent income; zero at the paper's baseline |
| β, ℒ, ϱ | `β`, `ℒ`, `ϱ` | the discount factor, the probability of surviving into the next period, and relative risk aversion |
| R, 𝒢 | `R`, `𝒢` | the interest factor, and the growth factor of permanent income |
| m, c, a | `m`, `c`, `a` | market resources, consumption and assets at the end of the period, as ratios to permanent income |
| k | `k` | assets at the beginning of the period, which are the last period's a |
| h_min | `h_min` | minimum human wealth, the present value of the least future income on the path of lowest permanent shocks |
| a_Nat, a_Art | `a_Art` | the natural borrowing limit, −h_min, and the artificial one |
| 𝐩 | none | permanent income in levels |

## Population

A continuum of agents of unit mass divides into types. Type i has the population share ω_i and the discount factor β_i, and every other parameter is common to all types. A calibration file of this folder gives the parameters of one type, whose share is then one.

An agent who is alive at the end of a period survives into the next with probability ℒ, 0 < ℒ ≤ 1, independently of everything else. An agent who dies is replaced at once by a newborn of the same type, so the shares never change. At ℒ = 1, the value in every calibration file of this folder, no one dies and no one is born.

## Income

Permanent income follows 𝐩_t = 𝒢 ψ_t 𝐩_{t−1}. Income is ξ_t 𝐩_t, where

- with probability ℘, the unemployment event, ξ = ξ_u;
- otherwise ξ = θ (1 − ℘ ξ_u)/(1 − ℘).

The scale of the second line makes E[ξ] = 1. It is positive when ℘ < 1 and ℘ ξ_u < 1.

The shocks ψ and θ and the unemployment event are independent of one another, over time and across agents. Each of ψ and θ is a lognormal truncated on both sides, with a density that is positive at its bounds, so neither has a point mass at its lowest value. The lowest value of each is its point of truncation, which is positive.

## Order of events in a period

1. Survival is drawn.
2. A survivor draws ψ_t and ξ_t. Permanent income is 𝐩_t = 𝒢 ψ_t 𝐩_{t−1}, and market resources are m_t = R k_t/(𝒢 ψ_t) + ξ_t with k_t = a_{t−1}.
3. A newborn is born employed. It arrives with 𝐩_t = 1 and k_t = 0, and its first income is drawn from the employed branch of ξ, so that m_t = θ_t (1 − ℘ ξ_u)/(1 − ℘) is positive.
4. The agent consumes c_t and ends the period with a_t = m_t − c_t.

## Preferences and markets

Utility is u(c) = c^(1−ϱ)/(1−ϱ) with ϱ > 1. Death ends utility, and there is no bequest motive. There is no annuity market: a survivor earns R and not R/ℒ. What becomes of the assets of those who die is outside the household's problem.

In the model with the natural constraint no household ends a period below a_Nat = −h_min, since a run of lowest incomes could then force consumption to zero or below. Whether a household may end it exactly there depends on the income while unemployed:

- at ξ_u = 0 it may not, since the unemployment event would leave it with nothing to consume;
- at ξ_u > 0 the paper admits it, since the permanent shock has no point mass at its lowest value, so that next period's resources exceed their limit with probability one. The household never chooses it: the density of ψ is positive at ψ_min and ϱ > 1, so the expected marginal value of assets is infinite at the limit.

The feasible set of `natural.bl` leaves the limit out in both cases, which changes no solution.

Minimum human wealth belongs to a horizon: it is zero in the last period, and (𝒢 ψ_min/R)(ξ_min + next period's) before it. As the horizon recedes,

- where ξ_min = 0, as at the paper's baseline, h_min = 0 at every horizon and at any growth of permanent income;
- where ξ_min > 0 and 𝒢 ψ_min < R, h_min tends to ξ_min 𝒢 ψ_min/(R − 𝒢 ψ_min);
- where ξ_min > 0 and 𝒢 ψ_min ≥ R, h_min is finite at every horizon and grows without bound.

In the model with an artificial constraint the household keeps a ≥ a_Art, where a_Art ≤ 0 lies strictly above a_Nat. Where 𝒢 ψ_min ≥ R there is no finite a_Nat at an infinite horizon, and every a_Art ≤ 0 is admitted. The household ends a period exactly at a_Art for every m below the point at which the constraint begins to bind.

## Parameter domains

- β > 0, with no upper bound of one; the [conditions](conditions.md) bound it. Shares are positive and sum to one.
- ϱ > 1, 0 < ℒ ≤ 1, R > 0 and 𝒢 > 0.
- In `natural.bl`, 0 < ℘ < 1, and 0 ≤ ξ_u < θ_min/(1 − ℘(1 − θ_min)). The bound makes the income while unemployed the lowest income.
- In `artificial.bl`, 0 ≤ ℘ < 1 and ℘ ξ_u < 1; the lowest income is positive; and a_Art ≤ 0, strictly above a_Nat where that limit is finite.

## The problem of one type

The stage file states one period. Joined to itself, the period gives the problem in the form in which the paper writes it:

    v(m) = max over c of  u(c) + β ℒ E[(𝒢 ψ′)^(1−ϱ) v(m′)],
    m′   = R (m − c)/(𝒢 ψ′) + ξ′,

over 0 < c < m + h_min under the natural constraint, and 0 < c ≤ m − a_Art under the artificial one. Its first-order condition is

    u′(c(m)) ≥ β ℒ R E[(𝒢 ψ′)^(−ϱ) u′(c(m′))],

with equality wherever the artificial constraint does not bind.

## The stationary population

For each type the stationary population is the distribution of m that the events above leave unchanged. It is counted under two measures:

- the **population measure** gives each agent the weight one;
- the **income measure** weights each agent by its permanent income and is normalized to a total weight of one. It is the permanent-income-neutral measure of Harmenberg (2021).

A statistic of the whole population weights the types by their shares. Population welfare of a type is E[v(m)] under its stationary population. Whether each measure exists depends on survival:

- at ℒ < 1 the stationary population exists under the population measure for every parameterization with a limiting solution, since the newborn replace those who die, and under the income measure when ℒ 𝒢 < 1;
- at ℒ = 1 each measure has a condition of its own, on the page on the [conditions](conditions.md).

The distribution from which a simulation starts is no part of the model where a stationary population exists, since the stationary population does not depend on it.

## Derived quantities

| Quantity | Formula | Place |
|---|---|---|
| the scale of income while employed | (1 − ℘ ξ_u)/(1 − ℘) | the derived parameter `ξ_scale` |
| the lowest income ξ_min | ξ_u in `natural.bl`; in `artificial.bl` the lower of ξ_u and θ_min (1 − ℘ ξ_u)/(1 − ℘), or the second alone where ℘ = 0 | minimum human wealth |
| the natural limit a_Nat | −h_min | the constraint in `natural.bl`; a bound on a_Art in `artificial.bl` |

## Fixed by the models

No parameter changes these: E[ψ] = 1, E[θ] = 1 and the scale of income while employed; a newborn's permanent income of one, its zero assets and its employment; and the order of events.

## The Tractable model

The stage file `tractable.bl` states the problem of one consumer who is employed, from *A Tractable Model of Buffer Stock Saving* (Carroll). In each period the consumer becomes unemployed for good with probability `p_unemp`. The unemployed consumer's problem has a closed form, which the stage file writes out. Variables are ratios to the wage of a consumer who is employed. The folder states no population for this model, and without one it has no stationary distribution.

## References

- Carroll, C. D. *Theoretical Foundations of Buffer Stock Saving*. <https://llorracc.github.io/BufferStockTheory/>
- Carroll, C. D. *A Tractable Model of Buffer Stock Saving*. <https://llorracc.github.io/TractableBufferStock/>
- Harmenberg, K. (2021). "Aggregating Heterogeneous-Agent Models with Permanent Income Shocks." *Journal of Economic Dynamics and Control* 129.
