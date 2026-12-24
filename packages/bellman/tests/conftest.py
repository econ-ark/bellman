"""The fixtures of the package's tests: the stages, trellises and sources that
the tests elaborate."""

import functools
import hashlib
import types

import pytest
from application_files import (
    ADJUSTER_CONS_WITH_EGM_LINES_FILE,
    BENHABIB_STAGE_FILE,
    BUFFER_STOCK_FILE,
    BUFFER_STOCK_METHODS,
    CONS_CALIBRATION,
    CONS_METHODS,
    CONS_SETTINGS,
    CONTROL_BRANCHING_STAGE_FILES,
    COPIED_FILES_FOLDER,
    CORPUS,
    DURABLES,
    PENSION,
    PERFECT_FORESIGHT_ALTERNATIVE_CALIBRATION,
    PERFECT_FORESIGHT_NEAR_LIMIT_GRID,
    PERFECT_FORESIGHT_RESOURCES,
    RETIRE_CHOICE_WITH_ARRIVAL,
    ROOT,
    SAVING_STAGE_FILES,
    SHOCK_BRANCHING_STAGE_FILES,
)
from shared_stage_fixtures import (
    bound_port_cons_trellis,
    buffer_stock,
    buffer_stock_without_derivative_lines,
    cache_folder,
    catalogue_entries,
    cons,
    cons_argmax,
    cons_argmax_text,
    cons_methodized,
    cons_methodized_without_calibration,
    cons_obs,
    cons_savings_iid,
    cons_sources,
    cons_with_egm_lines,
    cons_with_egm_lines_text,
    derived_parameter_stages,
    example_additions,
    example_shocks,
    ez_savings,
    grid_stage_with_one_addition,
    model_explorer_package,
    perfect_foresight,
    perfect_foresight_explicit,
    port,
    retiree_death,
    sa_savings,
    tenure,
    two_nodes_registry,
    worker_cons,
)
from stage_builders import (
    closed_form_check,
    origin_of,
    read_only_stage,
    stage_from_text,
)
from stage_texts import (
    BOUNDED,
    DISC_WITH_K_NEXT_TEXT,
    DURABLES_CANDIDATE_LINE,
    DURABLES_CLAUSE_LINE,
    EGM_STAGE,
    FIRST_ORDER_CONDITION_LINE,
    LOCATION_TEXT,
    PARENT_CHAIN_TEXT,
    SAVINGS_GRID_SETTINGS,
    TWO_STATE_IDENTITY,
    UNCHANGED,
    UNIFORM_ENDPOINTS_TEXT,
    buffer_stock_text,
    chain_text_with_law_of_epsilon,
    changed,
    cons_text_with_policy_lines,
    corpus_text,
    methods_addition,
    two_nodes_text_with_changes,
)
from two_sets import (
    pytest_addoption,
    pytest_collection_modifyitems,
    pytest_configure,
    pytest_configure_node,
    pytest_report_header,
)

from bellman.trellis import assemble_trellis, elaborate_trellis, load_recipe

# pytest finds the fixtures of shared_stage_fixtures.py, which the root
# tests/conftest.py also imports, and the hooks imported above by their names
# in this module; the list also tells the linter that the imports are used.
__all__ = [
    "bound_port_cons_trellis",
    "buffer_stock",
    "buffer_stock_without_derivative_lines",
    "cache_folder",
    "catalogue_entries",
    "cons",
    "cons_argmax",
    "cons_argmax_text",
    "cons_methodized",
    "cons_methodized_without_calibration",
    "cons_obs",
    "cons_savings_iid",
    "cons_sources",
    "cons_with_egm_lines",
    "cons_with_egm_lines_text",
    "derived_parameter_stages",
    "example_additions",
    "example_shocks",
    "ez_savings",
    "grid_stage_with_one_addition",
    "model_explorer_package",
    "perfect_foresight",
    "perfect_foresight_explicit",
    "port",
    "pytest_addoption",
    "pytest_collection_modifyitems",
    "pytest_configure",
    "pytest_configure_node",
    "pytest_report_header",
    "retiree_death",
    "sa_savings",
    "tenure",
    "two_nodes_registry",
    "worker_cons",
]


@pytest.fixture(scope="module")
def two_state_identity_stage():
    """The symbolic stage `two_fields`, whose arrival states are `a` and `b`
    and whose continuation states are `a` and `b`."""
    return stage_from_text(TWO_STATE_IDENTITY, "two_fields.bl")


@pytest.fixture(scope="module")
def identity_stage():
    """The symbolic stage `unchanged`, which carries `a` unchanged from its
    arrival perch to its continuation perch and discounts its value."""
    return stage_from_text(UNCHANGED, "unchanged.bl")


@pytest.fixture(scope="module")
def strictly_positive_identity_stage():
    """The symbolic stage `unchanged` with its state declared on ℝ₊₊ in place
    of ℝ₊."""
    return stage_from_text(UNCHANGED.replace("ℝ₊", "ℝ₊₊"), "positive.bl")


@pytest.fixture(scope="module")
def bounded_identity_stage():
    """The symbolic stage `bounded`, which carries `a` in the interval
    [a_min, ∞) from its arrival perch to its continuation perch."""
    return stage_from_text(BOUNDED, "bounded.bl")


@pytest.fixture(scope="module")
def disc_with_k_next():
    """The symbolic discounting stage `disc` of `DISC_WITH_K_NEXT_TEXT`, whose
    arrival state is `a` and whose continuation state is `k_next`."""
    return stage_from_text(DISC_WITH_K_NEXT_TEXT, "disc.bl")


@pytest.fixture(scope="module")
def pension_trellis_with_arrival_builders():
    """The pension trellis whose periods read their retirement choice from
    `RETIRE_CHOICE_WITH_ARRIVAL` and have no mapping of `y_f` and `y_p`."""
    syntactic = load_recipe(PENSION, "spec.yml")
    text = RETIRE_CHOICE_WITH_ARRIVAL.read_text(encoding="utf-8")
    for period in syntactic["periods"]:
        record = period["stages"]["retire_choice"]
        record["stage"] = {"text": text, "origin": "retire_choice_with_arrival.bl"}
        record["provenance"] = {
            **record["provenance"],
            "origin": "retire_choice_with_arrival.bl",
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        }
        # without this mapping the trellis joins the retirement choice's
        # arrival states to the worker's continuation states of the same names
        period["connectors"] = [
            mapping
            for mapping in period["connectors"]
            if mapping != {"y_f": "y_f_d", "y_p": "y_p_d"}
        ] or [{}]
    return elaborate_trellis(syntactic)


@pytest.fixture(scope="module")
def pension_trellis_text():
    """The text of the pension model's trellis file."""
    return (PENSION / "trellis.yml").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def view_of(model_explorer_package):
    """`view_of(stage)`: the view in Model Explorer of a stage that the tests
    read and do not change, made once for the module."""
    from bellman.stage import to_model_explorer

    return functools.cache(to_model_explorer)


@pytest.fixture(scope="session")
def cons_kt_text():
    """The text of the consumption stage `cons_kt`, whose operative policy line
    is `FIRST_ORDER_CONDITION_LINE` and whose maximization is marked `!doc`."""
    # the first spelling of the Kuhn–Tucker condition as a line of its own, in
    # section 4.1 of the public page docs/Bellman-Sym/10-constraints.md
    return cons_text_with_policy_lines("cons_kt", FIRST_ORDER_CONDITION_LINE)


@pytest.fixture(scope="session")
def cons_kt(cons_kt_text):
    """The symbolic stage `cons_kt` of the text `cons_kt_text`."""
    # the origin written for the stage names no file
    return stage_from_text(
        cons_kt_text, "applications/portfolio-choice/declaration/stages/cons_kt/cons_kt.bl"
    )


@pytest.fixture(scope="session")
def adjuster_cons_with_egm_lines():
    """The symbolic stage of `ADJUSTER_CONS_WITH_EGM_LINES_FILE`, the
    adjuster's consumption stage of the durables model with two controls."""
    return read_only_stage(ADJUSTER_CONS_WITH_EGM_LINES_FILE)


@pytest.fixture(scope="session")
def adjuster_cons_with_clause_on_candidate_line():
    """The adjuster's consumption stage of the durables model with the clause
    `⟂ a_nxt_adj >= 0` on its inverse Euler line."""
    path = ADJUSTER_CONS_WITH_EGM_LINES_FILE
    text = (ROOT / path).read_text(encoding="utf-8")
    return stage_from_text(changed(text, (DURABLES_CANDIDATE_LINE, DURABLES_CLAUSE_LINE)), path)


@pytest.fixture(scope="module")
def read_only_stage_from_text():
    """`read_only_stage_from_text(text)`, or with an origin: the symbolic stage
    of `text`, elaborated once; a layering step returns a new stage version."""
    return functools.cache(stage_from_text)


@pytest.fixture(scope="module")
def location_stage(read_only_stage_from_text):
    """The symbolic location stage, read from `read_only_stage_from_text`."""
    return read_only_stage_from_text(LOCATION_TEXT)


@pytest.fixture(scope="session")
def benhabib_stage():
    """The symbolic stage of the stage file of the model of Benhabib, Bisin and
    Luo (2019), which `read_only_stage` gives."""
    return read_only_stage(BENHABIB_STAGE_FILE)


@pytest.fixture(scope="module")
def buffer_stock_file_text():
    """The text of the buffer-stock stage file, which `buffer_stock_text()` of
    stage_texts.py returns."""
    return buffer_stock_text()


# The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
# with the state k, the control c in [0, 1], the shocks y and z, each drawn
# from N(0, 1), and two nodes in its block `cntn_to_dcsn`, each an
# expectation over y and z.
@pytest.fixture(scope="module")
def two_nodes_stage():
    """The two-node stage `two_nodes` of `bellman.refusal_examples` as written,
    whose shocks y and z each have the law N(0, 1)."""
    return stage_from_text(two_nodes_text_with_changes())


@pytest.fixture(scope="module")
def uniform_text():
    """The two-node stage text with `y ~ Uniform(a_y, b_y)`, the constant
    `UNIFORM_ENDPOINTS_TEXT` of stage_texts.py."""
    return UNIFORM_ENDPOINTS_TEXT


@pytest.fixture(scope="module")
def two_nodes_trellis(two_nodes_registry):
    """The trellis that `assemble_trellis` gives for the recipe `spec.yml` of
    the two-node registry, made once for the module."""
    from bellman.trellis import assemble_trellis

    return assemble_trellis(two_nodes_registry, "spec.yml")


@pytest.fixture(scope="module")
def two_nodes_recipe(two_nodes_registry):
    """The syntactic trellis of the two-node registry's recipe, with no slot
    bound: three periods, the terminal one with its own calibration file."""
    return load_recipe(two_nodes_registry, "spec.yml")


@pytest.fixture(scope="module")
def extreme_value_chain():
    """The chain stage with ε ~ TypeIExtremeValue(0, 1) on I_J."""
    return stage_from_text(chain_text_with_law_of_epsilon("TypeIExtremeValue(0, 1)"), "chain.bl")


@pytest.fixture(scope="module")
def tuple_argument_chain():
    """The chain stage with ε ~ LogNormal((0, 1), 1) on I_J, whose tuple
    argument makes the law no scalar law."""
    return stage_from_text(chain_text_with_law_of_epsilon("LogNormal((0, 1), 1)"), "chain.bl")


@pytest.fixture(scope="module")
def parent_chain():
    """The stage of `PARENT_CHAIN_TEXT`."""
    return stage_from_text(PARENT_CHAIN_TEXT, "chain.bl")


@pytest.fixture(scope="module")
def cons_portfolio():
    """The stage `cons` of the folder `ConsPortfolio`, a copy of a stage file
    kept with the tests, whose shock Adjust has a `Bernoulli` distribution."""
    path = f"{COPIED_FILES_FOLDER}/ConsPortfolio/cons.bl"
    return stage_from_text((ROOT / path).read_text(encoding="utf-8"), path)


@pytest.fixture(scope="module")
def cons_obs_file_text():
    """The text of `cons_obs.bl`, whose policy block declares the multiplier
    μ[>], in the portfolio application, `applications/portfolio-choice`."""
    return corpus_text("cons_obs")


@pytest.fixture(scope="module")
def egm_stage_with_savings_grid_settings(stage_with_one_addition):
    """`EGM_STAGE` read with the methods file `SAVINGS_GRID_SETTINGS`, which
    declares the seven settings of its two grids and values none of them."""
    return stage_with_one_addition(EGM_STAGE, SAVINGS_GRID_SETTINGS)


@pytest.fixture(scope="module")
def port_with_one_node_count(port):
    """`port` with a quadrature at its expectation whose node counts of the
    two shocks both name the setting `nodes`."""
    from bellman.stage.binding_verbs import methodize

    return methodize(
        port,
        methods_addition(
            "port", "nodes : ℕ", "E_Ψ_θ.method : !gauss_hermite(n_Ψ=nodes, n_θ=nodes)"
        ),
    )


@pytest.fixture(scope="module")
def one_period_cons_trellis(cons):
    """A trellis of one period, with no registry, that holds the consumption
    stage `cons` under the key `consumption`."""
    from bellman.trellis import accrete

    return accrete(
        {"periods": [], "inter_connectors": []},
        {"stages": {"consumption": cons}, "connectors": []},
    )


@pytest.fixture(scope="session")
def worker_saving():
    """The symbolic stage `worker_saving` of the pension model."""
    return read_only_stage(SAVING_STAGE_FILES["worker_saving"])


@pytest.fixture(scope="session")
def retiree_saving():
    """The symbolic stage `retiree_saving` of the pension model."""
    return read_only_stage(SAVING_STAGE_FILES["retiree_saving"])


@pytest.fixture(scope="session")
def keeper_saving():
    """The symbolic stage `keeper_saving` of the housing model with frictions
    of Dobrescu and Shanker (2024)."""
    return read_only_stage(SAVING_STAGE_FILES["keeper_saving"])


@pytest.fixture(scope="session")
def adjuster_saving():
    """The symbolic stage `adjuster_saving` of the housing model with
    frictions."""
    return read_only_stage(SAVING_STAGE_FILES["adjuster_saving"])


@pytest.fixture(scope="session")
def ret_choice():
    """The symbolic branching stage `ret_choice` of the model of Iskhakov,
    Jørgensen, Rust and Schjerning (2017), whose branches a control selects."""
    return read_only_stage(CONTROL_BRANCHING_STAGE_FILES["ret_choice"])


@pytest.fixture(scope="session")
def house_choice():
    """The symbolic stage `house_choice` of the housing model with frictions,
    a branching stage whose branches a control selects."""
    return read_only_stage(CONTROL_BRANCHING_STAGE_FILES["house_choice"])


@pytest.fixture(scope="session")
def young_choice():
    """The symbolic stage `young_choice` of the model of Cagetti and De Nardi
    (2006), a branching stage whose branches a control selects."""
    return read_only_stage(CONTROL_BRANCHING_STAGE_FILES["young_choice"])


@pytest.fixture(scope="session")
def old_choice():
    """The symbolic stage `old_choice` of the model of Cagetti and De Nardi
    (2006), a branching stage whose branches a control selects."""
    return read_only_stage(CONTROL_BRANCHING_STAGE_FILES["old_choice"])


@pytest.fixture(scope="session")
def worker_ageing():
    """The symbolic stage `worker_ageing` of the model of Cagetti and De Nardi
    (2006), a branching stage whose branches a shock selects."""
    return read_only_stage(SHOCK_BRANCHING_STAGE_FILES["worker_ageing"])


@pytest.fixture(scope="session")
def entrepreneur_death():
    """The symbolic stage `entrepreneur_death` of the model of Cagetti and De
    Nardi (2006), a branching stage whose branches a shock selects."""
    return read_only_stage(SHOCK_BRANCHING_STAGE_FILES["entrepreneur_death"])


@pytest.fixture(scope="session")
def entrepreneur_ageing():
    """The symbolic stage `entrepreneur_ageing` of the model of Cagetti and De
    Nardi (2006), a branching stage whose branches a shock selects."""
    return read_only_stage(SHOCK_BRANCHING_STAGE_FILES["entrepreneur_ageing"])


@pytest.fixture(scope="session")
def fecundity():
    """The symbolic stage `fecundity` of the childbearing model of de la Croix
    and Pommeret (2021), a branching stage whose branches a shock selects."""
    return read_only_stage(SHOCK_BRANCHING_STAGE_FILES["fecundity"])


# The stage versions of `cons` follow the order of the layering steps:
# parameterization, then methodization, then settingization. Each fixture
# takes its steps from the stage of the fixture `cons`, which stays symbolic,
# since a layering step returns a new stage version.
@pytest.fixture(scope="session")
def cons_calibrated(cons):
    """The stage of the fixture `cons`, calibrated by `CONS_CALIBRATION`."""
    from bellman.stage.binding_verbs import calibrate

    return calibrate(cons, CONS_CALIBRATION)


@pytest.fixture(scope="session")
def cons_specified(cons):
    """The stage of the fixture `cons`, calibrated by `CONS_CALIBRATION`,
    methodized by `CONS_METHODS` and specified by `CONS_SETTINGS`."""
    from bellman.stage.binding_verbs import calibrate, configure, methodize

    return configure(methodize(calibrate(cons, CONS_CALIBRATION), CONS_METHODS), CONS_SETTINGS)


@pytest.fixture(scope="session")
def buffer_stock_methodized():
    """The buffer-stock stage of the fixture `buffer_stock`, methodized by its
    methods file `BUFFER_STOCK_METHODS`."""
    from bellman.stage.binding_verbs import methodize

    # the stage that the fixture `buffer_stock` also gives, read from
    # read_only_stage, since a module that defines a fixture `buffer_stock` of
    # its own would give that one to this fixture, and pytest refuses a fixture
    # of module scope to a fixture of the session
    return methodize(read_only_stage(BUFFER_STOCK_FILE), ROOT / BUFFER_STOCK_METHODS)


@pytest.fixture(scope="session")
def encoding_validator():
    """A validator of the JSON schema of a stage's encoding, the schema itself
    checked first."""
    import json
    from importlib.resources import files

    from jsonschema import Draft202012Validator

    schema = json.loads(
        files("bellman.display").joinpath("stage-encoding-2.8.schema.json").read_text()
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@pytest.fixture(scope="session")
def parsed_source():
    """`parsed_source(path)`: the parsed term of a stage file with the
    positions of its source, read once for each path."""
    from bellman.syntax.lower import parse_with_spans

    @functools.cache
    def read(path):
        return parse_with_spans((ROOT / path).read_text(encoding="utf-8"), origin_of(path))

    return read


@pytest.fixture(scope="session")
def read_only_stage_from_file():
    """`read_only_stage_from_file(path)`: the stage of a stage file that
    `read_only_stage` gives, which a test reads or binds and never supplies."""
    return read_only_stage


@pytest.fixture(scope="session")
def corpus_path():
    """`corpus_path(name)`: the path of the stage file of the corpus stage
    `name`."""
    return lambda name: ROOT / CORPUS[name]


@pytest.fixture(scope="session")
def stage_with_one_addition():
    """`stage_with_one_addition(text, addition)`: the stage of the stage text
    `text`, with the addition `addition` read into it."""
    from bellman.stage import elaborate_stage

    return lambda text, addition: elaborate_stage(
        {
            "stage": {"text": text, "origin": "t.bl"},
            "calibration": {},
            "settings": {},
            "methods": [{"text": addition, "origin": "methods.bl"}],
        }
    )


@pytest.fixture(scope="session")
def durables_trellis():
    """The life-cycle trellis of the durables model, its 51 periods elaborated
    once from the recipe `spec.yml`, which the tests read and do not bind."""
    return elaborate_trellis(load_recipe(DURABLES, "spec.yml"))


@pytest.fixture(scope="session")
def assembled_durables_trellis():
    """The trellis of the durables model that `assemble_trellis` makes of the
    recipe `spec.yml`, bound once, which the tests read and do not bind."""
    return assemble_trellis(DURABLES, "spec.yml")


@pytest.fixture(scope="session")
def perfect_foresight_solutions():
    """The solutions of the perfect-foresight application that several tests
    compare, each computed once, as a record whose fields the comments name."""
    import numpy as np

    check = closed_form_check()
    closed = check.closed_form_stage()
    resources = np.linspace(*PERFECT_FORESIGHT_RESOURCES)
    alternative = {"calibration": PERFECT_FORESIGHT_ALTERNATIVE_CALIBRATION}
    limit = closed.par["L_lim"].value
    lower, upper, count = PERFECT_FORESIGHT_NEAR_LIMIT_GRID
    near = check.gridded_stage(count, limit + lower, limit + upper)
    return types.SimpleNamespace(
        # the numerical module of the application
        check=check,
        # the closed-form stage at the baseline calibration of the
        # application, β = 1/1.04, ρ = 2, R = 1.04 and Γ = 1.02
        closed=closed,
        # the closed-form stage at the second calibration
        alternative=check.closed_form_stage(alternative),
        # the levels of resources of the comparisons
        resources=resources,
        # by the number of levels of savings, the comparison of the gridded
        # solution, which the application's function `gridded_route`
        # computes, with the closed form on grids of 5, 50 and 500 levels of
        # savings from -40 to 60, at the baseline calibration
        comparisons={n: check.comparison(n, -40.0, 60.0, resources) for n in (5, 50, 500)},
        # the same comparison on a grid of 50 levels of savings from -33 to
        # 60, at the second calibration
        alternative_comparison=check.comparison(
            50, -33.0, 60.0, resources, calibration=alternative
        ),
        # the gridded stage whose grid of savings starts just above the
        # natural borrowing limit
        near=near,
    )


@pytest.fixture(scope="session")
def perfect_foresight_near_route(perfect_foresight_solutions):
    """The gridded solution of the perfect-foresight stage whose grid of
    savings starts just above the natural borrowing limit, computed once."""
    # a fixture of its own, so that a refusal of that grid stops the tests that
    # read this solution and no other test
    solutions = perfect_foresight_solutions
    return solutions.check.gridded_route(solutions.near)
