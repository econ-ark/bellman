<template>
  <div class="bl-values" :class="{ 'bl-stale': disabled }" :data-tab="tab"
       :title="disabled ? $options.stale : null"
       :aria-description="disabled ? $options.stale : null">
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
            :data-name="row.name" @mouseleave="leave">
          <td class="bl-values-name" @mouseenter="restOn(row, $event)">
            <button v-if="row.line" :data-path="row.file" :data-line="row.line"
                    :aria-description="describedAs(row)"
                    @focus="focusOn(row, $event)" @blur="leave"
                    @click="open_place({ file: row.file, line: row.line })">{{
              row.name
            }}</button>
            <span v-else-if="noted(row)" role="term" :aria-label="row.name"
                  :aria-description="describedAs(row)" tabindex="0"
                  @focus="focusOn(row, $event)" @blur="leave">{{ row.name }}</span>
            <span v-else :title="row.name">{{ row.name }}</span>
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
            <td class="bl-values-detail" :title="row.detail || null">{{ row.detail }}</td>
            <td :data-value="column ? valueOf(row) : null">
              <input class="bl-values-value" :value="valueOf(row)" :disabled="disabled || !file"
                     :class="{ 'bl-refusal-mark': row.name === refused || row.note }"
                     :title="row.note || valueOf(row) || null"
                     @keydown.enter="commitValue(row, $event)"
                     @keydown.esc="$event.target.value = valueOf(row)" />
            </td>
            <td v-if="column" class="bl-note-column"
                v-html="noted(row) ? rendered(row.describes) : ''"
                @mouseenter="restOn(row, $event)"></td>
          </template>
        </tr>
      </tbody>
    </table>
    <div v-if="band" ref="band" aria-hidden="true"
         :class="['bl-row-note', { 'bl-row-note-long': band.long, 'bl-row-note-focused': band.focused }]"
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
// The notes of the parameters (model interface dev-spec 0.15 and its
// amendment 1, rules B and C), as classification.vue shows those of the
// variables. The table of Parameters holds after `Value` the column `Note`,
// whose cell prints the entries of the row's note joined by ` · ` on one
// line, rendered by the editor's `notePreview` and cut with an ellipsis,
// the set and the value as wide as their contents; the tables of Settings
// and Methods hold no such column. The pointer resting `rest` ms on the
// name or the note of a row whose note the column cuts opens the band,
// which prints the name and the note over the row; it replaces a band that
// stands at once, and opens `moment` ms after the pointer reaches another
// such row within `crossing` ms of leaving a band, and with no rest on a
// name whose focus shows its ring; the name of a row
// with a note takes the focus of the keyboard, a link or text. No band
// opens on a row whose note the column shows whole, on a row whose value a
// refusal names, while the tab is dimmed, on a row whose value holds the
// focus, or on a name without a note. The band closes as
// classification.vue closes it: when the pointer leaves the row, in the
// browser's next frame, unless the band of the row the pointer reaches
// replaces it first, and at once when the focus leaves the name, on a
// press, on Escape, on a scroll, on a resize and when Python sends new
// rows, and a band opened by the focus stays while its name holds the
// focus; after a scroll, a resize and new rows the band of the name holding
// the focus opens again where its row still shows, and after a scroll the
// rest starts again for the name under the pointer. A band
// opened by the focus shows the name's ring, and stands under the table's
// head row. A name that is text has the name as its accessible name, and a
// name's accessible description is its file and line, then its note; the
// band is hidden from a screen reader. In Parameters and Settings the set
// cell has its whole set as its hover, and the value input the refusal of
// its value where one stands, its whole value otherwise. While the tab is
// dimmed, it carries as its hover and its accessible description the
// sentence `stale`.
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
  // the hover and the accessible description of the dimmed tab
  stale: "The tab takes no change while the text does not parse",
  data() {
    // the values typed and not yet answered, by the tab, the file it writes
    // and the row's name: {id, typed}; and the band shown, or null
    return { held: {}, band: null };
  },
  computed: {
    // the headings of the columns of the tab shown, each with a capital as
    // the Variables tab's (design pass 6 §3.1; L-D24)
    columns() {
      if (this.tab === "Methods") return ["Task", "Method", "Bound"];
      if (this.tab === "Settings") return ["Setting", "Set", "Value"];
      return ["Parameter", "Set", "Value"];
    },
    // whether the table holds the column `Note`: in Parameters alone (rule
    // B1)
    column() {
      return this.tab === "Parameters";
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
    // read in the capture phase of the browser's window (rule C3); Escape
    // closes it once the key's other listeners have run, so that window.vue
    // still finds the band and leaves a wide panel open. After a scroll and
    // a resize, as after new rows, the band of a name that holds the focus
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
    // a note that holds mathematics and is cut is marked (`markCut`) once
    // drawn, and again when the table changes width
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
  watch: {
    // new rows from Python close the band (rule C3), and so do another tab
    // and the tab dimmed; after new rows the band of the name holding the
    // focus opens again (`reopenFocused`), and the rest starts again for
    // the name or the note under the pointer (`restAgain`)
    rows() {
      this.over = null;
      this.close();
      this.$nextTick(() => {
        this.reopenFocused();
        this.restAgain();
      });
    },
    tab() {
      this.over = null;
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
    // (rule C7), each without the stage file's escapes of a quotation mark
    // or a backslash; null for neither.
    describedAs(row) {
      const parts = [
        row.line ? `${row.file}:${row.line}` : null,
        this.noted(row)
          ? row.describes.map((entry) => entry.replace(/\\(["\\])/g, "$1")).join(" · ")
          : null,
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
    // wider than the column carries `bl-cut`, as in classification.vue
    // (rule B2).
    markCut() {
      for (const cell of this.$el.querySelectorAll("td.bl-note-column")) {
        const cut = Boolean(cell.querySelector(".katex")) && cell.scrollWidth > cell.clientWidth;
        cell.classList.toggle("bl-cut", cut);
      }
    },
    // The band of the name holding the focus of the keyboard with its ring
    // opens again in the browser's next frame, where the name still holds
    // the focus, its row shows (`shown`) and its band may open (`opens`):
    // after a scroll, a resize and new rows (rules C1 and C3).
    reopenFocused() {
      const name = document.activeElement;
      if (!name || !this.$el.contains(name) || !name.matches(".bl-values-name :focus-visible")) return;
      requestAnimationFrame(() => {
        const line = name.closest("tr");
        const row = (this.rows || []).find((each) => line && each.name === line.dataset.name);
        const held = row && document.activeElement === name && name.isConnected && this.shown(line);
        if (held && this.opens(row, name)) this.open(row, name, true);
      });
    },
    // After new rows the rest starts again for the name or the note under
    // the pointer, which reports no mouseenter where it has not moved.
    restAgain() {
      const cell = this.$el.querySelector("td.bl-values-name:hover, td.bl-note-column:hover");
      const line = cell && cell.closest("tr");
      const row = line && (this.rows || []).find((each) => each.name === line.dataset.name);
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
    // Whether the band of the row of the cell `cell` may open: the row has
    // a note, the tab is not dimmed, no refusal names the row's value, its
    // value does not hold the focus (rule C2), and the column `Note` cuts
    // the note (rule C1).
    opens(row, cell) {
      const line = cell.closest("tr");
      const refused = row.name === this.refused || Boolean(row.note);
      if (!this.noted(row) || this.disabled || refused || !line) return false;
      const focused = document.activeElement;
      if (focused && line.contains(focused) && focused.matches("input, select")) return false;
      const note = line.querySelector(".bl-note-column");
      return Boolean(note) && note.scrollWidth > note.clientWidth;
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
    // The band of the row of the cell `cell`, over the table and
    // --bl-class-reach beyond it on each side, from the row's top or the
    // lower edge of the table's head row, whichever is lower; its first
    // track runs to the left edge of the set's text, where the note starts
    // (rule C4). `focused` is true for a band opened by the focus of the
    // cell, a name. Its measures are taken once it is drawn (`fit`).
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
        name: row.name,
        html: this.rendered(row.describes),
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
    // The band's measures once drawn, as classification.vue takes them
    // (rules C4 to C6).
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
    // and four lines, as in classification.vue.
    clampedHeights(text) {
      const heights = [1, 2, 3, 4].map((lines) => {
        text.style.setProperty("--bl-row-note-lines", lines);
        return text.getBoundingClientRect().height;
      });
      text.style.removeProperty("--bl-row-note-lines");
      return heights;
    },
  },
};
</script>
