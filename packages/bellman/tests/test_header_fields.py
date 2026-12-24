"""The variable each listing of a block header names, read from a stage text
without the construction of the stage (`bellman.stage.header_fields`)."""

from pathlib import Path

import pytest

from bellman.refusals import ConstructionError
from bellman.stage import elaborate_text, header_fields, header_of, source_spans

_STAGES = Path(__file__).resolve().parents[3] / "applications/life-cycle/declaration/stages"


def _read(key):
    """The text of the life-cycle stage file `key` and the origin recorded
    for it."""
    origin = f"applications/life-cycle/declaration/stages/{key}/{key}.bl"
    return (_STAGES / key / f"{key}.bl").read_text(encoding="utf-8"), origin


def test_a_constant_listed_by_a_forward_block_stands_at_the_continuation_perch():
    variables = header_fields(*_read("consumption"))
    held = {
        address: (str(variable.identity), variable.role) for address, variable in variables.items()
    }
    # the backward block `cntn_to_dcsn` takes the constant `age_next` in at the
    # continuation perch
    assert held["arvl_to_dcsn.in.age_next"] == ("consumption:cntn:age_next", "value")
    assert held["cntn_to_dcsn.in.age_next"] == ("consumption:cntn:age_next", "value")
    assert held["arvl_to_dcsn.in.z_3"] == ("consumption:arvl:z_3", "state")
    assert held["dcsn_to_cntn.in.c"] == ("consumption:dcsn:c", "control")
    assert held["cntn_to_dcsn.in.V[>]"] == ("consumption:cntn:V", "value")
    assert held["dcsn_to_arvl.out.V[<]"] == ("consumption:arvl:V", "value")


@pytest.mark.parametrize("key", ("consumption", "draw", "mortality"))
def test_the_listings_are_those_of_the_span_table_and_the_variables_those_of_the_stage(key):
    text, origin = _read(key)
    variables = header_fields(text, origin)
    spans = source_spans(text, origin)
    listed = [address for address in spans if address.rpartition(".")[0].endswith((".in", ".out"))]
    assert list(variables) == listed
    stage = elaborate_text(text, origin)
    for direction in ("forward", "backward"):
        graph = getattr(stage.initial, direction)
        for name in graph.list().names:
            inputs, outputs = header_of(graph[name].box)
            for side, sorts in (("in", inputs), ("out", outputs)):
                read = [
                    variable.identity
                    for address, variable in variables.items()
                    if address.split(".")[0] == name and address.split(".")[-2] == side
                ]
                assert read == [sort.identity for sort in sorts], (name, side)


def test_a_text_whose_construction_is_refused_in_a_line_still_answers_its_headers():
    text, origin = _read("draw")
    refused = text.replace("a_d = a_2", "a_d = a_2 + nothing_declares_this")
    with pytest.raises(ConstructionError):
        elaborate_text(refused, origin)
    assert {a: (str(f.identity), f.role) for a, f in header_fields(refused, origin).items()} == {
        a: (str(f.identity), f.role) for a, f in header_fields(text, origin).items()
    }


def test_a_header_that_places_no_perch_is_refused_as_the_construction_refuses_it():
    text, origin = _read("draw")
    unplaced = text.replace("(z_3 : Z, a_3 : Xa) : !cntn", "(z_3 : Z, a_3 : Xa)")
    assert unplaced != text
    with pytest.raises(ConstructionError) as native:
        header_fields(unplaced, origin)
    with pytest.raises(ConstructionError) as constructed:
        elaborate_text(unplaced, origin)
    assert native.value.rule == constructed.value.rule == "field-perch"
