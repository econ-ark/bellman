"""Arguments that a call gives by name, `TruncatedNormal(0, 1, l=-3, u=3)`.

A call gives its arguments by position, then by name. The name of an argument
is the callee's own: the name of the parameter in a function the file defines,
or, for a family of `FAMILY_ARGUMENTS`, the name its `ArgumentShape.parameters`
holds, as the module docstring of `distributions/families.py` writes the call.
A name is a way of writing the call only: `resolve_named_arguments` puts each
argument in its place, so that the term is the call written by position and
nothing after the lowering meets a name. No argument has a default. A call that
leaves out an argument is refused, except a trailing one that the family admits
leaving out, the previous state of a Markov chain.
"""

from dataclasses import fields, is_dataclass, replace

from bellman.refusals import ConstructionError
from bellman.syntax.source import to_source
from bellman.syntax.terms import Call, CorrDef, FuncDef, Keyword
from bellman.syntax.walk import nodes


def resolve_named_arguments(term, addressed_items, spans):
    """`term` with each call that gives an argument by name written by
    position. `addressed_items` are the pairs `(address, item)` of the term's
    items and `spans` their places by address; a refusal is placed at the
    innermost item that writes the call."""
    address_of = {}
    for address, item in addressed_items:
        for node in nodes(item):
            if _gives_a_name(node):
                held = address_of.get(id(node))
                if held is None or address.count(".") > held.count("."):
                    address_of[id(node)] = address
    if not address_of:
        return term
    functions = {
        str(node.name): tuple(str(parameter.stem) for parameter in node.params)
        for node in nodes(term)
        if isinstance(node, (FuncDef, CorrDef))
    }

    def in_place(written, call):
        place = spans.get(address_of.get(id(written)))
        return _by_position(call, functions, place)

    return _rebuilt(term, in_place)


def _gives_a_name(node):
    """Whether `node` is a call that gives an argument by name."""
    return isinstance(node, Call) and any(isinstance(argument, Keyword) for argument in node.args)


def _rebuilt(value, in_place):
    """`value` with each call that gives an argument by name replaced by
    `in_place(written, call)`: `written` is the call as the text writes it, and
    `call` is the same call with the calls inside its arguments already
    rebuilt. A value that holds no such call is returned as it is."""
    if type(value) in (tuple, list, frozenset):
        parts = [_rebuilt(part, in_place) for part in value]
        if all(new is old for new, old in zip(parts, value)):
            return value
        return type(value)(parts)
    if is_dataclass(value) and not isinstance(value, type):
        changed = {}
        for field in fields(value):
            old = getattr(value, field.name)
            new = _rebuilt(old, in_place)
            if new is not old:
                changed[field.name] = new
        rebuilt = replace(value, **changed) if changed else value
        return in_place(value, rebuilt) if _gives_a_name(value) else rebuilt
    return value


def _by_position(call, functions, place):
    """`call` with its arguments by position: each argument it gives by name
    is put at the position of that name among the callee's. A refusal quotes
    the call and is placed at `place`."""
    head = str(call.fun)
    names, fewest = _parameters(head, functions)
    by_position = [argument for argument in call.args if not isinstance(argument, Keyword)]
    by_name = [argument for argument in call.args if isinstance(argument, Keyword)]
    text = _call_text(call)
    if not names:
        raise _refusal(
            f"`{text}` gives an argument by name, and `{head}` takes its arguments by "
            "position only: it is neither a function this file defines nor a family "
            "whose arguments have names",
            f"Write the arguments of `{head}` in order, without names",
            place,
        )
    if len(by_position) > len(names):
        raise _refusal(
            f"`{text}` gives {len(by_position)} arguments by position, and `{head}` "
            f"takes {len(names)}: {_listed(names)}",
            f"Give each argument of `{head}` once",
            place,
        )
    slots = by_position + [None] * (len(names) - len(by_position))
    for argument in by_name:
        key = str(argument.key)
        if key not in names:
            raise _refusal(
                f"`{text}` names `{key}`, which is no argument of `{head}`; its "
                f"arguments are {_listed(names)}",
                f"Write the argument by one of the names {_listed(names)}, or by position",
                place,
            )
        position = names.index(key)
        if slots[position] is not None:
            raise _refusal(
                f"`{text}` gives `{key}` twice",
                f"Give `{key}` once, by position or by name",
                place,
            )
        slots[position] = argument.value
    given = max(position for position, slot in enumerate(slots) if slot is not None) + 1
    left_out = [
        names[position] for position in range(max(given, fewest)) if slots[position] is None
    ]
    if left_out:
        raise _refusal(
            f"`{text}` leaves out {_listed(left_out)}; an argument of `{head}` has no "
            "default, and Bellman supplies no value that the author did not write",
            f"Write {_listed(left_out)}, by position or by name",
            place,
        )
    return replace(call, args=tuple(slots[:given]))


def _parameters(head, functions):
    """The names of the arguments of `head` in order, and the fewest it is
    called with. A function the file defines takes all of its parameters; a
    family takes the names its `ArgumentShape` holds. Any other head has no
    names."""
    if head in functions:
        return functions[head], len(functions[head])
    # imported here, since the families module imports from the syntax package
    from bellman.distributions.families import FAMILY_ARGUMENTS

    shape = FAMILY_ARGUMENTS.get(head)
    if shape is None or not shape.parameters:
        return (), 0
    return shape.parameters, shape.fewest


def _call_text(call):
    """The call as the text writes it, each argument given by name as
    `name=value`."""
    written = [
        f"{argument.key}={to_source(argument.value)}"
        if isinstance(argument, Keyword)
        else to_source(argument)
        for argument in call.args
    ]
    return f"{call.fun}({', '.join(written)})"


def _listed(names):
    """Names in a sentence: `a`; `a` and `b`; or `a`, `b` and `c`."""
    quoted = [f"`{name}`" for name in names]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " and " + quoted[-1]


def _refusal(sentence, advice, place):
    """The refusal under `syntax` of a call whose named arguments do not fit
    its callee, placed at the item that writes the call."""
    return ConstructionError(
        sentence,
        rule="syntax",
        file=getattr(place, "file", None),
        line=getattr(place, "line", None),
        column=getattr(place, "column", None),
        end_line=getattr(place, "end_line", None),
        end_column=getattr(place, "end_column", None),
        write=advice,
    )
