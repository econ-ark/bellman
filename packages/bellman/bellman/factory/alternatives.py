"""The alternatives of a stage: the methods files beside its stage file, by
the solution method each names, and the solution methods for which the stage
is eligible.

A stage is eligible for a solution method where its files declare the
equations that the method requires. The test reads the lines as the files
write them. An entry `policy.method : !egm` binds without the lines of the
method, so whether an entry binds says nothing of eligibility. Nothing is
bound here, and no file is refused for an equation that it does not declare.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from bellman.factory.loading import load_stage
from bellman.stage.levels import read_addition
from bellman.stage.method_rows import FORMER_NAMES, fixed_row
from bellman.stage.places import DERIVATIVE
from bellman.syntax import terms as T
from bellman.syntax.lower import item_addresses
from bellman.syntax.typing_entries import _parsed, typing_entries
from bellman.syntax.union import ADDITION_KEY, STAGE_KEY
from bellman.syntax.walk import nodes

# The solution methods, by the tag of each one's row of the method table. A
# solution method requires equations of its own; every other row names a
# technique or a representation, which requires none.
SOLUTION_METHODS = ("valuemax", "argmax", "euler-root", "egm", "explicit")

# the head of the operator that a declared maximization applies
MAXIMIZATION = "argmax"

# the condition of the two methods that work from the Euler equation, whose
# rows name it; those methods read the derivative lines
EULER_ELIGIBILITY = "euler-eligibility"

# The equation of a method that a stage file may write itself, as a sentence
# names it: a line that reads a derivative of a value and gives the control
# at the continuation perch, `c[>] = …`, for `!egm`, and any other line that
# reads a derivative of a value for `!euler_root`.
_STAGE_FILE_EQUATION = {
    "egm": (
        "the inverted Euler equation, a line `<control>[>] = …` that reads a derivative of a value"
    ),
    "euler-root": "the Euler equation, a line that reads a derivative of a value",
}


class Alternative(NamedTuple):
    """One solution method as one methods file names it, or as no file names
    it: `method`, the name as a methods file writes it, `!egm`; `place`, the
    place at which the file names the method, `policy`, and `file`, the path
    of the file, both None where no methods file beside the stage file names
    the method; `eligible`, whether the stage file with that file declares
    every equation that the method requires; `declared`, one sentence for
    each required equation that is declared; and `missing`, one sentence for
    each that is not."""

    method: str
    place: str | None
    file: str | None
    eligible: bool
    declared: tuple
    missing: tuple


class MethodAlternatives(NamedTuple):
    """The alternatives of one solution method: `method`, its name; `eligible`,
    whether the stage is eligible for the method under one of them; `files`,
    the files of the eligible alternatives, each of which is bound for the
    method; and `entries`, the `Alternative` of each file that names the
    method, or the one `Alternative` without a file."""

    method: str
    eligible: bool
    files: tuple
    entries: tuple


@dataclasses.dataclass(frozen=True)
class Alternatives(Mapping):
    """The alternatives of a stage, as `alternatives` answers them: a mapping
    from the name of each solution method, `!valuemax`, `!argmax`,
    `!euler_root`, `!egm` and `!explicit`, to its `MethodAlternatives`. A key
    is read without its `!` too, and a former name as its revised name.
    `stage` is the name of the stage, `file` the path of its stage file, and
    `additions` the methods files beside the stage file that name no solution
    method. `eligible` lists the methods for which the stage is eligible.
    Printed, the record is one line for each alternative."""

    stage: str | None
    file: str
    methods: tuple
    additions: tuple

    def __getitem__(self, key):
        tag = _solution_method(f"!{key.lstrip('!')}") if isinstance(key, str) else None
        for held in self.methods:
            if tag is not None and held.method == _written(tag):
                return held
        raise KeyError(key)

    def __iter__(self):
        return iter(held.method for held in self.methods)

    def __len__(self):
        return len(self.methods)

    @property
    def eligible(self):
        """The names of the solution methods for which the stage is eligible,
        in the order of `SOLUTION_METHODS`."""
        return tuple(held.method for held in self.methods if held.eligible)

    def __str__(self):
        rows = [
            (
                entry.method,
                f"at {entry.place}" if entry.place else "",
                Path(entry.file).name if entry.file else "no file",
                "eligible" if entry.eligible else "not eligible",
                "; ".join(entry.declared if entry.eligible else entry.missing),
            )
            for held in self.methods
            for entry in held.entries
        ]
        widths = [max(len(row[n]) for row in rows) for n in range(4)]
        lines = [f"Stage {self.stage}: alternatives by method", ""]
        lines += [
            "  ".join(f"{cell:<{width}}" for cell, width in zip(row, widths)) + f"  {row[4]}"
            for row in rows
        ]
        if self.additions:
            names = ", ".join(Path(held).name for held in self.additions)
            lines += ["", f"Methods files that name no solution method: {names}"]
        return "\n".join(line.rstrip() for line in lines)

    def __repr__(self):
        return f"Alternatives({self.stage!r}, eligible={self.eligible!r})"


class _File(NamedTuple):
    """A `.bl` file as the read holds it: `path`, its path as read; `lines`,
    the lines of its blocks (`_lines`); and `entries`, its typing entries by
    the address each types (`typing_entries`)."""

    path: str
    lines: tuple
    entries: Mapping


def alternatives(path):
    """The alternatives of the stage whose stage file stands at `path`, an
    `Alternatives`: for each solution method of `SOLUTION_METHODS`, the
    methods files beside the stage file that name it, each with the task at
    which it names the method and with the answer whether the stage file
    with that file declares the equations that the method requires; and the
    methods files there that name no solution method.

    A methods file of the stage is a `.bl` file in the folder of the stage
    file whose line `@methods: <stage>` names the stage. An alternative is
    judged on the stage file and its own file alone. The stage is eligible
    for `!valuemax` and `!argmax` where a file declares a maximization; for
    `!egm`, `!euler_root` and `!explicit` where the block of the method
    holds lines; for `!egm` also where the stage file writes the inverted
    Euler equation, a line `<control>[>] = …` that reads a derivative of a
    value, and for `!euler_root` also where the stage file writes another
    line that reads one; and for `!egm` and `!euler_root` only where a file
    also states a derivative of a value in a derivative line. The test is of
    the lines' presence, not of their content, and it reads the files of
    one stage: the derivative lines are the stage's own, which state the
    derivative that the method reads where the stage is joined to itself.

    The stage file is read as `load_stage` reads it and each methods file as
    `read_addition` reads it, with their refusals, and a text that the
    grammar does not read is refused under the rule `syntax`. Nothing is
    bound."""
    origin = str(path)
    term = _parsed(load_stage(path)["stage"]["text"], origin)[0]
    name = _metadata(term, STAGE_KEY)
    stage = _File(origin, _lines(term), {})
    files = []
    for beside in sorted(Path(path).parent.glob("*.bl")):
        if beside.name == Path(path).name:
            continue
        text, held = read_addition(beside)
        added = _parsed(text, held)[0]
        named = _metadata(added, ADDITION_KEY)
        if named is None or (name is not None and named != name):
            continue
        files.append(_File(held, _lines(added), typing_entries(text, held)))
    named_at = {
        file.path: tuple(
            (tag, address[: -len(".method")])
            for address, entry in file.entries.items()
            if address.endswith(".method") and (tag := _solution_method(entry.value)) is not None
        )
        for file in files
    }
    methods = []
    for tag in SOLUTION_METHODS:
        entries = tuple(
            _judged(tag, place, file, stage)
            for file in files
            for named, place in named_at[file.path]
            if named == tag
        ) or (_judged(tag, None, None, stage),)
        methods.append(
            MethodAlternatives(
                _written(tag),
                any(entry.eligible for entry in entries),
                tuple(entry.file for entry in entries if entry.eligible and entry.file),
                entries,
            )
        )
    return Alternatives(
        name,
        origin,
        tuple(methods),
        tuple(file.path for file in files if not named_at[file.path]),
    )


def _judged(tag, place, file, stage):
    """The `Alternative` of the solution method `tag` that the methods file
    `file` names at `place`, or that no file names, where both are None: the
    required equations that the stage file `stage` with that file declares,
    and those that it does not."""
    row = fixed_row(tag)
    declared, missing = [], []
    own = file.lines if file is not None else ()
    name = Path(file.path).name if file is not None else None
    if not row.takes_block:
        holders = (stage, file) if file is not None else (stage,)
        found = next(
            ((held, line) for held in holders for line in held.lines if _maximizes(line)),
            None,
        )
        if found is not None:
            holder = "the stage file" if found[0] is stage else name
            declared.append(f"{holder} declares the maximization at `{found[1].address}`")
        else:
            missing.append(
                f"{_neither(name)} declares a maximization, `<control> = argmax_{{…}}(…)`"
            )
    else:
        block = _block(place, own)
        rows = [line for line in own if line.block == block and not _states_derivative(line)]
        # an equation of the method that the stage file itself writes: the
        # inverted Euler equation for `!egm`, the Euler equation for
        # `!euler_root`; the lines of `!explicit` stand in its block alone
        written = [
            line
            for line in stage.lines
            if tag in _STAGE_FILE_EQUATION
            and _reads_derivative(line)
            and not _maximizes(line)
            and not _states_derivative(line)
            and _defines_candidate(line) == (tag == "egm")
        ]
        if rows:
            count = "1 line" if len(rows) == 1 else f"{len(rows)} lines"
            declared.append(f"{name} writes {count} of the method in the block `{block}`")
        elif written:
            declared.append(
                f"the stage file writes {_STAGE_FILE_EQUATION[tag]} at `{written[0].address}`"
            )
        else:
            parts = [
                f"{name} writes no line of the method in the block `{block}`"
                if name
                else "no methods file beside the stage file names the method"
            ]
            if tag in _STAGE_FILE_EQUATION:
                parts.append(f"the stage file does not write {_STAGE_FILE_EQUATION[tag]}")
            missing.append(", and ".join(parts))
    if row.condition == EULER_ELIGIBILITY:
        stated = [line for line in (*stage.lines, *own) if _states_derivative(line)]
        if stated:
            names = ", ".join(f"`{line.address}`" for line in stated)
            declared.append(f"the derivative lines stand at {names}")
        else:
            missing.append(f"{_neither(name)} holds a derivative line, `D_{{<state>}}V = …`")
    return Alternative(
        _written(tag),
        place,
        file.path if file is not None else None,
        not missing,
        tuple(declared),
        tuple(missing),
    )


def _neither(name):
    """The subject of a sentence on a line that neither the stage file nor
    the methods file `name` writes, or the stage file alone where no methods
    file names the method; the sentence's verb follows it."""
    return f"neither the stage file nor {name}" if name else "the stage file nowhere"


class _Line(NamedTuple):
    """One line of a block of a file: `block`, the address of the block,
    `address`, the address of the line, and `statement`, its term."""

    block: str
    address: str
    statement: object


def _lines(term):
    """The lines of the blocks of a parsed file, in textual order (`_Line`);
    a line at file level is none of them."""
    return tuple(
        _Line(address.rpartition(".")[0], address, item)
        for address, item in item_addresses(term)
        if isinstance(item, T.Statement) and "." in address
    )


def _metadata(term, key):
    """The value of the line `@<key>: <value>` of a parsed file, or None."""
    return next(
        (item.value for item in term.items if isinstance(item, T.Metadata) and item.key == key),
        None,
    )


def _solution_method(value):
    """The tag of the solution method that the value of a typing entry
    names, `egm` for `!egm` and `valuemax` for the former name `!vfi`; None
    for a value that names a technique, a representation, a grid or a
    handler."""
    if not value.startswith("!"):
        return None
    word = value[1:].split("(", 1)[0]
    for tag in (word, word.replace("_", "-")):
        tag = FORMER_NAMES.get(tag, tag)
        if tag in SOLUTION_METHODS:
            return tag
    return None


def _written(tag):
    """The name of a row's tag as a methods file writes it, `!euler_root`."""
    return f"!{tag.replace('-', '_')}"


def _block(place, lines):
    """The address of the block that holds the lines of a method named at
    `place`: the longest front of the place that is the address of a block
    of the lines, or the place itself where no block of the file is one."""
    blocks = {line.block for line in lines}
    parts = place.split(".") if place else []
    for count in range(len(parts), 0, -1):
        if ".".join(parts[:count]) in blocks:
            return ".".join(parts[:count])
    return place


def _core(line):
    """The statement of a line, without the bound of a complementarity."""
    core = line.statement.core
    return core.core if isinstance(core, T.Slack) else core


def _maximizes(line):
    """Whether a line declares a maximization, `c = argmax_{…}(…)`."""
    core = _core(line)
    return (
        isinstance(core, T.Equation)
        and isinstance(core.rhs, T.Operator)
        and core.rhs.head == MAXIMIZATION
    )


def _states_derivative(line):
    """Whether a line is a derivative line, whose left side is a derivative
    of a value, `D_{m}V = 𝑑𝑢(c)`."""
    core = _core(line)
    return (
        isinstance(core, T.Equation)
        and isinstance(core.lhs, T.Operator)
        and core.lhs.head == DERIVATIVE
    )


def _defines_candidate(line):
    """Whether the left side of a line is a name at the continuation perch,
    as the candidate of the endogenous grid method is, `c[>] = …`."""
    left = getattr(_core(line), "lhs", None)
    return (
        isinstance(left, T.Sym)
        and isinstance(left.symbol, T.Variable)
        and isinstance(left.symbol.when, T.At)
        and isinstance(left.symbol.when.side, T.Continuation)
    )


def _reads_derivative(line):
    """Whether a line reads a derivative of a value on either side."""
    return any(
        isinstance(node, T.Operator) and node.head == DERIVATIVE for node in nodes(_core(line))
    )
