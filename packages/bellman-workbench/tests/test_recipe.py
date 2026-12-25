"""The recipe and the bindings of a model folder (`bellman_workbench.recipe`;
model interface specification 0.3, §2.2 rule 1, §3.2 and §3.3), on the
temporary copies of the corpus folders and the lifecycle registry of
`workbench_support`."""

from __future__ import annotations

import dataclasses
import shutil
from pathlib import Path

import pytest
from workbench_support import (
    CONS,
    CONS_PATH,
    DEMO_STAGES,
    DISC,
    PENSIONS_RECIPE,
    PENSIONS_WORKING_YEARS,
    RECIPE_FILE,
    RETIRE_CHOICE,
    RETIREMENT_CHOICE,
    ROOT,
    TENURE,
    WORKER_SAVING,
    composition_folder,
    filled,
    new_tab,
    open_path_shown,
    open_workbench,
    pensions_copy,
    repository_copy,
    shown_of,
    status_settled_on,
    tree_entries,
    unsaved_of,
    wait_until,
)

import bellman.factory.trellis as factory_trellis
from bellman.factory.elaboration import levels_of
from bellman.refusals import TARGET_RULES, TargetError
from bellman.stage import Stage, admitted_methods, elaborate_text
from bellman.trellis import load_recipe
from bellman_workbench import app, creation, model, recipe, trellis

# the recipe of a folder in the one layout, as the source of its trellis
RECIPE = recipe.Source("recipe", RECIPE_FILE)


def test_a_folder_offers_its_recipes_or_else_trellis_files_and_a_trellis_file_selects_its_recipe(
    model_folder, pension_folder, consport_folder, cagetti_folder, lifecycle_folder, tmp_path
):
    open_folder = model.open_folder
    assert recipe.model_sources(open_folder(model_folder)) == [RECIPE]
    (tmp_path / CONS).parent.mkdir(parents=True)
    shutil.copyfile(model_folder / CONS, tmp_path / CONS)
    assert recipe.model_sources(open_folder(tmp_path)) == []
    pension = open_folder(pension_folder)
    assert recipe.model_sources(pension) == [RECIPE]
    assert recipe.model_sources(open_folder(lifecycle_folder)) == [RECIPE]
    # cons-port holds the two recipes of its two orders, so its trellis files
    # of records are not offered
    assert recipe.model_sources(open_folder(consport_folder)) == [
        recipe.Source("recipe", f"declaration/spec.{name}.yml")
        for name in ("cons-port", "port-cons")
    ]
    assert recipe.model_sources(open_folder(cagetti_folder)) == [
        recipe.Source("trellis", "declaration/trellis.yml")
    ]
    assert recipe.trellis_file(pension, RECIPE) == "declaration/trellis.yml"
    assert recipe.source_of(pension, "declaration/trellis.yml") == RECIPE
    assert recipe.source_of(pension, WORKER_SAVING) is None
    for root in (model_folder, pension_folder, consport_folder, cagetti_folder, lifecycle_folder):
        folder = open_folder(root)
        declared = [
            path
            for path, entry in tree_entries(model.folder_tree(folder)).items()
            if entry["kind"] == "file"
            and entry["role"] == "recipe"
            and Path(path).parent.as_posix() == "declaration"
        ]
        offered = recipe.model_sources(folder)
        assert [source.path for source in offered if source.kind == "recipe"] == declared


def test_spec_yml_is_offered_before_its_variants_in_name_order(scratch_lifecycle, tmp_path):
    text = (scratch_lifecycle / "declaration/spec.yml").read_text(encoding="utf-8")
    for name in ("spec.short.yml", "spec.a.yml"):
        (scratch_lifecycle / "declaration" / name).write_text(text, encoding="utf-8")
    folder = model.open_folder(scratch_lifecycle)
    offered = recipe.model_sources(folder)
    assert offered == [
        RECIPE,
        recipe.Source("recipe", "declaration/spec.a.yml"),
        recipe.Source("recipe", "declaration/spec.short.yml"),
    ]
    for source in offered:
        read = recipe.read_source(folder, source)
        assert recipe.relative(folder, read["provenance"]["recipe"]["path"]) == source.path
    (scratch_lifecycle / "spec.yml").write_text(text, encoding="utf-8")
    assert recipe.model_sources(folder) == offered
    # a folder that also holds declaration/spec.yml gets no note of the
    # recipe at its top
    assert recipe.find_occurrence(folder, RECIPE, CONS).notes == []
    assert recipe.find_occurrence(folder, None, CONS) == recipe.Found(None, None, None, CONS, [])
    durables = shutil.copytree(
        ROOT / "applications/durables",
        tmp_path / "durables",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    assert recipe.model_sources(model.open_folder(durables)) == [
        recipe.Source("recipe", "declaration/spec.yml"),
        recipe.Source("recipe", "declaration/spec.two-stages.yml"),
    ]


def test_a_buffer_is_bound_as_the_occurrence_wanted_with_the_origin_its_record_writes(
    lifecycle_folder,
):
    folder = model.open_folder(lifecycle_folder)
    found = recipe.find_occurrence(folder, RECIPE, DISC, (1, "disc"))
    assert found.position == (1, "disc") and found.origin == str(folder.root / DISC)
    text = Path(found.origin).read_text(encoding="utf-8")
    levels = model.elaborate_buffer(text, found.origin).levels
    late = recipe.bind_occurrence(levels, found)
    assert late.occurrence == "periods[1] / disc" and late.stage.par["β"].value == 0.96
    # periods[0] is the terminal period, whose own calibration sets β = 0.9
    terminal = recipe.find_occurrence(folder, RECIPE, DISC, (0, "disc"))
    assert recipe.bind_occurrence(levels, terminal).stage.par["β"].value == 0.9
    # periods[1] / cons is a stage occurrence of another file, so the first
    # stage occurrence of disc.bl is taken
    assert recipe.find_occurrence(folder, RECIPE, DISC, (1, "cons")).position == (0, "disc")
    cons = recipe.find_occurrence(folder, RECIPE, CONS)
    text = Path(cons.origin).read_text(encoding="utf-8")
    bound = recipe.bind_occurrence(model.elaborate_buffer(text, cons.origin).levels, cons)
    assert bound.notes == []
    assert [recipe.relative(folder, path) for path in recipe.watched_files(folder, cons)] == [
        "declaration/spec.yml",
        "declaration/trellis.yml",
        "declaration/calibration/portfolio.yml",
        "declaration/settings/cons.yml",
        "declaration/stages/cons/methods.bl",
    ]


def test_a_file_no_source_holds_and_a_folder_without_a_source(
    model_folder, pension_folder, cons_text
):
    pension = model.open_folder(pension_folder)
    absent = "declaration/stages/none/none.bl"
    none = recipe.find_occurrence(pension, RECIPE, absent)
    assert none.origin == absent
    assert none.notes == [f"declaration/spec.yml holds no occurrence of {absent}"]
    levels = model.elaborate_buffer(cons_text, CONS_PATH).levels
    assert recipe.bind_occurrence(levels, none) == (
        levels.declared,
        None,
        None,
        [f"declaration/spec.yml holds no occurrence of {absent}"],
        None,
        (),
        None,
    )
    alone = recipe.find_occurrence(model.open_folder(model_folder), None, CONS)
    assert alone == recipe.Found(None, None, None, CONS, [])
    assert recipe.watched_files(model.open_folder(model_folder), alone) == []


def test_a_folder_whose_recipe_stands_at_its_top_offers_no_source_and_says_why(
    pension_folder, tmp_path
):
    copy = tmp_path / "pension-retirement"
    shutil.copytree(pension_folder / "declaration", copy)
    written = (copy / "spec.yml").read_text(encoding="utf-8")
    for held in sorted((copy / "stages").iterdir()):
        (held / f"{held.name}.bl").rename(copy / "stages" / f"{held.name}.bl")
        # each stage's addition stands beside its stage file, as
        # `stages/<key>_methods.bl` (decision MB-V38; specification 0.7)
        (held / "methods.bl").rename(copy / "stages" / f"{held.name}_methods.bl")
        shutil.rmtree(held)
        written = written.replace(f"stages/{held.name}/{held.name}.bl", f"stages/{held.name}.bl")
        written = written.replace(
            f"stages/{held.name}/methods.bl", f"stages/{held.name}_methods.bl"
        )
    (copy / "spec.yml").write_text(written, encoding="utf-8")
    assert len(load_recipe(copy, "spec.yml")["periods"]) == 15
    folder = model.open_folder(copy)
    assert recipe.model_sources(folder) == []
    assert recipe.model_of_declaration(folder) is None
    path = "stages/worker_saving.bl"
    found = recipe.find_occurrence(folder, None, path)
    assert found == recipe.Found(
        None,
        None,
        None,
        path,
        [
            "spec.yml stands at the folder's top, not at declaration/spec.yml; "
            "the Workbench reads a recipe at declaration/spec.yml"
        ],
    )
    text = (copy / path).read_text(encoding="utf-8")
    levels = model.elaborate_buffer(text, path).levels
    stage = levels.declared
    bound = recipe.bind_occurrence(levels, found)
    assert bound.stage is stage and bound.occurrence is None and bound.notes == found.notes
    assert set(model.input_digests(bound.stage, text)) == {"text"}
    assert recipe.watched_files(folder, found) == []


def test_a_models_declaration_opened_by_itself_names_the_model_folder_to_open(
    model_folder, tmp_path
):
    declaration = model.open_folder(model_folder / "declaration")
    assert recipe.model_sources(declaration) == []
    path = "stages/cons/cons.bl"
    assert recipe.find_occurrence(declaration, None, path) == recipe.Found(
        None,
        None,
        None,
        path,
        ["this folder is the declaration/ of portfolio-choice; open portfolio-choice"],
    )
    above = recipe.model_of_declaration(declaration)
    assert above == model_folder.resolve()
    assert recipe.model_sources(model.open_folder(above)) == [RECIPE]
    assert recipe.model_of_declaration(model.open_folder(model_folder)) is None
    (tmp_path / "declaration").mkdir()
    empty = model.open_folder(tmp_path / "declaration")
    assert recipe.model_of_declaration(empty) is None
    assert recipe.find_occurrence(empty, None, path).notes == []


@pytest.mark.parametrize(
    ("held", "moves"),
    [
        ("spec.cons-port.yml", True),
        ("trellis.yml", True),
        ("stages/", True),
        ("README.md", False),
        ("spec.yml/", False),
    ],
)
def test_a_declaration_folder_without_spec_yml_opens_as_its_model_folder(held, moves, tmp_path):
    declaration = tmp_path / "cons-port" / "declaration"
    declaration.mkdir(parents=True)
    if held.endswith("/"):
        (declaration / held).mkdir()
    else:
        (declaration / held).write_text("", encoding="utf-8")
    above = recipe.model_of_declaration(model.open_folder(declaration))
    assert above == (declaration.parent.resolve() if moves else None)


def test_the_declaration_of_every_application_opens_as_the_application(consport_folder, tmp_path):
    consport = model.open_folder(consport_folder / "declaration")
    assert recipe.model_of_declaration(consport) == consport_folder.resolve()
    assert recipe.find_occurrence(consport, None, "stages/cons/cons.bl").notes == [
        "this folder is the declaration/ of cons-port; open cons-port"
    ]
    applications = sorted(path.parent for path in (ROOT / "applications").glob("*/declaration"))
    assert applications
    opened = [
        recipe.model_of_declaration(model.open_folder(path / "declaration"))
        for path in applications
    ]
    assert opened == [path.resolve() for path in applications]
    (tmp_path / "stages").mkdir()
    assert recipe.model_of_declaration(model.open_folder(tmp_path)) is None


def test_a_declaration_folder_is_named_and_listed_as_its_disk_writes_it(tmp_path):
    (tmp_path / "x").mkdir()
    if not (tmp_path / "X").exists():
        pytest.skip("the disk tells letter case apart")
    # a folder `Stages` is no folder `stages`, as the desktop application
    # reads it
    capital = tmp_path / "capital" / "model" / "declaration"
    (capital / "Stages").mkdir(parents=True)
    assert recipe.model_of_declaration(model.open_folder(capital)) is None
    # a folder `declaration` opened as `DECLARATION` is the model's
    # declaration/
    typed = tmp_path / "typed" / "model"
    (typed / "declaration" / "stages").mkdir(parents=True)
    above = recipe.model_of_declaration(model.open_folder(typed / "DECLARATION"))
    assert above == typed.resolve()


class AtTheRoot(type(Path())):
    """A path whose parent is the root `/`, as the parent of a declaration
    folder at a drive's root or at `/` is."""

    @property
    def parent(self):
        return Path("/")


def test_a_declaration_folder_whose_parent_has_no_name_opens_as_itself(tmp_path):
    declaration = tmp_path / "declaration"
    (declaration / "stages").mkdir(parents=True)
    (declaration / "spec.yml").write_text("", encoding="utf-8")
    assert recipe.model_of_declaration(model.open_folder(declaration)) == tmp_path.resolve()
    # the same folder, its parent the root, which has no name
    rooted = model.Folder(AtTheRoot(declaration), None)
    assert (rooted.root.parent.name, rooted.root.name) == ("", "declaration")
    assert recipe.model_of_declaration(rooted) is None
    assert recipe.model_of_declaration(model.Folder(Path("/declaration"), None)) is None


def test_a_recipe_that_does_not_read_is_named_by_the_value_tabs_and_the_main_bar_is_silent(
    scratch_consport,
):
    source = recipe.Source("recipe", "declaration/spec.cons-port.yml")
    (scratch_consport / source.path).write_text("stages: [\n  broken: {\n", encoding="utf-8")
    folder = model.open_folder(scratch_consport)
    found = recipe.find_occurrence(folder, source, CONS)
    assert found.record is None and found.refusal is not None
    text = (scratch_consport / CONS).read_text(encoding="utf-8")
    stage = elaborate_text(text, found.origin)
    current = dataclasses.replace(
        shown_of(stage, text, CONS), source=source, refusal=found.refusal
    )
    # the three value tabs name the recipe by its file name, one sentence
    sentences = [
        app.value_tab(current, name, folder).sentence
        for name in ("Parameters", "Settings", "Methods")
    ]
    assert sentences == ["spec.cons-port.yml does not read"] * 3
    # the main bar says nothing of the occurrences of a recipe never read
    assert app.recipe_head(current, CONS) == ""
    # a recipe that reads and holds no occurrence keeps its sentences
    held = dataclasses.replace(current, refusal=None)
    assert app.value_tab(held, "Parameters", folder).sentence == recipe.NO_OCCURRENCE
    assert app.recipe_head(held, CONS) == "no occurrence of this file in spec.cons-port.yml"


def test_a_stage_that_declares_no_parameter_and_reads_no_setting_says_so_in_its_tabs(
    pension_folder,
):
    folder = model.open_folder(pension_folder)
    found = recipe.find_occurrence(folder, RECIPE, RETIRE_CHOICE)
    text = (pension_folder / RETIRE_CHOICE).read_text(encoding="utf-8")
    bound = recipe.bind_occurrence(model.elaborate_buffer(text, found.origin).levels, found)
    key = found.position[1]
    parameters = recipe.parameters_tab(folder, bound.stage, bound.record, key)
    settings = recipe.settings_tab(folder, bound.stage, bound.record, key)
    assert (parameters.rows, parameters.file, parameters.sentence) == (
        (), None, "retire_choice declares no parameters"
    )
    assert (settings.rows, settings.file, settings.sentence) == (
        (), None, "retire_choice reads no settings"
    )
    # before its methods are bound, the settings the stage reads are not known
    unbound = recipe.settings_tab(folder, model.elaborate_buffer(text, found.origin).levels, bound.record, key)
    assert unbound.sentence == "the recipe lists no settings source for retire_choice"


def test_a_file_requested_in_a_declaration_folder_opens_in_its_model_folder(
    browser, server_on, tmp_path
):
    folder = shutil.copytree(
        ROOT / "applications/buffer-stock",
        tmp_path / "buffer-stock",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    natural = "stages/natural/natural.bl"
    context, tab = new_tab(browser)
    try:
        # the server started on declaration/, the address naming the file
        # from there
        open_workbench(tab, f"{server_on(folder / 'declaration')}?file={natural}")
        opened = f"declaration/{natural}"
        wait_until(lambda: status_settled_on(tab, opened), 90.0, f"{opened} shown")
        wait_until(
            lambda: tab.locator(".bl-tree-root").text_content() == "buffer-stock",
            30.0,
            "the tree's head naming the model folder",
        )
        assert open_path_shown(tab) == opened
    finally:
        context.close()


def test_the_workbench_binds_a_stage_of_a_new_folder_as_its_recipes_occurrence(repository):
    work, _ = repository
    created = creation.create_trellis(work, "lifecycle-demo", list(DEMO_STAGES), "demo_period", 6)
    recipe_file = created.folder / creation.factory_path(creation.RECIPE)
    recipe_file.write_text(filled(recipe_file.read_text(encoding="utf-8")), encoding="utf-8")
    folder = model.open_folder(created.folder)
    sources = recipe.model_sources(folder)
    assert sources == [recipe.Source("recipe", "declaration/spec.yml")]
    found = recipe.find_occurrence(folder, sources[0], CONS)
    assert found.origin == str(created.folder / CONS)
    text = (created.folder / CONS).read_text(encoding="utf-8")
    levels = model.elaborate_buffer(text, found.origin).levels
    stage = levels.declared
    bound = recipe.bind_occurrence(levels, found)
    assert (bound.occurrence, bound.notes) == ("periods[0] / cons", [])
    assert bound.stage is not stage
    assert set(model.input_digests(bound.stage, text)) == {
        "text",
        "calibration",
        "methods",
        "settings",
    }
    declaration = created.folder / "declaration"
    assert recipe.record_files(found.record) == [
        declaration / "calibration/portfolio.yml",
        declaration / "settings/cons_wide.yml",
        declaration / "stages/cons/methods.bl",
    ]
    assert [recipe.relative(folder, path) for path in recipe.watched_files(folder, found)] == [
        "declaration/spec.yml",
        "declaration/trellis.yml",
        "declaration/calibration/portfolio.yml",
        "declaration/settings/cons_wide.yml",
        "declaration/stages/cons/methods.bl",
    ]


def test_the_pension_stage_file_is_bound_as_its_first_occurrence_and_waits_for_its_values(
    pension_folder, tmp_path
):
    stage_file = WORKER_SAVING
    copy = shutil.copytree(pension_folder, tmp_path / "pension-retirement")
    (copy / "declaration/trellis.yml").rename(copy / "declaration/pension.yml")
    text = (copy / "declaration/spec.yml").read_text(encoding="utf-8")
    assert text.count("\ntrellis: trellis.yml\n") == 1
    (copy / "declaration/spec.yml").write_text(
        text.replace("\ntrellis: trellis.yml\n", "\ntrellis: pension.yml\n"), encoding="utf-8"
    )
    for root, trellis_name in ((pension_folder, "trellis.yml"), (copy, "pension.yml")):
        folder = model.open_folder(root)
        found = recipe.find_occurrence(folder, RECIPE, stage_file)
        assert found.position == (0, "worker_saving") and found.notes == []
        assert found.origin == str(root.resolve() / stage_file)
        text = Path(found.origin).read_text(encoding="utf-8")
        levels = model.elaborate_buffer(text, found.origin).levels
        stage = levels.declared
        bound = recipe.bind_occurrence(levels, found)
        assert bound.occurrence == "periods[0] / worker_saving"
        # the stage's calibration is the slot $fill, which no keyword fills,
        # so its methods and settings wait for the values of its parameters
        assert bound.stage is not stage and bound.stage.bindings.calibration is None
        assert bound.stage.bindings.settings is None and not bound.stage.methods
        assert (bound.notes, bound.failures, bound.declared) == ([], (), None)
        assert recipe.watched_files(folder, found) == [
            root.resolve() / "declaration/spec.yml",
            root.resolve() / "declaration" / trellis_name,
            root.resolve() / "declaration/settings/worker_saving.yml",
            root.resolve() / "declaration/stages/worker_saving/methods.bl",
        ]


def cons_bound_with(model_folder: Path, **sources) -> recipe.Bound:
    """The cons stage of the portfolio model bound as its occurrence, with
    `sources` in place of the sources of the occurrence's record."""
    found = recipe.find_occurrence(model.open_folder(model_folder), RECIPE, CONS)
    found = found._replace(record={**found.record, **sources})
    text = Path(found.origin).read_text(encoding="utf-8")
    return recipe.bind_occurrence(model.elaborate_buffer(text, found.origin).levels, found)


def test_a_refused_value_ends_the_steps_at_the_declared_level_with_one_refusal(model_folder):
    found = recipe.find_occurrence(model.open_folder(model_folder), RECIPE, CONS)
    # ρ is declared in [1, ∞) in cons.bl
    bound = cons_bound_with(model_folder, calibration={**found.record["calibration"], "ρ": 0.5})
    (failure,) = bound.failures
    assert (failure.operation, failure.occurrences) == ("calibrate", ((0, "cons"),))
    assert bound.stage.bindings.calibration is None and bound.stage.bindings.settings is None
    assert not bound.stage.methods and bound.declared is None


def test_the_stage_as_declared_holds_the_parameter_values_without_methods_or_settings(
    model_folder,
):
    bound = cons_bound_with(model_folder)
    assert bound.declared.par["ρ"].value == 6.0 and bound.declared.bindings.settings is None
    assert not bound.declared.methods
    assert bound.stage.bindings.settings is not None and bound.stage.methods


def test_a_stage_without_parameters_takes_the_empty_calibration(tmp_path):
    root = repository_copy(RETIREMENT_CHOICE, tmp_path / "retirement-choice")
    folder = model.open_folder(root)
    path = "declaration/stages/bequest/bequest.bl"
    found = recipe.find_occurrence(folder, recipe.model_sources(folder)[0], path)
    text = (root / path).read_text(encoding="utf-8")
    bound = recipe.bind_occurrence(model.elaborate_buffer(text, found.origin).levels, found)
    assert dict(bound.stage.bindings.calibration) == {} and bound.declared is not None
    assert "calibration" in model.input_digests(bound.stage, text)


@pytest.mark.parametrize(
    "others",
    [
        pytest.param({}, id="settings follow the methods"),
        pytest.param({"settings": {}}, id="the methods are the last source"),
    ],
)
def test_a_methods_source_that_is_no_methods_file_is_refused_at_the_parameterized_level(
    model_folder, others
):
    bound = cons_bound_with(model_folder, methods=["declaration/settings/cons.yml"], **others)
    (failure,) = bound.failures
    assert (failure.operation, failure.rule) == ("methodize", "readable-form")
    assert bound.stage.par["ρ"].value == 6.0 and bound.stage.bindings.settings is None
    assert bound.declared is None


def test_a_target_the_stage_lacks_is_a_refusal_of_methodize(model_folder, monkeypatch):
    bind = Stage.bind

    def lacking(self, source, *, files=None):
        # the methods source of the record is a list, and only its step refuses
        if not isinstance(source, list):
            return bind(self, source, files=files)
        message = "'no_such_builder' in stage 'cons' names no builder"
        raise TargetError("no_such_builder", "cons", TARGET_RULES[0], (), message)

    monkeypatch.setattr(Stage, "bind", lacking)
    (failure,) = cons_bound_with(model_folder).failures
    assert (failure.operation, failure.rule) == ("methodize", TARGET_RULES[0])


def test_a_refused_setting_names_the_place_of_its_key_in_the_settings_file(model_folder):
    found = recipe.find_occurrence(model.open_folder(model_folder), RECIPE, CONS)
    # n_a is declared in ℕ in the methods file of cons
    bound = cons_bound_with(model_folder, settings={**found.record["settings"], "n_a": 2.5})
    (failure,) = bound.failures
    (place,) = failure.related
    assert (failure.operation, failure.rule) == ("configure", "setting-outside-set")
    assert (place.role, Path(place.file).name, place.address) == (
        "rejected setting",
        "cons.yml",
        "n_a",
    )


def test_a_setting_that_names_a_parameter_is_judged_by_the_settings_step_alone(model_folder):
    found = recipe.find_occurrence(model.open_folder(model_folder), RECIPE, CONS)
    # ρ is a parameter of cons.bl, and its methods file declares no setting ρ
    bound = cons_bound_with(model_folder, settings={**found.record["settings"], "ρ": 3.0})
    assert bound.failures == () and bound.stage.bindings.settings["ρ"] == 3.0
    assert bound.stage.par["ρ"].value == 6.0


def test_a_settings_mapping_under_its_section_is_bound_as_the_flat_mapping(model_folder):
    found = recipe.find_occurrence(model.open_folder(model_folder), RECIPE, CONS)
    bound = cons_bound_with(model_folder, settings={"settings": found.record["settings"]})
    assert bound.failures == ()
    assert dict(bound.stage.bindings.settings) == found.record["settings"]


def test_a_methods_source_that_is_the_path_of_a_yaml_file_is_refused_by_methodize(model_folder):
    bound = cons_bound_with(model_folder, methods="declaration/settings/cons.yml")
    (failure,) = bound.failures
    assert (failure.operation, failure.rule) == ("methodize", "readable-form")


def test_an_empty_methods_source_leaves_no_stage_as_declared(model_folder):
    bound = cons_bound_with(model_folder, methods=[])
    assert bound.failures == () and bound.stage.bindings.settings is not None
    assert bound.declared is None


def test_the_steps_end_at_the_last_source_that_is_not_empty(model_folder):
    bound = cons_bound_with(model_folder, settings={})
    assert bound.failures == () and bound.stage.methods
    assert bound.stage.bindings.settings is None


def test_the_settings_tab_of_a_stage_that_waits_says_so(model_folder):
    folder = model.open_folder(model_folder)
    bound = cons_bound_with(model_folder, calibration={})
    assert recipe.settings_tab(folder, bound.stage, bound.record, "cons") == recipe.Tab(
        (), None, "the settings of cons are bound once its parameters have values"
    )


def test_the_tab_of_an_empty_source_does_not_say_that_the_stage_waits(model_folder):
    folder = model.open_folder(model_folder)
    found = recipe.find_occurrence(folder, RECIPE, CONS)
    refused = {**found.record["calibration"], "ρ": 0.5}
    bound = cons_bound_with(model_folder, calibration=refused, settings={})
    assert recipe.settings_tab(folder, bound.stage, bound.record, "cons").sentence is None
    assert recipe.methods_tab(folder, bound.stage, bound.record, "cons").sentence == (
        "the methods of cons are bound once its parameters have values"
    )


def test_a_recipes_trellis_file_is_the_file_the_package_reads(scratch_lifecycle):
    declaration = scratch_lifecycle / "declaration"
    (declaration / "trellis.yml").rename(declaration / "lifecycle.yml")
    recipe_file = declaration / "spec.yml"
    recipe_file.write_text(
        recipe_file.read_text(encoding="utf-8").replace(
            "trellis: trellis.yml", "trellis: lifecycle"
        ),
        encoding="utf-8",
    )
    folder = model.open_folder(scratch_lifecycle)
    assert recipe.trellis_file(folder, RECIPE) == "declaration/lifecycle.yml"
    assert recipe.source_of(folder, "declaration/lifecycle.yml") == RECIPE
    files = trellis.files_read(folder, RECIPE, recipe.read_source(folder, RECIPE))
    read = {recipe.relative(folder, path) for path in files}
    assert {"declaration/spec.yml", "declaration/lifecycle.yml", "declaration/period.yml"} <= read


def test_a_recipe_that_names_no_trellis_file_is_refused_and_none_is_assumed(
    scratch_lifecycle,
):
    recipe_file = scratch_lifecycle / "declaration/spec.yml"
    text = recipe_file.read_text(encoding="utf-8")
    assert text.count("\ntrellis: trellis.yml\n") == 1
    recipe_file.write_text(text.replace("\ntrellis: trellis.yml\n", "\n"), encoding="utf-8")
    folder = model.open_folder(scratch_lifecycle)
    outcome = trellis.show_trellis(folder, RECIPE)
    assert outcome.shown is None
    assert (outcome.refusal.rule, outcome.refusal.address) == ("recipe-shape", "trellis")
    assert recipe.trellis_file(folder, RECIPE) is None
    files = trellis.files_of_refusal(folder, RECIPE, outcome.refusal)
    assert [recipe.relative(folder, path) for path in files] == ["declaration/spec.yml"]
    found = recipe.find_occurrence(folder, RECIPE, CONS)
    assert found.position is None and found.refusal == outcome.refusal
    assert found.notes == [
        "the recipe names no trellis file\n`trellis: trellis.yml`, the path from this folder"
    ]
    assert found.notes == [model.sentence(outcome.refusal)]
    watched = recipe.watched_files(folder, found)
    assert [recipe.relative(folder, path) for path in watched] == ["declaration/spec.yml"]
    assert recipe.source_of(folder, "declaration/trellis.yml") is None
    assert recipe.trellis_entry(folder, RECIPE) is None


def test_the_recipe_as_a_table_at_the_heads_period(lifecycle_folder):
    folder = model.open_folder(lifecycle_folder)
    syntactic = recipe.read_source(folder, RECIPE)
    rows = recipe.table(folder, RECIPE, syntactic, 0)
    assert [(row.key, row.active) for row in rows] == [
        ("port", True),
        ("cons", True),
        ("disc", True),
    ]
    (addition,) = rows[1].cells["methods"].entries
    assert addition == recipe.Entry(
        "stages/cons/methods.bl", False, "declaration/spec.yml", "stages.cons.methods.all[0]", None
    )
    (slot,) = rows[2].cells["settings"].entries
    assert slot == recipe.Entry(
        "$disc_settings", True, "declaration/spec.yml", "stages.disc.settings.all[0]", None
    )
    disc = rows[2].cells["calibration"]
    assert [entry.text for entry in disc.entries] == [
        "calibration/portfolio",
        "calibration/terminal",
    ]
    assert {
        name: [entry.address for entry in entries] for name, entries in disc.lists.items()
    } == {
        "all": ["stages.disc.calibration.all[0]"],
        "0-0": ["stages.disc.calibration.0-0[0]"],
    }
    later = recipe.table(folder, RECIPE, syntactic, 1)
    assert [entry.text for entry in later[2].cells["calibration"].entries] == [
        "calibration/portfolio"
    ]


def test_each_list_of_a_binding_is_a_line_with_the_periods_it_holds_for(lifecycle_folder):
    folder = model.open_folder(lifecycle_folder)
    syntactic = recipe.read_source(folder, RECIPE)
    rows = recipe.table(folder, RECIPE, syntactic, 0)
    disc = rows[2].cells["calibration"]
    portfolio, terminal = disc.lists["all"] + disc.lists["0-0"]
    assert disc.lines == (
        recipe.BindingLine("all", "all", (portfolio,), False),
        recipe.BindingLine("0-0", "periods 0–0", (terminal,), True),
    )
    later = recipe.table(folder, RECIPE, syntactic, 1)[2].cells["calibration"]
    assert [(line.holds_for, line.at_head) for line in later.lines] == [
        ("all", False),
        ("periods 0–0", False),
    ]
    (addition,) = rows[1].cells["methods"].lines
    assert addition == recipe.BindingLine("all", "all", rows[1].cells["methods"].entries, False)
    (slot,) = rows[2].cells["settings"].lines
    assert slot == recipe.BindingLine("all", "all", rows[2].cells["settings"].entries, False)


def test_the_table_of_a_trellis_file_holds_each_records_one_value(consport_folder):
    folder = model.open_folder(consport_folder)
    source = recipe.Source("trellis", "declaration/trellis.port-cons-vfi.yml")
    rows = recipe.table(folder, source, recipe.read_source(folder, source), 2)
    assert [row.key for row in rows] == ["port", "cons", "disc"]
    assert rows[1].cells["methods"].entries == (
        recipe.Entry(
            "stages/cons/methods.vfi.bl",
            False,
            "declaration/trellis.port-cons-vfi.yml",
            "periods[0].stages.cons.methods",
            None,
        ),
    )
    # the record of disc writes its settings as the mapping `{}` in place
    assert rows[2].cells["settings"].entries[0].text == "{}"
    # the record's one value is one line, which holds for no range the
    # recipe writes (unit L, Task 11)
    assert rows[1].cells["methods"].lines == (
        recipe.BindingLine(None, "", rows[1].cells["methods"].entries, False),
    )


def test_the_files_a_cell_may_take(lifecycle_folder):
    folder = model.open_folder(lifecycle_folder)
    found = recipe.choices(folder, "methods")
    assert [choice.path for choice in found] == [
        "declaration/stages/cons/methods.bl",
        "declaration/stages/cons/methods.vfi.bl",
        "declaration/stages/disc/methods.bl",
        "declaration/stages/port/methods.bl",
    ]
    # a choice holds the first comment line of its file and nothing more
    assert found[0] == recipe.Choice(
        "declaration/stages/cons/methods.bl",
        "The methods of the consumption stage as an addition to",
        None,
    )
    assert found[1].comment.startswith("Value function iteration on the decision value builder")
    assert recipe.choices(folder, "nothing") == []

def test_a_choice_replaces_one_entry_keeping_the_comments_and_the_other_entries(
    scratch_lifecycle, scratch_consport
):
    folder = model.open_folder(scratch_lifecycle)
    recipe_file = scratch_lifecycle / "declaration/spec.yml"
    before = recipe_file.read_text(encoding="utf-8")
    rows = recipe.table(folder, RECIPE, recipe.read_source(folder, RECIPE), 1)
    (addition,) = rows[1].cells["methods"].entries
    assert (
        recipe.written_name(folder, RECIPE, addition, "declaration/stages/disc/methods.bl")
        == "stages/disc/methods.bl"
    )
    assert (
        recipe.written_name(folder, RECIPE, rows[0].stage, "declaration/stages/disc/disc.bl")
        == "stages/disc/disc.bl"
    )
    trellis_entry = recipe.trellis_entry(folder, RECIPE)
    assert recipe.written_name(folder, RECIPE, trellis_entry, "declaration/trellis.yml") == (
        "trellis.yml"
    )
    written = recipe.choose(folder, RECIPE, addition, "declaration/stages/cons/methods.vfi.bl", before)
    assert written == before.replace("stages/cons/methods.bl", "stages/cons/methods.vfi.bl")
    assert recipe_file.read_text(encoding="utf-8") == before
    (portfolio,) = rows[0].cells["calibration"].entries
    assert recipe.choose(folder, RECIPE, portfolio, "$fill", before) == before.replace(
        "calibration: {all: [calibration/portfolio]}, methods: {all: [stages/port/methods.bl]}",
        "calibration: {all: [$fill]}, methods: {all: [stages/port/methods.bl]}",
    )
    consport = model.open_folder(scratch_consport)
    source = recipe.Source("trellis", "declaration/trellis.port-cons-vfi.yml")
    entry = (
        recipe.table(consport, source, recipe.read_source(consport, source), 0)[1]
        .cells["methods"]
        .entries[0]
    )
    assert (
        recipe.written_name(consport, source, entry, "declaration/stages/cons/methods.bl")
        == "stages/cons/methods.bl"
    )
    text = (scratch_consport / source.path).read_text(encoding="utf-8")
    assert recipe.choose(consport, source, entry, "declaration/stages/cons/methods.bl", text) == (
        text.replace("methods: stages/cons/methods.vfi.bl", "methods: stages/cons/methods.bl")
    )


def test_the_trellis_file_and_the_stage_files_are_answered_as_written(
    lifecycle_folder, pension_folder, consport_folder
):
    folder = model.open_folder(lifecycle_folder)
    assert recipe.trellis_entry(folder, RECIPE) == recipe.Entry(
        "trellis.yml", False, "declaration/spec.yml", "trellis", None
    )
    assert recipe.trellis_entry(model.open_folder(pension_folder), RECIPE) == recipe.Entry(
        "trellis.yml", False, "declaration/spec.yml", "trellis", None
    )
    consport = model.open_folder(consport_folder)
    source = recipe.Source("trellis", "declaration/trellis.port-cons-vfi.yml")
    # a trellis file is its own trellis file, and so names none
    assert recipe.trellis_entry(consport, source) is None
    rows = recipe.table(folder, RECIPE, recipe.read_source(folder, RECIPE), 0)
    assert [row.stage for row in rows] == [
        recipe.Entry(
            f"stages/{key}/{key}.bl", False, "declaration/spec.yml", f"stages.{key}.stage", None
        )
        for key in ("port", "cons", "disc")
    ]
    rows = recipe.table(consport, source, recipe.read_source(consport, source), 2)
    # the trellis file names the demonstration's consumption stage file
    # since decision SD-39
    assert [row.stage for row in rows] == [
        recipe.Entry(
            f"stages/{key}/{key}.bl",
            False,
            "declaration/trellis.port-cons-vfi.yml",
            f"periods[0].stages.{key}.stage",
            None,
        )
        for key in ("port", "cons", "disc")
    ]


def test_a_choice_is_refused_where_the_text_no_longer_writes_the_entry(scratch_lifecycle):
    folder = model.open_folder(scratch_lifecycle)
    (addition,) = (
        recipe.table(folder, RECIPE, recipe.read_source(folder, RECIPE), 0)[1]
        .cells["methods"]
        .entries
    )
    original = (scratch_lifecycle / "declaration/spec.yml").read_text(encoding="utf-8")
    sentence = "the file no longer writes stages/cons/methods.bl at stages.cons.methods.all[0]"
    for written in ("stages/cons/methods.vfi.bl", ""):
        changed = original.replace("stages/cons/methods.bl", written)
        with pytest.raises(ValueError) as refused:
            recipe.choose(
                folder, RECIPE, addition, "declaration/stages/cons/methods.vfi.bl", changed
            )
        assert str(refused.value) == sentence


def test_the_table_of_a_recipe_that_no_longer_reads_is_total(scratch_lifecycle):
    folder = model.open_folder(scratch_lifecycle)
    syntactic = recipe.read_source(folder, RECIPE)
    recipe_file = scratch_lifecycle / "declaration/spec.yml"
    original = recipe_file.read_text(encoding="utf-8")
    recipe_file.write_text(original + "  broken: [\n", encoding="utf-8")
    assert recipe.table(folder, RECIPE, syntactic, 1) == []
    assert recipe.trellis_entry(folder, RECIPE) is None
    start = original.index("  cons: {")
    end = original.index("\n", start)
    recipe_file.write_text(
        original[:start] + "  cons: [stages/cons/methods.bl]" + original[end:], encoding="utf-8"
    )
    rows = recipe.table(folder, RECIPE, syntactic, 1)
    assert [row.key for row in rows] == ["port", "cons", "disc"]
    assert rows[1].cells == {kind: recipe.Cell(kind, (), {}) for kind in recipe.KINDS}
    assert rows[1].stage is None
    assert recipe.trellis_entry(folder, RECIPE).text == "trellis.yml"


def test_the_table_reads_the_unsaved_texts_as_the_reading_of_the_source_does(
    lifecycle_folder, consport_folder
):
    folder = model.open_folder(lifecycle_folder)
    text = (lifecycle_folder / RECIPE_FILE).read_text(encoding="utf-8")
    chosen = text.replace("stages/cons/methods.bl", "stages/cons/methods.vfi.bl")
    texts = trellis.texts_of(unsaved_of(lifecycle_folder, {RECIPE_FILE: chosen}))
    syntactic = recipe.read_source(folder, RECIPE, texts)
    (entry,) = recipe.table(folder, RECIPE, syntactic, 0, texts)[1].cells["methods"].entries
    assert (entry.text, entry.slot) == ("stages/cons/methods.vfi.bl", False)
    (on_disk,) = recipe.table(folder, RECIPE, syntactic, 0)[1].cells["methods"].entries
    assert (on_disk.text, on_disk.slot) == ("stages/cons/methods.bl", False)
    assert recipe.trellis_entry(folder, RECIPE, texts).text == "trellis.yml"
    broken = trellis.texts_of(unsaved_of(lifecycle_folder, {RECIPE_FILE: text + "  broken: [\n"}))
    assert recipe.table(folder, RECIPE, syntactic, 0, broken) == []
    assert recipe.trellis_entry(folder, RECIPE, broken) is None

    consport = model.open_folder(consport_folder)
    source = recipe.Source("trellis", "declaration/trellis.port-cons-vfi.yml")
    written = (consport_folder / source.path).read_text(encoding="utf-8")
    buffer = written.replace(
        "methods: stages/cons/methods.vfi.bl", "methods: stages/cons/methods.bl"
    )
    texts = trellis.texts_of(unsaved_of(consport_folder, {source.path: buffer}))
    rows = recipe.table(consport, source, recipe.read_source(consport, source, texts), 2, texts)
    assert rows[1].cells["methods"].entries[0].text == "stages/cons/methods.bl"
    rows = recipe.table(consport, source, recipe.read_source(consport, source), 2)
    assert rows[1].cells["methods"].entries[0].text == "stages/cons/methods.vfi.bl"


def test_an_empty_list_written_all_colon_is_a_cell_with_no_entry(scratch_lifecycle):
    recipe_file = scratch_lifecycle / "declaration/spec.yml"
    text = recipe_file.read_text(encoding="utf-8")
    assert text.count("methods: {all: [stages/disc/methods.bl]}") == 1
    recipe_file.write_text(
        text.replace("methods: {all: [stages/disc/methods.bl]}", "methods: {all: }"),
        encoding="utf-8",
    )
    folder = model.open_folder(scratch_lifecycle)
    rows = recipe.table(folder, RECIPE, recipe.read_source(folder, RECIPE), 0)
    (disc,) = [row for row in rows if row.key == "disc"]
    # YAML reads `{all: }` as `{all: null}`, and the factory reads null as an
    # empty list
    assert disc.cells["methods"] == recipe.Cell(
        "methods", (), {"all": ()}, (recipe.BindingLine("all", "all", (), False),)
    )


def test_a_choice_whose_entry_cannot_be_replaced_is_refused_in_the_package_s_sentence(
    scratch_lifecycle,
):
    folder = model.open_folder(scratch_lifecycle)
    (addition,) = (
        recipe.table(folder, RECIPE, recipe.read_source(folder, RECIPE), 0)[1]
        .cells["methods"]
        .entries
    )
    anchored = (
        (scratch_lifecycle / "declaration/spec.yml")
        .read_text(encoding="utf-8")
        .replace(
            "methods: {all: [stages/cons/methods.bl]}", "methods: {all: [&m stages/cons/methods.bl]}"
        )
        .replace("methods: {all: [stages/disc/methods.bl]}", "methods: {all: [*m]}")
    )
    with pytest.raises(ValueError) as refused:
        recipe.choose(folder, RECIPE, addition, "declaration/stages/cons/methods.vfi.bl", anchored)
    assert str(refused.value) == (
        "'stages/cons/methods.vfi.bl' cannot be written as a string at "
        "'stages.cons.methods.all[0]'"
    )


def test_a_stage_s_periods_are_written_in_the_recipe_s_text(scratch_durables):
    folder = model.open_folder(scratch_durables)
    text = (scratch_durables / "declaration/spec.yml").read_text(encoding="utf-8")
    rows = recipe.table(folder, RECIPE, recipe.read_source(folder, RECIPE), 0)
    assert [(row.key, row.periods and row.periods.text) for row in rows] == [
        ("tenure", None),
        ("keeper_cons", None),
        ("adjuster_cons", None),
        ("bequest", "0–0"),
    ]
    assert rows[3].periods.address == "stages.bequest.periods"

    def row_of(written, key):
        (line,) = [line for line in written.splitlines() if line.startswith(f"  {key}:")]
        return line

    replaced = recipe.write_periods(text, "bequest", "0-1", "0–0")
    assert row_of(replaced, "bequest").endswith(
        "methods: {all: [stages/bequest/methods.bl]}, periods: [0, 1]}"
    )
    added = recipe.write_periods(text, "tenure", "2–5", None)
    assert row_of(added, "tenure").endswith("stages/tenure/methods.bl]}, periods: [2, 5]}")
    assert row_of(recipe.write_periods(text, "tenure", "[3, 4]", None), "tenure").endswith(
        "periods: [3, 4]}"
    )
    assert row_of(recipe.write_periods(text, "tenure", "7", None), "tenure").endswith(
        "periods: [7, 7]}"
    )
    assert row_of(recipe.write_periods(text, "bequest", " ", "0–0"), "bequest").endswith(
        "methods: {all: [stages/bequest/methods.bl]}}"
    )
    assert recipe.write_periods(text, "tenure", "", None) == text
    for typed, shown, sentence in (
        ("late", "0–0", "late is no range of periods; write lo–hi"),
        ("1-", "0–0", "1- is no range of periods; write lo–hi"),
        ("1", None, "the file no longer writes no periods at stages.bequest.periods"),
        ("1", "0–5", "the file no longer writes 0–5 at stages.bequest.periods"),
    ):
        with pytest.raises(ValueError) as refused:
            recipe.write_periods(text, "bequest", typed, shown)
        assert str(refused.value) == sentence


def test_the_files_a_cell_may_take_include_one_that_cannot_be_read(scratch_lifecycle):
    stages = scratch_lifecycle / "declaration/stages"
    (stages / "cons/methods.binary.bl").write_bytes(b"\xff\xfe policy.method : !egm\n")
    (stages / "disc/methods.stage.bl").write_text("@stage: disc\n", encoding="utf-8")
    folder = model.open_folder(scratch_lifecycle)
    found = {choice.path: choice for choice in recipe.choices(folder, "methods")}
    binary = found["declaration/stages/cons/methods.binary.bl"]
    assert binary.comment == ""
    assert binary.unread.startswith("the file cannot be read: ")
    assert "declaration/stages/disc/methods.stage.bl" not in found
    assert found["declaration/stages/cons/methods.bl"].unread is None


def test_value_place_is_the_place_of_the_last_source_that_sets_the_parameter(lifecycle_folder):
    folder = model.open_folder(lifecycle_folder)
    cons = recipe.find_occurrence(folder, RECIPE, CONS)
    assert recipe.value_place(folder, cons.record, "calibration", "ρ") == recipe.Place(
        "declaration/calibration/portfolio.yml", "calibration.ρ", 5
    )
    terminal = recipe.find_occurrence(folder, RECIPE, DISC, (0, "disc"))
    later = recipe.find_occurrence(folder, RECIPE, DISC, (1, "disc"))
    assert recipe.value_place(folder, terminal.record, "calibration", "β") == recipe.Place(
        "declaration/calibration/terminal.yml", "calibration.β", 3
    )
    assert recipe.value_place(folder, later.record, "calibration", "β") == recipe.Place(
        "declaration/calibration/portfolio.yml", "calibration.β", 4
    )
    assert recipe.value_place(folder, cons.record, "calibration", "m_d") is None
    assert recipe.value_place(folder, None, "calibration", "ρ") is None


def test_a_parameter_s_value_is_written_as_typed_and_judged_by_the_package_s_calibration(
    retirement_folder, tmp_path
):
    copy = shutil.copytree(retirement_folder, tmp_path / "retirement-choice")
    folder = model.open_folder(copy)
    path = "declaration/stages/worker_cons/worker_cons.bl"
    calibration = copy / "declaration/calibration/retirement.yml"
    found = recipe.find_occurrence(folder, RECIPE, path)
    text = (copy / path).read_text(encoding="utf-8")
    assert text.count("y : ℝ₊₊") == 1
    assert calibration.read_text(encoding="utf-8").split("\n")[5] == "  y: 20"
    natural_text = text.replace("y : ℝ₊₊", "y : ℕ")

    def notes_naming_y(stage_text: str) -> list[str]:
        # the notes of the stage bound with the calibration as the file now
        # writes it that name the parameter `y`
        again = recipe.find_occurrence(folder, RECIPE, path)
        levels = model.elaborate_buffer(stage_text, again.origin).levels
        bound = recipe.bind_occurrence(levels, again)
        return [note for note in bound.notes if "parameter 'y'" in note]

    written = recipe.write_value(
        folder, found.record, "worker_cons", "calibration", "y", "20", "21.5"
    )
    assert written.saved and written.text.split("\n")[5] == "  y: 21.5"
    (note,) = notes_naming_y(natural_text)
    assert "the value 21.5 lies outside the declared set ℕ" in note
    written = recipe.write_value(
        folder, found.record, "worker_cons", "calibration", "y", "21.5", "21"
    )
    assert written.saved and written.text.split("\n")[5] == "  y: 21"
    assert notes_naming_y(natural_text) == []
    # YAML reads 1e-5, which has no decimal point, as text
    written = recipe.write_value(
        folder, found.record, "worker_cons", "calibration", "y", "21", "1e-5"
    )
    assert written.saved and written.text.split("\n")[5] == "  y: 1e-5"
    (note,) = notes_naming_y(text)
    assert "the value '1e-5' lies outside the declared set ℝ₊₊" in note
    before = calibration.read_text(encoding="utf-8")
    refused = recipe.write_value(
        folder, found.record, "worker_cons", "calibration", "y", "1e-5", "[1, 2]"
    )
    assert (refused.saved, refused.reason) == (
        False,
        "a list is no string, int, float, boolean or tag, and cannot be written at "
        "'calibration.y'",
    )
    assert calibration.read_text(encoding="utf-8") == before


def test_a_value_typed_for_an_unvalued_parameter_is_added_as_the_writer_writes_it(
    scratch_durables,
):
    folder = model.open_folder(scratch_durables)
    calibration = scratch_durables / "declaration/calibration/durables.yml"
    text = calibration.read_text(encoding="utf-8")
    assert text.count("  R_H: 1.0\n") == 1
    calibration.write_text(text.replace("  R_H: 1.0\n", ""), encoding="utf-8")
    # a value that no file writes goes to the last file of the calibration
    # list of tenure, wage_schedule.yml, since the slot after it is no file
    source = scratch_durables / "declaration/calibration/wage_schedule.yml"
    before = source.read_bytes()
    found = recipe.find_occurrence(folder, RECIPE, TENURE, (3, "tenure"))
    text = (scratch_durables / TENURE).read_text(encoding="utf-8")
    tenure = recipe.bind_occurrence(model.elaborate_buffer(text, found.origin).levels, found)
    for typed in ("--- 1.05", "\ufeff1.05"):
        rows = recipe.parameters_tab(folder, tenure.stage, tenure.record, "tenure").rows
        assert next(row.value for row in rows if row.name == "R_H") == "unvalued"
        written = recipe.write_value(
            folder, tenure.record, "tenure", "calibration", "R_H", "unvalued", typed
        )
        assert written.saved
        assert written.text == before.decode("utf-8") + "  R_H: 1.05\n"
        rows = recipe.parameters_tab(folder, tenure.stage, tenure.record, "tenure").rows
        assert next(row.value for row in rows if row.name == "R_H") == "1.05"
        source.write_bytes(before)


def test_a_value_no_file_writes_as_an_entry_of_its_own_is_refused_and_written_nowhere(
    scratch_lifecycle,
):
    folder = model.open_folder(scratch_lifecycle)
    calibration = scratch_lifecycle / "declaration/calibration/portfolio.yml"
    text = calibration.read_text(encoding="utf-8")
    assert text.count("\n  β: 0.96\n") == 1
    sentence = "no calibration file of disc writes β as an entry of its own"
    merged = text.replace("\n  β: 0.96\n", "\n  <<: {β: 0.96}\n")
    calibration.write_text(merged, encoding="utf-8")
    found = recipe.find_occurrence(folder, RECIPE, DISC, (1, "disc"))
    stage = elaborate_text(Path(found.origin).read_text(encoding="utf-8"), found.origin)
    rows = recipe.parameters_tab(folder, stage, found.record, "disc").rows
    assert next((row.value, row.place) for row in rows if row.name == "β") == ("0.96", None)
    refused = recipe.write_value(folder, found.record, "disc", "calibration", "β", "0.96", "0.95")
    assert (refused.saved, refused.reason) == (False, sentence)
    assert calibration.read_text(encoding="utf-8") == merged
    calibration.write_text(text, encoding="utf-8")
    found = recipe.find_occurrence(folder, RECIPE, DISC, (1, "disc"))
    dropped = text.replace("\n  β: 0.96\n", "\n")
    calibration.write_text(dropped, encoding="utf-8")
    refused = recipe.write_value(folder, found.record, "disc", "calibration", "β", "0.96", "0.95")
    assert (refused.saved, refused.reason) == (False, sentence)
    assert calibration.read_text(encoding="utf-8") == dropped


def test_find_occurrence_and_uses_of_read_the_unsaved_recipe(scratch_folder):
    folder = model.open_folder(scratch_folder)
    stages = scratch_folder / "declaration/stages/disc"
    shutil.copy(stages / "disc.bl", stages / "disc_copy.bl")
    copied = "declaration/stages/disc/disc_copy.bl"
    written = (scratch_folder / RECIPE_FILE).read_text(encoding="utf-8")
    text = written.replace(
        "disc: {stage: stages/disc/disc.bl", "disc: {stage: stages/disc/disc_copy.bl"
    )
    assert text != written
    texts = trellis.texts_of(unsaved_of(scratch_folder, {RECIPE_FILE: text}))
    positions = tuple((h, "disc") for h in range(6))
    found = recipe.find_occurrence(folder, RECIPE, copied, (3, "disc"), texts)
    assert (found.position, found.notes, found.positions) == ((3, "disc"), [], positions)
    assert recipe.uses_of(folder, [RECIPE], copied, texts) == [(RECIPE, positions)]
    alone = recipe.find_occurrence(folder, RECIPE, copied)
    note = f"{RECIPE_FILE} holds no occurrence of {copied}"
    assert (alone.position, alone.notes) == (None, [note])
    assert recipe.uses_of(folder, [RECIPE], copied) == [(RECIPE, ())]


def test_the_methods_tab_offers_at_each_target_the_tags_the_package_admits_there(
    model_folder,
):
    folder = model.open_folder(model_folder)
    found = recipe.find_occurrence(folder, RECIPE, CONS)
    text = Path(found.origin).read_text(encoding="utf-8")
    cons = recipe.bind_occurrence(model.elaborate_buffer(text, found.origin).levels, found)
    tab = recipe.methods_tab(folder, cons.stage, cons.record, "cons")
    assert (tab.file, tab.sentence) == ("declaration/stages/cons/methods.bl", None)
    # the addition gives dcsn_to_cntn a handler and no method word
    assert [(row.target, row.tag, row.bound) for row in tab.rows] == [
        ("arvl_to_dcsn", "!deterministic", "!deterministic"),
        ("dcsn_to_cntn", "", "handler only"),
        ("cntn_to_dcsn.evaluate", "!Linear", "!Linear"),
        ("policy", "!egm", "!egm"),
    ]
    shown = {row.target: row.choices for row in tab.rows}
    for target in shown:
        assert shown[target] == admitted_methods(cons.stage, target)
    assert "!egm" in shown["policy"]
    assert shown["cntn_to_dcsn.evaluate"] == ("!Linear", "!pchip", "!closed_form")
    assert not any("!gauss_hermite" in choices for choices in shown.values())

# the stage files of the pension model of the UX simulation whose Methods
# tabs defects 8 and 9 name, and the addition of the renter's stage
RENTER_CONS = "declaration/stages/renter_cons/renter_cons.bl"
RENTER_CONS_METHODS = "declaration/stages/renter_cons/methods.bl"


def test_a_refused_methods_entry_binds_no_method_and_a_branching_stage_offers_its_tags(
    tmp_path,
):
    copy = pensions_copy(tmp_path / "durables", PENSIONS_WORKING_YEARS)
    folder = model.open_folder(copy)

    def bound(path: str, key: str, source=recipe.Source("recipe", PENSIONS_RECIPE)):
        # the stage file `path` bound as `periods[1] / <key>` of `source`
        found = recipe.find_occurrence(folder, source, path, (1, key))
        text = (copy / path).read_text(encoding="utf-8")
        return recipe.bind_occurrence(model.elaborate_buffer(text, found.origin).levels, found)

    renter = bound(RENTER_CONS, "renter_cons")
    tab = recipe.methods_tab(folder, renter.stage, renter.record, "renter_cons")
    rows = {row.target: row for row in tab.rows}
    assert {target: row.bound for target, row in rows.items()} == {
        "policy.optimality.argmax": "!root_find",
        "cntn_to_dcsn.evaluate": "!Linear",
        "arvl_to_dcsn": "!deterministic",
        "dcsn_to_cntn": "!deterministic",
    }
    assert tab.sentence is None
    assert rows["arvl_to_dcsn"].choices == admitted_methods(renter.stage, "arvl_to_dcsn")
    # the package admits a method by the kind of its task, a builder, so the
    # forward builder arvl_to_dcsn offers !egm too
    assert {"!egm", "!monte_carlo"} <= set(rows["arvl_to_dcsn"].choices)

    written = recipe.write_method(
        folder, renter.record, "renter_cons", "cntn_to_dcsn.evaluate", "!Linear", "!closed_form"
    )
    assert written.saved
    # the Evaluation keeps its grid, which !closed_form does not read
    renter = bound(RENTER_CONS, "renter_cons")
    assert [failure.rule for failure in renter.failures] == ["grid-coordinate"]
    assert any("!closed_form" in note for note in renter.notes)
    tab = recipe.methods_tab(folder, renter.stage, renter.record, "renter_cons")
    assert (tab.rows, tab.file, tab.sentence) == ((), RENTER_CONS_METHODS, None)

    # the addition then types one method for every variable of the builder
    addition = copy / "declaration/stages/tenure/methods.bl"
    text = addition.read_text(encoding="utf-8")
    assert "| evaluate[V]." in text
    addition.write_text(text.replace("| evaluate[V].", "| evaluate."), encoding="utf-8")
    tenure = bound(TENURE, "tenure", RECIPE)
    tab = recipe.methods_tab(folder, tenure.stage, tenure.record, "tenure")
    assert tab.sentence is None
    assert [(row.target, row.tag, row.bound) for row in tab.rows] == [
        ("arvl_to_dcsn", "!monte_carlo", "!monte_carlo"),
        ("cntn_to_dcsn.evaluate", "!Linear", "!Linear"),
        ("dcsn_to_arvl.value.E_ε", "!tauchen", "!tauchen"),
        ("policy", "!argmax", "!argmax"),
    ]
    for row in tab.rows:
        assert row.choices and row.choices == admitted_methods(tenure.stage, row.target)


@pytest.mark.parametrize("case", ["parameter_removed", "period_supplier"])
def test_show_trellis_retries_an_incomplete_binding_after_a_source_edit(tmp_path, case):
    path = composition_folder(tmp_path / "composition")
    stage = path / "S.bl"
    original = stage.read_text(encoding="utf-8")
    parameter = "β : (0,1)\n"
    stage.write_text(
        original.replace("@stage: relay\n", "@stage: relay\n" + parameter), encoding="utf-8"
    )
    (path / "methods.bl").write_text("@methods: relay\n", encoding="utf-8")
    period = path / "period.yml"
    text = period.read_text(encoding="utf-8").replace(
        "stage: S.bl", "stage: S.bl, methods: methods.bl"
    )
    if case == "period_supplier":
        supplier = path / "T.bl"
        supplier.write_text(supplier.read_text(encoding="utf-8").replace(
            "@stage: relay\n", "@stage: relay\n" + parameter + "R : ℝ\n",
        ), encoding="utf-8")
        text = text.replace("stage: T.bl", "stage: T.bl, calibration: values.yml")
        (path / "values.yml").write_text("calibration: {R: 1}\n", encoding="utf-8")
    period.write_text(text, encoding="utf-8")
    folder = model.open_folder(path)
    source = recipe.Source("trellis", "trellis.yml")
    first = trellis.show_trellis(folder, source).shown
    assert first.binding.bound == ()
    assert {tuple(levels_of(p.stage)) for p in factory_trellis.positions(first.trellis)} == {
        ("declared",)
    }
    if case == "period_supplier":
        assert tuple(first.binding.failed) == ("calibrate",)
        assert first.binding.failed["calibrate"].occurrences == ((0, "S"),)
        (path / "values.yml").write_text("calibration: {R: 1, β: 0.96}\n", encoding="utf-8")
        expected = ("calibrate", "methodize")
    else:
        assert "calibrate" in first.binding.skipped and not first.binding.failed
        stage.write_text(original, encoding="utf-8")
        expected = ("methodize",)

    changed = trellis.show_trellis(folder, source, previous=first).shown
    fresh = trellis.show_trellis(folder, source).shown
    assert fresh.binding.bound == expected and not fresh.binding.failed
    assert {tuple(levels_of(p.stage)) for p in factory_trellis.positions(fresh.trellis)} == {
        ("declared", "parameterized", "methodized")
    }
    assert changed.binding == fresh.binding


def _shared_calibration_folder(path, first_period=False):
    """A shared real r supplied by U; an optional first period lacks β."""
    composition_folder(path)
    domain = "(0,1)" if first_period else "ℝ"
    for key, declaration in (("S", "β : (0,1)"), ("T", f"r : {domain}"), ("U", "r : ℝ")):
        stage = path / f"{key}.bl"
        text = stage.read_text(encoding="utf-8")
        stage.write_text(
            text.replace("@stage: relay\n", f"@stage: relay\n{declaration}\n"), encoding="utf-8"
        )
    receiver_and_supplier = (
        "  - stages: {T: {stage: T.bl}, U: {stage: U.bl, calibration: values.yml}}\n"
        "    connectors: []\n"
    )
    earlier = "  - stages: {S: {stage: S.bl}}\n    connectors: []\n" if first_period else ""
    joins = "[{}]" if first_period else "[]"
    (path / "trellis.yml").write_text(
        f"!trellis\nperiods:\n{earlier}{receiver_and_supplier}inter_connectors: {joins}\n",
        encoding="utf-8",
    )
    values = path / "values.yml"
    values.write_text("calibration: {r: true}\n", encoding="utf-8")
    return model.open_folder(path), recipe.Source("trellis", "trellis.yml"), values


def test_changing_a_shared_boolean_to_an_integer_releases_the_calibration(tmp_path):
    folder, source, values = _shared_calibration_folder(tmp_path / "comparison")
    before = trellis.show_trellis(folder, source).shown
    assert before.binding.failed["calibrate"].occurrences == ((0, "T"),)
    values.write_text("calibration: {r: 1}\n", encoding="utf-8")
    updated = trellis.show_trellis(folder, source, previous=before).shown
    fresh = trellis.show_trellis(folder, source).shown
    assert updated.binding == fresh.binding and updated.binding.failed == {}
    assert updated.binding.bound == ("calibrate",)
    for stage in updated.trellis["periods"][0]["stages"].values():
        value = stage.parameterized.par["r"].value
        assert type(value) is int and value == 1


def test_a_shared_value_outside_its_domain_precedes_an_earlier_missing_calibration(tmp_path):
    folder, source, values = _shared_calibration_folder(tmp_path / "precedence", first_period=True)
    before = trellis.show_trellis(folder, source).shown
    assert before.binding.failed["calibrate"].occurrences == ((0, "S"),)
    values.write_text("calibration: {r: 1}\n", encoding="utf-8")
    updated = trellis.show_trellis(folder, source, previous=before).shown
    fresh = trellis.show_trellis(folder, source).shown
    refusal = updated.binding.failed["calibrate"]
    assert refusal == fresh.binding.failed["calibrate"]
    assert (refusal.rule, refusal.occurrences) == ("period-parameter-agreement", ((1, "U"),))
    assert "the value 1 of the parameter 'r'" in refusal.message
    assert "outside the set (0, 1) that T declares it with" in refusal.message


@pytest.mark.parametrize(
    ("kind", "verb"), [("calibration", "calibrate"), ("settings", "configure")]
)
def test_a_reordered_shared_mapping_reports_its_first_invalid_key(tmp_path, kind, verb):
    declaration = "r : {0, 1} ⊂ ℤ → ℝ\n"
    stage = "@stage: relay\n" + (declaration if kind == "calibration" else "")
    (tmp_path / "relay.bl").write_text(stage, encoding="utf-8")
    (tmp_path / "m.bl").write_text("@methods: relay\n" + declaration, encoding="utf-8")
    methods = ", methods: [m.bl]" if kind == "settings" else ""
    (tmp_path / "trellis.yml").write_text(
        "!trellis\nperiods:\n  - stages:\n"
        f"      receiver: {{stage: relay.bl{methods}}}\n"
        f"      supplier: {{stage: relay.bl{methods}, {kind}: values.yml}}\n"
        "    connectors: []\ninter_connectors: []\n",
        encoding="utf-8",
    )
    values = tmp_path / "values.yml"
    values.write_text(f"{kind}: {{r: {{0: 10, 1: 20, 7: 7, 8: 8}}}}\n", encoding="utf-8")
    folder = model.open_folder(tmp_path)
    source = recipe.Source("trellis", "trellis.yml")
    before = trellis.show_trellis(folder, source).shown
    assert "the value supplies an entry at the key 7," in before.binding.failed[verb].message
    values.write_text(f"{kind}: {{r: {{0: 10, 1: 20, 8: 8, 7: 7}}}}\n", encoding="utf-8")
    updated = trellis.show_trellis(folder, source, previous=before).shown
    fresh = trellis.show_trellis(folder, source).shown
    refusal = updated.binding.failed[verb]
    assert "the value supplies an entry at the key 8," in refusal.message
    assert refusal.occurrences == ((0, "receiver"),)
    # Each internal diagnostic records its own entry number in the exception
    # log.
    assert refusal._replace(entry=None) == fresh.binding.failed[verb]._replace(entry=None)


@pytest.mark.parametrize(
    ("written", "rewritten", "changed", "alone"),
    [
        ("{0: 10, 1: 20}", "{1: 20, 0: 10}", ["receiver", "supplier"], ("receiver", "supplier")),
        (
            "{1: 20, 0: 10, 7: 7, 8: 8}",
            "{1: 20, 0: 10, 8: 8, 7: 7}",
            ["receiver", "supplier", "independent"],
            (),
        ),
    ],
    ids=["valid-keys", "invalid-keys"],
)
def test_a_reordered_shared_setting_counts_each_occurrence_bound_again(
    tmp_path, written, rewritten, changed, alone
):
    (tmp_path / "relay.bl").write_text("@stage: relay\n", encoding="utf-8")
    (tmp_path / "m.bl").write_text("@methods: relay\nr : {0, 1} ⊂ ℤ → ℝ\n", encoding="utf-8")
    (tmp_path / "trellis.yml").write_text(
        "!trellis\nperiods:\n  - stages:\n"
        "      receiver: {stage: relay.bl, methods: [m.bl]}\n"
        "      supplier: {stage: relay.bl, methods: [m.bl], settings: values.yml}\n"
        "      independent: {stage: relay.bl}\n"
        "    connectors: []\ninter_connectors: []\n",
        encoding="utf-8",
    )
    values = tmp_path / "values.yml"
    values.write_text(f"settings: {{r: {written}}}\n", encoding="utf-8")
    folder, source = model.open_folder(tmp_path), recipe.Source("trellis", "trellis.yml")
    before = trellis.show_trellis(folder, source).shown
    values.write_text(f"settings: {{r: {rewritten}}}\n", encoding="utf-8")
    outcome = trellis.show_trellis(folder, source, previous=before)
    after = outcome.shown
    held, stages = before.trellis["periods"][0]["stages"], after.trellis["periods"][0]["stages"]
    assert after.changed == [(0, key) for key in changed] and after.alone == alone
    # each occurrence counted is another object, and the others are kept
    assert [key for key in stages if stages[key] is not held[key]] == changed
    _, rest = app.trellis_status_parts(outcome, after)
    count = f" · {len(changed)} occurrences elaborated or bound again"
    assert count in [text for text, _ in rest]
