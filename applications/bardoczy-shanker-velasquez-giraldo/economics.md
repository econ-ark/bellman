---
title: "The life-cycle household in Matsya"
audience: developer
type: model-note
topic: [applications]
---
# The life-cycle household in Matsya

Matsya prepared this description from the [paper extract](paper/paper-extract.md) for job `f071228672f2440b803e48ac1de04042`. Section references point to headings in the extract. The symbols for the fixed effect, the age profile and the shock in Matsya’s description correspond to κ, fⱼ and η in Appendix C.

## Structure

One household lives $J=75$ annual ages $j=0,\ldots,74$ and takes the paths $R_t,w_t,\tau_t,I_t$ as given [§ The household problem]. Each year comprises entry, mortality, the productivity draw and consumption, in that order [§ Age and the terminal condition]. In the finite-state form the label $s$ of a pair of permanent type and persistent shock replaces the level $z$ in the state [§ Productivity and income].

Stage `entry`: arrival, decision and continuation all hold $(s_{-1},a_{-1})$, last year's label and nonnegative assets; the stage passes the state through and chooses nothing [§ Entry].

Stage `mortality`: arrival and decision hold $(s_{-1},a_{-1})$. Nature draws survival or death and the household chooses nothing, so this is a branching stage whose label is a shock. The survive branch continues with $(s_{-1},a_{-1})$; the die branch records the bequeathed assets $a_{-1}$, pays the warm-glow utility $\phi(a_{-1})$ and ends the problem [§ Mortality and bequests].

Stage `draw`: arrival holds $(s_{-1},a_{-1})$; the new label $s$ is drawn; decision and continuation hold $(s,a_{-1})$; nothing is chosen [§ Productivity and income].

Stage `consumption`: arrival holds $(s,a_{-1})$; decision holds $s$ and cash on hand $m$; consumption $c$ is chosen; continuation holds $(s,a)$ [§ Consumption and saving].

Stage `terminal`: a boundary after the last consumption stage. It receives $(s,a)$, supplies zero future value and the integer 75, and adds no year [§ Age and the terminal condition].

Connectors within a year: `entry` passes $(s_{-1},a_{-1})$ to `mortality`; the survive branch passes it to `draw`; `draw` passes $(s,a_{-1})$ to `consumption`. Between years the continuation $(s,a)$ of `consumption` becomes the arrival $(s_{-1},a_{-1})$ of the next `entry` [§ Consumption and saving]. Age travels backward with the value: the next age read by `consumption` comes from `terminal` in the last year and from the next year's `entry` otherwise, as the user's request states. The trellis has 75 periods counted backward: the terminal period, age index 74, once, then the regular template 74 times for $j=73,\ldots,0$ (user's request). The entry distribution, cohort aggregation and equilibrium conditions are external to this recursion.

- period `year`: `entry`, `mortality`, `draw`, `consumption`
- period `last_year`: `entry`, `mortality`, `draw`, `consumption`, `terminal`

## States

The forward state is the label $s\in\{1,\ldots,54\}$, from three fixed effects and 18 shock states [§ Productivity and income], and assets $a_{-1}\geq 0$ [§ Entry]; `consumption` also holds cash on hand $m$ at decision [§ Consumption and saving]. Age is no forward state: it is a constant auxiliary variable shared by every state in a cohort and sent backward with the value [§ Age and the terminal condition]. The user's request declares current age on $\{0,\ldots,74\}$ and the incoming next age on $\{0,\ldots,75\}$.

## Controls

The only control is consumption $c\in(0,m]$ in `consumption`, with saving $a=m-c\geq 0$; the constraint permits $a=0$ [§ Consumption and saving].

## Shocks and their timing

Death occurs before the household draws income or consumes [§ The household problem]. In `mortality` the household survives with probability $\psi_j$ and dies with probability $1-\psi_j$, a two-label law with probabilities $(\psi_j,1-\psi_j)$ read from a supplied table at current age [§ Mortality and bequests]; $\psi_{74}=0$ [§ Age and the terminal condition]. In `draw` a survivor draws $s$ from the age-specific transition probabilities $\Pi_j(s\mid s_{-1})$, a Markov chain over the 54 labels conditional on the previous label, observed before consumption; the matrix preserves the fixed effect and freezes the shock at retirement [§ Productivity and income]. `consumption` has no shock: given the aggregate paths, next year's mortality and productivity risk already enter the continuation value [§ Consumption and saving].

## Laws of motion

`entry` is the identity on $(s_{-1},a_{-1})$ [§ Entry]. In `mortality` both branches keep assets unchanged, and the survive branch keeps $s_{-1}$ [§ Mortality and bequests]. In `draw`, $(s_{-1},a_{-1})\mapsto(s,a_{-1})$ [§ Productivity and income]. In `consumption` [§ Consumption and saving], with income from [§ Productivity and income] read at current age,

$$
y_{j,t}(s)=\begin{cases}w_t z_j(s)&j<39,\\ z_j(s)&j\geq 39,\end{cases}\qquad m=R_t(a_{-1}+I_t)+(1-\tau_t)y_{j,t}(s),\qquad a=m-c,
$$

where $z_j(s)=\exp(f+\alpha_j+\epsilon_j)$ is a table supplied by age and label.

## The recursion

$$
V^{(1)}_{j,t}=V^{(2)}_{j,t},\qquad V^{(2)}_{j,t}(s_{-1},a_{-1})=(1-\psi_j)\phi(a_{-1})+\psi_j V^{(3)}_{j,t}(s_{-1},a_{-1}),
$$

$$
V^{(3)}_{j,t}(s_{-1},a_{-1})=\sum_s\Pi_j(s\mid s_{-1})V^{(4)}_{j,t}(s,a_{-1}),\qquad V^{(4)}_{j,t}(s,a_{-1})=\max_{c\in(0,m]}\left\{u(c)+\beta\,\mathbb E_t[V^{(1)}_{j+1,t+1}(s,m-c)]\right\}
$$

[§ Entry] [§ Mortality and bequests] [§ Productivity and income] [§ Consumption and saving]. Here $u(c)=c^{1-\rho}/(1-\rho)$ and $\phi(a)=b(a+\xi)^{1-\rho}/(1-\rho)$ [§ Preferences and numerical information]; $\beta$ applies once between years [§ Consumption and saving]. Terminal condition: after age 74 the future value is zero and the next age is 75; with $\psi_{74}=0$, $V^{(1)}_{74,t}=\phi(a_{-1})$. `consumption` receives the next age and returns the current age, one less; `draw`, `mortality` and `entry` pass it back unchanged. Current age selects $\psi_j$, $\Pi_j$ and the income schedule [§ Age and the terminal condition].

## The condition that determines the policy

The paper states the policy by its maximization, with the borrowing constraint in the feasible set [§ Consumption and saving]:

$$
c_{j,t}(s,a_{-1})\in\arg\max_{0<c\leq m}\left\{u(c)+\beta\,\mathbb E_t[V^{(1)}_{j+1,t+1}(s,m-c)]\right\}.
$$

The endogenous grid method of Appendix D belongs to a simplified demonstration and is no part of this condition [§ Preferences and numerical information].

## The parameters

Preferences: $\rho$, $\beta$, $b$, $\xi$ [§ Preferences and numerical information]. Age tables supplied externally: $\psi_j$, $\Pi_j$ and $z_j(s)$, for 75 ages and 54 labels [§ Productivity and income] [§ Preferences and numerical information]. The worker indicator is one for $j<39$ and zero thereafter, since $J^{\mathrm{ret}}=39$ [§ The household problem]. Date inputs: $R_t$, $w_t$, $\tau_t$, $I_t$ [§ The household problem]. Stage methods and numerical settings are left blank [§ Preferences and numerical information].
