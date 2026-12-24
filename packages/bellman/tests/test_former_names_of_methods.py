"""The former names of the methods of a builder: the row that each reads, the
stage that an entry under a former name gives, and the warning of its
binding."""

import warnings

import pytest
from application_files import CONS_PORT
from stage_builders import differing_graph_triples, methodized_by

from bellman.stage import elaborate_stage, load_stage, method_types

# a stage, a builder of it, a former name of a method that the builder admits
# and the name that replaced it
FORMER_ENTRIES = pytest.mark.parametrize(
    "stage_name, builder, former, revised",
    [
        ("cons", "cntn_to_dcsn", "!vfi", "!valuemax"),
        ("tenure", "policy", "!max", "!argmax"),
        ("tenure", "policy", "!discrete_choice", "!argmax"),
        ("cons", "policy", "!time_iteration", "!euler_root"),
        ("cons", "arvl_to_dcsn", "!histogram", "!transition_matrix"),
    ],
    ids=("vfi", "max", "discrete-choice", "time-iteration", "histogram"),
)


@pytest.mark.parametrize(
    "former, revised",
    [
        ("!vfi", "!valuemax"),
        ("!max", "!argmax"),
        ("!discrete_choice", "!argmax"),
        ("!time_iteration", "!euler-root"),
        ("!histogram", "!transition-matrix"),
    ],
    ids=("vfi", "max", "discrete-choice", "time-iteration", "histogram"),
)
def test_a_former_name_reads_the_row_of_its_revised_name_and_is_no_row_itself(former, revised):
    assert method_types[former] is method_types[revised]
    assert former not in tuple(method_types)


@FORMER_ENTRIES
def test_an_entry_under_a_former_name_keeps_its_word_and_gives_the_graphs_of_the_revised_name(
    request, stage_name, builder, former, revised
):
    stage = request.getfixturevalue(stage_name)
    with pytest.warns(FutureWarning):
        former_name_stage = methodized_by(stage, f"{builder}.method : {former}")
    revised_name_stage = methodized_by(stage, f"{builder}.method : {revised}")
    assert str(former_name_stage.methods[builder]) == former
    assert str(revised_name_stage.methods[builder]) == revised
    assert differing_graph_triples(former_name_stage, revised_name_stage) == []


@FORMER_ENTRIES
def test_an_entry_under_a_former_name_binds_with_one_warning_that_names_the_revised_name(
    request, stage_name, builder, former, revised
):
    stage = request.getfixturevalue(stage_name)
    with pytest.warns(FutureWarning) as warned:
        methodized_by(stage, f"{builder}.method : {former}")
    (warning,) = warned
    text = str(warning.message)
    assert (
        f"stage {stage.name!r}, task {builder!r}: the method `{former}` is a former name" in text
    )
    assert f"write `{revised}`" in text
    assert f"(address '{builder}.method')" in text.split("entry: ")[1]
    assert f"write: `{builder}.method : {revised}`" in text


def test_the_warning_of_a_former_name_stands_at_the_line_of_the_call_outside_the_package(cons):
    with pytest.warns(FutureWarning) as warned:
        methodized_by(cons, "cntn_to_dcsn.method : !vfi")
    (warning,) = warned
    assert warning.filename.endswith("stage_builders.py")


def test_an_entry_under_a_revised_name_and_a_read_of_a_stage_warn_of_nothing(cons):
    with pytest.warns(FutureWarning):
        former_name_stage = methodized_by(cons, "cntn_to_dcsn.method : !vfi")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        methodized_by(cons, "cntn_to_dcsn.method : !valuemax")
        assert str(former_name_stage.methods["cntn_to_dcsn"]) == "!vfi"
        assert former_name_stage.obligations()


def test_the_factory_warns_of_a_former_name_where_it_constructs_the_stage():
    record = load_stage(
        str(CONS_PORT / "stages/cons/cons.bl"),
        [{"text": "@methods: cons\ncntn_to_dcsn.method : !vfi\n", "origin": "methods.bl"}],
    )
    with pytest.warns(FutureWarning, match="the method `!vfi` is a former name"):
        elaborate_stage(record)
