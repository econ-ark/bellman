---
title: "The Bellman factory"
tags:
  - status/draft
  - spec_factory
  - trellis
  - specification
status: Draft — rewritten 2 October 2026
related:
  - "[[06-period]]"
  - "[[07-trellis]]"
  - "[[spec-factory]]"
date: 2026-10-02
audience: user
type: user-guide
topic: [factory]
---

# The Bellman factory

> [!summary]
> The **Bellman factory** is the part of the package that takes a model from its files to a trellis whose every stage holds its values, methods and settings. The preceding page explains how a trellis is loaded as it is written; this page is the recipe route in full. A **recipe** names the trellis file and, for each stage, the stage's file and the ordered files from which its parameter values, its numerical settings and its methods are read, every path written from the recipe's own folder; it leaves places, the slots, for values supplied at the call; and it writes the values that differ by period. The calls of this page give back, in turn, the model as written, a dictionary of records read from those files; the same dictionary with a constructed stage at every position and no value in any of them; and that dictionary with every stage bound to its values, its methods and its settings. One call runs the whole route, and nothing on this page solves a model.

> [!info]- Relationship with other documents
> **Builds on** — [Trellises](07-trellis.md): the three files, the two shapes of a period, the period index and the dictionary a trellis is; [Periods](06-period.md): the joins between the stages of a period; [Methodization](04-methodization.md): the methods files a recipe names.
> **Formal account** — [Periods and the trellis](../bellman-calculus/08-periods-and-trellis.md): composition through compatible inputs and outputs; [Appendix G](../bellman-calculus/APPX-G-FUNCTIONAL-PROGRAMMING.md) §7: the three bindings as maps from stage versions to stage versions.
> **Used by** — [Factory API](API/factory/index.md): the reference of the functions named here; [Model directory layout](reference/model-directory-layout.md): where the files of a registry are kept.

> [!note]- Key terminology
> | Term | Meaning |
> |---|---|
> | **Bellman factory** | The part of the package that takes a model from its files to the specified trellis: load, elaborate, the three bindings, accrete, and the registry and the recipe ([wiki](../wiki/spec_factory.md)). |
> | **Specification factory** | The part of the Bellman factory that merges the sources a recipe names: the registry and the recipe read together, the route of §3, whose recipe is `spec.yml` ([wiki](../wiki/spec_factory.md)). |
> | **Syntactic trellis** | The model as written, the dictionary of records that `load_trellis` and `load_recipe` return and in which every adjustment is made ([wiki](../wiki/trellis.md)). |
> | **Record** | The entry of the syntactic trellis at one stage key: the stage's text and origin, its three mappings as data and its provenance. |
> | **Elaborated trellis** | The same dictionary with a [`Stage`](API/stage/01-the-stage.md#1-making-a-stage) at every key, symbolic when nothing is bound and specified when every `Stage` holds its four levels ([wiki](../wiki/trellis.md)). |
> | **Stage occurrence** | One use of a stage file at one position of one period, an object of its own ([Periods](06-period.md) §1). |
> | **Symbolic** | Said of a stage occurrence, or a trellis, that holds no binding ([wiki](../wiki/symbolic_stage.md)). |
> | **Specified** | Said of a stage occurrence that holds its calibration, its methods and its settings, bound in that order, or of a trellis whose every stage occurrence does ([wiki](../wiki/specified_stage.md)). |
> | **Binding** | One of the three mappings once a stage holds it: its [calibration](../wiki/calibration.md), its [methods](../wiki/methodization.md) or its [settings](../wiki/settings.md); the layering step that writes it, with its mapping held fixed, is a **binding map** from stage versions to stage versions ([Appendix G](../bellman-calculus/APPX-G-FUNCTIONAL-PROGRAMMING.md) §7). |
> | **Trellis verbs** | `calibrate_trellis`, `methodize_trellis` and `configure_trellis`, which take one layering step, in that order, at every stage occurrence of a trellis, each binding the source of its kind that the record holds (§2). |
> | **Accrete** | To append one period, the one earlier in time, with the inter-period connector that joins it to the period appended before it; the horizon is the number of periods built ([Trellises](07-trellis.md) §6; [wiki](../wiki/accretion-modules.md)). |
> | **Registry** | The folder the recipe stands in, from which every path the recipe writes is read, and nothing else ([wiki](../wiki/spec_factory.md)). |
> | **Recipe** | The file `spec.yml` naming the trellis file, each stage's file and, for each stage and each kind, an ordered source list ([wiki](../wiki/spec_factory.md)). |
> | **Source** | A file of assignments of one kind: values to parameters, values to settings, or a methods file, a `.bl` addition unioned with its stage file ([wiki](../wiki/methodization.md)); under the `registry` block, assignments to names no stage declares. |
> | **Source list** | The ordered list a recipe names for one stage, one period and one kind, slots included ([wiki](../wiki/spec_factory.md)). |
> | **Slot** | A `$name` in a source list, bound by the keyword of `load_recipe` of the same name ([wiki](../wiki/spec_factory.md)). |
> | **Fill** | The dictionary bound to a slot ([wiki](../wiki/spec_factory.md)). |
> | **Replacing selection** | A methods file named in a stage's methods list in place of another, as the cons-port application names `stages/cons/methods.vfi.bl` in place of `stages/cons/methods.bl`, so that one stage file takes different methods at different occurrences; a second file named after the first adds to its selection instead. |
> | **Sweep** | A family of fills, one expression over them ([wiki](../wiki/spec_factory.md)). |
> | **Join** | A selected continuation-to-arrival pair of state coordinates between stage occurrences; an authored connector has precedence, and an unclaimed equal-name pair is inferred only when it is the unique compatible choice in a consistent selection ([Periods](06-period.md) §3). |

The listings on this page use the durables model of Dobrescu and Shanker (2026), a household that keeps or adjusts its housing stock over fifty-one ages, written as the registry `applications/durables/declaration/` of the repository, the directory that holds a model's files. Its recipe names four stage files (the tenure stage, which chooses between keeping and adjusting; the keeper's and the adjuster's consumption stages; the bequest), the methods file beside each of them, two calibration files, one settings file, a period template and a trellis file, and a second route stands beside them (§3). The listings are run from the repository root.

## 1 The two dictionaries and the stage object

The factory works on two dictionaries of one shape and on the stage objects at their keys, and it introduces nothing else.

The **syntactic trellis** is the model as written. It is the dictionary `{"periods": [...], "inter_connectors": [...]}`, whose `periods` list holds one dictionary per period, `{"stages": {key: record}, "connectors": [...]}`, and whose `inter_connectors` list holds the connectors that join adjacent periods. At each stage key stands a **record**: the stage's source, its text and its origin, together with the three mappings the stage is to be bound with, held as data. The **calibration** gives a value to each parameter the stage declares, the **settings** give the numerical options that the methods read, and the **methods** are the stage's methods files, the `.bl` additions whose typing entries give each operator of the stage its method, its grid and its handler and whose lines the elaborator reads as the stage file's own ([Methodization](04-methodization.md)), held as their texts and read with the stage text by `methodize_trellis`, so that the variables and builders an addition adds are the occurrence's own; a **binding** is one of these once a stage holds it, each written by the trellis verb of its kind. The record also carries a provenance naming the files each mapping came from. Every adjustment to a model is made in this dictionary before anything is constructed: a fill of parameter values, a value that differs by period, a replacing selection.

```text
{"periods": [{"stages": {key: record, ...}, "connectors": [...]}, ...],
 "inter_connectors": [...]}
```

The **elaborated trellis** is the same dictionary with a [`Stage`](API/stage/01-the-stage.md#1-making-a-stage) at every key in place of the record, each holding the level `declared`. It is **symbolic** when no stage occurrence is bound and **specified** when every `Stage` holds its four levels. A syntactic stage is nothing more than its record. A **stage occurrence** is one use of a stage file at one position of one period, with local variables, methods and settings. A parameter name declared by more than one stage of that period denotes one period parameter, with a reconciled declaration and value ([Periods](06-period.md) §1); each trellis verb of §2 returns a new trellis whose stage occurrences hold one **level** more, and leaves the earlier trellis unchanged.

`periods[0]` is the terminal period and `periods[h]` the period that lies `h` periods before it; `inter_connectors[h]` joins the continuation outputs that leave `periods[h + 1]` to the arrival inputs of `periods[h]` ([Trellises](07-trellis.md) §1.1). The adjuster's stage occurrence of the terminal period is therefore `model["periods"][0]["stages"]["adjuster_cons"]`, a record in the syntactic trellis and a stage in the elaborated one. A drawing of a period or of the trellis is made from the dictionary when it is asked for and stored nowhere (§7).

## 2 The calls

The factory has five verbs, each with one meaning. To *load* is to read files and return a record or the syntactic trellis. To *elaborate* is to turn a record's source into a stage with its [semgraph](../wiki/semgraph.md), the semantic graph that holds its equations: `elaborate_trellis` places a `Stage` at the level `declared` and makes no binding, and `elaborate_stage` returns one `ElaboratedStage` with the sources a record supplies bound unless it is given `bind=False` ([The stage](API/stage/01-the-stage.md) §1). To *bind* is to `calibrate_trellis`, `methodize_trellis` or `configure_trellis`, the three **trellis verbs**: each reads the source of its kind from the syntactic trellis it is given, takes its layering step at every stage occurrence and returns a new trellis ([The trellis factory](API/factory/trellis-factory.md) §4). To *accrete* is to append one period. To *assemble* is to run the whole route, from the files with `assemble_trellis` or from a syntactic trellis with `specify_trellis`. Two further calls make drawings, and one lists the positions at which two trellises differ.

| Call | Returns | What it reads and does |
|---|---|---|
| `bellman.stage.load_stage(path, additions=())` | the record of one stage file: its text and origin under `stage`, the calibration and the settings empty, under `methods` the record of each methods file whose path `additions` lists, in the order given, and the origin and the digest of the text under `provenance` | reads one stage file and the methods files listed; elaborates nothing |
| `bellman.trellis.load_trellis(file, texts=None)` | the syntactic trellis | reads one trellis file whose `periods` list writes each period out, its stages with their three mappings inline or as paths to files, or gives `{template: <period file>, repeat: n}` for a run of equal periods, and whose `inter_connectors` holds one connector per adjacent pair or one connector standing for every pair; reads each stage file for its text and digest ([Trellises](07-trellis.md) §3); `texts` maps a file's resolved path to the text read in its place, for the trellis file and its period files alone |
| `bellman.trellis.load_recipe(directory, recipe, texts=None, /, **fills)` | the syntactic trellis | reads the recipe, the trellis file and the stage files at the paths it writes, the period templates and every source file the recipe names, each once; expands each `{template, repeat}` entry and repeats a single inter-period connector for each adjacent pair; puts each fill in its slot; merges each source list; writes one record per stage and period with its provenance (§3); `texts`, positional so that no slot can name it, maps a file's resolved path to the text read in its place, for the recipe, the trellis file and the period files alone |
| `bellman.stage.elaborate_stage(record, *, bind=True)` | an `ElaboratedStage`, symbolic where the record supplies no source | constructs the record's text at its origin, binds the calibration, the methods and the settings the record supplies, in that order, unless given `bind=False`, and reads no file; given a path string, or a dictionary that is not a record, refuses under `record-shape` and says to write `elaborate_stage(load_stage(path))` |
| `bellman.trellis.elaborate_trellis(syntactic, previous=None)` | the elaborated trellis, a `Stage` at each key holding the level `declared` | constructs each distinct stage text once, from the stage file alone, and places a full copy at each of its positions; keeps a copy of a position that already holds a stage object; given `previous`, takes from it the construction of each stage text it holds, so that a changed stage file alone is constructed again (§6); derives the joins and the order of each period (§7); binds no layer |
| `bellman.trellis.calibrate_trellis(elaborated, syntactic)`, `bellman.trellis.methodize_trellis(elaborated, syntactic)`, `bellman.trellis.configure_trellis(elaborated, syntactic)` | a new trellis | each reads its own kind at each key of the syntactic trellis, `syntactic["periods"][h]["stages"][key]["calibration"]` for `calibrate_trellis`, and takes its layering step at the stage occurrence at the same key, the one value the period supplies standing for a parameter or a setting two of its stages declare ([The trellis factory](API/factory/trellis-factory.md) §4); `methodize_trellis` reads the methods files the record names with the stage text; the verbs are called in that order, each once, and a call out of order or a second call with another source is refused; a stage occurrence at a key where the syntactic trellis itself holds a stage object, a period built by hand, is left unchanged |
| `bellman.trellis.accrete(trellis, period, inter_connector=None, *, file=None)` | the trellis with the period appended | appends a period dictionary at the end of `periods`, the period earlier in time, and writes the inter-period connector that joins it to the period appended before it at `inter_connectors[len(periods) - 2]`; the terminal period, appended first, takes no connector; rewrites no existing record; the period may hold records, stage objects or both; when every stage of the period is a stage object of either class, derives the period's joins and checks the connector against the outputs and inputs of the two periods it joins, a refusal naming `file`, the trellis file, when one is given ([Trellises](07-trellis.md) §6) |
| `bellman.trellis.specify_trellis(syntactic, previous=None, kinds=KINDS)` | the specified trellis | returns the trellis that `elaborate_trellis(syntactic, previous)` and the trellis verbs of `kinds` make, `kinds` naming an initial segment of `"calibration"`, `"methods"` and `"settings"`, the three kinds of `KINDS`, all three by default; constructs each distinct stage text once, or takes its construction from `previous` as `elaborate_trellis` does; refuses what that route refuses, a refusal of a binding naming the stage occurrence and the kind in its notes, `Stage occurrence: <address>` and `Binding kind: <kind>` |
| `bellman.trellis.assemble_trellis(directory, recipe, /, **fills)` | the specified trellis | is `specify_trellis(load_recipe(directory, recipe, **fills))`, which returns the trellis that `load_recipe`, `elaborate_trellis`, `calibrate_trellis`, `methodize_trellis` and `configure_trellis` make, in that order |
| `bellman.period.diagram_period(trellis, h, selection=None)` | a drawing, of the kind a graph's `diagram()` returns | shows the stages of `periods[h]` as boxes joined by their joins (§7), the joins of `selection` where one is given and otherwise those selected once for the drawing; stores nothing |
| `bellman.trellis.diagram_trellis(trellis, periods=None, selection=None)` | a drawing | shows the periods of an elaborated trellis, all of them or those whose indices `periods` lists, each as `diagram_period` shows it, and every inter-period connector between two of those periods as wires from the continuation outputs that leave `periods[h + 1]` to the arrival inputs of `periods[h]`, labeled with its index and its pairs of names (§7), the joins being those of `selection` where one is given; stores nothing |
| `bellman.trellis.changed_positions(before, after)` | the list of positions `(h, key)` | the positions at which the latest levels of the two trellises differ, in their provenance or in their written bindings ([The trellis factory](API/factory/trellis-factory.md) §5) |

One stage outside a trellis is bound by `bellman.stage.Stage(load_stage(path))` and its three [layering steps](API/stage/09-binding-verbs.md), each one call `stage.bind(source)`: the values of the parameters or the path of their file, an addition or a list of additions, and the settings or the path of their file, in that order ([The stage](API/stage/01-the-stage.md) §1). The trellis verbs take the same steps at every stage occurrence of a trellis.

## 3 The registry and the recipe

The **registry** is the folder the recipe stands in, and nothing else: every path the recipe writes is read from it. In a model folder the registry is the subfolder `declaration/`, which holds every file the language reads ([Model directory layout](reference/model-directory-layout.md)). The durables registry holds the recipe, the trellis file and the period template at its top, with the three files of a second route beside them (§3.6). Its calibration and settings files stand under `calibration/` and `settings/`. The tree below shows those the recipe names; the two others, `calibration/portfolio.yml` and `settings/port_wide.yml`, hold values of the portfolio–consumption model for the portfolio stages, and no recipe of the folder names them. Under `stages/` stands one folder for each stage, eight in all. The tree shows the four folders of the stages the recipe names; the other four, `disc`, `port`, `Port2` and `retiree_saving`, hold stages that no recipe or trellis file of the folder names. Each folder of the tree holds the stage file, its methods file `methods.bl` and, where the stage has one, its note. The methods file is the addition beside the stage file whose entries type the stage's methods and whose lines bring the endogenous grid lines of the two consumption stages and the derivative lines of the value builders ([Methodization](04-methodization.md)). Both recipes select `methods.interpolation.bl` after `methods.bl` for the adjuster's value and its derivative. The optional `methods.adjuster_method.bl` selects value function iteration (§5). A calibration or settings file is read whether it is spelled `.yml` or `.yaml`, and the two kinds are told apart by their top keys, not by their extensions; a methods file is a `.bl` file.

```text
applications/durables/declaration/
  stages/          tenure/         tenure.bl  methods.bl  tenure.md
                   keeper_cons/    keeper_cons.bl  methods.bl  keeper_cons.md
                   adjuster_cons/  adjuster_cons.bl  methods.bl  methods.interpolation.bl  methods.adjuster_method.bl  adjuster_cons.md
                   bequest/        bequest.bl  methods.bl
  calibration/     durables.yml (the parameters the stages declare)  wage_schedule.yml (the age-indexed income tables)
  settings/        durables.yml
  period.yml       the three stages of a period before the terminal one and the connector that joins tenure's branches to the decision states of the consumption stages; the connections determine the stage order
  trellis.yml      the terminal period written out with the bequest and its connector, then {template: period.yml, repeat: 50};
                   one inter-period connector standing for every adjacent pair
  spec.yml         the recipe
  spec.two-stages.yml  trellis.two-stages.yml  period.two-stages.yml   the route without the tenure stage (§3.6)
```

<a id="31-what-a-recipe-is-and-what-it-binds"></a>

### 3.1 Contents of a recipe

A **recipe** names every file a model is read from, and it binds nothing itself. At its top, `trellis:` names the trellis file, whose periods list the stage keys of the model ([Trellises](07-trellis.md) §§1, 3). Under `stages:`, one entry per stage key names the stage's file under `stage:` and, for each of the three kinds of binding, an ordered **source list** of the files whose values the stage receives, with **slots** among them, the entries written `$fill` below, for values supplied at the call (§3.3); a methods list names the stage's methods files, the additions beside its stage file, and takes no slot. Every path is written from the recipe's own folder: `trellis: trellis.yml`, `stage: stages/tenure/tenure.bl`, and in a source list `calibration/durables`, a source file named without its extension. `trellis:` and `stage:` are both required, so that nothing is read in place of a path the recipe does not write; a recipe without `trellis:` is refused with the sentence "the recipe names no trellis file; write `trellis: trellis.yml`, the path from this folder", an entry without `stage:` with "the entry `stages.tenure` names no stage file; write `stage: stages/tenure/tenure.bl`, the path from this folder", both under the rule `recipe-shape`, and a `stage:` that names no `.bl` file is refused as `load_stage` refuses it ([Refusals](reference/refusals.md)). A source name written absolute or with `..` is refused under `recipe-source`. The recipe of the durables model, printed from the registry's file with its comment lines left out:

```python
from pathlib import Path

from bellman.refusals import FactoryError
from bellman.stage import load_stage
from bellman.trellis import (assemble_trellis, calibrate_trellis, changed_positions, configure_trellis,
                             elaborate_trellis, load_recipe, methodize_trellis, respecify_trellis,
                             specify_trellis)

registry = "applications/durables/declaration"

def without_comments(path):
    """The text of a YAML file with its comment lines left out."""
    return "".join(line for line in Path(path).read_text(encoding="utf-8").splitlines(keepends=True)
                   if not line.lstrip().startswith("#"))

print(without_comments(f"{registry}/spec.yml"), end="")
```

```text
trellis: trellis.yml
stages:
  tenure:        {stage: stages/tenure/tenure.bl,               calibration: {all: [calibration/durables, calibration/wage_schedule, $fill]}, settings: {all: [settings/durables, $fill]}, methods: {all: [stages/tenure/methods.bl]}}
  keeper_cons:   {stage: stages/keeper_cons/keeper_cons.bl,     calibration: {all: [calibration/durables, $fill]}, settings: {all: [settings/durables, $fill]}, methods: {all: [stages/keeper_cons/methods.bl]}}
  adjuster_cons: {stage: stages/adjuster_cons/adjuster_cons.bl, calibration: {all: [calibration/durables, $fill]}, settings: {all: [settings/durables, $fill]}, methods: {all: [stages/adjuster_cons/methods.bl, stages/adjuster_cons/methods.interpolation.bl]}}
  bequest:       {stage: stages/bequest/bequest.bl,             calibration: {all: [calibration/durables, $fill]}, methods: {all: [stages/bequest/methods.bl]}, periods: [0, 0]}
```

What the recipe determines is the three mappings of every stage occurrence. `bellman.trellis.load_recipe("applications/durables/declaration", "spec.yml")` reads the recipe, the trellis file and the stage files at the paths it writes, the period templates and every source file it names, each once, and writes one record per stage and period, holding the stage's text and digest, the three mappings merged from the lists that apply at that period, and the ordered sources that produced them; it constructs no stage, and it reads a stage file's declarations only to check the names a fill gives. The binding is the work of the trellis verbs, which read those mappings from the records (§4). A recipe cannot stand alone: without the trellis file it names there is no list of periods to write records for, and a stage the recipe names that no period holds, or a stage a period holds that the recipe does not name, is refused under `recipe-template-agreement` with both files named.

### 3.2 The source lists and the merge

A **source** is a file of assignments of one kind: `calibration:` values to parameters, `settings:` values to numerical settings, or a methods file, a `.bl` addition whose typing entries and lines the elaborator reads as the stage file's own ([Methodization](04-methodization.md)). For one stage, one kind and one period, the calibration or settings sources that apply are read in the order the list writes them and merged into one mapping, and where two sources assign the same name the later one stands. The merge is key by key: a mapping is merged into a mapping recursively, so that a later source changes the keys it names and keeps the rest; any other value, a number, a string or a list, is replaced by the later one. A calibration or settings file may name a `parent:` source it extends, which is read first and merged beneath it in the same way, a chain of at most ten files that may not return to itself; the keys `parent`, `description`, `version` and `__comment__` are about the file and assign nothing. A methods list is not merged: its files are named with their extension, `stages/cons/methods.bl`, and unioned with the stage file in the order the list writes them, a component typed by two of them refused, so that the whole list is the stage occurrence's selection. Each file is read once per call, and a file whose top key is of another kind than the list it stands in, or a YAML file in a methods list, is refused under `recipe-source`. [Recipe functions](API/factory/spec-factory.md) §2 tabulates the rules.

The durables lists are short, each a file followed by a slot, so the merge is seen best in the provenance a record carries: under `provenance["source_lists"]`, for each kind, the ordered sources that produced its mapping, each file with its path and digest and each slot with its name, whether a fill was bound to it and the fill's names the stage took (§5). A longer list is read the same way: `calibration: {all: [calibration/main, calibration/fine, $fill]}` gives every value of `main`, then the values of `fine` where it assigns a name `main` also assigns, then the fill's.

### 3.3 Slots and fills

A **slot** is a `$name` in a source list, a place for values supplied at the call. It is bound by the keyword of `load_recipe` or `assemble_trellis` that spells the same name without the `$`: `fill=` binds `$fill`. The names are the author's and mean nothing by themselves; a slot name is a Python identifier, since a keyword binds it; a keyword that names no slot of the recipe is refused under `recipe-slot-unknown` with the slots the recipe declares. A slot's position in its list is its precedence, so that `$fill` written after `calibration/durables` stands over the file's values, and a slot bound by no keyword contributes nothing. The same slot may stand in the lists of several stages and kinds, as `$fill` stands in the calibration and the settings lists of all four durables stages, and one fill is then read wherever the slot stands.

A **fill** is the dictionary bound to a slot, and it takes one of two shapes. A fill keyed by kind, `fill={"calibration": {"β": 0.93}, "settings": {"n_a": 500}}`, is split, each list taking the part of its kind. A flat fill, `fill={"β": 0.93}`, is read against the declarations of the stages whose lists name the slot: a name a receiving stage declares as a parameter goes to the calibration lists, a name a receiving stage's settings files or methods files declare goes to the settings lists, and a flat fill that names both parameters and settings is refused under `fill-mixes-kinds`, since one flat mapping cannot say which name is which. A methods list takes no slot and a fill no methods part: a change of methods is a change of the files a stage's methods list names, in a second recipe beside the first (§3.6), since the files a stage occurrence takes are written in the recipe and nowhere else. A file named in place of the first is a **replacing selection**, and a file named after the first adds its entries to the first file's selection (§5). A fill that is no mapping is refused under `slot-value-not-a-mapping`, a fill with a methods part and a fill key that no receiving stage declares and no `registry` block admits (§3.5) under `fill-names-nothing`, the refusal naming the receiving stages with the names they declare and what may be written (§5).

A fill given to `load_recipe` produces a fresh syntactic trellis from the registry with the fill in its slot; nothing is constructed. The record's provenance marks the slot's entry bound and lists the fill's names the stage took, and `respecify_trellis` then makes the specified trellis anew from the filled records (§5). A **sweep** is a family of fills, one expression over them, `[bellman.trellis.respecify_trellis(model, before, bellman.trellis.load_recipe(registry, "spec.yml", fill={"β": beta})) for beta in betas]`, where `before` is the syntactic trellis from which `model` was made; an estimation is the same expression inside its criterion function (§6.1).

### 3.4 Values that differ by period

The sources common to every period stand in a stage's `all` list. The sources of some periods stand in a **range list** beside it, keyed by the periods it covers, written `"lo-hi"` and counted as the trellis counts them, the terminal period being `0` ([Trellises](07-trellis.md) §1.1). For a period inside the range, the range list is read after the `all` list, so that its sources stand over the common ones and over the fill; the ranges of one stage and one kind must not overlap, and a key that is not written `lo-hi` is refused under `recipe-shape`. For example, `"1-6": [calibration/alternative]` reads an additional
source for periods 1 through 6.

A recipe may select calibration, methods and settings by position. In a [modular model](../bellman-calculus/APPX-H-MODULARITY.md), calibration comes from the declaration's recorded sources regardless of position. Data that vary with economic time can enter as continuation inputs. A general recipe can still use range lists and `periods: [lo, hi]` selectors.

The within-life model of Benhabib, Bisin and Luo (2019) uses one wage table
in every working period. The stage reads the table at the age it takes in
from the next period and at its earnings decile. The table's row for that
age gives the wage one year younger. The bequest takes in the terminal age
and the zero continuation value when the model is realized.

```yaml
trellis: trellis.yml
stages:
  benhabib_bellman:
    stage: stages/benhabib_bellman/benhabib_bellman.bl
    calibration: {all: [calibration/main, calibration/wage, $fill]}
    settings: {all: [settings/default, $fill]}
    methods:  {all: [stages/benhabib_bellman/methods.bl]}
    periods: [1, 36]
  bequest: {stage: stages/bequest/bequest.bl, calibration: {all: [calibration/main, $fill]}, methods: {all: [stages/bequest/methods.bl]}, periods: [0, 0]}
```

A stage **active in some periods only** writes `periods: [lo, hi]` on its entry, the bounds counted the same way, and the stage is then absent from the records of every other period, even where the template lists it. The Benhabib template lists both stages in every one of its thirty-seven periods, and the recipe places the bequest in `periods[0]` alone and the decision stage in `periods[1]` to `periods[36]`; a stage restricted to periods that no template holds is refused under `recipe-template-agreement`. A range list changes what a stage receives at some periods, and `periods:` changes where the stage occurs; the interval stands in the record's provenance under `active`.

**The bequest is a stage.** The file `bequest.bl` declares its parameters, arrives at the savings, the housing and the income state that the consumption stages continue to, under names of its own, `a_bq`, `h_bq` and `z_bq`, so that no arrival input of the terminal period is declared by two stages, values the wealth left behind, and reads a continuation value `V[>]` whose value is zero, the boundary data of the terminal period; its methods file, `stages/bequest/methods.bl`, adds the derivative lines of its value to its value builders' blocks, which the consumption stages' endogenous grid lines read. There is no separate terminal object of any kind: the bequest stands last in the terminal period, is active there alone through `periods: [0, 0]`, and receives a fill of θ as any stage receives a fill of a parameter it declares.

The durables recipe supplies the same tables `Y` and `y_R` to every
tenure occurrence. The bequest keeps the terminal age 71, the consumption
stages keep their incoming ages, and the tenure stage sends back one year
less than its incoming age on the keep branch. Each branch's forward map
reads the table row for the age it takes in. The row gives the wage and
retirement income one year younger.

### 3.5 The registry block

A recipe may name a `registry` block for values no stage declares. The
values appear under the syntactic trellis's own `registry` key, with their
sources in its provenance. A fill of one of these names changes the registry
mapping. The trellis verbs copy it. The durables recipe passes age through
its stage variables and supplies both income tables as stage parameters.

The tenure stage chooses between keeping and adjusting. It is a [branching stage](05-branching.md). The full recipe constructs it in each of the fifty-one periods, and the whole trellis holds one hundred and fifty-four stage occurrences.

### 3.6 Variants side by side

A second route through the same stages is a second set of the three files beside the first, `spec.<name>.yml`, `trellis.<name>.yml` and `period.<name>.yml`, the name chosen by the author ([Trellises](07-trellis.md) §5). The durables registry keeps the route without the tenure stage this way: `spec.two-stages.yml` names `trellis.two-stages.yml` under `trellis:` and, for the three stages it names, the same stage files and source files as `spec.yml`, and that trellis file names `period.two-stages.yml` under `template:`. The listings that elaborate on this page read this route, which leaves out the tenure stage, and all but the call of §4 that assembles the fifty-one periods keep its three latest periods, so that each of them runs in under two seconds:

```python
print(without_comments(f"{registry}/trellis.two-stages.yml"), end="")
```

```text
!trellis
name: durables_two_stages
periods:
  - stages: [keeper_cons, adjuster_cons, bequest]
    connectors:
      - {a_nxt_kp: a_bq, h_nxt_kp: h_bq, z_nxt_kp: z_bq, a_nxt_adj: a_bq, h_nxt_adj: h_bq, z_nxt_adj: z_bq}
  - {template: period.two-stages.yml, repeat: 50}
inter_connectors: []
```

Its terminal period holds the connector from both consumption stages' continuation outputs to the bequest's arrival inputs `a_bq`, `h_bq` and `z_bq`, and its fifty other periods repeat the template, which lists the two consumption stages and no connector. Its `inter_connectors` list is empty, so `load_recipe` writes the empty connector for each of the fifty adjacent pairs, and the periods are not joined to one another, since this file holds no tenure stage for the consumption stages to continue to.

A variant that changes the values a stage receives and not the route needs no second set of files: it is a further source file, `calibration/near_terminal.yml` or `settings/fine.yml`, that a recipe lists after the common one in a source list, or in a range list for some periods, and the merge of §3.2 gives it precedence. A variant supplied at the call is a fill (§3.3).

## 4 From the recipe to the specified trellis

A trellis is built backward by accretion, one period at a time from the terminal period, and nothing else is imposed on it: `bellman.trellis.accrete` appends each period with the connector that joins it to the period appended before it, the horizon is the number of periods built, and [Trellises](07-trellis.md) §6 shows a trellis built by hand this way from records or from stages already elaborated and bound. Every call of §2 that acts on a trellis is a loop of accretion and adds nothing to it: `elaborate_trellis` elaborates the periods in order, the three trellis verbs bind stage occurrence by stage occurrence, and `assemble_trellis` returns in one call the trellis they make. The recipe route is therefore two routes to the same specified trellis.

The first starts from the syntactic trellis, read by `load_recipe`, adjusts it where the application must, and then elaborates and binds it. The listings keep only the three latest periods of the syntactic trellis, an adjustment made in the dictionary like any other; on all fifty-one periods the same calls construct and bind one hundred and three stage occurrences:

```python
def latest(syntactic, count):
    """The syntactic trellis cut to its `count` latest periods, the terminal period first."""
    return {**syntactic, "periods": syntactic["periods"][:count], "inter_connectors": syntactic["inter_connectors"][:count - 1]}

recipe = "spec.two-stages.yml"
syntactic = load_recipe(registry, recipe)
print(len(syntactic["periods"]), "periods;", len(syntactic["inter_connectors"]), "inter-period connectors, of which",
      sum(1 for connector in syntactic["inter_connectors"] if connector == {}), "empty")
print("periods[0]:", list(syntactic["periods"][0]["stages"]), "  periods[1]:", list(syntactic["periods"][1]["stages"]))

three = latest(syntactic, 3)
elaborated = elaborate_trellis(three)
model = configure_trellis(
    methodize_trellis(
        calibrate_trellis(elaborated, three), three), three)
print(repr(model["periods"][0]["stages"]["adjuster_cons"]))
```

```text
51 periods; 50 inter-period connectors, of which 50 empty
periods[0]: ['keeper_cons', 'adjuster_cons', 'bequest']   periods[1]: ['keeper_cons', 'adjuster_cons']
Stage('adjuster_cons', settingized)
```

The second is one call, which returns the trellis the five calls of the first route make. On the whole registry it returns the fifty-one periods; its three latest periods equal, stage occurrence by stage occurrence, the trellis the first route built:

```python
model_in_one = assemble_trellis(registry, recipe)
print(len(model_in_one["periods"]), "periods")
print(all(model["periods"][h]["stages"][key] == model_in_one["periods"][h]["stages"][key]
          for h in range(3) for key in model["periods"][h]["stages"]))
```

```text
51 periods
True
```

<a id="5-what-each-call-prints"></a>

## 5 Printed results

The names `registry`, `recipe`, `syntactic`, `three`, `elaborated` and `model` are those of §§3 and 4. The record of the adjuster at the terminal period holds the stage's origin, its three merged mappings and its provenance. The settings mapping has thirty-nine entries, of which six are printed. The record's own `methods` list holds the additions the recipe names, each as its text with its origin, since `methodize_trellis` reads them with the stage text; the methods are printed here as the methodized stage prints them, by task, with the word, the grid and the handler typed there:

```python
record = syntactic["periods"][0]["stages"]["adjuster_cons"]
print(record["stage"]["origin"])
print("calibration:", record["calibration"])
print("settings:", dict(list(record["settings"].items())[:6]), "... of", len(record["settings"]))
print("provenance:", {key: value for key, value in record["provenance"].items() if key != "source_lists"})
print("additions:", [(addition["origin"], addition["text"].splitlines()[0]) for addition in record["methods"]])
print("methods:")
print(model["periods"][0]["stages"]["adjuster_cons"].methods)
```

```text
applications/durables/declaration/stages/adjuster_cons/adjuster_cons.bl
calibration: {'R': 1.045, 'R_H': 1.0, 'β': 0.945, 'α': 0.7, 'γ_c': 3.5, 'γ_h': 1.5, 'κ': 0.06, 'δ': 0.0, 'τ': 0.12, 'ρ_z': 0.82, 'σ_z': 0.11, 'θ': 1.3498, 'K': 1.3}
settings: {'n_a': 300, 'a_min': 0.01, 'a_max': 7.5, 'grid_phi': 1.01, 'b': 0.01, 'n_h': 300} ... of 39
provenance: {'origin': 'applications/durables/declaration/stages/adjuster_cons/adjuster_cons.bl', 'sha256': 'b93435acb78182b76fc691362cb0576fb02fbbfd28e1156c9834744036a6b66c'}
additions: [('applications/durables/declaration/stages/adjuster_cons/methods.bl', '@methods: adjuster_cons'), ('applications/durables/declaration/stages/adjuster_cons/methods.interpolation.bl', '@methods: adjuster_cons')]
methods:
cntn_to_dcsn.evaluate[V]        !Linear(extrapolate=extrap_policy, clamp_factor=clamp_max_factor)   !Cartesian(m=(w_min, w_max, n_w))   "dcsmm:interp_as_3"
cntn_to_dcsn.evaluate[D_{m}V]   !Linear(extrapolate=extrap_policy, clamp_factor=clamp_max_factor)   !Cartesian(m=(w_min, w_max, n_w))   "dcsmm:interp_as_3"
policy                          !egm(spacing=grid_phi, savings_floor=b, roots_per_housing_point=egm_n, root_scan_step=root_eps, upper_envelope=adj_upper_envelope, jump_threshold=m_bar, lookback=fues_lb, eps_d=fues_eps_d, eps_sep=fues_eps_sep, eps_fwd_back=fues_eps_fwd_back, parallel_guard=fues_parallel_guard, include_intersections=adj_include_intersections, no_double_jumps=adj_no_double_jumps, single_intersection=adj_single_intersection, disable_jump_checks=adj_disable_jump_checks, correct_jumps=correct_jumps, search_sections=n_sections)   !Cartesian(a_nxt_adj=(a_min, a_max, n_a), h_nxt_adj=(h_min, h_max, n_h))   "fues-durables:make_adjuster_ops"
```

The record's `provenance["source_lists"]` holds, for each kind, the ordered sources that produced its mapping: each file with its path and digest, and each slot with its name, whether a fill was bound to it, and the fill's names that the stage declares, here none since no fill was given.

```python
from pprint import pprint

pprint(record["provenance"]["source_lists"])
```

```text
{'calibration': [{'path': 'applications/durables/declaration/calibration/durables.yml',
                  'sha256': 'cbe754ceb5e8b38baf73268699c7e1f0f912aeecc62c0747cbfa628e442c5fea',
                  'source': 'calibration/durables'},
                 {'bound': False, 'names': [], 'slot': 'fill'}],
 'methods': [{'path': 'applications/durables/declaration/stages/adjuster_cons/methods.bl',
              'sha256': '0d5a4c37ec00b479b9b776a1ffbb510b02d001b25f8a7cfc64879421cb734d59',
              'source': 'stages/adjuster_cons/methods.bl'},
             {'path': 'applications/durables/declaration/stages/adjuster_cons/methods.interpolation.bl',
              'sha256': 'e561e8c7cbc1194ac874866a83a7a4903d9ff2318f25d303579ade0d553f8bb3',
              'source': 'stages/adjuster_cons/methods.interpolation.bl'}],
 'settings': [{'path': 'applications/durables/declaration/settings/durables.yml',
               'sha256': 'e176ae673908bfc8331b68a7aa671b1f7bf15bba445ce83e61b2e7d155e62e42',
               'source': 'settings/durables'},
              {'bound': False, 'names': [], 'slot': 'fill'}]}
```

An elaborated stage occurrence holds the stage as its file declares it: it holds no method, and it declares its parameters and holds no value for them. The `set` column of `par` is filled from the declarations and the `value` column reads `unbound`:

```python
adjuster = elaborated["periods"][0]["stages"]["adjuster_cons"]
print(repr(adjuster))
print(adjuster.par)
```

```text
Stage('adjuster_cons', declared)
name  set       value    describes
β     (0, 1)    unbound  discount factor
α     (0, 1)    unbound  weight of consumption in utility
γ_c   (1, inf)  unbound  curvature of utility from consumption
γ_h   (1, inf)  unbound  curvature of utility from housing services
κ     ℝ₊₊       unbound  housing services per unit of the housing stock
τ     ℝ₊₊       unbound  cost of adjusting housing, per unit of housing bought
```

Each trellis verb takes the elaborated trellis and the syntactic trellis and returns a new trellis, in which each `Stage` holds one level more. `changed_positions(before, after)` lists the positions at which two trellises differ ([The trellis factory](API/factory/trellis-factory.md) §5). Each verb takes its step at all seven stage occurrences of the three periods, and a verb applied again with the same sources changes none:

```python
def changed(before, after):
    """The count of positions at which two trellises differ, of the count of positions."""
    return f"{len(changed_positions(before, after))} of {sum(len(period['stages']) for period in after['periods'])} positions changed"

calibrated = calibrate_trellis(elaborated, three)
methodized = methodize_trellis(calibrated, three)
specified = configure_trellis(methodized, three)
for verb, before, after in (("calibrate_trellis", elaborated, calibrated), ("methodize_trellis", calibrated, methodized),
                            ("configure_trellis", methodized, specified)):
    print(f"{verb}: {changed(before, after)}; the adjuster is now {after['periods'][0]['stages']['adjuster_cons']!r}")
print("calibrate_trellis again:", changed(specified, calibrate_trellis(specified, three)))
```

```text
calibrate_trellis: 7 of 7 positions changed; the adjuster is now Stage('adjuster_cons', parameterized)
methodize_trellis: 7 of 7 positions changed; the adjuster is now Stage('adjuster_cons', methodized)
configure_trellis: 7 of 7 positions changed; the adjuster is now Stage('adjuster_cons', settingized)
calibrate_trellis again: 0 of 7 positions changed
```

After the three trellis verbs, `par` shows each parameter's value, `methods` the method bound at each task, and the bequest of the terminal period, a stage like the others, shows its seven values:

```python
adjuster = model["periods"][0]["stages"]["adjuster_cons"]
print(adjuster.par)
print()
print(adjuster.methods)
print()
print(model["periods"][0]["stages"]["bequest"].par)
```

```text
name  set       value  describes
β     (0, 1)    0.945  discount factor
α     (0, 1)    0.7    weight of consumption in utility
γ_c   (1, inf)  3.5    curvature of utility from consumption
γ_h   (1, inf)  1.5    curvature of utility from housing services
κ     ℝ₊₊       0.06   housing services per unit of the housing stock
τ     ℝ₊₊       0.12   cost of adjusting housing, per unit of housing bought

cntn_to_dcsn.evaluate[V]        !Linear(extrapolate=extrap_policy, clamp_factor=clamp_max_factor)   !Cartesian(m=(w_min, w_max, n_w))   "dcsmm:interp_as_3"
cntn_to_dcsn.evaluate[D_{m}V]   !Linear(extrapolate=extrap_policy, clamp_factor=clamp_max_factor)   !Cartesian(m=(w_min, w_max, n_w))   "dcsmm:interp_as_3"
policy                          !egm(spacing=grid_phi, savings_floor=b, roots_per_housing_point=egm_n, root_scan_step=root_eps, upper_envelope=adj_upper_envelope, jump_threshold=m_bar, lookback=fues_lb, eps_d=fues_eps_d, eps_sep=fues_eps_sep, eps_fwd_back=fues_eps_fwd_back, parallel_guard=fues_parallel_guard, include_intersections=adj_include_intersections, no_double_jumps=adj_no_double_jumps, single_intersection=adj_single_intersection, disable_jump_checks=adj_disable_jump_checks, correct_jumps=correct_jumps, search_sections=n_sections)   !Cartesian(a_nxt_adj=(a_min, a_max, n_a), h_nxt_adj=(h_min, h_max, n_h))   "fues-durables:make_adjuster_ops"

name  set       value   describes
θ     ℝ₊₊       1.3498  weight of the bequest in utility
K     ℝ₊₊       1.3     shift of the bequest utility
α     (0, 1)    0.7     weight of consumption in utility
γ_c   (1, inf)  3.5     curvature of utility from consumption
R     ℝ₊₊       1.045   gross return on financial assets
R_H   ℝ₊₊       1.0     gross return on housing, received when the house is sold
δ     [0, 1)    0.0     depreciation rate of housing
```

A **fill** is given to `load_recipe`, which returns a fresh syntactic trellis from the registry with the fill in its slot. The specified trellis holds its layers, so the filled trellis is bound by `respecify_trellis(model, three, filled)`, where `three` is the syntactic trellis from which `model` was made. The fill changes the source lists of every record, so the call makes every stage occurrence anew and `changed_positions` names all seven positions; the values change at the six stage occurrences that declare β and `n_a`, and the bequest keeps its values. The earlier trellis keeps its values, and in the calibration source list of the new version's provenance the slot's entry is marked bound, with the fill's name that the stage declares in that kind:

```python
filled = latest(load_recipe(registry, recipe, fill={"calibration": {"β": 0.93}, "settings": {"n_a": 500}}), 3)
model_b = respecify_trellis(model, three, filled)
print("respecify_trellis:", changed(model, model_b), "; the bequest's bindings kept:",
      model_b["periods"][0]["stages"]["bequest"].bindings == model["periods"][0]["stages"]["bequest"].bindings)
adjuster_b = model_b["periods"][0]["stages"]["adjuster_cons"]
print("before the fill: β", adjuster.par["β"].value, "  n_a", adjuster.settings["n_a"].value)
print("after the fill:  β", adjuster_b.par["β"].value, "  n_a", adjuster_b.settings["n_a"].value)
pprint([dict(entry) for entry in adjuster_b.provenance["source_lists"]["calibration"]])
```

```text
respecify_trellis: 7 of 7 positions changed ; the bequest's bindings kept: True
before the fill: β 0.945   n_a 300
after the fill:  β 0.93   n_a 500
[{'path': 'applications/durables/declaration/calibration/durables.yml',
  'sha256': 'cbe754ceb5e8b38baf73268699c7e1f0f912aeecc62c0747cbfa628e442c5fea',
  'source': 'calibration/durables'},
 {'bound': True, 'names': ('β',), 'slot': 'fill'}]
```

A change of methods names other files in a stage's methods list (§3.3). The adjuster's folder holds an alternative addition, `methods.adjuster_method.bl`, the nested method of the paper, which the paper calls value function iteration: [`!valuemax`](reference/methods.md#valuemax), with the routine of the replication code as its handler, on the adjuster's backward decision builder `cntn_to_dcsn`. It replaces `methods.interpolation.bl` in the recipe. The whole builder's handler then covers the value and its derivative. `methodize_trellis` reads the methods files of a record with the stage text, so the change is a change of the record: `specify_trellis(chosen, model)` takes from `model` the construction of each stage text, constructs the adjuster's stage text with its two methods files, and makes every level anew. `methodize_trellis` given `chosen` refuses the specified trellis, since the adjuster holds its methods and each layer is bound once. A second recipe would write `methods: {all: [stages/adjuster_cons/methods.bl, stages/adjuster_cons/methods.adjuster_method.bl]}` in the adjuster's entry; the registry holds none, so the listing makes the same change in the syntactic trellis, where every adjustment is made (§1), by changing the second file in the adjuster's methods list at each period:

```python
from pathlib import Path

second = f"{registry}/stages/adjuster_cons/methods.adjuster_method.bl"
chosen = latest(load_recipe(registry, recipe), 3)
for period in chosen["periods"]:
    period["stages"]["adjuster_cons"]["methods"][1] = {
        "text": Path(second).read_text(encoding="utf-8"), "origin": second}
switched = specify_trellis(chosen, model)
print(changed_positions(model, switched))
print(switched["periods"][0]["stages"]["adjuster_cons"].methods["cntn_to_dcsn"])
```

```text
[(0, 'adjuster_cons'), (1, 'adjuster_cons'), (2, 'adjuster_cons')]
!valuemax   "fues-durables:make_adjuster_vfi"
```

`changed_positions(model, switched)` names the adjuster's positions and no other, and the adjuster's decision builder now carries `!valuemax` with its handler beside the endogenous grid method on its policy builder.

A fill key that no receiving stage declares and no `registry` block admits is refused under the rule `fill-names-nothing`. The refusal names the slot, the key, the receiving stages with the names they declare, and what may be written; here `beta` is written for β. This listing prints the rule alone, so its result remains short:

```python
try:
    load_recipe(registry, recipe, fill={"calibration": {"beta": 0.93}})
except FactoryError as refusal:
    print(refusal.rule)
```

```text
fill-names-nothing
```

A **sweep** is one expression over a family of fills. Each fill gives a syntactic trellis, from which `respecify_trellis` makes the specified trellis anew. An estimation is the same expression inside its criterion function:

```python
for beta in (0.93, 0.945, 0.96):
    swept = respecify_trellis(model, three, latest(load_recipe(registry, recipe, fill={"calibration": {"β": beta}}), 3))
    print(f"β = {beta}: β read back:", swept["periods"][0]["stages"]["adjuster_cons"].par["β"].value)
```

```text
β = 0.93: β read back: 0.93
β = 0.945: β read back: 0.945
β = 0.96: β read back: 0.96
```

<a id="6-what-a-change-makes-anew"></a>

## 6 Effects of a change

| The economist changes | Made anew | Kept |
|---|---|---|
| a calibration file, or a fill of parameters | by `respecify_trellis`: the stage occurrences whose records changed, a fill changing every record whose source list names its slot, and, in the same period, the stage occurrences that declare a changed name too, since the stages of a period share the parameters they declare under one name | the graphs; their methods and settings; every earlier version, and whatever was compiled from it |
| a settings file, or a fill of settings | by `respecify_trellis`: the stage occurrences whose records changed | the graphs; their calibration and methods |
| a methods file, or the selection a methods list names | by `respecify_trellis`, or by `specify_trellis(syntactic, model)`: the stage occurrences whose methods files changed, their union with the stage text constructed anew | with `respecify_trellis`, every other stage occurrence; with `specify_trellis`, the construction of every other stage text |
| a stage file | by `respecify_trellis`, or by `specify_trellis(syntactic, model)`: the stage occurrences of that file, the digest in the record detecting the change | with `respecify_trellis`, every other stage occurrence; with `specify_trellis`, the construction of every other stage text |
| the period template or the trellis file | by `load_recipe`: the shape of the trellis and the positions | the stage occurrences whose record is unchanged |

A fill given to `load_recipe` produces a fresh syntactic trellis from the recipe's source lists and the new fill. An application may also supply calibration by editing an occurrence's record. Apply any such edit to the fresh record before binding it, and record the source in its provenance. Only a changed stage text is constructed again: `elaborate_trellis`, `specify_trellis` and `respecify_trellis` take from the trellis given the construction of each stage text, and of each union with methods files, that it holds. Every stage occurrence is its own object; two stage occurrences with equal mappings have equal bindings and graphs and are distinct objects. Within a period, stages that declare the same parameter name share the meaning and value of that parameter, while their variable names remain local. The earlier trellis is untouched. Parameterization and settingization change no graph: the semgraphs of the parameterized level equal those of the declared level, and those of the settingized level equal those of the methodized level. The trellis that a verb returns holds no supplied result, and the trellis given to the verb keeps its results ([Solutions at the perches](11-solutions-at-the-perches.md) §5.1). What a change does to a numerical representation belongs to realization and is not decided here.

### 6.1 Many draws on many cores

An estimation solves the model once for each draw of its parameters, often on many cores at once. The specified trellis is built once, by one of the routes of §4, and each draw makes it anew from the draw's syntactic trellis with `respecify_trellis`, as the sweep of §5 does; no stage text is constructed again. On the durables trellis of fifty-one periods and one hundred and fifty-four stage occurrences, measured in one process on an Apple machine, the build takes about 2 s and each draw about 2 s.

On one node, the trellis is built in a parent process, which asks it once for what every draw asks, by one draw of its own, then calls `gc.freeze()` and only then starts its workers by `fork`, the operating system's call that starts a process as a copy of the running one. Each worker holds the parent's trellis and builds nothing. `gc.freeze()` sets every object that exists when it is called aside from Python's garbage collector, which otherwise traverses the whole trellis at each full collection, and it keeps a worker's collections from writing to the memory the worker shares with the parent. The listing runs the pattern on the three periods of §4, with two workers and three draws; it asks for `fork` by name, since not every platform starts a worker that way by default:

```python
import gc
import multiprocessing
import pickle

def draw(beta):
    """One draw of an estimation: the specified trellis made anew under the draw's β, as the sweep
    of §5 makes it. A solver would read the drawn trellis here."""
    drawn = respecify_trellis(model, three, latest(load_recipe(registry, recipe, fill={"calibration": {"β": beta}}), 3))
    return f"β = {beta}: β read back {drawn['periods'][0]['stages']['adjuster_cons'].par['β'].value}"

def work(betas):
    """One worker's share of the draws. It builds nothing, since it holds the parent's trellis."""
    for beta in betas:
        results.put(draw(beta))

draw(0.94)                        # the first draw, made once in the parent
gc.collect()
gc.freeze()                       # every object built so far set aside from the garbage collector
fork = multiprocessing.get_context("fork")
results = fork.Queue()
workers = [fork.Process(target=work, args=(betas,)) for betas in ([0.93, 0.95], [0.96])]
for worker in workers:
    worker.start()
print("\n".join(sorted(results.get() for _ in range(3))))
for worker in workers:
    worker.join()

sent = pickle.dumps(model)        # what one rank sends the others under MPI
print("the trellis read back by the standard pickle equals it:", pickle.loads(sent) == model)
```

```text
β = 0.93: β read back 0.93
β = 0.95: β read back 0.95
β = 0.96: β read back 0.96
the trellis read back by the standard pickle equals it: True
```

Across nodes, the processes of a job that uses MPI, the message-passing standard of cluster computing, are started separately, one per core, and none is a copy of another. One rank, as such a process is called, builds the trellis and sends it to the others, with mpi4py `model = comm.bcast(model if comm.rank == 0 else None, root=0)`, which writes and reads it with Python's standard `pickle`, as the last lines of the listing do ([The stage](API/stage/01-the-stage.md) §5). The durables trellis pickles to about 20 MB, written in about 0.7 s and read by each rank in about 0.9 s, against about 2 s to build it. A trellis read in this way keeps none of the answers its stage occurrences had computed, so each rank asks it once for them, as the parent does on one node, and calls `gc.freeze()` once it holds the trellis.

<a id="7-the-order-of-a-period-from-its-fields"></a>

## 7 Stage order within a period

Connections between stage inputs and outputs determine the order within a period; the order of the template's list does not. When a trellis is elaborated, or a period of elaborated stages is accreted, the selected connections determine its joins. Each variable belongs to its stage occurrence. An authored connector selects eligible continuation and arrival state coordinates before automatic matching; where either bare endpoint names several eligible declarations, its stage key qualifies it. An unclaimed equal-name pair is selected only where its declared sets are compatible and it is the unique globally consistent choice. A continuation output that no join within the period reads is an output of that period and may be paired with the next period's arrival through the indexed inter-period connector. A complete route also needs the ordered state coordinates, joint forward law and variables sent backward to agree ([Periods](06-period.md) §2). The computation order follows from selected joins, and stages that depend on none of each other are computable together.

The [connection report](../wiki/connector.md) shows authored and inferred pairs, candidates left unresolved, compatibility diagnostics and routes whose complete interfaces of states and of variables sent backward are established. It names an authored endpoint that names no eligible use or several, and a pair whose compatibility is not established. A malformed connector entry, a continuation use claimed twice by authored entries or a selected cycle is refused. The report and the period drawing read the same selection; neither invents a second joining rule. A selected pair alone does not certify an economically complete route.

The forward order, the backward order and the stages computable together are functions over the joins, and no graph of the period is stored. `bellman.period.diagram_period(trellis, h)` makes the drawing of `periods[h]` on request, in the format of a graph's `diagram()`: one box per stage, labeled by its key, standing in the forward order from left to right; one arrow per selected join, labeled by its pair of names; and one unlabeled arrow to a plain label for each continuation variable that no stage of the period takes. `bellman.trellis.diagram_trellis(trellis, periods=None)` shows the periods of an elaborated trellis, all of them or those whose indices `periods` lists, each as `diagram_period` shows it inside a frame labeled by its position `h`; the terminal period stands at the right, so that economic time runs from left to right and the backward computation from right to left, as the drawing's title states; and every inter-period connector between two of those periods is shown as wires from the continuation outputs that leave `periods[h + 1]` to the arrival inputs of `periods[h]`, each labeled with the connector's index and its pair of names. Both calls return a drawing that a notebook displays, built from the dictionary and stored nowhere. The drawing of the three latest periods of the two-stage durables trellis, made by `diagram_trellis(model, periods=[0, 1, 2])`:

![The drawing of the three latest periods of the two-stage durables trellis, made by diagram_trellis](figures/draw-trellis-durables-two-stage.svg)

Each frame holds a box for the keeper and a box for the adjuster with their continuation outputs shown as outputs of the period, in the terminal frame the six arrows run instead into the bequest's box, labeled `a_nxt_kp → a_bq`, `h_nxt_kp → h_bq`, `z_nxt_kp → z_bq` and likewise for the adjuster, and no wire joins one frame to another, since this trellis file writes no inter-period connector. A trellis of one stage over three periods, whose trellis file writes the connector `{a: k}` once to stand for every adjacent pair, shows the inter-period connectors:

![Three periods of a one-stage trellis, the connector a to k shown between each adjacent pair](figures/draw-trellis-smallest-registry-three-periods.svg)

Each wire runs from the continuation variable `a` of the earlier period to the arrival input `k` of the later one and is labeled with its index, `inter_connectors[1]` between `periods[2]` and `periods[1]` and `inter_connectors[0]` between `periods[1]` and `periods[0]`.
