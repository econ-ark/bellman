"""The address of a variable of a stage, read at its perch, `stage.cntn["V"]`,
or at the stage by the name that the stage file writes, `stage["V[>]"]`; the
refusal of a key that names no variable; the note `.describes` of an address;
and the readings `.func`, `.var`, `.dist` and `.d["a"]` of an address: what
each prints, the object supplied under it, and the partial derivatives that
`.d` reads from the lines of a stage."""

import numpy as np
import pytest
from application_files import (
    BENHABIB_STAGE_FILE,
    BUFFER_STOCK_BASELINE_CALIBRATION,
    BUFFER_STOCK_SETTINGS,
    DURABLES,
    LIFE_CYCLE_CONSUMPTION_FILE,
    LIFE_CYCLE_DRAW_FILE,
    LIFE_CYCLE_MORTALITY_FILE,
    PORTFOLIO,
    ROOT,
    stage_file_id,
)
from skips import require_package
from snapshot.record import ELABORATED_FILES
from stage_builders import methodized_by
from stage_texts import (
    CONSUMPTION,
    FUNCTION_VALUE,
    LINEAR_EVALUATION,
    PENSION_WITH_SUPPLIED_TABLE,
    SECOND_VARIABLE,
    THRICE,
    TWICE,
    TWO_STATE_GRID_STAGE,
    UNCHANGED,
)
from two_sets import one_row_by_default

from bellman.refusals import ConstructionError
from bellman.stage import PopulationSample, elaborate_text, make_sem_ontology
from bellman.stage.objects import variable_names
from bellman.syntax.lower import parse_with_spans


@pytest.mark.parametrize(
    ("key", "perch", "name"),
    [
        pytest.param("V[<]", "arvl", "V", id="the arrival value"),
        pytest.param("V", "dcsn", "V", id="the decision value"),
        pytest.param("V[>]", "cntn", "V", id="the continuation value"),
        pytest.param("h_min[>]", "cntn", "h_min", id="a constant at continuation"),
        pytest.param("k", "arvl", "k", id="a state written at arrival"),
        pytest.param("a", "cntn", "a", id="a state written at continuation without a mark"),
    ],
)
def test_a_name_as_the_stage_file_writes_it_reads_the_address_of_the_read_at_its_perch(
    buffer_stock, key, perch, name
):
    # equal addresses are of one type and one version, so every reading of
    # the two is the same
    assert buffer_stock[key] == getattr(buffer_stock, perch)[name]


@pytest.mark.parametrize(
    ("stage_file", "perch"),
    [
        pytest.param(
            LIFE_CYCLE_MORTALITY_FILE, "cntn", id="typed at continuation and kept at two perches"
        ),
        pytest.param(
            LIFE_CYCLE_CONSUMPTION_FILE, "dcsn", id="typed at decision and kept at arrival"
        ),
        pytest.param(BENHABIB_STAGE_FILE, "dcsn", id="typed at decision beside the input age[>]"),
    ],
)
def test_a_name_without_a_mark_reads_at_the_perch_where_the_file_types_it(
    read_only_stage_from_file, stage_file, perch
):
    stage = read_only_stage_from_file(stage_file)
    assert stage["age"] == getattr(stage, perch)["age"]


@pytest.mark.parametrize(
    ("text", "perch"),
    [
        pytest.param(TWICE, "dcsn", id="typed at arrival and at decision"),
        pytest.param(
            THRICE, "arvl", id="typed at arrival, kept at decision, typed at continuation"
        ),
    ],
)
def test_a_name_typed_at_two_perches_reads_the_decision_variable_where_the_file_types_it(
    text, perch
):
    stage = elaborate_text(text, "two_perches.bl")
    assert stage["a"] == getattr(stage, perch)["a"]


def test_a_name_written_at_arrival_and_with_the_mark_of_continuation_reads_two_variables(
    read_only_stage_from_file,
):
    # disc.bl writes a at arrival and a[>] at continuation
    stage = read_only_stage_from_file(PORTFOLIO / "stages/disc/disc.bl")
    assert stage["a"] == stage.arvl["a"]
    assert stage["a[>]"] == stage.cntn["a"]


def test_the_candidate_control_of_the_endogenous_grid_method_is_read_at_continuation(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized
    assert stage["c[>]"] == stage.cntn["c"]
    assert stage["c[>]"] != stage["c[~]"]


@pytest.mark.parametrize(
    ("key", "refusal"),
    [
        pytest.param(
            "c[<]",
            "'c[<]' names no variable at arrival; 'c' is read at decision as stage[\"c\"]",
            id="a mark of a perch without the variable",
        ),
        pytest.param(
            "ψ",
            "'ψ' names no variable at a perch; 'ψ' is a shock, which stands at an edge "
            "and not at a perch, and is read at the forward builder that draws it, "
            'stage.builder["arvl_to_dcsn"].shocks["ψ"]',
            id="a shock",
        ),
        pytest.param(
            "β",
            "'β' names no variable at a perch; 'β' is a parameter, read at stage.par[\"β\"]",
            id="a parameter",
        ),
        pytest.param("zz", "'zz' names no variable at a perch", id="an undeclared name"),
        pytest.param(5, "5 names no variable at a perch", id="a key that is no string"),
    ],
)
def test_a_key_that_names_no_variable_at_a_perch_is_refused_with_the_read_of_its_name(
    buffer_stock, key, refusal
):
    with pytest.raises(KeyError) as refused:
        buffer_stock[key]
    assert refused.value.args[0] == (
        f"stage 'buffer_stock': {refusal}; stage.variables() lists every declared name"
    )


def test_a_stage_without_text_reads_a_header_listed_auxiliary_variable_without_its_mark():
    # the header lists h at continuation alone
    text = (
        CONSUMPTION.replace("(W[>] : ℝ @ !vlu, c)", "(W[>] : ℝ @ !vlu, h[>] : ℝ @ !aux, c)")
        .replace("W = c + W[>]/2", "W = c + W[>]/2 + h[>]")
        .replace("[id=policy, (W[>])", "[id=policy, (W[>], h[>])")
        .replace("cp + W[>]/2", "cp + W[>]/2 + h[>]")
    )
    stage = make_sem_ontology(parse_with_spans(text).term, None)
    assert stage["h"] == stage.cntn["h"]


def test_a_name_written_at_arrival_and_continuation_and_not_at_decision_is_refused():
    # the text writes the state a at arrival and at continuation, and a_d at
    # decision
    stage = elaborate_text(UNCHANGED, "unchanged.bl")
    with pytest.raises(KeyError) as refused:
        stage["a"]
    assert refused.value.args[0] == (
        "stage 'unchanged': 'a' names a variable at arrival and continuation and none at "
        'decision; each is read by its name with the mark of its perch, stage["a[<]"], '
        'stage["a[>]"]; stage.variables() lists every declared name'
    )


def test_a_name_that_the_stage_writes_with_a_mark_alone_is_refused_without_its_mark(
    read_only_stage_from_file,
):
    # the policy block of cons_obs.bl defines the multiplier μ[>], which no
    # header lists
    stage = read_only_stage_from_file(PORTFOLIO / "stages/cons_obs/cons_obs.bl")
    with pytest.raises(KeyError) as refused:
        stage["μ"]
    assert refused.value.args[0] == (
        "stage 'cons_obs': 'μ' names no variable, since the stage writes this name with a "
        'mark alone; it is read at continuation as stage["μ[>]"]; '
        "stage.variables() lists every declared name"
    )


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_variable_at_a_perch_is_read_at_the_stage_by_its_name_with_the_mark_of_its_perch(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    marks = {"arvl": "[<]", "dcsn": "[~]", "cntn": "[>]"}
    at_perches = [identity for identity in stage.variables() if identity.perch in marks]
    unequal = [
        identity
        for identity in at_perches
        if stage[identity.field + marks[identity.perch]]
        != getattr(stage, identity.perch)[identity.field]
    ]
    assert at_perches and unequal == []


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_every_name_that_an_application_stage_writes_is_read_at_the_stage(
    read_only_stage_from_file, stage_file
):
    stage = read_only_stage_from_file(stage_file)
    names = variable_names(stage)
    assert names
    assert [name for name, named in names.items() if stage[name].identity not in named] == []


def test_a_variable_describes_the_note_of_the_line_that_declares_its_name_and_no_record_changes(
    read_only_stage_from_file,
):
    # the buffer-stock stage with the natural borrowing constraint, whose file
    # writes the note of each shock on the line of its law; the line of the
    # set of ξ is given a note here, and the added lines write a note in each
    # of the four spellings and none for m
    origin = "applications/buffer-stock/declaration/stages/natural/natural.bl"
    added = (
        'c : ℝ₊₊ :: ["consumption"]',
        'V : !vlu :: ["value of the household", ""]',
        '(h_min) :: ["minimum human wealth"]',
        '(k, a) :: ["assets", "normalized"]',
    )
    text = (ROOT / origin).read_text(encoding="utf-8")
    text = text.replace("\nξ : ℝ₊\n", '\nξ : ℝ₊ :: ["transitory income"]\n')
    stage = elaborate_text(text + "\n" + "\n".join(added) + "\n", origin)
    assert stage["c"].describes == "consumption"
    # one note at every perch, the entry that holds no text left out
    assert {stage[key].describes for key in ("V[<]", "V", "V[>]")} == {"value of the household"}
    assert stage.arvl["h_min"].describes == "minimum human wealth"
    assert {stage[key].describes for key in ("k", "a")} == {"assets; normalized"}
    # a shock takes the note of the line of its set and, without one, that of
    # the line of its law
    shocks = stage.builder["arvl_to_dcsn"].shocks
    assert shocks["ξ"].describes == "transitory income"
    assert shocks["ψ"].describes == "permanent shock, E[ψ] = 1"
    assert stage["m"].describes == ""
    without = read_only_stage_from_file(origin)
    assert {key: held.record for key, held in stage.definitions.items()} == {
        key: held.record for key, held in without.definitions.items()
    }


def test_a_key_at_a_perch_may_carry_the_mark_of_that_perch_and_not_of_another(buffer_stock):
    for mark, perch in (("[>]", "cntn"), ("[~]", "dcsn"), ("[<]", "arvl")):
        node = getattr(buffer_stock, perch)
        assert node["h_min" + mark] == node["h_min"]
        assert node["h_min"].identity.perch == perch
    with pytest.raises(KeyError, match=r'stage\.arvl\["h_min"\]'):
        buffer_stock.cntn["h_min[<]"]


def test_an_address_reads_its_population_variable_and_representing_function(buffer_stock):
    value = buffer_stock.cntn["V"]
    assert value.var.identity == value.identity
    assert value.var.name == value.name
    (coordinate,) = value.args
    assert coordinate == buffer_stock.cntn["a"]
    assert value.func.math == buffer_stock.builder["cntn", "dcsn"].signature().inputs[0]


@pytest.mark.parametrize(
    ("perch", "name", "items"),
    [
        pytest.param("arvl", "k", ("var", "dist"), id="a state"),
        pytest.param("dcsn", "c", ("var", "func", "args"), id="the control"),
        pytest.param("cntn", "V", ("var", "func", "args", "d"), id="a value"),
        pytest.param("cntn", "h_min", ("var", "func", "args"), id="a constant"),
    ],
)
def test_a_variable_lists_the_items_of_its_role(buffer_stock, perch, name, items):
    assert tuple(getattr(buffer_stock, perch)[name].list()) == items


@pytest.mark.parametrize(
    ("perch", "name", "printed"),
    [
        pytest.param("cntn", "V", "V≻ : ℝ @ !vlu @ !cntn", id="a value"),
        pytest.param("cntn", "h_min", "h_min≻ : ℝ₊ @ !aux @ !cnst @ !cntn", id="a constant"),
        pytest.param("dcsn", "V", "V∼ : ℝ @ !vlu @ !dcsn", id="a value at decision"),
        pytest.param(
            "arvl", "h_min", "h_min≺ : ℝ₊ @ !aux @ !cnst @ !arvl", id="a constant at arrival"
        ),
        pytest.param("arvl", "k", "k≺ : Xa @ !state @ !arvl", id="a state of a named set"),
        pytest.param("dcsn", "c", "c∼ : ℝ₊₊ @ !ctrl @ !dcsn", id="a control"),
    ],
)
def test_a_declaration_prints_its_name_declared_set_role_and_perch_and_no_set_of_names(
    buffer_stock, perch, name, printed
):
    assert str(getattr(buffer_stock, perch)[name].math) == printed


def test_the_population_variable_has_the_sort_var_of_its_initial_wire_and_prints_one_line(
    buffer_stock,
):
    value = buffer_stock.cntn["V"]
    sort = value.var.sort
    assert (str(sort.identity), sort.kind) == ("buffer_stock:var:cntn:V", "var")
    assert (sort.perch, sort.role, sort.domain) == (value.sort.perch, "value", value.sort.domain)
    assert str(value.var.math) == "V≻ : Ω → ℝ,  known at the continuation perch"


def test_disp_gives_the_italic_symbol_of_a_function_and_the_roman_symbol_of_a_variable(
    buffer_stock,
):
    sympy = require_package("sympy", extra="symbolic")
    value = buffer_stock.cntn["V"]
    function, variable = value.func.disp, value.var.disp
    assert (str(function), str(variable)) == (r"V_{\succ}", r"\mathrm{V}_{\succ}")
    assert (function.sympy, variable.sympy) == (sympy.Function("V_succ"), sympy.Symbol("V_succ"))


def test_the_sympy_form_of_the_continuation_value_is_its_function_applied_to_savings(
    buffer_stock,
):
    sympy = require_package("sympy", extra="symbolic")
    assert buffer_stock.cntn["V"].func.math.sympy == sympy.Function("V_succ")(sympy.Symbol("a"))


def test_a_required_derivative_prints_its_condition_in_words(buffer_stock_methodized):
    stage = buffer_stock_methodized
    condition = stage.cntn["V"].d["a"].math
    assert " ".join(str(condition).split()) == (
        "continuation-input: A line reads the derivative D_{a}𝑉≻ of the continuation input "
        "𝑉≻ in a, and no line states it, so it is supplied with the input. [required]"
    )
    assert condition.named_identities == (stage.cntn["V"].identity, stage.cntn["a"].identity)


def test_an_auxiliary_variable_that_depends_on_the_state_has_no_derivative_reading():
    text = SECOND_VARIABLE.replace("ℝ @ !vlu, B : ℝ @ !vlu", "ℝ @ !vlu, B : ℝ @ !aux").replace(
        "B[<] : ℝ @ !vlu", "B[<] : ℝ @ !aux"
    )
    text = text.replace("W = c + W[>]/2", "W = c + W[>]/2\n    B = c/2")
    auxiliary = elaborate_text(text, "consumption.bl").dcsn["B"]
    assert str(auxiliary.func.math).startswith("𝐵∼ : (m : ℝ) → ℝ")
    assert "d" not in auxiliary.list()
    with pytest.raises(AttributeError, match="B has no value derivative coordinates"):
        _ = auxiliary.d


def test_the_candidate_control_of_the_endogenous_grid_method_has_no_derivative_reading(
    buffer_stock_methodized,
):
    with pytest.raises(AttributeError, match="c has no value derivative coordinates"):
        _ = buffer_stock_methodized["c[>]"].d


def test_the_print_of_a_function_shows_each_retained_rule_under_its_signature(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized
    assert str(stage.cntn["c"].func.math).splitlines() == [
        "𝑐≻ : (a : Xa) → ℝ₊₊",
        "𝑐≻(a) = (β · D_{a}𝑉≻(a))^(−1/ρ)",
    ]
    # the supplied continuation value has no retained rule
    assert str(stage.cntn["V"].func.math) == "𝑉≻ : (a : Xa) → ℝ"


def test_the_latex_of_a_constant_a_measure_and_an_authored_derivative_is_its_written_form(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized
    # written from the stage file and its methods file, with the spaces that
    # the package writes and TeX ignores: the subscript min is upright, the
    # constant is typed on the state of its perch, the words of a measure are
    # text, and the envelope line is D_m V = 𝑑𝑢(c)
    constant = r"h_{\mathrm{min}\,\succ} : (a : Xa) \to  \mathbb{R}_{+}, \text{constant}"
    assert stage.cntn["h_min"].func.math.latex == constant
    assert stage.cntn["a"].dist.math.latex == r"\mu _{a\,\succ} : \text{finite measure on } Xa"
    assert stage.dcsn["V"].d["m"].math.latex == r"D_{m}V_{\sim}(m) = du(c_{\sim}(m))"


def test_the_law_of_the_one_state_of_a_perch_is_the_measure_of_the_perch(buffer_stock):
    savings = buffer_stock.cntn["a"]
    measure = savings.dist
    assert measure.coordinates == (savings.identity,)
    assert str(measure.math).splitlines() == ["μ_a≻ : finite measure on Xa", "μ_a≻ = μ≻"]
    # the rule of the push-forward stands at the law of the perch
    assert str(buffer_stock.cntn.dist.math).splitlines()[1].startswith("μ≻(B) = μ∼(")


def test_the_law_of_a_perch_is_the_joint_measure_of_its_states_and_a_state_reads_its_marginal(
    read_only_stage_from_file,
):
    # the stage `draw` of the life-cycle application, whose continuation
    # states are z_3 in Z and a_3 in Xa
    stage = read_only_stage_from_file(ROOT / LIFE_CYCLE_DRAW_FILE)
    assert str(stage.cntn.dist.math).splitlines()[0] == "μ≻ : finite measure on Z × Xa"
    assert str(stage.cntn["a_3"].dist.math).splitlines() == [
        "μ_{a_3}≻ : finite measure on Xa",
        "μ_{a_3}≻(B) = μ≻({z_3, a_3 ∈ Z × Xa | a_3 ∈ B})",
    ]


def test_the_listing_of_a_perch_holds_each_variable_with_its_role_and_the_shocks_drawn_before(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized
    assert str(stage.cntn.list()).splitlines() == [
        "a       state",
        "V       value      never supplied",
        "h_min   auxiliary  never supplied",
        "c       auxiliary  never supplied",
        "m       auxiliary  never supplied",
        "shocks drawn before this perch: ψ, ξ",
    ]


def test_func_supplied_returns_the_object_supplied_under_a_function_or_a_derivative(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized.bind(BUFFER_STOCK_BASELINE_CALIBRATION)
    stage = stage.bind(ROOT / BUFFER_STOCK_SETTINGS)
    value = stage.cntn["V"]
    with pytest.raises(ConstructionError) as refused:
        value.func.supplied
    assert refused.value.address == 'stage.cntn["V"].func.supplied'
    function, derivative = (lambda a: 0 * a), (lambda a: 1 + 0 * a)
    stage.supply({value.func: function, value.d["a"].func: derivative})
    assert value.func.supplied is function
    assert value.d["a"].func.supplied is derivative


# a stage text with a constant at continuation, the file it is read as, the
# name of the constant and the object supplied for it
SUPPLIED_CONSTANTS = [
    (FUNCTION_VALUE, "consumption.bl", "f", lambda c: c * c + 1),
    (PENSION_WITH_SUPPLIED_TABLE, "pension.bl", "Y_tab", np.array([5.0, 8.0])),
]


@pytest.mark.parametrize(
    "row", one_row_by_default(SUPPLIED_CONSTANTS), ids=["a function", "a table"]
)
def test_a_supplied_constant_is_answered_by_its_function_called_with_no_argument(row):
    text, origin, name, supplied = row
    stage = methodized_by(elaborate_text(text, origin), LINEAR_EVALUATION).bind({}).bind({})
    function = stage.cntn[name].func
    stage.supply({function: supplied})
    assert function() is supplied
    with pytest.raises(TypeError, match="takes no state arguments"):
        function(2)


def test_a_sample_supplied_under_the_variable_of_a_shock_is_read_back_at_its_builder(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized.bind(BUFFER_STOCK_BASELINE_CALIBRATION)
    stage = stage.bind(ROOT / BUFFER_STOCK_SETTINGS)
    sample = PopulationSample(np.array([1.0, 1.1]), ("first", "second"), 0, (0.5, 0.5))
    stage.supply({stage.builder["arvl_to_dcsn"].shocks["ψ"].var: sample})
    assert stage.builder["arvl_to_dcsn"].shocks["ψ"].val.num is sample


def test_two_addresses_of_one_name_are_equal_and_each_reading_answers_its_own_verbs_alone(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized
    value = stage.dcsn["V"]
    assert value == stage.dcsn["V"] and hash(value) == hash(stage.dcsn["V"])
    verbs = {
        value.func: {"sort", "name", "math", "denote", "disp", "__call__"},
        value.var: {"sort", "name", "math", "denote", "disp"},
        stage.dcsn["m"].dist: {"sort", "name", "math", "denote", "disp"},
        value.d["m"]: {"name", "math", "denote", "disp", "func", "d"},
        value.d["m"].func: {"name", "math", "__call__"},
    }
    every = set().union(*verbs.values()) | {"val", "num", "var", "dist", "args", "list"}
    for reading, answered in verbs.items():
        assert {verb for verb in every if hasattr(reading, verb)} == answered


def test_a_derivative_of_a_derivative_is_the_second_derivative_and_is_called_through_func_alone(
    buffer_stock_methodized,
):
    stage = buffer_stock_methodized.bind(BUFFER_STOCK_BASELINE_CALIBRATION)
    stage = stage.bind(ROOT / BUFFER_STOCK_SETTINGS)
    first = stage.dcsn["V"].d["m"]
    second = first.d["m"]
    resources = stage.dcsn["m"].identity
    assert (first.coordinates, second.coordinates) == ((resources,), (resources, resources))
    assert second.name == "D_{m}D_{m}𝑉∼"
    stage.supply({first.func: lambda m: 2 * m, second.func: lambda m: 2 + 0 * m})
    assert (first.func(3.0), second.func(3.0)) == (6.0, 2.0)
    assert not callable(second)


def test_a_derivative_in_a_name_that_is_no_coordinate_is_refused_with_the_coordinates_of_the_value(
    buffer_stock,
):
    with pytest.raises(KeyError, match="'zz' is no coordinate of 𝑉≻, whose coordinates are a"):
        buffer_stock.cntn["V"].d["zz"]


def test_the_envelope_rule_differentiates_the_value_at_the_policy_argument(buffer_stock):
    sympy = require_package("sympy", extra="symbolic")

    # the stage file writes the envelope line D_{m}V = 𝑑𝑢(c)
    rule = buffer_stock.dcsn["V"].d["m"].math.sympy
    m = sympy.Symbol("m")
    assert rule.lhs.doit() == sympy.Derivative(sympy.Function("V_sim")(m), m)
    assert rule.rhs.free_symbols == {m}


def test_bequest_partials_read_the_decision_value_at_terminal_wealth(read_only_stage_from_file):
    sympy = require_package("sympy", extra="symbolic")

    path = DURABLES / "stages/bequest"
    stage = methodized_by(read_only_stage_from_file(path / "bequest.bl"), path / "methods.bl")
    a, h, x, R, R_H, delta = sympy.symbols("a_bq h_bq x R R_H δ")
    wealth = R * a + R_H * (1 - delta) * h
    # the decision value, whose SymPy name carries the suffix of its perch
    value = sympy.Function("V_sim")
    quadratic = sympy.Lambda(x, x**2)
    for coordinate, slope in (("a_bq", R), ("h_bq", R_H * (1 - delta))):
        rule = stage.arvl["V"].d[coordinate].math.sympy
        marginal = rule.rhs.subs(value, quadratic).doit()
        assert sympy.simplify(marginal - 2 * wealth * slope) == 0


def test_two_partials_of_a_value_with_equal_coordinate_domains_select_different_arguments():
    sympy = require_package("sympy", extra="symbolic")

    from bellman.stage.term_operations import reduced
    from bellman.syntax import terms as T
    from bellman.typing import typed_expressions as S
    from bellman.typing.symbolic import expression

    text = (
        TWO_STATE_GRID_STAGE.replace("@stage: grids", "@stage: D")
        .replace("(a : ℝ₊", "(a : ℝ")
        .replace(
            "V = 𝑢(c) + V[>]",
            "V = 𝑢(c) + V[>]\n    D_{m}V = D_{a}V[>]\n    D_{z}V = D_{z_n}V[>]",
        )
    )
    stage = elaborate_text(text, "grids.bl")
    rules = [stage.dcsn["V"].d[name].math for name in ("m", "z")]
    a, z = sympy.symbols("a z")
    value = sympy.Function("V_succ")
    quadratic = sympy.Lambda((a, z), a**2 + 3 * z**2)
    # the partials of a² + 3z² at (3, 3) are 2·3 in a and 6·3 in z
    partials = [rule.sympy.rhs.subs(value, quadratic).doit() for rule in rules]
    assert [p.subs({symbol: 3 for symbol in p.free_symbols}) for p in partials] == [6, 18]
    # The partial applied at the point and reduced has no form in the public
    # namespaces, so the reduction and its conversion to SymPy are imported
    # from their modules.
    point = T.Tuple((T.Number(3), T.Number(3)))
    terms = [
        reduced(S.Apply(rule.statement.right.function, (point,)), beta=True) for rule in rules
    ]
    assert [expression(term).subs(value, quadratic).doit() for term in terms] == [6, 18]
