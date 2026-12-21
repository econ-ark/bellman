"""The entries of the methods file in Details and in the legend of the stage
view: the body of Details of a builder and of a box (`PieceView`), and the
table of the places of the legend (`Legend`), each rendered with Solara on a
copy of an application whose methods file the test writes, or on the copy
of the package's buffer-stock folder that a fixture gives."""

import shutil

import solara
from workbench_support import BUFFER_STOCK_TRELLIS, CONS_PORT, RETIREMENT_CHOICE

from bellman_workbench import app, model, recipe

TRELLIS = recipe.Source("trellis", "declaration/trellis.port-cons-vfi.yml")
SPEC = recipe.Source("recipe", "declaration/spec.yml")
BUFFER_STOCK_SOURCE = recipe.Source("trellis", BUFFER_STOCK_TRELLIS)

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

CONS_WITHOUT_A_HANDLER = CONS_METHODS.replace(
    'cntn_to_dcsn.handler : "cons-port:consumption_search"\n', ""
)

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

WORKER_METHODS = """@methods: worker_cons

n_a : ℕ
a_min : Xa
a_max : Xa
m_bar : ℝ₊₊

[id=policy, method : !egm | grid : !Cartesian(b=(a_min, a_max, n_a))
    | InvEuler.handler : "asva:make_egm_1d" | endoggrid.handler : "asva:make_egm_1d"
    | cand_value.handler : "asva:make_egm_1d"
    | upper_env.method : !FUES(m_bar=m_bar) | upper_env.handler : "dcsmm:EGM_UE"] {
    c[>] <= 𝑑𝑢𝑖𝑛𝑣(β*D_{b}V[>])                 :: [id=InvEuler]
    w[>] = b + c[>]                            :: [id=endoggrid]
    v[>] = 𝑢(c[>]) + β*V[>]                    :: [id=cand_value]
    c    = upper_env(w[>], c[>], v[>])          :: [id=envelope]
}

[id=cntn_to_dcsn] {
    D_{w}V = 𝑑𝑢(c)                  :: [id=marginal]
}

[id=dcsn_to_arvl
    | evaluate.method : !Linear | evaluate.grid : !Cartesian(a_w=(a_min, a_max, n_a))
    | evaluate.handler : "dcsmm:interp_as_2"] {
    D_{a_w}V[<] = R*D_{w}V          :: [id=marginal]
}
"""


def _bound(tmp_path, application, source, stage, methods_file, text):
    """The stage `stage` of a copy of `application` whose methods file
    `methods_file` holds `text`, bound at its first occurrence of `source`,
    with its collection and its entries as `ViewRegion` gives them."""
    folder = shutil.copytree(application, tmp_path / application.name)
    (folder / f"declaration/stages/{stage}/{methods_file}").write_text(text, encoding="utf-8")
    return _bound_in(folder, source, stage)


def _bound_in(folder, source, stage):
    """The stage `stage` of the folder `folder` as `_bound` gives it."""
    opened = model.open_folder(folder)
    stage_file = f"declaration/stages/{stage}/{stage}.bl"
    found = recipe.find_occurrence(opened, source, stage_file)
    elaboration = model.elaborate_buffer(
        (folder / stage_file).read_text(encoding="utf-8"), found.origin
    )
    bound = recipe.bind_occurrence(elaboration.levels, found).stage
    collection = model.collection(bound)
    records = {
        entry["id"]: model.graph_entries(
            bound, entry, entry["id"], relative=lambda file: recipe.relative(opened, file)
        )
        for entry in collection["graphs"]
        if entry["id"] in ("backward", "forward")
    }
    return bound, collection, {"graphs": records, "definition": app.TERMS["handler"]}


def _walk(widget, folded=False):
    """Each element of a rendered tree in the order of the document, with
    whether it stands inside a fold."""
    yield widget, folded
    for child in getattr(widget, "children", None) or []:
        if not isinstance(child, str):
            yield from _walk(child, folded or getattr(widget, "tag", None) == "details")


def _texts(widget):
    """The non-empty texts of the leaves of an element, in order."""
    for child in getattr(widget, "children", None) or []:
        if isinstance(child, str):
            if child.strip():
                yield child
        else:
            yield from _texts(child)


def _classes(widget):
    return set((getattr(widget, "class_", None) or "").split())


def _details(stage, collection, entries, node_id):
    """The rendered Details of the piece `node_id` of the backward graph."""
    piece = model.piece(stage, "backward", node_id, collection)
    rows = app.piece_rows(stage, piece)
    box, _ = solara.render(app.PieceView(piece, None, None, entries, rows), handle_error=False)
    return box


def _body_lines(root):
    """Each name of a place and each row of the body, outside the folds,
    as the texts of its leaves joined by one space."""
    return [
        " ".join(_texts(widget))
        for widget, folded in _walk(root)
        if not folded and {"bl-entry-row", "bl-place-name"} & _classes(widget)
    ]


def _legend(collection, entries, graph_id):
    record = entries["graphs"][graph_id]
    box, _ = solara.render(app.Legend(collection, graph_id, None, record), handle_error=False)
    return box


def _table_element(root):
    """The legend's table of places, or None where the legend has none."""
    tables = [widget for widget, _ in _walk(root) if "bl-legend-places" in _classes(widget)]
    return tables[0] if tables else None


def _table(root):
    """The lines of the legend's table, each the texts of its cells joined
    by one space, and the cells of the column Method."""
    table = _table_element(root)
    if table is None:
        return [], []
    cells = [child for child in table.children if not isinstance(child, str)]
    width = 3 if any("bl-legend-handler" in _classes(cell) for cell in cells) else 2
    lines = [
        " ".join(text for cell in cells[start : start + width] for text in _texts(cell))
        for start in range(0, len(cells), width)
    ]
    return lines, [cell for cell in cells if "bl-legend-method" in _classes(cell)]


def _marks(root):
    return [
        " ".join(_texts(item))
        for widget, _ in _walk(root)
        if "bl-legend-group" in _classes(widget)
        and (widget.attributes or {}).get("data-group") == "marks"
        for item in widget.children
        if "bl-legend-item" in _classes(item)
    ]


def test_details_of_the_builder_cntn_to_dcsn_print_thirteen_lines_with_each_fact_once(tmp_path):
    stage, collection, entries = _bound(
        tmp_path, CONS_PORT, TRELLIS, "cons", "methods.vfi.bl", CONS_METHODS
    )
    root = _details(stage, collection, entries, "cntn_to_dcsn___group___")
    assert _body_lines(root) == [
        "Inputs 𝑉≻ : (a : Xa) → ℝ",
        "Outputs 𝑉∼ : (m : Xm) → ℝ",
        "At 𝑐∼ : (m : Xm) → ℝ₊₊,  𝑐∼(m) ∈ Γ(m)",
        "Rule 𝑉∼(m) = 𝑢(𝑐∼(m)) + 𝑉≻(𝑔≻(m, 𝑐∼(m)))",
        "Method !valuemax",
        "Grid !Cartesian(c=(Γ, n_c))",
        "Settings n_c = 200",
        "Handler cons-port: consumption_search",
        "cntn_to_dcsn.evaluate",
        "Method !Linear",
        "Grid !Cartesian(m=(m_min, m_max, n_m, !expmult))",
        "Settings m_min = 0.01 m_max = 2000.0 n_m = 64000",
        "Handler named at cntn_to_dcsn",
    ]


def test_details_of_a_builder_print_the_arguments_of_its_handler_and_the_values_they_read(
    handler_settings_folder,
):
    stage, collection, entries = _bound_in(
        handler_settings_folder, BUFFER_STOCK_SOURCE, "buffer_stock"
    )
    lines = _body_lines(_details(stage, collection, entries, "policy___group___"))
    assert [line for line in lines if line.startswith(("Settings", "Handler"))] == [
        "Settings policy_interpolation = 'linear'",
        "Handler hark: BufferStockConsumerType.solve (CubicBool=policy_interpolation)",
    ]


def test_details_of_a_box_without_an_entry_print_one_row_handler_naming_its_place(tmp_path):
    stage, collection, entries = _bound(
        tmp_path, CONS_PORT, TRELLIS, "cons", "methods.vfi.bl", CONS_METHODS
    )
    root = _details(stage, collection, entries, "cntn_to_dcsn:Pullback")
    lines = _body_lines(root)
    assert [line for line in lines if line.startswith("Handler")] == [
        "Handler cons-port: consumption_search named at cntn_to_dcsn"
    ]
    assert lines[-1] == "Handler cons-port: consumption_search named at cntn_to_dcsn"


def test_the_folds_of_details_are_closed_at_first_and_carry_their_labels_in_order(tmp_path):
    stage, collection, entries = _bound(
        tmp_path, CONS_PORT, TRELLIS, "port", "methods.bl", PORT_METHODS
    )
    found = {}
    for node_id in ("policy___group___", "cntn_to_dcsn:Evaluation"):
        root = _details(stage, collection, entries, node_id)
        folds = [widget for widget, _ in _walk(root) if getattr(widget, "tag", None) == "details"]
        found[node_id] = [
            (" ".join(_texts(fold.children[0])), bool((fold.attributes or {}).get("open")))
            for fold in folds
        ]
    assert found == {
        "policy___group___": [
            ("Feasible set", False),
            ("Parameter", False),
            ("Conditions", False),
        ],
        "cntn_to_dcsn:Evaluation": [("Kernel", False), ("Source", False), ("Uses", False)],
    }


def test_the_legend_table_of_port_prints_each_form_of_a_handler_cell(tmp_path):
    stage, collection, entries = _bound(
        tmp_path, CONS_PORT, TRELLIS, "port", "methods.bl", PORT_METHODS
    )
    lines, _ = _table(_legend(collection, entries, "backward"))
    assert lines == [
        "Task Method Handler",
        "cntn_to_dcsn.E_Ψ_θ !gauss_hermite cons-port: gauss_hermite",
        "cntn_to_dcsn.evaluate !Linear none named",
        "policy !euler_root cons-port: share_search",
        "policy.E_Ψ_θ !gauss_hermite named at policy",
    ]


def test_the_legend_cell_of_a_handler_prints_its_arguments_and_the_values_they_read(
    handler_settings_folder,
):
    _, collection, entries = _bound_in(
        handler_settings_folder, BUFFER_STOCK_SOURCE, "buffer_stock"
    )
    lines, _ = _table(_legend(collection, entries, "backward"))
    assert lines == [
        "Task Method Handler",
        "dcsn_to_arvl.value.E_ψ_ξ hark: construct_lognormal_income_process_unemployment"
        " (PermShkCount=n_ψ_nodes, TranShkCount=n_ξ_nodes) n_ψ_nodes = 7 n_ξ_nodes = 5",
        "policy hark: BufferStockConsumerType.solve (CubicBool=policy_interpolation)"
        " policy_interpolation = 'linear'",
    ]


def test_the_legend_table_has_two_columns_where_its_graph_names_no_handler(
    buffer_stock_folder, handler_settings_folder
):
    tables = []
    for folder in (buffer_stock_folder, handler_settings_folder):
        _, collection, entries = _bound_in(folder, BUFFER_STOCK_SOURCE, "buffer_stock")
        tables.append(_table_element(_legend(collection, entries, "backward")))
    assert ["bl-two-columns" in _classes(table) for table in tables] == [True, False]


def test_the_legend_prints_no_table_without_an_entry_and_no_handler_parts_without_a_handler(
    tmp_path,
):
    stage, collection, entries = _bound(
        tmp_path, CONS_PORT, TRELLIS, "cons", "methods.vfi.bl", CONS_WITHOUT_A_HANDLER
    )
    forward, _ = _table(_legend(collection, entries, "forward"))
    backward = _legend(collection, entries, "backward")
    lines, _ = _table(backward)
    assert forward == []
    assert lines == ["Task Method", "cntn_to_dcsn !valuemax", "cntn_to_dcsn.evaluate !Linear"]
    assert _marks(backward) == ["at 𝑐∼ At a policy", "𝑔≻ Law of motion"]


def test_a_place_with_no_method_and_no_grid_prints_an_empty_method_cell_in_the_legend(tmp_path):
    stage, collection, entries = _bound(
        tmp_path, RETIREMENT_CHOICE, SPEC, "worker_cons", "methods.bl", WORKER_METHODS
    )
    lines, methods = _table(_legend(collection, entries, "backward"))
    assert [list(_texts(cell)) for cell in methods] == [
        ["!Linear"],
        ["!egm"],
        [],
        [],
        [],
        ["!FUES"],
    ]
    assert lines[3] == "policy.InvEuler asva: make_egm_1d"
