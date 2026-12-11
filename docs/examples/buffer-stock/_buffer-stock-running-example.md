!!! example "Buffer-stock consumption and saving"

    An individual begins date $t$ with assets $k_t$. At gross return $R$, these assets and labor income $y_t$ give **market resources** $m_t=Rk_t+y_t$. Income is drawn independently each period from a common distribution with finite mean. The individual cannot borrow, so consumption satisfies $0<c_t\le m_t$. Consumption gives utility $u(c_t)$, for example $u(c)=c^{1-\rho}/(1-\rho)$ under constant relative risk aversion with $\rho>0$ and $\rho\ne1$. Savings $a_t=m_t-c_t$ become next period’s assets $k_{t+1}=a_t$.

    With no bequest motive, the individual consumes all remaining resources at the terminal date $T$, giving $v_T(m_T)=u(m_T)$. At each earlier date, the **Bellman equation** expresses the value of resources $m_t$ as the supremum of current utility plus discounted expected future value over feasible consumption, with discount factor $\beta\in(0,1)$.

    $$
    v_t(m_t)
    = \sup_{0<c_t\le m_t}
    \Bigl\{
    u(c_t)
    + \beta\,\mathbb{E}_t\bigl[v_{t+1}(m_{t+1})\bigr]
    \Bigr\},
    \qquad m_{t+1}=R(m_t-c_t)+y_{t+1}.
    $$

    The expectation averages over next period’s income $y_{t+1}$ given current information. Starting from $v_T=u$, backward induction gives $v_t$ from $v_{t+1}$ for $t=T-1,\ldots,0$.
