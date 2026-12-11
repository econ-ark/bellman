"""A Rosetta stone to HARK for the perfect foresight trellis,
`declaration/trellis.yml`: HARK's `PerfForesightConsumerType` solves and
simulates the model that the stage file states, and this module gives HARK's
functions, derivatives and simulated paths in the mapping that
`bellman.trellis.supply_trellis` takes, each keyed by
`(period, stage key, reading)`, the reading of the stage of the trellis that
the object fills. HARK is not part of the toolkit, and no module of the
toolkit imports it.

HARK's parameters are the stage's at its calibration: `CRRA` is ρ, `DiscFac`
β, `Rfree` R and `PermGroFac` Γ. `LivPrb` is 1, since the stage has no death,
and the horizon is infinite (`cycles=0`): the trellis is one period, which
this module takes as joined to itself (`{a: k}`), the stationary model whose
solution the closed form of `methods.bl` states. HARK's normalized variables
are the stage's: `kNrm` is the capital `k` at the arrival perch, `mNrm` the
market resources `m` and `cNrm` the consumption `c` at the decision perch,
and `aNrm` the savings `a` at the continuation perch.

Values (functions), by local key:

- `c`: HARK's `cFunc`, a function of `m`.
- `V`: HARK's `vFunc`, a function of `m`.
- `V[<]`: HARK's `vFunc` at the resources that the arrival block computes
  from `k`, normalized as that block writes. Both steps are the compiled
  kernels of the stage file's own block (`value_kernels` of
  `closed_form_check.py`).
- `V[>]`: the arrival value of the same period at `k = a`, by the join
  `{a: k}`.

Derivatives, by `(field, coordinate)`:

- `(V, m)`: HARK's `vPfunc`.
- `(V[<], k)`: HARK's `vPfunc` at the resources of `k`, through the chain
  rule of the stage's two lines `m = R*k/Γ + 1` and `V[<] = Γ^(1-ρ)*V`.

Samples: HARK's histories of `kNrm`, `mNrm`, `cNrm` and `aNrm`, and `vFunc`
at each simulated `m` for `V`; one row per simulated agent, one column per
date, every agent with the same weight.

The utility function, the policy's maximization and the closed form are
authored in `stage.definitions` and in the methods file; this module
supplies none of them.

The module is imported with its folder on the path, as the application's
tests import it.
"""

from __future__ import annotations

import warnings

import numpy as np
from closed_form_check import value_kernels

# the key of the stage in the trellis file
STAGE_KEY = "perfect_foresight"
# HARK's name of each simulated field
HISTORIES = {"k": "kNrm", "m": "mNrm", "c": "cNrm", "a": "aNrm"}
# the perch of each variable whose paths are supplied
PERCHES = {"k": "arvl", "m": "dcsn", "c": "dcsn", "a": "cntn", "V": "dcsn"}


def _stage(model):
    """The one stage of the stationary trellis `model`."""
    periods = model["periods"]
    if len(periods) != 1:
        raise ValueError(
            "this Rosetta stone solves the stationary trellis of one period; "
            f"the trellis holds {len(periods)}"
        )
    return periods[0]["stages"][STAGE_KEY]


def agent(
    model, *, agents=1000, dates=40, k_log_mean=0.0, k_log_std=0.5, tolerance=1e-12
):
    """HARK's perfect foresight consumer for the stage of `model`, with the
    stage's parameters at its calibration, an infinite horizon, `agents`
    simulated agents over `dates` dates, and initial capital drawn from the
    log normal distribution of mean `k_log_mean` and standard deviation
    `k_log_std` of its log; solved to the tolerance `tolerance`."""
    from HARK.ConsumptionSaving.ConsIndShockModel import PerfForesightConsumerType

    stage = _stage(model)
    β, ρ, R, Γ = (stage.par[name].value for name in ("β", "ρ", "R", "Γ"))
    with warnings.catch_warnings():
        # HARK warns that a model without death may have no solution; the
        # stage's declared sets hold the two conditions under which it has one
        warnings.simplefilter("ignore")
        consumer = PerfForesightConsumerType(
            cycles=0,
            T_cycle=1,
            CRRA=ρ,
            DiscFac=β,
            Rfree=[R],
            PermGroFac=[Γ],
            LivPrb=[1.0],
            BoroCnstArt=None,
            AgentCount=agents,
            T_sim=dates,
            kLogInitMean=k_log_mean,
            kLogInitStd=k_log_std,
            track_vars=list(HISTORIES.values()),
            tolerance=tolerance,
            verbose=0,
        )
        consumer.solve()
    return consumer


def supplier():
    """The description of the solver and simulator that a record carries."""
    import HARK

    return f"HARK {HARK.__version__}, PerfForesightConsumerType"


def record(consumer):
    """The run record of one solved and simulated `consumer`."""
    return {
        "supplier": supplier(),
        "run": f"agents={consumer.AgentCount}, dates={consumer.T_sim}",
    }


def functions(model, consumer):
    """HARK's functions by `(period, stage key, reading)`."""
    stage = _stage(model)
    solution = consumer.solution[0]
    kernels = value_kernels(stage)

    def arrival(k):
        return kernels.arrival_value(solution.vFunc(kernels.resources(k)), k)

    def continuation(a):
        return arrival(a)

    return {
        (0, STAGE_KEY, stage.dcsn["c"].func): solution.cFunc,
        (0, STAGE_KEY, stage.dcsn["V"].func): solution.vFunc,
        (0, STAGE_KEY, stage.arvl["V"].func): arrival,
        (0, STAGE_KEY, stage.cntn["V"].func): continuation,
    }


def derivatives(model, consumer):
    """HARK's derivatives by `(period, stage key, reading)`. The
    arrival marginal applies the normalization of the arrival block, linear
    in the value, to HARK's marginal value at the resources of `k`, times
    the slope R/Γ of the law of motion of `m` in `k`."""
    stage = _stage(model)
    solution = consumer.solution[0]
    kernels = value_kernels(stage)
    slope = stage.par["R"].value / stage.par["Γ"].value

    def arrival_marginal(k):
        return slope * kernels.arrival_value(solution.vPfunc(kernels.resources(k)), k)

    return {
        (0, STAGE_KEY, stage.dcsn["V"].d["m"].func): solution.vPfunc,
        (0, STAGE_KEY, stage.arvl["V"].d["k"].func): arrival_marginal,
    }


def histories(model, consumer):
    """HARK's simulated paths by field, each of shape (dates, agents)."""
    _stage(model)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        consumer.initialize_sim()
        consumer.simulate()
    held = {
        name: np.asarray(consumer.history[hark]) for name, hark in HISTORIES.items()
    }
    held["V"] = np.asarray(consumer.solution[0].vFunc(held["m"]))
    return held


def samples(model, paths):
    """The paths `histories` gives as population samples by
    `(period, stage key, reading)`: one row per agent, one column per date."""
    from bellman.stage import PopulationSample

    stage = _stage(model)
    dates, agents = paths["m"].shape
    weights = np.full(agents, 1.0 / agents)
    return {
        (0, STAGE_KEY, getattr(stage, PERCHES[name])[name].var): PopulationSample(
            rows.T, tuple(range(agents)), tuple(range(dates)), weights
        )
        for name, rows in paths.items()
    }


def supply(model, consumer):
    """`model` with HARK's functions, derivatives and simulated paths
    supplied at their addresses, and the paths by field."""
    from bellman.trellis import supply_trellis

    paths = histories(model, consumer)
    objects = {
        **functions(model, consumer),
        **derivatives(model, consumer),
        **samples(model, paths),
    }
    supplied = supply_trellis(model, objects, record=record(consumer))
    return supplied, paths
