<template>
  <div class="bl-class-tables" :class="{ 'bl-stale': disabled }"
       :title="disabled ? $options.stale : null"
       :aria-description="disabled ? $options.stale : null">
    <datalist id="bl-class-sets">
      <option v-for="name in completions" :key="name" :value="name"></option>
    </datalist>
    <section v-for="perch in perches" :key="perch" class="bl-class-perch" :data-perch="perch">
      <h4 class="bl-class-perch-name" :title="textsOf(perch).hover"><span
          class="bl-class-sign">{{ textsOf(perch).sign + ' ' }}</span><span
          class="bl-class-perch-word">{{ textsOf(perch).word }}</span></h4>
      <div v-for="group in groupsAt(perch)" :key="group.key" class="bl-class-group"
           :data-group="group.key">
        <h5 v-if="group.heading" class="bl-class-branch bl-code-small"
            :title="group.branch === 'all branches'
              ? 'A variable added here is written into the block of every branch' : null"
        >{{ group.heading }}</h5>
        <div class="bl-class-scroll">
          <table class="bl-class-table">
            <thead>
              <tr>
                <th v-for="(head, index) in heads" :key="head.word" :title="head.hover"
                    :data-names="index === 0 ? names : null"
                    :data-set="index === 1 ? sets : null"
                    :data-role="index === 2 ? roles : null"
                    :data-placeholder="index === 0 ? $options.entry : null">{{ head.word }}</th>
                <th></th>
                <th class="bl-note-column" title="The note the stage file writes for the variable.">Note</th>
              </tr>
            </thead>
            <tbody class="bl-code-small">
              <tr v-for="row in group.rows" :key="row.identity"
                  :class="['bl-class-row', {
                    'bl-selected': row.identity === selected,
                    'bl-refusal-mark': refusalOf(row) !== null,
                  }]"
                  :data-identity="row.identity"
                  @mouseleave="leave">
                <td :title="refusalOf(row)">
                  <button v-if="row.linked" class="bl-class-field" :data-line="row.line || null"
                          :aria-description="describedAs(row)"
                          :title="noted(row) ? null : hoverOf(row, row.field)" :disabled="disabled"
                          @mouseenter="restOn(row, $event)"
                          @focus="focusOn(row, $event)" @blur="leave"
                          @click="select_field({ identity: row.identity, line: row.line })">{{
                    row.field
                  }}</button>
                  <span v-else class="bl-class-field" :data-line="row.line || null"
                        :role="noted(row) ? 'term' : null"
                        :aria-label="noted(row) ? row.field : null"
                        :aria-description="noted(row) ? describedAs(row) : null"
                        :title="noted(row) ? null : hoverOf(row, row.field)"
                        :tabindex="noted(row) ? 0 : null"
                        @mouseenter="restOn(row, $event)"
                        @focus="focusOn(row, $event)" @blur="leave">{{
                    row.field
                  }}</span>
                </td>
                <td :data-set="row.set">
                  <input class="bl-class-set" list="bl-class-sets" :value="row.set"
                         :title="hoverOf(row, row.set)"
                         :class="{ 'bl-refusal-mark': marks(group, 'set', row) }"
                         :disabled="disabled || !row.editable"
                         @keydown.enter="commitSet(group, row, $event)"
                         @keydown.esc="$event.target.value = row.set"
                         @keydown.tab="expand($event)" />
                </td>
                <td :data-role="row.role">
                  <select class="bl-class-role" :disabled="disabled || !row.editable"
                          :title="hoverOf(row, (role_hovers || {})[row.role])"
                          :class="{ 'bl-refusal-mark': marks(group, 'role', row) }"
                          @change="commitRole(group, row, $event)">
                    <option v-for="word in role_choices" :key="word" :value="word"
                            :selected="word === row.role">{{ word }}</option>
                  </select>
                </td>
                <td></td>
                <td class="bl-note-column" v-html="noted(row) ? rendered(row.describes) : ''"
                    @mouseenter="restOn(row, $event)"></td>
              </tr>
            </tbody>
            <tfoot v-if="group.roles.length" class="bl-code-small">
              <tr class="bl-add-field" :class="{ 'bl-refusal-mark': marks(group, 'add', null) }">
                <td>
                  <input data-entry="field" :placeholder="$options.entry" :disabled="disabled"
                         @input="entryChanged(group)" @keydown.enter="addField(group, $event)"
                         @keydown.esc="emptyAddRow($event)" @keydown.tab="expand($event)" />
                </td>
                <td>
                  <input data-entry="set" placeholder="Set" list="bl-class-sets"
                         :disabled="disabled" @input="entryChanged(group)"
                         @keydown.enter="addField(group, $event)"
                         @keydown.esc="emptyAddRow($event)" @keydown.tab="expand($event)" />
                </td>
                <td>
                  <select data-entry="role" :disabled="disabled" @change="entryChanged(group)"
                          @keydown.esc="emptyAddRow($event)">
                    <option v-for="word in group.roles" :key="word" :value="word">{{ word }}</option>
                  </select>
                </td>
                <td>
                  <vscode-toolbar-button class="bl-add-button" icon="add" title="Add variable"
                                         :label="textsOf(group.perch).add"
                                         :aria-disabled="disabled ? 'true' : null"
                                         @click="disabled || addField(group, $event)"
                  ></vscode-toolbar-button>
                </td>
                <td class="bl-note-column"></td>
              </tr>
            </tfoot>
          </table>
        </div>
        <p v-if="note && note.group === group.key" class="bl-class-note">{{ note.sentence }}</p>
      </div>
    </section>
    <div v-if="band" ref="band" aria-hidden="true"
         :class="['bl-row-note', {
           'bl-row-note-long': band.long,
           'bl-selected': band.identity === selected,
           'bl-row-note-focused': band.focused,
         }]"
         :style="bandStyle"><span class="bl-row-note-name">{{ band.name }}</span><span
         class="bl-row-note-text" v-html="band.html"></span></div>
  </div>
</template>

<script>
// The three tables of the classification table (model interface
// specification 0.3, unit T): one section per perch, `arvl`, `dcsn`,
// `cntn`, under its title, its sign and its word with a capital, `≺
// Arrival`, `∼ Decision`, `≻ Continuation`, each with its hover (spec 0.4
// §5.5; design pass 6 §§3.1 and 3.7, AAS, L-D24), each holding its groups
// (one, or one per branch and `all branches` in the continuation table of
// a branching stage, each under its heading, `cntn · d = keep`), each
// group a table headed `Variable`, `Set`, `Role`, the head of `+`'s column
// and `Note`, each
// head with its hover, of its rows whose last row is the box `add variable`:
// its entries `New variable` and `Set` and its role select in the table's
// first three columns, and `+`, the icon button of VSCode Elements that draws
// the Codicon `add` (design pass 8 §3), its hover `Add variable` and its
// accessible name `Add variable at arrival`, in the fourth cell
// (unit L, L-D21; design pass 6 §3.6), which does not act while the
// tables are dimmed; Enter in an entry adds the field as `+` does, and
// Escape empties the box. The rows and the box are set in Code small, the
// file's words (design pass 8 §5.1). A role's hover is the role
// in words, `Auxiliary` (§3.7). A
// row's field is a button whose click, or Enter, moves the editor to the
// header that first lists the field and selects the field's box where an
// initial diagram is shown; its accessible description is that line,
// `line 17`, since the table has no line column (spec 0.4 §5.5; unit R,
// review 13, R-D23). The field is text, linking to
// nothing, where the last construction holds no box of it (unit R, R-D57;
// amendment 02 ruling 8). The row of a field a refusal names is marked as
// refused, the refusal's sentence the hover of its name's cell, so that the
// row takes no long accessible name (R-D57; ruling 7). The heading of the
// group `all branches` has as its hover where an addition there is
// written. A perch none of whose groups holds a row or offers an add row
// draws no section. The set
// column is as wide as the tab's widest set as the browser draws it,
// which a set cell carries as `data-set` and the head of each set column
// carries for every set of the tab, for brand.css to measure, the role
// column as wide as the tab's widest role, which a role cell and the head
// of each role column carry as `data-role` (design pass 6 §3.5), so that
// the columns of stacked tables stand on common edges, and a set wider
// than its column is cut, its hover the whole text (unit L, L-D4 and
// L-D21).
//
// The notes of the variables (model interface dev-spec 0.15 and its
// amendment 1, rules B and C). Each table holds after the column of `+` the
// column `Note`, whose cell prints the entries of the row's note joined by
// ` · ` on one line, rendered by the editor's renderer of a note's preview,
// `notePreview`, a displayed formula typeset inline, and cut with an
// ellipsis where it is wider than the column; the head of each table's name
// column carries every name of the tab as `data-names`, and the add row's
// placeholder as `data-placeholder`, for brand.css to make the name column
// as wide in every table and wide enough for each (rule B4a). The pointer
// resting `rest` ms on the name or the note of a row whose note the column
// cuts opens the band, one element of the component outside the tables'
// scroll boxes, which prints the name whole where it stood and the note
// from the left edge of the second column; the band of another such row
// replaces a band that stands at once, where the pointer reaches its name
// or its note, and opens `moment` ms after the pointer reaches it within
// `crossing` ms of leaving a row whose band stood, and with no rest on a
// name whose focus shows its ring; the name of a row with a note takes the
// focus of the keyboard, a link or text. No band opens on a row whose note
// the column shows whole, on a row a refusal names, while the tables are
// dimmed, on a row whose set or role holds the focus, or on a name without
// a note, which keeps its hover. The band closes when the pointer leaves
// the row, in the browser's next frame, unless the band of the row the
// pointer reaches replaces it first or the focus opened it and its name
// holds the focus, and at once when the focus leaves the name, on a press,
// on Escape, on a scroll, on a resize and when Python sends new groups;
// after each of the last three the band of the name holding the focus opens
// again where its row still shows, and after a scroll the rest starts again
// for the name under the pointer. A band opened by
// the focus shows the name's ring, and stands under the table's head row. A
// name with a note carries no hover, its accessible name is the name, and
// its accessible description is its declaration line and its header line,
// one line where they are one, then the note. The band is hidden from a
// screen reader, since the name's description carries the note. While the
// tables are dimmed, their region carries as its hover and its accessible
// description the sentence `stale`.
//
// Properties, each set from Python:
//   groups        the groups of model.classification, each {perch, branch,
//                 key, heading, roles, rows}, the heading null for a table
//                 of one group, a row {identity, field, set, role, line,
//                 declared, editable, linked, describes}, `line` the line of
//                 the header that first lists the field, `declared` the line
//                 that declares it, null where none does, `linked` true
//                 where the last construction holds the field's box,
//                 `describes` the entries of the field's note, none where
//                 it has none
//   perch_texts   the texts of each perch's section, by its perch word:
//                 {sign, word, hover, add}, the sign and the word of its
//                 title, `≺` and `Arrival` for `arvl`, the title's hover
//                 and the accessible name of its `+`, `Add variable at
//                 arrival`
//   role_choices  the words a role cell offers
//   role_hovers   the hover of each role word, `Auxiliary` for `!aux`
//   completions   the sets a set cell offers: the file's, then the
//                 primitive sets
//   shortcuts     the Unicode shortcuts, prefix to body, which Tab expands in
//                 a set cell by the editor bundle's expandShortcut
//   disabled      true while the last text the editor sent does not parse,
//                 the tables being those of the last text that parsed: the
//                 tables are dimmed and no cell, field's button or box acts
//   note          {group, sentence, kind, n}: the sentence of a change
//                 written, under its group, `kind` the change's kind and `n`
//                 a number that grows with each note; a written addition
//                 empties the box `add variable` of its group
//   refused       {group, kind, identity}: the change refused, whose cell
//                 (`set` or `role`, the row of `identity`) or box (`add`,
//                 its entries) the group draws in the refusal's color while
//                 the refusal stands; its sentence stands in the list under
//                 the error mark
//   selected      the selected initial-diagram node's identity, or null
//   named         {identity: sentence}: the fields a refusal of the open
//                 file names, each with the refusal's sentence, whose rows
//                 the tables mark while the refusal stands
// Events, each a call of a Python function:
//   select_field({identity, line})                           a field's button
//   change({kind: "set" | "role", group, identity, value})   a cell, on Enter
//                                                            or a choice
//   change({kind: "add", group, perch, branch, field, set, role})
//                                                            the box's button
//   change({kind: "entry", group})                           the box's entries,
//                                                            changed while a
//                                                            refusal marks the box
module.exports = {
  // The milliseconds the pointer rests on a name before its band opens, the
  // rest of the editor's note glyph; those within which the pointer that
  // leaves a name whose band stood reaches another name; and those after
  // which the band of that name then opens, long enough for the browser to
  // report a scroll that brought the name under the pointer (model
  // interface dev-spec 0.15, rule C1).
  rest: 300,
  crossing: 100,
  moment: 32,
  // the placeholder of the add row's name entry, which the head of each
  // name column also carries for brand.css to measure (rule B4a)
  entry: "New variable",
  // the hover and the accessible description of the dimmed tables
  stale: "The tables show the last text that parsed",
  data() {
    return { band: null };
  },
  computed: {
    // the perches of the groups, in the order of the groups, each where one
    // of its groups holds a row or offers an add row: a perch the stage
    // lacks draws no section
    perches() {
      const drawn = (this.groups || []).filter((group) => group.rows.length || group.roles.length);
      return [...new Set(drawn.map((group) => group.perch))];
    },
    // every name of the tab's tables, one to a line, which the head of each
    // name column carries for brand.css to measure (rule B4a)
    names() {
      const fields = (this.groups || []).flatMap((group) => group.rows.map((row) => row.field));
      return [...new Set(fields)].join("\n");
    },
    // every set and every role of the tab's tables, one to a line, which
    // the heads of the set and the role columns carry for brand.css to
    // measure
    sets() {
      const sets = (this.groups || []).flatMap((group) => group.rows.map((row) => row.set));
      return [...new Set(sets)].join("\n");
    },
    roles() {
      const roles = (this.groups || []).flatMap((group) => group.rows.map((row) => row.role));
      return [...new Set(roles)].join("\n");
    },
    // the band's place and its measures (rules C4 to C6)
    bandStyle() {
      const band = this.band;
      return {
        left: `${band.left}px`,
        top: `${band.top}px`,
        width: `${band.width}px`,
        height: band.height === null ? null : `${band.height}px`,
        "--bl-row-note-name": `${band.track}px`,
        "--bl-row-note-lines": band.lines,
        "--bl-row-note-rest": `${band.rest}px`,
      };
    },
    // the heads of a table's columns, each with its hover (design pass 6
    // §§3.1 and 3.7)
    heads() {
      return [
        { word: "Variable", hover: "The variable's name, as the stage file writes it." },
        { word: "Set", hover: "The set in which the variable takes its values." },
        { word: "Role", hover: "Whether the variable is a state, a control, a value or an auxiliary variable." },
      ];
    },
  },
  watch: {
    // new groups from Python close the band (rule C3) and end the rest of
    // the pointer on a row they replace; the rest then starts again for the
    // name or the note under the pointer (`restAgain`); the tables dimmed
    // close the band
    groups() {
      this.over = null;
      this.close();
      this.$nextTick(() => {
        this.reopenFocused();
        this.restAgain();
      });
    },
    disabled() {
      this.close();
    },
    // A written addition empties the box `add variable` of its group, as
    // Escape does, so that a second press of `+` does not repeat it; a
    // refused addition leaves the entries as typed. Each note acts once.
    note(note) {
      if (!note || note.kind !== "add" || note.n === this.emptied) return;
      this.emptied = note.n;
      const refused = this.refused;
      if (note.refused || (refused && refused.group === note.group && refused.kind === "add")) return;
      this.$nextTick(() => {
        const group = this.$el.querySelector(`.bl-class-group[data-group="${CSS.escape(note.group)}"]`);
        const box = group && group.querySelector(".bl-add-field");
        if (box) this.emptyBox(box);
      });
    },
  },
  mounted() {
    // a press, Escape, a scroll anywhere and a resize close the band, each
    // read in the capture phase of the browser's window (rule C3); Escape
    // closes it once the key's other listeners have run, so that window.vue
    // still finds the band and leaves a wide panel open. After a scroll and
    // a resize, as after new groups, the band of a name that holds the focus
    // of the keyboard opens again (`reopenFocused`), and after a scroll the
    // rest starts again for the name under the pointer, which the scroll may
    // have brought there.
    this.closing = () => this.close();
    this.escaped = (event) => {
      if (event.key === "Escape") setTimeout(() => this.close());
    };
    this.scrolled = () => {
      this.band = null;
      this.reopenFocused();
      this.wait(this.$options.rest);
    };
    this.resized = () => {
      this.close();
      this.reopenFocused();
    };
    window.addEventListener("pointerdown", this.closing, true);
    window.addEventListener("keydown", this.escaped, true);
    window.addEventListener("scroll", this.scrolled, true);
    window.addEventListener("resize", this.resized);
    this.waiting = null;
    this.leaving = null;
    this.leftAt = -Infinity;
    this.over = null;
    this.emptied = this.note ? this.note.n : null;
    // a note that holds mathematics and is cut is marked (`markCut`) once
    // drawn, and again when the tables change width
    this.resizing = new ResizeObserver(() => this.markCut());
    this.resizing.observe(this.$el);
    if (document.fonts) document.fonts.ready.then(() => this.markCut());
    this.markCut();
  },
  updated() {
    this.markCut();
  },
  unmounted() {
    window.removeEventListener("pointerdown", this.closing, true);
    window.removeEventListener("keydown", this.escaped, true);
    window.removeEventListener("scroll", this.scrolled, true);
    window.removeEventListener("resize", this.resized);
    this.resizing.disconnect();
    clearTimeout(this.waiting);
    cancelAnimationFrame(this.leaving);
  },
  methods: {
    // Whether the row's field has a note.
    noted(row) {
      return Boolean(row.describes && row.describes.length);
    },
    // The accessible description of a row's name: its declaration line and
    // its header line, then the entries of its note joined by ` · ` (rule
    // C7), each without the stage file's escapes of a quotation mark or a
    // backslash; null for neither.
    describedAs(row) {
      const note = this.noted(row)
        ? row.describes.map((entry) => entry.replace(/\\(["\\])/g, "$1")).join(" · ")
        : null;
      // the declaration line and the header line, `lines 9, 26`, where they
      // differ, as the row Lines of Details gives them; one line otherwise
      const both = row.declared && row.line && row.declared !== row.line;
      const one = row.line || row.declared;
      const lines = both ? `lines ${row.declared}, ${row.line}` : one ? `line ${one}` : null;
      return [lines, note].filter(Boolean).join(", ") || null;
    },
    // The HTML of a note's entries joined by ` · `, as inline text: the
    // editor's renderer of a note's preview, markdown-it with no HTML of the
    // text's own, each displayed formula typeset inline, so that a row keeps
    // its 24 px (rule B2); where the editor's bundle is absent, and where
    // Markdown reads the note as a block that is no paragraph, the text as
    // written, escaped.
    rendered(entries) {
      const written = entries.join(" · ");
      const escaped = (text) => {
        const held = document.createElement("div");
        held.textContent = text;
        return held.innerHTML;
      };
      const editor = window.bellmanEditor;
      if (!editor || !editor.notePreview) return escaped(written);
      const held = document.createElement("div");
      // a note is inline text: a leading marker of a heading, a quotation
      // or a list is escaped, so that Markdown prints it as written
      const inline = written.replace(
        /^( {0,3})(#|>|[-+]|\*(?=\s)|\d{1,9}(?=[.)](?:\s|$)))/,
        (all, space, mark) => (/\d/.test(mark) ? `${space}${mark}\\` : `${space}\\${mark}`),
      );
      held.innerHTML = editor.notePreview(inline.replace(/\\\[/g, "\\(").replace(/\\\]/g, "\\)"));
      const lines = Array.from(held.querySelectorAll("p"), (paragraph) => paragraph.innerHTML);
      return lines.length ? lines.join(" ") : escaped(written);
    },
    // Each cell of the column `Note` whose note holds mathematics and is
    // wider than the column carries `bl-cut`, for brand.css to draw its
    // ellipsis over the cut end (rule B2).
    markCut() {
      for (const cell of this.$el.querySelectorAll("td.bl-note-column")) {
        const cut = Boolean(cell.querySelector(".katex")) && cell.scrollWidth > cell.clientWidth;
        cell.classList.toggle("bl-cut", cut);
      }
    },
    // Whether the band of the row of the cell `cell` may open: the variable
    // has a note, the tables are not dimmed, no refusal names the row, its
    // set or its role does not hold the focus (rule C2), and the column
    // cuts the note (rule C1).
    opens(row, cell) {
      const line = cell.closest("tr");
      if (!this.noted(row) || this.disabled || this.refusalOf(row) !== null || !line) return false;
      const focused = document.activeElement;
      if (focused && line.contains(focused) && focused.matches("input, select")) return false;
      const note = line.querySelector(".bl-note-column");
      return Boolean(note) && note.scrollWidth > note.clientWidth;
    },
    // The band of the name holding the focus of the keyboard with its ring
    // opens again in the browser's next frame, where the name still holds
    // the focus, its row shows (`shown`) and its band may open (`opens`):
    // after a scroll, a resize and new groups (rules C1 and C3).
    reopenFocused() {
      const name = document.activeElement;
      if (!name || !this.$el.contains(name) || !name.matches(".bl-class-field:focus-visible")) return;
      requestAnimationFrame(() => {
        const line = name.closest("tr");
        const identity = line && line.dataset.identity;
        const row = (this.groups || []).flatMap((group) => group.rows)
          .find((each) => String(each.identity) === identity);
        const held = row && document.activeElement === name && name.isConnected && this.shown(line);
        if (held && this.opens(row, name)) this.open(row, name, true);
      });
    },
    // After new groups the rest starts again for the name or the note under
    // the pointer, which reports no mouseenter where it has not moved.
    restAgain() {
      const cell = this.$el.querySelector("td.bl-note-column:hover, .bl-class-field:hover");
      const line = cell && cell.closest("tr");
      const row = line && (this.groups || []).flatMap((group) => group.rows)
        .find((each) => String(each.identity) === line.dataset.identity);
      if (!row) return;
      this.over = { row, cell };
      this.wait(this.$options.rest);
    },
    // Whether the row `line` shows: at least half its height stands below
    // the head row of its table and within each scroll box that holds it.
    shown(line) {
      const box = line.getBoundingClientRect();
      const head = line.closest("table").querySelector("thead th").getBoundingClientRect();
      let top = Math.max(box.top, head.bottom);
      let bottom = box.bottom;
      for (let holder = line.parentElement; holder; holder = holder.parentElement) {
        if (getComputedStyle(holder).overflowY === "visible") continue;
        const within = holder.getBoundingClientRect();
        top = Math.max(top, within.top);
        bottom = Math.min(bottom, within.bottom);
      }
      return bottom - top >= box.height / 2;
    },
    // The pointer on a row's name or note: its band replaces at once a band
    // that stands, opens after `moment` ms where the pointer left a band
    // within `crossing` ms, and after the rest otherwise.
    restOn(row, event) {
      const cell = event.currentTarget;
      this.over = { row, cell };
      if (this.band) {
        clearTimeout(this.waiting);
        this.waiting = null;
        if (this.opens(row, cell)) this.open(row, cell);
        return;
      }
      const crossed = performance.now() - this.leftAt < this.$options.crossing;
      this.wait(crossed ? this.$options.moment : this.$options.rest);
    },
    // After `delay` ms the band of the name or the note under the pointer
    // opens, where the pointer is still on it and its band may open
    // (`opens`); a wait under way ends.
    wait(delay) {
      clearTimeout(this.waiting);
      this.waiting = null;
      const over = this.over;
      if (!over || !this.opens(over.row, over.cell)) return;
      this.waiting = setTimeout(() => {
        this.waiting = null;
        const still = this.over === over && over.cell.matches(":hover");
        if (still && this.opens(over.row, over.cell)) this.open(over.row, over.cell);
      }, delay);
    },
    // A name given the focus that shows its ring opens its band with no
    // rest, in the browser's next frame: the scroll that brings the focused
    // name into view is reported before that frame, and would close a band
    // opened with the focus. The band shows the name's ring, and opens only
    // where the name's row shows (`shown`).
    focusOn(row, event) {
      const name = event.target;
      if (!name.matches(":focus-visible")) return;
      requestAnimationFrame(() => {
        const line = name.closest("tr");
        const held = document.activeElement === name && line && this.shown(line);
        if (held && this.opens(row, name)) this.open(row, name, true);
      });
    },
    // The pointer leaving a row closes its band in the browser's next frame,
    // unless the band of the row the pointer reaches replaces it first, so
    // that no frame stands without a band between the two; a band opened
    // by the focus stays while its name holds the focus. The focus leaving
    // a name closes at once the band its focus opened, and no other band.
    leave(event) {
      if (event.type === "blur" && !(this.band && this.band.focused && this.focusedName === event.target)) return;
      if (this.band) this.leftAt = performance.now();
      if (event.type === "mouseleave") this.over = null;
      const held = this.band && this.band.focused && document.activeElement === this.focusedName;
      if (event.type === "mouseleave" && held) return;
      if (event.type !== "mouseleave" || !this.band) {
        this.close();
        return;
      }
      clearTimeout(this.waiting);
      this.waiting = null;
      cancelAnimationFrame(this.leaving);
      this.leaving = requestAnimationFrame(() => this.close());
    },
    close() {
      clearTimeout(this.waiting);
      this.waiting = null;
      cancelAnimationFrame(this.leaving);
      this.leaving = null;
      this.band = null;
    },
    // The band of the row of the cell `cell`, over the row's table and
    // --bl-class-reach beyond it on each side, from the row's top or the
    // lower edge of the table's head row, whichever is lower; its first
    // track runs to the left edge of the second column's text, where the
    // note starts (rule C4). `focused` is true for a band opened by the
    // focus of the cell, a name. Its measures are taken once it is drawn
    // (`fit`).
    open(row, cell, focused = false) {
      const line = cell.closest("tr");
      if (!line || !line.isConnected) return;
      cancelAnimationFrame(this.leaving);
      this.leaving = null;
      this.focusedName = focused ? cell : null;
      // the head row's cells, not the head row, stay in view (sticky)
      const head = line.closest("table").querySelector("thead th").getBoundingClientRect();
      const table = line.closest("table").getBoundingClientRect();
      const [first, second] = line.children;
      const at = first.getBoundingClientRect();
      const box = line.getBoundingClientRect();
      const gap = parseFloat(getComputedStyle(second).paddingLeft);
      const edge = second.getBoundingClientRect().left + gap;
      const reach = parseFloat(getComputedStyle(this.$el).getPropertyValue("--bl-class-reach")) || 0;
      const panel = (this.$el.closest(".bl-classification") || this.$el).getBoundingClientRect();
      this.band = {
        name: row.field,
        html: this.rendered(row.describes),
        identity: row.identity,
        left: table.left - reach,
        top: Math.max(box.top, head.bottom),
        // never past the panel's right edge
        width: Math.min(table.width + 2 * reach, panel.right - (table.left - reach)),
        track: edge - at.left,
        gap,
        row: box.height,
        below: Math.max(box.top, head.bottom) - box.top,
        bottom: panel.bottom,
        focused,
        long: false,
        lines: 4,
        height: null,
        rest: 0,
      };
      this.$nextTick(() => this.fit());
    },
    // The band's measures once drawn: a whole name wider than its column
    // takes the first line alone; the note runs on lines of 16 px, at most
    // four, and at most as many as stand above the panel's lower edge, no
    // band standing where not one does; the ground stands 4 px around the
    // lines, and the rest of the last row it covers takes the panel's ground
    // (rules C4 to C6). The note's lines are counted from the heights its
    // text takes clamped at one to four lines (`clampedHeights`), so that no
    // line taller than 16 px is cut through its middle.
    fit() {
      const band = this.band;
      const element = this.$refs.band;
      if (!band || !element) return;
      const name = element.querySelector(".bl-row-note-name").getBoundingClientRect();
      const heights = this.clampedHeights(element.querySelector(".bl-row-note-text"));
      const long = name.width > band.track - band.gap + 0.5;
      const room = band.bottom - band.top - 8 - (long ? 16 : 0);
      // each line adds to the text's height; where not one line of the note
      // stands above the panel's lower edge, no band stands (rule C5)
      let lines = 0;
      while (lines < heights.length && heights[lines] <= room + 0.5
        && (lines === 0 || heights[lines] > heights[lines - 1] + 0.5)) lines += 1;
      if (lines < 1) {
        this.band = null;
        return;
      }
      const height = 8 + (long ? 16 : 0) + heights[lines - 1];
      // the rows it covers are counted from the row's top, which a head row
      // may hide
      const covered = Math.ceil((height + band.below) / band.row) * band.row - height - band.below;
      const rest = Math.max(0, Math.min(covered, band.bottom - band.top - height));
      this.band = { ...band, long, lines, height, rest };
    },
    // The heights of the band's note text `text` clamped at one, two, three
    // and four lines.
    clampedHeights(text) {
      const heights = [1, 2, 3, 4].map((lines) => {
        text.style.setProperty("--bl-row-note-lines", lines);
        return text.getBoundingClientRect().height;
      });
      text.style.removeProperty("--bl-row-note-lines");
      return heights;
    },
    groupsAt(perch) {
      return (this.groups || []).filter((group) => group.perch === perch);
    },
    // The texts of the perch's section, its perch word alone where Python
    // gives none.
    textsOf(perch) {
      return (this.perch_texts || {})[perch] || { sign: "", word: perch, hover: null, add: null };
    },
    // The sentence of the refusal that names the row's field, or null.
    refusalOf(row) {
      return (this.named || {})[row.identity] || null;
    },
    // The hover of a row's name, set or role, `text` (L-D4; design pass 6
    // §3.7); none where a refusal names the row, whose sentence is then
    // the hover (R-D57).
    hoverOf(row, text) {
      return this.refusalOf(row) === null && text ? text : null;
    },
    // Whether the change refused is of `kind` in `group`, at the row `row`
    // for a cell, so that the cell or the box carries the refusal's mark.
    marks(group, kind, row) {
      const refused = this.refused;
      if (!refused || refused.group !== group.key || refused.kind !== kind) return false;
      return row === null || refused.identity === row.identity;
    },
    // A set cell's text, on Enter, is written where a block header declares
    // the field; a text equal to the printed set writes nothing.
    commitSet(group, row, event) {
      const value = event.target.value.trim();
      if (value === row.set) return;
      this.change({ kind: "set", group: group.key, identity: row.identity, value });
    },
    commitRole(group, row, event) {
      this.change({ kind: "role", group: group.key, identity: row.identity, value: event.target.value });
      // the select shows the row's role, until a text holding the chosen
      // word elaborates
      event.target.value = row.role;
    },
    // A change of an entry of the box `add variable`, told to Python only
    // while a refusal marks the box, so that the refusal ends with the
    // entry it was about.
    entryChanged(group) {
      if (this.marks(group, "add", null)) this.change({ kind: "entry", group: group.key });
    },
    // Escape in the box `add variable` empties its entries and returns its
    // role select to its first role (design pass 6 §3.6).
    emptyAddRow(event) {
      this.emptyBox(event.target.closest(".bl-add-field"));
    },
    emptyBox(box) {
      for (const input of box.querySelectorAll("input")) input.value = "";
      box.querySelector("select").selectedIndex = 0;
    },
    addField(group, event) {
      const box = event.target.closest(".bl-add-field");
      const entry = (name) => box.querySelector(`[data-entry="${name}"]`).value;
      // a box whose name and set are both empty holds no addition
      if (!entry("field").trim() && !entry("set").trim()) return;
      this.change({
        kind: "add",
        group: group.key,
        perch: group.perch,
        branch: group.branch,
        field: entry("field"),
        set: entry("set"),
        role: entry("role"),
      });
    },
    // On Tab, the shortcut that ends the text before the caret is replaced
    // by its body, by the rule the code editor runs; where none ends there,
    // Tab moves on as usual.
    expand(event) {
      const input = event.target;
      const caret = input.selectionStart;
      if (!window.bellmanEditor || caret == null || caret !== input.selectionEnd) return;
      const found = window.bellmanEditor.expandShortcut(input.value.slice(0, caret), this.shortcuts || {});
      if (!found) return;
      event.preventDefault();
      input.setRangeText(found.insert, caret - found.length, caret, "end");
    },
  },
};
</script>
