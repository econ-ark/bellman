"""The three layering steps, each a call `stage.bind(source)`, and the three
operators that `bind` applies, `calibrate`, `methodize` and `configure`: the
parameters and settings that they bind, the tables `stage.par` and
`stage.settings`, the versions of a stage, the answers that a copy of a stage
carries, and the settings that the stages of a period share."""

import copy
import gc
import types
from operator import attrgetter

import pytest
import yaml
from application_files import (
    FIRST_CALIBRATIONS,
    METHODS_SOURCES_BY_STAGE,
    SETTINGS_SOURCES_BY_STAGE,
    STAGES_WITH_BINDINGS,
    TENURE_CALIBRATION,
)
from discopy.frobenius import Bubble
from printed_text import cards_of_every_handle
from stage_builders import stage_from_text
from stage_graphs import GRAPH_TRIPLES
from stage_texts import SAVINGS_GRID_VALUES, SMALL_CONS, SMALL_CONS_METHODS, changed, corpus_text
from two_sets import one_row_by_default

from bellman.factory.period_parameters import shared_parameters
from bellman.factory.trellis import positions
from bellman.fold.block_lines import symbols
from bellman.native.hypergraphs import copy_native
from bellman.native.labels import is_wiring
from bellman.native.versions import stored
from bellman.refusal_examples import INVERSE_EULER
from bellman.refusals import ConstructionError, FactoryError, NotConstructed
from bellman.stage import to_source
from bellman.stage.binding_verbs import calibrate, configure, methodize
from bellman.stage.grains import graph_of, operators_of
from bellman.stage.kernels import kernel_of
from bellman.stage.sources import load_settings
from bellman.trellis import configure_trellis

# the attributes of the table of parameters and one of Python's protocol
# names, which `dir` lists beside the parameters; a parameter that has one of
# these names is read by its key alone
TABLE_ATTRIBUTES = {"version", "list", "view", "keys", "items", "values", "get", "__getitem__"}


# the layers in the order in which a stage binds them, each by the key of its
# source in `cons_sources`
LAYER_ORDER = ("calibration", "methods", "settings")


@pytest.fixture(scope="module")
def cons_with_three_more_parameters():
    """The stage of `cons` with three more parameters, calibrated: `list`, the
    name of a verb of the table, `lambda`, a keyword of Python, and `ℓ`."""
    declared = "ρ : [1, inf)\n"
    text = changed(
        corpus_text("cons"), (declared, declared + "list : ℝ₊₊\nlambda : ℝ₊₊\nℓ : ℝ₊₊\n")
    )
    stage = stage_from_text(text, "cons_named.bl")
    return stage.bind({"ρ": 6.0, "list": 2.0, "lambda": 3.0, "ℓ": 4.0})


@pytest.fixture(scope="module")
def cons_with_a_setting_named_n_points(cons_methodized, cons_specified):
    """The methodized `cons` with the setting values of `cons_specified` and
    a value of `n-points`, a name that is no Python identifier."""
    setting_values = {name: record.value for name, record in cons_specified.settings.items()}
    return cons_methodized.bind({**setting_values, "n-points": 5})


@pytest.fixture(scope="module")
def egm_stage_with_setting_values(egm_stage_with_savings_grid_settings):
    """`egm_stage_with_savings_grid_settings` with values of its seven
    settings and of `n_k`, a name that no file declares."""
    return configure(
        egm_stage_with_savings_grid_settings, {"settings": {**SAVINGS_GRID_VALUES, "n_k": 8}}
    )


@pytest.fixture(scope="module")
def cons_calibrated_from_a_mapping(cons_methodized, cons_sources):
    """The methodized `cons` calibrated from the mapping that the
    application's calibration file holds."""
    values = yaml.safe_load(cons_sources["calibration"].read_text(encoding="utf-8"))
    return calibrate(cons_methodized, values)


@pytest.fixture(scope="module")
def cons_with_an_unread_setting(cons):
    """`cons` methodized by `SMALL_CONS_METHODS`, with values of its three
    grid settings and of one more setting, `unused`, that nothing reads."""
    settings = {"n_m": 8, "m_min": 0.1, "m_max": 10.0, "unused": 99}
    return configure(methodize(cons, SMALL_CONS_METHODS), {"settings": settings})


@pytest.fixture(scope="module")
def versions_with_settings_bound_once_and_twice():
    """`versions_with_settings_bound_once_and_twice(name, stage)`: `stage`
    methodized with settings, and that version with other settings."""
    made = {}

    def make(name, stage):
        if name not in made:
            methodized = methodize(stage, METHODS_SOURCES_BY_STAGE[name])
            first = configure(methodized, SETTINGS_SOURCES_BY_STAGE[name])
            changed = {**load_settings(SETTINGS_SOURCES_BY_STAGE[name]), "n_m": 33}
            made[name] = (first, configure(first, changed))
        return made[name]

    return make


def stage_with_the_layers_before(stage, sources, layer):
    """`stage` with the layers bound that come before `layer` in
    `LAYER_ORDER`, each from its source in `sources`."""
    for earlier in LAYER_ORDER[: LAYER_ORDER.index(layer)]:
        stage = stage.bind(sources[earlier])
    return stage


def three_bindings(stage):
    """The calibration, the settings and the methods files that `stage`
    holds, by the name of each binding."""
    return {
        "calibration": stage.bindings.calibration,
        "settings": stage.bindings.settings,
        "methods": stage.provenance.get("additions"),
    }


# A version keeps the answers that it has computed, such as its graphs at each
# grain, the wire table that its drawings read, the construction table of its
# definitions, the places of its boxes and the bubbles of its graphs, under
# the attribute `_kept`; `copy_native` copies them into the copy, rewritten to
# refer to the objects of the copy.
def ask_every_answer(version):
    """Ask `version` for every graph that it constructs, every kernel, every
    builder's primitives and card, its conditions and its diagnostics."""
    for level, direction, grain in GRAPH_TRIPLES:
        try:
            graph_of(version, level, direction, grain)
        except NotConstructed:
            continue
    for box in operators_of(version):
        kernel_of(version, box.name)
    for graph in (version.builder.bwd, version.builder.fwd):
        try:
            builders = graph.graph.boxes
        except NotConstructed:
            continue
        for box in builders:
            graph[box.name].primitives.list()
            str(graph[box.name].math)
    version.obligations()
    version.diagnostics()


@pytest.fixture(scope="module")
def tenure_and_its_calibrated_copy():
    """The tenure stage, asked for every answer and then calibrated, and the
    copy of it that `copy_native` makes, which carries those answers."""
    version = stage_from_text(corpus_text("tenure"), "tenure.bl")
    ask_every_answer(version)
    return version, copy_native(version.bind(TENURE_CALIBRATION))


def ask_the_graphs_of_the_carried_places_and_bubbles(calibrated_copy):
    """Ask `calibrated_copy` for its graph at the grain of each place and of
    each bubble that it carries, as the tests of the places and bubbles do."""
    # a test that reads the carried answers reads them after these calls
    kept = vars(calibrated_copy)["_kept"]
    for place in kept["places"]:
        graph_of(calibrated_copy, place.level, place.direction, place.grain)
    for key in [key for key in kept if isinstance(key, tuple) and key[0] == "bubble"]:
        graph_of(calibrated_copy, key[1], key[2], key[4])


def boxes_with_those_in_bubbles(graph):
    """Every box of a graph, the boxes inside its bubbles included."""
    found, pending = [], list(graph.boxes)
    while pending:
        box = pending.pop()
        found.append(box)
        if isinstance(box, Bubble):
            pending.extend(box.arg.boxes)
    return found


def is_one_of(box, boxes):
    """Whether `box` is, as an object, one of `boxes`."""
    return any(box is other for other in boxes)


def objects_held(value):
    """The ids of `value` and of the objects that it holds, except strings,
    numbers, classes, functions, modules and shared empty containers."""
    shared = (
        str,
        bytes,
        int,
        float,
        complex,
        type,
        type(None),
        types.FunctionType,
        types.BuiltinFunctionType,
        types.MethodType,
        types.ModuleType,
    )
    found, pending = set(), [value]
    while pending:
        item = pending.pop()
        if (
            isinstance(item, shared)
            or type(item) in (tuple, frozenset)
            and not item
            or id(item) in found
        ):
            continue
        found.add(id(item))
        pending.extend(gc.get_referents(item))
    return found


def small_cons_bound_after_printing():
    """The cards of the small stage `cons` printed while symbolic, and the
    stage, calibrated, printed again and then methodized."""
    stage = stage_from_text(SMALL_CONS, "cons.bl")
    before = cards_of_every_handle(stage)
    stage = stage.bind(FIRST_CALIBRATIONS["cons"])
    cards_of_every_handle(stage)
    return before, stage.bind(SMALL_CONS_METHODS)


def one_period(*placed):
    """The record of a trellis of one period whose stages, placed by hand
    under the keys `a` and `b`, are `placed`, with no connector."""
    return {
        "periods": [{"stages": dict(zip("ab", placed)), "connectors": []}],
        "inter_connectors": [],
    }


# --- the tables stage.par and stage.settings ---


# the calibration file of `cons_sources` gives ρ the value 6.0, and its
# settings file gives n_a the value 800; `cons_calibrated` binds the first
# file, and `cons_specified` binds both
@pytest.mark.parametrize(
    "version, table, name, value",
    [
        ("cons_calibrated", "par", "ρ", 6.0),
        ("cons_specified", "par", "ρ", 6.0),
        ("cons_specified", "settings", "n_a", 800),
    ],
    ids=["parameter-calibrated", "parameter-specified", "setting-specified"],
)
def test_an_entry_read_as_an_attribute_answers_the_value_that_its_record_holds(
    request, version, table, name, value
):
    entries = getattr(request.getfixturevalue(version), table)
    assert getattr(entries, name) == entries[name].value == value
    assert isinstance(getattr(entries, name), type(value))


@pytest.mark.parametrize(
    "version, table, name, printed",
    [
        ("cons_calibrated", "par", "ρ", "ρ = 6.0 : [1, inf)"),
        (
            "cons_specified",
            "settings",
            "n_a",
            "n_a = 800 : ℕ, read at policy by !egm for its grid !Cartesian",
        ),
        (
            "egm_stage_with_savings_grid_settings",
            "settings",
            "n_a",
            "n_a : ℕ, unbound, read at policy by !egm for its grid !Cartesian",
        ),
    ],
    ids=["parameter-calibrated", "setting-specified", "setting-declared-and-unbound"],
)
def test_the_record_of_an_entry_prints_its_value_its_set_and_its_readers_on_one_line(
    request, version, table, name, printed
):
    entries = getattr(request.getfixturevalue(version), table)
    assert str(entries[name]) == printed


def test_reading_a_parameter_stores_nothing_on_the_table_or_the_stage(cons_calibrated):
    table = cons_calibrated.par
    held = set(vars(cons_calibrated))
    # the reads whose effect the test checks
    table.ρ, table["ρ"].value, str(table["ρ"])
    assert vars(table) == {"version": cons_calibrated}
    assert set(vars(cons_calibrated)) == held


@pytest.mark.parametrize(
    "version", ["cons", "cons_methodized_without_calibration"], ids=["symbolic", "methods-alone"]
)
def test_an_unbound_parameter_is_refused_as_an_attribute_and_its_record_read_by_the_key(
    request, version
):
    table = request.getfixturevalue(version).par
    with pytest.raises(AttributeError) as refused:
        table.ρ
    assert str(refused.value) == (
        "stage 'cons': the parameter 'ρ' has no value on this version, which no calibration "
        'has bound; stage.par["ρ"] answers its record, and stage = stage.bind(parameters) binds '
        "its value"
    )
    assert not hasattr(table, "ρ")
    assert str(table["ρ"]) == "ρ : [1, inf), unbound"


@pytest.mark.parametrize(
    "version, table, name, message",
    [
        (
            "cons_calibrated",
            "par",
            "rho",
            "stage 'cons': 'rho' is no parameter of the stage; a parameter is read by the "
            "name the file declares, and the parameters are ρ",
        ),
        (
            "cons",
            "settings",
            "n_a",
            "stage 'cons': 'n_a' is no setting of this version; its settings are none; a "
            "setting is declared in the methods file, and stage = stage.bind(settings) values it",
        ),
    ],
    ids=["no-such-parameter", "no-setting-on-a-stage-without-methods"],
)
def test_reading_a_name_that_a_table_lacks_raises_an_attribute_error_that_gives_the_reason(
    request, version, table, name, message
):
    entries = getattr(request.getfixturevalue(version), table)
    with pytest.raises(AttributeError) as refused:
        getattr(entries, name)
    assert str(refused.value) == message
    assert not hasattr(entries, name)
    assert getattr(entries, name, None) is None


def test_a_shallow_copy_of_the_table_of_parameters_answers_as_the_table_does(cons_calibrated):
    # `copy.copy` asks the table for names of Python's protocols
    assert copy.copy(cons_calibrated.par).ρ == 6.0


def test_the_verb_list_answers_the_table_on_a_stage_with_a_parameter_named_list(
    cons_with_three_more_parameters,
):
    table = cons_with_three_more_parameters.par
    assert str(table.list()) == str(table)


def test_the_docstring_of_the_attribute_read_of_a_parameter_names_each_table_attribute(
    cons_calibrated,
):
    # under the name of an attribute of the table, a parameter is read by its
    # key alone
    table_type = type(cons_calibrated.par)
    own = {name for name in dir(table_type) if not name.startswith("_")} | {"version"}
    written = table_type.__getattr__.__doc__
    assert [name for name in sorted(own) if f"`{name}`" not in written] == []


@pytest.mark.parametrize(
    "version, table, name",
    [
        ("cons", "par", "ρ"),
        ("cons_calibrated", "par", "ρ"),
        ("cons_specified", "settings", "n_a"),
    ],
    ids=["parameter-symbolic", "parameter-calibrated", "setting-specified"],
)
def test_completion_lists_each_entry_beside_the_attributes_and_the_protocol_names_of_the_table(
    request, version, table, name
):
    entries = getattr(request.getfixturevalue(version), table)
    listed = dir(entries)
    assert name in listed and set(object.__dir__(entries)) <= set(listed)


def test_completion_lists_the_table_attributes_on_a_stage_with_a_parameter_named_list(
    cons_with_three_more_parameters,
):
    assert TABLE_ATTRIBUTES | {"ρ"} <= set(dir(cons_with_three_more_parameters.par))


@pytest.mark.parametrize(
    "version, table, written, left_out",
    [
        ("cons_with_three_more_parameters", "par", "ρ", "lambda"),
        ("cons_with_three_more_parameters", "par", "ρ", "ℓ"),
        ("cons_with_a_setting_named_n_points", "settings", "n_a", "n-points"),
    ],
    ids=["parameter-named-lambda", "parameter-that-python-reads-as-l", "setting-with-a-hyphen"],
)
def test_completion_lists_a_name_written_after_a_dot_and_leaves_out_one_that_cannot_be(
    request, version, table, written, left_out
):
    listed = dir(getattr(request.getfixturevalue(version), table))
    assert written in listed
    assert left_out not in listed


@pytest.mark.parametrize(
    "version, table, name, value",
    [
        ("cons_with_three_more_parameters", "par", "lambda", 3.0),
        ("cons_with_three_more_parameters", "par", "ℓ", 4.0),
        ("cons_with_a_setting_named_n_points", "settings", "n-points", 5),
    ],
    ids=["parameter-named-lambda", "parameter-that-python-reads-as-l", "setting-with-a-hyphen"],
)
def test_getattr_reads_an_entry_whose_name_cannot_be_written_after_a_dot(
    request, version, table, name, value
):
    entries = getattr(request.getfixturevalue(version), table)
    assert getattr(entries, name) == entries[name].value == value


def test_the_settings_table_of_a_stage_without_methods_lists_no_setting(cons):
    assert cons.settings.list() == ()


def test_the_settings_listing_gives_declared_then_undeclared_names_with_their_values(
    cons_specified,
):
    rows = cons_specified.settings.list()
    declared = ["n_a", "a_min", "a_max", "n_m", "m_min", "m_max"]
    setting_values = cons_specified.bindings.settings
    assert [row["name"] for row in rows] == declared + [
        name for name in setting_values if name not in declared
    ]
    assert all(row["value"] == setting_values[row["name"]] for row in rows)


def test_a_row_of_the_settings_listing_cannot_be_changed(cons_specified):
    rows = cons_specified.settings.list()
    with pytest.raises(TypeError):
        rows[0]["name"] = "renamed"


def test_the_settings_listing_gives_each_setting_its_readers_or_empty_texts_where_none_reads_it(
    cons_with_an_unread_setting,
):
    rows = cons_with_an_unread_setting.settings.list()
    assert [row["name"] for row in rows] == ["n_m", "m_min", "m_max", "unused"]
    assert [(row["read at"], row["by"], row["grid"]) for row in rows[:3]] == [
        ("cntn_to_dcsn.evaluate", "!Linear", "!Cartesian")
    ] * 3
    assert (rows[3]["read at"], rows[3]["by"], rows[3]["grid"]) == ("", "", "")


def test_the_sheet_of_a_stage_names_each_setting_that_it_binds(cons_with_an_unread_setting):
    sheet = str(cons_with_an_unread_setting)
    assert [name for name in ("n_m", "m_min", "m_max", "unused") if name not in sheet] == []


@pytest.mark.parametrize(
    "version, settings",
    [
        ("egm_stage_with_savings_grid_settings", list(SAVINGS_GRID_VALUES)),
        ("egm_stage_with_setting_values", [*SAVINGS_GRID_VALUES, "n_k"]),
    ],
    ids=["before-settingization", "after-settingization"],
)
def test_a_declared_setting_is_listed_by_settings_and_never_by_par(request, version, settings):
    stage = request.getfixturevalue(version)
    assert list(stage.par) == []
    assert list(stage.settings) == settings


def test_the_view_of_a_stage_shows_the_settings_that_its_methods_file_declares(
    egm_stage_with_savings_grid_settings,
):
    view = egm_stage_with_savings_grid_settings.view()
    assert [text for text in ("settings", "n_a : ℕ") if text not in view] == []


def test_configure_binds_the_declared_settings_at_the_values_given(egm_stage_with_setting_values):
    rows = egm_stage_with_setting_values.settings.list()
    # `SAVINGS_GRID_VALUES` gives n_a the value 30 and a_min the value 0.0
    assert [(row["name"], to_source(row["domain"]), row["value"]) for row in rows[:2]] == [
        ("n_a", "ℕ", 30),
        ("a_min", "ℝ₊", 0.0),
    ]
    assert egm_stage_with_setting_values.settings.n_a == 30


def test_a_value_for_a_name_that_no_file_declares_is_listed_with_no_set_and_no_reader(
    egm_stage_with_setting_values,
):
    rows = egm_stage_with_setting_values.settings.list()
    assert (rows[-1]["name"], rows[-1]["domain"], rows[-1]["read at"]) == ("n_k", None, "")


# --- parameterization and settingization ---


def test_a_calibration_records_its_operation_and_its_source_alike_for_a_file_or_a_mapping(
    cons_calibrated, cons_calibrated_from_a_mapping
):
    from_file, from_mapping = cons_calibrated.provenance, cons_calibrated_from_a_mapping.provenance
    assert from_file["operation"] == from_mapping["operation"] == "calibrate"
    assert from_file["source"]["sha256"] == from_mapping["source"]["sha256"]


def test_calibrate_refuses_a_source_without_a_value_for_a_parameter_at_its_declaration(cons):
    # `cons.bl` declares ρ on its line 6
    with pytest.raises(
        ValueError,
        match=r"parameter 'ρ' \(address "
        r"'applications/portfolio-choice/declaration/stages/cons/cons\.bl:6'\): "
        r"the calibration source supplies no value for it.*write `ρ: <value>`",
    ):
        cons.bind({})


def test_calibrate_refuses_a_value_outside_the_declared_set_of_its_parameter(cons):
    with pytest.raises(
        ValueError,
        match=r"the value 0.5 lies outside the declared set \[1, inf\).*write a value in "
        r"\[1, inf\)",
    ):
        cons.bind({"ρ": 0.5})


def test_the_settings_of_the_methodized_cons_are_the_six_that_its_methods_declare(
    cons_methodized,
):
    assert tuple(symbols(cons_methodized)["settings"]) == (
        "n_a",
        "a_min",
        "a_max",
        "n_m",
        "m_min",
        "m_max",
    )


@pytest.mark.parametrize(
    ("source", "first"),
    [
        ({"n_m": 10, "n_a": 10, "a_min": 0.1, "a_max": 1.0}, "m_min"),
        ({}, "n_a"),
    ],
    ids=["source-without-m-min-and-m-max", "empty-source"],
)
def test_configure_refuses_a_source_that_leaves_declared_settings_without_a_value(
    cons_methodized, source, first
):
    with pytest.raises(
        ValueError,
        match=rf"setting '{first}': the settings source supplies no value for it.*"
        rf"write `{first}: <value>`",
    ):
        cons_methodized.bind(source)


def test_a_settingization_after_a_refused_one_binds_each_setting_with_its_readers(
    cons_methodized,
):
    with pytest.raises(
        ValueError, match="setting 'm_max': the settings source supplies no value for it"
    ):
        cons_methodized.bind({"n_a": 10, "a_min": 0.0, "a_max": 5.0, "n_m": 10, "m_min": 0.1})
    stage = cons_methodized.bind(
        {"n_a": 10, "a_min": 0.0, "a_max": 5.0, "n_m": 10, "m_min": 0.1, "m_max": 9.0}
    )
    assert (
        str(stage.settings["n_a"])
        == "n_a = 10 : ℕ, read at policy by !egm for its grid !Cartesian"
    )
    assert [row["read at"] for row in stage.settings.list() if row["name"] == "m_min"] == [
        "cntn_to_dcsn.evaluate"
    ]


@pytest.mark.parametrize("name", one_row_by_default(STAGES_WITH_BINDINGS))
def test_a_second_call_of_configure_keeps_the_methods_bound_before(
    request, name, versions_with_settings_bound_once_and_twice
):
    first, twice = versions_with_settings_bound_once_and_twice(name, request.getfixturevalue(name))
    assert str(twice.methods) == str(first.methods)


def test_a_second_call_of_configure_keeps_the_rows_of_the_methods_file(
    cons, versions_with_settings_bound_once_and_twice
):
    first, twice = versions_with_settings_bound_once_and_twice("cons", cons)
    rows = list(first.builder.policy.list())
    assert rows != list(cons.builder.policy.list())
    assert list(twice.builder.policy.list()) == rows


@pytest.mark.parametrize(
    "boolean_set, accepted, refused",
    [
        ("{true, false}", False, 0),
        ("{true, false}", True, 1),
        ("{true}", True, False),
        ("{true}", True, 1),
    ],
    ids=[
        "true-or-false-binds-false-and-refuses-0",
        "true-or-false-binds-true-and-refuses-1",
        "true-alone-binds-true-and-refuses-false",
        "true-alone-binds-true-and-refuses-1",
    ],
)
def test_a_boolean_setting_binds_a_boolean_of_its_set_and_refuses_any_other_value(
    cons, boolean_set, accepted, refused
):
    addition = {
        "text": f"@methods: cons\nflag : {boolean_set}\n"
        "policy.evaluate.method : !Linear(option=flag)\n",
        "origin": "booleans.methods.bl",
    }
    stage_with_the_flag = configure(methodize(cons, addition), {"flag": accepted})
    assert stage_with_the_flag.settings["flag"].value is accepted
    stage = methodize(cons, addition)
    # Python's `False == 0` is no membership in a set of booleans
    with pytest.raises(ConstructionError) as error:
        configure(stage, {"flag": refused})
    assert error.value.rule == "setting-outside-set"
    assert "flag" in error.value.message


@pytest.mark.parametrize(
    "values, rule, line, words",
    [
        (
            {**SAVINGS_GRID_VALUES, "a_min": -1.0},
            "setting-outside-set",
            3,
            ("'a_min'", "-1.0", "ℝ₊"),
        ),
        ({**SAVINGS_GRID_VALUES, "n_a": 2.5}, "setting-outside-set", 2, ("'n_a'", "2.5", "ℕ")),
        (
            {name: value for name, value in SAVINGS_GRID_VALUES.items() if name != "n_m"},
            "setting-unvalued",
            6,
            ("'n_m'", "`n_m: <value>`"),
        ),
    ],
    ids=["negative-lower-bound", "count-that-is-no-natural-number", "count-without-a-value"],
)
def test_configure_refuses_a_setting_at_its_declaration_in_the_methods_file(
    egm_stage_with_savings_grid_settings, values, rule, line, words
):
    # the methods file declares n_a on its second line, a_min on its third
    # and n_m on its sixth
    with pytest.raises(ConstructionError) as refused:
        configure(egm_stage_with_savings_grid_settings, {"settings": values})
    error = refused.value
    assert (error.rule, error.file, error.line, error.address) == (
        rule,
        "methods.bl",
        line,
        f"methods.bl:{line}",
    )
    assert [word for word in words if word not in error.message] == []


# --- the versions of a stage ---


@pytest.mark.parametrize(
    "version, short_form",
    [
        ("cons", "ElaboratedStage('cons', symbolic)"),
        ("cons_calibrated", "ElaboratedStage('cons', calibrated)"),
        ("cons_methodized", "ElaboratedStage('cons', methodized)"),
        ("cons_specified", "ElaboratedStage('cons', specified)"),
        ("cons_methodized_without_calibration", "ElaboratedStage('cons', methods)"),
    ],
    ids=["symbolic", "calibrated", "methodized", "specified", "methods-alone"],
)
def test_the_short_form_of_a_version_names_what_it_binds(request, version, short_form):
    assert repr(request.getfixturevalue(version)) == short_form


@pytest.mark.parametrize("layer", LAYER_ORDER)
def test_bind_returns_a_new_stage_and_leaves_the_stage_it_is_called_on_unchanged(
    cons, cons_sources, layer
):
    stage = stage_with_the_layers_before(cons, cons_sources, layer)
    before = three_bindings(stage), stage.view()
    new_stage = stage.bind(cons_sources[layer])
    assert new_stage is not stage
    assert (three_bindings(stage), stage.view()) == before


@pytest.mark.parametrize("layer", ["calibration", "settings"])
def test_a_step_that_binds_values_keeps_the_graphs_and_the_definition_records(
    cons, cons_sources, layer
):
    # the four graphs of a stage: its two initial diagrams and its two
    # builders graphs
    views = ("initial.backward", "initial.forward", "builder.bwd", "builder.fwd")
    stage = stage_with_the_layers_before(cons, cons_sources, layer)
    graphs = [attrgetter(view)(stage).graph for view in views]
    records = tuple(held.record for held in stage.definitions.values())
    new_stage = stage.bind(cons_sources[layer])
    assert all(attrgetter(view)(new_stage).graph is graph for view, graph in zip(views, graphs))
    assert all(a.record is b for a, b in zip(new_stage.definitions.values(), records, strict=True))


def test_the_construction_table_that_a_copied_stage_carries_holds_its_own_records(
    tenure_and_its_calibrated_copy,
):
    _, calibrated_copy = tenure_and_its_calibrated_copy
    definitions = stored(calibrated_copy, "definitions")
    assert all(
        record is definitions[record.identity]
        for record in vars(calibrated_copy)["_kept"]["table"].definitions
    )


def test_every_box_of_the_carried_places_is_a_box_of_the_graph_of_the_copy_at_that_grain(
    tenure_and_its_calibrated_copy,
):
    _, calibrated_copy = tenure_and_its_calibrated_copy
    places = vars(calibrated_copy)["_kept"]["places"]
    assert places and all(
        is_one_of(
            place.box,
            boxes_with_those_in_bubbles(
                graph_of(calibrated_copy, place.level, place.direction, place.grain)
            ),
        )
        for place in places
    )


def test_every_box_but_wiring_in_a_carried_bubble_is_a_box_of_the_graph_of_the_copy_at_its_grain(
    tenure_and_its_calibrated_copy,
):
    _, calibrated_copy = tenure_and_its_calibrated_copy
    bubbles = [
        (key, bubble)
        for key, bubble in vars(calibrated_copy)["_kept"].items()
        if isinstance(key, tuple) and key[0] == "bubble"
    ]
    assert bubbles and all(
        is_one_of(
            box, boxes_with_those_in_bubbles(graph_of(calibrated_copy, key[1], key[2], key[4]))
        )
        for key, bubble in bubbles
        for box in bubble.arg.boxes
        if not is_wiring(box)
    )


@pytest.mark.parametrize("direction", ["backward", "forward"])
@pytest.mark.parametrize("grain", ["primitive", "node", "combined", "factored"])
def test_a_carried_initial_diagram_holds_as_many_boxes_of_its_stored_diagram_as_the_original(
    tenure_and_its_calibrated_copy, direction, grain
):
    version, calibrated_copy = tenure_and_its_calibrated_copy
    ask_the_graphs_of_the_carried_places_and_bubbles(calibrated_copy)
    key = ("graph", "initial", direction, grain)
    boxes_of_the_copy = [
        box
        for box in boxes_with_those_in_bubbles(vars(calibrated_copy)["_kept"][key])
        if is_one_of(
            box,
            boxes_with_those_in_bubbles(getattr(stored(calibrated_copy, "initial"), direction)),
        )
    ]
    boxes_of_the_original = [
        box
        for box in boxes_with_those_in_bubbles(vars(version)["_kept"][key])
        if is_one_of(
            box, boxes_with_those_in_bubbles(getattr(stored(version, "initial"), direction))
        )
    ]
    assert boxes_of_the_copy and len(boxes_of_the_copy) == len(boxes_of_the_original)


def test_no_object_that_the_carried_answers_hold_is_an_object_of_the_original(
    tenure_and_its_calibrated_copy,
):
    version, calibrated_copy = tenure_and_its_calibrated_copy
    ask_the_graphs_of_the_carried_places_and_bubbles(calibrated_copy)
    assert objects_held(vars(calibrated_copy)["_kept"]) & objects_held(vars(version)) == set()


def test_a_bound_stage_prints_its_own_cards_as_a_fresh_elaboration_bound_alike():
    before, methodized = small_cons_bound_after_printing()
    fresh = (
        stage_from_text(SMALL_CONS, "cons.bl")
        .bind(FIRST_CALIBRATIONS["cons"])
        .bind(SMALL_CONS_METHODS)
    )
    printed = cards_of_every_handle(methodized)
    assert printed == cards_of_every_handle(fresh)
    # the first calibration of `cons`, `FIRST_CALIBRATIONS["cons"]`, gives ρ
    # the value 6.0
    parameter = [text for title, text, _ in printed if title == "cons:parameter:ρ"]
    assert len(parameter) == 1 and "ρ  ∈ [1, ∞),  = 6.0" in parameter[0]
    assert [text for title, text, _ in before if title == "cons:parameter:ρ"] != parameter


# --- the settings of a period ---


def test_a_name_declared_as_a_parameter_in_one_stage_and_a_setting_in_another_is_refused(
    egm_stage_with_savings_grid_settings,
):
    stage_with_n_a_as_a_parameter = stage_from_text(
        INVERSE_EULER.replace("@stage: t\n", "@stage: t\nn_a : ℕ\n")
    )
    with pytest.raises(FactoryError, match="as a parameter in one and as a setting in another"):
        shared_parameters(
            {"a": egm_stage_with_savings_grid_settings, "b": stage_with_n_a_as_a_parameter}
        )


def test_a_shared_setting_is_valued_once_for_the_period(egm_stage_with_savings_grid_settings):
    first = configure(egm_stage_with_savings_grid_settings, {"settings": SAVINGS_GRID_VALUES})
    same = configure(egm_stage_with_savings_grid_settings, {"settings": SAVINGS_GRID_VALUES})
    agreed = one_period(first, same)
    settings = [place.stage.settings.n_a for place in positions(configure_trellis(agreed, agreed))]
    # `SAVINGS_GRID_VALUES` gives n_a the value 30
    assert settings == [30, 30]
    second = configure(
        egm_stage_with_savings_grid_settings, {"settings": {**SAVINGS_GRID_VALUES, "n_a": 40}}
    )
    differing = one_period(first, second)
    with pytest.raises(
        FactoryError, match="supply the setting 'n_a' with the values 30 and 40"
    ) as refused:
        configure_trellis(differing, differing)
    assert refused.value.rule == "period-parameter-agreement"
    assert refused.value.__notes__ == [
        "Stage occurrence: periods[0].stages['b']",
        "Binding kind: settings",
    ]
