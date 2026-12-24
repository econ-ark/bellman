"""The layering call `bind`, on a `Stage` and on a level, and
`Stage`, one stage through its four levels: the layer a call binds, the
sources it refuses, the levels kept, the level a read goes to, and the former
names of the steps and of two levels, which answer with a warning."""

import copy
import pickle
import re
import warnings

import pytest
from application_files import CONS_METHODS, CORPUS, PORTFOLIO, ROOT
from two_sets import one_row_by_default

import bellman.stage
from bellman.factory import elaboration
from bellman.factory.elaboration import at_latest_levels, levels_of, stage_of_levels
from bellman.native.hypergraphs import copy_levels
from bellman.native.versions import stored
from bellman.refusals import ConstructionError
from bellman.stage import (
    ElaboratedStage,
    Stage,
    elaborate_stage,
    load_stage,
    to_model_explorer,
)
from bellman.stage.binding_verbs import calibrate, configure, methodize
from bellman.stage.sources import load_calibration, load_settings
from bellman.trellis import accrete

STAGE_FILE = str(ROOT / CORPUS["cons"])
# the source of each layer, in the order the layers are bound, and the level
# its step makes
SOURCES = {
    "parameters": str(PORTFOLIO / "calibration/portfolio.yml"),
    "methods": str(CONS_METHODS),
    "settings": str(PORTFOLIO / "settings/cons.yml"),
}
LEVEL_OF = {"parameters": "parameterized", "methods": "methodized", "settings": "settingized"}
# the operator that the former method of each layer applies, under one name,
# and the former names of two levels with their present names
FORMER_METHOD = {"parameters": calibrate, "methods": methodize, "settings": configure}
FORMER_LEVEL = {"calibrated": "parameterized", "configured": "settingized"}
# the values of the calibration file and of the settings file, as mappings
CALIBRATION = load_calibration(SOURCES["parameters"])
SETTINGS = load_settings(SOURCES["settings"])
# a stage file that declares no parameter, whose methods file types no method
NO_PARAMETER = str(ROOT / "applications/retirement-choice/declaration/stages/bequest/bequest.bl")
METHODS_OF_NO_PARAMETER = str(
    ROOT / "applications/retirement-choice/declaration/stages/bequest/methods.bl"
)
ONCE = "and each layer is bound once"
ANOTHER = "write Stage(record) to bind another source"
FIRST = "write stage.bind(parameters) first"


def taken(*layers):
    """A `Stage` of the stage `cons` of `applications/portfolio-choice`, the
    portfolio application, with the steps of `layers` taken at its files."""
    stage = Stage(load_stage(STAGE_FILE))
    for layer in layers:
        stage.bind(SOURCES[layer])
    return stage


@pytest.fixture(scope="module")
def settingized():
    """The `Stage` with its three steps taken, which no test changes."""
    return taken("parameters", "methods", "settings")


def test_the_declared_level_is_the_stage_of_the_stage_text_alone():
    record = load_stage(NO_PARAMETER, [METHODS_OF_NO_PARAMETER])
    stage = Stage(record)
    assert stage.declared == elaborate_stage(record, bind=False)
    assert "additions" not in stage.declared.provenance


@pytest.mark.parametrize("methods", [{}, []], ids=["empty-mapping", "empty-list"])
def test_a_record_without_sources_gives_the_declared_level_alone(methods):
    record = {**load_stage(STAGE_FILE), "methods": methods}
    assert repr(Stage(record)) == "Stage('cons', declared)"


def test_a_new_stage_takes_the_steps_of_the_sources_its_record_holds():
    record = {**load_stage(STAGE_FILE, [SOURCES["methods"]]), "calibration": {"ρ": 6.0}}
    stage = Stage(record)
    assert repr(stage) == "Stage('cons', methodized)"
    assert dict(stage.parameterized.bindings.calibration) == {"ρ": 6.0}


def test_a_step_before_a_source_of_the_record_takes_its_empty_source():
    stage = Stage(load_stage(NO_PARAMETER, [METHODS_OF_NO_PARAMETER]))
    assert repr(stage) == "Stage('bequest', methodized)"
    assert dict(stage.parameterized.bindings.calibration) == {}


def test_a_record_with_settings_alone_takes_the_empty_calibration_and_methods_first():
    stage = Stage({**load_stage(NO_PARAMETER), "settings": {"n_m": 8}})
    assert repr(stage) == "Stage('bequest', settingized)"
    assert not stage.methodized.provenance.get("additions")
    assert dict(stage.settingized.bindings.settings) == {"n_m": 8}


def test_a_record_with_methods_and_no_value_of_a_parameter_is_refused():
    with pytest.raises(ValueError, match="supplies no value"):
        Stage(load_stage(STAGE_FILE, [SOURCES["methods"]]))


def test_a_new_stage_leaves_its_record_unchanged_where_a_step_refuses():
    record = {
        **load_stage(STAGE_FILE, [SOURCES["methods"]]),
        "calibration": {"ρ": 6.0},
        "settings": {"nonsense": 1},
    }
    before = copy.deepcopy(record)
    with pytest.raises(ConstructionError, match="supplies no value"):
        Stage(record)
    assert record == before


def test_each_level_is_the_stage_that_bind_returns_on_the_level_before(settingized):
    level = elaborate_stage(load_stage(STAGE_FILE), bind=False)
    assert settingized.declared == level
    for layer, name in LEVEL_OF.items():
        level = level.bind(SOURCES[layer])
        assert getattr(settingized, name) == level
    assert repr(settingized) == "Stage('cons', settingized)"


# each row elaborates the stage anew; the row with the three steps taken is in
# the default set
@pytest.mark.parametrize(
    "layers",
    one_row_by_default(
        [(), ("parameters",), ("parameters", "methods"), ("parameters", "methods", "settings")],
        default=("parameters", "methods", "settings"),
    ),
    ids=["declared", "parameterized", "methodized", "settingized"],
)
def test_a_read_goes_to_the_level_made_last(layers):
    stage = taken(*layers)
    level_made_last = getattr(stage, LEVEL_OF[layers[-1]] if layers else "declared")
    assert stage.dcsn.version is level_made_last
    assert stage["c"] == level_made_last.dcsn["c"]
    assert str(stage) == str(level_made_last)


def test_a_step_returns_the_stage():
    stage = taken()
    assert stage.bind(SOURCES["parameters"]) is stage


def test_discard_returns_the_stage(settingized):
    assert settingized.discard() is settingized


# Each row: the layers taken, the source that `bind` refuses and the sentence
# of the refusal. Each row elaborates the stage anew. The default set holds the
# flat mapping with the name of a parameter, whose refusal no other test
# reaches.
MISPLACED_SOURCES = [
    (
        (),
        SOURCES["methods"],
        "the parameters are bound before the methods; write stage.bind(parameters) first",
    ),
    (
        (),
        SOURCES["settings"],
        "the parameters are bound before the settings; write stage.bind(parameters) first",
    ),
    (
        ("parameters",),
        {"n_m": 100},
        "holds its parameters, and the methods are bound before the settings; write "
        "stage.bind(methods) first, or stage.bind([]) where the stage has no methods file",
    ),
    (
        ("parameters",),
        SOURCES["parameters"],
        f"holds its parameters, {ONCE}; the methods come next; {ANOTHER}",
    ),
    (
        ("parameters", "methods"),
        SOURCES["methods"],
        f"holds its methods, {ONCE}; the settings come next; {ANOTHER}",
    ),
    (
        ("parameters", "methods", "settings"),
        SOURCES["settings"],
        f"holds its parameters, its methods and its settings, {ONCE}; {ANOTHER}",
    ),
    (
        ("parameters", "methods"),
        {**SETTINGS, "ρ": 6.0},
        "the settings come next, and the flat mapping holds the parameter 'ρ'; write the "
        "settings under a section `settings:`, or Stage(record) to bind other "
        "parameter values",
    ),
]


@pytest.mark.parametrize(
    "case",
    one_row_by_default(MISPLACED_SOURCES, default=MISPLACED_SOURCES[-1]),
    ids=[
        "methods-before-the-parameters",
        "settings-before-the-parameters",
        "a-flat-mapping-before-the-methods",
        "parameters-a-second-time",
        "methods-a-second-time",
        "a-source-after-the-three-steps",
        "a-flat-mapping-with-the-name-of-a-parameter",
    ],
)
def test_bind_refuses_a_source_of_another_layer_and_says_what_to_write(case):
    layers, source, sentence = case
    stage = taken(*layers)
    held = repr(stage)
    with pytest.raises(ValueError, match=re.escape(sentence)):
        stage.bind(source)
    assert repr(stage) == held


def test_a_settings_section_is_bound_as_written_where_a_key_names_a_parameter():
    stage = taken("parameters", "methods").bind({"settings": {**SETTINGS, "ρ": 3.0}})
    assert repr(stage) == "Stage('cons', settingized)"
    assert stage.par["ρ"].value == CALIBRATION["ρ"]


@pytest.mark.parametrize(
    "calibration, methods, lacks",
    [
        ({}, [SOURCES["methods"]], "its parameters"),
        (CALIBRATION, [], "its methods"),
        ({}, [], "its parameters and its methods"),
    ],
    ids=["without-its-parameters", "without-its-methods", "its-settings-alone"],
)
def test_bind_adds_no_layer_to_a_level_holding_its_settings(calibration, methods, lacks):
    record = {**load_stage(STAGE_FILE, methods), "calibration": calibration, "settings": SETTINGS}
    level = elaborate_stage(record)
    missing = SOURCES["methods"] if calibration else SOURCES["parameters"]
    sentence = (
        f"holds its settings and lacks {lacks}; no layer is bound after the settings; write "
        "Stage(record), which binds the sources of a record in order"
    )
    with pytest.raises(ValueError, match=re.escape(sentence)):
        level.bind(missing)


def test_supply_names_stage_for_a_level_holding_its_settings_without_its_methods():
    record = {**load_stage(STAGE_FILE), "calibration": CALIBRATION, "settings": SETTINGS}
    sentence = (
        "this stage lacks its methods, and no layer is bound after its settings; write "
        "Stage(record)"
    )
    with pytest.raises(ConstructionError, match=re.escape(sentence)):
        elaborate_stage(record).supply({})


def test_a_level_holding_its_settings_names_stage_for_a_layer_it_lacks():
    level = elaborate_stage({**load_stage(STAGE_FILE), "calibration": {}, "settings": SETTINGS})
    call = "stage = Stage(record)"
    sheet = str(level)
    assert sheet.count(f"none   {call}") == 2 and "stage.bind(" not in sheet
    with pytest.raises(AttributeError, match=re.escape(f"and {call} binds its value")):
        level.par.ρ
    with pytest.raises(AttributeError, match=re.escape(f"and {call} binds its value")):
        level.builder["cntn_to_dcsn"].G.func(1.0, 1.0, 1.0)


def test_a_level_holding_its_methods_alone_takes_its_parameters_and_then_its_settings(
    settingized,
):
    level = elaborate_stage(load_stage(STAGE_FILE, [SOURCES["methods"]]))
    specified = level.bind(SOURCES["parameters"]).bind(SOURCES["settings"])
    assert specified.bindings == settingized.bindings


def test_a_level_holding_its_methods_alone_refuses_a_methods_source_as_held():
    level = elaborate_stage(load_stage(STAGE_FILE, [SOURCES["methods"]]))
    sentence = f"holds its methods, {ONCE}; the parameters come next; {ANOTHER}"
    with pytest.raises(ValueError, match=re.escape(sentence)):
        level.bind(SOURCES["methods"])


def test_bind_refuses_the_settings_files_before_the_settings_step():
    with pytest.raises(TypeError, match="files= names the settings files of a settings source"):
        taken().bind(SOURCES["parameters"], files=(SOURCES["settings"],))


def test_the_settings_files_place_a_refused_setting_at_its_key():
    stage = taken("parameters", "methods")
    with pytest.raises(ConstructionError) as refusal:
        stage.bind({"settings": {**SETTINGS, "n_m": -1}}, files=(SOURCES["settings"],))
    (related,) = refusal.value.related
    assert (related.file, related.address) == (SOURCES["settings"], "n_m")


def test_bind_refuses_a_source_that_is_no_mapping_path_or_list():
    with pytest.raises(TypeError, match="a source of bind is a mapping or the path .* got int"):
        taken().bind(5)


@pytest.mark.parametrize(
    "empty",
    [{}, {"calibration": {}, "settings": {}}],
    ids=["a-flat-mapping", "a-mapping-with-both-sections"],
)
def test_a_step_takes_an_empty_source_where_the_stage_has_nothing_to_bind(empty):
    stage = Stage(load_stage(NO_PARAMETER))
    stage.bind(empty).bind([]).bind(empty)
    assert repr(stage) == "Stage('bequest', settingized)"
    assert dict(stage.parameterized.bindings.calibration) == {}
    assert stage.settingized == stage.declared.bind(empty).bind([]).bind(empty)


def test_a_stage_without_a_parameter_is_told_to_bind_the_empty_parameters_first():
    stage = Stage(load_stage(NO_PARAMETER))
    with pytest.raises(ValueError, match=re.escape("write stage.bind({}) first")):
        stage.bind(METHODS_OF_NO_PARAMETER)


def test_supply_admits_a_stage_bound_with_a_methods_file_that_types_no_method():
    stage = Stage(load_stage(NO_PARAMETER))
    stage.bind({}).bind(METHODS_OF_NO_PARAMETER).bind({})
    assert list(stage.methods) == []
    assert stage.supply({}) is stage


def test_a_level_not_made_is_no_attribute_and_names_its_step():
    stage = taken()
    assert not hasattr(stage, "parameterized")
    with pytest.raises(AttributeError, match=r"stage\.bind\(parameters\) makes it"):
        stage.parameterized


def test_a_source_its_operator_refuses_adds_no_level():
    stage = taken()
    with pytest.raises(ValueError, match="outside the declared set"):
        stage.bind({"ρ": 0.5})
    assert repr(stage) == "Stage('cons', declared)"


def test_a_setting_refused_by_a_new_stage_names_the_position_of_its_key():
    record = {
        **load_stage(STAGE_FILE, [SOURCES["methods"]]),
        "calibration": CALIBRATION,
        # the values of the settings file of `cons`, with `n_a` outside its
        # set ℕ
        "settings": {**SETTINGS, "n_a": 2.5},
    }
    record["provenance"] = {
        **record["provenance"],
        "source_lists": {"settings": [{"path": SOURCES["settings"]}]},
    }
    with pytest.raises(ConstructionError) as refused:
        Stage(record)
    # the role, the file, the line 8 and the column 3 at which the key `n_a`
    # stands under `settings:`
    location = ("rejected setting", SOURCES["settings"], 8, 3)
    assert tuple(refused.value.related[0])[:4] == location


def test_no_attribute_of_a_stage_is_assigned(settingized):
    with pytest.raises(AttributeError, match="is not assigned"):
        settingized.parameterized = settingized.declared


def former(written, call):
    """The pattern of the warning for a former name: the name as old code
    writes it, and what to write in its place."""
    return re.escape(f"{written} is a former name") + ".*" + re.escape(f"write {call}")


@pytest.mark.parametrize("layer", SOURCES)
def test_a_former_method_of_a_level_binds_as_its_operator_and_warns_at_the_call(layer):
    before = list(SOURCES)[: list(SOURCES).index(layer)]
    level = getattr(taken(*before), LEVEL_OF[before[-1]] if before else "declared")
    operator = FORMER_METHOD[layer]
    written = f"stage.{operator.__name__}(source)"
    with pytest.warns(FutureWarning, match=former(written, "stage.bind(source)")) as caught:
        new_stage = getattr(level, operator.__name__)(SOURCES[layer])
    assert new_stage == operator(level, SOURCES[layer])
    assert caught[0].filename == __file__


def test_a_former_method_of_a_level_takes_its_source_under_the_name_its_operator_gives():
    declared = taken().declared
    with pytest.warns(FutureWarning):
        calibrated = declared.calibrate(calibration_source=SOURCES["parameters"])
    assert calibrated == calibrate(declared, SOURCES["parameters"])


def test_the_former_methods_of_a_level_in_a_chain_bind_what_bind_binds(settingized):
    level = taken().declared
    with pytest.warns(FutureWarning):
        # the methods first, before the layer that `bind` takes first
        for layer in ("methods", "parameters", "settings"):
            level = getattr(level, FORMER_METHOD[layer].__name__)(SOURCES[layer])
    assert level.bindings == settingized.bindings
    assert str(level) == str(settingized)


def test_a_former_method_of_the_stage_class_is_found_by_its_qualified_name():
    assert pickle.loads(pickle.dumps(ElaboratedStage.calibrate)) is ElaboratedStage.calibrate


def test_the_former_methods_of_a_stage_take_its_steps_and_warn_at_the_call(settingized):
    stage = taken()
    for layer, operator in FORMER_METHOD.items():
        written = f"stage.{operator.__name__}(source)"
        with pytest.warns(FutureWarning, match=former(written, "stage.bind(source)")) as caught:
            assert getattr(stage, operator.__name__)(SOURCES[layer]) is stage
        assert caught[0].filename == __file__
    assert stage.settingized == settingized.settingized


def test_the_former_methods_of_a_stage_take_their_sources_by_name(settingized):
    stage = taken()
    with pytest.warns(FutureWarning):
        stage.calibrate(calibration_source=SOURCES["parameters"])
        stage.methodize(additions=SOURCES["methods"])
        stage.configure(settings_source=SOURCES["settings"])
    assert stage.settingized == settingized.settingized


@pytest.mark.parametrize(
    "layers, layer, sentence",
    [
        ((), "methods", f"the parameters are bound before the methods; {FIRST}"),
        ((), "settings", f"the parameters are bound before the settings; {FIRST}"),
        (("parameters",), "parameters", f"holds its parameters, {ONCE}; the methods come next"),
        (
            ("parameters", "methods", "settings"),
            "parameters",
            f"holds its parameters, its methods and its settings, {ONCE}; {ANOTHER}",
        ),
    ],
    ids=["a-step-skipped", "two-steps-skipped", "a-step-repeated", "a-step-after-the-settings"],
)
def test_a_former_method_of_a_stage_is_refused_as_bind_refuses_its_layer(layers, layer, sentence):
    stage = taken(*layers)
    held = repr(stage)
    with warnings.catch_warnings():
        # a refused step warns nothing, so that the refusal keeps its class
        # where a warning is raised as an error
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=re.escape(sentence)):
            getattr(stage, FORMER_METHOD[layer].__name__)(SOURCES[layer])
    assert repr(stage) == held


@pytest.mark.parametrize("name, present", FORMER_LEVEL.items())
def test_a_former_level_name_of_a_stage_answers_its_level_and_warns(settingized, name, present):
    with pytest.warns(FutureWarning, match=former(f"stage.{name}", f"stage.{present}")) as caught:
        assert getattr(settingized, name) is getattr(settingized, present)
    assert caught[0].filename == __file__


def test_a_former_name_of_a_level_not_made_is_no_attribute_and_warns_nothing():
    stage = taken()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert not hasattr(stage, "calibrated")
        with pytest.raises(AttributeError, match="holds no parameterized level, formerly"):
            stage.calibrated


def test_a_copy_holds_a_copy_of_each_level_and_takes_its_steps_alone():
    stage = taken("parameters")
    copied_stage = copy.copy(stage)
    copied_stage.bind(SOURCES["methods"])
    assert (repr(stage), repr(copied_stage)) == (
        "Stage('cons', parameterized)",
        "Stage('cons', methodized)",
    )
    assert copied_stage.parameterized == stage.parameterized
    assert copied_stage.parameterized is not stage.parameterized


def test_the_model_explorer_reads_a_stage_as_the_level_made_last(settingized):
    assert to_model_explorer(settingized) == to_model_explorer(settingized.settingized)


def test_a_period_takes_a_stage_with_its_levels(settingized):
    period = {"stages": {"cons": settingized}, "connectors": []}
    trellis = accrete({"periods": [], "inter_connectors": []}, period)
    stage = trellis["periods"][0]["stages"]["cons"]
    assert isinstance(stage, Stage) and stage is not settingized
    assert list(levels_of(stage)) == list(levels_of(settingized))
    placed = [dict(level.provenance["position"]) for level in levels_of(stage).values()]
    assert placed == [{"h": 0, "key": "cons"}] * 4
    assert "position" not in settingized.provenance


@pytest.mark.parametrize("single", [False, True], ids=["stage", "single-level"])
def test_bind_is_refused_on_a_stage_that_accrete_placed(single):
    stage = taken("parameters")
    occurrence = stage.parameterized if single else stage
    period = {"stages": {"cons": occurrence}, "connectors": []}
    trellis = accrete({"periods": [], "inter_connectors": []}, period)
    sentence = r"stands at periods\[0\]\.stages\['cons'\] of a trellis, where bind takes no step"
    with pytest.raises(ValueError, match=sentence):
        trellis["periods"][0]["stages"]["cons"].bind(SOURCES["methods"])


def test_bind_on_a_placed_level_holding_its_settings_without_its_methods_names_stage_record():
    record = {**load_stage(STAGE_FILE), "calibration": CALIBRATION, "settings": SETTINGS}
    period = {"stages": {"cons": elaborate_stage(record)}, "connectors": []}
    trellis = accrete({"periods": [], "inter_connectors": []}, period)
    sentence = (
        "stage 'cons' holds its settings and lacks its methods; no layer is bound after the "
        "settings; write Stage(record), which binds the sources of a record in order"
    )
    with pytest.raises(ValueError, match=f"^{re.escape(sentence)}$"):
        trellis["periods"][0]["stages"]["cons"].bind(SOURCES["methods"])


def test_stage_and_make_stage_name_one_class():
    with pytest.warns(FutureWarning, match="MakeStage is a former name"):
        former = bellman.stage.MakeStage
    assert former is Stage and elaboration.MakeStage is Stage
    assert Stage.__name__ == "Stage"
    assert "MakeStage" not in bellman.stage.__all__
    assert repr(taken()) == "Stage('cons', declared)"


def test_two_stages_holding_equal_levels_are_equal():
    assert taken("parameters") == taken("parameters")
    assert taken("parameters") != taken()
    assert taken() != taken().declared


def test_a_stage_has_no_hash():
    with pytest.raises(TypeError, match="unhashable"):
        hash(taken())


def test_a_stage_made_of_levels_answers_those_levels(settingized):
    levels = levels_of(settingized)
    assert list(levels) == ["declared", "parameterized", "methodized", "settingized"]
    assert stage_of_levels(levels) == settingized
    with pytest.raises(ValueError, match="methodized"):
        stage_of_levels({"declared": levels["declared"], "methodized": levels["methodized"]})
    with pytest.raises(TypeError, match="ElaboratedStage"):
        levels_of(settingized.declared)


def test_at_latest_levels_reads_each_stage_and_leaves_its_argument_unchanged(settingized):
    period = {"stages": {"cons": settingized}, "connectors": []}
    trellis = {"periods": [period], "inter_connectors": []}
    read = at_latest_levels(trellis)
    assert read["periods"][0]["stages"]["cons"] is settingized.settingized
    assert read["inter_connectors"] == [] and read["periods"][0]["connectors"] == []
    assert period["stages"]["cons"] is settingized
    assert at_latest_levels(settingized) is settingized.settingized


def test_copy_levels_keeps_the_sharing_among_the_levels_and_none_with_the_original(settingized):
    levels = levels_of(settingized)
    copied = copy_levels(levels)
    assert copied == levels

    def graphs(held):
        return [stored(level, "initial") for level in held.values()]

    shared = [left is right for left, right in zip(graphs(copied), graphs(copied)[1:])]
    assert shared == [True, False, True]
    assert not any(new is old for new in graphs(copied) for old in graphs(levels))
