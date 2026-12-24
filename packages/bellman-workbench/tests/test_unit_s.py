"""The tests of unit S, design pass 14 (AAS, 21 October 2026: "in the backward builder, there are still multiple
wires across a single branch?"; "yes this needs to be updated at the stage level too, lets get everything
consistent!"; "make the vertical view default; moreover once a view is selected it should stay that way even if we
switch stages or views"; "also some text overlaps boxes"), the development repository's record of design pass 14, one line per
bundle, §6, the graph's items: the stage graph's lines
(§1, whose bundling is retired with the marginal wires: a value is one wire, and the test of the ten
bundles is deleted), the vertical layout by default and the direction kept (§2) and the markers laid out
downward (§3); and, from the controller's sections, no `:result` on the page (§4), Matsya's composer a
centered text field (§5), the trellis's Initial view (§7) and the Recipe's add glyph (§8). Every test reads the page's elements, never a screenshot's pixels, on a copy of the durables model,
its stage file `tenure.bl` and its trellis at periods 0 to 2, the restriction the trellis of 51 periods opens
with."""

from __future__ import annotations

from workbench_support import (
    LAYOUT_KEY,
    MATSYA_TOGGLE,
    RECIPE_FILE,
    TWO_FRAMES_JS,
    VIEW_STATE_JS,
    _zoom_over,
    bound_as_the_recipe_binds,
    choose_view,
    click_join,
    flow_handle,
    graph_named,
    lay_out_left_to_right,
    lay_out_top_to_bottom,
    layout_button,
    new_tab,
    open_file,
    open_trellis,
    panel_heads,
    property_color,
    record_layouts,
    restrict,
    restriction_shown,
    select_node,
    status_text,
    view_still,
    viewport,
    wait_until,
)

from bellman_workbench import model

# the stage file whose graphs the tests read
TENURE_FILE = "declaration/stages/tenure/tenure.bl"
# the hover of the foot's layout button in each direction of the page (design pass 14 §2, rule 1)
TO_THE_RIGHT, DOWNWARD = "Lay out from left to right", "Lay out from top to bottom"
# the labels of the two `outside` markers of the trellis at periods 0 to 2, the occurrences of periods[3] that
# tenure of periods[2] writes
OUTSIDE_LABELS = {"periods[3]/keeper_cons", "periods[3]/adjuster_cons"}

# The lines the region draws, in the flow's units at the view's scale: each edge's writer and reader, the nodes
# its two handles stand on, and their ports; its count's text and whether the count is drawn; its slash's stroke
# and the distance of the slash's middle from the plug's center; its title; whether its path is lit and whether
# it ends in an arrowhead; and whether a click selects it.
LINES_JS = r"""
() => {
  const host = document.querySelector('.bl-view-host');
  const flow = host.querySelector('.react-flow');
  const pane = flow.getBoundingClientRect();
  const view = new DOMMatrixReadOnly(getComputedStyle(flow.querySelector('.react-flow__viewport')).transform);
  const zoom = view.a;
  const toFlow = (x, y) => ({x: (x - pane.left - view.e) / zoom, y: (y - pane.top - view.f) / zoom});
  const center = (element) => { const r = element.getBoundingClientRect(); return toFlow((r.left + r.right) / 2, (r.top + r.bottom) / 2); };
  const handles = {};
  for (const h of host.querySelectorAll('.react-flow__handle')) handles[h.dataset.handleid] = h;
  return Array.from(host.querySelectorAll('.react-flow__edge'), (edge) => {
    const [sp, tp] = (edge.dataset.id || '').split('>>');
    const s = handles[sp], t = handles[tp];
    const path = edge.querySelector('.react-flow__edge-path'), count = edge.querySelector('.bf-cable-count');
    const bus = edge.querySelector('.bf-cable-bus'), title = edge.querySelector('title');
    let slash = null;
    if (bus && s) {
      const [a, b] = (bus.getAttribute('d') || '').slice(1).split('L').map((p) => p.split(',').map(Number));
      const middle = {x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2}, plug = center(s);
      slash = {stroke: getComputedStyle(bus).stroke, fromPlug: Math.hypot(middle.x - plug.x, middle.y - plug.y)};
    }
    return {
      id: edge.dataset.id,
      source: s ? s.closest('.react-flow__node').dataset.id : null, out: sp.split('::out::')[1],
      target: t ? t.closest('.react-flow__node').dataset.id : null, into: tp?.split('::in::')[1],
      count: count ? count.textContent : null, countShown: count ? getComputedStyle(count).display !== 'none' : false,
      countFill: count ? getComputedStyle(count).fill : null, slash, title: title ? title.textContent : null,
      lit: !!path && path.classList.contains('bf-lit'), arrow: !!edge.querySelector('.bf-arrow'),
      selectable: edge.classList.contains('selectable') || edge.classList.contains('bf-pair-bundle'),
    };
  });
}
"""

# The ports of a box of the stage graph, by its node id: each handle's side, its port, its hover, whether it is lit
# and its fill as the browser draws it.
PORTS_JS = r"""
(nodeId) => {
  const node = document.querySelector(`.bl-view-host .react-flow__node[data-id="${CSS.escape(nodeId)}"]`);
  if (!node) return null;
  return Array.from(node.querySelectorAll('.react-flow__handle'), (h) => ({
    side: h.classList.contains('source') ? 'writing' : 'reading', handle: h.dataset.handleid,
    port: (h.dataset.handleid || '').split(/::(?:out|in)::/)[1], title: h.getAttribute('title'),
    lit: h.classList.contains('bf-lit'), fill: getComputedStyle(h).backgroundColor}));
}
"""

# The period frames the region draws, each with its place in the flow's units; the box of every boundary marker's
# label and of every card on the screen; the pairs of labels that meet and the labels that meet a card; and, for
# the two `outside` markers where both are drawn, their marks' centers on the screen.
TRELLIS_JS = r"""
() => {
  const host = document.querySelector('.bl-view-host');
  const place = (n) => { const f = /translate\(\s*(-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(n.style.transform); return f ? {x: Number(f[1]), y: Number(f[2])} : null; };
  const frames = Array.from(host.querySelectorAll('.react-flow__node'))
    .filter((n) => n.querySelector(':scope > .bf-layer.bf-period')).map((n) => ({id: n.dataset.id, at: place(n)}));
  const box = (e) => { const r = e.getBoundingClientRect(); return {left: r.left, right: r.right, top: r.top, bottom: r.bottom}; };
  const labels = Array.from(host.querySelectorAll('.bf-marker > .bf-boundary-label'), (l) => ({text: l.textContent, box: box(l)}));
  const cards = Array.from(host.querySelectorAll('.react-flow__node > .bf-card'), (c) => ({id: c.parentElement.dataset.id, box: box(c)}));
  const meets = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  const labelsMeeting = [], cardsMet = [];
  labels.forEach((l, i) => {
    labels.slice(i + 1).forEach((o) => { if (meets(l.box, o.box)) labelsMeeting.push([l.text, o.text]); });
    cards.forEach((c) => { if (meets(l.box, c.box)) cardsMet.push([l.text, c.id]); });
  });
  const outside = Array.from(host.querySelectorAll('.bf-marker[data-kind="outside"]'), (m) => {
    const r = m.getBoundingClientRect(), label = m.querySelector('.bf-boundary-label');
    return {target: m.dataset.target, x: (r.left + r.right) / 2, y: (r.top + r.bottom) / 2, labelWidth: label ? label.getBoundingClientRect().width : 0};
  });
  return {frames, labels: labels.map((l) => l.text), labelsMeeting, cardsMet, outside};
}
"""
# the page's layout direction as the browser's storage keeps it, null where it keeps none (design pass 14 §2)
STORED_JS = "() => { try { return window.localStorage.getItem(%s); } catch (error) { return 'refused'; } }" % repr(LAYOUT_KEY)
# the place of each box of the stage graph, by its node id
PLACES_JS = r"""
() => Object.fromEntries(Array.from(document.querySelectorAll('.bl-view-host .react-flow__node'), (n) => {
  const f = /translate\(\s*(-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(n.style.transform);
  return [n.dataset.id, f ? [Number(f[1]), Number(f[2])] : null];
}))
"""


def at_scale_one(tab) -> None:
    """Sets the view's scale to 1 where it stands, as the graph's handle sets a view (R-D29), and waits for two
    frames at that scale."""
    view = viewport(tab)
    flow_handle(tab, "setView", {"viewport": {"x": view["x"], "y": view["y"], "zoom": 1.0}, "selection": None})
    wait_until(lambda: abs(viewport(tab)["zoom"] - 1.0) <= 1e-6, 5.0, "the view at scale 1")
    tab.evaluate(TWO_FRAMES_JS)


def lines_drawn(tab) -> int:
    """The number of edges the region draws."""
    return tab.evaluate("() => document.querySelectorAll('.bl-view-host .react-flow__edge').length")


def open_tenure(tab, url: str) -> None:
    """Opens tenure.bl from the tree and waits for its backward graph's lines at scale 1."""
    open_file(tab, url, TENURE_FILE)
    wait_until(lambda: lines_drawn(tab) > 0, 60.0, "the backward graph's lines")
    tab.wait_for_timeout(500)
    at_scale_one(tab)


def stored_layout(tab):
    """The direction the browser's storage keeps under LAYOUT_KEY, None where it keeps none."""
    return tab.evaluate(STORED_JS)


def one_edge(frames: list, axis: str) -> bool:
    """Whether every period frame of `frames` (TRELLIS_JS) shares one place on `axis`, `x` for one left edge, laid
    out downward, and `y` for one top edge, laid out to the right, within 0.01 px."""
    places = [f["at"][axis] for f in frames]
    return len(frames) == 3 and max(places) - min(places) <= 0.01


def trellis_at_rest(tab, direction: str) -> None:
    """Chooses the trellis graph `direction`, waits until it is laid out and at rest, and sets the scale to 1."""
    choose_view(tab, None, direction)
    wait_until(lambda: tab.evaluate(VIEW_STATE_JS)["current"], 60.0, f"the {direction} graph")
    wait_until(lambda: view_still(tab), 30.0, f"the {direction} graph at rest")
    at_scale_one(tab)


def test_the_forward_graph_of_tenure_keeps_two_measure_lines_into_outputs(browser, server_on, durables_folder):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_tenure(tab, url)
        record_layouts(tab)
        choose_view(tab, None, "forward")
        wait_until(lambda: tab.evaluate(VIEW_STATE_JS)["current"], 60.0, "the forward graph")
        wait_until(lambda: view_still(tab), 30.0, "the forward graph at rest")
        lines = tab.evaluate(LINES_JS)
        assert len(lines) == 5 and not any(line["count"] or line["slash"] for line in lines), lines
        # the two measures into `Outputs` stay two lines at two ports, as the
        # forward trellis draws one cable per route
        into = sorted((line["source"], line["out"], line["into"]) for line in lines if line["target"] == "GraphOutputs")
        assert into == [
            ("dcsn_to_cntn:Pushforward", "tenure:measure:cntn:adjust", "tenure:measure:cntn:adjust"),
            ("dcsn_to_cntn:Pushforward", "tenure:measure:cntn:keep", "tenure:measure:cntn:keep"),
        ], into
        assert [(p["side"], p["port"]) for p in tab.evaluate(PORTS_JS, "GraphOutputs")] == [
            ("reading", "tenure:measure:cntn:keep"), ("reading", "tenure:measure:cntn:adjust")
        ]
        inputs = tab.locator('.bl-view-host .react-flow__node[data-id="GraphInputs"]')
        outputs = tab.locator('.bl-view-host .react-flow__node[data-id="GraphOutputs"]')
        assert inputs.locator(".bf-name").inner_text() == "Input measure"
        assert outputs.locator(".bf-name").inner_text() == "Output measures"
        assert inputs.locator(".bf-out").all_text_contents() == ["μ≺"]
        assert outputs.locator(".bf-in").all_text_contents() == ["μ_keep≻", "μ_adjust≻"]
        select_node(tab, "GraphOutputs", "forward")
        wait_until(lambda: "Output measures" in panel_heads(tab), 20, "the output measure details")
        assert tab.locator(".bl-details-context").inner_text() == "Output measures"
        assert "finite measure on" in tab.locator(".bl-signature").inner_text()
    finally:
        context.close()


def test_expanded_forward_occurrence_shows_operators_and_measure_wires(
    browser, server_on, durables_folder
):
    context, tab = new_tab(browser)
    try:
        open_trellis(tab, server_on(durables_folder), RECIPE_FILE)
        record_layouts(tab)
        choose_view(tab, "operator", "forward")
        wait_until(lambda: view_still(tab), 40, "the forward operator graph")
        occurrence = "periods[0]/adjuster_cons"
        graph_node = '.bl-view-host .react-flow__node[data-id="{}"]'
        chevron = tab.locator(graph_node.format(occurrence + "___group___") + " .bf-chevron")
        chevron.focus()
        tab.keyboard.press("Tab")
        tab.locator(f'.react-flow__node[data-id^="{occurrence}/"] > .bf-builder:focus').wait_for()
        tab.keyboard.press("Tab")
        tab.locator(f'.react-flow__node[data-id^="{occurrence}/"] .bf-builder-toggle:focus').wait_for()
        tab.keyboard.press("Shift+Tab")
        tab.keyboard.press("Shift+Tab")
        tab.locator(graph_node.format(occurrence + "___group___") + " .bf-chevron:focus").wait_for()
        chevron.click()
        pushforward = f"{occurrence}/dcsn_to_cntn:Pushforward"
        operator = tab.locator(graph_node.format(pushforward) + " .bf-box")
        operator.wait_for(state="attached")
        wait_until(lambda: view_still(tab), 40, "the expanded adjuster")
        for name in ("GraphInputs", "GraphOutputs"):
            assert tab.locator(graph_node.format(f"{occurrence}/{name}")).count() == 0

        lines = tab.evaluate(LINES_JS)
        assert any(
            line["target"] == pushforward and line["into"] == f"{occurrence}/adjuster_cons:measure:dcsn"
            for line in lines
        )
        assert any(
            line["source"] == pushforward and line["out"] == f"{occurrence}/adjuster_cons:measure:cntn"
            for line in lines
        )

        operator.focus()
        tab.keyboard.press("Tab")
        focused_node = "() => document.activeElement.closest('.react-flow__node')?.dataset.id"
        wait_until(
            lambda: (node_id := tab.evaluate(focused_node)) and node_id != pushforward,
            5.0,
            "focus beyond the expanded adjuster's pushforward",
        )
    finally:
        context.close()


def test_the_page_opens_laid_out_downward_and_keeps_a_turn_across_graphs_and_tabs(
    browser, server_on, durables_folder
):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_trellis(tab, url, RECIPE_FILE)
        assert restriction_shown(tab) == "periods 0–2"
        record_layouts(tab)
        tab.wait_for_timeout(500)
        found = tab.evaluate(TRELLIS_JS)
        assert one_edge(found["frames"], "x") and not one_edge(found["frames"], "y"), found["frames"]
        assert layout_button(tab) == "horizontal" and tab.get_attribute(".bl-layout-button", "title") == TO_THE_RIGHT
        assert stored_layout(tab) is None
        # the turn
        tab.click(".bl-layout-button")
        wait_until(lambda: layout_button(tab) == "vertical", 10.0, "the button reads vertical")
        wait_until(lambda: view_still(tab), 60.0, "the trellis laid out to the right")
        found = tab.evaluate(TRELLIS_JS)
        assert one_edge(found["frames"], "y") and not one_edge(found["frames"], "x"), found["frames"]
        assert tab.get_attribute(".bl-layout-button", "title") == DOWNWARD
        assert stored_layout(tab) == "horizontal"
        # the stage opened after the turn is laid out to the right too
        open_tenure(tab, url)
        assert layout_button(tab) == "vertical"
        places = tab.evaluate(PLACES_JS)
        assert places["GraphInputs"][0] < places["GraphOutputs"][0], places
        assert abs(places["GraphInputs"][1] - places["GraphOutputs"][1]) < abs(places["GraphInputs"][0] - places["GraphOutputs"][0]), places
        # the trellis opened again, a reload of the page, keeps the direction
        open_trellis(tab, url, RECIPE_FILE)
        record_layouts(tab)
        tab.wait_for_timeout(500)
        found = tab.evaluate(TRELLIS_JS)
        assert one_edge(found["frames"], "y"), found["frames"]
        assert layout_button(tab) == "vertical" and stored_layout(tab) == "horizontal"
        # a new tab of the same browser context opens in the kept direction
        other = context.new_page()
        other.on("pageerror", lambda error: print(f"page error: {error}"))
        open_trellis(other, url, RECIPE_FILE)
        record_layouts(other)
        other.wait_for_timeout(500)
        found = other.evaluate(TRELLIS_JS)
        assert one_edge(found["frames"], "y"), found["frames"]
        assert layout_button(other) == "vertical" and stored_layout(other) == "horizontal"
        # turning back removes the stored value
        other.click(".bl-layout-button")
        wait_until(lambda: layout_button(other) == "horizontal", 10.0, "the button reads horizontal")
        wait_until(lambda: view_still(other), 60.0, "the trellis laid out downward again")
        found = other.evaluate(TRELLIS_JS)
        assert one_edge(found["frames"], "x"), found["frames"]
        assert other.get_attribute(".bl-layout-button", "title") == TO_THE_RIGHT
        assert stored_layout(other) is None
        print("unit S: the trellis opens downward; the turn is kept across the stage, the trellis and a new tab, and turning back stores nothing")
    finally:
        context.close()


def test_no_marker_label_meets_another_label_or_a_card_laid_out_downward(browser, server_on, durables_folder):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_trellis(tab, url, RECIPE_FILE)
        assert restriction_shown(tab) == "periods 0–2"
        record_layouts(tab)
        for direction in ("forward", "backward"):
            trellis_at_rest(tab, direction)
            found = tab.evaluate(TRELLIS_JS)
            assert one_edge(found["frames"], "x"), (direction, found["frames"])
            assert found["labels"] and not found["labelsMeeting"] and not found["cardsMet"], (direction, found)
            assert set(found["labels"]) >= OUTSIDE_LABELS, (direction, found["labels"])
            if direction == "backward":
                outside = {m["target"]: m for m in found["outside"]}
                assert set(outside) == OUTSIDE_LABELS, outside
                keeper, adjuster = outside["periods[3]/keeper_cons"], outside["periods[3]/adjuster_cons"]
                widest = max(keeper["labelWidth"], adjuster["labelWidth"])
                assert abs(keeper["x"] - adjuster["x"]) >= widest + 8 - 0.5, (keeper, adjuster)
                assert abs(keeper["y"] - adjuster["y"]) <= 0.5, (keeper, adjuster)
            print(f"unit S: the {direction} graph's {len(found['labels'])} marker labels meet no label and no card")
    finally:
        context.close()

# --- the controller's tests of design pass 14 §§4, 5, 7, 8 and 10 ---

# The hovers, titles and texts of the page that hold the mark `:result`
# (design pass 14 §4), and a sample of the expectation's port hovers.
RESULT_JS = r"""
() => {
  const found = [];
  for (const element of document.querySelectorAll('[title]')) {
    const text = element.getAttribute('title') || '';
    if (text.includes(':result')) found.push(text.slice(0, 120));
  }
  for (const element of document.querySelectorAll('title')) {
    const text = element.textContent || '';
    if (text.includes(':result')) found.push(text.slice(0, 120));
  }
  const texts = Array.from(document.querySelectorAll('.bl-window *'))
    .filter((element) => element.children.length === 0 && (element.textContent || '').includes(':result'))
    .map((element) => element.textContent.trim().slice(0, 120));
  const sample = Array.from(document.querySelectorAll('.react-flow__handle[title]'))
    .map((handle) => handle.getAttribute('title'))
    .filter((text) => text.includes('Expectation'));
  return { found, texts, sample };
}
"""

# The composer of Matsya's column (design pass 14 §5; amendment 07 of spec
# 0.4, §2 item 2): the control's tag, its placeholder and spoken name, its
# box, its inner element's box, the top of the line's band, the inner
# element's top with its border and padding, and the line's height, and
# the box of the icon button `Ask`.
COMPOSER_JS = r"""
() => {
  const R = (element) => {
    const r = element.getBoundingClientRect();
    return { left: r.left, top: r.top, width: r.width, height: r.height };
  };
  const host = document.querySelector('.bl-matsya-field vscode-textarea');
  if (!host) return null;
  const input = host.shadowRoot && host.shadowRoot.querySelector('textarea');
  const style = input ? getComputedStyle(input) : null;
  const ask = document.querySelector('.bl-matsya-ask');
  const foot = document.querySelector('.bl-matsya-foot');
  const box = document.querySelector('.bl-matsya-row');
  return {
    tag: host.tagName.toLowerCase(),
    placeholder: host.getAttribute('placeholder'),
    name: host.getAttribute('aria-label'),
    host: R(host),
    input: input ? R(input) : null,
    band: input ? R(input).top + parseFloat(style.borderTopWidth) + parseFloat(style.paddingTop) : null,
    line: style ? parseFloat(style.lineHeight) : null,
    ask: ask ? R(ask) : null,
    foot: foot ? R(foot) : null,
    box: box ? R(box) : null,
  };
}
"""

# The Recipe's add control (design pass 14 §8): the glyph's box and font
# size, and the word's box and cap height from its font metrics.
RECIPE_ADD_JS = r"""
() => {
  const button = document.querySelector('.bl-recipe-add-stage');
  const glyph = button && button.querySelector('.codicon');
  if (!button || !glyph) return null;
  const R = (element) => {
    const r = element.getBoundingClientRect();
    return { left: r.left, top: r.top, width: r.width, height: r.height };
  };
  const word = Array.from(button.childNodes).find((node) => node.nodeType === 3 && node.textContent.trim());
  const range = document.createRange();
  range.selectNodeContents(word);
  const wordBox = range.getBoundingClientRect();
  return { glyph: R(glyph), size: getComputedStyle(glyph).fontSize,
           word: { left: wordBox.left, top: wordBox.top, width: wordBox.width, height: wordBox.height },
           text: word.textContent.trim() };
}
"""

# The trellis's initial diagram as the page draws it (design pass 14 §7):
# the graph named by the bar, the field boxes by perch layer, the closed
# cards of its stage occurrences, the join wires that carry a route, and
# the kind select's presence.
TRELLIS_INITIAL_JS = r"""
() => {
  const host = document.querySelector('.bl-view-host') || document;
  const bar = document.querySelector('.bl-graph-bar');
  const nodes = Array.from(host.querySelectorAll('.react-flow__node'));
  // a field box's node, `periods[0]/bequest/bequest:cntn:V`, the stage's own field id under the occurrence's address
  const fields = nodes.filter((node) => node.querySelector('.bf-box.bf-field')).map((node) => node.getAttribute('data-id'));
  // an open perch layer, `periods[0]/bequest/cntn___group___`, under its occurrence's layer
  const perches = nodes.filter((node) => node.querySelector(':scope > .bf-layer'))
    .map((node) => node.getAttribute('data-id'))
    .filter((id) => /\/(arvl|dcsn|cntn)___group___$/.test(id));
  const wires = Array.from(host.querySelectorAll('.react-flow__edge')).map((edge) => edge.getAttribute('data-id'));
  return {
    graph: bar && bar.getAttribute('data-graph'),
    kindSelect: !!document.querySelector('.bl-view-kind'),
    fields: fields.length,
    perches: perches.length,
    closed: host.querySelectorAll('.react-flow__node > .bf-card.bf-closed').length,
    wires: wires.length,
    errors: (window.__errors || []).slice(0, 3),
  };
}
"""
# Every closed card of the graph shown opened by its chevron, as a reader
# opens each stage occurrence of the trellis's Initial view, which opens
# with every one closed.
OPEN_CARDS_JS = """
() => document.querySelectorAll('.bl-view-host .bf-card.bf-closed > .bf-chevron')
  .forEach((chevron) => chevron.click())
"""
# the node of the occurrence of the tenure stage in the terminal period, in either kind of trellis graph
TENURE = '.bl-view-host .react-flow__node[data-id="periods[0]/tenure___group___"]'
# the hover and the spoken name of the foot's control that closes every stage occurrence
CLOSE_ALL_STAGES = "Close all stages in every graph"


def test_no_hover_label_or_type_of_the_stage_page_prints_result(browser, server_on, durables_folder):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_file(tab, url, TENURE_FILE)
        wait_until(
            lambda: tab.evaluate("() => document.querySelectorAll('.bl-view-host .react-flow__edge').length") >= 10,
            60.0,
            "the stage graph's wires",
        )
        drawn = tab.evaluate(RESULT_JS)
        assert drawn["found"] == [] and drawn["texts"] == [], drawn
        assert drawn["sample"], drawn
        # the expectation's port hovers spell the identity without the mark,
        # `(a, h, z) ↦ dcsn_to_arvl.value:Expectation:1(a, h, z)`
        assert all("Expectation:1(" in text for text in drawn["sample"]), drawn["sample"]
        print(f"unit S: no ':result' on the stage page; {len(drawn['sample'])} expectation hovers")
    finally:
        context.close()


def test_the_composer_is_a_text_area_of_one_line_whose_text_and_button_stand_on_one_axis(
    browser, server_on, durables_folder
):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_file(tab, url, TENURE_FILE)
        if not tab.evaluate("() => !!document.querySelector('.bl-matsya-field')"):
            tab.click(MATSYA_TOGGLE)
        wait_until(
            lambda: tab.evaluate("() => !!document.querySelector('.bl-matsya-field vscode-textarea')"),
            20.0,
            "the composer",
        )
        drawn = tab.evaluate(COMPOSER_JS)
        assert drawn["tag"] == "vscode-textarea", drawn
        assert (drawn["placeholder"], drawn["name"]) == ("Matsya query?", "Matsya query"), drawn
        host, inner, ask = drawn["host"], drawn["input"], drawn["ask"]
        assert abs(host["height"] - 26) <= 0.5, host
        assert inner is not None
        assert drawn["line"] == 18, drawn
        above = drawn["band"] - host["top"]
        below = (host["top"] + host["height"]) - (drawn["band"] + drawn["line"])
        assert abs(above - below) <= 1, (above, below)
        foot, box = drawn["foot"], drawn["box"]
        axis = foot["top"] + foot["height"] / 2
        assert abs((ask["top"] + ask["height"] / 2) - axis) <= 1, (ask, axis)
        assert abs((box["left"] + box["width"] - 8) - (ask["left"] + ask["width"])) <= 1, (ask, box)
        print(f"unit S: the composer {host['height']} px, its line {above} px from the top and {below} from the foot")
    finally:
        context.close()


def test_the_recipe_s_add_glyph_is_12_px_on_the_word_s_cap_height(browser, server_on, durables_folder):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_trellis(tab, url, RECIPE_FILE)
        wait_until(lambda: tab.evaluate("() => !!document.querySelector('.bl-recipe-add-stage')"), 20.0, "the add control")
        drawn = tab.evaluate(RECIPE_ADD_JS)
        assert drawn is not None and drawn["text"] == "Stage", drawn
        assert drawn["size"] == "12px", drawn
        assert abs(drawn["glyph"]["width"] - 12) <= 0.5 and abs(drawn["glyph"]["height"] - 12) <= 0.5, drawn
        # the word's cap height, about 0.72 of its 13-px size, sits in the upper part of its 18-px line box
        word = drawn["word"]
        cap_middle = word["top"] + word["height"] / 2
        glyph_middle = drawn["glyph"]["top"] + drawn["glyph"]["height"] / 2
        assert abs(glyph_middle - cap_middle) <= 1.5, (glyph_middle, cap_middle)
        print(f"unit S: the add glyph {drawn['glyph']['height']} px, its middle {glyph_middle - cap_middle:+.2f} px from the word's")
    finally:
        context.close()


def test_the_trellis_offers_the_initial_view_whose_joins_run_between_fields(
    browser, server_on, durables_folder
):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_trellis(tab, url, RECIPE_FILE)
        assert tab.evaluate("() => !!document.querySelector('.bl-view-kind')")
        choose_view(tab, "initial", None)
        # the view opens on the periods alone, each of the ten stage occurrences closed, as its card
        wait_until(lambda: tab.evaluate(TRELLIS_INITIAL_JS)["closed"] == 10, 60.0, "the ten closed cards")
        first = tab.evaluate(TRELLIS_INITIAL_JS)
        assert (first["graph"], first["fields"], first["perches"]) == ("backward initial diagram", 0, 0), first
        assert sorted(flow_handle(tab, "openLayers")) == ["periods[0]", "periods[1]", "periods[2]"]
        tab.evaluate(OPEN_CARDS_JS)
        wait_until(
            lambda: (now := tab.evaluate(TRELLIS_INITIAL_JS))["closed"] == 0 and now["fields"] > 0,
            60.0,
            "the fields of the initial diagram",
        )
        drawn = tab.evaluate(TRELLIS_INITIAL_JS)
        assert drawn["graph"] == "backward initial diagram", drawn
        assert drawn["kindSelect"] and drawn["fields"] >= 3 and drawn["perches"] >= 1, drawn
        assert drawn["wires"] >= 1 and drawn["errors"] == [], drawn
        choose_view(tab, "operator", None)
        wait_until(lambda: tab.evaluate(TRELLIS_INITIAL_JS)["graph"] == "backward", 30.0, "the builders graph")
        print(f"unit S: the trellis's initial diagram drew {drawn['fields']} fields in {drawn['perches']} perch layers and {drawn['wires']} wires")
    finally:
        context.close()


INITIAL_ROUTES_JS = r"""
(horizontal) => {
  const host = document.querySelector('.bl-view-host');
  const routes = Array.from(host.querySelectorAll('.bf-initial-route'));
  const name = (edge) => [
    edge.dataset.routeSource, edge.dataset.routeDestination, edge.dataset.routeBranch || '',
    Number(edge.dataset.routeCount)
  ];
  const axis = horizontal ? 'x' : 'y';
  const [near, far] = horizontal ? ['left', 'right'] : ['top', 'bottom'];
  const frames = [0, 1].map((h) => host.querySelector(
    `.react-flow__node[data-id="periods[${h}]___group___"]`
  ).getBoundingClientRect()).sort((a, b) => a[near] - b[near]);
  const gap = (frames[0][far] + frames[1][near]) / 2;
  const paths = Array.from(host.querySelectorAll('.react-flow__edge-path'), (path) => ({
    edge: path.closest('.react-flow__edge'),
    runs: path.getAttribute('d').split('M').filter(Boolean).map((run) =>
      run.split('L').map((point) => {
        const [x, y] = point.split(',').map(Number);
        return new DOMPoint(x, y).matrixTransform(path.getScreenCTM());
      })
    )
  }));
  // Each M starts a separate path, so a writer's last point and a reader's
  // first point are never counted as a line across the gap.
  const segments = (runs) => runs.flatMap((run) => run.slice(1).map((point, i) => [run[i], point]));
  const across = paths.flatMap(({edge, runs}) => {
    const count = segments(runs).filter(([from, to]) =>
      Math.min(from[axis], to[axis]) < gap && gap < Math.max(from[axis], to[axis])).length;
    return count ? [[edge.classList.contains('bf-initial-route') ? name(edge) : edge.dataset.id, count]] : [];
  });
  const bequest = 'periods[0]/bequest';
  const title = (edge) => edge.querySelector('title')?.textContent || '';
  const terminal = paths.filter(({edge}) => edge.dataset.routeDestination === bequest ||
    (edge.classList.contains('bf-initial-route-leg') && edge.dataset.id.includes(`>>${bequest}`)) ||
    (edge.classList.contains('bf-initial-shared-run') && title(edge).includes(bequest)));
  const shared = terminal.filter(({edge}) => edge.classList.contains('bf-initial-shared-run') &&
    ['periods[0]/keeper_cons', 'periods[0]/adjuster_cons'].every((writer) => title(edge).includes(writer)));
  const overlap = ([a, b], [c, d]) => ['x', 'y'].some((along) => {
    const across = along === 'x' ? 'y' : 'x';
    return [b, c, d].every((point) => Math.abs(point[across] - a[across]) < 0.01) &&
      Math.min(Math.max(a[along], b[along]), Math.max(c[along], d[along])) -
      Math.max(Math.min(a[along], b[along]), Math.min(c[along], d[along])) > 0.01;
  });
  const duplicatePaint = terminal.flatMap(({edge, runs}, i) => terminal.slice(i + 1).flatMap((other) =>
    segments(runs).some((segment) => segments(other.runs).some((part) => overlap(segment, part)))
      ? [[edge.dataset.id, other.edge.dataset.id]] : []));
  const arrows = Array.from(host.querySelectorAll('.react-flow__edge .bf-arrow'),
    (arrow) => new DOMPoint(0, 0).matrixTransform(arrow.getScreenCTM()));
  const atPort = (point, port) => {
    const box = port.getBoundingClientRect();
    return Math.hypot(point.x - (box.left + box.right) / 2, point.y - (box.top + box.bottom) / 2) < 1;
  };
  const arrivals = [
    ...['a', 'h', 'z'].map((field) => `periods[0]/tenure/tenure:arvl:${field}`),
    ...['a_bq', 'h_bq', 'z_bq'].map((field) => `periods[0]/bequest/bequest:arvl:${field}`)
  ].map((id) => {
    const input = host.querySelector(`.react-flow__node[data-id="${id}"] .react-flow__handle.target`);
    return input ? arrows.filter((point) => atPort(point, input)).length : null;
  });
  return {
    routes: routes.map(name), across, arrivals, duplicatePaint, room: frames[1][near] - frames[0][far],
    shared: shared.map(({edge}) => ({
      title: title(edge), hover: getComputedStyle(edge.querySelector('title').parentElement).pointerEvents,
      editable: edge.matches('.selectable, [tabindex="0"]') || !!edge.querySelector('.react-flow__edgeupdater')
    }))
  };
}
"""


def test_tab_moves_past_a_closed_initial_occurrence(browser, server_on, durables_folder):
    context, tab = new_tab(browser)
    try:
        open_trellis(tab, server_on(durables_folder), RECIPE_FILE)
        record_layouts(tab)
        choose_view(tab, "initial", "forward")
        wait_until(lambda: view_still(tab), 40, "the forward initial diagram")
        occurrence = '.bl-view-host .react-flow__node[data-id="periods[0]/adjuster_cons___group___"]'
        card = occurrence + " > .bf-card"
        tab.locator(card + " > .bf-toggle").focus()
        tab.keyboard.press("Tab")
        next_box = tab.locator(".bl-view-host .react-flow__node > :is(.bf-box, .bf-layer, .bf-marker):focus")
        next_box.wait_for(timeout=5_000)
        assert next_box.evaluate("element => element.closest('.react-flow__node').dataset.id") != "periods[0]/adjuster_cons___group___"
        tab.keyboard.press("Shift+Tab")
        tab.locator(card + " > .bf-toggle:focus").wait_for(timeout=5_000)
        tab.keyboard.press("Shift+Tab")
        tab.locator(card + ":focus").wait_for(timeout=5_000)
    finally:
        context.close()


def test_initial_join_arrows_point_to_the_reading_fields(browser, server_on, durables_folder):
    context, tab = new_tab(browser)
    try:
        open_trellis(tab, server_on(durables_folder), RECIPE_FILE)
        record_layouts(tab)
        choose_view(tab, "initial", "forward")
        wait_until(lambda: view_still(tab), 40, "the forward initial diagram")
        tab.evaluate(OPEN_CARDS_JS)
        wait_until(
            lambda: tab.evaluate(TRELLIS_INITIAL_JS)["closed"] == 0 and view_still(tab),
            40,
            "every occurrence of the forward initial diagram open",
        )
        across = [
            [f"periods[1]/{writer}", "periods[0]/tenure", "", 3]
            for writer in ("adjuster_cons", "keeper_cons")
        ]
        expected = [
            *across,
            ["periods[0]/adjuster_cons", "periods[0]/bequest", "", 3],
            ["periods[0]/keeper_cons", "periods[0]/bequest", "", 3],
            ["periods[0]/tenure", "periods[0]/adjuster_cons", "adjust", 2],
            ["periods[0]/tenure", "periods[0]/keeper_cons", "keep", 3],
        ]
        for horizontal, turn in ((True, lay_out_left_to_right), (False, lay_out_top_to_bottom)):
            turn(tab)
            wait_until(lambda: view_still(tab), 40, "the forward initial diagram")
            drawn = tab.evaluate(INITIAL_ROUTES_JS, horizontal)
            keys = [tuple(route[:3]) for route in drawn["routes"]]
            assert len(set(keys)) == len(keys), drawn["routes"]
            assert all(route in drawn["routes"] for route in expected), drawn["routes"]
            assert drawn["room"] > 0
            assert all(isinstance(route, list) for route, _ in drawn["across"]), drawn["across"]
            assert sorted(drawn["across"]) == [[route, 1] for route in across], drawn["across"]
            assert drawn["arrivals"] == [1, 1, 1, 1, 1, 1], drawn["arrivals"]
            assert drawn["duplicatePaint"] == []
            assert len(drawn["shared"]) == 3, drawn["shared"]
            for shared in drawn["shared"]:
                assert shared["hover"] == "stroke" and not shared["editable"], shared
            bequest = '.bl-view-host .react-flow__node[data-id="periods[0]/bequest___group___"]'
            tab.locator(bequest + " > .bf-layer > .bf-toggle").click()
            wait_until(lambda: view_still(tab), 40, "the closed Bequest card")
            closed = tab.evaluate(INITIAL_ROUTES_JS, horizontal)
            assert all(route in closed["routes"] for route in expected), closed["routes"]
            assert closed["duplicatePaint"] == []
            assert len(closed["shared"]) == 1, closed["shared"]
            shared = closed["shared"][0]
            assert shared["hover"] == "stroke" and not shared["editable"], shared
            assert "a_nxt_kp → a_bq" in shared["title"], shared
            assert "a_nxt_adj → a_bq" in shared["title"], shared
            tab.locator(bequest + " > .bf-card > .bf-toggle").click()
            wait_until(lambda: view_still(tab), 40, "the reopened Bequest occurrence")
    finally:
        context.close()



def test_close_all_stages_closes_the_stages_of_the_graph_shown_and_of_another_graph(
    browser, server_on, durables_folder
):
    context, tab = new_tab(browser)
    try:
        url = server_on(durables_folder)
        open_trellis(tab, url, RECIPE_FILE)
        record_layouts(tab)
        first = {}
        for kind in ("initial", "operator"):
            choose_view(tab, kind, "forward")
            wait_until(lambda: view_still(tab), 40, f"the forward {kind} graph")
            first[kind] = sorted(flow_handle(tab, "openLayers"))
            tab.locator(TENURE + " .bf-chevron").first.click()
            wait_until(
                lambda: len(flow_handle(tab, "openLayers")) > len(first[kind]) and view_still(tab),
                40,
                "the open tenure occurrence",
            )
        assert first["initial"] == ["periods[0]", "periods[1]", "periods[2]"]
        button = tab.locator(".bl-close-stages-button")
        signs = [button.get_attribute(name) for name in ("title", "label", "icon")]
        assert signs == [CLOSE_ALL_STAGES, CLOSE_ALL_STAGES, "collapse-all"]
        # one press closes the stages of the graph shown and of the graph shown before it
        button.click()
        for kind in ("operator", "initial"):
            choose_view(tab, kind, "forward")
            wait_until(
                lambda: sorted(flow_handle(tab, "openLayers")) == first[kind],
                40,
                f"the forward {kind} graph as at its first drawing",
            )
        # a stage's view holds no stage occurrence, and its foot no such control
        open_file(tab, url, TENURE_FILE)
        assert (tab.locator(".bl-graph-icon").count(), button.count()) == (4, 0)
    finally:
        context.close()


def test_a_period_alone_opens_the_initial_view_on_closed_stages_and_a_chevron_opens_one_whole(
    browser, server_on, durables_folder
):
    context, tab = new_tab(browser)
    try:
        open_trellis(tab, server_on(durables_folder), RECIPE_FILE)
        record_layouts(tab)
        choose_view(tab, "initial", "forward")
        wait_until(lambda: view_still(tab), 40, "the forward initial diagram")
        restrict(tab, "periods 0")
        closed = tab.locator(".bl-view-host .react-flow__node > .bf-card.bf-closed")
        wait_until(
            lambda: flow_handle(tab, "openLayers") == ["periods[0]"] and closed.count() == 4,
            60,
            "period 0 alone, its four stages closed",
        )
        tab.locator(TENURE + " .bf-chevron").click()
        tenure = "periods[0]/tenure"
        whole = ["periods[0]", tenure, *(f"{tenure}/{perch}" for perch in ("arvl", "cntn", "dcsn"))]
        wait_until(lambda: sorted(flow_handle(tab, "openLayers")) == whole, 40, "the tenure occurrence whole")
    finally:
        context.close()


BEQUEST_SHARED_POINT_JS = """
() => {
  const host = document.querySelector('.bl-view-host');
  const inputs = host.querySelectorAll(
    '.react-flow__node[data-id="periods[0]/bequest___group___"] .react-flow__handle.target');
  for (const path of host.querySelectorAll('.bf-shared-run path.bf-shared-hit')) {
    const matrix = path.getScreenCTM(), length = path.getTotalLength();
    const at = (distance) => path.getPointAtLength(distance).matrixTransform(matrix);
    const ends = [at(0), at(length)];
    const reachesBequest = Array.from(inputs).some((input) => {
      const box = input.getBoundingClientRect();
      return ends.some(({x, y}) =>
        Math.hypot(x - (box.left + box.right) / 2, y - (box.top + box.bottom) / 2) < 1);
    });
    if (reachesBequest) {
      const {x, y} = at(length / 2);
      return {x, y};
    }
  }
  return null;
}
"""


def test_shared_bequest_run_requires_an_explicit_native_connector_choice(browser, server_on, durables_folder):
    context, tab = new_tab(browser)
    try:
        open_trellis(tab, server_on(durables_folder), RECIPE_FILE)
        record_layouts(tab)
        choose_view(tab, "operator", "forward")
        wait_until(lambda: view_still(tab), 40, "the forward operator diagram")
        tab.evaluate("""() => {
          const host = document.querySelector('.bl-view-host');
          window.bequestJoins = { selected: [], edits: [] };
          host.addEventListener('join-chosen', (event) => window.bequestJoins.selected.push(event.detail.join));
          for (const name of ['moved', 'removed']) {
            host.addEventListener(name, (event) => window.bequestJoins.edits.push(event.detail));
          }
        }""")
        choice = tab.get_by_role("dialog", name="Shared connection")
        bequest = "periods[0]/bequest"
        keeper = "periods[0]/keeper_cons"
        adjuster = "periods[0]/adjuster_cons"
        keep_button = choice.get_by_role("button", name=f"{keeper} → {bequest}")
        adjust_button = choice.get_by_role("button", name=f"{adjuster} → {bequest}")
        selected = ".bf-join-wire.selected"
        for turn in (lay_out_left_to_right, lay_out_top_to_bottom):
            turn(tab)
            click_join(tab, "periods[1]", "periods[0]/tenure")
            tab.locator(selected + ".bf-join-pair").wait_for(state="attached")
            point = _zoom_over(tab, lambda: tab.evaluate(BEQUEST_SHARED_POINT_JS))
            tab.mouse.click(point["x"], point["y"])
            choice.wait_for()
            assert keep_button.count() == adjust_button.count() == 1
            assert tab.evaluate("() => window.bequestJoins.selected.at(-1)") is None
            tab.locator(selected).wait_for(state="detached")
            keep_button.press("Delete")
            assert choice.is_visible()
            keep_button.press("Escape")
            choice.wait_for(state="hidden")
            tab.locator(".bf-shared-run:focus").wait_for(state="attached")
            tab.keyboard.press("Delete")
            assert tab.evaluate("() => window.bequestJoins.edits") == []

            tab.keyboard.press("Enter")
            choice.wait_for()
            adjust_button.press("Enter")
            choice.wait_for(state="hidden")
            tab.locator(f'{selected}[data-from="{adjuster}"][data-to="{bequest}"]').wait_for(state="attached")
            record = tab.evaluate("() => window.bequestJoins.selected.at(-1)")
            assert (record["from"], record["to"]) == (adjuster, bequest)
            assert record["sourceHandle"] and record["targetHandle"]
            assert "a_nxt_adj → a_bq" in record["join"] and "a_nxt_kp" not in record["join"]
            assert tab.evaluate("() => window.bequestJoins.edits") == []
            point = tab.evaluate(BEQUEST_SHARED_POINT_JS)
            assert point is not None
            tab.mouse.move(point["x"], point["y"])
            tab.mouse.click(point["x"], point["y"])
            choice.wait_for()
            assert tab.evaluate("() => window.bequestJoins.selected.at(-1)") is None
            keep_button.press("Escape")
            choice.wait_for(state="hidden")
    finally:
        context.close()
