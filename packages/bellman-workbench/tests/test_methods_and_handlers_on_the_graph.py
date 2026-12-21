"""The methods and the handlers on the graph of the stage view: the method mark, the handler line and the cover line
of each piece of the stages cons and port of cons-port, the signs that the pointer lights, and the popover of a
method mark."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from workbench_support import (
    DEMONSTRATION,
    DEMONSTRATION_CONS,
    DEMONSTRATION_PORT,
    active_line,
    flow_handle,
    init_repository,
    new_tab,
    open_path_shown,
    open_workbench,
    select_node,
    status_settled_on,
    wait_until,
)

# the methods file of the consumption stage at the occurrences of trellis.port-cons-vfi.yml, line for line: value
# function iteration on the builder cntn_to_dcsn with its handler, and the linear representation of the decision value
# at line 20
CONS_VFI_METHODS = """@methods: cons
# The methods of the consumption stage at the occurrences of
# trellis.port-cons-vfi.yml, whose settings file settings/cons_vfi.yml values a
# multi-exponential grid of resources: value function iteration on the decision
# value builder, realized by the function consumption_search of
# code/cons_port_tool.py, which compares n_c candidate levels of consumption on
# the feasible set at each point of the grid of resources; and the linear
# representation of the decision value on that grid. No line is added, so no
# block is written: each selection is a file-level line routed by its path.
# methods.vfi_reference.bl writes the same methods on an evenly spaced grid.

n_m : ℕ              :: ["number of points of the grid of resources"]
m_min : Xm           :: ["lower bound of the grid of resources"]
m_max : Xm           :: ["upper bound of the grid of resources"]
n_c : ℕ              :: ["number of candidate levels of consumption"]

cntn_to_dcsn.method : !valuemax
cntn_to_dcsn.handler : "cons-port:consumption_search"
cntn_to_dcsn.grid : !Cartesian(c=(Γ, n_c))
cntn_to_dcsn.evaluate.method : !Linear
cntn_to_dcsn.evaluate.grid : !Cartesian(m=(m_min, m_max, n_m, !expmult))
"""
# the methods file of the portfolio stage, without its comment lines: no handler entry inside the place of the handler
# of policy, and no handler at cntn_to_dcsn.evaluate
PORT_METHODS = """@methods: port

n_k : ℕ              :: ["number of points of the capital grid"]
k_min : ℝ₊           :: ["lower bound of the capital grid"]
k_max : ℝ₊           :: ["upper bound of the capital grid"]
n_ς : ℕ              :: ["number of shares the search compares"]
n_Ψ_nodes : ℕ        :: ["quadrature nodes of the return shock"]
n_θ_nodes : ℕ        :: ["quadrature nodes of the income shock"]
n_sim : ℕ            :: ["number of simulated paths"]
sim_seed : ℕ         :: ["seed of the simulation"]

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
# the line of the consumption stage in the recipe spec.cons-port.yml, and that line with the settings and the methods of
# trellis.port-cons-vfi.yml
RECIPE = "declaration/spec.cons-port.yml"
CONS_LINE = "settings: {all: [settings/cons_wide]}, methods: {all: [stages/cons/methods.bl]}"
CONS_VFI_LINE = "settings: {all: [settings/cons_vfi]}, methods: {all: [stages/cons/methods.vfi.bl]}"
EVALUATION = "cntn_to_dcsn:Evaluation"
NODE = '.bl-view-host .react-flow__node[data-id="{}"]'
MARK = NODE + " .bf-method-mark"
# the three boxes of the builder cntn_to_dcsn of cons, which its handler line covers
CONS_VALUE_BOXES = ["cntn_to_dcsn:Aggregation", "cntn_to_dcsn:Evaluation", "cntn_to_dcsn:Pullback"]
# the five boxes of the builder policy of port, which its handler line covers
POLICY_BOXES = [
    "policy.euler:Aggregation",
    "policy.euler:Aggregation:1",
    "policy.euler:Expectation:1",
    "policy:Evaluation",
    "policy:Pullback",
]
# the two pieces of port whose method marks the handler line of policy lights
LIT_BY_POLICY = ["policy.euler:Expectation:1", "policy___group___"]
# the node ids of the nodes of the graph shown that hold an element `selector`, sorted
NODES_HOLDING_JS = r"""
(selector) => Array.from(document.querySelectorAll('.bl-view-host .react-flow__node'))
  .filter((node) => node.querySelector(selector)).map((node) => node.dataset.id).sort()
"""
# the text of each handler line of the graph shown, by the node id of its piece
HANDLER_LINES_JS = r"""
() => Object.fromEntries(Array.from(document.querySelectorAll('.bl-view-host .react-flow__node'))
  .filter((node) => node.querySelector('.bf-handler-line'))
  .map((node) => [node.dataset.id, node.querySelector('.bf-handler-line').textContent]))
"""
# the class and the text of each element of the first handler of a handler line
HANDLER_SPANS_JS = r"""
(selector) => Array.from(document.querySelector(selector).querySelectorAll('.bl-handler > span'),
  (span) => [span.className, span.textContent])
"""
# the rectangle of the frame of the open builder `id` and of its cover line, on the screen
COVER_JS = r"""
(id) => {
  const node = document.querySelector(`.bl-view-host .react-flow__node[data-id="${id}"]`);
  const frame = node.querySelector('.bf-layer').getBoundingClientRect();
  const cover = node.querySelector('.bf-cover-line').getBoundingClientRect();
  return {frame: {left: frame.left, top: frame.top, bottom: frame.bottom},
          cover: {left: cover.left, right: cover.right, top: cover.top, bottom: cover.bottom}};
}
"""
# the rectangle of the box of the node `id`, on the screen
BOX_JS = r"""
(id) => document.querySelector(`.bl-view-host .react-flow__node[data-id="${id}"] .bf-box`)
  .getBoundingClientRect().toJSON()
"""
# the computed edge of the box of the node `id`
EDGE_JS = r"""
(id) => getComputedStyle(document.querySelector(`.bl-view-host .react-flow__node[data-id="${id}"] .bf-box`)).boxShadow
"""
FOCUSED_JS = "(selector) => document.activeElement === document.querySelector(selector)"


@pytest.fixture(scope="module")
def consport_vfi_folder(tmp_path_factory) -> Path:
    """A copy of cons-port, with the two methods texts above, whose recipe binds the consumption stage with the
    settings and the methods that trellis.port-cons-vfi.yml gives it."""
    target = tmp_path_factory.mktemp("consport-vfi") / "cons-port"
    shutil.copytree(DEMONSTRATION, target, ignore=shutil.ignore_patterns("__pycache__"))
    (target / "declaration/stages/cons/methods.vfi.bl").write_text(CONS_VFI_METHODS, encoding="utf-8")
    (target / "declaration/stages/port/methods.bl").write_text(PORT_METHODS, encoding="utf-8")
    recipe = (target / RECIPE).read_text(encoding="utf-8")
    assert recipe.count(CONS_LINE) == 1
    (target / RECIPE).write_text(recipe.replace(CONS_LINE, CONS_VFI_LINE), encoding="utf-8")
    return init_repository(target)


def open_stage(tab, url: str, relpath: str) -> None:
    """Opens the stage file `relpath`, shows the operative builders and waits for the method mark of the box of the
    Evaluation of cntn_to_dcsn."""
    open_workbench(tab, f"{url}?file={relpath}")
    wait_until(lambda: status_settled_on(tab, relpath), 90.0, f"{relpath} shown")
    tab.click(".bl-layers-button")
    tab.wait_for_selector(MARK.format(EVALUATION), timeout=30_000)


def nodes_holding(tab, selector: str) -> list[str]:
    """The sorted node ids of the nodes of the graph shown that hold an element `selector`."""
    return tab.evaluate(NODES_HOLDING_JS, selector)


def test_in_cons_the_value_builder_and_its_evaluation_alone_show_a_method_mark(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_CONS)
        assert nodes_holding(tab, ".bf-method-mark") == ["cntn_to_dcsn:Evaluation", "cntn_to_dcsn___group___"]
    finally:
        context.close()


def test_in_cons_the_value_builder_alone_prints_a_handler_line_with_the_package_and_the_function_of_its_handler(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_CONS)
        assert tab.evaluate(HANDLER_LINES_JS) == {"cntn_to_dcsn___group___": "cons-port:consumption_search"}
        assert tab.evaluate(HANDLER_SPANS_JS, NODE.format("cntn_to_dcsn___group___") + " .bf-handler-line") == [
            ["bl-handler-bar", ""],
            ["bl-handler-package", "cons-port:"],
            ["bl-handler-function", "consumption_search"],
        ]
    finally:
        context.close()


def test_in_cons_the_cover_line_of_the_value_builder_runs_beside_its_three_boxes(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_CONS)
        assert nodes_holding(tab, ".bf-cover-line") == ["cntn_to_dcsn___group___"]
        place = tab.evaluate(COVER_JS, "cntn_to_dcsn___group___")
        covered = [tab.evaluate(BOX_JS, box) for box in CONS_VALUE_BOXES]
        assert all(place["cover"]["right"] < box["left"] for box in covered), (place, covered)
        assert place["cover"]["top"] <= min(box["top"] for box in covered), (place, covered)
        assert place["cover"]["bottom"] >= max(box["bottom"] for box in covered), (place, covered)
    finally:
        context.close()


def test_in_cons_a_box_with_a_method_prints_its_label_without_the_tag_and_its_method_mark_holds_the_tag_as_hover(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_CONS)
        assert tab.text_content(NODE.format(EVALUATION) + " .bf-name") == "𝑉∼(m)"
        assert tab.get_attribute(MARK.format(EVALUATION), "title") == "!Linear"
    finally:
        context.close()


def test_in_cons_the_declared_builders_show_no_sign(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        url = server_on(consport_vfi_folder)
        open_workbench(tab, f"{url}?file={DEMONSTRATION_CONS}")
        wait_until(lambda: status_settled_on(tab, DEMONSTRATION_CONS), 90.0, f"{DEMONSTRATION_CONS} shown")
        tab.wait_for_selector(".bl-view-host .react-flow__node .bf-box", timeout=30_000)
        assert nodes_holding(tab, ".bf-method-mark, .bf-handler-line, .bf-cover-line") == []
    finally:
        context.close()


def test_in_port_the_method_marks_stand_on_policy_and_on_three_boxes_of_their_own_places(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        assert nodes_holding(tab, ".bf-method-mark") == [
            "cntn_to_dcsn.value:Expectation:1",
            "cntn_to_dcsn:Evaluation",
            "policy.euler:Expectation:1",
            "policy___group___",
        ]
    finally:
        context.close()


def test_in_port_the_handler_lines_stand_on_policy_and_on_the_value_expectation_alone(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        assert tab.evaluate(HANDLER_LINES_JS) == {
            "cntn_to_dcsn.value:Expectation:1": "cons-port:gauss_hermite",
            "policy___group___": "cons-port:share_search",
        }
    finally:
        context.close()


def test_in_port_one_cover_line_of_policy_runs_beside_its_five_boxes(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        assert nodes_holding(tab, ".bf-cover-line") == ["policy___group___"]
        assert tab.locator(NODE.format("policy___group___") + " .bf-cover-line").count() == 1
        place = tab.evaluate(COVER_JS, "policy___group___")
        covered = [tab.evaluate(BOX_JS, box) for box in POLICY_BOXES]
        assert all(place["cover"]["right"] < box["left"] for box in covered), (place, covered)
        assert place["cover"]["top"] <= min(box["top"] for box in covered), (place, covered)
        assert place["cover"]["bottom"] >= max(box["bottom"] for box in covered), (place, covered)
    finally:
        context.close()


def test_in_port_the_closed_value_builder_shows_its_method_mark_and_no_handler_line(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        assert tab.locator(NODE.format("cntn_to_dcsn___group___") + " > .bf-layer > .bf-method-mark").count() == 0
        tab.click(NODE.format("cntn_to_dcsn___group___") + " > .bf-layer > .bf-toggle")
        closed = NODE.format("cntn_to_dcsn___group___") + " .bf-closed"
        tab.wait_for_selector(closed + " > .bf-method-mark", timeout=30_000)
        assert tab.get_attribute(closed + " > .bf-method-mark", "title") == "!gauss_hermite, !Linear"
        assert tab.locator(closed + " > .bf-handler-line").count() == 0
    finally:
        context.close()


def test_in_port_the_pointer_on_the_handler_line_of_policy_lights_the_method_marks_of_policy_and_its_euler_expectation(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        tab.hover(NODE.format("policy___group___") + " > .bf-layer > .bf-handler-line")
        wait_until(
            lambda: nodes_holding(tab, ".bf-method-mark.bf-lit-sign") == LIT_BY_POLICY,
            10.0,
            "the two method marks lit",
        )
    finally:
        context.close()


def test_in_port_the_pointer_on_the_handler_line_of_policy_gives_its_five_boxes_the_edge_of_a_box_under_the_pointer(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        tab.hover(NODE.format("policy___group___") + " > .bf-layer > .bf-handler-line")
        wait_until(lambda: nodes_holding(tab, ".bf-box.bf-covered") == POLICY_BOXES, 10.0, "the five boxes covered")
        tab.hover(NODE.format("policy:Pullback") + " .bf-box")
        hovered = tab.evaluate(EDGE_JS, "policy:Pullback")
        tab.hover(NODE.format("policy___group___") + " > .bf-layer > .bf-handler-line")
        wait_until(lambda: nodes_holding(tab, ".bf-box.bf-covered") == POLICY_BOXES, 10.0, "the five boxes covered")
        edges = {box: tab.evaluate(EDGE_JS, box) for box in POLICY_BOXES if box != "policy:Evaluation"}
        assert set(edges.values()) == {hovered}, (hovered, edges)
    finally:
        context.close()


def test_in_port_the_covered_output_box_keeps_its_accent_edge(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        rest = tab.evaluate(EDGE_JS, "policy:Evaluation")
        tab.hover(NODE.format("policy___group___") + " > .bf-layer > .bf-handler-line")
        tab.wait_for_selector(NODE.format("policy:Evaluation") + " .bf-box.bf-output.bf-covered", timeout=10_000)
        covered = tab.evaluate(EDGE_JS, "policy:Evaluation")
        assert covered != rest and covered.startswith(rest), (rest, covered)
    finally:
        context.close()


def test_in_port_the_pointer_on_the_euler_expectation_lights_the_handler_line_of_policy(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        tab.hover(NODE.format("policy.euler:Expectation:1") + " .bf-name")
        wait_until(
            lambda: nodes_holding(tab, ".bf-handler-line.bf-lit-sign") == ["policy___group___"],
            10.0,
            "the handler line of policy lit",
        )
    finally:
        context.close()


def test_tab_from_the_policy_builder_moves_the_keyboard_focus_to_its_method_mark(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        tab.locator(NODE.format("policy___group___") + " > .bf-layer").focus()
        tab.keyboard.press("Tab")
        wait_until(
            lambda: tab.evaluate(FOCUSED_JS, NODE.format("policy___group___") + " > .bf-layer > .bf-method-mark"),
            5.0,
            "the method mark of policy in focus",
        )
    finally:
        context.close()


# each place of the open popover: its name, and each row as its word and the text of its value
POPOVER_JS = r"""
() => Array.from(document.querySelectorAll('.bf-method-popover .bl-place')).map((place) => [
  place.querySelector('.bl-place-name').textContent,
  Array.from(place.querySelectorAll('.bl-entry-row')).map((row) => [
    row.querySelector('.bl-entry-key').textContent, row.querySelector('.bl-entry-value').textContent])])
"""
SETTING_NAMES_JS = "() => Array.from(document.querySelectorAll('.bf-method-popover .bl-setting-name'), (n) => n.textContent)"


def press_mark(tab, url: str, relpath: str = DEMONSTRATION_CONS) -> None:
    """Opens the stage file `relpath` and presses the method mark of the box of the Evaluation of cntn_to_dcsn."""
    open_stage(tab, url, relpath)
    tab.click(MARK.format(EVALUATION))
    tab.wait_for_selector(".bf-method-popover", timeout=10_000)


def test_a_press_on_the_method_mark_of_the_evaluation_opens_its_entries_with_the_handler_named_at_its_builder(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        press_mark(tab, server_on(consport_vfi_folder))
        [(name, rows)] = tab.evaluate(POPOVER_JS)
        assert name == "cntn_to_dcsn.evaluate"
        assert [word for word, _ in rows] == ["Method", "Grid", "Settings", "Handler"], rows
        assert rows[0][1] == "!Linear" and rows[1][1] == "!Cartesian(m=(m_min, m_max, n_m, !expmult))", rows
        assert tab.evaluate(SETTING_NAMES_JS) == ["m_min", "m_max", "n_m"]
        assert rows[3][1] == "cons-port:consumption_searchnamed atcntn_to_dcsn", rows
    finally:
        context.close()


def test_the_entries_of_a_box_that_no_handler_computes_end_with_none_named(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        press_mark(tab, server_on(consport_vfi_folder), DEMONSTRATION_PORT)
        [(name, rows)] = tab.evaluate(POPOVER_JS)
        assert name == "cntn_to_dcsn.evaluate"
        assert rows[-1] == ["Handler", "none named"], rows
    finally:
        context.close()


def test_a_press_on_a_method_mark_keeps_the_selection_and_the_viewport(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        open_stage(tab, server_on(consport_vfi_folder), DEMONSTRATION_CONS)
        select_node(tab, "cntn_to_dcsn:Pullback", "backward")
        wait_until(lambda: flow_handle(tab, "selection") == "cntn_to_dcsn:Pullback", 10.0, "the Pullback selected")
        before = (flow_handle(tab, "selection"), flow_handle(tab, "view"))
        tab.click(MARK.format(EVALUATION))
        tab.wait_for_selector(".bf-method-popover", timeout=10_000)
        assert (flow_handle(tab, "selection"), flow_handle(tab, "view")) == before
    finally:
        context.close()


def test_escape_closes_the_popover_and_returns_the_focus_to_the_method_mark(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        press_mark(tab, server_on(consport_vfi_folder))
        tab.keyboard.press("Escape")
        tab.wait_for_selector(".bf-method-popover", state="detached", timeout=10_000)
        assert tab.evaluate(FOCUSED_JS, MARK.format(EVALUATION))
    finally:
        context.close()


def test_a_press_on_the_ground_of_the_graph_closes_the_popover(browser, server_on, consport_vfi_folder):
    context, tab = new_tab(browser)
    try:
        press_mark(tab, server_on(consport_vfi_folder))
        tab.click(".bl-view-host .react-flow__pane", position={"x": 5, "y": 5})
        tab.wait_for_selector(".bf-method-popover", state="detached", timeout=10_000)
    finally:
        context.close()


def test_a_press_on_the_name_of_a_place_opens_the_methods_file_at_the_line_of_its_entry(
    browser, server_on, consport_vfi_folder
):
    context, tab = new_tab(browser)
    try:
        press_mark(tab, server_on(consport_vfi_folder))
        tab.click(".bf-method-popover .bl-place-name")
        wait_until(
            lambda: open_path_shown(tab) == "declaration/stages/cons/methods.vfi.bl" and active_line(tab) == 20,
            30.0,
            "methods.vfi.bl open at line 20",
        )
    finally:
        context.close()
