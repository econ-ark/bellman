---
title: Probability distributions
tags:
  - docs/reference
  - catalogue
  - distributions
audience: user
type: reference
---

# Probability distributions

> [!summary]
> A [distribution declaration](laws.md) such as `ψ ~ Truncated(LogNormal(μ, σ), l, u)` states the probability distribution of a shock. This page states what each written form of a distribution denotes: the set in which the draws lie, the probability measure on that set, and the conditions under which the measure exists. A form that takes a distribution is a case of one of three constructions: the image of a distribution under a function, a distribution conditional on a set, or a mixture. Each table names the code of the package that defines its rows. In the repository a name is a link to the line of its definition, and the published page shows the name alone.

> [!info]- Relationship with other documents
> **Formal account** — [Appendix D](../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md#sets-of-values) §2: the law expression, its set and the distribution it denotes; [Appendix E.3 Operators](../../bellman-calculus/catalogues/operators.md#primitive-operators) §4: the conditional distribution of a shock and the two operators that read it.
> **Builds on** — [Shock distributions](laws.md): how a declaration is written, the meaning of each argument, the checks of the conditions and the lines that the package refuses.
> **See also** — [Rules and their code](rules.md): the rules of the language beside the functions of the package that check them.

> [!note]- Key terminology
> | Term | Meaning |
> |---|---|
> | **Stage** | A module of a Bellman problem, stated by one file ([wiki](../../wiki/stage.md)). |
> | **Shock** | A random variable of a stage. One line declares its set, as `ψ : ℝ₊₊`, and one line its distribution, as `ψ ~ LogNormal(μ, σ)`. |
> | **Perch** | A node of a stage, with the information known there ([wiki](../../wiki/perch.md)). |
> | **Edge** | The step from one perch of a stage to the next. The [forward builder](../../wiki/builder.md) of the edge draws its shocks. |
> | **Parameterization** | The step that gives the parameters of a stage their values ([The layering steps](../API/stage/09-binding-verbs.md)). |
> | **Refusal** | The package's answer to a file that it does not read. A refusal names the rule that the file breaks, such as `distribution-domain` ([Refusals](refusals.md) §1). |
> | **Obligation** | A condition on a stage that `stage.obligations()` lists with its status: `required`, `assumed` or `established`. |
> | **Card** | The printed record of one declaration, read as `stage.definitions[identity].math` ([The definitions table](../API/stage/08-definitions.md)). |

## 1 Notation

A **distribution** is a probability measure on the Borel subsets of a Borel set Z of real numbers, and Z is the **set** of the distribution. §§3 to 6 use the word in this sense. §2 and §4.2 also name distributions on tuples of numbers, on a finite set of names and on the points of a chain.

- D is a distribution with the set Z. D(B) is the probability of a Borel set B in Z, and X is a draw of D.
- E[X] is the mean ∫ x D(dx). D has a **finite mean** where ∫ |x| D(dx) is finite.
- sd(X) is the standard deviation of X, the square root of the variance ∫ (x − E[X])² D(dx), for a D with a finite mean.
- ζ is a draw of the standard normal distribution.
- The **support** of D is the smallest subset of Z that is closed in Z and has probability one. The support may be smaller than Z.

A **number** is a finite real number. A bound of a truncation may also be −∞ or ∞, written `-inf` and `inf`.

A name of the package that begins with an underscore is internal to its module. Each path of a module is a path under `packages/bellman/bellman/`.

## 2 Objects

A distribution declaration gives the package the objects of the table. The third column names the code that defines each object or computes it.

| Object | Definition | In the package |
|---|---|---|
| right side of a declaration | The text after `~`, in one of four forms: a family applied to numbers, an operation applied to a distribution and to numbers, `exp` applied to a distribution, or a mixture of distributions. Appendix D calls the right side a law expression. | `distributions/families.py`: [`is_law_expression`](../../../packages/bellman/bellman/distributions/families.py#L615), [`check_law_form`](../../../packages/bellman/bellman/distributions/families.py#L669) |
| tree | The right side as nested nodes. A node holds the name of a family, of an operation, of `exp` or of `Mixture`, the text of each argument, and the number or the node of each argument. | `distributions/families.py`: [`law_tree`](../../../packages/bellman/bellman/distributions/families.py#L788) |
| set | The set Z of the distribution. The set follows from the form of the right side alone and depends on no argument. In the package the set is ℝ or (0, ∞), and a right side with a family that has no definition (§4.2) has no set. | `stage/defining_expressions.py`: [`law_expression_set`](../../../packages/bellman/bellman/stage/defining_expressions.py#L2312) |
| measure | The distribution with the set Z that the right side denotes, at values of its names at which its conditions hold. | `stage/defining_expressions.py`: [`law_expression_measure`](../../../packages/bellman/bellman/stage/defining_expressions.py#L2373), for one right side; [`definition_measure`](../../../packages/bellman/bellman/stage/defining_expressions.py#L2184), for a declaration, with the kernel and the product of the next two rows<br>`typing/typed_expressions.py`: [`Measure`](../../../packages/bellman/bellman/typing/typed_expressions.py#L129) |
| probability kernel | A distribution for each value v of the quantities that the arguments name, where the probability of each Borel set is a measurable function of v. Besides parameters, an argument may name a state or a control at the perch where the edge of the shock begins, a supplied constant, or another shock ([Shock distributions](laws.md) §1). | `typing/typed_expressions.py`: [`StochasticKernelSet`](../../../packages/bellman/bellman/typing/typed_expressions.py#L160) |
| product over an index set | For a shock declared on the functions from a finite index set to the reals, as `ε : I_J → ℝ` ([Symbols and conventions](symbols-conventions.md#921-finite-indexed-data) §9.2.1): the product of one distribution over the members of the index set. The components of the shock are then independent draws of that distribution. | `distributions/families.py`: [`product_law`](../../../packages/bellman/bellman/distributions/families.py#L1541), which says whether a right side states such a product<br>`stage/defining_expressions.py`: [`definition_expression`](../../../packages/bellman/bellman/stage/defining_expressions.py#L2058), which forms the product<br>`typing/typed_expressions.py`: [`ProductMeasure`](../../../packages/bellman/bellman/typing/typed_expressions.py#L136) |
| declared set of the shock | The set Y that the line of the shock declares, as `ψ : ℝ₊₊` does. Y need not be the set Z of the distribution. The condition `law-support` requires the distribution to give Y probability one, D(Y ∩ Z) = 1. | `fold/conditions.py`: [`_definition_conditions`](../../../packages/bellman/bellman/fold/conditions.py#L341), which records the condition<br>`stage/binding_verbs.py`: [`calibrated_supports`](../../../packages/bellman/bellman/stage/binding_verbs.py#L602), which decides it at parameterization<br>`distributions/families.py`: [`law_support`](../../../packages/bellman/bellman/distributions/families.py#L1346), the support of a distribution where the package knows it |
| carrier of a declaration | The set in which the package places the declared distribution: the probability measures on Y, written `ProbabilityMeasureSet(Y)`, or the probability kernels from V into Y, written `StochasticKernelSet(V, Y)`, where V is the set of the values v. The carrier is stated on Y, and the measure on Z. | `stage/carriers.py`: [`definition_type`](../../../packages/bellman/bellman/stage/carriers.py#L910), [`_distribution_type`](../../../packages/bellman/bellman/stage/carriers.py#L1057)<br>`typing/typed_expressions.py`: [`ProbabilityMeasureSet`](../../../packages/bellman/bellman/typing/typed_expressions.py#L171) |
| declaration | The record of one declaration: its shocks, its right side, the shocks among its arguments, and the states, the controls and the shocks that its arguments name. | `distributions/edges.py`: [`DistributionDeclaration`](../../../packages/bellman/bellman/distributions/edges.py#L24) |
| joint distribution of an edge | The declarations of the shocks drawn on one edge, each after the declarations whose shocks its arguments name. Each declaration gives the distribution of its shocks at the values that its arguments name. The package records, as the assumption `joint-distribution-factorization`, that the joint distribution of the shocks is the product of these conditional distributions. | `distributions/edges.py`: [`JointDistribution`](../../../packages/bellman/bellman/distributions/edges.py#L45), [`joint_distribution`](../../../packages/bellman/bellman/distributions/edges.py#L343), [`factorization_obligation`](../../../packages/bellman/bellman/distributions/edges.py#L366) |

## 3 Constructions

Three constructions build the measures of §5. D is a distribution with the set Z, and B is a Borel set.

| Construction | Measure | Defined where | In the package |
|---|---|---|---|
| image of D under f on Z′ | B ↦ D({x ∈ Z : f(x) ∈ B}), for B in Z′. The measure is the distribution of f(X). | f is a measurable real function on Z, Z′ is a Borel set of real numbers, and f(X) lies in Z′ with probability one | `typing/primitive_definitions.py`: [`_push_measure`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L1033), [`_image_law`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L771) |
| D conditional on A | B ↦ D(B ∩ A)/D(A), for B in Z. The measure is a distribution with the set Z. | A is a Borel set in Z, and D(A) > 0. The package conditions on an interval only, A = {x ∈ Z : l ≤ x ≤ u}. | `typing/primitive_definitions.py`: [`_truncation`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L739) |
| mixture of D₁, …, Dₙ with the weights w₁, …, wₙ | B ↦ w₁·D₁(B ∩ Z₁) + … + wₙ·Dₙ(B ∩ Zₙ), for B in Z₁ ∪ … ∪ Zₙ, where Zᵢ is the set of Dᵢ. The package's definition takes every component as a distribution on one set. | each weight lies in [0, 1], and the weights sum to one | `typing/primitive_definitions.py`: [`_mixture`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L684) |

Two rows of the [Operations](operations.md) page read a declared distribution. `Expectation` integrates a function against the distribution. `ShockDraw` forms the measure of the pairs of a point and a draw: the point is distributed by a given measure, and the shock is drawn from the distribution at that point. Their definitions are [`_expectation`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L260) and [`_shock_draw`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L431) in `typing/primitive_definitions.py`.

## 4 Families

A **family** is a named distribution whose arguments are numbers, or tuples of numbers in the forms of §4.2. One table of the package holds the count and the names of the arguments of every family, of the four operations and of `Mixture`: [`FAMILY_ARGUMENTS`](../../../packages/bellman/bellman/distributions/families.py#L464) in `distributions/families.py`. `exp` applied to a distribution has no row there. The function [`check_family_conditions`](../../../packages/bellman/bellman/distributions/families.py#L139) of that module checks the conditions on numbers.

### 4.1 Forms with a definition

The package's table of definitions, [`PRIMITIVE_DEFINITIONS`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L1084) in `typing/primitive_definitions.py`, holds an entry for each form of the table below. The last column names the function of that module that builds the entry.

| Written | Set | Measure | Conditions | Definition |
|---|---|---|---|---|
| `Normal(μ, σ)` | ℝ | the distribution of μ + σ·ζ | σ > 0 | [`_normal_by_deviation`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L714) |
| `N(μ, v)`, for one shock | ℝ | the distribution of μ + √v·ζ, which is the point mass at μ where v = 0 | v ≥ 0 | [`_normal`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L567) |
| `LogNormal(μ, σ)` | (0, ∞) | the distribution of exp(μ + σ·ζ), which is the point mass at exp(μ) where σ = 0 | σ ≥ 0 | [`_normal`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L567) |
| `Uniform(a, b)` | ℝ | B ↦ ℓ(B ∩ [a, b])/(b − a), where ℓ is the Lebesgue measure | a < b | [`_uniform`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L587) |
| `TypeIExtremeValue(μ, s)` | ℝ | the distribution of μ + s·G, where G has the distribution function x ↦ exp(−exp(−x)) | s > 0 | [`_extreme_value`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L667) |
| `PointMass(x)` | ℝ | B ↦ 1 where x lies in B, and 0 otherwise | none | [`_point_mass`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L729) |
| `TruncatedNormal(μ, σ, l, u)` | ℝ | the measure of `Truncated(Normal(μ, σ), l, u)` (§5) | σ > 0; l < u | [`_truncated`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L617) |
| `TruncatedLogNormal(μ, σ, l, u)` | (0, ∞) | the measure of `Truncated(LogNormal(μ, σ), l, u)` (§5) | σ > 0; 0 ≤ l < u | [`_truncated`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L617) |

### 4.2 Forms without a definition

The table of definitions defines none of the distributions of the next table. For a declaration in one of these forms the package forms no measure, and the card shows the distribution as written.

| Written | Distribution | Conditions |
|---|---|---|
| `N((μ₁, …, μₙ), ((Σ₁₁, …), …))`, for a tuple of n shocks | the normal distribution on ℝⁿ with the mean vector μ and the covariance matrix Σ | μ and Σ have the dimension n; Σ is symmetric and positive semidefinite |
| `Bernoulli(p)` | for a shock whose declared set has two points: the second point, in the order of the set, with probability p, and the first with probability 1 − p | 0 ≤ p ≤ 1 |
| `Categorical((f₁, …, fₙ))` | for a shock whose declared set has n names: the name in position i with probability fᵢ | each fᵢ lies in [0, 1]; the fᵢ sum to one |
| `DiscreteMarkov(Π, points, z_pre)`, `MarkovChain(Π, points, z_pre)` | the distribution on the points given by the row of the matrix Π at the previous state `z_pre`: a probability kernel in that state. The form with two arguments, `MarkovChain(Π, points)`, names no previous state. | each entry of Π lies in [0, 1], and each row sums to one. The package neither checks nor records this condition. |

## 5 Operations

Six written forms take a distribution and give a distribution. The four **operations** of the language, `Truncated`, `Scaled`, `Standardized` and `MeanOne`, take a distribution D with the set Z and numbers after it. `exp` takes D alone, and `Mixture` takes several distributions with their weights. The table states each form as a construction of §3. The last column names the function of `typing/primitive_definitions.py` that builds the definition.

| Written | Measure | Set | Conditions | Definition |
|---|---|---|---|---|
| `Truncated(D, l, u)` | D conditional on A = {x ∈ Z : l ≤ x ≤ u} | Z | l < u; D(A) > 0 | [`_truncation`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L739) |
| `exp(D)` | the image of D under x ↦ exp(x) | (0, ∞) | none | [`exponential_law`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L892) |
| `Scaled(D, c)` | the image of D under x ↦ c·x | Z where Z contains t·x for each of its points x and each t > 0, and ℝ otherwise | c > 0 | [`_scaling`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L808) |
| `Standardized(D, m, s)` | the image of D under x ↦ m + s·(x − E[X])/sd(X) | ℝ | s > 0; D has a finite mean and a finite, positive variance | [`_standardization`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L837) |
| `MeanOne(D)` | the image of D under x ↦ x/E[X] | (0, ∞) | X > 0 with probability one; D has a finite mean | [`_mean_one`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L865) |
| `Mixture((w₁, D₁), …, (wₙ, Dₙ))` | the mixture of D₁, …, Dₙ with the weights w₁, …, wₙ | Z₁ ∪ … ∪ Zₙ | each wᵢ lies in [0, 1]; the wᵢ sum to one | [`_mixture`](../../../packages/bellman/bellman/typing/primitive_definitions.py#L684) |

Six statements complete the table.

- **Bounds.** A holds each point x of Z with l ≤ x ≤ u, so a bound that is a point of Z belongs to A. A bound may be −∞ or ∞.
- **Set of a truncation.** The set of `Truncated(D, l, u)` is Z at every l and u. The bounds enter the measure and the conditions, and the support of the result lies in the interval from l to u.
- **Set of a change of scale.** ℝ and (0, ∞) each contain t·x for each of their points x and each t > 0. In the package the set of `Scaled(D, c)` is therefore Z.
- **Moments.** `Standardized(D, m, s)` has the mean m and the standard deviation s, and `MeanOne(D)` has the mean one.
- **Component of a mixture.** A number x written as a component of a mixture is the point mass at x, with the set ℝ. The package checks no condition on such a number.
- **Order.** `exp` and `Scaled` applied to a mixture give the mixture of their results on the components, with the same weights. `Truncated`, `Standardized` and `MeanOne` do not in general. A truncation of a mixture is the mixture of the truncated components with the weights wᵢ·Dᵢ(A)/Σⱼ wⱼ·Dⱼ(A), over the components with Dᵢ(A) > 0. The package keeps the order that the author wrote.

## 6 Equal forms

The two written forms of a row state one distribution at the arguments of the second column.

| Written forms | Arguments |
|---|---|
| `TruncatedNormal(μ, σ, l, u)` and `Truncated(Normal(μ, σ), l, u)` | σ > 0; l < u |
| `TruncatedLogNormal(μ, σ, l, u)` and `Truncated(LogNormal(μ, σ), l, u)` | σ > 0; 0 ≤ l < u |
| `LogNormal(μ, σ)` and `exp(Normal(μ, σ))` | σ > 0 |
| `N(μ, v)` and `Normal(μ, √v)` | v > 0 |
| `MeanOne(LogNormal(μ, σ))` and `LogNormal(-(σ^2)/2, σ)` | σ ≥ 0 |
| `Truncated(D, -inf, inf)` and D | every D |

`N(μ, 0)` and `LogNormal(μ, 0)` are point masses, and `Normal(μ, 0)` is refused, so the third and the fourth row take a positive σ and a positive v. The package gives the two forms of each of the first two rows one tree, the tree of the form written with `Truncated`. [Shock distributions](laws.md) §1.3 states what each spelling admits beyond these arguments.

## 7 Scope of the package

The package forms a set and a measure for part of what §§4 and 5 define.

- **Set and measure.** The package forms the set and the measure of a declaration of one real shock whose right side holds forms of §4.1, the four operations and `exp`, and no mixture.
- **Mixture.** The package forms the set of a mixture and no measure. For a declaration that is a mixture, or that applies an operation or `exp` to one, the card shows the distribution as written.
- **Shock on an index set.** For such a shock, a call of `LogNormal`, `Uniform`, `TruncatedNormal`, `TruncatedLogNormal` or `TypeIExtremeValue` with numbers as arguments denotes the product of §2. The package forms no measure for any other right side.
- **Tuple of shocks.** For a declaration of a tuple of shocks the package forms no measure.
- **Conditions on numbers.** The package checks the conditions on numbers of §§4.1 and 5, and refuses a failure under `distribution-domain`. A number that the file writes is checked when the file is read, and a number given by a parameter at parameterization.
- **Conditions left unchecked.** The package does not check that an argument of `N` or of `LogNormal` is finite. It never decides the condition of an argument that names a state, a control or a shock, or that calls a function.
- **Conditions defined by an integral.** The package computes no integral. It records three conditions as obligations, under the name `distribution-parameters-in-domain`, and never decides them: D(A) > 0 of `Truncated`, the finite mean and the finite, positive variance of `Standardized`, and the positive draw and the finite mean of `MeanOne`. The function [`parameter_condition`](../../../packages/bellman/bellman/distributions/families.py#L1553) of `distributions/families.py` states them.

[Shock distributions](laws.md) §3 states each check and each refusal, and §1 of that page shows how to read the tree and the measure of a declaration from a stage.
