"""The backend of Bellman Workbench without Solara, on the corpus stage
`cons.bl` and on `entrepreneur_death.bl`, whose forward graph the
construction refuses (model interface specification 0.3, §2.2 rules 1 to
4, §2.4, §2.5, §6, and the behavior of `bellman_workbench.model`).

The test named `test_item_5_*` closes acceptance item 5 of stage A: the
collection the editor shows equals the lesson's. The layers the editor
opens are the package's `layers_to_open`, whose values
`packages/bellman/tests/test_model_explorer_stage.py` asserts. The test
named `test_item_2_*` closes acceptance item 2 of stage P: the module
defines no function the package answers, and it imports from the
package's three namespaces and `bellman.refusals` alone. The tests named
`test_a1_item_2_*` close the claims of unit A1's acceptance item 2 that
live in this module: the counts of `cons.bl` are counts of the object, and
every query is total on a stage with a refused direction. The other tests
assert what each function of the module answers on the corpus and on the
temporary copies of two applications. The fixtures (`cons`,
`entrepreneur_death`, the folders) and the helper `edited` are those of
`workbench_support.py`.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import inspect
import json
import os
import shutil
from pathlib import Path

import pytest
from workbench_support import (
    CONS,
    ENTREPRENEUR_DEATH_PATH,
    PORT,
    WORKER_SAVING,
    added_edits,
    applied,
    bound_as_the_recipe_binds,
    changed_lines,
    decision_fields,
    edited,
    stage_files,
    tree_entries,
)

from bellman.display import drawing as drawing_module
from bellman.stage import (
    ROLE_WORD,
    Stage,
    box_attributes,
    elaborate_stage,
    elaborate_text,
    load_stage,
    source_spans,
    to_model_explorer,
    write_model_explorer,
)
from bellman_workbench import model

ROOT = Path(__file__).resolve().parents[3]
CONS_PATH = "applications/portfolio-choice/declaration/stages/cons/cons.bl"
# the stage the construction refuses whole under `not-constructed`
OLD_ENTREPRENEUR_PATH = ("applications/cagetti-denardi-2006/declaration/stages/"
                         "old_entrepreneur/old_entrepreneur.bl")
# the stage whose shocks ν and Ψ are drawn from distributions, Ψ's given ν
SA_SAVINGS_PATH = (
    "applications/smooth-ambiguity-savings/declaration/stages/sa_savings/sa_savings.bl"
)
# the stage whose distributions of ψ and ξ read the parameters σ_ψ, σ_ξ, μ_ξ
# and p_zero
BUFFER_STOCK_PATH = "packages/bellman/tests/fixtures/buffer-stock/declaration/stages/buffer_stock/buffer_stock.bl"
# the stage that sends the auxiliary variable h_min backward beside its value,
# a calibration of it and its methods file of the endogenous grid method
NATURAL_PATH = "applications/buffer-stock/declaration/stages/natural/natural.bl"
NATURAL_CALIBRATION = "applications/buffer-stock/declaration/calibration/natural.baseline.yml"
NATURAL_EGM_METHODS = "applications/buffer-stock/declaration/stages/natural/methods.egm.bl"
# the stage whose policy declares the multiplier μ in a block body
CONS_OBS_PATH = "applications/portfolio-choice/declaration/stages/cons_obs/cons_obs.bl"

# the ids of the backward graph's nodes of cons.bl, in node order
BACKWARD_IDS = (
    "GraphInputs",
    "cntn_to_dcsn:Pullback",
    "cntn_to_dcsn:Aggregation",
    "cntn_to_dcsn:Evaluation",
    "dcsn_to_arvl:Pullback",
    "dcsn_to_arvl:Aggregation",
    "dcsn_to_arvl:Evaluation",
    "policy:Pullback",
    "policy.optimality:Aggregation",
    "policy.optimality:Argmax",
    "policy:Evaluation",
    "GraphOutputs",
)

# the counts of the object for cons.bl: five blocks, three backward and two
# forward; five builders over the two graphs; fourteen wires, eleven in the
# backward graph and three in the forward
CONS_COUNTS = {
    "blocks": 5,
    "blocks_backward": 3,
    "blocks_forward": 2,
    "builders": 5,
    "wires": 14,
    "wires_backward": 11,
    "wires_forward": 3,
}


# --- acceptance item 5 of stage A ---


CORPUS = (
    CONS_PATH,
    "applications/portfolio-choice/declaration/stages/port/port.bl",
    "applications/epstein-zin-savings/declaration/stages/ez_savings/ez_savings.bl",
    "applications/consumption-savings-iid/declaration/stages/cons_savings_iid/cons_savings_iid.bl",
)


@pytest.mark.parametrize("path", CORPUS)
def test_item_5_collection_equals_the_lessons(path):
    text = (ROOT / path).read_text(encoding="utf-8")
    expected = dataclasses.asdict(to_model_explorer(elaborate_stage(load_stage(str(ROOT / path)))))
    assert json.dumps(
        model.collection(elaborate_text(text, path)), ensure_ascii=False
    ) == json.dumps(expected, ensure_ascii=False)


@pytest.mark.parametrize("stage_name", ["tenure", "joined", "unjoined"])
def test_forward_display_names_the_native_measure_boundaries_of_tenure(stage_name):
    path = ROOT / "applications/durables/declaration/stages/tenure/tenure.bl"
    source = path.read_text(encoding="utf-8").replace("@stage: tenure", f"@stage: {stage_name}", 1)
    original = model.collection(elaborate_text(source, str(path)))
    snapshot = json.dumps(original, ensure_ascii=False)
    display = model.forward_display_collection(original)

    assert json.dumps(original, ensure_ascii=False) == snapshot
    assert [g for g in display["graphs"] if g["id"] != "forward"] == [
        g for g in original["graphs"] if g["id"] != "forward"
    ]
    before = next(g for g in original["graphs"] if g["id"] == "forward")
    after = next(g for g in display["graphs"] if g["id"] == "forward")
    native = {n["id"]: n for n in before["nodes"]}
    drawn = {n["id"]: n for n in after["nodes"]}
    expected = {
        "GraphInputs": ("Input measure", "outputsMetadata", [f"{stage_name}:measure:arvl"]),
        "GraphOutputs": (
            "Output measures",
            "inputsMetadata",
            [f"{stage_name}:measure:cntn:keep", f"{stage_name}:measure:cntn:adjust"],
        ),
    }
    assert list(native) == list(drawn)
    for node_id, node in native.items():
        shown = drawn[node_id]
        if node_id not in expected:
            assert shown == node
            continue
        title, side, measures = expected[node_id]
        assert shown["label"] == title
        assert [port["id"] for port in shown[side]] == measures
        assert all(
            {"key": "role", "value": "measure"} in port["attrs"] for port in shown[side]
        )
        assert "finite measures over the state spaces" in shown["description"]
        assert {k: v for k, v in shown.items() if k not in {"label", "description"}} == {
            k: v for k, v in node.items() if k != "label"
        }


def test_forward_boundary_display_names_only_native_ports():
    def port(id_, role, perch, field=None):
        attrs = [{"key": "role", "value": role}, {"key": "perch", "value": perch}]
        if field is not None:
            attrs.append({"key": "field", "value": field})
        return {"id": id_, "attrs": attrs}

    occurrence = "periods[0]/keeper_cons"
    entry = {
        "id": f"{occurrence}/GraphInputs",
        "namespace": occurrence,
        "inputsMetadata": [port(f"{occurrence}/joined:keeper_cons:dcsn:w_d", "state", "dcsn", "w_d")],
    }
    continuation = {
        "id": f"{occurrence}/GraphOutputs",
        "namespace": occurrence,
        "outputsMetadata": [port(f"{occurrence}/unjoined:keeper_cons:cntn:a", "state", "cntn", "a")],
    }
    mixed = {
        **entry,
        "inputsMetadata": [
            port(f"{occurrence}/joined:measure:dcsn", "measure", "dcsn"),
            *entry["inputsMetadata"],
        ],
    }
    assert model.forward_boundary_display(entry) is None
    assert model.forward_boundary_display(continuation) is None
    title, explanation = model.forward_boundary_display(mixed)
    assert title == "Input measure"
    assert "finite measures over the state spaces" in explanation

    operator = {**mixed, "id": f"{occurrence}/dcsn_to_cntn:Pushforward"}
    assert model.forward_boundary_display(operator) is None


# --- acceptance item 2 of stage P ---


def test_item_2_the_backend_defines_no_function_the_package_answers():
    import bellman.period
    import bellman.stage
    import bellman.trellis
    from bellman.factory import elaboration, model_explorer

    public = (
        set(bellman.stage.__all__) | set(bellman.period.__all__) | set(bellman.trellis.__all__)
    )
    defined = {
        name
        for name, value in vars(model).items()
        if inspect.isfunction(value) and value.__module__ == model.__name__
    }
    assert not defined & public
    answered = {
        name
        for module in (elaboration, model_explorer)
        for name, value in vars(module).items()
        if inspect.isfunction(value) and not name.startswith("_")
    }
    assert not defined & answered
    # the three namespaces, `bellman.refusals`, and
    # `bellman.factory.graph_records`, the module of the package that holds
    # the records of a view, from which the backend builds the record of the
    # perch overlays, as it did from the viewer's module
    accepted = {
        "bellman.stage",
        "bellman.period",
        "bellman.trellis",
        "bellman.refusals",
        "bellman.factory.graph_records",
        # the modules whose functions the entries record of a drawn graph
        # reads (`graph_entries`)
        "bellman.native.identity",
        "bellman.native.records",
        "bellman.stage.boxes",
        "bellman.stage.places",
        "bellman.stage.stage_answers",
        "bellman.syntax",
    }
    for statement in ast.walk(ast.parse(Path(model.__file__).read_text(encoding="utf-8"))):
        # the modules a statement imports; a relative import names a module
        # of the Workbench and none of the package
        if isinstance(statement, ast.ImportFrom):
            modules = [statement.module] if statement.level == 0 else []
        elif isinstance(statement, ast.Import):
            modules = [alias.name for alias in statement.names]
        else:
            continue
        for module in modules:
            # the package `bellman` itself or one of its modules, which
            # `bellman_workbench` and the viewer's `model_explorer` are not
            if module == "bellman" or module.startswith("bellman."):
                assert isinstance(statement, ast.ImportFrom) and module in accepted, module


# --- acceptance item 2 of unit A1 ---


def test_a1_item_2_counts_of_cons_are_the_objects(cons):
    found = model.counts(cons)
    # fourteen distinct wire identities, eleven backward and three forward;
    # no header of cons.bl lists a marginal value, so no wire carries one
    assert found == CONS_COUNTS
    assert len(cons.builder.bwd.list().names) == 3
    assert len(cons.builder.fwd.list().names) == 2
    assert model.counts(cons, model.collection(cons)) == found
    assert (
        model.elaborate_buffer((ROOT / CONS_PATH).read_text(encoding="utf-8"), CONS_PATH).counts
        == found
    )


def test_a1_item_2_refused_direction_is_total(entrepreneur_death):
    assert entrepreneur_death.stage is not None and entrepreneur_death.diagnostics == ()
    assert model.loop_state(entrepreneur_death) == "constructed, forward refused"
    stage = entrepreneur_death.stage
    found = model.counts(stage)
    print(found)
    assert found["wires_forward"] == 0 and found["blocks_forward"] == 2
    assert found["builders"] == 2 and found["wires"] == found["wires_backward"] == 10
    assert found["blocks"] == 4 and found["blocks_backward"] == 2
    assert set(model.refused_directions(stage)) == {"forward"}
    forward = next(g for g in model.collection(stage)["graphs"] if g["id"] == "forward")
    assert [node["id"] for node in forward["nodes"]] == ["forward:refused"]
    sheets = model.stage_sheets(stage)
    assert set(sheets) == {"view", "definitions", "variables", "obligations", "diagnostics"}
    assert all(sheets.values())
    assert "ready_for_interpretation   False" in sheets["diagnostics"]


# --- the buffer elaborated ---


def test_elaborate_buffer_answers_the_stage_and_its_counts(cons_text):
    result = model.elaborate_buffer(cons_text, CONS_PATH, revision=3)
    assert result.stage is not None
    assert result.diagnostics == ()
    assert result.revision == 3
    assert result.digest == result.stage.provenance["sha256"]
    assert result.counts == model.counts(result.stage)
    assert result.seconds > 0


def test_elaborate_buffer_syntax_refusal_at_line_18_column_15(cons_text):
    result = model.elaborate_buffer(edited(cons_text, 18, "    a = m_d - - c"), CONS_PATH)
    assert result.stage is None
    assert result.counts == {}
    (diagnostic,) = result.diagnostics
    # the span is the token `- c`, which the parser cannot read
    assert (diagnostic.file, diagnostic.line, diagnostic.column) == (CONS_PATH, 18, 15)
    assert (diagnostic.end_line, diagnostic.end_column, diagnostic.address) == (18, 18, None)
    assert (diagnostic.rule, diagnostic.kind, diagnostic.operation) == ("syntax", "refusal", "parse")
    assert diagnostic.message.startswith(
        "the file writes `- c` here, and the language admits `(`, a name, a number or `inf`"
    )
    assert diagnostic.write is None


def test_elaborate_buffer_name_refusal_at_line_30(cons_text):
    line = "    c      = q[>]                    :: [id=cons_choice]"
    result = model.elaborate_buffer(edited(cons_text, 30, line), CONS_PATH)
    (diagnostic,) = result.diagnostics
    assert (diagnostic.line, diagnostic.column, diagnostic.end_line, diagnostic.end_column) == (
        30,
        14,
        30,
        18,
    )
    assert diagnostic.rule == "name-in-scope"
    assert diagnostic.address == "policy.cons_choice"
    assert diagnostic.message.startswith(
        "the line mentions q[>], which the stage does not declare"
    )
    # the term parsed, so the counts hold its five blocks
    assert result.counts == {"blocks": 5}


def test_loop_state_answers_the_four_states(cons_text, entrepreneur_death):
    states = {
        "constructed": model.elaborate_buffer(cons_text, CONS_PATH),
        "not parsed": model.elaborate_buffer(
            edited(cons_text, 17, "    a = m_d - - c"), CONS_PATH
        ),
        "parsed, refused": model.elaborate_buffer(
            edited(cons_text, 30, "    c      = q[>]                    :: [id=cons_choice]"),
            CONS_PATH,
        ),
        "constructed, forward refused": entrepreneur_death,
    }
    for expected, elaboration in states.items():
        assert model.loop_state(elaboration) == expected
        assert expected in model.LOOP_STATES
    whole = model.elaborate_buffer(
        (ROOT / OLD_ENTREPRENEUR_PATH).read_text(encoding="utf-8"), OLD_ENTREPRENEUR_PATH
    )
    assert whole.stage is None and whole.diagnostics[0].rule == "not-constructed"
    assert model.loop_state(whole) == "parsed, refused"
    assert whole.counts == {"blocks": 5}
    # no corpus stage has its backward graph alone refused, so this state is
    # checked as a name only
    assert "constructed, backward refused" in model.LOOP_STATES


def test_refused_directions_of_entrepreneur_death(cons, entrepreneur_death):
    assert model.refused_directions(cons) == {}
    found = model.refused_directions(entrepreneur_death.stage)
    print(found)
    (refusal,) = found.values()
    assert list(found) == ["forward"]
    assert (refusal.line, refusal.column, refusal.end_line, refusal.end_column) == (
        17,
        1,
        17,
        165,
    )
    assert refusal.rule == "not-constructed"
    assert refusal.file == ENTREPRENEUR_DEATH_PATH
    assert refusal.address == f"{ENTREPRENEUR_DEATH_PATH}:17"
    assert refusal.message.startswith("the forward measures are not constructed")


def test_input_digests_name_the_text_and_the_bound_sources(cons, cons_text, pension_folder):
    found = model.input_digests(cons, cons_text)
    assert found == {"text": cons.provenance["sha256"]}
    values = {"β": 0.95, "ρ": 2.0, "r_f": 0.02, "r_p": 0.03, "χ_s": 0.1, "μ_w": 0.0, "σ_w": 0.2}
    origin = str(pension_folder / WORKER_SAVING)
    text = Path(origin).read_text(encoding="utf-8")
    bound = elaborate_text(text, origin).bind(values)
    digests = model.input_digests(bound, text)
    assert set(digests) == {"text", "calibration"}
    assert digests["calibration"] == bound.provenance["sources"]["calibration"]["sha256"]


# --- the view ---


def test_piece_of_a_field_diagram_node(cons):
    collection = model.collection(cons)
    block = model.piece(cons, "backward initial diagram", "policy", collection)
    assert block.kind == "block"
    assert block.attributes["kind"] == "block" and block.attributes["lines"] == "cons.bl 29–30"
    assert "policy" in block.card
    assert block.kernel == "" and block.block == "policy"
    field = model.piece(cons, "backward initial diagram", "cons:dcsn:c", collection)
    assert field.kind == "field"
    assert field.attributes["kind"] == "field" and field.attributes["perch"] == "dcsn"
    assert field.attributes["role"] == "control" and field.attributes["set"] == "ℝ₊₊"
    assert field.card == "" and field.kernel == "" and field.block == ""
    # the header that first lists c is dcsn_to_cntn's, line 16
    assert field.attributes["lines"] == "cons.bl 16"
    assert model.header_line_of(field.attributes) == 16
    with pytest.raises(KeyError):
        model.piece(cons, "backward initial diagram", "none", collection)


def test_edge_overlays_equal_the_second_file(cons, tmp_path):
    overlays = model.edge_overlays(cons)
    assert overlays["name"] == "perches" and overlays["type"] == "edge_overlays"
    assert [overlay["name"] for overlay in overlays["overlays"]] == [
        "arrival",
        "decision",
        "continuation",
    ]
    _, overlays_path = write_model_explorer(cons, tmp_path / "model-explorer")
    assert overlays == json.loads(Path(overlays_path).read_text(encoding="utf-8"))


# --- the folder ---


def test_open_folder_refuses_a_file(model_folder):
    with pytest.raises(ValueError):
        model.open_folder(model_folder / CONS)


def test_folder_tree_roles_and_hidden_names(scratch_folder):
    (scratch_folder / "model-explorer").mkdir()
    (scratch_folder / "model-explorer" / "cons.graph.json").write_text("{}")
    (scratch_folder / "__pycache__").mkdir()
    (scratch_folder / ".hidden.yml").write_text("a: 1\n")
    folder = model.open_folder(scratch_folder)
    tree = model.folder_tree(folder)
    entries = tree_entries(tree)
    roles = {path: entry["role"] for path, entry in entries.items()}
    assert roles[CONS] == "stage"
    assert roles["declaration/stages/cons/methods.bl"] == "methods"
    assert roles["declaration/stages/cons/cons.md"] == "other"
    assert "model-explorer" not in roles
    assert "__pycache__" not in roles
    assert ".git" not in roles
    assert ".hidden.yml" not in roles
    assert all(entry["children"] == [] for entry in entries.values() if entry["kind"] == "file")
    assert model.HIDDEN_NAMES == ("model-explorer", ".bellman", "__pycache__")


def test_a_folder_that_cannot_be_listed_stands_in_the_tree_without_children(tmp_path):
    shutil.copytree(ROOT / "applications/buffer-stock/declaration", tmp_path / "declaration")
    (tmp_path / "tax return 2025.pdf").write_bytes(b"")
    locked = tmp_path / "private"
    locked.mkdir()
    (locked / "letter.txt").write_text("", encoding="utf-8")
    locked.chmod(0)
    try:
        # the folder cannot be listed, as macOS refuses to list some folders
        with pytest.raises(PermissionError):
            list(locked.iterdir())
        entries = tree_entries(model.folder_tree(model.open_folder(tmp_path)))
    finally:
        locked.chmod(0o755)
    assert (entries["private"]["kind"], entries["private"]["children"]) == ("folder", [])
    assert {"declaration", "tax return 2025.pdf"} <= set(entries)


def test_folder_roles_of_a_registry(pension_folder):
    tree = model.folder_tree(model.open_folder(pension_folder))
    roles = {path: entry["role"] for path, entry in tree_entries(tree).items()}
    assert roles["declaration/trellis.yml"] == "trellis"
    assert roles["declaration/period.yml"] == "period"
    assert roles["declaration/spec.yml"] == "recipe"
    assert roles[WORKER_SAVING] == "stage"


def test_git_marks_after_a_change_and_a_new_file(scratch_folder):
    folder = model.open_folder(scratch_folder)
    assert folder.git_root == scratch_folder.resolve()
    assert model.git_marks(folder) == {}
    assert model.git_summary(folder) == "git: 0 modified"
    (scratch_folder / CONS).write_text("@stage: cons\n", encoding="utf-8")
    (scratch_folder / "new.bl").write_text("@stage: new\n", encoding="utf-8")
    assert model.git_marks(folder) == {CONS: " M", "new.bl": "??"}
    assert model.git_summary(folder) == "git: 1 modified"
    marks = {path: entry["git"] for path, entry in tree_entries(model.folder_tree(folder)).items()}
    assert marks[CONS] == " M" and marks["new.bl"] == "??" and marks[PORT] == ""


def test_git_outside_a_repository(tmp_path):
    (tmp_path / "plain").mkdir()
    folder = model.open_folder(tmp_path / "plain")
    assert folder.git_root is None
    assert model.git_marks(folder) == {}
    assert model.git_summary(folder) == "git: not a repository"


def test_git_commit_records_the_named_files_only(scratch_folder):
    folder = model.open_folder(scratch_folder)
    (scratch_folder / CONS).write_text("@stage: cons\n", encoding="utf-8")
    (scratch_folder / PORT).write_text("@stage: port\n", encoding="utf-8")
    result = model.git_commit(folder, "cons changed", [CONS])
    assert result.ok, result.sentence
    assert model.git_marks(folder) == {PORT: " M"}
    assert not model.git_commit(folder, "nothing", []).ok
    # the repository of the scratch folder has no remote, so the push fails
    pushed = model.git_push(folder)
    assert not pushed.ok and pushed.sentence


# --- the file on disk ---


def test_read_file_and_save_file_round_trip(scratch_folder):
    folder = model.open_folder(scratch_folder)
    read = model.read_file(folder, CONS)
    assert read.digest == hashlib.sha256(read.text.encode("utf-8")).hexdigest()
    text = read.text + "# one more line\n"
    saved = model.save_file(folder, CONS, text, read.digest)
    assert saved.saved and saved.reason is None and saved.text is None
    assert model.read_file(folder, CONS) == model.FileText(text, saved.digest)


def test_save_file_renames_a_temporary_file_and_leaves_none_behind(scratch_folder):
    folder = model.open_folder(scratch_folder)
    path = scratch_folder / CONS
    before = path.stat().st_ino
    read = model.read_file(folder, CONS)
    saved = model.save_file(folder, CONS, read.text + "# renamed over\n", read.digest)
    assert saved.saved
    assert path.read_text(encoding="utf-8") == read.text + "# renamed over\n"
    assert [p.name for p in path.parent.iterdir() if p.name.startswith(".cons.bl.")] == []
    assert path.stat().st_ino != before


def test_save_file_with_a_stale_digest_writes_nothing(scratch_folder):
    folder = model.open_folder(scratch_folder)
    read = model.read_file(folder, CONS)
    other = read.text + "# written by another tool\n"
    (scratch_folder / CONS).write_text(other, encoding="utf-8")
    result = model.save_file(folder, CONS, read.text + "# mine\n", read.digest)
    assert not result.saved
    assert result.reason == "the file changed on disk"
    assert (
        result.text == other and result.digest == hashlib.sha256(other.encode("utf-8")).hexdigest()
    )
    assert (scratch_folder / CONS).read_text(encoding="utf-8") == other


def test_save_file_after_utime_keeps_the_mismatch(scratch_folder):
    folder = model.open_folder(scratch_folder)
    path = scratch_folder / CONS
    before = path.stat()
    read = model.read_file(folder, CONS)
    path.write_text(read.text + "# changed\n", encoding="utf-8")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_mtime_ns == before.st_mtime_ns
    result = model.save_file(folder, CONS, read.text, read.digest)
    assert not result.saved and result.reason == "the file changed on disk"


def test_save_file_of_a_new_file_takes_digest_none(scratch_folder):
    folder = model.open_folder(scratch_folder)
    first = model.save_file(folder, "fresh.bl", "@stage: fresh\r\n", None)
    assert first.saved
    assert model.read_file(folder, "fresh.bl").text == "@stage: fresh\r\n"
    second = model.save_file(folder, "fresh.bl", "@stage: fresh\n", None)
    assert not second.saved and second.text == "@stage: fresh\r\n"


# --- blocks and boxes ---


def test_block_at_reads_the_packages_spans(cons_text):
    spans = source_spans(cons_text, CONS_PATH)
    assert (spans["policy"].line, spans["policy"].end_line) == (29, 31)
    assert model.block_at(spans, 30) == "policy"
    assert model.block_at(spans, 2) is None
    assert model.block_at(spans, 12) == "arvl_to_dcsn"


def test_nodes_of_block_lists_the_nodes_born_in_a_block(cons):
    collection = model.collection(cons)
    backward = next(graph for graph in collection["graphs"] if graph["id"] == "backward")
    assert [node["id"] for node in backward["nodes"]] == list(BACKWARD_IDS)
    assert model.nodes_of_block(collection, "backward", "policy") == [
        "policy:Pullback",
        "policy.optimality:Aggregation",
        "policy.optimality:Argmax",
        "policy:Evaluation",
    ]
    assert model.nodes_of_block(collection, "forward", "arvl_to_dcsn") == [
        "arvl_to_dcsn:Pushforward"
    ]


def test_piece_of_the_pullback(cons):
    handle = cons.builder.bwd.primitives["cntn_to_dcsn:Pullback"]
    found = model.piece(cons, "backward", "cntn_to_dcsn:Pullback")
    assert found.kind == "box"
    assert found.card == str(handle.math)
    # the law a = m_d - c of cons.bl, with m_d in Xm, c in ℝ₊₊, a in Xa and
    # the feasible set Γ(m_d) of c
    assert found.kernel == handle.kernel.math == (
        "𝑔≻ : (m_d : Xm, c : ℝ₊₊) → Xa,  c ∈ Γ(m_d)\na = 𝑔≻(m_d, c) = m_d − c"
    )
    assert found.attributes == box_attributes(cons, "backward", handle.box)
    assert found.attributes["kind"] == "Pullback"
    assert (found.address, found.block) == ("cntn_to_dcsn", "cntn_to_dcsn")
    assert found.signature == str(handle.signature())
    line = model.piece(cons, "backward", "policy.optimality:Argmax")
    assert (line.address, line.block) == ("policy.optimality", "policy")
    forward = model.piece(cons, "forward", "arvl_to_dcsn:Pushforward")
    assert forward.direction == "forward" and forward.block == "arvl_to_dcsn"
    with pytest.raises(KeyError):
        model.piece(cons, "backward", "none:Pullback")


# the branching stages of three applications, each with a pullback of one
# branch: the durables model's tenure choice, whose branch `keep` writes
# three of the five fields the law of motion defines; the retirement
# model's choice, whose branch `work` writes one of two; and the
# Cagetti–De Nardi old agent's choice, whose branch `retiree` writes one of
# three and reads no `θ`
BRANCH_BOXES = (
    ("applications/durables/declaration/stages/tenure/tenure.bl", "cntn_to_dcsn:Pullback:keep"),
    (
        "applications/retirement-choice/declaration/stages/ret_choice/ret_choice.bl",
        "policy:Pullback:work",
    ),
    (
        "applications/cagetti-denardi-2006/declaration/stages/old_choice/old_choice.bl",
        "cntn_to_dcsn:Pullback:retiree",
    ),
)


def test_k_the_kernel_of_a_box_of_one_branch_is_that_branch_s_part_of_the_law_of_motion():
    for path, node_id in BRANCH_BOXES:
        stage = elaborate_text((ROOT / path).read_text(encoding="utf-8"), path)
        kernel = stage.builder.bwd.primitives[node_id].kernel
        found = model.piece(stage, "backward", node_id)
        assert kernel.section is not None, node_id
        assert found.kernel == kernel.section.math, node_id
        assert "d" in kernel.arguments and "d" not in kernel.section.arguments, node_id
        rule, *_ = (value for key, value in found.attributes.items() if key.startswith("rule"))
        assert kernel.section.name in rule
    stage = elaborate_text((ROOT / BRANCH_BOXES[0][0]).read_text(encoding="utf-8"), "tenure.bl")
    for direction, node_id in (
        ("backward", "cntn_to_dcsn:Aggregation"),
        ("forward", "dcsn_to_cntn:Pushforward"),
    ):
        graph = stage.builder.bwd if direction == "backward" else stage.builder.fwd
        kernel = graph.primitives[node_id].kernel
        assert kernel.section is None
        assert model.piece(stage, direction, node_id).kernel == kernel.math


def test_piece_source_lines_and_definitions_of_the_aggregation(cons):
    found = model.piece(cons, "backward", "cntn_to_dcsn:Aggregation")
    print(found.source_lines, found.definitions)
    assert [line for line, _ in found.source_lines] == [21]
    assert found.source_lines[0][1].startswith("V        = 𝑢(c) + V[>]")
    lines = {name: line for name, _, line in found.definitions}
    assert lines["𝑢"] == 8 and lines["ρ"] == 6
    assert ("𝑔≻", "cons:g:dcsn_to_cntn", 17) in found.definitions
    assert all(identity.startswith("cons:") for _, identity, _ in found.definitions)
    evaluation = model.piece(cons, "backward", "cntn_to_dcsn:Evaluation")
    assert [line for line, _ in evaluation.source_lines] == [22]
    assert evaluation.source_lines[0][1].startswith("D_{m_d}V = 𝑑𝑢(c)")
    assert {name: line for name, _, line in evaluation.definitions}["𝑑𝑢"] == 9


def test_piece_definitions_name_a_set_with_category_codes_once():
    text = (
        "@stage: household_status\n"
        "β : (0,1)\n"
        "HouseholdStatus := {i : ℤ | i >= 0, i <= 1} :: [!categories, newborn=0, old=1]\n"
        "n : HouseholdStatus\n"
        "n_next : HouseholdStatus\n"
        "[id=dcsn_to_cntn, (n) : !dcsn -> (n_next) : !cntn] { n_next = 1 }\n"
        "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] "
        "{ V = 100 - 120*n + β*V[>] }\n"
    )
    # a set marked `!categories` denotes two objects, the set and its category
    # map, under one identity
    found = model.piece(elaborate_text(text, "t.bl"), "forward", "dcsn_to_cntn:Pushforward")
    named = [(name, line) for name, _, line in found.definitions if name == "HouseholdStatus"]
    assert named == [("HouseholdStatus", 3)]


def test_piece_ports_of_a_box(cons):
    found = model.piece(cons, "backward", "cntn_to_dcsn:Aggregation")
    (input_row,) = found.ports["inputs"]
    assert set(input_row) == {"label", "perch", "type", "role"}
    assert (input_row["perch"], input_row["type"], input_row["role"]) == (
        "cntn",
        "(m_d : Xm) → [−∞, ∞)",
        "value",
    )
    assert input_row["label"] == "𝑉≻(𝑔≻(m_d, 𝑐∼(m_d)))"
    assert [row["perch"] for row in found.ports["outputs"]] == [""]
    assert [row["type"] for row in found.ports["outputs"]] == ["(m_d : Xm) → [−∞, ∞)"]


def test_piece_of_a_layer(cons):
    found = model.piece(cons, "backward", "policy___group___")
    handle = cons.builder.bwd["policy"]
    assert found.kind == "layer"
    assert found.card == str(handle.math)
    assert found.signature == str(handle.signature())
    assert set(found.attributes) == {"inputs", "outputs", "feasible set", "parameter"}
    assert found.attributes["feasible set"] == "Γ(x : ℝ₊₊) := (0, x]"
    assert found.attributes["parameter"] == "ρ : [1, inf), unbound"
    assert (found.address, found.block) == ("policy", "policy")
    assert found.kernel == ""
    forward = model.piece(cons, "forward", "dcsn_to_cntn___group___")
    assert forward.card == str(cons.builder.fwd["dcsn_to_cntn"].math)


def test_piece_of_the_inputs_and_outputs_nodes(cons):
    for direction, word in (("backward", "bwd"), ("forward", "fwd")):
        signature = str(getattr(cons.builder, word).signature())
        inputs = model.piece(cons, direction, "GraphInputs")
        outputs = model.piece(cons, direction, "GraphOutputs")
        assert inputs.signature == outputs.signature == signature
        assert list(inputs.attributes) == ["inputs"] and list(outputs.attributes) == ["outputs"]
        assert inputs.card == inputs.kernel == inputs.block == ""
    # no header of `cons.bl` lists a marginal value, so the backward graph
    # takes 𝑉≻ alone
    assert model.piece(cons, "backward", "GraphInputs").attributes["inputs"] == (
        "𝑉≻ : (a : Xa) → [−∞, ∞)"
    )


def test_piece_of_the_refusing_node(entrepreneur_death):
    stage = entrepreneur_death.stage
    found = model.piece(stage, "forward", "forward:refused")
    assert found.kind == "refusal"
    assert found.card.startswith("the forward measures are not constructed")
    assert (found.attributes["line"], found.attributes["column"]) == (17, 1)
    assert found.attributes["rule"] == "not-constructed"
    assert found.attributes["refusal"].startswith(f"{ENTREPRENEUR_DEATH_PATH}:17:1-17:165:")
    assert found.address == f"{ENTREPRENEUR_DEATH_PATH}:17"
    with pytest.raises(KeyError):
        model.piece(stage, "forward", "arvl_to_dcsn:Pushforward")
    with pytest.raises(KeyError):
        model.piece(stage, "backward", "backward:refused")


def test_block_record_of_each_direction(cons):
    assert model.block_record(cons, "policy") == str(cons.initial.backward["policy"].math)
    assert model.block_record(cons, "dcsn_to_cntn") == str(
        cons.initial.forward["dcsn_to_cntn"].math
    )
    with pytest.raises(KeyError):
        model.block_record(cons, "none")


def test_boxes_reading_lines_8_and_17(cons):
    # line 17 of cons.bl writes the law of motion `a = m_d - c`, and line 8
    # declares 𝑢
    at_17 = model.boxes_reading(cons, 17)
    at_8 = model.boxes_reading(cons, 8)
    print(at_17, at_8)
    assert "cntn_to_dcsn:Pullback" in at_17 and "dcsn_to_cntn:Pushforward" in at_17
    assert "cntn_to_dcsn:Aggregation" in at_8
    assert "arvl_to_dcsn:Pushforward" not in at_17
    assert model.boxes_reading(cons, 2) == []
    assert model.boxes_reading(cons, 20) == ["cntn_to_dcsn:Aggregation"]


def test_stage_sheets_print_the_five_sheets(cons):
    sheets = model.stage_sheets(cons)
    assert sheets["view"] == str(cons.view())
    assert sheets["definitions"] == str(cons.definitions.list())
    assert sheets["variables"] == str(cons.variables())
    assert sheets["obligations"] == str(cons.obligations())
    assert sheets["diagnostics"] == str(cons.diagnostics())
    assert "ready_for_interpretation   True" in sheets["diagnostics"]


def test_occurrences_of_c(cons_text):
    found = model.occurrences(cons_text, "c")
    assert found[:4] == [(8, 3), (8, 15), (9, 4), (9, 16)]
    assert (16, 25) in found and (17, 15) in found and (20, 47) in found
    assert (22, 19) in found and (29, 53) in found and (30, 5) in found
    assert len(found) == 11
    lines = cons_text.split("\n")
    assert all(lines[line - 1][column - 1] == "c" for line, column in found)
    # column 9 of line 1 is the `c` of `cons`, which is no whole word
    assert (1, 9) not in found
    assert model.occurrences(cons_text, "m_d") == [
        (12, 48),
        (13, 5),
        (16, 20),
        (17, 9),
        (22, 8),
        (30, 29),
    ]


# --- the name under the cursor (unit B) ---


def test_name_at_reads_the_word_under_the_cursor(cons_text):
    # a name holds the column or ends just before it; on line 6, column 2 is
    # the space after ρ and column 6 is the number 1
    assert model.name_at(cons_text, 6, 1) == "ρ" and model.name_at(cons_text, 6, 2) == "ρ"
    assert model.name_at(cons_text, 8, 1) == "𝑢"
    assert model.name_at(cons_text, 6, 6) is None
    assert model.name_at(cons_text, 2, 1) is None and model.name_at(cons_text, 99, 1) is None


def test_name_at_answers_no_name_in_the_text_of_a_note_or_after_a_comment_sign():
    line = '(b_k, b_d) :: [id=debt_note, "outstanding debt, b_k"]   # from: rent_cons'
    text = f"@stage: keep\n{line}\n"

    def at(word: str, after: int = 0) -> str | None:
        return model.name_at(text, 2, line.index(word, after) + 1)

    # the names of the subject and of the entry `id`, outside every quote
    assert (at("b_k"), at("b_d"), at("debt_note")) == ("b_k", "b_d", "debt_note")
    # the words of the note, a name of the model among them, and the words
    # after `#`
    assert (at("outstanding"), at("debt", line.index('"')), at("b_k", 2)) == (None,) * 3
    assert (at("from"), at("rent_cons")) == (None, None)
    # a quoted string of a line with no `::` is no note
    assert model.name_at('[id=p, "method = egm"] {', 1, 10) == "method"
    # an escaped quotation mark inside a note does not end it
    escaped = '(b_k, b_d) :: ["the \\"risky\\" share of b_k"]'
    words = [
        model.name_at(escaped, 1, escaped.index(word) + 1) for word in ("risky", "share", "b_d")
    ]
    assert words == [None, None, "b_d"]


def test_name_report_lists_the_occurrences_the_declaration_first_and_the_boxes_that_depend_on_it(
    cons, cons_text
):
    collection = model.collection(cons)
    rho = model.name_report(cons, collection, cons_text, "ρ")
    assert rho.declaration == 6 and rho.occurrences[0] == (6, 1) and len(rho.occurrences) == 4
    # the two aggregations hold ρ in their kernels' `parameters`; the other
    # four boxes reach it through the definitions of the values their wires
    # carry, which call 𝑢 or 𝑑𝑢
    assert rho.boxes == [
        ("cntn_to_dcsn:Aggregation", "backward"),
        ("cntn_to_dcsn:Evaluation", "backward"),
        ("dcsn_to_arvl:Pullback", "backward"),
        ("policy.optimality:Aggregation", "backward"),
        ("policy.optimality:Argmax", "backward"),
        ("policy:Evaluation", "backward"),
    ]
    field = model.name_report(cons, collection, cons_text, "m_d")
    assert field.declaration == 12 and field.occurrences[0] == (12, 48)
    assert ("dcsn_to_cntn:Pushforward", "forward") in field.boxes
    assert ("cntn_to_dcsn:Aggregation", "backward") in field.boxes
    assert model.name_report(cons, collection, cons_text, "𝑢").declaration == 8


def test_name_report_of_a_word_the_stage_declares_nowhere(cons, cons_text):
    report = model.name_report(cons, model.collection(cons), cons_text, "argmax_")
    assert report == model.NameReport("argmax_", None, [(30, 14)], [])


def test_name_report_matches_a_field_a_kernel_writes_with_its_perch_mark(cons, cons_text):
    report = model.name_report(cons, model.collection(cons), cons_text, "a")
    assert report.declaration == 16
    assert ("dcsn_to_cntn:Pushforward", "forward") in report.boxes
    assert ("cntn_to_dcsn:Pullback", "backward") in report.boxes


@pytest.fixture(scope="module")
def sa_savings() -> tuple:
    """The text of sa_savings.bl, its stage and the stage's collection: one
    construction for the tests of its name reports, which write none."""
    text = (ROOT / SA_SAVINGS_PATH).read_text(encoding="utf-8")
    stage = elaborate_text(text, SA_SAVINGS_PATH)
    return text, stage, model.collection(stage)


def test_name_report_reads_a_shocks_declaration_from_the_record_of_its_distribution(sa_savings):
    text, stage, collection = sa_savings
    shock = model.name_report(stage, collection, text, "Ψ")
    # lines 14 and 12 write the distributions of Ψ and ν, and lines 13 and 11
    # type them
    assert shock.declaration == 14 and shock.occurrences[0] == (14, 1)
    # the header at line 18 reads Ψ and is not its declaration
    assert shock.declaration != 18 and (18, 48) in shock.occurrences[1:]
    other = model.name_report(stage, collection, text, "ν")
    assert other.declaration == 12 and other.occurrences[0] == (12, 1)


def test_name_report_reads_a_multiplier_s_declaration_from_its_card():
    text = (ROOT / CONS_OBS_PATH).read_text(encoding="utf-8")
    stage = elaborate_text(text, CONS_OBS_PATH)
    report = model.name_report(stage, model.collection(stage), text, "μ")
    # line 32 of cons_obs.bl declares μ[>] in the body of the block `policy`,
    # and no header lists it
    assert report.declaration == 32 and report.occurrences[0] == (32, 5)


def test_name_report_reads_the_definitions_a_box_s_record_names_by_identity(sa_savings):
    text = (ROOT / BUFFER_STOCK_PATH).read_text(encoding="utf-8")
    stage = elaborate_text(text, BUFFER_STOCK_PATH)
    sigma = model.name_report(stage, model.collection(stage), text, "σ_ψ")
    assert ("dcsn_to_arvl.value:Expectation:1", "backward") in sigma.boxes
    text, stage, collection = sa_savings
    shock = model.name_report(stage, collection, text, "Ψ")
    assert {
        ("cntn_to_dcsn.risk_ce:Expectation:1", "backward"),
        ("policy.objective:Expectation:2", "backward"),
        ("dcsn_to_cntn:ShockDraw:Ψ", "forward"),
    } <= set(shock.boxes)
    other = model.name_report(stage, collection, text, "ν")
    assert {
        ("cntn_to_dcsn.ambiguity_ce:Expectation:1", "backward"),
        ("policy.objective:Expectation:1", "backward"),
        ("dcsn_to_cntn:ShockDraw:ν", "forward"),
    } <= set(other.boxes)


# --- the classification table (unit T) ---


def test_t_item_1_the_three_tables_list_the_fields_of_cons(cons, cons_text):
    groups = model.classification(cons, source_spans(cons_text, CONS_PATH))
    assert [(group.perch, group.branch) for group in groups] == [
        ("arvl", None),
        ("dcsn", None),
        ("cntn", None),
    ]
    assert [[(r.field, r.set, r.role, r.line) for r in group.rows] for group in groups] == [
        [
            ("m", "Xm", "state", 12),
            ("l", "ℝ₊", "state", 12),
            ("V[<]", "ℝ", "!vlu", 25),
        ],
        [
            ("m_d", "Xm", "state", 12),
            ("c", "ℝ₊₊", "!ctrl", 16),
            ("V", "[-inf, inf)", "!vlu", 20),
        ],
        [
            ("a", "Xa", "state", 16),
            ("V[>]", "[-inf, inf)", "!vlu", 20),
        ],
    ]
    for group in groups:
        assert [row.identity for row in group.rows] == [
            str(identity)
            for identity, sort in cons.variables().items()
            if sort.perch == group.perch
        ]
    c = next(row for row in groups[1].rows if row.identity == "cons:dcsn:c")
    assert c.stem == "c"
    assert [
        (listing.at.line, listing.name, listing.role is not None, listing.domain is not None)
        for listing in c.listings
    ] == [(16, "c", True, True), (20, "c", False, False), (29, "c", True, True)]


def test_the_tables_list_an_auxiliary_variable_that_a_header_lists_and_no_local_one():
    text = (ROOT / NATURAL_PATH).read_text(encoding="utf-8")
    stage = Stage(load_stage(str(ROOT / NATURAL_PATH)))
    stage.bind(str(ROOT / NATURAL_CALIBRATION)).bind([str(ROOT / NATURAL_EGM_METHODS)])
    groups = model.classification(stage.methodized, source_spans(text, NATURAL_PATH))
    # the endogenous grid method defines the local auxiliary variables c[>] and
    # m[>], which no header lists
    assert [
        (group.perch, row.field, row.set)
        for group in groups
        for row in group.rows
        if row.role == "!aux"
    ] == [("arvl", "h_min[<]", "ℝ₊"), ("dcsn", "h_min", "ℝ₊"), ("cntn", "h_min[>]", "ℝ₊")]


def test_t_the_side_that_takes_a_new_field_and_the_completions_of_cons(cons, cons_text):
    groups = model.classification(cons, source_spans(cons_text, CONS_PATH))

    def where(target):
        last = None if target.last is None else (target.last.end_line, target.last.end_column)
        return (target.at.line, target.at.column, last, target.bare, target.name_alone)

    # a table of one group declares a new field of each class on one side,
    # and lists a decision state by its name on a second side (L-D1)
    assert [
        {kind: [where(t) for t in targets] for kind, targets in group.targets.items()}
        for group in groups
    ] == [
        {
            "state": [(12, 19, (12, 34), False, False)],
            "value": [(25, 34, (25, 50), False, False)],
        },
        {
            "state": [(12, 47, (12, 56), False, False), (16, 19, (16, 40), False, True)],
            "control": [(16, 19, (16, 40), False, False)],
            "value": [(20, 61, (20, 84), False, False)],
        },
        {
            "state": [(16, 53, (16, 60), False, False)],
            "value": [(20, 19, (20, 48), False, False)],
        },
    ]
    assert [model.add_roles(group) for group in groups] == [
        ("state", "!vlu", "!aux"),
        ("state", "!ctrl", "!vlu", "!aux"),
        ("state", "!vlu", "!aux"),
    ]
    assert model.set_completions(cons) == (
        "Xm",
        "Xa",
        "ℝ",
        "ℝ₊",
        "ℝ₊₊",
        "ℤ",
        "ℕ",
        "ℝ̄",
        "ℝ_{+∞}",
        "ℝ_{-∞}",
        "ℝ_{±∞}",
    )
    assert model.ROLE_CHOICES == ("state", "!ctrl", "!vlu", "!aux")
    assert set(model.ROLE_CLASS) == set(ROLE_WORD) - {"shock"}


def test_t_the_tables_are_total_when_the_forward_graph_is_refused(entrepreneur_death):
    text = (ROOT / ENTREPRENEUR_DEATH_PATH).read_text(encoding="utf-8")
    groups = model.classification(
        entrepreneur_death.stage, source_spans(text, ENTREPRENEUR_DEATH_PATH)
    )
    assert [group.perch for group in groups[:2]] == ["arvl", "dcsn"]
    # a new state or control is declared on a side of a forward builder,
    # and the forward graph is refused, so these tables take values alone
    assert [sorted(group.targets) for group in groups[:2]] == [["value"], ["value"]]
    assert all(row.listings for group in groups[:2] for row in group.rows)
    assert [row.field for row in groups[0].rows] == ["a_ed", "θ_ed", "V[<]"]


def test_t_item_2_a_set_cell_rewrites_every_declaration_and_nothing_else(cons, cons_text):
    groups = model.classification(cons, source_spans(cons_text, CONS_PATH))
    edits = model.classification_edits(
        groups, {"kind": "set", "identity": "cons:cntn:V", "value": "ℝ"}
    )
    assert edits == (
        model.Replacement(20, 27, 20, 38, "ℝ"),
        model.Replacement(29, 21, 29, 32, "ℝ"),
    )
    after = applied(cons_text, edits)
    assert changed_lines(cons_text, after) == [20, 29]
    assert after.split("\n")[19] == (
        "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, c) : !cntn -> "
        "(V : [-inf, inf) @ !vlu) : !dcsn] {"
    )
    found = model.elaborate_buffer(after, CONS_PATH)
    again = model.classification(found.stage, source_spans(after, CONS_PATH))
    assert [row.set for row in again[2].rows if row.identity == "cons:cntn:V"] == ["ℝ"]


def test_t_a_field_declared_with_two_sets_is_rewritten_in_both():
    path = (
        "applications/consumption-savings-iid/declaration/stages/cons_savings_iid/"
        "cons_savings_iid.bl"
    )
    text = (ROOT / path).read_text(encoding="utf-8")
    stage = model.elaborate_buffer(text, path).stage
    groups = model.classification(stage, source_spans(text, path))
    row = next(row for row in groups[1].rows if row.stem == "c")
    # c is declared ℝ₊ on line 24 and ℝ₊₊ on line 33, and its row prints the
    # meet
    assert (row.set, row.line) == ("ℝ₊₊", 24)
    edits = model.classification_edits(
        groups, {"kind": "set", "identity": row.identity, "value": "ℝ"}
    )
    assert edits == (
        model.Replacement(24, 35, 24, 37, "ℝ"),
        model.Replacement(33, 47, 33, 50, "ℝ"),
    )


def test_t_a_role_cell_rewrites_or_writes_the_role_word(cons, cons_text):
    groups = model.classification(cons, source_spans(cons_text, CONS_PATH))

    def edits(identity, kind, value):
        change = {"kind": kind, "identity": identity, "value": value}
        return model.classification_edits(groups, change)

    assert edits("cons:cntn:V", "role", "state") == (
        model.Replacement(20, 41, 20, 45, "!state"),
        model.Replacement(29, 35, 29, 39, "!state"),
    )
    assert edits("cons:arvl:m", "role", "!ctrl") == (
        model.Replacement(12, 26, 12, 26, " @ !ctrl"),
    )
    assert edits("cons:arvl:m", "role", "state") == ()


def test_t_a_field_no_block_header_declares_is_refused(cons_text):
    # the language admits a variable declared at the top level of the file,
    # and the table writes into block headers alone
    header_13 = "[id=arvl_to_dcsn, (m) : !arvl -> (m_d : Xm) : !dcsn] {"
    on_top = edited(edited(cons_text, 7, "m : Xm"), 12, header_13)
    for text, declared in ((on_top, "Xm"), (edited(cons_text, 12, header_13), "")):
        groups = model.classification(
            model.elaborate_buffer(text, CONS_PATH).stage, source_spans(text, CONS_PATH)
        )
        m = groups[0].rows[0]
        assert (m.field, m.set, m.line) == ("m", declared, 12)
        assert [(x.domain, x.role, x.perch) for x in m.listings] == [(None, None, None)]
        for kind, value in (("set", "ℝ₊"), ("role", "!ctrl")):
            change = {"kind": kind, "identity": m.identity, "value": value}
            with pytest.raises(ValueError, match="^no block header declares m$"):
                model.classification_edits(groups, change)


def test_t_a_set_or_a_role_no_header_declaration_writes_is_refused(cons_text):
    c = {"identity": "cons:dcsn:c"}
    set_on_top = (
        edited(cons_text, 7, "c : ℝ₊₊")
        .replace("c : !ctrl @ ℝ₊₊", "c : !ctrl")
        .replace("c : ℝ₊₊ @ !ctrl", "c : !ctrl")
    )
    groups = model.classification(
        model.elaborate_buffer(set_on_top, CONS_PATH).stage, source_spans(set_on_top, CONS_PATH)
    )
    with pytest.raises(ValueError, match="^the set of c is written outside its block headers$"):
        model.classification_edits(groups, {**c, "kind": "set", "value": "ℝ₊"})
    assert model.classification_edits(groups, {**c, "kind": "role", "value": "!vlu"}) == (
        model.Replacement(16, 29, 16, 34, "!vlu"),
        model.Replacement(29, 57, 29, 62, "!vlu"),
    )
    role_on_top = (
        edited(cons_text, 7, "c : !ctrl")
        .replace("c : !ctrl @ ℝ₊₊", "c : ℝ₊₊")
        .replace("c : ℝ₊₊ @ !ctrl", "c : ℝ₊₊")
    )
    groups = model.classification(
        model.elaborate_buffer(role_on_top, CONS_PATH).stage, source_spans(role_on_top, CONS_PATH)
    )
    for value in ("!vlu", "state"):
        change = {**c, "kind": "role", "value": value}
        with pytest.raises(ValueError, match="^the role of c is written outside its block"):
            model.classification_edits(groups, change)
    assert model.classification_edits(groups, {**c, "kind": "set", "value": "ℝ₊"}) == (
        model.Replacement(16, 29, 16, 32, "ℝ₊"),
        model.Replacement(29, 57, 29, 60, "ℝ₊"),
    )
    # without `!vlu`, V[>] is still a value: the role belongs to the name V,
    # which carries `!vlu` on line 20 and, as V[<], on line 25
    unmarked = cons_text.replace("V[>] : [-inf, inf) @ !vlu", "V[>] : [-inf, inf)")
    groups = model.classification(
        model.elaborate_buffer(unmarked, CONS_PATH).stage, source_spans(unmarked, CONS_PATH)
    )
    v = next(row for row in groups[2].rows if row.identity == "cons:cntn:V")
    assert v.role == "!vlu" and [listing.role for listing in v.listings] == [None, None]
    change = {"kind": "role", "identity": v.identity, "value": "!ctrl"}
    with pytest.raises(ValueError, match=r"^the role of V\[>\] is written outside its block"):
        model.classification_edits(groups, change)


def test_t_a_field_with_no_set_takes_one_where_a_header_declares_it(cons, cons_text):
    text = cons_text.replace("c : !ctrl @ ℝ₊₊", "c : !ctrl").replace(
        "c : ℝ₊₊ @ !ctrl", "c : !ctrl"
    )
    groups = model.classification(
        model.elaborate_buffer(text, CONS_PATH).stage, source_spans(text, CONS_PATH)
    )
    c = next(row for row in groups[1].rows if row.identity == "cons:dcsn:c")
    assert (c.set, c.role) == ("", "!ctrl")
    change = {"kind": "set", "identity": c.identity, "value": "ℝ₊₊"}
    edits = model.classification_edits(groups, change)
    assert edits == (
        model.Replacement(16, 29, 16, 29, "ℝ₊₊ @ "),
        model.Replacement(29, 57, 29, 57, "ℝ₊₊ @ "),
    )
    again = model.elaborate_buffer(applied(text, edits), CONS_PATH).stage
    assert str(again.variables()) == str(cons.variables())


def test_t_item_3_add_field_writes_the_header_the_rule_names(cons, cons_text):
    groups = model.classification(cons, source_spans(cons_text, CONS_PATH))

    def added(perch, field, written, role):
        change = {
            "kind": "add",
            "perch": perch,
            "branch": None,
            "field": field,
            "set": written,
            "role": role,
        }
        return model.classification_edits(groups, change)

    edits = added("dcsn", "h", "ℝ₊", "state")
    assert edits == (
        model.Replacement(12, 56, 12, 56, ", h : ℝ₊"),
        model.Replacement(16, 40, 16, 40, ", h"),
    )
    after = applied(cons_text, edits)
    assert after.split("\n")[11] == (
        "[id=arvl_to_dcsn, (m : Xm, l : ℝ₊) : !arvl -> (m_d : Xm, h : ℝ₊) : !dcsn] {"
    )
    assert model.elaborate_buffer(after, CONS_PATH).diagnostics[0].rule == "output-defined"
    edits = added("cntn", "h", "ℝ₊", "state")
    after = applied(cons_text, edits)
    assert after.split("\n")[15].endswith("-> (a : Xa, h : ℝ₊) : !cntn] {")
    assert model.elaborate_buffer(after, CONS_PATH).diagnostics[0].rule == "output-defined"
    assert added("dcsn", "k", "ℝ₊", "!ctrl") == (
        model.Replacement(16, 40, 16, 40, ", k : ℝ₊ @ !ctrl"),
    )
    edits = added("cntn", "W[>]", "ℝ", "!vlu")
    assert edits == (model.Replacement(20, 48, 20, 48, ", W[>] : ℝ @ !vlu"),)
    assert model.elaborate_buffer(applied(cons_text, edits), CONS_PATH).stage is not None
    with pytest.raises(ValueError, match="^c is already declared on line 16$"):
        added("dcsn", "c", "ℝ₊", "!ctrl")
    with pytest.raises(ValueError, match="^V is already declared on line 20$"):
        added("cntn", "V", "ℝ", "!vlu")


def test_t_the_three_forms_of_a_side_that_takes_a_field(cons_text):
    work = ROOT / RET_CHOICE_PATH
    ez = Path(__file__).parent / "fixtures/ez_savings_with_arrival.bl"
    work_text, ez_text = (path.read_text(encoding="utf-8") for path in (work, ez))
    work_spans, ez_spans = source_spans(work_text, "ret_choice.bl"), source_spans(ez_text, "ez.bl")
    change = {
        "kind": "add",
        "perch": "dcsn",
        "branch": None,
        "field": "h",
        "set": "ℝ₊",
        "role": "state",
    }
    empty = model.Target(work_spans["dcsn_to_cntn.work.in"], None, False)
    edits = model.classification_edits(
        (model.Group("dcsn", None, (), {"state": (empty,)}),), change
    )
    assert edits == (model.Replacement(10, 21, 10, 21, "h : ℝ₊"),)
    assert applied(work_text, edits).split("\n")[9] == (
        "    [label=work,   (h : ℝ₊) -> (a_w : ℝ₊) : !cntn] { a_w = a_d }"
    )
    bare = model.Target(ez_spans["dcsn_to_arvl.in"], ez_spans["dcsn_to_arvl.in.V"], True)
    edits = model.classification_edits(
        (model.Group("dcsn", None, (), {"state": (bare,)}),), change
    )
    assert applied(ez_text, edits).split("\n")[25] == (
        "[id=dcsn_to_arvl, (V : !dcsn, h : ℝ₊ @ !dcsn) -> (V[<] : ℝ @ !vlu) : !arvl] {"
    )
    text = edited(cons_text, 12, "[id=arvl_to_dcsn, (m : Xm) : !arvl -> m_d : Xm @ !dcsn] {")
    groups = model.classification(
        model.elaborate_buffer(text, CONS_PATH).stage, source_spans(text, CONS_PATH)
    )
    assert [target.bare for target in groups[1].targets["state"]] == [True, False]
    after = applied(text, model.classification_edits(groups, change))
    assert after.split("\n")[11] == (
        "[id=arvl_to_dcsn, (m : Xm) : !arvl -> (m_d : Xm @ !dcsn, h : ℝ₊ @ !dcsn)] {"
    )
    assert after.split("\n")[15] == (
        "[id=dcsn_to_cntn, (m_d, c : !ctrl @ ℝ₊₊, h) : !dcsn -> (a : Xa) : !cntn] {"
    )
    assert model.elaborate_buffer(after, CONS_PATH).diagnostics[0].rule == "output-defined"


def test_l_17_the_pairs_the_headers_write_stand_only_where_no_builder_does(cons, cons_text):
    spans = source_spans(cons_text, CONS_PATH)
    pairs = model.header_pairs(spans, cons_text)
    # cntn_to_dcsn and policy both write the pair (cntn, dcsn), which so gives
    # no block
    assert pairs == {
        ("arvl", "dcsn"): "arvl_to_dcsn",
        ("dcsn", "cntn"): "dcsn_to_cntn",
        ("dcsn", "arvl"): "dcsn_to_arvl",
    }
    assert model.classification(cons, spans, headers=pairs) == model.classification(cons, spans)
    compound = edited(
        cons_text, 12, "[id=arvl_to_dcsn, (m : Xm) : ℝ @ !arvl -> (m_d : Xm) : !dcsn] {"
    )
    assert model.header_pairs(source_spans(compound, CONS_PATH), compound) == pairs
    # a bare side, whose variable's own typing writes the perch word, writes
    # no perch of its own and gives no pair
    bare = edited(
        cons_text,
        25,
        "[id=dcsn_to_arvl, V : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {",
    )
    assert model.header_pairs(source_spans(bare, CONS_PATH), bare) == {
        ("arvl", "dcsn"): "arvl_to_dcsn",
        ("dcsn", "cntn"): "dcsn_to_cntn",
    }


def test_t_the_changes_the_table_refuses(cons, cons_text):
    groups = model.classification(cons, source_spans(cons_text, CONS_PATH))
    for change, sentence in (
        (
            {"kind": "set", "identity": "cons:cntn:V", "value": " "},
            r"^the set of V\[>\] is empty$",
        ),
        ({"kind": "role", "identity": "cons:cntn:V", "value": "!vl"}, "is no role word"),
        (
            {"kind": "add", "perch": "arvl", "branch": None, "field": "k", "role": "!ctrl"},
            "no header of this stage takes a variable of the role !ctrl",
        ),
        (
            {"kind": "add", "perch": "dcsn", "branch": None, "field": " ", "role": "state"},
            "^the variable's name is empty$",
        ),
        ({"kind": "move"}, "no change of the kind"),
    ):
        with pytest.raises(ValueError, match=sentence):
            model.classification_edits(groups, change)


def test_t_the_shortcuts_are_the_snippets_of_the_extension(tmp_path):
    table = model.unicode_shortcuts()
    assert len(table) == 66
    assert (table["\\Reals"], table["\\PositiveReals"], table["\\StrictlyPositiveReals"]) == (
        "ℝ",
        "ℝ₊",
        "ℝ₊₊",
    )
    assert (table["\\in"], table["\\times"], table["\\leq"], table["_h"]) == ("∈", "×", "≤", "ℎ")
    snippets = json.loads(model.SNIPPETS.read_text(encoding="utf-8"))
    assert list(table) == [entry["prefix"] for entry in snippets.values()]
    assert model.unicode_shortcuts(tmp_path / "absent.json") == {}


RET_CHOICE_PATH = "applications/retirement-choice/declaration/stages/ret_choice/ret_choice.bl"


def test_t_item_4_the_continuation_table_of_ret_choice_has_one_group_per_branch():
    text = (ROOT / RET_CHOICE_PATH).read_text(encoding="utf-8")
    stage = model.elaborate_buffer(text, RET_CHOICE_PATH).stage
    groups = model.classification(stage, source_spans(text, RET_CHOICE_PATH))
    # the group of all branches is empty: no variable is held by every branch,
    # and cntn_to_dcsn places each value on one branch
    assert [(g.perch, g.branch, [r.field for r in g.rows]) for g in groups] == [
        ("arvl", None, ["a", "V[<]"]),
        ("dcsn", None, ["a_d", "d", "V"]),
        ("cntn", "work", ["a_w", "V_w[>]"]),
        ("cntn", "retire", ["a_r", "V_r[>]"]),
        ("cntn", "all branches", []),
    ]
    assert [g.heading for g in groups] == [
        None,
        None,
        "cntn · d = work",
        "cntn · d = retire",
        "cntn · all branches",
    ]
    assert [(row.field, row.line) for row in groups[2].rows + groups[3].rows] == [
        ("a_w", 10),
        ("V_w[>]", 14),
        ("a_r", 11),
        ("V_r[>]", 14),
    ]
    assert [model.add_roles(group) for group in groups[2:]] == [
        ("state", "!vlu", "!aux"),
        ("state", "!vlu", "!aux"),
        ("state", "!vlu", "!aux"),
    ]
    change = {
        "kind": "add",
        "perch": "cntn",
        "branch": "work",
        "field": "h",
        "set": "ℝ₊",
        "role": "state",
    }
    edits = model.classification_edits(groups, change)
    assert edits == (model.Replacement(10, 35, 10, 35, ", h : ℝ₊"),)
    after = applied(text, edits)
    assert changed_lines(text, after) == [10]
    assert after.split("\n")[9] == (
        "    [label=work,   () -> (a_w : ℝ₊, h : ℝ₊) : !cntn] { a_w = a_d }"
    )
    value = {**change, "field": "W[>]", "set": "ℝ", "role": "!vlu"}
    assert model.classification_edits(groups, value) == (
        model.Replacement(14, 79, 14, 79, ", W[>] : ℝ @ !vlu"),
    )
    every = {**change, "branch": model.ALL_BRANCHES}
    assert model.classification_edits(groups, every) == (
        model.Replacement(10, 35, 10, 35, ", h : ℝ₊"),
        model.Replacement(11, 35, 11, 35, ", h : ℝ₊"),
    )
    assert model.classification_edits(groups, {**value, "branch": model.ALL_BRANCHES}) == (
        model.Replacement(14, 79, 14, 79, ", W[>] : ℝ @ !vlu"),
    )


def test_t_a_branch_drawn_by_nature_groups_its_fields_and_offers_no_refused_side(
    entrepreneur_death,
):
    text = (ROOT / ENTREPRENEUR_DEATH_PATH).read_text(encoding="utf-8")
    groups = model.classification(
        entrepreneur_death.stage, source_spans(text, ENTREPRENEUR_DEATH_PATH)
    )
    # the shock s draws the branch and no control selects it, so each heading
    # is the branch's label alone
    assert [(g.heading, [r.field for r in g.rows]) for g in groups[2:]] == [
        ("cntn · survive", ["a_ed_oc", "θ_ed_oc", "W_old[>]"]),
        ("cntn · die", ["a_ed_yc", "y_ed_yc", "θ_ed_yc", "V_young[>]"]),
        ("cntn · all branches", []),
    ]
    assert all(row.listings for group in groups for row in group.rows)
    assert [model.add_roles(group) for group in groups[2:]] == [
        ("!vlu", "!aux"),
        ("!vlu", "!aux"),
        ("!vlu", "!aux"),
    ]
    assert not any(row.stem == "s" for group in groups for row in group.rows)


@pytest.fixture(scope="module")
def corpus() -> list:
    """The path, text, stage and source spans of each stage file of the
    applications that elaborates, which two tests read and do not change."""
    found = []
    for path in stage_files():
        relpath, text = str(path.relative_to(ROOT)), path.read_text(encoding="utf-8")
        try:
            stage = elaborate_text(text, relpath)
        except ValueError:
            continue
        found.append((relpath, text, stage, source_spans(text, relpath)))
    return found


def test_t_every_set_written_back_to_itself_leaves_the_fields_of_the_corpus(corpus):
    refused = 0
    for relpath, text, stage, spans in corpus:
        groups = model.classification(stage, spans)
        lines = text.split("\n")
        edits = []
        for group in groups:
            for row in group.rows:
                assert row.listings, (relpath, row.identity)
                first = row.listings[0].at
                written = lines[first.line - 1][first.column - 1 :]
                assert first.line == row.line and written.startswith(row.field), relpath
                if not row.set:
                    continue
                change = {"kind": "set", "identity": row.identity, "value": row.set}
                declared = any(
                    (listing.domain, listing.role, listing.perch) != (None, None, None)
                    for listing in row.listings
                )
                if declared:
                    edits.extend(model.classification_edits(groups, change))
                    continue
                with pytest.raises(ValueError) as refusal:
                    model.classification_edits(groups, change)
                assert str(refusal.value) == f"no block header declares {row.field}", relpath
                refused += 1
        again = elaborate_text(applied(text, edits), relpath)
        assert str(again.variables()) == str(stage.variables()), relpath
    assert len(corpus) > 30
    # a refused row is a variable that no block header declares: the output
    # of a name that a header lists on both sides with no line, whose set
    # is the one that its input declares, as `age` at the decision perch of
    # draw.bl
    assert refused > 0


def test_r_the_tables_read_from_a_text_are_those_its_construction_gives(corpus):
    for relpath, text, stage, spans in corpus:
        assert model.classification(stage, spans, text) == model.classification(stage, spans), (
            relpath
        )
    assert len(corpus) > 30


# a stage whose forward block `arvl_to_dcsn` lists the constant `age` among
# its inputs, which its backward block `cntn_to_dcsn` takes in at the
# continuation perch
DRAW_PATH = "applications/life-cycle/declaration/stages/draw/draw.bl"


def test_r_a_refused_text_places_a_constant_of_a_forward_block_as_the_package_does():
    text = (ROOT / DRAW_PATH).read_text(encoding="utf-8")
    stage = elaborate_text(text, DRAW_PATH)
    accepted = model.classification(stage, source_spans(text, DRAW_PATH))

    def rows_of(tables):
        return {
            group.perch: {row.stem: [at.at.line for at in row.listings] for row in group.rows}
            for group in tables
        }

    line = text.replace("a_d = a_2", "a_d = a_2 + nothing_declares_this")
    with pytest.raises(ValueError):
        elaborate_text(line, DRAW_PATH)
    read = model.classification(stage, source_spans(line, DRAW_PATH), line)
    assert rows_of(read) == rows_of(accepted)

    def header_line(block):
        """The line of the text on which the header of `block` opens."""
        return next(
            number
            for number, held in enumerate(text.splitlines(), 1)
            if held.startswith(f"[id={block},")
        )

    # the forward block `arvl_to_dcsn` lists the constant on its arrival side,
    # and the constant stands at the continuation perch
    assert rows_of(read)["cntn"]["age"] == [
        header_line("arvl_to_dcsn"), header_line("cntn_to_dcsn")
    ]
    assert rows_of(read)["arvl"]["age"] == [header_line("dcsn_to_arvl")]

    # an output side without its perch word cannot be placed, so its two
    # variables have no row and no perch is guessed
    header = text.replace("(z_3 : Z, a_3 : Xa) : !cntn", "(z_3 : Z, a_3 : Xa)")
    with pytest.raises(ValueError):
        elaborate_text(header, DRAW_PATH)
    own = rows_of(model.classification(stage, source_spans(header, DRAW_PATH), header))
    assert not {"z_3", "a_3"} & set(own["cntn"])
    assert {"z_d", "a_d", "V"} <= set(own["dcsn"]) and "V" in own["cntn"]


# --- unit L: a decision field listed in both blocks that carry the decision
# perch (AAS, L-D1) ---

# a stage that no builder joining `dcsn` and `cntn` holds
BEQUEST_PATH = "applications/retirement-choice/declaration/stages/bequest/bequest.bl"
# a stage whose block joining `dcsn` and `cntn` lists the shock θ, which
# stands in no table, on its inputs
NOPORT_PATH = "applications/portfolio-choice/declaration/stages/noport/noport.bl"


def test_l_a_decision_field_is_declared_and_listed_by_name_in_the_block_that_reads_it(
    cons_text,
):
    edits = added_edits(cons_text, CONS_PATH, "dcsn", "q", "ℝ₊")
    assert edits == (
        model.Replacement(12, 56, 12, 56, ", q : ℝ₊"),
        model.Replacement(16, 40, 16, 40, ", q"),
    )
    after = applied(cons_text, edits)
    assert changed_lines(cons_text, after) == [12, 16]
    assert after.split("\n")[15] == (
        "[id=dcsn_to_cntn, (m_d, c : !ctrl @ ℝ₊₊, q) : !dcsn -> (a : Xa) : !cntn] {"
    )
    assert added_edits(cons_text, CONS_PATH, "dcsn", "q", "") == (
        model.Replacement(12, 56, 12, 56, ", q"),
        model.Replacement(16, 40, 16, 40, ", q"),
    )
    (refusal,) = model.elaborate_buffer(after, CONS_PATH).diagnostics
    assert refusal.rule == "output-defined"
    assert "block 'arvl_to_dcsn' lists q on its output side" in refusal.message
    defined = edited(after, 13, "    m_d = m\n    q = m")
    assert "cons:dcsn:q" in decision_fields(defined, CONS_PATH)
    # the declaration alone also constructs: a state of the decision perch is
    # a coordinate of the output of cntn_to_dcsn, which stands there
    alone = edited(applied(cons_text, edits[:1]), 13, "    m_d = m\n    q = m")
    assert model.elaborate_buffer(alone, CONS_PATH).diagnostics == ()
    assert "cons:dcsn:q" in decision_fields(alone, CONS_PATH)
    assert added_edits(cons_text, CONS_PATH, "arvl", "q", "ℝ₊") == (
        model.Replacement(12, 34, 12, 34, ", q : ℝ₊"),
    )
    assert added_edits(cons_text, CONS_PATH, "cntn", "q", "ℝ₊") == (
        model.Replacement(16, 60, 16, 60, ", q : ℝ₊"),
    )


def test_l_a_stage_without_the_decision_block_takes_the_declaration_alone():
    text = (ROOT / BEQUEST_PATH).read_text(encoding="utf-8")
    groups = model.classification(
        model.elaborate_buffer(text, BEQUEST_PATH).stage, source_spans(text, BEQUEST_PATH)
    )
    assert [target.name_alone for target in groups[1].targets["state"]] == [False]
    assert added_edits(text, BEQUEST_PATH, "dcsn", "q", "ℝ₊") == (
        model.Replacement(11, 49, 11, 49, ", q : ℝ₊"),
    )


def test_l_a_name_the_decision_block_already_lists_is_not_written_twice():
    text = (ROOT / NOPORT_PATH).read_text(encoding="utf-8")
    assert added_edits(text, NOPORT_PATH, "dcsn", "θ", "ℝ₊₊") == (
        model.Replacement(14, 48, 14, 48, ", θ : ℝ₊₊"),
    )
    assert added_edits(text, NOPORT_PATH, "dcsn", "q", "ℝ₊") == (
        model.Replacement(14, 48, 14, 48, ", q : ℝ₊"),
        model.Replacement(18, 26, 18, 26, ", q"),
    )


def test_l_a_branching_stage_lists_the_decision_field_on_the_branching_block():
    text = (ROOT / RET_CHOICE_PATH).read_text(encoding="utf-8")
    edits = added_edits(text, RET_CHOICE_PATH, "dcsn", "h", "ℝ₊")
    assert edits == (
        model.Replacement(5, 48, 5, 48, ", h : ℝ₊"),
        model.Replacement(9, 51, 9, 51, ", h"),
    )
    after = applied(text, edits)
    assert changed_lines(text, after) == [5, 9]
    assert after.split("\n")[8] == (
        "[id=dcsn_to_cntn, (a_d, d : !ctrl @ {work, retire}, h) : !dcsn -> ()] {"
    )
    defined = edited(after, 6, after.split("\n")[5] + "\n    h = a")
    assert "ret_choice:dcsn:h" in decision_fields(defined, RET_CHOICE_PATH)
    groups = model.classification(
        model.elaborate_buffer(text, RET_CHOICE_PATH).stage, source_spans(text, RET_CHOICE_PATH)
    )
    assert [
        (group.branch, [target.name_alone for target in group.targets["state"]])
        for group in groups[2:]
    ] == [("work", [False]), ("retire", [False]), (model.ALL_BRANCHES, [False, False])]


def test_l_the_three_forms_of_a_side_that_takes_the_name_alone(cons_text):
    work_text = (ROOT / RET_CHOICE_PATH).read_text(encoding="utf-8")
    ez_text = (Path(__file__).parent / "fixtures/ez_savings_with_arrival.bl").read_text(
        encoding="utf-8"
    )
    work_spans, ez_spans = source_spans(work_text, "ret_choice.bl"), source_spans(ez_text, "ez.bl")
    change = {
        "kind": "add",
        "perch": "dcsn",
        "branch": None,
        "field": "h",
        "set": "ℝ₊",
        "role": "state",
    }
    empty = model.Target(work_spans["dcsn_to_cntn.work.in"], None, False, name_alone=True)
    edits = model.classification_edits(
        (model.Group("dcsn", None, (), {"state": (empty,)}),), change
    )
    assert applied(work_text, edits).split("\n")[9] == (
        "    [label=work,   (h) -> (a_w : ℝ₊) : !cntn] { a_w = a_d }"
    )
    bare = model.Target(
        ez_spans["dcsn_to_arvl.in"], ez_spans["dcsn_to_arvl.in.V"], True, name_alone=True
    )
    edits = model.classification_edits(
        (model.Group("dcsn", None, (), {"state": (bare,)}),), change
    )
    # the name carries the perch word, which the side no longer writes, and no
    # set or role word
    assert applied(ez_text, edits).split("\n")[25] == (
        "[id=dcsn_to_arvl, (V : !dcsn, h : !dcsn) -> (V[<] : ℝ @ !vlu) : !arvl] {"
    )


# --- unit R: the paper button (spec 0.4 §5.5; brief rule 7) ---


def test_r_write_paper_writes_the_cards_the_drawing_and_the_digests_once(scratch_folder):
    pytest.importorskip(
        "pygraphviz",
        reason='the package pygraphviz is not installed; install it with "pip install pygraphviz"',
    )
    folder = model.open_folder(scratch_folder)
    text = (scratch_folder / CONS).read_text(encoding="utf-8")
    stage = bound_as_the_recipe_binds(scratch_folder, text, CONS)
    bound = ("declaration/spec.yml", "declaration/calibration/portfolio.yml")
    paths = [scratch_folder / name for name in bound]
    source_digests = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    written = model.write_paper(folder, stage, CONS, text, source_digests)
    assert written == ("paper/cons.md", "paper/cons.svg")
    markdown = (scratch_folder / "paper/cons.md").read_text(encoding="utf-8")
    assert (scratch_folder / "paper/cons.svg").read_text(encoding="utf-8") == (
        stage.builder.bwd.diagram().svg()
    )
    assert markdown.startswith("# cons[^digests]\n")
    cards = [
        str(graph[name].math)
        for graph in (stage.builder.bwd, stage.builder.fwd)
        for name in graph.list().names
    ]
    places = [markdown.index(f"```\n{card}\n```\n") for card in cards]
    assert len(places) == 5 and places == sorted(places)
    link = markdown.index("\n![cons](cons.svg)\n")
    assert link > places[-1]
    body, footnote = markdown.split("\n[^digests]: ")
    assert link < len(body) and footnote.count("\n") == 1 and footnote.endswith(".\n")
    digests = {CONS: hashlib.sha256(text.encode("utf-8")).hexdigest()}
    digests.update({name: source_digests[str(scratch_folder / name)] for name in bound})
    for path, digest in digests.items():
        assert f"`{path}` `{digest}`" in footnote
    before = {name: (scratch_folder / name).read_bytes() for name in written}
    changed = edited(text, 1, "@stage: cons  # changed")
    assert model.write_paper(folder, stage, CONS, changed, source_digests) == ()
    assert {name: (scratch_folder / name).read_bytes() for name in written} == before


def test_r_paper_writes_nothing_where_the_drawing_is_refused(
    scratch_folder, cons, cons_text, monkeypatch
):
    folder = model.open_folder(scratch_folder)
    # the drawing module's name `pygraphviz` is None where the package is
    # absent
    monkeypatch.setattr(drawing_module, "pygraphviz", None)
    with pytest.raises(RuntimeError) as refused:
        model.write_paper(folder, cons, CONS, cons_text, {})
    assert str(refused.value) == drawing_module.NO_LAYOUT
    assert not (scratch_folder / "paper").exists()
