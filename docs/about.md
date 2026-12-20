---
description: The people and purpose behind Project Bellman, an Econ-ARK project supported by the Alfred P. Sloan Foundation.
audience: user
type: overview
hide:
  - byline
---

# About us

Project Bellman provides a [declarative](wiki/declarative_language.md), modular
and highly expressive language system for recursive dynamic programming, in economics
and in other fields. It is an [Econ-ARK](https://econ-ark.org) project.

## 1 The project

In the [Bellman language](Bellman-Sym/index.md), an economist writes the model
once, as stages. A [**stage**](wiki/stage.md) is one self-contained decision
problem, written as one stage file. Stages written separately join into a
model, and a new model reuses them. The same three stage files, for example,
build a portfolio–consumption model with consumption chosen first or with the
portfolio chosen first. Parameter values and numerical methods are attached to
a stage afterwards, so a change of method leaves the stage files unchanged.

We develop the language, its mathematical foundations and worked examples
together. The model's equations and structure remain available for people
and software to inspect.

The project is in pre-release, and its documentation and
[applications](examples/index.md) are under active development.

Read the [overview](overview/index.md), explore a
[worked model](examples/index.md), or follow the
[mathematical foundations](bellman-calculus/index.md).

## 2 People and support

The Bellman language was created by Christopher D. Carroll and Akshay Shanker.
It is named in honor of Richard Bellman, whose ideas are the foundation of the
language.[^bellman]

The members of the team are listed below.

| Contributors | Institution |
|---|---|
| [Christopher D. Carroll](https://www.econ2.jhu.edu/people/ccarroll/) | Johns Hopkins University |
| [Alan Lujan](https://alujan.dev) | Johns Hopkins University |
| [Akshay Shanker](https://github.com/akshayshanker) | Johns Hopkins University |

Project Bellman is a sub-project of [Econ-ARK](https://econ-ark.org) and is
supported by the [Alfred P. Sloan Foundation](https://sloan.org).

## 3 Acknowledgments

The grammar of the Bellman language is derived from dynspec, the grammar of
[Dyno](https://github.com/EconForge/dyno.py), a library written by Pablo Winant
and Ousema Bouaneni.[^dynspec]

The homepage shows a photograph adapted from another author's work.[^media]

## 4 Take part

Questions, corrections and contributions to the code, documentation and
examples are welcome on [GitHub](https://github.com/econ-ark/bellman).
To report a problem or suggest an improvement,
[open an issue](https://github.com/econ-ark/bellman/issues).
For a model example, include the equations and the behavior you expect.

The software is available under the
[Apache License 2.0](https://github.com/econ-ark/bellman/blob/main/LICENSE).

[^bellman]: Richard Bellman, *Dynamic Programming* (Princeton University Press, 1957), Preface, pp. vii and xi–xii, and Chapter I, §§4–5, pp. 7–9.

[^dynspec]: Pablo Winant and Ousema Bouaneni, *Dyno*, EconForge, <https://github.com/EconForge/dyno.py>. The dynspec grammar is the file [`src/dyno/dynspec/grammars/grammar.lark`](https://github.com/EconForge/dyno.py/blob/312e8eaa456f5d9c23cfecdb09d979a58ec7acc4/src/dyno/dynspec/grammars/grammar.lark), cited at commit `312e8ea`.

[^media]: The photograph in the homepage's second section is adapted, by crop and color, from [Aerial view of Crescent Dunes solar plant, June 2017](https://commons.wikimedia.org/wiki/File:Aerial_view_of_Crescent_Dunes_solar_plant,_June_2017.JPG) by Pi.1415926535. The source and the adaptation are licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
