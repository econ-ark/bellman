<template>
  <span class="bl-note-text" v-html="html"></span>
</template>

<script>
// The note of a variable in the row `Note` of Details, in a Vue 3 component
// of Solara's component_vue: the entries of the note joined by ` · `,
// rendered as the tables of the Variables tab render a note
// (classification.vue, `rendered`): the editor's renderer of a note's
// preview, markdown-it with no HTML of the text's own, each displayed
// formula typeset inline; where the editor's bundle is absent, and where
// Markdown reads the note as a block that is no paragraph, the text as
// written, escaped. brand.css sets it in the type of a note in the tables.
//
// Properties, each set from Python:
//   entries  the entries of the note, a list of strings
module.exports = {
  computed: {
    html() {
      const written = (this.entries || []).join(" · ");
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
  },
};
</script>
