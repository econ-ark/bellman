"""load_recipe and the trellis files that name additions: the records of a
recipe, the source lists and their merge, slots and fills, the registry block,
the stages active at some periods only, the refusals of a recipe, and the
additions and methods that each stage occurrence of a trellis holds."""

import functools
import hashlib
import shutil

import pytest
from application_files import (
    BUFFER_STOCK_PENSION_FOLDER,
    CONS_PORT,
    DURABLES,
    DURABLES_RECIPE_WITHOUT_TENURE,
    RETIREMENT_CHOICE_PENSION_FOLDER,
    ROOT,
)
from stage_builders import stage_from_text
from stage_texts import two_nodes_text_with_changes
from trellises import ADDED_REGISTRY_FILES
from two_sets import one_row_by_default

from bellman.factory.recipe import declared_parameters
from bellman.refusal_examples import TWO_NODES, write_registry
from bellman.refusals import ConstructionError, FactoryError
from bellman.stage import elaborate_stage, load_stage
from bellman.stage.stage_answers import entry_perch
from bellman.trellis import (
    derivative_missing,
    load_recipe,
    load_trellis,
    specify_trellis,
    trellis_selection,
)

# The two-node registry is the folder that the session fixture
# `two_nodes_registry` writes: the files `REGISTRY_FILES` of
# `bellman.refusal_examples` with the added registry files,
# `ADDED_REGISTRY_FILES`. Its one stage file is the two-node stage
# `two_nodes`, a stage in which two nodes of one backward block integrate two
# shocks. Its trellis file repeats a period template of the two-node stage
# three times; calibration/main assigns β = 0.96 and R = 1.02,
# calibration/terminal, the source of the range list 0-0, assigns R = 1.04,
# and settings/main assigns n_k = 10.

# the recipe of the two-node stage with its trellis file and its stage file
# named by their paths from the recipe's folder and one calibration source;
# the tests of the two paths remove or change one of the two path lines, and
# `recipe_reading_calibration` replaces its calibration source
ONE_STAGE_RECIPE = (
    "trellis: trellis.yml\nstages:\n  two_nodes:\n"
    "    stage: stages/two_nodes/two_nodes.bl\n"
    "    calibration: {all: [calibration/main]}\n"
)

# the stage `other`, the text of the two-node stage under another name
OTHER_STAGE = TWO_NODES.replace("two_nodes", "other")

# the folders of the two trellises whose stages take a pension account by an
# addition: the buffer-stock stage over six periods, and the retirement
# choice over fifteen periods with its terminal stage
BUFFER_STOCK_PENSION = ROOT / BUFFER_STOCK_PENSION_FOLDER
RETIREMENT_CHOICE_PENSION = ROOT / RETIREMENT_CHOICE_PENSION_FOLDER

# the addition `methods.bl` that each stage folder of cons-port holds, and the
# three additions that replace it in some trellis files
METHODS_ADDITION = "methods.bl"
VFI_ADDITION = "methods.vfi.bl"
REFERENCE_ADDITION = "methods.reference.bl"
VFI_REFERENCE_ADDITION = "methods.vfi_reference.bl"

# the two recipes of cons-port and its six trellis files that write each
# record out, each with the addition that it names beside each stage file
CONS_PORT_ADDITIONS = {
    "spec.cons-port.yml": {
        "cons": METHODS_ADDITION,
        "disc": METHODS_ADDITION,
        "port": METHODS_ADDITION,
    },
    "spec.port-cons.yml": {
        "cons": METHODS_ADDITION,
        "disc": METHODS_ADDITION,
        "port": METHODS_ADDITION,
    },
    "trellis.port-cons-vfi.yml": {
        "cons": VFI_ADDITION,
        "disc": METHODS_ADDITION,
        "port": METHODS_ADDITION,
    },
    "trellis.reference-cons-only.yml": {
        "cons": REFERENCE_ADDITION,
        "disc": METHODS_ADDITION,
        "noport": METHODS_ADDITION,
    },
    "trellis.reference-cons-port.yml": {
        "cons": REFERENCE_ADDITION,
        "disc": METHODS_ADDITION,
        "port": REFERENCE_ADDITION,
    },
    "trellis.reference-port-cons.yml": {
        "cons": REFERENCE_ADDITION,
        "disc": METHODS_ADDITION,
        "port": REFERENCE_ADDITION,
    },
    "trellis.reference-port-cons-vfi.yml": {
        "cons": VFI_REFERENCE_ADDITION,
        "disc": METHODS_ADDITION,
        "port": REFERENCE_ADDITION,
    },
    "trellis.reference-port-only.yml": {"disc": METHODS_ADDITION, "port": REFERENCE_ADDITION},
}

# the default row is the file trellis.reference-port-cons-vfi.yml, which
# names a different addition for each of its three stages; the other seven
# files are in the complete set
CONS_PORT_FILES = one_row_by_default(
    CONS_PORT_ADDITIONS, default="trellis.reference-port-cons-vfi.yml"
)


def recipe_reading_calibration(source):
    """The recipe of the two-node stage with `source` as its one calibration
    source, with the settings file and addition of the two-node registry."""
    return ONE_STAGE_RECIPE.replace("calibration/main", source) + (
        "    settings: {all: [settings/main]}\n    methods: {all: [stages/two_nodes/methods.bl]}\n"
    )


def recipe_restricting_the_stage_to(periods):
    """The recipe of the two-node registry with the entry of the two-node stage
    restricted to the periods `periods`, written `[lo, hi]`."""
    return ADDED_REGISTRY_FILES["spec.yml"].replace(
        "  two_nodes:\n", f"  two_nodes:\n    periods: {periods}\n"
    )


def occurrences(trellis):
    """`(h, key, stage)` of every position of a trellis, period by period."""
    return [
        (h, key, stage)
        for h, period in enumerate(trellis["periods"])
        for key, stage in period["stages"].items()
    ]


def additions_of(stage):
    """The file names of the additions read into a stage occurrence."""
    return [held["path"].rsplit("/", 1)[1] for held in stage.provenance.get("additions", ())]


@pytest.fixture(scope="module")
def syntactic_with_two_slots_bound(two_nodes_registry):
    """The syntactic trellis of the two-node registry with its slot `$fill`
    bound by a fill keyed by kind and `$terminal` by a calibration of R."""
    return load_recipe(
        two_nodes_registry,
        "spec.yml",
        fill={"calibration": {"β": 0.9}, "settings": {"n_k": 20}},
        terminal={"calibration": {"R": 1.05}},
    )


@pytest.fixture(scope="module")
def syntactic_with_a_calibration_fill(two_nodes_registry):
    """The syntactic trellis of the two-node registry with the slot `$fill`
    bound by a calibration of β and the slot `$terminal` left unbound."""
    return load_recipe(two_nodes_registry, "spec.yml", fill={"calibration": {"β": 0.9}})


@pytest.fixture(scope="module")
def registry_with_a_registry_block(tmp_path_factory):
    """The two-node registry whose recipe names under its `registry` block the
    source `calibration/ages`, which assigns names that no stage declares."""
    return write_registry(
        tmp_path_factory.mktemp("registry_block"),
        {
            **ADDED_REGISTRY_FILES,
            "spec.yml": ADDED_REGISTRY_FILES["spec.yml"]
            + "registry:\n  calibration: [calibration/ages]\n",
            "calibration/ages.yml": "calibration:\n  first_age: 20\n  last_age: 70\n",
        },
    )


@pytest.fixture(scope="module")
def syntactic_with_a_registry_block(registry_with_a_registry_block):
    """The syntactic trellis of `registry_with_a_registry_block`, loaded with
    no slot bound."""
    return load_recipe(registry_with_a_registry_block, "spec.yml")


@pytest.fixture(scope="module")
def filled_flat_with_a_registry_name(registry_with_a_registry_block):
    """The syntactic trellis of `registry_with_a_registry_block` with a flat
    fill of `first_age`, a name of the registry block, and of β."""
    return load_recipe(
        registry_with_a_registry_block, "spec.yml", fill={"first_age": 25, "β": 0.9}
    )


@pytest.fixture(scope="module")
def filled_by_kind_with_a_registry_name(registry_with_a_registry_block):
    """The syntactic trellis of `registry_with_a_registry_block` with a fill
    keyed by kind of `first_age`, a name of the registry block."""
    return load_recipe(
        registry_with_a_registry_block, "spec.yml", fill={"calibration": {"first_age": 30}}
    )


@pytest.fixture(scope="module")
def durables_filled_by_kind():
    """The syntactic trellis of the durables recipe without the tenure stage,
    with a fill keyed by kind of the parameter β and the setting n_a."""
    return load_recipe(
        DURABLES,
        DURABLES_RECIPE_WITHOUT_TENURE,
        fill={"calibration": {"β": 0.93}, "settings": {"n_a": 500}},
    )


@pytest.fixture(scope="module")
def syntactic_with_a_restricted_stage(tmp_path_factory):
    """The syntactic trellis of the two-node registry with the two-node stage
    restricted to the periods 0 and 1 of the three."""
    directory = write_registry(
        tmp_path_factory.mktemp("interval"),
        {**ADDED_REGISTRY_FILES, "spec.yml": recipe_restricting_the_stage_to([0, 1])},
    )
    return load_recipe(directory, "spec.yml")


@pytest.fixture(scope="module")
def buffer_stock_syntactic():
    """The syntactic trellis of six periods of the buffer-stock stage with a
    pension account, whose last period adds `vfi.bl` and the rest `egm.bl`."""
    return load_trellis(BUFFER_STOCK_PENSION / "trellis.yml")


@pytest.fixture(scope="module")
def buffer_stock_methodized(buffer_stock_syntactic):
    """The methodized occurrences of `buffer_stock_syntactic`."""
    return specify_trellis(buffer_stock_syntactic, None, ("calibration", "methods"))


@pytest.fixture(scope="module")
def buffer_stock_selection(buffer_stock_methodized):
    """The selection of the connections of `buffer_stock_methodized`."""
    return trellis_selection(buffer_stock_methodized)


@pytest.fixture(scope="module")
def retirement_choice_methodized():
    """The methodized retirement-choice trellis with a pension: fifteen
    periods of three stages, and the terminal stage in the terminal period."""
    syntactic = load_trellis(RETIREMENT_CHOICE_PENSION / "trellis.yml")
    return specify_trellis(syntactic, None, ("calibration", "methods"))


@pytest.fixture(scope="module")
def retirement_choice_selection(retirement_choice_methodized):
    """The selection of the connections of `retirement_choice_methodized`."""
    return trellis_selection(retirement_choice_methodized)


@pytest.fixture(scope="module")
def choice_occurrence(retirement_choice_methodized):
    """The occurrence of the choice stage at `periods[1]`, unioned with its
    addition `pension_choice.bl`."""
    return retirement_choice_methodized["periods"][1]["stages"]["ret_choice"]


@pytest.fixture(scope="module")
def choice_stage_alone():
    """The choice stage elaborated from its stage file without its
    addition."""
    return elaborate_stage(load_stage(RETIREMENT_CHOICE_PENSION / "stage/choice.bl"))


@pytest.fixture(scope="module")
def specified_cons_port():
    """`specified_cons_port(name)`: the specified trellis of the cons-port file
    `name`, a recipe or a trellis file, made once for each file."""

    def specified(name):
        if name.startswith("spec."):
            return specify_trellis(load_recipe(CONS_PORT, name))
        return specify_trellis(load_trellis(CONS_PORT / name))

    return functools.cache(specified)


@pytest.fixture(scope="module")
def cons_port_selection(specified_cons_port):
    """`cons_port_selection(name)`: the selection of the connections of
    `specified_cons_port(name)`, made once for each file."""
    return functools.cache(lambda name: trellis_selection(specified_cons_port(name)))


# The records of a recipe


def test_the_keys_of_a_record_are_its_stage_its_three_mappings_and_its_provenance_in_order(
    two_nodes_recipe,
):
    record = two_nodes_recipe["periods"][0]["stages"]["two_nodes"]
    assert list(record) == ["stage", "calibration", "settings", "methods", "provenance"]


def test_without_fills_a_range_list_stands_over_the_all_list_at_the_periods_of_its_range_alone(
    two_nodes_recipe,
):
    terminal, earlier = (two_nodes_recipe["periods"][h]["stages"]["two_nodes"] for h in (0, 1))
    assert (terminal["calibration"], earlier["calibration"]) == (
        {"β": 0.96, "R": 1.04},
        {"β": 0.96, "R": 1.02},
    )


def test_the_provenance_of_a_record_names_each_addition_of_its_methods_list(
    two_nodes_recipe,
):
    record = two_nodes_recipe["periods"][0]["stages"]["two_nodes"]
    listed = record["provenance"]["source_lists"]["methods"]
    assert [entry["source"] for entry in listed] == ["stages/two_nodes/methods.bl"]


def test_a_change_to_the_record_of_one_period_changes_the_record_of_no_other(two_nodes_registry):
    syntactic = load_recipe(two_nodes_registry, "spec.yml")
    syntactic["periods"][1]["stages"]["two_nodes"]["calibration"]["β"] = 0.5
    assert syntactic["periods"][2]["stages"]["two_nodes"]["calibration"] == {
        "β": 0.96,
        "R": 1.02,
    }


# The merge of the source lists, slots and fills


def test_each_fill_stands_in_its_slot_over_the_sources_before_it_at_the_periods_of_its_list(
    syntactic_with_two_slots_bound,
):
    terminal, earlier = (
        syntactic_with_two_slots_bound["periods"][h]["stages"]["two_nodes"] for h in (0, 1)
    )
    assert (terminal["calibration"], earlier["calibration"]) == (
        {"β": 0.9, "R": 1.05},
        {"β": 0.9, "R": 1.02},
    )


def test_a_calibration_file_with_a_parent_is_merged_over_its_parent(tmp_path):
    directory = write_registry(
        tmp_path / "chained",
        {**ADDED_REGISTRY_FILES, "spec.yml": recipe_reading_calibration("calibration/child")},
    )
    record = load_recipe(directory, "spec.yml")["periods"][0]["stages"]["two_nodes"]
    # calibration/main assigns β = 0.96 and R = 1.02; calibration/child
    # assigns R = 1.03
    assert record["calibration"] == {"β": 0.96, "R": 1.03}


def test_a_settings_file_in_a_calibration_list_is_refused_under_recipe_source(tmp_path):
    directory = write_registry(
        tmp_path / "kinds",
        {**ADDED_REGISTRY_FILES, "spec.yml": recipe_reading_calibration("settings/main")},
    )
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert refused.value.rule == "recipe-source"
    assert [
        phrase
        for phrase in ("settings/main", "calibration")
        if phrase not in refused.value.message
    ] == []
    assert str(refused.value).endswith("(rule recipe-source)")


def test_the_calibration_source_list_of_a_record_is_the_all_list_then_the_range_list_of_its_period(
    syntactic_with_a_calibration_fill,
):
    periods = syntactic_with_a_calibration_fill["periods"]
    terminal = periods[0]["stages"]["two_nodes"]["provenance"]["source_lists"]["calibration"]
    assert [entry.get("source", entry.get("slot")) for entry in terminal] == [
        "calibration/main",
        "fill",
        "calibration/terminal",
        "terminal",
    ]
    assert [entry.get("range") for entry in terminal] == [None, None, "0-0", "0-0"]
    earlier = periods[1]["stages"]["two_nodes"]["provenance"]["source_lists"]["calibration"]
    assert [entry.get("source", entry.get("slot")) for entry in earlier] == [
        "calibration/main",
        "fill",
    ]


def test_the_entry_of_each_slot_in_a_source_list_says_whether_a_fill_was_bound_to_it(
    syntactic_with_a_calibration_fill,
):
    record = syntactic_with_a_calibration_fill["periods"][0]["stages"]["two_nodes"]
    listed = record["provenance"]["source_lists"]["calibration"]
    assert [entry["bound"] for entry in listed if "slot" in entry] == [True, False]


def test_the_entry_of_a_file_in_a_source_list_holds_the_digest_of_the_file(
    two_nodes_registry, syntactic_with_a_calibration_fill
):
    record = syntactic_with_a_calibration_fill["periods"][0]["stages"]["two_nodes"]
    entry = record["provenance"]["source_lists"]["calibration"][0]
    digest = hashlib.sha256((two_nodes_registry / "calibration/main.yml").read_bytes()).hexdigest()
    assert entry["sha256"] == digest


def test_the_provenance_of_the_syntactic_trellis_names_the_paths_of_the_recipe_and_trellis_file(
    two_nodes_registry, syntactic_with_a_calibration_fill
):
    provenance = syntactic_with_a_calibration_fill["provenance"]
    assert provenance["recipe"]["path"] == str(two_nodes_registry / "spec.yml")
    assert provenance["trellis"]["path"] == str(two_nodes_registry / "trellis.yml")


def test_a_flat_fill_of_a_setting_is_read_against_the_methods_file_of_each_period(tmp_path):
    cons_port_copy = shutil.copytree(CONS_PORT, tmp_path / "declaration")
    recipe = (cons_port_copy / "spec.port-cons.yml").read_text(encoding="utf-8")
    ranged = recipe.replace(
        "settings: {all: [settings/port_wide]}, methods: {all: [stages/port/methods.bl]}",
        "settings: {all: [settings/port_wide, $fill]}, "
        "methods: {all: [], '0-2': [stages/port/methods.bl], "
        "'3-5': [stages/port/methods.reference.bl]}",
    )
    assert ranged != recipe
    (cons_port_copy / "spec.ranged.yml").write_text(ranged, encoding="utf-8")
    filled = load_recipe(cons_port_copy, "spec.ranged.yml", fill={"n_k": 30})
    ports = [period["stages"]["port"] for period in filled["periods"]]
    # each file declares the setting n_k, and no period reads one file together
    # with the other
    assert [record["settings"]["n_k"] for record in ports] == [30] * 6
    named = [
        [entry["source"] for entry in record["provenance"]["source_lists"]["methods"]]
        for record in ports
    ]
    assert named == [["stages/port/methods.bl"]] * 3 + [["stages/port/methods.reference.bl"]] * 3


def test_the_parameters_that_the_recipe_reads_from_a_stage_text_are_those_that_stage_par_lists():
    text = two_nodes_text_with_changes()
    assert text.count("R : ℝ₊₊\n") == 1
    # `k_d`, declared at the top of the two-node stage and listed by a header
    # as a variable, is no parameter (rule `parameter-or-field`)
    text = text.replace("R : ℝ₊₊\n", "R : ℝ₊₊\nk_d : ℝ\n")
    stage = stage_from_text(text, "declared_field.bl")
    assert [row["name"] for row in stage.par.list()] == ["β", "R"]
    assert tuple(declared_parameters(text, "declared_field.bl")) == ("β", "R")


@pytest.mark.parametrize(
    "fills, rule, phrases",
    [
        pytest.param(
            {"fill": "β: 0.9"}, "slot-value-not-a-mapping", ("'fill'",), id="a text for a mapping"
        ),
        pytest.param(
            {"fill": {"beta": 0.9}}, "fill-names-nothing", ("'beta'",), id="an undeclared name"
        ),
        pytest.param(
            {"fill": {"β": 0.9, "n_k": 4}},
            "fill-mixes-kinds",
            ("n_k",),
            id="a parameter and a setting in one flat fill",
        ),
        pytest.param(
            {"filling": {"β": 0.9}},
            "recipe-slot-unknown",
            ("'filling'",),
            id="a keyword that names no slot",
        ),
        # the slot $fill stands in no methods list, so a methods part given
        # to it is bound to no stage
        pytest.param(
            {"fill": {"methods": [{"on": "cntn_to_dcsn", "handler": "test:other"}]}},
            "fill-names-nothing",
            ("methods list",),
            id="a methods part",
        ),
        # the slot $terminal stands in a calibration list alone, so a
        # setting names nothing there; a flat key of no kind is answered
        # with the declarations of both kinds
        pytest.param(
            {"terminal": {"n_k": 4}},
            "fill-names-nothing",
            (
                "n_k",
                "as a parameter (two_nodes declares β, R)",
                "as a setting (no stage receives it in a settings list)",
            ),
            id="a setting for a slot of calibration lists alone",
        ),
    ],
)
def test_a_fill_that_is_no_mapping_names_nothing_mixes_kinds_or_names_no_slot_is_refused(
    two_nodes_registry, fills, rule, phrases
):
    with pytest.raises(FactoryError) as refused:
        load_recipe(two_nodes_registry, "spec.yml", **fills)
    assert refused.value.rule == rule
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []
    assert refused.value.write


# The registry block


def test_the_provenance_of_the_syntactic_trellis_names_the_sources_of_the_registry_block(
    syntactic_with_a_registry_block,
):
    listed = syntactic_with_a_registry_block["provenance"]["registry"]["calibration"]
    assert listed[0]["source"] == "calibration/ages"


@pytest.mark.parametrize(
    "syntactic_fixture, registry_mapping, calibrations",
    [
        pytest.param(
            "filled_flat_with_a_registry_name",
            {"calibration": {"first_age": 25, "last_age": 70}},
            [{"β": 0.9, "R": 1.04}, {"β": 0.9, "R": 1.02}, {"β": 0.9, "R": 1.02}],
            id="a flat fill with a parameter",
        ),
        pytest.param(
            "filled_by_kind_with_a_registry_name",
            {"calibration": {"first_age": 30, "last_age": 70}},
            [{"β": 0.96, "R": 1.04}, {"β": 0.96, "R": 1.02}, {"β": 0.96, "R": 1.02}],
            id="a fill keyed by kind",
        ),
    ],
)
def test_a_fill_of_a_name_of_the_registry_block_sets_the_registry_mapping_and_stands_in_no_record(
    request, syntactic_fixture, registry_mapping, calibrations
):
    filled = request.getfixturevalue(syntactic_fixture)
    assert filled["registry"] == registry_mapping
    assert [
        period["stages"]["two_nodes"]["calibration"] for period in filled["periods"]
    ] == calibrations


def test_the_provenance_of_the_registry_block_names_the_slot_whose_fill_gave_a_registry_name(
    filled_flat_with_a_registry_name,
):
    listed = filled_flat_with_a_registry_name["provenance"]["registry"]["calibration"]
    assert listed[-1] == {"slot": "fill", "bound": True, "names": ["first_age"]}


# the slot $fill stands second in each list, after the list's file
@pytest.mark.parametrize(
    "syntactic_fixture, key, kind, names",
    [
        pytest.param(
            "durables_filled_by_kind",
            "bequest",
            "calibration",
            [],
            id="the bequest, which declares neither name",
        ),
        pytest.param(
            "durables_filled_by_kind",
            "adjuster_cons",
            "calibration",
            ["β"],
            id="the parameter of a fill keyed by kind",
        ),
        pytest.param(
            "durables_filled_by_kind",
            "adjuster_cons",
            "settings",
            ["n_a"],
            id="the setting of a fill keyed by kind",
        ),
        pytest.param(
            "filled_flat_with_a_registry_name",
            "two_nodes",
            "calibration",
            ["β"],
            id="the parameter of a flat fill with a name of the registry block",
        ),
    ],
)
def test_the_entry_of_a_bound_slot_lists_the_names_of_the_fill_that_its_stage_declares(
    request, syntactic_fixture, key, kind, names
):
    record = request.getfixturevalue(syntactic_fixture)["periods"][0]["stages"][key]
    entry = record["provenance"]["source_lists"][kind][1]
    assert entry == {"slot": "fill", "bound": True, "names": names}
    assert type(entry["names"]) is list


# The stages active at some periods only


def test_a_stage_restricted_to_periods_by_its_entry_stands_in_the_records_of_those_alone(
    syntactic_with_a_restricted_stage,
):
    periods = syntactic_with_a_restricted_stage["periods"]
    assert [list(period["stages"]) for period in periods] == [["two_nodes"], ["two_nodes"], []]


def test_the_provenance_of_a_record_names_an_interval_only_where_the_entry_restricts_its_stage(
    two_nodes_recipe, syntactic_with_a_restricted_stage
):
    unrestricted = two_nodes_recipe["periods"][0]["stages"]["two_nodes"]
    assert "active" not in unrestricted["provenance"]
    restricted = syntactic_with_a_restricted_stage["periods"][0]["stages"]["two_nodes"]
    assert restricted["provenance"]["active"] == [0, 1]


def test_a_stage_restricted_to_periods_that_the_trellis_does_not_hold_is_refused(tmp_path):
    directory = write_registry(
        tmp_path / "beyond",
        {**ADDED_REGISTRY_FILES, "spec.yml": recipe_restricting_the_stage_to([5, 9])},
    )
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert refused.value.rule == "recipe-template-agreement"
    assert [phrase for phrase in ("5-9", "3 periods") if phrase not in refused.value.message] == []


# The refusals of a recipe and of its period template


def test_a_stage_key_listed_twice_in_a_period_template_is_refused_under_recipe_shape(tmp_path):
    directory = write_registry(
        tmp_path / "twice",
        {
            **ADDED_REGISTRY_FILES,
            "period.yml": "name: one_stage\nstages: [two_nodes, two_nodes]\nconnectors: []\n",
        },
    )
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert (refused.value.rule, refused.value.address, refused.value.written) == (
        "recipe-shape",
        "periods[0].stages",
        "two_nodes",
    )


@pytest.mark.parametrize(
    "listed, rule",
    [
        pytest.param("methods/two_nodes", "recipe-source", id="a YAML file of methods"),
        pytest.param("$method_switch", "recipe-shape", id="a slot"),
    ],
)
def test_a_methods_list_that_names_anything_but_an_addition_is_refused_at_the_list(
    tmp_path, listed, rule
):
    directory = write_registry(
        tmp_path / "registry",
        {
            **ADDED_REGISTRY_FILES,
            "methods/two_nodes.yml": "stage: two_nodes\nmethods:\n  - on: cntn_to_dcsn\n",
            "spec.yml": ADDED_REGISTRY_FILES["spec.yml"].replace(
                "stages/two_nodes/methods.bl", listed
            ),
        },
    )
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert (refused.value.rule, refused.value.address, refused.value.written) == (
        rule,
        "stages.two_nodes.methods.all",
        listed,
    )
    assert "addition" in refused.value.message and refused.value.write


def test_a_stage_that_the_recipe_names_and_no_period_holds_is_refused_with_both_files(tmp_path):
    recipe = ADDED_REGISTRY_FILES["spec.yml"] + (
        "  other:\n    stage: stages/other.bl\n    calibration: {all: [calibration/main]}\n"
    )
    directory = write_registry(
        tmp_path / "named_by_no_period",
        {**ADDED_REGISTRY_FILES, "spec.yml": recipe, "stages/other.bl": OTHER_STAGE},
    )
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert (refused.value.rule, refused.value.address) == ("recipe-template-agreement", "other")
    assert "trellis.yml" in refused.value.message and "spec.yml" in str(refused.value)


def test_a_stage_that_a_period_template_holds_and_the_recipe_omits_is_refused_with_its_template(
    tmp_path,
):
    directory = write_registry(
        tmp_path / "held_by_a_period",
        {
            **ADDED_REGISTRY_FILES,
            "period.yml": "name: one_stage\nstages: [two_nodes, other]\nconnectors: []\n",
            "stages/other.bl": OTHER_STAGE,
        },
    )
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert (refused.value.rule, refused.value.address) == (
        "recipe-template-agreement",
        "periods[0].other",
    )
    phrases = (
        f"periods[0] of {directory / 'period.yml'}, named by {directory / 'trellis.yml'}",
        str(directory / "spec.yml"),
    )
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []


# The paths that a recipe writes


def test_a_recipe_that_names_no_trellis_file_is_refused_although_its_folder_holds_trellis_yml(
    tmp_path,
):
    directory = write_registry(
        tmp_path / "registry",
        {"spec.yml": ONE_STAGE_RECIPE.replace("trellis: trellis.yml\n", "")},
    )
    assert (directory / "trellis.yml").is_file()
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert (refused.value.rule, refused.value.file, refused.value.address) == (
        "recipe-shape",
        str(directory / "spec.yml"),
        "trellis",
    )
    assert str(refused.value).endswith(
        ": the recipe names no trellis file; write `trellis: trellis.yml`, the path from this "
        "folder (rule recipe-shape)"
    )


# the files `REGISTRY_FILES` of `bellman.refusal_examples` hold the stage
# file at stages/two_nodes/two_nodes.bl, and the second row writes the text
# of the two-node stage at stages/two_nodes.bl as well
@pytest.mark.parametrize(
    "added, places",
    [
        pytest.param({}, ("stages/two_nodes/two_nodes.bl",), id="the stage's own folder"),
        pytest.param(
            {"stages/two_nodes.bl": TWO_NODES},
            ("stages/two_nodes.bl", "stages/two_nodes/two_nodes.bl"),
            id="the stage's own folder and the folder of the stages",
        ),
    ],
)
def test_an_entry_that_names_no_stage_file_is_refused_although_the_key_names_one_in_the_registry(
    tmp_path, added, places
):
    directory = write_registry(
        tmp_path / "registry",
        {
            "spec.yml": ONE_STAGE_RECIPE.replace("    stage: stages/two_nodes/two_nodes.bl\n", ""),
            **added,
        },
    )
    assert [place for place in places if not (directory / place).is_file()] == []
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    assert (refused.value.rule, refused.value.file, refused.value.address) == (
        "recipe-shape",
        str(directory / "spec.yml"),
        "stages.two_nodes",
    )
    assert str(refused.value).endswith(
        ": the entry `stages.two_nodes` names no stage file; write "
        "`stage: stages/two_nodes/two_nodes.bl`, the path from this folder (rule recipe-shape)"
    )


@pytest.mark.parametrize(
    "folder, written",
    [
        pytest.param("absent", "stages/absent.bl", id="a path that names no file"),
        pytest.param("yaml", "calibration/main.yml", id="a path that names a YAML file"),
    ],
)
def test_a_stage_path_that_names_no_stage_file_is_refused_as_load_stage_refuses_it(
    tmp_path, folder, written
):
    directory = write_registry(
        tmp_path / folder,
        {
            "spec.yml": ONE_STAGE_RECIPE.replace(
                "stage: stages/two_nodes/two_nodes.bl", f"stage: {written}"
            )
        },
    )
    with pytest.raises(FactoryError) as refused:
        load_recipe(directory, "spec.yml")
    with pytest.raises(FactoryError) as direct:
        load_stage(directory / written)
    assert (
        refused.value.rule,
        refused.value.file,
        refused.value.address,
        refused.value.written,
    ) == ("readable-file", str(directory / "spec.yml"), "stages.two_nodes.stage", written)
    assert (refused.value.message, refused.value.write) == (
        direct.value.message,
        direct.value.write,
    )


# The buffer-stock trellis with a pension account


def test_each_occurrence_of_the_buffer_stock_pension_trellis_prints_the_methodized_level(
    buffer_stock_methodized,
):
    assert {(h, key): repr(stage) for h, key, stage in occurrences(buffer_stock_methodized)} == {
        (h, "buffer_stock"): "Stage('buffer_stock', methodized)" for h in range(6)
    }


def test_each_occurrence_of_the_buffer_stock_pension_trellis_holds_its_additions_in_order(
    buffer_stock_methodized,
):
    stages = [buffer_stock_methodized["periods"][h]["stages"]["buffer_stock"] for h in range(6)]
    assert additions_of(stages[0]) == ["pension.bl", "vfi.bl"]
    assert all(additions_of(stage) == ["pension.bl", "egm.bl"] for stage in stages[1:])


def test_each_occurrence_of_the_buffer_stock_pension_trellis_holds_the_methods_of_its_additions(
    buffer_stock_methodized,
):
    stages = [buffer_stock_methodized["periods"][h]["stages"]["buffer_stock"] for h in range(6)]
    assert stages[0].methods["cntn_to_dcsn"].word == "!valuemax"
    assert "policy" not in stages[0].methods
    assert all(
        stage.methods["policy"].word == "!egm" and "cntn_to_dcsn" not in stage.methods
        for stage in stages[1:]
    )


def test_the_inter_period_connector_reaches_the_pension_balance_only_where_its_addition_is_read(
    buffer_stock_syntactic, buffer_stock_selection
):
    pairs = {(pair.writing.field, pair.reading.field) for pair in buffer_stock_selection.pairs}
    assert pairs == {("a", "k"), ("q", "p")}
    assert buffer_stock_selection.diagnostics == ()
    periods = [dict(period) for period in buffer_stock_syntactic["periods"]]
    record = periods[0]["stages"]["buffer_stock"]
    periods[0] = {**periods[0], "stages": {"buffer_stock": {**record, "methods": []}}}
    partial = {**buffer_stock_syntactic, "periods": periods}
    methodized = specify_trellis(partial, None, ("calibration", "methods"))
    unresolved = [
        diagnostic
        for diagnostic in trellis_selection(methodized).diagnostics
        if diagnostic.rule == "endpoint-unresolved"
    ]
    assert [diagnostic.address for diagnostic in unresolved] == ["inter_connectors[0]"]
    assert "'p' names no arrival state of periods[0]" in unresolved[0].message


def test_every_route_of_the_buffer_stock_pension_trellis_is_certified(buffer_stock_selection):
    assert [route.status for route in buffer_stock_selection.routes] == ["certified"] * 5


def test_every_derivative_that_a_line_of_the_buffer_stock_pension_trellis_reads_is_stated(
    buffer_stock_methodized, buffer_stock_selection
):
    assert buffer_stock_selection.routes
    assert derivative_missing(buffer_stock_methodized, buffer_stock_selection) == ()


# The retirement choice with a pension


def test_the_retirement_choice_pension_trellis_holds_forty_six_stage_occurrences(
    retirement_choice_methodized,
):
    assert len(occurrences(retirement_choice_methodized)) == 46


def test_each_retirement_choice_occurrence_prints_methodized(retirement_choice_methodized):
    stages = occurrences(retirement_choice_methodized)
    expected = {
        (h, key): f"Stage({key!r}, methodized)"
        for h in range(15)
        for key in ("worker_saving", "ret_choice", "retiree_saving")
    }
    expected[0, "terminal"] = "Stage('terminal', methodized)"
    assert {(h, key): repr(stage) for h, key, stage in stages} == expected


def test_only_the_terminal_retirement_choice_occurrence_holds_no_method(
    retirement_choice_methodized,
):
    stages = occurrences(retirement_choice_methodized)
    assert {(h, key) for h, key, stage in stages if not stage.methodized.methods} == {
        (0, "terminal")
    }


def test_the_trellis_enters_the_choice_stage_at_the_arrival_perch_that_its_addition_adds(
    choice_stage_alone, choice_occurrence
):
    # `entry_perch` answers the perch at which a trellis joins a stage to the
    # stage before it: the arrival perch where the stage's header names one,
    # and the decision perch otherwise
    assert (entry_perch(choice_stage_alone), entry_perch(choice_occurrence.methodized)) == (
        "dcsn",
        "arvl",
    )


def test_the_choice_occurrence_holds_the_backward_arrival_builder_that_the_stage_alone_lacks(
    choice_stage_alone, choice_occurrence
):
    assert "dcsn_to_arvl" in choice_occurrence.builder.bwd.list()
    assert "dcsn_to_arvl" not in choice_stage_alone.builder.bwd.list()


def test_the_choice_occurrence_holds_the_one_addition_that_its_record_names(choice_occurrence):
    assert additions_of(choice_occurrence) == ["pension_choice.bl"]


def test_the_period_connector_reaches_the_arrival_variables_that_the_choice_stage_addition_adds(
    retirement_choice_selection,
):
    into_choice = {
        pair.reading.field
        for pair in retirement_choice_selection.pairs
        if pair.reading.key == "ret_choice"
    }
    assert into_choice == {"a", "p"}


def test_the_three_routes_into_the_terminal_stage_from_the_choice_and_the_retiree_are_certified(
    retirement_choice_selection,
):
    terminal = [
        route
        for route in retirement_choice_selection.routes
        if route.destination == (0, "terminal")
    ]
    assert [route.status for route in terminal] == ["certified"] * 3
    assert {route.source[1] for route in terminal} == {"ret_choice", "retiree_saving"}


# The trellis files and the recipes of cons-port


@pytest.mark.parametrize("name", CONS_PORT_FILES)
def test_every_occurrence_of_a_cons_port_file_is_specified(specified_cons_port, name):
    assert {(key, repr(stage)) for _, key, stage in occurrences(specified_cons_port(name))} == {
        (key, f"Stage({key!r}, settingized)") for key in CONS_PORT_ADDITIONS[name]
    }


@pytest.mark.parametrize("name", CONS_PORT_FILES)
def test_each_occurrence_of_a_cons_port_file_holds_the_addition_that_the_file_names_for_it(
    specified_cons_port, name
):
    held = {
        (key, tuple(additions_of(stage)))
        for _, key, stage in occurrences(specified_cons_port(name))
    }
    assert held == {(key, (addition,)) for key, addition in CONS_PORT_ADDITIONS[name].items()}


@pytest.mark.parametrize("name", CONS_PORT_FILES)
def test_every_route_of_a_cons_port_file_is_certified(cons_port_selection, name):
    assert {route.status for route in cons_port_selection(name).routes} == {"certified"}


@pytest.mark.parametrize("name", CONS_PORT_FILES)
def test_the_selection_of_the_connections_of_a_cons_port_file_reports_nothing(
    cons_port_selection, name
):
    assert cons_port_selection(name).routes
    assert cons_port_selection(name).diagnostics == ()


@pytest.mark.parametrize("name", CONS_PORT_FILES)
def test_every_derivative_that_a_line_of_a_cons_port_file_reads_is_stated(
    specified_cons_port, cons_port_selection, name
):
    assert cons_port_selection(name).routes
    assert derivative_missing(specified_cons_port(name), cons_port_selection(name)) == ()


@pytest.mark.parametrize(
    "name, builder, word",
    [
        pytest.param(
            "trellis.port-cons-vfi.yml",
            "cntn_to_dcsn",
            "!valuemax",
            id="the trellis file with value function iteration",
        ),
        pytest.param(
            "spec.port-cons.yml",
            "policy",
            "!egm",
            id="the recipe with the endogenous grid method",
        ),
    ],
)
def test_the_consumption_stage_of_a_cons_port_file_holds_the_method_that_its_addition_types(
    specified_cons_port, name, builder, word
):
    stage = specified_cons_port(name)["periods"][0]["stages"]["cons"]
    assert stage.methods[builder].word == word


def test_an_unstated_derivative_is_reported_at_each_portfolio_stage_occurrence_that_supplies_it(
    tmp_path,
):
    cons_port_copy = shutil.copytree(CONS_PORT, tmp_path / "declaration")
    without_marginals = cons_port_copy / "trellis.reference-port-cons.yml"
    without_marginals.write_text(
        without_marginals.read_text(encoding="utf-8").replace(
            "stages/port/methods.reference.bl", "stages/port/methods.without_marginals.bl"
        ),
        encoding="utf-8",
    )
    reported = derivative_missing(specify_trellis(load_trellis(without_marginals)))
    # the portfolio stage `port` of periods[h], for h from 0 to 4, supplies the
    # value that the consumption stage of periods[h + 1] reads; the
    # consumption stage of the terminal period reads the terminal data
    assert [(item.rule, item.address) for item in reported] == [
        ("derivative-missing", f"periods[{h}].stages['port']") for h in range(5)
    ]
    # disc, the stage between the two, passes the value through
    phrases = ("block 'policy' reads `D_{a}V[>]`", "through the pass-through of disc")
    assert [
        (item.address, phrase)
        for item in reported
        for phrase in phrases
        if phrase not in item.message
    ] == []
    # the candidate is the decision value of the portfolio stage at k
    assert {item.candidates for item in reported} == {("port:function:dcsn:V", "k")}


def test_a_list_of_two_portfolio_methods_files_is_refused_naming_each_portfolio_stage_occurrence(
    tmp_path,
):
    cons_port_copy = shutil.copytree(CONS_PORT, tmp_path / "declaration")
    recipe = (cons_port_copy / "spec.port-cons.yml").read_text(encoding="utf-8")
    (cons_port_copy / "spec.stacked.yml").write_text(
        recipe.replace(
            "methods: {all: [stages/port/methods.bl]}",
            "methods: {all: [stages/port/methods.bl, stages/port/methods.reference.bl]}",
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConstructionError) as refused:
        specify_trellis(
            load_recipe(cons_port_copy, "spec.stacked.yml"), None, ("calibration", "methods")
        )
    assert refused.value.rule == "declared-twice" and "methods.reference.bl" in str(refused.value)
    occurrences_named = ", ".join(f"periods[{h}].stages['port']" for h in range(6))
    assert refused.value.__notes__ == [
        "Affected stage occurrences: " + occurrences_named,
        "Binding kind: methods",
    ]
