---
audience: user
type: reference
---
# Perch tagging rules

> [!summary]
> A **perch** is a named node of a stage with an associated information set. In statements about what is known, *at the perch* can stand for *under the information available at that node*. Declarations and typed block headers locate variables. A perch mark is a convention of spelling: the language reads from it the perch type of a name, arrival, decision or continuation, and the perch type carries the meaning. A control or shock listed on a block side follows its role-specific timing rule, rather than automatically becoming a state observed at that side.

> [!info]- Relationship with other documents
> **Builds on** — [Stages](../01-stage.md): domains, roles, and headers; [Equation parsing rules](12-equation-parsing-rules.md): written syntax.
> **Formal account** — [Appendix C](14-appendix-c-syntax-to-semantics.md): state sufficiency and information checks; [Appendix D](15-appendix-d-node-tag-and-field-indexing.md): indexing and implicit policy relations.
> **Used by** — [Stage equations](../03-field-equations.md): consumption and expectations; [Branching](../05-branching.md): discrete alternatives.

<a id="1-what-a-perch-mark-requests"></a>

## 1 Perch marks

The three perch marks are the spellings of the three perches of one stage.

| Written reference | Requested context |
|---|---|
| `V[<]` | Arrival value. |
| `V` or `V[~]` | Decision value, where the header side that lists `V`, or the perch word in `V`'s own listing, names the decision perch. |
| `V[>]` | Continuation value. |

A perch mark is a convention of spelling. The language reads from it the perch type of the name, `!arvl`, `!dcsn` or `!cntn`, and the perch type names the perch at which the name stands. In a compatible realization the variable is measurable with respect to the individual’s history at that node. The three references above can denote distinct values. The block headers and declarations establish which ones the stage supplies.

For example, the two forward blocks of the discounting stage `applications/portfolio-choice/declaration/stages/disc/disc.bl`, with its named set `Xa`, keep the three asset coordinates explicit; under a stage name of their own they form a complete transition fragment:

```bl
@stage: assets

Xa := ℝ₊

[id=arvl_to_dcsn, (a : Xa) : !arvl -> (a_d : Xa) : !dcsn] {
    a_d = a
}

[id=dcsn_to_cntn, (a_d) : !dcsn -> (a[>] : Xa) : !cntn] {
    a[>] = a_d
}
```

The fragment states the two identities; it does not infer them from a shared name. The perch word `: !arvl` of its header side places the unmarked `a` at arrival in the first block, whereas the mark of `a[>]` gives the continuation output of the second block the perch type `!cntn`. The decision state is named `a_d`. Bare references are resolved from declarations and the expression's context; the mark `[~]` names the decision perch and does not itself determine an economic role.

In a header, a mark must agree with the perch word of its side, `: !arvl`, `: !dcsn` or `: !cntn`, with one exception: the input side of a forward block may list a constant that the stage takes in at its continuation perch, spelled as the backward header that takes it in spells it, as `age[>]` in `(m, c : !ctrl @ ℝ₊, age[>]) : !dcsn`, and the constant stays at the continuation perch. Construction checks this for each mark: the listings `(a[>] : Xa) : !arvl` and `(a[~] : Xa) : !arvl` are refused under [`field-perch`](../reference/refusals.md#field-perch). The mark `[~]` names the decision perch and is optional: `x[~]` names the same variable as the bare `x` at the decision perch. A state or a value written without a mark takes the perch of the header side that lists it.

We use `[<]`, `[~]`, and `[>]` for stage information. Although `.bl` inherits syntax from **dynspec**, an expression language, we do not transfer its steady-state reading of `[~]` into these equations, or use ordinary component indices such as `[1]` as alternative perch marks.

<a id="2-how-headers-establish-context"></a>

## 2 Context from block headers

A new variable requires a declared set and an established information context. A top-level declaration or a header listing supplies the set. A block header alone supplies the context of a state or a value: the perch word of the side that lists the variable, or the perch word or mark in the variable's own listing. A control stands at the decision perch by its role, and a shock belongs to no perch. Construction refuses a state or a value that nothing places at a perch, under `field-perch`. It admits a variable to which no declaration and no header gives a set, and that variable has no declared set. The package does not yet check this ([Appendix C](14-appendix-c-syntax-to-semantics.md) §5.3).

All declarations of one variable must agree. A later occurrence may restate a declared set or a role, but cannot silently replace it. Two roles for one variable are refused under [`one-name-one-meaning`](../reference/refusals.md#one-name-one-meaning). The sets written for one variable at its several occurrences are intersected. Where one block produces the variable on one set and another block reads it on a second set, the first set must lie in the second, and a variable that breaks this is refused under [`set-mismatch`](../reference/refusals.md#set-mismatch). For some pairs of sets, such as a pair in which an endpoint names a parameter, the package does not yet check the inclusion ([Appendix C](14-appendix-c-syntax-to-semantics.md) §5.3). Where that refusal does not apply, two cases leave the variable without a declared set, and nothing is refused. In the first the sets have no member in common, as with a top-level declaration `a_d : [2,3]` beside a header's `(a_d : [0,1])`. In the second the package does not compute their intersection, as with the named set `Xa` beside `ℝ`. The package does not yet refuse the first case, and in the second it does not yet compute the intersection ([Appendix C](14-appendix-c-syntax-to-semantics.md) §5.3). A header listing carries one set, and several sets in one listing are refused under [`readable-form`](../reference/refusals.md#readable-form) ([Symbols and conventions](../reference/symbols-conventions.md) §9.2).

A side may omit its perch word only when each variable it lists carries the mark `[<]` or `[>]` or its own perch word, as in `(a_d : Xa @ !dcsn)`, or is a control or a shock. A bare listing on such a side is refused under `field-perch`, even where another header lists the name at one perch, so a perch is never guessed. A listing marked `[~]` is placed at the decision perch by its mark.

> [!ast]- Abstract grammar: Signature
> This [ASDL](../../wiki/asdl.md) projection gives the constructor `Signature`, by which the grammar records a block's header, and the simple coordinate case. Other `typer` and coordinate alternatives remain in the full grammar; the box does not redefine them.
>
> ```asdl
> typer = Signature(subject source, classifier* source_types,
>                   subject target, classifier* target_types)
> subject = Subject(coordinate* coordinates)
> coordinate = Coordinate(identifier stem, index? at,
>                         classifier* classifiers)
> classifier = Domain(setexpr space)
>            | Infoset(perch side)
>            | Role(role kind)
> perch = Arrival | Decision | Continuation
> ```
>
> **Keys.** `source` and `target` are ordered subjects with side types; `coordinates` lists their members; `stem` names a coordinate, `at` records optional indexing, and `classifiers` lists type components. `index`, `setexpr`, and `role` are sorts in the full grammar. `*` means a list and `?` optional.
>
> **Head.** A block header writes the two subjects around `->`, with `:` for type information.
>
> **Denotes.** The header specifies the inputs and outputs of the block's equations, interpreted under [Appendix C](14-appendix-c-syntax-to-semantics.md) §2.2.
>
> **Status.** The grammar records the header's shape. Construction checks role and perch agreement, output definitions, and the exceptions below; it rejects a contradictory declaration at the offending header or declaration's [source span](../../wiki/source_span.md).

The side annotation normally supplies the information context of its state or value coordinates. There are four exceptions:

- A decision control remains a decision control when listed beside continuation inputs. Listed there, it is the coordinate at which the block's lines are read, not an input of the block; it does not redefine the control as a continuation-state coordinate.
- A shock listed as a transition argument is not thereby known at the input perch. Its law and transition use establish the relevant uncertainty and timing.
- A state of the perch at which a backward block's output stands is a coordinate of that output and is listed on no backward header; a line of the block reads it without a listing, and a listed state is refused under `header-coordinate`. A state of the block's input perch is reached through the law of motion alone. A backward header therefore lists the values the block reads and writes and the controls at which its lines are read ([Appendix C](14-appendix-c-syntax-to-semantics.md#r1-blocks-and-their-headers) R1).
- A constant that the stage takes in at its continuation perch stays at that perch where the input side of a forward block lists it; the block's law of motion or a shock law reads it there.

For example, the consumption backward block lists `(V[>], c)` on its continuation side. The role `!ctrl` established for `c` still identifies a decision control. The calculation of value uses the chosen control and continuation value together. The continuation calculation must retain any decision information it needs; a smaller continuation state vector alone need not encode the control.

Parameters are constant with respect to stage uncertainty and have no perch. They still require declarations and admissible values. A parameter name declared by two stages of one period denotes one period parameter; this does not identify either stage's variables. Numerical settings are supplied separately.

A backward header can keep a variable by listing its bare name on both sides and writing no equation for it. For a nonconstant variable, the corresponding forward block must keep every state coordinate its representing function reads. `h_min` on both sides can keep a constant, while `h_min[>]` and `h_min` are different variables. See [Values sent backward](../01-stage.md#31-values-sent-backward).

## 3 Shocks and expectations

In the [income transition](12-equation-parsing-rules.md#4-shock-laws), `y` is listed beside arrival assets `b`, but income is realized between arrival and decision. The state equation `w = y + b*R` makes income available in decision cash on hand. The backward equation `V[<] = E_{y}(V)` uses the shock's conditional law to form arrival value.

Writing an explicit perch mark cannot make an unobserved shock known. For example, replacing that arrival equation by `V[<] = E_{y}(V) + y` leaves an unintegrated shock outside the expectation. Construction must reject this use when `y` is unobserved at arrival, identifying the statement and offending occurrence. The nested expression `E_{y}(V + y)` has a different scope: both terms are integrated, subject to integrability.

An ordered joint distribution for `(ε, η)` determines a joint expectation over those shocks. The order of the inputs a header lists implies nothing about dependence. Separate declarations define the joint law of the shocks of one transition as the product of the declared conditional laws ([Appendix C](14-appendix-c-syntax-to-semantics.md) §2.1). Each law is conditional on the shocks that it names as arguments and on the source coordinates, the states and controls on the transition's input side. Two shocks whose laws name no other shock are therefore conditionally independent given the source coordinates. Construction records the product as the assumption `joint-distribution-factorization`, which `stage.obligations()` lists. The law of the continuation state, which a connection route ([Periods](../06-period.md) §2) requires, is formed from the joint laws so defined. A dependence between two shocks is stated in the model by a joint declaration, `(ε, η) ~ N(…)`, or by naming one shock as an argument of the other's law. Constant parameters describe an IID draw only when the declared distribution is conditional on earlier information and does not depend on that information.

<a id="4-fields-at-another-perch"></a>

## 4 Variables at another perch

A reference at another perch needs an equation or supported transition interpretation that defines it there. The mark is not an inverse-transition operator. For instance, a forward equation defining decision cash on hand from arrival wealth and income does not automatically recover the two inputs from cash on hand.

The consumption example deliberately defines two auxiliary variables at the continuation perch, the candidate `c[>]` and its resource coordinate `m_d[>]`, whose representing functions are functions of continuation savings. An **auxiliary variable** is a name that a line of a block defines, that no block header lists and that no declaration introduces ([Kinds and sorts](../../bellman-calculus/APPX-D-KINDS-AND-SORTS.md#5-variables-and-the-objects-of-a-stage) §5, Step 2); the language reads its perch type from its mark. The example's final line `c = c[>]` is an implicit relation between the policy and the candidate: read at the decision perch, it relates them through the savings transition; rewritten at the continuation perch, it relates them through the coordinate map that `m_d[>] = a + c[>]` defines, and the construction states it there ([Appendix C](14-appendix-c-syntax-to-semantics.md) R5 and R10). The candidate `c[>]` is not the control `c`, and its representing function is not the decision policy; matching their values requires the relation and the function-selection conditions in [Stage equations](../03-field-equations.md#3-an-implicit-policy-relation).

A **state vector** collects chosen state coordinates. Representing a variable as a function of that vector requires the variable to be measurable with respect to the state. The state must also determine the relevant conditional laws. Measurability at the perch alone does not establish these requirements. The individual’s histories at arrival, decision and continuation are nested. Successive state vectors can omit observations retained in those histories. [Appendix C](14-appendix-c-syntax-to-semantics.md) R5 separates these assumptions from syntax.

## 5 Discrete alternatives

A branching stage declares a finite-valued control and the state outputs for each labeled alternative. For example, the retirement stage declares the labels `work` and `retire`, distinct continuation values `V_w[>]` and `V_r[>]`, and selects from their ordered tuple using the control `d`. The branch labels identify alternatives within the continuation interface; they do not add calendar dates or new perch kinds. [Branching](../05-branching.md) supplies the complete source.

Within each alternative, the variables and functions must use that alternative's declared state domain. Construction refuses a continuation value read at the tuple positions of two alternatives, under [`branch-value-position`](../reference/refusals.md#branch-value-position), and a derivative of one alternative's continuation value taken in another alternative's state, under [`derivative-coordinate`](../reference/refusals.md#derivative-coordinate). It admits a law of motion of one alternative that reads another alternative's continuation state: `a_w = a_d + a_r` in the `work` block is read with the `retire` block's law in place of `a_r`, as `a_w = a_d + a_d`. The package does not yet check this ([Appendix C](14-appendix-c-syntax-to-semantics.md) §5.3). The value comparison also requires a common objective and the declared label order. Ordinary tuple selection is distinct from a perch mark, so `(V_w[>], V_r[>])[d]` first names continuation variables and then chooses a tuple entry.
