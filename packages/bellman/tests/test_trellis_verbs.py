"""The binding of a trellis: the trellis verbs calibrate_trellis,
methodize_trellis and configure_trellis, specify_trellis, respecify_trellis and
assemble_trellis, and periods accreted from stages bound one by one."""

import functools
import hashlib
import pickle
import re
import shutil
from copy import deepcopy
from pathlib import Path

import pytest
from application_files import (
    CONS_PORT,
    DURABLES,
    DURABLES_RECIPE_WITHOUT_TENURE,
    PENSION,
    PERFECT_FORESIGHT_CALIBRATION,
    RETIREMENT,
    ROOT,
)
from stage_builders import differing_graph_triples, without_addresses
from stage_texts import changed
from trellises import ADDED_REGISTRY_FILES, BEQUEST_CONNECTOR

import bellman.factory.trellis as trellis_module
from bellman.factory.trellis import copy_trellis, positions
from bellman.native.versions import stored
from bellman.refusal_examples import REGISTRY_FILES, write_registry
from bellman.refusals import ConstructionError, FactoryError
from bellman.stage import PopulationSample, TransitionMatrix, elaborate_stage, load_stage
from bellman.stage.binding_verbs import calibrate, configure
from bellman.stage.kernels import kernel_of
from bellman.trellis import (
    accrete,
    assemble_trellis,
    calibrate_trellis,
    changed_positions,
    configure_trellis,
    discard_trellis,
    elaborate_trellis,
    load_recipe,
    load_trellis,
    methodize_trellis,
    respecify_trellis,
    specify_trellis,
    supply_trellis,
)

# The small registry is the registry of `bellman.refusal_examples`, its files
# `REGISTRY_FILES` with the files of `ADDED_REGISTRY_FILES` added, which the
# session fixture `two_nodes_registry` writes: one stage file, the two-node
# stage `two_nodes` of `bellman.refusal_examples.TWO_NODES`, with its methods
# file, over three periods, the terminal period with a calibration file of its
# own.

# the three trellis verbs, in the order in which they bind
TRELLIS_VERBS = (calibrate_trellis, methodize_trellis, configure_trellis)


# the number of periods to which these tests cut a trellis file, so that a
# model of fifty periods binds in a few seconds
PERIODS = 3


# the stage occurrences of the cut two-stage durables trellis: the keeper and
# the adjuster at each period, and the bequest at the terminal period
TWO_STAGE_OCCURRENCES = 2 * PERIODS + 1


# the recipe of the durables folder copied by `cut_durables` that adds to the
# adjuster's methods a file typing value function iteration, `!valuemax`, at
# its backward decision builder
VFI_RECIPE = "spec.two-stages.vfi.yml"


# the folder of the within-life model of Benhabib, Bisin and Luo (2019)
BENHABIB = ROOT / "applications/benhabib-2019/declaration"


# two registries cut to PERIODS periods, each with its recipe and the number
# of its stage occurrences
CUT_REGISTRIES = {
    # ret_choice, worker_cons and retiree_cons at each period, and the bequest
    # at the terminal period
    "retirement-choice": (RETIREMENT, "spec.yml", 3 * PERIODS + 1),
    # the bequest at the terminal period and the within-life stage at each of
    # the two other periods, each of which binds the one wage table on the ages
    # that the calibration file calibration/wage holds
    "benhabib-2019": (BENHABIB, "spec.yml", PERIODS),
}


# one of the six trellis files of the cons-port application that write each
# stage as a record, which `load_trellis` reads; the two other trellis files
# of its folder, trellis.cons-port.yml and trellis.port-cons.yml, list the
# keys of a recipe, which `load_trellis` does not read
PORT_CONS = CONS_PORT / "trellis.port-cons-vfi.yml"


def cut_trellis_text(file):
    """The text of the trellis file `file` cut to PERIODS periods; a file not
    writing exactly one template is refused with a ValueError."""
    text = Path(file).read_text(encoding="utf-8")
    # the periods that the file writes out before its template
    written = text.count("\n  - stages:")
    text, templates = re.subn(
        r"(\{template: [^}]*repeat: )\d+", rf"\g<1>{PERIODS - written}", text
    )
    if templates != 1:
        raise ValueError(f"{file} writes {templates} templates, and the cut reads one")
    head, _, tail = text.partition("\ninter_connectors:\n")
    mappings = [line for line in tail.splitlines(keepends=True) if line.startswith("  - ")]
    if len(mappings) > 1:
        text = head + "\ninter_connectors:\n" + "".join(mappings[: PERIODS - 1])
    return text


def texts_of_cut_trellis(directory):
    """The argument `texts` of `load_recipe` that gives the recipe of the
    folder `directory` the text of its trellis.yml cut to PERIODS periods."""
    file = (directory / "trellis.yml").resolve()
    return {str(file): cut_trellis_text(file)}


def stage_bound_by_hand(registry, key, settings):
    """The stage of `key` in the durables folder `registry`, elaborated and
    bound by the stage's own verbs with the folder's files and `settings`."""
    folder = registry / "stages" / key
    methods = [folder / "methods.bl"]
    if key == "adjuster_cons":
        methods.append(folder / "methods.interpolation.bl")
    stage = elaborate_stage(load_stage(folder / f"{key}.bl"))
    return stage.bind(str(registry / "calibration/durables.yml")).bind(methods).bind(settings)


def counting(calls, kind, verb):
    """The stage verb `verb` of the kind `kind`, adding one to `calls[kind]`
    at each call."""

    # the entry of the settings in the package's table of stage verbs takes
    # the record's settings files as a keyword
    def bind(stage, mapping, **options):
        calls[kind] += 1
        return verb(stage, mapping, **options)

    return bind


def as_plain_containers(value):
    """`value` with every mapping in it written as a dictionary in its own
    order and every list or tuple as a list."""
    if hasattr(value, "items"):
        return {key: as_plain_containers(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [as_plain_containers(item) for item in value]
    return value


def printed_provenance_and_bindings(stage):
    """The provenance of a version, which holds the methods files read, and
    its calibration and settings, as `repr` writes them."""
    return repr(
        as_plain_containers(
            {
                "provenance": stage.provenance,
                "calibration": stage.bindings.calibration,
                "settings": stage.bindings.settings,
            }
        )
    )


def trellis_before(syntactic, kind):
    """The elaborated trellis of `syntactic` to which the trellis verb of
    `kind` is applied, calibrated and methodized for the settings."""
    trellis = elaborate_trellis(syntactic)
    if kind == "settings":
        trellis = methodize_trellis(calibrate_trellis(trellis, syntactic), syntactic)
    return trellis


def edited(syntactic, edit):
    """A copy of the syntactic trellis `syntactic` with the function `edit`
    applied to the stages of each period."""
    copied = deepcopy(syntactic)
    for period in copied["periods"]:
        edit(period["stages"])
    return copied


def with_cons_settings_changed(stages):
    """Sets the setting n_m of the record of cons to 32000."""
    stages["cons"]["settings"] = {**stages["cons"]["settings"], "n_m": 32000}


def with_disc_text_changed(stages):
    """Ends the stage text of the record of disc with one more line break and
    records the digest of the new text."""
    written = stages["disc"]["stage"]["text"] + "\n"
    stages["disc"]["stage"] = {**stages["disc"]["stage"], "text": written}
    digest = hashlib.sha256(written.encode("utf-8")).hexdigest()
    stages["disc"]["provenance"] = {**stages["disc"]["provenance"], "sha256": digest}


def with_a_refused_method_for_cons(stages):
    """Adds to each methods file of the record of cons a line typing
    `!root_find` at the arrival builder, which the construction refuses."""
    stages["cons"]["methods"] = [
        {**entry, "text": entry["text"] + "\narvl_to_dcsn.method : !root_find\n"}
        for entry in stages["cons"]["methods"]
    ]


def pickled(trellis):
    """The bytes that the standard pickle writes of a trellis, the bytes of
    each stage occurrence apart and by its position."""
    rest = {
        **trellis,
        "periods": [{**period, "stages": list(period["stages"])} for period in trellis["periods"]],
    }
    return (
        pickle.dumps(rest),
        [list(period) for period in trellis["periods"]],
        {(place.h, place.key): pickle.dumps(place.stage) for place in positions(trellis)},
    )


@pytest.fixture(scope="module")
def cut_durables(tmp_path_factory):
    """A copy of the durables folder whose two-stage trellis file is cut to
    PERIODS periods, with the recipe VFI_RECIPE added."""
    registry = tmp_path_factory.mktemp("durables") / "durables"
    shutil.copytree(DURABLES, registry)
    file = registry / "trellis.two-stages.yml"
    file.write_text(cut_trellis_text(file), encoding="utf-8")
    text = (registry / DURABLES_RECIPE_WITHOUT_TENURE).read_text(encoding="utf-8")
    before = "stages/adjuster_cons/methods.interpolation.bl"
    if text.count(before) != 1:
        raise ValueError(
            f"{DURABLES_RECIPE_WITHOUT_TENURE} does not name the adjuster's methods list once"
        )
    after = "stages/adjuster_cons/methods.adjuster_method.bl"
    (registry / VFI_RECIPE).write_text(text.replace(before, after), encoding="utf-8")
    return registry


@pytest.fixture(scope="module")
def durables_steps(cut_durables):
    """The syntactic trellis of the cut two-stage durables recipe, its four
    stopping points, and a copy of the specified trellis when it was made."""
    syntactic = load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE)
    elaborated = elaborate_trellis(syntactic)
    calibrated = calibrate_trellis(elaborated, syntactic)
    methodized = methodize_trellis(calibrated, syntactic)
    specified = configure_trellis(methodized, syntactic)
    return {
        "syntactic": syntactic,
        "elaborated": elaborated,
        "calibrated": calibrated,
        "methodized": methodized,
        "specified": specified,
        "copy": copy_trellis(specified),
    }


@pytest.fixture(scope="module")
def refilled_durables(cut_durables, durables_steps):
    """The specified durables trellis and that trellis bound again from the
    recipe with a fill, after calibrate_trellis and after configure_trellis."""
    fill = {"calibration": {"β": 0.93}, "settings": {"n_a": 500}}
    syntactic = load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE, fill=fill)
    calibrated = calibrate_trellis(durables_steps["specified"], syntactic)
    return {
        "specified": durables_steps["specified"],
        "recalibrated": calibrated,
        "reconfigured": configure_trellis(calibrated, syntactic),
    }


@pytest.fixture(scope="module")
def durables_with_vfi(cut_durables, durables_steps):
    """The trellis of VFI_RECIPE, elaborated with the specified durables
    trellis as the previous trellis and bound by the three verbs."""
    syntactic = load_recipe(cut_durables, VFI_RECIPE)
    trellis = elaborate_trellis(syntactic, durables_steps["specified"])
    for verb in TRELLIS_VERBS:
        trellis = verb(trellis, syntactic)
    return trellis


@pytest.fixture(scope="module")
def syntactic_cases(cut_durables):
    """For each case that specify_trellis and the verbs bind, by name, its
    syntactic trellis and the case giving the previous trellis, or None."""
    durables = load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE)
    cut = {
        name: load_recipe(directory, recipe, texts_of_cut_trellis(directory))
        for name, (directory, recipe, _) in CUT_REGISTRIES.items()
    }
    fill = {"calibration": {"β": 0.93}, "settings": {"n_a": 500}}
    return {
        "durables": (durables, None),
        "retirement-choice": (cut["retirement-choice"], None),
        "benhabib-2019": (cut["benhabib-2019"], None),
        "durables-given-again": (durables, "durables"),
        "retirement-choice-given-again": (cut["retirement-choice"], "retirement-choice"),
        "benhabib-2019-given-again": (cut["benhabib-2019"], "benhabib-2019"),
        "durables-refilled": (
            load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE, fill=fill),
            "durables",
        ),
        "durables-with-vfi": (load_recipe(cut_durables, VFI_RECIPE), "durables"),
    }


@pytest.fixture(scope="module")
def both_routes(syntactic_cases):
    """`both_routes(case)`: the trellises of specify_trellis and of the three
    verbs for `case`, and the number of stage occurrences each route copies."""
    copy = trellis_module.copy_native

    @functools.cache
    def routes(case):
        syntactic, previous_case = syntactic_cases[case]
        previous = routes(previous_case)[0] if previous_case else None
        copies = []
        with pytest.MonkeyPatch.context() as patch:
            # each copy of a stage occurrence is counted by its stage's name
            patch.setattr(
                trellis_module,
                "copy_native",
                lambda stage: copies.append(stage.name) or copy(stage),
            )
            specified = specify_trellis(syntactic, previous)
            once = len(copies)
            trellis = elaborate_trellis(syntactic, previous)
            copies.clear()
            for verb in TRELLIS_VERBS:
                trellis = verb(trellis, syntactic)
        return specified, trellis, (once, len(copies))

    return routes


@pytest.fixture(scope="module")
def port_cons_records():
    """The syntactic trellis that load_trellis reads from PORT_CONS."""
    return load_trellis(PORT_CONS)


@pytest.fixture(scope="module")
def port_cons_methodized_and_configured(port_cons_records):
    """The trellis that elaborate_trellis, methodize_trellis and
    configure_trellis answer, in that order, for `port_cons_records`."""
    trellis = elaborate_trellis(port_cons_records)
    for verb in (methodize_trellis, configure_trellis):
        trellis = verb(trellis, port_cons_records)
    return trellis


@pytest.fixture(scope="module")
def port_cons_recipe():
    """The syntactic trellis of the recipe spec.port-cons.yml, its template
    repeated twice, and the trellis that specify_trellis answers for it."""
    file = CONS_PORT / "trellis.port-cons.yml"
    text = file.read_text(encoding="utf-8").replace("    repeat: 6\n", "    repeat: 2\n")
    before = load_recipe(CONS_PORT, "spec.port-cons.yml", {str(file.resolve()): text})
    return before, specify_trellis(before)


@pytest.fixture(scope="module")
def respecified(port_cons_recipe):
    """`respecified(edit)`: the syntactic trellis of `port_cons_recipe` edited
    by `edit`, and the trellis that respecify_trellis answers for it."""
    before, specified = port_cons_recipe

    @functools.cache
    def answer(edit):
        syntactic = edited(before, edit)
        return syntactic, respecify_trellis(specified, before, syntactic)

    return answer


@pytest.fixture(scope="module")
def small_steps(two_nodes_recipe):
    """The syntactic trellis of the small registry's recipe and its four
    stopping points, by name."""
    elaborated = elaborate_trellis(two_nodes_recipe)
    calibrated = calibrate_trellis(elaborated, two_nodes_recipe)
    methodized = methodize_trellis(calibrated, two_nodes_recipe)
    return {
        "syntactic": two_nodes_recipe,
        "elaborated": elaborated,
        "calibrated": calibrated,
        "methodized": methodized,
        "specified": configure_trellis(methodized, two_nodes_recipe),
    }


@pytest.fixture(scope="module")
def list_valued_registry(tmp_path_factory):
    """A copy of the small registry with a parameter w over ℝ × ℝ calibrated
    as a list, and the trellis that assemble_trellis answers for it."""
    path = "stages/two_nodes/two_nodes.bl"
    stage = REGISTRY_FILES[path].replace("R : ℝ₊₊\n", "R : ℝ₊₊\nw : ℝ × ℝ\n")
    calibration = "calibration:\n  β: 0.96\n  R: 1.02\n  w: [1.0, 2.0]\n"
    files = {**ADDED_REGISTRY_FILES, path: stage, "calibration/main.yml": calibration}
    directory = write_registry(tmp_path_factory.mktemp("listed"), files)
    return directory, assemble_trellis(directory, "spec.yml")


@pytest.fixture(scope="module")
def other_selection(tmp_path_factory, two_nodes_trellis):
    """The syntactic trellis of the small registry naming methods.other.bl, and
    the trellis that specify_trellis answers for it from the small trellis."""
    spec = ADDED_REGISTRY_FILES["spec.yml"].replace(
        "stages/two_nodes/methods.bl", "stages/two_nodes/methods.other.bl"
    )
    folder = write_registry(
        tmp_path_factory.mktemp("switched"), {**ADDED_REGISTRY_FILES, "spec.yml": spec}
    )
    switched = load_recipe(folder, "spec.yml")
    return switched, specify_trellis(switched, two_nodes_trellis)


@pytest.fixture(scope="module")
def verb_variants(two_nodes_recipe, two_nodes_registry):
    """Three syntactic trellises of the small registry: its recipe, the recipe
    with its terminal slot filled, and that trellis with reordered settings."""
    # the terminal slot filled with R = 1.02, so that the three records differ
    # in their source lists alone
    filled = load_recipe(two_nodes_registry, "spec.yml", terminal={"R": 1.02})
    reordered = deepcopy(filled)
    settings = ({"n_k": 10, "extra": 1}, {"n_k": 10, "extra": 1}, {"extra": 1, "n_k": 10})
    for period, written in zip(reordered["periods"], settings):
        period["stages"]["two_nodes"]["settings"] = written
    return {"recipe": two_nodes_recipe, "filled": filled, "reordered": reordered}


@pytest.fixture(scope="module")
def counted_verbs(verb_variants):
    """`counted_verbs(elaborated_from, bound_with)`: the trellis variant
    `elaborated_from` bound from `bound_with`, with stage verbs counted."""

    @functools.cache
    def bound(elaborated_from, bound_with):
        syntactic = verb_variants[bound_with]
        calls = dict.fromkeys(trellis_module._VERBS, 0)
        with pytest.MonkeyPatch.context() as patch:
            for kind, verb in dict(trellis_module._VERBS).items():
                patch.setitem(trellis_module._VERBS, kind, counting(calls, kind, verb))
            elaborated = elaborate_trellis(verb_variants[elaborated_from])
            calibrated = calibrate_trellis(elaborated, syntactic)
            after_calibration = dict(calls)
            methodized = methodize_trellis(calibrated, syntactic)
            after_methods = dict(calls)
            specified = configure_trellis(methodized, syntactic)
        return {
            "calibrated": calibrated,
            "methodized": methodized,
            "specified": specified,
            "after calibrate_trellis": after_calibration,
            "after methodize_trellis": after_methods,
            "calibration": after_calibration["calibration"],
            "settings": calls["settings"] - after_methods["settings"],
        }

    return bound


def test_the_bound_adjuster_holds_the_values_of_the_calibration_file(durables_steps):
    adjuster = durables_steps["specified"]["periods"][0]["stages"]["adjuster_cons"]
    assert dict(adjuster.bindings.calibration) == {
        "β": 0.945,
        "α": 0.7,
        "γ_c": 3.5,
        "γ_h": 1.5,
        "κ": 0.06,
        "τ": 0.12,
    }


@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(
            "specified", "recalibrated", id="calibrate_trellis-and-the-bequest-declares-no-beta"
        ),
        pytest.param(
            "recalibrated", "reconfigured", id="configure_trellis-and-the-bequest-has-no-settings"
        ),
    ],
)
def test_a_fill_of_beta_and_n_a_binds_again_every_stage_occurrence_but_the_bequest(
    refilled_durables, before, after
):
    changed = changed_positions(refilled_durables[before], refilled_durables[after])
    assert changed == [
        (h, key) for h in range(PERIODS) for key in ("keeper_cons", "adjuster_cons")
    ]


def test_a_fill_keeps_the_graphs_and_the_definitions_of_every_stage_occurrence(
    refilled_durables,
):
    specified, reconfigured = refilled_durables["specified"], refilled_durables["reconfigured"]
    # The fill binds the keeper and the adjuster again, so that the
    # comparison below is about new versions.
    assert changed_positions(specified, reconfigured) == [
        (h, key) for h in range(PERIODS) for key in ("keeper_cons", "adjuster_cons")
    ]
    for (_, _, _, old), (_, _, _, new) in zip(positions(specified), positions(reconfigured)):
        assert differing_graph_triples(old, new) == [] and old.definitions == new.definitions


def test_a_fill_changes_the_parameter_values_of_a_kernel_and_neither_its_code_nor_a_compiled_one(
    cut_durables, durables_steps
):
    specified = durables_steps["specified"]
    adjuster = specified["periods"][0]["stages"]["adjuster_cons"]
    aggregation = kernel_of(adjuster, "cntn_to_dcsn:Aggregation").func.compiled
    values = kernel_of(adjuster, "cntn_to_dcsn:Aggregation").parameter_values
    # the arguments of the kernel: the inputs of its block's header, V[>] =
    # 1.0 and the age 50, the decision states m = 1.0 and z_d = 1.0, and the
    # controls c = 0.5 and h_choice = 0.5, then the parameters that it reads;
    # the kernel returns the value V and the age, and the test reads V
    point = (1.0, 50, 1.0, 1.0, 0.5, 0.5)
    before = float(aggregation(*point, *values)[0])
    fill = {"calibration": {"β": 0.93}, "settings": {"n_a": 500}}
    syntactic = load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE, fill=fill)
    refilled = configure_trellis(calibrate_trellis(specified, syntactic), syntactic)
    assert float(aggregation(*point, *values)[0]) == before
    changed = kernel_of(
        refilled["periods"][0]["stages"]["adjuster_cons"], "cntn_to_dcsn:Aggregation"
    )
    assert changed.python == kernel_of(adjuster, "cntn_to_dcsn:Aggregation").python
    after = float(aggregation(*point, *changed.parameter_values)[0])
    assert after != before


@pytest.mark.parametrize(
    ("fill", "bound"),
    [
        pytest.param(
            {"τ": 0.2}, [(h, "adjuster_cons") for h in range(PERIODS)], id="tau-at-the-adjuster"
        ),
        pytest.param({"θ": 2.0}, [(0, "bequest")], id="theta-at-the-bequest"),
    ],
)
def test_a_fill_binds_again_only_the_stage_occurrences_that_declare_the_parameter(
    cut_durables, durables_steps, fill, bound
):
    specified = durables_steps["specified"]
    filled = calibrate_trellis(
        specified, load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE, fill=fill)
    )
    assert changed_positions(specified, filled) == bound


def test_the_adjuster_takes_vfi_at_its_decision_builder_and_keeps_egm_at_its_policy(
    durables_with_vfi,
):
    for period in durables_with_vfi["periods"]:
        adjuster = period["stages"]["adjuster_cons"]
        assert [
            (place, held.word, held.handler)
            for place, held in adjuster.methods.items()
            if place == "cntn_to_dcsn" or place.startswith("policy")
        ] == [
            ("cntn_to_dcsn", "!valuemax", "fues-durables:make_adjuster_vfi"),
            ("policy", "!egm", "fues-durables:make_adjuster_ops"),
        ]


def test_a_methods_file_added_to_the_adjuster_leaves_the_keepers_policy_method(
    durables_with_vfi,
):
    for period in durables_with_vfi["periods"]:
        keeper = period["stages"]["keeper_cons"]
        assert [
            (place, held.word)
            for place, held in keeper.methods.items()
            if place.startswith("policy")
        ] == [("policy", "!egm")]


def test_the_adjuster_made_anew_with_vfi_is_specified_with_its_earlier_calibration(
    durables_steps, durables_with_vfi
):
    pairs = zip(durables_with_vfi["periods"], durables_steps["specified"]["periods"])
    for period, earlier in pairs:
        adjuster = period["stages"]["adjuster_cons"]
        assert repr(adjuster) == "ElaboratedStage('adjuster_cons', specified)"
        assert dict(adjuster.bindings.calibration) == dict(
            earlier["stages"]["adjuster_cons"].bindings.calibration
        )


def test_assemble_trellis_of_the_recipe_with_vfi_holds_the_methods_bindings_and_graphs_bound_anew(
    cut_durables, durables_with_vfi
):
    assembled = assemble_trellis(cut_durables, VFI_RECIPE)
    pairs = zip(positions(durables_with_vfi), positions(assembled))
    for (_, _, _, made), (_, _, _, again) in pairs:
        assert tuple(made.methods.items()) == tuple(again.methods.items())
        assert made.bindings == again.bindings
        assert differing_graph_triples(made, again) == []


def test_the_verbs_leave_the_trellis_that_they_bind_from_unchanged(
    cut_durables, durables_steps, refilled_durables, durables_with_vfi
):
    specified = durables_steps["specified"]
    with_tau = calibrate_trellis(
        specified, load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE, fill={"τ": 0.2})
    )
    with_theta = calibrate_trellis(
        specified, load_recipe(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE, fill={"θ": 2.0})
    )
    # Each of the four bindings gives new versions at the positions of the
    # stages that it concerns, so that the comparison below is about verbs
    # that bound something.
    assert changed_positions(specified, with_tau) == [(h, "adjuster_cons") for h in range(PERIODS)]
    assert changed_positions(specified, with_theta) == [(0, "bequest")]
    refilled = refilled_durables["reconfigured"]["periods"][0]["stages"]["adjuster_cons"]
    assert refilled.bindings.calibration["β"] == 0.93
    assert changed_positions(specified, durables_with_vfi) == [
        (h, "adjuster_cons") for h in range(PERIODS)
    ]
    assert specified["periods"][0]["stages"]["adjuster_cons"].bindings.calibration["β"] == 0.945
    for (_, _, _, held), (_, _, _, kept) in zip(
        positions(specified), positions(durables_steps["copy"])
    ):
        assert held == kept


def test_periods_accreted_from_stages_bound_one_by_one_equal_those_of_the_assembled_trellis(
    cut_durables,
):
    model = assemble_trellis(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE)
    settings = str(cut_durables / "settings/durables.yml")
    keeper = stage_bound_by_hand(cut_durables, "keeper_cons", settings)
    adjuster = stage_bound_by_hand(cut_durables, "adjuster_cons", settings)
    bequest = stage_bound_by_hand(cut_durables, "bequest", {})
    terminal = {"keeper_cons": keeper, "adjuster_cons": adjuster, "bequest": bequest}
    trellis = accrete(
        {"periods": [], "inter_connectors": []},
        {"stages": terminal, "connectors": [BEQUEST_CONNECTOR]},
    )
    earlier = {"stages": {"keeper_cons": keeper, "adjuster_cons": adjuster}, "connectors": []}
    trellis = accrete(trellis, earlier, {})
    assert len(trellis["periods"]) == 2
    assert trellis["inter_connectors"] == model["inter_connectors"][:1] == [{}]
    for h, period in enumerate(trellis["periods"]):
        assert set(period["stages"]) == set(model["periods"][h]["stages"])
        assert period["connectors"] == model["periods"][h]["connectors"]
        for key, by_hand in period["stages"].items():
            assembled = model["periods"][h]["stages"][key]
            assert differing_graph_triples(by_hand, assembled) == []
            assert without_addresses(by_hand.definitions) == without_addresses(
                assembled.definitions
            )
            assert dict(by_hand.bindings.calibration) == dict(assembled.bindings.calibration)
            assert dict(by_hand.bindings.settings) == dict(assembled.bindings.settings)
            assert tuple(by_hand.methods.items()) == tuple(assembled.methods.items())


# the cases that specify_trellis and the verbs bind, with the number of stage
# occurrences of each
SPECIFIED_CASES = {
    "durables": TWO_STAGE_OCCURRENCES,
    "retirement-choice": 3 * PERIODS + 1,
    "benhabib-2019": PERIODS,
    "durables-given-again": TWO_STAGE_OCCURRENCES,
    "retirement-choice-given-again": 3 * PERIODS + 1,
    "benhabib-2019-given-again": PERIODS,
    "durables-refilled": TWO_STAGE_OCCURRENCES,
    "durables-with-vfi": TWO_STAGE_OCCURRENCES,
}


@pytest.mark.parametrize("case", list(SPECIFIED_CASES))
def test_specify_trellis_answers_the_trellis_of_elaborate_trellis_and_the_three_verbs(
    both_routes, case
):
    specified, by_the_verbs, _ = both_routes(case)
    assert specified == by_the_verbs and changed_positions(by_the_verbs, specified) == []


@pytest.mark.parametrize(
    ("case", "occurrences"), list(SPECIFIED_CASES.items()), ids=list(SPECIFIED_CASES)
)
def test_specify_trellis_copies_each_stage_occurrence_once_and_the_verbs_three_times(
    both_routes, case, occurrences
):
    _, _, counts = both_routes(case)
    assert counts == (occurrences, 3 * occurrences)


@pytest.mark.parametrize(
    ("case", "previous", "bound"),
    [
        pytest.param("durables-given-again", "durables", [], id="durables-given-again"),
        pytest.param(
            "retirement-choice-given-again",
            "retirement-choice",
            [],
            id="retirement-choice-given-again",
        ),
        pytest.param(
            "benhabib-2019-given-again", "benhabib-2019", [], id="benhabib-2019-given-again"
        ),
        pytest.param(
            "durables-refilled",
            "durables",
            [(h, key) for h in range(PERIODS) for key in ("keeper_cons", "adjuster_cons")],
            id="durables-fill-of-beta-and-n_a",
        ),
        pytest.param(
            "durables-with-vfi",
            "durables",
            [(h, "adjuster_cons") for h in range(PERIODS)],
            id="durables-recipe-with-vfi",
        ),
    ],
)
def test_specify_trellis_with_a_previous_trellis_binds_anew_only_the_changed_records(
    both_routes, case, previous, bound
):
    assert changed_positions(both_routes(previous)[0], both_routes(case)[0]) == bound


def test_assemble_trellis_answers_specify_trellis_of_its_recipe_with_one_copy_of_each_occurrence(
    cut_durables, both_routes, monkeypatch
):
    specified = both_routes("durables")[0]
    copies, copy = [], trellis_module.copy_native
    monkeypatch.setattr(
        trellis_module, "copy_native", lambda stage: copies.append(stage.name) or copy(stage)
    )
    assembled = assemble_trellis(cut_durables, DURABLES_RECIPE_WITHOUT_TENURE)
    assert assembled == specified and len(copies) == TWO_STAGE_OCCURRENCES


@pytest.mark.parametrize(
    ("directory", "key", "recipe_change"),
    [
        # the recipe of durables with the file of the income tables left out
        # of the calibration list of the tenure stage, so that no source
        # supplies a value for the tenure stage's parameter Y
        pytest.param(
            DURABLES,
            "tenure",
            (
                "calibration: {all: [calibration/durables, calibration/wage_schedule, $fill]}",
                "calibration: {all: [calibration/durables, $fill]}",
            ),
            id="durables-without-y-of-the-tenure-stage",
        ),
        # the slots of the pension recipe are not filled, so its
        # worker_saving holds no β
        pytest.param(PENSION, "worker_saving", None, id="pension-retirement-without-beta"),
    ],
)
def test_specify_trellis_raises_the_refusal_of_the_verbs_naming_the_occurrence_and_kind(
    directory, key, recipe_change
):
    texts = texts_of_cut_trellis(directory)
    if recipe_change is not None:
        recipe = (directory / "spec.yml").resolve()
        texts[str(recipe)] = changed(recipe.read_text(encoding="utf-8"), recipe_change)
    syntactic = load_recipe(directory, "spec.yml", texts)
    with pytest.raises(ValueError) as by_the_verbs:
        trellis = elaborate_trellis(syntactic)
        for verb in TRELLIS_VERBS:
            trellis = verb(trellis, syntactic)
    with pytest.raises(ValueError) as by_specify_trellis:
        specify_trellis(syntactic)
    refusal, again = by_the_verbs.value, by_specify_trellis.value
    assert (type(again), str(again), again.__notes__) == (
        type(refusal),
        str(refusal),
        refusal.__notes__,
    )
    assert again.__notes__ == [
        f"Stage occurrence: periods[0].stages[{key!r}]",
        "Binding kind: calibration",
    ]


@pytest.mark.parametrize(
    "kinds",
    [("methods", "settings"), ("settings", "methods")],
    ids=["methods-then-settings", "settings-then-methods"],
)
def test_specify_trellis_binds_the_kinds_it_is_given_in_the_order_of_the_verbs(
    port_cons_records, port_cons_methodized_and_configured, kinds
):
    expected = port_cons_methodized_and_configured
    assert specify_trellis(port_cons_records, kinds=kinds) == expected


def test_specify_trellis_refuses_a_kind_that_is_none_of_calibration_methods_and_settings(
    port_cons_records,
):
    with pytest.raises(ValueError, match="one of calibration, methods, settings"):
        specify_trellis(port_cons_records, kinds=("methods", "solution"))


# the two edits of the recipe of the portfolio-consumption application, by
# id, each with the key of the stage whose record it changes
EDITS = {
    "settings-of-cons": (with_cons_settings_changed, "cons"),
    "text-of-disc": (with_disc_text_changed, "disc"),
}


@pytest.mark.parametrize("edit", [edit for edit, _ in EDITS.values()], ids=list(EDITS))
def test_respecify_trellis_answers_byte_for_byte_what_specify_trellis_answers(respecified, edit):
    syntactic, again = respecified(edit)
    assert pickled(again) == pickled(specify_trellis(syntactic))


@pytest.mark.parametrize(("edit", "key"), list(EDITS.values()), ids=list(EDITS))
def test_respecify_trellis_keeps_the_very_occurrence_at_each_position_whose_record_is_unchanged(
    port_cons_recipe, respecified, edit, key
):
    _, specified = port_cons_recipe
    _, again = respecified(edit)
    for place in positions(again):
        held = specified["periods"][place.h]["stages"][place.key]
        assert (place.stage is held) == (place.key != key), (place.h, place.key)


def test_respecify_trellis_of_an_unchanged_recipe_answers_the_specified_trellis_itself(
    port_cons_recipe,
):
    before, specified = port_cons_recipe
    unchanged = respecify_trellis(specified, before, deepcopy(before))
    assert pickled(unchanged) == pickled(specified)
    pairs = zip(positions(unchanged), positions(specified))
    assert all(place.stage is held.stage for place, held in pairs)


def test_respecify_trellis_refuses_a_changed_methods_file_as_specify_trellis_refuses_it(
    port_cons_recipe,
):
    before, specified = port_cons_recipe
    syntactic = edited(before, with_a_refused_method_for_cons)
    with pytest.raises(Exception) as whole:
        specify_trellis(syntactic)
    with pytest.raises(Exception) as alone:
        respecify_trellis(specified, before, syntactic)
    assert (type(alone.value), str(alone.value), alone.value.__notes__) == (
        type(whole.value),
        str(whole.value),
        whole.value.__notes__,
    )
    occurrences = ", ".join(f"periods[{h}].stages['cons']" for h in range(len(before["periods"])))
    assert alone.value.__notes__ == ["Affected stage occurrences: " + occurrences]


def test_respecify_trellis_refuses_two_syntactic_trellises_that_differ_in_a_connector(
    port_cons_recipe,
):
    before, specified = port_cons_recipe
    connectors = deepcopy(before)
    connectors["periods"][0]["connectors"] = []
    with pytest.raises(FactoryError) as refused:
        respecify_trellis(specified, before, connectors)
    assert (refused.value.rule, refused.value.address) == ("trellis-file-shape", "periods[0]")


def test_respecify_trellis_refuses_a_trellis_bound_under_other_kinds_than_it_is_given(
    port_cons_recipe,
):
    before, _ = port_cons_recipe
    methods_and_settings = specify_trellis(before, kinds=("methods", "settings"))
    with pytest.raises(FactoryError) as refused:
        respecify_trellis(methods_and_settings, before, edited(before, with_cons_settings_changed))
    assert (refused.value.rule, refused.value.address) == (
        "record-shape",
        "periods[0].stages['port']",
    )


def test_configure_trellis_specifies_each_position_with_the_settings_of_its_record(small_steps):
    specified = small_steps["specified"]
    assert [repr(stage) for _, _, _, stage in positions(specified)] == [
        "ElaboratedStage('two_nodes', specified)"
    ] * 3
    assert dict(specified["periods"][0]["stages"]["two_nodes"].bindings.settings) == {"n_k": 10}


def test_the_specified_version_records_the_ordered_sources_of_its_calibration(small_steps):
    stage = small_steps["specified"]["periods"][0]["stages"]["two_nodes"]
    lists = stage.provenance["source_lists"]["calibration"]
    assert [entry.get("source", entry.get("slot")) for entry in lists] == [
        "calibration/main",
        "fill",
        "calibration/terminal",
        "terminal",
    ]


def test_configure_trellis_binds_the_settings_of_an_elaborated_trellis_with_no_calibration(
    two_nodes_recipe, small_steps
):
    alone = configure_trellis(small_steps["elaborated"], two_nodes_recipe)
    assert dict(alone["periods"][0]["stages"]["two_nodes"].bindings.settings) == {"n_k": 10}


def test_a_verb_places_a_new_object_at_a_position_that_it_does_not_bind(
    two_nodes_recipe, small_steps
):
    specified = small_steps["specified"]
    again = calibrate_trellis(specified, two_nodes_recipe)
    assert changed_positions(specified, again) == []
    held = specified["periods"][0]["stages"]["two_nodes"]
    assert again["periods"][0]["stages"]["two_nodes"] is not held


def test_assemble_trellis_holds_the_occurrence_that_the_three_verbs_bind(
    two_nodes_trellis, small_steps
):
    assembled = two_nodes_trellis
    specified = small_steps["specified"]
    assert (
        assembled["periods"][2]["stages"]["two_nodes"]
        == specified["periods"][2]["stages"]["two_nodes"]
    )


def test_a_verb_copies_a_position_at_which_the_syntactic_trellis_holds_a_stage_object(
    two_nodes_recipe, two_nodes_trellis
):
    placed = two_nodes_trellis["periods"][2]["stages"]["two_nodes"]
    by_hand = {
        **two_nodes_recipe,
        "periods": [
            *two_nodes_recipe["periods"][:2],
            {"stages": {"two_nodes": placed}, "connectors": []},
        ],
    }
    # no mapping stands at the position of the stage object to bind with
    assert (
        changed_positions(two_nodes_trellis, calibrate_trellis(two_nodes_trellis, by_hand)) == []
    )


def test_a_verb_refuses_a_syntactic_trellis_of_other_positions(two_nodes_recipe, small_steps):
    shorter = {"periods": two_nodes_recipe["periods"][:2], "inter_connectors": [{}]}
    with pytest.raises(FactoryError) as refused:
        calibrate_trellis(small_steps["elaborated"], shorter)
    assert refused.value.rule == "trellis-file-shape" and "second argument" in str(refused.value)


def test_a_verb_refuses_a_first_argument_that_holds_records(two_nodes_recipe):
    with pytest.raises(FactoryError) as refused:
        calibrate_trellis(two_nodes_recipe, two_nodes_recipe)
    assert refused.value.rule == "record-shape"


def test_a_version_bound_from_a_fill_records_which_of_its_slots_are_bound(
    two_nodes_registry, two_nodes_trellis
):
    filled = load_recipe(two_nodes_registry, "spec.yml", fill={"β": 0.9})
    recalibrated = calibrate_trellis(two_nodes_trellis, filled)
    lists = recalibrated["periods"][1]["stages"]["two_nodes"].provenance["source_lists"]
    assert [
        (entry.get("source", entry.get("slot")), entry.get("bound"))
        for entry in lists["calibration"]
    ] == [("calibration/main", None), ("fill", True)]
    assert [entry["bound"] for entry in lists["settings"] if "slot" in entry] == [False]


def test_a_list_valued_parameter_is_held_as_a_tuple(list_valued_registry):
    # the parameter R_vec of the Benhabib stage is of this kind
    _, model = list_valued_registry
    assert model["periods"][0]["stages"]["two_nodes"].bindings.calibration["w"] == (1.0, 2.0)


def test_a_list_valued_parameter_is_bound_again_only_when_a_fill_changes_its_entries(
    list_valued_registry,
):
    directory, model = list_valued_registry
    same = load_recipe(directory, "spec.yml", fill={"w": [1.0, 2.0]})
    assert changed_positions(model, calibrate_trellis(model, same)) == []
    other = load_recipe(directory, "spec.yml", fill={"w": [1.0, 3.0]})
    assert len(changed_positions(model, calibrate_trellis(model, other))) == 3


def test_methodize_trellis_refuses_other_methods_files_and_accepts_the_occurrence_made_with_them(
    two_nodes_trellis, other_selection
):
    switched, rebuilt = other_selection
    with pytest.raises(FactoryError) as refused:
        methodize_trellis(two_nodes_trellis, switched)
    assert refused.value.rule == "record-shape" and "other additions" in refused.value.message
    assert changed_positions(rebuilt, methodize_trellis(rebuilt, switched)) == []


def test_an_occurrence_made_anew_with_another_methods_file_differs_only_in_its_handler(
    two_nodes_trellis, other_selection
):
    _, rebuilt = other_selection
    for (_, _, _, old), (_, _, _, new) in zip(positions(two_nodes_trellis), positions(rebuilt)):
        assert repr(new) == "ElaboratedStage('two_nodes', specified)"
        assert differing_graph_triples(old, new) == []
        assert dict(new.bindings.calibration) == dict(old.bindings.calibration)
        assert dict(new.bindings.settings) == dict(old.bindings.settings)
        handlers = (old.methods["cntn_to_dcsn"].handler, new.methods["cntn_to_dcsn"].handler)
        assert handlers == ("test:backward", "test:other")
        assert dict(new.provenance["position"]) == dict(old.provenance["position"])


def test_specify_trellis_given_again_the_trellis_made_with_another_methods_file_binds_nothing(
    other_selection,
):
    switched, rebuilt = other_selection
    assert changed_positions(rebuilt, specify_trellis(switched, rebuilt)) == []


@pytest.mark.parametrize(
    ("elaborated_from", "bound_with", "kind", "count"),
    [
        # the terminal period holds another calibration: two pairs
        pytest.param("recipe", "recipe", "calibration", 2, id="calibration-of-the-recipe"),
        # the versions of the terminal period hold another calibration
        pytest.param("recipe", "recipe", "settings", 2, id="settings-of-the-recipe"),
        # the three records differ in their source lists alone: one pair
        pytest.param("filled", "filled", "calibration", 1, id="calibration-filled"),
        pytest.param("filled", "filled", "settings", 1, id="settings-filled"),
        pytest.param("reordered", "reordered", "calibration", 1, id="calibration-reordered"),
        # the settings of the last period, written in another order, which
        # its version prints: two pairs
        pytest.param("reordered", "reordered", "settings", 2, id="settings-reordered"),
        # the versions of the recipe meet one mapping at the three positions
        # of the filled trellis, but the version of the terminal period
        # records another calibration source: two pairs
        pytest.param("recipe", "filled", "calibration", 2, id="recipe-versions-bound-filled"),
    ],
)
def test_a_trellis_verb_applies_the_stage_verb_once_for_each_distinct_version_and_mapping(
    counted_verbs, elaborated_from, bound_with, kind, count
):
    # the counts read the calibration and settings verbs of this table
    assert set(trellis_module._VERBS) == {"calibration", "settings"}
    assert counted_verbs(elaborated_from, bound_with)[kind] == count


@pytest.mark.parametrize("variant", ["recipe", "filled", "reordered"])
@pytest.mark.parametrize(
    ("kind", "operator", "trellis_verb"),
    [
        pytest.param("calibration", calibrate, calibrate_trellis, id="calibration"),
        pytest.param("settings", configure, configure_trellis, id="settings"),
    ],
)
def test_each_position_that_a_trellis_verb_binds_equals_the_operator_applied_there_alone(
    verb_variants, variant, kind, operator, trellis_verb
):
    syntactic = verb_variants[variant]
    records = {(h, key): record for h, key, _, record in positions(syntactic)}
    trellis = trellis_before(syntactic, kind)
    bound = trellis_verb(trellis, syntactic)
    for h, key, _, stage in positions(trellis):
        alone = operator(stage, records[h, key][kind])
        held = bound["periods"][h]["stages"][key]
        written = (printed_provenance_and_bindings(held), printed_provenance_and_bindings(alone))
        assert held == alone and written[0] == written[1], (kind, h)


@pytest.mark.parametrize("variant", ["recipe", "filled", "reordered"])
def test_each_stage_occurrence_bound_by_the_trellis_verbs_holds_builders_of_its_own(
    counted_verbs, variant
):
    specified = counted_verbs(variant, variant)["specified"]
    builders = {id(stored(stage, "_builders")) for _, _, _, stage in positions(specified)}
    assert len(builders) == 3


@pytest.mark.parametrize(
    "bind",
    [
        pytest.param(calibrate_trellis, id="calibrate_trellis"),
        pytest.param(
            lambda held, syntactic: specify_trellis(
                syntactic, previous=held, kinds=("calibration",)
            ),
            id="specify_trellis-with-the-trellis-as-previous",
        ),
    ],
)
def test_binding_a_stage_object_placed_at_two_positions_keeps_what_its_math_returns(
    two_nodes_recipe, bind
):
    first, second = (two_nodes_recipe["periods"][h]["stages"]["two_nodes"] for h in (0, 1))
    assert first["calibration"] != second["calibration"]
    small = {
        "periods": [
            {"stages": {"two_nodes": record}, "connectors": []} for record in (first, second)
        ],
        "inter_connectors": [{}],
    }
    # the occurrence as the record constructs it, its methods file read and
    # nothing bound
    stage = elaborate_stage({**first, "calibration": {}, "settings": {}})
    denotation = stage.math
    held = {
        "periods": [{"stages": {"two_nodes": stage}, "connectors": []}] * 2,
        "inter_connectors": [{}],
    }
    bound = bind(held, small)
    assert [dict(place.stage.bindings.calibration) for place in positions(bound)] == [
        first["calibration"],
        second["calibration"],
    ]
    assert str(stage.math) == str(denotation)


def test_a_verb_reads_each_record_at_its_position_whatever_the_order_of_the_keys_of_a_period(
    corpus_path, tmp_path
):
    record = load_stage(corpus_path("cons"))
    other = tmp_path / "other.bl"
    other.write_text(
        corpus_path("cons").read_text(encoding="utf-8").replace("ρ", "σ"), encoding="utf-8"
    )
    first = {**record, "calibration": {"ρ": 6.0}}
    second = {**load_stage(other), "calibration": {"σ": 2.0}}
    elaborated = elaborate_trellis(
        {
            "periods": [{"stages": {"first": first, "second": second}, "connectors": []}],
            "inter_connectors": [],
        }
    )
    reordered = {
        "periods": [{"stages": {"second": second, "first": first}, "connectors": []}],
        "inter_connectors": [],
    }
    calibrated = calibrate_trellis(elaborated, reordered)
    assert [
        (key, dict(stage.bindings.calibration)) for _, key, _, stage in positions(calibrated)
    ] == [
        ("first", {"ρ": 6.0}),
        ("second", {"σ": 2.0}),
    ]


def test_shared_trellises_receive_their_own_supplied_continuation(perfect_foresight_explicit):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    base = accrete({"periods": [], "inter_connectors": []}, {"stages": {"cons": stage}})
    position = (0, "cons", stage.cntn["V"].func)
    second = accrete(base, {"stages": {"cons": stage}})
    left = supply_trellis(base, {position: abs})
    right = supply_trellis(second, {position: float})
    assert left["periods"][0]["stages"]["cons"].cntn["V"].func(-1) == 1
    assert right["periods"][0]["stages"]["cons"].cntn["V"].func(-1) == -1.0
    with pytest.raises(ConstructionError, match="supplied"):
        base["periods"][0]["stages"]["cons"].cntn["V"].func(-1)


def test_discard_selects_one_occurrence_and_preserves_the_input_trellis(
    perfect_foresight_explicit,
):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    period = {"stages": {"cons": stage}}
    base = accrete(accrete({"periods": [], "inter_connectors": []}, period), period)
    value = stage.cntn["V"].func
    first, second = (0, "cons", value), (1, "cons", value)
    original = supply_trellis(base, {first: abs, second: float})
    revised = discard_trellis(original, first)
    removed = revised["periods"][0]["stages"]["cons"].cntn["V"].func
    retained = revised["periods"][1]["stages"]["cons"].cntn["V"].func
    assert removed.math == retained.math
    assert retained(-2) == -2
    with pytest.raises(ConstructionError, match="discarded"):
        removed(-2)
    assert original["periods"][0]["stages"]["cons"].cntn["V"].func(-2) == 2


def test_a_trellis_revision_requires_new_attachments(perfect_foresight_explicit):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    empty = {"periods": [], "inter_connectors": []}
    period = {"stages": {"cons": stage}}
    before = supply_trellis(accrete(empty, period), {(0, "cons", stage.cntn["V"].func): abs})
    revised = accrete(before, period)
    with pytest.raises(ConstructionError, match="No numerical object"):
        revised["periods"][0]["stages"]["cons"].cntn["V"].func(-1)
    assert before["periods"][0]["stages"]["cons"].cntn["V"].func(-1) == 1


def test_a_call_with_nothing_supplied_at_a_trellis_position_names_supply_trellis_and_its_key(
    two_nodes_trellis,
):
    stage = two_nodes_trellis["periods"][1]["stages"]["two_nodes"]
    with pytest.raises(ConstructionError) as refused:
        stage.cntn["V"].func(1.0)
    assert (refused.value.rule, refused.value.address) == (
        "supplied-result",
        'stage.cntn["V"].func',
    )
    assert refused.value.message == (
        "No numerical object was supplied at this item. The object is supplied by "
        'supply_trellis, with (1, "two_nodes", stage.cntn["V"].func) as the key.'
    )


def test_an_occurrence_keeps_its_results_after_edits_to_the_trellis(perfect_foresight_explicit):
    stage = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    base = accrete({"periods": [], "inter_connectors": []}, {"stages": {"cons": stage}})
    sample = PopulationSample([2.0], ("first",), 0, (1.0,))
    matrix = TransitionMatrix(
        [[1.0]], (5.0,), (2.0,), ("m",), ("a",), "exact", "rows", "probability"
    )
    supplied = supply_trellis(
        base,
        {
            (0, "cons", stage.cntn["V"].func): abs,
            (0, "cons", stage.cntn["a"].var): sample,
            (0, "cons", stage.builder["dcsn_to_cntn"]): matrix,
        },
    )
    original = supplied["periods"][0]["stages"]["cons"]
    value = original.cntn["V"].func
    signature = value.math
    supplied["solutions"] = ["another run"]
    supplied["periods"][0]["connectors"].append({})
    assert value(-2) == 2
    with pytest.raises(ConstructionError, match="Cannot reuse.*connectors in period 0"):
        supply_trellis(supplied)
    del supplied
    assert value.math == signature and value(-2) == 2
    assert original.cntn["a"].val.num is sample
    assert original.builder["dcsn_to_cntn"].tmat is matrix
    assert original.result_record["continuation"]["V[>]"] is abs
