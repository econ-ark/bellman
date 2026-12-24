"""A trellis read and elaborated: what `load_recipe` and `load_trellis` read,
`elaborate_trellis` with and without a previous trellis, `accrete`, and a
parameter that two stages of one period declare."""

import hashlib
import pickle
from pathlib import Path

import pytest
import yaml
from application_files import CONS_METHODS, DURABLES, DURABLES_RECIPE_WITHOUT_TENURE
from stage_builders import differing_graph_triples, without_addresses
from stage_texts import DISC_WITH_K_NEXT_TEXT, corpus_text
from trellises import BEQUEST_CONNECTOR

import bellman.factory.trellis as trellis_module
from bellman.factory.joins import forward_order, period_joins
from bellman.factory.trellis import already_bound, positions
from bellman.refusal_examples import TWO_NODES, write_registry
from bellman.refusals import FactoryError
from bellman.stage import elaborate_stage, load_stage
from bellman.trellis import (
    accrete,
    assemble_trellis,
    calibrate_trellis,
    changed_positions,
    configure_trellis,
    connection_report,
    elaborate_trellis,
    load_recipe,
    load_trellis,
    methodize_trellis,
    respecify_trellis,
    specify_trellis,
)

# a record of the stage text `@stage: t`, which declares nothing, with no
# bindings
RECORD_OF_A_STAGE_TEXT = {
    "stage": {"text": "@stage: t\n", "origin": "t.bl"},
    "calibration": {},
    "settings": {},
    "methods": {},
}


# a registry of a period of two stages that both declare the parameter β,
# whose files replace or add to the files `REGISTRY_FILES` of
# `bellman.refusal_examples` as `write_registry` writes them. The two-node
# stage `two_nodes` of those files (`bellman.refusal_examples.TWO_NODES`) is
# a stage in which two nodes of one backward block integrate two shocks; it
# declares β in ℝ₊₊, and its calibration file supplies it. The discounting
# stage, of the text `DISC_WITH_K_NEXT_TEXT`, declares β in (0,1), and its
# calibration list holds a slot alone. The two-node stage continues to `a`,
# at which the discounting stage arrives, and the `k_next` of the discounting
# stage is the `k` of the next period.
SHARED_BETA_REGISTRY = {
    "stages/disc/disc.bl": DISC_WITH_K_NEXT_TEXT,
    "period.yml": "name: two_stages\nstages: [two_nodes, disc]\nconnectors: []\n",
    "trellis.yml": "periods:\n  - {template: period.yml, repeat: 2}\n"
    "inter_connectors:\n  - {k_next: k}\n",
    "spec.yml": (
        "trellis: trellis.yml\nstages:\n  two_nodes:\n"
        "    stage: stages/two_nodes/two_nodes.bl\n"
        "    calibration: {all: [calibration/main, $fill]}\n"
        "    settings: {all: [settings/main, $fill]}\n"
        "    methods: {all: [stages/two_nodes/methods.bl]}\n"
        "  disc:\n    stage: stages/disc/disc.bl\n"
        "    calibration: {all: [$disc_fill]}\n"
    ),
}


def without_provenance(trellis):
    """A syntactic trellis reduced to each record's `stage`, `calibration`,
    `settings` and `methods`, the connectors and the inter-period mappings."""
    return {
        "periods": [
            {
                "stages": {
                    key: {
                        name: record[name]
                        for name in ("stage", "calibration", "settings", "methods")
                    }
                    for key, record in period["stages"].items()
                },
                "connectors": period["connectors"],
            }
            for period in trellis["periods"]
        ],
        "inter_connectors": trellis["inter_connectors"],
    }


# the two listings of a period of `cons` and `port_to_m`, and the two of a
# period of `cons`, the discounting stage and `port_to_m`, each with its key
# order
TWO_LISTINGS = [
    pytest.param(("cons", "port"), id="cons-listed-first"),
    pytest.param(("port", "cons"), id="port-listed-first"),
]
THREE_LISTINGS = [
    pytest.param(("cons", "disc", "port"), id="cons-listed-first"),
    pytest.param(("port", "disc", "cons"), id="port-listed-first"),
]


def period_listed(stages, order, connectors):
    """A period of the stages of the mapping `stages` listed in the key order
    `order`, with the connectors `connectors`."""
    return {"stages": {key: stages[key] for key in order}, "connectors": connectors}


def registry_declaring_beta(folder, two_nodes_line, disc_line):
    """The files of SHARED_BETA_REGISTRY under `folder`, the two-node stage
    declaring β by `two_nodes_line`, the discounting stage by `disc_line`."""
    declared, shared = "β : ℝ₊₊\n", "β : (0,1)"
    discounting = SHARED_BETA_REGISTRY["stages/disc/disc.bl"]
    if TWO_NODES.count(declared) != 1 or discounting.count(shared) != 1:
        raise ValueError("a stage text does not declare β once as the replacement reads it")
    files = {
        **SHARED_BETA_REGISTRY,
        "stages/two_nodes/two_nodes.bl": TWO_NODES.replace(declared, two_nodes_line + "\n"),
        "stages/disc/disc.bl": discounting.replace(shared, disc_line),
    }
    return write_registry(folder, files)


def cons_then_port(cons, port):
    """A trellis of `cons` alone, and the trellis that `accrete` makes of it
    with a period of the portfolio stage `port`, joined by `{m_next: m}`."""
    trellis = accrete(
        {"periods": [], "inter_connectors": []}, {"stages": {"cons": cons}, "connectors": []}
    )
    later = accrete(trellis, {"stages": {"port": port}, "connectors": []}, {"m_next": "m"})
    return trellis, later


@pytest.fixture(scope="module")
def cons_record(corpus_path):
    """The record that `load_stage` reads from the stage file of `cons`."""
    return load_stage(corpus_path("cons"))


@pytest.fixture(scope="module")
def port_to_m():
    """A copy of the portfolio stage `port` that continues to `m` in place of
    `m_next`, the variable at which `cons` arrives."""
    return elaborate_stage(
        {
            "stage": {"text": corpus_text("port").replace("m_next", "m"), "origin": "port.bl"},
            "calibration": {},
            "settings": {},
            "methods": {},
        }
    )


@pytest.fixture(scope="module")
def opposite_pairs(cons, port_to_m):
    """A period of `cons` and `port_to_m` whose connectors {a: k} and {m: m}
    join the two stages in opposite directions."""
    return {"stages": {"cons": cons, "port": port_to_m}, "connectors": [{"a": "k"}, {"m": "m"}]}


# The durables trellis without the tenure stage has 103 positions over 51
# periods, two stages in each of fifty periods and three in the terminal
# period, so the tests that read it run only with --complete.
@pytest.fixture(scope="module")
def durables_without_tenure():
    """The durables recipe without the tenure stage, elaborated, and the origin
    of each stage text that `elaborate_trellis` constructs meanwhile."""
    constructions, construct = [], trellis_module.construct_stage

    def counted(text, origin, additions=()):
        constructions.append(origin)
        return construct(text, origin, additions)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(trellis_module, "construct_stage", counted)
        elaborated = elaborate_trellis(load_recipe(DURABLES, DURABLES_RECIPE_WITHOUT_TENURE))
    return elaborated, constructions


@pytest.fixture(scope="module")
def one_record_trellis():
    """The text of the stage file of `cons` and the elaborated trellis of one
    period with a record of that text under the key `cons` and no bindings."""
    text = corpus_text("cons")
    record = {
        "stage": {"text": text, "origin": "cons.bl"},
        "methods": {},
        "settings": {},
        "calibration": {},
    }
    trellis = {
        "periods": [{"stages": {"cons": record}, "connectors": []}],
        "inter_connectors": [],
    }
    return text, elaborate_trellis(trellis)


@pytest.fixture(scope="module")
def records_and_a_placed_stage(cons_record, cons):
    """A trellis whose terminal period holds two records of `cons` and whose
    `periods[1]` holds the stage `cons`, and its elaborated trellis."""
    trellis = {
        "periods": [
            {"stages": {"first": cons_record, "second": dict(cons_record)}, "connectors": []},
            {"stages": {"held": cons}, "connectors": []},
        ],
        "inter_connectors": [{"a": "m"}],
        "solutions": [],
        "registry": {"calibration": {"first_age": 20}},
    }
    return trellis, elaborate_trellis(trellis)


@pytest.fixture(scope="module")
def written_out_folder(tmp_path_factory, corpus_path):
    """A folder of trellis files: trellis.yml, which writes out its terminal
    period and repeats period.yml twice, one.yml and no-periods.yml."""
    folder = tmp_path_factory.mktemp("written-out")
    stage = str(corpus_path("cons"))
    (folder / "ρ.yml").write_text("calibration:\n  ρ: 4.0\n", encoding="utf-8")
    (folder / "period.yml").write_text(
        "stages:\n  cons: {stage: " + stage + ", calibration: ρ.yml, settings: {n_m: 10}}\n"
        "connectors: []\n",
        encoding="utf-8",
    )
    (folder / "trellis.yml").write_text(
        "periods:\n  - stages:\n      cons:\n        stage: " + stage + "\n"
        "        calibration: ρ.yml\n        settings: {n_m: 10}\n"
        "        methods: [" + str(CONS_METHODS) + "]\n"
        "    connectors: []\n  - {template: period.yml, repeat: 2}\n"
        "inter_connectors:\n  - {a: m}\n",
        encoding="utf-8",
    )
    (folder / "one.yml").write_text(
        "periods:\n  - {template: period.yml, repeat: 1}\ninter_connectors:\n  - {a: m}\n",
        encoding="utf-8",
    )
    (folder / "no-periods.yml").write_text("stages: []\n", encoding="utf-8")
    return folder


@pytest.fixture(scope="module")
def written_out(written_out_folder):
    """The syntactic trellis that `load_trellis` reads from the file
    trellis.yml of `written_out_folder`."""
    return load_trellis(written_out_folder / "trellis.yml")


@pytest.fixture(scope="module")
def methods_folder(tmp_path_factory, corpus_path):
    """A folder of three trellis files of one period of cons, naming methods
    as a list in trellis.yml, a path in one.yml and a mapping in inline.yml."""
    folder = tmp_path_factory.mktemp("methods")
    head = (
        "!trellis\nperiods:\n  - stages:\n      cons:\n        stage: "
        + str(corpus_path("cons"))
        + "\n        calibration: {}\n        settings: {}\n"
    )
    tail = "    connectors: []\ninter_connectors: []\n"
    methods = {
        "trellis.yml": "        methods: [" + str(CONS_METHODS) + "]\n",
        "one.yml": "        methods: " + str(CONS_METHODS) + "\n",
        "inline.yml": "        methods:\n          stage: cons\n          methods:\n"
        "            - on: policy\n              method: !egm\n",
    }
    for name, written in methods.items():
        (folder / name).write_text(head + written + tail, encoding="utf-8")
    return folder


@pytest.fixture(scope="module")
def methods_list_record(methods_folder):
    """The record of `cons` that `load_trellis` reads from the file whose
    record names a list of one methods file."""
    return load_trellis(methods_folder / "trellis.yml")["periods"][0]["stages"]["cons"]


@pytest.fixture(scope="module")
def durables_recipe():
    """The syntactic trellis that `load_recipe` reads from the recipe spec.yml
    of the durables application."""
    return load_recipe(DURABLES, "spec.yml")


@pytest.fixture(scope="module")
def shared_beta_registry(tmp_path_factory):
    """The folder of SHARED_BETA_REGISTRY."""
    return write_registry(tmp_path_factory.mktemp("shared"), SHARED_BETA_REGISTRY)


@pytest.fixture(scope="module")
def shared_beta_trellis(shared_beta_registry):
    """The syntactic trellis of the recipe of SHARED_BETA_REGISTRY and the
    trellis that `specify_trellis` answers for it."""
    syntactic = load_recipe(shared_beta_registry, "spec.yml")
    return syntactic, specify_trellis(syntactic)


@pytest.fixture(scope="module")
def respecified_shared_beta(shared_beta_registry, shared_beta_trellis):
    """The recipe of SHARED_BETA_REGISTRY with the fill β = 0.9, changing only
    the two-node stage's record, and the trellis `respecify_trellis` gives."""
    before, specified = shared_beta_trellis
    after = load_recipe(shared_beta_registry, "spec.yml", fill={"β": 0.9})
    return after, respecify_trellis(specified, before, after)


@pytest.fixture(scope="module")
def conflicting_shared_beta(shared_beta_registry):
    """The recipe with β = 0.5 for `disc` and β = 0.96 for `two_nodes`."""
    return load_recipe(shared_beta_registry, "spec.yml", disc_fill={"β": 0.5})


@pytest.fixture(scope="module")
def one_union_registry(tmp_path_factory):
    """SHARED_BETA_REGISTRY with both stages declaring β in the union of
    (0,1) and (1, inf), its members written in the two orders."""
    return registry_declaring_beta(
        tmp_path_factory.mktemp("same"), "β : (0,1) \\/ (1, inf)", "β : (1, inf) \\/ (0,1)"
    )


def test_load_recipe_reads_the_fifty_one_periods_of_the_durables_recipe_and_their_stages(
    durables_recipe,
):
    assert len(durables_recipe["periods"]) == 51
    assert len(durables_recipe["inter_connectors"]) == 50
    assert list(durables_recipe["periods"][0]["stages"]) == [
        "tenure",
        "keeper_cons",
        "adjuster_cons",
        "bequest",
    ]
    assert [list(period["stages"]) for period in durables_recipe["periods"][1:]] == [
        ["tenure", "keeper_cons", "adjuster_cons"]
    ] * 50


def test_a_record_of_a_recipe_holds_the_stage_file_values_and_methods_its_sources_name(
    durables_recipe,
):
    record = durables_recipe["periods"][0]["stages"]["adjuster_cons"]
    assert record["stage"]["origin"] == str(DURABLES / "stages/adjuster_cons/adjuster_cons.bl")
    assert {name: record["calibration"][name] for name in ("β", "α", "γ_c", "γ_h", "κ", "τ")} == {
        "β": 0.945,
        "α": 0.7,
        "γ_c": 3.5,
        "γ_h": 1.5,
        "κ": 0.06,
        "τ": 0.12,
    }
    assert record["settings"]["n_a"] == 300
    held, interpolation = record["methods"]
    folder = DURABLES / "stages/adjuster_cons"
    assert held["origin"] == str(folder / "methods.bl")
    assert interpolation["origin"] == str(folder / "methods.interpolation.bl")
    assert held["text"].startswith("@methods: adjuster_cons\n")
    # the policy block of the methods file names the routine of the
    # replication code
    assert 'handler : "fues-durables:make_adjuster_ops"' in held["text"]


def test_the_provenance_of_a_record_holds_its_calibration_sources_and_the_digest_of_its_text(
    durables_recipe,
):
    record = durables_recipe["periods"][0]["stages"]["adjuster_cons"]
    lists = record["provenance"]["source_lists"]
    assert [item.get("source", item.get("slot")) for item in lists["calibration"]] == [
        "calibration/durables",
        "fill",
    ]
    file = DURABLES / "calibration/durables.yml"
    assert lists["calibration"][0]["sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()
    assert lists["calibration"][1] == {"slot": "fill", "bound": False, "names": []}
    text = record["stage"]["text"]
    assert record["provenance"]["sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_load_recipe_reads_the_two_income_tables_into_the_calibration_of_each_tenure_record(
    durables_recipe,
):
    records = [period["stages"]["tenure"] for period in durables_recipe["periods"]]
    # each table holds one entry for each age
    assert {
        (len(record["calibration"]["Y"]), len(record["calibration"]["y_R"])) for record in records
    } == {(52, 52)}
    assert {
        tuple(
            item.get("source", item.get("slot"))
            for item in record["provenance"]["source_lists"]["calibration"]
        )
        for record in records
    } == {("calibration/durables", "calibration/wage_schedule", "fill")}


def test_load_trellis_of_the_durables_trellis_without_tenure_written_out_equals_load_recipe(
    tmp_path,
):
    stages = {
        key: {
            "stage": str(DURABLES / f"stages/{key}/{key}.bl"),
            "calibration": str(DURABLES / "calibration/durables.yml"),
            "settings": str(DURABLES / "settings/durables.yml"),
            "methods": str(DURABLES / f"stages/{key}/methods.bl"),
        }
        for key in ("keeper_cons", "adjuster_cons")
    }
    stages["adjuster_cons"]["methods"] = [
        stages["adjuster_cons"]["methods"],
        str(DURABLES / "stages/adjuster_cons/methods.interpolation.bl"),
    ]
    # the methods file of the bequest writes the derivative lines of its two
    # value builders
    bequest = {
        "stage": str(DURABLES / "stages/bequest/bequest.bl"),
        "calibration": str(DURABLES / "calibration/durables.yml"),
        "methods": str(DURABLES / "stages/bequest/methods.bl"),
    }
    period = {"stages": stages, "connectors": []}
    (tmp_path / "period-two-stages-written.yml").write_text(
        yaml.safe_dump(period, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    written = {
        "periods": [
            {"stages": {**stages, "bequest": bequest}, "connectors": [BEQUEST_CONNECTOR]},
            {"template": "period-two-stages-written.yml", "repeat": 50},
        ],
        "inter_connectors": [],
    }
    file = tmp_path / "trellis-two-stages-written.yml"
    file.write_text(yaml.safe_dump(written, allow_unicode=True, sort_keys=False), encoding="utf-8")
    expected = without_provenance(load_recipe(DURABLES, DURABLES_RECIPE_WITHOUT_TENURE))
    assert without_provenance(load_trellis(file)) == expected


def test_the_records_of_a_recipe_written_out_with_their_values_are_read_back_equal(
    durables_recipe, tmp_path
):
    inline = {
        "periods": [
            {
                "stages": {
                    key: {
                        "stage": record["stage"]["origin"],
                        "calibration": record["calibration"],
                        "settings": record["settings"],
                        "methods": [held["origin"] for held in record["methods"]],
                    }
                    for key, record in period["stages"].items()
                },
                "connectors": period["connectors"],
            }
            for period in durables_recipe["periods"]
        ],
        "inter_connectors": durables_recipe["inter_connectors"],
    }
    file = tmp_path / "trellis-written.yml"
    file.write_text(yaml.safe_dump(inline, allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert without_provenance(load_trellis(file)) == without_provenance(durables_recipe)


@pytest.mark.complete_set
def test_elaborate_trellis_constructs_each_stage_text_once_for_the_durables_positions(
    durables_without_tenure,
):
    elaborated, constructions = durables_without_tenure
    assert len(elaborated["periods"]) == 51 and len(positions(elaborated)) == 103
    assert sorted(Path(origin).name for origin in constructions) == [
        "adjuster_cons.bl",
        "bequest.bl",
        "keeper_cons.bl",
    ]


@pytest.mark.complete_set
def test_durables_occurrences_print_the_level_reached_even_where_bequest_selects_no_method(
    durables_without_tenure,
):
    elaborated, _ = durables_without_tenure
    for _, key, _, stage in positions(elaborated):
        assert repr(stage) == f"Stage({key!r}, declared)"
    recipe = load_recipe(DURABLES, DURABLES_RECIPE_WITHOUT_TENURE)
    methodized = specify_trellis(recipe, None, ("calibration", "methods"))
    for _, key, _, stage in positions(methodized):
        assert repr(stage) == f"Stage({key!r}, methodized)"
        assert bool(stage.methodized.methods) == (key != "bequest")


@pytest.mark.complete_set
def test_each_durables_occurrence_records_its_position_and_is_apart_from_the_terminal_one(
    durables_without_tenure,
):
    elaborated, _ = durables_without_tenure
    terminal = elaborated["periods"][0]["stages"]
    for h, key, _, stage in positions(elaborated):
        assert dict(stage.provenance["position"]) == {"h": h, "key": key}
        assert h == 0 or stage is not terminal[key]


@pytest.mark.complete_set
def test_every_durables_occurrence_has_the_graphs_definitions_and_bindings_of_the_terminal_one(
    durables_without_tenure,
):
    elaborated, _ = durables_without_tenure
    terminal = elaborated["periods"][0]["stages"]
    for _, key, _, stage in positions(elaborated):
        assert differing_graph_triples(stage.declared, terminal[key].declared) == []
        assert without_addresses(stage.definitions) == without_addresses(terminal[key].definitions)
        assert stage.bindings == terminal[key].bindings


def test_the_joins_and_the_forward_order_of_a_period_of_cons_disc_and_port_ignore_its_listing(
    cons, disc_with_k_next, port
):
    # the period of the public page docs/Bellman-Sym/06-period.md, in which
    # port.bl continues to m_next
    stages = {"cons": cons, "disc": disc_with_k_next, "port": port}
    listed = period_listed(stages, ("cons", "disc", "port"), [{"k_next": "k"}])
    reversed_listing = period_listed(stages, ("port", "disc", "cons"), [{"k_next": "k"}])
    assert period_joins(listed) == period_joins(reversed_listing)
    assert period_joins(listed)["joins"] == [
        {"from": ("cons", "a"), "to": ("disc", "a")},
        {"from": ("disc", "k_next"), "to": ("port", "k")},
    ]
    assert forward_order(listed) == forward_order(reversed_listing) == ["cons", "disc", "port"]


@pytest.mark.parametrize("order", TWO_LISTINGS)
def test_an_authored_pair_stands_and_orders_a_period_where_an_inferred_candidate_closes_a_cycle(
    cons, port_to_m, order
):
    period = period_listed({"cons": cons, "port": port_to_m}, order, [{"a": "k"}])
    two = elaborate_trellis({"periods": [period], "inter_connectors": []})
    assert [(str(p.writing), str(p.reading)) for p in connection_report(two).pairs] == [
        ("periods[0].cons.a", "periods[0].port.k")
    ]
    assert forward_order(two["periods"][0], "periods[0]") == ["cons", "port"]


@pytest.mark.xfail(
    strict=True,
    reason="The test expects, in a period of `cons` and a copy of the portfolio stage `port` "
    "that continues to `m`, the inferred candidate port.m → cons.m, which closes a cycle with "
    "the authored pair cons.a → port.k, to be recorded among the rejected candidates under "
    "`inference-cycle`. Today the trellis is admitted with the authored pair, and the list of "
    "rejected candidates is empty.",
)
@pytest.mark.parametrize("order", TWO_LISTINGS)
def test_the_inferred_candidate_that_closes_a_cycle_with_an_authored_pair_is_rejected(
    cons, port_to_m, order
):
    period = period_listed({"cons": cons, "port": port_to_m}, order, [{"a": "k"}])
    report = connection_report(elaborate_trellis({"periods": [period], "inter_connectors": []}))
    assert [(str(r.writing), str(r.reading), r.rule) for r in report.selection.rejected] == [
        ("periods[0].port.m", "periods[0].cons.m", "inference-cycle")
    ]


@pytest.mark.parametrize("order", THREE_LISTINGS)
def test_the_authored_pair_orders_a_period_whose_inferred_candidates_close_a_cycle_of_three(
    cons, disc_with_k_next, port_to_m, order
):
    stages = {"cons": cons, "disc": disc_with_k_next, "port": port_to_m}
    three = period_listed(stages, order, [{"k_next": "k"}])
    assert period_joins(three, "periods[0]")["joins"] == [
        {"from": ("disc", "k_next"), "to": ("port", "k")}
    ]
    assert forward_order(three, "periods[0]") == ["cons", "disc", "port"]


@pytest.mark.parametrize("order", THREE_LISTINGS)
def test_the_two_inferred_candidates_that_close_a_cycle_of_three_stages_are_rejected(
    cons, disc_with_k_next, port_to_m, order
):
    stages = {"cons": cons, "disc": disc_with_k_next, "port": port_to_m}
    three = period_listed(stages, order, [{"k_next": "k"}])
    rejected = connection_report(
        elaborate_trellis({"periods": [three], "inter_connectors": []})
    ).selection.rejected
    assert sorted((str(r.writing), str(r.reading), r.rule) for r in rejected) == [
        ("periods[0].cons.a", "periods[0].disc.a", "inference-cycle"),
        ("periods[0].port.m", "periods[0].cons.m", "inference-cycle"),
    ]


def test_two_authored_pairs_in_opposite_directions_are_refused_naming_the_variables_of_each(
    opposite_pairs,
):
    # no rejection of an inferred candidate can break the cycle that the
    # two authored pairs close
    with pytest.raises(FactoryError) as refused:
        forward_order(opposite_pairs, "periods[0]")
    assert (refused.value.rule, refused.value.address) == ("period-join-cycle", "periods[0]")
    assert all(
        word in refused.value.message
        for word in (
            "cons continues to 'a'",
            "port arrives at 'k'",
            "port continues to 'm'",
            "cons arrives at 'm'",
        )
    )


@pytest.mark.xfail(
    strict=True,
    reason="The test expects the edit that the refusal `period-join-cycle` asks for, its "
    "field `write`, in a period of `cons` and a copy of the portfolio stage `port` that "
    "continues to `m`, whose connectors {a: k} and {m: m} join the two stages in opposite "
    "directions, to hold `_next`. Today the field reads: connectors with no cycle among the "
    "stages; remove or redirect an authored connector, and qualify an endpoint with its stage "
    "key where its bare name is ambiguous.",
)
def test_the_edit_asked_for_two_authored_pairs_in_opposite_directions_names_the_suffix_next(
    opposite_pairs,
):
    with pytest.raises(FactoryError) as refused:
        forward_order(opposite_pairs, "periods[0]")
    assert "_next" in refused.value.write


def test_elaborate_trellis_answers_empty_connectors_and_mappings_for_a_trellis_writing_them_empty(
    one_record_trellis,
):
    _, elaborated = one_record_trellis
    assert (elaborated["periods"][0]["connectors"], elaborated["inter_connectors"]) == ([], [])


def test_a_record_elaborates_to_the_graphs_of_the_stage_of_its_file(
    records_and_a_placed_stage, cons
):
    _, elaborated = records_and_a_placed_stage
    assert (
        differing_graph_triples(elaborated["periods"][0]["stages"]["first"].declared, cons) == []
    )


def test_elaborate_trellis_keeps_the_other_entries_of_a_trellis_and_a_copy_of_its_registry(
    records_and_a_placed_stage,
):
    trellis, elaborated = records_and_a_placed_stage
    assert (elaborated["inter_connectors"], elaborated["solutions"]) == ([{"a": "m"}], [])
    assert elaborated["registry"] == trellis["registry"]
    assert elaborated["registry"] is not trellis["registry"]


def test_elaborate_trellis_refuses_a_record_whose_digest_is_not_that_of_its_text(cons_record):
    # a SHA-256 digest is 64 hexadecimal digits; 64 zeros are not the digest of
    # the text of cons
    record = {**cons_record, "provenance": {"sha256": "0" * 64}}
    with pytest.raises(FactoryError) as refused:
        elaborate_trellis(
            {"periods": [{"stages": {"cons": record}, "connectors": []}], "inter_connectors": []}
        )
    assert refused.value.__notes__ == ["Stage occurrence: periods[0].stages['cons']"]


def test_elaborate_trellis_refuses_a_trellis_that_is_no_mapping():
    with pytest.raises(FactoryError, match="periods") as refused:
        elaborate_trellis([])
    assert refused.value.rule == "trellis-file-shape"


def test_elaborate_trellis_refuses_three_periods_with_one_inter_period_mapping(cons_record):
    periods = [{"stages": {"cons": cons_record}, "connectors": []}] * 3
    # each pair of adjacent periods takes its own mapping
    with pytest.raises(FactoryError, match="1 inter-period mappings for 3 periods") as refused:
        elaborate_trellis({"periods": periods, "inter_connectors": [{"a": "m"}]})
    assert (refused.value.rule, refused.value.address) == (
        "trellis-file-shape",
        "inter_connectors",
    )


def test_elaborate_trellis_with_a_previous_trellis_constructs_only_the_changed_stage_file(
    cons_record, corpus_path, monkeypatch
):
    syntactic = {
        "periods": [
            {"stages": {"cons": cons_record}, "connectors": []},
            {"stages": {"cons": dict(cons_record)}, "connectors": []},
        ],
        "inter_connectors": [{"a": "m"}],
    }
    elaborated = elaborate_trellis(syntactic)
    parameterized = {
        **syntactic,
        "periods": [
            {**period, "stages": {"cons": {**cons_record, "calibration": {"ρ": 2.0}}}}
            for period in syntactic["periods"]
        ],
    }
    previous = calibrate_trellis(elaborated, parameterized)
    held = previous["periods"][0]["stages"]["cons"]
    # the changed file halves the law of motion and writes the grid line as
    # the halved law solved for m_d
    text = (
        corpus_text("cons")
        .replace("    a = m_d - c\n", "    a = (m_d - c)/2\n")
        .replace(
            "    m_d[>] = a + c[>]                :: [id=endoggrid]",
            "    m_d[>] = 2*a + c[>]              :: [id=endoggrid]",
        )
    )
    changed = {
        **cons_record,
        "stage": {"text": text, "origin": str(corpus_path("cons"))},
        "provenance": {},
    }
    periods = [syntactic["periods"][0], {"stages": {"cons": changed}, "connectors": []}]
    revised = {**syntactic, "periods": periods}
    from_scratch = elaborate_trellis(revised)
    constructed = []
    construct = trellis_module.construct_stage

    def counted(text, origin, additions=()):
        constructed.append(text)
        return construct(text, origin, additions)

    monkeypatch.setattr(trellis_module, "construct_stage", counted)
    again = elaborate_trellis(revised, previous)
    assert constructed == [text]
    assert again == from_scratch
    kept, made = (again["periods"][h]["stages"]["cons"] for h in (0, 1))
    assert kept.declared == held.declared and kept.declared is not held.declared
    assert repr(kept) == repr(made) == "Stage('cons', declared)"
    assert made.provenance["sha256"] != cons_record["provenance"]["sha256"]


def test_accrete_appends_the_earlier_period_with_its_mapping_as_a_copy_recording_its_position(
    cons, port
):
    _, later = cons_then_port(cons, port)
    assert [list(period["stages"]) for period in later["periods"]] == [["cons"], ["port"]]
    assert later["inter_connectors"] == [{"m_next": "m"}]
    appended = later["periods"][1]["stages"]["port"]
    assert appended is not port and differing_graph_triples(appended, port) == []
    assert appended.definitions == port.definitions
    assert dict(appended.provenance["position"]) == {"h": 1, "key": "port"}


def test_accrete_keeps_the_stage_occurrences_of_the_trellis_it_is_given_in_a_copy_of_its_periods(
    cons, port
):
    trellis, later = cons_then_port(cons, port)
    assert trellis["periods"][0]["stages"]["cons"] is later["periods"][0]["stages"]["cons"]
    later["periods"][0]["stages"]["extra"] = port
    assert list(trellis["periods"][0]["stages"]) == ["cons"]


def test_accrete_leaves_the_trellis_that_it_is_given_unchanged(cons, port):
    trellis, _ = cons_then_port(cons, port)
    assert (len(trellis["periods"]), trellis["inter_connectors"]) == (1, [])


def test_accrete_admits_a_mapping_of_unknown_variables_and_the_report_names_each_endpoint(
    cons, port
):
    trellis, _ = cons_then_port(cons, port)
    unfinished = accrete(trellis, {"stages": {"port": port}, "connectors": []}, {"a": "k"})
    report = connection_report(unfinished)
    assert [(d.rule, d.address) for d in report.diagnostics] == [
        ("endpoint-unresolved", "inter_connectors[0]")
    ] * 2
    assert "'a'" in report.diagnostics[0].message
    assert "continuation" in report.diagnostics[0].message
    assert unfinished["inter_connectors"] == [{"a": "k"}] and report.pairs == ()


def test_accrete_appends_a_record_as_a_copy(cons, port):
    _, later = cons_then_port(cons, port)
    period = {"stages": {"t": RECORD_OF_A_STAGE_TEXT}, "connectors": []}
    appended = accrete(later, period)["periods"][2]["stages"]["t"]
    assert appended == RECORD_OF_A_STAGE_TEXT and appended is not RECORD_OF_A_STAGE_TEXT


def test_accrete_without_a_mapping_joins_the_appended_period_by_the_empty_mapping(cons, port):
    _, later = cons_then_port(cons, port)
    with_record = accrete(later, {"stages": {"t": RECORD_OF_A_STAGE_TEXT}, "connectors": []})
    assert with_record["inter_connectors"] == [{"m_next": "m"}, {}]


def test_accrete_refuses_a_mapping_given_with_the_terminal_period():
    with pytest.raises(FactoryError, match="terminal period") as refused:
        accrete(
            {"periods": [], "inter_connectors": []}, {"stages": {}, "connectors": []}, {"a": "k"}
        )
    assert (refused.value.rule, refused.value.address) == (
        "trellis-file-shape",
        "inter_connectors",
    )


def test_accrete_refuses_an_inter_period_mapping_that_is_no_mapping(cons, port):
    trellis, _ = cons_then_port(cons, port)
    with pytest.raises(FactoryError, match="a mapping from continuation fields") as refused:
        accrete(trellis, {"stages": {}, "connectors": []}, ["a", "k"])
    assert refused.value.write == "{<continuation field>: <arrival field>}"


def test_load_trellis_reads_a_written_out_record_with_its_stage_values_and_methods_file(
    written_out, corpus_path
):
    record = written_out["periods"][0]["stages"]["cons"]
    assert record["stage"]["origin"] == str(corpus_path("cons"))
    assert record["calibration"] == {"ρ": 4.0} and record["settings"] == {"n_m": 10}
    assert [addition["origin"] for addition in record["methods"]] == [str(CONS_METHODS)]


def test_the_provenance_of_a_written_out_record_names_the_files_that_it_reads(
    written_out, written_out_folder
):
    lists = written_out["periods"][0]["stages"]["cons"]["provenance"]["source_lists"]
    assert lists["calibration"][0]["path"] == str(written_out_folder / "ρ.yml")
    assert lists["settings"] == []


def test_a_record_that_names_no_methods_is_read_with_no_methods_file(written_out):
    assert written_out["periods"][1]["stages"]["cons"]["methods"] == []
    assert written_out["periods"][2]["stages"]["cons"]["methods"] == []


def test_one_inter_period_mapping_with_one_period_stands_for_no_pair(written_out_folder):
    one = load_trellis(written_out_folder / "one.yml")
    assert (len(one["periods"]), one["inter_connectors"]) == (1, [])


def test_load_trellis_refuses_a_file_that_writes_no_periods(written_out_folder):
    with pytest.raises(FactoryError) as refused:
        load_trellis(written_out_folder / "no-periods.yml")
    assert refused.value.rule == "trellis-file-shape" and "periods" in refused.value.message


def test_load_trellis_reads_each_methods_file_of_a_list_with_its_text_origin_and_path(
    methods_list_record,
):
    assert methods_list_record["methods"] == [
        {"text": CONS_METHODS.read_text(encoding="utf-8"), "origin": str(CONS_METHODS)}
    ]
    lists = methods_list_record["provenance"]["source_lists"]
    assert [entry["path"] for entry in lists["methods"]] == [str(CONS_METHODS)]


def test_load_trellis_refuses_a_mapping_in_place_of_the_methods_files(methods_folder):
    with pytest.raises(FactoryError) as refused:
        load_trellis(methods_folder / "inline.yml")
    assert refused.value.rule == "trellis-file-shape" and "`.bl` addition" in refused.value.message


def test_two_sources_of_a_shared_parameter_agree_on_one_value_and_are_refused_on_two(
    shared_beta_registry, shared_beta_trellis
):
    _, specified = shared_beta_trellis
    agreed = assemble_trellis(shared_beta_registry, "spec.yml", disc_fill={"β": 0.96})
    assert [
        [dict(stage.bindings.calibration) for stage in period["stages"].values()]
        for period in agreed["periods"]
    ] == [
        [dict(stage.bindings.calibration) for stage in period["stages"].values()]
        for period in specified["periods"]
    ]
    with pytest.raises(FactoryError) as refused:
        assemble_trellis(shared_beta_registry, "spec.yml", disc_fill={"β": 0.5})
    assert (refused.value.rule, refused.value.address) == (
        "period-parameter-agreement",
        "periods[0]",
    )
    assert refused.value.written == "β: 0.96 (calibration/main, $fill); 0.5 ($disc_fill)"
    assert "supply the parameter 'β' with the values 0.96 and 0.5" in refused.value.message
    assert refused.value.__notes__ == [
        "Stage occurrence: periods[0].stages['disc']",
        "Binding kind: calibration",
    ]


def test_the_same_parameter_name_in_another_period_is_another_parameter(tmp_path):
    spec = (
        SHARED_BETA_REGISTRY["spec.yml"]
        .replace(
            "calibration: {all: [calibration/main, $fill]}",
            "calibration: {all: [calibration/main, $fill], '0-0': [calibration/terminal]}",
        )
        .replace(
            "stage: stages/disc/disc.bl\n", "stage: stages/disc/disc.bl\n    periods: [0, 0]\n"
        )
    )
    trellis = (
        "periods:\n  - {stages: [two_nodes, disc], connectors: []}\n"
        "  - {template: period.yml, repeat: 1}\ninter_connectors:\n  - {a: k}\n"
    )
    files = {
        **SHARED_BETA_REGISTRY,
        "calibration/terminal.yml": "calibration:\n  β: 0.5\n",
        "period.yml": "name: one\nstages: [two_nodes]\nconnectors: []\n",
        "trellis.yml": trellis,
        "spec.yml": spec,
    }
    periods = assemble_trellis(write_registry(tmp_path / "apart", files), "spec.yml")["periods"]
    assert [stage.par["β"].value for stage in periods[0]["stages"].values()] == [0.5, 0.5]
    assert [stage.par["β"].value for stage in periods[1]["stages"].values()] == [0.96]


def test_a_changed_value_of_a_shared_parameter_binds_again_both_stages_of_each_period(
    shared_beta_trellis, respecified_shared_beta
):
    _, specified = shared_beta_trellis
    _, again = respecified_shared_beta
    assert changed_positions(specified, again) == [
        (0, "two_nodes"),
        (0, "disc"),
        (1, "two_nodes"),
        (1, "disc"),
    ]
    assert [stage.par["β"].value for stage in again["periods"][1]["stages"].values()] == [0.9, 0.9]


def test_respecify_trellis_after_a_change_of_a_shared_parameter_answers_as_specify_trellis_does(
    respecified_shared_beta,
):
    after, again = respecified_shared_beta
    whole = specify_trellis(after)
    for place in positions(whole):
        answered = again["periods"][place.h]["stages"][place.key]
        assert pickle.dumps(answered) == pickle.dumps(place.stage), (place.h, place.key)


def test_specify_trellis_with_a_previous_trellis_refuses_two_values_of_a_shared_parameter(
    shared_beta_trellis, conflicting_shared_beta
):
    _, specified = shared_beta_trellis
    with pytest.raises(FactoryError) as refused:
        specify_trellis(conflicting_shared_beta, specified)
    assert (refused.value.rule, refused.value.address) == (
        "period-parameter-agreement",
        "periods[0]",
    )
    assert refused.value.written == "β: 0.96 (calibration/main, $fill); 0.5 ($disc_fill)"
    assert refused.value.__notes__ == [
        "Stage occurrence: periods[0].stages['disc']",
        "Binding kind: calibration",
    ]


def test_repeating_the_methods_and_settings_after_a_refused_calibration_keeps_the_provenance(
    shared_beta_trellis, conflicting_shared_beta
):
    before, specified = shared_beta_trellis
    original = {(h, key): stage.provenance for h, key, _, stage in positions(specified)}
    with pytest.raises(FactoryError) as refused:
        respecify_trellis(specified, before, conflicting_shared_beta)
    assert (refused.value.rule, refused.value.address) == (
        "period-parameter-agreement",
        "periods[0]",
    )
    assert refused.value.written == "β: 0.96 (calibration/main, $fill); 0.5 ($disc_fill)"
    assert refused.value.__notes__ == [
        "Stage occurrence: periods[0].stages['disc']",
        "Binding kind: calibration",
    ]
    methodized = methodize_trellis(specified, conflicting_shared_beta)
    retained = configure_trellis(methodized, conflicting_shared_beta)
    assert changed_positions(specified, retained) == []
    assert {(h, key): stage.provenance for h, key, _, stage in positions(specified)} == original
    assert {(h, key): stage.provenance for h, key, _, stage in positions(retained)} == original


def test_already_bound_tells_the_values_kept_after_a_refused_calibration_from_those_requested(
    shared_beta_trellis, conflicting_shared_beta
):
    before, specified = shared_beta_trellis
    with pytest.raises(FactoryError):
        respecify_trellis(specified, before, conflicting_shared_beta)
    methodized = methodize_trellis(specified, conflicting_shared_beta)
    retained = configure_trellis(methodized, conflicting_shared_beta)
    for h, key, _, stage in positions(retained):
        calibration = conflicting_shared_beta["periods"][h]["stages"][key]["calibration"]
        assert stage.par["β"].value == 0.96
        assert already_bound(stage, "calibration", calibration) == (key == "two_nodes")


def test_two_declared_sets_whose_intersection_the_package_does_not_read_are_refused(tmp_path):
    integers = registry_declaring_beta(tmp_path, "β : ℝ₊₊", "β : ℤ")
    with pytest.raises(FactoryError) as refused:
        elaborate_trellis(load_recipe(integers, "spec.yml"))
    assert (refused.value.rule, refused.value.address) == (
        "period-parameter-agreement",
        "periods[0]",
    )
    assert refused.value.written == "β : ℝ₊₊ in two_nodes; β : ℤ in disc"
    phrases = ("two_nodes", "disc", "'β'", "reads no intersection")
    assert [phrase for phrase in phrases if phrase not in refused.value.message] == []
    assert not hasattr(refused.value, "__notes__")


def test_a_value_outside_the_set_that_another_declaring_stage_writes_is_refused(tmp_path):
    widened = registry_declaring_beta(tmp_path, "β : ℝ₊₊", "β : ℝ₊")
    with pytest.raises(FactoryError) as refused:
        assemble_trellis(widened, "spec.yml", fill={"β": 0.0}, disc_fill={"β": 0.0})
    assert refused.value.written == "β: 0.0 (calibration/main, $fill); β : ℝ₊₊ in two_nodes"
    assert (
        "the value 0.0 of the parameter 'β', supplied by two_nodes, lies outside the set ℝ₊₊"
        in refused.value.message
    )
    assert refused.value.__notes__ == [
        "Stage occurrence: periods[0].stages['two_nodes']",
        "Binding kind: calibration",
    ]


def test_two_stages_agree_on_one_union_in_either_order_and_are_refused_on_two_unions(
    one_union_registry, tmp_path
):
    elaborate_trellis(load_recipe(one_union_registry, "spec.yml"))
    bound = assemble_trellis(one_union_registry, "spec.yml", fill={"β": 0.5}, disc_fill={"β": 0.5})
    stages = bound["periods"][0]["stages"].values()
    assert [stage.par["β"].value for stage in stages] == [0.5, 0.5]
    different = registry_declaring_beta(
        tmp_path, "β : (0,1) \\/ (1, inf)", "β : (0,1) \\/ (2, inf)"
    )
    with pytest.raises(FactoryError) as refused:
        elaborate_trellis(load_recipe(different, "spec.yml"))
    error = refused.value
    assert (error.rule, error.address) == ("period-parameter-agreement", "periods[0]")
    assert error.written == "β : (0, 1) \\/ (1, inf) in two_nodes; β : (0, 1) \\/ (2, inf) in disc"
    assert "reads no intersection" in error.message


def test_a_value_outside_the_union_that_two_stages_declare_is_refused_for_the_period(
    one_union_registry,
):
    with pytest.raises(FactoryError) as refused:
        assemble_trellis(one_union_registry, "spec.yml", fill={"β": 1.0}, disc_fill={"β": 1.0})
    assert (refused.value.rule, refused.value.address) == (
        "period-parameter-agreement",
        "periods[0]",
    )
    assert (
        "the value 1.0 of the parameter 'β', supplied by two_nodes, lies outside the set "
        "(0, 1) \\/ (1, inf)"
    ) in refused.value.message


def test_a_name_inside_a_union_is_read_as_the_set_that_its_own_stage_defines(tmp_path):
    named = "Xb := [0,1)\nβ : Xb \\/ (1, inf)"
    through = registry_declaring_beta(tmp_path, named, "β : [0,1) \\/ (1, inf)")
    elaborate_trellis(load_recipe(through, "spec.yml"))
    with pytest.raises(FactoryError) as refused:
        assemble_trellis(through, "spec.yml", fill={"β": 1.0}, disc_fill={"β": 1.0})
    assert (refused.value.rule, refused.value.address) == (
        "period-parameter-agreement",
        "periods[0]",
    )
    assert "lies outside the set (1, inf) \\/ [0, 1) that two_nodes" in refused.value.message


@pytest.mark.parametrize(
    ("declared", "first", "second"),
    [
        pytest.param(
            "(1, inf) \\/ Xb",
            "(1, inf) \\/ [0, 1)",
            "(1, inf) \\/ [0, 2)",
            id="union-through-a-name",
        ),
        pytest.param(
            "Xb @ (0, 5)", "[0, 1) @ (0, 5)", "[0, 2) @ (0, 5)", id="intersection-through-a-name"
        ),
    ],
)
def test_one_text_that_two_stages_read_as_two_sets_is_refused(tmp_path, declared, first, second):
    two_definitions_of_xb = registry_declaring_beta(
        tmp_path, f"Xb := [0,1)\nβ : {declared}", f"Xb := [0,2)\nβ : {declared}"
    )
    with pytest.raises(FactoryError) as refused:
        elaborate_trellis(load_recipe(two_definitions_of_xb, "spec.yml"))
    error = refused.value
    assert (error.rule, error.address) == ("period-parameter-agreement", "periods[0]")
    assert error.written == f"β : {declared} in two_nodes; β : {declared} in disc"
    assert (
        f"with the sets {declared}, read in two_nodes as {first}, and {declared}, read in "
        f"disc as {second}, and the package reads no intersection of them"
    ) in error.message
