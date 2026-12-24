"""Stage objects in a trellis: the class at a key, the level that each trellis
function makes, the refusals of a step, the copy of a stored occurrence, and
the readers of a trellis."""

import copy
import re
import warnings

import pytest
from application_files import RETIREMENT

from bellman.factory.connections import held_calibrations, report_lines, select_connections
from bellman.factory.elaboration import at_latest_levels, levels_of
from bellman.factory.joins import checked_selection
from bellman.factory.trellis import positions
from bellman.native.versions import replace_stage
from bellman.period import (
    backward_order,
    computable_together,
    diagram_period,
    forward_order,
    forward_record,
    period_joins,
)
from bellman.refusals import ConstructionError
from bellman.stage import ElaboratedStage, Stage
from bellman.stage.levels import layers_held
from bellman.trellis import (
    calibrate_trellis,
    configure_trellis,
    connection_report,
    connector_entry,
    derivative_missing,
    diagram_trellis,
    discard_trellis,
    elaborate_trellis,
    inter_period_joins,
    load_recipe,
    methodize_trellis,
    perch_overlays,
    specify_trellis,
    supply_trellis,
    to_model_explorer,
    trellis_selection,
    unjoined_fields,
    unpaired_joins,
)

LEVELS = ("declared", "parameterized", "methodized", "settingized")


@pytest.fixture(scope="module")
def syntactic():
    return load_recipe(RETIREMENT, "spec.yml")


@pytest.fixture(scope="module")
def assembled(syntactic):
    return specify_trellis(syntactic)


READERS = {
    "checked_selection": lambda trellis: checked_selection(
        trellis["periods"], trellis["inter_connectors"]
    ),
    "computable_together": lambda trellis: computable_together(trellis["periods"][0]),
    "inter_period_joins": lambda trellis: inter_period_joins(
        trellis["inter_connectors"][0], trellis["periods"][1], trellis["periods"][0]
    ),
    "select_connections": lambda trellis: select_connections(
        trellis["periods"], trellis["inter_connectors"]
    ),
    "held_calibrations": lambda trellis: held_calibrations(trellis["periods"]),
    "trellis_selection": trellis_selection,
    "forward_record": lambda trellis: forward_record(trellis["periods"][0]),
    "connector_entry": lambda trellis: connector_entry(
        trellis, (0, "ret_choice", "a_r"), (0, "retiree_cons", "a_ret")
    ),
    "diagram_trellis": lambda trellis: diagram_trellis(trellis, periods=[0, 1]).source,
    "diagram_period": lambda trellis: diagram_period(trellis, 0).source,
    "to_model_explorer": lambda trellis: to_model_explorer(trellis, periods=[0]),
    "perch_overlays": perch_overlays,
    "unpaired_joins": unpaired_joins,
    "period_joins": lambda trellis: period_joins(trellis["periods"][0], "periods[0]"),
    "forward_order": lambda trellis: forward_order(trellis["periods"][0], "periods[0]"),
    "backward_order": lambda trellis: backward_order(trellis["periods"][0], "periods[0]"),
    "unjoined_fields": unjoined_fields,
    "derivative_missing": derivative_missing,
    "connection_report": lambda trellis: report_lines(connection_report(trellis)),
}


@pytest.mark.parametrize("read", READERS.values(), ids=READERS)
def test_a_reader_answers_for_stages_what_it_answers_for_their_latest_levels(read, assembled):
    assert read(assembled) == read(at_latest_levels(assembled))


@pytest.fixture(scope="module")
def elaborated(syntactic):
    return elaborate_trellis(syntactic)


@pytest.fixture(scope="module")
def calibrated(syntactic, elaborated):
    return calibrate_trellis(elaborated, syntactic)


@pytest.fixture(scope="module")
def methodized(syntactic, calibrated):
    return methodize_trellis(calibrated, syntactic)


def worker(trellis):
    return trellis["periods"][0]["stages"]["worker_cons"]


def test_an_assembled_occurrence_is_a_stage_holding_the_four_levels_of_its_record(assembled):
    stage = worker(assembled)
    assert isinstance(stage, Stage)
    assert tuple(levels_of(stage)) == LEVELS
    assert all(isinstance(level, ElaboratedStage) for level in levels_of(stage).values())
    assert stage.parameterized.par["β"].value == 0.96
    for level in (stage.declared, stage.parameterized):
        with pytest.raises(KeyError):
            level["c[>]"]
    assert stage.methodized["c[>]"].identity == "worker_cons:cntn:c"
    assert stage["c[>]"] == stage.settingized["c[>]"]


def test_an_elaborated_occurrence_is_a_stage_at_the_declared_level(elaborated):
    stage = worker(elaborated)
    assert repr(stage) == "Stage('worker_cons', declared)"
    assert dict(stage.provenance["position"]) == {"h": 0, "key": "worker_cons"}
    assert "additions" not in stage.provenance


def test_each_trellis_function_makes_the_next_level_at_every_position(
    syntactic, elaborated, calibrated, methodized
):
    def reached(trellis):
        return {tuple(levels_of(position.stage)) for position in positions(trellis)}

    specified = configure_trellis(methodized, syntactic)
    made = [reached(trellis) for trellis in (elaborated, calibrated, methodized, specified)]
    assert made == [{LEVELS[:count]} for count in (1, 2, 3, 4)]
    assert layers_held(worker(methodized).methodized) == ("parameters", "methods")


# a record writing its indexed parameter as a mapping from the members of the
# index set to the values
INDEXED_MAPPING = {
    "periods": [
        {
            "stages": {
                "a": {
                    "stage": {"origin": "a.bl", "text": "@stage: s\nr : {0, 1} ⊂ ℤ → ℝ\n"},
                    "calibration": {"r": {0: 2.0, 1: 3.0}},
                    "methods": [],
                    "settings": {},
                }
            },
            "connectors": [],
        }
    ],
    "inter_connectors": [],
}


@pytest.fixture(params=["retirement", "indexed-mapping"])
def calibrated_with_its_source(request):
    if request.param == "retirement":
        return request.getfixturevalue("syntactic"), request.getfixturevalue("calibrated")
    return INDEXED_MAPPING, calibrate_trellis(elaborate_trellis(INDEXED_MAPPING), INDEXED_MAPPING)


def test_a_trellis_function_called_again_with_its_source_returns_an_equal_trellis(
    calibrated_with_its_source,
):
    syntactic, calibrated = calibrated_with_its_source
    again = calibrate_trellis(calibrated, syntactic)
    assert again == calibrated
    assert positions(again)[0].stage is not positions(calibrated)[0].stage


def test_a_trellis_function_out_of_order_is_refused_naming_the_function_due(syntactic, elaborated):
    sentence = (
        r"the parameters are bound before the settings; "
        r"write calibrate_trellis\(trellis, syntactic\) first"
    )
    with pytest.raises(ValueError, match=sentence) as refused:
        configure_trellis(elaborated, syntactic)
    notes = refused.value.__notes__
    assert "Binding kind: settings" in notes
    assert any(note.startswith("Stage occurrence: periods[") for note in notes)


def test_kinds_that_leave_out_an_earlier_kind_are_refused(syntactic):
    with pytest.raises(ValueError, match="leaves out 'calibration'"):
        specify_trellis(syntactic, None, ("methods", "settings"))


@pytest.mark.parametrize(
    ("reached", "kind", "layer", "function", "former"),
    [
        ("elaborated", "calibration", "parameters", "calibrate_trellis", "calibrate"),
        ("calibrated", "methods", "methods", "methodize_trellis", "methodize"),
        ("methodized", "settings", "settings", "configure_trellis", "configure"),
    ],
    ids=["parameters", "methods", "settings"],
)
def test_bind_on_a_stored_occurrence_is_refused_naming_the_trellis_function(
    syntactic, request, reached, kind, layer, function, former
):
    stored_stage_occurrence = worker(request.getfixturevalue(reached))
    levels = levels_of(stored_stage_occurrence)
    source = syntactic["periods"][0]["stages"]["worker_cons"][kind]
    sentence = (
        "stage 'worker_cons' stands at periods[0].stages['worker_cons'] of a trellis, where "
        f"bind takes no step; write {function}(trellis, syntactic) to bind the {layer} of an "
        "occurrence made from a record, or copy.copy(stage) for a stage outside the trellis"
    )
    whole = f"^{re.escape(sentence)}$"
    with pytest.raises(ValueError, match=whole):
        stored_stage_occurrence.bind(source)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        with pytest.raises(ValueError, match=whole):
            getattr(stored_stage_occurrence, former)(source)
    assert levels_of(stored_stage_occurrence) == levels


def test_a_copy_of_a_stored_occurrence_takes_the_step_outside_the_trellis(syntactic, elaborated):
    values = syntactic["periods"][0]["stages"]["worker_cons"]["calibration"]
    copied_stage = copy.copy(worker(elaborated))
    assert copied_stage.bind(values) is copied_stage
    assert repr(copied_stage) == "Stage('worker_cons', parameterized)"
    assert all("position" not in level.provenance for level in levels_of(copied_stage).values())
    assert repr(worker(elaborated)) == "Stage('worker_cons', declared)"


def test_a_layer_bound_from_another_source_is_refused_naming_respecify_trellis(
    syntactic, calibrated
):
    def with_discount_factor(value):
        periods = [
            {
                **period,
                "stages": {
                    key: {**record, "calibration": {**record["calibration"], "β": value}}
                    if "β" in record["calibration"]
                    else record
                    for key, record in period["stages"].items()
                },
            }
            for period in syntactic["periods"]
        ]
        return {**syntactic, "periods": periods}

    sentence = "holds its parameters, and each layer is bound once; write respecify_trellis"
    with pytest.raises(ValueError, match=sentence) as refused:
        calibrate_trellis(calibrated, with_discount_factor(0.9))
    assert "Binding kind: calibration" in refused.value.__notes__


def test_full_assembly_takes_the_empty_step_where_a_record_holds_no_source(syntactic, assembled):
    record = syntactic["periods"][0]["stages"]["bequest"]
    assert not record["calibration"] and not record["settings"]
    assert tuple(levels_of(assembled["periods"][0]["stages"]["bequest"])) == LEVELS


def test_the_levels_of_an_assembled_occurrence_hold_what_a_stage_bound_alone_holds(
    syntactic, assembled
):
    alone = levels_of(Stage(syntactic["periods"][0]["stages"]["worker_cons"]))
    held = levels_of(worker(assembled))
    assert list(held) == list(alone)
    for name, level in held.items():
        assert replace_stage(level, provenance=alone[name].provenance) == alone[name]


def test_a_previous_trellis_changes_no_occurrence_of_the_result(syntactic, elaborated, assembled):
    assert elaborate_trellis(syntactic, assembled) == elaborated
    assert specify_trellis(syntactic, assembled) == assembled


@pytest.mark.parametrize(
    ("reached", "named"),
    [
        (
            "calibrated",
            [("methods", "methodize_trellis"), ("settings", "configure_trellis")],
        ),
        ("methodized", [("settings", "configure_trellis")]),
    ],
    ids=["calibrated", "methodized"],
)
def test_a_supply_at_an_occurrence_lacking_a_layer_names_the_trellis_function_of_each(
    request, reached, named
):
    trellis = request.getfixturevalue(reached)
    key = (0, "worker_cons", worker(trellis).cntn["V"].func)
    with pytest.raises(ConstructionError) as refused:
        supply_trellis(trellis, {key: abs})
    written = r"its (\w+) \(write (\w+)\(trellis, syntactic\)\)"
    assert re.findall(written, refused.value.message) == named


def test_a_supply_and_a_discard_at_a_trellis_keep_the_earlier_levels_of_a_stage(assembled):
    key = (0, "worker_cons", worker(assembled).cntn["V"].func)
    supplied = supply_trellis(assembled, {key: abs})
    discarded = discard_trellis(supplied, key)
    given = levels_of(worker(assembled))
    for trellis in (supplied, discarded):
        held = levels_of(worker(trellis))
        assert all(held[name] is given[name] for name in LEVELS[:3])


def test_the_trellis_functions_leave_a_methodized_stage_placed_by_hand_unchanged(syntactic):
    record = syntactic["periods"][0]["stages"]["worker_cons"]
    hand_stage = Stage({**record, "settings": {}})
    beside = {
        "periods": [{"stages": {"hand": hand_stage, "worker_cons": record}, "connectors": []}],
        "inter_connectors": [],
    }
    trellis = elaborate_trellis(beside)
    levels = levels_of(trellis["periods"][0]["stages"]["hand"])
    for function in (calibrate_trellis, methodize_trellis, configure_trellis):
        trellis = function(trellis, beside)
        assert levels_of(trellis["periods"][0]["stages"]["hand"]) == levels
    assert tuple(levels) == LEVELS[:3]
    assert tuple(levels_of(worker(trellis))) == LEVELS
