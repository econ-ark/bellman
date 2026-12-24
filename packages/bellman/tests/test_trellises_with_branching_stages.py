"""Trellises with branching stages: the trellises of four applications and of
the childbearing model of de la Croix and Pommeret (2021), elaborated whole
with their joins; the cards of two stages of the childbearing model against
its example page; the three periods of the model of Cagetti and De Nardi
(2006), which this file calls the Cagetti–De Nardi model afterwards, with each
entrepreneur stage replaced by a stand-in; and periods of one branching stage
placed by hand."""

import copy
import hashlib
import shutil
from collections import Counter

import pytest
import yaml
from application_files import (
    BRANCHING_EXAMPLES_FOLDER,
    COPIED_FILES_FOLDER,
    DURABLES,
    HOUSING,
    PENSION,
    RETIREMENT,
    ROOT,
)
from printed_text import (
    card_section_lines,
    card_shown_on_the_page,
    differing_card_sections,
    flat,
    operations_entries,
)
from stage_texts import changed
from two_sets import ASSEMBLED_DURABLES_GROUP

from bellman.factory.trellis import positions
from bellman.period import computable_together, period_joins
from bellman.stage import elaborate_stage, load_stage
from bellman.trellis import (
    accrete,
    assemble_trellis,
    calibrate_trellis,
    configure_trellis,
    elaborate_trellis,
    inter_period_joins,
    load_recipe,
    methodize_trellis,
)

CHILDBEARING_EXAMPLE = BRANCHING_EXAMPLES_FOLDER / "examples/de-la-croix-pommeret-2021/expected.md"


# the registry of the Cagetti–De Nardi model; the package refuses its two
# entrepreneur stages, which the tests replace by stand-ins of their own
CAGETTI_DE_NARDI_REGISTRY = BRANCHING_EXAMPLES_FOLDER / "examples/cagetti-denardi-2006/registry"


# the registry of the childbearing model of de la Croix and Pommeret (2021)
CHILDBEARING = ROOT / COPIED_FILES_FOLDER / "de-la-croix-pommeret-2021"


def arrow(join):
    """A join written `stage:variable → stage:variable`."""
    return f"{join['from'][0]}:{join['from'][1]} → {join['to'][0]}:{join['to'][1]}"


# the joins within each period other than the terminal period, in each
# registry: the branches of tenure and of house_choice join the decision
# states of the stages they enter, which declare no arrival perch
DURABLES_WITHIN = [
    "tenure:h_kp → keeper_cons:h_d",
    "tenure:w_adj → adjuster_cons:m",
    "tenure:w_kp → keeper_cons:w_d",
    "tenure:z_adj → adjuster_cons:z_d",
    "tenure:z_kp → keeper_cons:z_d",
]


RETIREMENT_WITHIN = ["ret_choice:a_r → retiree_cons:a_ret", "ret_choice:a_w → worker_cons:a_w"]


PENSION_WITHIN = ["worker_saving:y_f → retire_choice:y_f", "worker_saving:y_p → retire_choice:y_p"]


HOUSING_WITHIN = [
    "house_choice:h_kp → keeper_saving:h_d",
    "house_choice:w_adj → adjuster_saving:m",
    "house_choice:w_kp → keeper_saving:m_d",
]


CHILDBEARING_WITHIN = [
    "attempt:a_try → fecundity:a_fec",
    "attempt:age_try → fecundity:age_fec",
    "cons_wait:age_c → attempt:age_att",
    "cons_wait:b_wait → attempt:a_att",
    "fecundity:a_chl → cons_childless:a_childless",
    "fecundity:a_mth → cons_mother:a_mother",
]


# for each registry: the number of periods and of stage occurrences; the joins,
# the outputs and the layers of the terminal period; the joins, the outputs and
# the layers of each period other than the terminal period; and the
# inter-period joins of each pair of periods
REGISTRIES = [
    pytest.param(
        "assembled_durables_trellis",
        dict(
            n=51,
            occurrences=154,
            terminal=sorted(
                [
                    f"{stage}:{letter}_nxt_{suffix} → bequest:{letter}_bq"
                    for stage, suffix in (("adjuster_cons", "adj"), ("keeper_cons", "kp"))
                    for letter in "ahz"
                ]
            )
            + DURABLES_WITHIN,
            terminal_outputs=[],
            layers=[["tenure"], ["adjuster_cons", "keeper_cons"], ["bequest"]],
            within=DURABLES_WITHIN,
            outputs=[
                "adjuster_cons:a_nxt_adj",
                "adjuster_cons:h_nxt_adj",
                "adjuster_cons:z_nxt_adj",
                "keeper_cons:a_nxt_kp",
                "keeper_cons:h_nxt_kp",
                "keeper_cons:z_nxt_kp",
            ],
            later=[["tenure"], ["adjuster_cons", "keeper_cons"]],
            inter=[
                f"{stage}:{letter}_nxt_{suffix} → tenure:{letter}"
                for stage, suffix in (("keeper_cons", "kp"), ("adjuster_cons", "adj"))
                for letter in "ahz"
            ],
        ),
        id="durables",
        marks=pytest.mark.xdist_group(ASSEMBLED_DURABLES_GROUP),
    ),
    pytest.param(
        "housing_frictions_trellis",
        dict(
            n=60,
            occurrences=181,
            terminal=sorted(
                [
                    f"{stage}:y_{letter}_{suffix} → terminal:y_{letter}_T"
                    for stage, suffix in (("adjuster_saving", "adj"), ("keeper_saving", "kp"))
                    for letter in "fh"
                ]
                + HOUSING_WITHIN
            ),
            terminal_outputs=[],
            layers=[["house_choice"], ["adjuster_saving", "keeper_saving"], ["terminal"]],
            within=HOUSING_WITHIN,
            outputs=[
                "adjuster_saving:y_f_adj",
                "adjuster_saving:y_h_adj",
                "keeper_saving:y_f_kp",
                "keeper_saving:y_h_kp",
            ],
            later=[["house_choice"], ["adjuster_saving", "keeper_saving"]],
            inter=[
                "keeper_saving:y_f_kp → house_choice:y_f",
                "keeper_saving:y_h_kp → house_choice:y_h",
                "adjuster_saving:y_f_adj → house_choice:y_f",
                "adjuster_saving:y_h_adj → house_choice:y_h",
            ],
        ),
        id="housing-frictions",
    ),
    pytest.param(
        "childbearing_trellis",
        dict(
            n=36,
            occurrences=183,
            terminal=sorted(
                CHILDBEARING_WITHIN
                + [
                    "attempt:a_next → terminal_wait:a_tw",
                    "attempt:age_next → terminal_wait:age_tw",
                    "cons_childless:b_childless → terminal_childless:a_tc",
                    "cons_mother:b_mother → terminal_mother:a_tm",
                ]
            ),
            # the outputs of the terminal period, the boundary data of its
            # three terminal stages
            terminal_outputs=[
                ("terminal_childless", "b_tc"),
                ("terminal_mother", "b_tm"),
                ("terminal_wait", "age_twc"),
                ("terminal_wait", "b_tw"),
            ],
            layers=[
                ["cons_wait"],
                ["attempt"],
                ["fecundity", "terminal_wait"],
                ["cons_childless", "cons_mother"],
                ["terminal_childless", "terminal_mother"],
            ],
            within=CHILDBEARING_WITHIN,
            outputs=[
                "attempt:a_next",
                "attempt:age_next",
                "cons_childless:b_childless",
                "cons_mother:b_mother",
            ],
            later=[["cons_wait"], ["attempt"], ["fecundity"], ["cons_childless", "cons_mother"]],
            inter=[
                "attempt:a_next → cons_wait:a_wait",
                "attempt:age_next → cons_wait:age",
                "cons_mother:b_mother → cons_mother:a_mother",
                "cons_childless:b_childless → cons_childless:a_childless",
            ],
        ),
        id="childbearing",
    ),
    pytest.param(
        "retirement_choice_trellis",
        dict(
            n=20,
            occurrences=61,
            terminal=RETIREMENT_WITHIN
            + ["retiree_cons:b_ret → bequest:a_bq", "worker_cons:b → bequest:a_bq"],
            terminal_outputs=[],
            layers=[["ret_choice"], ["retiree_cons", "worker_cons"], ["bequest"]],
            within=RETIREMENT_WITHIN,
            outputs=["retiree_cons:b_ret", "worker_cons:b"],
            later=[["ret_choice"], ["retiree_cons", "worker_cons"]],
            inter=["worker_cons:b → ret_choice:a", "retiree_cons:b_ret → retiree_cons:a_ret"],
        ),
        id="retirement-choice",
    ),
    pytest.param(
        "pension_trellis",
        dict(
            n=15,
            occurrences=46,
            terminal=[
                f"retire_choice:y_{letter}_{suffix} → terminal:y_{letter}_T"
                for letter, suffix in (("f", "rt"), ("f", "wk"), ("p", "rt"), ("p", "wk"))
            ]
            + [
                "retiree_saving:y_f_ret → terminal:y_f_T",
                "retiree_saving:y_p_ret → terminal:y_p_T",
            ]
            + PENSION_WITHIN,
            terminal_outputs=[],
            layers=[["retiree_saving", "worker_saving"], ["retire_choice"], ["terminal"]],
            within=PENSION_WITHIN,
            outputs=[
                "retire_choice:y_f_rt",
                "retire_choice:y_f_wk",
                "retire_choice:y_p_rt",
                "retire_choice:y_p_wk",
                "retiree_saving:y_f_ret",
                "retiree_saving:y_p_ret",
            ],
            later=[["retiree_saving", "worker_saving"], ["retire_choice"]],
            inter=[
                "retire_choice:y_f_wk → worker_saving:y_f_w",
                "retire_choice:y_p_wk → worker_saving:y_p_w",
                "retire_choice:y_f_rt → retiree_saving:y_f_r",
                "retire_choice:y_p_rt → retiree_saving:y_p_r",
                "retiree_saving:y_f_ret → retiree_saving:y_f_r",
                "retiree_saving:y_p_ret → retiree_saving:y_p_r",
            ],
        ),
        id="pension-retirement",
    ),
]


# the rows of `REGISTRIES` for the two tests of the joins within a period, in
# which the row of the pension registry is a strict expected failure
PENSION_JOINS_FAILURE = pytest.mark.xfail(
    strict=True,
    reason="The test expects each period of `pension-retirement` to join the variables y_f "
    "and y_p of `worker_saving` to the variables y_f and y_p of `retire_choice`. Today each "
    "period joins them to the variables y_f_d and y_p_d of `retire_choice`.",
)


REGISTRIES_WITH_THE_KNOWN_FAILURE = [
    pytest.param(*row.values, id=row.id, marks=PENSION_JOINS_FAILURE)
    if row.id == "pension-retirement"
    else row
    for row in REGISTRIES
]


# the placeholder values of the `$fill` of the pension registry: values inside
# the declared sets, which are no calibration of the model
PENSION_FILL = {
    "calibration": {
        "β": 0.9,
        "ρ": 2.0,
        "r_f": 0.02,
        "r_p": 0.03,
        "χ_s": 0.1,
        "μ_w": 0.0,
        "σ_w": 0.1,
        "w_R": 0.5,
    }
}


@pytest.fixture(scope="module")
def retirement_choice_trellis():
    """The trellis of the retirement-choice application of 20 periods, its
    recipe elaborated, then calibrated and methodized."""
    syntactic = load_recipe(RETIREMENT, "spec.yml")
    return methodize_trellis(calibrate_trellis(elaborate_trellis(syntactic), syntactic), syntactic)


@pytest.fixture(scope="module")
def pension_trellis():
    """The trellis of the pension application of 15 periods, as
    `assemble_trellis` makes it with `PENSION_FILL`."""
    return assemble_trellis(PENSION, "spec.yml", fill=PENSION_FILL)


@pytest.fixture(scope="module")
def housing_frictions_trellis():
    """The trellis of the housing frictions application of 60 periods, as
    `assemble_trellis` makes it."""
    return assemble_trellis(HOUSING, "spec.yml")


@pytest.fixture(scope="module")
def childbearing_trellis():
    """The trellis of the childbearing model of 36 periods, as
    `assemble_trellis` makes it with `CHILDBEARING_FILL`."""
    return assemble_trellis(CHILDBEARING, "spec.yml", fill=CHILDBEARING_FILL)


@pytest.mark.complete_set
def test_the_worker_of_the_retirement_registry_names_handlers_for_its_policy_parts(
    retirement_choice_trellis,
):
    worker_cons_stage = retirement_choice_trellis["periods"][0]["stages"]["worker_cons"]
    assert worker_cons_stage.methods["policy"].word == "!egm"
    assert worker_cons_stage.methods["policy"].handler is None
    assert tuple(worker_cons_stage.builder["policy"].handlers()) == (
        {"task": "policy.InvEuler", "handler": "asva:make_egm_1d"},
        {"task": "policy.endoggrid", "handler": "asva:make_egm_1d"},
        {"task": "policy.cand_value", "handler": "asva:make_egm_1d"},
        {"task": "policy.upper_env", "handler": "dcsmm:EGM_UE"},
    )


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES)
def test_a_registry_elaborates_to_its_periods_inter_period_mappings_and_stage_occurrences(
    trellis_name, expected, request
):
    trellis = request.getfixturevalue(trellis_name)
    counts = len(trellis["periods"]), len(trellis["inter_connectors"]), len(positions(trellis))
    assert counts == (expected["n"], expected["n"] - 1, expected["occurrences"])


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES_WITH_THE_KNOWN_FAILURE)
def test_the_terminal_period_of_a_registry_joins_its_stages(trellis_name, expected, request):
    terminal_joins = period_joins(request.getfixturevalue(trellis_name)["periods"][0])
    assert [arrow(join) for join in terminal_joins["joins"]] == expected["terminal"]


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES)
def test_the_terminal_period_of_a_registry_leaves_its_outputs(trellis_name, expected, request):
    terminal_joins = period_joins(request.getfixturevalue(trellis_name)["periods"][0])
    assert terminal_joins["outputs"] == expected["terminal_outputs"]


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES)
def test_the_stages_of_the_terminal_period_of_a_registry_stand_in_the_layers_that_its_joins_order(
    trellis_name, expected, request
):
    terminal_period = request.getfixturevalue(trellis_name)["periods"][0]
    assert computable_together(terminal_period) == expected["layers"]


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES_WITH_THE_KNOWN_FAILURE)
def test_each_period_of_a_registry_but_the_terminal_one_joins_its_stages(
    trellis_name, expected, request
):
    periods = request.getfixturevalue(trellis_name)["periods"]
    found = [period_joins(period) for period in periods[1:]]
    assert [[arrow(join) for join in joins["joins"]] for joins in found] == [
        expected["within"]
    ] * (expected["n"] - 1)


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES)
def test_each_period_of_a_registry_but_the_terminal_one_leaves_its_outputs(
    trellis_name, expected, request
):
    periods = request.getfixturevalue(trellis_name)["periods"]
    found = [period_joins(period) for period in periods[1:]]
    assert [[f"{key}:{variable}" for key, variable in joins["outputs"]] for joins in found] == [
        expected["outputs"]
    ] * (expected["n"] - 1)


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES)
def test_the_stages_of_each_period_but_the_terminal_one_stand_in_the_layers_that_its_joins_order(
    trellis_name, expected, request
):
    periods = request.getfixturevalue(trellis_name)["periods"]
    assert [computable_together(period) for period in periods[1:]] == [expected["later"]] * (
        expected["n"] - 1
    )


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES)
def test_each_pair_of_periods_of_a_registry_is_joined_by_its_inter_period_joins(
    trellis_name, expected, request
):
    trellis = request.getfixturevalue(trellis_name)
    periods, mappings = trellis["periods"], trellis["inter_connectors"]
    joined = [
        [arrow(join) for join in inter_period_joins(mappings[h - 1], periods[h], periods[h - 1])]
        for h in range(1, len(periods))
    ]
    assert joined == [expected["inter"]] * (expected["n"] - 1)


@pytest.mark.complete_set
@pytest.mark.parametrize(("trellis_name", "expected"), REGISTRIES)
def test_each_continuation_state_but_the_terminal_outputs_joins_exactly_one_arrival_variable(
    trellis_name, expected, request
):
    trellis = request.getfixturevalue(trellis_name)
    periods, mappings, number_of_periods = (
        trellis["periods"],
        trellis["inter_connectors"],
        expected["n"],
    )
    sources = Counter(
        (h, join["from"])
        for h in range(number_of_periods)
        for join in period_joins(periods[h])["joins"]
    )
    sources += Counter(
        (h + 1, join["from"])
        for h in range(number_of_periods - 1)
        for join in inter_period_joins(mappings[h], periods[h + 1], periods[h])
    )
    continuations = sum(
        1
        for period in periods
        for stage in period["stages"].values()
        for sort in stage.variables().values()
        if sort.perch == "cntn" and sort.role == "state"
    )
    outputs = len(expected["terminal_outputs"])
    assert set(sources.values()) == {1} and len(sources) == continuations - outputs


@pytest.mark.complete_set
def test_the_three_layering_steps_give_the_assembled_trellis_of_two_periods_of_the_durables_recipe(
    tmp_path,
):
    # the durables folder with its trellis cut to two periods, whose tenure
    # stage binds the income tables at each of them
    registry = tmp_path / "durables"
    shutil.copytree(DURABLES, registry)
    file = registry / "trellis.yml"
    cut = changed(file.read_text(encoding="utf-8"), ("repeat: 50}", "repeat: 1}"))
    file.write_text(cut, encoding="utf-8")
    syntactic = load_recipe(registry, "spec.yml")
    by_the_layering_steps = configure_trellis(
        methodize_trellis(calibrate_trellis(elaborate_trellis(syntactic), syntactic), syntactic),
        syntactic,
    )
    assert by_the_layering_steps == assemble_trellis(registry, "spec.yml")


@pytest.mark.complete_set
@pytest.mark.xdist_group(ASSEMBLED_DURABLES_GROUP)
def test_the_durables_recipe_assembles_with_the_income_tables_of_its_calibration(
    assembled_durables_trellis,
):
    tables = yaml.safe_load(
        (DURABLES / "calibration/wage_schedule.yml").read_text(encoding="utf-8")
    )["calibration"]
    periods = assembled_durables_trellis["periods"]
    assert len(periods) == 51
    assert {
        (period["stages"]["tenure"].par["Y"].value, period["stages"]["tenure"].par["y_R"].value)
        for period in periods
    } == {(tuple(tables["Y"]), tuple(tables["y_R"]))}


# the value of ω, the taste for children, for which the paper of de la Croix
# and Pommeret (2021) gives a distribution across women and no single value: a
# value inside its declared set, which is no calibration of the model
CHILDBEARING_FILL = {"calibration": {"ω": 1.0}}


# the rules that the test expects the card of the decision builder of
# `fecundity` to print at its aggregation: the expectation over the shock s of
# the tuple of the branch values, for the value and its derivative
FECUNDITY_RULES = (
    "𝑉 "
    "= E_{s}[(𝑉_mth≻(𝑔_mother≻(a_fecd, age_fecd)) + ω, "
    "𝑉_chl≻(𝑔_childless≻(a_fecd, age_fecd)))[s]] "
    "on (a_fecd, age_fecd) ∈ Xa × Xt "
    "𝑑𝑉 "
    "= E_{s}[(𝑑𝑉_mth≻(𝑔_mother≻(a_fecd, age_fecd)), "
    "𝑑𝑉_chl≻(𝑔_childless≻(a_fecd, age_fecd)))[s]] "
    "on (a_fecd, age_fecd) ∈ Xa × Xt"
)


# the weighted sum that the definition of the aggregation of fecundity states
FECUNDITY_CASE = (
    "(𝜋(age_fecd) · (V_mth≻ + ω) + (1 − 𝜋(age_fecd)) · V_chl≻, "
    "𝜋(age_fecd) · dV_mth≻ + (1 − 𝜋(age_fecd)) · dV_chl≻)"
)


# the cards of the branching stages of the childbearing model that the example
# page shows and that the tests compare whole: the stage, the direction and
# the builder, and the title of the card on the page
CHILDBEARING_CARDS = [
    pytest.param(
        "attempt",
        "bwd",
        "cntn_to_dcsn",
        "BACKWARD BUILDER cntn_to_dcsn",
        id="attempt-decision",
        marks=pytest.mark.xfail(
            strict=True,
            reason="The test expects the printed card of the decision builder `cntn_to_dcsn` "
            "of the stage `attempt` of the childbearing model to state what the example page "
            "shows. Today the card differs from the page in its signature, in its sections "
            "`Where`, `Conditions` and `Source`, and in the rules of its operations.",
        ),
    ),
    pytest.param(
        "attempt", "fwd", "dcsn_to_cntn", "FORWARD BUILDER dcsn_to_cntn", id="attempt-forward"
    ),
    pytest.param(
        "attempt",
        "bwd",
        "policy",
        "POLICY BUILDER policy",
        id="attempt-policy",
        marks=pytest.mark.xfail(
            strict=True,
            reason="The test expects the printed card of the policy builder of the stage "
            "`attempt` of the childbearing model to state what the example page shows. Today "
            "the card differs from the page in its section `Source`, which cites the line "
            "`n = argmax_{n}(V_try[>], V_wait[>])` at line 40 of attempt.bl, where the page "
            "cites it at line 41.",
        ),
    ),
    pytest.param(
        "fecundity", "fwd", "dcsn_to_cntn", "FORWARD BUILDER dcsn_to_cntn", id="fecundity-forward"
    ),
]


@pytest.fixture(scope="module")
def attempt():
    """The symbolic stage `attempt` of the childbearing model, elaborated from
    its stage file."""
    return elaborate_stage(load_stage(CHILDBEARING / "stages" / "attempt.bl"))


@pytest.fixture(scope="module")
def fecundity_decision_cards(fecundity):
    """The printed card of the decision builder `cntn_to_dcsn` of `fecundity`
    and the card that the example page shows for it."""
    page = card_shown_on_the_page(
        CHILDBEARING_EXAMPLE, "STAGE fecundity / BACKWARD BUILDER cntn_to_dcsn"
    )
    return str(fecundity.builder.bwd["cntn_to_dcsn"]), page


# This test assembles the childbearing registry whole, 183 stage occurrences
# over 36 periods, so it runs only with --complete.
@pytest.mark.complete_set
def test_the_childbearing_registry_is_refused_without_a_value_of_the_taste_for_children():
    with pytest.raises(ValueError, match="'ω'"):
        assemble_trellis(CHILDBEARING, "spec.yml")


@pytest.mark.parametrize(("name", "direction", "builder", "title"), CHILDBEARING_CARDS)
def test_a_card_of_a_childbearing_stage_states_what_the_example_page_shows(
    name, direction, builder, title, request
):
    graph = getattr(request.getfixturevalue(name).builder, direction)[builder]
    page = card_shown_on_the_page(CHILDBEARING_EXAMPLE, f"STAGE {name} / {title}")
    assert differing_card_sections(graph, page) == []


def test_the_decision_card_of_fecundity_lists_two_pullbacks_an_aggregation_and_an_evaluation(
    fecundity,
):
    decision = fecundity.builder.bwd["cntn_to_dcsn"]
    assert [str(key) for key in decision.primitives.list()] == [
        "Pullback:mother",
        "Pullback:childless",
        "Aggregation",
        "Evaluation",
    ]


@pytest.mark.xfail(
    strict=True,
    reason="The test expects the lines of the signature of the printed card of the decision "
    "builder `cntn_to_dcsn` of the stage `fecundity` of the childbearing model to be those "
    "that the example page shows. Today the card lists 𝑉_mth≻ and 𝑉_chl≻ in and 𝑉 out, "
    "and the page also lists 𝑑𝑉_mth≻, 𝑑𝑉_chl≻ and 𝑑𝑉.",
)
def test_the_signature_of_the_decision_card_of_fecundity_states_what_the_example_page_shows(
    fecundity_decision_cards,
):
    card, page = fecundity_decision_cards
    assert {flat(line) for line in card_section_lines(card, "Signature")[1:]} == {
        flat(line) for line in card_section_lines(page, "Signature")[1:]
    }


@pytest.mark.parametrize(
    "heading",
    [
        pytest.param("Where", id="Where"),
        pytest.param(
            "Source",
            id="Source",
            marks=pytest.mark.xfail(
                strict=True,
                reason="The test expects the section `Source` of the printed card of the "
                "decision builder `cntn_to_dcsn` of the stage `fecundity` of the childbearing "
                "model to be the one that the example page shows. Today the card cites line 39 "
                "of fecundity.bl as `D_{a_fecd}V = E_{s}((D_{a_mth}V_mth[>], "
                "D_{a_chl}V_chl[>])[s])`, and the page cites it as "
                "`dV = E_{s}((dV_mth[>], dV_chl[>])[s])`.",
            ),
        ),
    ],
)
def test_a_section_of_the_decision_card_of_fecundity_states_what_the_example_page_shows(
    fecundity_decision_cards, heading
):
    card, page = fecundity_decision_cards
    assert flat("\n".join(card_section_lines(card, heading))) == flat(
        "\n".join(card_section_lines(page, heading))
    )


@pytest.mark.xfail(
    strict=True,
    reason="The test expects the rule of the operation `Aggregation` on the printed card of "
    "the decision builder `cntn_to_dcsn` of the stage `fecundity` of the childbearing model "
    "to state the expectation over s of the branch values for 𝑉 and for its derivative 𝑑𝑉. "
    "Today the rule states it for 𝑉 alone.",
)
def test_the_aggregation_on_the_decision_card_of_fecundity_states_the_value_and_its_derivative(
    fecundity_decision_cards,
):
    card, _ = fecundity_decision_cards
    [aggregation] = [
        entry
        for entry in operations_entries(card_section_lines(card, "Operations")[1:])
        if entry["key"] == "Aggregation"
    ]
    assert flat("\n".join(aggregation["rule"])) == flat(FECUNDITY_RULES)


@pytest.mark.xfail(
    strict=True,
    reason="The test expects the definition of the value aggregator "
    "`fecundity:G:cntn_to_dcsn` of the childbearing model to state the pair of the weighted "
    "sum of the branch values and the weighted sum of their derivatives dV_mth≻ and dV_chl≻. "
    "Today it defines 𝐺≻ as the weighted sum of the branch values alone, "
    "𝜋(age_fecd) · (V_mth≻ + ω) + (1 − 𝜋(age_fecd)) · V_chl≻.",
)
def test_the_aggregator_of_fecundity_is_defined_as_the_weighted_sums_of_values_and_derivatives(
    fecundity,
):
    denoted = fecundity.definitions["fecundity:G:cntn_to_dcsn"].math
    assert flat(FECUNDITY_CASE) in flat(str(denoted))


# the two entrepreneur stages, which the package refuses since the block
# dcsn_to_cntn of each lists the controls k, c and d beside its branches,
# whereas the package constructs a branching block whose label is a control
# only when that control is the block's one control; each is replaced by a
# stand-in, a stage without branches that declares the same arrival and
# continuation variables, which are all that the joins of a period read
ENTREPRENEUR_STANDINS = {
    "young_entrepreneur": """@stage: young_entrepreneur

Xa := ℝ₊
Y  := ℝ₊₊
Θ  := ℝ₊

[id=arvl_to_dcsn, (a_ye : Xa, y_ye : Y, θ_ye : Θ) : !arvl -> (a : Xa, y : Y, θ : Θ) : !dcsn] {
    a = a_ye
    y = y_ye
    θ = θ_ye
}

[id=dcsn_to_cntn, (a, y, θ) : !dcsn -> (a_ye_ea : Xa, y_ye_ea : Y, θ_ye_ea : Θ, \
a_ye_wk : Xa, y_ye_wk : Y, θ_ye_wk : Θ) : !cntn] {
    a_ye_ea = a
    y_ye_ea = y
    θ_ye_ea = θ
    a_ye_wk = a
    y_ye_wk = y
    θ_ye_wk = θ
}

[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {
    V = V[>]
}

[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    V[<] = V
}
""",
    "old_entrepreneur": """@stage: old_entrepreneur

Xa := ℝ₊
Y  := ℝ₊₊
Θ  := ℝ₊

[id=arvl_to_dcsn, (a_oe : Xa, θ_oe : Θ) : !arvl -> (a : Xa, θ : Θ) : !dcsn] {
    a = a_oe
    θ = θ_oe
}

[id=dcsn_to_cntn, (a, θ) : !dcsn -> (a_oe_ed : Xa, θ_oe_ed : Θ, a_oe_rt : Xa) : !cntn] {
    a_oe_ed = a
    θ_oe_ed = θ
    a_oe_rt = a
}

[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {
    V = V[>]
}

[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    V[<] = V
}
""",
}


# the arrival variables of a Cagetti–De Nardi period that several branch
# variables join, each with the number of the branch variables that join it
BRANCH_VARIABLES_JOINING_EACH_ARRIVAL_VARIABLE = {
    "young_choice:a_yc": 4,
    "young_choice:y_yc": 4,
    "young_choice:θ_yc": 4,
    "retiree:a_rt": 4,
    "old_choice:a_oc": 2,
    "old_choice:θ_oc": 2,
    "worker:a_wk": 2,
    "worker:y_wk": 2,
    "worker:θ_wk": 2,
}


@pytest.fixture(scope="module")
def cagetti_de_nardi_joins():
    """The joins of each period of the Cagetti–De Nardi registry, elaborated
    with each entrepreneur stage replaced by its stand-in."""
    syntactic = copy.deepcopy(load_recipe(CAGETTI_DE_NARDI_REGISTRY, "spec.yml"))
    for period in syntactic["periods"]:
        for key, text in ENTREPRENEUR_STANDINS.items():
            record = period["stages"][key]
            record["stage"] = {"text": text, "origin": f"standin:{key}"}
            # a stand-in text replaces the stage and takes no addition of the
            # stage it replaces
            record["methods"] = []
            record["provenance"] = {
                **record["provenance"],
                "origin": f"standin:{key}",
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            }
    return [period_joins(period) for period in elaborate_trellis(syntactic)["periods"]]


def test_each_cagetti_de_nardi_period_with_stand_ins_makes_its_count_of_joins_and_of_outputs(
    cagetti_de_nardi_joins,
):
    assert [(len(joins["joins"]), len(joins["outputs"])) for joins in cagetti_de_nardi_joins] == [
        (40, 0),
        (31, 9),
        (31, 9),
    ]


def test_several_branch_variables_join_one_arrival_variable_in_each_cagetti_de_nardi_period(
    cagetti_de_nardi_joins,
):
    counted = [
        Counter(f"{join['to'][0]}:{join['to'][1]}" for join in joins["joins"])
        for joins in cagetti_de_nardi_joins
    ]
    assert [
        {target: count for target, count in counts.items() if count > 1} for counts in counted
    ] == [BRANCH_VARIABLES_JOINING_EACH_ARRIVAL_VARIABLE] * 3


# a draw is a stage whose branches a shock selects
@pytest.mark.parametrize(
    ("name", "outputs"),
    [
        pytest.param("tenure", ["h_kp", "w_adj", "w_kp", "z_adj", "z_kp"], id="tenure, a choice"),
        pytest.param(
            "retiree_death",
            ["a_rd_rt", "a_rd_yc", "y_rd_yc", "θ_rd_yc"],
            id="retiree_death, a draw whose forward builders are refused",
        ),
    ],
)
def test_a_period_of_one_branching_stage_placed_by_hand_leaves_its_branch_variables(
    name, outputs, request
):
    trellis = accrete(
        {"periods": [], "inter_connectors": []},
        {"stages": {name: request.getfixturevalue(name)}, "connectors": []},
    )
    assert period_joins(elaborate_trellis(trellis)["periods"][0])["outputs"] == [
        (name, variable) for variable in outputs
    ]
