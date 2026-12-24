<template>
  <div class="bl-class-tables" :class="{ 'bl-stale': disabled, 'bl-notes-shown': show_notes }">
    <datalist id="bl-class-sets">
      <option v-for="name in completions" :key="name" :value="name"></option>
    </datalist>
    <section v-for="perch in perches" :key="perch" class="bl-class-perch" :data-perch="perch">
      <h4 class="bl-class-perch-name" :title="textsOf(perch).hover"><span
          class="bl-class-sign">{{ textsOf(perch).sign + ' ' }}</span><span
          class="bl-class-perch-word">{{ textsOf(perch).word }}</span></h4>
      <div v-for="group in groupsAt(perch)" :key="group.key" class="bl-class-group"
           :data-group="group.key">
        <h5 v-if="group.heading" class="bl-class-branch bl-code-small">{{ group.heading }}</h5>
        <div class="bl-class-scroll">
          <table class="bl-class-table">
            <thead>
              <tr>
                <th v-for="(head, index) in heads" :key="head.word" :title="head.hover"
                    :data-names="show_notes && index === 0 ? names : null">{{ head.word }}</th>
                <template v-if="show_notes">
                  <th></th>
                  <th class="bl-note-column" title="The note the stage file writes for the field.">Note</th>
                </template>
              </tr>
            </thead>
            <tbody class="bl-code-small">
              <tr v-for="row in group.rows" :key="row.identity"
                  :class="['bl-class-row', {
                    'bl-selected': row.identity === selected,
                    'bl-refusal-mark': refusalOf(row) !== null,
                  }]"
                  :data-identity="row.identity" :title="refusalOf(row)">
                <td>
                  <button v-if="row.linked" class="bl-class-field" :data-line="row.line || null"
                          :aria-description="describedAs(row)"
                          :title="noted(row) ? null : hoverOf(row, row.field)" :disabled="disabled"
                          @mouseenter="restOn(row, $event)" @mouseleave="leave"
                          @focus="focusOn(row, $event)" @blur="leave"
                          @click="select_field({ identity: row.identity, line: row.line })">{{
                    row.field
                  }}</button>
                  <span v-else class="bl-class-field" :data-line="row.line || null"
                        :aria-description="noted(row) ? describedAs(row) : null"
                        :title="noted(row) ? null : hoverOf(row, row.field)"
                        @mouseenter="restOn(row, $event)" @mouseleave="leave">{{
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
                <template v-if="show_notes">
                  <td></td>
                  <td class="bl-note-column" v-html="noted(row) ? rendered(row.describes) : ''"
                      @mouseenter="restOn(row, $event)" @mouseleave="leave"></td>
                </template>
              </tr>
            </tbody>
            <tfoot v-if="group.roles.length" class="bl-code-small">
              <tr class="bl-add-field" :class="{ 'bl-refusal-mark': marks(group, 'add', null) }">
                <td>
                  <input data-entry="field" placeholder="New field" :disabled="disabled"
                         @keydown.enter="addField(group, $event)"
                         @keydown.esc="emptyAddRow($event)" @keydown.tab="expand($event)" />
                </td>
                <td>
                  <input data-entry="set" placeholder="Set" list="bl-class-sets"
                         :disabled="disabled" @keydown.enter="addField(group, $event)"
                         @keydown.esc="emptyAddRow($event)" @keydown.tab="expand($event)" />
                </td>
                <td>
                  <select data-entry="role" :disabled="disabled" @keydown.esc="emptyAddRow($event)">
                    <option v-for="word in group.roles" :key="word" :value="word">{{ word }}</option>
                  </select>
                </td>
                <td>
                  <vscode-toolbar-button class="bl-add-button" icon="add" title="Add field"
                                         :label="textsOf(group.perch).add"
                                         :aria-disabled="disabled ? 'true' : null"
                                         @click="disabled || addField(group, $event)"
                  ></vscode-toolbar-button>
                </td>
                <td v-if="show_notes" class="bl-note-column"></td>
              </tr>
            </tfoot>
          </table>
        </div>
        <p v-if="note && note.group === group.key" class="bl-class-note">{{ note.sentence }}</p>
      </div>
    </section>
    <div v-if="band" ref="band" role="tooltip"
         :class="['bl-row-note', { 'bl-row-note-long': band.long, 'bl-selected': band.identity === selected }]"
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
// group a table headed `Field`, `Set` and `Role`, each
// head with its hover, of its rows whose last row is the box `add field`:
// its entries `New field` and `Set` and its role select in the table's
// three columns, and `+`, the icon button of VSCode Elements that draws
// the Codicon `add` (design pass 8 §3), its hover `Add field` and its
// accessible name `Add field at arrival`, in a fourth cell at the row's
// end (unit L, L-D21; design pass 6 §3.6), which does not act while the
// tables are dimmed; Enter in an entry adds the field as `+` does, and
// Escape empties the box. The rows and the box are set in Code small, the
// file's words (design pass 8 §5.1). A role's hover is the role
// in words, `Marginal value` (§3.7). A
// row's field is a button whose click, or Enter, moves the editor to the
// header that first lists the field and selects the field's box where an
// initial diagram is shown; its accessible description is that line,
// `line 17`, since the table has no line column (spec 0.4 §5.5; unit R,
// review 13, R-D23). The field is text, linking to
// nothing, where the last construction holds no box of it (unit R, R-D57;
// amendment 02 ruling 8). The row of a field a refusal names is marked as
// refused, the refusal's sentence its hover (R-D57; ruling 7). The set
// column is as wide as the group's widest set as the browser draws it,
// which a set cell carries as `data-set` for brand.css to measure, the role
// column as wide as its widest role, which a role cell carries as
// `data-role` (design pass 6 §3.5), and a name or a set wider than its
// column is cut, its hover the whole text (unit L, L-D4 and L-D21).
//
// The notes of the fields (model interface dev-spec 0.15, rules B and C).
// While `Notes` is pressed, each table holds after the column of `+` the
// column `Note`, whose cell prints the entries of the row's note joined by
// ` · ` on one line, rendered by the editor's renderer of a note's preview,
// `notePreview`, a displayed formula typeset inline, and cut with an
// ellipsis where it is wider than the column; the head of each table's name
// column carries every name of the tab as `data-names`, for brand.css to
// make the name column as wide in every table. While `Notes` is released,
// the pointer resting `rest` ms on a name whose row has a note opens the
// band, one element of the component outside the tables' scroll boxes,
// which prints the name whole where it stood and the note from the left
// edge of the second column; the band opens `moment` ms after the pointer
// reaches another such name within `crossing` ms of leaving a name whose
// band stood, and with no rest on a name whose focus shows its ring. While
// `Notes` is pressed, a band opens only on a row whose note the column
// cuts, from the name or from the note. No band opens on a row a refusal
// names, while the tables are dimmed, on a row whose set or role holds the
// focus, or on a name without a note, which keeps its hover. The band
// closes when the pointer leaves, on a press, on Escape, on a scroll, on a
// resize and when Python sends new groups; after a scroll the rest starts
// again for the name under the pointer. A name with a note carries no
// hover, and its accessible description is its line, then the note.
//
// Properties, each set from Python:
//   groups        the groups of model.classification, each {perch, branch,
//                 key, heading, roles, rows}, the heading null for a table
//                 of one group, a row {identity, field, set, role, line,
//                 editable, linked, describes}, `linked` true where the last
//                 construction holds the field's box, `describes` the
//                 entries of the field's note, none where it has none
//   perch_texts   the texts of each perch's section, by its perch word:
//                 {sign, word, hover, add}, the sign and the word of its
//                 title, `≺` and `Arrival` for `arvl`, the title's hover
//                 and the accessible name of its `+`, `Add field at
//                 arrival`
//   role_choices  the words a role cell offers
//   role_hovers   the hover of each role word, `Marginal value` for
//                 `!mrgnvl`
//   completions   the sets a set cell offers: the file's, then the
//                 primitive sets
//   shortcuts     the Unicode shortcuts, prefix to body, which Tab expands in
//                 a set cell by the editor bundle's expandShortcut
//   disabled      true while the last text the editor sent does not parse,
//                 the tables being those of the last text that parsed: the
//                 tables are dimmed and no cell, field's button or box acts
//   note          {group, sentence}: the sentence of a change written,
//                 under its group
//   refused       {group, kind, identity}: the change refused, whose cell
//                 (`set` or `role`, the row of `identity`) or box (`add`,
//                 its entries) the group draws in the refusal's color while
//                 the refusal stands; its sentence stands in the list under
//                 the error mark
//   selected      the selected initial-diagram node's identity, or null
//   named         {identity: sentence}: the fields a refusal of the open
//                 file names, each with the refusal's sentence, whose rows
//                 the tables mark while the refusal stands
//   show_notes    true while the toggle `Notes` is pressed
// Events, each a call of a Python function:
//   select_field({identity, line})                           a field's button
//   change({kind: "set" | "role", group, identity, value})   a cell, on Enter
//                                                            or a choice
//   change({kind: "add", group, perch, branch, field, set, role})
//                                                            the box's button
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
  data() {
    return { band: null };
  },
  computed: {
    // the perches of the groups, in the order of the groups
    perches() {
      return [...new Set((this.groups || []).map((group) => group.perch))];
    },
    // every name of the tab's tables, one to a line, which the head of each
    // name column carries for brand.css to measure (rule B4)
    names() {
      const fields = (this.groups || []).flatMap((group) => group.rows.map((row) => row.field));
      return [...new Set(fields)].join("\n");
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
        { word: "Field", hover: "The field's name, as the stage file writes it." },
        { word: "Set", hover: "The set in which the field takes its values." },
        { word: "Role", hover: "Whether the field is a state, a control or a value." },
      ];
    },
  },
  watch: {
    // new groups from Python close the band (rule C3) and end the rest of
    // the pointer on a row they replace; the toggle `Notes` and the tables
    // dimmed close the band
    groups() {
      this.over = null;
      this.close();
    },
    show_notes() {
      this.close();
    },
    disabled() {
      this.close();
    },
  },
  mounted() {
    // a press, Escape, a scroll anywhere and a resize close the band, each
    // read in the capture phase of the browser's window (rule C3); after a
    // scroll the rest starts again for the name under the pointer, which
    // the scroll may have brought there
    this.closing = () => this.close();
    this.escaped = (event) => {
      if (event.key === "Escape") this.close();
    };
    this.scrolled = () => {
      this.band = null;
      this.wait(this.$options.rest);
    };
    window.addEventListener("pointerdown", this.closing, true);
    window.addEventListener("keydown", this.escaped, true);
    window.addEventListener("scroll", this.scrolled, true);
    window.addEventListener("resize", this.closing);
    this.waiting = null;
    this.leftAt = -Infinity;
    this.over = null;
  },
  unmounted() {
    window.removeEventListener("pointerdown", this.closing, true);
    window.removeEventListener("keydown", this.escaped, true);
    window.removeEventListener("scroll", this.scrolled, true);
    window.removeEventListener("resize", this.closing);
    clearTimeout(this.waiting);
  },
  methods: {
    // Whether the row's field has a note.
    noted(row) {
      return Boolean(row.describes && row.describes.length);
    },
    // The accessible description of a row's name: its line, then the
    // entries of its note joined by ` · ` (rule C7); null for neither.
    describedAs(row) {
      const parts = [row.line ? `line ${row.line}` : null, this.noted(row) ? row.describes.join(" · ") : null];
      return parts.filter(Boolean).join(", ") || null;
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
      held.innerHTML = editor.notePreview(written.replace(/\\\[/g, "\\(").replace(/\\\]/g, "\\)"));
      const lines = Array.from(held.querySelectorAll("p"), (paragraph) => paragraph.innerHTML);
      return lines.length ? lines.join(" ") : escaped(written);
    },
    // Whether the band of the row of the cell `cell` may open: the field
    // has a note, the tables are not dimmed, no refusal names the row, its
    // set or its role does not hold the focus (rule C2), and, while `Notes`
    // is pressed, the column cuts the note (rule C1).
    opens(row, cell) {
      const line = cell.closest("tr");
      if (!this.noted(row) || this.disabled || this.refusalOf(row) !== null || !line) return false;
      const focused = document.activeElement;
      if (focused && line.contains(focused) && focused.matches("input, select")) return false;
      if (!this.show_notes) return true;
      const note = line.querySelector(".bl-note-column");
      return Boolean(note) && note.scrollWidth > note.clientWidth;
    },
    // The pointer on a row's name or note: its band opens after the rest,
    // or after `moment` ms while the pointer crosses from a name whose band
    // stood.
    restOn(row, event) {
      this.over = { row, cell: event.currentTarget };
      const crossed = this.band || performance.now() - this.leftAt < this.$options.crossing;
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
    // opened with the focus.
    focusOn(row, event) {
      const name = event.target;
      if (!name.matches(":focus-visible")) return;
      requestAnimationFrame(() => {
        if (document.activeElement === name && this.opens(row, name)) this.open(row, name);
      });
    },
    // The pointer or the focus leaving a name or a note closes the band.
    leave(event) {
      if (this.band) this.leftAt = performance.now();
      if (event.type === "mouseleave") this.over = null;
      this.close();
    },
    close() {
      clearTimeout(this.waiting);
      this.waiting = null;
      this.band = null;
    },
    // The band of the row of the cell `cell`, over the row's table and
    // --bl-class-reach beyond it on each side, from the row's top; its
    // first track runs to the left edge of the second column's text, where
    // the note starts (rule C4). Its measures are taken once it is drawn
    // (`fit`).
    open(row, cell) {
      const line = cell.closest("tr");
      if (!line || !line.isConnected) return;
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
        top: box.top,
        width: table.width + 2 * reach,
        track: edge - at.left,
        gap,
        row: box.height,
        bottom: panel.bottom,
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
    // (rules C4 to C6).
    fit() {
      const band = this.band;
      const element = this.$refs.band;
      if (!band || !element) return;
      const name = element.querySelector(".bl-row-note-name").getBoundingClientRect();
      const note = element.querySelector(".bl-row-note-text").getBoundingClientRect();
      const long = name.width > band.track - band.gap + 0.5;
      const room = Math.floor((band.bottom - band.top - 8) / 16) - (long ? 1 : 0);
      // where not one line of the note stands above the panel's lower edge,
      // no band stands (rule C5)
      if (room < 1) {
        this.band = null;
        return;
      }
      const lines = Math.min(Math.round(note.height / 16) || 1, room);
      const height = 8 + 16 * (lines + (long ? 1 : 0));
      const covered = Math.ceil(height / band.row) * band.row - height;
      const rest = Math.max(0, Math.min(covered, band.bottom - band.top - height));
      this.band = { ...band, long, lines, height, rest };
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
    // Escape in the box `add field` empties its entries and returns its
    // role select to its first role (design pass 6 §3.6).
    emptyAddRow(event) {
      const box = event.target.closest(".bl-add-field");
      for (const input of box.querySelectorAll("input")) input.value = "";
      box.querySelector("select").selectedIndex = 0;
    },
    addField(group, event) {
      const box = event.target.closest(".bl-add-field");
      const entry = (name) => box.querySelector(`[data-entry="${name}"]`).value;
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
