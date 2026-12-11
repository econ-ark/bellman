"""The shock families a stage may declare and what their arguments mean.

`N(μ, v)` has variance `v`; a tuple subject `N((μ₁, …), ((Σ₁₁, …), …))` has
covariance matrix Σ; `LogNormal(μ, σ)` has `σ` the standard deviation of the
logarithm; `Uniform(a, b)` is the uniform law on the interval [a, b], with
`a < b` finite; `TruncatedNormal(μ, σ, l, u)` is the normal law of mean `μ`
and standard deviation `σ > 0` conditional on the interval [l, u], with
extended-real endpoints `l < u`, `-inf` and `inf` admitted;
`TruncatedLogNormal(μ, σ, l, u)` is the lognormal law whose logarithm has
mean `μ` and standard deviation `σ > 0`, conditional on the interval [l, u]
of the draw itself, with endpoints `0 ≤ l < u`, `0` and `inf` admitted;
`TypeIExtremeValue(μ, s)` is the maximum type-I extreme-value law with
location `μ` and scale `s > 0`, whose cumulative distribution is
exp(−exp(−(x − μ)/s)). `Mixture((f₁, J₁), …)` draws the component `Jᵢ`
with probability `fᵢ`; `Categorical((f₁, …))` draws the label in position i
of its subject's declared finite set with probability `fᵢ`; `Bernoulli(p)`
draws the second of two points with probability `p`.
`DiscreteMarkov(Π, points)` and `MarkovChain(Π, points)` draw the subject from
the chain with transition probabilities `Π` over `points`, and with a third
argument, `DiscreteMarkov(Π, points, z_pre)`, from the row of `Π` that the
previous state `z_pre` selects, so that the declaration denotes a stochastic
kernel in that state. `Normal(μ, σ)` is the normal law of mean `μ` and standard
deviation `σ`; `PointMass(x)` is the law of the one point `x`. Four operations
change a law `D`, written as their first argument, and take numbers after it.
`Truncated(D, l, u)` is `D` conditional on the interval [l, u], with both
bounds written and `-inf` and `inf` admitted; `Scaled(D, c)` is the law of `c`
times a draw of `D`; `Standardized(D, m, s)` is the law of a draw of `D` less
its mean, divided by its standard deviation, times `s` and plus `m`;
`MeanOne(D)` is the law of a draw of `D` divided by its mean. The function
`exp` applied to a law is the law of the exponential of its draw, and applied
to a number it is the exponential of the number. The weights of a mixture and
of a categorical each lie in the unit interval and sum to one; the condition is
retained symbolically (`weights_condition`) and decided when the calibration
gives the numbers (`check_weights`). The distribution of a label shock gives
each label one weight in label order (`label_weights`).

`FAMILY_ARGUMENTS` is the one table of the arguments each family takes.
`check_argument_count` refuses a call of another number of arguments, and
`check_law_form` refuses a right side of a distribution line that is no law
expression but holds a distribution call, and a distribution call at a place
for a number or a non-law at a place for a law. `is_law_expression` says
whether a term is a law expression, and `law_tree` gives its tree. The fold,
the graphs and the stage read the admitted families from the table.
`check_real_parameter_shapes` refuses a uniform, truncated normal, truncated
lognormal or type-I extreme-value law of several subjects or of a parameter
declared on a collection, and `parameter_condition` states the condition on
such a law's parameters that the fold retains where an argument has no value,
and the condition defined by an integral of a truncation, a standardization
or a scaling to mean one, which the package never decides.
`law_support` gives the support of a declared law where the package knows
it, for the condition `law-support` decided at calibration: a truncated
lognormal law in either of its two spellings.
`product_law` says whether the law of a declaration on a collection is the
product of one scalar law over its index set.
`numeric_value` gives the number a term takes at the calibration's values.
`drop_zeros_and_ones` writes a term without its additions and subtractions of
zero and its multiplications and divisions by one, for printing.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass, replace
from numbers import Real
from types import MappingProxyType
from typing import NamedTuple

import numpy

from bellman.distributions import truncation
from bellman.native.frozen import freeze
from bellman.refusals import ConstructionError
from bellman.syntax import terms as T
from bellman.syntax.source import to_source
from bellman.syntax.walk import nodes
from bellman.typing import sets
from bellman.typing.ranges import substituted

NORMAL = "N"
LOGNORMAL = "LogNormal"
# the four real-parameter families: the three added on 20 October 2026 (the
# brief `additional-continuous-shock-distributions.md`), the uniform law on
# an interval, the normal law conditional on an interval, and the maximum
# type-I extreme-value law, and the lognormal law conditional on an interval
# of the draw (requested by CDC on 18 October 2026 and spelled
# as the truncated normal is on CDC's ruling of 20 October). Each takes real
# numbers alone: a tuple argument, a tuple subject and a collection-valued
# parameter are refused
UNIFORM = "Uniform"
TRUNCATED_NORMAL = "TruncatedNormal"
TRUNCATED_LOGNORMAL = "TruncatedLogNormal"
EXTREME_VALUE = "TypeIExtremeValue"
REAL_PARAMETER_FAMILIES = (UNIFORM, TRUNCATED_NORMAL, TRUNCATED_LOGNORMAL, EXTREME_VALUE)
# the normal law written with its standard deviation, and the law of one point
NORMAL_BY_DEVIATION = "Normal"
POINT_MASS = "PointMass"
# the scalar families: those whose definition the table of definitions holds
# and whose declaration of one real subject denotes the measure at the
# written arguments
SCALAR_FAMILIES = (NORMAL, LOGNORMAL, *REAL_PARAMETER_FAMILIES, NORMAL_BY_DEVIATION, POINT_MASS)
# the two families whose declaration carries weights: a mixture writes one
# (weight, component) pair per component, a categorical one weight per
# declared label
MIXTURE = "Mixture"
CATEGORICAL = "Categorical"
# the family whose support is two points: `Bernoulli(p)` draws the second of
# its subject's two points with probability p and the first with 1 - p. The
# result set of the extension is the subject's declared set, as the parser
# reads it; that the subject takes only those two points is the family's
# obligation
BERNOULLI = "Bernoulli"
# the two families of a finite chain, which differ in name alone: the subject
# is drawn from the chain's transition probabilities over its states, and from
# the one row the previous state selects where a third argument writes that
# state
DISCRETE_MARKOV = "DiscreteMarkov"
MARKOV_CHAIN = "MarkovChain"
# the four operations with a row of the table: each takes a law first and
# numbers after it
TRUNCATED = "Truncated"
SCALED = "Scaled"
STANDARDIZED = "Standardized"
MEAN_ONE = "MeanOne"
OPERATIONS = (TRUNCATED, SCALED, STANDARDIZED, MEAN_ONE)
# the three operations with a condition defined by an integral of the law
# they change, which the package records and never decides
_INTEGRAL_CONDITION_OPERATIONS = (TRUNCATED, STANDARDIZED, MEAN_ONE)
# the function that is an operation where its one argument is a law, and the
# exponential of a number elsewhere
EXPONENTIAL = "exp"
# the three families whose weights `check_weights` checks
_WEIGHT_FAMILIES = (MIXTURE, CATEGORICAL, BERNOULLI)


# --- each family's arguments, and the conditions on them ---


def check_family_conditions(
    owner, values, refuse, *, indexed=False, dimension=None, functions=()
) -> bool:
    """The family conditions of one declaration, refused under the rule
    distribution-domain. A normal declaration's mean and covariance have the
    dimension of its subject. Where `values` makes the terms numbers, a scalar
    variance is nonnegative, a covariance matrix is symmetric positive
    semidefinite, a lognormal standard deviation is nonnegative, the weights
    of a mixture or a categorical lie in the unit interval and sum to one, and
    a Bernoulli probability lies in the unit interval. The endpoints of a
    uniform law are finite and in order, a < b; a truncated normal has a
    finite mean, a finite positive standard deviation and extended-real
    endpoints in order, l < u; a truncated lognormal has a finite mean and a
    finite positive standard deviation of the logarithm and endpoints of the
    draw in order, 0 ≤ l < u; a type-I extreme-value law has a finite
    location and a finite positive scale; every argument of these four is a
    real number (`_real_argument`). `Normal(μ, σ)` has a finite mean and a
    finite positive standard deviation; `PointMass(x)` has a finite point,
    whereas a number written as a component of a mixture has no condition. Of
    the operations, `Truncated(D, l, u)` has extended-real bounds in order,
    l < u, `Scaled(D, c)` a finite positive factor, and `Standardized(D, m,
    s)` a finite mean and a finite positive standard deviation of the result
    (`_check_law`). Every family and every operation of a law expression is
    checked, at every depth: inside an operation, under `exp` and as a
    component of a mixture, its messages naming the law it checks. The
    weights of a mixture, of a categorical or of a `Bernoulli` written at
    such a depth are checked as those of a declaration are. `values`
    binds parameter names; a condition on a term that names another value is
    not decided here. The fold records such a condition on weights, on a
    covariance matrix or on the parameters of the four families as an
    obligation; a scalar variance, a standard deviation and the numbers of
    an operation are decided only at the calibration. A law expression with
    a condition defined by an integral, a truncation, a standardization or a
    scaling to mean one, is never decided here; `parameter_condition` states
    that condition. Returns whether every condition was decided.

    `indexed` says that the one subject is a collection on an index set, one
    random vector whose components are the members of that set, and
    `dimension` the number of its components at the values, or the number of
    members of a subject declared on a finite set, None where the values do
    not decide it (`subject_dimension`). A law written for a vector of another
    size, and a named mean, covariance or transition row whose value has
    another size, are refused at that dimension.

    The number of arguments is checked first, so that a call of the wrong
    number of arguments is refused before any condition is read off its
    arguments, and then the form of the right side (`check_law_form`), with
    `functions` the names of the functions the stage declares."""
    check_argument_count(owner, refuse)
    check_law_form(owner, refuse, functions)
    term = owner.term
    if (
        weights_of(owner)
        or weight_matrix_text(owner) is not None
        or bernoulli_probability(owner) is not None
    ):
        decided = check_weights(owner, values, refuse, dimension=dimension)
        if isinstance(term, T.Call) and term.fun == MIXTURE:
            decided = _check_components(owner, term, values, refuse) and decided
        return decided
    if isinstance(term, T.Call) and term.fun in SCALAR_FAMILIES:
        return _check_scalar_law(owner, values, refuse, indexed=indexed, dimension=dimension)
    if is_law_expression(term):
        return _check_law(owner, term, values, refuse)
    return True


def _check_scalar_law(owner, values, refuse, named=None, *, indexed=False, dimension=None) -> bool:
    """The check of `owner`, a declaration or a law within one calling a
    family in `SCALAR_FAMILIES`: whether every condition was decided."""
    fun = owner.term.fun
    if fun == NORMAL:
        return _check_normal(
            owner, values, refuse, indexed=indexed, dimension=dimension, named=named
        )
    if fun == LOGNORMAL:
        return len(owner.term.args) != 2 or _check_lognormal(owner, values, refuse, named=named)
    named = named or declaration_text(owner)
    if fun == POINT_MASS:
        return _real_argument(owner, 0, values, refuse, named, strict=False) is not None
    if fun == NORMAL_BY_DEVIATION:
        return _check_normal_by_deviation(owner, values, refuse, named)
    if fun == UNIFORM:
        return _check_uniform(owner, values, refuse, named)
    if fun in (TRUNCATED_NORMAL, TRUNCATED_LOGNORMAL):
        return _check_truncated(owner, values, refuse, named)
    if fun == EXTREME_VALUE:
        return _check_extreme_value(owner, values, refuse, named)
    return True


def _check_law(owner, law, values, refuse, named=None) -> bool:
    """The conditions of the law expression `law`, which the declaration
    `owner` writes as its right side or within it, `named` the words naming
    `law` in a message, None for the right side itself: whether every
    condition was decided. A family is checked as a declaration of that
    family; an operation has the conditions on its numbers checked and then
    the law it changes; `exp` has the law it changes checked; a mixture has
    each component that is a law checked. A mixture, a `Categorical` or a
    `Bernoulli` written below the head of the right side has its weights
    checked as those of a declaration are (`check_weights`); the weights of
    the right side itself are checked by `check_family_conditions`. A law
    expression with a condition defined by an integral is never decided. A
    family whose conditions this module does not state is not checked."""
    fun = law.fun
    held = owner if law is owner.term else replace(owner, term=law)
    if fun in SCALAR_FAMILIES:
        return _check_scalar_law(held, values, refuse, named)
    if fun in _WEIGHT_FAMILIES:
        decided = True
        if law is not owner.term and _carries_weights(held):
            decided = check_weights(held, values, refuse, named=named)
        if fun == MIXTURE:
            decided = _check_components(owner, law, values, refuse) and decided
        return decided
    if fun == EXPONENTIAL:
        return _check_inner_law(owner, law.args[0], values, refuse)
    if fun not in OPERATIONS:
        return True
    decided = _check_operation(held, values, refuse, named or declaration_text(owner))
    decided = _check_inner_law(owner, law.args[0], values, refuse) and decided
    return decided and fun not in _INTEGRAL_CONDITION_OPERATIONS


def _carries_weights(owner) -> bool:
    """Whether the term of `owner` writes weights that `check_weights`
    checks: the weights of a mixture or of a categorical, the matrix a
    categorical selects a row of, or the probability of a `Bernoulli`."""
    return bool(
        weights_of(owner)
        or weight_matrix_text(owner) is not None
        or bernoulli_probability(owner) is not None
    )


def _inner_laws(law):
    """The law expressions that the law expression `law` holds in a place for
    a law: the first argument of an operation, the argument of `exp`, and
    each component of a mixture that is a law."""
    if not (isinstance(law, T.Call) and law.args):
        return
    if law.fun == EXPONENTIAL or law.fun in OPERATIONS:
        if is_law_expression(law.args[0]):
            yield law.args[0]
    elif law.fun == MIXTURE:
        for pair in law.args:
            if (
                isinstance(pair, T.Tuple)
                and len(pair.items) == 2
                and is_law_expression(pair.items[1])
            ):
                yield pair.items[1]


def weight_laws_within(owner):
    """The laws with weights that the declaration `owner` writes below the
    head of its right side, at every depth and in the order the file writes
    them: a mixture, a `Categorical` or a `Bernoulli` in the place of the law
    of an operation or of `exp`, or as a component of a mixture. Each is
    given as the declaration holding that law as its term, the form in which
    `check_weights` and `weights_condition` read a law."""
    if not is_law_expression(owner.term):
        return
    pending = list(_inner_laws(owner.term))
    while pending:
        law = pending.pop(0)
        held = replace(owner, term=law)
        if law.fun in _WEIGHT_FAMILIES and _carries_weights(held):
            yield held
        pending[0:0] = list(_inner_laws(law))


def weights_conditions_within(owner, values, refuse) -> tuple:
    """The weight condition, in words, of each law with weights that the
    declaration `owner` writes below the head of its right side
    (`weight_laws_within`) and whose weights `values` does not decide. Each
    sentence names the law and the declaration. A weight that `values`
    decides to fail is refused under distribution-domain (`check_weights`)."""
    sentences = []
    for held in weight_laws_within(owner):
        if check_weights(held, values, refuse, named=_inner_text(owner, held.term)):
            continue
        named = f"the law {to_source(held.term)} within {declaration_identity_text(owner)}"
        sentences.append(weights_condition(held, named=named))
    return tuple(sentences)


def _check_inner_law(owner, law, values, refuse) -> bool:
    """The conditions of `law`, the law that an operation or `exp` changes
    within the declaration `owner`: whether every condition was decided."""
    if not is_law_expression(law):
        return True
    return _check_law(owner, law, values, refuse, _inner_text(owner, law))


def _check_components(owner, mixture, values, refuse) -> bool:
    """The conditions of each component of the mixture `mixture` that is a
    law, within the declaration `owner`, its messages naming the component:
    whether every condition was decided."""
    decided = True
    for pair in mixture.args:
        if not (isinstance(pair, T.Tuple) and len(pair.items) == 2):
            continue
        component = pair.items[1]
        if is_law_expression(component):
            named = _component_text(owner, component)
            decided = _check_law(owner, component, values, refuse, named) and decided
    return decided


def _check_operation(owner, values, refuse, named) -> bool:
    """The conditions on the numbers of `owner`, a declaration or a law within
    one calling an operation: the bounds of `Truncated(D, l, u)` in order,
    l < u, with -inf and inf admitted; the finite factor c > 0 of
    `Scaled(D, c)`; the finite mean m and the finite standard deviation
    s > 0 of `Standardized(D, m, s)`. Whether each number was decided. An
    argument that is no single real number at `values`, a tuple or a
    parameter declared on a collection, is not checked and not refused."""
    call = owner.term
    fun = call.fun
    form = _written_form(fun)
    if fun == TRUNCATED:
        lower = _real_argument(owner, 1, values, refuse, named, endpoint=True, strict=False)
        upper = _real_argument(owner, 2, values, refuse, named, endpoint=True, strict=False)
        if lower is not None and upper is not None and not lower < upper:
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} has the bounds l = {_value_text(call.args[1], lower)} and "
                f"u = {_value_text(call.args[2], upper)}, which are not in order; `{form}` "
                f"takes l < u",
            )
        return lower is not None and upper is not None
    if fun == SCALED:
        factor = _real_argument(owner, 1, values, refuse, named, strict=False)
        if factor is not None and not factor > 0:
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} has the factor c = {_value_text(call.args[1], factor)}, which is not "
                f"positive; `{form}` takes c > 0",
            )
        return factor is not None
    if fun == STANDARDIZED:
        mean = _real_argument(owner, 1, values, refuse, named, strict=False)
        deviation = _real_argument(owner, 2, values, refuse, named, strict=False)
        if deviation is not None and not deviation > 0:
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} has the standard deviation of the result s = "
                f"{_value_text(call.args[2], deviation)}, which is not positive; `{form}` "
                f"takes s > 0",
            )
        return mean is not None and deviation is not None
    return True


def _check_normal_by_deviation(owner, values, refuse, named) -> bool:
    """The conditions of `Normal(μ, σ)`: a finite mean and a finite positive
    standard deviation. Returns whether they were decided. An argument that
    is no single real number at `values` is not checked and not refused."""
    call = owner.term
    mean = _real_argument(owner, 0, values, refuse, named, strict=False)
    deviation = _real_argument(owner, 1, values, refuse, named, strict=False)
    if deviation is not None and not deviation > 0:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has the standard deviation σ = {_value_text(call.args[1], deviation)}, "
            f"which is not positive; `{_written_form(call.fun)}` takes σ > 0",
            write=_value_action(call.args[1], "a standard deviation", "is positive"),
        )
    return mean is not None and deviation is not None


def _inner_text(owner, law):
    """The words naming the law expression `law` within the declaration
    `owner` in a message: the law as the file writes it and the declaration's
    words."""
    return f"the law {to_source(law)} within {declaration_text(owner)}"


@dataclass(frozen=True)
class ArgumentShape:
    """The arguments one admitted family takes: the fewest it admits, the most
    it admits (None where any number above the fewest is admitted), the
    words naming them, which the refusal of a call of another number quotes,
    and the name of each argument in order, as the module docstring writes the
    call. A call may give an argument by that name
    (`syntax/named_arguments.py`); a family whose written call names no
    argument, a mixture or a categorical, takes its arguments by position
    only."""

    fewest: int
    most: int | None
    named: str
    parameters: tuple[str, ...] = ()

    def admits(self, count) -> bool:
        """Whether the family admits a call of `count` arguments."""
        return self.fewest <= count and (self.most is None or count <= self.most)

    def in_words(self) -> str:
        """How many arguments the family takes, in words."""
        if self.most is None:
            return f"{self.fewest} or more arguments"
        if self.most == self.fewest:
            return _counted(self.fewest)
        return f"{self.fewest} or {self.most} arguments"


# the words naming the arguments of the two families of a finite chain
_CHAIN_ARGUMENTS = (
    "the transition probabilities, written as a matrix, named or a tuple of rows, or as the "
    "one row the previous state selects; the chain's states, written as a tuple of points, a "
    "named vector, a set or a tuple of the subjects' sets; and, where a third is written, the "
    "previous state, on which the draw is conditioned"
)
# the arguments each admitted family takes, in the conventions at the head of
# this module: the one table of each family's arguments. `check_argument_count`
# reads it; so do the refusal of a family the table does not name, in
# `graphs/wire_sorts.py`, and the readers of a stage's external calls in the
# fold and the stage, for which a family's call is no external call. The keys
# are the admitted families, the mixture and the four operations.
FAMILY_ARGUMENTS = {
    NORMAL: ArgumentShape(
        fewest=2,
        most=2,
        named="a mean and a variance, or for a tuple subject a mean vector and a "
        "covariance matrix",
        parameters=("μ", "v"),
    ),
    LOGNORMAL: ArgumentShape(
        fewest=2,
        most=2,
        named="a location and a scale, the mean and the standard deviation of the logarithm",
        parameters=("μ", "σ"),
    ),
    UNIFORM: ArgumentShape(
        fewest=2,
        most=2,
        named="the two endpoints of the interval, finite and in order, a < b",
        parameters=("a", "b"),
    ),
    TRUNCATED_NORMAL: ArgumentShape(
        fewest=4,
        most=4,
        named="the mean and the standard deviation of the underlying normal and the two "
        "endpoints of the truncation interval, l < u, with -inf and inf admitted",
        parameters=("μ", "σ", "l", "u"),
    ),
    TRUNCATED_LOGNORMAL: ArgumentShape(
        fewest=4,
        most=4,
        named="the mean and the standard deviation of the logarithm and the two endpoints "
        "of the truncation interval in the draw's own units, 0 ≤ l < u, with 0 and inf "
        "admitted",
        parameters=("μ", "σ", "l", "u"),
    ),
    EXTREME_VALUE: ArgumentShape(
        fewest=2,
        most=2,
        named="a location and a scale, the scale positive",
        parameters=("μ", "s"),
    ),
    DISCRETE_MARKOV: ArgumentShape(
        fewest=2, most=3, named=_CHAIN_ARGUMENTS, parameters=("Π", "points", "z_pre")
    ),
    MARKOV_CHAIN: ArgumentShape(
        fewest=2, most=3, named=_CHAIN_ARGUMENTS, parameters=("Π", "points", "z_pre")
    ),
    MIXTURE: ArgumentShape(
        fewest=2, most=None, named="one pair of a weight and a component for each component"
    ),
    CATEGORICAL: ArgumentShape(
        fewest=1,
        most=1,
        named="the weights, written as a tuple, as the rows of a matrix or as the "
        "one row a previous state selects",
    ),
    BERNOULLI: ArgumentShape(fewest=1, most=1, named="one probability", parameters=("p",)),
    NORMAL_BY_DEVIATION: ArgumentShape(
        fewest=2, most=2, named="a mean and a standard deviation", parameters=("μ", "σ")
    ),
    POINT_MASS: ArgumentShape(fewest=1, most=1, named="the one point", parameters=("x",)),
    TRUNCATED: ArgumentShape(
        fewest=3,
        most=3,
        named="a law and the two bounds of the interval, l < u, with -inf and inf admitted",
    ),
    SCALED: ArgumentShape(fewest=2, most=2, named="a law and a positive factor"),
    STANDARDIZED: ArgumentShape(
        fewest=3, most=3, named="a law, the mean and the positive standard deviation of the result"
    ),
    MEAN_ONE: ArgumentShape(
        fewest=1, most=1, named="a law with a positive draw and a finite mean"
    ),
}


def check_argument_count(owner, refuse) -> None:
    """The number of arguments each family call of one declaration writes,
    against the arguments its family takes in `FAMILY_ARGUMENTS`. A call of
    another number is refused under the rule readable-form, the message naming
    the family and the arguments it takes. A call of a family the table does
    not name is not checked: it is an author's own provider, whose signature
    the stage does not fix. A declaration that is no call is not checked
    either. A call of `exp` that holds a distribution call takes one
    argument, the law, and a call of another number is refused under the same
    rule; `exp` on numbers is not checked here."""
    for term in _family_calls(owner.term):
        declared = FAMILY_ARGUMENTS[term.fun]
        if declared.admits(len(term.args)):
            continue
        refuse(
            "readable-form",
            owner.address,
            f"{declaration_text(owner)} writes {to_source(term)}, a call of "
            f"{_counted(len(term.args))}; `{term.fun}` takes {declared.in_words()}, "
            f"{declared.named}; write the call with the arguments the "
            f"{'operation' if term.fun in OPERATIONS else 'family'} takes",
            write=f"Write the call of `{term.fun}` with {declared.in_words()}, {declared.named}",
        )
    for term in _exponentials_of_distributions(owner.term):
        if len(term.args) == 1:
            continue
        refuse(
            "readable-form",
            owner.address,
            f"{declaration_text(owner)} writes {to_source(term)}, a call of "
            f"{_counted(len(term.args))} that holds a distribution; `{EXPONENTIAL}` applied to "
            f"a law takes one argument, the law; write `{EXPONENTIAL}` applied to one law",
            write=f"Write the call of `{EXPONENTIAL}` with one argument, the law",
        )


def _family_calls(term):
    """Every call of an admitted family within the term `term`, the head call
    first and then the calls its arguments hold, in the order it is written."""
    if isinstance(term, T.Call) and term.fun in FAMILY_ARGUMENTS:
        yield term
    for part in _subterms(term):
        yield from _family_calls(part)


def _exponentials_of_distributions(term):
    """Every call of `exp` within the term `term` whose arguments hold a
    distribution call, the outermost first, in the order it is written."""
    if isinstance(term, T.Call) and term.fun == EXPONENTIAL and _holds_distribution(term):
        yield term
    for part in _subterms(term):
        yield from _exponentials_of_distributions(part)


def _subterms(term):
    """The retained terms a term holds directly, in the order of its fields."""
    if isinstance(term, (tuple, list)):
        for item in term:
            yield item
        return
    if not is_dataclass(term):
        return
    for field in fields(term):
        value = getattr(term, field.name)
        if isinstance(value, (tuple, list)) or is_dataclass(value):
            yield value


# --- the form of a law expression ---


# the terms of arithmetic on numbers
_ARITHMETIC = (T.Neg, T.Add, T.Sub, T.Mul, T.Div, T.Pow)


def is_law_expression(term) -> bool:
    """Whether a term is a law expression: a distribution call, or `exp`
    applied to one argument that is a law expression."""
    if not isinstance(term, T.Call):
        return False
    if term.fun in FAMILY_ARGUMENTS:
        return True
    return term.fun == EXPONENTIAL and len(term.args) == 1 and is_law_expression(term.args[0])


def _holds_distribution(term) -> bool:
    """Whether a term holds a distribution call, the term itself included."""
    return next(_family_calls(term), None) is not None


def _function_of_numbers(name, functions) -> bool:
    """Whether `name` is a function of numbers: a function the stage declares,
    among `functions`, or a function the table of definitions defines that is
    no distribution call and no operator of a builder."""
    if name in functions:
        return True
    # imported here, since the module of definitions imports this module
    from bellman.native.identity import OPERATOR_KINDS
    from bellman.typing.primitive_definitions import primitive_definition

    return (
        primitive_definition(name) is not None
        and name not in FAMILY_ARGUMENTS
        and name not in OPERATOR_KINDS
        # the definition of a relation, which no line writes as a call
        and name != "Relation"
    )


def _no_law_case(term, functions) -> str:
    """The words saying what a term that is no law expression is, where a law
    is taken: a number, arithmetic on a distribution, a function of numbers on
    a distribution, or a term that is no law."""
    if not _holds_distribution(term):
        return "a number" if _names_read(term) is not None else "a term that is no law"
    if isinstance(term, _ARITHMETIC):
        return "arithmetic on a distribution"
    if isinstance(term, T.Call) and (
        term.fun == EXPONENTIAL or _function_of_numbers(term.fun, functions)
    ):
        return "a function of numbers on a distribution"
    return "a term that is no law"


def _exponential_of_one_term(term) -> bool:
    """Whether a term is `exp` applied to one argument."""
    return isinstance(term, T.Call) and term.fun == EXPONENTIAL and len(term.args) == 1


def check_law_form(owner, refuse, functions=()) -> None:
    """The form of the right side of one distribution line, refused under the
    rule readable-form. A right side that is a law expression has each of its
    places checked (`_check_places`). A right side that is `exp` applied to
    one argument holding a distribution call has that argument checked as a
    place for a law. A right side that is arithmetic, or a call of a function
    of numbers other than `exp`, and that holds a distribution call, is
    refused. Every other right side is not checked. `functions` holds the
    names of the functions the stage declares."""
    term = owner.term
    if is_law_expression(term):
        _check_places(owner, term, refuse, functions)
        return
    if not _holds_distribution(term):
        return
    if _exponential_of_one_term(term):
        _check_law_place(owner, term, 0, term.args[0], refuse, functions)
        return
    if isinstance(term, _ARITHMETIC) or (
        isinstance(term, T.Call)
        and term.fun != EXPONENTIAL
        and _function_of_numbers(term.fun, functions)
    ):
        case = _no_law_case(term, functions)
        refuse(
            "readable-form",
            owner.address,
            f"the declaration `{names_text(owner.subjects)} ~ {to_source(term)}` writes {case}, "
            f"which is no law; a law is a family, an operation on a law, `exp` applied to a "
            f"law or a mixture",
            write=(
                "Write the law as a family, an operation on a law, `exp` applied to a law or a "
                "mixture"
            ),
        )


def _check_places(owner, law, refuse, functions) -> None:
    """The places of the law expression `law` within one declaration: the
    first argument of an operation and the argument of `exp` take a law; a
    component of a mixture takes a law or a number expression; every other
    argument, a weight of a mixture included, takes a number."""
    fun, arguments = law.fun, law.args
    if fun == EXPONENTIAL or fun in OPERATIONS:
        for position, argument in enumerate(arguments):
            if position == 0:
                _check_law_place(owner, law, position, argument, refuse, functions)
            else:
                _check_number_place(owner, law, f"argument {position + 1}", argument, refuse)
        return
    if fun == MIXTURE:
        for position, pair in enumerate(arguments):
            if not (isinstance(pair, T.Tuple) and len(pair.items) == 2):
                continue
            weight, component = pair.items
            place = f"the weight of component {position + 1}"
            _check_number_place(owner, law, place, weight, refuse)
            if is_law_expression(component):
                _check_places(owner, component, refuse, functions)
            elif _exponential_of_one_term(component) and _holds_distribution(component):
                # `exp` applied to one term that is no law: the fault is that term
                _check_law_place(owner, component, 0, component.args[0], refuse, functions)
            elif _holds_distribution(component):
                case = _no_law_case(component, functions)
                refuse(
                    "readable-form",
                    owner.address,
                    f"{declaration_text(owner)} writes {to_source(component)} as component "
                    f"{position + 1} of `{MIXTURE}`, {case}; a component of a mixture is a law "
                    f"or a number",
                    write=f"Write component {position + 1} of `{MIXTURE}` as a law or a number",
                )
        return
    for position, argument in enumerate(arguments):
        _check_number_place(owner, law, f"argument {position + 1}", argument, refuse)


def _check_law_place(owner, law, position, argument, refuse, functions) -> None:
    """The argument at `position` of `law`, a place for a law: a law expression
    has its own places checked, and any other term is refused. Where the
    argument is `exp` applied to one term that holds a distribution and is no
    law, that term is refused at its place under `exp`."""
    if is_law_expression(argument):
        _check_places(owner, argument, refuse, functions)
        return
    if _exponential_of_one_term(argument) and _holds_distribution(argument):
        _check_law_place(owner, argument, 0, argument.args[0], refuse, functions)
        return
    case = _no_law_case(argument, functions)
    refuse(
        "readable-form",
        owner.address,
        f"{declaration_text(owner)} writes {to_source(argument)} as argument {position + 1} of "
        f"`{law.fun}`, {case}, where `{law.fun}` takes a law; write a family, an operation on "
        f"a law or `exp` applied to a law there",
        write=f"Write a law as argument {position + 1} of `{law.fun}`",
    )


def _check_number_place(owner, law, place, argument, refuse) -> None:
    """The argument `argument` of `law` at `place`, a place for a number: a
    term holding a distribution call is refused."""
    if not _holds_distribution(argument):
        return
    kind = "an operation" if law.fun in OPERATIONS or law.fun == EXPONENTIAL else "a family"
    if law.fun == MIXTURE:
        kind = "a mixture"
    refuse(
        "readable-form",
        owner.address,
        f"{declaration_text(owner)} writes {to_source(argument)} as {place} of `{law.fun}`, a "
        f"distribution where {kind} takes a number; write a number there",
        write=f"Write a number as {place} of `{law.fun}`",
    )


# --- the tree of a law expression ---


def law_tree(term, values=None):
    """The tree of the law expression `term`, as its root node, or None where
    `term` is no law expression. A node is the triple (name, arguments,
    values): the family, the operation, `exp` or `Mixture`; each argument as
    `to_source` prints it; and for each argument its number at `values`, or
    its node where it is a law, or for a component of a mixture the pair of
    the number of its weight and the node of the component. A number is None
    where the argument is no single number at `values`: a parameter with no
    value there, or an argument that reads a state or another shock.
    `TruncatedNormal(μ, σ, l, u)`
    and `TruncatedLogNormal(μ, σ, l, u)` have the tree of
    `Truncated(Normal(μ, σ), l, u)` and `Truncated(LogNormal(μ, σ), l, u)`,
    and a number expression x as a component of a mixture the node of
    `PointMass(x)`."""
    if not is_law_expression(term):
        return None
    return _tree_node(term, values)


def _tree_node(law, values):
    """The node of the law expression `law` at `values`."""
    fun, arguments = law.fun, tuple(law.args)
    if fun in (TRUNCATED_NORMAL, TRUNCATED_LOGNORMAL) and len(arguments) == 4:
        inner = NORMAL_BY_DEVIATION if fun == TRUNCATED_NORMAL else LOGNORMAL
        composed = T.Call(TRUNCATED, (T.Call(inner, arguments[:2]), *arguments[2:]))
        return _tree_node(composed, values)
    texts = tuple(to_source(argument) for argument in arguments)
    if fun == MIXTURE:
        items = tuple(
            (numeric_value(pair.items[0], values), _component_node(pair.items[1], values))
            if isinstance(pair, T.Tuple) and len(pair.items) == 2
            else None
            for pair in arguments
        )
        return (fun, texts, items)
    items = tuple(
        _tree_node(argument, values)
        if is_law_expression(argument)
        else numeric_value(argument, values)
        for argument in arguments
    )
    return (fun, texts, items)


def _component_node(component, values):
    """The node of a component of a mixture: its own node where it is a law,
    the node of `PointMass(x)` where it is a number expression x, and None
    otherwise."""
    if is_law_expression(component):
        return _tree_node(component, values)
    if _names_read(component) is None:
        return None
    return (POINT_MASS, (to_source(component),), (numeric_value(component, values),))


def check_weights(owner, values, refuse, dimension=None, named=None) -> bool:
    """The weight condition of a declaration where `values` decides it,
    refused under the rule distribution-domain. Each written probability
    vector of a mixture or a categorical lies in the unit interval and sums to
    one. A categorical that selects a row of a written matrix carries one
    vector per row. A categorical that selects from a matrix the file does not
    write out is decided once the values bind the matrix, or each named row:
    every row has one entry per member of the subject's set, `dimension`,
    where that count is known, lies in the unit interval and sums to one; the
    refusal names the row. The p of a `Bernoulli(p)` lies in the unit
    interval. Returns whether every condition was decided. `named` holds the
    words naming the law in a message, where `owner` holds a law written
    below the head of a right side (`weight_laws_within`); None for a
    declaration, which is named by `declaration_text`."""
    decided = True
    named = named or declaration_text(owner)
    probability = bernoulli_probability(owner)
    if probability is not None:
        number = numeric_value(probability, values)
        if number is None:
            return False
        if not 0.0 <= number <= 1.0:
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} has the probability {to_source(probability)} = "
                f"{number!r}, which is not a probability; `Bernoulli(p)` takes p in [0, 1]",
            )
        return True
    if weight_matrix_text(owner) is not None:
        # the file does not write the rows: the values bind them, or the
        # obligation the fold records remains required
        rows = _named_rows(owner, values)
        if rows is None:
            return False
        matrix = weight_matrix_text(owner)
        for key, row in rows:
            if dimension is not None and len(row) != dimension:
                refuse(
                    "distribution-domain",
                    owner.address,
                    f"the row at {key} of {matrix}, the matrix {named} selects "
                    f"from, has {len(row)} entries where the subject's set has {dimension} "
                    f"members at the values; write one probability "
                    f"per member",
                    write=f"Write {dimension} probabilities in the row at {key}, one per member",
                )
            outside = [number for number in row if not 0.0 <= number <= 1.0]
            if outside:
                refuse(
                    "distribution-domain",
                    owner.address,
                    f"the row at {key} of {matrix}, the matrix {named} selects "
                    f"from, has the entry {outside[0]!r}, which is not a probability; each entry "
                    f"lies in [0, 1]",
                )
            total = math.fsum(row)
            if abs(total - 1.0) > tolerance([total]):
                refuse(
                    "distribution-domain",
                    owner.address,
                    f"the row at {key} of {matrix}, the matrix {named} selects "
                    f"from, sums to {total!r}, not to one; write rows that sum to one",
                    write=f"Write the row at {key} with entries that sum to one",
                )
        return True
    for weights in weights_of(owner):
        numbers = [numeric_value(term, values) for term in weights]
        if any(number is None for number in numbers):
            decided = False
            continue
        written = ", ".join(to_source(term) for term in weights)
        if dimension is not None and len(weights) != dimension:
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} writes {len(weights)} weights, {written}, where the "
                f"subject's set has {dimension} members at the values; "
                f"write one weight per member",
                write=f"Write {dimension} weights, one per member",
            )
        outside = [
            (term, number) for term, number in zip(weights, numbers) if not 0.0 <= number <= 1.0
        ]
        if outside:
            term, number = outside[0]
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} has the weight {_value_text(term, number)}, which "
                f"is not a probability; each weight of {written} lies in [0, 1] and they sum to "
                f"one; "
                f"write weights in the unit interval",
                write=_value_action(term, "a weight", "lies in the unit interval"),
            )
        total = math.fsum(numbers)
        if abs(total - 1.0) > tolerance([total]):
            refuse(
                "distribution-domain",
                owner.address,
                f"the weights {written} of {named} sum to {total!r}, not to "
                f"one; write weights that sum to one",
                write="Write weights that sum to one",
            )
    return decided


def _named_rows(owner, values):
    """The rows of a named matrix, by position, or of a tuple of named rows, by
    name, that a categorical selects from, read from `values`; else None."""
    argument = owner.term.args[0]
    family = argument.family
    if isinstance(family, T.Sym) and isinstance(family.symbol, T.Constant):
        matrix = values.get(family.symbol.name)
        if not _is_sequence(matrix) or not all(_is_sequence(row) for row in matrix):
            return None
        rows = [(f"position {index + 1}", row) for index, row in enumerate(matrix)]
    elif isinstance(family, T.Tuple) and all(
        isinstance(item, T.Sym) and isinstance(item.symbol, T.Constant) for item in family.items
    ):
        rows = [(item.symbol.name, values.get(item.symbol.name)) for item in family.items]
        if not all(_is_sequence(row) for _, row in rows):
            return None
    else:
        return None
    read = []
    for key, row in rows:
        numbers = [_number_of(entry) for entry in row]
        if any(number is None for number in numbers):
            return None
        read.append((key, numbers))
    return read


def _is_sequence(value) -> bool:
    """Whether a calibration value is a sequence of entries, a list or a
    tuple and no string."""
    return isinstance(value, (list, tuple))


def _number_of(value):
    """A calibration entry as a float, or None where it is no number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def weights_condition(owner, named=None) -> str:
    """The weight condition of a declaration in words, the sentence of the
    obligation the fold records: each written probability vector lies in the
    unit interval and sums to one; the rows of a named transition matrix
    likewise; and the two points of a `Bernoulli` have the probabilities
    1 - p (the first) and p (the second), with p in the unit interval. The
    complement is the term 1 - p, which the printer writes with a compound p
    in brackets. `named` holds the words naming the law in the sentence,
    where `owner` holds a law written below the head of a right side; None
    for a declaration, which is named by `declaration_identity_text`."""
    named = named or declaration_identity_text(owner)
    probability = bernoulli_probability(owner)
    if probability is not None:
        complement = T.Sub(T.Number(1), probability)
        return (
            f"{named} gives its subject the value 1 with probability "
            f"{to_source(probability)} and the value 0 with probability {to_source(complement)}, "
            f"both in its declared set, and {to_source(probability)} lies in [0, 1]"
        )
    written_matrix = weight_matrix_text(owner)
    if written_matrix is not None:
        return (
            f"each row of {written_matrix}, the matrix {named} selects "
            f"from, lies in [0, 1] and sums to one"
        )
    lists = weights_of(owner)
    written = "; ".join(
        "(" + ", ".join(to_source(term) for term in weights) + ")" for weights in lists
    )
    return (
        f"the weights {written} of {named} each lie in [0, 1] and sum "
        f"to one"
    )


def weights_of(owner):
    """The retained weight lists of a declaration that carries weights, one
    list per probability vector the declaration writes: the first item of each
    pair of a `Mixture`; the items of the tuple of a `Categorical`; and, where
    a `Categorical` selects a row of a written matrix, as a Markov chain is
    written, one list per row. Empty for another family or another shape,
    including a `Bernoulli(p)`, whose two weights are p and 1 - p and sum to
    one by construction. That p lies in the unit interval is stated by
    `weights_condition` and decided by `check_weights`."""
    term = owner.term
    if not isinstance(term, T.Call):
        return ()
    if term.fun == MIXTURE:
        pairs = list(term.args)
        if not pairs or any(
            not (isinstance(item, T.Tuple) and len(item.items) == 2) for item in pairs
        ):
            return ()
        return (tuple(item.items[0] for item in pairs),)
    if term.fun == CATEGORICAL and len(term.args) == 1:
        argument = term.args[0]
        if isinstance(argument, T.Tuple):
            if all(isinstance(item, T.Tuple) for item in argument.items):
                return tuple(tuple(row.items) for row in argument.items)
            return (tuple(argument.items),)
        # a row selected from a written matrix (`T.Select` of a `T.Tuple` of
        # rows, as a Markov chain is written): every row is a probability
        # vector
        matrix = argument.family if isinstance(argument, T.Select) else None
        if (
            isinstance(matrix, T.Tuple)
            and matrix.items
            and all(isinstance(row, T.Tuple) for row in matrix.items)
        ):
            return tuple(tuple(row.items) for row in matrix.items)
    return ()


def weight_matrix_text(owner):
    """The matrix a `Categorical` selects a row of, as it is written, where
    its rows are not written out in the file: a declared name, as
    `z ~ Categorical(Π[z_prev])` writes a Markov chain, or a tuple of named
    rows, as `e_n ~ Categorical((Q_h, Q_m, Q_l)[e_c])` writes one. None where
    the rows are written out, which `weights_of` reads, and for another family
    or another shape. That each row is a probability vector is a condition no
    number in the file decides, so the fold records it as an obligation, which
    stays undecided until the calibration binds the rows."""
    term = owner.term
    if not isinstance(term, T.Call) or term.fun != CATEGORICAL or len(term.args) != 1:
        return None
    argument = term.args[0]
    if not isinstance(argument, T.Select):
        return None
    family = argument.family
    if (
        isinstance(family, T.Tuple)
        and family.items
        and all(isinstance(row, T.Tuple) for row in family.items)
    ):
        return None
    return to_source(family)


def bernoulli_probability(owner):
    """The retained term p of a `Bernoulli(p)` declaration, or None for
    another family or another shape."""
    term = owner.term
    if isinstance(term, T.Call) and term.fun == BERNOULLI and len(term.args) == 1:
        return term.args[0]
    return None


def _check_normal(owner, values, refuse, *, indexed=False, dimension=None, named=None) -> bool:
    """The conditions of a normal declaration on the dimension of its mean and
    covariance and on the covariance; whether those at numbers were decided."""
    term = owner.term
    parts = normal_mean_and_covariance(owner, indexed=indexed)
    if parts is None:
        declaration = declaration_text(owner)
        refuse(
            "distribution-domain",
            owner.address,
            f"{named or declaration} writes N({', '.join(to_source(a) for a in term.args)}), "
            f"whose mean and covariance do not have the dimension {len(owner.subjects)} of its "
            f"subject; `N(μ, v)` of one shock takes a mean and a variance, "
            f"`N((μ₁, …), ((Σ₁₁, …), …))` of a tuple a mean tuple and a covariance matrix",
        )
    covariance = parts.covariance
    if isinstance(parts, NamedMeanAndCovariance):
        mean_name, covariance_name = parts.means[0].symbol.name, covariance[0][0].symbol.name
        if mean_name not in values or covariance_name not in values:
            return False
        mean, matrix = values[mean_name], values[covariance_name]
        if not (
            _is_sequence(mean) and _is_sequence(matrix) and all(_is_sequence(r) for r in matrix)
        ):
            refuse(
                "distribution-domain",
                owner.address,
                f"{named or declaration_text(owner)} names "
                f"{mean_name} as its mean vector and {covariance_name} as its covariance "
                f"matrix, but their "
                f"calibration values do not have those shapes; "
                f"write one mean entry and one covariance row per component",
                write=(
                    f"Write one mean entry in {mean_name} and one covariance row in "
                    f"{covariance_name} per component"
                ),
            )
        rows = [[_number_of(entry) for entry in row] for row in matrix]
        means = [_number_of(entry) for entry in mean]
        if any(entry is None for row in rows for entry in row) or any(m is None for m in means):
            return False
        sizes = {len(means), len(rows), *(len(row) for row in rows)}
        if dimension is not None:
            sizes.add(dimension)
        if len(sizes) != 1:
            refuse(
                "distribution-domain",
                owner.address,
                f"the mean {mean_name} of {named or declaration_text(owner)} "
                f"has {len(means)} entries and the covariance {covariance_name} {len(rows)} "
                f"rows of {', '.join(str(len(row)) for row in rows)} entries, where "
                f"{names_text(owner.subjects)} has "
                f"{dimension if dimension is not None else 'one component per member'}"
                f"{' components at the values' if dimension is not None else ''}; write one "
                f"mean entry and one covariance row per component",
                write=(
                    f"Write one mean entry in {mean_name} and one covariance row in "
                    f"{covariance_name} per component"
                ),
            )
        matrix = rows
    else:
        if indexed and dimension is not None and len(covariance) != dimension:
            declaration = declaration_text(owner)
            refuse(
                "distribution-domain",
                owner.address,
                f"{named or declaration} is written for {len(covariance)} component"
                f"{'s' if len(covariance) != 1 else ''}, where {names_text(owner.subjects)} has "
                f"{dimension} components at the values; write the law "
                f"with one mean entry and one covariance row per component",
                write=(
                    f"Write the law with one mean entry and one covariance row for each of the "
                    f"{dimension} components"
                ),
            )
        matrix = number_matrix(covariance, values)
        if matrix is None:
            return False
    within = tolerance(entry for row in matrix for entry in row)
    n = len(matrix)
    asymmetric = [
        (i, j)
        for i in range(n)
        for j in range(i + 1, n)
        if abs(matrix[i][j] - matrix[j][i]) > within
    ]
    if n == 1 and matrix[0][0] < 0:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named or declaration_text(owner)} has the variance "
            f"{_value_text(covariance[0][0], matrix[0][0])}, which is negative; `N(μ, v)` "
            f"takes the variance v ≥ 0; "
            f"write a nonnegative variance",
            write=_value_action(covariance[0][0], "a variance", "is nonnegative"),
        )
    if asymmetric:
        i, j = asymmetric[0]
        refuse(
            "distribution-domain",
            owner.address,
            f"the covariance of {named or declaration_text(owner)} is not "
            f"symmetric: entry ({i + 1}, {j + 1}) is {matrix[i][j]!r} and entry "
            f"({j + 1}, {i + 1}) is {matrix[j][i]!r}; "
            f"write a "
            f"symmetric covariance matrix",
            write=(
                f"Write a symmetric covariance matrix, whose entries ({i + 1}, {j + 1}) and "
                f"({j + 1}, {i + 1}) are equal"
            ),
        )
    if n > 1:
        lowest = smallest_eigenvalue(matrix)
        if lowest < -within:
            refuse(
                "distribution-domain",
                owner.address,
                f"the covariance "
                f"{to_source(T.Tuple(tuple(T.Tuple(tuple(row)) for row in covariance)))} of "
                f"{named or declaration_text(owner)} is not positive semidefinite: its "
                f"smallest eigenvalue is {lowest!r}; write a symmetric positive semidefinite "
                f"covariance matrix",
                write="Write a symmetric positive semidefinite covariance matrix",
            )
    return True


def _check_lognormal(owner, values, refuse, named=None) -> bool:
    """The condition σ ≥ 0 of a lognormal declaration `LogNormal(μ, σ)` where
    `values` makes σ a number; returns whether it was decided."""
    term = owner.term
    named = named or declaration_text(owner)
    deviation = numeric_value(term.args[1], values)
    if deviation is None:
        return False
    if deviation < 0:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has the standard deviation of the "
            f"logarithm {to_source(term.args[1])} = {deviation!r}, which is negative; "
            f"`LogNormal(μ, σ)` takes σ ≥ 0",
        )
    return True


# the arguments of the four real-parameter families, of `Normal` and of the
# four operations in order, each as the letter of the written form and the
# words naming it in a message
_PARAMETERS = {
    UNIFORM: (("a", "the lower endpoint"), ("b", "the upper endpoint")),
    TRUNCATED_NORMAL: (
        ("μ", "the mean"),
        ("σ", "the standard deviation"),
        ("l", "the lower endpoint"),
        ("u", "the upper endpoint"),
    ),
    TRUNCATED_LOGNORMAL: (
        ("μ", "the mean of the logarithm"),
        ("σ", "the standard deviation of the logarithm"),
        ("l", "the lower endpoint"),
        ("u", "the upper endpoint"),
    ),
    EXTREME_VALUE: (("μ", "the location"), ("s", "the scale")),
    NORMAL_BY_DEVIATION: (("μ", "the mean"), ("σ", "the standard deviation")),
    POINT_MASS: (("x", "the point"),),
    TRUNCATED: (("D", "the law"), ("l", "the lower bound"), ("u", "the upper bound")),
    SCALED: (("D", "the law"), ("c", "the factor")),
    STANDARDIZED: (
        ("D", "the law"),
        ("m", "the mean of the result"),
        ("s", "the standard deviation of the result"),
    ),
    MEAN_ONE: (("D", "the law"),),
}
# the condition on the numbers of each of the four families, of `Normal`,
# of `PointMass` and of the three operations that take numbers: the sentence
# `parameter_condition` completes with the written arguments, one
# `letter = term` per position
_DOMAIN_CONDITIONS = {
    UNIFORM: "a < b, with {0} and {1}, both finite",
    TRUNCATED_NORMAL: "σ > 0 and l < u, with {0} and {1} finite, {2} and {3}",
    TRUNCATED_LOGNORMAL: "σ > 0 and 0 ≤ l < u, with {0} and {1} finite, {2} and {3}",
    EXTREME_VALUE: "s > 0, with {0} and {1}, both finite",
    NORMAL_BY_DEVIATION: "σ > 0, with {0} and {1}, both finite",
    POINT_MASS: "x is finite, with {0}",
    TRUNCATED: "l < u, with {1} and {2}",
    SCALED: "c > 0, with {1} finite",
    STANDARDIZED: "s > 0, with {1} and {2}, both finite",
}


def _check_uniform(owner, values, refuse, named) -> bool:
    """The conditions of `Uniform(a, b)`: two real endpoints, both finite, in
    order, a < b. Returns whether they were decided."""
    lower = _real_argument(owner, 0, values, refuse, named)
    upper = _real_argument(owner, 1, values, refuse, named)
    if lower is None or upper is None:
        return False
    if not lower < upper:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has the endpoints a = {_value_text(owner.term.args[0], lower)} and "
            f"b = {_value_text(owner.term.args[1], upper)}, which are not in order; "
            f"`Uniform(a, b)` takes a < b",
        )
    return True


def _check_truncated(owner, values, refuse, named) -> bool:
    """The conditions of `TruncatedNormal(μ, σ, l, u)`, finite real μ, finite
    σ > 0 and extended-real l < u, and of `TruncatedLogNormal(μ, σ, l, u)`,
    which takes 0 ≤ l < u; returns whether they were decided."""
    fun = owner.term.fun
    form = _written_form(fun)
    mean = _real_argument(owner, 0, values, refuse, named)
    deviation = _real_argument(owner, 1, values, refuse, named)
    if deviation is not None and not deviation > 0:
        letter, words = _PARAMETERS[fun][1]
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has {words} {letter} = "
            f"{_value_text(owner.term.args[1], deviation)}, which is not positive; "
            f"`{form}` takes {letter} > 0",
        )
    lower = _real_argument(owner, 2, values, refuse, named, endpoint=True)
    upper = _real_argument(owner, 3, values, refuse, named, endpoint=True)
    if fun == TRUNCATED_LOGNORMAL and lower is not None and lower < 0:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has the lower endpoint l = {_value_text(owner.term.args[2], lower)}, "
            f"which is negative; `{form}` takes 0 ≤ l < u, the draw "
            f"being positive, with 0 for no lower bound",
        )
    if lower is not None and upper is not None and not lower < upper:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has the truncation endpoints l = {_value_text(owner.term.args[2], lower)} "
            f"and u = {_value_text(owner.term.args[3], upper)}, which are not in order; "
            f"`{form}` takes l < u",
        )
    return None not in (mean, deviation, lower, upper)


def law_support(owner, values):
    """The support of a declared law at the numbers `values` gives its
    arguments, as a `truncation.Support`, where the package knows it: for a
    truncated lognormal whose four arguments are numbers that satisfy its
    conditions, the interval [l, u] of the draw, open at a lower endpoint 0
    and at an upper endpoint inf. `Truncated(LogNormal(μ, σ), l, u)` has the
    support of `TruncatedLogNormal(μ, σ, l, u)`. None for another law,
    a mixture with a truncated component included, and where a number is
    missing."""
    arguments = _truncated_lognormal_arguments(owner.term)
    if arguments is None:
        return None
    numbers = [numeric_value(argument, values) for argument in arguments]
    if any(number is None for number in numbers):
        return None
    mean, deviation, lower, upper = numbers
    if math.isinf(mean) or math.isinf(deviation) or not deviation > 0 or not 0 <= lower < upper:
        return None
    return truncation.support(lower, upper)


def _truncated_lognormal_arguments(term):
    """The four arguments μ, σ, l and u of a truncated lognormal law, written
    `TruncatedLogNormal(μ, σ, l, u)` or `Truncated(LogNormal(μ, σ), l, u)`;
    None for another term."""
    if not isinstance(term, T.Call):
        return None
    if term.fun == TRUNCATED_LOGNORMAL and len(term.args) == 4:
        return tuple(term.args)
    if term.fun == TRUNCATED and len(term.args) == 3:
        inner = term.args[0]
        if isinstance(inner, T.Call) and inner.fun == LOGNORMAL and len(inner.args) == 2:
            return (*inner.args, *term.args[1:])
    return None


def _check_extreme_value(owner, values, refuse, named) -> bool:
    """The conditions of `TypeIExtremeValue(μ, s)`: a finite real location
    and a finite positive scale. Returns whether they were decided."""
    location = _real_argument(owner, 0, values, refuse, named)
    scale = _real_argument(owner, 1, values, refuse, named)
    if scale is not None and not scale > 0:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has the scale s = {_value_text(owner.term.args[1], scale)}, which is not "
            f"positive; `TypeIExtremeValue(μ, s)` takes s > 0",
        )
    return location is not None and scale is not None


def _real_argument(owner, position, values, refuse, named, *, endpoint=False, strict=True):
    """The number the argument at `position` of a real-parameter family's call
    takes at `values`, or None where it has none or is refused. With `strict`
    False, a tuple argument and a name whose value is no real number give
    None without a refusal."""
    call = owner.term
    term = call.args[position]
    letter, words = _PARAMETERS[call.fun][position]
    form = _written_form(call.fun)
    if isinstance(term, T.Tuple):
        if not strict:
            return None
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} writes {words} {letter} as {to_source(term)}, which is not a real number; "
            f"`{form}` takes real arguments",
        )
        return None
    names = _names_read(term)
    # a term outside the arithmetic `numeric_value` evaluates keeps its
    # condition as the obligation distribution-parameters-in-domain
    if names is None:
        return None
    if any(name not in values for name in names):
        return None
    # the binder refuses earlier a value that is no real number for a parameter
    # declared on a real set; this loop refuses one that comes by another path
    for name in sorted(names):
        if _number_of(values[name]) is None:
            if not strict:
                return None
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} has {words} {letter} = {to_source(term)}, where {name} = "
                f"{values[name]!r}, which is not a real number; `{form}` takes real arguments",
            )
            return None
    number = numeric_value(term, values)
    if number is None:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has {words} {letter} = {to_source(term)}, which has no number: a "
            f"division by zero, a power with no real value or a power beyond the "
            f"floating-point range; `{form}` takes real arguments",
        )
        return None
    if math.isnan(number):
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has {words} {letter} = {to_source(term)}, which is not a number; "
            f"`{form}` takes real arguments",
        )
        return None
    if math.isinf(number) and not endpoint:
        refuse(
            "distribution-domain",
            owner.address,
            f"{named} has {words} {letter} = {_value_text(term, number)}, which is not finite; "
            f"`{form}` takes a finite {letter}",
        )
        return None
    return number


def _value_action(term, noun, held):
    """The action of a condition that the number of `term` fails, `noun` what
    the term is and `held` the condition in words."""
    names = sorted(_names_read(term) or ())
    written = to_source(term)
    if not names:
        return f"Write {noun} that {held} in place of {written}"
    return (
        f"Give {' and '.join(names)} {'a value' if len(names) == 1 else 'values'} in the "
        f"calibration file at which {'it' if written in names else written} {held}"
    )


def _value_text(term, number):
    """A term and the number it takes, `b_y = 1.0`, or the term alone where
    it is written as that number."""
    written = to_source(term)
    try:
        same = float(written.replace("∞", "inf")) == number
    except ValueError:
        same = False
    return written if same else f"{written} = {number!r}"


def _written_form(family):
    """The written form of a real-parameter family's call, `Uniform(a, b)`."""
    return f"{family}({', '.join(letter for letter, _ in _PARAMETERS[family])})"


def _scalar_laws(owner, text=None):
    """The calls of a family in `SCALAR_FAMILIES` that `owner` writes, each as
    a declaration with the words naming it, None where it is `owner` itself."""
    for call in _family_calls(owner.term):
        if call.fun not in SCALAR_FAMILIES:
            continue
        if call is owner.term:
            yield owner, None
        else:
            yield replace(owner, term=call), _component_text(owner, call, text or declaration_text)


def check_real_parameter_shapes(owner, non_real, refuse) -> None:
    """The shapes a uniform, truncated normal or type-I extreme-value law
    admits, as the declaration or as a component of a mixture, refused under
    the rule distribution-domain at the declaration's address: the
    declaration has one subject, real or a collection of real components,
    and no argument reads a parameter whose value is no real number.
    `non_real` maps the name of each such parameter to its declared set and
    the words naming that set's kind, `a collection` for `μ : I_J → ℝ` and
    `a product set` for `b : ℝ × ℝ`."""
    for law, named in _scalar_laws(owner):
        family = law.term.fun
        if family not in REAL_PARAMETER_FAMILIES:
            continue
        named = named or declaration_text(owner)
        if len(owner.subjects) != 1:
            refuse(
                "distribution-domain",
                owner.address,
                f"{named} has the subjects {names_text(owner.subjects)}; "
                f"`{_written_form(family)}` is the law of one real subject, or of each component "
                f"of a collection",
            )
        for argument, (letter, words) in zip(law.term.args, _PARAMETERS[family]):
            for name in sorted(_names_read(argument) or ()):
                if name in non_real:
                    declared, kind = non_real[name]
                    refuse(
                        "distribution-domain",
                        owner.address,
                        f"{named} has {words} {letter} = {to_source(argument)}, which reads the "
                        f"parameter {name}, declared on {to_source(declared)}, {kind}; "
                        f"`{_written_form(family)}` takes real numbers",
                    )


def product_law(term) -> bool:
    """Whether the law `term` of a declaration on a collection is the product
    of one scalar law over the collection's index set: a call of `LogNormal`
    or of a family in `REAL_PARAMETER_FAMILIES` with no tuple argument. A
    scalar `N` on a collection is the joint normal law, no such product."""
    return (
        isinstance(term, T.Call)
        and term.fun in (LOGNORMAL, *REAL_PARAMETER_FAMILIES)
        and not any(isinstance(argument, T.Tuple) for argument in term.args)
    )


def parameter_condition(owner) -> str | None:
    """The conditions a declaration states that the fold records under
    `distribution-parameters-in-domain`, as one sentence, in the order the
    file writes the laws. Two kinds of condition enter it.

    The condition on the numbers of each uniform, truncated normal,
    truncated lognormal and type-I extreme-value law, of each `Normal(μ, σ)`
    and `PointMass(x)`, and of each `Truncated(D, l, u)`, `Scaled(D, c)` and
    `Standardized(D, m, s)` that a declaration writes, as the declaration or
    within it, whose numbers are not all written as numbers. The calibration
    decides the condition where its values make them numbers
    (`check_family_conditions`), and the condition stays to hold at each
    value of a state or a shock that an argument reads: the parameters of
    `Uniform(a_y, b_y)` lie in the family's domain where a < b, with
    a = a_y and b = b_y, both finite; the numbers of
    `Truncated(D, ψ_min, ψ_max)` satisfy l < u, with l = ψ_min and
    u = ψ_max.

    The condition defined by an integral of each truncation, standardization
    and scaling to mean one, whatever its arguments, which the package never
    decides: D(A) > 0 for `Truncated(D, l, u)`, with A the interval from l
    to u; a finite mean and a finite, positive variance of D for
    `Standardized(D, m, s)`; and a positive draw with probability one and a
    finite mean for `MeanOne(D)`. Each names the law it concerns. The
    condition on the numbers of an operation comes before the condition
    defined by its integral.

    None where the declaration states neither kind."""
    clauses = []
    for call in _family_calls(owner.term):
        condition = _DOMAIN_CONDITIONS.get(call.fun)
        letters = _PARAMETERS.get(call.fun, ())
        # the numbers of an operation follow the law it changes
        numbers = call.args[1:] if call.fun in OPERATIONS else call.args
        if (
            condition is not None
            and len(call.args) == len(letters)
            and any(numeric_value(argument, {}) is None for argument in numbers)
        ):
            named = _law_identity_text(owner, call)
            written = [
                f"{letter} = {to_source(argument)}"
                for argument, (letter, _) in zip(call.args, letters)
            ]
            lead = (
                f"the numbers of {named} satisfy: "
                if call.fun in OPERATIONS
                else f"the parameters of {named} lie in the family's domain: "
            )
            clauses.append(lead + condition.format(*written))
        if call.fun in _INTEGRAL_CONDITION_OPERATIONS and call.args:
            clauses.append(_integral_condition(owner, call))
    return "; ".join(clauses) or None


def _law_identity_text(owner, call):
    """The words naming the call `call` of the declaration `owner` in the
    sentence of an obligation: the declaration where the call is its right
    side, a component of the mixture the declaration writes, and otherwise
    the law as the file writes it within the declaration."""
    head = owner.term
    if call is head:
        return declaration_identity_text(owner)
    if (
        isinstance(head, T.Call)
        and head.fun == MIXTURE
        and any(
            isinstance(pair, T.Tuple) and len(pair.items) == 2 and pair.items[1] is call
            for pair in head.args
        )
    ):
        return _component_text(owner, call, declaration_identity_text)
    return f"the law {to_source(call)} within {declaration_identity_text(owner)}"


def _integral_condition(owner, call):
    """The condition defined by an integral of the operation `call` within the
    declaration `owner`, in words: the law it concerns, the condition, and the
    law D the operation changes, with the numbers the condition reads."""
    law = to_source(call.args[0])
    concerned = f"the law {to_source(call)} of {declaration_identity_text(owner)}"
    if call.fun == TRUNCATED:
        lower, upper = (to_source(argument) for argument in call.args[1:3])
        return (
            f"{concerned} satisfies D(A) > 0, with D = {law} and A = {{x ∈ Z : l ≤ x ≤ u}}, "
            f"Z the set of D, l = {lower} and u = {upper}"
        )
    if call.fun == STANDARDIZED:
        return (
            f"{concerned} satisfies: D has a finite mean and a finite, positive variance, "
            f"with D = {law}"
        )
    return (
        f"{concerned} satisfies: X > 0 with probability one and D has a finite mean, with "
        f"D = {law} and X a draw of D"
    )


class MeanAndCovariance(NamedTuple):
    """The mean vector and the covariance matrix of a normal distribution:
    `means` holds n entries and `covariance` n rows of n entries, each entry
    a retained term or a number."""

    means: tuple
    covariance: tuple


class NamedMeanAndCovariance(MeanAndCovariance):
    """The law of an indexed subject whose mean and covariance are two named
    parameters, `N(μ_ε, Σ_ε)`: `means` holds the one mean term and
    `covariance` the one covariance term, their entries being the values the
    calibration binds. It unpacks as a `MeanAndCovariance`."""


def normal_mean_and_covariance(owner, indexed=False) -> MeanAndCovariance | None:
    """The mean and covariance of a normal declaration as retained terms:
    `N(μ, v)` of one shock gives ((μ,), ((v,),)); `N((μ₁, …), ((Σ₁₁, …), …))`
    of a tuple subject gives its items. For one subject that is a collection
    on an index set (`indexed`), a law written as tuples of any one size gives
    its items, and a law naming two parameters gives the named record. None
    for another family or another shape."""
    term = owner.term
    if not (isinstance(term, T.Call) and term.fun == NORMAL and len(term.args) == 2):
        return None
    mean, covariance = term.args
    n = len(owner.subjects)
    if n == 1 and indexed:
        if isinstance(mean, T.Tuple) and isinstance(covariance, T.Tuple):
            size = len(mean.items)
            if len(covariance.items) == size and all(
                isinstance(row, T.Tuple) and len(row.items) == size for row in covariance.items
            ):
                return MeanAndCovariance(
                    means=tuple(mean.items),
                    covariance=tuple(tuple(row.items) for row in covariance.items),
                )
            return None
        if isinstance(mean, T.Tuple) or isinstance(covariance, T.Tuple):
            return None
        named = all(
            isinstance(part, T.Sym) and isinstance(part.symbol, T.Constant)
            for part in (mean, covariance)
        )
        record = NamedMeanAndCovariance if named else MeanAndCovariance
        return record(means=(mean,), covariance=((covariance,),))
    if n == 1:
        if isinstance(mean, T.Tuple) or isinstance(covariance, T.Tuple):
            return None
        return MeanAndCovariance(means=(mean,), covariance=((covariance,),))
    if not (
        isinstance(mean, T.Tuple)
        and len(mean.items) == n
        and isinstance(covariance, T.Tuple)
        and len(covariance.items) == n
        and all(isinstance(row, T.Tuple) and len(row.items) == n for row in covariance.items)
    ):
        return None
    return MeanAndCovariance(
        means=tuple(mean.items), covariance=tuple(tuple(row.items) for row in covariance.items)
    )


# --- the numbers a term takes, and a term's printed form ---


def number_matrix(rows, values) -> list | None:
    """The numbers the entries of a matrix of retained terms take at `values`,
    as a list of rows, or None where some entry is not a number."""
    matrix = [[numeric_value(entry, values) for entry in row] for row in rows]
    return None if any(entry is None for row in matrix for entry in row) else matrix


def numeric_value(term, values):
    """The number a retained arithmetic term denotes when every name it reads
    is bound by `values` (parameter name → number); None otherwise. The names
    `inf` and `∞` denote infinity. A division by zero, a power that overflows
    or is not a real number, and a name bound to a boolean give None."""
    values = values or {}
    if isinstance(term, T.Number):
        return float(term.value)
    if isinstance(term, T.Sym) and isinstance(term.symbol, T.Constant):
        if term.symbol.name in ("inf", "∞"):
            return math.inf
        value = values.get(term.symbol.name)
        return (
            float(value)
            if isinstance(value, (int, float)) and not isinstance(value, bool)
            else None
        )
    if isinstance(term, T.Neg):
        inner = numeric_value(term.operand, values)
        return None if inner is None else -inner
    if isinstance(term, (T.Add, T.Sub, T.Mul, T.Div)):
        left, right = numeric_value(term.left, values), numeric_value(term.right, values)
        if left is None or right is None:
            return None
        if isinstance(term, T.Add):
            return left + right
        if isinstance(term, T.Sub):
            return left - right
        if isinstance(term, T.Mul):
            return left * right
        return None if right == 0 else left / right
    if isinstance(term, T.Pow):
        base, exponent = numeric_value(term.base, values), numeric_value(term.exponent, values)
        if base is None or exponent is None:
            return None
        try:
            result = base**exponent
        except (OverflowError, ZeroDivisionError):
            return None
        return result if isinstance(result, float) else None
    return None


_UNBOUND = object()


def specialize_distribution(
    owner, values, *, indexed=False, dimension=None, domains=None, set_terms=None, functions=None
):
    """A declaration at additional values, with its concrete family checks.

    A detached declaration supplies its own residual bindings. The optional
    definition tables are used when first constructing a numerical law.
    """
    domains = {} if domains is None else domains
    set_terms = {} if set_terms is None else set_terms
    functions = {} if functions is None else functions
    bindings = {name: value for name, value, _ in owner.bindings}
    declared = {name: domain for name, _, domain in owner.bindings}
    values = {**values, **bindings}
    domains = {**domains, **declared}

    def refuse(rule, address, message, write=None):
        raise ConstructionError(
            message, stage=owner.identity.stage, address=address, rule=rule, write=write
        )

    def invalid(message):
        refuse("distribution-domain", owner.address, message)

    term, remaining = _specialize_family(
        owner.term, values, domains, set_terms, functions, owner.formals, invalid
    )
    resolved = replace(owner, term=term, bindings=remaining)
    check_family_conditions(resolved, {}, refuse, indexed=indexed, dimension=dimension)
    return resolved


def _specialize_family(term, values, domains, set_terms, functions, formals, refuse):
    """Substitute concrete arguments and keep bindings still read by the law."""
    from bellman.fold.derived_parameters import derived_value
    from bellman.typing.declarations import DERIVED_PARAMETER_CALLS, DERIVED_PARAMETER_EXTREMA

    def native(value):
        if isinstance(value, numpy.ndarray):
            return value.tolist()
        if isinstance(value, numpy.generic):
            return value.item()
        return value

    def snapshot(value):
        value = native(value)
        if callable(value):
            return value
        if isinstance(value, Mapping):
            return MappingProxyType({native(key): snapshot(item) for key, item in value.items()})
        if isinstance(value, (tuple, list)):
            return tuple(snapshot(item) for item in value)
        return freeze(value)

    def literal(value, original):
        value = native(value)
        if isinstance(value, bool):
            return T.Sym(T.Constant("true" if value else "false"))
        if isinstance(value, Real):
            if math.isnan(value):
                refuse("A supplied family argument is not a number.")
            if math.isinf(value):
                number = T.Sym(T.Constant("inf"))
            else:
                number = T.Number(abs(value) if isinstance(value, int) else float(abs(value)))
            return T.Neg(number) if value < 0 else number
        if isinstance(value, str):
            return T.Sym(T.Constant(value))
        if isinstance(value, (list, tuple)):
            return T.Tuple(tuple(literal(item, original) for item in value))
        return original

    def resolved_value(value, original):
        # Retain a table or function's name until the use that reads it has
        # concrete arguments. Its declaration determines how it is applied.
        if isinstance(value, Real) and not isinstance(value, bool):
            return literal(value, original), value
        return original, value

    def value_set(node, declared):
        if isinstance(node, T.Sym) and isinstance(node.symbol, T.Constant):
            return declared.get(node.symbol.name)
        if isinstance(node, T.Select):
            family = value_set(node.family, declared)
            if isinstance(node.sel, T.Pos):
                product = sets.defined(family, set_terms)
                if isinstance(product, T.Product) and 1 <= node.sel.at <= len(product.factors):
                    return product.factors[node.sel.at - 1]
            else:
                indexed = sets.index_sets(family, set_terms)
                if indexed is not None:
                    return indexed[1]
        return None

    def select(node, scope, declared, active):
        family, data = visit(node.family, scope, declared, active)
        if isinstance(node.sel, T.Pos):
            selected = T.Select(family, node.sel)
            if isinstance(data, (tuple, list)):
                position = node.sel.at - 1
                if not 0 <= position < len(data):
                    refuse(f"{to_source(node)} selects a coordinate outside its value.")
                return resolved_value(native(data[position]), selected)
            return selected, _UNBOUND
        key = node.sel.at if isinstance(node.sel, T.Term) else T.Sym(T.Constant(node.sel.at))
        key_term, key_value = visit(key, scope, declared, active)
        selector = node.sel if key_term == key else T.Term(key_term)
        selected = T.Select(family, selector)
        domain = value_set(node.family, declared)
        indexed = sets.index_sets(domain, set_terms)
        if data is not _UNBOUND and key_value is not _UNBOUND and indexed is not None:
            members = sets.finite_members(indexed[0], values, set_terms)
            if members is not None:
                position = sets.key_position(members, key_value)
                if position is None:
                    refuse(f"{to_source(node)} selects {key_value!r}, outside its index set.")
                try:
                    value = data[members[position]] if isinstance(data, Mapping) else data[position]
                except (IndexError, KeyError, TypeError):
                    refuse(f"{to_source(node)} has no supplied entry at {key_value!r}.")
                return resolved_value(native(value), selected)
        return selected, _UNBOUND

    def real_arguments(value, *, finite):
        if value is _UNBOUND:
            return True
        if isinstance(value, (list, tuple)):
            return all(real_arguments(entry, finite=finite) for entry in value)
        if not isinstance(value, Real) or isinstance(value, (bool, numpy.bool_)):
            return False
        return math.isfinite(value) if finite else not math.isnan(value)

    def call(node, scope, declared, active):
        parts = tuple(visit(argument, scope, declared, active) for argument in node.args)
        terms = tuple(term for term, _ in parts)
        arguments = tuple(value for _, value in parts)
        if node.fun in FAMILY_ARGUMENTS:
            terms = tuple(
                literal(value, term) if value is not _UNBOUND else term
                for term, value in parts
            )
            substituted = T.Call(node.fun, terms)
            if node.fun in SCALAR_FAMILIES and any(
                not real_arguments(
                    value, finite=node.fun in (NORMAL, LOGNORMAL, NORMAL_BY_DEVIATION)
                )
                for value in arguments
            ):
                refuse(
                    f"{to_source(substituted)} has an argument outside the family's real domain."
                )
            return substituted, _UNBOUND
        name, called = node.fun, set(active)
        if name not in scope:
            while name in functions and name not in called:
                function = functions[name]
                body = function.equations[0]
                called.add(name)
                if isinstance(body, T.FuncDef):
                    local = dict(zip((name for name, _ in function.coordinates), parts))
                    return visit(
                        body.body,
                        {**global_scope, **local},
                        {**domains, **dict(function.coordinates)},
                        frozenset(called),
                    )
                if not (isinstance(body, T.Sym) and isinstance(body.symbol, T.Constant)):
                    break
                name = body.symbol.name
        callee, supplied = scope.get(node.fun, (None, _UNBOUND))
        if all(value is not _UNBOUND for value in arguments):
            if callable(supplied):
                try:
                    value = native(supplied(*arguments))
                except Exception as error:
                    refuse(
                        f"{to_source(node)} has no value at the supplied arguments: {error}."
                    )
            elif (
                node.fun in DERIVED_PARAMETER_CALLS
                and node.fun not in functions
                and node.fun not in scope
            ):
                operands = arguments
                if (
                    node.fun in DERIVED_PARAMETER_EXTREMA
                    and len(operands) == 1
                    and isinstance(operands[0], (tuple, list))
                ):
                    operands = operands[0]
                concrete = T.Call(node.fun, tuple(literal(value, node) for value in operands))
                try:
                    value = derived_value(concrete, {})
                except (ArithmeticError, ValueError) as error:
                    refuse(f"{to_source(node)} has no value at the supplied arguments: {error}.")
            else:
                refuse(f"{to_source(node)} has no numerical definition for its supplied arguments.")
            result = literal(value, node)
            if result == node:
                refuse(f"{to_source(node)} gives no value of a supported family argument.")
            return result, value
        if isinstance(callee, T.Sym) and isinstance(callee.symbol, T.Constant):
            return T.Call(callee.symbol.name, terms), _UNBOUND
        return T.Call(node.fun, terms), _UNBOUND

    def visit(node, scope, declared, active):
        if isinstance(node, T.Sym) and isinstance(node.symbol, T.Constant):
            if node.symbol.name in ("inf", "∞"):
                return node, math.inf
            return scope.get(node.symbol.name, (node, _UNBOUND))
        if isinstance(node, T.Number):
            return node, node.value
        if isinstance(node, T.Tuple):
            children = tuple(visit(item, scope, declared, active) for item in node.items)
            value = tuple(value for _, value in children)
            terms = T.Tuple(tuple(term for term, _ in children))
            return terms, value if all(item is not _UNBOUND for item in value) else _UNBOUND
        if isinstance(node, T.Select):
            return select(node, scope, declared, active)
        if isinstance(node, T.Call):
            return call(node, scope, declared, active)
        if isinstance(node, (T.Neg, T.Add, T.Sub, T.Mul, T.Div, T.Pow)):
            children = tuple(
                visit(getattr(node, field.name), scope, declared, active)
                for field in fields(node)
            )
            substituted = type(node)(*(term for term, _ in children))
            if all(value is not _UNBOUND for _, value in children):
                value = numeric_value(substituted, {})
                if value is None or math.isnan(value):
                    refuse(f"{to_source(node)} has no value at the supplied arguments.")
                return resolved_value(value, substituted)
            return substituted, _UNBOUND
        return node, _UNBOUND

    scope = {
        name: resolved_value(native(value), T.Sym(T.Constant(name)))
        for name, value in values.items()
    }
    global_scope = {name: value for name, value in scope.items() if name not in formals}
    term = visit(term, scope, domains, frozenset())[0]
    referenced = set()
    for node in nodes(term):
        if isinstance(node, T.Sym) and isinstance(node.symbol, T.Constant):
            referenced.add(node.symbol.name)
        elif isinstance(node, T.Key):
            referenced.add(node.at)
        elif isinstance(node, T.Call) and node.fun not in FAMILY_ARGUMENTS:
            referenced.add(node.fun)
    replacements = {
        T.Sym(T.Constant(name)): bound
        for name, (bound, value) in scope.items()
        if isinstance(value, (Real, str, bool))
    }
    remaining = tuple(
        (
            name, snapshot(scope[name][1]),
            substituted(sets.resolved(domains.get(name), set_terms), replacements),
        )
        for name in scope
        if name in referenced
    )
    return term, remaining


def _names_read(term):
    """The names an arithmetic term of numbers and named constants reads, the
    terms `numeric_value` evaluates; None where it holds any other node."""
    if isinstance(term, T.Number):
        return frozenset()
    if isinstance(term, T.Sym) and isinstance(term.symbol, T.Constant):
        if term.symbol.name in ("inf", "∞"):
            return frozenset()  # infinity, a number to `numeric_value`, is no name read
        return frozenset((term.symbol.name,)) if isinstance(term.symbol.name, str) else None
    if isinstance(term, T.Neg):
        return _names_read(term.operand)
    if isinstance(term, (T.Add, T.Sub, T.Mul, T.Div, T.Pow)):
        parts = (term.base, term.exponent) if isinstance(term, T.Pow) else (term.left, term.right)
        left, right = (_names_read(part) for part in parts)
        return None if left is None or right is None else left | right
    return None


# the tolerance of the conditions decided from numbers, relative to the largest
# magnitude a comparison reads
RELATIVE_TOLERANCE = 1e-12


def tolerance(numbers) -> float:
    """The absolute tolerance of a comparison among `numbers`: the relative
    tolerance times the largest magnitude among them, or times one where no
    magnitude exceeds one."""
    return RELATIVE_TOLERANCE * max([1.0] + [abs(number) for number in numbers])


def smallest_eigenvalue(matrix) -> float:
    """The smallest eigenvalue of a symmetric matrix of numbers."""
    return float(numpy.linalg.eigvalsh(numpy.array(matrix, dtype=float)).min())


def drop_zeros_and_ones(term):
    """A term with each addition of zero, subtraction of zero, multiplication
    by one and division by one replaced by the other operand: `0 + x`, `x + 0`,
    `x - 0`, `1*x`, `x*1` and `x/1` are written `x`. Used for printed formulas
    only."""

    def number(node):
        return node.value if isinstance(node, T.Number) else None

    if isinstance(term, (T.Add, T.Sub, T.Mul, T.Div)):
        left, right = drop_zeros_and_ones(term.left), drop_zeros_and_ones(term.right)
        a, b = number(left), number(right)
        if isinstance(term, T.Add):
            if a == 0:
                return right
            if b == 0:
                return left
        elif isinstance(term, T.Sub):
            if b == 0:
                return left
        elif isinstance(term, T.Mul):
            if a == 1:
                return right
            if b == 1:
                return left
        elif b == 1:
            return left
        return type(term)(left, right)
    return term


# --- the weights of a label shock ---


def weighted_case(law, entries):
    """The weighted case operation Σ_j p_j · Q_j as a term, for the tuple of
    branch values `entries` read under the expectation over a label shock
    whose declared family term is `law` (the weighted case operation of
    `docs/bellman-calculus/09-branching.md` §4). None where the term gives the
    labels no weights, or a number of weights other than the number of
    entries."""
    weights = label_weights(law)
    if weights is None or len(weights) != len(entries):
        return None
    total = None
    for weight, entry in zip(weights, entries):
        summand = T.Mul(weight, entry)
        total = summand if total is None else T.Add(total, summand)
    return total


def label_weights(law):
    """The probabilities the distribution of a label shock gives the labels
    of its declared finite set, in the set's order, as written: the entries of
    `Categorical((p₁, …, pₙ))`, and `(1 − p, p)` for `Bernoulli(p)`, which
    draws the second point with probability p. None for any other family or
    form, a `Categorical` selecting a row of a matrix among them. `law` is the
    family term of a declaration."""
    if not isinstance(law, T.Call) or len(law.args) != 1:
        return None
    if law.fun == BERNOULLI:
        return (T.Sub(T.Number(1), law.args[0]), law.args[0])
    written = law.args[0]
    if (
        law.fun == CATEGORICAL
        and isinstance(written, T.Tuple)
        and not any(isinstance(item, T.Tuple) for item in written.items)
    ):
        return tuple(written.items)
    return None


# --- the words of the messages ---


def names_text(names):
    """Names as text: one name bare, several in brackets, none empty."""
    names = tuple(names)
    return names[0] if len(names) == 1 else "(" + ", ".join(names) + ")" if names else ""


def family_name(owner):
    """The family a declaration calls, or the word "declared" where its term
    is no call."""
    return owner.term.fun if isinstance(owner.term, T.Call) else "declared"


def declaration_text(owner):
    """The words naming a declaration in a refusal: its family, the normal
    family by the word `normal`, and the declaration as the file writes it,
    `the normal declaration `y ~ N(0, 1)``."""
    family = family_name(owner)
    return (
        f"the {'normal' if family == NORMAL else family} declaration "
        f"`{names_text(owner.subjects)} ~ {to_source(owner.term)}`"
    )


def declaration_identity_text(owner):
    """The words naming a declaration in the sentence of an obligation: its
    family, its identity and its subjects, `the N declaration t:distribution:y
    of y`, the form the recordings of the corpus hold."""
    return f"the {family_name(owner)} declaration {owner.identity} of {names_text(owner.subjects)}"


def _component_text(owner, component, text=declaration_text):
    """The words naming a component of a mixture declaration in a message:
    the component's family and the declaration's words, by `text`."""
    return f"the {component.fun} component of {text(owner)}"


def _counted(number):
    """A number of arguments in words."""
    return f"{number} argument" if number == 1 else f"{number} arguments"
