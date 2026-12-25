"""The page's components rendered without a browser, by Solara's test
renderer `solara.render`.

`GraphChoice` offers two selects, the kind of graph, `operator` or
`initial`, and the direction, `backward` or `forward`, and the switch
`stage │ trellis` (spec 0.4 §2.1; R-D56; unit K, K-D20). Each pair of words
shows one graph. The switch's `trellis` is disabled without a composition,
and its `stage` while the editor holds no stage file.

`legend_entries` answers the legend of the graph drawn, read from the
collection the page holds: on
`cons` with its methods, on the trellis of `port-cons.yml` and on the
backward initial diagram.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import shutil
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import ipyvue
import ipyvuetify as v
import pytest
import reacton.ipyvuetify as rv
import solara
from workbench_support import (
    CAGETTI_DENARDI,
    CONS,
    CONS_PATH,
    CONS_PORT_RECIPE,
    DEMO_STAGES,
    ENTREPRENEUR_DEATH_PATH,
    KEEPER_CONS,
    NOPORT_ID,
    PENSION_RETIREMENT,
    PENSIONS_RECIPE,
    PENSIONS_WORKING_YEARS,
    PORT,
    PORT_CONS,
    PORT_CONS_RECIPE,
    RECIPE_FILE,
    RETIRE_CHOICE,
    RETIREMENT_CHOICE,
    ROOT,
    SHARED_CONS,
    TENURE,
    TIME_LIMIT_FACTOR,
    WORKER_SAVING,
    applications_copy,
    applied,
    changed_lines,
    clear_trellis_state,
    collection_unjoined_ports,
    connected_event,
    drawn_text,
    dropped_event,
    edited,
    emptied_port_cons,
    file_bytes,
    filled,
    gesture_trellis,
    join_labels,
    open_rendered_recipe_row,
    pensions_copy,
    remove_chosen_join,
    rendered_recipe_rows,
    repository_copy,
    shown_of,
    shown_panel,
    wait_until,
    with_periods,
    with_required_connectors,
    written_from_the_forms,
)

from bellman.refusals import TARGET_RULES, TargetError
from bellman.stage import LAYER_ID_ENDING, elaborate_text, source_spans
from bellman.stage.binding_verbs import methodize
from bellman.trellis import load_recipe
from bellman_workbench import app, creation, icons, model, recipe, trellis

# the recipe of a folder in the one layout, as the source of its trellis
RECIPE = recipe.Source("recipe", RECIPE_FILE)

# the methods file of the consumption stage, the addition beside its stage file
CONS_METHODS = ROOT / "applications/portfolio-choice/declaration/stages/cons/methods.bl"


def view_selects(rendered) -> dict:
    """The selects of the graph's bar that `rendered` draws, each a field of
    VSCode Elements (field.vue; design pass 8 §§4 and 6), by its class,
    `bl-view-kind` or `bl-view-direction`."""
    return {
        name: widget
        for widget in rendered.find(ipyvue.VueTemplate).widgets
        for name in ("bl-view-kind", "bl-view-direction")
        if name in (getattr(widget, "classes", "") or "").split()
    }


def view_tabs(rendered) -> list:
    """The view tabs `Stage` and `Trellis` that `rendered` draws, VSCode
    Elements' tab headers (design pass 8 §§4 and 6), in their order."""
    return rendered.find(v.Html, tag="vscode-tab-header").widgets


def press_tab(tab) -> None:
    """A click on the view tab `tab`, stopped at the tab (`app.ViewTab`)."""
    tab.fire_event("click.stop", {})


def test_the_header_offers_the_two_selects_and_the_trellis_button():
    app.view_mode.value = "stage"
    app.graph.value = "backward"
    history = app.history.value
    header = app.GraphChoice("backward", "stage", True, False, True)
    _, rendered = solara.render(header, handle_error=False)
    try:
        selects = view_selects(rendered)
        kind, direction = selects["bl-view-kind"], selects["bl-view-direction"]
        assert (kind.options, direction.options) == (
            ["Operator", "Initial"],
            ["Backward", "Forward"],
        )
        assert (kind.value, direction.value) == ("Operator", "Backward")
        assert (kind.hover, direction.hover) == (
            app.HEADER_SELECT_HOVERS["graph"],
            app.HEADER_SELECT_HOVERS["direction"],
        )
        assert kind.label == "" and direction.label == ""
        stage, button = view_tabs(rendered)
        assert stage.children == ["Stage"] and "bl-active" in stage.class_.split()
        assert button.children == ["Trellis"] and button.attributes["aria-disabled"] == "true"
        shown = {}
        for chosen_kind in ("operator", "initial"):
            for chosen_direction in ("backward", "forward"):
                kind.vue_entered(chosen_kind.capitalize())
                direction.vue_entered(chosen_direction.capitalize())
                shown[chosen_kind, chosen_direction] = app.graph.value
        assert shown == {
            ("operator", "backward"): "backward",
            ("operator", "forward"): "forward",
            ("initial", "backward"): "backward initial diagram",
            ("initial", "forward"): "forward initial diagram",
        }
        assert app.history.value is history
    finally:
        rendered.close()
        app.graph.value = "backward"
    app.view_mode.value = "trellis"
    header = app.GraphChoice("backward", "trellis", True, True, True)
    _, rendered = solara.render(header, handle_error=False)
    try:
        selects = view_selects(rendered)
        assert list(selects) == ["bl-view-kind", "bl-view-direction"]
        selects["bl-view-direction"].vue_entered("Forward")
        assert app.graph.value == "forward"
        selects["bl-view-kind"].vue_entered("Initial")
        assert app.graph.value == "forward initial diagram"
        selects["bl-view-kind"].vue_entered("Operator")
        assert app.graph.value == "forward"
        stage, button = view_tabs(rendered)
        assert "bl-active" not in stage.class_.split()
        assert "bl-active" in button.class_.split()
        assert button.attributes["aria-disabled"] == "false"
    finally:
        rendered.close()


def test_the_legend_of_cons_with_its_methods_lists_its_levels_methods_and_marks(cons_text):
    # a stage of its own, since `methodize` binds the stage it is given in
    # place and the fixture `cons` is the session's
    methodized = methodize(elaborate_text(cons_text, CONS_PATH), str(CONS_METHODS))
    collection = model.collection(methodized)
    title, groups = app.legend_entries(collection, "backward", None)
    assert title == "cons methodized"
    assert [(entry.text, entry.swatch) for entry in groups["levels"]] == [
        ("builder", "builder"),
        ("primitive operator", "operator"),
        ("builder's output", "output"),
    ]
    # each word at the place its addition types it (specification 0.7)
    assert [entry.text for entry in groups["methods"]] == [
        "!Linear  cntn_to_dcsn:Evaluation",
        "!egm  policy",
    ]
    assert [entry.text for entry in groups["marks"]] == ["· !tag", "at 𝑐∼", "𝑔≺, 𝑔≻"]
    assert all(entry.sentence for entry in groups["marks"])
    assert groups["perches"] == groups["roles"] == []
    overlays = model.edge_overlays(methodized)
    _, with_overlays = app.legend_entries(collection, "backward", overlays)
    assert [(entry.text, entry.swatch) for entry in with_overlays["perches"]] == [
        ("arrival", "arrival"),
        ("decision", "decision"),
        ("continuation", "continuation"),
    ]
    _, forward = app.legend_entries(collection, "forward", None)
    assert [entry.text for entry in forward["levels"]] == ["builder", "builder's output"]
    assert [entry.text for entry in forward["methods"]] == ["!deterministic  arvl_to_dcsn"]
    assert [entry.text for entry in forward["marks"]] == ["at 𝑐∼", "𝑔≺, 𝑔≻"]


def test_the_legend_of_a_trellis_lists_each_place_of_a_bound_method_once(consport_folder):
    folder = model.open_folder(consport_folder)
    shown = trellis.show_trellis(folder, recipe.Source("recipe", PORT_CONS_RECIPE)).shown
    title, groups = app.legend_entries(shown.collection, "backward", None)
    assert title == shown.collection["label"]
    assert [(entry.text, entry.swatch) for entry in groups["levels"]] == [
        ("period", "period"),
        ("stage occurrence", "stage"),
        ("builder", "builder"),
        ("primitive operator", "operator"),
        ("builder's output", "output"),
    ]
    # each word at the place the stage's addition types it (specification
    # 0.7), the portfolio stage solved by `!euler_root` on its policy
    places = [entry.text for entry in groups["methods"]]
    assert sorted(places) == [
        "!Linear  cons/cntn_to_dcsn:Evaluation",
        "!Linear  port/cntn_to_dcsn:Evaluation",
        "!egm  cons/policy",
        "!euler_root  port/policy",
        "!gauss_hermite  port/cntn_to_dcsn.value:Expectation:1",
        "!gauss_hermite  port/policy.euler:Expectation:1",
    ]
    # the graph's `method` rows, of its nodes and of its layers, are six
    # times as many: each period holds every place once
    (backward,) = [graph for graph in shown.collection["graphs"] if graph["id"] == "backward"]
    rows = [
        item for node in backward["nodes"] for item in node["attrs"] if item["key"] == "method"
    ]
    rows += [attrs for attrs in backward["groupNodeAttributes"].values() if "method" in attrs]
    assert len(rows) == 6 * len(places)


def test_the_legend_of_an_initial_diagram_lists_each_role_with_its_fields(cons_text):
    # a stage of its own, as in the legend of cons with its methods
    stage = methodize(elaborate_text(cons_text, CONS_PATH), str(CONS_METHODS))
    collection = model.collection(stage)
    _, groups = app.legend_entries(collection, "backward initial diagram", None)
    assert [(entry.text, entry.swatch) for entry in groups["levels"]] == [
        ("perch", "perch"),
        ("variable", "field"),
        ("block", "block"),
    ]
    # cons.bl writes the derivative D_{m_d}V at line 22, a term of the wire
    # of its value and no variable, so the role `value` lists no derivative
    assert [entry.text for entry in groups["roles"]] == ["value  V≻, V∼, V≺", "control  c∼"]
    assert groups["methods"] == groups["marks"] == []


def test_k_the_switch_shows_the_trellis_and_the_stage_again():
    first = recipe.Source("recipe", PORT_CONS_RECIPE)
    app.sources.value = [first]
    _, rendered = solara.render(app.ViewSwitch(True, True, False), handle_error=False)
    try:
        stage, button = view_tabs(rendered)
        assert (stage.children, button.children) == (["Stage"], ["Trellis"])
        press_tab(button)
        assert (app.view_mode.value, app.source.value, app.graph.value) == (
            "trellis",
            first,
            "backward",
        )
        press_tab(button)
        assert app.view_mode.value == "trellis"
        app.open_path.value = CONS
        press_tab(stage)
        assert (app.view_mode.value, app.open_path.value) == ("stage", CONS)
    finally:
        rendered.close()


def test_b_the_status_line_of_a_trellis_names_its_file_its_bindings_and_its_counts(
    consport_folder,
):
    outcome = trellis.show_trellis(
        model.open_folder(consport_folder), recipe.Source("recipe", PORT_CONS_RECIPE)
    )
    line, rest = app.trellis_status_parts(outcome, outcome.shown)
    seconds = f"{outcome.shown.seconds:.2f} s"
    assert "".join(text for text, _ in line) == (
        f"{PORT_CONS_RECIPE} · trellis · calibrated, methodized, configured · loop {seconds}"
    )
    assert "".join(text for text, _ in rest) == (
        " · 6 periods, 18 occurrences · 0 unjoined internal entry variables"
    )
    assert all(term in app.TERMS for _, term in line + rest if term)
    narrow_line, narrow_rest = app.narrow_status_parts(line, rest)
    assert "".join(text for text, _ in narrow_line) == f"{PORT_CONS_RECIPE} · trellis · loop {seconds}"
    assert "".join(text for text, _ in narrow_rest) == (
        " · calibrated, methodized, configured · 6 periods, 18 occurrences · 0 unjoined internal entry variables"
    )
    refused = trellis.TrellisOutcome(None, model.diagnostic_of(ValueError("no")), None, 0.1, {})
    app.source.value = recipe.Source("trellis", "declaration/trellis.yml")
    line, rest = app.trellis_status_parts(refused, None)
    assert "".join(text for text, _ in line) == "declaration/trellis.yml · refused"
    assert rest == []
    assert app.narrow_status_parts(line, rest) == (line, [])


def test_b_a_stage_elaborated_in_the_trellis_view_does_not_mark_the_view_as_drawing(
    open_in_app, pension_folder
):
    stage_file = WORKER_SAVING
    open_in_app(pension_folder)
    app.source.value = RECIPE
    app.view_mode.value = "trellis"
    app.open_file(stage_file)
    app.drawing.value = False
    app.run_loop()
    assert app.shown.value is not None and app.shown.value.path == stage_file
    assert app.drawing.value is False


def test_b_a_new_trellis_reaches_the_view_already_marked_as_drawing(open_in_app, lifecycle_folder):
    open_in_app(lifecycle_folder)
    app.source.value = RECIPE
    app.view_mode.value = "trellis"
    marks = []
    unsubscribe = app.trellis_shown.subscribe(lambda shown: marks.append(app.drawing.value))
    try:
        app.drawing.value = False
        assert app.run_trellis().shown is app.trellis_shown.value
        assert marks == [True]
        app.on_processed({"graphId": "backward"})
        assert app.drawing.value is False
    finally:
        unsubscribe()


def test_the_initial_diagrams_are_held_with_a_newer_trellis_recorded_while_they_were_computed(
    monkeypatch,
):
    older = SimpleNamespace(name="older", held=False)
    newer = SimpleNamespace(name="newer", held=False)
    computed = []

    def record_newer():
        with app.LOOP_LOCK:
            app.trellis_shown.value = newer
            app.trellis_outcome.value = trellis.TrellisOutcome(newer, None, None, 0.0, {})

    def with_initial_diagrams(shown):
        computed.append(shown.name)
        if shown is older:
            # the trellis's task, on its own thread, records the newer
            # reading while the diagrams of the older one are computed
            task = threading.Thread(target=record_newer)
            task.start()
            task.join(10.0)
            assert not task.is_alive()
        return SimpleNamespace(name=f"{shown.name} with its diagrams", held=True)

    monkeypatch.setattr(trellis, "with_initial_diagrams", with_initial_diagrams)
    monkeypatch.setattr(trellis, "holds_initial_diagrams", lambda shown: shown.held)
    app.trellis_shown.value = older
    app.trellis_outcome.value = trellis.TrellisOutcome(older, None, None, 0.0, {})
    app.hold_initial_diagrams()
    assert computed == ["older", "newer"]
    assert app.trellis_shown.value.name == "newer with its diagrams"
    assert app.trellis_outcome.value.shown is app.trellis_shown.value


def test_b_a_draft_trellis_is_read_again_once_a_file_it_read_is_corrected_and_saved(
    monkeypatch, refused_pension, open_in_app
):
    folder = model.open_folder(refused_pension)
    open_in_app(refused_pension)
    monkeypatch.setattr(app, "WATCH_SECONDS", 0.05)
    app.source.value = RECIPE
    cancel = threading.Event()
    watcher = threading.Thread(target=app.watch, args=(cancel,))
    try:
        draft = app.run_trellis()
        assert draft.refusal is None and app.trellis_shown.value is draft.shown
        assert ("endpoint-unresolved", "periods[0].connectors[0]") in {
            (diagnostic.rule, diagnostic.address)
            for diagnostic in draft.shown.selection.diagnostics
        }
        root = refused_pension.resolve() / "declaration"
        assert set(app.trellis_seen.value) == {
            str(root / name)
            for name in (
                "spec.yml",
                "trellis.yml",
                "period.yml",
                "stages/worker_saving/worker_saving.bl",
                "stages/retire_choice/retire_choice.bl",
                "stages/retiree_saving/retiree_saving.bl",
                "stages/terminal/terminal.bl",
                # the four stages' additions and the two saving stages'
                # settings files, which the recipe names (decision S7-W2)
                "stages/worker_saving/methods.bl",
                "stages/retire_choice/methods.bl",
                "stages/retiree_saving/methods.bl",
                "stages/terminal/methods.bl",
                "settings/worker_saving.yml",
                "settings/retiree_saving.yml",
            )
        }
        count = app.trellis_rebuild.value
        watcher.start()
        corrected = (PENSION_RETIREMENT / "declaration/trellis.yml").read_text(encoding="utf-8")
        found = model.read_file(folder, "declaration/trellis.yml")
        assert model.save_file(folder, "declaration/trellis.yml", corrected, found.digest).saved
        wait_until(lambda: app.trellis_rebuild.value == count + 1, 10.0, "the count raised")
        time.sleep(10 * app.WATCH_SECONDS)
        assert app.trellis_rebuild.value == count + 1
        cancel.set()
        watcher.join()
        read = app.run_trellis()
        assert read.refusal is None and app.trellis_shown.value is read.shown
        assert ("endpoint-unresolved", "periods[0].connectors[0]") not in {
            (diagnostic.rule, diagnostic.address)
            for diagnostic in read.shown.selection.diagnostics
        }
        assert app.trellis_seen.value == read.shown.files
    finally:
        cancel.set()
        if watcher.is_alive():
            watcher.join()


def test_b_a_new_source_shows_no_trellis_of_the_source_before(open_in_app, consport_folder):
    open_in_app(consport_folder)
    app.show_source(recipe.Source("recipe", CONS_PORT_RECIPE))
    app.run_trellis()
    assert app.trellis_shown.value is not None and app.trellis_seen.value
    app.show_source(recipe.Source("recipe", PORT_CONS_RECIPE))
    assert app.trellis_shown.value is None and app.trellis_outcome.value is None
    assert app.trellis_seen.value == {}
    line, rest = app.trellis_status_parts(app.trellis_outcome.value, app.trellis_shown.value)
    assert ("".join(text for text, _ in line), rest) == (f"{PORT_CONS_RECIPE} · reading", [])


# the package's sentence refusing `periods 7` on the six periods of lesson 05
PERIODS_7 = "the trellis holds 6 periods, and periods[7] is none of them"


def test_b_a_file_saved_while_its_trellis_is_read_is_read_again(
    monkeypatch, scratch_consport, open_in_app
):
    open_in_app(scratch_consport)
    monkeypatch.setattr(app, "WATCH_SECONDS", 0.05)
    calibration = scratch_consport / "declaration/calibration/portfolio.yml"
    bind = trellis.bind_trellis

    def saved_while_bound(elaborated, syntactic):
        # the save lands after the reading has read the calibration
        text = calibration.read_text(encoding="utf-8")
        calibration.write_text(text.replace("β: 0.96", "β: 0.5"), encoding="utf-8")
        return bind(elaborated, syntactic)

    app.source.value = recipe.Source("recipe", PORT_CONS_RECIPE)
    cancel = threading.Event()
    watcher = threading.Thread(target=app.watch, args=(cancel,))
    try:
        monkeypatch.setattr(trellis, "bind_trellis", saved_while_bound)
        first = app.run_trellis()
        monkeypatch.setattr(trellis, "bind_trellis", bind)
        assert first.shown.trellis["periods"][0]["stages"]["disc"].par["β"].value == 0.96
        assert "β: 0.5" in calibration.read_text(encoding="utf-8")
        count = app.trellis_rebuild.value
        watcher.start()
        wait_until(lambda: app.trellis_rebuild.value == count + 1, 10.0, "the count raised")
        cancel.set()
        watcher.join()
        second = app.run_trellis()
        assert second.shown.trellis["periods"][0]["stages"]["disc"].par["β"].value == 0.5
    finally:
        cancel.set()
        if watcher.is_alive():
            watcher.join()


def test_b_a_refused_restriction_leaves_each_later_reading_under_the_one_accepted_last(
    monkeypatch, scratch_consport, open_in_app
):
    folder = model.open_folder(scratch_consport)
    open_in_app(scratch_consport)
    monkeypatch.setattr(app, "WATCH_SECONDS", 0.05)
    accepted = trellis.parse_restriction("periods 0–1")
    app.source.value = recipe.Source("recipe", PORT_CONS_RECIPE)
    app.view_mode.value = "trellis"
    cancel = threading.Event()
    watcher = threading.Thread(target=app.watch, args=(cancel,))
    try:
        app.apply_restriction("periods 0–1")
        assert app.run_trellis().shown.restriction == accepted
        app.apply_restriction("periods 7")
        refused = app.run_trellis()
        assert refused.restricted == PERIODS_7
        assert app.trellis_shown.value is refused.shown and refused.shown.restriction == accepted
        calibration = "declaration/calibration/portfolio.yml"
        found = model.read_file(folder, calibration)
        changed = found.text.replace("β: 0.96", "β: 0.95")
        assert model.save_file(folder, calibration, changed, found.digest).saved
        count = app.trellis_rebuild.value
        watcher.start()
        wait_until(lambda: app.trellis_rebuild.value == count + 1, 10.0, "the count raised")
        cancel.set()
        watcher.join()
        again = app.run_trellis()
        assert app.trellis_shown.value is again.shown and again.shown.restriction == accepted
        assert again.shown.trellis["periods"][0]["stages"]["disc"].par["β"].value == 0.95
        assert app.trellis_outcome.value.restricted == PERIODS_7
        line, _ = app.trellis_status_parts(app.trellis_outcome.value, app.trellis_shown.value)
        assert " · shown periods 0–1 of 6 (6 occurrences)" in "".join(text for text, _ in line)
    finally:
        cancel.set()
        if watcher.is_alive():
            watcher.join()


def test_b_a_restriction_that_names_stages_is_written_without_the_trellis_s_periods(
    consport_folder,
):
    folder = model.open_folder(consport_folder)
    lesson = recipe.Source("recipe", PORT_CONS_RECIPE)
    held = trellis.show_trellis(folder, lesson).shown
    lines = []
    for typed in ("stages cons", "periods 0–1, stages cons"):
        outcome = trellis.show_trellis(folder, lesson, trellis.parse_restriction(typed), held)
        line, rest = app.trellis_status_parts(outcome, outcome.shown)
        lines.append("".join(text for text, _ in line + rest))
    assert " · shown stages cons (6 occurrences) · " in lines[0]
    assert " · shown periods 0–1, stages cons (2 occurrences) · " in lines[1]
    # a number written after stage keys would read as a count of stages
    assert all(" of " not in line and " · 6 periods, 18 occurrences" in line for line in lines)


def test_b_a_first_reading_under_a_refused_restriction_draws_the_whole_trellis_with_the_sentence(
    open_in_app, consport_folder
):
    open_in_app(consport_folder)
    app.apply_restriction("periods 7")
    app.show_source(recipe.Source("recipe", PORT_CONS_RECIPE))
    outcome = app.run_trellis()
    assert outcome.restricted == PERIODS_7
    assert app.trellis_shown.value is outcome.shown and outcome.shown.restriction is None
    assert outcome.shown.counts == {"periods": 6, "occurrences": 18, "shown": 18}
    line, rest = app.trellis_status_parts(app.trellis_outcome.value, app.trellis_shown.value)
    assert "".join(text for text, _ in line + rest) == (
        f"{PORT_CONS_RECIPE} · trellis · calibrated, methodized, configured · loop "
            f"{outcome.shown.seconds:.2f} s · 6 periods, 18 occurrences · 0 unjoined internal entry variables"
    )
    assert app.trellis_seen.value and app.trellis_seen.value == outcome.shown.files


def test_b_a_lookup_error_while_a_recipe_is_read_is_recorded_as_a_refused_reading(
    monkeypatch, open_in_app, lifecycle_folder
):
    open_in_app(lifecycle_folder)
    root = lifecycle_folder.resolve() / "declaration"

    def lookup_error(folder, source, texts=None):
        raise KeyError("a key the package looked up")

    monkeypatch.setattr(recipe, "read_source", lookup_error)
    app.source.value = RECIPE
    sentence = "KeyError: 'a key the package looked up'"
    outcome = app.run_trellis()
    assert app.trellis_outcome.value is outcome and outcome.shown is None
    assert model.sentence(outcome.refusal) == sentence
    assert (outcome.refusal.kind, outcome.refusal.rule) == ("internal", None)
    assert outcome.refusal.entry
    assert outcome.refusal.file == str(root / "spec.yml")
    assert set(app.trellis_seen.value) == {str(root / "spec.yml"), str(root / "trellis.yml")}
    app.open_file(CONS)
    app.run_loop()
    assert app.shown.value.notes == [sentence]
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    # the policy header of cons.bl lists `V[>]` alone, which its line reads,
    # so no diagnostic of an unread input stands before the refusal (the
    # header lost the marginal field `dV[>]` that no line read)
    assert listed == [(sentence, "declaration/spec.yml", None)]


def test_a_trellis_file_the_factory_refuses_is_listed_whole_with_its_place_once(
    open_in_app, cagetti_folder
):
    open_in_app(cagetti_folder)
    app.source.value = recipe.Source("trellis", "declaration/trellis.yml")
    sentence = (
        "periods[0].stages is no mapping of keys to records\n"
        "stages: {<key>: {stage: <file>.bl, calibration: ..., settings: ..., methods: ...}}"
    )
    outcome = app.run_trellis()
    assert outcome.shown is None and model.sentence(outcome.refusal) == sentence
    app.open_file("declaration/stages/worker/worker.bl")
    app.run_loop()
    assert app.shown.value.notes == [sentence]
    assert app.shown.value.refusal._replace(revision=None) == outcome.refusal
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    # line 12 of the trellis file begins the list under `periods[0].stages`,
    # the entry that the factory refuses
    assert listed == [(sentence, "declaration/trellis.yml", 12)]


def test_b_the_trellis_panel_with_nothing_selected_reads_no_selection():
    app.view_mode.value = "trellis"
    texts = {}
    for name in ("backward", "forward"):
        app.graph.value = name
        _, rendered = solara.render(app.TrellisPanel(), handle_error=False)
        try:
            texts[name] = rendered.find(v.Html, class_="bl-empty").widget.children
        finally:
            rendered.close()
    assert texts == {"backward": ["No selection"], "forward": ["No selection"]}


def test_r_details_holds_the_legend_folded_at_its_end_with_or_without_a_selection(cons, cons_text):
    collection = model.collection(cons)
    current = dataclasses.replace(shown_of(cons, cons_text, CONS), collection=collection)

    def drawn(element) -> tuple:
        # the heading, the classes of the body's first and last children,
        # and the summary and the classes of the legend under a details
        # element
        _, rendered = solara.render(element, handle_error=False)
        try:
            heading = rendered.find(v.Html, tag="h2").widget.children
            children = rendered.find(v.Html, class_="bl-panel-body").widget.children
            held = rendered.find(v.Html, tag="details").widgets
            under = None
            if held:
                summary, legend = held[0].children
                words = [child for child in summary.children if isinstance(child, str)]
                under = (words, legend.class_)
            return heading, children[0].class_, children[-1].class_, under
        finally:
            rendered.close()

    folded = (["Legend"], "bl-legend")
    stage_legend = app.Legend(collection, "backward", None)
    trellis_legend = app.Legend(None, "backward", None)
    for element in (app.Panel(None, current, stage_legend), app.TrellisPanel(trellis_legend)):
        heading, first, last, under = drawn(element)
        assert (heading, last, under) == (["Details"], "bl-legend-details", folded)
        assert first != "bl-legend"
    try:
        app.selected.value = {"nodeId": "policy:Evaluation", "graphId": "backward"}
        heading, first, last, under = drawn(
            app.Panel(None, current, app.Legend(collection, "backward", None))
        )
        assert (heading, last, under) == (["Details"], "bl-legend-details", folded)
        assert first != "bl-legend"
        _, rendered = solara.render(app.Panel(None, current, None), handle_error=False)
        try:
            context = rendered.find(v.Html, class_="bl-details-context").widget
            assert (context.children, context.attributes) == (
                ["𝑐∼(m_d) · policy"],
                {"title": "𝑐∼(m_d) · policy"},
            )
        finally:
            rendered.close()
    finally:
        app.selected.value = None
    layer = {"nodeId": f"cntn_to_dcsn{app.LAYER_ID_ENDING}", "graphId": "backward"}
    assert app.details_context(collection, layer) == "cntn_to_dcsn"
    unheld = {"nodeId": "nothing", "graphId": "backward"}
    assert (app.details_context(collection, unheld), app.details_context(collection, None)) == (
        "",
        "",
    )


def test_r_the_title_line_of_details_names_a_variable_s_perch_by_the_inspector_s_word(cons):
    collection = model.collection(cons)
    graph = app.INITIAL_IDS["backward"]

    def context(node: str) -> str:
        return app.details_context(collection, {"nodeId": node, "graphId": graph})

    # a variable's box: the perch as the row Perch and the Inspector name it
    assert [context(node) for node in ("cons:arvl:V", "cons:dcsn:c", "cons:cntn:V")] == [
        "V≺ · Arrival",
        "c∼ · Decision",
        "V≻ · Continuation",
    ]
    assert [app.PERCH_TEXTS[perch]["word"] for perch in ("arvl", "dcsn", "cntn")] == [
        "Arrival",
        "Decision",
        "Continuation",
    ]
    # a block keeps its own words
    assert context("cntn_to_dcsn") == "cntn_to_dcsn"


def test_r_the_title_line_of_details_in_a_trellis_keeps_the_occurrence_of_a_variable_s_box(
    open_in_app, consport_folder
):
    open_in_app(consport_folder)
    app.show_source(recipe.Source("recipe", CONS_PORT_RECIPE))
    app.view_mode.value = "trellis"
    collection = trellis.with_initial_diagrams(app.run_trellis().shown).collection
    heads = {
        node["id"]: app.details_context(collection, {"nodeId": node["id"], "graphId": graph["id"]})
        for graph in collection["graphs"]
        for node in graph["nodes"]
        if app._attribute(node, "kind") == "field"
    }
    # each variable's box names its period and stage before its perch
    assert heads["periods[2]/cons/cons:dcsn:m"] == "m∼ · periods[2]/cons · Decision", heads
    assert heads["periods[0]/port/port:cntn:w"] == "w≻ · periods[0]/port · Continuation"
    assert heads["periods[1]/disc/disc:arvl:a"] == "a≺ · periods[1]/disc · Arrival"


def test_b_a_new_stage_reaches_the_view_already_marked_as_drawing(open_in_app, model_folder):
    open_in_app(model_folder)
    marks = []
    unsubscribe = app.shown.subscribe(lambda shown: marks.append(app.drawing.value))
    try:
        app.drawing.value = False
        app.open_file(CONS)
        app.run_loop()
        assert app.shown.value is not None and app.shown.value.path == CONS
        assert marks == [True]
        app.on_processed({"graphId": "backward"})
        assert app.drawing.value is False
    finally:
        unsubscribe()


def test_b_a_stage_file_opened_from_the_trellis_view_leaves_the_trellis_s_drawing_mark(
    open_in_app, lifecycle_folder
):
    open_in_app(lifecycle_folder)
    app.source.value = RECIPE
    app.view_mode.value = "trellis"
    app.drawing.value = False
    assert app.run_trellis().shown is not None and app.drawing.value is True
    app.open_file(CONS)
    assert app.open_path.value == CONS and app.drawing.value is True
    app.on_processed({"graphId": "backward"})
    assert app.drawing.value is False


def test_b_a_new_source_clears_the_trellis_view_s_selection(open_in_app, consport_folder):
    open_in_app(consport_folder)
    app.show_source(recipe.Source("recipe", CONS_PORT_RECIPE))
    app.selected.value = {"nodeId": "periods[1]___group___", "graphId": "backward"}
    app.show_source(recipe.Source("recipe", PORT_CONS_RECIPE))
    assert app.selected.value is None


def test_b_the_head_names_the_source_that_holds_no_occurrence_of_the_open_stage_file(
    open_in_app, scratch_consport
):
    # the demonstration's consumption stage file since decision SD-39
    shared = scratch_consport / "declaration/stages/cons/cons.bl"
    text = shared.read_text(encoding="utf-8")
    extra = "declaration/stages/extra/extra.bl"
    (scratch_consport / extra).parent.mkdir(parents=True)
    (scratch_consport / extra).write_text(text, encoding="utf-8")
    open_in_app(scratch_consport)
    app.source.value = recipe.Source("recipe", PORT_CONS_RECIPE)
    _, unheld = app.elaborate(extra, text, 1)
    assert app.recipe_head(unheld, extra) == "no occurrence of this file in spec.port-cons.yml"
    _, held = app.elaborate(SHARED_CONS, text, 1)
    assert app.recipe_head(held, SHARED_CONS) == "periods[0] / cons"
    app.source.value = None
    _, alone = app.elaborate(extra, text, 1)
    assert app.recipe_head(alone, extra) == "no recipe holds this file"
    _, unbound = app.elaborate(SHARED_CONS, text, 1)
    assert PORT_CONS_RECIPE in [found.path for found, positions in unbound.uses if positions]
    # where a source of the folder holds the file, the main bar names that
    # source after `found in`, so the head is empty
    assert app.recipe_head(unbound, SHARED_CONS) == ""


def test_b_the_main_bar_names_sources_by_their_file_names_and_its_hover_by_their_paths(
    open_in_app, scratch_consport
):
    text = (scratch_consport / SHARED_CONS).read_text(encoding="utf-8")
    extra = "declaration/stages/extra/extra.bl"
    (scratch_consport / extra).parent.mkdir(parents=True)
    (scratch_consport / extra).write_text(text, encoding="utf-8")
    open_in_app(scratch_consport)
    app.view_mode.value = "stage"

    def drawn(path: str):
        # the remark, the holders with the words before them, and the hover
        # of the whole element
        _, current = app.elaborate(path, (scratch_consport / path).read_text(encoding="utf-8"), 1)
        _, rendered = solara.render(app.PathOccurrence(current, path), handle_error=False)
        try:
            notes = rendered.find(v.Html, class_="bl-path-note bl-code-small").widgets
            holders = rendered.find(v.Html, class_="bl-recipe-holder bl-code-small").widgets
            spans = rendered.find(v.Html, class_="bl-path-holders").widgets
            words = [each.children[0] for each in spans]
            element = rendered.find(v.Html, class_="bl-path-occurrence").widget
            return (
                [note.children for note in notes],
                [(each.children, each.attributes) for each in holders],
                element.attributes.get("title", ""),
                words,
            )
        finally:
            rendered.close()

    # the source shown holds no occurrence: its file name in the remark,
    # so that a cut keeps the meaning, and its path in the hover
    app.source.value = recipe.Source("recipe", PORT_CONS_RECIPE)
    notes, _, title, _ = drawn(extra)
    assert notes == [["no occurrence of this file in spec.port-cons.yml"]]
    assert title.startswith(f"no occurrence of this file in {PORT_CONS_RECIPE}")
    # each holder after `found in` by its file name, its path in its hover
    app.source.value = None
    notes, holders, title, words = drawn(SHARED_CONS)
    assert notes == [] and holders and words == ["found in "]
    assert all(shown == [Path(attributes["data-path"]).name] for shown, attributes in holders)
    assert all(attributes["data-path"] in attributes["title"] for _, attributes in holders)
    assert title == "found in " + ", ".join(attributes["data-path"] for _, attributes in holders)
    # after a remark, the holders are a statement of their own past the
    # separator, in the main bar and in its hover
    unheld = "declaration/trellis.reference-cons-only.yml"
    app.source.value = recipe.Source("trellis", unheld)
    notes, holders, title, words = drawn("declaration/stages/port/port.bl")
    remark = f"no occurrence of this file in {Path(unheld).name}"
    assert (notes, words) == ([[remark]], [" · found in "])
    paths = ", ".join(attributes["data-path"] for _, attributes in holders)
    assert title == f"no occurrence of this file in {unheld} · found in {paths}"


def test_b_a_stage_the_source_shown_does_not_hold_is_to_review_and_its_trellis_holds_it(
    open_in_app, scratch_consport
):
    port = "declaration/stages/port/port.bl"
    open_in_app(scratch_consport)
    app.source.value = recipe.Source("trellis", "declaration/trellis.reference-cons-only.yml")
    _, unheld = app.elaborate(port, (scratch_consport / port).read_text(encoding="utf-8"), 1)
    app.open_path.value, app.shown.value = port, unheld
    # the remark that the source holds no occurrence of the file is a line
    # to review, not an error, since other recipes of the folder hold it
    note = f"declaration/trellis.reference-cons-only.yml holds no occurrence of {port}"
    assert unheld.notes == [note]
    assert [(row.sentence, row.severity) for row in app.standing_refusals()] == [(note, "warning")]
    # Operative builders waits, and its hover says that the recipe shown
    # does not hold the stage, which other recipes hold
    _, rendered = solara.render(app.LayersButton(unheld, "backward"), handle_error=False)
    try:
        (button,) = rendered.find(v.Html, tag="vscode-toolbar-button").widgets
        assert button.attributes["title"] == "The recipe shown does not hold this stage"
    finally:
        rendered.close()
    # the tab Trellis shows the first recipe that holds the file, its first
    # position selected
    app.choose_trellis()
    assert (app.view_mode.value, app.source.value) == (
        "trellis",
        recipe.Source("recipe", CONS_PORT_RECIPE),
    )
    assert app.selected.value["nodeId"] == f"periods[0]/port{app.LAYER_ID_ENDING}"


def test_b_operative_builders_names_the_recipe_shown_that_does_not_read(
    open_in_app, scratch_consport
):
    (scratch_consport / CONS_PORT_RECIPE).write_text("stages: [\n  broken: {\n", encoding="utf-8")
    open_in_app(scratch_consport)
    app.source.value = recipe.Source("recipe", CONS_PORT_RECIPE)
    text = (scratch_consport / SHARED_CONS).read_text(encoding="utf-8")
    _, current = app.elaborate(SHARED_CONS, text, 1)
    assert current.refusal is not None and current.declared is None
    # the recipe holds the stage, but it does not read
    _, rendered = solara.render(app.LayersButton(current, "backward"), handle_error=False)
    try:
        (button,) = rendered.find(v.Html, tag="vscode-toolbar-button").widgets
        assert button.attributes["title"] == "spec.cons-port.yml does not read"
    finally:
        rendered.close()


def test_k_the_switch_marks_the_graph_shown_and_disables_what_it_cannot_show(
    open_in_app, consport_folder, cons, cons_text
):
    open_in_app(consport_folder)
    app.open_from_tree(PORT_CONS)
    assert (app.view_mode.value, app.open_path.value) == ("trellis", PORT_CONS)
    current = shown_of(cons, cons_text, SHARED_CONS)
    _, rendered = solara.render(app.ViewRegion(None, current), handle_error=False)
    try:

        def segment(word):
            (button,) = [
                widget
                for widget in view_tabs(rendered)
                if f"bl-{word}-button" in widget.class_.split()
            ]
            return button

        def kinds():
            return [name for name in view_selects(rendered) if name == "bl-view-kind"]

        assert "bl-active" in segment("trellis").class_.split()
        # the select `graph` stands in the trellis view too (design pass 14 §7)
        assert kinds() == ["bl-view-kind"]
        assert segment("stage").attributes == {
            "slot": "header",
            "title": "No stage file open",
            "aria-pressed": "false",
            "aria-disabled": "true",
        }
        history = app.history.value
        press_tab(segment("stage"))
        assert app.view_mode.value == "trellis" and app.history.value is history
        app.open_path.value = SHARED_CONS
        assert segment("stage").attributes == {
            "slot": "header",
            "title": "The graph of the stage file open in the editor",
            "aria-pressed": "false",
            "aria-disabled": "false",
        }
        left = app._place()
        press_tab(segment("stage"))
        assert (app.view_mode.value, app.open_path.value) == ("stage", SHARED_CONS)
        assert app.history.value.behind[-1] == left and left.view == "trellis"
        assert "bl-active" not in segment("trellis").class_.split()
        assert "bl-active" in segment("stage").class_.split()
        assert segment("stage").attributes["aria-pressed"] == "true"
        assert len(kinds()) == 1
    finally:
        rendered.close()
    _, rendered = solara.render(app.ViewSwitch(False, False, False), handle_error=False)
    try:
        _, button = view_tabs(rendered)
        assert button.children == ["Trellis"] and button.attributes["aria-disabled"] == "true"
        press_tab(button)
        assert app.view_mode.value == "stage"
    finally:
        rendered.close()


def test_b_apply_restriction_parses_the_text_and_keeps_a_refused_one_apart():
    app.apply_restriction("periods 0–1, stages cons")
    assert app.restriction.value == trellis.Restriction(
        (0, 1), ("cons",), "periods 0–1, stages cons"
    )
    assert app.restriction_refusal.value is None
    app.apply_restriction("periods two")
    assert app.restriction.value.text == "periods 0–1, stages cons"
    assert app.restriction_refusal.value["sentence"] == (
        "`periods two` is no period range; write `periods 0–2` or `periods 3`"
    )
    # the empty text, which `all` of the restriction's menu writes
    app.apply_restriction("")
    assert app.restriction.value is None and app.restriction_refusal.value is None
    assert app.restriction_text.value == ""


def test_b_the_package_s_sentence_leaves_once_another_restriction_is_applied():
    sentence = "the trellis holds 6 periods, and periods[7] is none of them"
    refused = trellis.TrellisOutcome(None, None, sentence, 0.0, {})
    app.restriction_text.value = "periods 7"
    app.restriction.value = trellis.parse_restriction("periods 7")
    app.trellis_outcome.value = refused
    app.apply_restriction("periods 7")
    assert app.trellis_outcome.value == refused
    app.apply_restriction("periods 0–2")
    assert app.restriction.value == trellis.parse_restriction("periods 0–2")
    assert app.trellis_outcome.value == trellis.TrellisOutcome(None, None, None, 0.0, {})
    app.restriction.value = trellis.parse_restriction("periods 7")
    app.trellis_outcome.value = refused
    # the empty text, which `all` of the restriction's menu writes
    app.apply_restriction("")
    assert app.restriction.value is None
    assert app.trellis_outcome.value == trellis.TrellisOutcome(None, None, None, 0.0, {})


def test_b_all_shows_no_sentence_of_the_restriction_it_removes(monkeypatch):
    sentence = "the trellis holds 6 periods, and periods[7] is none of them"
    rendered_sentences = []
    original_line = app.ErrorLine

    def record_line(refusal):
        rendered_sentences.append(refusal.sentence)
        return original_line(refusal)

    monkeypatch.setattr(app, "ErrorLine", record_line)
    app.restriction.value = trellis.parse_restriction("periods 7")
    app.trellis_outcome.value = trellis.TrellisOutcome(None, None, sentence, 0.0, {})
    app.apply_restriction("periods two")
    parser = app.restriction_refusal.value["sentence"]
    app.toggle_errors()
    _, rendered = solara.render(app.ViewRestriction(), handle_error=False)
    _, marked = solara.render(app.ErrorMark(), handle_error=False)
    try:
        select = rendered.find(ipyvue.VueTemplate).widget
        written = "periods two"
        assert (select.text, select.refused, select.typed) == (written, True, written)
        # no trellis is read, so the menu lists `all` alone
        assert (select.ranges, select.stages) == (
            [{"label": "all", "text": "", "chosen": False}],
            [],
        )
        listed = marked.find(v.Html, class_="bl-error-list").widget
        assert any(parser in drawn_text(line) for line in listed.children)
        assert parser in rendered_sentences
        select.vue_chosen(select.ranges[0]["text"])
        assert sentence not in rendered_sentences
        current_list = marked.find(v.Html, class_="bl-error-list").widget
        assert not any(parser in drawn_text(line) for line in current_list.children)
        assert (select.text, select.refused) == ("all", False)
    finally:
        rendered.close()
        marked.close()


def test_the_error_mark_names_its_count_to_a_screen_reader():
    labels = []
    for count in (0, 1, 2):
        _, rendered = solara.render(app.ErrorButton(count, False), handle_error=False)
        try:
            button = rendered.find(v.Html, tag="button").widget
            labels.append((button.attributes["aria-label"], button.attributes["title"]))
        finally:
            rendered.close()
    assert labels == [
        ("Problems: none reported", "Problems: none reported"),
        ("Problems: 1 error, 0 to review", "Problems: 1 error, 0 to review"),
        ("Problems: 2 errors, 0 to review", "Problems: 2 errors, 0 to review"),
    ]


def test_the_list_keeps_the_refusal_of_the_stage_shown_while_a_text_file_is_open(
    open_in_app, cagetti_folder
):
    stage_file = (ROOT / ENTREPRENEUR_DEATH_PATH).relative_to(CAGETTI_DENARDI).as_posix()
    methods_file = stage_file.rpartition("/")[0] + "/methods.bl"
    open_in_app(cagetti_folder)
    app.open_file(stage_file)
    app.run_loop()
    refusal = model.refused_directions(app.shown.value.stage)["forward"]
    line = (model.sentence(refusal), stage_file, 17)

    def listed():
        # the lines of the list under the error mark as triples
        return [(each.sentence, each.file, each.line) for each in app.standing_refusals()]

    assert refusal.line == 17 and listed().count(line) == 1
    # the editor answers the flush request with the stage's document,
    # which completes the switch to the methods file
    held = app.buffers.value[stage_file]
    app.open_file(methods_file)
    app.on_change(
        {"path": stage_file, "text": held["text"], "revision": held["document_revision"]}
    )
    assert app.open_path.value == methods_file
    app.run_loop()
    assert app.shown.value.path == stage_file
    assert listed().count(line) == 1


@pytest.mark.parametrize("opened", ["the stage file", "its methods file"])
def test_the_list_keeps_the_refused_graph_of_the_stage_drawn_after_its_text_is_refused(
    open_in_app, cagetti_folder, opened
):
    stage_file = (ROOT / ENTREPRENEUR_DEATH_PATH).relative_to(CAGETTI_DENARDI).as_posix()
    methods_file = stage_file.rpartition("/")[0] + "/methods.bl"
    open_in_app(cagetti_folder)
    app.open_file(stage_file)
    app.run_loop()
    drawn = app.shown.value
    forward = model.refused_directions(drawn.stage)["forward"]
    held = app.buffers.value[stage_file]
    # the line `a = a_ed` is line 24 of the stage file
    refused_text = held["text"].replace("    a = a_ed\n", "    a = a_ed - - θ_n\n", 1)
    (text,) = model.elaborate_buffer(refused_text, stage_file).diagnostics
    expected = [(model.sentence(text), stage_file, 24), (model.sentence(forward), stage_file, 17)]

    def listed():
        # the lines of the list under the error mark as triples
        return [(each.sentence, each.file, each.line) for each in app.standing_refusals()]

    # the editor's document after a pause, which the loop refuses
    app.on_change(
        {"path": stage_file, "text": refused_text, "revision": held["document_revision"]}
    )
    app.run_loop()
    if opened == "its methods file":
        # the editor answers the flush request with the stage's
        # document, which completes the switch to the methods file
        held = app.buffers.value[stage_file]
        app.open_file(methods_file)
        app.on_change(
            {"path": stage_file, "text": held["text"], "revision": held["document_revision"]}
        )
        assert app.open_path.value == methods_file
        app.run_loop()
    assert app.shown.value is drawn
    found = listed()
    assert [found.count(line) for line in expected] == [1, 1]
    assert found.index(expected[0]) < found.index(expected[1])


def test_b_a_restriction_typed_while_a_loop_writes_its_result_is_kept_and_applied(
    open_in_app, pension_folder
):
    stage_file = RETIRE_CHOICE
    open_in_app(pension_folder)
    app.source.value = RECIPE
    app.view_mode.value = "trellis"

    @solara.component
    def SelectBesideTheResults():
        # the view's bar and the loop's results, which the page reads, so that
        # a result written renders the tree as it renders the page
        app.ViewRestriction()
        solara.Text(" ".join(sorted(app.results.value)))

    _, rendered = solara.render(SelectBesideTheResults(), handle_error=False)
    try:
        select = rendered.find(ipyvue.VueTemplate).widget
        typed = select.typed
        app.open_file(stage_file)
        app.run_loop()
        assert stage_file in app.results.value
        # the browser writes its field again only where the property `typed`
        # changes, so an unchanged `typed` keeps the text typed until Enter
        assert select.typed == typed
        # Enter at the menu's foot, as the browser sends it
        select.vue_chosen("periods 1–1")
        assert app.restriction.value == trellis.parse_restriction("periods 1–1")
        assert (select.text, select.typed) == ("periods 1–1", "periods 1–1")
    finally:
        rendered.close()


def test_b_a_periods_occurrences_are_printed_by_address_and_select_their_layers():
    subject = trellis.Subject(
        "period",
        "periods[1]___group___",
        "backward",
        "periods[1]",
        None,
        {},
        {},
        None,
        (("periods[1]/port", (1, "port")), ("periods[1]/cons", (1, "cons"))),
    )
    _, rendered = solara.render(app.TrellisSubject(subject, []), handle_error=False)
    try:
        items = rendered.find(v.Html, tag="li").widgets
        assert [item.children for item in items] == [["periods[1]/port"], ["periods[1]/cons"]]
        assert [item.attributes["data-node"] for item in items] == [
            "periods[1]/port___group___",
            "periods[1]/cons___group___",
        ]
        items[1].fire_event("click", {})
        assert (app.select_request.value["nodeId"], app.select_request.value["graphId"]) == (
            "periods[1]/cons___group___",
            "backward",
        )
    finally:
        rendered.close()


def test_the_refusing_node_lists_every_join_with_its_links_though_several_link_to_one_line(
    lifecycle_with_a_refused_backward_graph,
):
    folder = model.open_folder(lifecycle_with_a_refused_backward_graph)
    shown = trellis.show_trellis(folder, RECIPE).shown
    joins = trellis.refusal_links(folder, shown)
    subject = trellis.describe_node(shown, "backward", "backward:refused", {})
    _, rendered = solara.render(app.TrellisSubject(subject, joins), handle_error=False)
    try:
        # one entry for each of the two joins between the three periods of
        # the lifecycle registry
        assert len(rendered.find(v.Html, class_="bl-unpaired bl-code-small").widgets) == 2
        items = rendered.find(v.Html, tag="li", class_="bl-link").widgets
        # both joins link to line 15 of disc.bl, the header that declares
        # V[>], with one text, and to line 8 of trellis.yml, which writes the
        # one inter-period mapping; reacton allows each key once in a
        # component
        assert [(item.children[0], int(item.attributes["data-line"])) for item in items] == [
            ("disc.bl 15 V[>]", 15),
            ("trellis.yml inter_connectors[1]", 8),
            ("disc.bl 15 V[>]", 15),
            ("trellis.yml inter_connectors[0]", 8),
        ]
    finally:
        rendered.close()


def recipe_tab_fields(rendered) -> dict:
    """The selects of the Recipe tab rendered, each the widget of its field
    (field.vue), by the address of its entry in the recipe (design pass 9
    §3): the trellis row's and the open row's (design pass 11 §2)."""
    return {
        entry.attributes["data-address"]: entry.children[0]
        for entry in rendered.find(v.Html, class_="bl-recipe-entry").widgets
    }


def recipe_tab_values(rendered) -> dict:
    """The selects of the Recipe tab rendered (`recipe_tab_fields`), each
    as its kind, value, options, hover and accessible name read at the
    call, by the address of its entry, so that a select of a row that
    closes later is still read as it was drawn (design pass 11 §2)."""
    return {
        address: SimpleNamespace(
            kind=field.kind,
            value=field.value,
            options=list(field.options),
            hover=field.hover,
            named=field.named,
        )
        for address, field in recipe_tab_fields(rendered).items()
    }


def test_m_10_the_recipe_tab_draws_each_binding_of_the_recipe_as_a_control(
    open_in_app, scratch_lifecycle
):
    open_in_app(scratch_lifecycle)
    app.source.value = RECIPE
    app.view_mode.value = "trellis"
    app.run_trellis()
    _, rendered = solara.render(app.RecipeRegion(), handle_error=False)
    try:
        (section,) = rendered.find(v.Html, class_="bl-classification").widgets
        assert section.attributes == {"aria-label": "Inspector", "data-panel": "recipe"}
        assert rendered.find(v.Html, tag="h2").widgets == []
        assert rendered.find(v.Html, class_="bl-head bl-region-head").widgets == []
        strip = rendered.find(v.Html, class_="bl-inspector-strip").widget
        (tab,) = rendered.find(v.Html, class_="bl-class-tab bl-active").widgets
        assert (drawn_text(tab), tab.attributes["data-tab"]) == ("Recipe", "Recipe")
        assert len(rendered.find(v.Html, tag="vscode-tab-header").widgets) == 1
        file_name = rendered.find(v.Html, class_="bl-inspector-file bl-code-small").widget
        assert (drawn_text(file_name), file_name.attributes["title"]) == (
            "spec.yml",
            RECIPE_FILE,
        )
        assert file_name in strip.children
        heads = rendered.find(v.Html, class_="bl-recipe-heads").widget
        assert [drawn_text(head) for head in heads.children] == list(app.RECIPE_HEADS)
        assert [head.attributes["title"] for head in heads.children] == [
            "The stage's file",
            "Parameter values",
            "Numerical choices",
            "Numerical routines for the stage's operations",
            "The periods the stage stands in",
        ]
        rows = rendered_recipe_rows(rendered)
        assert list(rows) == ["port", "cons", "disc"]
        # every row at rest, focusable, with no select (design pass 11
        # §2); its key line the key alone, its hover the stage file's
        # path, and the trash the row's last child (design pass 13 §§3
        # and 4; C10, D2)
        assert [
            (row.class_, row.attributes["aria-expanded"], row.attributes["tabindex"])
            for row in rows.values()
        ] == [("bl-recipe-row", "false", "0")] * 3
        assert set(recipe_tab_fields(rendered)) == {"trellis"}
        assert rendered.find(v.Html, class_="bl-new-file").widgets == []
        rest_lines = rendered.find(v.Html, class_="bl-recipe-line bl-recipe-key-line").widgets
        for line, key in zip(rest_lines, ("port", "cons", "disc"), strict=True):
            (name,) = line.children
            assert (drawn_text(name), name.class_) == (key, "bl-recipe-key bl-code-name")
            assert name.attributes["title"] == f"stages/{key}/{key}.bl"
        for key, row in rows.items():
            (stage_cell,) = [
                cell for cell in row.children if cell.attributes.get("data-kind") == "stage"
            ]
            # the file's name is `<key>.bl`, so the cell has no second line
            assert len(stage_cell.children) == 1
            assert row.children[-1].attributes["data-stage"] == key

        # each row opened in turn, the others at rest: its selects, its
        # key line, its range line, its `New file` and its periods field
        def texts(widget) -> list:
            # every string the element and its descendants draw
            found = []
            for child in getattr(widget, "children", None) or []:
                found += [child] if isinstance(child, str) else texts(child)
            return found

        (section,) = rendered.find(v.Html, class_="bl-classification").widgets
        fields, addresses, periods, new_files = {}, set(), [], {}
        for key in ("port", "cons", "disc"):
            open_rendered_recipe_row(rendered, key)
            fields.update(recipe_tab_values(rendered))
            entries = rendered.find(v.Html, class_="bl-recipe-entry").widgets
            addresses |= {entry.attributes["data-address"] for entry in entries}
            # the Stage cell's line: the key and the stage file's select;
            # the trash is the row's last child (design pass 13 §4; D2)
            key_lines = rendered.find(
                v.Html, class_="bl-recipe-line bl-recipe-key-line"
            ).widgets
            assert len(key_lines) == 3
            (line,) = [line for line in key_lines if drawn_text(line.children[0]) == key]
            name, select = line.children
            assert select.attributes["data-address"] == f"stages.{key}.stage"
            opened = rendered_recipe_rows(rendered)[key]
            assert opened.children[-1].attributes["data-stage"] == key
            new_files[key] = rendered.find(v.Html, class_="bl-new-file").widgets
            if key == "disc":
                # `New file` an icon button beside its select
                (new,) = new_files[key]
                assert (new.tag, new.attributes["icon"], new.attributes["label"]) == (
                    "vscode-toolbar-button",
                    "new-file",
                    "New file",
                )
                assert (new.attributes["data-address"], new.attributes["title"]) == (
                    "stages.disc.settings.all[0]",
                    "Write declaration/settings/disc.yml",
                )
                (slot_entry,) = [
                    entry
                    for entry in entries
                    if entry.attributes["data-address"] == "stages.disc.settings.all[0]"
                ]
                assert slot_entry.children[1] is new
                # the range list's periods on the line of its select, at
                # its left
                (ranged,) = [
                    line
                    for line in rendered.find(v.Html, class_="bl-recipe-line").widgets
                    if any(
                        getattr(child, "class_", "") == "bl-recipe-range bl-code-small"
                        for child in line.children
                    )
                ]
                label, entry = ranged.children
                assert drawn_text(label) == "0–0"
                assert entry.attributes["data-address"] == "stages.disc.calibration.0-0[0]"
            # no word `Replace` stands on the tab
            assert [text for text in texts(section) if "Replace" in text] == []
            periods += [
                (widget.value, widget.placeholder, widget.hover)
                for widget in rendered.find(ipyvue.VueTemplate).widgets
                if "bl-recipe-periods" in widget.classes
            ]
        assert {address: field.value for address, field in fields.items()} == {
            "trellis": "trellis.yml",
            "stages.port.stage": "port.bl",
            "stages.port.calibration.all[0]": "portfolio",
            "stages.port.methods.all[0]": "methods.bl",
            "stages.cons.stage": "cons.bl",
            "stages.cons.calibration.all[0]": "portfolio",
            "stages.cons.settings.all[0]": "cons",
            "stages.cons.methods.all[0]": "methods.bl",
            "stages.disc.stage": "disc.bl",
            "stages.disc.calibration.all[0]": "portfolio",
            "stages.disc.calibration.0-0[0]": "terminal",
            "stages.disc.settings.all[0]": "$disc_settings",
            "stages.disc.methods.all[0]": "methods.bl",
        }
        slot = fields["stages.disc.settings.all[0]"]
        assert (slot.kind, slot.hover, slot.named) == (
            "select",
            "Replace $disc_settings",
            "Replace $disc_settings",
        )
        assert slot.options == ["cons", "$disc_settings"]
        # the additions of a methods cell: the stage's own by their names,
        # another stage's by its path (decision S7-W2)
        assert fields["stages.cons.methods.all[0]"].options == [
            "methods.bl",
            "methods.vfi.bl",
            "stages/disc/methods.bl",
            "stages/port/methods.bl",
        ]
        assert fields["stages.port.calibration.all[0]"].options == ["portfolio", "terminal"]
        assert fields["trellis"].options == ["trellis.yml"]
        assert fields["stages.port.stage"].options == [
            "stages/cons/cons.bl",
            "stages/disc/disc.bl",
            "port.bl",
        ]
        assert addresses == set(fields)
        assert {key: len(found) for key, found in new_files.items()} == {
            "port": 0,
            "cons": 0,
            "disc": 1,
        }
        # the range list's periods at rest on the line of its text
        app.recipe_open_stage.value = None
        (ranged,) = [
            line
            for line in rendered.find(v.Html, class_="bl-recipe-line").widgets
            if any(
                getattr(child, "class_", "") == "bl-recipe-range bl-code-small"
                for child in line.children
            )
        ]
        assert [drawn_text(child) for child in ranged.children] == ["0–0", "terminal"]
        # the recipe writes no settings for the portfolio stage
        (none,) = rendered.find(v.Html, class_="bl-recipe-none bl-code-small").widgets
        assert (drawn_text(none), none.attributes["title"]) == ("—", app.NONE_WRITTEN_HOVER)
        # each trash names the recipe and every period it removes the stage from
        removes = rendered.find(v.Html, class_="bl-remove-stage").widgets
        assert [(b.attributes["data-stage"], b.attributes["title"]) for b in removes] == [
            (key, app.remove_stage_scope_hover(key, Path(RECIPE.path).name))
            for key in ("port", "cons", "disc")
        ]
        assert [b.attributes["icon"] for b in removes] == ["trash"] * 3
        # no word `Replace` stands on the tab
        assert rendered.find(v.Html, class_="bl-recipe-acts").widgets == []
        drawn = texts(section)
        assert {"spec.yml", "Recipe", "port", "—"} <= set(drawn)
        assert [text for text in drawn if "Replace" in text] == []
        assert periods == [("", "All", "Listed in periods 0–2")] * 3
        add = rendered.find(v.Html, class_="bl-text-button bl-recipe-add-stage").widget
        assert (drawn_text(add), add.attributes["aria-label"]) == ("Stage", "Add stage")
        # the button opens the stage list beside it, no form (unit N,
        # Task 5; design pass 10 §7), and a second click closes it
        add.fire_event("click", {})
        assert (app.recipe_chooser.value, app.form_open.value) == (True, None)
        add.fire_event("click", {})
        assert app.recipe_chooser.value is False
    finally:
        rendered.close()


def test_m_10_a_choice_edits_the_recipe_s_buffer_and_a_refused_one_marks_its_select(
    open_in_app, scratch_lifecycle
):
    open_in_app(scratch_lifecycle)
    app.source.value = RECIPE
    app.view_mode.value = "trellis"
    on_disk = (scratch_lifecycle / RECIPE.path).read_text(encoding="utf-8")
    app.run_trellis()
    _, rendered = solara.render(app.RecipeRegion(), handle_error=False)
    try:
        open_rendered_recipe_row(rendered, "disc")
        field = recipe_tab_fields(rendered)["stages.disc.settings.all[0]"]
        field.vue_entered("cons")
        written = app.buffers.value[RECIPE.path]
        assert "settings: {all: [settings/cons]}" in written["text"]
        assert written["text"] == on_disk.replace("[$disc_settings]", "[settings/cons]")
        assert (scratch_lifecycle / RECIPE.path).read_text(encoding="utf-8") == on_disk
        assert app.choice_refusal.value is None
        assert app.gesture_note.value["sentence"] == (
            "spec.yml, stages.disc.settings.all[0]: settings/cons written"
        )
        # the entry the table showed, which the buffer no longer writes
        held = app.trellis_shown.value
        (entry,) = recipe.table(app.tab_folder.value, RECIPE, held.syntactic, 0)[2].cells[
            "settings"
        ].entries
        drawn = recipe_tab_fields(rendered)
        app.choose_file(entry, "declaration/settings/cons.yml")
        assert app.buffers.value[RECIPE.path]["text"] == written["text"]
        refused = app.choice_refusal.value
        sentence = "the file no longer writes $disc_settings at stages.disc.settings.all[0]"
        assert (refused["sentence"], refused["control"]) == (sentence, app.SELECT)
        (listed,) = [item for item in app.standing_refusals() if item.sentence == sentence]
        # line 8 of the recipe holds the row of `disc`
        assert (listed.file, listed.line) == (RECIPE.path, 8)
        field = recipe_tab_fields(rendered)["stages.disc.settings.all[0]"]
        assert field.classes == "bl-code-small bl-refusal-mark"
        # the refused select, the same element, is answered at the
        # refusal, and the others at the reading alone (fix round 1),
        # another select of the open row among them, port's row standing
        # at rest with none (design pass 11 §2)
        made = app.trellis_outcome.value.made
        assert field is drawn["stages.disc.settings.all[0]"]
        assert field.answered == f"{made} {refused['made']}"
        other = recipe_tab_fields(rendered)["stages.disc.calibration.all[0]"]
        assert (other is drawn["stages.disc.calibration.all[0]"], other.answered) == (
            True,
            f"{made} 0.0",
        )
        assert "stages.port.calibration.all[0]" not in recipe_tab_fields(rendered)
    finally:
        rendered.close()


def test_m_10_the_periods_field_and_new_file_write_the_recipe_s_buffer(
    open_in_app, scratch_lifecycle
):
    open_in_app(scratch_lifecycle)
    app.source.value = RECIPE
    app.view_mode.value = "trellis"
    root = scratch_lifecycle
    app.run_trellis()
    app.choose_periods("disc", "0-1", None)
    text = app.buffers.value[RECIPE.path]["text"]
    (row,) = [line for line in text.splitlines() if line.startswith("  disc:")]
    assert row.endswith("methods: {all: [stages/disc/methods.bl]}, periods: [0, 1]}")
    assert app.gesture_note.value["sentence"] == "spec.yml, stages.disc.periods: 0-1 written"
    app.choose_periods("cons", "late", None)
    refused = app.choice_refusal.value
    assert (refused["sentence"], refused["control"], refused["address"]) == (
        "late is no range of periods; write lo–hi",
        app.PERIODS,
        "stages.cons.periods",
    )
    assert app.buffers.value[RECIPE.path]["text"] == text
    app.run_trellis()
    _, rendered = solara.render(app.RecipeRegion(), handle_error=False)
    try:
        # at rest, each row's periods as text (design pass 11 §2), in the
        # cell before the trash (design pass 13 §4; D2)
        rest = {
            key: drawn_text(
                next(
                    cell
                    for cell in row.children
                    if cell.attributes.get("data-kind") == "periods"
                )
            )
            for key, row in rendered_recipe_rows(rendered).items()
        }
        assert rest == {"port": "All", "cons": "All", "disc": "0–1"}
        # each row opened in turn, the others at rest: its periods field
        periods, marked = [], {}
        for key in ("port", "cons", "disc"):
            open_rendered_recipe_row(rendered, key)
            (field,) = [
                widget
                for widget in rendered.find(ipyvue.VueTemplate).widgets
                if "bl-recipe-periods" in widget.classes
            ]
            assert field.named == f"Periods of {key}"
            periods.append(field.value)
            marked[key] = "bl-refusal-mark" in field.classes.split()
        assert periods == ["", "", "0–1"]
        assert marked == {"port": False, "cons": True, "disc": False}
    finally:
        rendered.close()
    held = app.trellis_shown.value
    (slot,) = recipe.table(app.tab_folder.value, RECIPE, held.syntactic, 0)[2].cells[
        "settings"
    ].entries
    app.new_file_for(slot, "disc", "settings")
    made = root / "declaration/settings/disc.yml"
    assert made.read_text(encoding="utf-8") == "settings: {}\n"
    assert "settings: {all: [settings/disc]}" in app.buffers.value[RECIPE.path]["text"]
    assert app.open_path.value == "declaration/settings/disc.yml"
    assert app.choice_refusal.value is None
    # no editor answers in this test, so the new file's tab is closed
    app.open_path.value = None
    app.new_file_for(slot, "disc", "settings")
    refused = app.choice_refusal.value
    assert (refused["sentence"], refused["control"]) == (
        "declaration/settings/disc.yml exists",
        app.NEW_FILE,
    )


def test_m_10_the_panel_under_the_editor_shows_the_recipe_for_the_trellis_s_recipe_alone(
    open_in_app, lifecycle_folder
):
    open_in_app(lifecycle_folder)
    app.source.value = RECIPE
    assert app.inspector_content(RECIPE.path) == "recipe"
    assert app.inspector_content("declaration/stages/cons/cons.bl") == "types"
    assert app.lower_panel(RECIPE.path) == "inspector"
    assert app.lower_panel("declaration/stages/cons/cons.bl") == "inspector"
    for path in ("declaration/trellis.yml", "declaration/period.yml", None):
        assert (app.inspector_content(path), app.lower_panel(path)) == (None, None)
    app.source.value = recipe.Source("recipe", "declaration/spec.a.yml")
    assert app.lower_panel(RECIPE.path) is None
    app.source.value = RECIPE
    app.open_path.value = "declaration/trellis.yml"
    _, rendered = solara.render(app.MainBar(None), handle_error=False)
    try:

        def inspector_toggle():
            (button,) = [
                item
                for item in rendered.find(v.Html, class_="bl-fold bl-toggle").widgets
                if item.attributes["data-fold"] == "inspector"
            ]
            return button

        assert inspector_toggle().attributes == {
            "type": "button",
            "data-fold": "inspector",
            "title": "Nothing to inspect in trellis.yml",
            "aria-label": "Inspector",
            "aria-disabled": "true",
        }
        app.open_path.value = RECIPE.path
        assert inspector_toggle().attributes == {
            "type": "button",
            "data-fold": "inspector",
            "title": "Inspector",
            "aria-label": "Inspector",
        }
    finally:
        rendered.close()


def test_m_10_a_change_of_source_clears_the_refusal_of_a_change_of_the_tab():
    entry = recipe.Entry("$disc_settings", True, RECIPE.path, "stages.disc.settings.all[0]", None)
    app.source.value = RECIPE
    app.choice_refusal.value = {
        "sentence": "the file no longer writes $disc_settings at stages.disc.settings.all[0]",
        "address": entry.address,
        "control": app.SELECT,
        "file": entry.file,
        "line": None,
        "made": 0.0,
    }
    app.show_source(recipe.Source("recipe", "declaration/spec.short.yml"))
    assert app.choice_refusal.value is None


def test_k_a_block_prints_an_entry_without_its_kind_s_folder_or_the_stage_s_own():
    assert app.block_text("calibration/durables", "tenure", "calibration") == "durables"
    assert app.block_text("stages/tenure/methods.bl", "tenure", "methods") == "methods.bl"
    assert app.block_text("stages/tenure/tenure.bl", "tenure") == "tenure.bl"
    for text, key, kind in (
        ("stages/disc/methods.bl", "cons", "methods"),
        ("../../portfolio-choice/declaration/stages/port/port.bl", "port", None),
        ("$fill", "tenure", "calibration"),
        ("calibration/", "tenure", "calibration"),
        ("settings/cons", "cons", "calibration"),
    ):
        assert app.block_text(text, key, kind) == text


def test_a_place_in_the_open_file_withdraws_a_switch_to_another_file(open_in_app, pension_folder):
    open_in_app(pension_folder)
    app.source.value = RECIPE
    app.run_trellis()
    stage = trellis.occurrence_file(
        app.tab_folder.value, app.trellis_shown.value, (1, "worker_saving")
    )
    app.open_file(RECIPE.path)
    app.open_file(stage)
    app.open_at(RECIPE.path, 3)
    # the editor answers the flush request with the recipe's document
    held = app.buffers.value[RECIPE.path]
    app.on_change(
        {"path": RECIPE.path, "text": held["text"], "revision": held["document_revision"]}
    )
    assert app.open_path.value == RECIPE.path
    assert app.goto_request.value["line"] == 3
    app.open_file(stage)
    held = app.buffers.value[RECIPE.path]
    app.on_change(
        {"path": RECIPE.path, "text": held["text"], "revision": held["document_revision"]}
    )
    app.show_stage()
    assert (app.open_path.value, app.view_mode.value) == (stage, "stage")


def test_b_a_folder_opened_in_the_tab_forgets_the_trellis_left_and_new_trellis_shows_its_own(
    repository, open_in_app, consport_folder, pension_folder
):
    work, _ = repository
    open_in_app(work)
    app.open_model(consport_folder)
    app.open_from_tree(PORT_CONS)
    assert app.run_trellis().shown is not None
    app.apply_restriction("periods 0–1")
    app.set_head((1, "cons"))
    assert app.view_mode.value == "trellis" and app.restriction.value is not None
    app.open_model(pension_folder)
    assert (app.source.value, app.trellis_shown.value, app.trellis_outcome.value) == (
        None,
        None,
        None,
    )
    assert (app.restriction.value, app.restriction_text.value, app.head.value) == (
        None,
        "",
        None,
    )
    assert (app.trellis_seen.value, app.view_mode.value) == ({}, "stage")
    assert app.sources.value == [RECIPE]
    app.open_from_tree(RECIPE.path)
    assert app.run_trellis().shown is not None
    app.submit_new_trellis(str(work), "lifecycle-demo", "", "demo_period", 6, DEMO_STAGES)
    created = (work / "lifecycle-demo").resolve()
    assert app.form_error.value == ""
    assert app.tab_folder.value.root == created
    assert (app.source.value, app.view_mode.value) == (RECIPE, "trellis")
    assert (app.trellis_shown.value, app.trellis_seen.value) == (None, {})
    assert app.open_path.value == RECIPE.path
    app.run_trellis()
    assert str(created / RECIPE.path) in app.trellis_seen.value
    recipe_file = created / RECIPE.path
    recipe_file.write_text(filled(recipe_file.read_text(encoding="utf-8")), encoding="utf-8")
    app.open_from_tree(CONS)
    # the editor answers the flush request with the recipe's document,
    # which completes the switch to the stage file
    held = app.buffers.value[RECIPE.path]
    app.on_change(
        {"path": RECIPE.path, "text": held["text"], "revision": held["document_revision"]}
    )
    assert app.open_path.value == CONS
    app.run_loop()
    shown = app.shown.value
    assert (shown.version, shown.occurrence) == ("bound", "periods[0] / cons")
    assert str(recipe_file) in shown.source_digests


def test_b_the_name_under_the_cursor_is_read_against_the_shown_text(cons, cons_text):
    held = {
        "text": cons_text,
        "revision": 1,
        "digest": "",
        "document": cons_text,
        "document_revision": 1,
    }
    renamed = cons_text.replace("ρ", "γ")
    stage = model.elaborate_buffer(renamed, CONS).stage
    first = dataclasses.replace(shown_of(cons, cons_text, CONS), collection=model.collection(cons))
    second = dataclasses.replace(
        shown_of(stage, renamed, CONS), collection=model.collection(stage)
    )
    rendered = None
    try:
        app.open_path.value = CONS
        app.buffers.value = {CONS: held}
        app.shown.value = first
        app.on_cursor({"path": CONS, "revision": 1, "line": 6, "column": 1})
        _, rendered = solara.render(shown_panel(), handle_error=False)
        name = rendered.find(v.Html, class_="bl-block-label bl-name")
        assert [getattr(part, "children", part) for part in name.widget.children] == [
            ["name"],
            " ρ",
        ]
        app.shown.value = second
        name = rendered.find(v.Html, class_="bl-block-label bl-name")
        assert name.widget.children[1:] == [" γ"]
    finally:
        if rendered is not None:
            rendered.close()


def test_b_the_name_view_marks_one_declaration_and_names_the_file_that_sets_the_name():
    path = "packages/bellman/tests/fixtures/buffer-stock/declaration/stages/buffer_stock/buffer_stock.bl"
    text = (ROOT / path).read_text(encoding="utf-8")
    stage = model.elaborate_buffer(text, path).stage
    report = model.name_report(stage, model.collection(stage), text, "μ_ξ")
    # μ_ξ, a derived parameter, is defined at line 13 of buffer_stock.bl and
    # read at line 18 by the distribution of ξ
    assert report.declaration == 13
    assert [line for line, _ in report.occurrences[:2]] == [13, 18]
    # line 7 of portfolio.yml is chosen by hand and sets no μ_ξ; the view
    # names any such location by its file and line
    _, rendered = solara.render(
        app.NameView(report, ("declaration/calibration/portfolio.yml", 7)), handle_error=False
    )
    try:
        (listed,) = rendered.find(v.Html, class_="bl-name-occurrences bl-code-small").widgets
        first, *others = listed.children
        assert first.children[:2] == ["13:1", "  "]
        term = first.children[2]
        assert term.children == ["declaration"]
        assert term.attributes["title"] == app.TERMS["declaration"]
        assert [item.children for item in others] == [
            [f"{line}:{column}"] for line, column in report.occurrences[1:]
        ]
        (link,) = rendered.find(v.Html, class_="bl-link").widgets
        assert link.children == ["given at declaration/calibration/portfolio.yml, line 7"]
        assert report.boxes
        (label,) = rendered.find(v.Html, class_="bl-block-label").widgets
        assert [getattr(part, "children", part) for part in label.children] == [
            ["boxes"],
            " ",
            ["depending on"],
            " μ_ξ",
        ]
        terms = [part for part in label.children if not isinstance(part, str)]
        assert [term.attributes["title"] for term in terms] == [
            app.TERMS["box"],
            app.TERMS["depends on"],
        ]
    finally:
        rendered.close()


def test_t_a_table_change_asks_the_editor_for_its_replacements(cons, cons_text):
    held = {
        "text": cons_text,
        "revision": 1,
        "digest": "",
        "document": cons_text,
        "document_revision": 1,
    }
    change = {"kind": "set", "group": "cntn/", "identity": "cons:cntn:V", "value": "ℝ"}
    app.open_path.value = CONS
    app.buffers.value = {CONS: held}
    app.shown.value = shown_of(cons, cons_text, CONS)
    app.on_table_change(change)
    request = app.edit_request.value
    # the set of V[>] at its two declarations in cons.bl, lines 20 and 29
    assert request["edits"] == [
        {"line": 20, "column": 27, "end_line": 20, "end_column": 38, "text": "ℝ"},
        {"line": 29, "column": 21, "end_line": 29, "end_column": 32, "text": "ℝ"},
    ]
    assert (request["expected"], request["n"]) == (cons_text, 1)
    app.on_table_change({**change, "value": " "})
    assert app.table_note.value["group"] == "cntn/"
    assert app.table_note.value["path"] == CONS
    assert app.table_note.value["sentence"] == "the set of V[>] is empty"
    assert app.table_note.value["refused"]
    assert app.edit_request.value is request
    later = "# typed\n" + cons_text
    app.buffers.value = {CONS: {**held, "text": later}}
    app.on_table_change(change)
    written = app.edit_request.value
    assert written["edits"] == [
        {"line": 21, "column": 27, "end_line": 21, "end_column": 38, "text": "ℝ"},
        {"line": 30, "column": 21, "end_line": 30, "end_column": 32, "text": "ℝ"},
    ]
    assert (written["expected"], written["n"]) == (later, 2)
    broken = cons_text.replace("a = m_d - c", "a = m_d - - c")
    with pytest.raises(ValueError) as refused:
        source_spans(broken, CONS)
    app.buffers.value = {CONS: {**held, "text": broken}}
    app.on_table_change(change)
    assert app.edit_request.value is written
    assert app.table_note.value["sentence"] == model.sentence(
        model.diagnostic_of(refused.value, "parse", CONS)
    )
    assert app.table_note.value["refused"]


def test_t_a_refused_change_ends_the_wait_for_an_earlier_one(cons, cons_text):
    held = {
        "text": cons_text,
        "revision": 1,
        "digest": "",
        "document": cons_text,
        "document_revision": 1,
    }
    change = {"kind": "set", "group": "cntn/", "identity": "cons:cntn:V", "value": "ℝ"}
    app.open_path.value = CONS
    app.buffers.value = {CONS: held}
    app.shown.value = shown_of(cons, cons_text, CONS)
    app.on_table_change(change)
    asked = app.table_request.value
    assert asked is not None
    # a refused change before the editor answers the first, whose answer
    # then replaces no refusal
    app.on_table_change({**change, "value": " "})
    assert app.table_request.value is None
    app.on_applied({"path": CONS, "n": asked["n"], "applied": True})
    assert (app.table_note.value["sentence"], app.table_note.value["refused"]) == (
        "the set of V[>] is empty",
        True,
    )


def test_t_the_region_holds_the_head_and_the_three_tables(cons, cons_text):
    current = shown_of(cons, cons_text, CONS)
    _, rendered = solara.render(app.BellmanTypeRegion(current, CONS, True), handle_error=False)

    def tabs() -> list:
        # the view tabs of the four tabs, in the bar's order
        return [
            b
            for b in rendered.find(v.Html, tag="vscode-tab-header").widgets
            if "bl-class-tab" in b.class_.split()
        ]

    def section():
        return rendered.find(v.Html, tag="section").widget

    try:
        assert rendered.find(v.Html, tag="h2").widgets == []
        assert rendered.find(v.Html, class_="bl-head bl-region-head").widgets == []
        strip = rendered.find(v.Html, class_="bl-inspector-strip").widget
        tab_list, name, wide = strip.children
        assert tab_list.tag == "vscode-tabs"
        assert (drawn_text(name), name.attributes["title"]) == ("cons.bl", CONS)
        assert rendered.find(v.Html, class_="bl-region-close").widgets == []
        assert rendered.find(v.Html, class_="bl-class-state").widgets == []
        assert [(b.attributes["data-tab"], "bl-active" in b.class_.split()) for b in tabs()] == [
            ("Variables", True),
            ("Parameters", False),
            ("Settings", False),
            ("Methods", False),
        ]
        # the button's accessible name is its hover, with no pressed state
        assert (
            wide.class_, wide.attributes["icon"], wide.attributes["label"],
            wide.attributes.get("aria-pressed"),
        ) == ("bl-region-wide", "window", "Open the Inspector in a wide panel", None)
        tables = rendered.find(ipyvue.VueTemplate).widget
        assert [
            (group["key"], [row["field"] for row in group["rows"]]) for group in tables.groups
        ] == [
            ("arvl/", ["m", "l", "V[<]"]),
            ("dcsn/", ["m_d", "c", "V"]),
            ("cntn/", ["a", "V[>]"]),
        ]
        assert tables.groups[1]["rows"][1] == {
            "identity": "cons:dcsn:c",
            "field": "c",
            "set": "ℝ₊₊",
            "role": "!ctrl",
            "line": 16,
            "declared": None,
            "editable": True,
            "linked": True,
            "describes": [],
        }
        assert tables.role_choices == ["state", "!ctrl", "!vlu", "!aux"]
        # the titles' texts and the roles' hovers (unit L, Task 29; design
        # pass 6 §§3.1 and 3.7)
        assert tables.perch_texts["arvl"] == {
            "sign": "≺",
            "word": "Arrival",
            "hover": "The information set at which the stage begins.",
            "add": "Add variable at arrival",
        }
        assert (tables.role_hovers["!vlu"], tables.role_hovers["!aux"]) == ("Value", "Auxiliary")
        assert tables.completions[:3] == ["Xm", "Xa", "ℝ"]
        assert tables.shortcuts["\\StrictlyPositiveReals"] == "ℝ₊₊"
        assert tables.disabled is False
        assert section().class_ == "bl-classification"
        wide.fire_event("click", {})
        assert app.region_wide.value == "types"
        assert section().class_ == "bl-classification bl-wide"
        assert rendered.find(v.Html, class_="bl-region-close").widgets == []
        rendered.find(v.Html, class_="bl-region-wide").widget.fire_event("click", {})
        assert app.region_wide.value is None
        assert section().class_ == "bl-classification"
        tabs()[1].fire_event("click", {})
        values = rendered.find(ipyvue.VueTemplate).widget
        assert (values.tab, values.file, values.sentence) == (
            "Parameters",
            None,
            "The trellis held by the page has no occurrence of this stage",
        )
        assert [(row["name"], row["detail"], row["value"]) for row in values.rows] == [
            ("ρ", "[1, inf)", "")
        ]
    finally:
        rendered.close()


def test_l_12_a_wide_panel_that_is_not_drawn_leaves_no_ground(open_in_app, scratch_folder):
    open_in_app(scratch_folder)

    def answer(path):
        # the editor's answer to the flush request of a switch or a close
        held = app.buffers.value[path]
        app.on_change({"path": path, "text": held["text"], "revision": held["document_revision"]})

    # the BellmanType panel stands for a stage file alone, and Details for
    # every file
    app.open_file(CONS)
    app.show_wide("types")
    app.open_file(RECIPE_FILE)
    answer(CONS)
    assert (app.open_path.value, app.region_wide.value) == (RECIPE_FILE, None)
    app.open_file(CONS)
    answer(RECIPE_FILE)
    app.show_wide("details")
    app.open_file(RECIPE_FILE)
    answer(CONS)
    assert (app.open_path.value, app.region_wide.value) == (RECIPE_FILE, "details")
    app.open_file(CONS)
    answer(RECIPE_FILE)
    app.show_wide("types")
    app.close_file(RECIPE_FILE)
    app.close_file(CONS)
    answer(CONS)
    assert (app.open_path.value, app.region_wide.value) == (None, None)
    app.show_wide("details")
    app.on_region_folded("types")
    assert app.region_wide.value == "details"
    app.on_region_folded("details")
    assert app.region_wide.value is None


def test_t_a_refusal_is_shown_under_the_table_of_its_own_file(cons, cons_text):
    note = {
        "group": "cntn/",
        "kind": "set",
        "identity": "cons:cntn:V",
        "sentence": "the set of V[>] is empty",
        "refused": True,
        "revision": 1,
        "path": CONS,
        "made": 0.0,
    }
    _, rendered = solara.render(
        app.BellmanTypeRegion(shown_of(cons, cons_text, CONS), CONS, True),
        handle_error=False,
    )
    try:
        app.table_note.value = note
        tables = rendered.find(ipyvue.VueTemplate).widget
        assert tables.refused == {"group": "cntn/", "kind": "set", "identity": "cons:cntn:V"}
        # the sentence of a refused change stands in the list under the error
        # mark, not under the table
        assert tables.note is None
        copy = shown_of(cons, cons_text, "cons_copy.bl")
        rendered.render(app.BellmanTypeRegion(copy, copy.path, True))
        assert rendered.find(ipyvue.VueTemplate).widget.refused is None
    finally:
        rendered.close()


def test_t_a_refusal_is_not_shown_after_another_folder_opens(
    cons, cons_text, tmp_path, open_in_app
):
    (tmp_path / "first").mkdir()
    (tmp_path / "second").mkdir()
    open_in_app(tmp_path / "first")
    app.table_note.value = {
        "group": "cntn/",
        "kind": "set",
        "identity": "cons:cntn:V",
        "sentence": "the set of V[>] is empty",
        "refused": True,
        "revision": 1,
        "path": CONS,
        "made": 0.0,
    }
    app.open_model(tmp_path / "second")
    _, rendered = solara.render(
        app.BellmanTypeRegion(shown_of(cons, cons_text, CONS), CONS, True),
        handle_error=False,
    )
    try:
        tables = rendered.find(ipyvue.VueTemplate).widget
        assert (tables.note, tables.refused) == (None, None)
    finally:
        rendered.close()


def test_another_folder_opened_in_the_tab_clears_the_open_file_s_state_as_a_change_of_file_does(
    tmp_path, open_in_app
):
    (tmp_path / "first").mkdir()
    (tmp_path / "second").mkdir()
    open_in_app(tmp_path / "first")
    app.selected.value = {"nodeId": "policy:Evaluation", "graphId": "backward"}
    app.cursor_block.value, app.cursor_line.value, app.cursor_place.value = "policy", 16, (16, 1)
    app.sheet_open.value = "variables"
    app.switching.value = CONS
    app.open_model(tmp_path / "second")
    cleared = (
        app.selected.value,
        app.cursor_block.value,
        app.cursor_line.value,
        app.cursor_place.value,
        app.sheet_open.value,
        app.switching.value,
    )
    assert cleared == (None,) * 6


def test_r_the_fields_tables_read_the_parse_of_a_refused_text_and_mark_the_row_it_names(
    cons, cons_text
):
    later = cons_text.replace("(a : Xa) : !cntn", "(a : Xa, h : ℝ₊, k : ℝ₊) : !cntn")
    assert changed_lines(cons_text, later) == [16]
    (refusal,) = model.elaborate_buffer(later, CONS).diagnostics
    (listed,) = refusal.related
    assert (refusal.rule, listed.role, listed.file, listed.line) == (
        "output-defined", "listed output", CONS, 16
    )
    parsed = app.parse_text(CONS, later)
    current = shown_of(cons, cons_text, CONS)
    _, rendered = solara.render(
        app.BellmanTypeRegion(current, CONS, True, parsed, (refusal,)),
        handle_error=False,
    )

    def continuation() -> list:
        # each row of the continuation table as the component takes it
        tables = rendered.find(ipyvue.VueTemplate).widget
        (group,) = [group for group in tables.groups if group["key"] == "cntn/"]
        return [
            (row["field"], row["set"], row["role"], row["line"], row["editable"], row["linked"])
            for row in group["rows"]
        ]

    # the construction of cons.bl holds neither h nor k, so their rows link
    # to no box
    rows = [
        ("a", "Xa", "state", 16, True, True),
        ("h", "ℝ₊", "state", 16, True, False),
        ("k", "ℝ₊", "state", 16, True, False),
        ("V[>]", "[-inf, inf)", "!vlu", 20, True, True),
    ]
    try:
        tables = rendered.find(ipyvue.VueTemplate).widget
        assert tables.disabled is False
        assert continuation() == rows
        assert tables.named == {"cons:cntn:h": model.sentence(refusal)}
        rendered.render(app.BellmanTypeRegion(current, CONS, False, parsed, (refusal,)))
        tables = rendered.find(ipyvue.VueTemplate).widget
        assert tables.disabled is True
        assert continuation() == rows
    finally:
        rendered.close()


# --- item 3 of the brief on the trellis view's load time,
# `trellis-load-time.md` §3 ---


def test_trellis_load_item_3_the_window_writes_periods_0_2_into_the_bar_of_a_long_trellis(
    open_in_app, tmp_path, consport_folder
):
    durables = shutil.copytree(
        ROOT / "applications/durables",
        tmp_path / "durables",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    open_in_app(durables)
    # the restriction that stands each time the source is set
    standing = []
    unsubscribe = app.source.subscribe(lambda found: standing.append(app.restriction.value))
    try:
        app.show_source(RECIPE)
        assert standing == [trellis.parse_restriction("periods 0–2")]
        assert app.restriction_text.value == "periods 0–2"
        assert app.restriction.value == trellis.parse_restriction("periods 0–2")
        outcome = app.run_trellis()
        assert outcome.shown.restriction == app.restriction.value
        assert outcome.shown.counts == {"periods": 51, "occurrences": 154, "shown": 10}
        line, _ = app.trellis_status_parts(app.trellis_outcome.value, app.trellis_shown.value)
        assert ("periods 0–2", "restriction") in line
        assert " · shown periods 0–2 of 51 (10 occurrences)" in "".join(text for text, _ in line)
        app.apply_restriction("")
        whole = app.run_trellis()
        assert whole.shown.restriction is None and whole.shown.counts["shown"] == 154
        line, rest = app.trellis_status_parts(app.trellis_outcome.value, app.trellis_shown.value)
        assert " · shown " not in "".join(text for text, _ in line + rest)
        open_in_app(consport_folder)
        app.show_source(recipe.Source("recipe", PORT_CONS_RECIPE))
        assert (app.restriction_text.value, app.restriction.value) == ("", None)
        assert app.run_trellis().shown.counts == {"periods": 6, "occurrences": 18, "shown": 18}
    finally:
        unsubscribe()


def test_trellis_load_item_3_a_short_source_after_a_long_one_opens_whole_with_the_bar_empty(
    open_in_app, pension_folder, consport_folder, cagetti_folder
):
    # a trellis of six periods or fewer opens whole; the pension trellis has
    # fifteen periods, and lesson 05's six
    open_in_app(pension_folder)
    app.show_source(RECIPE)
    assert app.restriction_text.value == "periods 0–2"
    open_in_app(consport_folder)
    app.show_source(recipe.Source("recipe", PORT_CONS_RECIPE))
    assert (app.restriction_text.value, app.restriction.value) == ("", None)
    outcome = app.run_trellis()
    assert outcome.shown.counts == {"periods": 6, "occurrences": 18, "shown": 18}
    line, rest = app.trellis_status_parts(app.trellis_outcome.value, app.trellis_shown.value)
    assert " · shown " not in "".join(text for text, _ in line + rest)
    open_in_app(pension_folder)
    app.show_source(RECIPE)
    assert app.restriction_text.value == "periods 0–2"
    open_in_app(cagetti_folder)
    app.show_source(recipe.Source("trellis", "declaration/trellis.yml"))
    assert (app.restriction_text.value, app.restriction.value) == ("", None)
    assert app.run_trellis().refusal.rule == "trellis-file-shape"


def test_trellis_load_item_3_a_restriction_the_reader_wrote_stays_for_a_short_source(
    open_in_app, pension_folder, consport_folder
):
    open_in_app(pension_folder)
    app.show_source(RECIPE)
    assert app.restriction_text.value == "periods 0–2"
    app.apply_restriction("periods 0–1")
    # lesson 05's trellis has six periods, few enough to open whole
    open_in_app(consport_folder)
    app.show_source(recipe.Source("recipe", PORT_CONS_RECIPE))
    assert app.restriction_text.value == "periods 0–1"
    assert app.restriction.value == trellis.parse_restriction("periods 0–1")


def test_a_link_s_restriction_is_replaced_by_the_next_recipe_s_opening_text(
    open_in_app, scratch_durables
):
    declaration = scratch_durables / "declaration"
    trellis_text = (declaration / "trellis.two-stages.yml").read_text(encoding="utf-8")
    (declaration / "trellis.short.yml").write_text(
        trellis_text.replace("repeat: 50", "repeat: 2"), encoding="utf-8"
    )
    recipe_text = (declaration / "spec.two-stages.yml").read_text(encoding="utf-8")
    (declaration / "spec.short.yml").write_text(
        recipe_text.replace("trellis: trellis.two-stages.yml", "trellis: trellis.short.yml"),
        encoding="utf-8",
    )
    two_stages = recipe.Source("recipe", "declaration/spec.two-stages.yml")
    short = recipe.Source("recipe", "declaration/spec.short.yml")
    open_in_app(scratch_durables)
    # the short recipe has three periods, few enough to open whole
    assert len(recipe.read_source(app.tab_folder.value, short)["periods"]) == 3
    app.show_recipe(RECIPE)
    assert app.restriction_text.value == "periods 0–2"
    app.show_occurrence(RECIPE, (40, "keeper_cons"))
    assert app.restriction_text.value == "periods 40"
    app.show_recipe(two_stages)
    assert app.restriction_text.value == "periods 0–2"
    assert app.restriction.value == trellis.parse_restriction("periods 0–2")
    app.show_period(two_stages, (40, "keeper_cons"))
    assert app.restriction_text.value == "periods 40"
    app.show_recipe(RECIPE)
    assert app.restriction_text.value == "periods 0–2"
    assert app.restriction.value == trellis.parse_restriction("periods 0–2")
    app.open_file(RECIPE.path)
    # the reader's text, which the select's menu applies, a choice or
    # Enter at its foot alike (unit K, K-D17)
    app.apply_restriction("periods 1–2")
    app.show_occurrence(RECIPE, (40, "keeper_cons"))
    assert app.restriction_text.value == "periods 40"
    # a restriction restored is the window's text where it is the recipe's
    # opening text or `periods h` of the place's position, and otherwise the
    # reader's
    app.go_back()
    assert app.restriction_text.value == "periods 1–2"
    app.show_recipe(short)
    assert app.restriction_text.value == "periods 1–2"
    assert app.restriction.value == trellis.parse_restriction("periods 1–2")
    # the opening text, restored by a step back, after the empty text
    # that `all` of the select's menu writes with every key ticked
    app.apply_restriction("")
    app.show_recipe(RECIPE)
    assert app.restriction_text.value == "periods 0–2"
    app.show_occurrence(RECIPE, (40, "keeper_cons"))
    assert app.restriction_text.value == "periods 40"
    app.go_back()
    assert app.restriction_text.value == "periods 0–2"
    app.show_recipe(short)
    assert (app.restriction_text.value, app.restriction.value) == ("", None)
    # the link's text, restored by a step forward
    app.show_recipe(RECIPE)
    assert app.restriction_text.value == "periods 0–2"
    app.show_occurrence(RECIPE, (40, "keeper_cons"))
    app.go_back()
    app.go_forward()
    assert app.restriction_text.value == "periods 40"
    app.show_recipe(short)
    assert (app.restriction_text.value, app.restriction.value) == ("", None)


def test_a_click_in_the_tree_on_the_open_stage_file_keeps_its_position(
    open_in_app, durables_folder
):
    open_in_app(durables_folder)
    app.show_recipe(RECIPE)
    app.open_from_tree(KEEPER_CONS)
    assert (app.open_path.value, app.view_mode.value) == (KEEPER_CONS, "stage")
    app.choose_position((3, "keeper_cons"))
    recorded = app.history.value
    app.open_from_tree(KEEPER_CONS)
    assert (app.head.value, app.view_mode.value) == ((3, "keeper_cons"), "stage")
    assert app.history.value == recorded


# --- change 2 of the same brief, §1: a reading that changes nothing is not
# repeated, at the page's opening as well ---


def test_trellis_load_the_page_opens_the_durables_folder_with_one_reading_of_its_trellis(
    open_in_app, monkeypatch, tmp_path
):
    durables = shutil.copytree(
        ROOT / "applications/durables",
        tmp_path / "durables",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    open_in_app(durables)
    show = trellis.show_trellis
    # each call of the reading, as its source and its restriction
    calls = []
    # the sources of the calls that have not returned
    running = []

    # the stand-in takes every keyword `show_trellis` takes, `initial`
    # among them since unit S, so that the page's call reaches the reading
    # (SE-41)
    def counted(folder, source, restriction=None, previous=None, unsaved=None, initial=False):
        calls.append((source, restriction))
        running.append(source)
        try:
            return show(folder, source, restriction, previous, unsaved, initial=initial)
        finally:
            running.remove(source)

    monkeypatch.setattr(trellis, "show_trellis", counted)
    threads = set(threading.enumerate())
    _, rendered = solara.render(app.Page(), handle_error=False)
    try:
        # the trellis shown, which the task records after the outcome
        wait_until(
            lambda: app.trellis_shown.value is not None and not running,
            120.0,
            "the trellis shown",
        )
        assert calls == [(RECIPE, trellis.parse_restriction("periods 0–2"))]
        assert app.trellis_shown.value.counts == {"periods": 51, "occurrences": 154, "shown": 10}
    finally:
        rendered.close()
        # the threads of the page's tasks and of its watcher end before the
        # test does; Python 3.12 lists a thread that Solara's server started
        # within a kernel context again after its end, as a dummy thread,
        # which is left out
        wait_until(
            lambda: {
                thread
                for thread in threading.enumerate()
                if not isinstance(thread, threading._DummyThread)
            }
            <= threads,
            30.0,
            "the end of the page's threads",
        )


def test_trellis_load_a_short_source_shown_after_durables_is_read_once_and_durables_not_again(
    open_in_app, monkeypatch, tmp_path
):
    durables = shutil.copytree(
        ROOT / "applications/durables",
        tmp_path / "durables",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    declaration = durables / "declaration"
    # the trellis file of two periods: the terminal period and one period of
    # the template before it; and the recipe that reads it
    written = (declaration / "trellis.yml").read_text(encoding="utf-8")
    (declaration / "trellis.short.yml").write_text(
        written.replace("repeat: 50", "repeat: 1"), encoding="utf-8"
    )
    written = (declaration / "spec.yml").read_text(encoding="utf-8")
    (declaration / "spec.short.yml").write_text(
        written.replace("trellis: trellis.yml", "trellis: trellis.short.yml"), encoding="utf-8"
    )
    short = recipe.Source("recipe", "declaration/spec.short.yml")
    open_in_app(durables)
    show = trellis.show_trellis
    # each call of the reading, as its source and its restriction
    calls = []
    # the sources of the calls that have not returned
    running = []

    # the stand-in takes every keyword `show_trellis` takes, `initial`
    # among them since unit S, so that the page's call reaches the reading
    # (SE-41)
    def counted(folder, source, restriction=None, previous=None, unsaved=None, initial=False):
        calls.append((source, restriction))
        running.append(source)
        try:
            return show(folder, source, restriction, previous, unsaved, initial=initial)
        finally:
            running.remove(source)

    monkeypatch.setattr(trellis, "show_trellis", counted)
    threads = set(threading.enumerate())
    _, rendered = solara.render(app.Page(), handle_error=False)
    try:
        wait_until(
            lambda: app.trellis_shown.value is not None and not running,
            120.0,
            "the trellis of declaration/spec.yml shown",
        )
        assert calls == [(RECIPE, trellis.parse_restriction("periods 0–2"))]
        app.show_source(short)
        # the short recipe's trellis shown, which the task records after its
        # call returns, and no call of the reading still running
        wait_until(
            lambda: getattr(app.trellis_shown.value, "source", None) == short and not running,
            120.0,
            "the trellis of the recipe of two periods shown",
        )
        assert calls[1:] == [(short, None)]
        assert app.trellis_shown.value.counts == {"periods": 2, "occurrences": 7, "shown": 7}
    finally:
        rendered.close()
        # the threads of the page's tasks and of its watcher end before the
        # test does; Python 3.12 lists a thread that Solara's server started
        # within a kernel context again after its end, as a dummy thread,
        # which is left out
        wait_until(
            lambda: {
                thread
                for thread in threading.enumerate()
                if not isinstance(thread, threading._DummyThread)
            }
            <= threads,
            30.0,
            "the end of the page's threads",
        )


# --- unit J: the trellis loop reads the tab's unsaved buffers ---

# the trellis of lesson 05 as the tab's source
LESSON = recipe.Source("recipe", PORT_CONS_RECIPE)
# the connector of the trellis file of `emptied_port_cons`, emptied and
# filled
EMPTIED_ENTRY = "    connectors:\n      - {}\n"
FILLED_ENTRY = "    connectors:\n      - {w: m}\n"


def test_the_trellis_task_starts_again_when_an_unsaved_input_changes(open_in_app, tmp_path):
    copy = emptied_port_cons(tmp_path)
    open_in_app(copy)
    app.source.value = LESSON
    app.view_mode.value = "trellis"
    first = app.run_trellis()
    assert app.trellis_outcome.value is first and app.unsaved_inputs() == ()
    # the task's values before the typing, the fourth the unsaved inputs
    before = (app.source.value, app.restriction.value, app.trellis_rebuild.value, ())
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"].replace(EMPTIED_ENTRY, FILLED_ENTRY)
    app.on_change(
        {"path": PORT_CONS, "text": text, "revision": held["document_revision"]}
    )
    path = str((copy / PORT_CONS).resolve())
    revision = app.buffers.value[PORT_CONS]["revision"]
    assert app.unsaved_inputs() == ((path, revision),)
    stale = app.run_trellis(before)
    assert stale.shown is not None and app.trellis_outcome.value is first
    current = app.run_trellis()
    assert app.trellis_outcome.value is current and app.trellis_shown.value is current.shown
    assert "w → m" in join_labels(current.shown.collection, "forward")
    assert current.shown.buffered == {path: revision}
    line, _ = app.trellis_status_parts(current, current.shown)
    assert line[2:5] == [("trellis", "trellis"), (" · ", None), ("unsaved", "unsaved")]
    app.on_save({"path": PORT_CONS, "text": text, "revision": held["document_revision"]})
    assert app.unsaved_texts() == {}
    line, rest = app.trellis_status_parts(current, current.shown)
    assert ("unsaved", "unsaved") not in line + rest


def test_the_watcher_leaves_a_buffered_input_alone(monkeypatch, open_in_app, tmp_path):
    copy = emptied_port_cons(tmp_path)
    open_in_app(copy)
    monkeypatch.setattr(app, "WATCH_SECONDS", 0.05)
    app.source.value = LESSON
    cancel = threading.Event()
    watcher = threading.Thread(target=app.watch, args=(cancel,))
    try:
        app.open_file(PORT_CONS)
        held = app.buffers.value[PORT_CONS]
        text = held["text"].replace(EMPTIED_ENTRY, FILLED_ENTRY)
        app.on_change(
            {"path": PORT_CONS, "text": text, "revision": held["document_revision"]}
        )
        assert app.run_trellis().shown.buffered
        count = app.trellis_rebuild.value
        watcher.start()
        time.sleep(20 * app.WATCH_SECONDS)
        assert app.trellis_rebuild.value == count
        folder = model.open_folder(copy)
        calibration = "declaration/calibration/portfolio.yml"
        found = model.read_file(folder, calibration)
        changed = found.text.replace("β: 0.96", "β: 0.95")
        assert model.save_file(folder, calibration, changed, found.digest).saved
        wait_until(lambda: app.trellis_rebuild.value == count + 1, 10.0, "the count raised")
        time.sleep(10 * app.WATCH_SECONDS)
        assert app.trellis_rebuild.value == count + 1
    finally:
        cancel.set()
        if watcher.is_alive():
            watcher.join()


def test_an_unsaved_stage_file_raises_the_trellis_count_at_no_tick(
    monkeypatch, open_in_app, scratch_consport
):
    open_in_app(scratch_consport)
    monkeypatch.setattr(app, "WATCH_SECONDS", 0.05)
    app.source.value = LESSON
    cancel = threading.Event()
    watcher = threading.Thread(target=app.watch, args=(cancel,))
    try:
        held = app.run_trellis().shown
        app.open_file(SHARED_CONS)
        buffer = app.buffers.value[SHARED_CONS]
        app.on_change(
            {
                "path": SHARED_CONS,
                "text": buffer["text"] + "\n# a comment typed\n",
                "revision": buffer["document_revision"],
            }
        )
        # the trellis's reading never takes a stage file's buffer
        assert app.unsaved_inputs() == ()
        unsaved = app.unsaved_texts()
        assert list(unsaved) == [str((scratch_consport / SHARED_CONS).resolve())]
        assert not trellis.inputs_current(held, trellis.texts_of(unsaved))
        folder = model.open_folder(scratch_consport)
        assert trellis.show_trellis(folder, LESSON, previous=held, unsaved=unsaved).shown is held
        count = app.trellis_rebuild.value
        watcher.start()
        time.sleep(20 * app.WATCH_SECONDS)
        assert app.trellis_rebuild.value == count
    finally:
        cancel.set()
        if watcher.is_alive():
            watcher.join()


def test_the_export_of_a_trellis_records_which_inputs_were_buffers(open_in_app, tmp_path):
    copy = emptied_port_cons(tmp_path)
    open_in_app(copy)
    app.source.value = LESSON
    app.view_mode.value = "trellis"
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"].replace(EMPTIED_ENTRY, FILLED_ENTRY)
    app.on_change(
        {"path": PORT_CONS, "text": text, "revision": held["document_revision"]}
    )
    shown = app.run_trellis().shown
    assert collection_unjoined_ports(shown.collection)
    app.run_export()
    assert app.git_answer.value["refused"] is False
    views = copy / model.EXPORT_FOLDER
    record = json.loads((views / "trellis.export.json").read_text(encoding="utf-8"))
    marked = {entry["path"]: entry for entry in record["source_files"] if "buffer" in entry}
    assert list(marked) == [PORT_CONS] and marked[PORT_CONS]["buffer"] is True
    assert marked[PORT_CONS]["sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    # the export writes the graph JSON with the keyword `unjoined` off
    (graph_name,) = [name for name in record["generated"] if name.endswith(".graph.json")]
    exported = json.loads((views / graph_name).read_text(encoding="utf-8"))
    assert collection_unjoined_ports(exported) == set()


# --- unit J: the editor's answer to an edit ---


def test_on_applied_records_the_editors_answer(cons, cons_text):
    held = {
        "text": cons_text,
        "revision": 1,
        "digest": "",
        "document": cons_text,
        "document_revision": 1,
    }
    change = {"kind": "role", "group": "dcsn/", "identity": "cons:dcsn:m_d", "value": "!ctrl"}
    app.open_path.value = CONS
    app.buffers.value = {CONS: held}
    app.shown.value = shown_of(cons, cons_text, CONS)
    app.on_table_change(change)
    request, buffers = app.edit_request.value, app.buffers.value
    assert request["n"] == 1 and len(request["edits"]) == 1
    # the sentence of what the change wrote waits for the editor's answer
    assert app.table_note.value is None
    app.on_applied({"path": CONS, "revision": 1, "n": 1, "applied": True})
    assert app.edit_answer.value == {"path": CONS, "n": 1, "applied": True}
    note = app.table_note.value
    assert note["sentence"] == "@ !ctrl written to line 12" and not note["refused"]
    assert app.edit_request.value is request
    assert app.buffers.value is buffers
    # an answer to another request leaves the table's note as it stands
    app.on_applied({"path": CONS, "revision": 1, "n": 2, "applied": False})
    assert app.edit_answer.value == {"path": CONS, "n": 2, "applied": False}
    assert app.table_note.value is note


def test_on_applied_records_the_refusal_where_the_editor_refuses_a_table_s_edit(cons, cons_text):
    held = {
        "text": cons_text,
        "revision": 1,
        "digest": "",
        "document": cons_text,
        "document_revision": 1,
    }
    add = {"kind": "add", "group": "dcsn/", "perch": "dcsn", "branch": None, "field": "q"}
    app.open_path.value = CONS
    app.buffers.value = {CONS: held}
    app.shown.value = shown_of(cons, cons_text, CONS)
    app.on_table_change({**add, "set": "ℝ₊", "role": "state"})
    n = app.edit_request.value["n"]
    assert app.table_note.value is None
    # the editor's document is no longer the text the edit was computed
    # against, so it answers false: no write is told, and the refusal stands
    app.on_applied({"path": CONS, "revision": 1, "n": n, "applied": False})
    note = app.table_note.value
    assert (note["sentence"], note["refused"]) == (app.TABLE_TEXT_CHANGED, True)
    assert note["sentence"] == "The text changed. Press + again."
    assert (note["group"], note["kind"], note["path"]) == ("dcsn/", "add", CONS)
    # a later answer of the same counter is no answer to the table
    app.on_applied({"path": CONS, "revision": 1, "n": n, "applied": True})
    assert app.table_note.value is note


@pytest.mark.parametrize(
    "change",
    [
        {"kind": "set", "group": "cntn/", "identity": "cons:cntn:V", "value": "ℝ"},
        {"kind": "role", "group": "dcsn/", "identity": "cons:dcsn:m_d", "value": "!ctrl"},
    ],
    ids=["set", "role"],
)
def test_the_refusal_of_a_set_or_a_role_asks_for_the_entry_again(cons, cons_text, change):
    held = {"text": cons_text, "revision": 1, "digest": "", "document": cons_text,
            "document_revision": 1}
    app.open_path.value = CONS
    app.buffers.value = {CONS: held}
    app.shown.value = shown_of(cons, cons_text, CONS)
    app.on_table_change(change)
    n = app.edit_request.value["n"]
    app.on_applied({"path": CONS, "revision": 1, "n": n, "applied": False})
    # the sentence names the entry that failed, not the press of +
    note = app.table_note.value
    assert (note["sentence"], note["refused"], note["kind"]) == (
        "The text changed. Enter it again.", True, change["kind"])
    assert app.TABLE_ENTRY_CHANGED == "The text changed. Enter it again."


# the addition of q at the decision perch that the editor refuses, its
# text having changed since the buffer was read
REFUSED_ADDITION = {
    "kind": "add", "group": "dcsn/", "perch": "dcsn", "branch": None, "field": "q",
    "set": "ℝ₊", "role": "state",
}


def refused_addition(cons, cons_text):
    """The stage of cons.bl shown with its buffer, and the refusal of
    REFUSED_ADDITION recorded (`on_applied`); answers the stage shown."""
    held = {"text": cons_text, "revision": 1, "digest": "", "document": cons_text,
            "document_revision": 1}
    app.open_path.value = CONS
    app.buffers.value = {CONS: held}
    first = shown_of(cons, cons_text, CONS)
    app.shown.value = first
    app.on_table_change(REFUSED_ADDITION)
    n = app.edit_request.value["n"]
    app.on_applied({"path": CONS, "revision": 1, "n": n, "applied": False})
    return first


def test_the_refusal_of_an_addition_stands_under_its_table_after_a_new_reading_of_the_text(
    cons, cons_text
):
    first = refused_addition(cons, cons_text)
    note = app.table_note.value
    assert (note["sentence"], note["lasting"]) == (app.TABLE_TEXT_CHANGED, True)
    # the page reads the changed text: a new revision of the stage
    later = dataclasses.replace(first, revision=first.revision + 1)
    app.shown.value = later
    assert app._standing_table_note(later) is note
    # the sentence under the group's table, the box `add variable` marked
    _, rendered = solara.render(app.BellmanTypeRegion(later, CONS, True), handle_error=False)
    try:
        tables = rendered.find(ipyvue.VueTemplate).widget
        assert (tables.note, tables.refused) == (
            {"group": "dcsn/", "sentence": app.TABLE_TEXT_CHANGED, "kind": "add",
             "n": note["n"], "refused": True},
            {"group": "dcsn/", "kind": "add", "identity": None},
        )
    finally:
        rendered.close()
    # an edit the editor did not take is no fault of the model: it is not
    # listed under the error mark
    assert app.TABLE_TEXT_CHANGED not in [each.sentence for each in app.standing_refusals()]


def test_the_refusal_of_an_addition_ends_at_the_next_action_of_its_table(cons, cons_text):
    refused_addition(cons, cons_text)
    note = app.table_note.value
    # a change of another group's entries leaves it; a change of the
    # entries of its own group's box ends it
    app.on_table_change({"kind": "entry", "group": "cntn/"})
    assert app.table_note.value is note
    app.on_table_change({"kind": "entry", "group": "dcsn/"})
    assert app.table_note.value is None
    # a new press of + ends it as well
    refused_addition(cons, cons_text)
    assert app.table_note.value["lasting"]
    app.on_table_change(REFUSED_ADDITION)
    assert app.table_note.value is None


# --- unit J: the seven steps of a gesture ---

# the drag within `periods[2]` from `port`'s `m_next` to `cons`'s `m`, and
# the drag from `disc`'s `a` in `periods[3]` to `port`'s `k` in `periods[2]`,
# the period after it in time, each port `(h, key, field)`
WITHIN = ((2, "port", "w"), (2, "cons", "m"))
BETWEEN = ((3, "disc", "a"), (2, "port", "k"))
# the status line of each drag on lesson 05's emptied trellis file (brief §5)
WITHIN_NOTE = (
    "trellis.port-cons.yml, periods[0].connectors[0]: {w: m} written, flat, periods 0–5"
)
BETWEEN_NOTE = (
    "trellis.port-cons.yml, inter_connectors[0]: disc.a: k written, entry, periods 0–5"
)
# the inter-period mapping of that trellis file, emptied and filled by the
# drag between periods, which names the writing stage, since `cons` and
# `disc` both continue to a field `a`
EMPTIED_MAPPING = "inter_connectors:\n  - {}\n"
FILLED_MAPPING = "inter_connectors:\n  - {disc.a: k}\n"
# the sentences "An old graph" and "An edit not applied" of brief §5 at that
# file, and the line of its connector `- {}`
OLD_GRAPH = (
    "trellis.port-cons.yml: nothing was written. The graph was drawn from an earlier text. "
    "Drag again in the graph now drawn."
)
NOT_APPLIED = (
    "trellis.port-cons.yml, periods[0].connectors[0]: nothing was written. The text changed "
    "after the drag read it. Drag again."
)
CONNECTOR_LINE = 10
# another input of lesson 05's trellis, read from disk: the calibration file
CALIBRATION = "declaration/calibration/portfolio.yml"


def test_a_gesture_waits_for_the_editors_text_and_for_its_answer(open_in_app, tmp_path):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"]
    typed = text.replace(EMPTIED_ENTRY, FILLED_ENTRY)
    flushes, before = app.flush_request.value, app.edit_request.value
    app.on_connected(connected_event(shown, app.tab_folder.value, *WITHIN))
    assert app.flush_request.value == flushes + 1
    assert app.edit_request.value is before
    editor = {"path": PORT_CONS, "text": text, "revision": held["document_revision"]}
    app.on_change(editor)
    request = app.edit_request.value
    edit = trellis.restoring_edit(typed, text)
    assert request == {"edits": [edit], "expected": text, "n": request["n"]}
    assert applied(text, [model.Replacement(**edit)]) == typed
    assert app.gesture_note.value is None and app.gesture_made.value is None
    assert app.buffers.value[PORT_CONS]["text"] == text
    answer = {"path": PORT_CONS, "revision": held["document_revision"], "n": request["n"]}
    app.on_applied({**answer, "applied": True})
    assert app.gesture_note.value["sentence"] == WITHIN_NOTE
    assert app.gesture_made.value == {"path": PORT_CONS, "before": text, "after": typed}
    assert app.gesturing.value is None and app.unsaved_texts() == {}
    app.on_change({**editor, "text": typed})
    path = str((copy / PORT_CONS).resolve())
    assert trellis.texts_of(app.unsaved_texts()) == {path: typed}
    assert (copy / PORT_CONS).read_text(encoding="utf-8") == text


def test_a_gesture_with_no_file_open_edits_the_buffer_at_once(open_in_app, tmp_path):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    assert app.open_path.value is None
    text = (copy / PORT_CONS).read_text(encoding="utf-8")
    typed = text.replace(EMPTIED_ENTRY, FILLED_ENTRY)
    flushes, before = app.flush_request.value, app.edit_request.value
    app.on_connected(connected_event(shown, app.tab_folder.value, *WITHIN))
    assert app.flush_request.value == flushes and app.edit_request.value is before
    held = app.buffers.value[PORT_CONS]
    on_disk = model.read_file(app.tab_folder.value, PORT_CONS)
    assert (held["text"], held["digest"]) == (typed, on_disk.digest)
    path = str((copy / PORT_CONS).resolve())
    assert trellis.texts_of(app.unsaved_texts()) == {path: typed}
    assert app.gesture_note.value["sentence"] == WITHIN_NOTE
    assert app.gesture_made.value == {"path": PORT_CONS, "before": text, "after": typed}
    assert app.gesturing.value is None
    assert (copy / PORT_CONS).read_text(encoding="utf-8") == text


def test_a_closed_destination_is_edited_only_after_the_open_document_is_confirmed(
    open_in_app, tmp_path
):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    app.open_file(SHARED_CONS)
    stage = app.buffers.value[SHARED_CONS]
    text = (copy / PORT_CONS).read_text(encoding="utf-8")
    typed = text.replace(EMPTIED_ENTRY, FILLED_ENTRY)
    app.on_connected(connected_event(shown, app.tab_folder.value, *WITHIN))
    app.on_change(
        {"path": SHARED_CONS, "text": stage["text"], "revision": stage["document_revision"]}
    )
    request = app.edit_request.value
    assert request == {"edits": [], "expected": stage["text"], "n": request["n"]}
    assert PORT_CONS not in app.buffers.value and app.gesture_note.value is None
    answer = {"path": SHARED_CONS, "revision": stage["document_revision"], "n": request["n"]}
    app.on_applied({**answer, "applied": True})
    path = str((copy / PORT_CONS).resolve())
    assert app.buffers.value[PORT_CONS]["text"] == typed
    assert trellis.texts_of(app.unsaved_texts()) == {path: typed}
    assert app.gesture_note.value["sentence"] == WITHIN_NOTE
    assert app.gesture_made.value == {"path": PORT_CONS, "before": text, "after": typed}
    assert (copy / PORT_CONS).read_text(encoding="utf-8") == text


def test_typing_seen_only_at_the_flush_prevents_the_insertion(open_in_app, tmp_path):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    before = app.edit_request.value
    app.on_connected(connected_event(shown, app.tab_folder.value, *WITHIN))
    typed = held["text"].replace("repeat: 6", "repeat: 5")
    app.on_change({"path": PORT_CONS, "text": typed, "revision": held["document_revision"]})
    assert app.edit_request.value is before
    assert app.gesturing.value is None and app.gesture_note.value is None
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert (OLD_GRAPH, PORT_CONS, None) in listed


def test_an_input_changed_while_the_query_runs_prevents_the_insertion(
    monkeypatch, open_in_app, tmp_path
):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    query, answers = trellis.connector_edit, []

    def changing(held, event, texts):
        # the real query's answer, then another input's buffer changed
        answers.append(query(held, event, texts))
        found = model.read_file(app.tab_folder.value, CALIBRATION)
        assert "β: 0.96" in found.text
        changed = {
            "text": found.text.replace("β: 0.96", "β: 0.95"),
            "revision": 1,
            "digest": found.digest,
            "document": found.text,
            "document_revision": 0,
        }
        app.buffers.value = {**app.buffers.value, CALIBRATION: changed}
        return answers[-1]

    monkeypatch.setattr(trellis, "connector_edit", changing)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    before = app.edit_request.value
    app.on_connected(connected_event(shown, app.tab_folder.value, *WITHIN))
    editor = {"path": PORT_CONS, "text": held["text"], "revision": held["document_revision"]}
    app.on_change(editor)
    (answer,) = answers
    assert answer.edits and answer.sentence is None
    assert app.edit_request.value is before
    assert app.gesturing.value is None and app.gesture_note.value is None
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert (OLD_GRAPH, PORT_CONS, None) in listed


def test_an_edit_the_editor_refuses_is_reported_as_not_written(open_in_app, tmp_path):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"]
    app.on_connected(connected_event(shown, app.tab_folder.value, *WITHIN))
    app.on_change({"path": PORT_CONS, "text": text, "revision": held["document_revision"]})
    request = app.edit_request.value
    assert len(request["edits"]) == 1
    answer = {"path": PORT_CONS, "revision": held["document_revision"], "n": request["n"]}
    app.on_applied({**answer, "applied": False})
    assert app.gesture_note.value is None and app.gesture_made.value is None
    assert app.gesturing.value is None
    assert app.buffers.value[PORT_CONS]["text"] == text
    assert text.split("\n")[CONNECTOR_LINE - 1] == "      - {}"
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert (NOT_APPLIED, PORT_CONS, CONNECTOR_LINE) in listed


def test_j_a_second_gesture_withdraws_the_one_waiting(open_in_app, tmp_path):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"]
    folder, flushes = app.tab_folder.value, app.flush_request.value
    app.on_connected(connected_event(shown, folder, *WITHIN))
    app.on_connected(connected_event(shown, folder, *BETWEEN))
    assert app.flush_request.value == flushes + 2
    app.on_change({"path": PORT_CONS, "text": text, "revision": held["document_revision"]})
    request = app.edit_request.value
    typed = text.replace(EMPTIED_MAPPING, FILLED_MAPPING)
    assert request["edits"] == [trellis.restoring_edit(typed, text)]
    assert EMPTIED_ENTRY in typed
    answer = {"path": PORT_CONS, "revision": held["document_revision"], "n": request["n"]}
    app.on_applied({**answer, "applied": True})
    assert app.gesture_note.value["sentence"] == BETWEEN_NOTE
    assert app.gesture_made.value == {"path": PORT_CONS, "before": text, "after": typed}


def test_a_change_of_source_graph_or_restriction_withdraws_a_gesture(open_in_app, tmp_path):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"]
    event = connected_event(shown, app.tab_folder.value, *WITHIN)
    editor = {"path": PORT_CONS, "text": text, "revision": held["document_revision"]}

    def read_again():
        # the trellis file's buffer changed and read by the trellis's task
        buffer = app.buffers.value[PORT_CONS]
        changed = {**buffer, "text": text + "# a comment\n"}
        changed["revision"] = buffer["revision"] + 1
        app.buffers.value = {**app.buffers.value, PORT_CONS: changed}
        assert app.run_trellis().shown.number != shown.number

    def stage_from_the_tree():
        # the stage's view of the file opened from the tree, the forward
        # graph kept; the editor's change event completes the switch
        app.open_from_tree(SHARED_CONS)
        assert (app.view_mode.value, app.graph.value) == ("stage", "forward")

    def stage_from_the_header():
        # the stage's view of the open stage file by the switch's
        # `stage` (unit K, K-D20), the forward graph kept
        assert app.open_path.value == SHARED_CONS
        app.choose_stage()
        assert (app.view_mode.value, app.graph.value) == ("stage", "forward")

    def trellis_again():
        # the forward trellis graph shown again by the switch's `trellis`
        app.choose_trellis()
        assert (app.view_mode.value, app.graph.value) == ("trellis", "forward")

    # the stage's forward graph has the id of the forward trellis graph,
    # `forward`, so the last two changes leave the graph's id as it was
    for change, undo in (
        (lambda: app.switch_graph("backward"), lambda: app.switch_graph("forward")),
        (lambda: app.apply_restriction("periods 0–2"), lambda: app.apply_restriction("")),
        (read_again, lambda: None),
        (stage_from_the_tree, trellis_again),
        (stage_from_the_header, trellis_again),
    ):
        before = app.edit_request.value
        app.on_connected(event)
        assert app.gesturing.value is not None
        change()
        assert app.gesturing.value is None
        app.on_change(editor)
        assert app.edit_request.value is before
        assert app.gesture_note.value is None and app.gesture_refusal.value is None
        undo()
    app.on_connected(event)
    app.gesture_note.value = {"sentence": WITHIN_NOTE, "made": 0.0}
    refused = {"sentence": OLD_GRAPH, "file": PORT_CONS, "line": None, "made": 0.0}
    app.gesture_refusal.value = refused
    app.gesture_made.value = {"path": PORT_CONS, "before": text, "after": text}
    app.show_source(recipe.Source("trellis", "declaration/trellis.port-cons-vfi.yml"))
    assert app.gesturing.value is None
    assert app.gesture_note.value is None and app.gesture_refusal.value is None
    assert app.gesture_made.value is None


# the two connectors the answers.yml of the gestures' copy requires: the
# trellis file's connector and its inter-period mapping, each emptied
REQUIRED = [(PORT_CONS, "periods[0].connectors[0]"), (PORT_CONS, "inter_connectors[0]")]


@pytest.mark.parametrize("opened", [PORT_CONS, SHARED_CONS, None])
def test_the_checklist_no_longer_counts_a_connector_a_gesture_typed(open_in_app, tmp_path, opened):
    copy, shown = gesture_trellis(open_in_app, tmp_path)
    with_required_connectors(copy, REQUIRED)
    app.refresh_folder()
    assert [(entry.file, entry.address) for entry in app.checklist.value] == REQUIRED
    text = (copy / PORT_CONS).read_text(encoding="utf-8")
    if opened is not None:
        app.open_file(opened)
        held = app.buffers.value[opened]
        editor = {"path": opened, "text": held["text"], "revision": held["document_revision"]}
    app.on_connected(connected_event(shown, app.tab_folder.value, *WITHIN))
    if opened is not None:
        app.on_change(editor)
        n = app.edit_request.value["n"]
        assert len(app.checklist.value) == 2
        app.on_applied(
            {"path": opened, "revision": editor["revision"], "n": n, "applied": True}
        )
    if opened == PORT_CONS:
        assert len(app.checklist.value) == 2
        app.on_change({**editor, "text": text.replace(EMPTIED_ENTRY, FILLED_ENTRY)})
    assert app.gesture_note.value["sentence"] == WITHIN_NOTE
    assert [(entry.file, entry.address) for entry in app.checklist.value] == REQUIRED[1:]
    assert (copy / PORT_CONS).read_text(encoding="utf-8") == text


def test_a_reload_of_the_file_s_text_on_disk_reads_the_checklist_again(open_in_app, tmp_path):
    copy = with_required_connectors(emptied_port_cons(tmp_path), REQUIRED)
    open_in_app(copy)
    assert [(entry.file, entry.address) for entry in app.checklist.value] == REQUIRED
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    typed = held["text"].replace(EMPTIED_ENTRY, FILLED_ENTRY)
    app.on_change({"path": PORT_CONS, "text": typed, "revision": held["document_revision"]})
    assert [(entry.file, entry.address) for entry in app.checklist.value] == REQUIRED[1:]
    found = model.read_file(app.tab_folder.value, PORT_CONS)
    app.conflict.value = {
        "reason": "the file changed on disk",
        "disk_text": found.text,
        "disk_digest": found.digest,
        "buffer_text": typed,
        "made": 0.0,
    }
    app.choose_reload()
    assert app.conflict.value is None
    assert app.buffers.value[PORT_CONS]["text"] == found.text
    assert [(entry.file, entry.address) for entry in app.checklist.value] == REQUIRED


def test_j_a_gesture_of_several_files_edits_the_open_document_last(repository, open_in_app):
    work, _ = repository
    created = creation.create_trellis(work, "lifecycle-demo", list(DEMO_STAGES), "demo_period", 6)
    recipe_file, period = RECIPE_FILE, "declaration/period.yml"
    open_in_app(created.folder)
    app.source.value = None
    app.open_file(recipe_file)
    held = app.buffers.value[recipe_file]
    text = held["text"]
    editor = {"path": recipe_file, "text": text, "revision": held["document_revision"]}
    answer = {"path": recipe_file, "revision": held["document_revision"]}
    before = file_bytes(created.folder)
    app.open_form("add stage")
    app.submit_add_stage(NOPORT_ID, "noport", creation.PERIOD)
    for case in ("pressed again", "source changed", "refused", "written"):
        app.on_change(editor)
        confirm = app.edit_request.value
        assert confirm == {"edits": [], "expected": text, "n": confirm["n"]}
        assert period not in app.buffers.value and file_bytes(created.folder) == before
        app.on_applied({**answer, "n": confirm["n"], "applied": True})
        own = app.edit_request.value
        assert own["n"] != confirm["n"] and own["expected"] == text
        new = applied(text, [model.Replacement(**edit) for edit in own["edits"]])
        row = creation.recipe_row("noport", ("stages/noport/methods.bl",))
        assert new == text + f"  noport: {row}\n"
        assert "  - noport\n" in app.buffers.value[period]["text"]
        assert sorted(set(file_bytes(created.folder)) - set(before)) == [
            "declaration/settings/noport.yml",
            "declaration/stages/noport/methods.bl",
            "declaration/stages/noport/noport.bl",
        ]
        assert app.gesture_note.value is None and app.form_open.value == "add stage"
        if case == "pressed again":
            # the button pressed again before the editor answers
            app.submit_add_stage(NOPORT_ID, "noport", creation.PERIOD)
            assert app.gesturing.value["step"] == "flushed"
        elif case == "source changed":
            # the recipe's trellis shown before the editor answers
            app.show_source(RECIPE)
            assert app.gesturing.value is None
        else:
            app.on_applied({**answer, "n": own["n"], "applied": case == "written"})
        if case == "written":
            break
        # nothing stands written
        assert not {period, creation.ANSWERS} & set(app.buffers.value)
        assert file_bytes(created.folder) == before
        assert not (created.folder / "declaration/stages/noport").exists()
        if case == "pressed again":
            # the editor's answer to the last request of the press replaced
            app.on_applied({**answer, "n": own["n"], "applied": False})
            assert app.gesturing.value["step"] == "flushed" and app.form_error.value == ""
        elif case == "source changed":
            clear_trellis_state()
            app.submit_add_stage(NOPORT_ID, "noport", creation.PERIOD)
        else:
            # the recipe's edit refused
            assert app.form_error.value == (
                f"{recipe_file}: nothing was written. The text changed after the form read "
                    "it. Press the button again."
            )
            assert (app.form_open.value, app.gesturing.value) == ("add stage", None)
            app.submit_add_stage(NOPORT_ID, "noport", creation.PERIOD)
    # the last time: the recipe's edit applied, and the form closed
    assert (app.form_open.value, app.form_error.value, app.gesturing.value) == (None, "", None)
    assert app.gesture_note.value["sentence"] == (
        "period.yml, stages: noport written, periods 0–5; new: stages/noport/noport.bl, "
            "settings/noport.yml, stages/noport/methods.bl"
    )
    assert {period, creation.ANSWERS} <= set(app.buffers.value)


# the status line of the removal of the join within `periods[2]` of lesson
# 05 (amendment 02, ruling 13)
REMOVED_NOTE = "trellis.port-cons.yml, periods[0].connectors[0]: {w: m} removed, periods 0–5"


def test_j_the_rename_form_waits_where_the_stage_file_also_declares_the_variable(
    open_in_app, scratch_consport
):
    open_in_app(scratch_consport)
    source = recipe.Source("recipe", CONS_PORT_RECIPE)
    shown = trellis.show_trellis(app.tab_folder.value, source).shown
    app.trellis_shown.value = shown
    wires = {(wire["from"], wire["to"]): wire for wire in trellis.join_wires(shown)}
    # disc.bl declares a[>] at its continuation apart from its arrival a
    wire = wires["periods[2]/cons", "periods[2]/disc"]
    _, rendered = solara.render(app.JoinDetails(wire), handle_error=False)
    try:
        button = rendered.find(v.Html, class_="bl-join-rename-button").widget
        assert (button.attributes.get("aria-disabled"), button.attributes["title"]) == (
            "true",
            "disc.bl also declares a apart from the arrival variable",
        )
    finally:
        rendered.close()


def test_j_a_join_removed_from_details_goes_through_the_editor_and_opens_at_its_line(
    open_in_app, tmp_path
):
    copy, shown = gesture_trellis(open_in_app, tmp_path, applications_copy)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"]
    removed = text.replace(FILLED_ENTRY, EMPTIED_ENTRY)
    folder = app.tab_folder.value
    (wire,) = [
        wire
        for wire in trellis.join_wires(shown)
        if (wire["from"], wire["to"]) == ("periods[2]/port", "periods[2]/cons")
    ]
    reading = trellis.reading_record(folder, shown)
    app.selected.value = {"nodeId": "periods[2]/cons___group___", "graphId": "forward"}
    app.on_join_chosen({"reading": reading, "join": wire})
    assert app.chosen_join.value == {"reading": reading, "join": wire}
    assert app.selected.value is None
    flushes, before = app.flush_request.value, app.edit_request.value
    app.remove_join()
    assert app.gesturing.value["kind"] == "removed"
    assert app.gesturing.value["event"] == {
        "reading": reading,
        "join": {name: wire[name] for name in app.JOIN_IDS},
    }
    assert app.flush_request.value == flushes + 1 and app.edit_request.value is before
    editor = {"path": PORT_CONS, "text": text, "revision": held["document_revision"]}
    app.on_change(editor)
    request = app.edit_request.value
    assert request == {
        "edits": [trellis.restoring_edit(removed, text)],
        "expected": text,
        "n": request["n"],
    }
    assert app.gesture_note.value is None and app.buffers.value[PORT_CONS]["text"] == text
    answer = {"path": PORT_CONS, "revision": held["document_revision"], "n": request["n"]}
    app.on_applied({**answer, "applied": True})
    assert app.gesture_note.value["sentence"] == REMOVED_NOTE
    assert app.gesture_made.value == {"path": PORT_CONS, "before": text, "after": removed}
    assert app.open_path.value == PORT_CONS
    goto = app.goto_request.value
    # the selection covers `- {}`, the item left on the connector's line
    line = {
        "line": CONNECTOR_LINE,
        "column": 7,
        "end_line": CONNECTOR_LINE,
        "end_column": 11,
        "focus": False,
    }
    assert goto == {**line, "n": goto["n"]}
    app.on_join_chosen({"reading": reading, "join": None})
    assert app.chosen_join.value is None
    app.on_join_chosen({"reading": reading, "join": wire})
    app.switch_graph("backward")
    assert app.chosen_join.value is None
    assert (copy / PORT_CONS).read_text(encoding="utf-8") == text


# the sentences "An old graph" and "An edit not applied" of brief §5 for the
# removal of the join within `periods[2]` of lesson 05, which is no drag:
# the reader removes the join again (unit J's plan, Task 17)
OLD_GRAPH_REMOVAL = (
    "trellis.port-cons.yml: nothing was written. The graph was drawn from an earlier text. "
    "Remove the join again in the graph now drawn."
)
NOT_APPLIED_REMOVAL = (
    "trellis.port-cons.yml, periods[0].connectors[0]: nothing was written. The text changed "
    "after the removal read it. Remove the join again."
)
# the join wire within `periods[2]` of lesson 05, by its two stage
# occurrences
WITHIN_JOIN = ("periods[2]/port", "periods[2]/cons")


def test_j_a_removal_that_writes_nothing_asks_for_the_join_to_be_removed_again(
    open_in_app, tmp_path
):
    copy, shown = gesture_trellis(open_in_app, tmp_path, applications_copy)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    text = held["text"]
    remove_chosen_join(shown, *WITHIN_JOIN)
    app.on_change({"path": PORT_CONS, "text": text, "revision": held["document_revision"]})
    request = app.edit_request.value
    assert len(request["edits"]) == 1
    answer = {"path": PORT_CONS, "revision": held["document_revision"], "n": request["n"]}
    app.on_applied({**answer, "applied": False})
    assert app.gesture_note.value is None and app.gesturing.value is None
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert (NOT_APPLIED_REMOVAL, PORT_CONS, CONNECTOR_LINE) in listed

    before = app.edit_request.value
    remove_chosen_join(shown, *WITHIN_JOIN)
    typed = text.replace("repeat: 6", "repeat: 5")
    app.on_change({"path": PORT_CONS, "text": typed, "revision": held["document_revision"]})
    assert app.edit_request.value is before
    assert app.gesturing.value is None and app.gesture_note.value is None
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert (OLD_GRAPH_REMOVAL, PORT_CONS, None) in listed
    assert (copy / PORT_CONS).read_text(encoding="utf-8") == text


def test_j_an_input_changed_while_a_removal_is_queried_asks_for_it_again(
    monkeypatch, open_in_app, tmp_path
):
    copy, shown = gesture_trellis(open_in_app, tmp_path, applications_copy)
    query, answers = trellis.removal_edit, []

    def changing(held, event, texts):
        # the real query's answer, then another input's buffer changed
        answers.append(query(held, event, texts))
        found = model.read_file(app.tab_folder.value, CALIBRATION)
        assert "β: 0.96" in found.text
        changed = {
            "text": found.text.replace("β: 0.96", "β: 0.95"),
            "revision": 1,
            "digest": found.digest,
            "document": found.text,
            "document_revision": 0,
        }
        app.buffers.value = {**app.buffers.value, CALIBRATION: changed}
        return answers[-1]

    monkeypatch.setattr(trellis, "removal_edit", changing)
    app.open_file(PORT_CONS)
    held = app.buffers.value[PORT_CONS]
    before = app.edit_request.value
    remove_chosen_join(shown, *WITHIN_JOIN)
    editor = {"path": PORT_CONS, "text": held["text"], "revision": held["document_revision"]}
    app.on_change(editor)
    (answer,) = answers
    assert answer.edits and answer.sentence is None
    assert app.edit_request.value is before
    assert app.gesturing.value is None and app.gesture_note.value is None
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert (OLD_GRAPH_REMOVAL, PORT_CONS, None) in listed


def test_r_one_tab_stands_per_buffer_in_the_order_opened():
    opened = (PORT_CONS, RECIPE_FILE, CONS)
    buffer = {"text": "", "revision": 1, "digest": None, "document": "", "document_revision": 1}
    app.buffers.value = {path: dict(buffer) for path in opened}
    app.open_path.value = RECIPE_FILE
    flushes = app.flush_request.value
    _, rendered = solara.render(app.Tabs({PORT_CONS, CONS}), handle_error=False)
    try:
        found = [
            widget
            for widget in rendered.find(v.Html, tag="button").widgets
            if "bl-tab" in widget.class_.split()
        ]
        assert [tab.attributes["data-path"] for tab in found] == list(opened)
        assert [tab.attributes["title"] for tab in found] == list(opened)
        assert ["bl-active" in tab.class_.split() for tab in found] == [False, True, False]
        assert [tab.attributes.get("aria-current") for tab in found] == [None, "true", None]
        texts = [[drawn_text(part) for part in tab.children] for tab in found]
        assert texts == [
            ["trellis.port-cons.yml", "unsaved"],
            ["spec.yml"],
            ["cons.bl", "unsaved"],
        ]
        name = rendered.find(v.Html, class_="bl-file-name").widget
        assert (name.children, name.attributes["data-path"]) == (["spec.yml"], RECIPE_FILE)
        marks = rendered.find(v.Html, class_="codicon codicon-circle-filled bl-modified").widgets
        assert marks == [found[0].children[1], found[2].children[1]]
        found[2].fire_event("click", {})
        assert (app.switching.value, app.flush_request.value) == (CONS, flushes + 1)
    finally:
        rendered.close()


def test_r_the_status_line_prints_place_file_stage_state_and_digest(cons, cons_text):
    digest = hashlib.sha256(cons_text.encode("utf-8")).hexdigest()
    current = dataclasses.replace(shown_of(cons, cons_text, CONS), digest=digest)
    constructed = app.Outcome(
        path=CONS,
        revision=1,
        state="constructed",
        counts={},
        seconds=0.1,
        digests={"text": digest, "methods": "f" * 64},
        version="bound",
        refusals=[],
        stale=False,
        note=None,
    )

    def drawn(result, shown, place) -> tuple[str, str, dict]:
        # the text of each of the two groups of the line, and the square
        # and the state's term, each by its class
        _, rendered = solara.render(
            rv.Html(tag="div", children=app.status_summary(result, shown, place)),
            handle_error=False,
        )
        try:
            texts = [
                "".join(drawn_text(group) for group in rendered.find(v.Html, class_=name).widgets)
                for name in ("bl-status-where", "bl-status-loop")
            ]
            # the square is the Codicon of the state (design pass 8 §6)
            squares = [
                f"codicon codicon-{glyph} bl-status-square"
                for glyph in ("pass-filled", "circle-large-outline")
            ]
            parts = {
                name: [
                    widget
                    for classes in alternatives
                    for widget in rendered.find(v.Html, class_=classes).widgets
                ]
                for name, alternatives in (
                    ("square", squares),
                    ("state", ["bl-term bl-status-state"]),
                )
            }
            return texts[0], texts[1], parts
        finally:
            rendered.close()

    where, loop, parts = drawn(constructed, current, (8, 12))
    assert where == "8:12 · cons.bl · stage cons"
    assert loop == f"constructed {digest[:7]} · 0 refused · indent 4 · BellmanSym"
    assert [square.attributes["data-state"] for square in parts["square"]] == ["constructed"]
    # the Codicon `pass-filled`, drawn in mint (design pass 8 §6)
    assert "codicon-pass-filled" in parts["square"][0].class_.split()
    sentence = "The language's check, not a verification of the economics."
    assert app.TERMS["constructed"] == sentence
    (state,) = parts["state"]
    assert state.children == ["constructed"]
    described = ("title", "tabindex", "aria-description")
    assert {key: state.attributes.get(key) for key in described} == {
        "title": sentence,
        "tabindex": "0",
        "aria-description": sentence,
    }
    # a method word begins with `!`, so the line prints no method
    assert "!" not in where + loop

    bound = dataclasses.replace(current, occurrence="periods[0] / cons")
    assert drawn(constructed, bound, (8, 12))[0] == "8:12 · cons.bl · periods[0] / cons"

    refused_text = edited(cons_text, 18, "    a = m_d - - c")
    elaboration = model.elaborate_buffer(refused_text, CONS)
    (diagnostic,) = elaboration.diagnostics
    refused = app.Outcome(
        path=CONS,
        revision=2,
        state=model.loop_state(elaboration),
        counts={},
        seconds=0.1,
        digests={"text": elaboration.digest},
        version=None,
        refusals=[diagnostic],
        stale=True,
        note=None,
    )
    where, loop, parts = drawn(refused, current, (18, 17))
    assert where == "18:17 · cons.bl · stage cons"
    assert loop == f"not parsed {elaboration.digest[:7]} · 1 refused · indent 4 · BellmanSym"
    assert elaboration.digest[:7] != digest[:7]
    assert [square.attributes["data-state"] for square in parts["square"]] == ["not parsed"]
    assert "codicon-circle-large-outline" in parts["square"][0].class_.split()
    assert diagnostic.message not in where + loop

    text = dataclasses.replace(
        constructed, path=RECIPE_FILE, state=None, digests={}, version=None, note="a text file"
    )
    assert drawn(text, None, None)[:2] == ("spec.yml", "indent 4")
    assert drawn(None, current, (8, 12))[:2] == ("", "")


def test_r_a_tab_closes_its_saved_buffer_and_never_an_unsaved_one(open_in_app, scratch_consport):
    open_in_app(scratch_consport)
    first, second, third = (
        "declaration/calibration/portfolio.yml",
        "declaration/stages/cons/methods.bl",
        "declaration/stages/cons/methods.vfi.bl",
    )

    def answer(path, text=None):
        # the editor's answer to a flush request, with the document it holds
        held = app.buffers.value[path]
        app.on_change(
            {
                "path": path,
                "text": held["text"] if text is None else text,
                "revision": held["document_revision"],
            }
        )

    app.open_from_tree(first)
    app.open_from_tree(second)
    answer(first)
    app.open_from_tree(third)
    answer(second)
    assert (list(app.buffers.value), app.open_path.value) == ([first, second, third], third)
    app.results.value = {
        path: {"outcome": None, "shown": None, "revision": 1, "rebind": None}
        for path in (first, second, third)
    }
    saved = app.buffers.value[first]
    app.buffers.value = {**app.buffers.value, first: {**saved, "text": saved["text"] + "#\n"}}
    _, rendered = solara.render(app.Tabs(app._dirty_paths()), handle_error=False)
    try:
        closes = [
            widget
            for widget in rendered.find(v.Html, tag="vscode-toolbar-button").widgets
            if "bl-tab-close" in widget.class_.split()
        ]
        assert [widget.attributes["icon"] for widget in closes] == ["close"] * 3
        assert [
            (
                widget.attributes["label"],
                widget.attributes["title"],
                widget.attributes.get("aria-disabled"),
            )
            for widget in closes
        ] == [
            ("Close portfolio.yml", "Save the file first.", "true"),
            ("Close methods.bl", "Close", None),
            ("Close methods.vfi.bl", "Close", None),
        ]
        closes[0].fire_event("click", {})
        assert list(app.buffers.value) == [first, second, third]
        closes[1].fire_event("click", {})
    finally:
        rendered.close()
    assert (list(app.buffers.value), list(app.results.value)) == ([first, third], [first, third])
    assert app.open_path.value == third
    app.buffers.value = {**app.buffers.value, first: saved}

    # a step back reads the closed file from the disk
    (scratch_consport / second).write_text("changed: 1\n", encoding="utf-8")
    app.go_back()
    answer(third)
    assert app.open_path.value == second
    assert app.buffers.value[second]["text"] == "changed: 1\n"

    # the open file: typing within the pause keeps it, the saved text
    # closes it and opens the tab to its left
    flushes = app.flush_request.value
    app.close_file(second)
    assert (app.closing.value, app.flush_request.value) == (second, flushes + 1)
    answer(second, "changed: 2\n")
    assert (app.open_path.value, app.closing.value) == (second, None)
    assert app._dirty_paths() == {second}
    answer(second, "changed: 1\n")
    app.close_file(second)
    answer(second)
    assert (list(app.buffers.value), app.open_path.value) == ([first, third], third)

    # the first tab opens the tab to its right; the last leaves none open
    app.open_file(first)
    answer(third)
    app.close_file(first)
    answer(first)
    assert (list(app.buffers.value), app.open_path.value) == ([third], third)
    app.close_file(third)
    answer(third)
    assert (app.buffers.value, app.open_path.value) == ({}, None)


def test_r_the_commands_of_goto_anything_follow_the_folder(
    open_in_app, scratch_folder, monkeypatch
):
    open_in_app(scratch_folder)
    calls = []
    can_add = creation.can_add

    def counted(folder) -> bool:
        calls.append(folder)
        return can_add(folder)

    monkeypatch.setattr(creation, "can_add", counted)
    monkeypatch.setattr(app, "MATSYA_OFF", False)
    notebook = scratch_folder / creation.notebook_file(scratch_folder)
    assert not notebook.exists()

    def words() -> list[str]:
        before = len(calls)
        commands = app.goto_commands()
        assert len(calls) == before + 1
        for command in commands:
            assert command == {
                "prefix": ">",
                "kind": "command",
                "text": command["text"],
                "address": "",
                "command": command["text"],
            }
        return [command["text"] for command in commands]

    # no file open: Types and Notes are disabled, and so are their commands
    app.open_path.value, app.source.value, app.hide_types.value = None, None, False
    assert words() == [
        "fold folder",
        "fold Matsya",
        "high contrast",
        "new trellis",
        "new variant",
        "add stage",
        "add period",
    ]
    app.open_path.value = CONS
    app.hide_types.value = True
    monkeypatch.setattr(app, "MATSYA_OFF", True)
    app.source.value = RECIPE
    assert words() == [
        "save",
        "show types",
        "show notes",
        "fold folder",
        "high contrast",
        "notebook",
        "new trellis",
        "new variant",
        "add stage",
        "add period",
    ]

    # a command offered runs as its control does
    saves, contrasts = app.save_request.value, app.contrast_request.value
    app.run_command("save")
    app.run_command("show types")
    app.run_command("show notes")
    app.run_command("fold folder")
    app.run_command("high contrast")
    assert app.save_request.value == saves + 1
    assert (app.hide_types.value, app.show_notes.value) == (False, True)
    assert "hide notes" in words()
    app.run_command("hide notes")
    assert app.show_notes.value is False
    assert app.fold_request.value["region"] == "folder"
    assert app.contrast_request.value == contrasts + 1
    for word in ("new trellis", "new variant", "add stage", "add period"):
        app.run_command(word)
        assert app.form_open.value == word
        app.close_form()
    app.run_command("notebook")
    assert notebook.is_file()
    assert "notebook" not in words()

    # a command not offered does nothing
    folds = app.fold_request.value
    app.run_command("fold Matsya")
    app.run_command("show types")
    assert (app.fold_request.value, app.hide_types.value) == (folds, False)
    monkeypatch.setattr(creation, "can_add", lambda folder: False)
    app.run_command("add stage")
    assert app.form_open.value is None


def test_r_each_term_carries_one_sentence_on_hover():
    assert app.TERMS["kind"] == (
        "the kind of the box: its operator in a builders graph, or block or variable in an "
        "initial diagram"
    )
    assert app.TERMS["period"] == (
        "stages joined by their variables, at one position in the trellis"
    )
    # no hover of a term holds a word the terminology retires, and none is
    # garbled
    assert (app.TERMS["box"], app.TERMS["card"]) == (
        "one primitive operator, drawn as one box of the graph",
        "copies the printed card of this piece",
    )
    assert app.TERMS["loop"] == "the seconds the last reading took, from the text to the graph"
    assert app.HEADER_SELECT_HOVERS["graph"] == "The operator graph or the initial diagram"
    assert app.POSITIONS_HOVER == "Bind this file at another of its positions in the recipe"
    assert [
        word
        for word, definition in app.TERMS.items()
        if ";" in definition or ". " in definition.rstrip(".")
    ] == []


def test_r_the_hovers_name_each_panel_as_it_is_shown_and_count_in_the_singular():
    def titles(element) -> list:
        # each button's hover, where its accessible name is the same words
        _, rendered = solara.render(element, handle_error=False)
        try:
            found = rendered.find(v.Html, tag="vscode-toolbar-button").widgets
            return [
                widget.attributes["title"]
                for widget in found
                if widget.attributes["label"] == widget.attributes["title"]
            ]
        finally:
            rendered.close()

    # the internal ids of the panels, types, details and recipe, are never
    # printed
    assert titles(app.WideButton("types")) == ["Open the Inspector in a wide panel"]
    assert titles(app.WideButton("recipe")) == ["Open the Inspector in a wide panel"]
    app.region_wide.value = "types"
    assert titles(app.WideButton("types")) == ["Return the Inspector to its column"]
    assert titles(app.WideButton("details")) + titles(app.CloseButton("details")) == [
        "Open Details in a wide panel",
        "Close Details",
    ]
    # one period is counted in the singular, several in the plural
    words = [app.periods_word(runs) for runs in ("0", "0–2", "0, 2")]
    assert words == ["period", "periods", "periods"]
    counted = (app._counted(1, "period"), app._counted(3, "occurrence"))
    assert counted == ("1 period", "3 occurrences")
    assert app.remove_from_periods_words("3") == "Remove from period 3"
    # a trellis's legend prints each name of a role once, in the order
    # first met
    nodes = [
        {
            "label": label,
            "attrs": [{"key": "kind", "value": "field"}, {"key": "role", "value": role}],
        }
        for label, role in (("m_d∼", "state"), ("a∼", "state"), ("m_d∼", "state"), ("V≻", "value"))
    ]
    assert [entry.text for entry in app._legend_roles({"nodes": nodes})] == [
        "state  m_d∼, a∼",
        "value  V≻",
    ]


# --- unit K, Task 13: what the page says while a text is refused, and the
# one list of what the model lacks ---

# An edit of cons.bl that the construction refuses, the name `q` standing in
# no scope, and the line of cons.bl that declares the parameter ρ, which the
# calibration file of the portfolio model values.
REFUSED_EDIT = ("    m_d = m\n", "    m_d = q\n")
RHO_LINE = 6
# the period file of the portfolio model, relative to its folder
PERIOD_FILE = "declaration/period.yml"


def _rewrite(path, old: str, new: str) -> None:
    """Writes the file `path` with its one occurrence of `old` replaced by
    `new`."""
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


def _within(widget) -> list:
    """The widget `widget` and every widget among its children, at every
    depth, in the order drawn."""
    found = [widget]
    for child in getattr(widget, "children", None) or []:
        if not isinstance(child, str):
            found += _within(child)
    return found


def _details(result, current) -> tuple:
    """Details as `app.Panel` draws it for the loop's outcome `result` and
    the stage shown `current`, with the legend of `current`'s backward
    graph: the classes of the children of its body; every class of an
    element within it; the files named by each element of the body that
    carries a file and a line; and the texts of the legend's title."""
    collection = current.collection if current is not None else None
    legend = app.Legend(collection, "backward", None)
    _, rendered = solara.render(app.Panel(result, current, legend), handle_error=False)
    try:
        body = rendered.find(v.Html, class_="bl-panel-body").widget
        classes = [child.class_ for child in body.children]
        drawn = _within(body)
        within = {name for widget in drawn for name in (widget.class_ or "").split()}
        files = {
            widget.attributes["data-path"]
            for widget in drawn
            if {"data-path", "data-line"} <= set(getattr(widget, "attributes", None) or {})
        }
        names = [
            drawn_text(w)
            # the legend's name line holds the name in Code small and the
            # version's states after it (the fix wave Q3b of unit Q, item 19)
            for w in rendered.find(v.Html, class_="bl-legend-name").widgets
        ]
        return classes, within, files, names
    finally:
        rendered.close()


def test_k_details_of_a_refused_text_describe_its_file_s_last_construction_alone(
    open_in_app, scratch_folder
):
    open_in_app(scratch_folder)
    app.source.value = RECIPE
    app.open_file(CONS)
    app.run_loop()
    drawn = app.shown.value
    held = app.buffers.value[CONS]
    cursor = {
        "path": CONS,
        "revision": held["document_revision"],
        "line": RHO_LINE,
        "column": 1,
    }
    app.on_cursor(cursor)
    _, within, files, names = _details(app._result_of(CONS), drawn)
    assert {"bl-name-calibration", "bl-cursor-details"} <= within
    assert files == {"declaration/calibration/portfolio.yml"}
    assert names[0].split()[0] == "cons"
    assert held["text"].count(REFUSED_EDIT[0]) == 1
    refused_text = held["text"].replace(*REFUSED_EDIT)
    app.on_change({"path": CONS, "text": refused_text, "revision": held["document_revision"]})
    app.run_loop()
    result = app._result_of(CONS)
    assert result.stale and app.shown.value is drawn
    app.on_cursor(cursor)
    assert app.cursor_block.value is None
    classes, within, files, names = _details(result, drawn)
    assert classes[0] == "bl-refusal bl-code-small" and classes[-1] == "bl-legend-details"
    assert not {"bl-name", "bl-name-calibration", "bl-cursor-details"} & within
    assert files == set() and names[0].split()[0] == "cons"
    port_text = (scratch_folder / PORT).read_text(encoding="utf-8")
    port = elaborate_text(port_text, PORT)
    other = dataclasses.replace(
        shown_of(port, port_text, PORT), collection=model.collection(port)
    )
    for current in (other, None):
        classes, _, files, names = _details(result, current)
        assert (classes, files, names) == (["bl-refusal bl-code-small"], set(), [])


def test_details_lists_the_boxes_of_the_cursor_s_block_in_the_builders_the_graph_shows(
    open_in_app, demonstration_folder
):
    open_in_app(demonstration_folder)
    app.source.value = recipe.Source("recipe", PORT_CONS_RECIPE)
    app.graph.value = "backward"
    app.open_file(CONS)
    app.run_loop()
    current = app.shown.value
    declared = model.nodes_of_block(current.declared, "backward", "policy")
    operative = model.nodes_of_block(current.collection, "backward", "policy")
    assert declared and operative and set(declared) != set(operative)
    held = app.buffers.value[CONS]
    line = app._spans_of_the_text(current)["policy"].line
    app.on_cursor(
        {"path": CONS, "revision": held["document_revision"], "line": line, "column": 1}
    )
    _, rendered = solara.render(app.Panel(app._result_of(CONS), current), handle_error=False)
    try:

        def listed():
            boxes = rendered.find(v.Html, class_="bl-block-nodes bl-code-small").widget
            return [item.attributes["data-node"] for item in boxes.children]

        assert listed() == declared
        app.toggle_builders()
        assert listed() == operative
    finally:
        rendered.close()


def test_k_the_list_under_the_error_mark_holds_the_notes_of_the_last_reading_alone(
    open_in_app, scratch_folder
):
    methods = scratch_folder / "declaration/stages/cons/methods.bl"
    written = methods.read_text(encoding="utf-8")
    # an addition's first line names the stage it adds to, so the methods
    # step refuses this addition of cons under `metadata-mismatch`
    _rewrite(methods, "@methods: cons\n", "@methods: port\n")
    open_in_app(scratch_folder)
    app.source.value = RECIPE

    def listed() -> list[str]:
        # the sentences of the list under the error mark
        return [each.sentence for each in app.standing_refusals()]

    app.open_file(CONS)
    app.run_loop()
    notes = [app.folder_relative(note) for note in app.shown.value.notes]
    assert any("'port'" in note for note in notes)
    assert set(notes) <= set(listed())
    outcome = app.run_trellis()
    binding = outcome.shown.binding
    assert binding.bound == ("calibrate",) and tuple(binding.failed) == ("methodize",)
    failure = binding.failed["methodize"]
    assert (failure.operation, failure.rule) == ("methodize", "metadata-mismatch")
    refused = app.folder_relative(model.sentence(failure))
    assert refused in listed()
    (line,) = [each for each in app.standing_refusals() if each.sentence == refused]
    assert line.occurrences == tuple((h, "cons") for h in range(6))
    sentence = "declaration/spec.yml does not read: a refusal of a later reading"
    refusal = model.Diagnostic(None, None, None, None, None, sentence, None, None, None)
    app.trellis_outcome.value = trellis.TrellisOutcome(
        None, refusal, None, 0.0, {}, made=time.monotonic()
    )
    assert sentence in listed()
    (line,) = [each for each in app.standing_refusals() if each.sentence == refused]
    assert line.occurrences == ((0, "cons"),)
    methods.write_text(written, encoding="utf-8")
    assert not set(notes) & set(listed())


def test_k_a_save_clears_the_note_of_the_last_gesture(open_in_app, scratch_folder):
    open_in_app(scratch_folder)
    note = "period.yml, connectors[0]: {m_next: m} written, flat, periods 0–5"
    app.open_file(PERIOD_FILE)
    held = app.buffers.value[PERIOD_FILE]
    app.gesture_note.value = {"sentence": note, "made": time.monotonic()}
    text = held["text"] + "# a comment typed after the drag\n"
    event = {"path": PERIOD_FILE, "text": text, "revision": held["document_revision"]}
    app.on_change(event)
    assert app.gesture_note.value["sentence"] == note
    on_disk = scratch_folder / PERIOD_FILE
    on_disk.write_text(held["text"] + "# written by another program\n", encoding="utf-8")
    app.on_save(event)
    assert app.conflict.value is not None and app.gesture_note.value["sentence"] == note
    app.choose_overwrite()
    app.on_save(event)
    assert app.conflict.value is None and app.gesture_note.value is None
    assert on_disk.read_text(encoding="utf-8") == text


def test_k_problems_keep_unjoined_fields_and_entries_to_check_and_no_slot(open_in_app, tmp_path):
    from workbench_support import composition_folder

    path = composition_folder(tmp_path / "open-model", repeat=2)
    (path / creation.ANSWERS).write_text("required:\n  connectors:\n    - {file: period.yml, address: 'connectors[0]'}\n")
    open_in_app(path)
    app.source.value = recipe.Source("trellis", "trellis.yml")
    outcome = app.run_trellis()
    items = app.lacking_items(app.checklist.value, outcome, outcome.shown, app.tab_folder.value)
    assert any(item.kind == "unjoined" for item in items)
    assert [(item.file, item.line) for item in items if item.kind == "check"] == [("period.yml", 5)]
    app.errors_open.value = False
    _, rendered = solara.render(app.ErrorMark(), handle_error=False)
    try:
        assert rendered.find(v.Html, class_="bl-problem-group bl-problem-check").widget.attributes["data-count"] == "1"
        button = rendered.find(v.Html, tag="button", class_="bl-error-mark").widget
        assert button.attributes["aria-expanded"] == "false"
        button.fire_event("click", {})
        assert rendered.find(v.Html, tag="button", class_="bl-error-mark bl-active").widget.attributes["aria-expanded"] == "true"
    finally:
        rendered.close()


def test_k_a_problem_source_follows_an_unsaved_edit(open_in_app, tmp_path):
    from workbench_support import composition_folder

    path = composition_folder(tmp_path / "unsaved-model", repeat=2)
    open_in_app(path)
    app.source.value = recipe.Source("trellis", "trellis.yml")
    outcome = app.run_trellis()
    app.errors_open.value = True
    _, rendered = solara.render(app.ErrorMark(), handle_error=False)
    try:
        def lines():
            return {item.attributes["data-line"] for item in rendered.find(
                v.Html, class_="bl-row bl-checklist-unjoined").widgets}
        assert lines() == {"5"}
        app.open_file("period.yml")
        held = app.buffers.value["period.yml"]
        app.on_change({"path": "period.yml", "text": "# source comment\n"+held["text"],
                       "revision": held["document_revision"]})
        assert app.trellis_outcome.value is outcome
        assert lines() == {"6"}
    finally:
        rendered.close()


def test_k_the_slots_line_reads_each_slot_once_with_the_lists_it_stands_in(tmp_path):
    folder = written_from_the_forms(tmp_path / "demo")
    path = folder / RECIPE_FILE
    _rewrite(
        path,
        "calibration: {all: [$cons_calibration]}",
        'calibration: {all: [$cons_calibration], "0-2": [$cons_calibration, $late]}',
    )
    opened = model.open_folder(folder)
    rows = recipe.table(opened, RECIPE, recipe.read_source(opened, RECIPE), 0)
    found = recipe.slots(rows)
    # the calibration and the settings of each row are slots, a methods list
    # naming additions and no slot (decision S7-F3)
    assert [slot.keyword for slot in found] == [
        "port_calibration",
        "port_settings",
        "cons_calibration",
        "late",
        "cons_settings",
        "disc_calibration",
        "disc_settings",
    ]
    assert found[2] == recipe.Slot(
        "cons_calibration", ("cons · calibration", "cons · calibration · 0-2")
    )
    assert found[3] == recipe.Slot("late", ("cons · calibration · 0-2",))
    keywords = {slot.keyword: {} for slot in found}
    assert load_recipe(folder / "declaration", "spec.yml", **keywords)["periods"]
    source = recipe.Source("recipe", PORT_CONS_RECIPE)
    cons_port = model.open_folder(ROOT / "applications/cons-port")
    syntactic = recipe.read_source(cons_port, source)
    assert recipe.slots(recipe.table(cons_port, source, syntactic, 0)) == []


# --- unit K, Task 14: the texts the page composes ---

# The period file's line that lists the discount stage, which the recipe
# still names once it is removed; and the package's refusal of the trellis
# that follows, with each path printed from the folder (K-D11): the trellis
# file's absolute path stands twice in the package's sentence.
DISC_LISTED = "  - disc\n"
NO_PERIOD_HOLDS_DISC = (
    "the recipe names the stage 'disc', which no period of declaration/trellis.yml holds\n"
    "'disc' in a period template of declaration/trellis.yml, or no entry for it in the recipe"
)
# the line of cons.bl whose first name, at column 5 after the indentation,
# is the decision state m_d
M_D_PLACE = (13, 5)


def test_k_a_sentence_prints_each_absolute_path_from_the_folder_and_nothing_else(model_folder):
    folder = model.open_folder(model_folder)
    root = folder.root
    cases = {
        f"stage 'disc', parameter 'β' (address '{root}/declaration/stages/disc/disc.bl:7'): the"
        " calibration source supplies no value for it": (
            "stage 'disc', parameter 'β' (address 'declaration/stages/disc/disc.bl:7'): the"
            " calibration source supplies no value for it"
        ),
        f"which no period of {root}/declaration/trellis.yml holds": (
            "which no period of declaration/trellis.yml holds"
        ),
        f"the folder {root} holds no recipe": f"the folder {root.name} holds no recipe",
        # a full stop or a colon after the folder's path ends the sentence or
        # the clause
        f"no recipe stands in {root}.": f"no recipe stands in {root.name}.",
        f"in {root}: no recipe": f"in {root.name}: no recipe",
        f"read {root.parent}/notes.md first.": "read ../notes.md first.",
        "𝑑𝑢𝑖𝑛𝑣(x) := x^(-1/ρ) and c^(1-ρ)/(1-ρ)": "𝑑𝑢𝑖𝑛𝑣(x) := x^(-1/ρ) and c^(1-ρ)/(1-ρ)",
        "served at http://localhost:8765/static/assets": (
            "served at http://localhost:8765/static/assets"
        ),
        "no file /no/such/folder/spec.yml": "no file /no/such/folder/spec.yml",
    }
    assert {sentence: trellis.relative_sentence(folder, sentence) for sentence in cases} == cases


def test_k_the_list_under_the_error_mark_prints_the_package_s_sentence_with_paths_from_the_folder(
    open_in_app, scratch_folder
):
    _rewrite(scratch_folder / PERIOD_FILE, DISC_LISTED, "")
    open_in_app(scratch_folder)
    app.source.value = RECIPE
    root = str(app.tab_folder.value.root)
    outcome = app.run_trellis()
    message = model.sentence(outcome.refusal)
    assert message.count(f"{root}/") == 2
    assert message.replace(f"{root}/", "") == NO_PERIOD_HOLDS_DISC
    app.open_file(CONS)
    app.run_loop()
    assert app.shown.value.notes == [message]
    listed = [each.sentence for each in app.standing_refusals()]
    # the policy header of cons.bl lists `V[>]` alone, which its line reads, so the
    # recipe's sentence stands alone (the header lost the marginal field `dV[>]`
    # that no line read)
    assert listed == [NO_PERIOD_HOLDS_DISC]
    hover = app.editor_record(outcome.refusal)["message"]
    assert hover == NO_PERIOD_HOLDS_DISC
    assert not [sentence for sentence in [*listed, hover] if root in sentence]


def test_k_the_name_under_the_cursor_stands_as_written_above_the_block_s_record(
    open_in_app, scratch_folder
):
    open_in_app(scratch_folder)
    app.source.value = RECIPE
    app.open_file(CONS)
    app.run_loop()
    drawn = app.shown.value
    held = app.buffers.value[CONS]
    line, column = M_D_PLACE
    revision = held["document_revision"]
    app.on_cursor({"path": CONS, "revision": revision, "line": line, "column": column})
    legend = app.Legend(drawn.collection, "backward", None)
    _, rendered = solara.render(
        app.Panel(app._result_of(CONS), drawn, legend), handle_error=False
    )
    try:
        name = rendered.find(v.Html, class_="bl-block-label bl-name").widget
        assert [getattr(part, "children", part) for part in name.children] == [
            ["name"],
            " m_d",
        ]
        body = rendered.find(v.Html, class_="bl-panel-body").widget
        holding = [
            {cls for widget in _within(child) for cls in (widget.class_ or "").split()}
            for child in body.children
        ]
        named = next(index for index, found in enumerate(holding) if "bl-name" in found)
        folded = next(
            index for index, found in enumerate(holding) if "bl-cursor-details" in found
        )
        assert named < folded and "bl-block-record" in holding[folded]
    finally:
        rendered.close()


# --- unit L, Task 5: the note and the selection after `+` ---


def test_l_the_note_and_the_selection_after_add_follow_the_declaration(cons, cons_text):
    lines = cons_text.split("\n")
    # the three lines of arvl_to_dcsn (12 to 14) and of dcsn_to_cntn (16 to
    # 18), written in the reverse order
    swapped = "\n".join(lines[:11] + lines[15:18] + lines[14:15] + lines[11:14] + lines[18:])
    assert swapped.split("\n")[11].startswith("[id=dcsn_to_cntn,")
    assert swapped.split("\n")[15].startswith("[id=arvl_to_dcsn,")
    add = {"kind": "add", "group": "dcsn/", "perch": "dcsn", "branch": None, "field": "q"}
    state = {**add, "set": "ℝ₊", "role": "state"}

    def asked(stage, text: str, change: dict) -> tuple:
        # the edits, the note and the editor's move one change asks for
        held = {
            "text": text,
            "revision": 1,
            "digest": "",
            "document": text,
            "document_revision": 1,
        }
        app.buffers.value = {CONS: held}
        app.shown.value = shown_of(stage, text, CONS)
        app.on_table_change(change)
        app.on_applied({"path": CONS, "n": app.edit_request.value["n"], "applied": True})
        edits = [(edit["line"], edit["text"]) for edit in app.edit_request.value["edits"]]
        goto = {key: value for key, value in app.goto_request.value.items() if key != "n"}
        return edits, app.table_note.value["sentence"], goto

    app.open_path.value = CONS
    assert asked(cons, cons_text, state) == (
        [(12, ", q : ℝ₊"), (16, ", q")],
        "q : ℝ₊ written to line 12 and listed on dcsn_to_cntn",
        {"line": 12, "column": 1, "end_line": 12, "end_column": None, "focus": True},
    )
    reversed_stage = elaborate_text(swapped, CONS)
    assert asked(reversed_stage, swapped, state) == (
        [(12, ", q"), (16, ", q : ℝ₊")],
        "q : ℝ₊ written to line 16 and listed on dcsn_to_cntn",
        {"line": 16, "column": 1, "end_line": 16, "end_column": None, "focus": True},
    )
    # a control is declared on the inputs of dcsn_to_cntn, where a state is
    # only listed, so its edit has no listing
    control = {**add, "field": "k", "set": "ℝ₊", "role": "!ctrl"}
    assert asked(reversed_stage, swapped, control) == (
        [(12, ", k : ℝ₊ @ !ctrl")],
        "k : ℝ₊ @ !ctrl written to line 12",
        {"line": 12, "column": 1, "end_line": 12, "end_column": None, "focus": True},
    )


# The Codicon of each control of the graph column and Matsya's column that
# Python draws (design pass 8 §3; unit M, Task 7), by the control's name in
# `icons.CODICONS`.
TASK_7_CODICONS = {
    "perch overlays": "layers",
    "fold matsya": "close",
    "ask matsya": "send",
}


def test_m_7_lucide_leaves_and_the_graph_column_and_matsya_draw_codicons():
    assert not any(hasattr(icons, name) for name in ("GLYPHS", "icon", "mask", "STROKE"))
    assert "--bl-icon-" not in app.BRAND_CSS and not hasattr(app, "PANEL_ICONS")
    assert {name: icons.CODICONS[name] for name in TASK_7_CODICONS} == TASK_7_CODICONS
    for name in TASK_7_CODICONS.values():
        drawn = icons.codicon(name)
        assert drawn.kwargs["tag"] == "i"
        assert drawn.kwargs["class_"] == f"codicon codicon-{name}"
        assert drawn.kwargs["attributes"] == {"aria-hidden": "true"}


# The icon of each toggle of the main bar by its fold (design pass 10 §3;
# N-D10, keeping AAS's M-D18): its Codicon and the glyph the browser
# typesets, None where it has none.
TOGGLE_ICONS = {
    "folder": ("files", None),
    "inspector": ("layout-panel", None),
    "details": (None, "⟦·⟧"),
    "matsya": ("comment", "Υ"),
}


def test_n_1_the_main_bar_draws_the_mark_the_history_the_path_and_the_four_toggles(
    open_in_app, scratch_folder
):
    retired = ("Rail", "RailButton", "RAIL", "Breadcrumb", "OccurrenceLine")
    assert not any(hasattr(app, name) for name in retired)
    assert not any(hasattr(icons, name) for name in ("RAIL_ICONS", "rail_icon"))
    assert not {"hide types", "show types"} & set(icons.CODICONS)
    # the path's parts are parted by the Codicon `chevron-right` since design
    # pass 13 §3 (C4), where unit N had drawn no glyph between them
    assert icons.CODICONS["path separator"] == "chevron-right"
    assert icons.TOGGLE_ICONS == TOGGLE_ICONS
    assert app.PANEL_NAMES == {
        "folder": "Files",
        "inspector": "Inspector",
        "details": "Details",
        "matsya": "Matsya",
    }
    assert app.PANEL_FOLDS == {"recipe": "inspector", "types": "inspector", "details": "details"}
    for fold, (name, glyph) in icons.TOGGLE_ICONS.items():
        drawn = icons.toggle_icon(fold)
        assert (drawn.kwargs["tag"], drawn.kwargs["class_"]) == ("span", "bl-toggle-icon")
        assert drawn.kwargs["attributes"] == {"aria-hidden": "true"}
        parts = [
            (child.kwargs["tag"], child.kwargs["class_"], child.kwargs["attributes"])
            for child in drawn.kwargs["children"]
        ]
        assert parts == [
            *([("i", f"codicon codicon-{name}", {"aria-hidden": "true"})] if name else []),
            *([("span", "bl-toggle-glyph", {"data-glyph": glyph})] if glyph else []),
        ], fold
    open_in_app(scratch_folder)
    _, rendered = solara.render(app.MainBar(None), handle_error=False)
    try:
        (bar,) = rendered.find(v.Html, tag="nav", class_="bl-main-bar").widgets
        assert [child.class_ for child in bar.children] == [
            "bl-main-start",
            "bl-main-path",
            "bl-main-end",
        ]
        (mark,) = rendered.find(v.Html, class_="bl-mark").widgets
        assert mark.attributes["href"] == app.WORKBENCH_PAGE
        assert mark.children[0].attributes["src"].endswith("/static/assets/brand/favicon.svg")
        for control in ("back", "forward"):
            (button,) = rendered.find(v.Html, class_=f"bl-{control}").widgets
            assert button.attributes["title"] == control.capitalize()
            assert button.attributes["aria-disabled"] == "true"
        # the path in Label, the page's own face (design pass 13 §3; C4)
        (path,) = rendered.find(v.Html, class_="bl-crumbs").widgets
        assert path.attributes["title"] == drawn_text(path)
        buttons = rendered.find(v.Html, class_="bl-fold bl-toggle").widgets
        assert [button.attributes["data-fold"] for button in buttons] == list(TOGGLE_ICONS)
        # the toggles at the end of the bar on which their panels open (design pass 14 §10)
        assert (app.LEFT_PANELS, app.RIGHT_PANELS) == (("folder", "inspector"), ("details", "matsya"))
        start, _, end = bar.children
        assert [child.attributes.get("data-fold") for child in start.children if "bl-fold" in (child.class_ or "")] == ["folder", "inspector"]
        assert [child.attributes.get("data-fold") for child in end.children if "bl-fold" in (child.class_ or "")] == ["details", "matsya"]
        assert end.children[0].class_ == "bl-goto-button"
        for button in buttons:
            name = app.PANEL_NAMES[button.attributes["data-fold"]]
            assert button.attributes["aria-label"] == name
            if button.attributes["data-fold"] != "inspector":
                assert button.attributes["title"] == name
                assert "aria-disabled" not in button.attributes
            (icon,) = button.children
            assert icon.class_ == "bl-toggle-icon"
    finally:
        rendered.close()


def test_n_1_the_page_draws_no_rail_and_no_running_head_and_one_main_bar(
    open_in_app, scratch_folder
):
    open_in_app(scratch_folder)
    regions = [
        app.MainBar(None),
        app.FolderRegion(set()),
        app.FileRegion(None, None, set()),
        app.ViewRegion(None, None),
    ]
    for region in regions:
        _, rendered = solara.render(region, handle_error=False)
        try:
            classes = {
                name
                for widget in rendered.find(v.Html).widgets
                for name in (widget.class_ or "").split()
            }
            gone = {"bl-rail", "bl-rail-button", "bl-title", "bl-recipe-head", "bl-breadcrumb"}
            assert not classes & gone, classes & gone
            assert "bl-view-bar" not in classes
        finally:
            rendered.close()
    _, rendered = solara.render(app.MainBar(None), handle_error=False)
    try:
        assert len(rendered.find(v.Html, tag="nav", class_="bl-main-bar").widgets) == 1
    finally:
        rendered.close()
    _, rendered = solara.render(app.ViewRegion(None, None), handle_error=False)
    try:
        bar = rendered.find(v.Html, class_="bl-bar bl-graph-bar").widget
        tools, problems = bar.children
        assert tools.class_ == "bl-graph-tools"
        assert drawn_text(tools.children[0]) == "Semantic graph"
        assert problems.class_ == "bl-errors"
    finally:
        rendered.close()


def toggles_of_the_tab_row():
    """The toggles Types and Notes of the tab row over the file open, each as
    `(disabled, hover, pressed)`; clicks both toggles."""
    _, rendered = solara.render(app.FileRegion(None, None, set()), handle_error=False)
    try:
        toggles = rendered.find(v.Html, class_="bl-tab-actions").widget.children[:2]
        found = [
            tuple(each.attributes.get(key) for key in ("aria-disabled", "title", "aria-pressed"))
            for each in toggles
        ]
        for each in toggles:
            each.fire_event("click", {})
        return found
    finally:
        rendered.close()


def test_n_1_types_and_notes_wait_with_their_reason_over_a_file_that_holds_no_notes(
    open_in_app, scratch_folder
):
    open_in_app(scratch_folder)
    # over the recipe, which holds no notes, Types and Notes wait, with the
    # reason as their hover and no pressed state, and their commands of Go
    # to are neither offered nor run
    app.open_path.value = RECIPE_FILE
    assert toggles_of_the_tab_row() == [("true", app.NO_NOTES_FILE, None)] * 2
    assert app.NO_NOTES_FILE == "No stage or methods file is open"
    assert (app.hide_types.value, app.show_notes.value) == (False, False)
    words = [command["text"] for command in app.goto_commands()]
    assert not {"hide types", "show notes"} & set(words), words
    app.run_command("show notes")
    assert app.show_notes.value is False
    # over a methods file, whose notes and types the editor draws, both act
    app.open_path.value = "declaration/stages/cons/methods.bl"
    assert toggles_of_the_tab_row() == [
        (None, app.TYPES_TOGGLE[1], "true"),
        (None, app.NOTES_TOGGLE[1], "false"),
    ]
    assert (app.hide_types.value, app.show_notes.value) == (True, True)
    assert {"show types", "hide notes"} <= {each["text"] for each in app.goto_commands()}


def test_n_1_the_toggles_types_and_notes_say_what_the_editor_draws_of_the_stage_file(
    open_in_app, scratch_folder
):
    open_in_app(scratch_folder)
    app.open_path.value = CONS
    _, rendered = solara.render(app.FileRegion(None, None, set()), handle_error=False)
    try:
        actions = rendered.find(v.Html, class_="bl-tab-actions").widget
        types, notes = actions.children[:2]
        assert (drawn_text(types), types.attributes["aria-pressed"]) == ("Types", "true")
        assert types.attributes["title"] == (
            "Show or hide all but the names in the headers, labels and annotations of the open "
            "file"
        )
        assert (drawn_text(notes), notes.attributes["aria-pressed"]) == ("Notes", "false")
        assert "aria-disabled" not in types.attributes and "aria-disabled" not in notes.attributes
        assert notes.attributes["title"] == "Show or hide the notes in the open file"
        types.fire_event("click", {})
        assert app.hide_types.value is True
        assert actions.children[0].attributes["aria-pressed"] == "false"
        notes.fire_event("click", {})
        assert app.show_notes.value is True
        assert actions.children[1].attributes["aria-pressed"] == "true"
    finally:
        rendered.close()


def test_l_23_a_form_draws_its_head_its_refusal_under_its_field_and_its_foot(
    open_in_app, scratch_folder
):
    open_in_app(scratch_folder)
    root = app.tab_folder.value.root
    app.open_form("new stage")
    app.form_error.value = f"{root / 'declaration/stages/cons'}/ exists"
    _, rendered = solara.render(app.NewStageForm(), handle_error=False)
    try:
        (head,) = rendered.find(v.Html, class_="bl-head bl-form-head").widgets
        icon, heading, close = head.children
        assert (icon.class_, drawn_text(heading)) == (
            "codicon codicon-new-file bl-form-icon",
            "New stage",
        )
        assert close.attributes == {"icon": "close", "label": "Close", "title": "Close"}
        (note,) = rendered.find(v.Html, class_="bl-form-note").widgets
        assert note.children == [
            "writes declaration/stages/<key>/<key>.bl and adds the stage to declaration/spec.yml"
        ]
        (refusal,) = rendered.find(v.Html, class_="bl-form-error").widgets
        assert refusal.children == ["declaration/stages/cons/ exists"]
        assert refusal.attributes == {"title": "declaration/stages/cons/ exists", "role": "alert"}
        (form,) = [
            widget
            for widget in rendered.find().widgets
            if refusal in getattr(widget, "children", ())
        ]
        order = form.children
        field = order[order.index(refusal) - 1]
        assert field.classes == "bl-new-stage-key"
        (foot,) = rendered.find(v.Html, class_="bl-form-buttons").widgets
        cancel, primary = foot.children
        assert (cancel.children, primary.children) == (["Cancel"], ["Write the stage"])
        assert (cancel.tag, cancel.class_) == ("button", "bl-text-button bl-form-cancel")
        assert (primary.tag, primary.class_) == (
            "vscode-button",
            "bl-new-stage-submit bl-primary",
        )
        assert primary.attributes == {
            "disabled": True,
            "aria-disabled": "true",
            "title": "type a key",
        }
        close.fire_event("click", {})
        assert app.form_open.value is None
    finally:
        rendered.close()


# --- unit L, Task 16: the queue of values typed in the Parameters tab ---

# the matrix typed for a parameter of tenure in the queue's direct test
TENURE_MATRIX = "[[0.6, 0.4], [0.3, 0.7]]"


def test_l_16_three_values_typed_in_a_second_are_written_in_turn_and_a_matrix_is_passed_on(
    scratch_durables, open_in_app
):
    open_in_app(scratch_durables)
    calibration = scratch_durables / "declaration/calibration/durables.yml"
    text = calibration.read_text(encoding="utf-8")
    # R_H and δ taken out of durables.yml, so that their values are appended
    # to wage_schedule.yml, the last calibration file the recipe names for
    # tenure
    for entry in ("  R_H: 1.0\n", "  δ: 0.0\n"):
        assert text.count(entry) == 1
        text = text.replace(entry, "")
    calibration.write_text(text, encoding="utf-8")
    before = text
    lines = before.split("\n")
    r_line = lines.index("  R: 1.045")
    wages = scratch_durables / "declaration/calibration/wage_schedule.yml"
    wages_before = wages.read_text(encoding="utf-8")
    typed = (("R", "1.045", "1.05"), ("R_H", "unvalued", "1.0"), ("δ", "unvalued", TENURE_MATRIX))
    app.source.value = RECIPE
    app.head.value = (3, "tenure")
    app.open_file(TENURE)
    app.run_loop()
    current = app.shown.value
    assert (current.path, current.position) == (TENURE, (3, "tenure"))
    # the writers wait while the test holds their lock
    with app.WRITER_LOCK:
        started = time.perf_counter()
        for n, (name, shown, value) in enumerate(typed):
            asked = {"tab": "Parameters", "name": name, "shown": shown, "typed": value}
            app.on_value_write({**asked, "id": f"t{n}"})
        assert time.perf_counter() - started < 1.0 * TIME_LIMIT_FACTOR
        queued = app.value_queue.value["queue"]
        assert [(entry["name"], entry["typed"]) for entry in queued] == [
            (name, value) for name, _, value in typed
        ]
        rows = app._tab_rows(app.value_tab(current, "Parameters"), "Parameters", queued)
        shown_rows = {row["name"]: row["value"] for row in rows}
        assert {name: shown_rows[name] for name, _, _ in typed} == {
            name: value for name, _, value in typed
        }
        assert calibration.read_text(encoding="utf-8") == before
    wait_until(
        lambda: not any(thread.name == "value-writer" for thread in threading.enumerate()),
        20.0,
        "the queue written and its writers ended",
    )
    assert app.value_queue.value == {"queue": (), "answered": ("t0", "t1", "t2")}
    lines[r_line] = "  R: 1.05"
    assert calibration.read_text(encoding="utf-8") == "\n".join(lines)
    assert wages.read_text(encoding="utf-8") == (
        wages_before + f"  R_H: 1.0\n  δ: {TENURE_MATRIX}\n"
    )
    assert app.value_note.value is None

    # the stage bound again, as the watcher binds it once the file changed
    app.rebind.value = app.rebind.value + 1
    app.run_loop()
    current = app.shown.value
    (note,) = [note for note in current.notes if "parameter 'δ'" in note]
    assert f"the value {TENURE_MATRIX} lies outside the declared set [0, 1)" in note
    rows = app._tab_rows(
        app.value_tab(current, "Parameters"), "Parameters", (), tuple(current.notes)
    )
    noted = {row["name"]: (row["value"], row["note"]) for row in rows}
    assert noted["δ"] == (TENURE_MATRIX, app.folder_relative(note))
    assert noted["R"] == ("1.05", None)
    assert not any("reads as" in sentence for sentence in current.notes)


def test_l_16_a_value_whose_write_raises_leaves_the_steps_after_the_earlier_write_taken(
    scratch_durables, open_in_app, monkeypatch
):
    open_in_app(scratch_durables)
    calibration = "declaration/calibration/durables.yml"
    write_value, after_write = recipe.write_value, app._after_write
    # the files the steps after a write were taken for, and the exceptions
    # the writers' threads raised
    taken, raised = [], []

    def raising(folder, record, key, kind, name, shown, typed):
        if name == "R_H":
            raise RuntimeError("the write of R_H raised")
        return write_value(folder, record, key, kind, name, shown, typed)

    def recorded(path, written):
        taken.append(path)
        after_write(path, written)

    monkeypatch.setattr(recipe, "write_value", raising)
    monkeypatch.setattr(app, "_after_write", recorded)
    monkeypatch.setattr(threading, "excepthook", lambda hooked: raised.append(hooked.exc_value))
    app.source.value = RECIPE
    app.head.value = (3, "tenure")
    app.open_file(TENURE)
    app.run_loop()
    typed = (("R", "1.045", "1.05"), ("R_H", "1.0", "1.01"))
    # the writers wait while the test holds their lock
    with app.WRITER_LOCK:
        for n, (name, shown, value) in enumerate(typed):
            asked = {"tab": "Parameters", "name": name, "shown": shown, "typed": value}
            app.on_value_write({**asked, "id": f"t{n}"})
    wait_until(
        lambda: not any(thread.name == "value-writer" for thread in threading.enumerate()),
        20.0,
        "the queue written and its writers ended",
    )
    assert [str(error) for error in raised] == ["the write of R_H raised"]
    assert app.value_queue.value == {"queue": (), "answered": ("t0", "t1")}
    lines = (scratch_durables / calibration).read_text(encoding="utf-8").split("\n")
    assert "  R: 1.05" in lines
    assert "  R: 1.045" not in lines
    assert taken == [calibration]


def test_l_17_one_undo_takes_a_drop_back_in_both_files_it_edited(repository, open_in_app):
    work, _ = repository
    created = creation.create_trellis(work, "lifecycle-demo", list(DEMO_STAGES), "demo_period", 6)
    folder = created.folder
    trellis_file, recipe_file = "declaration/trellis.yml", RECIPE_FILE
    # the earliest period, periods[6], given an entry of its own, and port
    # given the periods 0 to 5, so that a drop of port on periods[6] edits
    # both files
    six = "  - {template: period.yml, repeat: 6}\n"
    earliest = "  - {stages: [cons, disc], connectors: [{}]}\n"
    texts = {}
    for name, old, new in (
        (trellis_file, six, six + earliest),
        (recipe_file, "port/methods.bl]}}", "port/methods.bl]}, periods: [0, 5]}"),
    ):
        text = (folder / name).read_text(encoding="utf-8")
        assert text.count(old) == 1
        texts[name] = text.replace(old, new)
        (folder / name).write_text(texts[name], encoding="utf-8")
    made = {
        trellis_file: texts[trellis_file].replace(
            "[cons, disc], connectors", "[cons, disc, port], connectors"
        ),
        recipe_file: texts[recipe_file].replace("periods: [0, 5]", "periods: [0, 6]"),
    }
    open_in_app(folder)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    outcome = app.run_trellis()
    assert outcome is not None and outcome.refusal is None
    app.open_file(trellis_file)
    opened = app.buffers.value[trellis_file]["document_revision"]
    editor = {"path": trellis_file, "revision": opened, "text": texts[trellis_file]}
    answer = {"path": trellis_file, "revision": opened}
    event = dropped_event(
        outcome.shown, app.tab_folder.value, "port", "stage", "periods[6]___group___"
    )
    app.on_dropped(event)
    app.on_change(editor)
    app.on_applied({**answer, "n": app.edit_request.value["n"], "applied": True})
    own = app.edit_request.value
    key = own["gesture"]
    edits = [model.Replacement(**edit) for edit in own["edits"]]
    assert applied(texts[trellis_file], edits) == made[trellis_file]
    app.on_applied({**answer, "n": own["n"], "applied": True})
    (step,) = app.gesture_steps.value
    assert (step["key"], step["undone"]) == (key, False)
    assert step["files"] == {name: (texts[name], made[name]) for name in texts}
    assert app.buffers.value[recipe_file]["text"] == made[recipe_file]
    app.on_change({**editor, "text": made[trellis_file]})
    assert app.open_path.value == trellis_file

    # the editor's undo of the trellis file's edit, its redo, its undo
    for redo, text in ((False, texts), (True, made), (False, texts), (True, made)):
        undo = {**answer, "gesture": key, "redo": redo, "text": text[trellis_file]}
        app.on_gesture_undo(undo)
        app.on_change({**editor, "text": text[trellis_file]})
        assert app.buffers.value[recipe_file]["text"] == text[recipe_file]
        assert app.gesture_steps.value[0]["undone"] is not redo
        assert (app.unsaved_texts() == {}) is not redo

    # with the recipe open, Mod-z with no step of the editor's to undo
    app.open_file(recipe_file)
    app.on_change({**editor, "text": made[trellis_file]})
    assert app.open_path.value == recipe_file
    revision = app.buffers.value[recipe_file]["document_revision"]
    place = {"path": recipe_file, "revision": revision}
    asked = {**place, "gesture": None, "redo": False}
    app.on_gesture_undo({**asked, "text": made[recipe_file]})
    request = app.edit_request.value
    assert (request["expected"], request["history"]) == (made[recipe_file], False)
    edits = [model.Replacement(**edit) for edit in request["edits"]]
    assert applied(made[recipe_file], edits) == texts[recipe_file]
    assert app.buffers.value[trellis_file]["text"] == made[trellis_file]
    app.on_applied({**place, "n": request["n"], "applied": True})
    assert app.buffers.value[trellis_file]["text"] == texts[trellis_file]
    assert app.gesture_steps.value[0]["undone"] is True
    app.on_gesture_undo({**asked, "text": texts[recipe_file]})
    assert app.edit_request.value is request


# The two lines of the pension model's `contribution` stage that write the
# contribution rate out inside each expression (`pensions-working-years`),
# and the three lines the UX simulation's post-doc typed first in their place
# (the record's `texts/50-contribution-v1.bl`, step 47), in which the
# intermediate line `v_rate` is read inside the tuple that the plan label
# selects: the package raises a KeyError for it in place of a refusal
# (defect 18; the package's issue of that KeyError), its message naming the
# line `contributions`, which then stands at line 40.
CONTRIBUTION = "declaration/stages/contribution/contribution.bl"
WRITTEN_OUT = ("    w_c ", "    adc_c ")
V_RATE_LINES = (
    "    v_rate = (0, v_1, v_2, v_3, v_4, v_5)[v] :: [id=contribution_rate]\n"
    "    w_c = a_d + (1 - v_S - v_rate)*y_d :: [id=take_home]\n"
    "    adc_c = adc_d + (((1 - o)*v_E + v_rate)*y_d, (v_E + v_S + v_rate)*y_d)[plan_d]"
    " :: [id=contributions]\n"
)
V_RATE_EXCEPTION = (
    "KeyError: \"unresolved semantic input MarkedName(stem='v_rate', mark=None) at "
    'dcsn_to_cntn.contributions"'
)


def test_l_21_an_exception_names_its_operation_and_log_entry_without_a_rule_or_line(
    open_in_app, tmp_path, monkeypatch, caplog
):
    copy = pensions_copy(tmp_path / "models" / "durables", PENSIONS_WORKING_YEARS)
    stage = copy / CONTRIBUTION
    lines = stage.read_text(encoding="utf-8").splitlines(keepends=True)
    positions = [
        index for index in range(len(lines) - len(WRITTEN_OUT) + 1)
        if all(line.startswith(start) for line, start in zip(lines[index:], WRITTEN_OUT))
    ]
    assert len(positions) == 1
    start = positions[0]
    stage.write_text(
        "".join(lines[:start]) + V_RATE_LINES + "".join(lines[start + len(WRITTEN_OUT):]),
        encoding="utf-8",
    )
    open_in_app(copy)
    occurrences = ((4, "contribution"), (5, "contribution"), (6, "contribution"))
    app.source.value = recipe.Source("recipe", PENSIONS_RECIPE)
    app.open_file(CONTRIBUTION)
    with caplog.at_level(logging.ERROR, logger="bellman_workbench.model"):
        outcome = app.run_loop()
    assert app.shown.value is None and outcome.stale
    (refusal,) = outcome.refusals
    assert refusal.message == V_RATE_EXCEPTION
    assert (refusal.kind, refusal.operation, refusal.rule, refusal.address, refusal.line) == (
        "internal", "elaborate", None, None, None,
    )
    assert refusal.entry and refusal.occurrences == occurrences
    editor = app.editor_record(refusal)
    assert all(editor[key] is None for key in ("line", "column", "end_line", "end_column", "rule"))
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert listed == [(V_RATE_EXCEPTION, CONTRIBUTION, None)]
    (record,) = [each for each in caplog.records if each.name == "bellman_workbench.model"]
    assert record.levelno == logging.ERROR and CONTRIBUTION in record.getMessage()
    assert isinstance(record.exc_info[1], KeyError) and record.exc_info[2] is not None
    _, rendered = solara.render(app.RefusalBox(CONTRIBUTION, refusal), handle_error=False)
    try:
        head = drawn_text(rendered.find(v.Html, class_="bl-refusal-rule").widget)
        assert head == f"elaborate stopped in {CONTRIBUTION} · logged as {refusal.entry}"
    finally:
        rendered.close()

    app.source.value = recipe.Source("recipe", PENSIONS_RECIPE)
    caplog.clear()
    with caplog.at_level(logging.ERROR, logger="bellman_workbench.model"):
        read = app.run_trellis()
    found = read.refusal
    assert read.shown is None and found.message == V_RATE_EXCEPTION
    assert (found.kind, found.operation, found.line, found.rule, found.address) == (
        "internal", "elaborate", None, None, None,
    )
    assert found.entry and found.occurrences == occurrences
    assert recipe.relative(app.tab_folder.value, found.file) == CONTRIBUTION
    listed = [(each.sentence, each.file, each.line) for each in app.standing_refusals()]
    assert listed == [(V_RATE_EXCEPTION, CONTRIBUTION, None)]
    (record,) = [each for each in caplog.records if each.name == "bellman_workbench.model"]
    assert isinstance(record.exc_info[1], KeyError) and record.exc_info[2] is not None

    def raising(*arguments, **keywords):
        raise RuntimeError("an error of the reading")

    monkeypatch.setattr(trellis, "show_trellis", raising)
    caplog.clear()
    with caplog.at_level(logging.ERROR, logger="bellman_workbench.model"):
        read = app.run_trellis()
    found = read.refusal
    assert (found.file, found.kind, found.operation, found.rule, found.line) == (
        str((copy / PENSIONS_RECIPE).resolve()), "internal", "read", None, None,
    )
    assert found.message == "RuntimeError: an error of the reading" and found.entry
    assert (found.message, PENSIONS_RECIPE, None) in [
        (each.sentence, each.file, each.line) for each in app.standing_refusals()
    ]
    (record,) = [each for each in caplog.records if each.name == "bellman_workbench.model"]
    assert isinstance(record.exc_info[1], RuntimeError)


def test_l_21_the_list_holds_each_refusal_once_and_no_line_of_a_verb_skipped(
    open_in_app, scratch_folder, tmp_path
):
    methods = scratch_folder / "declaration/stages/cons/methods.bl"
    _rewrite(methods, "@methods: cons\n", "@methods: port\n")
    open_in_app(scratch_folder)
    app.source.value = RECIPE

    def listed() -> list[str]:
        # the sentences of the list under the error mark
        return [each.sentence for each in app.standing_refusals()]

    app.open_file(CONS)
    app.run_loop()
    assert any("'port'" in note for note in app.shown.value.notes)
    outcome = app.run_trellis()
    binding = outcome.shown.binding
    assert binding.bound == ("calibrate",) and tuple(binding.failed) == ("methodize",)
    assert binding.failed["methodize"].rule == "metadata-mismatch"
    found = listed()
    assert sum("'port'" in sentence for sentence in found) == 1, found
    assert len(found) == len(set(found))

    # the folder of the forms, in a tab that holds nothing of the first
    clear_trellis_state()
    app.open_path.value, app.buffers.value, app.results.value = None, {}, {}
    app.shown.value = None
    open_in_app(written_from_the_forms(tmp_path / "demo"))
    app.source.value = RECIPE
    outcome = app.run_trellis()
    assert outcome.shown.binding.skipped == ("calibrate", "methodize", "configure")
    assert trellis.binding_notes(outcome.shown.binding) == []
    app.open_file(CONS)
    app.run_loop()
    assert app.shown.value.occurrence == "periods[0] / cons" and app.shown.value.notes == []
    # a slot is a parameter of the load and no refusal, so no line of the
    # list names a source
    assert not [sentence for sentence in listed() if " source" in sentence]


def test_l_21_a_target_error_of_the_elaboration_is_a_refusal_under_its_own_rule(
    open_in_app, scratch_folder, monkeypatch, caplog
):
    sentence = "'no_such_builder' in stage 'cons' names no builder"

    def raising(record):
        raise TargetError("no_such_builder", "cons", TARGET_RULES[0], (), sentence)

    monkeypatch.setattr(model, "Stage", raising)
    open_in_app(scratch_folder)
    app.source.value = None
    text = (scratch_folder / CONS).read_text(encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger="bellman_workbench.app"):
        outcome, current = app.elaborate(CONS, text, 1)
    assert current is None and outcome.state == "parsed, refused"
    (refusal,) = outcome.refusals
    assert (refusal.message, refusal.rule) == (sentence, TARGET_RULES[0])
    assert not [each for each in caplog.records if each.name == "bellman_workbench.app"]


def test_a_refused_methods_source_of_a_stage_without_parameters_reads_partially_bound(
    open_in_app, tmp_path
):
    root = repository_copy(RETIREMENT_CHOICE, tmp_path / "retirement-choice")
    spec = root / "declaration/spec.yml"
    spec.write_text(
        spec.read_text(encoding="utf-8").replace(
            "methods: {all: [stages/bequest/methods.bl]}",
            "methods: {all: [stages/worker_cons/methods.bl]}",
        ),
        encoding="utf-8",
    )
    open_in_app(root)
    app.source.value = recipe.Source("recipe", "declaration/spec.yml")
    path = "declaration/stages/bequest/bequest.bl"
    outcome, current = app.elaborate(path, (root / path).read_text(encoding="utf-8"), 1)
    (failure,) = current.failures
    assert (outcome.version, failure.operation) == ("partially bound", "methodize")
    assert set(outcome.digests) == {"text", "calibration"}


def test_a_syntax_error_of_a_methods_file_is_listed_as_a_refusal_of_methodize(
    open_in_app, scratch_folder
):
    methods = "declaration/stages/cons/methods.bl"
    with open(scratch_folder / methods, "a", encoding="utf-8") as file:
        file.write("@@@ broken\n")
    open_in_app(scratch_folder)
    app.source.value = recipe.Source("recipe", "declaration/spec.yml")
    binding = app.run_trellis().shown.binding
    assert binding.bound == ("calibrate",) and tuple(binding.failed) == ("methodize",)
    app.open_file(CONS)
    app.run_loop()
    (failure,) = app.shown.value.failures
    for diagnostic in (binding.failed["methodize"], failure):
        assert (diagnostic.operation, diagnostic.rule) == ("methodize", "syntax")
        assert diagnostic.file == str(scratch_folder / methods) and diagnostic.column == 2
    listed = app.standing_refusals()
    assert [(row.file, row.severity) for row in listed] == [
        (methods, "error"), (PERIOD_FILE, "warning")
    ]
    error, warning = listed
    assert error.line == failure.line and error.occurrences == tuple((h, "cons") for h in range(6))
    assert warning.category == "connection"
    assert "no selected pair supplies the arrival coordinate l" in warning.sentence


def test_l_21_the_status_line_and_problems_count_the_same_unjoined_fields(open_in_app, tmp_path):
    from workbench_support import composition_folder

    path = composition_folder(tmp_path / "counts", repeat=2)
    open_in_app(path)
    app.source.value = recipe.Source("trellis", "trellis.yml")
    outcome = app.run_trellis()
    held = outcome.shown
    found = trellis.missing_joins(app.tab_folder.value, held)
    assert {(each["key"], each["field"]) for each in found} == {("S", "x"), ("U", "z")}
    assert trellis.unjoined_count(held) == len(found) == 2
    _, rest = app.trellis_status_parts(outcome, held)
    assert " · 2 unjoined internal entry variables" in "".join(text for text, _ in rest)
    items = app.lacking_items((), outcome, held, app.tab_folder.value)
    assert {item.label for item in items if item.kind == "unjoined"} == {"S · x unjoined", "U · z unjoined"}


def test_l_22_a_tree_name_is_divided_into_words_each_with_the_separators_before_it():
    cases = {
        "period.pensions.yml": ["period", ".pensions", ".yml"],
        "adjuster_cons_pa/": ["adjuster", "_cons", "_pa/"],
        "spec.two-stages.yml": ["spec", ".two", "-stages", ".yml"],
        "__init__.py": ["__init", "__.py"],
        ".gitignore": [".gitignore"],
        "declaration/": ["declaration/"],
    }
    for name, words in cases.items():
        assert app.name_words(name) == words, name
        assert "".join(app.name_words(name)) == name


def test_l_25_a_removal_is_one_undo_and_deletes_its_files_when_the_recipe_is_saved(
    scratch_folder, open_in_app
):
    root = scratch_folder
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    edited_files = [RECIPE_FILE, "declaration/period.yml", "declaration/trellis.yml"]
    listed = ("declaration/stages/port", "declaration/settings/port.yml")
    texts = {name: (root / name).read_text(encoding="utf-8") for name in edited_files}
    assert app.run_trellis().refusal is None
    app.remove_stage("port")
    made = {name: app.buffers.value[name]["text"] for name in edited_files}
    assert all(made[name] != texts[name] for name in edited_files)
    assert sorted(app.unsaved_texts()) == sorted(str((root / n).resolve()) for n in made)
    (step,) = app.gesture_steps.value
    assert step["deleted"] == listed
    assert app.deleting.value == tuple((path, step["key"]) for path in listed)
    assert app.gesture_note.value["sentence"].endswith(
        "deleted on save: stages/port/, settings/port.yml"
    )
    assert all((root / path).exists() for path in listed)
    assert app.open_path.value == RECIPE_FILE

    # Mod-z in the recipe takes the gesture back in all three files
    revision = app.buffers.value[RECIPE_FILE]["document_revision"]
    place = {"path": RECIPE_FILE, "revision": revision}
    app.on_gesture_undo({**place, "gesture": None, "redo": False, "text": made[RECIPE_FILE]})
    request = app.edit_request.value
    assert request["history"] is False
    app.on_applied({**place, "n": request["n"], "applied": True})
    app.on_change({**place, "text": texts[RECIPE_FILE]})
    assert app.unsaved_texts() == {}
    assert app.deleting.value == ()
    assert app.gesture_steps.value[0]["undone"] is True

    # made again with the recipe open, its own edit asked last under the
    # gesture's key (J-D36); a save of the recipe then deletes the
    # stage's folder and file
    assert app.run_trellis().refusal is None
    app.remove_stage("port")
    app.on_change({**place, "text": texts[RECIPE_FILE]})
    app.on_applied({**place, "n": app.edit_request.value["n"], "applied": True})
    own = app.edit_request.value
    assert own["gesture"] is not None
    app.on_applied({**place, "n": own["n"], "applied": True})
    app.on_change({**place, "text": made[RECIPE_FILE]})
    assert app.gesture_steps.value[-1]["key"] == own["gesture"]
    assert app.deleting.value == tuple((path, own["gesture"]) for path in listed)
    assert all((root / path).exists() for path in listed)
    recipe_text = app.buffers.value[RECIPE_FILE]["text"]
    assert recipe_text == made[RECIPE_FILE]
    app.on_save({**place, "text": recipe_text})
    assert (root / RECIPE_FILE).read_text(encoding="utf-8") == made[RECIPE_FILE]
    assert not any((root / path).exists() for path in listed)
    assert app.gesture_note.value["sentence"] == "deleted: stages/port/, settings/port.yml"
    assert app.deleting.value == ()

    # the tree's control: remove, keep, remove, and the next save
    noport = "declaration/stages/noport"
    assert creation.removable_files(root) == (
        "declaration/stages/cons_obs",
        noport,
    )
    app.toggle_deletion(noport)
    assert app.deleting.value == ((noport, None),)
    app.toggle_deletion(noport)
    assert app.deleting.value == ()
    app.toggle_deletion(noport)
    app.on_save({**place, "text": recipe_text})
    assert not (root / noport).exists() and (root / "declaration/stages/cons_obs").is_dir()
    assert app.gesture_note.value["sentence"] == "deleted: stages/noport/"


def test_m_2_a_stage_removal_that_cannot_act_lists_its_sentence_under_the_error_mark(
    scratch_folder, open_in_app
):
    root = scratch_folder
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    recipe_text = (root / RECIPE_FILE).read_text(encoding="utf-8")
    row = next(
        number
        for number, line in enumerate(recipe_text.splitlines(), 1)
        if line.startswith("  port:")
    )
    unread = (
        "spec.yml: port was not removed, since the trellis of spec.yml is still being read; "
        "remove port again once the trellis is drawn"
    )
    refused = (
        "spec.yml: port was not removed, since the trellis of spec.yml stands refused; "
        "remove port again once the trellis is drawn"
    )
    assert app.trellis_shown.value is None
    app.remove_stage("port")
    lines = [(line.sentence, line.file, line.line) for line in app.standing_refusals()]
    assert lines == [(unread, RECIPE_FILE, row)]
    assert app.buffers.value == {} and app.gesture_steps.value == ()
    assert app.deleting.value == () and app.gesturing.value is None

    # the trellis read, then its next reading refused: a connector of the
    # period file written as a name, not a mapping (a connector that names
    # a field no stage declares stands as a diagnostic of a draft trellis
    # and refuses nothing)
    assert app.run_trellis().refusal is None
    period = root / "declaration/period.yml"
    text = period.read_text(encoding="utf-8")
    period.write_text(text.replace("{m_next: m}", "m_next", 1), encoding="utf-8")
    assert app.run_trellis().refusal is not None
    assert app.trellis_shown.value is not None
    app.remove_stage("port")
    lines = [(line.sentence, line.file, line.line) for line in app.standing_refusals()]
    assert lines[0] == (refused, RECIPE_FILE, row)
    assert not any("earlier text" in sentence for sentence, _, _ in lines)
    assert app.buffers.value == {} and app.gesture_steps.value == ()
    assert app.deleting.value == () and app.gesturing.value is None


@pytest.mark.complete_set
def test_m_5_the_recipe_tab_reads_the_recipe_as_the_trellis_reading_reads_it(
    scratch_durables, open_in_app
):
    root = scratch_durables
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    on_disk = (root / RECIPE_FILE).read_text(encoding="utf-8")
    assert app.run_trellis().refusal is None
    _, rendered = solara.render(app.RecipeRegion(), handle_error=False)

    def stages():
        # every row of the tab in its order
        return [
            row.attributes["data-stage"]
            for row in rendered.find(v.Html, class_="bl-recipe-row").widgets
        ]

    try:
        assert stages() == ["tenure", "keeper_cons", "adjuster_cons", "bequest"]
        app.remove_stage("bequest")
        assert app.run_trellis().refusal is None
        assert stages() == ["tenure", "keeper_cons", "adjuster_cons"]
        assert (root / RECIPE_FILE).read_text(encoding="utf-8") == on_disk

        # the row of keeper_cons typed out of the recipe's buffer
        held = app.buffers.value[RECIPE_FILE]
        (row,) = [
            line for line in held["text"].splitlines(True) if line.startswith("  keeper_cons:")
        ]
        app.on_change(
            {
                "path": RECIPE_FILE,
                "text": held["text"].replace(row, ""),
                "revision": held["document_revision"],
            }
        )
        # the package refuses this text, since the trellis file still lists
        # keeper_cons
        assert app.run_trellis().refusal is not None
        assert stages() == ["tenure", "keeper_cons", "adjuster_cons"]
        (listed,) = app.standing_refusals()
        assert listed.file == RECIPE_FILE
        assert "holds the stage 'keeper_cons'" in listed.sentence
    finally:
        rendered.close()


# the durables model's trellis file, relative to the folder, whose entry of
# periods[0] lists the terminal period's stages (unit N, Task 5)
DURABLES_TRELLIS = "declaration/trellis.yml"


def undo_in(path: str, made: str, before: str) -> None:
    """Mod-z in the open file `path`, whose editor history holds no step of
    the last gesture, its text `made`: the gesture's step taken back there
    by the editor's answer and the change it then sends, the text `before`
    (unit L, Task 17; `on_gesture_undo`)."""
    place = {"path": path, "revision": app.buffers.value[path]["document_revision"]}
    app.on_gesture_undo({**place, "gesture": None, "redo": False, "text": made})
    request = app.edit_request.value
    assert request["history"] is False
    app.on_applied({**place, "n": request["n"], "applied": True})
    app.on_change({**place, "text": before})


def test_n_5_a_gesture_that_edits_one_closed_file_is_one_undo_step(scratch_durables, open_in_app):
    root = with_periods(scratch_durables, 3)
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    text = (root / DURABLES_TRELLIS).read_text(encoding="utf-8")
    assert app.run_trellis().refusal is None
    app.remove_occurrence((0, "keeper_cons"))
    assert sorted(app.unsaved_texts()) == [str((root / DURABLES_TRELLIS).resolve())]
    made = app.buffers.value[DURABLES_TRELLIS]["text"]
    assert "  - stages: [tenure, adjuster_cons, bequest]\n" in made
    assert app.gesture_note.value["sentence"].startswith(
        "trellis.yml, periods[0].stages: keeper_cons removed, periods 0"
    )
    (step,) = app.gesture_steps.value
    assert set(step["files"]) == {DURABLES_TRELLIS}
    assert app.open_path.value == DURABLES_TRELLIS
    undo_in(DURABLES_TRELLIS, made, text)
    assert app.unsaved_texts() == {}
    assert app.gesture_steps.value[0]["undone"] is True


@pytest.mark.complete_set
def test_n_5_a_removal_from_the_stage_s_only_list_takes_its_row_in_one_undo_step(
    scratch_durables, open_in_app
):
    root = scratch_durables
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    names = (RECIPE_FILE, DURABLES_TRELLIS)
    texts = {name: (root / name).read_text(encoding="utf-8") for name in names}
    assert app.run_trellis().refusal is None
    app.remove_occurrence((0, "bequest"))
    assert sorted(app.unsaved_texts()) == sorted(str((root / n).resolve()) for n in names)
    made = {name: app.buffers.value[name]["text"] for name in names}
    assert "  bequest:" not in made[RECIPE_FILE]
    assert app.gesture_note.value["sentence"].startswith(
        "trellis.yml, periods[0].stages: bequest removed, periods 0; "
            "spec.yml, stages: bequest removed; "
    )
    (step,) = app.gesture_steps.value
    assert (set(step["files"]), step["deleted"]) == (set(names), ())
    assert app.deleting.value == ()
    assert app.run_trellis().refusal is None
    periods = app.trellis_shown.value.trellis["periods"]
    assert all("bequest" not in period["stages"] for period in periods)
    assert app.open_path.value == DURABLES_TRELLIS
    undo_in(DURABLES_TRELLIS, made[DURABLES_TRELLIS], texts[DURABLES_TRELLIS])
    assert app.unsaved_texts() == {}


def test_n_5_the_recipe_tab_s_add_stage_list_adds_an_item_as_a_drop_on_its_period_file(
    scratch_durables, open_in_app
):
    # eleven periods: the range in the note ends at a number of two digits
    root = with_periods(scratch_durables, 11)
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    assert app.run_trellis().refusal is None
    _, rendered = solara.render(app.RecipeRegion(), handle_error=False)
    try:
        add = rendered.find(v.Html, class_="bl-text-button bl-recipe-add-stage").widget
        add.fire_event("click", {})
        assert add.attributes["aria-expanded"] == "true"
        (chooser,) = rendered.find(v.Html, class_="bf-stage-list bl-stage-chooser").widgets
        items = {
            item.attributes["data-item"]: item
            for item in rendered.find(v.Html, tag="button").widgets
            if "bf-stage-item" in item.class_.split()
        }
        assert list(items)[:4] == ["tenure", "keeper_cons", "adjuster_cons", "bequest"]
        # `listed` marks the stages that the list of period.yml holds
        listed = [key for key, item in items.items() if "bf-listed" in item.class_.split()]
        assert listed == ["tenure", "keeper_cons", "adjuster_cons"]
        assert not rendered.find(ipyvue.VueTemplate, class_="bl-chooser-period-file").widgets
        items[NOPORT_ID].fire_event("click", {})
        assert app.recipe_chooser.value is False
        assert app.gesture_note.value["sentence"].startswith(
            "period.yml, stages: noport written, periods 1–10;"
        )
        assert app.gesture_note.value["sentence"].endswith("; noport unconnected")
        add = rendered.find(v.Html, class_="bl-text-button bl-recipe-add-stage").widget
        add.fire_event("click", {})
        chosen = [
            item.attributes["data-item"]
            for item in rendered.find(v.Html, tag="button").widgets
            if "bf-chosen" in item.class_.split()
        ]
        assert chosen == [NOPORT_ID]
    finally:
        rendered.close()


def test_n_5_the_recipe_tab_s_add_stage_list_asks_the_period_file_where_the_trellis_names_two(
    scratch_durables, open_in_app
):
    root = with_periods(scratch_durables, 3)
    declaration = root / "declaration"
    shutil.copy(declaration / "period.yml", declaration / "period.young.yml")
    trellis_file = declaration / "trellis.yml"
    text = trellis_file.read_text(encoding="utf-8")
    entry = "  - {template: period.yml, repeat: 2}\n"
    assert text.count(entry) == 1
    # periods[1] from period.yml, and the earliest period, periods[2], from
    # period.young.yml
    split = "  - {template: period.yml, repeat: 1}\n  - {template: period.young.yml, repeat: 1}\n"
    trellis_file.write_text(text.replace(entry, split), encoding="utf-8")
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "forward"
    assert app.run_trellis().refusal is None
    _, rendered = solara.render(app.RecipeRegion(), handle_error=False)
    try:
        add = rendered.find(v.Html, class_="bl-text-button bl-recipe-add-stage").widget
        add.fire_event("click", {})
        (select,) = [
            widget
            for widget in rendered.find(ipyvue.VueTemplate).widgets
            if "bl-chooser-period-file" in widget.classes
        ]
        assert (select.value, list(select.options)) == (
            "period.yml",
            ["period.yml", "period.young.yml"],
        )
        select.vue_entered("period.young.yml")
        items = {
            item.attributes["data-item"]: item
            for item in rendered.find(v.Html, tag="button").widgets
            if "bf-stage-item" in item.class_.split()
        }
        items["bequest"].fire_event("click", {})
        assert app.gesture_note.value["sentence"].startswith(
            "period.young.yml, stages: bequest written, periods 2;"
        )
        assert sorted(app.unsaved_texts()) == sorted(
            str((root / name).resolve())
            for name in (RECIPE_FILE, "declaration/period.young.yml")
        )
    finally:
        rendered.close()



def test_n_5_the_last_gesture_s_note_stands_in_a_stage_s_view_too(scratch_durables, open_in_app):
    open_in_app(scratch_durables)
    note = "trellis.yml, periods[0].stages: bequest removed, periods 0"
    app.gesture_note.value = {"sentence": note, "made": time.monotonic()}
    for mode in ("stage", "trellis"):
        app.view_mode.value = mode
        _, rendered = solara.render(
            app.StatusRegion(None, False, None, False), handle_error=False
        )
        try:
            (found,) = rendered.find(v.Html, class_="bl-gesture-note").widgets
            assert found.children == [note], mode
        finally:
            rendered.close()


def test_n_5_backspace_where_the_removal_cannot_act_lists_one_sentence(
    scratch_durables, open_in_app
):
    root = with_periods(scratch_durables, 3)
    open_in_app(root)
    app.source.value = RECIPE
    app.view_mode.value, app.graph.value = "trellis", "backward"
    event = {"reading": None, "occurrence": f"periods[0]/bequest{LAYER_ID_ENDING}"}
    assert app.run_trellis().refusal is None
    app.on_removed(event)
    assert app.gesture_refusal.value["sentence"] == app.BACKSPACE_FORWARD
    assert app.BACKSPACE_FORWARD in [line.sentence for line in app.standing_refusals()]
    assert app.BACKSPACE_FORWARD == "Backspace acts in the forward trellis view"
    assert app.buffers.value == {} and app.gesture_steps.value == ()
    assert app.gesturing.value is None

    # in the forward graph the region sends no reading while the inputs are
    # read again
    app.graph.value = "forward"
    app.on_removed(event)
    assert app.gesture_refusal.value["sentence"] == (
        "spec.yml: bequest was not removed, since the trellis of spec.yml is still being "
            "read; remove bequest again once the trellis is drawn"
    )
    assert app.buffers.value == {} and app.gesturing.value is None

    # a removal that waits for the editor's text, withdrawn
    app.open_path.value = RECIPE_FILE
    app.remove_occurrence((0, "bequest"))
    assert app.gesturing.value["step"] == "flushed"
    app.withdraw_gesture()
    assert app.gesturing.value is None
    assert app.gesture_refusal.value["sentence"] == (
        "trellis.yml: nothing was written. The graph was drawn from an earlier text. "
            "Remove the stage again in the graph now drawn."
    )


def test_m_14_a_models_declaration_opened_by_itself_opens_the_model_folder(
    open_in_app, tmp_path
):
    durables = shutil.copytree(
        ROOT / "applications/durables",
        tmp_path / "durables",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    app = open_in_app(durables / "declaration")
    app.open_first()
    assert app.tab_folder.value.root == durables.resolve()
    assert app.open_path.value == "declaration/spec.yml"
    app.on_desktop_open(
        {
            "folder": str(durables / "declaration"),
            "file": "stages/bequest/bequest.bl",
            "line": 1,
        }
    )
    # the request is accepted with the file named from the model folder;
    # the switch to it waits for the editor's answer, which no browser
    # gives here (`_switch_to`), so the request and its place are read
    assert app.desktop_refusal.value is None
    assert app.desktop_pending.value["file"] == "declaration/stages/bequest/bequest.bl"
    assert app.pending_goto.value["path"] == "declaration/stages/bequest/bequest.bl"
    # a request with no folder names its file from declaration/, which holds
    # no README.md, though the model folder holds one
    assert (durables / "README.md").is_file()
    app.on_desktop_open({"file": "README.md", "line": 1})
    sentence = app.desktop_refusal.value["sentence"]
    assert "The requested file does not exist: declaration/README.md" in sentence


def test_comp_problems_separate_native_errors_from_open_fields_and_keep_source_links(open_in_app, tmp_path):
    from workbench_support import composition_folder

    path = composition_folder(tmp_path / "problems", repeat=2)
    period = path / "period.yml"
    period.write_text(period.read_text().replace("connectors: [{}]", "connectors: [{S.a: U.typo}]"))
    open_in_app(path)
    app.source.value = recipe.Source("trellis", "trellis.yml")
    outcome = app.run_trellis()
    assert outcome.shown is not None
    held = outcome.shown
    native = next(item for item in held.selection.diagnostics if item.rule == "endpoint-unresolved")
    refused = next(item for item in app.standing_refusals() if item.sentence == native.message)
    assert refused.severity == "error" and refused.places == (("period.yml", 5),)
    count = trellis.unjoined_count(held)
    # An undrawn graph cannot hide missing inputs from the whole-model query.
    undrawn = dataclasses.replace(held, collection={"graphs": []})
    assert trellis.unjoined_count(undrawn) == count > 0
    _, rendered = solara.render(app.ErrorMark(), handle_error=False)
    try:
        button = rendered.find(v.Html, tag="button", class_="bl-error-mark bl-has-errors").widget
        assert button.attributes["aria-controls"] == "bl-problems-list"
        assert button.attributes["aria-label"] == "Problems: 1 error, 3 to review"
        links = rendered.find(v.Html, tag="button", class_="bl-error-place").widgets
        assert any(link.attributes["data-path"] == "period.yml" for link in links)
        assert rendered.find(v.Html, class_="bl-problem-group bl-problem-unjoined").widget.attributes["data-count"] == str(count)
    finally:
        rendered.close()


def test_comp_unjoined_model_is_a_warning_and_preserves_the_occurrence_control(open_in_app, tmp_path, monkeypatch):
    from workbench_support import composition_folder

    path = composition_folder(tmp_path / "open-model", repeat=2)
    open_in_app(path)
    app.source.value = recipe.Source("trellis", "trellis.yml")
    outcome = app.run_trellis()
    assert outcome.shown is not None
    def no_classification(*args, **kwargs):
        raise AssertionError("Problem source locations need only the current text")
    monkeypatch.setattr(model, "classification", no_classification)
    pair = outcome.shown.selection.pairs[0]
    uses = (pair.writing, pair.reading)
    places = trellis.field_places(app.tab_folder.value, outcome.shown, uses)
    assert places == {pair.writing: ("S.bl", 5), pair.reading: ("T.bl", 2)}
    texts = {str((path / "S.bl").resolve()): "# source comment\n"+(path / "S.bl").read_text()}
    places = trellis.field_places(app.tab_folder.value, outcome.shown, uses, texts)
    assert places == {pair.writing: ("S.bl", 6), pair.reading: ("T.bl", 2)}
    assert not [item for item in app.standing_refusals() if item.severity == "error"]
    _, rendered = solara.render(app.ErrorMark(), handle_error=False)
    try:
        button = rendered.find(v.Html, tag="button", class_="bl-error-mark").widget
        assert "0 errors" in button.attributes["aria-label"]
        assert "to review" in button.attributes["aria-label"]
    finally:
        rendered.close()


@pytest.mark.parametrize("connector, expected", [
    ("  - S.a: T.b\n  - S.b: T.a\n", (6, 7)),
    ("  - from: S\n    to: T\n    fields:\n      a: b\n      b: a\n", (9, 10)),
])
def test_comp_diagnostic_links_name_each_authored_key_after_unsaved_edits(open_in_app, tmp_path, monkeypatch, connector, expected):
    from workbench_support import composition_folder

    path = composition_folder(tmp_path / "source-lines", repeat=2, two_fields=True)
    period = path / "period.yml"
    period.write_text(period.read_text().replace("connectors: [{}]\n", "connectors:\n"+connector))
    target = path / "T.bl"
    target.write_text(target.read_text().replace("ℝ₊", "ℝ₊₊"))
    open_in_app(path)
    app.source.value = recipe.Source("trellis", "trellis.yml")
    outcome = app.run_trellis()
    native = next(d for d in outcome.shown.selection.diagnostics if d.rule == "route-incompatible")
    calls = []
    spans = trellis.written_spans
    def queried(file, addresses, texts=None):
        calls.append(tuple(addresses))
        return spans(file, addresses, texts)
    def scalar(*args, **kwargs):
        raise AssertionError("Native diagnostic origins are resolved together")
    monkeypatch.setattr(trellis, "written_spans", queried)
    monkeypatch.setattr(trellis, "address_place", scalar)
    item = next(d for d in app.standing_refusals() if d.sentence == native.message)
    assert len(calls) == 1 and len(calls[0]) >= len(expected)
    assert len(item.places) == len(expected)
    assert set(item.places) == {("period.yml", line) for line in expected}
    app.open_file("period.yml")
    held = app.buffers.value["period.yml"]
    app.on_change({"path": "period.yml", "text": "# source comment\n"+held["text"],
                   "revision": held["document_revision"]})
    # until the trellis is read again the line is marked stale and names no
    # line of the edited file
    item = next(d for d in app.standing_refusals() if d.sentence == native.message)
    assert item.stale and set(item.places) == {("period.yml", None)}
    app.run_trellis()
    item = next(d for d in app.standing_refusals() if d.sentence == native.message)
    assert len(item.places) == len(expected)
    assert set(item.places) == {("period.yml", line+1) for line in expected}


def test_comp_an_undrawable_current_trellis_keeps_its_diagnostics_and_recovers(open_in_app, tmp_path):
    from workbench_support import composition_folder

    path = composition_folder(tmp_path / "cyclic", repeat=2)
    period = path / "period.yml"
    original = period.read_text()
    open_in_app(path)
    app.source.value = recipe.Source("trellis", "trellis.yml")
    app.view_mode.value = "trellis"
    previous = app.run_trellis().shown
    assert previous.collection["graphs"] and previous.view_refusal is None
    period.write_text(original.replace("connectors: [{}]", "connectors:\n  - {S.a: T.a}\n  - {T.y: S.x}"))
    outcome = app.run_trellis()
    held = outcome.shown
    assert outcome.refusal is None and held is app.trellis_shown.value
    assert held is not previous and held.number > previous.number
    assert held.view_refusal.rule == "period-join-cycle"
    assert held.collection == {"graphs": []} and held.layers == {}
    assert not app._trellis_stale() and not app.drawing.value
    assert trellis.unjoined_count(held) > 0
    cycle = next(d for d in held.selection.diagnostics if d.rule == "authored-cycle")
    problem = next(d for d in app.standing_refusals() if d.sentence == cycle.message)
    assert set(problem.places) == {("period.yml", 6), ("period.yml", 7)}
    assert app.run_trellis().shown is held
    assert held.view_refusal.rule == "period-join-cycle"
    _, rendered = solara.render(app.ViewRegion(None, None), handle_error=False)
    try:
        assert any("Graph unavailable. See Problems." in drawn_text(node)
                   for node in rendered.find(v.Html, class_="bl-empty").widgets)
        assert rendered.find(v.Html, tag="button", class_="bl-error-mark bl-has-errors").widgets
    finally:
        rendered.close()
    period.write_text(original)
    repaired = app.run_trellis()
    assert repaired.refusal is None and repaired.shown is app.trellis_shown.value
    assert repaired.shown is not held and repaired.shown.number > held.number
    assert repaired.shown.view_refusal is None and repaired.shown.collection["graphs"]
    assert not any(d.rule in ("authored-cycle", "selected-cycle") for d in repaired.shown.selection.diagnostics)
    assert not any(d.sentence == cycle.message for d in app.standing_refusals())
