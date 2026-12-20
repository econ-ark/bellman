"""A closed-form example for the buffer-stock stage.

The notebook `semantic-stage-architecture.ipynb` beside this file supplies the
objects below to the stage and compares them with the stage file's equations,
and the application's test file `tests/test_closed_form_example.py` checks the
same comparisons. The example solves nothing: every object is a formula or a
table of numbers.

Parameters. β, ρ, R, Γ, σ_ψ, σ_ξ and p_zero are read from
`calibration/buffer_stock.yml` of the stage's folder, the calibration the notebook
binds, and `calibration` holds the seven values by name. Utility is
u(c) = c^(1-ρ)/(1-ρ), as the stage file writes it.

Continuation. Savings have declared domain Xa = ℝ. With zero incoming minimum
human wealth, feasible savings at resources m satisfy 0 < a < m. The supplied
continuation value is utility on positive savings and zero elsewhere:

    V≻(a) = u(a) and D_a V≻(a) = a^(-ρ) for a > 0,    V≻(a) = 0 for a ≤ 0.

Decision. Consumption c in (0, m) maximizes u(c) + β V≻(m - c). The derivative
of this strictly concave objective, c^(-ρ) - β (m - c)^(-ρ), falls from +∞ to
-∞ on (0, m), so the maximizer is its one root, at which savings are
β^(1/ρ) times consumption:

    c(m) = m / (1 + β^(1/ρ)),
    V(m) = u(c(m)) + β V≻(m - c(m)),
    D_m V(m) = c(m)^(-ρ).

Arrival. Resources are m = R k/(Γ ψ) + ξ. The expectation over the two income
shocks is taken by the rule the file of techniques names, Gauss-Hermite quadrature
with seven nodes for each shock and the point mass of ξ at zero kept exact.
With z_i and w_i the seven nodes and weights of the standard normal, the
permanent shock takes the value ψ_i = exp(-σ_ψ²/2 + σ_ψ z_i) with weight w_i;
the transitory shock takes the value ξ_0 = 0 with weight p_zero and the value
ξ_j = exp(μ_ξ + σ_ξ z_j) with weight (1 - p_zero) w_j, where
μ_ξ = -log(1 - p_zero) - σ_ξ²/2. With p_ij the product of the two weights,

    V≺(k) = Σ_ij p_ij (Γ ψ_i)^(1-ρ) V(R k/(Γ ψ_i) + ξ_j),
    D_k V≺(k) = Σ_ij p_ij R (Γ ψ_i)^(-ρ) D_m V(R k/(Γ ψ_i) + ξ_j).

Histories. Four histories, `h1` to `h4`, at date 0 with weight 1/4 each. A
history fixes capital k and the two shocks; resources, consumption, savings
and the three values follow from the formulas above. At each perch minimum
human wealth is zero on every history. A variable is named by its perch and
its name, `("cntn", "V")`, which `at` reads on a stage, `stage.cntn["V"]`.
`paths` holds each variable’s observations on the four histories, and
`shock_paths` those of the two shocks, which have no perch and so no
address. `samples()` holds the same values as the records `stage.supply`
takes. `functions` holds the representing functions and the values of the
three constants of the variables, and `derivatives` the three derivatives
under the pair of a variable and a coordinate. `supplied_objects(stage)`
holds all of them under the readings of `stage` they fill, the mapping
`stage.supply` takes.

Matrix. Resources 1 and 3 lead to savings a(m) = m - c(m). On the savings grid
0, 1, 2, whose points are one unit apart, a unit of mass at savings d is
divided between the two grid points beside d: the point g receives
max(1 - |d - g|, 0). `masses` holds one row for each level of resources and
one column for each savings point, so each row sums to one and has mean a(m).

Comparisons. `central_difference` approximates a derivative from a supplied
function. `compiled_line` reads one compiled line of a builder of the stage.
`arrival_value_by_the_nodes` and `arrival_marginal_by_the_nodes` take the
stage's arrival lines over the quadrature nodes one pair at a time.
Each reads the stage through its public calls.

The notebook imports this module before its set-up module changes the working
directory and makes the package importable, so the module imports NumPy and
PyYAML alone; `samples()` imports what it needs from the package when
called.
"""

from pathlib import Path

import numpy as np
import yaml

# the folder of the stage, its methods files and its calibration, which the
# package keeps with its tests: a buffer-stock stage whose shocks are
# lognormals without bounds
DECLARATION = (
    Path(__file__).resolve().parents[3] / "packages/bellman/tests/fixtures/buffer-stock/declaration"
)
_CALIBRATION_FILE = DECLARATION / "calibration" / "buffer_stock.yml"
calibration = yaml.safe_load(_CALIBRATION_FILE.read_text(encoding="utf-8"))["calibration"]
β, ρ, R, Γ, σ_ψ, σ_ξ, p_zero = (
    calibration[name] for name in ("β", "ρ", "R", "Γ", "σ_ψ", "σ_ξ", "p_zero")
)
μ_ξ = -np.log(1 - p_zero) - σ_ξ**2 / 2


def _number_or_array(value):
    """A Python float for a value without axes, otherwise the array."""
    return float(value) if np.ndim(value) == 0 else value


def utility(c):
    """u(c) = c^(1-ρ)/(1-ρ)."""
    return c ** (1 - ρ) / (1 - ρ)


def continuation_value(a):
    """V≻(a) = u(a) for savings a > 0, and 0 for a ≤ 0."""
    a = np.asarray(a, dtype=float)
    value = np.zeros_like(a)
    positive = a > 0
    value[positive] = utility(a[positive])
    return _number_or_array(value)


def continuation_marginal_value(a):
    """D_a V≻(a) = a^(-ρ) for savings a > 0, and 0 for a ≤ 0."""
    a = np.asarray(a, dtype=float)
    value = np.zeros_like(a)
    positive = a > 0
    value[positive] = a[positive] ** (-ρ)
    return _number_or_array(value)


def consumption(m):
    """c(m) = m / (1 + β^(1/ρ))."""
    return m / (1 + β ** (1 / ρ))


def savings(m, c):
    """a = m - c, the stage file's law of motion from the decision."""
    return m - c


def decision_value(m):
    """V(m) = u(c(m)) + β V≻(m - c(m))."""
    c = consumption(m)
    return utility(c) + β * continuation_value(savings(m, c))


def decision_marginal_value(m):
    """D_m V(m) = c(m)^(-ρ)."""
    return consumption(m) ** (-ρ)


def resources(k, ψ, ξ):
    """m = R k/(Γ ψ) + ξ, the stage file's law of motion from arrival."""
    return R * k / (Γ * ψ) + ξ


# the seven Gauss-Hermite nodes and weights of the standard normal
_z, _w = np.polynomial.hermite.hermgauss(7)
_z, _w = np.sqrt(2) * _z, _w / np.sqrt(np.pi)
# the seven values of ψ, the eight values of ξ, and the weight of each pair
ψ_nodes = np.exp(-(σ_ψ**2) / 2 + σ_ψ * _z)
ξ_nodes = np.concatenate(([0.0], np.exp(μ_ξ + σ_ξ * _z)))
shock_weights = np.outer(_w, np.concatenate(([p_zero], (1 - p_zero) * _w)))


def _at_the_shock_nodes(k):
    """Resources at capital `k` for each pair of shock values, with the growth
    factor Γ ψ of the pair: two arrays with a row for each ψ_i and a column
    for each ξ_j after the axes of `k`."""
    growth = Γ * ψ_nodes[:, None]
    return resources(np.asarray(k)[..., None, None], ψ_nodes[:, None], ξ_nodes), growth


def arrival_value(k):
    """V≺(k) = Σ_ij p_ij (Γ ψ_i)^(1-ρ) V(R k/(Γ ψ_i) + ξ_j)."""
    m, growth = _at_the_shock_nodes(k)
    value = np.sum(shock_weights * growth ** (1 - ρ) * decision_value(m), axis=(-2, -1))
    return _number_or_array(value)


def arrival_marginal_value(k):
    """D_k V≺(k) = Σ_ij p_ij R (Γ ψ_i)^(-ρ) D_m V(R k/(Γ ψ_i) + ξ_j)."""
    m, growth = _at_the_shock_nodes(k)
    value = np.sum(shock_weights * R * growth ** (-ρ) * decision_marginal_value(m), axis=(-2, -1))
    return _number_or_array(value)


# the four histories: their names, their date and their weights
histories = ("h1", "h2", "h3", "h4")
date = 0
weights = np.full(4, 0.25)
# capital and the two shocks on each history; the second history draws no
# transitory income
_k = np.array([0.5, 1.0, 1.5, 2.0])
_ψ = np.array([0.9, 1.0, 1.1, 1.0])
_ξ = np.array([1.0, 0.0, 1.2, 0.8])
_m = resources(_k, _ψ, _ξ)
_c = consumption(_m)
_a = savings(_m, _c)
# the values of each variable on the four histories, by its perch and its name
paths = {
    ("arvl", "k"): _k,
    ("dcsn", "m"): _m,
    ("dcsn", "c"): _c,
    ("cntn", "a"): _a,
    ("arvl", "V"): arrival_value(_k),
    ("dcsn", "V"): decision_value(_m),
    ("cntn", "V"): continuation_value(_a),
    ("arvl", "h_min"): np.zeros(4),
    ("dcsn", "h_min"): np.zeros(4),
    ("cntn", "h_min"): np.zeros(4),
}
# the values of the two shocks on the four histories, by name
shock_paths = {"ψ": _ψ, "ξ": _ξ}
# the representing functions and the values of the constants, by the perch and
# the name of each variable
functions = {
    ("cntn", "V"): continuation_value,
    ("cntn", "h_min"): 0.0,
    ("dcsn", "c"): consumption,
    ("dcsn", "V"): decision_value,
    ("dcsn", "h_min"): 0.0,
    ("arvl", "V"): arrival_value,
    ("arvl", "h_min"): 0.0,
}
# the derivatives, by the perch and the name of a value and the coordinate
derivatives = {
    (("cntn", "V"), "a"): continuation_marginal_value,
    (("dcsn", "V"), "m"): decision_marginal_value,
    (("arvl", "V"), "k"): arrival_marginal_value,
}


def at(stage, variable):
    """The address on `stage` of `variable`, a pair of a perch and a name:
    `stage.cntn["V"]` for `("cntn", "V")`."""
    perch, name = variable
    return getattr(stage, perch)[name]


def samples():
    """The population sample of each variable, by its perch and its name: its
    values on the four histories with their names, their date and their
    weights."""
    from bellman.stage import PopulationSample

    return {
        variable: PopulationSample(values=values, histories=histories, time=date, weights=weights)
        for variable, values in paths.items()
    }


def supplied_objects(stage):
    """The functions, the constants, the derivatives and the samples of the
    example under the readings of `stage` they fill, the mapping
    `stage.supply` takes."""
    objects = {at(stage, variable).func: value for variable, value in functions.items()}
    objects.update(
        {
            at(stage, variable).d[coordinate].func: value
            for (variable, coordinate), value in derivatives.items()
        }
    )
    objects.update({at(stage, variable).var: sample for variable, sample in samples().items()})
    return objects


# the matrix: the two levels of resources, the three savings points, and the
# share of a unit of mass at each level of resources sent to each savings point
resources_grid = np.array([1.0, 3.0])
savings_grid = np.array([0.0, 1.0, 2.0])
_destinations = savings(resources_grid, consumption(resources_grid))
masses = np.maximum(1 - np.abs(_destinations[:, None] - savings_grid), 0.0)


def central_difference(function, x, step=1e-5):
    """(f(x + h) - f(x - h)) / (2h), the central difference of `function` at
    `x` with the step h = `step`."""
    return (function(x + step) - function(x - step)) / (2 * step)


def compiled_line(builder, key):
    """The function `func` of the kernel `key` of `builder.kernels()`, a
    function of the kernel's own arguments in their printed order, with the
    parameters it reads at their calibrated values."""
    return builder.kernels()[key].func


def arrival_value_by_the_nodes(stage, k):
    """The stage file's arrival value line, V≺(k) = E_{ψ,ξ}[(Γψ)^(1-ρ) V(m)]
    with m = R k/(Γψ) + ξ, at capital `k`: the stage's compiled law of motion
    and aggregation and the supplied decision value, averaged over the pairs
    of quadrature nodes one pair at a time."""
    law = compiled_line(stage.builder["arvl_to_dcsn"], "Pushforward")
    aggregation = compiled_line(stage.builder["dcsn_to_arvl"], "value:Aggregation:1")
    value = stage.dcsn["V"].func
    total = 0.0
    for i, ψ in enumerate(ψ_nodes):
        for j, ξ in enumerate(ξ_nodes):
            total = total + shock_weights[i, j] * aggregation(value(law(k, ψ, ξ)), k, ψ, ξ)
    return total


def arrival_marginal_by_the_nodes(stage, k):
    """The methods file's arrival derivative line,
    D_k V≺(k) = E_{ψ,ξ}[R (Γψ)^(-ρ) D_m V(m)] with m = R k/(Γψ) + ξ, at
    capital `k`: the stage's compiled law of motion and derivative line and
    the supplied decision derivative, averaged over the pairs of quadrature
    nodes one pair at a time."""
    law = compiled_line(stage.builder["arvl_to_dcsn"], "Pushforward")
    integrand = compiled_line(stage.builder["dcsn_to_arvl"], "marginal:Derivative:1")
    marginal = stage.dcsn["V"].d["m"].func
    total = 0.0
    for i, ψ in enumerate(ψ_nodes):
        for j, ξ in enumerate(ξ_nodes):
            total = total + shock_weights[i, j] * integrand(ψ, ξ, marginal(law(k, ψ, ξ)))
    return total


# the ten variables with a perch: the states, the control, the three values
# and minimum human wealth at the three perches
ADDRESSES = tuple(paths)
