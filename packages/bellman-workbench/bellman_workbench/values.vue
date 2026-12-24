<template>
  <div class="bl-values" :class="{ 'bl-stale': disabled, 'bl-notes-shown': column }" :data-tab="tab">
    <p v-if="file" class="bl-values-file" :data-path="file"
       title="the last file of this kind the recipe lists"
    >writes <span class="bl-code-small">{{ file }}</span></p>
    <p v-if="sentence" class="bl-values-sentence">{{ sentence }}</p>
    <table v-if="rows.length" class="bl-class-table bl-values-table">
      <thead>
        <tr><th v-for="word in columns" :key="word">{{ word }}</th><th v-if="column"
            class="bl-note-column" title="The note the stage file writes for the parameter."
            >Note</th></tr>
      </thead>
      <tbody class="bl-code-small">
        <tr v-for="(row, index) in rows" :key="tab + ' ' + index" class="bl-values-row"
            :data-name="row.name">
          <td class="bl-values-name">
            <button v-if="row.line" :data-path="row.file" :data-line="row.line"
                    :aria-description="describedAs(row)"
                    @mouseenter="restOn(row, $event)" @mouseleave="leave"
                    @focus="focusOn(row, $event)" @blur="leave"
                    @click="open_place({ file: row.file, line: row.line })">{{
              row.name
            }}</button>
            <span v-else-if="noted(row)" :aria-description="describedAs(row)"
                  @mouseenter="restOn(row, $event)" @mouseleave="leave">{{ row.name }}</span>
            <template v-else>{{ row.name }}</template>
          </td>
          <template v-if="tab === 'Methods'">
            <td>
              <select v-if="row.choices.length" class="bl-values-method"
                      :class="{ 'bl-refusal-mark': row.name === refused }"
                      :disabled="disabled || !file" @change="chooseTag(row, $event)">
                <option v-if="!row.choices.includes(row.value)" :value="row.value" selected
                        disabled>{{ row.value || "no method" }}</option>
                <option v-for="tag in row.choices" :key="tag" :value="tag"
                        :selected="tag === row.value">{{ tag }}</option>
              </select>
              <span v-else class="bl-values-tag">{{ row.value }}</span>
            </td>
            <td class="bl-values-detail">{{ row.detail }}</td>
          </template>
          <template v-else>
            <td class="bl-values-detail">{{ row.detail }}</td>
            <td :data-value="column ? valueOf(row) : null">
              <input class="bl-values-value" :value="valueOf(row)" :disabled="disabled || !file"
                     :class="{ 'bl-refusal-mark': row.name === refused || row.note }"
                     :title="row.note || null"
                     @keydown.enter="commitValue(row, $event)"
                     @keydown.esc="$event.target.value = valueOf(row)" />
            </td>
            <td v-if="column" class="bl-note-column"
                v-html="noted(row) ? rendered(row.describes) : ''"
                @mouseenter="restOn(row, $event)" @mouseleave="leave"></td>
          </template>
        </tr>
      </tbody>
    </table>
    <div v-if="band" ref="band" role="tooltip" :class="['bl-row-note', { 'bl-row-note-long': band.long }]"
         :style="bandStyle"><span class="bl-row-note-name">{{ band.name }}</span><span
         class="bl-row-note-text" v-html="band.html"></span></div>
  </div>
</template>

<script>
// The tabs Parameters, Settings and Methods of the BellmanType panel:
// the values and the methods of the shown
// stage at the occurrence it is bound as, read by Python through the tab's
// recipe, one row each, set in Code small, the file's words, with the file
// the tab writes named above them (design pass 8 §5.1). A
// value typed in a row of Parameters or Settings is sent on Enter, and a
// method chosen in a row of Methods at once; Python writes it, or refuses
// it in one sentence, which stands in the list under the error mark while
// the row's input or select carries the refusal's mark. A row's name is a
// button that opens the file at the line at which its value or its method
// is written, its accessible description that file and line,
// `declaration/settings/cons.yml:5`, since the tab has no line column
// (spec 0.4 §5.5; unit R, review 13, R-D23); a row that no file writes
// prints its name alone. A value typed is held in its input
// from its Enter until Python answers the write, written or refused, so
// that no table drawn from an earlier reading takes it out; the input of a
// parameter whose value the package refuses is marked, the package's
// sentence its hover (unit L, Task 16; defects 4 and 5 of the UX
// simulation). A Methods row is one method the stage binds, read from the
// package (decision S7-W1 of specification 0.7); a row that offers no
// choice shows its method as text, and a refusal of the methods stands in
// the list under the error mark.
//
// The notes of the parameters (model interface dev-spec 0.15, rules B and
// C), as classification.vue shows those of the fields. While `Notes` is
// pressed, the table of Parameters holds after `Value` the column `Note`,
// whose cell prints the entries of the row's note joined by ` · ` on one
// line, rendered by the editor's `notePreview` and cut with an ellipsis,
// the set and the value as wide as their contents. While `Notes` is
// released, the pointer resting `rest` ms on a name whose row has a note
// opens the band, which prints the name and the note over the row; it
// opens `moment` ms after the pointer reaches another such name within
// `crossing` ms, and with no rest on a name whose focus shows its ring.
// While `Notes` is
// pressed, a band opens only on a row whose note the column cuts. No band
// opens on a row whose value a refusal names, while the tab is dimmed, on
// a row whose value holds the focus, or on a name without a note. The band
// closes when the pointer leaves, on a press, on Escape, on a scroll, on a
// resize and when Python sends new rows; after a scroll the rest starts
// again for the name under the pointer. A name's accessible description is
// its file and line, then its note.
//
// Properties, each set from Python:
//   tab       the tab shown: Parameters, Settings or Methods
//   rows      one row each, {name, detail, value, choices, note, describes,
//             file, line}: `name` the parameter, the setting or the place of a
//             bound method; `detail` the set the parameter or the setting
//             is declared in, or the method the stage binds there;
//             `value` the value as the file writes it, or as
//             it was typed while its write waits, or the method word;
//             `choices` the method words the package admits at the place,
//             none for a parameter or a setting and none where a choice
//             could not be written into an addition; `note` the package's
//             refusal of a parameter's value; `describes` the entries of a
//             parameter's note, none for any other row; `file` and `line`
//             where the value or the method is written, null where no file
//             writes it
//   file      the file the tab writes, null where the recipe lists none,
//             the tab then taking no value
//   sentence  the tab's one sentence, null where none applies
//   refused   the name of the row whose write the tab last refused, whose
//             input or select carries the refusal's mark, null for none
//   answered  the ids of the last writes Python answered, written or
//             refused, whose values the inputs no longer hold
//   disabled  true while the stage the tab shows is not the one the loop
//             elaborated from the last text the editor sent: the tab is
//             dimmed and takes no value
//   show_notes  true while the toggle `Notes` is pressed
// Events, each a call of a Python function:
//   write({tab, name, shown, typed, id})   a value typed in a row, on Enter
//   choose({name, shown, tag})             a method chosen in a row of Methods
//   open_place({file, line})               a row's name, its file and line
module.exports = {
  // The milliseconds the pointer rests on a name before its band opens,
  // those within which the pointer that leaves a name whose band stood
  // reaches another name, and those after which the band of that name then
  // opens, as in classification.vue (model interface dev-spec 0.15, rule
  // C1).
  rest: 300,
  crossing: 100,
  moment: 32,
  data() {
    // the values typed and not yet answered, by the tab, the file it writes
    // and the row's name: {id, typed}; and the band shown, or null
    return { held: {}, band: null };
  },
  computed: {
    // the headings of the columns of the tab shown, each with a capital as
    // the Fields tab's (design pass 6 §3.1; AAS, L-D24)
    columns() {
      if (this.tab === "Methods") return ["Task", "Method", "Bound"];
      if (this.tab === "Settings") return ["Setting", "Set", "Value"];
      return ["Parameter", "Set", "Value"];
    },
    // whether the table holds the column `Note`: in Parameters, while
    // `Notes` is pressed (rule B1)
    column() {
      return Boolean(this.show_notes) && this.tab === "Parameters";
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
  watch: {
    // new rows from Python close the band (rule C3), and so do another tab,
    // the toggle `Notes` and the tab dimmed
    rows() {
      this.over = null;
      this.close();
    },
    tab() {
      this.over = null;
      this.close();
    },
    show_notes() {
      this.close();
    },
    disabled() {
      this.close();
    },
    // A write answered releases its value, the row then showing the value
    // as the file writes it.
    answered(ids) {
      const done = new Set(ids || []);
      const held = {};
      for (const [key, value] of Object.entries(this.held)) {
        if (!done.has(value.id)) held[key] = value;
      }
      this.held = held;
    },
  },
  methods: {
    // The key under which a row's typed value is held.
    heldKey(row) {
      return [this.tab, this.file, row.name].join(" ");
    },
    // The value a row's input shows: the text typed while its write is not
    // answered, else the row's value.
    valueOf(row) {
      const held = this.held[this.heldKey(row)];
      return held ? held.typed : row.value;
    },
    // A row's text, on Enter, is written in place of the value the input
    // shows, and held there until Python answers; a text equal to that
    // value writes nothing.
    commitValue(row, event) {
      const typed = event.target.value.trim();
      const shown = this.valueOf(row);
      if (typed === shown) return;
      const id = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2);
      this.held = { ...this.held, [this.heldKey(row)]: { id, typed } };
      this.write({ tab: this.tab, name: row.name, shown, typed, id });
    },
    chooseTag(row, event) {
      const tag = event.target.value;
      if (tag !== row.value) this.choose({ name: row.name, shown: row.value, tag });
      // the select shows the row's method until the tab reads the file again
      event.target.value = row.value;
    },
    // Whether the row has a note.
    noted(row) {
      return Boolean(row.describes && row.describes.length);
    },
    // The accessible description of a row's name: the file and the line
    // that write its value, then the entries of its note joined by ` · `
    // (rule C7); null for neither.
    describedAs(row) {
      const parts = [
        row.line ? `${row.file}:${row.line}` : null,
        this.noted(row) ? row.describes.join(" · ") : null,
      ];
      return parts.filter(Boolean).join(", ") || null;
    },
    // The HTML of a note's entries joined by ` · `, as inline text, as
    // classification.vue renders it (rule B2).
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
    // Whether the band of the row of the cell `cell` may open: the row has
    // a note, the tab is not dimmed, no refusal names the row's value, its
    // value does not hold the focus (rule C2), and, while the column `Note`
    // stands, the column cuts the note (rule C1).
    opens(row, cell) {
      const line = cell.closest("tr");
      const refused = row.name === this.refused || Boolean(row.note);
      if (!this.noted(row) || this.disabled || refused || !line) return false;
      const focused = document.activeElement;
      if (focused && line.contains(focused) && focused.matches("input, select")) return false;
      if (!this.column) return true;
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
    // The band of the row of the cell `cell`, over the table and
    // --bl-class-reach beyond it on each side, from the row's top; its
    // first track runs to the left edge of the set's text, where the note
    // starts (rule C4). Its measures are taken once it is drawn (`fit`).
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
        name: row.name,
        html: this.rendered(row.describes),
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
    // The band's measures once drawn, as classification.vue takes them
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
  },
};
</script>
