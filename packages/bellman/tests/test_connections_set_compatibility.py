"""The compatibility of a pair between two stages: whether the continuation set
of its writing variable lies in the arrival set of its reading variable,
decided from the declarations of the two stages or at the values that the
calibrations of their periods bind, and the basis of the pair, the bindings at
which its compatibility is decided.

Where the bindings of the periods are given as mappings, a test calls the
selection of the connections, `select_connections`, directly.
"""

import pytest
from application_files import BUFFER_STOCK_BASELINE_CALIBRATION
from stage_builders import stage_from_text
from stage_texts import (
    BOUNDED,
    BUFFER_STOCK_ARRIVAL_K_DECLARATION,
    BUFFER_STOCK_CONTINUATION_A_DECLARATION,
    BUFFER_STOCK_XA_DEFINITION,
    UNCHANGED,
    buffer_stock_text_with_changes,
    renamed,
)
from trellises import (
    connection_between,
    period_record,
    printed_pairs,
    rejected_pairs,
    selection_of_periods,
    write_files,
)

from bellman.factory import connections
from bellman.factory.connections import select_connections
from bellman.native.provenance import source_description
from bellman.trellis import connection_report, load_recipe, respecify_trellis, specify_trellis

# the files of a model folder of two periods: the later period `p1` holds one
# stage occurrence `b1` of the bounded identity stage, whose state lies in
# `[a_min, inf)`; the earlier period `p2` holds a second stage occurrence `b2`
# beside a stage occurrence of the identity stage, which carries `a` unchanged
# from its arrival perch to its continuation perch and shares `β` with `b2`;
# `a_min` is one parameter of each period, bound to 0 in `p1` and to 1 in
# `p2`, and the slots `$b2_fill` and `$u_fill` take a further calibration
# source
BOUNDED_MODEL_FILES = {
    "stages/b1/b1.bl": renamed(BOUNDED, "b1"),
    "stages/b2/b2.bl": renamed(BOUNDED, "b2"),
    "stages/u2/u2.bl": renamed(UNCHANGED, "u2"),
    "calibration/one.yml": "calibration:\n  a_min: 0.0\n  β: 0.9\n",
    "calibration/two.yml": "calibration:\n  a_min: 1.0\n  β: 0.9\n",
    "calibration/u.yml": "calibration:\n  β: 0.9\n",
    "p1.yml": "name: p1\nstages: [b1]\nconnectors: []\n",
    "p2.yml": "name: p2\nstages: [b2, u2]\nconnectors: []\n",
    "trellis.yml": "periods:\n  - {template: p1.yml}\n  - {template: p2.yml}\n"
    "inter_connectors:\n  - {b2.a: a}\n",
    "spec.yml": (
        "trellis: trellis.yml\nstages:\n"
        "  b1: {stage: stages/b1/b1.bl, calibration: {all: [calibration/one]}}\n"
        "  b2: {stage: stages/b2/b2.bl, calibration: {all: [calibration/two, $b2_fill]}}\n"
        "  u2: {stage: stages/u2/u2.bl, calibration: {all: [calibration/u, $u_fill]}}\n"
    ),
}


def pair_and_route(text, calibration=None):
    """The one pair and route of the connection report of two periods of `text`
    joined by `{a: k}`, each calibrated with `calibration` if given."""
    report = connection_between(text, text, calibration)
    (pair,), (route,) = report.pairs, report.routes
    return pair, route


def named_sets(continuation_set, arrival_set, declarations=""):
    """The buffer-stock stage text with `a` in the set `Xa := continuation_set`
    and `k` in the set `Xk := arrival_set`, after the `declarations`."""
    return buffer_stock_text_with_changes(
        (
            BUFFER_STOCK_XA_DEFINITION,
            f"{declarations}Xa := {continuation_set}\nXk := {arrival_set}\n",
        ),
        (BUFFER_STOCK_ARRIVAL_K_DECLARATION, "(k : Xk, ψ, ξ)"),
    )


def sets_in_block_headers(continuation_set, arrival_set, declarations=""):
    """The buffer-stock stage text with the sets `continuation_set` of `a` and
    `arrival_set` of `k` written in the block headers, with `declarations`."""
    return buffer_stock_text_with_changes(
        (BUFFER_STOCK_XA_DEFINITION, BUFFER_STOCK_XA_DEFINITION + declarations),
        (BUFFER_STOCK_ARRIVAL_K_DECLARATION, f"(k : {arrival_set}, ψ, ξ)"),
        (BUFFER_STOCK_CONTINUATION_A_DECLARATION, f"(a : {continuation_set})"),
    )


def calibration_digests(trellis):
    """The digest of the calibration that each stage occurrence of the
    trellis `trellis` binds, by its position `(h, key)`."""
    return {
        (h, key): source_description(dict(stage.bindings.calibration))["sha256"]
        for h, period in enumerate(trellis["periods"])
        for key, stage in period["stages"].items()
    }


def three_bounded_periods(stages):
    """The trellis of three periods of one occurrence `B` each, holding the
    stages `stages` from `periods[0]` on, joined by `{a: a}` in between."""
    return {
        "periods": [period_record({"B": stage}) for stage in stages],
        "inter_connectors": [{"a": "a"}, {"a": "a"}],
    }


@pytest.fixture(scope="module")
def bounded_folder(tmp_path_factory):
    """The model folder of `BOUNDED_MODEL_FILES`, written once for the
    module."""
    return write_files(tmp_path_factory.mktemp("bounded"), BOUNDED_MODEL_FILES)


@pytest.fixture(scope="module")
def bounded_trellis(bounded_folder):
    """The specified trellis of the recipe `spec.yml` of the bounded model
    folder, which the tests read and do not bind."""
    return specify_trellis(load_recipe(bounded_folder, "spec.yml"))


@pytest.fixture(scope="module")
def bounded_report(bounded_trellis):
    return connection_report(bounded_trellis)


@pytest.fixture(scope="module")
def lowered_report(bounded_folder, bounded_trellis):
    """The connection report of the respecified bounded trellis, with
    `a_min` bound to -1 in the earlier period."""
    lowered = load_recipe(bounded_folder, "spec.yml", b2_fill={"a_min": -1.0})
    before = load_recipe(bounded_folder, "spec.yml")
    return connection_report(respecify_trellis(bounded_trellis, before, lowered))


@pytest.fixture(scope="module")
def inclusion_selection(identity_stage, strictly_positive_identity_stage):
    """The selection of one period of two stage occurrences of the identity
    stage, S with its state in ℝ₊₊ and T with it in ℝ₊, under no connector."""
    return selection_of_periods(
        [period_record({"S": strictly_positive_identity_stage, "T": identity_stage})]
    )


@pytest.fixture(scope="module")
def label_stages():
    """Two stages of the text of the identity stage, each with its state in a
    finite set of labels, by that set."""
    return {
        labels: stage_from_text(UNCHANGED.replace("ℝ₊", labels), f"{name}.bl")
        for labels, name in (("{low, high}", "finite"), ("{low, high, mid}", "wider"))
    }


@pytest.fixture(scope="module")
def bounded_periods(bounded_identity_stage):
    """Two periods of one stage occurrence each of the bounded identity stage:
    T in the later period, `periods[0]`, and S in the earlier, `periods[1]`."""
    return [
        period_record({"T": bounded_identity_stage}),
        period_record({"S": bounded_identity_stage}),
    ]


@pytest.fixture(scope="module")
def bounded_stage_versions(bounded_identity_stage):
    """Two stage versions of the bounded identity stage, calibrated with
    `a_min` at 0 and at 1, by that value."""
    return {bound: bounded_identity_stage.bind({"a_min": bound, "β": 0.9}) for bound in (0.0, 1.0)}


# the basis of a pair decided at values: for each side, its period, its stage
# key and the digest of the calibration that the comparison read
def test_a_pair_between_two_periods_is_decided_at_the_bound_that_each_period_binds(
    bounded_trellis, bounded_report
):
    stage_digests = calibration_digests(bounded_trellis)
    (pair,) = bounded_report.pairs
    assert (str(pair.writing), str(pair.reading), pair.compatibility) == (
        "periods[1].b2.a",
        "periods[0].b1.a",
        "compatible",
    )
    assert "[1, inf) against [0, inf)" in pair.reason
    assert pair.basis == (
        (1, "b2", stage_digests[1, "b2"]),
        (0, "b1", stage_digests[0, "b1"]),
    )


def test_the_connection_report_names_the_digest_of_the_calibration_of_each_position(
    bounded_trellis, bounded_report
):
    assert dict(bounded_report.bindings) == calibration_digests(bounded_trellis)


def test_the_route_of_a_pair_decided_at_values_is_certified_on_its_basis_with_no_diagnostic(
    bounded_report,
):
    (pair,) = bounded_report.pairs
    (route,) = bounded_report.routes
    assert route.status == "certified" and route.basis == pair.basis
    assert bounded_report.diagnostics == ()


def test_a_second_calibration_with_the_earlier_bound_below_the_later_makes_the_pair_incompatible(
    bounded_trellis, lowered_report
):
    stage_digests = calibration_digests(bounded_trellis)
    changed, _ = lowered_report.pairs
    assert changed.compatibility == "incompatible"
    assert "[-1, inf) against [0, inf)" in changed.reason
    # the third entry of each side of a basis is the digest of its calibration
    assert changed.basis[0][2] != stage_digests[1, "b2"]
    assert changed.basis[1] == (0, "b1", stage_digests[0, "b1"])
    (between,) = [route for route in lowered_report.routes if route.destination == (0, "b1")]
    assert between.status == "uncertified"


def test_lowering_the_bound_of_the_earlier_period_admits_the_pair_from_its_identity_stage(
    bounded_report, lowered_report
):
    assert [
        (str(rejection.writing), str(rejection.reading)) for rejection in bounded_report.rejected
    ] == [("periods[1].u2.a", "periods[1].b2.a")]
    _, inferred = lowered_report.pairs
    assert (str(inferred.writing), str(inferred.reading), inferred.origin) == (
        "periods[1].u2.a",
        "periods[1].b2.a",
        "inferred",
    )


def test_of_two_state_sets_the_pair_into_the_larger_is_inferred_and_the_other_rejected(
    inclusion_selection,
):
    assert printed_pairs(inclusion_selection) == [
        ("periods[0].S.a", "periods[0].T.a", "periods[0]")
    ]
    (pair,) = inclusion_selection.pairs
    assert pair.origin == "inferred" and pair.compatibility == "compatible"
    assert "ℝ₊₊, lies in" in pair.reason and pair.reason.endswith("ℝ₊")
    assert rejected_pairs(inclusion_selection) == [
        ("periods[0].T.a", "periods[0].S.a", "candidate-incompatible")
    ]


def test_a_pair_inferred_by_the_inclusion_of_state_sets_certifies_one_route_without_a_diagnostic(
    inclusion_selection,
):
    assert inclusion_selection.counts["certified"] == 1 and inclusion_selection.diagnostics == ()


def test_a_bare_endpoint_is_ambiguous_where_two_stages_write_the_variable_whatever_their_sets(
    identity_stage, strictly_positive_identity_stage
):
    stages = {"S": strictly_positive_identity_stage, "T": identity_stage, "U": identity_stage}
    bare = selection_of_periods([period_record(stages, [{"a": "T.a"}])])
    assert bare.pairs == () and [diagnostic.rule for diagnostic in bare.diagnostics] == [
        "endpoint-ambiguous"
    ]


def test_a_named_set_is_read_through_the_definition_of_its_own_stage():
    named = UNCHANGED.replace("β : (0,1)\n", "β : (0,1)\nX := ℝ₊\n").replace("a : ℝ₊", "a : X")
    nonnegative_stage = stage_from_text(named, "nonnegative.bl")
    strictly_positive_stage = stage_from_text(
        named.replace("X := ℝ₊\n", "X := ℝ₊₊\n"), "strictly.bl"
    )
    authored = selection_of_periods(
        [period_record({"S": nonnegative_stage, "T": strictly_positive_stage}, [{"S.a": "T.a"}])]
    )
    (pair,) = authored.pairs
    assert (
        pair.compatibility == "incompatible"
        and "ℝ₊, does not lie in" in pair.reason
        and pair.reason.endswith("ℝ₊₊")
    )
    assert [diagnostic.rule for diagnostic in authored.diagnostics] == [
        "pair-incompatible",
        "route-incompatible",
    ]
    assert authored.routes[0].status == "uncertified"


def test_one_finite_set_of_labels_written_on_both_sides_of_a_pair_is_one_set(label_stages):
    finite_stage = label_stages["{low, high}"]
    selection = selection_of_periods(
        [period_record({"S": finite_stage, "T": finite_stage}, [{"S.a": "T.a"}])]
    )
    (pair,) = selection.pairs
    assert pair.compatibility == "compatible" and "are one set, {low, high}" in pair.reason
    assert [diagnostic.rule for diagnostic in selection.diagnostics] == []


@pytest.mark.parametrize(
    ("writing", "reading", "compatibility", "phrase", "rules"),
    [
        pytest.param(
            "{low, high}",
            "{low, high, mid}",
            "compatible",
            "{low, high}, lies in",
            [],
            id="a set within a wider one",
        ),
        pytest.param(
            "{low, high, mid}",
            "{low, high}",
            "incompatible",
            "does not lie in",
            ["pair-incompatible", "route-incompatible"],
            id="a wider set into a narrower one",
        ),
    ],
)
def test_two_finite_sets_of_labels_are_compared_by_their_members(
    label_stages, writing, reading, compatibility, phrase, rules
):
    selection = selection_of_periods(
        [period_record({"S": label_stages[writing], "T": label_stages[reading]}, [{"S.a": "T.a"}])]
    )
    (pair,) = selection.pairs
    assert pair.compatibility == compatibility and phrase in pair.reason
    assert [diagnostic.rule for diagnostic in selection.diagnostics] == rules


def test_a_bound_shared_by_two_occurrences_in_one_period_certifies_their_route_without_a_value(
    bounded_identity_stage,
):
    within = selection_of_periods(
        [
            period_record(
                {"S": bounded_identity_stage, "T": bounded_identity_stage}, [{"S.a": "T.a"}]
            )
        ]
    )
    (pair,) = within.pairs
    assert (
        pair.compatibility == "compatible"
        and pair.basis == ()
        and "a_min names one parameter of periods[0]" in pair.reason
    )
    assert within.counts["certified"] == 1


def test_one_spelling_of_a_bound_in_two_periods_names_two_parameters_without_a_value(
    bounded_periods,
):
    across = selection_of_periods(bounded_periods, [{"a": "a"}])
    (pair,) = across.pairs
    assert pair.compatibility == "not-established" and pair.basis == ()
    phrases = [
        "names two parameters",
        "a_min of periods[0].T and a_min of periods[1].S have no finite value",
    ]
    assert [phrase for phrase in phrases if phrase not in pair.reason] == []
    assert [diagnostic.rule for diagnostic in across.diagnostics] == [
        "pair-not-established",
        "route-not-established",
    ]


# the bindings of each row are given by position (h, key): the index of the
# period and the stage key of its occurrence; each row expects the
# compatibility of the pair and the status of its route
@pytest.mark.parametrize(
    ("bindings", "expected", "phrase"),
    [
        pytest.param(
            {(1, "S"): {"a_min": 1.0}, (0, "T"): {"a_min": 0.0}},
            ("compatible", "certified"),
            "[1, inf) against [0, inf)",
            id="the earlier bound above the later",
        ),
        pytest.param(
            {(1, "S"): {"a_min": 0.0}, (0, "T"): {"a_min": 1.0}},
            ("incompatible", "uncertified"),
            "[0, inf) against [1, inf)",
            id="the earlier bound below the later",
        ),
        pytest.param(
            {(1, "S"): {"a_min": 0.0}, (0, "T"): None},
            ("not-established", "uncertified"),
            "the bound a_min of periods[0].T has no finite value",
            id="no binding of the later period",
        ),
        pytest.param(
            {(1, "S"): {"a_min": -1.0}, (0, "T"): {"a_min": 0.0}},
            ("incompatible", "uncertified"),
            "[-1, inf) against [0, inf)",
            id="a negative earlier bound below the later",
        ),
        pytest.param(
            {(1, "S"): {"a_min": -1.0}, (0, "T"): {"a_min": -2.5}},
            ("compatible", "certified"),
            "[-2.5, inf)",
            id="a negative later bound that is not an integer",
        ),
        pytest.param(
            {(1, "S"): {"a_min": float("-inf")}, (0, "T"): {"a_min": 0.0}},
            ("not-established", "uncertified"),
            "a_min of periods[1].S has no finite value",
            id="an infinite earlier bound",
        ),
    ],
)
def test_a_bound_in_two_periods_is_decided_at_the_binding_given_for_each_period(
    bounded_periods, bindings, expected, phrase
):
    # the arguments in order: the two periods, the one inter-period mapping,
    # which joins them, and the bindings by position
    selection = select_connections(bounded_periods, [{"a": "a"}], bindings)
    (pair,), (route,) = selection.pairs, selection.routes
    assert (pair.compatibility, route.status) == expected
    assert phrase in pair.reason
    sides = ((1, "S", selection.bindings[(1, "S")]), (0, "T", selection.bindings[(0, "T")]))
    assert pair.basis == (() if expected[0] == "not-established" else sides)
    assert route.basis == pair.basis


@pytest.mark.parametrize(
    "bounds",
    [
        pytest.param((0.0, 1.0, 0.0), id="periods bound at 0, 1 and 0"),
        pytest.param((1.0, 0.0, 1.0), id="periods bound at 1, 0 and 1"),
    ],
)
def test_a_selection_reads_the_variables_of_one_stage_text_twice_whatever_its_bindings(
    bounded_stage_versions, monkeypatch, bounds
):
    variable_reads = []
    native_variables = connections.variables

    def counted_variables(stage):
        variable_reads.append(stage.provenance["sha256"])
        return native_variables(stage)

    monkeypatch.setattr(connections, "variables", counted_variables)
    report = connection_report(
        three_bounded_periods([bounded_stage_versions[bound] for bound in bounds])
    )
    assert len(set(report.bindings.values())) == 2
    # the selection reads the variables once to find the uses of each and once
    # to read their compatibility
    assert len(variable_reads) == 2 and len(set(variable_reads)) == 1


@pytest.mark.parametrize(
    ("bounds", "compatibilities"),
    [
        pytest.param(
            (0.0, 1.0, 0.0), ["compatible", "incompatible"], id="periods bound at 0, 1 and 0"
        ),
        pytest.param(
            (1.0, 0.0, 1.0), ["incompatible", "compatible"], id="periods bound at 1, 0 and 1"
        ),
    ],
)
def test_each_pair_of_three_periods_is_decided_at_the_bindings_of_its_own_two_periods(
    bounded_stage_versions, bounds, compatibilities
):
    report = connection_report(
        three_bounded_periods([bounded_stage_versions[bound] for bound in bounds])
    )
    assert [pair.compatibility for pair in report.pairs] == compatibilities
    for pair in report.pairs:
        positions = ((pair.writing.h, "B"), (pair.reading.h, "B"))
        assert pair.basis == tuple(
            (*position, report.bindings[position]) for position in positions
        )
        assert pair.basis[0][2] != pair.basis[1][2]


@pytest.mark.parametrize(
    ("form", "continuation_set", "arrival_set", "expected"),
    [
        pytest.param(
            named_sets,
            "{x : ℝ | x > 0}",
            "{x : ℝ | x > -0.3}",
            ("compatible", "certified"),
            id="a condition, the earlier bound above the later",
        ),
        pytest.param(
            sets_in_block_headers,
            "(0, inf)",
            "(-0.3, inf)",
            ("compatible", "certified"),
            id="an interval, the earlier bound above the later",
        ),
        pytest.param(
            named_sets,
            "{x : ℝ | x > -0.5}",
            "{x : ℝ | x > -0.3}",
            ("incompatible", "uncertified"),
            id="a condition, the earlier bound below the later",
        ),
        pytest.param(
            sets_in_block_headers,
            "(-0.5, inf)",
            "(-0.3, inf)",
            ("incompatible", "uncertified"),
            id="an interval, the earlier bound below the later",
        ),
        pytest.param(
            named_sets,
            "{x : ℝ | x >= 0}",
            "{x : ℝ | x > 0}",
            ("incompatible", "uncertified"),
            id="a weak bound against a strict one at the same number",
        ),
        pytest.param(
            named_sets,
            "{x : ℝ₊ | x < 5}",
            "{x : ℝ | x >= 0}",
            ("compatible", "certified"),
            id="an upper bound within a set with a lower endpoint of its own",
        ),
    ],
)
def test_an_interval_or_a_set_with_one_condition_on_its_variable_is_compared_by_its_bounds(
    form, continuation_set, arrival_set, expected
):
    pair, route = pair_and_route(
        form(continuation_set, arrival_set), BUFFER_STOCK_BASELINE_CALIBRATION
    )
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert (pair.compatibility, route.status) == expected


def test_the_reason_of_a_pair_between_two_intervals_names_both_sets_and_their_perches():
    text = named_sets("{x : ℝ | x > 0}", "{x : ℝ | x > -0.3}")
    pair, _ = pair_and_route(text, BUFFER_STOCK_BASELINE_CALIBRATION)
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert pair.reason == (
        "the continuation set of periods[1].bs.a, ℝ @ (0, inf), lies in the arrival set of "
        "periods[0].bs.k, ℝ @ (-0.3, inf)"
    )


def test_one_set_written_on_both_sides_of_a_pair_is_one_set_without_a_calibration():
    pair, route = pair_and_route(
        buffer_stock_text_with_changes((BUFFER_STOCK_XA_DEFINITION, "Xa := {x : ℝ | x > 0}\n"))
    )
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert (pair.compatibility, route.status) == ("compatible", "certified")
    assert "are one set, ℝ @ (0, inf)" in pair.reason


@pytest.mark.parametrize(
    ("j", "compatibility", "phrase"),
    [
        pytest.param(
            -0.25,
            "compatible",
            "(0, inf) against (-0.25, inf)",
            id="the earlier bound above the later",
        ),
        pytest.param(
            0.25,
            "incompatible",
            "(0, inf) against (0.25, inf)",
            id="the earlier bound below the later",
        ),
    ],
)
def test_a_bound_that_names_a_parameter_is_read_at_the_value_of_the_parameter(
    j, compatibility, phrase
):
    text = named_sets("{x : ℝ | x > l}", "{x : ℝ | x > j}", "l : ℝ\nj : ℝ\n")
    calibration = {**BUFFER_STOCK_BASELINE_CALIBRATION, "l": 0.0, "j": j}
    pair, _ = pair_and_route(text, calibration)
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert pair.compatibility == compatibility and len(pair.basis) == 2
    assert phrase in pair.reason


@pytest.mark.parametrize(
    ("form", "continuation_set", "arrival_set", "derived", "compatibility", "status", "phrases"),
    [
        pytest.param(
            sets_in_block_headers,
            "(l, inf)",
            "(j, inf)",
            "j := l - 0.25",
            "compatible",
            "certified",
            [
                "at the values l = 0.0 of periods[1].bs, j = -0.25 of periods[0].bs",
                "(0, inf) against (-0.25, inf)",
            ],
            id="intervals, the earlier bound above the later",
        ),
        pytest.param(
            named_sets,
            "{x : ℝ | x > l}",
            "{x : ℝ | x > j}",
            "j := l - 0.25",
            "compatible",
            "certified",
            [
                "at the values l = 0.0 of periods[1].bs, j = -0.25 of periods[0].bs",
                "(0, inf) against (-0.25, inf)",
            ],
            id="conditions, the earlier bound above the later",
        ),
        pytest.param(
            sets_in_block_headers,
            "(l, inf)",
            "(j, inf)",
            "j := l + 0.25",
            "incompatible",
            "uncertified",
            ["(0, inf) against (0.25, inf)"],
            id="intervals, the earlier bound below the later",
        ),
    ],
)
def test_a_bound_that_is_a_derived_parameter_is_read_at_its_value(
    form, continuation_set, arrival_set, derived, compatibility, status, phrases
):
    pair, route = pair_and_route(
        form(continuation_set, arrival_set, f"l : ℝ\n{derived}\n"),
        {**BUFFER_STOCK_BASELINE_CALIBRATION, "l": 0.0},
    )
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert (pair.compatibility, route.status) == (compatibility, status)
    assert [phrase for phrase in phrases if phrase not in pair.reason] == []
    assert [entry[:2] for entry in pair.basis] == [(1, "bs"), (0, "bs")]


def test_a_bound_that_is_a_derived_parameter_has_no_value_without_a_calibration():
    pair, _ = pair_and_route(
        sets_in_block_headers("(l, inf)", "(j, inf)", "l : ℝ\nj := l + 0.25\n")
    )
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert pair.compatibility == "not-established" and pair.basis == ()
    assert (
        "the bounds j of periods[0].bs and l of periods[1].bs have no finite value in the "
        "bindings given" in pair.reason
    )


def test_two_bounds_without_values_leave_the_pair_not_established_naming_the_two_parameters():
    text = named_sets("{x : ℝ | x > l}", "{x : ℝ | x > j}", "l : ℝ\nj : ℝ\n")
    pair, route = pair_and_route(text)
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert (pair.compatibility, route.status) == ("not-established", "uncertified")
    assert pair.reason == (
        "the bounds j of periods[0].bs and l of periods[1].bs have no finite value in the "
        "bindings given, so the continuation set of periods[1].bs.a, ℝ @ (l, inf), against the "
        "arrival set of periods[0].bs.k, ℝ @ (j, inf), is not decided"
    )


@pytest.mark.parametrize(
    "continuation_set",
    [
        pytest.param("{x : ℝ | x*x > 2}", id="a condition on a product of the variable"),
        pytest.param("{x : ℝ | x > 0, x < 5}", id="two conditions"),
    ],
)
def test_a_set_of_a_form_that_the_package_does_not_compare_leaves_the_pair_not_established(
    continuation_set,
):
    text = named_sets(continuation_set, "{x : ℝ | x > -0.3}")
    pair, route = pair_and_route(text, BUFFER_STOCK_BASELINE_CALIBRATION)
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert (pair.compatibility, route.status) == ("not-established", "uncertified")
    assert "is of a form the package does not compare against" in pair.reason
    assert "bound" not in pair.reason


def test_one_set_whose_condition_calls_a_function_of_a_parameter_is_not_taken_as_one_set():
    # the function `𝑓` reads the parameter `l`, which each period binds for
    # itself
    text = buffer_stock_text_with_changes(
        (BUFFER_STOCK_XA_DEFINITION, "l : ℝ\n𝑓(y : ℝ) := y + l\nXa := {x : ℝ | x >= 𝑓(0)}\n")
    )
    pair, route = pair_and_route(text, {**BUFFER_STOCK_BASELINE_CALIBRATION, "l": 0.0})
    assert (str(pair.writing), str(pair.reading)) == ("periods[1].bs.a", "periods[0].bs.k")
    assert (pair.compatibility, route.status) == ("not-established", "uncertified")
    assert "is of a form the package does not compare against" in pair.reason
    assert "bound" not in pair.reason
