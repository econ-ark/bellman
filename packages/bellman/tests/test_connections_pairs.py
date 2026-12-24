"""The connections between the stages of a trellis: the pairs that connectors
author and that equal names infer, their endpoints, the candidates and their
rejection as a cycle or as disputed, where one variable has several
candidates, the routes, the joins and the order of a period, the variables
that no join reaches, and the connection report of an unfinished trellis.

An endpoint that names no variable or several, a continuation variable that
two entries map and an authored cycle stay on the constructed trellis with a
diagnostic, and the forward order refuses the last two. A test that gives
the calibrations as mappings calls `select_connections` directly."""

import re
from copy import deepcopy

import pytest
from application_files import PORTFOLIO
from model_explorer_views import needs_viewer
from stage_builders import stage_from_text
from stage_texts import BOUNDED, TWO_STATE_IDENTITY, UNCHANGED, renamed
from trellises import (
    candidate_groups,
    declarations_copy,
    one_route,
    period_record,
    port_cons_vfi_trellis_file_without_connectors,
    printed_pairs,
    rejected_pairs,
    selection_of_periods,
)

from bellman.factory.connections import select_connections
from bellman.factory.joins import checked_selection, forward_order, period_joins
from bellman.refusals import ConstructionError, FactoryError
from bellman.stage import elaborate_stage, load_stage
from bellman.trellis import (
    accrete,
    connection_report,
    diagram_trellis,
    elaborate_trellis,
    inter_period_joins,
    load_trellis,
    specify_trellis,
    to_model_explorer,
    unjoined_fields,
    unpaired_joins,
)

# the connector that maps the two variables of S to the two variables of T
# crossed, `a` to `b` and `b` to `a`
CROSSED_CONNECTOR = {"S.a": "T.b", "S.b": "T.a"}


def trellis_of(*periods, inter_connectors=()):
    """The elaborated trellis of the periods given, the first argument at
    `periods[0]`."""
    return elaborate_trellis(
        {"periods": list(periods), "inter_connectors": list(inter_connectors)}
    )


def port_attributes(view, direction):
    """The attributes of every port of the graph `direction` of a view that
    a join names, by the port's id."""
    (graph,) = [graph for graph in view.graphs if graph.id == direction]
    found = {}
    for node in graph.nodes:
        for port in (*node.inputsMetadata, *node.outputsMetadata):
            attributes = {attribute.key: attribute.value for attribute in port.attrs}
            if "join" in attributes:
                found[port.id] = attributes
    return found


def relay_text(name, arrivals, continuations):
    """The text of a stage `name` summing its arrival variables `arrivals` into
    its decision state and continuing to each of `continuations`, all in ℝ₊."""
    ins = ", ".join(f"{a} : ℝ₊" for a in arrivals)
    outs = ", ".join(f"{c} : ℝ₊" for c in continuations)
    lines = "\n".join(f"    {c} = s" for c in continuations)
    return (
        f"@stage: {name}\nβ : (0,1)\n"
        f"[id=arvl_to_dcsn, ({ins}) : !arvl -> (s : ℝ₊) : !dcsn] {{\n"
        f"    s = {' + '.join(arrivals)}\n}}\n"
        f"[id=dcsn_to_cntn, (s) : !dcsn -> ({outs}) : !cntn] {{\n{lines}\n}}\n"
        "[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {\n"
        "    V = β*V[>]\n}\n"
        "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {\n"
        "    V[<] = V\n}\n"
    )


@pytest.fixture(scope="module")
def renamed_two_state_identity_stage():
    """The two-state identity stage named `two_t`, so that the two stage
    occurrences of a crossed connector hold stages of different names."""
    return stage_from_text(renamed(TWO_STATE_IDENTITY, "two_t"), "two_t.bl")


@pytest.fixture(scope="module")
def crossed_trellis(two_state_identity_stage, renamed_two_state_identity_stage):
    """A trellis of one period whose connector maps `S`'s two variables to
    `T`'s crossed."""
    return trellis_of(
        period_record(
            {"S": two_state_identity_stage, "T": renamed_two_state_identity_stage},
            [CROSSED_CONNECTOR],
        )
    )


@pytest.fixture(scope="module")
def crossed_report(crossed_trellis):
    """The connection report of the crossed trellis."""
    return connection_report(crossed_trellis)


@pytest.fixture(scope="module")
def crossed_view(crossed_trellis):
    """The view of the crossed trellis in Model Explorer."""
    return to_model_explorer(crossed_trellis)


@pytest.fixture(scope="module")
def unfinished_trellis(two_state_identity_stage, renamed_two_state_identity_stage, identity_stage):
    """A trellis of two periods whose earlier period's connector `{a: q}` and
    inter-period connector `{a: a, b: b}` name no variable or several."""
    later = period_record(
        {"S": two_state_identity_stage, "T": renamed_two_state_identity_stage}, [CROSSED_CONNECTOR]
    )
    earlier = period_record({"S": two_state_identity_stage, "U": identity_stage}, [{"a": "q"}])
    return trellis_of(later, earlier, inter_connectors=[{"a": "a", "b": "b"}])


@pytest.fixture(scope="module")
def unfinished_report(unfinished_trellis):
    """The connection report of the unfinished trellis."""
    return connection_report(unfinished_trellis)


@pytest.fixture(scope="module")
def unfinished_restricted_report(unfinished_trellis):
    """The connection report of the unfinished trellis restricted to its
    earlier period, `periods[1]`."""
    return connection_report(unfinished_trellis, periods=[1])


@pytest.fixture(scope="module")
def unfinished_periods(unfinished_trellis):
    """The two periods of the unfinished trellis, the later one at index 0."""
    return unfinished_trellis["periods"]


@pytest.fixture(scope="module")
def incompatible_pair_trellis(identity_stage):
    """A trellis of one period whose connector maps `S`'s variable `a` in ℝ₊ to
    the variable `a` in ℝ₊₊ of `T`, a stage named `positive`."""
    positive = stage_from_text(renamed(UNCHANGED.replace("ℝ₊", "ℝ₊₊"), "positive"), "positive.bl")
    return trellis_of(period_record({"S": identity_stage, "T": positive}, [{"S.a": "T.a"}]))


@pytest.fixture(scope="module")
def incompatible_pair_report(incompatible_pair_trellis):
    """The connection report of the trellis of the incompatible pair."""
    return connection_report(incompatible_pair_trellis)


@pytest.fixture(scope="module")
def three_arrivals_at_a(identity_stage, disc_with_k_next):
    """The stage occurrences of a period in which three stages arrive at `a`
    and `S`, which carries `a` unchanged, alone continues to it."""
    return {"S": identity_stage, "T": disc_with_k_next, "U": disc_with_k_next}


@pytest.fixture(scope="module")
def duplicate_claim_trellis(identity_stage):
    """A trellis of one period of three stages that carry `a` unchanged,
    whose two connectors both map `S`'s variable `a`, written `S.a` in each."""
    return trellis_of(
        period_record(
            {"S": identity_stage, "T": identity_stage, "U": identity_stage},
            [{"S.a": "T.a"}, {"S.a": "U.a"}],
        )
    )


@pytest.fixture(scope="module")
def bare_and_keyed_claim_trellis(three_arrivals_at_a):
    """A trellis of one period whose bare connector `{a: T.a}` and keyed
    connector from `S` to `U` both map `S`'s variable `a`."""
    return trellis_of(
        period_record(
            three_arrivals_at_a,
            [{"a": "T.a"}, {"from": "S", "to": "U", "fields": {"a": "a"}}],
        )
    )


@pytest.fixture(scope="module")
def authored_cycle_trellis(identity_stage):
    """A trellis of one period of two stages that carry `a` unchanged, whose
    connectors join `S` to `T` and `T` to `S`."""
    return trellis_of(
        period_record(
            {"S": identity_stage, "T": identity_stage},
            [{"S.a": "T.a"}, {"T.a": "S.a"}],
        )
    )


@pytest.fixture(scope="module")
def self_pair_trellis(two_state_identity_stage):
    """A trellis of one period whose connector maps the continuation variable
    `a` of the two-state identity stage `S` to its own arrival variable `b`."""
    return trellis_of(period_record({"S": two_state_identity_stage}, [{"S.a": "S.b"}]))


@pytest.fixture(scope="module")
def self_variable_trellis(three_arrivals_at_a):
    """A trellis of one period whose connector maps `S`'s continuation variable
    `a` to its own arrival variable `a`."""
    return trellis_of(period_record(three_arrivals_at_a, [{"S.a": "S.a"}]))


@pytest.fixture(scope="module")
def three_periods_of_identity_stages(identity_stage):
    """Three periods of stages that carry `a` unchanged: `T` and `U` in the
    terminal period, `S` alone in each of the two earlier ones."""
    return (
        period_record({"T": identity_stage, "U": identity_stage}),
        period_record({"S": identity_stage}),
        period_record({"S": identity_stage}),
    )


@pytest.fixture(scope="module")
def shared_connector_trellis(three_periods_of_identity_stages):
    """The trellis of the three periods whose two inter-period connectors
    are both `{a: a}`."""
    return trellis_of(*three_periods_of_identity_stages, inter_connectors=[{"a": "a"}, {"a": "a"}])


@pytest.fixture(scope="module")
def shared_connector_report(shared_connector_trellis):
    """The connection report of the trellis of the shared connector."""
    return connection_report(shared_connector_trellis)


@pytest.fixture(scope="module")
def shared_connector_periods(shared_connector_trellis):
    """The three periods of the trellis of the shared connector, the
    terminal one at index 0."""
    return shared_connector_trellis["periods"]


@pytest.fixture(scope="module")
def qualified_connector_trellis(three_periods_of_identity_stages):
    """The trellis of the three periods whose inter-period connector into
    the terminal period is `{a: T.a}` and whose other one is `{a: a}`."""
    return trellis_of(
        *three_periods_of_identity_stages, inter_connectors=[{"a": "T.a"}, {"a": "a"}]
    )


@pytest.fixture(scope="module")
def portfolio_disc():
    """The discounting stage, continuing to `a` as the consumption stage does,
    of the portfolio application, `applications/portfolio-choice`."""
    return elaborate_stage(load_stage(str(PORTFOLIO / "stages/disc/disc.bl")))


@pytest.fixture(scope="module")
def cons_port_period(cons, port, portfolio_disc):
    """A period of the portfolio stage `port` and the stages `cons` and `disc`,
    whose connector joins `port`'s `m_next` to `cons`'s `m`."""
    return period_record({"port": port, "cons": cons, "disc": portfolio_disc}, [{"m_next": "m"}])


@pytest.fixture(scope="module")
def cons_port_period_twice(cons_port_period):
    """The cons-port period twice, as the later and the earlier period of a
    trellis."""
    return [cons_port_period, cons_port_period]


@pytest.fixture(scope="module")
def cons_port_trellis(cons_port_period):
    """The trellis of two cons-port periods, appended one after the other,
    whose inter-period connector is `{disc.a: k}`."""
    empty = {"periods": [], "inter_connectors": []}
    return accrete(accrete(empty, cons_port_period), cons_port_period, {"disc.a": "k"})


@pytest.fixture(scope="module")
def unresolved_cons_port_trellis(cons_port_trellis):
    """The cons-port trellis with the connector of `periods[1]` replaced by
    `{q: m}`, whose name `q` no stage continues to."""
    trellis = cons_port_trellis
    earlier = {**trellis["periods"][1], "connectors": [{"q": "m"}]}
    return {**trellis, "periods": [trellis["periods"][0], earlier]}


@pytest.fixture(scope="module")
def not_established_report():
    """The connection report of the terminal period of a trellis where `S`
    continues to `a` in `[a_min, inf)` and `T` arrives at `a` in ℝ₊."""
    bounded = stage_from_text(
        BOUNDED.replace("(a : [a_min, inf)) : !arvl", "(x : [a_min, inf)) : !arvl").replace(
            "a_d = a\n", "a_d = x\n"
        ),
        "bounded.bl",
    )
    other = stage_from_text(
        UNCHANGED.replace("(a : ℝ₊) : !cntn", "(y : ℝ₊) : !cntn").replace(
            "    a = a_d\n", "    y = a_d\n"
        ),
        "unchanged.bl",
    )
    trellis = elaborate_trellis(
        {
            "periods": [period_record({"S": bounded, "T": other}), period_record({"U": other})],
            "inter_connectors": [{}],
        }
    )
    return connection_report(trellis, periods=[0])


@pytest.fixture(
    scope="module",
    params=[("S.b", "T.q"), ("S.q", "T.b"), ("S.b", "b"), ("b", "T.b")],
    ids=[
        "arrival-names-no-variable",
        "continuation-names-no-variable",
        "arrival-names-two-variables",
        "continuation-names-two-variables",
    ],
)
def ambiguous_or_unresolved_second_entry_selection(request, two_state_identity_stage):
    """The selection of a period whose connector maps `S.a` to `T.a` and holds
    a second entry, one side of which names no variable or two."""
    source, target = request.param
    stages = {"S": two_state_identity_stage, "T": two_state_identity_stage}
    return selection_of_periods([period_record(stages, [{"S.a": "T.a", source: target}])])


@pytest.fixture(scope="module")
def three_stage_cycle_selection(two_state_identity_stage, identity_stage):
    """The selection of a period whose connectors join `S` to `T`, `T` to the
    two-state identity stage `W` and `W` to `S`, all by the variable `a`."""
    stages = {"S": identity_stage, "T": identity_stage, "W": two_state_identity_stage}
    connectors = [{"S.a": "T.a"}, {"W.a": "S.a"}, {"T.a": "W.a"}]
    return select_connections([period_record(stages, connectors)], [])


@pytest.fixture(scope="module")
def lone_stage_selection(two_state_identity_stage):
    """The selection of a period that holds the two-state identity stage `W`
    alone."""
    return selection_of_periods([period_record({"W": two_state_identity_stage})])


@pytest.fixture(scope="module")
def pension_selection(pension_trellis_with_arrival_builders):
    """The selection of the pension trellis."""
    return connection_report(pension_trellis_with_arrival_builders).selection


@pytest.fixture(scope="module")
def relay_stages():
    """The relay stages `A`, `B` and `C`, whose variables pair `A → B`,
    `B → C`, `C → A` and `A → C` by equal names."""
    return {
        "A": stage_from_text(relay_text("relay_a", ["ca"], ["ab", "ac"]), "relay_a.bl"),
        "B": stage_from_text(relay_text("relay_b", ["ab"], ["bc"]), "relay_b.bl"),
        "C": stage_from_text(relay_text("relay_c", ["ac", "bc"], ["ca"]), "relay_c.bl"),
    }


@pytest.fixture(scope="module")
def relay_with_authored_pair(relay_stages):
    """The selection of the period of the relay stages whose connector maps
    `A.ab` to `B.ab`."""
    return selection_of_periods([period_record(relay_stages, [{"A.ab": "B.ab"}])])


@pytest.fixture(scope="module")
def stages_with_a_disputed_arrival(
    identity_stage, strictly_positive_identity_stage, bounded_identity_stage
):
    """The stage occurrences of a period in which `T` arrives at `a` in ℝ₊,
    `S` continues to `a` in ℝ₊₊ and `U` continues to `a` in `[a_min, inf)`."""
    return {
        "S": strictly_positive_identity_stage,
        "T": identity_stage,
        "U": bounded_identity_stage,
    }


# Authored pairs and their endpoints


@pytest.mark.parametrize(
    "connector, pairs",
    [
        pytest.param(
            {"a": "T.a"},
            [("periods[0].S.a", "periods[0].T.a", "periods[0].connectors[0]")],
            id="arrival-after-its-stage-key",
        ),
        pytest.param(
            {"from": "S", "to": "U", "fields": {"a": "a"}},
            [("periods[0].S.a", "periods[0].U.a", "periods[0].connectors[0]")],
            id="keyed-form",
        ),
    ],
)
def test_an_endpoint_after_its_stage_key_or_in_the_keyed_form_resolves_to_one_authored_pair(
    three_arrivals_at_a, connector, pairs
):
    selection = selection_of_periods([period_record(three_arrivals_at_a, [connector])])
    assert printed_pairs(selection) == pairs
    assert all(pair.origin == "authored" for pair in selection.pairs)


def test_the_stage_key_of_an_endpoint_is_all_that_stands_before_its_last_dot(
    two_state_identity_stage, identity_stage, disc_with_k_next
):
    dotted = trellis_of(
        period_record(
            {"foo.bar": identity_stage, "foo": identity_stage, "T": two_state_identity_stage},
            [{"foo.bar.a": "T.a"}, {"foo.a": "T.b"}],
        )
    )
    assert period_joins(dotted["periods"][0], "periods[0]")["joins"] == [
        {"from": ("foo", "a"), "to": ("T", "b")},
        {"from": ("foo.bar", "a"), "to": ("T", "a")},
    ]
    # each source supplies one of T's two arrival variables, so that the
    # routes are incomplete, and no endpoint is diagnosed
    assert [d.rule for d in connection_report(dotted).diagnostics] == ["route-incomplete"] * 2
    missing = selection_of_periods(
        [period_record({"foo.bar": identity_stage, "T": disc_with_k_next}, [{"bar.a": "T.a"}])]
    )
    assert [d.rule for d in missing.diagnostics] == ["endpoint-unresolved"]


def test_a_bare_endpoint_that_three_stages_arrive_at_makes_no_pair_and_is_diagnosed(
    three_arrivals_at_a,
):
    ambiguous = selection_of_periods([period_record(three_arrivals_at_a, [{"a": "a"}])])
    assert printed_pairs(ambiguous) == []
    (diagnostic,) = ambiguous.diagnostics
    assert (diagnostic.rule, diagnostic.address) == (
        "endpoint-ambiguous",
        "periods[0].connectors[0]",
    )
    assert [str(use) for use in diagnostic.candidates] == [
        "periods[0].S.a",
        "periods[0].T.a",
        "periods[0].U.a",
    ]
    assert "S.a, T.a, U.a" in diagnostic.message and "`<key>.<name>`" in diagnostic.message


def test_an_unknown_arrival_state_is_diagnosed_with_the_available_states(
    three_arrivals_at_a,
):
    absent = selection_of_periods([period_record(three_arrivals_at_a, [{"a": "q"}])])
    (diagnostic,) = absent.diagnostics
    assert (
        diagnostic.rule == "endpoint-unresolved"
        and "'q' names no arrival state" in diagnostic.message
    )
    assert diagnostic.message.endswith("the arrival states there are a")


def test_an_authored_endpoint_whose_other_endpoint_does_not_resolve_is_joined_by_no_inferred_pair(
    ambiguous_or_unresolved_second_entry_selection,
):
    pairs = [
        (str(p.writing), str(p.reading), p.origin)
        for p in ambiguous_or_unresolved_second_entry_selection.pairs
    ]
    assert pairs == [("periods[0].S.a", "periods[0].T.a", "authored")]
    assert ambiguous_or_unresolved_second_entry_selection.diagnostics[0].rule in (
        "endpoint-unresolved",
        "endpoint-ambiguous",
    )


@pytest.mark.parametrize(
    "trellis, entries",
    [
        pytest.param(
            "duplicate_claim_trellis",
            (
                ("periods[0].connectors[0]", "S.a", "T.a"),
                ("periods[0].connectors[1]", "S.a", "U.a"),
            ),
            id="two-qualified-entries",
        ),
        pytest.param(
            "bare_and_keyed_claim_trellis",
            (
                ("periods[0].connectors[0]", "a", "T.a"),
                ("periods[0].connectors[1].fields", "a", "a"),
            ),
            id="a-bare-entry-and-the-keyed-form",
        ),
    ],
)
def test_a_continuation_variable_that_two_entries_map_is_diagnosed_with_both_entries(
    request, trellis, entries
):
    diagnostic = connection_report(request.getfixturevalue(trellis)).diagnostics[0]
    assert (diagnostic.rule, diagnostic.address) == (
        "use-claimed-twice",
        "periods[0].connectors[1]",
    )
    assert "both map the continuation field 'a' of S" in diagnostic.message
    assert diagnostic.source_entries == entries


def test_an_authored_chain_stands_and_excludes_each_reverse_inference(identity_stage):
    stages = {"S": identity_stage, "T": identity_stage, "U": identity_stage}
    chain = selection_of_periods([period_record(stages, [{"S.a": "T.a"}, {"T.a": "U.a"}])])
    assert printed_pairs(chain) == [
        ("periods[0].S.a", "periods[0].T.a", "periods[0].connectors[0]"),
        ("periods[0].T.a", "periods[0].U.a", "periods[0].connectors[1]"),
    ]
    # the three excluded inferences are the reverse ones, `T → S`, `U → T` and
    # `U → S`
    assert (
        candidate_groups(chain) == {}
        and chain.counts["cycles"] == 0
        and chain.counts["excluded"] >= 3
    )


# Authored cycles


@pytest.mark.parametrize(
    "trellis",
    [
        pytest.param("self_pair_trellis", id="to-another-variable-of-the-stage"),
        pytest.param("self_variable_trellis", id="to-the-same-variable"),
    ],
)
def test_a_connector_from_a_stage_to_itself_is_diagnosed_as_an_authored_cycle(request, trellis):
    diagnostic = connection_report(request.getfixturevalue(trellis)).diagnostics[0]
    assert diagnostic.rule == "authored-cycle"
    assert "a stage cannot take a field it produces" in diagnostic.message


def test_select_connections_keeps_the_three_pairs_of_an_authored_cycle_and_counts_one_cycle(
    three_stage_cycle_selection,
):
    selection = three_stage_cycle_selection
    assert len(selection.pairs) == 3 and selection.counts["cycles"] == 1


@pytest.mark.parametrize(
    "trellis, rule, address, phrase",
    [
        pytest.param(
            "duplicate_claim_trellis",
            "connector-names-no-field",
            "periods[0].connectors[1]",
            "both map the continuation field 'a' of S",
            id="a-variable-that-two-entries-map",
        ),
        pytest.param(
            "authored_cycle_trellis",
            "period-join-cycle",
            "periods[0]",
            "S continues to 'a' and T arrives at 'a'; T continues to 'a' and S arrives at 'a'",
            id="two-stages-in-opposite-directions",
        ),
        pytest.param(
            "self_pair_trellis",
            "period-join-cycle",
            "periods[0].connectors[0]",
            "a stage cannot take a field it produces",
            id="a-stage-to-itself",
        ),
    ],
)
def test_the_forward_order_refuses_a_period_whose_connectors_it_cannot_order(
    request, trellis, rule, address, phrase
):
    period = request.getfixturevalue(trellis)["periods"][0]
    with pytest.raises(FactoryError, match=re.escape(phrase)) as refused:
        forward_order(period, "periods[0]")
    assert (refused.value.rule, refused.value.address) == (rule, address)
    assert phrase in refused.value.message


# Inferred pairs and candidates


def test_two_stages_that_carry_one_variable_with_no_connector_are_ordered_by_key(identity_stage):
    period = period_record({"T": identity_stage, "U": identity_stage})
    # the period joins neither stage to the other
    assert period_joins(period, "periods[0]")["joins"] == []
    assert forward_order(period, "periods[0]") == ["T", "U"]


def test_the_two_coordinates_that_one_source_offers_a_destination_form_one_candidate(
    pension_selection,
):
    # `retiree_saving`, whose continuation variables bear other names, offers
    # no candidate
    assert candidate_groups(pension_selection)[(1, "retire_choice")] == {
        (1, "worker_saving"): [("y_f", "y_f", None), ("y_p", "y_p", None)]
    }


def test_a_unique_compatible_candidate_is_selected_as_one_certified_route_of_inferred_pairs(
    pension_selection,
):
    # the arguments: the selection, the source, its branch, None for a stage
    # that writes no branches, and the destination
    route = one_route(pension_selection, (1, "worker_saving"), None, (1, "retire_choice"))
    assert route.status == "certified" and [p.origin for p in route.pairs] == ["inferred"] * 2
    assert all(
        (p.source_address, p.source_key, p.source_value) == (None, None, None) for p in route.pairs
    )


def test_the_selection_of_the_pension_trellis_rejects_no_candidate(pension_selection):
    assert pension_selection.rejected == ()


@pytest.mark.parametrize(
    "order",
    [pytest.param(("A", "B", "C"), id="A-B-C"), pytest.param(("C", "B", "A"), id="C-B-A")],
)
def test_the_candidates_of_overlapping_cycles_are_all_rejected_as_a_cycle_in_either_order(
    relay_stages, order
):
    selection = selection_of_periods([period_record({key: relay_stages[key] for key in order})])
    assert (
        selection.pairs == ()
        and selection.routes == ()
        and rejected_pairs(selection)
        == [
            ("periods[0].A.ab", "periods[0].B.ab", "inference-cycle"),
            ("periods[0].A.ac", "periods[0].C.ac", "inference-cycle"),
            ("periods[0].B.bc", "periods[0].C.bc", "inference-cycle"),
            ("periods[0].C.ca", "periods[0].A.ca", "inference-cycle"),
        ]
    )
    assert all("among the stages A, B, C" in r.message for r in selection.rejected)


def test_an_authored_pair_on_overlapping_cycles_stands_and_the_other_three_are_rejected_as_a_cycle(
    relay_with_authored_pair,
):
    selection = relay_with_authored_pair
    assert printed_pairs(selection) == [
        ("periods[0].A.ab", "periods[0].B.ab", "periods[0].connectors[0]")
    ]
    assert (
        rejected_pairs(selection)
        == [
            ("periods[0].A.ac", "periods[0].C.ac", "inference-cycle"),
            ("periods[0].B.bc", "periods[0].C.bc", "inference-cycle"),
            ("periods[0].C.ca", "periods[0].A.ca", "inference-cycle"),
        ]
        and selection.counts["cycles"] == 0
    )


def test_a_route_that_maps_one_of_two_continuation_variables_is_incomplete_and_uncertified(
    relay_with_authored_pair,
):
    (route,) = relay_with_authored_pair.routes
    assert (route.state, route.status, route.permutation) == ("incomplete", "uncertified", ())
    assert any(
        "the continuation coordinate ac of periods[0].A is mapped to no arrival coordinate" in said
        for said in route.obligations
    )


def test_a_bound_without_a_value_leaves_both_candidates_into_one_arrival_disputed(
    stages_with_a_disputed_arrival,
):
    selection = selection_of_periods([period_record(stages_with_a_disputed_arrival)])
    assert selection.pairs == ()
    disputed = [
        (str(r.writing), str(r.reading), r.rule)
        for r in selection.rejected
        if r.reading.key == "T"
    ]
    assert sorted(disputed) == [
        ("periods[0].S.a", "periods[0].T.a", "inference-disputed"),
        ("periods[0].U.a", "periods[0].T.a", "inference-disputed"),
    ]
    (message,) = {r.message for r in selection.rejected if r.reading.key == "T"}
    assert "periods[0].U.a (not established: " in message and "a_min of periods[0].U" in message


def test_a_candidate_that_a_symbolic_bound_leaves_not_established_is_rejected_naming_the_bound(
    not_established_report,
):
    assert not_established_report.pairs == () and not_established_report.diagnostics == ()
    assert [(r.rule, str(r.writing), str(r.reading)) for r in not_established_report.rejected] == [
        ("candidate-not-established", "periods[0].S.a", "periods[0].T.a")
    ]
    assert "a_min" in not_established_report.rejected[0].message


def test_the_printed_report_names_its_rejected_inferences(not_established_report):
    assert "rejected inference" in str(not_established_report)


@pytest.mark.parametrize(
    "selection",
    [
        pytest.param("three_stage_cycle_selection", id="in-an-authored-cycle"),
        pytest.param("lone_stage_selection", id="alone-in-its-period"),
    ],
)
def test_each_variable_of_a_stage_is_listed_twice_among_the_uses_of_the_selection(
    request, selection
):
    uses = request.getfixturevalue(selection).uses
    assert [str(use) for use in uses if use.key == "W"] == [
        "periods[0].W.a",
        "periods[0].W.b",
        "periods[0].W.a",
        "periods[0].W.b",
    ]


# The records of the selection


def test_the_selection_records_a_digest_of_each_calibration_given_and_none_where_none_is(
    identity_stage,
):
    periods = [period_record({"S": identity_stage, "T": identity_stage}, [{"S.a": "T.a"}])]
    # the calibration of S gives β a value in its set (0, 1); T is given none
    selection = select_connections(periods, [], {(0, "S"): {"β": 0.9}, (0, "T"): None})
    assert set(selection.bindings) == {(0, "S"), (0, "T")}
    # a SHA-256 digest holds 64 hexadecimal characters
    assert selection.bindings[(0, "T")] is None and len(selection.bindings[(0, "S")]) == 64
    assert select_connections(periods, []).bindings == {}


def test_the_selection_changes_none_of_the_periods_that_it_is_given(identity_stage):
    periods = [period_record({"S": identity_stage, "T": identity_stage}, [{"S.a": "T.a"}])]
    before = deepcopy(periods)
    select_connections(periods, [], {(0, "S"): {"β": 0.9}, (0, "T"): None})
    assert periods == before


# The joins and the order of a period


def test_the_joins_of_a_period_are_the_pairs_of_its_crossed_connector(crossed_trellis):
    assert period_joins(crossed_trellis["periods"][0], "periods[0]") == {
        "joins": [
            {"from": ("S", "a"), "to": ("T", "b")},
            {"from": ("S", "b"), "to": ("T", "a")},
        ],
        "outputs": [("T", "a"), ("T", "b")],
    }


def test_a_period_whose_connector_resolves_to_no_pair_has_no_join(unfinished_trellis):
    assert period_joins(unfinished_trellis["periods"][1], "periods[1]") == {
        "joins": [],
        "outputs": [("S", "a"), ("S", "b"), ("U", "a")],
    }


# each inter-period connector `inter_connectors[h]`, the fixture of the
# periods that it joins, `h`, and the joins that it makes; the connector names
# continuation variables of `periods[h + 1]` and arrival variables of
# `periods[h]`
JOINS_OF_INTER_PERIOD_CONNECTORS = [
    pytest.param(
        {"a": "k"}, "cons_port_period_twice", 0, [], id="a-name-that-two-stages-continue-to"
    ),
    pytest.param(
        {"disc.a": "k"},
        "cons_port_period_twice",
        0,
        [{"from": ("disc", "a"), "to": ("port", "k")}],
        id="the-same-name-after-its-stage-key",
    ),
    pytest.param(
        {"a": "a"}, "shared_connector_periods", 0, [], id="a-name-that-two-stages-arrive-at"
    ),
    pytest.param(
        {"a": "a"},
        "shared_connector_periods",
        1,
        [{"from": ("S", "a"), "to": ("S", "a")}],
        id="a-name-that-one-stage-arrives-at",
    ),
    pytest.param(
        {"a": "a", "b": "b"},
        "unfinished_periods",
        0,
        [],
        id="names-that-two-stages-continue-to-and-arrive-at",
    ),
]


@pytest.mark.parametrize("connector, periods, h, joins", JOINS_OF_INTER_PERIOD_CONNECTORS)
def test_an_inter_period_connector_joins_a_name_only_where_it_names_one_variable_on_each_side(
    request, connector, periods, h, joins
):
    held = request.getfixturevalue(periods)
    address = f"inter_connectors[{h}]"
    assert inter_period_joins(connector, held[h + 1], held[h], address) == joins


def test_a_connector_shared_by_each_pair_of_periods_is_diagnosed_where_its_name_is_ambiguous(
    shared_connector_report,
):
    (diagnostic,) = shared_connector_report.diagnostics
    assert (diagnostic.rule, diagnostic.address) == ("endpoint-ambiguous", "inter_connectors[0]")
    assert "periods[1] → periods[0]" in diagnostic.message and "T.a, U.a" in diagnostic.message


def test_a_connector_qualified_where_its_name_was_ambiguous_leaves_one_inferred_pair(
    qualified_connector_trellis,
):
    qualified = connection_report(qualified_connector_trellis)
    # `T`'s arrival variable, now authored, leaves the pair from `T` to `U`
    # the one candidate within the terminal period
    assert [(str(p.writing), str(p.reading), p.origin) for p in qualified.pairs] == [
        ("periods[1].S.a", "periods[0].T.a", "authored"),
        ("periods[2].S.a", "periods[1].S.a", "authored"),
        ("periods[0].T.a", "periods[0].U.a", "inferred"),
    ]
    assert qualified.diagnostics == () and qualified.counts["certified"] == 3


def test_a_variable_mapped_both_in_its_period_and_by_an_inter_period_connector_is_claimed_twice(
    cons_port_period,
):
    period = cons_port_period
    assert inter_period_joins({"m_next": "m"}, period, period, "inter_connectors[0]") == []
    # the arguments: the periods, the terminal period at index 0, the
    # inter-period connectors, and the number given to the period at index 0
    with pytest.raises(FactoryError) as refused:
        checked_selection([period, period], [{"m_next": "m"}], 0)
    assert (refused.value.rule, refused.value.address) == (
        "connector-names-no-field",
        "inter_connectors[0]",
    )
    assert (
        "periods[1].connectors[0] and inter_connectors[0] both map the continuation field "
        "'m_next' of port" in refused.value.message
    )


def test_the_drawing_of_a_trellis_names_its_inter_period_connector_once(cons_port_trellis):
    assert diagram_trellis(cons_port_trellis).source.count("inter_connectors[0]") == 1


# Routes


def test_the_route_of_a_crossed_connector_is_certified_with_the_permutation_of_its_variables(
    crossed_report,
):
    (route,) = crossed_report.routes
    assert (route.source, route.destination, route.status) == ((0, "S"), (0, "T"), "certified")
    assert route.permutation == (1, 0) and route.inverse == (1, 0)
    assert route.law == "two_fields:measure:cntn"
    assert crossed_report.counts["certified"] == 1


def test_a_crossed_route_leaves_no_join_unpaired(crossed_trellis):
    assert unpaired_joins(crossed_trellis) == ()


def test_an_authored_pair_into_a_narrower_set_stands_incompatible_with_its_reason(
    incompatible_pair_report,
):
    (pair,) = incompatible_pair_report.pairs
    assert (pair.compatibility, pair.origin) == ("incompatible", "authored")
    assert "ℝ₊, does not lie in" in pair.reason


def test_an_incompatible_authored_pair_is_diagnosed_for_the_pair_and_for_its_route(
    incompatible_pair_report,
):
    assert [d.rule for d in incompatible_pair_report.diagnostics] == [
        "pair-incompatible",
        "route-incompatible",
    ]


# The report of an unfinished trellis


def test_the_report_of_an_unfinished_trellis_lists_each_endpoint_that_does_not_resolve(
    unfinished_report,
):
    assert [(d.rule, d.address) for d in unfinished_report.diagnostics] == [
        ("endpoint-ambiguous", "periods[1].connectors[0]"),
        ("endpoint-unresolved", "periods[1].connectors[0]"),
        ("endpoint-ambiguous", "inter_connectors[0]"),
        ("endpoint-ambiguous", "inter_connectors[0]"),
        ("endpoint-ambiguous", "inter_connectors[0]"),
    ]


def test_an_endpoint_that_two_stages_continue_to_is_diagnosed_with_both_candidate_uses(
    unfinished_report,
):
    ambiguous = unfinished_report.diagnostics[0]
    assert [str(use) for use in ambiguous.candidates] == ["periods[1].S.a", "periods[1].U.a"]


def test_both_diagnostics_of_one_connector_entry_keep_the_entry_as_written(unfinished_report):
    ambiguous, unresolved = unfinished_report.diagnostics[:2]
    assert (
        ambiguous.source_entries
        == unresolved.source_entries
        == (("periods[1].connectors[0]", "a", "q"),)
    )


def test_an_endpoint_that_names_no_variable_is_diagnosed_in_a_sentence_naming_its_period(
    unfinished_report,
):
    unresolved = unfinished_report.diagnostics[1]
    assert "'q' names no arrival state of periods[1]" in unresolved.message


def test_an_ambiguous_inter_period_connector_is_diagnosed_naming_its_pair_of_periods(
    unfinished_report,
):
    assert "the pair periods[1] → periods[0]" in unfinished_report.diagnostics[2].message


def test_an_unfinished_trellis_keeps_the_pairs_and_the_route_of_its_resolved_connector(
    unfinished_report,
):
    assert len(unfinished_report.pairs) == 2 and len(unfinished_report.routes) == 1


def test_a_report_restricted_to_a_period_is_read_from_the_selection_of_the_whole_trellis(
    unfinished_report, unfinished_restricted_report
):
    restricted = unfinished_restricted_report
    assert restricted.counts == unfinished_report.counts
    assert restricted.selection == unfinished_report.selection


def test_a_report_restricted_to_a_period_holds_the_pairs_and_diagnostics_that_reach_it(
    unfinished_restricted_report,
):
    restricted = unfinished_restricted_report
    # the five diagnostics all stand at the earlier period or at the
    # inter-period connector that leaves it
    assert restricted.pairs == () and len(restricted.diagnostics) == 5


# each restricted report and its open variables on each side, the
# continuation variables that no join reads and the arrival variables that no
# join reaches; the whole trellis holds open variables of other periods
@pytest.mark.parametrize(
    "report, variables",
    [
        pytest.param(
            "unfinished_restricted_report",
            {
                "writing": [(1, "S", "a"), (1, "S", "b"), (1, "U", "a")],
                "reading": [(1, "S", "a"), (1, "S", "b"), (1, "U", "a")],
            },
            id="unfinished-trellis-at-its-earlier-period",
        ),
        pytest.param(
            "not_established_report",
            {
                "writing": [(0, "S", "a"), (0, "T", "y")],
                "reading": [(0, "S", "x"), (0, "T", "a")],
            },
            id="candidate-not-established-at-the-terminal-period",
        ),
    ],
)
def test_a_report_restricted_to_a_period_holds_only_the_unjoined_variables_of_that_period(
    request, report, variables
):
    unjoined = request.getfixturevalue(report).unjoined
    held = {
        side: sorted(variable for scope in unjoined.values() for variable in scope[side])
        for side in ("writing", "reading")
    }
    assert held == variables


def test_the_report_places_an_open_variable_of_an_earlier_period_inside_and_at_the_exterior(
    unfinished_report,
):
    # the later period could read the continuation variable `a` of `U`
    assert (1, "U", "a") in unfinished_report.unjoined["internal"]["writing"]
    # the arrival variable `a` of `U` stands in the earliest period
    assert (1, "U", "a") in unfinished_report.unjoined["exterior"]["reading"]


def test_the_report_tells_an_open_variable_inside_the_trellis_from_one_at_its_exterior(
    not_established_report,
):
    # the earlier period could reach the arrival variable `a` of `T`
    assert (0, "T", "a") in not_established_report.unjoined["internal"]["reading"]
    # the continuation variable `a` of `S` stands in the terminal period
    assert (0, "S", "a") in not_established_report.unjoined["exterior"]["writing"]


@pytest.mark.parametrize(
    "connectors",
    [
        pytest.param(
            [{"from": "S", "to": "T", "fields": {"a": "b"}, "label": "x"}],
            id="keyed-form-with-a-key-that-it-does-not-admit",
        ),
        pytest.param(["S.a: T.a"], id="text-in-place-of-a-mapping"),
    ],
)
def test_a_connector_of_no_admitted_shape_refuses_the_construction(
    two_state_identity_stage, renamed_two_state_identity_stage, connectors
):
    with pytest.raises(FactoryError) as refused:
        trellis_of(
            period_record(
                {"S": two_state_identity_stage, "T": renamed_two_state_identity_stage}, connectors
            )
        )
    assert refused.value.rule == "connector-names-no-field"


def test_a_period_whose_stage_text_does_not_parse_refuses_the_construction():
    record = {"stage": {"text": "@stage: bad\n[id=x", "origin": "bad.bl"}}
    with pytest.raises(ConstructionError) as refused:
        trellis_of(
            period_record({"bad": {**record, "calibration": {}, "settings": {}, "methods": {}}})
        )
    assert refused.value.rule == "syntax"


def test_an_unfinished_trellis_is_drawn_with_a_box_for_each_occurrence(unfinished_trellis):
    assert repr(diagram_trellis(unfinished_trellis)) == "Drawing of 4 boxes"


def test_the_report_lists_a_connector_endpoint_that_names_no_variable_at_its_address(
    unresolved_cons_port_trellis,
):
    diagnostics = connection_report(unresolved_cons_port_trellis).diagnostics
    assert [(item.rule, item.address) for item in diagnostics] == [
        ("endpoint-unresolved", "periods[1].connectors[0]"),
        ("route-incomplete", "periods[0].connectors[0]"),
    ]


# The view in Model Explorer


@needs_viewer
def test_the_backward_value_port_of_a_crossed_route_names_its_joins_and_its_pairing_rule(
    crossed_view,
):
    backward = port_attributes(crossed_view, "backward")["periods[0]/S/two_fields:function:cntn:V"]
    # the rule of equal names pairs `V` before any wire is paired as the one
    # left on each side
    assert (backward["join"], backward["paired by"]) == ("a → b; b → a", "equal name")
    # the route is compatible
    assert "compatibility" not in backward


@needs_viewer
def test_the_forward_measure_port_of_a_crossed_route_names_its_joins(crossed_view):
    forward = port_attributes(crossed_view, "forward")
    assert forward["periods[0]/T/two_t:measure:arvl"]["join"] == "a → b; b → a"


@needs_viewer
def test_the_arrival_measure_port_of_an_incompatible_route_shows_that_it_is_incompatible(
    incompatible_pair_trellis,
):
    measure = port_attributes(to_model_explorer(incompatible_pair_trellis), "forward")
    assert measure["periods[0]/T/positive:measure:arvl"]["compatibility"] == "incompatible"


@needs_viewer
def test_each_graph_of_the_view_of_an_unfinished_trellis_is_drawn(unfinished_trellis):
    view = to_model_explorer(unfinished_trellis, unjoined=True)
    # a refused graph holds one node
    assert all(len(graph.nodes) > 1 for graph in view.graphs)


# The variables that no join reaches


def test_each_arrival_variable_that_a_join_reaches_keeps_the_address_of_its_connector(
    unfinished_trellis,
):
    assert unjoined_fields(unfinished_trellis)["sources"] == {
        (0, "T", "a"): ("periods[0].connectors[0]",),
        (0, "T", "b"): ("periods[0].connectors[0]",),
    }


def test_unjoined_fields_names_the_ends_of_the_port_cons_vfi_trellis_and_the_source_of_each_join(
    tmp_path,
):
    _, complete = declarations_copy(tmp_path / "complete")
    # the trellis has six periods, `periods[0]` to `periods[5]`, and five
    # inter-period connectors between them
    #
    # `disc`'s `a` is joined by equal names
    assert unjoined_fields(specify_trellis(load_trellis(complete))) == {
        "writing": [(0, "disc", "a")],
        "reading": [(5, "port", "k")],
        "sources": {
            **{(h, "cons", "m"): (f"periods[{h}].connectors[0]",) for h in range(6)},
            **{(h, "disc", "a"): (None,) for h in range(6)},
            **{(h, "port", "k"): (f"inter_connectors[{h}]",) for h in range(5)},
        },
    }


def test_with_every_connector_emptied_each_period_leaves_four_variables_unjoined(
    tmp_path,
):
    emptied = specify_trellis(
        load_trellis(port_cons_vfi_trellis_file_without_connectors(tmp_path / "emptied"))
    )
    # the trellis has six periods, `periods[0]` to `periods[5]`
    #
    # `disc`'s `a` is reached by equal names
    assert unjoined_fields(emptied) == {
        "writing": sorted(
            (h, key, variable)
            for h in range(6)
            for key, variable in (("disc", "a"), ("port", "w"))
        ),
        "reading": sorted(
            (h, key, variable)
            for h in range(6)
            for key, variable in (("cons", "m"), ("port", "k"))
        ),
        "sources": {(h, "disc", "a"): (None,) for h in range(6)},
    }
