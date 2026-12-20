---
title: "The household problem in Bellman calculus notation"
audience: developer
type: model-note
topic: [applications]
---
# The household problem in Bellman calculus notation

A household that saves one more unit today gives up one unit of consumption. If the household dies at the start of next year, that unit increases the bequest. If the household survives, the unit earns a return and helps finance consumption. The order of events determines which of these payoffs the household receives.

This account adapts Matsya’s conversation with Claude Fable 5.2 to the [household declaration](../declaration/period.year.yml). The equations follow Bardóczy, Shanker and Velásquez-Giraldo (2026), Section 2. The [paper extract](paper-extract.md) gives the annual ages and income process from Section 6.1 and Appendix C.

## States and information

The calendar year is $t$. The age index $j$ counts years since entry at age 26. A household enters the year with nonnegative assets $a_{-1}$ and last year’s productivity label $s_{-1}$. It takes the gross return $R_t$, wage $w_t$, tax rate $\tau_t$ and inheritance per survivor $I_t$ as given, together with their future paths.

Each stage has three [perches](../../../docs/bellman-calculus/03-Stages%20and%20perches.md). A perch records the information available at a particular point. Arrival $\prec$ precedes the stage’s events. Decision $\sim$ records the information available for a choice. Only the consumption stage requires one. Continuation $\succ$ records the outcome.

The [forward maps and backward operators](../../../docs/bellman-calculus/05-Operators%20and%20builders.md) use the same transitions. The maps $g$ describe what happens to a household. The operators $\mathbb T$ give the value at an earlier perch from the value at a later one.

$$
\begin{aligned}
x_\prec &\xrightarrow{g_\prec} x_\sim
          \xrightarrow{g_\succ} x_\succ,\\
v_\prec &\xleftarrow{\mathbb T_\prec} v_\sim
          \xleftarrow{\mathbb T_\succ} v_\succ .
\end{aligned}
$$

Here $x$ denotes a state and $v$ a function of that state. The paper’s $V^{(k)}_{j,t}$ is the value on arrival at stage $k$. Its $D^{(k)}_{j,t}$ measures the households remaining **after** that stage. The perch symbols below refer to the stage under discussion.

## 1. Entry

[Entry](../declaration/stages/entry/entry.bl) specifies which households face this year’s mortality risk. For $j=0$ the model supplies a distribution of new households with zero assets. At older ages the distribution comes from the previous year’s saving decisions.

$$
D^{(1)}_{j,t} =
\begin{cases}
D^{\mathrm{entry}}_t & j=0,\\
D^{(0)}_{j,t} & j\ge 1 .
\end{cases}
$$

For an individual already in that distribution, both $g_\prec$ and $g_\succ$ leave $(s_{-1},a_{-1})$ unchanged. The household learns nothing, makes no choice and receives no payoff. Both backward operators therefore return the same value function.

$$
V^{(1)}_{j,t}=v_\prec=v_\sim=v_\succ=V^{(2)}_{j,t}.
$$

## 2. Mortality

At [mortality](../declaration/stages/mortality/mortality.bl), $g_\prec$ leaves the state unchanged. At decision the household still faces both possible outcomes. On $g_\succ$, nature determines which [branch](../../../docs/Bellman-Sym/05-branching.md) occurs.

- **Survival** has probability $\psi_j$. The household carries $(s_{-1},a_{-1})$ into the productivity draw. Its continuation value on this branch is $V^{(3)}_{j,t}$.
- **Death** has probability $1-\psi_j$. The household leaves $a_{-1}$ and receives utility $\phi(a_{-1})$ from the bequest. The branch ends here, before income or consumption.

The household cannot select an outcome. The backward operator $\mathbb T_\succ$ averages the two payoffs, and $\mathbb T_\prec$ leaves that average unchanged.

$$
\begin{aligned}
V^{(2)}_{j,t}(s_{-1},a_{-1})
&=v_\sim(s_{-1},a_{-1})\\
&=(1-\psi_j)\phi(a_{-1})
 +\psi_j V^{(3)}_{j,t}(s_{-1},a_{-1}).
\end{aligned}
$$

Only $D^{(2)}_{j,t}=\psi_j D^{(1)}_{j,t}$ reaches the next stage. To measure bequests, start with the population at risk of death. Counting only survivors would exclude the households leaving assets.

$$
B_t=\sum_j\int (1-\psi_j)a_{-1}\,dD^{(1)}_{j,t}.
$$

The economy divides this pool equally among survivors. If $P_t$ is their total mass, equilibrium requires $I_tP_t=B_t$.

## 3. Productivity draw

A survivor knows $s_{-1}$ at [arrival](../declaration/stages/draw/draw.bl). The row of the transition matrix $\Pi_j$ indexed by $s_{-1}$ gives the probabilities of the new label $s$. The label identifies one of 54 pairs of permanent type and persistent shock. The permanent type stays fixed. At retirement the shock stays at its final working-age realization.

The draw occurs on $g_\prec$. The household observes the result at decision. Nobody chooses the label, and $g_\succ$ passes the result unchanged to consumption.

$$
g_\prec(s_{-1},a_{-1},s)=(s,a_{-1}),
\qquad v_\sim=v_\succ=V^{(4)}_{j,t}.
$$

Before the draw, $\mathbb T_\prec$ averages the values of the choices the household will make **after** seeing $s$.

$$
\begin{aligned}
V^{(3)}_{j,t}(s_{-1},a_{-1})
&=(\mathbb T_\prec v_\sim)(s_{-1},a_{-1})\\
&=\sum_s\Pi_j(s\mid s_{-1})V^{(4)}_{j,t}(s,a_{-1}).
\end{aligned}
$$

Forward, the same probabilities allocate each group of survivors to new labels. Assets remain unchanged.

$$
D^{(3)}_{j,t}(s,da_{-1})
=\sum_{s_{-1}}\Pi_j(s\mid s_{-1})D^{(2)}_{j,t}(s_{-1},da_{-1}).
$$

## 4. Consumption and saving

At [consumption](../declaration/stages/consumption/consumption.bl) the household knows $s$ and its assets. The table $z_j(s)$ gives labor efficiency before age 65 and the pension thereafter. Workers supply labor inelastically. Both groups pay income tax. The inheritance earns the same gross return as the assets brought into the year.

$$
\begin{aligned}
y_{j,t}(s)&=
\begin{cases}
w_t z_j(s) & j<39,\\
z_j(s) & j\ge39,
\end{cases}\\
m_{j,t}(s,a_{-1})&=R_t(a_{-1}+I_t)+(1-\tau_t)y_{j,t}(s).
\end{aligned}
$$

Write $m=m_{j,t}(s,a_{-1})$ for cash on hand. The decision state retains $s$ because next year’s income distribution depends on this year’s label. The household can spend all its cash, but cannot borrow.

$$
g_\prec(s,a_{-1})=(s,m),\qquad
0<c\le m,\qquad
g_\succ(s,m,c)=(s,m-c).
$$

For a candidate $c$, the household saves $a=m-c$. The local payoff function $G_\succ(q,c)=u(c)+\beta q$ discounts the continuation value $q$ and adds current utility. Define $Q$ as the value of choosing $c$ and then continuing optimally.

$$
Q(s,m,c)=u(c)+\beta v_\succ(s,m-c).
$$

**Policy selection** chooses a consumption rule $\pi$. **Policy evaluation** computes the value at that rule. When $\pi$ maximizes $Q$, evaluating $\pi$ gives the optimal value for the supplied continuation function.

$$
\begin{aligned}
\pi(s,m)&\in\arg\max_{0<c\le m} Q(s,m,c),\\
v_\sim(s,m)&=(\mathbb T_\succ v_\succ)(s,m)\\
           &=(\mathbb T_{\succ,\pi}v_\succ)(s,m)
             =Q(s,m,\pi(s,m)),\\
V^{(4)}_{j,t}(s,a_{-1})&=(\mathbb T_\prec v_\sim)(s,a_{-1})
                     =v_\sim(s,m).
\end{aligned}
$$

In an ordinary year, $v_\succ=V^{(1)}_{j+1,t+1}$. Given the aggregate paths, the state $(s,m-c)$ fixes next year’s entry value. That value already averages over next year’s mortality and productivity outcomes. The household discounts once when it gives up current consumption for future resources.

Forward, each household in $D^{(3)}_{j,t}$ enters next year with $(s,m-\pi(s,m))$. The forward operators $\mathbb M_\prec$ and $\mathbb M_{\succ,\pi}$ send household mass along the two maps above, first to cash on hand and then to savings.

$$
D^{(0)}_{j+1,t+1}
=\mathbb M_{\succ,\pi}\bigl(\mathbb M_\prec D^{(3)}_{j,t}\bigr).
$$

Total consumption and saving use $D^{(3)}_{j,t}$ because the survivors make these choices.

## The annual Bellman equation

For $j<74$, substituting the four stage equations gives the value before mortality. In each term of the sum, $m_s=m_{j,t}(s,a_{-1})$ depends on the observed label.

$$
\begin{aligned}
V^{(1)}_{j,t}(s_{-1},a_{-1})
={}&(1-\psi_j)\phi(a_{-1})\\
 &+\psi_j\sum_s\Pi_j(s\mid s_{-1})
 \max_{0<c\le m_s}
 \left\{u(c)+\beta V^{(1)}_{j+1,t+1}(s,m_s-c)\right\}.
\end{aligned}
$$

The maximum lies inside the sum because a survivor can choose a different consumption level for every income realization. The bequest term lies outside the sum because a household that dies never draws income. Today’s saving can change next year’s bequest. The assets left by anyone dying this year were already fixed at entry.

## Age and the terminal condition

The [annual periods](../declaration/trellis.yml) pass back a [pair](../../../docs/bellman-calculus/08-periods-and-trellis.md) consisting of an auxiliary age and a value function. Age is common to the cohort. In an ordinary year the update is

$$
(j+1,V^{(1)}_{j+1,t+1})\longmapsto(j,V^{(1)}_{j,t}).
$$

Consumption alone subtracts one, using `age = age[>] - 1`. Draw, mortality and entry pass $j$ back unchanged. Survival and transition probabilities use row $j$. Consumption receives $j+1$, so row $j+1$ of `z_tab` holds $z_j$. Row 40 supplies the first pension at age 65.

The [last period](../declaration/period.last_year.yml) ends with a [terminal stage](../declaration/stages/terminal/terminal.bl) that passes the supplied pair $(75,0)$ back unchanged. The zero denotes a zero future value function. Consumption returns age index 74. At that index, age 100, $\psi_{74}=0$. Every household dies before drawing income, so the last entry value is

$$
V^{(1)}_{74,t}(s_{-1},a_{-1})=\phi(a_{-1}).
$$

The terminal data close the recursion. The last economic payoff comes from the bequest.
