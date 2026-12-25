---
title: Core concepts
tags:
  - bellman-sym
  - user-facing
  - semgraph
  - workflow
status: Draft
related:
  - "[[01-stage]]"
  - "[[01-the-stage]]"
date: 2026-09-22
audience: user
type: overview
---
# Bellman-SYM concepts


> [!summary]
> A model is written as stages, which are joined into periods and a trellis. Bellman-SYM elaborates the stage files into a semantic graph, a record of the model's operations and of their mathematical meaning that a person and a machine can read and that depends on no solver. The graph makes solver code verifiable, since every routine has a stated mathematical operation to compute, and a change of numerical method leaves the stage files unchanged.

Bellman-SYM is a highly expressive declarative functional programming system for dynamic recursive problems.

## 1 Bellman-SYM

Consider an individual who arrives with assets, receives income, chooses consumption, and saves what remains. In [Bellman-SYM](../wiki/sym.md), this decision problem is written as a modular **[stage](../wiki/stage.md)** in a stage file, a `.bl` file. Although an economist first describes the problem as relations between economic variables such as consumption and income, its solution and simulation are **higher-order** operations, that is, operations on functions rather than on numbers. In the Bellman equation of such a problem, for instance, the expected continuation value function is combined with current utility and maximized over the feasible choices to obtain the decision value function. These operations define the stage's **Bellman operator**, but how they compose, and the numerical assumptions under which they are approximated, are usually left implicit or embedded in numerical procedures.

Bellman-SYM makes the structure of solution and simulation explicit through **elaboration**, which turns the stage files into a **[semantic graph](../wiki/semgraph.md)** that depends on no solver and that a person and a machine can both read. The semantic graph is a typed record of the **meaning** of the written model: it records the functional operations, the mathematical objects on which they act and which they produce, and how they compose[^backus] (in the terms of universal algebra, a many-sorted algebra[^adj]). The map that takes the stage files to their elaborated meaning is what we call the **meaning map**, [Υ](../wiki/upsilon.md) (Upsilon, see Figure 1). The graph is then a single source from which the model can be implemented, in different numerical implementations and under different calibrations and settings, or its theoretical structure written out. 

<figure markdown="span">
  --8<-- "overview/img/meaning-map.svg"
  <figcaption id="fig-meaning-map">Figure 1. The meaning map Υ: elaboration turns the stage files into the semantic graph, whose denotations are the formal mathematics; the representation map Ρ (Rho) compiles the graph into code, a step outside Bellman-SYM.</figcaption>
</figure>

#rdp 

**Expressive power** 

Bellman-SYM can express [recursive decision processes](../wiki/recursive_decision_process.md) in the sense of Sargent and Stachurski,[^ss] a class of dynamic programs more general than Markov decision processes. It includes life-cycle and infinite-horizon models, models with discrete choices and [branches](../wiki/branch.md), and the individual problems of heterogeneous-agent models together with the distributions they generate.

## 2 Modularity

#periods #trellis

A stage represents a single decision problem as a **Bellman operator**, that is, as one recursive program. In the consumption and saving problem, the stage states what the individual knows before income is drawn, what becomes known when income is realized, how consumption is chosen, and how **continuation value** is formed. Arrival, decision and continuation are the stage’s three [perches](../wiki/perch.md). Each is a named node with information available there.

The internal structure of a stage follows the information available within its decision problem, not the model around it: *a stage is a self-contained program that refers neither to the rest of the model nor to its position in time.* [Modularity](../wiki/modularity.md) requires repeated declarations to retain their operators and calibration sources. Stages join into a [period](../wiki/period.md), one step of the horizon, such as one year of a life cycle, and a [trellis](../wiki/trellis.md) is a diagram of periods joined by connections. With compatible inputs and outputs, stages can be rearranged, replaced or reused to form different models, so a richer model is built by adding stages to an existing one rather than by rewriting it.

A stage that needs the individual's age therefore does not read it from its position in the trellis. The stage receives age from the following period as an auxiliary variable declared constant, `!aux @ !cnst`, which takes the same value at every state of its perch within that stage occurrence, and computes its own age from it: the consumption stage of the life-cycle application writes `age = age_next - 1`. The terminal value of age is part of the problem (§3.2); the user supplies it when realizing the model, and a fixed table or function of age gives income at that age. A trellis position is only an address: no stage or period file takes it as an argument that adjusts a parameter. Recipes nevertheless permit calibration, methods and settings to be selected by position; the package does not enforce [modularity](../bellman-calculus/APPX-H-MODULARITY.md). Methods and settings lie outside that condition.

<figure markdown="span">
  --8<-- "overview/img/modularity.svg"
  <figcaption id="fig-modularity">Figure 2. The housing tenure model assembled from its stages, with a period drawn as a plate: the <em>tenure choice</em> stage forks into an owner's lane and a renter's lane, a portfolio stage from another model is added where the lanes rejoin, and six of the twenty periods of the life cycle are stacked into the trellis.</figcaption>
</figure>

## 3 Layers of meaning and computational representation 

#semantics #semantic-graph #elaboration #specification

### 3.1 Specifying a stage

The semantic graph denotes the mathematical operations required to solve and simulate the model, and a numerical implementation must approximate them. Bellman-SYM lets you declare the numerical assumptions explicitly as **methods**, such as linear interpolation, Monte Carlo simulation and the endogenous grid method.[^carroll] Because the theory of the stage is written first and the methods are declared separately, the same stage can be implemented in different toolkits and with different numerical approaches, and each implementation can be checked against the mathematical model that it approximates.

Each method is declared in a methods file and attached to a task in the stage: to a whole block, as the endogenous grid method is attached to the policy block; to an operation inside a block, as a quadrature rule is attached to an expectation; or to a named function that is to be stored, as linear interpolation is. The numerical options of a method, such as the size of a grid, are its **settings**, whose values are supplied separately.

Settings are distinct from the model's **parameters**, the exogenous inputs to its theoretical description. Parameter values are also supplied separately from the symbolic model, so that the theoretical model, its calibration and its numerical approximation remain distinct, each written in a file of its own:

| Layer | Contents | Written in | Bound by |
|---|---|---|---|
| The **symbolic stage** | The mathematical statement of the problem, with its parameters left symbolic | the stage file | elaboration |
| **Parameters** | A value for every parameter, the stage's calibration | a calibration file | parameterization |
| **Methods** | A numerical method for each operation that is computed, in the solution and in the simulation | a methods file | methodization |
| **Settings** | A value for every setting that the methods read | a settings file | settingization |

The symbolic stage and its calibration define the economic problem, together with the terminal values and the initial distribution where the horizon is finite, and the methods and their settings define its numerical treatment (§3.2). Even without parameter values, methods or settings, elaboration produces the symbolic stage, whose semantic graph represents the theory. The stage is then **specified** by three **layering steps**, parameterization, methodization and settingization, in that order, which the trellis factory also follows (Figure 3). One call takes each step, `stage.bind(source)`, which reads from its source the layer that the source holds ([The layering steps](../Bellman-Sym/API/stage/09-binding-verbs.md)).

<figure markdown="span">
  --8<-- "overview/img/specification.svg"
  <figcaption id="fig-specification">Figure 3. Parameterization, methodization and settingization supply the three layers, in the order that the trellis factory follows. Each layering step returns a new stage and leaves the earlier stage unchanged; each trellis verb returns a new trellis and leaves the earlier trellis unchanged. Parameter values define the economic problem; methods and settings define its numerical treatment.</figcaption>
</figure>

<a id="problem-and-method"></a>

### 3.2 The problem and its numerical treatment

An input belongs to the problem when it changes the declared economic problem, and to the numerical treatment when it changes how that fixed problem is approximated ([Parameters and settings](../bellman-calculus/catalogues/parameters-settings.md)). The role of an input decides, and not its kind: a finite set of points and a number of periods can each be either.

- **Numbers in a stage file.** A stage file may write a number where it could name a parameter. That number is part of the problem, as a calibrated value is, and no method or setting changes it.
- **Defaults.** Bellman supplies no value that the author did not write. Bellman holds no numerical value of its own: a default belongs to a toolkit, or to a project that compares toolkits. Parameterization requires a value for every parameter. Where a methods file leaves out an optional setting of a method, the handler that carries the method out chooses it ([Method types](../Bellman-Sym/reference/methods.md)).
- **Facts that follow from the statement.** A fact that the stage file and the calibration imply belongs to the problem. The package decides a condition on such a fact where a closed form gives it, and otherwise lists the condition as still required ([The stage](../Bellman-Sym/API/stage/01-the-stage.md) §5).
- **Simulation.** The forward builders state how the distribution of the states evolves under a policy. Whether that evolution is computed by random draws or on a grid is a method.
- **Terminal values and the initial distribution.** In a problem with a finite horizon the terminal values are part of the problem, and so is the initial distribution of the arrival state, which the trellis page calls the initial arrival law. The terminal values are supplied as terminal data, and the initial arrival law must give probability one to the first period's admissible arrival set ([Trellises](../Bellman-Sym/07-trellis.md) §2). A problem with an infinite horizon states neither: its solution is a fixed point ([Periods and the trellis](../bellman-calculus/08-periods-and-trellis.md) §4), and the function from which an iteration starts and the distribution from which a simulation starts are inputs of the method.

A toolkit, or any other project that builds on Bellman, chooses methods and settings and computes with them. It approximates the stated problem and does not restate it: refining the settings of a suitable method changes how close the computed solution is to the solution of the problem, and never which problem is solved.

### 3.3 From semantics to code

Once a stage has been specified, you can use its semantic graph to assemble code that solves and simulates the model. This step, **realization**, is the representation map [Ρ](../wiki/rho.md) (Rho) of Figure 1, and it lies outside Bellman-SYM. The graph identifies the mathematical operation that each routine must implement, the method chosen for it, and how its inputs and outputs connect to the rest of the calculation, so you can draw on the routines of an existing toolkit or write your own while keeping an explicit account of the model that they are intended to approximate.

The **Rosetta stone** supports this step by recording which operations and methods are realized by routines in toolkits such as HARK, Dolo and QuantEcon, together with the conventions under which each correspondence holds. Its cards are being rebuilt one at a time from routines that have been checked.

### 3.4 Matsya

#matsya #rosetta-stone

[Matsya](../matsya/index.md) is Project Bellman's AI assistant. It reads a description of a dynamic model, written in prose and displayed equations, and writes the model's declaration in Bellman-SYM, its stage files and the files that join them into periods and a trellis. It checks those files with the package that reads the language, and it answers questions about a model, the language and the literature on dynamic programming, citing the passages on which each answer rests. In the Workbench, Matsya has a column of its own ([Bellman Workbench](07-workbench.md) §5).

## 4 Workflow

#workflow

The workflow separates the description of the economic problem from the choices made to compute its solution.

1. **Write the stages.** Describe each decision problem in a stage file, stating its timing, information, choices and equations, and state how the stages join into periods and how the periods form the model's trellis.
2. **Elaborate and inspect the model.** Bellman-SYM produces a semantic graph that makes the functional operations and their composition explicit. The resulting **symbolic stage** lets you check the mathematical problem before supplying parameter values, numerical methods or settings.
3. **Specify the stages.** For one stage, supply parameter values through **parameterization**, attach numerical methods through **methodization**, and supply the settings of those methods through **settingization**; the trellis factory binds every stage occurrence in the same order. Each step returns a new stage that holds one more binding, and the **specified stage**, the stage with all three bindings, records the choices needed for implementation but is not yet solver code.
4. **Realize and check the model.** Implement the graph's operations with routines from the chosen toolkit or with your own code, and compose them to solve and simulate the model. Then check the numerical approximation against the mathematical description that the graph retains.

[^carroll]: Carroll, C. D. (2006). The method of endogenous gridpoints for solving dynamic stochastic optimization problems. *Economics Letters*, 91(3), 312–320. The end-of-period value function is equation (11), p. 314.

[^adj]: Goguen, J. A., Thatcher, J. W., Wagner, E. G. and Wright, J. B. (1977). Initial algebra semantics and continuous algebras. *Journal of the ACM*, 24(1), 68–95, §2, pp. 71–75.

[^backus]: Backus, J. (1978). Can programming be liberated from the von Neumann style? A functional style and its algebra of programs. *Communications of the ACM*, 21(8), 613–641, §12, pp. 625–630.

[^ss]: Sargent, T. J. and Stachurski, J. (2025). *Dynamic Programming, Volume I: Finite States*. Cambridge University Press, Chapter 8, "Recursive Decision Processes"; and *Dynamic Programming, Volume II: General States*, forthcoming, online draft edition at dp.quantecon.org, Chapter 7.
