---
title: "The household block in the motivating example"
audience: developer
type: model-note
topic: [applications]
---
# The household block in the motivating example

Bence Bardóczy, Akshay Shanker and Mateo Velásquez-Giraldo, *Sequence-Space Jacobians of Life-Cycle Models*, 12 June 2026. Section 2, pp. 5–8, gives the timing and equations (1)–(9). Section 6.1 and Appendix C specify the annual application of this model. The final section below explains how to represent its finite horizon in Bellman-SYM.

## The household problem

A household saves in one non-contingent asset. Death occurs before the household draws its current income or consumes. A household that dies values the assets it brought into the period. A survivor receives an equal share of the pooled bequests, observes its income and decides how much wealth to carry into the next year. The distinction matters for both the value of saving and the measure of households over which to aggregate consumption.

Let $t$ denote the calendar year and $j$ the number of years since entry. Section 6.1 gives $J=75$ annual ages, $j=0,\ldots,74$, corresponding to ages 26 through 100. Retirement at 65 gives $J^{\mathrm{ret}}=39$. The household takes as given the sequences of gross real returns $R_t$, wages $w_t$, income tax rates $\tau_t$ and inheritances per survivor $I_t$. The entry distribution and the initial distributions of older cohorts are also supplied. The firm, government budget and market-clearing equations determine inputs to this block in equilibrium.

## Entry

Write $D^{(k)}_{j,t}$ for the measure of households after stage $k$, and $V^{(k)}_{j,t}$ for the value on entering that stage. The incoming state is last period's productivity state $z_{-1}$ and nonnegative assets $a_{-1}$. At entry,

$$
D^{(1)}_{j,t} =
\begin{cases}
D_t^{\mathrm{entry}} & j=0,\\
D^{(0)}_{j,t} & j\geq 1,
\end{cases}
\qquad V^{(1)}_{j,t}=V^{(2)}_{j,t}.
$$

The entry stage passes each supplied state through. Newborns enter with zero assets and the ergodic productivity distribution at age 26 in the application. Their mass grows by 0.30 percent annually on the initial balanced growth path. Newborns enter exogenously. A death creates a bequest, with no link to an individual newborn.

## Mortality and bequests

At age $j$ the household survives with probability $\psi_j$. Death ends the household problem with warm-glow utility $\phi(a_{-1})$, the utility of leaving those assets to others. Survivors retain both inherited state variables. Thus

$$
V^{(2)}_{j,t}(z_{-1},a_{-1})
=(1-\psi_j)\phi(a_{-1})+\psi_j V^{(3)}_{j,t}(z_{-1},a_{-1}),
\qquad D^{(2)}_{j,t}=\psi_j D^{(1)}_{j,t}.
$$

Aggregate bequests are measured before the dead leave the population,

$$
B_t=\sum_{j=0}^{74}\int (1-\psi_j)a_{-1}\,dD^{(1)}_{j,t}.
$$

## Productivity and income

A survivor draws $z$ from the age-specific transition probabilities $\Pi_j(z\mid z_{-1})$ and retains $a_{-1}$. The household observes $z$ before choosing consumption. The same probabilities determine the value before the draw and the distribution after it,

$$
\begin{aligned}
V^{(3)}_{j,t}(z_{-1},a_{-1})
  &=\sum_z \Pi_j(z\mid z_{-1})V^{(4)}_{j,t}(z,a_{-1}),\\
D^{(3)}_{j,t}(z,da_{-1})
  &=\sum_{z_{-1}}\Pi_j(z\mid z_{-1})D^{(2)}_{j,t}(z_{-1},da_{-1}).
\end{aligned}
$$

In Section 2, $z$ denotes productivity in efficiency units while working and pension income in retirement. Workers supply labor inelastically. Gross income is

$$
y_{j,t}(z)=
\begin{cases}
w_t z & j<39,\\
z & j\geq39.
\end{cases}
$$

Appendix C writes $\log z_{i,t}=\kappa_i+f_j+\eta_{i,t}$ for household $i$. Here $\kappa_i$ is a fixed effect, $f_j$ the age profile and $\eta_{i,t}$ the persistent shock. The authors discretize the fixed effect into three equiprobable points with $\sigma_\kappa=0.62$ and use 18 shock states. Let $s$ index the 54 pairs of type and shock. The transition matrix preserves the type and freezes the shock at its final working-age realization upon retirement. The state label $s$ keeps the type identifiable when productivity levels change with age. Each age supplies a matrix and a table of levels $z_j(s)$. The income formula above uses that level.

## Consumption and saving

The survivor has cash on hand $m=R_t(a_{-1}+I_t)+(1-\tau_t)y_{j,t}(z)$. Inheritances earn the same return as inherited assets. Both workers and retirees pay income tax. The household solves

$$
V^{(4)}_{j,t}(z,a_{-1})=
\max_{\substack{c>0,\ a\geq 0\\c+a=m}}
\left\{u(c)+\beta\,\mathbb E_t[V^{(1)}_{j+1,t+1}(z,a)]\right\}.
$$

Equivalently choose $c\in(0,m]$ and set $a=m-c$. The saving constraint permits $a=0$. Given the aggregate paths, the next entry receives the current productivity state and savings. Next year's mortality and productivity risk already enter its value. The discount factor applies once between years. For any set $E$ of next year's states, the saving policy gives

$$
D^{(0)}_{j+1,t+1}(E)=\int
\mathbf{1}\{(z,a_{j,t}(z,a_{-1}))\in E\}\,dD^{(3)}_{j,t}.
$$

## Household aggregates

Write $\langle h\rangle_j=\int h\,dD^{(3)}_{j,t}$ for the total of $h$ over age-$j$ survivors. Equation (9) gives

$$
\begin{aligned}
C_t&=\sum_j\langle c_{j,t}\rangle_j,&
A_t&=\sum_j\langle a_{j,t}\rangle_j,&
P_t&=\sum_j\langle 1\rangle_j,\\
N_t&=\sum_{j<39}\langle z\rangle_j,&
T_t&=\sum_j\langle\tau_t y_{j,t}\rangle_j
       -\sum_{j\geq39}\langle y_{j,t}\rangle_j .
\end{aligned}
$$

These are consumption, saving, surviving population, effective labor and taxes net of pensions. Equilibrium requires $B_t=I_tP_t$. Section 6.1 first computes the household aggregates for a given inheritance and scales them by the size of the newborn cohort.

## Preferences and numerical information

Appendix C specifies

$$
u(c)=\frac{c^{1-\rho}}{1-\rho},\qquad
\phi(a)=b\frac{(a+\xi)^{1-\rho}}{1-\rho}.
$$

The application uses $\rho=2.17$, $\beta=0.92$, $b=400.82$ and $\xi=11.48$. The steady state has $R=1.02$, $w=1$, $\tau=0.23$ and $I=0.29$. The paper identifies the sources of the survival probabilities and income process. The full age-specific arrays are external inputs.

Section 5 describes backward induction over ages. Appendix D illustrates the endogenous grid method and a nine-by-51 grid for a simplified demonstration that omits the bequest motive and permanent types. The stage methods and numerical settings for the full household declaration are left blank.

## Age and the terminal condition

Section 5 gives the last age no continuation input. The accompanying implementation sets $\psi_{74}=0$ in `Code/defs.py`. Hence $V^{(1)}_{74,t}=\phi(a_{-1})$. All households reaching age 100 leave their inherited assets as bequests before the productivity draw or consumption choice.

For the Bellman-SYM representation, age is an auxiliary variable shared by every state in a cohort. Each year comprises entry, mortality, the productivity draw and consumption in that order. A terminal boundary after the last consumption stage supplies zero future value and the integer 75. The consumption stage receives the next age and returns the current age, one less, together with the value. The draw, mortality and entry stages pass the current age back unchanged. Current age selects the survival probability, transition matrix and income schedule. The boundary adds no year to the 75 periods.
