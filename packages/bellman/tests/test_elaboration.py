"""`load_stage`, `elaborate_stage`, `elaborate_text` and `make_sem_ontology`:
what each accepts, refuses and returns, with and without binding the sources
of a record, and how often a stage is copied."""

import functools
import hashlib
import json
import sys
import threading

import pytest
from application_files import (
    CONS_METHODS,
    CONS_PORT,
    CORPUS,
    DURABLES,
    DURABLES_RECIPE_WITHOUT_TENURE,
    FIRST_CALIBRATIONS,
    STAGES_WITH_BINDINGS,
)
from snapshot.record import parsed_term_text
from stage_builders import differing_graph_triples, origin_of, without_addresses
from stage_texts import UNADMITTED_FAMILY_AT_ARRIVAL, corpus_text

import bellman.factory.trellis as trellis_module
from bellman.factory.trellis import positions
from bellman.native import hypergraphs
from bellman.native.identity import Identity
from bellman.native.provenance import source_description
from bellman.native.records import DEFINITION_KINDS_AT_TOP_LEVEL, Sort, construction_typing_table
from bellman.refusals import FactoryError, NotConstructed
from bellman.stage import elaborate_stage, elaborate_text, load_stage, make_sem_ontology
from bellman.stage.binding_verbs import calibrate, methodize
from bellman.stage.levels import methods_source
from bellman.stage.sources import load_calibration, load_settings
from bellman.syntax.decode import from_json
from bellman.syntax.lower import parse_with_spans, to_json
from bellman.trellis import (
    assemble_trellis,
    calibrate_trellis,
    changed_positions,
    configure_trellis,
    elaborate_trellis,
    load_trellis,
    methodize_trellis,
    specify_trellis,
)

# a calibration of the Epstein–Zin savings stage that leaves out β
EZ_SAVINGS_WITHOUT_BETA = {
    name: value for name, value in FIRST_CALIBRATIONS["ez_savings"].items() if name != "β"
}


# an addition to the consumption stage that names a method no row of the
# catalogue of methods holds
UNKNOWN_METHOD = {
    "text": "@methods: cons\npolicy.method : !no_such_method\n",
    "origin": "cons.methods.bl",
}


def recorded_bindings(stage):
    """The bindings that the provenance of `stage` records, each as its
    operation and the description of its source, the last binding first."""
    bindings, provenance = [], stage.provenance
    while "operation" in provenance:
        bindings.append((provenance["operation"], dict(provenance["source"])))
        provenance = provenance["parent"]
    return bindings


def parameter_address(stage, name):
    """The address of the record of the parameter `name` in the definitions
    table of `stage`."""
    return next(
        held.record.address
        for held in stage.definitions.values()
        if held.kind == "parameter" and held.identity.field == name
    )


@pytest.fixture(scope="module")
def portfolio_calibration():
    """The values of the calibration file `calibration/portfolio.yml` of the
    cons-port application."""
    return load_calibration(CONS_PORT / "calibration/portfolio.yml")


@pytest.fixture(scope="module")
def consumption_settings():
    """The settings of the consumption stage in the cons-port application,
    from its file `settings/cons.yml`."""
    return load_settings(CONS_PORT / "settings/cons.yml")


@pytest.fixture(scope="module")
def consumption_addition():
    """The text and the origin of the file `methods.bl` of the consumption
    stage of the portfolio application, `applications/portfolio-choice`."""
    return {"text": CONS_METHODS.read_text(encoding="utf-8"), "origin": str(CONS_METHODS)}


@pytest.fixture(scope="module")
def record_with_three_sources(portfolio_calibration, consumption_settings, consumption_addition):
    """The record of the consumption stage with a calibration, settings and
    its addition; no test changes it."""
    return {
        "stage": {"text": corpus_text("cons"), "origin": CORPUS["cons"]},
        "calibration": portfolio_calibration,
        "settings": consumption_settings,
        "methods": [consumption_addition],
    }


@pytest.fixture(scope="module")
def cons_from_load_stage(corpus_path):
    """The stage that `elaborate_stage` makes of the record that `load_stage`
    reads from the stage file of the consumption stage."""
    return elaborate_stage(load_stage(corpus_path("cons")))


@pytest.fixture(scope="module")
def cons_with_bind_false(record_with_three_sources):
    """The stage that `elaborate_stage` makes of the record with three sources
    when it is given `bind=False`."""
    return elaborate_stage(record_with_three_sources, bind=False)


@pytest.fixture(scope="module")
def cons_from_elaborate_text():
    """The stage that `elaborate_text` makes of the text of the consumption
    stage's file."""
    return elaborate_text(corpus_text("cons"), CORPUS["cons"])


@pytest.fixture(scope="module")
def cons_calibrated_by_its_record(portfolio_calibration):
    """The stage that `elaborate_stage` makes of a record of the consumption
    stage whose calibration alone holds values."""
    return elaborate_stage(
        {
            "stage": {"text": corpus_text("cons"), "origin": CORPUS["cons"]},
            "calibration": portfolio_calibration,
            "settings": {},
            "methods": {},
        }
    )


@pytest.fixture(scope="module")
def stages_bound_by_the_record_and_by_the_layering_steps(
    record_with_three_sources, portfolio_calibration, consumption_settings
):
    """Two stages of the record with three sources: the one `elaborate_stage`
    binds, and the one the three layering steps make of its symbolic stage."""
    stage_of_the_record = elaborate_stage(record_with_three_sources)
    stage_of_the_layering_steps = (
        elaborate_stage(record_with_three_sources, bind=False)
        .bind(portfolio_calibration)
        .bind(str(CONS_METHODS))
        .bind(consumption_settings)
    )
    return stage_of_the_record, stage_of_the_layering_steps


@pytest.fixture(scope="module")
def decoded_stage(corpus_path):
    """`decoded_stage(name)`: the stage without source spans that
    `make_sem_ontology` constructs from the syntax tree of `name` as JSON."""

    @functools.cache
    def make(name):
        path = corpus_path(name)
        saved = parsed_term_text(path.read_text(encoding="utf-8"), origin_of(path))
        return make_sem_ontology(from_json(json.loads(saved)), None)

    return make


@pytest.fixture(scope="module")
def faulty_records(record_with_three_sources):
    """Records of the consumption stage that `elaborate_stage` refuses for
    their shape, by the fault of each."""
    text = corpus_text("cons")
    return {
        "a-mapping-without-the-three-sources": {"stage": {"text": text, "origin": "cons.bl"}},
        "a-digest-that-disagrees-with-the-text": {
            "stage": {"text": text, "origin": "cons.bl"},
            "methods": {},
            "settings": {},
            "calibration": {},
            "provenance": {"sha256": "0" * 64},
        },
        "a-path-string-in-place-of-the-stage-text": {
            "stage": "applications/portfolio-choice/declaration/stages/cons/cons.bl",
            "methods": {},
            "settings": {},
            "calibration": {},
        },
        "a-path-in-place-of-the-additions": {
            **record_with_three_sources,
            "methods": str(CONS_METHODS),
        },
    }


@pytest.fixture
def copies(monkeypatch):
    """The name of the type of each value that `copy_native` copies during the
    test, counted by replacing it in each module of `bellman` that holds it."""
    copied = []
    original = hypergraphs.copy_native

    def counted(value):
        copied.append(type(value).__name__)
        return original(value)

    for name, module in list(sys.modules.items()):
        if name.startswith("bellman") and getattr(module, "copy_native", None) is original:
            monkeypatch.setattr(module, "copy_native", counted)
    return copied


@pytest.fixture
def level_copies(monkeypatch):
    """The names of the levels in each stage occurrence that the factory
    copies."""
    copied = []
    copy_levels = trellis_module.copy_levels

    def counted(levels):
        copied.append(tuple(levels))
        return copy_levels(levels)

    monkeypatch.setattr(trellis_module, "copy_levels", counted)
    return copied


def test_load_stage_reads_a_stage_file_into_a_record_with_empty_sources_its_origin_and_digest(
    corpus_path,
):
    record = load_stage(corpus_path("cons"))
    assert set(record) == {"stage", "calibration", "settings", "methods", "provenance"}
    # the methods of a record are its additions, none for a stage file alone
    assert (record["calibration"], record["settings"], record["methods"]) == ({}, {}, [])
    origin = str(corpus_path("cons"))
    assert record["stage"]["origin"] == origin and record["provenance"]["origin"] == origin
    assert (
        record["provenance"]["sha256"]
        == hashlib.sha256(record["stage"]["text"].encode("utf-8")).hexdigest()
    )


def test_the_stage_of_the_record_of_a_stage_file_has_the_graphs_and_definitions_of_its_text(
    cons_from_load_stage, cons
):
    assert (
        differing_graph_triples(cons_from_load_stage, cons),
        without_addresses(cons_from_load_stage.definitions) == without_addresses(cons.definitions),
    ) == ([], True)


def test_the_provenance_of_the_stage_of_a_stage_file_names_the_file_and_each_empty_source(
    cons_from_load_stage, corpus_path
):
    stage = cons_from_load_stage
    assert (
        stage.provenance["origin"] == str(corpus_path("cons"))
        and "position" not in stage.provenance
    )
    # the provenance describes the methods source, which holds no addition,
    # as it describes each empty source: by the SHA-256 digest of its tagged
    # form written as compact JSON, `["mapping",[]]` for the empty mapping
    assert {
        kind: dict(description) for kind, description in stage.provenance["sources"].items()
    } == {
        "methods": {
            "origin": "in-memory",
            "sha256": hashlib.sha256(b'["mapping",[]]').hexdigest(),
        },
        "settings": {
            "origin": "in-memory",
            "sha256": hashlib.sha256(b'["mapping",[]]').hexdigest(),
        },
        "calibration": {
            "origin": "in-memory",
            "sha256": hashlib.sha256(b'["mapping",[]]').hexdigest(),
        },
    }


def test_the_record_of_a_parameter_is_addressed_by_the_file_name_its_caller_gave_and_the_line(
    cons_from_load_stage, cons, corpus_path
):
    # the file cons.bl declares ρ on its line 6
    assert (parameter_address(cons_from_load_stage, "ρ"), parameter_address(cons, "ρ")) == (
        f"{corpus_path('cons')}:6",
        "applications/portfolio-choice/declaration/stages/cons/cons.bl:6",
    )


def test_load_stage_refuses_a_file_that_is_not_a_stage_file_naming_its_path(tmp_path):
    with pytest.raises(FactoryError, match=r"\.bl") as refused:
        load_stage(tmp_path / "stage.yaml")
    assert (
        str(tmp_path / "stage.yaml") in str(refused.value)
        and refused.value.rule == "readable-file"
    )


def test_load_stage_refuses_a_missing_stage_file_naming_the_file_written(tmp_path):
    with pytest.raises(FactoryError, match="missing.bl") as refused:
        load_stage(tmp_path / "missing.bl")
    assert (refused.value.rule, refused.value.written) == ("readable-file", "missing.bl")


def test_elaborate_stage_refuses_a_stage_text_that_does_not_parse_naming_its_file_and_line(
    tmp_path,
):
    broken = tmp_path / "broken.bl"
    broken.write_text("@stage: broken\n[id=step] { y = }\n", encoding="utf-8")
    with pytest.raises(ValueError) as refused:
        elaborate_stage(load_stage(broken))
    # the refusal carries the file and the line as fields of its own
    assert str(broken) in str(refused.value)
    assert (refused.value.rule, refused.value.file, refused.value.line) == (
        "syntax",
        str(broken),
        2,
    )


def test_elaborate_stage_refuses_a_path_string_and_says_to_write_load_stage_of_the_path():
    with pytest.raises(FactoryError) as refused:
        elaborate_stage("applications/portfolio-choice/declaration/stages/cons/cons.bl")
    assert (refused.value.rule, refused.value.write) == (
        "record-shape",
        "elaborate_stage(load_stage(path))",
    )


@pytest.mark.parametrize(
    ("fault", "phrase"),
    [
        pytest.param(
            "a-mapping-without-the-three-sources",
            "the record holds no calibration, methods or settings fields",
            id="a-mapping-without-the-three-sources",
        ),
        pytest.param(
            "a-digest-that-disagrees-with-the-text",
            "the supplied module hash disagrees with the text read",
            id="a-digest-that-disagrees-with-the-text",
        ),
        pytest.param(
            "a-path-string-in-place-of-the-stage-text",
            "path string",
            id="a-path-string-in-place-of-the-stage-text",
        ),
        # a record's methods are the additions that `load_stage` read, their
        # texts and origins, since `elaborate_stage` reads no file
        pytest.param(
            "a-path-in-place-of-the-additions",
            "reads no file",
            id="a-path-in-place-of-the-additions",
        ),
    ],
)
def test_elaborate_stage_refuses_a_record_of_the_wrong_shape_naming_its_fault(
    faulty_records, fault, phrase
):
    with pytest.raises(FactoryError) as refused:
        elaborate_stage(faulty_records[fault])
    assert refused.value.rule == "record-shape"
    assert phrase in refused.value.message


@pytest.mark.parametrize("name", STAGES_WITH_BINDINGS)
def test_a_stage_from_a_decoded_term_has_the_graphs_and_definitions_of_the_stage_of_its_text(
    request, decoded_stage, name
):
    stage, stage_of_the_text = decoded_stage(name), request.getfixturevalue(name)
    assert (
        differing_graph_triples(stage, stage_of_the_text),
        without_addresses(stage.definitions) == without_addresses(stage_of_the_text.definitions),
    ) == ([], True)


@pytest.mark.parametrize("name", STAGES_WITH_BINDINGS)
def test_a_stage_from_a_decoded_term_addresses_each_top_level_record_by_its_term_position(
    request, decoded_stage, corpus_path, name
):
    stage, stage_of_the_text = decoded_stage(name), request.getfixturevalue(name)
    top_level = [
        (held.record.address, stage_of_the_text.definitions[identity].record.address)
        for identity, held in stage.definitions.items()
        if held.kind in DEFINITION_KINDS_AT_TOP_LEVEL
    ]
    assert top_level and all(
        decoded.isdigit() and f"/{corpus_path(name).name}:" in written
        for decoded, written in top_level
    )


def test_a_stage_from_a_term_without_source_spans_refuses_naming_the_term_address_alone():
    stage_without_source_spans = make_sem_ontology(
        from_json(to_json(parse_with_spans(UNADMITTED_FAMILY_AT_ARRIVAL).term)), None
    )
    with pytest.raises(NotConstructed) as refused:
        stage_without_source_spans.builder.fwd.list()
    # the term address 3 names the third item of the text, counted from 1:
    # the distribution `z ~ Weird(0.2, 0.8)` of `UNADMITTED_FAMILY_AT_ARRIVAL`
    assert (refused.value.rule, refused.value.address, refused.value.line, refused.value.file) == (
        "not-constructed",
        "3",
        None,
        None,
    )


def test_two_constructions_open_at_once_keep_separate_tables_of_typings():
    identity = Identity("field", stage="s", perch="arvl", field="a")
    first_has_built, second_has_built, first_has_finished = (threading.Event() for _ in range(3))
    refusals = []

    def first():
        try:
            with construction_typing_table():
                Sort(identity, "field", perch="arvl", role="state")
                first_has_built.set()
                assert second_has_built.wait(timeout=30)
                Sort(identity, "field", perch="arvl", role="state")
        except Exception as error:
            refusals.append(("first", error))
        finally:
            first_has_finished.set()

    def second():
        try:
            assert first_has_built.wait(timeout=30)
            with construction_typing_table():
                Sort(identity, "field", perch="arvl", role="control")
                second_has_built.set()
                assert first_has_finished.wait(timeout=30)
        except Exception as error:
            refusals.append(("second", error))
        finally:
            second_has_built.set()

    threads = [threading.Thread(target=first), threading.Thread(target=second)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert refusals == []

    with construction_typing_table():
        Sort(identity, "field", perch="arvl", role="state")
        with pytest.raises(ValueError, match="one typing"):
            Sort(identity, "field", perch="arvl", role="control")


def test_a_record_holding_the_values_of_a_calibration_file_gives_the_stage_calibrated_by_them(
    cons_calibrated_by_its_record,
):
    assert repr(cons_calibrated_by_its_record) == "ElaboratedStage('cons', calibrated)"
    assert cons_calibrated_by_its_record.par.ρ == 6.0


def test_a_stage_calibrated_by_its_record_records_one_binding_of_the_values_held_in_memory(
    cons_calibrated_by_its_record, portfolio_calibration
):
    assert recorded_bindings(cons_calibrated_by_its_record) == [
        (
            "calibrate",
            {"origin": "in-memory", "sha256": source_description(portfolio_calibration)["sha256"]},
        )
    ]


def test_a_record_with_three_sources_gives_the_stage_that_the_three_layering_steps_make(
    stages_bound_by_the_record_and_by_the_layering_steps,
):
    stage_of_the_record, stage_of_the_layering_steps = (
        stages_bound_by_the_record_and_by_the_layering_steps
    )
    assert (
        repr(stage_of_the_record)
        == repr(stage_of_the_layering_steps)
        == "ElaboratedStage('cons', specified)"
    )
    assert (
        differing_graph_triples(stage_of_the_record, stage_of_the_layering_steps) == []
        and stage_of_the_record.definitions == stage_of_the_layering_steps.definitions
    )
    assert stage_of_the_record.bindings == stage_of_the_layering_steps.bindings
    assert [
        str(stage_of_the_record.par),
        str(stage_of_the_record.settings),
        str(stage_of_the_record.methods),
    ] == [
        str(stage_of_the_layering_steps.par),
        str(stage_of_the_layering_steps.settings),
        str(stage_of_the_layering_steps.methods),
    ]


def test_the_stage_of_a_record_records_no_methodize_and_the_same_additions_as_the_layering_steps(
    stages_bound_by_the_record_and_by_the_layering_steps,
):
    stage_of_the_record, stage_of_the_layering_steps = (
        stages_bound_by_the_record_and_by_the_layering_steps
    )
    # the additions of the record are read with the stage text
    assert (
        [operation for operation, _ in recorded_bindings(stage_of_the_record)],
        [operation for operation, _ in recorded_bindings(stage_of_the_layering_steps)],
    ) == (["configure", "calibrate"], ["configure", "methodize", "calibrate"])
    assert (
        stage_of_the_record.provenance["additions"]
        == stage_of_the_layering_steps.provenance["additions"]
    )


SYMBOLIC_STAGES = [
    pytest.param("cons_with_bind_false", id="a-record-with-bind-false"),
    pytest.param("cons_from_load_stage", id="the-record-of-load-stage"),
    pytest.param("cons_from_elaborate_text", id="elaborate-text"),
]


@pytest.mark.parametrize("symbolic", SYMBOLIC_STAGES)
def test_a_symbolic_stage_leaves_its_parameter_unbound_and_makes_no_binding(request, symbolic):
    stage = request.getfixturevalue(symbolic)
    assert repr(stage) == "ElaboratedStage('cons', symbolic)"
    assert str(stage.par["ρ"]) == "ρ : [1, inf), unbound"
    assert (stage.bindings.calibration, stage.bindings.settings) == (None, None)


@pytest.mark.parametrize("symbolic", SYMBOLIC_STAGES)
def test_the_provenance_of_a_symbolic_stage_records_its_elaboration_alone(request, symbolic):
    stage = request.getfixturevalue(symbolic)
    assert "additions" not in stage.provenance
    assert sorted(stage.provenance) == ["origin", "sha256", "sources", "text", "versions"]


def test_a_stage_elaborated_with_bind_false_describes_each_source_of_its_record_by_its_digest(
    cons_with_bind_false, record_with_three_sources
):
    record = record_with_three_sources
    described = {
        kind: dict(held) for kind, held in cons_with_bind_false.provenance["sources"].items()
    }
    assert described == {
        "methods": {
            "path": str(CONS_METHODS),
            "sha256": source_description(methods_source(record["methods"]))["sha256"],
        },
        "settings": {
            "origin": "in-memory",
            "sha256": source_description(record["settings"])["sha256"],
        },
        "calibration": {
            "origin": "in-memory",
            "sha256": source_description(record["calibration"])["sha256"],
        },
    }


def test_elaborate_text_gives_the_stage_that_elaborate_stage_makes_of_a_record_of_the_text(cons):
    assert elaborate_text(corpus_text("cons"), CORPUS["cons"]) == cons


def test_elaborate_stage_copies_a_stage_once_where_its_record_binds_three_sources(
    copies, record_with_three_sources
):
    elaborate_stage(record_with_three_sources)
    assert copies == ["ElaboratedStage"]


def test_elaborate_trellis_given_a_specified_trellis_copies_each_of_its_stage_occurrences_once(
    level_copies,
):
    syntactic = load_trellis(CONS_PORT / "trellis.reference-port-cons.yml")
    specified = configure_trellis(
        methodize_trellis(calibrate_trellis(elaborate_trellis(syntactic), syntactic), syntactic),
        syntactic,
    )
    changed = load_trellis(CONS_PORT / "trellis.reference-port-cons-vfi.yml")
    level_copies.clear()
    remade = elaborate_trellis(changed, specified)
    # six periods of three stages each
    assert len(positions(remade)) == 18 and level_copies == [("declared",)] * 18
    assert remade == elaborate_trellis(changed)
    assert changed_positions(specified, remade) == [(p.h, p.key) for p in positions(remade)]
    revised = specify_trellis(changed, specified)
    assert [
        (before.h, before.key)
        for before, after in zip(positions(specified), positions(revised))
        if before.stage.methodized.provenance["additions"]
        != after.stage.methodized.provenance["additions"]
    ] == [(h, "cons") for h in range(6)]


def test_assemble_trellis_copies_each_stage_occurrence_of_durables_trellis_without_tenure_once(
    level_copies,
):
    # no recipe assembles the trellis of the cons-port application, so the
    # test assembles the durables application's
    assembled = assemble_trellis(DURABLES, DURABLES_RECIPE_WITHOUT_TENURE)
    # fifty periods of the two consumption stages and the terminal period of
    # three stages: 50 * 2 + 3
    assert len(positions(assembled)) == 103
    assert level_copies == [("declared", "parameterized", "methodized", "settingized")] * 103


@pytest.mark.parametrize(
    ("name", "kind", "source", "layering_step", "words"),
    [
        pytest.param(
            "ez_savings",
            "calibration",
            EZ_SAVINGS_WITHOUT_BETA,
            calibrate,
            "supplies no value for it",
            id="a-calibration-without-beta",
        ),
        # ρ is declared on [1, inf)
        pytest.param(
            "cons",
            "calibration",
            {"ρ": 0.5},
            calibrate,
            "lies outside the declared set",
            id="a-value-outside-its-declared-set",
        ),
        pytest.param(
            "cons",
            "methods",
            UNKNOWN_METHOD,
            methodize,
            "names the method `!no_such_method`, which no row of the catalogue holds",
            id="an-unknown-method",
        ),
    ],
)
def test_elaborate_stage_refuses_a_faulty_source_with_the_refusal_that_its_layering_step_gives(
    name, kind, source, layering_step, words
):
    record = {
        "stage": {"text": corpus_text(name), "origin": CORPUS[name]},
        "calibration": {},
        "settings": {},
        "methods": [],
        kind: [source] if kind == "methods" else source,
    }
    # the refusal of a calibration or of settings is a ValueError, and that
    # of a method at its target a TargetError, a LookupError
    with pytest.raises((ValueError, LookupError)) as refusal_of_the_record:
        elaborate_stage(record)
    with pytest.raises((ValueError, LookupError)) as refusal_of_the_layering_step:
        layering_step(elaborate_stage(record, bind=False), source)
    assert (type(refusal_of_the_record.value), str(refusal_of_the_record.value)) == (
        type(refusal_of_the_layering_step.value),
        str(refusal_of_the_layering_step.value),
    )
    assert words in str(refusal_of_the_record.value), (
        layering_step.__name__,
        str(refusal_of_the_record.value),
    )


@pytest.mark.parametrize(
    "written",
    [
        pytest.param("yes", id="a-string"),
        pytest.param(1, id="the-integer-one-which-equals-true"),
        pytest.param(None, id="none"),
    ],
)
def test_elaborate_stage_refuses_a_bind_that_is_not_true_or_false_before_it_reads_the_record(
    written,
):
    # the record is a path string, which `elaborate_stage` refuses otherwise
    with pytest.raises(TypeError) as refused:
        elaborate_stage(
            "applications/portfolio-choice/declaration/stages/cons/cons.bl", bind=written
        )
    assert str(refused.value) == (
        f"elaborate_stage: bind is {written!r}, which is not True or False; bind says "
        "whether the sources the record supplies are bound; write bind=False for the "
        "symbolic stage, or leave bind out to bind them"
    )
