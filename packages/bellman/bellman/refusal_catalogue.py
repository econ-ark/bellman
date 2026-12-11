"""The catalogue of the package's refusals: for each rule of the three
vocabularies of `bellman.refusals`, its entry, with its example run.

The four parts of a refusal are those every refusal supplies: `where`, the
file, line and column the refusal names, or its address where it carries no
position; `what`, the line of the example with a mark under the column, which
a refusal raised after construction has none of; `why`, the message, the
sentence in the model's words that says what is wrong; and `write`, the
action, the edit the check establishes, empty where it establishes none."""

from __future__ import annotations

import ast
import dataclasses
import functools
import hashlib
import inspect
import io
import os
import tempfile
import tokenize
from pathlib import Path

import bellman.refusals as rules_module
from bellman.factory.elaboration import elaborate_stage, elaborate_text
from bellman.factory.joins import forward_order
from bellman.factory.loading import load_stage, load_trellis
from bellman.factory.recipe import load_recipe
from bellman.factory.trellis import assemble_trellis, elaborate_trellis
from bellman.fold.conditions import numerical_law
from bellman.native.records import Refusal
from bellman.refusal_examples import CORPUS, EXAMPLES, corrected, write_registry
from bellman.refusals import (
    FACTORY_RULES,
    RULES,
    TARGET_RULES,
    ConstructionError,
    FactoryError,
    TargetError,
)
from bellman.stage.binding_verbs import calibrate, configure, methodize
from bellman.stage.denotations import card
from bellman.stage.grains import operators_of
from bellman.stage.kernels import kernel_of
from bellman.syntax.parse import marked_line

__all__ = (
    "REFERENCE_PAGE",
    "VOCABULARIES",
    "CatalogueEntry",
    "catalogue",
    "claims",
    "entry",
    "operation",
    "refusal_of",
    "text_of",
)


# --- the vocabularies, the operations and the published page ---

# The Refusals page of the published documentation, which anchors every rule
# of the three vocabularies by its name.
REFERENCE_PAGE = "https://econ-ark.github.io/bellman/Bellman-Sym/reference/refusals/"

# The three vocabularies in the order the catalogue writes them, each by the
# words the catalogue names it by, the name of its table in
# `bellman.refusals` and the table itself.
VOCABULARIES = (
    ("graph construction", "RULES", RULES),
    ("the names of the pieces", "TARGET_RULES", TARGET_RULES),
    ("the Bellman factory", "FACTORY_RULES", FACTORY_RULES),
)

# the rule of the parser, whose refusal the Workbench files under `parse`
PARSER_RULE = "syntax"


def operation(rule):
    """The operation that refuses under `rule`: `parse` for the rule of the
    parser, whichever operation reads the text, and otherwise the operation
    `_PROVOKERS` gives the way the rule's example is provoked; the empty
    string where the table holds no example of the rule."""
    if rule == PARSER_RULE:
        return "parse"
    example = EXAMPLES.get(rule)
    return "" if example is None else _PROVOKERS[example.provokes][0]


@functools.cache
def claims():
    """The claim each rule of the three vocabularies states, by its name:
    the comment lines written above the rule's name in the tuple of its
    vocabulary in `refusals.py`, joined, read from the module's source. A
    rule written without a comment has the empty claim."""
    source = inspect.getsource(rules_module)
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    tables = {table for _, table, _ in VOCABULARIES}
    found, comment, inside, depth = {}, [], False, 0
    for index, token in enumerate(tokens):
        if not inside:
            if (
                token.type == tokenize.NAME
                and token.string in tables
                and token.start[1] == 0
                and tokens[index + 1].string == "="
            ):
                inside = True
            continue
        if token.type == tokenize.OP and token.string in "([{":
            depth += 1
        elif token.type == tokenize.OP and token.string in ")]}":
            depth -= 1
            if depth == 0:
                inside, comment = False, []
        elif token.type == tokenize.COMMENT:
            comment.append(token.string.lstrip("#").strip())
        elif token.type == tokenize.STRING:
            found[ast.literal_eval(token.string)] = " ".join(comment)
            comment = []
    return found


# --- the catalogue and the four parts of a refusal ---


@dataclasses.dataclass(frozen=True, kw_only=True)
class CatalogueEntry:
    """The entry of one rule of the package: the rule, its vocabulary, the
    operation that refuses under it, its condition, its example, the four
    parts of the refusal the example provokes, and that refusal as printed.

    `rule` is the rule's name, the fragment of its entry on the published
    page, and `vocabulary` the closed vocabulary it belongs to, `graph
    construction`, `the names of the pieces` or `the Bellman factory`;
    `operation` is the operation that refuses under the rule, as `operation`
    reads it; `condition` is the claim the rule states, as `claims` reads
    it; `example` is the rule's `Example` of `bellman.refusal_examples`,
    None where the table holds none. `where`, `what`, `why` and `write` are
    the four parts of the refusal the example provokes, as the module
    docstring describes them, and `refusal` is that refusal as a reader
    meets it; where the example is not run or provokes no refusal, `refusal`
    and three of the parts are empty and `why` holds the reason. `corrected`
    is the outcome of the example's corrected form run through the operation
    that refused the example: empty where it passes; otherwise `still
    refused:` and the first line of the refusal it still provokes, or `not
    run:` and the reason, which the printed entry then shows. The printed
    entry labels the four parts as those of the package's example, since
    they stand beside a refusal of the reader's own file in the Workbench."""

    rule: str
    vocabulary: str
    operation: str
    condition: str
    example: object
    where: str
    what: str
    why: str
    write: str
    refusal: str
    corrected: str = ""

    def __str__(self):
        named = f"{self.vocabulary}; {self.operation}" if self.operation else self.vocabulary
        lines = [f"{self.rule}  ({named})"]
        if self.condition:
            lines.append(f"  condition  {self.condition}")
        if self.refusal:
            lines += [
                "  example  the package's example of the rule, and the refusal it provokes:",
                f"  where  {self.where}",
            ]
        if self.what:
            lines += ["  what", self.what]
        lines.append(f"  why    {self.why}")
        if self.write:
            lines.append(f"  write  {self.write}")
        if self.corrected:
            lines.append(f"  corrected  {self.corrected}")
        return "\n".join(lines)

    __repr__ = __str__


class Catalogue(tuple):
    """Every rule of the three vocabularies with its entry, in the order the
    vocabularies write them; a tuple of `CatalogueEntry` records that prints
    as the catalogue of the rules."""

    def __str__(self):
        return "\n\n".join(str(entry) for entry in self)

    __repr__ = __str__


def catalogue():
    """Every rule of the three vocabularies with its entry (`entry`), in the
    order the vocabularies write them, each rule's example run and its
    corrected form run through the operation that refused the example."""
    return Catalogue(entry(rule) for _, _, table in VOCABULARIES for rule in table)


def entry(rule):
    """The entry of one rule, a `CatalogueEntry`: its vocabulary, the
    operation that refuses under it, its condition, its example and the four
    parts of the refusal the example provokes, from the installed package,
    that example alone run and its corrected form run through the operation
    that refused it. A rule whose example is not run (`_not_run`), and one
    whose example provokes no refusal, is answered with the reason in place
    of the parts, so that the catalogue names it rather than passing over
    it. A name no vocabulary holds, such as the rule of a check an
    elaboration records without refusing, `unread-input`, has no entry:
    None."""
    vocabulary = next((words for words, _, table in VOCABULARIES if rule in table), None)
    if vocabulary is None:
        return None
    example = EXAMPLES.get(rule)
    parts = dict(
        rule=rule,
        vocabulary=vocabulary,
        operation=operation(rule),
        condition=claims().get(rule, ""),
        example=example,
    )
    reason = _not_run(example)
    refusal = None if reason else refusal_of(example)
    if refusal is None:
        return CatalogueEntry(
            **parts,
            where="",
            what="",
            why=reason or "the example provokes no refusal",
            write="",
            refusal="",
        )
    return CatalogueEntry(
        **parts,
        refusal=str(refusal),
        corrected=still_refused(example),
        **_four_parts(example, refusal),
    )


def refusal_of(example):
    """The refusal `example` provokes, or None where the package does not
    refuse it."""
    try:
        result = _provoke(example)
    except (ConstructionError, TargetError, FactoryError) as refused:
        return refused
    if isinstance(result, Refusal):
        return ConstructionError(result.reason, **result.diagnostic)
    return None


def still_refused(example):
    """What the corrected form of `example` provokes when it is run through
    the operation that refused the example: the empty string where it
    passes; `still refused:` and the first line of the refusal where the
    package still refuses it; and `not run:` and the reason where the form
    reads a stage file this installation does not hold, the table gives no
    corrected form or the operation fails for another reason."""
    try:
        form = corrected(example)
        reason = _not_run(form)
        refusal = None if reason else refusal_of(form)
    except Exception as error:  # the table's gap or the operation's own failure
        first = str(error).splitlines()[0] if str(error) else ""
        return f"not run: {type(error).__name__}: {first}"
    if reason:
        return f"not run: {reason}"
    return "" if refusal is None else f"still refused: {str(refusal).splitlines()[0]}"


def _not_run(example):
    """Why `example` is not run, or the empty string where it is."""
    if example is None:
        return "no example of this rule stands in the table"
    absent = [path for path in _repository_files(example) if not (ROOT / path).is_file()]
    if absent:
        return (
            f"the example reads the stage file {absent[0]} of the repository, which this "
            f"installation does not hold"
        )
    return ""


def _repository_files(example):
    """The stage files of the repository `example` reads, each a path from
    the repository's root."""
    files = [CORPUS.get(example.corpus, example.corpus)] if example.corpus else []
    files += [CORPUS[name] for name in example.stages.values()]
    if example.path in CORPUS.values():
        files.append(example.path)
    return files


def _four_parts(example, refusal):
    """The four parts of one refusal, as the module docstring describes them,
    by the names of the fields of `CatalogueEntry`."""
    if isinstance(refusal, FactoryError):
        where = ", ".join(
            part
            for part in (
                refusal.file,
                None if refusal.address is None else f"address {refusal.address!r}",
            )
            if part
        )
        return dict(where=where, what=refusal.written, why=refusal.message, write=refusal.write)
    if isinstance(refusal, TargetError):
        return dict(
            where=f"stage {refusal.stage!r}, target {refusal.target!r}",
            what="",
            why=refusal.message,
            write=refusal.write or "",
        )
    # the file, the line and the column in words: the position as an editor
    # reads it stands in `refusal`, and the spelling of a position is written
    # by `ConstructionError` and nowhere else
    where = (
        f"address {refusal.address!r}"
        if refusal.line is None
        else f"{refusal.file}, line {refusal.line}, column {refusal.column}"
        + (f" (address {refusal.address!r})" if refusal.address else "")
    )
    write = refusal.write or ""
    written = getattr(refusal, "parts", None)
    if written is not None:
        # `syntax.parse.syntax_refusal` stores the two parts of a refusal
        # under the rule `syntax` on the refusal, and they are read there
        return dict(where=where, what=written.what, why=written.why, write=write)
    # a refusal at a line of an addition marks the addition's text
    what = (
        ""
        if refusal.line is None
        else marked_line(_text_in(example, refusal.file), refusal.line, refusal.column)
    )
    return dict(where=where, what=what, why=refusal.message, write=write)


def _text_in(example, file):
    """The text of the example's file `file`: the addition at that origin,
    else the stage text."""
    text, additions = _edited_texts(example)
    return next((held for origin, held in additions if origin == file), text)


# --- the calls that provoke a refusal ---

# the name by which a refusal of an example addresses the example registry,
# whatever directory holds it
REGISTRY_NAME = "registry"


# The root of the repository, from which an example reads a stage file of
# `CORPUS`: the variable the repository's commands export, and otherwise the
# checkout this package stands in. An installation outside the checkout
# holds no such file, and the entry of such an example gives the reason in
# place of the four parts (`_not_run`).
ROOT = Path(os.environ.get("BELLMAN_DDSL_ROOT") or Path(__file__).resolve().parents[3])


def _provoke(example):
    """Ask of the example's stage, registry or trellis what its rule refuses:
    the call `_PROVOKERS` holds for the example's word `provokes`."""
    if example.provokes not in _PROVOKERS:
        raise ValueError(f"{example.provokes!r} is no way of provoking a refusal")
    _, call = _PROVOKERS[example.provokes]
    return call(example)


def _from_registry(example, call):
    """`call` on the example registry of `example`, a refusal naming the
    directory as `REGISTRY_NAME`."""
    directory = _registry(tuple(sorted(example.files.items())))
    try:
        return call(directory)
    except FactoryError as refused:
        # the example registry is addressed by the fixed relative name
        # `registry`, so that the catalogue and the page that prints it do not
        # depend on the machine
        for part in ("file", "message", "written", "write"):
            if isinstance(getattr(refused, part), str):
                setattr(
                    refused, part, getattr(refused, part).replace(str(directory), REGISTRY_NAME)
                )
        raise


def _one_period(example):
    """The elaboration of a trellis of one period of the corpus stages the
    example names, by key, with its connectors."""
    stages = {key: load_stage(ROOT / CORPUS[name]) for key, name in example.stages.items()}
    return elaborate_trellis(
        {"periods": [{"stages": stages, "connectors": example.connectors}], "inter_connectors": []}
    )


def _one_period_order(example):
    """The computation order of one constructed period. A connector cycle
    remains on the model and prevents this order."""
    trellis = _one_period(example)
    return forward_order(trellis["periods"][0], "periods[0]")


def _stage(example):
    """The stage the example's text constructs."""
    return _stage_of_text(text_of(example), example.origin)


def _same_version(example):
    """The kernel, on the example's stage, of the first operator box of that
    same stage."""
    # the call `other-version` refuses, made as the version admits it
    stage = _stage(example)
    return kernel_of(stage, operators_of(stage)[0])


def _stage_path(path):
    """The path `load_stage` reads for an example: a path that names a file
    of the repository from the repository root, and any other as written."""
    # a path refused before it is opened names no directory of the machine
    return ROOT / path if (ROOT / path).is_file() else path


def _methodized(example):
    """The example's stage methodized with the addition `methods`, a mapping
    holding its text and its origin."""
    return methodize(_stage(example), example.methods)


def _readings(stage, inputs):
    """The function reading of each continuation input that `inputs` names,
    read at the continuation perch, with its value."""
    return {stage.cntn[name].func: value for name, value in inputs.items()}


def _specified_supply(example):
    """The example's stage methodized with the addition `methods`,
    calibrated and configured with nothing, with the example's inputs
    supplied."""
    stage = configure(calibrate(_methodized(example), {}), {})
    return stage.supply(_readings(stage, example.inputs))


def _fresh_stage(example):
    """The stage the example's text constructs, elaborated anew, so that its
    boxes are other objects than those of `_stage`."""
    return elaborate_text(text_of(example), example.origin)


def _unioned(example):
    """The example's stage text elaborated with its additions unioned into it,
    the stage text standing in the file `t.bl`."""
    text, additions = _edited_texts(example)
    return elaborate_stage(
        {
            "stage": {"text": text, "origin": "t.bl"},
            "calibration": {},
            "settings": {},
            "methods": [{"text": held, "origin": origin} for origin, held in additions],
        }
    )


def _other_version(example):
    """The kernel, on the example's stage, of a box of a second version of
    that stage, a stage of the same text elaborated anew and calibrated."""
    stage = _stage(example)
    return kernel_of(stage, operators_of(calibrate(_fresh_stage(example), {"ρ": 2.0}))[0])


# Each word an example's `provokes` may hold, with the operation that
# refuses under the example's rule and the call that provokes its refusal.
# The operation is the word of the Workbench for what it runs, `elaborate`,
# `methodize`, `configure`, `connect` or `read`, where an author meets the
# refusal through an operation of the Workbench, and `query` where a Python
# caller meets it through a query of the stage object, whichever query the
# example makes, since several queries refuse under one such rule
# (`operation`).
_PROVOKERS = {
    "numerical-law": (
        "query", lambda example: numerical_law(
            _stage(example), builder=example.target,
            inputs=_readings(_stage(example), example.inputs) or None,
        ),
    ),
    "check_inputs": (
        "query",
        lambda example: _stage(example).check_inputs(_readings(_stage(example), example.inputs)),
    ),
    "supply": (
        "query", lambda example: _stage(example).supply(_readings(_stage(example), example.inputs))
    ),
    "specified_supply": ("query", lambda example: _specified_supply(example)),
    "load_recipe": (
        "read",
        lambda example: _from_registry(
            example, lambda directory: load_recipe(directory, example.recipe, **example.fills)
        ),
    ),
    "assemble_trellis": (
        "connect",
        lambda example: _from_registry(
            example,
            lambda directory: assemble_trellis(directory, example.recipe, **example.fills),
        ),
    ),
    "load_trellis": (
        "read",
        lambda example: _from_registry(
            example, lambda directory: load_trellis(directory / example.file)
        ),
    ),
    "elaborate_stage": ("elaborate", lambda example: elaborate_stage(example.record)),
    "load_stage": ("read", lambda example: load_stage(_stage_path(example.path))),
    "elaborate_trellis": ("connect", _one_period),
    "forward_order": ("connect", _one_period_order),
    "elaborate": ("elaborate", _stage),
    "func": ("query", lambda example: kernel_of(_stage(example), example.target).func),
    "kernel": ("query", lambda example: kernel_of(_stage(example), example.target)),
    "card": ("query", lambda example: card(_stage(example), example.target)),
    "methodize": ("methodize", _methodized),
    "configure-option": (
        "configure",
        lambda example: configure(_methodized(example), example.settings),
    ),
    "configure-addition": (
        "configure",
        lambda example: configure(_unioned(example), example.settings),
    ),
    "other-version": ("query", _other_version),
    "same-version": ("query", _same_version),
    "union": ("elaborate", _unioned),
}


# --- the stage text of an example, and its registry ---


def text_of(example):
    """The stage text of `example`: the text it writes, or the stage file it
    names with its changes applied, and then its `edits` that fall on the
    stage text. A line the file no longer holds is refused, so that a change
    to a stage file is read here and not silently dropped."""
    return _edited_texts(example)[0]


def _edited_texts(example):
    """The stage text and the additions of `example` with its `edits`
    applied, each edit to the one text that holds its line once."""
    if example.corpus:
        text = _corpus_text(example.corpus)
        for written, changed in example.changes:
            if text.count(written) != 1:
                raise ValueError(f"{example.corpus} no longer holds the line {written!r} once")
            text = text.replace(written, changed)
    else:
        text = example.text
    texts = [text] + [held for _, held in example.additions]
    for written, changed in example.edits:
        holders = [index for index, held in enumerate(texts) if held.count(written) == 1]
        if len(holders) != 1:
            raise ValueError(
                f"the example of {example.rule!r} holds the line {written!r} once in "
                f"{len(holders)} of its texts, and an edit falls on one"
            )
        texts[holders[0]] = texts[holders[0]].replace(written, changed)
    additions = tuple((origin, held) for (origin, _), held in zip(example.additions, texts[1:]))
    return texts[0], additions


# the examples share their stage texts, so a text is elaborated once for the
# catalogue; the reader is the factory's one `elaborate_text`
_stage_of_text = functools.lru_cache(maxsize=8)(elaborate_text)


@functools.lru_cache(maxsize=32)
def _registry(items):
    """A registry directory of `REGISTRY_FILES` with the files `items`
    replacing entries, written once per process."""
    digest = hashlib.sha256(repr(items).encode("utf-8")).hexdigest()[:12]
    return write_registry(Path(tempfile.gettempdir()) / f"bellman-registry-{digest}", dict(items))


def _corpus_text(name):
    """The text of the stage file `name`, a key of `CORPUS` or a path in the
    repository."""
    return (ROOT / CORPUS.get(name, name)).read_text(encoding="utf-8")
