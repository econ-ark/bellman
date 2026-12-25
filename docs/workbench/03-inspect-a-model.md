---
audience: user
type: user-guide
topic: [user-interface]
---

# Inspect a model

Use the [semantic graph](../wiki/semgraph.md) to trace how a stage uses its inputs and how one stage supplies the next. Open a specific occurrence to check the parameter values and methods used at that point in the model.

## 1 Choose a stage and period

Open **Trellis** to see the model’s periods and stages together. A [trellis](../wiki/trellis.md) is a diagram of periods joined by connections. The period labels show positions, not ages; the viewer is not given terminal age. In a long model, use the period selector above the graph to restrict the view. Choose **all** to show every period again.

Double-click a stage card in the trellis, or select it and choose **Open the stage** in **Details**. This opens the stage file and its graph for that occurrence, meaning that stage at that position in the trellis. Check the path in the main bar for the recipe, period and stage.

You can also open a stage file from **Files**. If the current recipe uses it, Workbench initially shows its first occurrence. When the path offers a list of positions, choose another one to inspect its bindings. Use **Stage** for the open stage and **Trellis** to return to the period view.

## 2 Choose a graph

In the graph bar, choose **Initial** from **Graph** to see the variables declared at the three [perches](../wiki/perch.md) of a stage, along with the blocks that read and write them. A perch is a named point of the stage with its own information: arrival holds what the individual knows on entering the stage, before its shocks and choice; decision holds what is known when the choice is made; and continuation holds what is known after the stage's shocks and choice, the state passed to the next stage. In the trellis, this view opens with every stage closed. Open a stage with the chevron on its card to trace a connection between particular states.

Choose **Operator** to see the builders, which are groups of operations. With **Direction** set to **Backward**, follow continuation values through the calculations that produce earlier values. With **Forward**, follow the operations that act on probability measures. Use the chevrons on the frames to open the operations inside a builder or stage.

In a stage’s **Operator** view, the **Operative builders** switch at the foot of the graph chooses between two stages that Workbench holds for the occurrence. Switched on, it shows the builders of the methodized stage, in which the lines that a solution method of the methods file brings are the lines of their block. Switched off, as the page opens, it shows the builders of the stage as declared, which the occurrence binds with its parameter values and without its methods and settings. The switch acts wherever a methods source was bound to the stage, so not for a stage whose parameters have no values yet, and not while **Initial** is shown. [Methodization](../Bellman-Sym/04-methodization.md) §5 explains the methodized stage.

Use **Zoom in**, **Zoom out** and **Fit** at the foot of the graph. In the trellis, the button **Close all stages in every graph** beside them closes every open stage. Drag the background to pan, or use the layout button to switch between top-to-bottom and left-to-right views. With focus in the graph, use **Tab** to reach a box and **Enter** to select it. Open **Legend** in **Details** to identify the marks and layers. Where the stage graph offers **Perch overlays**, use them to see which declarations belong to each [perch](../wiki/perch.md).

## 3 Read the equations and their sources

1. Select a box and open **Details** from the main bar if the panel is folded. A builder’s signature lists its inputs and outputs. Use the source links to read the corresponding equations. With **Operative builders** on, check the method, grid, settings and [handler](../Bellman-Sym/04a-handlers.md) listed for each [task](../wiki/task.md). For example, `policy.handler : "hark:BufferStockConsumerType.solve"(CubicBool=policy_interpolation)` tells the program to read the setting `policy_interpolation` for its argument `CubicBool`. At `policy` the **Handler** row reads `hark: BufferStockConsumerType.solve (CubicBool=policy_interpolation)`. The **Settings** row gives the value, for example `policy_interpolation = 'linear'`, or `unbound` if no source supplies one. The **Handler** column in **Legend** shows both together at the task where the handler is declared. In **Initial**, select a variable's box to see its perch, set, role, such as state, control or value, and note.
2. Select a connection in the trellis to see the stages it joins, its branch where applicable, and the paired states. Follow a source link when the pairing is written in a file. Check that the states agree in economic meaning and units, as when end-of-period saving supplies the next period’s opening wealth. Widen the period selection if a route ends at a marker for a stage outside the view.
3. Under the stage editor, open **Inspector** and choose **Variables**, **Parameters**, **Settings** or **Methods**. **Variables** lists the variables declared at each perch. The column **Note** of **Variables** and of **Parameters** always shows each variable's or parameter's note, the quoted text of its declaration line. Where the column cuts a note short, rest the pointer on the name or the note to read the whole note over its row. **Notes** above the editor shows or hides the notes in the stage file's text alone. In a stage's **Initial** graph, **Details** of a selected variable also shows its note. The other tabs show the parameter values, numerical settings and attached methods for the selected occurrence. Where a row links to a source, follow it to see the file that supplies the value or method.

    A [slot](06-recipes-and-variants.md) may stand in place of the calibration of a stage with parameters. Where the recipe then gives settings or methods for the stage, **Settings** or **Methods** says that they are bound once the parameters have values. Workbench binds them once a calibration file takes the place of the slot and gives every parameter a value.

<a id="4-check-what-the-model-still-needs"></a>

## 4 Required inputs and checks

Open **Problems** at the upper right of the graph. The list separates errors from checks. **Unjoined internal entry variables** lists the arrival states, inside the model, that no connection supplies yet. **Headers to check** flags inputs listed in a backward header that no equation reads. **Entries to check** lists the entries that the checklist file `answers.yml` records for you to check. The groups of unjoined states and of entries to check are labeled **Whole model**: they include occurrences outside the current view. Follow the file and line link when one is available. Expand **More** in the status line to see the file or buffer Workbench read, the occurrence it used, and the fingerprints of its source files. A fingerprint identifies the specific text Workbench read.

Inspect the terminal period, indexed 0, in **Backward**. When you make the model numerical, supply data for each variable that the terminal stage takes in at continuation. The continuation value `V[>]` needs its representing function and any derivatives the block reads; a number sent backward, such as age or a borrowing bound, needs its own value. You supply these data; the trellis file does not store them. A bequest equation and a successfully constructed graph leave those inputs explicit. A zero terminal value is a choice you supply. [Inter-period connectors and terminal data](../Bellman-Sym/07-trellis.md#2-inter-period-connectors)
