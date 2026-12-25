"""Backward blocks: the derivatives of values that their lines read and
state, the variables that their headers list, the states that their lines
read, and the values that their headers list and no line reads."""

import functools

import pytest
from application_files import FIXTURES_FOLDER, ROOT, SAVING_STAGE_FILES, WORKER_CONS_FILE
from printed_text import flat
from stage_builders import methodized_by, stage_from_text
from stage_texts import DISC_WITH_K_NEXT_TEXT, changed, corpus_text

from bellman.refusals import ConstructionError
from bellman.stage import inventory, to_source
from bellman.stage.binding_verbs import configure, methodize
from bellman.stage.grains import construction_table
from bellman.stage.kernels import kernel_of
from bellman.trellis import connection_report, derivative_missing, elaborate_trellis

# a consumption stage whose policy block reads one derivative term of the
# continuation value, written `TERM`: its first line inverts the marginal
# utility at that term, and its second line forms the grid of resources
CONSUMPTION_READING_A_TERM = (
    "@stage: t\n"
    "𝑢(c : ℝ₊₊) := c^(1-2)/(1-2)\n"
    "𝑑𝑢𝑖𝑛𝑣(x : ℝ₊₊) := x^(-1/2)\n"
    "𝑑𝑢 := D_{c}(𝑢)\n"
    "[id=arvl_to_dcsn, (m[<] : ℝ₊) : !arvl -> (m : ℝ₊) : !dcsn] {\n    m = m[<]\n}\n"
    "[id=dcsn_to_cntn, (m, c : !ctrl @ ℝ₊₊) : !dcsn -> (a : ℝ₊) : !cntn] {\n"
    "    a = m - c\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = 𝑢(c) + V[>]  :: [id=value]\n}\n"
    "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n    V[<] = V\n}\n"
    "[id=policy, (V[>] : ℝ @ !vlu) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {\n"
    "    c[>] = 𝑑𝑢𝑖𝑛𝑣(TERM)  :: [id=InvEuler]\n"
    "    m[>] = a + c[>]     :: [id=grid]\n"
    "    c = c[>]            :: [id=identification]\n}\n"
)


# the two forward blocks of `CONSUMPTION_READING_A_TERM`, each as written and
# as changed to carry a discrete state `k` on {0, 1} from the arrival perch to
# the continuation perch, so that the continuation perch has a discrete
# coordinate
CHANGES_TO_ADD_A_DISCRETE_STATE = (
    (
        "(m[<] : ℝ₊) : !arvl -> (m : ℝ₊) : !dcsn] {\n    m = m[<]\n}",
        "(m[<] : ℝ₊, k[<] : {0, 1}) : !arvl -> (m : ℝ₊, k : {0, 1}) : !dcsn] {\n"
        "    m = m[<]\n    k = k[<]\n}",
    ),
    (
        "(m, c : !ctrl @ ℝ₊₊) : !dcsn -> (a : ℝ₊) : !cntn] {\n    a = m - c\n}",
        "(m, c : !ctrl @ ℝ₊₊, k) : !dcsn -> (a : ℝ₊, k[>] : {0, 1}) : !cntn] {\n"
        "    a = m - c\n    k[>] = k\n}",
    ),
)


def consumption_text(term):
    """The text of `CONSUMPTION_READING_A_TERM` with `term` in place of
    `TERM`."""
    return CONSUMPTION_READING_A_TERM.replace("TERM", term)


@pytest.mark.parametrize(
    "term, changes, phrases",
    [
        pytest.param("D_{q}V[>]", (), ["'q'", "cntn", " a"], id="a name that is no state"),
        pytest.param(
            "D_{k}V[>]",
            CHANGES_TO_ADD_A_DISCRETE_STATE,
            ["'k'", "discrete"],
            id="a discrete state",
        ),
        pytest.param("D_{c}V[>]", (), ["'c'"], id="the control"),
    ],
)
def test_a_derivative_term_that_names_no_continuous_state_of_its_perch_is_refused(
    term, changes, phrases
):
    accepted = changed(consumption_text("D_{a}V[>]"), *changes)
    assert stage_from_text(accepted).name == "t"
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed(consumption_text(term), *changes))
    assert (refused.value.rule, refused.value.address) == (
        "derivative-coordinate",
        "policy.InvEuler",
    )
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


def test_a_kernel_evaluates_its_lines_at_the_derivative_term_given_as_an_argument():
    stage = stage_from_text(consumption_text("D_{a}V[>]"))
    grid = stage.dcsn.builder.policy.primitives["grid:Aggregation"]
    assert grid.kernel.arguments == ("V≻", "a", "D_{a}V≻")
    # V≻ = 0, a = 1 and D_{a}V≻ = 4: c≻ = 4^(-1/2) = 0.5 and
    # m≻ = a + c≻ = 1.5
    assert grid.kernel.func.compiled(0.0, 1.0, 4.0) == (4.0**-0.5, 1 + 4.0**-0.5)


def test_a_derivative_of_a_value_the_header_does_not_list_is_refused_under_signature_complete():
    assert stage_from_text(consumption_text("D_{a}V[>]")).name == "t"
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(consumption_text("D_{m}V"))
    assert refused.value.rule == "signature-complete"


# a stage with no control whose decision builder states the derivative of its
# value as an expectation of a derivative term of the continuation value times
# a parameter, the form of the portfolio stages; the line states the
# derivative of the value that the block writes and has no unknown
DERIVATIVE_AS_AN_EXPECTATION = (
    "@stage: t\n"
    "R : ℝ₊₊\n"
    "θ : ℝ₊₊\n"
    "θ ~ LogNormal(0, 1)\n"
    "[id=arvl_to_dcsn, (k : ℝ₊) : !arvl -> (k_d : ℝ₊) : !dcsn] {\n    k_d = k\n}\n"
    "[id=dcsn_to_cntn, (k_d, θ) : !dcsn -> (m : ℝ₊₊) : !cntn] {\n    m = k_d*R + θ\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V        = E_{θ}(V[>])          :: [id=value]\n"
    "    D_{k_d}V = E_{θ}(D_{m}V[>]*R)   :: [id=marginal]\n}\n"
    "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n    V[<] = V\n}\n"
)


# a portfolio stage written as the portfolio stages of the applications are:
# the share ς is the control, the two shocks Ψ and θ are drawn on the edge
# from the decision perch to the continuation perch, and the derivative line
# of the decision builder integrates a derivative term of the continuation
# value over both
PORTFOLIO_SHARE = (
    "@stage: t\n"
    "R : ℝ₊₊\n"
    "Ψ : ℝ₊₊\n"
    "θ : ℝ₊₊\n"
    "Ψ ~ LogNormal(0, 1)\n"
    "θ ~ LogNormal(0, 1)\n"
    "[id=arvl_to_dcsn, (k : ℝ₊) : !arvl -> (k_d : ℝ₊) : !dcsn] {\n    k_d = k\n}\n"
    "[id=dcsn_to_cntn, (k_d, ς : !ctrl @ [0, 1], Ψ, θ) : !dcsn -> (m_next : ℝ₊₊) : !cntn] {\n"
    "    m_next = k_d*(ς*Ψ + (1 - ς)*R) + θ\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, ς) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V        = E_{Ψ,θ}(V[>])                                 :: [id=value]\n"
    "    D_{k_d}V = E_{Ψ,θ}(D_{m_next}V[>]*(ς*Ψ + (1 - ς)*R))   :: [id=marginal]\n}\n"
    "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n    V[<] = V\n}\n"
    "[id=policy, (V[>] : ℝ @ !vlu) : !cntn -> (ς : [0, 1] @ !ctrl) : !dcsn] {\n"
    "    ς = solve_{ς}(E_{Ψ,θ}(D_{m_next}V[>]*(Ψ - R)))   :: [id=foc]\n}\n"
)


# a methods file that types a quadrature at the operator head `E_Ψ_θ`, which
# names every expectation over Ψ and θ of the stage; each count of nodes is a
# declared setting, since the entry of a method writes no number
GAUSS_HERMITE_METHODS = {
    "text": "@methods: t\nn_Ψ_nodes : ℕ\nn_θ_nodes : ℕ\n"
    "E_Ψ_θ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)\n",
    "origin": "t.methods.bl",
}


@pytest.fixture(scope="module")
def stage_with_its_derivative_as_an_expectation():
    """The stage of `DERIVATIVE_AS_AN_EXPECTATION`."""
    return stage_from_text(DERIVATIVE_AS_AN_EXPECTATION)


@pytest.fixture(scope="module")
def portfolio_with_quadrature():
    """The stage of `PORTFOLIO_SHARE`, methodized by `GAUSS_HERMITE_METHODS`
    and settingized with seven nodes for each of its two shocks."""
    methodized = methodize(stage_from_text(PORTFOLIO_SHARE), GAUSS_HERMITE_METHODS)
    return configure(methodized, {"settings": {"n_Ψ_nodes": 7, "n_θ_nodes": 7}})


def evaluations_of_the_decision_builder(stage):
    """The rows of the Evaluations of the decision builder `cntn_to_dcsn` in
    the construction table of a stage."""
    return [
        row
        for row in construction_table(stage).primitive_rows
        if row.kind == "Evaluation" and row.builder == "cntn_to_dcsn"
    ]


@pytest.mark.parametrize(
    "stage_name, field, address, right_side, line",
    [
        pytest.param(
            "cons",
            "m_d",
            "cntn_to_dcsn.marginal",
            "𝑑𝑢(c)",
            "D_{m_d}(V) = 𝑑𝑢(c)",
            id="cons",
        ),
        pytest.param(
            "stage_with_its_derivative_as_an_expectation",
            "k_d",
            "cntn_to_dcsn.marginal",
            "E_{θ}(D_{m}V[>]*R)",
            "D_{k_d}(V) = E_{θ}(D_{m}V[>]*R)",
            id="an expectation of a derivative term times a parameter",
        ),
    ],
)
def test_the_evaluation_of_a_builder_records_its_derivative_line_as_a_stated_derivative(
    stage_name, field, address, right_side, line, request
):
    rows = evaluations_of_the_decision_builder(request.getfixturevalue(stage_name))
    assert [len(row.outputs) for row in rows] == [1]
    ((coordinate, term, recorded_at, source, _value),) = rows[0].derivatives
    assert (coordinate.field, recorded_at) == (field, address)
    # a bare variable name prints in parentheses, since the printer cannot
    # tell it from the name of a function; a marked variable prints bare,
    # `D_{m}V[>]`
    assert (to_source(term), source) == (right_side, line)


def test_the_kernel_of_a_derivative_line_evaluates_its_right_side_differentiating_nothing(cons):
    piece = kernel_of(cons, "marginal:Derivative:1")
    # the arguments of the piece are those that the right side `𝑑𝑢(c)` reads
    assert piece.arguments == ("c",)
    assert (piece.outputs, piece.parameters) == (("D_{m_d}V∼",), ("ρ",))
    # c = 0.5, then ρ = 2: 𝑑𝑢(c) = c^(-ρ) = 0.5^(-2)
    assert kernel_of(cons, "marginal:Derivative:1").func.compiled(0.5, 2.0) == 0.5 ** (-2.0)


@pytest.mark.parametrize(
    "stage_name, integrated",
    [
        pytest.param("cons", (), id="cons"),
        pytest.param("portfolio_with_quadrature", ("Ψ", "θ"), id="the portfolio stage"),
    ],
)
def test_the_piece_of_a_derivative_line_is_the_last_piece_of_the_kernels_of_its_builder(
    stage_name, integrated, request
):
    builder = request.getfixturevalue(stage_name).builder["cntn", "dcsn"]
    last = builder.kernels().pieces[-1]
    assert (last.key, last.integrated) == ("marginal:Derivative:1", integrated)


def test_a_quadrature_typed_at_an_operator_head_is_the_method_of_the_value_expectation(
    portfolio_with_quadrature,
):
    method = portfolio_with_quadrature.methods["E_Ψ_θ"]
    assert str(method) == "!gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)"
    builder = portfolio_with_quadrature.builder["cntn", "dcsn"]
    assert list(builder.primitives["value:Expectation:1"].methods) == ["E_Ψ_θ"]


def test_the_kernel_of_a_derivative_line_under_one_expectation_computes_its_integrand(
    portfolio_with_quadrature,
):
    piece = kernel_of(portfolio_with_quadrature, "marginal:Derivative:1")
    assert piece.arguments == ("ς", "Ψ", "θ", "D_{m_next}V≻")
    assert piece.integrated == ("Ψ", "θ")
    integrand = kernel_of(portfolio_with_quadrature, "marginal:Derivative:1").func.compiled
    # ς = 0.5, Ψ = 1.2, θ = 1 and D_{m_next}V≻ = 3, then R = 1.1: the
    # integrand is D_{m_next}V≻*(ς*Ψ + (1 - ς)*R)
    assert integrand(0.5, 1.2, 1.0, 3.0, 1.1) == pytest.approx(3.0 * (0.5 * 1.2 + 0.5 * 1.1))


# a consumption stage that declares no arrival perch, so that its decision
# perch is the first perch of the stage, and whose policy line reads a
# derivative of the continuation value, written `TERM`
CONSUMPTION_WITHOUT_AN_ARRIVAL_PERCH = (
    "@stage: cons\n"
    "ρ : (1, inf)\n"
    "𝑢(c : ℝ₊₊) := c^(1-ρ)/(1-ρ)\n"
    "𝑑𝑢 := D_{c}(𝑢)\n"
    "𝑑𝑢𝑖𝑛𝑣 := Inv(𝑑𝑢)\n"
    "[id=dcsn_to_cntn, (m : ℝ₊, c : ℝ₊₊ @ !ctrl) : !dcsn -> (a : ℝ₊) : !cntn] {\n"
    "    a = m - c\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = 𝑢(c) + V[>]\n}\n"
    "[id=policy, (V[>]) : !cntn -> (c) : !dcsn] {\n"
    "    c = 𝑑𝑢𝑖𝑛𝑣(TERM)\n}\n"
)


# a discounting stage that declares no arrival perch, whose decision value
# `V` is the value that a stage before it reads as `V[>]`
DISCOUNTING_WITHOUT_AN_ARRIVAL_PERCH = (
    "@stage: disc\n"
    "β : (0,1)\n"
    "[id=dcsn_to_cntn, (k : ℝ₊) : !dcsn -> (k_next : ℝ₊) : !cntn] {\n"
    "    k_next = k\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = β*V[>]\n}\n"
)


# a discounting stage that keeps its arrival block, `V[<] = V`, and states
# the derivative of its decision value: the stated derivative passes through
# the arrival builder, whose line is an identity of the value and whose law
# between the perches, `k_d = k`, is the identity in the coordinate
DISCOUNTING_STATING_ITS_DERIVATIVE = (
    "@stage: disc\n"
    "β : (0,1)\n"
    "𝑤(k : ℝ₊) := k^(-2)\n"
    "[id=arvl_to_dcsn, (k : ℝ₊) : !arvl -> (k_d : ℝ₊) : !dcsn] {\n"
    "    k_d = k\n}\n"
    "[id=dcsn_to_cntn, (k_d) : !dcsn -> (k_next : ℝ₊) : !cntn] {\n"
    "    k_next = k_d\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = β*V[>]\n"
    "    D_{k_d}V = β*𝑤(k_d)\n}\n"
    "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n"
    "    V[<] = V\n}\n"
)


def trellis_of_two_periods(
    order, term, representation=None, discounting=DISCOUNTING_WITHOUT_AN_ARRIVAL_PERCH
):
    """The trellis of two periods, each holding the consumption stage reading
    `term` and the discounting stage `discounting`, in the order `order`."""
    consumption = stage_from_text(
        CONSUMPTION_WITHOUT_AN_ARRIVAL_PERCH.replace("TERM", term), "cons.bl"
    )
    discounting_stage = stage_from_text(discounting, "disc.bl")
    if representation is not None:
        discounting_stage = methodize(
            discounting_stage,
            {
                "text": (
                    f"@methods: disc\ncntn_to_dcsn.evaluate.method : {representation}\n"
                    "k_min : ℝ\nk_max : ℝ\nn_k : ℕ\n"
                    "cntn_to_dcsn.evaluate.grid : !Cartesian(k=(k_min, k_max, n_k))\n"
                ),
                "origin": "disc.methods.bl",
            },
        )
    stages = {"cons": consumption, "disc": discounting_stage}
    within = {"cons.a": "disc.k"} if order[0] == "cons" else {"disc.k_next": "cons.m"}
    between = {"k_next": "m"} if order[0] == "cons" else {"a": "k"}
    period = {"stages": {key: stages[key] for key in order}, "connectors": [within]}
    return elaborate_trellis({"periods": [period, dict(period)], "inter_connectors": [between]})


@pytest.fixture(scope="module")
def two_period_trellis():
    """`two_period_trellis(order, term, ...)`: `trellis_of_two_periods(...)`,
    built once for each set of arguments and only queried by the tests."""
    return functools.cache(trellis_of_two_periods)


ORDERS = [
    pytest.param(("cons", "disc"), id="consumption first"),
    pytest.param(("disc", "cons"), id="discounting first"),
]


@pytest.mark.parametrize("order", ORDERS)
def test_every_route_of_the_trellis_of_two_periods_is_certified(order, two_period_trellis):
    routes = connection_report(two_period_trellis(order, "D_{a}V[>]")).routes
    assert routes
    assert [route.status for route in routes] == ["certified"] * len(routes)


@pytest.mark.parametrize("order", ORDERS)
def test_derivative_missing_reports_a_reading_of_a_derivative_no_later_stage_states_or_evaluates(
    order, two_period_trellis
):
    found = derivative_missing(two_period_trellis(order, "D_{a}V[>]"))
    assert [item.rule for item in found] == ["derivative-missing"]
    [item] = found
    # the line `V = β*V[>]` of the discounting stage passes the value through,
    # so the reading of the consumption stage of `periods[1]` passes to the
    # consumption stage of `periods[0]`, the terminal period, whose decision
    # value carries no derivative; the reading of `periods[0]` reads the
    # terminal data
    assert item.address == "periods[0].stages['cons']"
    phrases = ["stage 'cons'", "pass-through of disc", "`D_{a}V[>]`"]
    assert [phrase for phrase in phrases if phrase not in item.message] == []
    assert item.candidates == ("cons:function:dcsn:V", "m")
    # `!pchip` evaluates the first derivative of the value that it represents
    trellis_with_pchip = two_period_trellis(order, "D_{a}V[>]", representation="!pchip")
    assert derivative_missing(trellis_with_pchip) == ()
    # the derivative that the discounting stage states of its decision value
    # passes through its arrival builder
    trellis_stating_the_derivative = two_period_trellis(
        order, "D_{a}V[>]", discounting=DISCOUNTING_STATING_ITS_DERIVATIVE
    )
    assert derivative_missing(trellis_stating_the_derivative) == ()


@pytest.mark.parametrize("order", ORDERS)
def test_derivative_missing_reports_a_reading_of_a_second_derivative_that_linear_does_not_evaluate(
    order, two_period_trellis
):
    # the term is written `D_{a}(D_{a}V[>])`, since the grammar admits no
    # nested call after the subscript of a derivative on a variable
    term = "D_{a}(D_{a}V[>])"
    found = derivative_missing(two_period_trellis(order, term, representation="!Linear"))
    assert [item.rule for item in found] == ["derivative-missing"]
    [item] = found
    assert "`D_{a}D_{a}V[>]`" in item.message
    # the value of the discounting stage, represented by `!Linear`, evaluates
    # no second derivative and passes the requirement through to the
    # consumption stage of `periods[0]`, the terminal period, which is reported
    assert item.candidates == ("cons:function:dcsn:V", "m", "m")
    assert derivative_missing(two_period_trellis(order, term, representation="!pchip")) == ()


HOUSING_RENTING = ROOT / "applications/housing-renting/declaration/stages"


# the folder of the stage files that the tests keep as fixtures
FIXTURE_STAGES = ROOT / FIXTURES_FOLDER


# the methods file of the worker's consumption stage of the retirement-choice
# application
WORKER_CONS_METHODS = ROOT / WORKER_CONS_FILE.replace("worker_cons.bl", "methods.bl")


@pytest.fixture(scope="module")
def texts_to_change():
    """The texts of the stage files that the tests change, by the name of the
    file that each test gives its stage."""
    return {
        "keeper_cons.bl": (FIXTURE_STAGES / "keeper_cons_with_arrival.bl").read_text(
            encoding="utf-8"
        ),
        "keeper_saving.bl": (ROOT / SAVING_STAGE_FILES["keeper_saving"]).read_text(
            encoding="utf-8"
        ),
        "disc.bl": (FIXTURE_STAGES / "disc_with_arrival.bl").read_text(encoding="utf-8"),
        "renter_cons.bl": (HOUSING_RENTING / "renter_cons" / "renter_cons.bl").read_text(
            encoding="utf-8"
        ),
        "cons.bl": (FIXTURE_STAGES / "cons.bl").read_text(encoding="utf-8"),
        "cons_savings_iid.bl": corpus_text("cons_savings_iid"),
    }


@pytest.fixture(scope="module")
def keeper_cons(texts_to_change):
    """The stage of the keeper's consumption stage with its arrival block."""
    return stage_from_text(texts_to_change["keeper_cons.bl"], "keeper_cons.bl")


@pytest.fixture(scope="module")
def owner_cons(read_only_stage_from_file):
    """The stage of `owner_cons.bl` of the housing-renting application, whose
    value line reads the decision state `H_d`."""
    return read_only_stage_from_file(HOUSING_RENTING / "owner_cons" / "owner_cons.bl")


@pytest.fixture(scope="module")
def discounting_reading_no_value():
    """The discounting stage `DISC_WITH_K_NEXT_TEXT` whose value line `V = β`
    reads no value input."""
    return stage_from_text(
        changed(DISC_WITH_K_NEXT_TEXT, ("    V = β*V[>]\n", "    V = β\n")), "disc.bl"
    )


@pytest.fixture(scope="module")
def discounting_with_an_unread_value():
    """The discounting stage `DISC_WITH_K_NEXT_TEXT` whose value header also
    lists a value `W[>]` that no line reads."""
    header = "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn"
    listing = "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, W[>] : ℝ @ !vlu) : !cntn"
    return stage_from_text(changed(DISC_WITH_K_NEXT_TEXT, (header, listing)), "disc.bl")


@pytest.mark.parametrize(
    "stage_name, builder, printed",
    [
        pytest.param(
            "owner_cons",
            "cntn_to_dcsn",
            "in   𝑉≻ : (a_nxt_o : ℝ₊, H_nxt_o : ℝ₊, y_nxt_o : ℝ₊₊) → [−∞, ∞)\n"
            "out  𝑉∼ : (w_d : ℝ₊₊, H_d : ℝ₊, y_d : ℝ₊₊) → [−∞, ∞)",
            id="a value line that reads the decision state H_d",
        ),
        pytest.param(
            "cons_savings_iid",
            "cntn_to_dcsn",
            "in   𝑉≻ : (a : ℝ₊) → ℝ\nout  𝑉∼ : (w : ℝ₊) → ℝ",
            id="the decision builder of cons_savings_iid",
        ),
        pytest.param(
            "cons_savings_iid",
            "policy",
            "in   𝑉≻ : (a : ℝ₊) → ℝ\nout  𝑐∼(w) : 𝒫({c ∈ ((w : ℝ₊) → ℝ₊₊) | c(w) ∈ Γ(w)})",
            id="a policy whose maximization statement reads the value",
        ),
        pytest.param(
            "cons",
            "cntn_to_dcsn",
            "in   𝑉≻ : (a : Xa) → [−∞, ∞)\nout  𝑉∼ : (m_d : Xm) → [−∞, ∞)",
            id="the decision builder of cons",
        ),
        # the value `V = β` depends on no state, so its signature names the
        # state of its perch and says that the value is constant
        pytest.param(
            "discounting_reading_no_value",
            "cntn_to_dcsn",
            "in   𝑉≻ : (k_next : ℝ₊) → ℝ\nout  𝑉∼ : (a_d : ℝ₊) → ℝ,  constant",
            id="a value line that reads no value input",
        ),
    ],
)
def test_the_signature_of_a_backward_builder_lists_the_values_of_its_header_and_no_state(
    stage_name, builder, printed, request
):
    stage = request.getfixturevalue(stage_name)
    assert flat(str(stage.builder.bwd[builder].signature())) == flat(printed)


@pytest.mark.parametrize(
    "stage_name, expected",
    [
        pytest.param("cons_savings_iid", [], id="every listed value read"),
        pytest.param("discounting_reading_no_value", [], id="no listed value read"),
        pytest.param(
            "discounting_with_an_unread_value",
            [("unread-input", "cntn_to_dcsn", ("disc:cntn:W",))],
            id="one of two listed values unread",
        ),
    ],
)
def test_a_listed_value_that_no_line_reads_is_a_diagnostic_where_another_listed_value_is_read(
    stage_name, expected, request
):
    diagnostics = request.getfixturevalue(stage_name).diagnostics()["unread_inputs"]
    assert [(item.rule, item.address, item.candidates) for item in diagnostics] == expected


# the header of the block `cntn_to_dcsn` of `keeper_cons.bl`, its output side,
# and the value statement of that block
KEEPER_VALUE_HEADER = "(V[>] : ℝ @ !vlu, c) ->"


KEEPER_VALUE_OUTPUT = "(V : ℝ @ !vlu) : !dcsn"


KEEPER_VALUE_LINE = "    V = 𝑢(c, h_d) + β*V[>]                             :: [id=value]"


# the changes by which the block `cntn_to_dcsn` of `keeper_cons.bl` lists the
# decision state `h_d` on its output side and defines it in a line, of the id
# `alien`, which the test adds
CHANGES_TO_LIST_H_D_ON_THE_OUTPUT_SIDE = (
    (KEEPER_VALUE_OUTPUT, "(V : ℝ @ !vlu, h_d : ℝ₊₊ @ !state) : !dcsn"),
    (
        KEEPER_VALUE_LINE,
        "    h_d = 1                                         :: [id=alien]\n" + KEEPER_VALUE_LINE,
    ),
)


# the policy header of `renter_cons.bl`, and the value header of the
# discounting stage with its arrival block
RENTER_POLICY_HEADER = "[id=policy, (V[>] : [-inf, inf) @ !vlu) : !cntn ->"


DISCOUNTING_VALUE_HEADER = "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn ->"


# a backward header that lists a state: the file, each change applied to it,
# the address of the refusal, the phrases of its message and phrases that the
# message does not hold
LISTED_STATES = [
    pytest.param(
        "keeper_cons.bl",
        ((KEEPER_VALUE_HEADER, "(V[>] : ℝ @ !vlu, c, h_d : !dcsn) ->"),),
        "cntn_to_dcsn",
        [
            "lists h_d",
            "h_d is a state of the dcsn perch, the perch at which the block's output stands",
            "coordinate of the output function",
            "`(V[>] : ℝ @ !vlu, c) -> (V : ℝ @ !vlu) : !dcsn`",
        ],
        [],
        id="a state of the perch of the output",
    ),
    pytest.param(
        "keeper_cons.bl",
        ((KEEPER_VALUE_HEADER, "(V[>] : ℝ @ !vlu, c, h_nxt_kp : !cntn) ->"),),
        "cntn_to_dcsn",
        [
            "h_nxt_kp is a state of the cntn perch, the perch at which the block reads "
            "variables sent backward",
            "through the forward law of motion",
        ],
        ["h_nxt_kp is a state of the dcsn perch"],
        id="a state of the perch of the inputs",
    ),
    pytest.param(
        "keeper_cons.bl",
        CHANGES_TO_LIST_H_D_ON_THE_OUTPUT_SIDE,
        "cntn_to_dcsn",
        [
            "lists h_d on its output side",
            "Remove the state output, `(V[>] : ℝ @ !vlu, c) -> (V : ℝ @ !vlu) : !dcsn`",
        ],
        [],
        id="a state on the output side",
    ),
    pytest.param(
        "keeper_cons.bl",
        (*CHANGES_TO_LIST_H_D_ON_THE_OUTPUT_SIDE, (KEEPER_VALUE_HEADER, "() ->")),
        "cntn_to_dcsn",
        ["lists h_d on its output side"],
        [],
        id="a state on the output side of a header with no input",
    ),
    pytest.param(
        "renter_cons.bl",
        ((RENTER_POLICY_HEADER, "[id=policy, (V[>] : [-inf, inf) @ !vlu, S_d) ->"),),
        "policy",
        ["S_d is a state of the dcsn perch, the perch at which the block's output stands"],
        [],
        id="a policy header with no perch word",
    ),
    pytest.param(
        "disc.bl",
        ((DISCOUNTING_VALUE_HEADER, "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, a[>]) : !cntn ->"),),
        "cntn_to_dcsn",
        [
            "a[>] is a state of the cntn perch, the perch at which the block reads "
            "variables sent backward"
        ],
        [],
        id="the continuation state a[>]",
    ),
    pytest.param(
        "disc.bl",
        ((DISCOUNTING_VALUE_HEADER, "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, a[<]) : !cntn ->"),),
        "cntn_to_dcsn",
        ["a[<] is a state of the arvl perch, a perch the block neither stands at nor reads from"],
        [],
        id="the arrival state a[<]",
    ),
]


@pytest.mark.parametrize("origin, changes, address, phrases, absent", LISTED_STATES)
def test_a_state_listed_on_a_backward_header_is_refused_under_header_coordinate(
    origin, changes, address, phrases, absent, texts_to_change
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed(texts_to_change[origin], *changes), origin)
    assert (refused.value.rule, refused.value.address) == ("header-coordinate", address)
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []
    assert [phrase for phrase in absent if phrase in refused.value.message] == []


# a block whose line reads a variable that its header does not list: the
# file, the header as written and as changed, the address of the refusal, the
# phrases of its message, and states that the message does not name
UNLISTED_VARIABLE_READINGS = [
    pytest.param(
        "keeper_cons.bl",
        (KEEPER_VALUE_HEADER, "(c) ->"),
        "cntn_to_dcsn.value",
        [
            "reads V[>]",
            "the variables sent backward that its lines read",
            "`(c, V[>]) -> (V : ℝ @ !vlu) : !dcsn`",
        ],
        ["w_d", "h_d", "z_d"],
        id="a decision block that reads V[>]",
    ),
    pytest.param(
        "cons_savings_iid.bl",
        ("[id=policy, (V[>] : ℝ @ !vlu) : !cntn ->", "[id=policy, () : !cntn ->"),
        "policy.optimality",
        [
            "reads V[>]",
            "the variables sent backward that its lines read",
            "`(V[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn`",
        ],
        [],
        id="a policy block whose first line, a maximization statement, reads V[>]",
    ),
    pytest.param(
        "keeper_cons.bl",
        ("(w_d, h_d, z_d, c : ℝ₊₊ @ !ctrl) : !dcsn", "(w_d, h_d, c : ℝ₊₊ @ !ctrl) : !dcsn"),
        "dcsn_to_cntn.income_state",
        [
            "reads z_d",
            "every variable its lines read",
            "`(w_d, h_d, c : ℝ₊₊ @ !ctrl, z_d) : !dcsn -> ",
        ],
        [],
        id="a forward block that reads the state z_d",
    ),
]


@pytest.mark.parametrize("origin, change, address, phrases, absent", UNLISTED_VARIABLE_READINGS)
def test_a_variable_that_a_line_reads_and_its_header_does_not_list_is_refused_with_a_correction(
    origin, change, address, phrases, absent, texts_to_change
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed(texts_to_change[origin], change), origin)
    assert (refused.value.rule, refused.value.address) == ("signature-complete", address)
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []
    assert [state for state in absent if state in refused.value.message] == []


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(
            "V        = E_{Ψ,θ}(V[>]) + m_next                   :: [id=value]",
            id="beside the expectation",
        ),
        pytest.param(
            "V = E_{Ψ,θ}(V[>]) ⟂ m_next >= 0       :: [id=value]",
            id="in the bound of a slackness clause",
        ),
    ],
)
def test_a_continuation_state_read_outside_the_expectation_over_its_shocks_is_refused(line):
    value = "V        = E_{Ψ,θ}(V[>])                            :: [id=value]"
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed(corpus_text("port"), (value, line)), "port.bl")
    assert (refused.value.rule, refused.value.address) == ("shock-observed", "cntn_to_dcsn.value")
    phrases = ["mentions m_next", "E_{Ψ,θ}"]
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


# the value line of the arrival block of `keeper_cons.bl`, as written and as
# changed to read the continuation state `h_nxt_kp`
CHANGES_TO_READ_H_NXT_KP_IN_THE_ARRIVAL_BLOCK = (
    "V[<]    = V                                        :: [id=value]",
    "V[<]    = V + h_nxt_kp                             :: [id=value]",
)


# the forward block of `keeper_cons.bl` from the arrival perch to the
# decision perch, with the blank line after it
KEEPER_ARRIVAL_TO_DECISION = (
    "[id=arvl_to_dcsn, (w_kp : ℝ₊₊, h_kp : ℝ₊₊, z_kp : ℝ₊₊) : !arvl"
    " -> (w_d : ℝ₊₊, h_d : ℝ₊₊, z_d : ℝ₊₊) : !dcsn] {\n"
    "    w_d = w_kp\n"
    "    h_d = h_kp\n"
    "    z_d = z_kp\n"
    "}\n\n"
)


# the first-order condition of the policy block of `keeper_saving.bl`
SAVING_FIRST_ORDER_CONDITION = "𝑢_c(c) = β*D_{y_f_kp}V[>] ⟂ m_d - c >= 0"


# the maximization statement of the policy block of `keeper_saving.bl`, a
# documentation line marked `!doc`, made operative, for the two rows that
# replace the first-order condition by an inequality; an inequality defines
# no name, even where its left side is one state name
CHANGES_TO_MAKE_THE_ARGMAX_LINE_OPERATIVE = (":: [id=optimality, !doc]", ":: [id=optimality]")


# the consumption stage of the fixture folder with a policy block whose first
# line is an inequality on `a[>]`, where `a` is the continuation state of the
# law of motion: a backward inequality is read at the perch of its left side
# only where that side is a candidate of the policy, so this line is read at
# the decision perch
CHANGES_TO_WRITE_AN_INEQUALITY_ON_THE_CONTINUATION_STATE = (
    ("Γ(x : ℝ₊₊) := (0, x]\n", "Γ(x : ℝ₊₊) := (0, x]\n𝑑𝑢 := D_{c}(𝑢)\n𝑑𝑢𝑖𝑛𝑣 := Inv(𝑑𝑢)\n"),
    (
        "[id=policy, (V[>]) : !cntn -> (c) : !dcsn] {\n"
        "    c = argmax_{cp : Γ(m_d)}(𝑢(cp) + V[>]) :: [id=optimality]\n}",
        "[id=policy, (V[>]) : !cntn -> (c : ℝ₊₊ @ !ctrl) : !dcsn] {\n"
        "    a[>]   <= 𝑑𝑢𝑖𝑛𝑣(D_{a}V[>]) ⟂ a >= 0    :: [id=InvEuler]\n"
        "    m_d[>] = a + a[>]                    :: [id=grid]\n"
        "    c      = a[>]                        :: [id=identification]\n}",
    ),
)


# a backward line that reads a state of its input perch or of a later perch
# other than through the law of motion: the file, each change applied to it,
# the address of the refusal, the phrases of its message and phrases that the
# message does not hold; a line with the id `alien`, which the test adds,
# writes another name before the value statement
LATER_STATE_READINGS = [
    pytest.param(
        "keeper_cons.bl",
        (("V = 𝑢(c, h_d) + β*V[>]", "V = 𝑢(c, h_nxt_kp) + β*V[>]"),),
        "cntn_to_dcsn.value",
        [
            "mentions h_nxt_kp, a state of the cntn perch",
            "The forward block 'dcsn_to_cntn' defines it",
            "`h_nxt_kp = h_d`",
            "Write `h_d` in its place",
        ],
        [],
        id="the value line",
    ),
    pytest.param(
        "keeper_cons.bl",
        (
            (
                KEEPER_VALUE_LINE,
                "    V[<] = h_nxt_kp                              :: [id=alien]\n"
                + KEEPER_VALUE_LINE,
            ),
        ),
        "cntn_to_dcsn.alien",
        ["mentions h_nxt_kp, a state of the cntn perch", "`h_nxt_kp = h_d`"],
        [],
        id="a line that writes V[<]",
    ),
    pytest.param(
        "keeper_cons.bl",
        (
            (
                KEEPER_VALUE_LINE,
                "    local_a[<] = h_nxt_kp                        :: [id=alien]\n"
                + KEEPER_VALUE_LINE,
            ),
        ),
        "cntn_to_dcsn.alien",
        ["mentions h_nxt_kp, a state of the cntn perch", "`h_nxt_kp = h_d`"],
        [],
        id="a line that writes a local name marked for the arrival perch",
    ),
    pytest.param(
        "keeper_cons.bl",
        (
            (
                KEEPER_VALUE_LINE,
                "    local = h_nxt_kp                             :: [id=alien]\n"
                + KEEPER_VALUE_LINE,
            ),
        ),
        "cntn_to_dcsn.alien",
        ["mentions h_nxt_kp, a state of the cntn perch", "`h_nxt_kp = h_d`"],
        [],
        id="a line that writes a local name",
    ),
    pytest.param(
        "keeper_cons.bl",
        (
            (
                KEEPER_VALUE_LINE,
                "    local[>] = h_nxt_kp                           :: [id=alias]\n"
                "    V    = 𝑢(c, local[>]) + β*V[>]                :: [id=value]",
            ),
        ),
        "cntn_to_dcsn.alias",
        ["`h_nxt_kp = h_d`. Write `h_d` in its place"],
        [],
        id="a local name marked for the continuation perch",
    ),
    pytest.param(
        "keeper_cons.bl",
        (
            (KEEPER_VALUE_HEADER, "() ->"),
            (
                "V = 𝑢(c, h_d) + β*V[>]                             :: [id=value]",
                "V = h_nxt_kp                                       :: [id=value]",
            ),
        ),
        "cntn_to_dcsn.value",
        [
            "no input perch named in the block's header",
            "`h_nxt_kp = h_d`. Write `h_d` in its place",
        ],
        [],
        id="a value header that lists no input",
    ),
    pytest.param(
        "keeper_cons.bl",
        (CHANGES_TO_READ_H_NXT_KP_IN_THE_ARRIVAL_BLOCK,),
        "dcsn_to_arvl.value",
        [
            "a state of the cntn perch, a perch after the one the block reads its inputs at",
            "reached through 'arvl_to_dcsn' then 'dcsn_to_cntn'",
            "The forward block 'dcsn_to_cntn' defines it at keeper_cons.bl:23:5",
            "`h_nxt_kp = h_d`, whose right side is read in turn through the earlier blocks "
            "of the chain",
        ],
        [],
        id="the arrival value line, two perches before the state",
    ),
    pytest.param(
        "keeper_cons.bl",
        ((KEEPER_ARRIVAL_TO_DECISION, ""), CHANGES_TO_READ_H_NXT_KP_IN_THE_ARRIVAL_BLOCK),
        "dcsn_to_arvl.value",
        ["no forward block from arvl to dcsn", "supplies no arvl-perch expression for h_nxt_kp"],
        ["Write `h_d`"],
        id="the arrival value line with no forward block from the arrival perch",
    ),
    pytest.param(
        "keeper_cons.bl",
        (
            ("h_nxt_kp = h_d", "local_h = h_d\n    h_nxt_kp = local_h"),
            ("V = 𝑢(c, h_d) + β*V[>]", "V = 𝑢(c, h_nxt_kp) + β*V[>]"),
        ),
        "cntn_to_dcsn.value",
        ["`h_nxt_kp = local_h`", "Express it using names in scope at the dcsn perch"],
        ["Write `local_h`"],
        id="a law of motion that writes a local name of its forward block",
    ),
    pytest.param(
        "keeper_saving.bl",
        ((SAVING_FIRST_ORDER_CONDITION, "𝑢_c(c) + y_f_kp = β*D_{y_f_kp}V[>] ⟂ m_d - c >= 0"),),
        "policy.euler_financial",
        ["`y_f_kp = m_d - c`. Write `m_d - c` in its place"],
        [],
        id="the left side of a relation",
    ),
    pytest.param(
        "keeper_saving.bl",
        ((SAVING_FIRST_ORDER_CONDITION, "𝑢_c(c) = β*D_{y_f_kp}V[>] ⟂ y_f_kp >= 0"),),
        "policy.euler_financial",
        ["`y_f_kp = m_d - c`. Write `m_d - c` in its place"],
        [],
        id="the bound of the slackness clause",
    ),
    pytest.param(
        "keeper_saving.bl",
        ((SAVING_FIRST_ORDER_CONDITION, "𝑢_c(c) = β*D_{y_f_kp}V[>] ⟂ 0 <= c <= y_f_kp"),),
        "policy.euler_financial",
        ["`y_f_kp = m_d - c`. Write `m_d - c` in its place"],
        [],
        id="the upper of two bounds of the slackness clause",
    ),
    pytest.param(
        "keeper_saving.bl",
        (CHANGES_TO_MAKE_THE_ARGMAX_LINE_OPERATIVE, (SAVING_FIRST_ORDER_CONDITION, "y_f_kp >= 0")),
        "policy.euler_financial",
        ["`y_f_kp = m_d - c`"],
        [],
        id="an inequality whose left side is the state",
    ),
    pytest.param(
        "keeper_saving.bl",
        (
            CHANGES_TO_MAKE_THE_ARGMAX_LINE_OPERATIVE,
            (SAVING_FIRST_ORDER_CONDITION, "y_f_kp + 0 >= 0"),
        ),
        "policy.euler_financial",
        ["`y_f_kp = m_d - c`"],
        [],
        id="an inequality whose left side holds the state",
    ),
    pytest.param(
        "cons.bl",
        CHANGES_TO_WRITE_AN_INEQUALITY_ON_THE_CONTINUATION_STATE,
        "policy.InvEuler",
        ["`a = m_d - c`"],
        [],
        id="an inequality whose left side is the continuation state a[>]",
    ),
]


@pytest.mark.parametrize("origin, changes, address, phrases, absent", LATER_STATE_READINGS)
def test_a_backward_line_that_reads_a_later_state_directly_is_refused_under_input_perch_state(
    origin, changes, address, phrases, absent, texts_to_change
):
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(changed(texts_to_change[origin], *changes), origin)
    assert (refused.value.rule, refused.value.address) == ("input-perch-state", address)
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []
    assert [phrase for phrase in absent if phrase in refused.value.message] == []


# two lines written before the first-order condition of `keeper_saving.bl`:
# the candidate of the control and the grid of the decision state, each a
# continuation-marked name that a later line reads
SAVING_CANDIDATE_LINES = (
    "    c[>] = 𝑢_c(y_f_kp)                           :: [id=candidate]\n"
    "    m_d[>] = y_f_kp + c[>]                       :: [id=grid]\n"
)


# a line that writes the continuation state `y_f_kp` of `keeper_saving.bl` as
# if it were a candidate, and the first-order condition that reads it, in
# place of the first-order condition
SAVING_STATE_AS_A_CANDIDATE = (
    "    y_f_kp[>] = y_f_kp[>]                 :: [id=fake_candidate]\n"
    "    𝑢_c(c) = β*D_{y_f_kp}V[>] ⟂ y_f_kp[>] >= 0"
)


def test_a_policy_line_may_read_a_candidate_of_its_block_and_not_a_state_written_as_one(
    texts_to_change, read_only_stage_from_file
):
    first_order_condition = "    " + SAVING_FIRST_ORDER_CONDITION
    saving = texts_to_change["keeper_saving.bl"]
    with_candidate_lines = changed(
        saving, (first_order_condition, SAVING_CANDIDATE_LINES + first_order_condition)
    )
    assert stage_from_text(with_candidate_lines, "keeper_saving.bl").name == "keeper_saving"
    # the policy block of the methods file defines the candidates c[>], w[>]
    # and v[>], and its last line, `c = upper_env(w[>], c[>], v[>])`, reads
    # them
    worker = methodized_by(read_only_stage_from_file(ROOT / WORKER_CONS_FILE), WORKER_CONS_METHODS)
    assert worker.name == "worker_cons"
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(
            changed(saving, (first_order_condition, SAVING_STATE_AS_A_CANDIDATE)),
            "keeper_saving.bl",
        )
    assert (refused.value.rule, refused.value.address) == (
        "input-perch-state",
        "policy.fake_candidate",
    )
    assert "`y_f_kp = m_d - c`. Write `m_d - c` in its place" in refused.value.message


# a stage with a decision state w and a continuation state w[>], whose value
# line reads the decision state as `READ` writes it
TWO_STATES_OF_ONE_NAME = (
    "@stage: t\n"
    "[id=dcsn_to_cntn, (w : ℝ₊, c : !ctrl @ ℝ₊) : !dcsn -> (w[>] : ℝ) : !cntn] {\n"
    "    w[>] = w - c\n}\n"
    "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
    "    V = c + V[>] + 0*READ\n}\n"
)


@pytest.mark.parametrize(
    "read", [pytest.param("w", id="the bare name"), pytest.param("w[~]", id="the decision mark")]
)
def test_a_value_line_reads_the_decision_state_beside_a_continuation_state_of_its_name(read):
    stage = stage_from_text(TWO_STATES_OF_ONE_NAME.replace("READ", read), "t.bl")
    card = str(stage.builder["cntn_to_dcsn"].math)
    assert "𝑉∼(w) = 𝑐∼(w) + 𝑉≻(𝑔≻(w, 𝑐∼(w))) + 0 · w" in card


def test_a_value_line_that_names_a_state_of_two_perches_by_its_bare_name_is_refused(
    texts_to_change,
):
    value = "V  = β*V[>]                     :: [id=value]"
    mentioning = changed(
        texts_to_change["disc.bl"], (value, "V  = a + β*V[>]                 :: [id=value]")
    )
    with pytest.raises(ConstructionError) as refused:
        stage_from_text(mentioning, "disc.bl")
    assert (refused.value.rule, refused.value.address) == ("name-in-scope", "cntn_to_dcsn.value")
    phrases = [
        "mentions a, a state the stage places at 2 perches, arvl and cntn",
        "Write `a[<]` for the arvl state, `a[>]` for the cntn state",
    ]
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


def test_the_printed_backward_blocks_and_directions_of_keeper_cons_list_no_state(keeper_cons):
    assert inventory.directions(keeper_cons, "backward") == (
        "backward   ≺ V≺  ←  ∼ V∼  ←  ≻ V≻",
        "policy     ∼ c∼  ←  ≻ V≻",
    )
    blocks = [line for line in str(keeper_cons).splitlines() if line.strip().startswith("← ")]
    assert [flat(line) for line in blocks] == [
        flat("← cntn_to_dcsn   (V≻) : !cntn, at c∼ -> (V∼) : !dcsn"),
        flat("← dcsn_to_arvl   (V∼) : !dcsn -> (V≺) : !arvl"),
        flat("← policy         (V≻) : !cntn -> (c∼) : !dcsn"),
    ]
    assert not any("h_d" in line for line in blocks)
