"""SymPy expressions for retained equations and the names on typed wires."""

import unicodedata
from collections import defaultdict

from bellman.native import predicates as P
from bellman.native.identity import Identity
from bellman.syntax import terms as T
from bellman.syntax.walk import nodes
from bellman.typing import typed_expressions as S
from bellman.typing.declarations import (
    DERIVED_PARAMETER_CALLS,
    DERIVED_PARAMETER_ELEMENTARY,
    DERIVED_PARAMETER_EXTREMA,
)
from bellman.typing.sets import endpoints, primitive_of


def _name(value):
    """The printed mathematical name with a distinct suffix for each perch."""
    text = unicodedata.normalize("NFKC", S.printed_name(value))
    return text.replace("≺", "_prec").replace("∼", "_sim").replace("≻", "_succ")


def applied_name(wire):
    """The function applied to its coordinates, or the named field symbol."""
    import sympy as sp

    sort = wire.sort
    if sort.identity.kind == "field":
        name = sort.identity.field if sort.role in ("state", "shock") else sort.identity
        return sp.Symbol(_name(name))
    if sort.identity.kind == "function" or wire.controls:
        if len(wire.controls) > 1:
            raise NotImplementedError("select a component of the joint policy")
        name = wire.controls[0] if wire.controls else sort.identity
        return sp.Function(_name(name))(*(sp.Symbol(_name(c.field)) for c in sort.coordinates))
    raise NotImplementedError(f"symbolic name of {sort.identity.kind} wire {sort.identity}")


def _relation(op, left, right, sp):
    """The unevaluated relation corresponding to a retained comparison."""
    relations = {
        "<": sp.Lt,
        "<=": sp.Le,
        "=": sp.Eq,
        ">=": sp.Ge,
        ">": sp.Gt,
        T.Lt: sp.Lt,
        T.Le: sp.Le,
        T.Eq: sp.Eq,
        T.Ge: sp.Ge,
        T.Gt: sp.Gt,
    }
    return relations[op if isinstance(op, str) else type(op)](left, right, evaluate=False)


def expression(term, own_functions=frozenset()):
    """A SymPy expression of a retained term, with its operator scopes. A call
    of one of `own_functions`, the functions that the stage defines, is an
    undefined function, also under the name of a function of the language."""
    import sympy as sp

    # Two scoped native names may share a printed field or function name.
    # Keep concision for a single scope and retain identity on a collision.
    names = defaultdict(set)
    for item in nodes(term):
        if isinstance(item, T.Operator) and item.head == "E":
            for variable in item.subs:
                if isinstance(variable, T.Var) and isinstance(variable.name, str):
                    names[_name(variable.name)].add(variable.name)
        if isinstance(item, T.FuncDef):
            for parameter in item.params:
                names[_name(parameter.stem)].add(parameter.stem)
        if isinstance(item, Identity):
            short = _name(item.field if item.kind == "field" else item)
            names[short].add(item)

    def local(value):
        short = _name(
            value.field if isinstance(value, Identity) and value.kind == "field" else value
        )
        return str(value) if isinstance(value, Identity) and len(names[short]) > 1 else short

    def partial_at(value, variable, index, point):
        axis = sp.Symbol(local(variable.identity))
        if any(axis in arg.free_symbols for n, arg in enumerate(point) if n != index):
            axis = sp.Dummy(axis.name)
        arguments = list(point)
        arguments[index] = axis
        applied = sp.Function(local(S.variable_identity(value)))(*arguments)
        return sp.Subs(sp.Derivative(applied, axis, evaluate=False), axis, point[index])

    def read(t):
        match t:
            case P.Compare(left, op, right) | T.Rel(left, op, right):
                return _relation(op, read(left), read(right), sp)
            case T.Equation(left, right):
                return sp.Eq(read(left), read(right), evaluate=False)
            case T.Inequality(left, op, right):
                return _relation(op, read(left), read(right), sp)
            case T.Add(a, b):
                return sp.Add(read(a), read(b), evaluate=False)
            case T.Sub(a, b):
                return sp.Add(read(a), sp.Mul(-1, read(b), evaluate=False), evaluate=False)
            case T.Mul(a, b):
                return sp.Mul(read(a), read(b), evaluate=False)
            case T.Div(a, b):
                return sp.Mul(read(a), sp.Pow(read(b), -1, evaluate=False), evaluate=False)
            case T.Pow(a, b):
                return sp.Pow(read(a), read(b), evaluate=False)
            case T.Neg(a):
                return sp.Mul(-1, read(a), evaluate=False)
            case T.Number(value):
                return sp.Rational(str(value))
            case T.Sym(T.Variable(name, T.At(side), 0)):
                suffix = {T.Arrival: "_prec", T.Decision: "_sim", T.Continuation: "_succ"}
                return sp.Symbol(_name(name) + suffix[type(side)])
            case T.Sym(T.Constant(name)) | T.Var(name):
                return sp.Symbol(local(name))
            case T.Tuple(parts):
                return sp.Tuple(*(read(part) for part in parts))
            case S.Apply(T.Sym(T.Constant(name)), args):
                # The native map takes one ordered tuple of coordinates.
                args = [x for a in args for x in (a.items if isinstance(a, T.Tuple) else (a,))]
                return sp.Function(local(name))(*(read(a) for a in args))
            case S.Apply(S.Lambda(bindings) as function, args) if partial := S.value_partial(
                function
            ):
                value, index = partial
                point = tuple(read(arg) for arg in args)
                if len(point) == 1 and len(bindings) > 1:
                    joint = point[0]
                    if isinstance(joint, sp.Tuple):
                        point = tuple(joint)
                    else:
                        coordinates = sp.IndexedBase(joint, shape=(len(bindings),))
                        point = tuple(coordinates[i] for i in range(len(bindings)))
                return partial_at(value, bindings[index][0], index, point)
            case S.Apply() if section := S.applied_value_partial(t):
                point = tuple(read(arg) for arg in section.arguments)
                return partial_at(section.value, section.variable, section.index, point)
            case T.Call(name, args):
                # The one argument of `min` or `max` may be a collection,
                # which SymPy's `Min` and `Max` do not take, and each other
                # function of the language takes one argument.
                if (
                    name in own_functions
                    or name not in DERIVED_PARAMETER_CALLS
                    or (name in DERIVED_PARAMETER_EXTREMA and len(args) < 2)
                    or (name in DERIVED_PARAMETER_ELEMENTARY and len(args) != 1)
                ):
                    return sp.Function(local(name))(*(read(a) for a in args), evaluate=False)
                # SymPy's function of each function of the language
                known = {
                    "log": sp.log,
                    "exp": sp.exp,
                    "sqrt": sp.sqrt,
                    "abs": sp.Abs,
                    "min": sp.Min,
                    "max": sp.Max,
                }
                return known[name](*(read(a) for a in args), evaluate=False)
            case T.Operator("D", subs, (body,)) if all(isinstance(s, T.Var) for s in subs):
                return sp.Derivative(read(body), *(read(s) for s in subs), evaluate=False)
            case T.Operator("E", subs, (body,)) if all(isinstance(s, T.Var) for s in subs):
                shocks = tuple(read(s) for s in subs)
                from sympy.core.symbol import Str

                # Law labels are data. A shock in the integrand is bound.
                law = sp.Tuple(*(Str(local(sub.name)) for sub in subs))
                return sp.Function("Expectation")(law, sp.Lambda(shocks, read(body)))
            case T.FuncDef(_, params, body):
                return sp.Lambda(tuple(sp.Symbol(local(c.stem)) for c in params), read(body))
            case T.Conditional(test, yes, no):
                return sp.Piecewise((read(yes), read(test)), (read(no), True), evaluate=False)
            case T.Between(lower, lo, mid, hi, upper):
                return sp.And(
                    _relation(lo, read(lower), read(mid), sp),
                    _relation(hi, read(mid), read(upper), sp),
                    evaluate=False,
                )
            case T.FiniteSet(members):
                from sympy.core.symbol import Str

                return sp.FiniteSet(*(Str(v) if isinstance(v, str) else read(v) for v in members))
            case T.Product(factors):
                return sp.ProductSet(*(read(v) for v in factors))
            case T.SetUnion(members):
                return sp.Union(*(read(v) for v in members), evaluate=False)
            case T.SetDifference(left, right):
                return sp.Complement(read(left), read(right), evaluate=False)
            case T.Named() | T.Interval():
                return _set(t, sp)
            case P.Member(subject, domain):
                return sp.Contains(read(subject), read(domain), evaluate=False)
            case P.And(left, right):
                return sp.And(read(left), read(right), evaluate=False)
            case P.Or(left, right):
                return sp.Or(read(left), read(right), evaluate=False)
            case _:
                raise NotImplementedError(f"SymPy form of {type(t).__name__}: {t}")

    return read(term)


def _set(term, sp):
    """The declared number set, including any explicitly admitted infinity."""
    primitive = primitive_of(term)
    if primitive is not None and primitive.kind == "integer":
        return sp.S.Integers if primitive.glyph == "ℤ" else sp.S.Naturals
    if primitive is not None and primitive.kind == "extended real":
        limits = {
            "ℝ̄": (-sp.oo, sp.oo),
            "ℝ_{±∞}": (-sp.oo, sp.oo),
            "ℝ_{+∞}": (sp.oo,),
            "ℝ_{-∞}": (-sp.oo,),
        }
        return sp.Union(sp.S.Reals, sp.FiniteSet(*limits[primitive.glyph]))
    bounds = endpoints(term)
    if bounds is None:
        raise NotImplementedError(f"SymPy set with symbolic domain {term}")
    low, closed_low, high, closed_high = bounds
    result = sp.Interval(low, high, left_open=not closed_low, right_open=not closed_high)
    closed_infinities = [
        v
        for v, closed in ((low, closed_low), (high, closed_high))
        if closed and abs(v) == float("inf")
    ]
    return sp.Union(result, sp.FiniteSet(*closed_infinities))
