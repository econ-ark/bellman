"""Write the recordings and the tables of digests that the tests of the
recordings compare, or the files of a commit for a comparison between two
commits.

Run from `packages/bellman` with the project interpreter, at the commit the
files are to describe. Run as a script, the file reads the package `bellman`
of the repository that holds it, whatever copy the environment has installed.
The script has two uses. Run with neither option, it prints its usage and
exits with a non-zero status.

1. With `--corpus` it writes the recordings and the two tables of digests
   that the tests of the recordings, in `tests/test_applications.py`,
   compare:

       python tests/snapshot/record.py --corpus

   For the stage file of each of the eight corpus stages of `CORPUS` in
   `application_files.py`, it writes two recordings in
   `tests/snapshot/corpus/<application>/`, at the paths that
   `recording_path` gives: the printed text of the elaborated stage
   `<file>.bl.printed.txt`, which `stage_printed_text` returns, and the text
   of the stage's graphs `<file>.bl.graphs.txt`, which `graphs_text`
   returns. It then writes two tables beside this file. The table
   `parsed_term_digests.json` holds the digest (`digest`) of the text of the
   parsed term of every stage file under `applications/`. The table
   `printed_text_digests.json` holds the digests that
   `digests_of_printed_text` gives of the printed text of each other stage
   file that elaborates, and of the printed text of the adjuster stage: the
   adjuster's consumption stage of the durables model, in the file
   `ADJUSTER_CONS_WITH_EGM_LINES_FILE` of the fixtures of the tests. A stage
   file elaborates unless the mapping `REFUSED_STAGE_FILES` of
   `corpus_cases.py` holds it as refused.

   `--corpus FOLDER` writes in FOLDER the parsed term `<file>.bl.ast.json`
   of every stage file, the printed text of every stage file that
   elaborates, the text of the graphs of the eight corpus stage files, and
   the printed text of the adjuster stage, at
   `ADJUSTER_CONS_PRINTED_TEXT_PATH`. Each file stands at its path relative
   to the folder of the recordings. It writes no table. Run at two commits
   with two folders, it shows what a change did to a parsed term or to a
   printed text, of which the tests store the digests alone.

2. With `--encodings FOLDER` it writes the encoding of every stage file
   that elaborates in FOLDER, so that a person can compare the encodings of
   two commits:

       python tests/snapshot/record.py --encodings FOLDER

   Each encoding stands at `<application>/<file>.bl.stage.json`, as the
   text that `encoding_as_stored` returns. FOLDER must lie outside the
   repository. The tests store no encoding; `validate_encodings.py` records
   the digests of each.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
if __name__ == "__main__":
    from snapshot import put_this_checkout_first

    put_this_checkout_first()

from application_files import (  # noqa: E402
    ADJUSTER_CONS_WITH_EGM_LINES_FILE,
    CORPUS,
    ROOT,
    STAGE_FILES,
)
from printed_text import PrintedStage, refusal_text  # noqa: E402
from stage_builders import origin_of, stage_from_file  # noqa: E402
from stage_graphs import (  # noqa: E402
    GRAINS,
    boxes_with_wires,
    graph_handle,
    graphs_inside,
    graphs_of,
    interior_of,
    port_wires,
    wire_sorts,
)

from snapshot.corpus_cases import REFUSED_STAGE_FILES  # noqa: E402

APPLICATIONS = ROOT / "applications"
# the folder of the recordings that the tests of the recordings compare, with
# one folder for the application of each corpus stage
CORPUS_RECORDINGS = HERE / "corpus"
# the stage file of the adjuster stage among the fixtures of the tests
ADJUSTER_STAGE_FILE = ROOT / ADJUSTER_CONS_WITH_EGM_LINES_FILE
# the key of the adjuster stage in the table of the printed texts
ADJUSTER_CONS_KEY = f"fixtures/{ADJUSTER_STAGE_FILE.name}"
# the path, relative to a folder that `--corpus FOLDER` writes, of the
# printed text of the adjuster stage
ADJUSTER_CONS_PRINTED_TEXT_PATH = Path(ADJUSTER_CONS_KEY + ".printed.txt")
# the table of the digests of the parsed terms of all stage files
TERM_DIGESTS_FILE = HERE / "parsed_term_digests.json"
# the table of the digests of the printed texts that the folder of the
# recordings does not hold
PRINTED_DIGESTS_FILE = HERE / "printed_text_digests.json"
# the command, run from packages/bellman, that writes every recording under
# the folder of the recordings, and the two tables of digests
WRITE_RECORDINGS_COMMAND = "python tests/snapshot/record.py --corpus"
# the command, run from packages/bellman, that writes in FOLDER the parsed
# term of every stage file of a commit and the printed text of every stage
# file that elaborates
WRITE_FOLDER_COMMAND = "python tests/snapshot/record.py --corpus FOLDER"
# the command, run from packages/bellman, that writes the encodings of the
# stage files of a commit in FOLDER, outside the repository
WRITE_ENCODINGS_COMMAND = "python tests/snapshot/record.py --encodings FOLDER"
# the instruction for a file under the folder of the recordings that no test
# compares
DELETE_BY_HAND_INSTRUCTION = (
    f"The command {WRITE_RECORDINGS_COMMAND} writes files and removes none: delete each of these "
    "files by hand."
)


def _within_applications(stage_path):
    """The path of the stage file `stage_path` relative to `applications/`;
    `stage_path` is absolute or relative to the repository."""
    path = Path(stage_path)
    return path.relative_to(APPLICATIONS if path.is_absolute() else "applications")


def recording_path(stage_path, suffix):
    """The path of a recording of the stage file `stage_path`: the file's name
    and `suffix`, in its application's folder under `CORPUS_RECORDINGS`."""
    within = _within_applications(stage_path)
    return CORPUS_RECORDINGS / within.parts[0] / (within.name + suffix)


def elaborates(stage_path):
    """Whether the tests of the recordings elaborate the stage file
    `stage_path`: whether `REFUSED_STAGE_FILES` does not hold it."""
    return _within_applications(stage_path).as_posix() not in REFUSED_STAGE_FILES


# the suffix of the text of the graphs of a corpus stage
GRAPHS_SUFFIX = ".graphs.txt"
# the stage files of the eight corpus stages, in the order of `CORPUS`
CORPUS_STAGE_FILES = [ROOT / path for path in CORPUS.values()]


def compared_suffixes(stage_path):
    """The suffixes of the recordings of the stage file `stage_path` that the
    tests of the recordings compare."""
    if APPLICATIONS / _within_applications(stage_path) in CORPUS_STAGE_FILES:
        return (".printed.txt", GRAPHS_SUFFIX)
    return ()


# the stage files that the tests of the recordings elaborate
ELABORATED_FILES = [src for src in STAGE_FILES if elaborates(src)]


def left_over_files(folder=CORPUS_RECORDINGS):
    """The files under `folder`, with no part of their path beginning with a
    dot, that are no recording the tests compare, as sorted relative paths."""
    compared = {
        recording_path(src, suffix).relative_to(CORPUS_RECORDINGS)
        for src in STAGE_FILES
        for suffix in compared_suffixes(src)
    }
    folder = Path(folder)
    return sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if path.is_file()
        and not any(part.startswith(".") for part in path.relative_to(folder).parts)
        and path.relative_to(folder) not in compared
    )


def term_text(term):
    """The text of a parsed term: `to_json` of the term, written as JSON
    indented by two spaces, with one newline at its end."""
    from bellman.syntax.lower import to_json

    return json.dumps(to_json(term), indent=2, ensure_ascii=False) + "\n"


def parsed_term_text(text, origin):
    """The text of the parsed term of the stage text `text` whose source is
    named `origin`."""
    from bellman.syntax.lower import parse_with_spans

    return term_text(parse_with_spans(text, origin).term)


def digest(data: bytes) -> str:
    """The digest of `data` that a table of digests holds: the first 16
    hexadecimal characters, 64 bits, of its SHA-256 digest."""
    return hashlib.sha256(data).hexdigest()[:16]


def digest_key(stage_path) -> str:
    """The key of the stage file `stage_path` in a table of digests,
    `<application>/<file>.bl`."""
    return recording_path(stage_path, "").relative_to(CORPUS_RECORDINGS).as_posix()


# the stage files whose printed text the table `printed_text_digests.json`
# holds by its digests, by their keys in the table: each stage file that
# elaborates and is none of `CORPUS_STAGE_FILES`, and the adjuster stage
PRINTED_DIGEST_FILES = {
    digest_key(src): src for src in ELABORATED_FILES if src not in CORPUS_STAGE_FILES
}
PRINTED_DIGEST_FILES[ADJUSTER_CONS_KEY] = ADJUSTER_STAGE_FILE


def term_digests():
    """The table that `parsed_term_digests.json` holds: for every stage file,
    refused or not, the digest of the text of its parsed term."""
    table = {}
    for src in STAGE_FILES:
        path = APPLICATIONS / _within_applications(src)
        text = parsed_term_text(path.read_text(encoding="utf-8"), origin_of(path))
        table[digest_key(src)] = digest(text.encode("utf-8"))
    return table


def recorded_table(path):
    """The table of digests that the file at `path` holds, or an empty
    mapping when the file is missing."""
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


# the end of each failure message of a table of digests: the command that
# writes the recordings and the two tables again
WRITE_AGAIN = (
    "run from packages/bellman the command that writes the recordings and the tables again: "
    f"{WRITE_RECORDINGS_COMMAND}"
)


def term_digest_message(relative, recorded):
    """The failure message for the stage file of key `relative`, whose parsed
    term's digest differs from `recorded`, None if none is recorded."""
    if recorded is None:
        return (
            f"{relative}: {TERM_DIGESTS_FILE.name} records no digest of the parsed term of this "
            f"stage file.\nAfter reading the stage file, {WRITE_AGAIN}"
        )
    return (
        f"{relative}: the digest of the text of the parsed term differs from "
        f"{TERM_DIGESTS_FILE.name}.\n"
        "Where no printed text shows the change, read it by running from packages/bellman "
        f"{WRITE_FOLDER_COMMAND} at the commit before the change and at the commit after it, "
        "with a new FOLDER each time, and by comparing the files <application>/<file>.bl.ast.json "
        "of the two folders.\n"
        f"After reading the change, {WRITE_AGAIN}"
    )


def write_table(path, table):
    """Write the table of digests `table` at `path` as JSON, with its keys
    sorted, and return the path written."""
    text = json.dumps(table, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return write_recording(path, text)


def encoding_as_stored(stage):
    """The text of the encoding of a stage, which `write_encodings` writes and
    whose digests `validate_encodings.py` records."""
    return json.dumps(stage.encoding(), ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"


# the line that opens the section of one card in a printed text is the
# card's title between these two marks
SECTION_MARKS = ("==== ", " ====")
# that line, read back with the title as its one group
SECTION_LINE = re.compile("(.*)".join(re.escape(mark) for mark in SECTION_MARKS))
# the one line that `graphs_text` writes as the body of a section whose body
# equals that of an earlier section, read back with the earlier section's
# title as its one group
SAME_AS_LINE = re.compile("the same as (.*)")


def stage_printed_text(stage):
    """The printed text of a stage: `str(stage)`, then for each card a blank
    line, the line `==== <title> ====` and the card's text."""
    before, after = SECTION_MARKS
    lines = [str(stage)]
    for title, text, _ in PrintedStage(stage).cards:
        lines += ["", f"{before}{title}{after}", text]
    return "\n".join(lines).rstrip("\n") + "\n"


def digests_of_printed_text(text):
    """The digests of the printed text `text`, read from its section lines, of
    the whole text, of the stage's own text, and of each card by its title."""
    lines = text.removesuffix("\n").split("\n")
    starts = [index for index, line in enumerate(lines) if SECTION_LINE.fullmatch(line)]

    def part(first, end):
        held = lines[first:end]
        if end < len(lines) and held and held[-1] == "":
            held = held[:-1]
        return digest("\n".join(held).encode("utf-8"))

    cards = {}
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        title = SECTION_LINE.fullmatch(lines[start]).group(1)
        if title in cards:
            raise ValueError(
                f"The printed text has two cards titled {title!r}; a table of digests holds "
                "one digest for each title."
            )
        cards[title] = part(start + 1, end)
    own = part(0, starts[0] if starts else len(lines))
    return {"text": digest(text.encode("utf-8")), "own text": own, "cards": cards}


def printed_text_digests():
    """The table that `printed_text_digests.json` holds: for each stage file of
    `PRINTED_DIGEST_FILES`, the digests of the printed text of its stage."""
    return {
        key: digests_of_printed_text(stage_printed_text(stage_from_file(src)))
        for key, src in PRINTED_DIGEST_FILES.items()
    }


def printed_digest_message(relative, recorded, live):
    """The failure message for the stage file of key `relative`, whose printed
    text's digests `live` differ from `recorded`, None if none is recorded."""
    if recorded is None:
        return (
            f"{relative}: {PRINTED_DIGESTS_FILE.name} records no digests of the printed text of "
            f"this stage file.\nAfter reading its printed text, {WRITE_AGAIN}"
        )
    held, now = recorded["cards"], live["cards"]
    same_own_text = recorded["own text"] == live["own text"]
    lines = [
        f"{relative}: the digests of the printed text differ from {PRINTED_DIGESTS_FILE.name}.",
        f"The stage's own text {'does not differ' if same_own_text else 'differs'}.",
    ]
    differing = [title for title in held.keys() & now.keys() if held[title] != now[title]]
    for lead, titles in (
        ("These cards differ", differing),
        ("These cards of the live text are not in the table", now.keys() - held.keys()),
        ("These cards of the table are not in the live text", held.keys() - now.keys()),
    ):
        if titles:
            quoted = ", ".join(f'"{title}"' for title in sorted(titles))
            lines.append(f"{lead}: {quoted}.")
    if same_own_text and held == now:
        lines.append("Only the digest of the whole text differs: the order of the cards changed.")
    lines.append(
        f"Read the change by running from packages/bellman {WRITE_FOLDER_COMMAND} at the commit "
        "before the change and at the commit after it, with a new FOLDER each time, and by "
        f"comparing the files {relative}.printed.txt of the two folders."
    )
    lines.append(f"After reading the change, {WRITE_AGAIN}")
    return "\n".join(lines)


def graphs_text(stage) -> str:
    """The text of the graphs of a stage, which `graphs_of` gives, as sections
    that open with `==== <title> ====`, separated by blank lines."""
    from bellman.refusals import NotConstructed

    graphs = list(graphs_of(stage))
    # the sorts as the keys of a mapping, kept in the order first met
    sorts = {}
    for *_, graph in graphs:
        if not isinstance(graph, NotConstructed):
            for _, held in graphs_inside(graph, ""):
                for sort in wire_sorts(held):
                    sorts.setdefault(repr(sort))
    sections = [
        ("wires", list(sorts)),
        ("conditions of the stage", condition_lines(stage.obligations())),
    ]
    for level, direction, grain, graph in graphs:
        where = f"{level} {direction}"
        # the conditions of a level and direction stand before its first grain
        if grain == GRAINS[0]:
            conditions = graph_handle(stage, level, direction).obligations()
            sections.append((f"{where}: conditions", condition_lines(conditions)))
        if isinstance(graph, NotConstructed):
            sections.append((f"{where} {grain}: refused", [refusal_text(graph)]))
        else:
            sections.append((f"{where} {grain}: listing", str(graph).split("\n")))
            sections.append((f"{where} {grain}: wiring", wiring_lines(graph)))
    before, after = SECTION_MARKS
    # the title of the earliest section with each body, by the body
    earliest = {}
    lines = []
    for title, body in sections:
        text = "\n".join(body)
        first = earliest.setdefault(text, title)
        written = text if first == title else f"the same as {first}"
        lines += ["", f"{before}{title}{after}", written]
    return "\n".join(lines[1:]) + "\n"


def condition_lines(conditions):
    """The lines that write the conditions `conditions`, which the package
    returns for a stage or for one of its graphs."""
    from bellman.typing.typed_expressions import obligation_entry

    lines = []
    for item in conditions:
        entries = "; ".join(obligation_entry(entry) for entry in item.entries)
        lines.append(f"{item.condition} ({item.status}): {entries or 'none'}")
        if item.explanation:
            lines.append(f"    {item.explanation}")
    return lines or ["none"]


def wiring_lines(graph, indent=""):
    """The lines that write the wiring of the graph `graph`, each line after
    `indent`."""
    from bellman.stage.grains import kind_of

    sorts = wire_sorts(graph)

    def listed(names):
        return ", ".join(names) or "none"

    def identities(wires):
        return listed(str(sorts[wire].identity) for wire in wires)

    inputs, outputs = port_wires(graph)
    lines = [f"{indent}inputs: {identities(inputs)}", f"{indent}outputs: {identities(outputs)}"]
    for box, read, written in boxes_with_wires(graph):
        kind = kind_of(box)
        lines.append(f"{indent}{box.name}" + ("" if kind is None else f" [{kind}]"))
        lines.append(f"{indent}    reads: {identities(read)}")
        lines.append(f"{indent}    writes: {identities(written)}")
        data = getattr(box, "data", None)
        if isinstance(data, tuple) and data:
            lines.append(f"{indent}    refers to: {listed(str(reference) for reference in data)}")
        elif hasattr(data, "inputs"):
            # a block of an initial diagram, whose data hold its header
            lines.append(f"{indent}    declares: {listed(sort.name for sort in data.inputs)}")
        interior = interior_of(box)
        if interior is not None:
            lines.append(f"{indent}    inside:")
            lines += wiring_lines(interior, indent + "        ")
    return lines


def _section_of_line(lines, index):
    """The section of a text, given as its `lines`, that holds the line at
    `index`, named by its title, or the stage's own text."""
    for line in reversed(lines[: index + 1]):
        opening = SECTION_LINE.fullmatch(line)
        if opening:
            return f'the section "{opening.group(1)}"'
    return "the stage's own text"


def text_difference(recorded: str, live: str) -> str:
    """A message that names the first line at which the recorded text
    `recorded` and the live text `live` differ; empty for two equal texts."""
    if recorded == live:
        return ""
    return (
        f"{_where_the_texts_differ(recorded, live)}\n"
        "After reading the difference, run from packages/bellman the command that writes "
        f"the recordings again: {WRITE_RECORDINGS_COMMAND}"
    )


def _numbered_lines(text):
    """`(line, number)` for each line of a text, numbered from 1."""
    return [(line, number) for number, line in enumerate(text.removesuffix("\n").split("\n"), 1)]


def _written_out(text):
    """The lines of a text as `_numbered_lines` gives them, with each section
    body `the same as <title>` replaced by the body of section `<title>`."""
    lines = _numbered_lines(text)
    starts = [index for index, (line, _) in enumerate(lines) if SECTION_LINE.fullmatch(line)]
    if not starts:
        return lines
    written = lines[: starts[0]]
    bodies = {}
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        body, separator = lines[start + 1 : end], []
        if end < len(lines) and body and body[-1][0] == "":
            body, separator = body[:-1], body[-1:]
        same = SAME_AS_LINE.fullmatch(body[0][0]) if len(body) == 1 else None
        if same is not None and same.group(1) in bodies:
            body = [(line, body[0][1]) for line, _ in bodies[same.group(1)]]
        bodies[SECTION_LINE.fullmatch(lines[start][0]).group(1)] = body
        written += [lines[start], *body, *separator]
    return written


def _where_the_texts_differ(recorded, live):
    """The lines of the message of `text_difference` that say where two
    different texts differ."""
    for held, now in (
        (_written_out(recorded), _written_out(live)),
        (_numbered_lines(recorded), _numbered_lines(live)),
    ):
        for index, ((old, number), (new, _)) in enumerate(zip(held, now)):
            if old != new:
                return (
                    f"The texts differ at line {number}, "
                    f"in {_section_of_line([line for line, _ in held], index)}.\n"
                    f"recorded: {old!r}\n"
                    f"live:     {new!r}"
                )
        if len(held) != len(now):
            break
    else:
        ending = "recorded" if recorded.endswith("\n") else "live"
        return (
            f"The texts differ only at their end: the {ending} text ends "
            "with a newline and the other does not."
        )
    if len(held) > len(now):
        longer, name, other = held, "recorded", "live"
    else:
        longer, name, other = now, "live", "recorded"
    index = min(len(held), len(now))
    count = len(longer) - index
    line, number = longer[index]
    return (
        f"The {name} text has {count} more {'line' if count == 1 else 'lines'} than the "
        f"{other} text, from line {number}, "
        f"in {_section_of_line([text for text, _ in longer], index)}.\n"
        f"{name + ':':<10}{line!r}"
    )


def corpus_recordings(stage_path, every_file=False):
    """The recordings that `--corpus` writes of the stage file `stage_path`,
    as texts by suffix."""
    path = APPLICATIONS / _within_applications(stage_path)
    suffixes = compared_suffixes(stage_path)
    recordings = {}
    if every_file:
        text = path.read_text(encoding="utf-8")
        recordings[".ast.json"] = parsed_term_text(text, origin_of(path))
    if suffixes or (every_file and elaborates(stage_path)):
        stage = stage_from_file(path)
        recordings[".printed.txt"] = stage_printed_text(stage)
        if GRAPHS_SUFFIX in suffixes:
            recordings[GRAPHS_SUFFIX] = graphs_text(stage)
    return recordings


def missing_recordings_message(missing):
    """The failure message for the missing recordings `missing`, given as pairs
    `(stage file, recording)` of paths."""
    lines = [
        f"The stage file {origin_of(src)} has no recording {origin_of(path)}."
        for src, path in missing
    ]
    lines.append(
        "Run from packages/bellman the command that writes the recordings: "
        f"{WRITE_RECORDINGS_COMMAND}"
    )
    return "\n".join(lines)


def write_recording(path, text):
    """Write `text` at `path` in UTF-8 with `\\n` line ends, making its
    folder if it is missing, and return `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def is_the_folder_of_the_recordings(folder):
    """Whether `folder` is the folder of the recordings; a folder that does
    not exist yet is another folder."""
    # compared as files, since a file system may ignore the case of letters
    return os.path.exists(folder) and Path(folder).samefile(CORPUS_RECORDINGS)


def write_corpus_recordings(stage_path, folder=CORPUS_RECORDINGS):
    """Write the recordings that `corpus_recordings` makes of the stage file
    `stage_path` in `folder`, and answer the paths written, by suffix."""
    written = {}
    every_file = not is_the_folder_of_the_recordings(folder)
    for suffix, text in corpus_recordings(stage_path, every_file).items():
        path = Path(folder) / recording_path(stage_path, suffix).relative_to(CORPUS_RECORDINGS)
        written[suffix] = write_recording(path, text)
    return written


def write_adjuster_cons_printed_text(folder):
    """Write the printed text of the adjuster stage in `folder` at
    `ADJUSTER_CONS_PRINTED_TEXT_PATH`, and return the path written."""
    text = stage_printed_text(stage_from_file(ADJUSTER_STAGE_FILE))
    return write_recording(Path(folder) / ADJUSTER_CONS_PRINTED_TEXT_PATH, text)


# the suffix of the file of an encoding that `write_encodings` writes
ENCODING_SUFFIX = ".stage.json"


class FolderInsideTheRepository(ValueError):
    """The refusal of a folder for the encodings that is the repository's
    root or lies under it."""


def folder_outside_the_repository(folder):
    """`folder` as a path, when it lies outside the repository; a folder at or
    under the repository's root raises a `FolderInsideTheRepository`."""
    folder = Path(folder)
    resolved = folder.resolve()
    # compared with the root as files, since a file system may ignore case;
    # os.path.exists answers False for a path that the user may not search,
    # where `Path.exists` raises a `PermissionError` under Python 3.12 and 3.13
    if any(os.path.exists(path) and path.samefile(ROOT) for path in (resolved, *resolved.parents)):
        raise FolderInsideTheRepository(
            f"The folder {folder} lies inside the repository {ROOT}. Name a folder "
            "outside the repository for the encodings."
        )
    return folder


def write_encodings(folder, stage_files=ELABORATED_FILES):
    """Write the encoding of each stage file of `stage_files` in `folder`, at
    `<application>/<file>.bl.stage.json`, and answer the paths written."""
    folder = folder_outside_the_repository(folder)
    written = []
    for src in stage_files:
        relative = recording_path(src, ENCODING_SUFFIX).relative_to(CORPUS_RECORDINGS)
        written.append(
            write_recording(folder / relative, encoding_as_stored(stage_from_file(src)))
        )
    return written


if __name__ == "__main__":
    options = argparse.ArgumentParser(
        description="Write with --corpus the recordings and the tables of digests that the tests "
        "of the recordings compare, or with --encodings the encoding of every stage file that "
        "elaborates."
    )
    choice = options.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--corpus",
        nargs="?",
        const=CORPUS_RECORDINGS,
        type=Path,
        metavar="FOLDER",
        help="write the printed text and the text of the graphs of the eight corpus stage "
        "files, the table of the digests of the parsed terms and the table of the digests of "
        "the other printed texts; with FOLDER, write in FOLDER the parsed term of every stage "
        "file, the printed text of every stage file that elaborates and of the adjuster stage, "
        "and the text of the graphs of the eight corpus stage files, and no table",
    )
    choice.add_argument(
        "--encodings",
        type=Path,
        metavar="FOLDER",
        help="write the encoding of every stage file that elaborates in FOLDER, which must "
        "lie outside the repository",
    )
    arguments = options.parse_args()
    if arguments.encodings is not None:
        try:
            written = write_encodings(arguments.encodings)
        except FolderInsideTheRepository as refusal:
            # the refusal of a folder inside the repository ends the script
            # with its message and the exit status 1, without a traceback
            sys.exit(str(refusal))
        for path in written:
            print(path.relative_to(arguments.encodings).as_posix(), path.stat().st_size, "bytes")
    else:
        for stage_file in STAGE_FILES:
            for path in write_corpus_recordings(stage_file, arguments.corpus).values():
                print(path.relative_to(arguments.corpus).as_posix(), path.stat().st_size, "bytes")
        if is_the_folder_of_the_recordings(arguments.corpus):
            for path in (
                write_table(TERM_DIGESTS_FILE, term_digests()),
                write_table(PRINTED_DIGESTS_FILE, printed_text_digests()),
            ):
                print(path.name, path.stat().st_size, "bytes")
        else:
            path = write_adjuster_cons_printed_text(arguments.corpus)
            print(path.relative_to(arguments.corpus).as_posix(), path.stat().st_size, "bytes")
