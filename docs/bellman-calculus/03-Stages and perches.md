---
title: Stages and perches
short_title: Stages and perches
status: drafted
tags:
  - bellman-calculus
  - foundations
  - mdp
  - stage
  - perch
authors:
  - Akshay Shanker
  - Christopher Carroll
audience: user
type: theory
topic: [calculus]
---

# Stages and perches

> [!summary]
> A stage specifies a decision episode with arrival, decision, and continuation information. We define its transitions, feasible actions, and value evaluation, then distinguish the backward recursion from the forward propagation of distributions. State sufficiency and the required conditional shock laws are assumptions of the representation.

> [!info]- Relationship with other documents
> **Builds on** — [Illustrative example](./02-Illustrative%20example.md) gives the consumption–savings factorization.
> **Used by** — [Variables, functions and types](./04-fields,%20functions%20and%20types.md) develops the variables and functions at each perch; Bellman-SYM's [Appendix C](../Bellman-Sym/appendices/14-appendix-c-syntax-to-semantics.md) states the representation and binding conditions for written equations; [Stages](../Bellman-Sym/01-stage.md) and [Stage equations](../Bellman-Sym/03-field-equations.md) give the `.bl` syntax of the stage defined here.

The [illustrative example](./02-Illustrative%20example.md) separates the optimizing decision builder $\mathbb T_\succ$ from the fixed-policy builder $\mathbb T_{\succ,\pi}$. With arrival builder $\mathbb T_\prec$, their stage compositions are $\mathbb T=\mathbb T_\prec\circ\mathbb T_\succ$ and $\mathbb T_\pi=\mathbb T_\prec\circ\mathbb T_{\succ,\pi}$. A **builder** is the operator of one edge of the stage, or one of the two operators that are the image of no edge, the policy builder and the optimizing decision builder ([Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §6): a backward builder maps a tuple of representing functions at one perch to the tuple at an earlier perch, and a forward builder maps a measure at one perch to a measure at the next. [Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §6 derives the builders $\mathbb T_\prec$ and $\mathbb T_{\succ,\pi}$, and the forward builders of §1.2 below, as the images of the transitions of a stage under its models, where a transition is a law of motion with its shock law.

Section 1 defines the stage's mathematical data and the inputs and outputs of its operators; §2 defines the operators, and §3 states their information requirements. Authored stage declarations and equations use the `.bl` stage syntax of [Bellman-SYM](../wiki/sym.md). The mathematical tuple below describes their interpretation at one calibration and supplied continuation tuple at which the stage is well posed ([Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §§4 and 6), not a second source file or a retained parsing object.

## 1. The general stage

### 1.1 Basic setup of the symbolic stage

The setup below fixes the mathematical data used in this representation. A **stage** is a tuple

$$
\bigl(\;
\mathsf{X}_\prec,\ \mathsf{X}_\sim,\ \mathsf{X}_\succ;\quad
\mathsf{A},\ \Gamma;\quad
(\mathsf{Z}_\zeta, \mu_\zeta),\ (\mathsf{Z}_\eta, \mu_\eta);\quad
g_{\prec},\ g_{\succ};\quad
G_{\prec},\ G_{\succ}
\;\bigr),
$$

of eleven primitive objects, counting each shock pair as one entry. The tuple is taken at fixed values of any supplied constants read by a law or a forward equation:

- three **state spaces** $\mathsf{X}_\prec, \mathsf{X}_\sim, \mathsf{X}_\succ$, one at each of the three named nodes of the stage, called **perches** (arrival, decision, continuation);
- an **action space** $\mathsf{A}$ with a **feasibility correspondence** $\Gamma : \mathsf{X}_\sim \rightrightarrows \mathsf{A}$ that states the feasible actions at each decision state; it may read a supplied variable sent backward;
- two **shock pairs** $(\mathsf{Z}_\zeta, \mu_\zeta)$, $(\mathsf{Z}_\eta, \mu_\eta)$, each a measurable shock space with a declared probability law, **pre-decision** ($\zeta$) and **post-decision** ($\eta$), describing within-stage randomness;
- two **forward transition maps** $g_\prec : \mathsf{X}_\prec \times \mathsf{Z}_\zeta \to \mathsf{X}_\sim$ and $g_\succ : \operatorname{Gr}(\Gamma) \times \mathsf{Z}_\eta \rightharpoonup \mathsf{X}_\succ$, the first determining the decision state and the second the continuation state. The second is a partial map, defined at each feasible pair and shock where its equations are defined and satisfy the continuation declared sets ([Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §5, Step 6). Each jointly measurable transition map, together with its shock law, induces a **probability kernel**, indexed by an arrival state on the first edge and, on the second, by a feasible state–action pair at which the map is defined for almost every shock; at another feasible pair the induced measure has mass below one;
- two **pointwise aggregators** $G_\prec, G_\succ$. Writing $\mathsf{L}$ for the **value line** in which rewards and values take their values — the extended reals $\bar{\mathbb{R}}$ by default, declarable as the reals $\mathbb{R}$, since the value line is the declared set of the value variable ([Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §5, Step 6) — and $\operatorname{Gr}(\Gamma) := \{(x, a) \in \mathsf{X}_\sim \times \mathsf{A} : a \in \Gamma(x)\}$ for the graph of the feasibility correspondence, each is a point-level (jointly measurable) map acting on a value *variable*, not a value function,

    $$
    G_\succ : \mathsf{L} \times \operatorname{Gr}(\Gamma) \times \mathsf{Z}_\eta \to \mathsf{L},
    \qquad
    G_\prec : \mathsf{L} \times \mathsf{X}_\prec \times \mathsf{Z}_\zeta \to \mathsf{L}.
    $$

    $G_\succ(w, x, a, \eta)$ aggregates a continuation-value scalar $w$ with the decision pair $(x, a)$ and the realized post-decision shock $\eta$ — in the expected-utility case it contains a specified reward and discount (note below) — and $G_\prec(w, x_\prec, \zeta)$ does the same on the arrival edge, the identity in $w$ when that edge has no reward. The backward *operators* these aggregators generate — read on value variables and on value functions — are assembled in $\S 2$.

We use standard Borel state, action, and shock spaces: measurable spaces equivalent to Borel subsets of complete separable metric spaces, including real domains and finite products. The displayed fixed laws describe shocks independent of information at their source perch. This is a specialization used below, not a requirement of the Bellman calculus. More generally, replace them by specified probability kernels $\mu_\zeta(\mathrm dz\mid x_\prec)$ and $\mu_\eta(\mathrm dz\mid x,a)$ on every required source state and feasible state–action pair, retaining their conditioning arguments in every integral. A marginal law alone does not assert independence.

For the domain calculations of [Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §6, an excluded action has choice value $-\infty$. Feasibility remains a separate relation: a feasible action can also have that value. The soundness result there states its additional restriction on this case.

> [!note]- The aggregator and preferences
> In expected utility, $G_\succ(w,x,a,\eta)=r(x,a,\eta)+\beta w$, where $r$ is the one-stage reward and $0<\beta<1$ is the discount factor. State- or action-dependent discounting can instead be declared explicitly. These maps are affine in $w$: they add a reward to a linear continuation term. Integrating them yields an affine policy-evaluation operator, not the undiscounted Markov expectation operator.
>
> Nonlinear preferences are written with each map placed where it belongs relative to the shock integral. A statement may apply one pointwise map inside the integral and another outside it, and an Epstein–Zin certainty equivalent, whose normalization sits outside the integral, is the case with both maps nonlinear; §2.3a gives the general form. The aggregator entry of the tuple for an edge is read as that pair of maps, the outer map being the identity in the form of §2.2. #todo resolved 12 September 2026: the extension is §2.3a.

<a id="111-what-the-perches-do"></a>

#### 1.1.1 Perch information

The nodes occur in the order of a decision episode. Each perch $p$ has a state space $\mathsf X_p$ and, in a probabilistic realization, an associated information set $\mathcal F_p$. A value function attached to $p$ is evaluated on its declared state domain in $\mathsf X_p$.

- **Arrival** ($\prec$). The incoming state is given before the current stage’s shocks and actions.
- **Decision** ($\sim$). After any pre-decision shock has been observed, the [arrival-to-decision transition](../wiki/forward_builder.md) gives the decision state. The choice must be measurable with respect to decision information. A state policy chooses $\pi(X_\sim)$ there.
- **Continuation** ($\succ$). After the action and any post-decision shock, the [decision-to-continuation transition](../wiki/forward_builder.md) gives the continuation state. Its declared coordinates supply the state interface to the next stage.

> Operationally, the sequence of events in the stage runs as follows. Given an initial arrival state $x_{\prec}$, the agent draws an *observable* shock $z_{\zeta} \in \mathsf{Z}_{\zeta}$, and the state transitions to the decision state $x_{\sim} = g_{\prec}(x_{\prec}, z_{\zeta})$. Given a value function $v_\succ$, the agent then selects a feasible action $a \in \Gamma(x_{\sim})$ by applying some criterion to the choice value at the decision perch, which integrates the aggregator $G_\succ$ over the post-decision shock ($\S 2.2$). Once the action is taken and the unobserved shock is realized, the state transitions to $x_{\succ} = g_{\succ}(x_{\sim}, a, z_{\eta})$.

The shocks present determine the stage's timing, and there are four possible cases:
#ambiguity #perch

| Case               | pre-decision $\zeta$ | post-decision $\eta$ | reading                                                                             |
| ------------------ | -------------------- | -------------------- | ----------------------------------------------------------------------------------- |
| pre-decision only  | present              | —                    | observe the shock, then a deterministic choice-to-exit move (the buffer-stock case) |
| post-decision only | —                    | present              | choose first, then the shock resolves                                               |
| both               | present              | present              | the general stage                                                                   |
| deterministic      | —                    | —                    | pure optimization, no risk                                                          |


> [!example] The buffer-stock stage, as a tuple
> The following state spaces, action space, shock laws, transitions, and aggregators specify the buffer-stock stage.
> - **States.** $\mathsf{X}_\prec = \mathbb{R}_{+}$ (arrival assets $k$), $\mathsf{X}_\sim = \mathbb{R}_{++}$ (market resources $m$), $\mathsf{X}_\succ = \mathbb{R}_{+}$ (end-of-period assets $a$).
> - **Action and feasibility.** $\mathsf{A} = \mathbb{R}_{++}$ (consumption $c$), with $\Gamma(m) = \{\, c \in \mathsf{A} : c \le m \,\} = (0, m]$.
> - **Shock pairs.** The pre-decision pair has $\mathsf{Z}_\zeta \subseteq \mathbb{R}_{++}$ and $\mu_\zeta$ the law of the labor-income draw $y$; the post-decision space $\mathsf{Z}_\eta$ is a one-point space (no post-decision shock).
> - **Transitions.** $g_\prec(k, y) = R\,k + y$; $g_\succ(m, c) = m - c$, deterministic because its shock slot is trivial, so its derived kernel is a point mass.
> - **Aggregators.** $G_\succ(w, m, c) = u(c) + \beta\, w$ — the expected-utility (affine) aggregator of the note above, with nothing integrated since the post-decision edge is deterministic — and $G_\prec(w, k, y) = w$, the identity aggregator, whose operator integrates the income draw over $\mu_\zeta$.
>
> The sequence of events: arrive holding $k$; observe $y$; have decision state $m = g_\prec(k, y) = R\,k + y$; choose $c \in \Gamma(m)$; exit with the continuation state $a = g_\succ(m, c) = m - c$, which the next stage receives as its arrival state. This is the pre-decision-only case of the table above.

> [!note] Relationship to standard MDP
> A standard Markov decision process describes the next-state distribution with a single kernel $\mathrm{P}(\cdot \mid x, a)$, resolved after the choice, with value
>
> $$
> v(x) = \sup_{a \in \Gamma(x)}\bigl\{r(x, a) + \beta\, \mathbb{E}[v(x') \mid x, a]\bigr\}
> $$
>
> A stage makes the timing within an episode explicit. Its decision state includes information observed before choice, and its continuation state follows the action and any post-decision shock. The buffer-stock example has no post-decision shock within the chosen stage, but the next arrival expectation appears in the continuation function. Under a fixed policy the two transition maps compose into one state-transition kernel. The optimizing recursion additionally retains the order in which information is observed and choices are made.
>
> The fully observed Markov decision process interpretation requires the chosen state to determine the relevant payoffs and conditional transition laws. Declaring a decision state does not prove that sufficiency. An observed variable that changes a future shock law must be retained or represented by another sufficient statistic. A partially observed model may instead use a belief state, a conditional distribution over the hidden state, if that state is sufficient. Neither case implies that the current state reconstructs every historical observation (§3).
>
> The three **perch indices** name nodes in stage order. The pre-decision shock is observed before the decision node, where the policy is evaluated. When the post-decision shock is trivial, the state at continuation is the **post-decision state** of approximate dynamic programming (Powell 2011). #check-details

### 1.2 Wiring the stage

The Bellman calculus stage records compositions through the inputs and outputs of its operators. [Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §6 collects them in the operator signature of the stage, whose sorts name the spaces of value functions and of measures defined below and the set of policies, and whose symbols are the builders. The backward operator takes the tuple of representing functions of the continuation variables and returns the tuple of representing functions at arrival. In the scalar specialization below, the tuple has one value variable, so its representing functions satisfy

$$
\mathbb{T}_{\pi}\;\colon\; v_\succ \longmapsto v_\prec,
$$

a continuation-input and arrival-output relation. Additional variables sent backward are additional inputs and outputs, with their own representing functions and domains. The stages represented here have this input–output form; what changes between applications is the **state space** at each perch, the form of the transitions and their shock distributions, the feasibility correspondence, and the methods used to realize the builders.

**Backward spaces and wiring.** For each perch $m \in \{\prec, \sim, \succ\}$ we now add one additional space: the *value functions at perch $m$*, simply written $\mathsf{V}_m$. We can think of these as the space of $\mathsf{L}$-valued functions on $\mathsf{X}_m$, so that evaluating a value function at a state, $v(x) \in \mathsf{L}$, is ordinary function application. With several variables, use the product $\mathsf B_m$ of their representing-function spaces, as Appendix D §6 defines. Its coordinates may have measurable domains smaller than the state space; operators are partial maps and compose only where each application is defined. The scalar notation below is their one-variable specialization. Boundedness, continuity, integrability, and equivalence-class conventions are additional mathematical choices, not consequences of the declared set of a value variable. The backward builders are named operations between these spaces,

$$
\mathbb{T}_{\succ,\pi} \;\colon\; \mathsf{V}_\succ \to \mathsf{V}_\sim,
\qquad
\mathbb{T}_{\prec} \;\colon\; \mathsf{V}_\sim \to \mathsf{V}_\prec.
$$

For this currying statement, fix common scalar spaces on which the displayed operators are total. The subscript $\pi$ means that the policy is fixed: $\mathbb T_{\succ,\pi}$ is one operator for each $\pi \in \Pi_\Gamma$, the set of measurable feasible policies, and the family $\pi \mapsto \mathbb T_{\succ,\pi}$ is a map $\Pi_\Gamma \to [\mathsf V_\succ \to \mathsf V_\sim]$, which currying, the correspondence between a map of two arguments and a map of the first argument alone whose value is a map of the second, identifies with a map $\Pi_\Gamma \times \mathsf V_\succ \to \mathsf V_\sim$ in the category of sets, the spaces $\mathsf V_\succ$ and $\mathsf V_\sim$ being sets of functions.

The policy is therefore neither an input in a space of value functions nor an argument of the operator at a policy: it names a member of the family. The semantic graph records the policy in the same way. The operator at a policy has the inputs and outputs of that member, and the policy is typed where the stage text defines it, on the output of the policy builder (see [Operators and builders](./05-Operators%20and%20builders.md) §6).

For a maximizing policy rule with an attained measurable maximizer, the optimizing builder has the same input and output spaces but is denoted $\mathbb T_\succ$, without $\pi$. Its stage composite is $\mathbb T=\mathbb T_\prec\circ\mathbb T_\succ$. The undiscounted expectation operators $P_\prec$, $P_{\succ,\pi}$, and $P_\pi$ are defined separately in §2; only these have the plain distribution pairing. A variable value of $-\infty$ does not define feasibility: a feasible action may still have that value. The domain results of Appendix D §6 explicitly state their narrower assumptions.

**Variables and policy indices.** A policy indexes a decision edge; the representing function of a variable sent backward is a coordinate of the operator's input and output. Suppose a partial map has the form $\Phi(\varsigma,v)=(\tau\varsigma,\mathbb T_\varsigma v)$, with first component depending only on $\varsigma$. It determines $\tau$ on the projection of its domain and each $\mathbb T_\varsigma$ on that fiber's domain. It determines no value of $\tau$ where no pair is in its domain. Conversely, a specified $\tau$ and these partial maps determine $\Phi$. This is the argument-by-argument correspondence of currying, with explicit domains. The family alone does not determine the base update: identity maps on one common fiber can accompany different updates.

**Forward spaces and wiring.** The forward direction gets the same treatment: adjoin at each perch one further space $\mathsf{M}_m$, the finite measures over perch-$m$ states. A finite measure is specified by its integrals: for $f$ a measurable real-valued function integrable under $\mu$ on $\mathsf{X}_m$,

$$
\langle \mu,\, f \rangle_m \;=\; \int_{\mathsf{X}_m} f\; d\mu \;\in\; \bar{\mathbb{R}},
$$

Bounded measurable test functions suffice to identify a finite measure: taking indicators of measurable sets recovers its values on measurable sets. A probability distribution is a finite measure of total mass one. The integral is finite for bounded measurable functions. Nonnegative or one-sided-integrable functions may also be used with extended values, provided that no subsequent expression forms an undefined difference of infinities. Finite collections of simulated states and histograms define empirical or discrete finite measures; normalization makes them probability distributions. Their accuracy as approximations to another measure is a numerical question. #check-details

The **forward builders** are named operations between these spaces of measures,

$$
\mathbb{M}_\prec \;\colon\; \mathsf{M}_\prec \to \mathsf{M}_\sim,
\qquad
\mathbb{M}_{\succ,\pi} \;\colon\; \mathsf{M}_\sim \to \mathsf{M}_\succ,
$$

the single family letter $\mathbb{M}$ naming both forward edge push-forwards, with the perch subscript marking the edge. The subscript $\pi$ on $\mathbb{M}_{\succ,\pi}$ records a need the transition itself imposes: $g_\succ(x, a, \eta)$ takes an action argument, and pushing a distribution through it requires a *policy function* $\pi$. The arrival push-forward $\mathbb{M}_\prec$ has no policy argument. As on the backward side, $\mathbb M_{\succ,\pi}$ is one push-forward for each $\pi \in \Pi_\Gamma$, and the family $\pi \mapsto \mathbb M_{\succ,\pi}$ is a map $\Pi_\Gamma \to [\mathsf M_\sim \to \mathsf M_\succ]$; the policy is not an input in a space of measures and not an argument of the push-forward at a policy, and the semantic graph records the push-forward at a policy with the measure it reads and the measure it writes.

### 1.3 The stage as a graph

A stage has a graph of three perches joined by two edges. Each edge has a forward transition and forward builder, and a backward builder. Section 1.2 specifies the domains and codomains of these builders; §2 defines their operations. Each node is a perch, a named node of the stage with an associated information set, and not an individual state; the graph records which operators can be composed.

Mathematical assumptions determine whether their stated domains and compositions are valid; numerical methods must satisfy the assumptions required by those operators. A changed economic model can require different state spaces or methods. [Appendix C](./APPX-C-STAGE-TERM.md) gives the mathematical stage representation; [methodization](../wiki/methodization.md) attaches the numerical schemes.

<figure markdown="span">
  ![One stage: arrival (≺, state k), decision (·, state m) and continuation (≻, state a) perches, with forward transitions g≺ and g≻ and backward builders 𝕋_≺ and 𝕋_≻.](../_assets/stage-adc-diagram.svg){ width="520" }
  <figcaption>One stage: the three perches with forward transitions ($g_\prec$, $g_\succ$) above and backward builders ($\mathbb{T}_{\prec}$, $\mathbb{T}_{\succ,\pi}$) below.</figcaption>
</figure>

Solid arrows run forward, in the direction agents move (the transitions $g_\prec$ and $g_\succ$); dashed arrows run backward, in the direction value propagates (the builders $\mathbb{T}_{\prec}$ and $\mathbb{T}_{\succ,\pi}$). The next section takes these arrows in turn: first the backward arrows, then the forward arrows.

## 2. Mathematical elaboration
#foundations

The input and output spaces in §1.2 distinguish continuation, decision, and arrival functions. We now define their action. A pointwise aggregator $G$ combines a continuation value with current state, action, and shock arguments. Integrating that expression gives a choice value, and a policy selects an action at each state. The transition, conditional distribution and aggregator at that policy define the fixed-policy builder. A supremum over all feasible actions gives the optimizing decision operator.

<a id="the-induced-aggregator-read-on-fields-primary"></a>

### 2.1 Conditional choice values

A stage declares a role and a set for each economic **variable** that its declarations introduce; a local auxiliary variable, which an equation of a block defines, has the role auxiliary ([Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §5). In a compatible realization a state coordinate, a control and, under the conditions of P12, a variable sent backward are measurable with respect to the information of their perch ([Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §§5 to 7). A shock is drawn on a transition. On a probability space $(\Omega,\Sigma,\mathbb P)$, let $\mathrm X=\mathrm X_\sim$ be a decision state and $\mathrm A$ a feasible action measurable at decision information $\mathcal F_\sim$. A continuation variable $\mathrm V_\succ$ is measurable at continuation information $\mathcal F_\succ$; this alone does not place it in $L^2$, the space of square-integrable random variables. If the following local payoff is integrable, its conditional expectation is

$$
\mathrm Q=\mathbb E[G_\succ(\mathrm V_\succ,\mathrm X,\mathrm A,\eta)\mid\mathcal F_\sim].
$$

This defines $\mathrm Q$ along the specified random state and action, up to almost-sure equality. It does not define payoffs under actions that this trajectory never chooses. The arrival variable is defined analogously by $\mathbb E[G_\prec(\mathrm V_\sim,\mathrm X_\prec,\zeta)\mid\mathcal F_\prec]$. These formulas use the argument order declared in §1.1.

<a id="the-function-representation--almost-surely"></a>

### 2.2 Function representation

Suppose $\mathrm X_\succ=g_\succ(\mathrm X,\mathrm A,\eta)$ and the continuation variable has a specified measurable representing function $v_\succ$, with $\mathrm V_\succ(\omega)=v_\succ(\mathrm X_\succ(\omega))$ almost surely. This representation requires a version of the variable measurable with respect to $\sigma(\mathrm X_\succ)$: a random variable agreeing with the variable almost surely. Measurability with respect to $\mathcal F_\succ$ alone does not ensure such a version. Here $\sigma(\mathrm X_\succ)$ denotes the information generated by the state. The state must also determine the conditional shock law and the payoff arguments used below. Bellman-SYM's Appendix C, §1.2 and rules R5–R7, states these requirements.

For policy comparisons, specify $v_\succ$ and the transition and shock law pointwise on their stated domains. For each continuation function in the chosen domain, require the integral of the absolute value of the integrand displayed below to be finite at every feasible pair. Define the induced **choice-value aggregator** on every $(x,a)\in\operatorname{Gr}(\Gamma)$ by

$$
B_\succ(x,a,v_\succ)
:=\int_{\mathsf Z_\eta}
G_\succ\bigl(v_\succ(g_\succ(x,a,\eta)),x,a,\eta\bigr)
\,\mu_\eta(\mathrm d\eta).
$$

Under the fixed conditional law assumed in §1.1 and the integrability conditions above, substituting $(X,A)$ gives

$$
Q=B_\succ(X,A,v_\succ)\quad\text{almost surely}.
$$

The first display defines a function on all feasible pairs. The second relates its evaluation to a conditional expectation along one trajectory. An almost-sure variable identity by itself fixes a representing function only almost everywhere under that trajectory's law; it cannot supply action values at other states or under policies that assign positive probability to previously null sets. For this reason the choices of the domain and of the representing function remain explicit.

<a id="affine-linear-and-nonlinear"></a>

### 2.3 Reward and continuation

When the aggregator is *affine in the value*, $G_\succ(w, x, a, \eta) = r(x, a, \eta) + \beta\, w$ (expected utility), the induced aggregator splits into an integrated reward and an expectation,

$$
B_\succ(x, a, v_\succ) = \bar{r}(x, a) + \beta\,(P_\succ\,v_\succ)(x, a),
\qquad
(P_\succ\,v_\succ)(x, a) = \int v_\succ(g_\succ(x, a, \eta))\,\mu_\eta(\mathrm{d}\eta),
$$

with $\bar{r}(x, a) = \int r(x, a, \eta)\,\mu_\eta(\mathrm{d}\eta)$. Here $P_\succ$ is the **Markov expectation operator** of the edge — linear, positive, and mass-preserving ($P_\succ\mathbf{1} = \mathbf{1}$) at each pair $(x,a)$ where $g_\succ(x,a,\eta)$ is defined for almost every $\eta$ (§1.1), the pointwise transition expectation for the pair $(x,a)$. The induced $B_\succ$ is **affine, not linear**: the reward sits outside the expectation, and the discounted kernel $\mathrm{K} = \beta\,P_\succ$ (the form $B = r + \mathrm{K}\,v$ of a linear decision process; Sargent and Stachurski 2026, *Dynamic Programming, Volume II: General States*, chapter “Linear Decision Processes”) is positive linear but mass-preserving only at $\beta = 1$. Under a fixed measurable feasible policy $\pi$, define $P_{\succ,\pi}f(x)=(P_\succ f)(x,\pi(x))$ and $\bar{r}_\pi(x)=\bar{r}(x,\pi(x))$. The policy-evaluation operator is

$$
\mathbb T_{\succ,\pi}f=\bar{r}_\pi+\beta P_{\succ,\pi}f.
$$

It is affine and preserves pointwise order. A nonlinear $G_\succ$ can give a nonlinear integral aggregator of the displayed form. A recursion whose normalization sits outside the integral is the general form of §2.3a.

<a id="aggregation-inside-and-outside-the-integral"></a>

### 2.3a Aggregation inside and outside the integral

A statement of a backward block may apply one pointwise map to the continuation value before the shock is integrated and another to the result afterwards. For one statement with one expectation the choice-value aggregator therefore has the general form of two maps around one integral,
$$
B_\succ(x,a,v_\succ)
=G^{\mathrm{out}}_\succ\Bigl(\int_{\mathsf Z_\eta}G^{\mathrm{in}}_\succ\bigl(v_\succ(g_\succ(x,a,\eta)),x,a,\eta\bigr)\,\mu_\eta(\mathrm d\eta),\,x,\,a\Bigr),
$$
where $G^{\mathrm{in}}_\succ:\mathsf L\times\operatorname{Gr}(\Gamma)\times\mathsf Z_\eta\to\mathsf L$ is the arithmetic written inside the expectation and $G^{\mathrm{out}}_\succ:\mathsf L\times\operatorname{Gr}(\Gamma)\to\mathsf L$ the arithmetic written outside it. The display of §2.2 is the case $G^{\mathrm{out}}_\succ(w,x,a)=w$. The expected-utility statement written as a reward plus a discounted expectation, $u(c)+\beta\,\mathbb E_\eta[v_\succ(g_\succ(x,a,\eta))]$, is the case $G^{\mathrm{in}}_\succ(w,x,a,\eta)=w$ with $G^{\mathrm{out}}_\succ(w,x,a)=u(c)+\beta\,w$. An Epstein–Zin recursion has both maps nonlinear, $G^{\mathrm{in}}_\succ(w,x,a,\eta)=w^{1-\gamma}$ and $G^{\mathrm{out}}_\succ(w,x,a)=\bigl(u(c)^{1-\rho}+\beta\,w^{(1-\rho)/(1-\gamma)}\bigr)^{1/(1-\rho)}$, and its normalization outside the integral is where $G^{\mathrm{out}}_\succ$ sits. A statement with several expectations, or a block split by `!node` statements into sub-builders, composes further maps and integrals in the order written; the two-map form is what one expectation gives.

If $G^{\mathrm{out}}_\succ$ is affine in $w$, the two placements give the same operator for every shock law and every continuation function. $G^{\mathrm{out}}_\succ$ then passes through the integral by linearity, under the finite absolute integral required in §2.2, and the two maps reduce to the one aggregator of §2.2; §2.3 is this case with $G^{\mathrm{in}}_\succ$ the identity. The converse needs a shock that matters. Suppose that two shocks lead to distinct continuation states at a pair $(x,a)$, and that $G^{\mathrm{in}}_\succ(\cdot,x,a,\eta)$ maps $\mathsf L$ onto one interval $I$ at both. If the two placements agree for every law on those two shocks and every continuation function, then $G^{\mathrm{out}}_\succ(\cdot,x,a)$ preserves every convex combination of two points of $I$, and so is affine on $I$. Where no shock changes the continuation state, the placements agree for every $G^{\mathrm{out}}_\succ$. When $G^{\mathrm{out}}_\succ$ is nonlinear the placement is part of the specification, and the two forms denote different operators in general. They agree, for example, where the shock law is a point mass, as on the decision edge of the buffer-stock stage.

Integrability is required of the inner integrand, $\int_{\mathsf Z_\eta}\bigl|G^{\mathrm{in}}_\succ(v_\succ(g_\succ(x,a,\eta)),x,a,\eta)\bigr|\,\mu_\eta(\mathrm d\eta)<\infty$ on every feasible pair, and $G^{\mathrm{out}}_\succ$ must be defined at the resulting values. The induced aggregator preserves pointwise order in $v_\succ$ when $G^{\mathrm{in}}_\succ$ and $G^{\mathrm{out}}_\succ$ are each nondecreasing in their value argument, which is the monotonicity that a recursive decision process requires of its aggregator (Sargent and Stachurski 2026, *Dynamic Programming, Volume II: General States*, chapter “Recursive Decision Processes”, the monotonicity condition in the definition of a recursive decision process). The arrival edge has the same two-map form with $G_\prec$, $x_\prec$ and $\zeta$ in place of $G_\succ$, $(x,a)$ and $\eta$.

A nonlinear $G^{\mathrm{out}}_\succ$ can also be written as its own edge: the inner integral is then the arrival builder of an edge that draws the shock, and $G^{\mathrm{out}}_\succ$ is the aggregator of the preceding decision edge, whose law of motion is deterministic. This re-timing exposes the intermediate information set as a perch. It is a modeling choice, not a requirement.

<a id="the-arrival-kernel"></a>

<a id="24-the-arrival-kernel"></a>

### 2.4 The arrival builder

The arrival aggregator defines the arrival builder by

$$
(\mathbb T_\prec v)(x_\prec)
=B_\prec(x_\prec,v)
=\int G_\prec\bigl(v(g_\prec(x_\prec,\zeta)),x_\prec,\zeta\bigr)\,\mu_\zeta(\mathrm d\zeta).
$$

Define the undiscounted transition expectation by

$$
(P_\prec f)(x_\prec)=\int f(g_\prec(x_\prec,\zeta))\,\mu_\zeta(\mathrm d\zeta).
$$

When $G_\prec(w,x_\prec,\zeta)=w$, the builder equals $P_\prec$. This is the buffer-stock case. An arrival reward or nonlinear arrival aggregator must remain in $\mathbb T_\prec$ and does not belong to $P_\prec$.

<a id="the-policy"></a>

### 2.5 The policy

The selection is a **separate layer**, acting on the induced aggregator, not part of the aggregator $G_\succ$. Abstractly,

$$
(\mathbb T_\succ\,v_\succ)(x) \;=\; \sup_{a \in \Gamma(x)} B_\succ(x, a, v_\succ),
$$

We write a supremum because attainment is an assumption. If it is attained and a measurable feasible selection $\pi(x)\in\operatorname*{argmax}_{a\in\Gamma(x)}B_\succ(x,a,v_\succ)$ exists, then

$$
(\mathbb T_{\succ,\pi}v_\succ)(x)=B_\succ(x,\pi(x),v_\succ)
=(\mathbb T_\succ v_\succ)(x).
$$

Rule R7 of Bellman-SYM's Appendix C gives sufficient measurable-selection conditions. For arbitrary continuation functions we additionally require that the resulting decision function belongs to the chosen value-function domain. First-order conditions or an endogenous-grid inversion select an optimum only under the relevant sufficiency, feasibility, and coverage conditions; a numerical method does not establish those conditions.

> [!note] The selection is an assumption
> A maximizer set need not be nonempty or admit a measurable selection without further hypotheses. Different selections from that set have the same current choice value but can induce different continuation distributions. A different nonoptimizing selection gives policy evaluation without the equality to the supremum. #check-details-aas

<a id="sub-kernels-and-intermediate-nodes"></a>

### 2.6 Intermediate expressions

A backward block can contain several intermediate expressions. The following is mathematical notation, not a stage-file fragment:

$$
\mathrm W=\beta\,\mathrm V_\succ,\qquad
\mathrm Q=\mathbb E[u(\mathrm A)+\mathrm W\mid\mathcal F_\sim],\qquad
\mathrm V_\sim=\mathrm Q.
$$

Here $\mathrm A$ is a specified feasible decision action, $\mathrm W$ is the discounted continuation variable, and the conditional expectation defines the decision value. The individual expressions have different roles: pointwise scaling, expectation, and assignment. The `.bl` declarations and named blocks that express such equations are described in Bellman-SYM's Stage equations page. Their operator decomposition is developed in [Operators and builders](./05-Operators%20and%20builders.md). #todo [Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §6 and [Methods](./06-Methods.md) §§1 and 4 state how a numerical method targets an intermediate operation: the operation is one operator of the stage, and an entry of a methods file writes the method on its name. An account of the expressions above in those terms remains open; current authoring rules are defined in the syntax documentation.

> [!note]- Remark — where the expectation sits (the two forms)
> A pre-decision shock is observed before choice, while a post-decision shock is not. Moving a physical shock between those information sets changes the decision problem. The [illustrative example](./02-Illustrative%20example.md) instead changes the boundary of the recursion while preserving when income is observed: it forms the next arrival expectation as a continuation function before the current choice. Such factorization must retain the relevant state and conditional law. With nonlinear aggregation the order of evaluation also matters; expectation may not be moved through it without an argument. [Semi-conjugacy](./10-semi-conjugacy.md) discusses alternative recursions. The post-decision terminology depends on the timing convention.[^postdec]

<a id="the-forward-builders"></a>

### 2.7 The forward builders

The forward builders map finite measures on one state space to finite measures on the next. Fix a measurable feasible policy $\pi$, and write $g_{\succ,\pi}(x,\eta)=g_\succ(x,\pi(x),\eta)$. Define

$$
P_\pi=P_\prec\circ P_{\succ,\pi},
\qquad
\mathbb M_\pi=\mathbb M_{\succ,\pi}\circ\mathbb M_\prec.
$$

For bounded measurable test functions $f$, $P_\prec f$, $P_{\succ,\pi}f$, and $P_\pi f$ are bounded measurable functions at arrival, decision, and arrival respectively. Their forward counterparts are defined by

$$
\langle\mathbb M_\prec\mu_\prec,f\rangle_\sim
=\langle\mu_\prec,P_\prec f\rangle_\prec,
\qquad
\langle\mathbb M_{\succ,\pi}\mu,f\rangle_\succ
=\langle\mu,P_{\succ,\pi}f\rangle_\sim.
$$

Under the fixed conditional laws of §1.1 these are the image measures

$$
\mathbb M_\prec\mu_\prec=(g_\prec)_\#(\mu_\prec\otimes\mu_\zeta),
\qquad
\mathbb M_{\succ,\pi}\mu=(g_{\succ,\pi})_\#(\mu\otimes\mu_\eta),
$$

where $\otimes$ is the product of a finite measure on the source states with the probability law of the shock, which is independent of the source state, and $g_\#$ denotes the distribution induced by applying $g$. For state-dependent conditional shock laws the corresponding joint law is formed from the state measure and its conditional kernel, not a product of marginals. When a shock is deterministic, its measure is a point mass; the buffer-stock continuation law is the image under $m\mapsto m-\pi(m)$.

The composition gives

$$
\langle\mathbb M_\pi\mu_\prec,f\rangle_\succ
=\langle\mu_\prec,P_\pi f\rangle_\prec.
$$

The identities follow by integrating the same transition first conditionally on the source state and then over its distribution. They extend to absolutely integrable evaluations. At an identity connection between stages, the continuation law of the first is the arrival law of the second. A connection expressed as a renaming uses the corresponding identification of state coordinates; see [Stage composition](./07-stage-composition.md).

> [!note]- Transition pairing and value recursion
> The pairing is with undiscounted $P$, even under a fixed policy. For expected utility and the identity arrival aggregator,
>
> $$
> \mathbb T_\pi f=P_\prec\bar{r}_\pi+\beta P_\pi f.
> $$
>
> Thus the reward-bearing Bellman operator is not the transpose of $\mathbb M_\pi$. Taking $f=0$ gives zero in the transition pairing, while a nonzero reward can give a nonzero Bellman update. Optimization and nonlinear preference aggregation are further operations with their own assumptions. Numerical implementations must approximate the declared laws consistently; the mathematical identity does not guarantee agreement between arbitrary implementations.

<a id="breaking-down-builders-into-primitive-operators"></a>

### 2.8 Breaking down builders into primitive operators
#operator

The continuation-to-decision builder combines simpler operators: pullback along the law of motion, expectation, reward aggregation, and, for optimization, selection. **Pullback along the law of motion** evaluates a continuation function at the state the transition determines. With additive expected utility and constant discount, the induced choice value is the expected reward plus the discounted expected continuation value (§2). Selection chooses a policy; that policy indexes the pullback, aggregation or conditional distribution of the fixed-policy builder. Exact [Evaluation](./catalogues/operators.md#evaluation) remains an identity on its function or feasible-policy set and makes no selection. An attained supremum is obtained only if the policy is a maximizer.

A **handler** is a numerical routine attached to an operator. A maximizing search and a first-order inversion may implement the same selection when their mathematical assumptions hold; they are not interchangeable without those assumptions. [Operators and builders](./05-Operators%20and%20builders.md) develops the decomposition, and [Variables, functions and types](./04-fields,%20functions%20and%20types.md) states the inputs and outputs of its operations. The mathematical stage signature is described in [Appendix C](./APPX-C-STAGE-TERM.md).

## 3. An information view

In an information statement, *perch* can serve as shorthand for the information set associated with the named node. In a realization of the stage, the individual’s information includes everything observed up to each perch. These histories grow within the stage, and their $\sigma$-algebras are nested,

$$
\text{arrival information} \ \subseteq\ \text{decision information}
\ \subseteq\ \text{continuation information}.
$$

Two distinct nodes may have the same information set. For example, a deterministic transition under a fixed policy can introduce no new observation.

> [!note]- The information-set reading, formally
> On $(\Omega,\Sigma,\mathbb P)$ the observed histories give a **filtration**, the nested family $\mathcal F_\prec\subseteq\mathcal F_\sim\subseteq\mathcal F_\succ$. The information carried by the current state satisfies $\sigma(X_p)\subseteq\mathcal F_p$. A transition may discard a state coordinate, so successive state-generated $\sigma$-algebras need not be nested. **State sufficiency** means that the relevant payoffs and conditional future laws can be expressed using that state. It does not imply equality of these information sets: for example, the individual may remember a previously observed shock that no longer affects any payoff or transition.
>
> A real-valued variable $\mathrm Z$ has a measurable representation $\mathrm Z(\omega)=z(\mathrm X_p(\omega))$ almost surely when it is measurable with respect to $\sigma(\mathrm X_p)$. Measurability with respect to the larger $\mathcal F_p$ alone is insufficient. Its representative is determined only almost everywhere under the law of $\mathrm X_p$, unless a pointwise domain-defined function is supplied. The precise representation requirements are in Bellman-SYM's Appendix C, §1.2 and rule R5.
>
> The decision history includes the arrival history and any newly observed pre-decision shocks. The continuation history also includes any newly observed post-decision shocks. On histories that hold the action as a coordinate, the choice counts as made after the decision perch. A variable whose equation reads that choice, such as assets after consumption, is therefore known from continuation. Restricting histories to a deterministic policy can make that action measurable in decision information; it does not change the authored origin classification. Randomized policies require their additional randomization and its timing to be specified. #check-details-aas

In the surface syntax a perch is written as a perch word after a side of a block header, `!arvl`, `!dcsn` or `!cntn`, or as a mark on a name, `[<]`, `[~]` or `[>]`, where the decision mark is usually omitted; with marks, a variable at the arrival perch is written `m[<]`, a variable at the decision perch `m`, and a variable at the continuation perch `a[>]`. The perch type of a name says what is known where: a variable typed `!arvl` is settled on arrival, a declared control `c` is chosen at decision information, and a variable typed `!cntn` is determined by the time we continue. A mark is one spelling of a perch type. Two names that differ in the marks `[<]` and `[>]`, such as `m[<]` and `m`, are two variables, and `x[~]` and `x` are one. The rules on marks are conventions of spelling, which belong to the language and are stated in §§1.1 and 2.2 of Bellman-SYM's Appendix C; the perch type carries the meaning ([Kinds and sorts](./APPX-D-KINDS-AND-SORTS.md) §5, Step 2).

[Next → 04. Variables, functions and types](./04-fields,%20functions%20and%20types.md)

[^postdec]: When the post-decision shock is trivial, as in the buffer-stock example, the state at continuation is the *post-decision state* of approximate dynamic programming (Powell 2011) and the *afterstate* of Sutton and Barto (1998). Hull (2015) studied post-decision-state value functions as a solution method for economic models, and Carroll's *Solving MicroDSOPs* works with the same object as the end-of-period (Gothic) value function. In that example, Powell’s pre-decision state is the state at decision. The previous stage’s post-decision assets supply the incoming state at arrival. Hull, I. (2015). Approximate dynamic programming with post-decision states as a solution method for dynamic economic models. *Journal of Economic Dynamics and Control* 55, 57–70.
