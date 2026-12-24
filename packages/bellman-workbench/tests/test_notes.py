"""The notes of a stage file under Node (design pass 10 §9; AAS's brief of
12 October 2026, § Rendered annotation comments; unit N, Task 4).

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

import json
import re
from pathlib import Path

import pytest
from workbench_support import (
    BUFFER_STOCK_APPLICATION,
    choose_view,
    new_tab,
    node_output,
    open_workbench,
    shown_of,
    status_settled_on,
    wait_until,
)

from bellman.stage import INITIAL_IDS, elaborate_text
from bellman_workbench import app, model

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
# a row of the tab Fields, by the identity of its field
FIELD_ROW = '.bl-class-row[data-identity="{}"]'


def noted(text: str) -> str:
    """The stage text `text` with the lines NOTED_LINES added at its end."""
    return text + "\n" + "\n".join(NOTED_LINES) + "\n"


def notes_by_field(groups) -> dict:
    """The entries of each row's note, by the field, of the groups that the
    component of the tab Fields takes."""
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
    # the tab Fields reads the editor's text, as it reads its rows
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
    # the builders graphs draw no note
    assert [graph for graph in shown["graphs"] if graph["id"] not in INITIAL_IDS.values()] == [
        graph for graph in built["graphs"] if graph["id"] not in INITIAL_IDS.values()
    ]


def test_the_column_the_band_and_the_hover_of_a_box_print_the_notes_on_the_page(
    browser, server_on, buffer_stock_application
):
    written = buffer_stock_application / NATURAL
    written.write_text(noted(written.read_text(encoding="utf-8")), encoding="utf-8")
    name = FIELD_ROW.format("natural:dcsn:c") + " .bl-class-field"
    context, tab = new_tab(browser)
    try:
        open_workbench(tab, f"{server_on(buffer_stock_application)}?file={NATURAL}")
        wait_until(lambda: status_settled_on(tab, NATURAL), 90.0, f"{NATURAL} shown")
        # Notes pressed: the column Note of the tabs Fields and Parameters
        tab.click(".bl-notes-button")
        tab.wait_for_selector(".bl-class-tables.bl-notes-shown")
        cell = FIELD_ROW.format("natural:dcsn:c") + " td.bl-note-column"
        assert tab.text_content(cell) == "consumption"
        tab.locator(".bl-classification vscode-tab-header").nth(1).click()
        tab.wait_for_selector(".bl-values.bl-notes-shown")
        cell = ".bl-values-row[data-name='β'] td.bl-note-column"
        assert tab.text_content(cell) == "discount factor of the type"
        tab.locator(".bl-classification vscode-tab-header").nth(0).click()
        # Notes released: the band of a name under the pointer, which Escape
        # closes; the name carries no hover and describes its note
        tab.click(".bl-notes-button")
        tab.wait_for_selector(".bl-class-tables:not(.bl-notes-shown)")
        held = (tab.get_attribute(name, "title"), tab.get_attribute(name, "aria-description"))
        assert held[0] is None and held[1].endswith(", consumption"), held
        tab.hover(name)
        tab.wait_for_selector(".bl-row-note", timeout=5_000)
        band = [tab.text_content(f".bl-row-note-{part}") for part in ("name", "text")]
        assert band == ["c", "consumption"]
        tab.keyboard.press("Escape")
        tab.wait_for_selector(".bl-row-note", state="detached", timeout=5_000)
        # the hover of a variable's box in the graph Initial
        choose_view(tab, "initial", "forward")
        box = '.bl-view-host .react-flow__node[data-id="natural:arvl:k"] > div'
        tab.wait_for_selector(box, timeout=20_000)
        assert tab.get_attribute(box, "title") == "k≺\nassets · normalized"
    finally:
        context.close()
