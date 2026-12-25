---
audience: user
type: user-guide
topic: [user-interface]
---

# Edit equations and inputs

Edit a stage’s equations in its `.bl` file. Workbench reads the current text and updates the semantic graph, so you can inspect the economic consequences of a change before saving it.

## 1 Find and edit an equation

1. Open the stage file in **Files**, or double-click the stage at the period you want to inspect in **Trellis**. Once saved, the revised equation applies at every occurrence that uses the same file.
2. Select the relevant box in the stage graph, then choose its source link in **Details** to open the defining line in the editor.
3. Edit the equation in the editor. If it now reads or writes a different variable, check its declaration and the block’s header, which lists the variables the block reads or writes. [Stage equations](../Bellman-Sym/03-field-equations.md) describes the syntax.

For example, the [consumption and savings stage](../Bellman-Sym/03-field-equations.md#1-consumption-and-savings) defines saving by `a = m_d - c`, where `m_d` is cash on hand at the decision and `c` is consumption. After changing that budget equation, use **Initial** to check the variables it reads and writes, then trace where saving is used in the [model graph](03-inspect-a-model.md).

## 2 Check the graph after editing

Pause after typing to let Workbench read the new text. When the reading succeeds, the graph updates from the editor. If the text is refused, the editor marks the line and **Problems** lists the reason. When a previous graph is available, Workbench dims it and labels it **last constructed**. Use the marked source line to correct the current text.

A stage can construct in one direction and have a refused graph in the other. Check **Forward** and **Backward** when an equation affects both. Construction and binding let you inspect the equations and their supplied values and methods. Computing a numerical policy or simulating the model requires a separate step.

<a id="3-edit-field-declarations"></a>

## 3 Variable declarations

In **Inspector → Variables**, choose the table for arrival, decision, or continuation. Select a variable name to find its declaration. The column **Note** shows the note of each variable. Where a set or role is editable, enter the new set or choose a role. To add a variable, enter its name in the box labeled **New variable** and its set in **Set**, choose its role, then select **+**. In a branching stage, use the table for the branch you intend to change.

These actions edit the source in the editor. Check **Problems**, then save the file to keep the change. See [Stages](../Bellman-Sym/01-stage.md#2-declarations-and-types) §2 for the declaration rules.

## 4 Change parameter values and methods

Open the stage at the occurrence you want to change in the selected recipe or trellis file. In **Inspector**, use the relevant tab to find the source for that occurrence.

| Tab | What you can edit |
|---|---|
| **Parameters** | Enter a value in an editable row and press **Enter**. The source is a calibration file. The stage’s declaration gives the parameter’s allowed set. |
| **Settings** | Enter a value of the kind the settings file expects and press **Enter**. For example, keep an integer setting as an integer. |
| **Methods** | Choose a method from the list in the row for the [task](../wiki/task.md). Each editable row offers the methods the package admits at that task. Open the methods file in the editor to change options such as a grid. |

Workbench saves an accepted change in these rows immediately. Save or discard unsaved edits to the row’s file first. A change of methods file also requires the recipe, trellis file or period file containing the `methods` entry to have no unsaved edits. If a tab names no source, use the **Recipe** tab or edit the file that lists the stage’s sources. [Model directory layout](../Bellman-Sym/reference/model-directory-layout.md) · [Methodization](../Bellman-Sym/04-methodization.md)

A `.bl` file whose first nonblank line is `@methods:` followed by the stage name is a [methods addition](../wiki/addition.md). Workbench opens it as text and lists additions kept beside their stage files in the **Recipe** tab’s methods choices. When the recipe selects an addition, the package reads it with the stage. Matsya’s **Build declaration** sends each addition the recipe selects with the recipe's other files.

A [solution method](../Bellman-Sym/04b-solution-methods.md) may require its own equations. Workbench can select another methods file for the same task by changing the `methods` entry in the recipe, trellis file or period file. Check every occurrence that uses the entry, since the entire new file applies to each one. Other choices change only a method word, as when `!pchip` replaces `!Linear` and keeps its arguments, or add a missing method entry. A choice refused by **Methods** writes nothing. Look in **Problems** for the reason. [Bellman Workbench](../overview/07-workbench.md#2-the-two-panes) §2 gives the five cases.

The stage `natural` of `applications/buffer-stock` has three methods files beside `natural.bl`, named `methods.argmax.bl`, `methods.euler_root.bl` and `methods.egm.bl`. The folder has four trellis files and no recipe, so there is no **Recipe** tab. Open a disposable copy of the folder in Workbench.

1. In **Files**, choose `declaration/trellis.natural.baseline.yml`. Line 14 names the file for the endogenous grid method, `methods: stages/natural/methods.egm.bl`.
2. Double-click the card `natural` in **Trellis** and open **Inspector → Methods**. The row `policy` shows `!egm`.
3. Choose `!argmax` in that row. Workbench rewrites line 14 to `methods: stages/natural/methods.argmax.bl` and changes no other character of any file. The row then shows `!argmax`.
4. Choose **Operator** from **Graph** and **Backward** from **Direction**, switch on **Operative builders** at the foot of the graph, and open the builder `policy` by its chevron. The builder now holds the operations of the line `optimality`, the maximization that `natural.bl` declares, in place of those of the endogenous grid method.

Choosing `!euler_root` in the same row changes line 14 to `methods: stages/natural/methods.euler_root.bl`. Choosing `!egm` again restores the original trellis file. All three methods files remain unchanged. Workbench refuses `!explicit` because this method requires equations of its own and no methods file beside `natural.bl` gives `!explicit` at `policy`.

To trace a program, follow the source link in **Methods** and check the handler named there. With **Operative builders** on, a gear marks a task with a method or grid. Press the gear to see the task’s entries, including any settings its handler names. Follow the task’s name to the entry in the methods file. **Details** also shows the handler’s arguments at the task where the handler is declared ([Inspect a model](03-inspect-a-model.md) §3).

## 5 Undo and save

Use **Command+Z** on macOS or **Ctrl+Z** on Windows and Linux to undo an edit in the editor. If you made an unsaved change through the graph, undo it from the editor tab of a file that the change edited.

Choose **Save** to write the open editor tab. If an edit changed several files, save each tab marked **unsaved**. For a value already written through an Inspector row, restore the earlier value in its source file.
