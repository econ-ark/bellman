"""A Rosetta stone to HARK for the two models of "Theoretical Foundations of
Buffer Stock Saving" that this folder states: the natural borrowing
constraint (stage `natural`) and an artificial borrowing constraint (stage
`artificial`). HARK's `BufferStockConsumerType`, its class for the paper's
model, solves and simulates the model that a trellis file of either stage
specifies. The module gives HARK's functions, derivatives and simulated
paths in the mapping that `bellman.trellis.supply_trellis` takes, each keyed
by `(period, stage key, reading)`, where the reading is that of the stage's
variable at which the object stands, such as `stage["V[>]"].func`. HARK is
not part of the toolkit, and no module of the toolkit imports it.

Parameters. HARK's are the stage's at its calibration: `CRRA` is ϱ, `DiscFac`
β, `Rfree` R, `PermGroFac` 𝒢, `LivPrb` ℒ, `UnempPrb` p_zero and `IncUnemp`
ξ_u, the income while unemployed. For the stage `natural` HARK imposes no
borrowing constraint of its own (`BoroCnstArt=None`), so the natural one is
in force; for the stage `artificial`, `BoroCnstArt` is the stage's a_Art. The
horizon is infinite (`cycles=0`): the trellis is one period, which this
module takes as joined to itself by `{a: k}`. HARK computes the value
function only when asked to (`vFuncBool=True`). The class refuses parameters
outside the paper's model, and this module lets that refusal stand.

Shocks. The stage declares each as `Truncated(LogNormal(μ, s), lower, upper)`:
the distribution of exp(μ + s·Z), for Z a standard normal conditioned on
log lower ≤ μ + s·Z ≤ log upper. HARK takes the same distribution by other
numbers: the standard deviation of the log after the truncation, and the two
bounds of the log in standard deviations of the normal from its mean;
`declared_shock` gives both. The stage's ξ is ξ_u with probability p_zero and
otherwise the draw θ times (1 − p_zero·ξ_u)/(1 − p_zero); HARK's transitory
distribution is θ's, and its income constructor makes the same mixture. The
permanent shock has no point mass at its lowest value (`PermShkMinPrb=0`).

Techniques. The model's files name no numerical technique and declare no
setting, and this module reads none from the stage: every technique and
every setting is HARK's own. By HARK's default the expectation is taken over
seven equiprobable values of each shock (`IncShkExpectation="atoms"`). A
caller passes any other keyword of HARK's class to `agent`, for example
`IncShkExpectation="continuous"` with `CubicBool=True`.

Checks. HARK accepts a keyword that it does not recognize without a warning
and keeps its default. So `checked` compares what HARK holds with the stage,
after HARK's class has made its own refusals, and refuses a consumer that
differs: the horizon, the borrowing constraint, the four numbers of each
shock, the paper's patience factors and, where the expectation is over
HARK's values of the shocks, those values with their probabilities.

Functions. HARK's `cFunc`, `vFunc` and `vPfunc` give the decision policy,
value and marginal value. Where the expectation is over HARK's values of the
shocks, that expectation gives the value at arrival and its derivative, the
stationary join gives the continuation value at savings equal to arrival
capital, and the module supplies the candidate consumption and the
resources of the endogenous grid method's lines. For the stage `natural` it
supplies minimum human wealth, which is minus HARK's lower bound of market
resources. Under the continuous expectation the module supplies the
objects at the decision alone.

Samples. The paths are HARK's histories: `kNrm`, `mNrm`, `cNrm` and `aNrm`
for k, m, c and a, and `TranShk` for ξ. The path of ψ is HARK's `PermShk`
divided by 𝒢, since HARK's history of the permanent shock includes the growth
factor. The path of V is `vFunc` at each simulated m. Each path holds one row
per agent and one column per date, and every agent has the same weight. The
first date draws both shocks as every other date does. The stage states no
distribution of initial capital: the caller of `agent` gives the mean and
the standard deviation of its log.

Transition matrix. `transition_agent` builds, and `transition_path` reads,
HARK's simulation by transition matrix: the matrix of HARK's model-file
simulator on a grid of arrival capital `k`, with its stationary distribution.
The matrix is built under the permanent-income-neutral measure
(`norm="G"`). One step of it applies the stage's two forward builders and the
join from savings to capital, with each pair of shocks weighted by its
probability times its ψ, and not by its probability alone. Its stationary
distribution is therefore that of permanent income across arrival capital,
and not of consumers. The two aggregates that HARK computes from it are
ratios of aggregate consumption and of aggregate savings to the aggregate
permanent income of the same period. HARK moves mass that would leave the
grid to its nearest end point, and warns when the stationary mass at the last
point exceeds 1e-4. The grid is this module's choice (`grids`), from the
borrowing limit to 50, and a caller gives another. The shocks are HARK's
values of them, whatever the expectation of the solution. This module reads
HARK's simulator from the attribute `_simulator`, as HARK's simulation guide
does.

Versions. `BufferStockConsumerType` stands on HARK's main branch and in no
release, and that branch reports the version of the last release;
`hark_identity` therefore adds the commit, or a digest of HARK's files as
imported. The tests of this module are skipped where the class is missing.

The module is imported with its folder on the path, as its tests import it.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

# the keys of the two stages that this module serves, each alone in its trellis file
STAGE_KEYS = ("natural", "artificial")
# HARK's name of each simulated field other than the permanent shock
HISTORIES = {"k": "kNrm", "m": "mNrm", "c": "cNrm", "a": "aNrm", "ξ": "TranShk"}
# the written name of each variable whose paths are supplied
SAMPLED = {"k": "k[<]", "m": "m[~]", "c": "c[~]", "a": "a[>]", "V": "V[~]"}
# the forward builder that draws the two shocks
SHOCK_BUILDER = "arvl_to_dcsn"
# HARK's name of the distribution of each draw: ψ, and θ, the employed draw of ξ
SHOCKS = {"ψ": "PermShkLaw", "θ": "TranShkLaw"}
# HARK's name of the number of its values of each draw
COUNTS = {"ψ": "PermShkCount", "θ": "TranShkCount"}


def _stage(model):
    """The key and the stage of the stationary trellis `model`, which holds
    one period of one stage."""
    periods = model["periods"]
    if len(periods) != 1 or len(periods[0]["stages"]) != 1:
        raise ValueError(
            "this Rosetta stone solves a stationary trellis of one period and one stage"
        )
    ((key, stage),) = periods[0]["stages"].items()
    if key not in STAGE_KEYS:
        raise ValueError(
            f"this Rosetta stone serves the stages {STAGE_KEYS}; the trellis holds {key!r}"
        )
    return key, stage


def _values(model):
    """The stage's parameters that HARK takes as numbers. The names are
    strings, since Python reads the identifiers ℒ, ϱ and 𝒢 as L, ρ and G."""
    key, stage = _stage(model)
    return SimpleNamespace(
        discount=stage.par["β"].value,
        survival=stage.par["ℒ"].value,
        aversion=stage.par["ϱ"].value,
        interest=stage.par["R"].value,
        growth=stage.par["𝒢"].value,
        p_zero=stage.par["p_zero"].value,
        income=stage.par["ξ_u"].value,
        limit=stage.par["a_Art"].value if key == "artificial" else None,
    )


def declared_shock(stage, draw):
    """The distribution of `draw`, "ψ" or "θ", as the stage declares it and
    as HARK takes it. `stated` holds the four arguments of the stage's
    truncated lognormal at the calibration: the mean and the standard
    deviation of the normal, and the lower and upper bound of the draw.
    `below` and `above` are the bounds of the log in standard deviations of
    the normal from its mean, and `deviation` is the standard deviation of
    the log after the truncation."""
    from HARK.distributions import truncated_normal_variance

    μ, s = stage.par[f"μ_{draw}"].value, stage.par[f"s_{draw}"].value
    lower, upper = stage.par[f"{draw}_min"].value, stage.par[f"{draw}_max"].value
    below, above = float((np.log(lower) - μ) / s), float((np.log(upper) - μ) / s)
    deviation = float(s * np.sqrt(truncated_normal_variance(below, above)))
    return SimpleNamespace(
        stated=(μ, s, lower, upper), below=below, above=above, deviation=deviation
    )


def patience_factors(model):
    """Three of the paper's patience factors at the stage's calibration, each
    under HARK's name: the absolute patience factor (R·β)^(1/ϱ), `APFac`; the
    return patience factor, that factor over R, `RPFac`; and the growth
    patience factor without its adjustment for uncertainty, that factor over
    𝒢, `GPFacRaw`. They determine β, R and 𝒢 once ϱ is given. The stage's ℒ
    does not enter: HARK's class admits no other value of it than 1."""
    held = _values(model)
    absolute = (held.interest * held.discount) ** (1 / held.aversion)
    return {
        "APFac": absolute,
        "RPFac": absolute / held.interest,
        "GPFacRaw": absolute / held.growth,
    }


def parameters(model, **hark):
    """HARK's parameters of the stage of `model` at its calibration, with an
    infinite horizon and each shock stated by its numbers, followed by the
    keywords `hark` of HARK's class that the caller gives."""
    _, stage = _stage(model)
    held = _values(model)
    permanent, transitory = declared_shock(stage, "ψ"), declared_shock(stage, "θ")
    return {
        "cycles": 0,
        "T_cycle": 1,
        "CRRA": held.aversion,
        "DiscFac": held.discount,
        "Rfree": [held.interest],
        "PermGroFac": [held.growth],
        "LivPrb": [held.survival],
        "PermShkStd": permanent.deviation,
        "PermShk_inf": permanent.below,
        "PermShk_sup": permanent.above,
        "PermShk_tails": "truncated",
        "TranShkStd": transitory.deviation,
        "TranShk_inf": transitory.below,
        "TranShk_sup": transitory.above,
        "TranShk_tails": "truncated",
        # the stage's permanent shock has no point mass at its lowest value
        "PermShkMinPrb": 0.0,
        "UnempPrb": held.p_zero,
        "IncUnemp": held.income,
        "BoroCnstArt": held.limit,
        "vFuncBool": True,
        "verbose": 0,
        **hark,
    }


def _rows(ψ, ξ, probabilities):
    """The triples of a value of ψ, a value of ξ and their probability, in
    the order of the two values."""
    rows = np.column_stack((np.ravel(ψ), np.ravel(ξ), np.ravel(probabilities)))
    return rows[np.lexsort((rows[:, 1], rows[:, 0]))]


def shocks_are_the_stages(model, consumer, within=1e-12):
    """Refuse `consumer` unless the shocks that HARK holds are those the stage
    declares, each number within `within`. For ψ and for θ: the stage's mean
    and standard deviation of the normal and its two bounds of the draw.
    Where HARK takes its expectation over values of the shocks: the pairs of
    values of ψ and ξ, with their probabilities, are the equiprobable
    discretization of the two distributions at HARK's own numbers of values,
    with the income ξ_u at the stage's probability and θ scaled as the stage
    scales it."""
    _, stage = _stage(model)
    held = _values(model)
    for draw, name in SHOCKS.items():
        built_shock = getattr(consumer, name)
        stated = declared_shock(stage, draw).stated
        built = (
            built_shock.mu,
            built_shock.sigma,
            float(np.ravel(built_shock.infimum)[0]),
            float(np.ravel(built_shock.supremum)[0]),
        )
        if not np.allclose(built, stated, rtol=0, atol=within):
            raise ValueError(
                f"HARK's distribution of {draw} has the mean and standard deviation of the normal "
                f"and the bounds of the draw {built}; the stage declares {stated}"
            )
    if consumer.IncShkExpectation != "atoms":
        return
    draws = consumer.IncShkDstn[0]
    ψ, ξ = np.asarray(draws.atoms[0]), np.asarray(draws.atoms[1])
    permanent, employed = (
        np.ravel(
            getattr(consumer, name)
            .discretize(getattr(consumer, COUNTS[draw]), method="equiprobable")
            .atoms
        )
        for draw, name in SHOCKS.items()
    )
    if held.p_zero > 0:
        scale = (1 - held.p_zero * held.income) / (1 - held.p_zero)
        income = np.concatenate(([held.income], employed * scale))
        chances = np.concatenate(
            ([held.p_zero], np.full(len(employed), (1 - held.p_zero) / len(employed)))
        )
    else:
        income, chances = employed, np.full(len(employed), 1 / len(employed))
    stated = _rows(
        np.repeat(permanent, len(income)),
        np.tile(income, len(permanent)),
        np.tile(chances, len(permanent)) / len(permanent),
    )
    built = _rows(ψ, ξ, np.asarray(draws.pmv))
    if built.shape != stated.shape or not np.allclose(
        built, stated, rtol=0, atol=within
    ):
        raise ValueError(
            f"HARK holds {len(np.unique(ψ))} values of ψ and {len(np.unique(ξ))} of ξ, which with "
            "their probabilities are not the equiprobable discretization of the stage's two "
            f"distributions at {len(permanent)} and {len(employed)} values"
        )


def factors_are_the_stages(model, consumer, within=1e-12):
    """Refuse `consumer` unless the paper's patience factors, as HARK's class
    computes them from the parameters that it uses, are those of the stage's
    parameters, each within `within`."""
    conditions = consumer.get_buffer_stock_conditions().conditions.values()
    computed = {
        condition.factor_name: float(condition.factor) for condition in conditions
    }
    stated = patience_factors(model)
    built = {name: computed.get(name) for name in stated}
    if None in built.values() or not np.allclose(
        list(built.values()), list(stated.values()), rtol=0, atol=within
    ):
        raise ValueError(
            f"HARK's class computes the patience factors {built}; the stage's parameters give {stated}"
        )


def checked(model, consumer):
    """`consumer`, after HARK's class has refused parameters outside the
    paper's model (`check_restrictions`) and this module's comparisons of the
    consumer with the stage have passed: an infinite horizon, the stage's
    borrowing constraint, the stage's shocks and the stage's patience
    factors."""
    consumer.check_restrictions()
    held = {"cycles": consumer.cycles, "BoroCnstArt": consumer.BoroCnstArt}
    stated = {"cycles": 0, "BoroCnstArt": _values(model).limit}
    if held != stated:
        raise ValueError(f"HARK's consumer holds {held}; the stage states {stated}")
    shocks_are_the_stages(model, consumer)
    factors_are_the_stages(model, consumer)
    return consumer


def agent(
    model, *, agents=1000, dates=40, k_log_mean=0.0, k_log_std=0.5, seed=0, **hark
):
    """HARK's buffer-stock consumer for the stage of `model`, with the
    stage's parameters and shocks at its calibration and an infinite horizon;
    checked against the stage and solved. `hark` holds any further keyword of
    HARK's class, such as its tolerance, its grid of savings or the way it
    takes the expectation. Its simulation holds `agents` agents over `dates`
    dates, with the seed `seed` of HARK's random draws. Initial capital is
    the caller's choice, since the stage states no distribution of it: HARK
    draws it from its equiprobable discretization of the lognormal whose log
    has the mean `k_log_mean` and the standard deviation `k_log_std`."""
    from HARK.ConsumptionSaving.ConsBufferStockModel import BufferStockConsumerType

    consumer = BufferStockConsumerType(
        **parameters(model, **hark),
        AgentCount=agents,
        T_sim=dates,
        kLogInitMean=k_log_mean,
        kLogInitStd=k_log_std,
        # the first date draws both shocks, the unemployment event among ξ's values
        NewbornPermShk=True,
        NewbornTransShk=True,
        NewbornEmployed=False,
        track_vars=[*HISTORIES.values(), "PermShk"],
        seed=seed,
    )
    checked(model, consumer).solve()
    return consumer


def files_digest(folder):
    """A digest of the Python and YAML files under `folder`, each with its
    path from `folder`."""
    held = hashlib.sha256()
    files = (
        path for path in Path(folder).rglob("*") if path.suffix in (".py", ".yaml")
    )
    for path in sorted(files):
        held.update(path.relative_to(folder).as_posix().encode())
        held.update(path.read_bytes())
    return held.hexdigest()


def hark_identity():
    """What identifies the HARK that ran: its version, with the commit where
    the imported package is an installation that records one, and otherwise
    with a digest of the imported package's own files. HARK's main branch
    reports the version of its last release, so the version alone does not
    tell the two apart."""
    from importlib import metadata

    import HARK

    folder = Path(HARK.__file__).resolve().parent
    try:
        installed = metadata.distribution("econ-ark")
    except metadata.PackageNotFoundError:
        installed = None
    if (
        installed is not None
        and Path(installed.locate_file("HARK")).resolve() == folder
    ):
        origin = json.loads(installed.read_text("direct_url.json") or "{}")
        commit = origin.get("vcs_info", {}).get("commit_id")
        if commit:
            return f"HARK {HARK.__version__} at commit {commit[:12]}"
    return f"HARK {HARK.__version__}, files {files_digest(folder)[:12]}"


def supplier():
    """The description of the solver and simulator that a record carries."""
    return f"{hark_identity()}, BufferStockConsumerType"


def record(consumer):
    """The run record of one solved and simulated `consumer`: the supplier,
    the way HARK took the expectation, and the arguments of `agent` that the
    simulation reads."""
    return {
        "supplier": supplier(),
        "run": (
            f"expectation={consumer.IncShkExpectation}, tolerance={consumer.tolerance}, "
            f"agents={consumer.AgentCount}, dates={consumer.T_sim}, seed={consumer.seed}, "
            f"k_log_mean={consumer.kLogInitMean}, k_log_std={consumer.kLogInitStd}"
        ),
    }


def derivatives(model, consumer):
    """HARK's marginal value by `(period, stage key, reading)`: at the
    decision, and, where the expectation is over HARK's values of the shocks,
    at arrival and at the continuation."""
    from HARK.ConsumptionSaving.ConsIndShockModel import calc_vp_next
    from HARK.distributions import expected

    key, stage = _stage(model)
    marginal = consumer.solution[0].vPfunc
    held = {(0, key, stage["V[~]"].d["m"].func): marginal}
    if consumer.IncShkExpectation != "atoms":
        return held
    shocks = consumer.IncShkDstn[0]
    interest, aversion, growth = (
        consumer.Rfree[0],
        consumer.CRRA,
        consumer.PermGroFac[0],
    )

    def arrival_marginal(k):
        inside = expected(
            calc_vp_next, shocks, args=(k, interest, aversion, growth, marginal)
        )
        return interest * growth ** (-aversion) * inside

    held[0, key, stage["V[<]"].d["k"].func] = arrival_marginal
    # the stationary join: the marginal continuation value at savings is the
    # marginal arrival value at the same capital
    held[0, key, stage["V[>]"].d["a"].func] = arrival_marginal
    return held


def functions(model, consumer):
    """HARK's functions by `(period, stage key, reading)`."""
    from HARK.ConsumptionSaving.ConsIndShockModel import calc_v_next
    from HARK.distributions import expected

    key, stage = _stage(model)
    solution = consumer.solution[0]
    held = {
        (0, key, stage["c[~]"].func): solution.cFunc,
        (0, key, stage["V[~]"].func): solution.vFunc,
    }
    if key == "natural":
        # minimum human wealth is minus HARK's lower bound of market resources
        held[0, key, stage["h_min[>]"].func] = 0.0 - solution.mNrmMin
    if consumer.IncShkExpectation != "atoms":
        return held
    shocks = consumer.IncShkDstn[0]
    interest, aversion, growth = (
        consumer.Rfree[0],
        consumer.CRRA,
        consumer.PermGroFac[0],
    )
    # the stage discounts by β*ℒ
    discount = consumer.DiscFac * consumer.LivPrb[0]
    marginal = derivatives(model, consumer)[0, key, stage["V[<]"].d["k"].func]

    def arrival(k):
        return expected(
            calc_v_next, shocks, args=(k, interest, aversion, growth, solution.vFunc)
        )

    def candidate(a):
        return (discount * marginal(a)) ** (-1 / aversion)

    def endogenous_resources(a):
        return a + candidate(a)

    held.update(
        {
            (0, key, stage["V[<]"].func): arrival,
            (0, key, stage["V[>]"].func): arrival,
            (0, key, stage["c[>]"].func): candidate,
            (0, key, stage["m[>]"].func): endogenous_resources,
        }
    )
    return held


def histories(model, consumer):
    """HARK's simulated paths by field, each of shape (dates, agents)."""
    consumer.initialize_sim()
    consumer.simulate()
    held = {
        name: np.asarray(consumer.history[hark]) for name, hark in HISTORIES.items()
    }
    held["ψ"] = np.asarray(consumer.history["PermShk"]) / _values(model).growth
    held["V"] = np.asarray(consumer.solution[0].vFunc(held["m"]))
    return held


def samples(model, paths):
    """The paths `histories` gives as population samples by
    `(period, stage key, reading)`, each under a population variable: that of
    each variable of `SAMPLED`, and that of each shock at the forward builder
    `SHOCK_BUILDER`, which draws it. One row per agent, one column per
    date."""
    from bellman.stage import PopulationSample

    key, stage = _stage(model)
    at = {name: stage[written] for name, written in SAMPLED.items()}
    at.update(stage.builder[SHOCK_BUILDER].shocks)
    dates, agents = paths["m"].shape
    weights = np.full(agents, 1.0 / agents)
    return {
        (0, key, at[name].var): PopulationSample(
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


def grids(model, consumer):
    """The grids of HARK's transition matrix: arrival capital from the
    borrowing limit of the solved `consumer` to 50, denser near the limit,
    and consumption, from which HARK computes its aggregate."""
    limit = _values(model).limit
    lowest = float(consumer.solution[0].mNrmMin) if limit is None else float(limit)
    return {
        "kNrm": {"min": lowest, "max": 50.0, "N": 401, "order": 3.0},
        "cNrm": {"min": 0.0, "max": 5.0, "N": 201},
    }


def transition_agent(model, *, grid_specs=None, **hark):
    """HARK's consumer for the stage of `model`, checked against the stage and
    solved, with the transition matrix of HARK's model-file simulator on
    `grid_specs` (by default `grids`) under the permanent-income-neutral
    measure, and the stationary distribution of that matrix. `hark` holds any
    further keyword of HARK's class."""
    from HARK.ConsumptionSaving.ConsBufferStockModel import BufferStockConsumerType

    consumer = checked(model, BufferStockConsumerType(**parameters(model, **hark)))
    consumer.solve()
    consumer.initialize_sym()
    consumer._simulator.make_transition_matrices(
        grid_specs or grids(model, consumer), norm="G"
    )
    consumer._simulator.find_steady_state()
    return consumer


def transition_path(model, consumer):
    """HARK's one-period transition on its grid of arrival capital `k`, from
    `consumer` as `transition_agent` returns it. `matrix[i, j]` is the
    probability of going from point i of `grid` to point j under the
    permanent-income-neutral measure: `ψ` and `ξ` are HARK's values of the two
    shocks, and `weights` their probabilities under that measure, each the
    probability of the pair times its ψ. `masses` is the stationary
    distribution of the matrix: the shares of aggregate permanent income of
    the consumers at each point of the grid. `aggregate_c` and `aggregate_a`
    are HARK's long-run ratios of aggregate consumption and of aggregate
    savings to the aggregate permanent income of the same period."""
    _stage(model)
    simulator = consumer._simulator
    period = simulator.periods[0]
    capital = list(period.arrival).index("kNrm")
    draws = consumer.IncShkDstn[0]
    ψ, ξ = np.asarray(draws.atoms[0]), np.asarray(draws.atoms[1])
    return SimpleNamespace(
        matrix=np.asarray(simulator.trans_arrays[0]),
        grid=np.asarray(period.mesh, dtype=float)[:, capital],
        masses=np.asarray(simulator.steady_state_dstn).ravel(),
        ψ=ψ,
        ξ=ξ,
        weights=np.asarray(draws.pmv) * ψ,
        policy=consumer.solution[0].cFunc,
        aggregate_c=float(simulator.get_long_run_average("cNrm")),
        aggregate_a=float(simulator.get_long_run_average("aNrm")),
        supplier=(
            f"{supplier()}, by the transition matrix of its model-file simulator under "
            "the permanent-income-neutral measure"
        ),
    )
