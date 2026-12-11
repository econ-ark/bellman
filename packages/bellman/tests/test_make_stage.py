"""The layering call `bind`, on a `MakeStage` and on a level, and
`MakeStage`, one stage through its four levels: the layer a call binds, the
sources it refuses, the levels kept, the level a read goes to, and the former
names of the steps and of two levels, which answer with a warning."""

import copy
import pickle
import re
import warnings

import pytest
from application_files import ROOT

from bellman.refusals import ConstructionError
from bellman.stage import (
    ElaboratedStage,
    MakeStage,
    elaborate_stage,
    load_stage,
    to_model_explorer,
)
from bellman.stage.binding_verbs import calibrate, configure, methodize
from bellman.stage.levels import layers_held
from bellman.stage.sources import load_calibration, load_settings
from bellman.trellis import accrete

DECLARATION = ROOT / "applications/portfolio-choice/declaration"
STAGE_FILE = str(DECLARATION / "stages/cons/cons.bl")
# the source of each layer, in the order the layers are bound, and the level
# its step makes
SOURCES = {
    "parameters": str(DECLARATION / "calibration/portfolio.yml"),
    "methods": str(DECLARATION / "stages/cons/methods.bl"),
    "settings": str(DECLARATION / "settings/cons.yml"),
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
ANOTHER = "write MakeStage(record) to bind another source"
FIRST = "write stage.bind(parameters) first"


def taken(*layers):
    """A `MakeStage` of the consumption stage of the portfolio application
    with the steps of `layers` taken, each at its file of the application."""
    stage = MakeStage(load_stage(STAGE_FILE))
    for layer in layers:
        stage.bind(SOURCES[layer])
    return stage


@pytest.fixture(scope="module")
def settingized():
    """The `MakeStage` with its three steps taken, which no test changes."""
    return taken("parameters", "methods", "settings")


def test_the_declared_level_is_the_stage_of_the_stage_text_alone():
    record = load_stage(NO_PARAMETER, [METHODS_OF_NO_PARAMETER])
    stage = MakeStage(record)
    assert stage.declared == elaborate_stage(record, bind=False)
    assert "additions" not in stage.declared.provenance


@pytest.mark.parametrize("methods", [{}, []], ids=["empty-mapping", "empty-list"])
def test_a_record_without_sources_gives_the_declared_level_alone(methods):
    record = {**load_stage(STAGE_FILE), "methods": methods}
    assert repr(MakeStage(record)) == "MakeStage('cons', declared)"


def test_a_new_make_stage_takes_the_steps_of_the_sources_its_record_holds():
    record = {**load_stage(STAGE_FILE, [SOURCES["methods"]]), "calibration": {"ρ": 6.0}}
    stage = MakeStage(record)
    assert repr(stage) == "MakeStage('cons', methodized)"
    assert dict(stage.parameterized.bindings.calibration) == {"ρ": 6.0}


def test_a_step_before_a_source_of_the_record_takes_its_empty_source():
    stage = MakeStage(load_stage(NO_PARAMETER, [METHODS_OF_NO_PARAMETER]))
    assert repr(stage) == "MakeStage('bequest', methodized)"
    assert dict(stage.parameterized.bindings.calibration) == {}


def test_a_record_with_settings_alone_takes_the_empty_calibration_and_methods_first():
    stage = MakeStage({**load_stage(NO_PARAMETER), "settings": {"n_m": 8}})
    assert repr(stage) == "MakeStage('bequest', settingized)"
    assert not stage.methodized.provenance.get("additions")
    assert dict(stage.settingized.bindings.settings) == {"n_m": 8}


def test_a_record_with_methods_and_no_value_of_a_parameter_is_refused():
    with pytest.raises(ValueError, match="supplies no value"):
        MakeStage(load_stage(STAGE_FILE, [SOURCES["methods"]]))


def test_a_new_make_stage_leaves_its_record_unchanged_where_a_step_refuses():
    record = {
        **load_stage(STAGE_FILE, [SOURCES["methods"]]),
        "calibration": {"ρ": 6.0},
        "settings": {"nonsense": 1},
    }
    before = copy.deepcopy(record)
    with pytest.raises(ConstructionError, match="supplies no value"):
        MakeStage(record)
    assert record == before


def test_each_level_is_the_stage_that_bind_returns_on_the_level_before(settingized):
    level = elaborate_stage(load_stage(STAGE_FILE), bind=False)
    assert settingized.declared == level
    for layer, name in LEVEL_OF.items():
        level = level.bind(SOURCES[layer])
        assert getattr(settingized, name) == level
    assert repr(settingized) == "MakeStage('cons', settingized)"


@pytest.mark.parametrize(
    "layers",
    [(), ("parameters",), ("parameters", "methods"), ("parameters", "methods", "settings")],
    ids=["declared", "parameterized", "methodized", "settingized"],
)
def test_a_read_goes_to_the_level_made_last(layers):
    stage = taken(*layers)
    latest = getattr(stage, LEVEL_OF[layers[-1]] if layers else "declared")
    assert stage.dcsn.version is latest
    assert stage["c"] == latest.dcsn["c"]
    assert str(stage) == str(latest)


def test_a_step_returns_the_make_stage():
    stage = taken()
    assert stage.bind(SOURCES["parameters"]) is stage


def test_discard_returns_the_make_stage(settingized):
    assert settingized.discard() is settingized


@pytest.mark.parametrize(
    "layers, source, sentence",
    [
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
            "settings under a section `settings:`, or MakeStage(record) to bind other "
            "parameter values",
        ),
    ],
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
def test_bind_refuses_a_source_of_another_layer_and_says_what_to_write(layers, source, sentence):
    stage = taken(*layers)
    held = repr(stage)
    with pytest.raises(ValueError, match=re.escape(sentence)):
        stage.bind(source)
    assert repr(stage) == held


def test_a_settings_section_is_bound_as_written_where_a_key_names_a_parameter():
    stage = taken("parameters", "methods").bind({"settings": {**SETTINGS, "ρ": 3.0}})
    assert repr(stage) == "MakeStage('cons', settingized)"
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
        "MakeStage(record), which binds the sources of a record in order"
    )
    with pytest.raises(ValueError, match=re.escape(sentence)):
        level.bind(missing)


def test_supply_names_make_stage_for_a_level_holding_its_settings_without_its_methods():
    record = {**load_stage(STAGE_FILE), "calibration": CALIBRATION, "settings": SETTINGS}
    sentence = (
        "this stage lacks its methods, and no layer is bound after its settings; write "
        "MakeStage(record)"
    )
    with pytest.raises(ConstructionError, match=re.escape(sentence)):
        elaborate_stage(record).supply({})


def test_a_level_holding_its_settings_names_make_stage_for_a_layer_it_lacks():
    level = elaborate_stage({**load_stage(STAGE_FILE), "calibration": {}, "settings": SETTINGS})
    call = "stage = MakeStage(record)"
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
    bound = level.bind(SOURCES["parameters"]).bind(SOURCES["settings"])
    assert bound.bindings == settingized.bindings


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
    stage = MakeStage(load_stage(NO_PARAMETER))
    stage.bind(empty).bind([]).bind(empty)
    assert repr(stage) == "MakeStage('bequest', settingized)"
    assert dict(stage.parameterized.bindings.calibration) == {}
    assert stage.settingized == stage.declared.bind(empty).bind([]).bind(empty)


def test_a_stage_without_a_parameter_is_told_to_bind_the_empty_parameters_first():
    stage = MakeStage(load_stage(NO_PARAMETER))
    with pytest.raises(ValueError, match=re.escape("write stage.bind({}) first")):
        stage.bind(METHODS_OF_NO_PARAMETER)


def test_supply_admits_a_stage_bound_with_a_methods_file_that_types_no_method():
    stage = MakeStage(load_stage(NO_PARAMETER))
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
    assert repr(stage) == "MakeStage('cons', declared)"


def test_a_setting_refused_by_a_new_make_stage_names_the_place_of_its_key():
    record = {
        **load_stage(STAGE_FILE, [SOURCES["methods"]]),
        "calibration": CALIBRATION,
        # the values of the settings file of cons, with `n_a` outside its set ℕ
        "settings": {**SETTINGS, "n_a": 2.5},
    }
    record["provenance"] = {
        **record["provenance"],
        "source_lists": {"settings": [{"path": SOURCES["settings"]}]},
    }
    with pytest.raises(ConstructionError) as refused:
        MakeStage(record)
    # the role, the file, the line 8 and the column 3 at which the key `n_a`
    # stands under `settings:`
    place = ("rejected setting", SOURCES["settings"], 8, 3)
    assert tuple(refused.value.related[0])[:4] == place


def test_no_attribute_of_a_make_stage_is_assigned(settingized):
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
        made = getattr(level, operator.__name__)(SOURCES[layer])
    assert made == operator(level, SOURCES[layer])
    assert caught[0].filename == __file__


def test_a_former_method_of_a_level_takes_its_source_under_the_name_its_operator_gives():
    declared = taken().declared
    with pytest.warns(FutureWarning):
        made = declared.calibrate(calibration_source=SOURCES["parameters"])
    assert made == calibrate(declared, SOURCES["parameters"])


def test_a_former_method_of_a_level_binds_its_layer_before_an_earlier_one():
    with pytest.warns(FutureWarning):
        made = taken().declared.methodize(SOURCES["methods"])
    assert layers_held(made) == ("methods",)


@pytest.mark.parametrize(
    "order",
    [("parameters", "methods", "settings"), ("methods", "parameters", "settings")],
    ids=["in-the-layer-order", "the-methods-first"],
)
def test_the_former_methods_of_a_level_in_a_chain_bind_what_bind_binds(settingized, order):
    level = taken().declared
    with pytest.warns(FutureWarning):
        for layer in order:
            level = getattr(level, FORMER_METHOD[layer].__name__)(SOURCES[layer])
    assert level.bindings == settingized.bindings
    assert str(level) == str(settingized)


def test_a_former_method_of_the_stage_class_is_found_by_its_qualified_name():
    assert pickle.loads(pickle.dumps(ElaboratedStage.calibrate)) is ElaboratedStage.calibrate


def test_the_former_methods_of_a_make_stage_take_its_steps_and_warn_at_the_call(settingized):
    stage = taken()
    for layer, operator in FORMER_METHOD.items():
        written = f"stage.{operator.__name__}(source)"
        with pytest.warns(FutureWarning, match=former(written, "stage.bind(source)")) as caught:
            assert getattr(stage, operator.__name__)(SOURCES[layer]) is stage
        assert caught[0].filename == __file__
    assert stage.settingized == settingized.settingized


def test_the_former_methods_of_a_make_stage_take_their_sources_by_name(settingized):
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
def test_a_former_method_of_a_make_stage_is_refused_as_bind_refuses_its_layer(
    layers, layer, sentence
):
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
def test_a_former_level_name_of_a_make_stage_answers_its_level_and_warns(
    settingized, name, present
):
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
    other = copy.copy(stage)
    other.bind(SOURCES["methods"])
    assert (repr(stage), repr(other)) == (
        "MakeStage('cons', parameterized)",
        "MakeStage('cons', methodized)",
    )
    assert other.parameterized == stage.parameterized
    assert other.parameterized is not stage.parameterized


def test_the_model_explorer_reads_a_make_stage_as_the_level_made_last(settingized):
    assert to_model_explorer(settingized) == to_model_explorer(settingized.settingized)


def test_a_period_takes_a_make_stage_as_the_level_made_last(settingized):
    period = {"stages": {"cons": settingized}, "connectors": []}
    trellis = accrete({"periods": [], "inter_connectors": []}, period)
    held = trellis["periods"][0]["stages"]["cons"]
    assert isinstance(held, ElaboratedStage)
    assert held.bindings == settingized.bindings
