"""A Rosetta stone to HARK for the buffer-stock trellis,
`declaration/trellis.yml`: HARK's `IndShockConsumerType` solves and simulates
the model that the stage file states, and this module gives HARK's
functions, derivative and simulated paths in the mapping that
`bellman.trellis.supply_trellis` takes, each keyed by
`(period, stage key, reading)`, the reading of the stage of the trellis that
the object fills. HARK is not part of the toolkit, and no module of the
toolkit imports it.

HARK's parameters are the stage's at its calibration: `CRRA` is ρ, `DiscFac`
β, `Rfree` R, `PermGroFac` Γ, `PermShkStd` σ_ψ, `TranShkStd` σ_ξ and
`UnempPrb` p_zero. Income in HARK's zero state, `IncUnemp`, is zero, the
stage's zero transitory draw; `LivPrb` is 1, since the stage has no death;
HARK imposes no borrowing constraint of its own (`BoroCnstArt=None`); and the
horizon is infinite (`cycles=0`): the trellis is one period, which this
module takes as joined to itself (`{a: k}`). HARK computes the value
function only when asked to (`vFuncBool=True`).

HARK takes the expectation over the two income shocks on seven equiprobable
values of each, and the stage's method by Gauss-Hermite quadrature, so the
two solutions agree only to the accuracy of the two discretizations; this
module compares neither with the other.

HARK's `cFunc`, `vFunc` and `vPfunc` give the decision policy, value and
marginal value. HARK's income expectation gives arrival value and its
capital derivative. The stationary join gives the continuation value at
savings equal to arrival capital.

Samples: HARK's histories of `kNrm`, `mNrm`, `cNrm`, `aNrm` and, for `ξ`,
`TranShk`; for `ψ`, `PermShk` divided by Γ, since HARK's permanent shock
includes the growth factor; for `V`, `vFunc` at each simulated `m`. One row
per agent, one column per date, every agent with the same weight. The
sample of a variable is supplied under its population variable at its
perch, `stage.dcsn["m"].var`. A shock stands at an edge and is read at the
forward builder that draws it, so the samples of ψ and ξ are supplied under
`stage.builder["arvl_to_dcsn"].shocks["ψ"].var` and
`stage.builder["arvl_to_dcsn"].shocks["ξ"].var`.

The utility function and its marginal and inverse are authored in
`stage.definitions`; this module supplies none of them.

`transition_path` gives HARK's simulation by transition matrix: its
`NewKeynesianConsumerType`, which solves the same problem, builds one
matrix on a grid of normalized market resources under Harmenberg's
permanent-income-neutral measure, with its ergodic distribution. That matrix
composes two forward builders and the join from savings to capital.
HARK 0.17.2's default matrix moves resources by R*a/ψ + ξ. The adapter also
asks HARK to build a matrix with permanent growth included in each shock
atom, so the adjusted matrix moves resources by R*a/(Γ*ψ) + ξ as the stage
declares. Both matrices use the same solved policy and neutral weights.

HARK's main branch since its pull request 1822, later than the release
0.17.2, divides bank balances by Γ in its default matrix. There the adapter
scales no atom, and the two matrices are one. That HARK also weights each survivor by
its growth relative to `PermGroFacAgg`, the trend at which newborns enter,
and refuses a weight above one. The stage has no death and its permanent
income grows at Γ, so the adapter sets that trend to Γ and the weight is
one; the consumer's problem does not read the trend. Both HARKs report the
version 0.17.2, so `matrix_divides_by_growth` tells them apart by the
arguments of the function that builds the matrix.

The module is imported with its folder on the path, as the application's
tests import it.
"""

from __future__ import annotations

import warnings
from types import SimpleNamespace

import numpy as np

# the key of the stage in the trellis file
STAGE_KEY = "buffer_stock"
# HARK's name of each simulated field other than the permanent shock
HISTORIES = {"k": "kNrm", "m": "mNrm", "c": "cNrm", "a": "aNrm", "ξ": "TranShk"}
# the perch of each variable whose paths are supplied
PERCHES = {"k": "arvl", "m": "dcsn", "c": "dcsn", "a": "cntn", "V": "dcsn"}
# the forward builder that draws the two income shocks, ψ and ξ
SHOCK_BUILDER = "arvl_to_dcsn"


def _stage(model):
    """The one stage of the stationary trellis `model`."""
    periods = model["periods"]
    if len(periods) != 1:
        raise ValueError(
            "this Rosetta stone solves the stationary trellis of one period; "
            f"the trellis holds {len(periods)}"
        )
    return periods[0]["stages"][STAGE_KEY]


def _parameters(model):
    """HARK's parameters of the stage of `model` at its calibration, with an
    infinite horizon, which both of HARK's consumer types below take."""
    stage = _stage(model)
    names = ("β", "ρ", "R", "Γ", "σ_ψ", "σ_ξ", "p_zero")
    β, ρ, R, Γ, σ_ψ, σ_ξ, p_zero = (stage.par[name].value for name in names)
    return {
        "cycles": 0,
        "T_cycle": 1,
        "CRRA": ρ,
        "DiscFac": β,
        "Rfree": [R],
        "PermGroFac": [Γ],
        "PermShkStd": [σ_ψ],
        "TranShkStd": [σ_ξ],
        "UnempPrb": p_zero,
        "IncUnemp": 0.0,
        "LivPrb": [1.0],
        "BoroCnstArt": None,
        "vFuncBool": True,
        "verbose": 0,
    }


def agent(model, *, agents=1000, dates=40, k_log_mean=0.0, k_log_std=0.5, seed=0):
    """HARK's buffer-stock consumer for the stage of `model`, with the
    stage's parameters at its calibration, an infinite horizon, `agents`
    simulated agents over `dates` dates, initial capital drawn from the log
    normal distribution of mean `k_log_mean` and standard deviation
    `k_log_std` of its log, and the seed `seed` of HARK's random draws;
    solved."""
    from HARK.ConsumptionSaving.ConsIndShockModel import IndShockConsumerType

    with warnings.catch_warnings():
        # HARK warns that a model without death may have no solution; this
        # calibration satisfies the conditions under which it has one
        warnings.simplefilter("ignore")
        consumer = IndShockConsumerType(
            **_parameters(model),
            AgentCount=agents,
            T_sim=dates,
            kLogInitMean=k_log_mean,
            kLogInitStd=k_log_std,
            track_vars=[*HISTORIES.values(), "PermShk"],
            seed=seed,
        )
        consumer.solve()
    return consumer


def supplier():
    """The description of the solver and simulator that a record carries."""
    import HARK

    return f"HARK {HARK.__version__}, IndShockConsumerType"


def record(consumer):
    """The run record of one solved and simulated `consumer`."""
    return {
        "supplier": supplier(),
        "run": f"agents={consumer.AgentCount}, dates={consumer.T_sim}, seed={consumer.seed}",
    }


def functions(model, consumer):
    """HARK's functions by `(period, stage key, reading)`."""
    from HARK.ConsumptionSaving.ConsIndShockModel import calc_v_next
    from HARK.distributions import expected

    stage = _stage(model)
    solution = consumer.solution[0]
    shocks = consumer.IncShkDstn[0]
    R, ρ, Γ = consumer.Rfree[0], consumer.CRRA, consumer.PermGroFac[0]

    def arrival(k):
        return expected(calc_v_next, shocks, args=(k, R, ρ, Γ, solution.vFunc))

    # The stationary join identifies the marginal continuation at savings
    # with the marginal arrival value at the same capital.
    marginal = derivatives(model, consumer)[0, STAGE_KEY, stage.arvl["V"].d["k"].func]

    def candidate(a):
        return (consumer.DiscFac * marginal(a)) ** (-1 / ρ)

    def endogenous_resources(a):
        return a + candidate(a)

    return {
        (0, STAGE_KEY, stage.dcsn["c"].func): solution.cFunc,
        (0, STAGE_KEY, stage.dcsn["V"].func): solution.vFunc,
        (0, STAGE_KEY, stage.arvl["V"].func): arrival,
        (0, STAGE_KEY, stage.cntn["V"].func): arrival,
        (0, STAGE_KEY, stage.cntn["c"].func): candidate,
        (0, STAGE_KEY, stage.cntn["m"].func): endogenous_resources,
        # This stationary calibration has a natural borrowing limit of mNrmMin.
        (0, STAGE_KEY, stage.cntn["h_min"].func): -solution.mNrmMin,
    }


def derivatives(model, consumer):
    """HARK's marginal value by `(period, stage key, reading)`."""
    from HARK.ConsumptionSaving.ConsIndShockModel import calc_vp_next
    from HARK.distributions import expected

    stage = _stage(model)
    marginal = consumer.solution[0].vPfunc
    shocks = consumer.IncShkDstn[0]
    R, ρ, Γ = consumer.Rfree[0], consumer.CRRA, consumer.PermGroFac[0]

    def arrival_marginal(k):
        return (
            R * Γ ** (-ρ) * expected(calc_vp_next, shocks, args=(k, R, ρ, Γ, marginal))
        )

    return {
        (0, STAGE_KEY, stage.dcsn["V"].d["m"].func): marginal,
        (0, STAGE_KEY, stage.arvl["V"].d["k"].func): arrival_marginal,
        (0, STAGE_KEY, stage.cntn["V"].d["a"].func): arrival_marginal,
    }


def histories(model, consumer):
    """HARK's simulated paths by field, each of shape (dates, agents)."""
    stage = _stage(model)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        consumer.initialize_sim()
        consumer.simulate()
    held = {
        name: np.asarray(consumer.history[hark]) for name, hark in HISTORIES.items()
    }
    held["ψ"] = np.asarray(consumer.history["PermShk"]) / stage.par["Γ"].value
    held["V"] = np.asarray(consumer.solution[0].vFunc(held["m"]))
    return held


def samples(model, paths):
    """The paths `histories` gives as population samples by
    `(period, stage key, reading)`, each under a population variable: that of
    each variable of `PERCHES` at its perch, and that of each shock at the
    forward builder `SHOCK_BUILDER`, which draws it. One row per agent, one
    column per date."""
    from bellman.stage import PopulationSample

    stage = _stage(model)
    at = {name: getattr(stage, perch)[name] for name, perch in PERCHES.items()}
    at.update(stage.builder[SHOCK_BUILDER].shocks)
    dates, agents = paths["m"].shape
    weights = np.full(agents, 1.0 / agents)
    return {
        (0, STAGE_KEY, at[name].var): PopulationSample(
            rows.T, tuple(range(agents)), tuple(range(dates)), weights
        )
        for name, rows in paths.items()
    }


def supply(model, consumer):
    """`model` with HARK's functions, derivative and simulated paths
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


def matrix_divides_by_growth():
    """Whether HARK's default transition matrix divides bank balances by the
    growth factor of permanent income: whether `gen_tran_matrix_1D`, which
    builds the matrix, takes that factor. HARK 0.17.2's does not."""
    import inspect

    from HARK.utilities import gen_tran_matrix_1D

    return "PermGroFac" in inspect.signature(gen_tran_matrix_1D).parameters


def transition_agent(model):
    """HARK's simulation of the stage of `model` by transition matrix:
    `NewKeynesianConsumerType`, which solves the problem that
    `IndShockConsumerType` solves, with the same parameters and the same
    grid of savings, followed through the steps of its own
    `compute_pe_steady_state`. It is solved; then, under Harmenberg's
    permanent-income-neutral measure, it builds its grid of normalized
    market resources, the transition matrix on that grid and the ergodic
    distribution. Under that measure the grid of permanent income is the
    one point 1, which is passed to HARK, since HARK's own construction of
    that grid divides by the probability of death, zero here.

    Where HARK's default matrix divides by growth, the trend at which
    newborns enter is set to Γ, and that matrix is the stage's. Where it does
    not, HARK builds a second matrix with growth in the permanent atoms."""
    from HARK.ConsumptionSaving.ConsIndShockModel import IndShockConsumerType
    from HARK.ConsumptionSaving.ConsNewKeynesianModel import NewKeynesianConsumerType

    savings = IndShockConsumerType.default_["params"]
    grid = {
        name: savings[name]
        for name in ("aXtraMin", "aXtraMax", "aXtraCount", "aXtraNestFac")
    }
    parameters = _parameters(model)
    divides_by_growth = matrix_divides_by_growth()
    if divides_by_growth:
        # HARK weights a survivor by LivPrb * PermGroFac / PermGroFacAgg and
        # refuses a weight above one. Without death that weight is one only
        # where the trend grows as permanent income does.
        parameters["PermGroFacAgg"] = parameters["PermGroFac"][0]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        consumer = NewKeynesianConsumerType(**parameters, **grid)
        consumer.solve()
        consumer.neutral_measure = True
        consumer.construct("IncShkDstn", "TranShkDstn", "PermShkDstn")
        consumer.define_distribution_grid(dist_pGrid=np.array([1.0]))
        consumer.calc_transition_matrix()
        consumer.native_tran_matrix = consumer.tran_matrix
        consumer.native_matrix_has_growth = divides_by_growth

        if not divides_by_growth:
            from HARK.distributions import DiscreteDistribution

            # HARK 0.17.2's optional argument checks .pmv on the sequence itself.
            # Supply the scaled atoms through the default input and restore it afterwards.
            distributions = consumer.IncShkDstn
            draws = distributions[0]
            atoms = draws.atoms.copy()
            atoms[0] *= consumer.PermGroFac[0]
            consumer.IncShkDstn = [DiscreteDistribution(draws.pmv, atoms)]
            try:
                consumer.calc_transition_matrix()
            finally:
                consumer.IncShkDstn = distributions
        consumer.calc_ergodic_dist()
    return consumer


def transition_path(model, consumer):
    """HARK's composite one-period transition on its grid of `m`, from
    `consumer` as `transition_agent` returns it. `matrix[i, j]` is the
    probability of going from i to j with growth included. `hark_matrix`
    holds the same matrix in HARK's column orientation. `native_matrix`
    holds the default convention in row orientation. `masses` is the
    ergodic distribution of the matrix with growth. `ψ` is the permanent
    innovation without growth. Both matrices use the same weights.
    `native_matrix_has_growth` says whether HARK's default convention
    divides by growth; where it does, `native_matrix` is `matrix`."""
    import HARK

    _stage(model)
    hark_matrix = np.asarray(consumer.tran_matrix)
    grid = np.asarray(consumer.dist_mGrid)
    draws = consumer.IncShkDstn[0]
    has_growth = bool(consumer.native_matrix_has_growth)
    growth = "HARK's default matrix" if has_growth else "the permanent atoms"
    return SimpleNamespace(
        matrix=hark_matrix.T,
        hark_matrix=hark_matrix,
        native_matrix=np.asarray(consumer.native_tran_matrix).T,
        native_matrix_has_growth=has_growth,
        grid=grid,
        masses=np.asarray(consumer.vec_erg_dstn).ravel(),
        c=np.asarray(consumer.cPol_Grid),
        a=np.asarray(consumer.aPol_Grid),
        V=np.asarray(consumer.solution[0].vFunc(grid)),
        ψ=np.asarray(draws.atoms[0]),
        ξ=np.asarray(draws.atoms[1]),
        weights=np.asarray(draws.pmv),
        policy=consumer.solution[0].cFunc,
        supplier=(
            f"HARK {HARK.__version__}, NewKeynesianConsumerType, by transition matrix "
            f"under the permanent-income-neutral measure with growth in {growth}"
        ),
    )
