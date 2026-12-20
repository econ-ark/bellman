"""A Rosetta stone to HARK for the Tractable model of buffer-stock saving,
the stage `tractable` of this folder: HARK's `TractableConsumerType` solves
the problem of the consumer who is employed, which the stage file states.
The module gives HARK's consumption function and the marginal values that
follow from it in the mapping that `bellman.trellis.supply_trellis` takes,
each keyed by `(period, stage key, reading)`, where the reading is that of
the stage's variable at which the object stands, such as
`stage["V[>]"].d["a"].func`. HARK is not part of the toolkit, and no module
of the toolkit imports it.

Parameters. HARK's are the stage's at its calibration: `UnempPrb` is p_unemp,
the probability of becoming unemployed for good, `DiscFac` β, `Rfree` R,
`PermGroFac` G and `CRRA` ρ. The horizon is infinite: the trellis is one
period, which this module takes as joined to itself by `{a: k}`.

Method. HARK's class carries out the endogenous grid method, the method of
the trellis's methods file `methods.egm.bl`. Each step of its backward
shooting takes the savings that lead to the last point it found, inverts the
Euler equation at those savings, and adds the consumption so found to them.
These are the two lines `c[>] = 𝑑𝑢𝑖𝑛𝑣(β*D_{a}V[>])` and `m[>] = a + c[>]` of
that file, read with its line for the marginal value at arrival. The model's
files name no numerical technique and declare no setting, and this module
reads none from the stage. HARK's techniques are its own. It finds the
savings by shooting backward from the target along the stable arm of the
model's phase diagram, and so solves for the stationary consumption function
directly. It obtains the marginal propensity to consume at each point by
differentiating the inverted Euler equation. It puts a cubic through the
points, with those propensities as its slopes, within its own bounds. It
solves only where a target exists and raises an error otherwise.

Functions. HARK's `cFunc` is the consumption function of the employed, the
stage's policy. HARK's class gives no value function. The marginal value at
the decision is marginal utility at that consumption, the line
`D_{m}V = 𝑑𝑢(c)` of the methods files. The marginal value at arrival follows
from their line for it: with probability 1 − p_unemp the consumer stays employed, and
otherwise consumes the share κ of its resources for good. The stationary
join gives the marginal continuation value at savings equal to arrival
capital. The module also supplies the candidate consumption and the
resources of the endogenous grid method's lines.

Numbers. `stable_points` gives the target of market resources, consumption
and the marginal propensity to consume there, and the limit of that
propensity as resources fall to zero, as HARK's class computes them in
closed form.

Samples. This module supplies none: the stage states the problem of one
consumer who is employed, and no population.

The module is imported with its folder on the path, as its tests import it.
"""

from __future__ import annotations

from types import SimpleNamespace

# the key of the stage in the trellis file
STAGE_KEY = "tractable"
# HARK's name of each of the stage's free parameters
PARAMETERS = {
    "p_unemp": "UnempPrb",
    "β": "DiscFac",
    "R": "Rfree",
    "G": "PermGroFac",
    "ρ": "CRRA",
}


def _stage(model):
    """The one stage of the stationary trellis `model`."""
    periods = model["periods"]
    if len(periods) != 1:
        raise ValueError(
            "this Rosetta stone solves the stationary trellis of one period; "
            f"the trellis holds {len(periods)}"
        )
    return periods[0]["stages"][STAGE_KEY]


def parameters(model, **hark):
    """HARK's parameters of the stage of `model` at its calibration, followed
    by the keywords `hark` of HARK's class that the caller gives."""
    stage = _stage(model)
    return {
        **{name: stage.par[written].value for written, name in PARAMETERS.items()},
        **hark,
    }


def agent(model, **hark):
    """HARK's consumer of the Tractable model for the stage of `model`, with
    the stage's parameters at its calibration; solved. `hark` holds any
    further keyword of HARK's class."""
    from HARK.ConsumptionSaving.TractableBufferStockModel import TractableConsumerType

    consumer = TractableConsumerType(**parameters(model, **hark))
    consumer.solve()
    return consumer


def supplier():
    """The description of the solver that a record carries."""
    from hark_rosetta_buffer_stock_theory import hark_identity

    return f"{hark_identity()}, TractableConsumerType"


def record(consumer):
    """The run record of one solved `consumer`."""
    return {
        "supplier": supplier(),
        "run": "backward shooting from the target, HARK's own settings",
    }


def stable_points(consumer):
    """The target of market resources of the employed, consumption and the
    marginal propensity to consume there, and the limit of that propensity
    as resources fall to zero, as HARK's class computes them."""
    return SimpleNamespace(
        m=float(consumer.mTarg),
        c=float(consumer.cTarg),
        mpc=float(consumer.MPCtarg),
        mpc_at_zero=float(consumer.MPCmax),
    )


def derivatives(model, consumer):
    """The marginal values that follow from HARK's consumption function, by
    `(period, stage key, reading)`."""
    stage = _stage(model)
    ρ, R, p_unemp = (stage.par[name].value for name in ("ρ", "R", "p_unemp"))
    growth, share = stage.par["G_hfix"].value, stage.par["κ"].value
    policy = consumer.solution[0].cFunc

    def marginal(m):
        return policy(m) ** (-ρ)

    def arrival_marginal(k):
        # the line for D_{k}V[<] of methods.egm.bl and methods.euler_root.bl
        employed = (
            (1 - p_unemp)
            * (R / growth)
            * growth ** (1 - ρ)
            * marginal(R * k / growth + 1)
        )
        return employed + p_unemp * share ** (-ρ) * R * (R * k) ** (-ρ)

    return {
        (0, STAGE_KEY, stage["V[~]"].d["m"].func): marginal,
        (0, STAGE_KEY, stage["V[<]"].d["k"].func): arrival_marginal,
        # the stationary join: the marginal continuation value at savings is
        # the marginal arrival value at the same capital
        (0, STAGE_KEY, stage["V[>]"].d["a"].func): arrival_marginal,
    }


def functions(model, consumer):
    """HARK's consumption function, and the candidate consumption and the
    resources of the endogenous grid method's lines, by
    `(period, stage key, reading)`."""
    stage = _stage(model)
    β, ρ = stage.par["β"].value, stage.par["ρ"].value
    marginal = derivatives(model, consumer)[0, STAGE_KEY, stage["V[>]"].d["a"].func]

    def candidate(a):
        return (β * marginal(a)) ** (-1 / ρ)

    def endogenous_resources(a):
        return a + candidate(a)

    return {
        (0, STAGE_KEY, stage["c[~]"].func): consumer.solution[0].cFunc,
        (0, STAGE_KEY, stage["c[>]"].func): candidate,
        (0, STAGE_KEY, stage["m[>]"].func): endogenous_resources,
    }


def supply(model, consumer):
    """`model` with HARK's consumption function and the marginal values that
    follow from it supplied at their addresses."""
    from bellman.trellis import supply_trellis

    objects = {**functions(model, consumer), **derivatives(model, consumer)}
    return supply_trellis(model, objects, record=record(consumer))
