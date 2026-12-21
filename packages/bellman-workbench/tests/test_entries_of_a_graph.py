"""The entries record of a drawn builders graph, `model.graph_entries`, on
stages of a copy of cons-port bound through `trellis.port-cons-vfi.yml`,
each with the methods text the test writes, and on the stage of the
fixture `handler_settings_folder`, whose handler entries name settings."""

import json
import shutil

from workbench_support import BUFFER_STOCK_TRELLIS, CONS_PORT

from bellman_workbench import model, recipe

TRELLIS = "declaration/trellis.port-cons-vfi.yml"

CONS_METHODS = """@methods: cons

n_m : ℕ
m_min : Xm
m_max : Xm
n_c : ℕ

cntn_to_dcsn.method : !valuemax
cntn_to_dcsn.handler : "cons-port:consumption_search"
cntn_to_dcsn.grid : !Cartesian(c=(Γ, n_c))
cntn_to_dcsn.evaluate.method : !Linear
cntn_to_dcsn.evaluate.grid : !Cartesian(m=(m_min, m_max, n_m, !expmult))
"""

CONS_GRID_ONLY = """@methods: cons

n_m : ℕ
m_min : Xm
m_max : Xm
n_c : ℕ

cntn_to_dcsn.method : !valuemax
cntn_to_dcsn.handler : "cons-port:consumption_search"
cntn_to_dcsn.grid : !Cartesian(c=(Γ, n_c))
cntn_to_dcsn.evaluate.grid : !Cartesian(m=(m_min, m_max, n_m, !expmult))
"""

PORT_METHODS = """@methods: port

n_k : ℕ
k_min : ℝ₊
k_max : ℝ₊
n_ς : ℕ
n_Ψ_nodes : ℕ
n_θ_nodes : ℕ
n_sim : ℕ
sim_seed : ℕ

[id=policy, policy.method : !euler_root
    | policy.handler : "cons-port:share_search"
    | policy.grid : !Cartesian(ς=(Γ_ς, n_ς))
    | E_Ψ_θ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)] {
    ς = solve_{ς}(E_{Ψ,θ}(D_{w}V[>]*(Ψ - R)))       :: [id=euler]
}

[id=cntn_to_dcsn
    | E_Ψ_θ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)
    | E_Ψ_θ.handler : "cons-port:gauss_hermite"
    | evaluate.method : !Linear
    | evaluate.grid : !Cartesian(k=(k_min, k_max, n_k, !expmult))] {
    D_{k}V = E_{Ψ,θ}(D_{w}V[>]*(ς*Ψ + (1-ς)*R))     :: [id=envelope]
}

dcsn_to_cntn.method : !monte_carlo(n_paths=n_sim, seed=sim_seed)
"""

PORT_WITHOUT_A_BUILDER = """@methods: port

n_k : ℕ
k_min : ℝ₊
k_max : ℝ₊
n_ς : ℕ
n_Ψ_nodes : ℕ
n_θ_nodes : ℕ
n_sim : ℕ
sim_seed : ℕ

[id=policy, policy.method : !euler_root
    | policy.grid : !Cartesian(ς=(Γ_ς, n_ς))] {
    ς = solve_{ς}(E_{Ψ,θ}(D_{w}V[>]*(Ψ - R)))       :: [id=euler]
}

[id=cntn_to_dcsn
    | evaluate.method : !Linear
    | evaluate.grid : !Cartesian(k=(k_min, k_max, n_k, !expmult))] {
    D_{k}V = E_{Ψ,θ}(D_{w}V[>]*(ς*Ψ + (1-ς)*R))     :: [id=envelope]
}

E_Ψ_θ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)
E_Ψ_θ.handler : "cons-port:gauss_hermite"
dcsn_to_cntn.method : !monte_carlo(n_paths=n_sim, seed=sim_seed)
"""


def _records(tmp_path, stage, methods_file, text):
    folder = shutil.copytree(CONS_PORT, tmp_path / "cons-port")
    (folder / f"declaration/stages/{stage}/{methods_file}").write_text(text, encoding="utf-8")
    return _records_in(folder, stage, TRELLIS)


def _records_in(folder, stage, trellis):
    opened = model.open_folder(folder)
    stage_file = f"declaration/stages/{stage}/{stage}.bl"
    found = recipe.find_occurrence(
        opened, recipe.Source("trellis", trellis), stage_file, wanted=(0, stage)
    )
    elaboration = model.elaborate_buffer(
        (folder / stage_file).read_text(encoding="utf-8"), found.origin
    )
    bound = recipe.bind_occurrence(elaboration.levels, found).stage
    graphs = {
        entry["id"]: entry
        for entry in model.collection(bound)["graphs"]
        if entry["id"] in ("backward", "forward")
    }
    records = {
        direction: model.graph_entries(
            bound, graph, direction, relative=lambda file: recipe.relative(opened, file)
        )
        for direction, graph in graphs.items()
    }
    return records, graphs


def test_the_handler_of_cntn_to_dcsn_covers_its_three_boxes_and_its_evaluation_entry_names_it(
    tmp_path,
):
    records, _ = _records(tmp_path, "cons", "methods.vfi.bl", CONS_METHODS)
    pieces = records["backward"]["pieces"]
    builder = pieces["cntn_to_dcsn___group___"]
    assert builder["mark"] is True
    assert builder["handlers"] == ["cons-port:consumption_search"]
    assert builder["covers"] == [
        "cntn_to_dcsn:Pullback",
        "cntn_to_dcsn:Aggregation",
        "cntn_to_dcsn:Evaluation",
    ]
    [own] = builder["open"]
    assert own["handlers"] == [{"handler": "cons-port:consumption_search", "at": None}]
    [evaluate] = pieces["cntn_to_dcsn:Evaluation"]["open"]
    assert evaluate["place"] == "cntn_to_dcsn.evaluate"
    assert evaluate["handlers"] == [
        {"handler": "cons-port:consumption_search", "at": "cntn_to_dcsn"}
    ]


def test_a_handler_entry_that_names_settings_lists_them_at_its_task_and_on_its_handler_row(
    handler_settings_folder,
):
    records, _ = _records_in(handler_settings_folder, "buffer_stock", BUFFER_STOCK_TRELLIS)
    [expectation] = records["backward"]["pieces"]["dcsn_to_arvl.value:Expectation:1"]["open"]
    [row] = expectation["handlers"]
    assert expectation["place"] == "dcsn_to_arvl.value.E_ψ_ξ"
    assert [(held["name"], held["value"]) for held in expectation["settings"]] == [
        ("n_ψ_nodes", "7"),
        ("n_ξ_nodes", "5"),
    ]
    assert (row["handler"], row["at"]) == (
        "hark:construct_lognormal_income_process_unemployment",
        None,
    )
    assert [(held["argument"], held["name"], held["value"]) for held in row["settings"]] == [
        ("PermShkCount", "n_ψ_nodes", "7"),
        ("TranShkCount", "n_ξ_nodes", "5"),
    ]


def test_a_place_inside_policy_without_a_handler_of_its_own_names_the_handler_of_policy(tmp_path):
    records, _ = _records(tmp_path, "port", "methods.bl", PORT_METHODS)
    record = records["backward"]
    assert record["places"]["policy.E_Ψ_θ"] == ["policy.euler:Expectation:1"]
    [row] = [row for row in record["legend"] if row["place"] == "policy.E_Ψ_θ"]
    assert row["handlers"] == [{"handler": "cons-port:share_search", "at": "policy"}]


def test_an_address_without_a_builder_stands_at_its_box_in_each_builder_realizing_it(tmp_path):
    records, _ = _records(tmp_path, "port", "methods.bl", PORT_WITHOUT_A_BUILDER)
    record = records["backward"]
    boxes = ["cntn_to_dcsn.value:Expectation:1", "policy.euler:Expectation:1"]
    assert record["places"]["E_Ψ_θ"] == boxes
    assert [record["pieces"][box]["handlers"] for box in boxes] == [
        ["cons-port:gauss_hermite"],
        ["cons-port:gauss_hermite"],
    ]


def test_a_place_with_a_grid_and_no_method_takes_the_method_mark_and_the_word_of_its_grid(
    tmp_path,
):
    records, _ = _records(tmp_path, "cons", "methods.vfi.bl", CONS_GRID_ONLY)
    evaluation = records["backward"]["pieces"]["cntn_to_dcsn:Evaluation"]
    assert evaluation["mark"] is True
    assert evaluation["tag"] == "!Cartesian"
    [entry] = evaluation["open"]
    assert entry["method"] is None
    assert entry["grid"] == "!Cartesian(m=(m_min, m_max, n_m, !expmult))"


def test_every_box_whose_label_prints_a_tag_has_the_method_mark_in_the_record(tmp_path):
    records, graphs = _records(tmp_path, "port", "methods.bl", PORT_METHODS)
    tagged = [
        (direction, node["id"])
        for direction, graph in graphs.items()
        for node in graph["nodes"]
        if " · !" in (node.get("label") or "")
    ]
    assert len(tagged) == 3
    assert all(records[direction]["pieces"][node_id]["mark"] for direction, node_id in tagged)


def test_the_entries_record_of_each_graph_passes_through_json_unchanged(tmp_path):
    records, _ = _records(tmp_path, "port", "methods.bl", PORT_METHODS)
    assert json.loads(json.dumps(records)) == records
