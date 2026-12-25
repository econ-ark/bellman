"""The notes of a stage file under Node (design pass 10 §9; the brief on
rendered annotation comments; unit N, Task 4).

The editor bundle, `bellman_workbench/public/codemirror/bellman-workbench.js`,
is run under Node in a context of its own, as `test_flow_layout.py` runs the
layout script. Its function `noteMarkersOf` answers the spans the editor's
decoration set draws as note glyphs in a text, with the cursor at the
text's start, whose line is drawn in full; on `retiree_cons.bl` the glyph
replaces exactly the quoted explanation of lines 5 and 11 and keeps the
entry `id=feasible`, and on lines written for the cases the rule must
decide, a quoted entry or a bare
quoted annotation is a note, while a `#` comment, an unquoted entry, a
marked tag and a quoted string outside an annotation are drawn as written;
a note holding `!` that begins no tag, `"x != y"`, is tokenized. Its
function `notePreview` answers the preview's HTML: Markdown with the
mathematics between `\\(` and `\\)` or `\\[` and `\\]` typeset by KaTeX, and
no image or link; a formula KaTeX cannot typeset is drawn as written, with
no hover and no color of its own. The tests under Node are skipped when
`node` is not on the PATH.
"""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import ipyvue
import ipyvuetify as v
import pytest
import solara
from workbench_support import (
    BUFFER_STOCK_APPLICATION,
    DOCUMENT_JS,
    SHARED_CONS,
    TENURE,
    choose_view,
    digest7,
    drawn_text,
    flow_handle,
    new_tab,
    node_output,
    open_tree_file,
    open_workbench,
    repository_copy,
    settled_status,
    show_status,
    shown_of,
    status_settled_on,
    trellis_settled,
    wait_until,
)

from bellman.stage import INITIAL_IDS, elaborate_text
from bellman_workbench import app, model, recipe, trellis

ROOT = Path(__file__).resolve().parents[3]
BUNDLE = (
    ROOT / "packages/bellman-workbench/bellman_workbench/public/codemirror/bellman-workbench.js"
)
RETIREE_CONS = (
    ROOT / "applications/retirement-choice/declaration/stages/retiree_cons/retiree_cons.bl"
)
# the retiree's methods file, the addition beside its stage file, which holds
# the inverse Euler line with its note since the endogenous grid method moved
# out of the stage file (decision MB-S24), and the three declarations of its
# settings with their notes
RETIREE_METHODS = (
    ROOT / "applications/retirement-choice/declaration/stages/retiree_cons/methods.bl"
)
# the lines of the methods file that hold a note: the three declarations and
# the inverse Euler line
RETIREE_METHODS_NOTES = (19, 20, 21, 24)

# lines written for the cases the rule decides, each with the texts the
# glyphs replace on it: a `!` that begins no tag inside a note, a comma
# inside a note beside a marked tag, a bare quoted annotation, an unquoted
# annotation, an entry with no quote, a `#` comment holding an annotation, a
# quoted string in a block header, two notes in one annotation, an
# unterminated quote and an annotation with no entry
EDGE_LINES = {
    'x = 1   :: [id=a, "x != y"]': ['"x != y"'],
    'v = 5   :: [id=c, "a, b", !doc]': ['"a, b"'],
    'w = 4   :: "a bare note"': ['"a bare note"'],
    "z = 3   :: plain words": [],
    "y = 2   :: [id=b, !doc]": [],
    '# a comment :: ["not a note"]': [],
    '[id=p, (a : X) : !cntn -> (c : X) : !dcsn, "method = egm! here"] {': [],
    'u = 6   :: ["first", id=d, "second"]': ['"first"', '"second"'],
    't = 7   :: [id=e, "unterminated]': [],
    "s = 8   ::": [],
}

# the Node module: runs the bundle, reads {texts, notes} on standard input
# and prints, for every text, the spans of the glyphs and its lines drawn
# with each span removed, and for every note the preview's HTML
NODE_SCRIPT = """
import { readFileSync } from "node:fs";
import vm from "node:vm";

const context = {};
vm.runInNewContext(readFileSync(%(bundle)s, "utf8"), context);
const editor = context.bellmanEditor;
const input = JSON.parse(readFileSync(0, "utf8"));

const markers = {};
for (const [name, text] of Object.entries(input.texts)) {
  const found = editor.noteMarkersOf(text);
  const drawn = text.split("\\n");
  for (const span of found.slice().reverse()) {
    const line = drawn[span.line - 1];
    drawn[span.line - 1] = line.slice(0, span.from) + line.slice(span.to);
  }
  markers[name] = { found: JSON.parse(JSON.stringify(found)), drawn };
}
const previews = input.notes.map((note) => editor.notePreview(note));
console.log(JSON.stringify({ markers, previews }));
"""

NOTES = [
    "\\(x^2\\)",
    "**k**",
    "\\[V = \\max_c u(c)\\]",
    "![a picture](https://example.org/a.png) and [a link](https://example.org)",
    "x != y",
    # formulas KaTeX cannot typeset: a parse error, inline and displayed,
    # and a command KaTeX does not define
    "\\(x^}\\) or \\[x^}\\] or \\(\\nosuchcommand\\)",
    # a command KaTeX does not trust, which it draws as its name
    "\\(\\href{https://example.org}{x}\\)",
]

# the stage of the buffer-stock application with the natural borrowing
# constraint, whose file writes the note of each parameter and, on the line
# of its law, the note of the shock ψ; and the lines that the tests add to
# it, which write a note in each of the four spellings and none for m
NATURAL = "declaration/stages/natural/natural.bl"
NOTED_LINES = (
    'c : ℝ₊₊ :: ["consumption"]',
    'V : !vlu :: ["value of the household", ""]',
    '(h_min) :: ["minimum human wealth"]',
    '(k, a) :: ["assets", "normalized"]',
)
# a row of the tab Variables, by the identity of its variable
FIELD_ROW = '.bl-class-row[data-identity="{}"]'
# the note of m that the page tests add to the stage file, which the column
# Note cuts at any width of the panel
LONG_NOTE = (
    "market resources: last period's assets returned at R and divided by the growth of "
    "permanent income, plus the transitory income of the period, as a ratio to permanent income"
)
# the tables of a tab under the element `root`: the text and the width of
# each head, and each row's note, by the row's identity or name, with
# whether the column cuts it
TABLES_JS = """
(root) => {
  const tables = document.querySelector(root);
  const notes = {};
  for (const row of tables.querySelectorAll('tbody tr:has(td.bl-note-column)')) {
    const note = row.querySelector('td.bl-note-column');
    notes[row.dataset.identity || row.dataset.name] = [
      note.textContent, note.scrollWidth > note.clientWidth];
  }
  const heads = Array.from(tables.querySelectorAll('th'),
    (head) => [head.textContent.trim(), Math.round(head.getBoundingClientRect().width)]);
  return {heads, notes};
}
"""
# the editor's note glyphs, and whether it writes the note of β as written
EDITOR_NOTES_JS = """
() => ({
  glyphs: document.querySelectorAll('.bl-editor .cm-content .bl-note-marker').length,
  written: document.querySelector('.bl-editor .cm-content').textContent
    .includes('"discount factor of the type"'),
})
"""
# the recorder of the band's name at every frame of the browser, and its
# answer, the names recorded, None for a frame without a band
BAND_RECORDER_JS = """
() => {
  const frames = [];
  window.blBandFrames = frames;
  const record = () => {
    if (window.blBandFrames !== frames) return;
    const name = document.querySelector('.bl-row-note .bl-row-note-name');
    frames.push(name ? name.textContent : null);
    requestAnimationFrame(record);
  };
  requestAnimationFrame(record);
}
"""
BAND_FRAMES_JS = """
() => { const frames = window.blBandFrames; window.blBandFrames = null; return frames; }
"""
# the rows of the piece in Details: each row's key, the word it prints and
# its value
ATTRIBUTE_ROWS_JS = """
() => Array.from(document.querySelectorAll('.bl-panel .bl-attribute'), (row) => [
  row.dataset.key,
  row.querySelector('.bl-attribute-key').textContent.trim(),
  row.querySelector('.bl-attribute-value').textContent.trim(),
])
"""
# the words of the Inspector: the tabs, the heads of every table of
# Variables, and each placeholder of a name entry with the width of its
# text and of the entry's inside
INSPECTOR_WORDS_JS = """
() => {
  const width = (entry) => {
    const style = getComputedStyle(entry, '::placeholder');
    const probe = document.createElement('span');
    for (const name of ['fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'letterSpacing']) {
      probe.style[name] = style[name];
    }
    probe.style.position = 'absolute';
    probe.style.whiteSpace = 'pre';
    probe.textContent = entry.placeholder;
    document.body.append(probe);
    const measured = probe.getBoundingClientRect().width;
    probe.remove();
    return measured;
  };
  const entries = Array.from(document.querySelectorAll('.bl-add-field [data-entry="field"]'));
  return {
    tabs: Array.from(document.querySelectorAll('.bl-class-tab'), (tab) => tab.textContent.trim()),
    tables: document.querySelectorAll('.bl-class-tables .bl-class-table').length,
    heads: Array.from(document.querySelectorAll('.bl-class-tables th'),
      (head) => head.textContent.trim()),
    placeholders: entries.map((entry) => entry.placeholder),
    fits: entries.map((entry) => {
      const style = getComputedStyle(entry);
      const sides = ['paddingLeft', 'paddingRight', 'borderLeftWidth', 'borderRightWidth'];
      const inside = sides.reduce((rest, name) => rest - parseFloat(style[name]),
        entry.getBoundingClientRect().width);
      return [width(entry), inside];
    }),
  };
}
"""
# the note of c that the tests of a cut formula add to the stage file: a
# formula wider than the column Note at any width of the panel
FORMULA_NOTE = (
    "\\(c_t = m_t - a_t + y_t + b_{t} + h_{t} + z_{t} + n_{t} + x_{t} + w_{t} + q_{t} + s_{t}"
    " + k_{t} + l_{t} + e_{t} + f_{t} + g_{t} + j_{t}\\) consumption out of resources"
)
# a note cell: whether it is marked cut and holds mathematics, the content
# and the right edge of its ::after, and whether the cell itself, by its
# ellipsis, is what the page draws at the cell's right end
CUT_CELL_JS = """
(selector) => {
  const cell = document.querySelector(selector);
  const after = getComputedStyle(cell, '::after');
  const box = cell.getBoundingClientRect();
  const end = document.elementFromPoint(box.right - 4, box.top + box.height / 2);
  return {cut: cell.classList.contains('bl-cut'),
          mathematics: Boolean(cell.querySelector('.katex')),
          after: after.content, right: after.right, last: end === cell};
}
"""
# each set cell and each value of the tab Parameters, as its hover and its
# whole text
WHOLE_TEXTS_JS = """
() => Array.from(document.querySelectorAll(
  '.bl-values[data-tab="Parameters"] td.bl-values-detail, '
  + '.bl-values[data-tab="Parameters"] input.bl-values-value'),
  (cell) => [cell.getAttribute('title'), cell.value ?? cell.textContent.trim()])
"""
# the start of a record of whether the page prevents the browser's own
# command of each press of S, read at the window after every other listener
SAVE_KEYS_JS = """
() => {
  window.blSaveKeys = [];
  window.addEventListener('keydown', (event) => {
    if (event.key.toLowerCase() === 's') window.blSaveKeys.push(event.defaultPrevented);
  });
}
"""
# each text name of a parameter with a note, as its role, its accessible
# name and its text
TERMS_JS = """
() => Array.from(document.querySelectorAll('.bl-values .bl-values-name span[tabindex="0"]'),
  (name) => [name.getAttribute('role'), name.getAttribute('aria-label'), name.textContent.trim()])
"""
# the scroll of the nearest ancestor of `selector` that scrolls, by 40 px:
# its offset before and after
SCROLL_JS = """
(selector) => {
  let box = document.querySelector(selector).parentElement;
  while (box && !(box.scrollHeight > box.clientHeight
                  && /auto|scroll/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
  const before = box.scrollTop;
  box.scrollTop = before + 40;
  return [before, box.scrollTop];
}
"""
# the entries of the box `add variable` of `selector`: the name, the set
# and the index of the role chosen
ADD_ROW_JS = """
(selector) => {
  const box = document.querySelector(selector);
  return [box.querySelector('[data-entry="field"]').value,
          box.querySelector('[data-entry="set"]').value,
          box.querySelector('[data-entry="role"]').selectedIndex];
}
"""
# every text, hover, accessible text and placeholder of the page, shadow
# roots included, that holds the word "field" in any case, outside the
# texts of the model (the editor's text and the file tree) and apart from a
# rule name of the package, such as `connector-names-no-field`
FIELD_WORDS_JS = r"""
() => {
  const found = [];
  const names = ['title', 'aria-label', 'aria-description', 'aria-roledescription',
                 'placeholder', 'alt', 'label'];
  const rule = /\b[a-z]+(?:-[a-z]+)*-fields?(?:-[a-z]+)*\b/g;
  const holds = (value) => /field/i.test(value.replace(rule, ''));
  const visit = (root) => {
    for (const element of root.querySelectorAll('*')) {
      if (['STYLE', 'SCRIPT', 'TEMPLATE'].includes(element.tagName)) continue;
      if (element.closest('.cm-editor, .bl-tree')) continue;
      if (element.shadowRoot) visit(element.shadowRoot);
      const own = Array.from(element.childNodes,
        (node) => node.nodeType === 3 ? node.textContent : '');
      const texts = [own.join(' '), ...names.map((name) => element.getAttribute(name) || '')];
      for (const text of texts) {
        if (holds(text)) found.push([element.tagName.toLowerCase(), text.trim()]);
      }
    }
  };
  visit(document);
  return found;
}
"""


def noted(text: str) -> str:
    """The stage text `text` with the lines NOTED_LINES added at its end."""
    return text + "\n" + "\n".join(NOTED_LINES) + "\n"


def notes_by_field(groups) -> dict:
    """The entries of each row's note, by the field, of the groups that the
    component of the tab Variables takes."""
    return {row["field"]: row["describes"] for group in groups for row in group["rows"]}


@pytest.fixture(scope="module")
def notes(node) -> dict:
    """The output of the Node module over `retiree_cons.bl`, keyed
    `retiree_cons`, over its methods file `methods.bl`, keyed
    `retiree_methods`, and the edge lines, keyed `edge lines`, and the
    previews of NOTES."""
    texts = {
        "retiree_cons": RETIREE_CONS.read_text(encoding="utf-8"),
        "retiree_methods": RETIREE_METHODS.read_text(encoding="utf-8"),
        # the cursor's line, the first, is drawn in full
        "edge lines": "\n".join(["@stage: edge_lines", *EDGE_LINES]),
    }
    script = NODE_SCRIPT % {"bundle": json.dumps(str(BUNDLE))}
    return node_output(node, script, {"texts": texts, "notes": NOTES})


def test_the_glyph_replaces_exactly_the_quoted_explanation_of_retiree_cons(notes):
    lines = RETIREE_CONS.read_text(encoding="utf-8").split("\n")
    found = notes["markers"]["retiree_cons"]["found"]
    assert [(span["line"], span["text"]) for span in found] == [
        (5, '"discount factor"'),
        (6, '"gross return on assets"'),
        (11, '"empty at zero resources"'),
    ]
    drawn = notes["markers"]["retiree_cons"]["drawn"]
    assert drawn[4] == "β : (0,1)        :: []"
    assert drawn[10] == "Γ(x : ℝ₊) := (0, x]                 :: [id=feasible, ]"
    noted = {span["line"] for span in found}
    assert [line for number, line in enumerate(drawn, 1) if number not in noted] == [
        line for number, line in enumerate(lines, 1) if number not in noted
    ]
    lines = RETIREE_METHODS.read_text(encoding="utf-8").split("\n")
    found = notes["markers"]["retiree_methods"]["found"]
    assert [(span["line"], span["text"]) for span in found] == [
        (number, lines[number - 1][lines[number - 1].index('"') :].rstrip("]"))
        for number in RETIREE_METHODS_NOTES
    ]
    # the quoted handler name in a block header of the methods file is no
    # note, so its line is drawn as written
    drawn = notes["markers"]["retiree_methods"]["drawn"]
    noted = set(RETIREE_METHODS_NOTES)
    assert [line for number, line in enumerate(drawn, 1) if number not in noted] == [
        line for number, line in enumerate(lines, 1) if number not in noted
    ]


def test_the_edge_lines_draw_their_notes_alone_and_tokenize(notes):
    found = notes["markers"]["edge lines"]["found"]
    for number, (line, texts) in enumerate(EDGE_LINES.items(), 2):
        spans = [span for span in found if span["line"] == number]
        assert [span["text"] for span in spans] == texts, line
        for span in spans:
            assert line[span["from"] : span["to"]] == span["text"], line
    drawn = notes["markers"]["edge lines"]["drawn"]
    assert drawn[1] == "x = 1   :: [id=a, ]"
    assert drawn[2] == "v = 5   :: [id=c, , !doc]"


def test_the_preview_renders_markdown_and_typesets_mathematics(notes):
    inline, strong, display, picture, plain = notes["previews"][:5]
    assert '<span class="katex">' in inline and "x^2" in inline
    assert "<strong>k</strong>" in strong
    assert '<span class="katex-display">' in display
    # with no image and no link, the preview fetches nothing and leaves the
    # page in place
    assert "<img" not in picture and "<a " not in picture
    assert "x != y" in plain


def test_a_formula_that_cannot_be_typeset_has_no_hover_and_no_color_of_its_own(notes):
    unreadable, untrusted = notes["previews"][5:]
    assert "title=" not in unreadable and "katex-error" not in unreadable
    assert "color" not in unreadable
    assert "\\(x^}\\) or \\[x^}\\] or \\(\\nosuchcommand\\)" in unreadable
    assert "<a " not in untrusted and "title=" not in untrusted
    colors = re.findall(r'color(?::|=")\s*([^;"]+)', untrusted)
    assert colors and set(colors) == {"currentColor"}, colors


def test_the_rows_of_fields_and_parameters_and_the_boxes_of_the_initial_diagrams_carry_the_notes():
    origin = str(BUFFER_STOCK_APPLICATION / NATURAL)
    text = noted((BUFFER_STOCK_APPLICATION / NATURAL).read_text(encoding="utf-8"))
    stage = elaborate_text(text, origin)
    current = shown_of(stage, text, origin)
    fields = notes_by_field(app._table_groups(app._classification_of(current)))
    assert fields["c"] == ["consumption"]
    # one note at every perch, the entry that holds no text left out
    assert [fields[name] for name in ("V[<]", "V", "V[>]", "h_min[<]")] == [
        ["value of the household"]
    ] * 3 + [["minimum human wealth"]]
    assert (fields["k"], fields["a"], fields["m"]) == (["assets", "normalized"],) * 2 + ([],)
    # the tab Variables reads the editor's text, as it reads its rows
    edited = app.parse_text(origin, text.replace('"consumption"', '"consumption per period"'))
    later = notes_by_field(app._table_groups(app._classification_of(current, edited)))
    assert later["c"] == ["consumption per period"]
    # the tab Parameters reads the stage as last built
    tab = app.value_tab(current, "Parameters", model.open_folder(BUFFER_STOCK_APPLICATION))
    parameters = {row["name"]: row["describes"] for row in app._tab_rows(tab, "Parameters")}
    assert parameters["β"] == ["discount factor of the type"]
    built = model.collection(stage)
    shown = model.described_collection(built, model.declared_notes(stage))
    boxes = {
        node["id"]: node.get("description")
        for graph in shown["graphs"]
        if graph["id"] in INITIAL_IDS.values()
        for node in graph["nodes"]
    }
    # the box's label, a line break, the entries joined by ` · `, in the
    # forward diagram and in the backward one, which alone holds the box of
    # V; a shock takes the note of the line of its law
    described = [boxes[key] for key in ("natural:arvl:k", "natural:shck:ψ", "natural:dcsn:V")]
    assert described + [boxes["natural:dcsn:m"]] == [
        "k≺\nassets · normalized",
        "ψ\npermanent shock, E[ψ] = 1",
        "V∼\nvalue of the household",
        None,
    ]
    # Details of a variable's box: the row `note` after its other rows, and
    # none for m, whose stage file writes no note
    held = dataclasses.replace(current, collection=built)
    rows = [
        app.describe({"graphId": INITIAL_IDS["forward"], "nodeId": node}, held)["piece"].attributes
        for node in ("natural:arvl:k", "natural:dcsn:m")
    ]
    assert [(list(each)[-1], each.get("note")) for each in rows] == [
        ("note", "assets · normalized"),
        ("lines", None),
    ]
    # the builders graphs draw no note
    assert [graph for graph in shown["graphs"] if graph["id"] not in INITIAL_IDS.values()] == [
        graph for graph in built["graphs"] if graph["id"] not in INITIAL_IDS.values()
    ]


def test_details_of_a_variable_s_box_print_its_label_its_perch_its_hovers_and_its_note():
    origin = str(BUFFER_STOCK_APPLICATION / NATURAL)
    text = noted((BUFFER_STOCK_APPLICATION / NATURAL).read_text(encoding="utf-8"))
    stage = elaborate_text(text, origin)
    held = dataclasses.replace(shown_of(stage, text, origin), collection=model.collection(stage))
    found = app.describe({"graphId": INITIAL_IDS["forward"], "nodeId": "natural:arvl:k"}, held)
    assert (found["label"], found["notes"]) == ("k≺", ("assets", "normalized"))
    piece = app.PieceView(
        found["piece"], found["head"], None, None, found["rows"], found["notes"], found["label"]
    )
    _, rendered = solara.render(piece, handle_error=False)
    try:
        # the head prints the box's label, not the box's identity
        (head,) = rendered.find(v.Html, class_="bl-panel-head").widgets
        assert drawn_text(head).startswith("k≺ ") and "natural:arvl:k" not in drawn_text(head)
        rows = {
            row.attributes["data-key"]: (row.children[0].attributes.get("title"), row.children[1])
            for row in rendered.find(v.Html, class_="bl-attribute").widgets
        }
        # the perch as the Variables tab heads it, and the hovers of a
        # variable, not of a wire
        assert drawn_text(rows["perch"][1]) == "≺ Arrival"
        assert (rows["perch"][0], rows["role"][0]) == (
            app.VARIABLE_TERMS["perch"],
            app.VARIABLE_TERMS["role"],
        )
        assert "wire" not in rows["perch"][0] + rows["role"][0]
        # the row Note draws the entries through the renderer of the tables
        (note,) = rows["note"][1].children
        assert note.entries == ["assets", "normalized"]
    finally:
        rendered.close()


def drawn_details(element) -> dict:
    """Each row of the Details `element` renders, by its key: the hover of
    its key, its text, and the lines its links name."""
    _, rendered = solara.render(element, handle_error=False)
    try:
        return {
            row.attributes["data-key"]: (
                row.children[0].attributes.get("title"),
                drawn_text(row.children[1]),
                [int(link.attributes["data-line"]) for link in line_links(row.children[1])],
            )
            for row in rendered.find(v.Html, class_="bl-attribute").widgets
        }
    finally:
        rendered.close()


def line_links(widget) -> list:
    """The links to a line of a file, `.bl-lines-link`, under `widget`, in
    their order."""
    children = [child for child in getattr(widget, "children", ()) if not isinstance(child, str)]
    own = [widget] if "bl-lines-link" in (getattr(widget, "class_", None) or "") else []
    return own + [link for child in children for link in line_links(child)]


def test_details_of_a_variable_s_box_give_its_declaration_line_and_a_shock_s_edge_in_words():
    origin = str(BUFFER_STOCK_APPLICATION / NATURAL)
    text = noted((BUFFER_STOCK_APPLICATION / NATURAL).read_text(encoding="utf-8"))
    stage = elaborate_text(text, origin)
    held = dataclasses.replace(shown_of(stage, text, origin), collection=model.collection(stage))
    # the line `(k, a) :: [...]` declares k; `ψ : ℝ₊₊`, line 33, declares
    # ψ; no line declares m; line 41 is the header that first lists each
    declared = text.split("\n").index(NOTED_LINES[-1]) + 1
    rows = {}
    for node in ("natural:arvl:k", "natural:shck:ψ", "natural:dcsn:m"):
        found = app.describe({"graphId": INITIAL_IDS["forward"], "nodeId": node}, held)
        rows[node] = drawn_details(
            app.PieceView(
                found["piece"],
                found["head"],
                None,
                None,
                found["rows"],
                found["notes"],
                found["label"],
                found["declared"],
            )
        )
    assert rows["natural:arvl:k"]["lines"] == (
        "the line that declares the variable, where one does, "
        "and the block header that first lists it",
        f"natural.bl {declared}, 41",
        [declared, 41],
    )
    assert rows["natural:shck:ψ"]["lines"][1:] == ("natural.bl 33, 41", [33, 41])
    assert rows["natural:dcsn:m"]["lines"][1:] == ("natural.bl 41", [41])
    # a shock's edge names each perch in words, as the row Perch does
    assert rows["natural:shck:ψ"]["edge"][1] == "≺ Arrival → ∼ Decision"
    assert app.edge_titles("x→∼") == "x → ∼ Decision"


def test_a_row_of_the_variables_tables_carries_the_lines_that_details_gives():
    origin = str(BUFFER_STOCK_APPLICATION / NATURAL)
    text = noted((BUFFER_STOCK_APPLICATION / NATURAL).read_text(encoding="utf-8"))
    current = shown_of(elaborate_text(text, origin), text, origin)
    declared = text.split("\n").index(NOTED_LINES[-1]) + 1
    _, rendered = solara.render(app.BellmanTypeRegion(current, origin, True), handle_error=False)
    try:
        groups = rendered.find(ipyvue.VueTemplate).widget.groups
        lines = {row["field"]: (row["declared"], row["line"]) for g in groups for row in g["rows"]}
        # the line `(k, a) :: [...]` declares k and a; no line declares m;
        # lines 41 and 45 are the headers that first list them
        assert [lines[name] for name in ("k", "a", "m")] == [
            (declared, 41),
            (declared, 45),
            (None, 41),
        ]
    finally:
        rendered.close()


def test_details_of_a_variable_s_box_in_the_trellis_hold_its_note_its_label_and_its_lines(
    open_in_app, noted_application
):
    folder = model.open_folder(noted_application)
    open_in_app(noted_application)
    source = recipe.Source("trellis", "declaration/trellis.natural.baseline.yml")
    shown = trellis.with_initial_diagrams(trellis.show_trellis(folder, source).shown)
    app.trellis_shown.value = shown
    text = (noted_application / NATURAL).read_text(encoding="utf-8")
    declared = text.split("\n").index(NOTED_LINES[-1]) + 1
    node = "periods[0]/natural/natural:arvl:k"
    subject = trellis.describe_node(shown, INITIAL_IDS["forward"], node, {})
    _, rendered = solara.render(app.TrellisSubject(subject, []), handle_error=False)
    try:
        # the head prints the box's label, not its identity
        (head,) = rendered.find(v.Html, class_="bl-panel-head").widgets
        assert drawn_text(head).startswith("k≺ ") and "natural:arvl:k" not in drawn_text(head)
        rows = {
            row.attributes["data-key"]: row.children[1]
            for row in rendered.find(v.Html, class_="bl-attribute").widgets
        }
        (note,) = rows["note"].children
        assert note.entries == ["assets", "normalized"]
        # each line a link that opens the occurrence's own file there
        links = line_links(rows["lines"])
        assert drawn_text(rows["lines"]) == f"natural.bl {declared}, 41"
        assert [
            (link.attributes["data-path"], int(link.attributes["data-line"])) for link in links
        ] == [(NATURAL, declared), (NATURAL, 41)]
    finally:
        rendered.close()
    # the hover of the row Variables of an occurrence's Details, which lists
    # no shock, says which variables the row lists, and the hover of a
    # variable's row Role names every role the row prints
    assert app.TERMS["variables"] == (
        "the stage's state, control, value and auxiliary variables by perch, "
        "each with its set and, unless a state, its role"
    )
    assert app.VARIABLE_TERMS["role"] == (
        "whether the variable is a state, a shock, a control, a value or an auxiliary variable"
    )
    assert app.TERMS["backward"] == (
        "the direction of the value functions and the auxiliary variables, "
        "from the continuation perch to the arrival perch"
    )


@pytest.fixture(scope="module")
def noted_application(tmp_path_factory) -> Path:
    """A copy of the buffer-stock application whose stage file NATURAL holds
    the lines NOTED_LINES and the note LONG_NOTE of m."""
    folder = repository_copy(BUFFER_STOCK_APPLICATION, tmp_path_factory.mktemp("noted") / "app")
    written = folder / NATURAL
    text = noted(written.read_text(encoding="utf-8")) + f'(m) :: ["{LONG_NOTE}"]\n'
    written.write_text(text, encoding="utf-8")
    return folder


@pytest.fixture(scope="module")
def formula_application(tmp_path_factory) -> Path:
    """A copy of the buffer-stock application whose stage file NATURAL holds
    the note FORMULA_NOTE of c and the note LONG_NOTE of m."""
    folder = repository_copy(BUFFER_STOCK_APPLICATION, tmp_path_factory.mktemp("formula") / "app")
    written = folder / NATURAL
    added = f'(c) :: ["{FORMULA_NOTE}"]\n(m) :: ["{LONG_NOTE}"]\n'
    written.write_text(written.read_text(encoding="utf-8") + "\n" + added, encoding="utf-8")
    return folder


def opened_on(browser, server_on, folder: Path, path: str = NATURAL):
    """A new context and its tab on the page over `folder`, the stage file
    `path`, NATURAL unless given, shown once its loop has run."""
    context, tab = new_tab(browser)
    try:
        open_workbench(tab, f"{server_on(folder)}?file={path}")
        wait_until(lambda: status_settled_on(tab, path), 90.0, f"{path} shown")
    except BaseException:
        context.close()
        raise
    return context, tab


def test_the_column_the_band_and_the_hover_of_a_box_print_the_notes_on_the_page(
    browser, server_on, noted_application
):
    name = FIELD_ROW.format("natural:dcsn:c") + " .bl-class-field"
    cut = FIELD_ROW.format("natural:dcsn:m")
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        # Notes released: the column Note shows c's note whole and cuts m's
        notes = tab.evaluate(TABLES_JS, ".bl-class-tables")["notes"]
        assert (notes["natural:dcsn:c"], notes["natural:dcsn:m"]) == (
            ["consumption", False],
            [LONG_NOTE, True],
        ), notes
        # the name of a note shown whole carries no hover, describes its
        # note and opens no band
        held = (tab.get_attribute(name, "title"), tab.get_attribute(name, "aria-description"))
        assert held[0] is None and held[1].endswith(", consumption"), held
        tab.hover(name)
        tab.wait_for_timeout(1_000)
        assert tab.locator(".bl-row-note").count() == 0
        # the band of the cut note, from the name and from the note, which
        # Escape closes
        for part in (" .bl-class-field", " td.bl-note-column"):
            tab.mouse.move(2, 2)
            tab.hover(cut + part)
            tab.wait_for_selector(".bl-row-note", timeout=5_000)
            band = [tab.text_content(f".bl-row-note-{each}") for each in ("name", "text")]
            assert band == ["m", LONG_NOTE], part
            tab.keyboard.press("Escape")
            tab.wait_for_selector(".bl-row-note", state="detached", timeout=5_000)
        # the hover of a variable's box in the graph Initial, and the row
        # Note after the other rows of its Details
        choose_view(tab, "initial", "forward")
        box = '.bl-view-host .react-flow__node[data-id="natural:arvl:k"] > div'
        tab.wait_for_selector(box, timeout=20_000)
        assert tab.get_attribute(box, "title") == "k≺\nassets · normalized"
        # one pointer click on a box, then on a box of another block, so that
        # a box's header line is not the cursor's: Details shows the
        # variable, and still shows it once the editor has moved to that
        # line and its cursor event has come back
        last = ["note", "Note", "assets · normalized"]
        for node in ("natural:arvl:k", "natural:cntn:a"):
            tab.click(f'.bl-view-host .react-flow__node[data-id="{node}"] > div')
            wait_until(lambda: tab.evaluate(ATTRIBUTE_ROWS_JS)[-1:] == [last], 10.0, node)
            tab.wait_for_timeout(1_500)
            rows = tab.evaluate(ATTRIBUTE_ROWS_JS)
            assert (flow_handle(tab, "selection"), rows[0], rows[-1]) == (
                node,
                ["kind", "Kind", "variable"],
                last,
            ), rows
        assert tab.locator(".bl-panel .bl-attribute[data-key='note'] .bl-note-text").count() == 1
    finally:
        context.close()


def test_the_band_holds_along_its_row_and_passes_to_the_next_row_without_a_blink(
    browser, server_on, noted_application
):
    cut, parameters = FIELD_ROW.format("natural:dcsn:m"), ".bl-values[data-tab='Parameters']"
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        # from m's name to its note, across the cells Set and Role, which
        # open no band of their own: the band stands at every frame
        name = tab.locator(f"{cut} .bl-class-field").bounding_box()
        note = tab.locator(f"{cut} td.bl-note-column").bounding_box()
        x, y = name["x"] + 2, name["y"] + name["height"] / 2
        end = note["x"] + note["width"] / 2
        tab.mouse.move(x, y)
        tab.wait_for_selector(".bl-row-note", timeout=5_000)
        tab.evaluate(BAND_RECORDER_JS)
        for step in range(1, 11):
            tab.mouse.move(x + (end - x) * step / 10, y)
            tab.wait_for_timeout(25)
        tab.wait_for_timeout(200)
        frames = tab.evaluate(BAND_FRAMES_JS)
        assert frames and set(frames) == {"m"}, frames
        # the pointer leaves the row, and the band closes
        tab.mouse.move(2, 2)
        tab.wait_for_selector(".bl-row-note", state="detached", timeout=1_000)
        # from the note of a row of Parameters to the cut note of the next
        # row, at a width that cuts adjacent notes: one band replaces the
        # other with no frame between
        tab.set_viewport_size({"width": 1280, "height": 720})
        tab.click('.bl-class-tab[data-tab="Parameters"]')
        tab.wait_for_selector(parameters)
        tab.wait_for_timeout(500)
        rows = list(tab.evaluate(TABLES_JS, parameters)["notes"].items())
        pairs = [
            (a, b) for (a, (_, cut_a)), (b, (_, cut_b)) in zip(rows, rows[1:]) if cut_a and cut_b
        ]
        assert pairs, rows
        first, second = (
            tab.locator(f'{parameters} tr[data-name="{each}"] td.bl-note-column').bounding_box()
            for each in pairs[0]
        )
        x = first["x"] + first["width"] / 2
        tab.mouse.move(x, first["y"] + first["height"] / 2)
        wait_until(lambda: tab.text_content(".bl-row-note-name") == pairs[0][0], 5.0, "the band")
        tab.evaluate(BAND_RECORDER_JS)
        tab.mouse.move(x, second["y"] + second["height"] / 2, steps=6)
        tab.wait_for_timeout(600)
        frames = tab.evaluate(BAND_FRAMES_JS)
        assert None not in frames and frames[-1] == pairs[0][1], frames
    finally:
        context.close()


def test_a_name_gives_its_two_lines_the_band_is_hidden_from_a_reader_and_a_set_its_hover(
    browser, server_on, noted_application
):
    k = FIELD_ROW.format("natural:arvl:k") + " .bl-class-field"
    text = (noted_application / NATURAL).read_text(encoding="utf-8")
    declared = text.split("\n").index(NOTED_LINES[-1]) + 1
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        # the declaration line and the header line, then the note's entries
        described = tab.get_attribute(k, "aria-description")
        assert described == f"lines {declared}, 41, assets · normalized", described
        # the band of a cut note repeats its name's description, so a
        # screen reader does not read it
        tab.hover(FIELD_ROW.format("natural:dcsn:m") + " td.bl-note-column")
        tab.wait_for_selector(".bl-row-note", timeout=5_000)
        band = [tab.get_attribute(".bl-row-note", name) for name in ("aria-hidden", "role")]
        assert band == ["true", None], band
        # each set and each value of Parameters carries its whole text as
        # its hover, so that a cut one can be read
        tab.click('.bl-class-tab[data-tab="Parameters"]')
        tab.wait_for_selector(".bl-values[data-tab='Parameters'] input.bl-values-value")
        texts = tab.evaluate(WHOLE_TEXTS_JS)
        assert texts and all(title == whole for title, whole in texts if whole), texts
    finally:
        context.close()


def test_command_s_saves_the_file_while_the_focus_stands_outside_the_editor(
    browser, server_on, tmp_path
):
    folder = repository_copy(BUFFER_STOCK_APPLICATION, tmp_path / "app")
    file = folder / NATURAL
    context, tab = opened_on(browser, server_on, folder)
    try:
        tab.locator(".cm-content").click()
        tab.keyboard.press("ControlOrMeta+End")
        tab.keyboard.press("Enter")
        text = tab.evaluate(DOCUMENT_JS)
        assert text == file.read_text(encoding="utf-8") + "\n"
        # the focus on the tab Parameters: the page saves the file, and the
        # browser's own command is prevented
        tab.click('.bl-class-tab[data-tab="Parameters"]')
        tab.evaluate(SAVE_KEYS_JS)
        tab.keyboard.press("ControlOrMeta+s")
        wait_until(lambda: file.read_text(encoding="utf-8") == text, 10.0, "the file saved")
        assert tab.evaluate("() => window.blSaveKeys") == [True]
    finally:
        context.close()


def test_the_button_notes_acts_on_the_stage_file_s_text_alone(
    browser, server_on, noted_application
):
    variables, parameters = ".bl-class-tables", ".bl-values[data-tab='Parameters']"
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        # Notes released: the editor draws each note as its glyph, and both
        # tabs show their column Note
        editor = tab.evaluate(EDITOR_NOTES_JS)
        assert editor["glyphs"] > 0 and not editor["written"], editor
        # the hover of Save names the keys that save on each system
        assert tab.get_attribute(".bl-save", "title") == (
            "Write the editor's text to the file (Command+S on macOS, Ctrl+S elsewhere)"
        )
        released = {variables: tab.evaluate(TABLES_JS, variables)}
        tab.click('.bl-class-tab[data-tab="Parameters"]')
        tab.wait_for_selector(parameters)
        released[parameters] = tab.evaluate(TABLES_JS, parameters)
        assert released[variables]["notes"]["natural:dcsn:c"] == ["consumption", False]
        assert released[parameters]["notes"]["β"][0] == "discount factor of the type"
        assert [head for head, _ in released[parameters]["heads"]][-1] == "Note"
        # Notes pressed: the editor writes every note, and the tables stand
        # as they stood
        tab.click(".bl-notes-button")
        wait_until(
            lambda: tab.evaluate(EDITOR_NOTES_JS) == {"glyphs": 0, "written": True},
            5.0,
            "the notes as written",
        )
        assert tab.evaluate(TABLES_JS, parameters) == released[parameters]
        tab.click('.bl-class-tab[data-tab="Variables"]')
        tab.wait_for_selector(".bl-class-tables .bl-class-row")
        assert tab.evaluate(TABLES_JS, variables) == released[variables]
        # Notes released again: the glyphs return, the tables unchanged
        tab.click(".bl-notes-button")
        wait_until(lambda: tab.evaluate(EDITOR_NOTES_JS)["glyphs"] > 0, 5.0, "the glyphs again")
        assert tab.evaluate(TABLES_JS, variables) == released[variables]
    finally:
        context.close()


def test_the_inspector_says_variable_and_shows_its_placeholder_whole(
    browser, server_on, noted_application
):
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        tab.evaluate("() => document.fonts.ready.then(() => null)")
        words = tab.evaluate(INSPECTOR_WORDS_JS)
        assert words["tabs"] == ["Variables", "Parameters", "Settings", "Methods"], words
        assert words["heads"] == ["Variable", "Set", "Role", "", "Note"] * words["tables"], words
        assert words["placeholders"] and set(words["placeholders"]) == {"New variable"}, words
        assert all(text <= inside + 0.5 for text, inside in words["fits"]), words
    finally:
        context.close()


def test_a_cut_formula_ends_in_its_ellipsis_and_a_noted_parameter_name_is_a_term(
    browser, server_on, formula_application
):
    formula, words = (
        FIELD_ROW.format(f"natural:dcsn:{name}") + " td.bl-note-column" for name in ("c", "m")
    )
    context, tab = opened_on(browser, server_on, formula_application)
    try:
        tab.evaluate("() => document.fonts.ready.then(() => null)")
        wait_until(lambda: tab.evaluate(CUT_CELL_JS, formula)["cut"], 5.0, "the formula cut")
        # a cut formula ends in its ellipsis, the last thing drawn in its cell
        assert tab.evaluate(CUT_CELL_JS, formula) == {
            "cut": True,
            "mathematics": True,
            "after": '"…"',
            "right": "0px",
            "last": True,
        }
        # a cut note of words keeps the ellipsis of its text alone
        held = tab.evaluate(CUT_CELL_JS, words)
        assert (held["cut"], held["after"]) == (False, "none"), held
        # the text name of a parameter with a note is a term, named by the
        # parameter
        tab.click('.bl-class-tab[data-tab="Parameters"]')
        tab.wait_for_selector(".bl-values[data-tab='Parameters']")
        terms = tab.evaluate(TERMS_JS)
        assert terms and all(each == ["term", each[2], each[2]] for each in terms), terms
    finally:
        context.close()


def test_a_focused_name_s_band_returns_after_a_scroll_and_escape_closes_the_band_alone(
    browser, server_on, noted_application
):
    cut = FIELD_ROW.format("natural:dcsn:m")
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        tab.set_viewport_size({"width": 1280, "height": 720})
        tab.mouse.move(2, 2)
        # the name given the focus by the keyboard opens its band
        tab.focus(f"{cut} .bl-class-field")
        tab.keyboard.press("Shift+Tab")
        tab.keyboard.press("Tab")
        tab.wait_for_selector(".bl-row-note", timeout=5_000)
        # a scroll closes the band, which opens again while the name holds
        # the focus
        before, after = tab.evaluate(SCROLL_JS, cut)
        assert after > before, (before, after)
        tab.wait_for_timeout(500)
        assert tab.locator(".bl-row-note .bl-row-note-name").text_content(timeout=1_000) == "m"
        # in the wide panel, Escape closes the band of the pointer's note,
        # and the next Escape the wide panel
        tab.click(".bl-region-wide")
        tab.wait_for_selector(".bl-classification.bl-wide")
        tab.hover(f"{cut} td.bl-note-column")
        tab.wait_for_selector(".bl-row-note", timeout=5_000)
        tab.keyboard.press("Escape")
        tab.wait_for_selector(".bl-row-note", state="detached", timeout=5_000)
        tab.wait_for_timeout(500)
        assert tab.locator(".bl-classification.bl-wide").count() == 1
        tab.keyboard.press("Escape")
        tab.wait_for_selector(".bl-classification.bl-wide", state="detached", timeout=5_000)
    finally:
        context.close()


def test_a_written_addition_empties_its_add_row_and_a_refused_one_keeps_it(
    browser, server_on, noted_application
):
    add = '.bl-class-group[data-group="arvl/"] .bl-add-field'
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        box = tab.locator(add)

        def typed():
            # q in the set ℝ₊, then Enter, as the box's + does
            box.locator('[data-entry="field"]').fill("q")
            box.locator('[data-entry="set"]').fill("ℝ₊")
            wait_until(lambda: tab.evaluate(ADD_ROW_JS, add)[:2] == ["q", "ℝ₊"], 2.0, "q typed")
            box.locator('[data-entry="field"]').press("Enter")

        # the tables are drawn again once the page has settled after its
        # opening, which empties an entry typed before
        tab.wait_for_timeout(1_500)

        # the written addition empties the row, so that a second press of +
        # cannot repeat it
        typed()
        tab.locator(FIELD_ROW.format("natural:arvl:q")).wait_for(timeout=30_000)
        wait_until(lambda: tab.evaluate(ADD_ROW_JS, add) == ["", "", 0], 10.0, "the row emptied")
        # once the stage holds q, q is declared already: the refusal keeps
        # the entries as typed
        settled_status(tab, digest7(tab.evaluate(DOCUMENT_JS)), 60.0)
        typed()
        tab.locator(f"{add}.bl-refusal-mark").wait_for(timeout=10_000)
        tab.wait_for_timeout(500)
        assert tab.evaluate(ADD_ROW_JS, add)[:2] == ["q", "ℝ₊"]
    finally:
        context.close()


def test_no_text_of_the_page_says_field_over_a_stage_file_and_its_trellis(
    browser, server_on, noted_application
):
    trellis_file = "declaration/trellis.natural.baseline.yml"
    found = {}
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        # the Inspector's four tabs
        for name in ("Variables", "Parameters", "Settings", "Methods"):
            tab.click(f'.bl-class-tab[data-tab="{name}"]')
            tab.wait_for_timeout(500)
            found[name] = tab.evaluate(FIELD_WORDS_JS)
        # Details of a variable's box, then its legend opened
        choose_view(tab, "initial", "forward")
        box = '.bl-view-host .react-flow__node[data-id="natural:arvl:k"] > div'
        tab.wait_for_selector(box, timeout=20_000)
        tab.click(box)
        wait_until(lambda: tab.evaluate(ATTRIBUTE_ROWS_JS), 10.0, "Details of k")
        found["Details"] = tab.evaluate(FIELD_WORDS_JS)
        tab.locator(".bl-legend-details > summary").first.click()
        tab.wait_for_timeout(500)
        found["legend"] = tab.evaluate(FIELD_WORDS_JS)
        # the trellis, with the details of its status line
        open_tree_file(tab, trellis_file)
        wait_until(lambda: trellis_settled(tab, trellis_file), 90.0, "the trellis read")
        show_status(tab)
        found["trellis"] = tab.evaluate(FIELD_WORDS_JS)
    finally:
        context.close()
    assert found == {state: [] for state in found}, found


# the tab Parameters as drawn: the width of its table, its scroll width and
# its width, its right edge, each head's left and right edges and width, and
# each value input's length and whether the input cuts it, by the name
PARAMETERS_JS = """
() => {
  const tab = document.querySelector(".bl-values[data-tab='Parameters']");
  const table = tab.querySelector('table');
  const heads = Object.fromEntries(Array.from(table.querySelectorAll('thead th'), (head) => {
    const box = head.getBoundingClientRect();
    return [head.textContent.trim(), [box.left, box.right, box.width]];
  }));
  const rows = tab.querySelectorAll('tbody tr[data-name]');
  const values = Object.fromEntries(Array.from(rows, (row) => {
    const input = row.querySelector('input');
    const cut = input && input.scrollWidth > input.clientWidth;
    return [row.dataset.name, input && [input.value.length, cut]];
  }));
  return {width: table.getBoundingClientRect().width, scroll: [tab.scrollWidth, tab.clientWidth],
          right: tab.getBoundingClientRect().right, heads, values};
}
"""


def parameters_drawn(tab) -> dict:
    """The tab Parameters chosen and drawn once the page's fonts have
    loaded (PARAMETERS_JS)."""
    tab.click('.bl-class-tab[data-tab="Parameters"]')
    tab.wait_for_selector(".bl-values[data-tab='Parameters'] tbody tr")
    tab.evaluate("() => document.fonts.ready.then(() => null)")
    tab.wait_for_timeout(500)
    return tab.evaluate(PARAMETERS_JS)


def test_a_long_value_is_cut_in_its_third_of_the_parameters_table_and_the_notes_stay_in_view(
    browser, server_on, durables_folder, noted_application
):
    context, tab = opened_on(browser, server_on, durables_folder, TENURE)
    try:
        drawn = parameters_drawn(tab)
    finally:
        context.close()
    heads, third = drawn["heads"], drawn["width"] / 3
    # Y and y_R, lists of 52 numbers, are cut in a Value column of at most
    # a third of the table, and the tab does not scroll sideways
    assert heads["Set"][2] <= third + 1 and heads["Value"][2] <= third + 1, heads
    assert (drawn["values"]["Y"][1], drawn["values"]["y_R"][1]) == (True, True), drawn["values"]
    assert drawn["values"]["Y"][0] > 500, drawn["values"]
    assert drawn["scroll"][0] <= drawn["scroll"][1], drawn["scroll"]
    # the column Note keeps the rest, in view
    assert heads["Note"][1] <= drawn["right"] + 1 and heads["Note"][2] > drawn["width"] / 4, heads
    # short values keep the width of their contents
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        short = parameters_drawn(tab)
    finally:
        context.close()
    assert short["heads"]["Value"][2] < short["width"] / 4, short["heads"]
    assert not any(cut for _, cut in short["values"].values()), short["values"]


# the lines that a test of the tables' measures adds to the stage file: a
# parameter of a long name, and notes of c and m that hold formulas taller
# than a line
MEASURED_LINES = (
    'replacement_rate_of_pension_income_after_retirement_age : (0,1) :: ["share of the wage"]',
    '(c) :: ["consumption \\(\\begin{pmatrix} c_1 \\\\ c_2 \\end{pmatrix}\\) per period"]',
    '(m) :: ["resources \\(\\displaystyle \\sum_{t=0}^{T} \\frac{1}{(1+r)^t}\\) of the period"]',
)
# the height of each row of the tables under the element `root`, by the
# row's identity or name
ROW_HEIGHTS_JS = """
(root) => Object.fromEntries(Array.from(
  document.querySelectorAll(`${root} tbody tr:has(td.bl-note-column)`),
  (row) => [row.dataset.identity || row.dataset.name, row.getBoundingClientRect().height]))
"""


def test_a_tall_formula_keeps_its_row_and_a_long_name_its_third_of_the_parameters_table(
    browser, server_on, tmp_path
):
    folder = repository_copy(BUFFER_STOCK_APPLICATION, tmp_path / "app")
    written = folder / NATURAL
    added = "\n".join(MEASURED_LINES)
    written.write_text(written.read_text(encoding="utf-8") + "\n" + added + "\n", "utf-8")
    context, tab = opened_on(browser, server_on, folder)
    try:
        # a formula of a note stays within its line, so every row is 24 px
        tab.evaluate("() => document.fonts.ready.then(() => null)")
        heights = tab.evaluate(ROW_HEIGHTS_JS, ".bl-class-tables")
        assert heights and set(heights.values()) == {24}, heights
        tab.set_viewport_size({"width": 1280, "height": 720})
        drawn = parameters_drawn(tab)
        rows = tab.evaluate(ROW_HEIGHTS_JS, ".bl-values[data-tab='Parameters']")
    finally:
        context.close()
    # the long name is cut in a third of the table, and the tab does not
    # scroll sideways
    assert set(rows.values()) == {24}, rows
    assert drawn["heads"]["Parameter"][2] <= drawn["width"] / 3 + 1, drawn["heads"]
    assert drawn["scroll"][0] <= drawn["scroll"][1], drawn["scroll"]


# the notes of m and k that open with a sign Markdown reads as a quotation
# or as a list
SIGNED_NOTES = {"m": "> 0 once the loan is issued", "k": "1. the first"}


def test_a_note_that_opens_with_a_sign_keeps_it_in_the_table_and_in_details(
    browser, server_on, tmp_path
):
    folder = repository_copy(BUFFER_STOCK_APPLICATION, tmp_path / "app")
    written = folder / NATURAL
    added = "".join(f'({name}) :: ["{note}"]\n' for name, note in SIGNED_NOTES.items())
    written.write_text(written.read_text(encoding="utf-8") + "\n" + added, encoding="utf-8")
    context, tab = opened_on(browser, server_on, folder)
    try:
        notes = tab.evaluate(TABLES_JS, ".bl-class-tables")["notes"]
        assert (notes["natural:dcsn:m"][0], notes["natural:arvl:k"][0]) == (
            SIGNED_NOTES["m"],
            SIGNED_NOTES["k"],
        ), notes
        # the row Note of the Details of each box
        choose_view(tab, "initial", "forward")
        note = ".bl-panel .bl-attribute[data-key='note'] .bl-note-text"
        shown = {}
        for node, name in (("natural:dcsn:m", "m"), ("natural:arvl:k", "k")):
            box = f'.bl-view-host .react-flow__node[data-id="{node}"] > div'
            tab.wait_for_selector(box, timeout=20_000)
            tab.click(box)
            wait_until(lambda: flow_handle(tab, "selection") == node, 10.0, f"{node} selected")
            tab.wait_for_timeout(1_500)
            shown[name] = tab.text_content(note, timeout=5_000).strip()
        assert shown == SIGNED_NOTES, shown
    finally:
        context.close()


def test_a_focused_name_s_band_returns_after_new_rows_and_after_a_resize(
    browser, server_on, tmp_path
):
    folder = repository_copy(BUFFER_STOCK_APPLICATION, tmp_path / "app")
    written = folder / NATURAL
    text = noted(written.read_text(encoding="utf-8")) + f'(m) :: ["{LONG_NOTE}"]\n'
    written.write_text(text, encoding="utf-8")
    cut = FIELD_ROW.format("natural:dcsn:m")
    band = ".bl-row-note .bl-row-note-name"
    context, tab = opened_on(browser, server_on, folder)
    try:
        tab.mouse.move(2, 2)
        # the name given the focus by the keyboard opens its band
        tab.focus(f"{cut} .bl-class-field")
        tab.keyboard.press("Shift+Tab")
        tab.keyboard.press("Tab")
        tab.wait_for_selector(".bl-row-note", timeout=5_000)
        # new rows from Python: the note of c changed on disk
        changed = text.replace('"consumption"', '"consumption per period"')
        written.write_text(changed, encoding="utf-8")
        wait_until(
            lambda: tab.evaluate(TABLES_JS, ".bl-class-tables")["notes"]["natural:dcsn:c"][0]
            == "consumption per period",
            60.0,
            "the new rows",
        )
        tab.wait_for_timeout(1_000)
        assert tab.locator(band).text_content(timeout=1_000) == "m"
        # a resize of the window
        tab.set_viewport_size({"width": 1500, "height": 950})
        tab.wait_for_timeout(1_000)
        assert tab.locator(band).text_content(timeout=1_000) == "m"
    finally:
        context.close()


def test_escape_in_an_entry_or_a_cell_of_the_tables_leaves_the_wide_panel_open(
    browser, server_on, noted_application
):
    add = '.bl-class-group[data-group="arvl/"] .bl-add-field [data-entry="field"]'
    cell = FIELD_ROW.format("natural:dcsn:m") + " .bl-class-set"
    wide = ".bl-classification.bl-wide"
    context, tab = opened_on(browser, server_on, noted_application)
    try:
        tab.wait_for_timeout(1_500)
        tab.click(".bl-region-wide")
        tab.wait_for_selector(wide)
        # Escape in the add row empties it alone
        tab.fill(add, "xyz")
        tab.press(add, "Escape")
        tab.wait_for_timeout(500)
        assert (tab.input_value(add), tab.locator(wide).count()) == ("", 1)
        # Escape in a set cell restores its set alone
        before = tab.input_value(cell)
        tab.fill(cell, "q")
        tab.press(cell, "Escape")
        tab.wait_for_timeout(500)
        assert (tab.input_value(cell), tab.locator(wide).count()) == (before, 1)
        # outside the tables, Escape closes the wide panel
        tab.evaluate("() => document.activeElement.blur()")
        tab.keyboard.press("Escape")
        tab.wait_for_selector(wide, state="detached", timeout=5_000)
    finally:
        context.close()


def test_a_stage_without_a_block_at_arrival_draws_no_arrival_table(
    browser, server_on, consport_folder
):
    perches = (
        "() => Array.from(document.querySelectorAll('.bl-class-perch'), (s) => s.dataset.perch)"
    )
    context, tab = opened_on(browser, server_on, consport_folder, SHARED_CONS)
    try:
        tab.wait_for_selector(".bl-class-tables .bl-class-row")
        assert tab.evaluate(perches) == ["dcsn", "cntn"]
        titles = tab.locator(".bl-class-perch-name").all_text_contents()
        titles = [title.strip() for title in titles]
        assert titles == ["∼ Decision", "≻ Continuation"], titles
    finally:
        context.close()
