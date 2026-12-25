"""Two tokens in the editor's coloring of stage files: the two colons, and
a call of a function of the language.

The tokenizer `js/codemirror/src/bl_language.js` is read as text and run
under Node over one line; a test that runs it is skipped when `node` is not
on the PATH. The tokenizer and the VS Code grammar each hold one pattern of
the names of `DERIVED_PARAMETER_CALLS`, the functions of the language.
"""

from __future__ import annotations

import json
import re

import pytest
from bellman.typing.declarations import DERIVED_PARAMETER_CALLS
from workbench_support import ROOT, WORKBENCH, node_output

LANGUAGE = WORKBENCH / "js/codemirror/src/bl_language.js"
GRAMMAR = ROOT / "editor/dynspec-vscode/syntaxes/dynspec.tmLanguage.json"

# the Node module: reads {language, line} on standard input and prints the
# tokens of the line, each as [text, token name]
NODE_SCRIPT = """
import { readFileSync } from "node:fs";

const input = JSON.parse(readFileSync(0, "utf8"));
// the stand-ins of the two imports: StreamLanguage.define returns the
// specification it is given, and every highlighting tag is one object
const standIns = `
const StreamLanguage = { define: (spec) => spec };
const syntaxTree = null;
const Tag = { define: () => ({}) };
const t = new Proxy(() => t, { get: () => t });
`;
const source = readFileSync(input.language, "utf8");
const imports = /^import .*;$/gm;
if (source.match(imports).length !== 2) throw new Error("not two import lines");
const body = standIns + source.replace(imports, "");
const { blLanguage } = await import(`data:text/javascript,${encodeURIComponent(body)}`);

// the members of CodeMirror's StringStream that the tokenizer reads, over
// one line
class Stream {
  constructor(string) {
    this.string = string;
    this.pos = 0;
    this.start = 0;
  }
  sol() { return this.pos === 0; }
  eatSpace() {
    const start = this.pos;
    while (/[\\s\\u00a0]/.test(this.string.charAt(this.pos))) this.pos++;
    return this.pos > start;
  }
  match(pattern, consume) {
    const found = this.string.slice(this.pos).match(pattern);
    if (found && found.index > 0) return null;
    if (found && consume !== false) this.pos += found[0].length;
    return found;
  }
  eat(character) {
    if (this.string.charAt(this.pos) !== character) return undefined;
    this.pos++;
    return character;
  }
  next() {
    if (this.pos < this.string.length) return this.string.charAt(this.pos++);
  }
  current() { return this.string.slice(this.start, this.pos); }
  skipToEnd() { this.pos = this.string.length; }
}

const stream = new Stream(input.line);
const state = blLanguage.startState();
const tokens = [];
while (stream.pos < stream.string.length) {
  stream.start = stream.pos;
  const name = blLanguage.token(stream, state);
  if (stream.pos === stream.start) throw new Error(`no token at ${stream.pos}`);
  tokens.push([stream.current(), name]);
}
console.log(JSON.stringify(tokens));
"""

# each row: a line, the token of its two colons, and the texts of the line
# that take the token `annotation`
ROWS = [
    pytest.param(
        "[id=policy, (m) : !dcsn -> (c) : !cntn] :: {",
        "bracket",
        [],
        id="two colons before the brace of a body",
    ),
    pytest.param(
        "c = m - a   :: [id=budget]",
        "annotation",
        ["::", "[id=budget]"],
        id="two colons before the annotation of a statement",
    ),
]


@pytest.mark.parametrize(("line", "colons", "annotated"), ROWS)
def test_two_colons_open_an_annotation_unless_the_brace_of_a_body_follows(
    node, line, colons, annotated
):
    tokens = node_output(node, NODE_SCRIPT, {"language": str(LANGUAGE), "line": line})
    assert [name for text, name in tokens if text == "::"] == [colons]
    assert [text for text, name in tokens if name == "annotation"] == annotated


def test_the_two_grammars_name_the_functions_of_the_language_as_the_package_does():
    names = "|".join(DERIVED_PARAMETER_CALLS)
    tokenizer = re.search(
        r"^const BUILTIN_CALL = /\^\((.*?)\)", LANGUAGE.read_text(encoding="utf-8"), re.MULTILINE
    )
    grammar = json.loads(GRAMMAR.read_text(encoding="utf-8"))["repository"]["builtin-call"]
    assert tokenizer.group(1) == names
    assert grammar["match"] == rf"\b({names})\b(?=\s*\()"


# each row: a line, and the token of the name `max` on it
MAX_ROWS = [
    pytest.param("q := max(β, R)", "builtinMath", id="a plain call of max"),
    pytest.param("v = max_{c}(u)", "builtinOperator", id="max written with a subscript"),
]


@pytest.mark.parametrize(("line", "token"), MAX_ROWS)
def test_a_plain_call_of_max_is_a_function_and_max_with_a_subscript_an_operator(
    node, line, token
):
    tokens = node_output(node, NODE_SCRIPT, {"language": str(LANGUAGE), "line": line})
    assert [name for text, name in tokens if text == "max"] == [token]
