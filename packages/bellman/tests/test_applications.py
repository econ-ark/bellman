"""The recordings of the stage files of the applications and their digests:
the digest of the parsed term of each, the printed text or its digests, the
text of the graphs of the corpus stages, the digests of the encoding of each,
and the scripts that write them."""

import hashlib
import json
from pathlib import Path

import pytest
from application_files import CORPUS, ROOT, STAGE_FILES, stage_file_id
from snapshot.corpus_cases import REFUSED_STAGE_FILES
from snapshot.record import (
    ADJUSTER_CONS_KEY,
    APPLICATIONS,
    CORPUS_RECORDINGS,
    CORPUS_STAGE_FILES,
    DELETE_BY_HAND_INSTRUCTION,
    ELABORATED_FILES,
    GRAPHS_SUFFIX,
    PRINTED_DIGEST_FILES,
    PRINTED_DIGESTS_FILE,
    TERM_DIGESTS_FILE,
    WRITE_RECORDINGS_COMMAND,
    compared_suffixes,
    digest,
    digest_key,
    digests_of_printed_text,
    folder_outside_the_repository,
    graphs_text,
    left_over_files,
    missing_recordings_message,
    printed_digest_message,
    recorded_table,
    recording_path,
    term_digest_message,
    term_text,
    text_difference,
    write_adjuster_cons_printed_text,
    write_corpus_recordings,
    write_encodings,
)
from snapshot.validate_encodings import (
    DIGESTS_FILE,
    RECORD_DIGESTS_COMMAND,
    digest_message,
    digests_of_text,
    encoding_digests,
    recorded_digests,
    schema_bytes,
)
from stage_builders import read_only_printed_text
from two_sets import one_row_by_default

from bellman.refusals import ConstructionError
from bellman.syntax.decode import from_json

# a small stage file that elaborates and is no corpus stage file, for the
# tests of the writers and the default row of the digests of printed texts
SMALL_STAGE_FILE = APPLICATIONS / "durables/declaration/stages/disc/disc.bl"


# each table of digests that record.py writes, with the keys that it must
# hold: every stage file for the parsed terms; for the printed texts, each
# stage file that elaborates and is no corpus stage file, and the adjuster
# stage
KEYS_OF_THE_TABLES = {
    TERM_DIGESTS_FILE: sorted(digest_key(stage_file) for stage_file in STAGE_FILES),
    PRINTED_DIGESTS_FILE: sorted(
        [
            *(
                digest_key(stage_file)
                for stage_file in ELABORATED_FILES
                if stage_file not in CORPUS_STAGE_FILES
            ),
            "fixtures/adjuster_cons_with_egm_lines.bl",
        ]
    ),
}


def encoding_text_of_version(version):
    """The JSON text of a small encoding, with its keys sorted, that records
    `version` in the two sections where the encoding of a stage records it."""
    encoding = {
        "package_version": version,
        "name": "cons",
        "provenance": {"versions": {"package": version}},
        "derived": {"stage": {"name": "cons"}},
    }
    return json.dumps(encoding, ensure_ascii=False, sort_keys=True) + "\n"


# a short text in the form of a printed text: the stage's own text, then two
# sections, each opened by its line `==== <title> ====`
SHORT_PRINTED_TEXT = (
    "stage cons\n"
    "origin: cons.bl\n"
    "\n"
    "==== stage ====\n"
    "V = u(c) + β*V[>]\n"
    "\n"
    "==== backward cntn_to_dcsn ====\n"
    "c = (β*dV[>])^(-1/ρ)\n"
    "m = a + c\n"
)


# the short printed text with its two cards in the other order
SHORT_PRINTED_TEXT_WITH_ITS_CARDS_SWAPPED = (
    "stage cons\n"
    "origin: cons.bl\n"
    "\n"
    "==== backward cntn_to_dcsn ====\n"
    "c = (β*dV[>])^(-1/ρ)\n"
    "m = a + c\n"
    "\n"
    "==== stage ====\n"
    "V = u(c) + β*V[>]\n"
)


# a short text in the form of a text of the graphs, whose last section holds
# the one line "the same as" followed by the title of the section before it
SHORT_GRAPHS_TEXT = (
    "==== wires ====\n"
    "cons:function:cntn:V\n"
    "\n"
    "==== builders backward builder: wiring ====\n"
    "inputs: cons:function:cntn:V\n"
    "outputs: cons:function:arvl:V\n"
    "\n"
    "==== builders backward primitive: wiring ====\n"
    "the same as builders backward builder: wiring\n"
)


# the line that ends every message of `text_difference`
RECORD_AGAIN_INSTRUCTION = (
    "After reading the difference, run from packages/bellman the command that writes the "
    "recordings again: python tests/snapshot/record.py --corpus"
)


# the line that ends the message of a changed digest of a parsed term or of a
# printed text
WRITE_AGAIN_AFTER_THE_CHANGE_INSTRUCTION = (
    "After reading the change, run from packages/bellman the command that writes the "
    "recordings and the tables again: python tests/snapshot/record.py --corpus"
)


@pytest.fixture(scope="module")
def table_of_digests():
    """The table that `encoding_digests.json` holds: the digest of the schema
    of encodings, and the digests of the encoding of each stage file."""
    return json.loads(DIGESTS_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def table_of_term_digests():
    """The table that `parsed_term_digests.json` holds: the digest of the
    text of the parsed term of each stage file."""
    return recorded_table(TERM_DIGESTS_FILE)


@pytest.fixture(scope="module")
def table_of_printed_digests():
    """The table that `printed_text_digests.json` holds: the digests of the
    printed text of each stage file of `PRINTED_DIGEST_FILES`."""
    return recorded_table(PRINTED_DIGESTS_FILE)


# every row runs in the default set too: the comparison parses the stage file
# and elaborates nothing
@pytest.mark.parametrize("stage_file", STAGE_FILES, ids=stage_file_id)
def test_the_text_of_the_parsed_term_of_a_stage_file_has_its_recorded_digest(
    parsed_source, table_of_term_digests, stage_file
):
    relative = digest_key(stage_file)
    recorded = table_of_term_digests.get(relative)
    live = digest(term_text(parsed_source(stage_file).term).encode("utf-8"))
    assert live == recorded, term_digest_message(relative, recorded)


# every row runs in the default set too: the reading back parses the stage
# file and elaborates nothing
@pytest.mark.parametrize("stage_file", STAGE_FILES, ids=stage_file_id)
def test_from_json_reads_the_text_of_the_parsed_term_of_a_stage_file_back_to_the_term(
    parsed_source, stage_file
):
    term = parsed_source(stage_file).term
    assert from_json(json.loads(term_text(term))) == term


# the two refused stage files in the default set: the first file of the
# table, and renter_housing.bl, the smallest of the three files refused at a
# grid constructor; the other four files are in the complete set
DEFAULT_REFUSED_FILES = (
    "cagetti-denardi-2006/declaration/stages/old_entrepreneur/old_entrepreneur.bl",
    "housing-renting/declaration/stages/renter_housing/renter_housing.bl",
)


@pytest.mark.parametrize(
    "relative",
    [
        pytest.param(
            relative, marks=() if relative in DEFAULT_REFUSED_FILES else pytest.mark.complete_set
        )
        for relative in REFUSED_STAGE_FILES
    ],
    ids=str,
)
def test_a_refused_stage_file_is_refused_under_the_rule_and_with_the_phrase_that_its_table_records(
    read_only_stage_from_file, relative
):
    rule, phrase = REFUSED_STAGE_FILES[relative]
    # when the package starts to elaborate the stage file, this test fails;
    # then remove the file from `REFUSED_STAGE_FILES` of
    # `snapshot/corpus_cases.py` and run record.py --corpus
    with pytest.raises(ConstructionError) as refused:
        read_only_stage_from_file(APPLICATIONS / relative)
    assert refused.value.rule == rule
    assert phrase in refused.value.message


def test_every_stage_file_has_each_of_its_recordings():
    pairs = [
        (stage_file, recording_path(stage_file, suffix))
        for stage_file in STAGE_FILES
        for suffix in compared_suffixes(stage_file)
    ]
    assert len({path for _, path in pairs}) == len(pairs)
    missing = [(stage_file, path) for stage_file, path in pairs if not path.is_file()]
    assert missing == [], missing_recordings_message(missing)


def test_every_file_in_the_folder_of_the_recordings_is_a_recording_that_a_test_compares():
    # a stage file that no stage folder holds any longer, or a recording that
    # no test compares any longer, leaves behind a file that the message names
    left_over = left_over_files()
    assert left_over == [], (
        f"No test compares these files under tests/snapshot/corpus/: {', '.join(left_over)}.\n"
        f"{DELETE_BY_HAND_INSTRUCTION}"
    )


def test_left_over_files_names_each_visible_file_that_no_test_compares(tmp_path):
    compared = [
        "portfolio-choice/cons.bl.graphs.txt",
        "portfolio-choice/cons.bl.printed.txt",
    ]
    hidden = [
        "portfolio-choice/.DS_Store",
        "portfolio-choice/.ipynb_checkpoints/cons.bl.printed.txt",
    ]
    # the printed texts of a stage file that is no corpus stage file, of the
    # adjuster stage and of a refused stage file; the parsed terms of a
    # refused stage file and of a corpus stage file, of which the table of the
    # parsed terms holds the digest alone; and the printed text of a file that
    # no stage folder holds
    left_over = [
        "durables/disc.bl.printed.txt",
        "fixtures/adjuster_cons_with_egm_lines.bl.printed.txt",
        "housing-owner/housing_choice.bl.ast.json",
        "housing-owner/housing_choice.bl.printed.txt",
        "portfolio-choice/cons.bl.ast.json",
        "portfolio-choice/retired.bl.printed.txt",
    ]
    for name in compared + hidden + left_over:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("", encoding="utf-8")
    assert left_over_files(tmp_path) == left_over


def test_the_table_of_digests_holds_the_stage_files_that_elaborate_and_no_others(
    table_of_digests,
):
    assert sorted(table_of_digests["encodings"]) == sorted(
        digest_key(stage_file) for stage_file in ELABORATED_FILES
    )


@pytest.mark.parametrize("table", list(KEYS_OF_THE_TABLES), ids=lambda table: table.name)
def test_a_table_of_parsed_terms_or_printed_texts_holds_its_stage_files_and_no_others(table):
    assert sorted(recorded_table(table)) == KEYS_OF_THE_TABLES[table], (
        f"The table {table.name} does not hold exactly the stage files that it must hold. Run "
        "from packages/bellman the command that writes the recordings and the tables again: "
        f"{WRITE_RECORDINGS_COMMAND}"
    )


def test_the_table_of_digests_was_recorded_with_the_current_schema(table_of_digests):
    assert table_of_digests["schema_sha256"] == digest(schema_bytes()), (
        "The schema of encodings changed. After reading the change, run from "
        "packages/bellman the command that validates every encoding against the "
        f"schema and records the digests again: {RECORD_DIGESTS_COMMAND}"
    )


def test_the_recordings_writer_writes_the_stored_recordings_of_a_corpus_stage_file(
    tmp_path, table_of_term_digests
):
    # one corpus stage file suffices, since the tables of this file compare
    # every recording of every stage file
    stage_file = ROOT / CORPUS["cons"]
    written = write_corpus_recordings(stage_file, tmp_path)
    assert set(written) == {".ast.json", ".printed.txt", ".graphs.txt"}
    assert all(path.parent == tmp_path / "portfolio-choice" for path in written.values())
    # in a folder other than the folder of the recordings the parsed term is
    # written too; the tests store its digest and no recording of it
    assert (
        digest(written.pop(".ast.json").read_bytes())
        == table_of_term_digests[digest_key(stage_file)]
    )
    assert [
        suffix
        for suffix, path in written.items()
        if path.read_bytes() != recording_path(stage_file, suffix).read_bytes()
    ] == []


def test_the_recordings_writer_writes_in_a_folder_the_texts_whose_digests_the_tables_hold(
    tmp_path, table_of_term_digests, table_of_printed_digests
):
    written = write_corpus_recordings(SMALL_STAGE_FILE, tmp_path)
    assert set(written) == {".ast.json", ".printed.txt"}
    relative = digest_key(SMALL_STAGE_FILE)
    assert digest(written[".ast.json"].read_bytes()) == table_of_term_digests[relative]
    printed = written[".printed.txt"].read_bytes().decode("utf-8")
    assert digests_of_printed_text(printed) == table_of_printed_digests[relative]


def test_the_adjuster_stage_writer_writes_the_printed_text_whose_digests_the_table_holds(
    tmp_path, table_of_printed_digests
):
    written = write_adjuster_cons_printed_text(tmp_path)
    assert written == tmp_path / "fixtures" / "adjuster_cons_with_egm_lines.bl.printed.txt"
    printed = written.read_bytes().decode("utf-8")
    assert digests_of_printed_text(printed) == table_of_printed_digests[ADJUSTER_CONS_KEY]


def test_the_encodings_writer_writes_the_text_whose_digest_the_table_records(tmp_path):
    # one small stage file suffices, since a table of this file compares the
    # digests of every stage file that elaborates
    [written] = write_encodings(tmp_path, [SMALL_STAGE_FILE])
    assert written == tmp_path / "durables" / "disc.bl.stage.json"
    recorded = recorded_digests(digest_key(SMALL_STAGE_FILE))["encoding"]
    # a table holds the first 16 hexadecimal characters of each SHA-256 digest
    assert hashlib.sha256(written.read_bytes()).hexdigest()[:16] == recorded


def test_the_encodings_writer_refuses_a_folder_inside_the_repository():
    with pytest.raises(ValueError, match="lies inside the repository"):
        write_encodings(CORPUS_RECORDINGS, [SMALL_STAGE_FILE])
    assert not (CORPUS_RECORDINGS / "durables" / "disc.bl.stage.json").exists()


def test_a_folder_inside_the_repository_written_with_the_case_of_its_letters_changed_is_refused():
    changed = Path(str(CORPUS_RECORDINGS).swapcase())
    if not changed.exists():
        pytest.skip(
            "The file system distinguishes the case of letters, so the path "
            "written with the case of its letters changed names no folder of the "
            "repository."
        )
    with pytest.raises(ValueError, match="lies inside the repository"):
        folder_outside_the_repository(changed / "encodings")


@pytest.mark.parametrize("stage_file", one_row_by_default(ELABORATED_FILES), ids=stage_file_id)
def test_a_stage_file_has_its_recorded_encoding_digests(read_only_stage_from_file, stage_file):
    relative = digest_key(stage_file)
    recorded, live = (
        recorded_digests(relative),
        encoding_digests(read_only_stage_from_file(stage_file)),
    )
    assert live == recorded, digest_message(relative, recorded, live)


@pytest.mark.parametrize("stage_file", one_row_by_default(CORPUS_STAGE_FILES), ids=stage_file_id)
def test_a_corpus_stage_file_prints_its_recorded_text(stage_file):
    live = read_only_printed_text(stage_file)
    path = recording_path(stage_file, ".printed.txt")
    assert path.is_file(), missing_recordings_message([(stage_file, path)])
    recorded = path.read_bytes().decode("utf-8")
    assert live == recorded, text_difference(recorded, live)


@pytest.mark.parametrize(
    "relative",
    one_row_by_default(list(PRINTED_DIGEST_FILES), default=digest_key(SMALL_STAGE_FILE)),
    ids=str,
)
def test_a_stage_file_outside_the_corpus_stages_prints_a_text_with_its_recorded_digests(
    table_of_printed_digests, relative
):
    recorded = table_of_printed_digests.get(relative)
    live = digests_of_printed_text(read_only_printed_text(PRINTED_DIGEST_FILES[relative]))
    assert live == recorded, printed_digest_message(relative, recorded, live)


@pytest.mark.parametrize("stage_file", one_row_by_default(CORPUS_STAGE_FILES), ids=stage_file_id)
def test_a_stage_file_listed_by_name_gives_the_recorded_text_of_its_graphs(
    read_only_stage_from_file, stage_file
):
    live = graphs_text(read_only_stage_from_file(stage_file))
    path = recording_path(stage_file, GRAPHS_SUFFIX)
    assert path.is_file(), missing_recordings_message([(stage_file, path)])
    recorded = path.read_bytes().decode("utf-8")
    assert live == recorded, text_difference(recorded, live)


def test_digests_of_text_refuses_an_encoding_with_a_top_level_key_named_encoding():
    with pytest.raises(ValueError, match="top-level key named 'encoding'"):
        digests_of_text(json.dumps({"encoding": {}, "name": "cons"}) + "\n")


def test_an_encoding_records_the_package_version_in_two_sections(cons):
    # the message for a new version of the package relies on this
    encoding = cons.encoding()
    assert encoding["package_version"]
    assert encoding["provenance"]["versions"]["package"] == encoding["package_version"]


def test_the_message_for_a_new_package_version_names_its_two_sections_and_ends_with_the_command():
    recorded = digests_of_text(encoding_text_of_version("0.1.7"))
    live = digests_of_text(encoding_text_of_version("0.1.8"))
    assert digest_message("portfolio-choice/cons.bl", recorded, live).splitlines() == [
        "portfolio-choice/cons.bl: the digests of these sections of the encoding differ "
        "from encoding_digests.json: package_version, provenance.",
        "The package's version changed; the encoding records the version in the sections "
        "package_version and provenance.",
        "Where no printed text shows the change, read the differences by running from "
        "packages/bellman python tests/snapshot/record.py --encodings FOLDER at the commit "
        "before the change and at the commit after it, with a new FOLDER outside the "
        "repository each time, and by comparing the two folders.",
        "After reading the differences, run from packages/bellman the command that records "
        "the digests again: python tests/snapshot/validate_encodings.py",
    ]


def test_a_changed_parsed_term_is_named_with_the_commands_that_show_the_change_and_record_again():
    assert term_digest_message("portfolio-choice/cons.bl", "0" * 64).splitlines() == [
        "portfolio-choice/cons.bl: the digest of the text of the parsed term differs from "
        "parsed_term_digests.json.",
        "Where no printed text shows the change, read it by running from packages/bellman "
        "python tests/snapshot/record.py --corpus FOLDER at the commit before the change and at "
        "the commit after it, with a new FOLDER each time, and by comparing the files "
        "<application>/<file>.bl.ast.json of the two folders.",
        WRITE_AGAIN_AFTER_THE_CHANGE_INSTRUCTION,
    ]


def test_a_parsed_term_without_a_recorded_digest_is_named_with_the_command_that_records_it():
    assert term_digest_message("portfolio-choice/cons.bl", None).splitlines() == [
        "portfolio-choice/cons.bl: parsed_term_digests.json records no digest of the parsed term "
        "of this stage file.",
        "After reading the stage file, run from packages/bellman the command that writes the "
        "recordings and the tables again: python tests/snapshot/record.py --corpus",
    ]


@pytest.mark.parametrize(
    "live, lines",
    [
        pytest.param(
            SHORT_PRINTED_TEXT.replace("m = a + c", "m = a + 2*c"),
            [
                "The stage's own text does not differ.",
                'These cards differ: "backward cntn_to_dcsn".',
            ],
            id="a-changed-card",
        ),
        pytest.param(
            SHORT_PRINTED_TEXT.replace("origin: cons.bl", "origin: port.bl").replace(
                "==== stage ====", "==== stage of cons ===="
            ),
            [
                "The stage's own text differs.",
                'These cards of the live text are not in the table: "stage of cons".',
                'These cards of the table are not in the live text: "stage".',
            ],
            id="a-changed-own-text-and-a-renamed-card",
        ),
        pytest.param(
            SHORT_PRINTED_TEXT_WITH_ITS_CARDS_SWAPPED,
            [
                "The stage's own text does not differ.",
                "Only the digest of the whole text differs: the order of the cards changed.",
            ],
            id="two-cards-in-the-other-order",
        ),
    ],
)
def test_a_changed_printed_text_is_named_with_its_changed_parts_and_the_commands_that_show_it(
    live, lines
):
    recorded = digests_of_printed_text(SHORT_PRINTED_TEXT)
    message = printed_digest_message("durables/disc.bl", recorded, digests_of_printed_text(live))
    assert message.splitlines() == [
        "durables/disc.bl: the digests of the printed text differ from printed_text_digests.json.",
        *lines,
        "Read the change by running from packages/bellman python tests/snapshot/record.py "
        "--corpus FOLDER at the commit before the change and at the commit after it, with a new "
        "FOLDER each time, and by comparing the files durables/disc.bl.printed.txt of the two "
        "folders.",
        WRITE_AGAIN_AFTER_THE_CHANGE_INSTRUCTION,
    ]


def test_a_printed_text_without_recorded_digests_is_named_with_the_command_that_records_them():
    assert printed_digest_message("durables/disc.bl", None, {}).splitlines() == [
        "durables/disc.bl: printed_text_digests.json records no digests of the printed text of "
        "this stage file.",
        "After reading its printed text, run from packages/bellman the command that writes the "
        "recordings and the tables again: python tests/snapshot/record.py --corpus",
    ]


def test_the_digests_of_a_printed_text_are_those_of_the_whole_text_its_own_text_and_its_cards():
    texts = [
        SHORT_PRINTED_TEXT,
        "stage cons\norigin: cons.bl",
        "V = u(c) + β*V[>]",
        "c = (β*dV[>])^(-1/ρ)\nm = a + c",
    ]
    whole, own, stage, backward = (
        hashlib.sha256(text.encode("utf-8")).hexdigest()[:16] for text in texts
    )
    assert digests_of_printed_text(SHORT_PRINTED_TEXT) == {
        "text": whole,
        "own text": own,
        "cards": {"stage": stage, "backward cntn_to_dcsn": backward},
    }


def test_the_digests_of_a_printed_text_refuse_two_cards_of_one_title():
    twice = SHORT_PRINTED_TEXT.replace("backward cntn_to_dcsn", "stage")
    with pytest.raises(ValueError, match="two cards titled 'stage'"):
        digests_of_printed_text(twice)


def test_the_message_for_a_missing_recording_names_the_stage_file_the_recording_and_the_command():
    stage_file = ROOT / CORPUS["cons"]
    path = recording_path(stage_file, ".printed.txt")
    assert missing_recordings_message([(stage_file, path)]).splitlines() == [
        "The stage file applications/portfolio-choice/declaration/stages/cons/cons.bl has no "
        "recording packages/bellman/tests/snapshot/corpus/portfolio-choice/cons.bl.printed.txt.",
        "Run from packages/bellman the command that writes the recordings: "
        "python tests/snapshot/record.py --corpus",
    ]


@pytest.mark.parametrize(
    "recorded, live, expected",
    [
        pytest.param(
            SHORT_PRINTED_TEXT,
            SHORT_PRINTED_TEXT.replace("m = a + c", "m = a + 2*c"),
            [
                'The texts differ at line 9, in the section "backward cntn_to_dcsn".',
                "recorded: 'm = a + c'",
                "live:     'm = a + 2*c'",
                RECORD_AGAIN_INSTRUCTION,
            ],
            id="a-line-changed-inside-a-section",
        ),
        pytest.param(
            SHORT_PRINTED_TEXT,
            SHORT_PRINTED_TEXT.replace("origin: cons.bl", "origin: port.bl"),
            [
                "The texts differ at line 2, in the stage's own text.",
                "recorded: 'origin: cons.bl'",
                "live:     'origin: port.bl'",
                RECORD_AGAIN_INSTRUCTION,
            ],
            id="a-line-changed-before-the-first-section",
        ),
        # the recorded text writes its last section as "the same as" the
        # section before it; the live text writes that section out, and its
        # second line differs from the second line of the section before it,
        # so the message names line 9, the line "the same as" of the recorded
        # text
        pytest.param(
            SHORT_GRAPHS_TEXT,
            SHORT_GRAPHS_TEXT.replace(
                "the same as builders backward builder: wiring",
                "inputs: cons:function:cntn:V\noutputs: cons:function:dcsn:V",
            ),
            [
                'The texts differ at line 9, in the section "builders backward primitive: '
                'wiring".',
                "recorded: 'outputs: cons:function:arvl:V'",
                "live:     'outputs: cons:function:dcsn:V'",
                RECORD_AGAIN_INSTRUCTION,
            ],
            id="a-section-once-the-same-as-another-and-now-changed",
        ),
    ],
)
def test_the_text_difference_names_the_number_and_the_section_of_the_first_changed_line(
    recorded, live, expected
):
    assert text_difference(recorded, live).splitlines() == expected


def test_the_text_difference_says_which_text_has_more_lines():
    live = SHORT_PRINTED_TEXT + "a = m - c\n"
    assert text_difference(SHORT_PRINTED_TEXT, live).splitlines() == [
        "The live text has 1 more line than the recorded text, from line 10, "
        'in the section "backward cntn_to_dcsn".',
        "live:     'a = m - c'",
        RECORD_AGAIN_INSTRUCTION,
    ]


def test_the_text_difference_says_which_text_ends_with_a_newline():
    shorter = SHORT_PRINTED_TEXT.removesuffix("\n")
    assert text_difference(SHORT_PRINTED_TEXT, shorter).splitlines() == [
        "The texts differ only at their end: the recorded text ends "
        "with a newline and the other does not.",
        RECORD_AGAIN_INSTRUCTION,
    ]
