"""Table indices in shock laws are checked at their formal arguments."""

import pytest
from stage_texts import CONSUMPTION

from bellman.refusals import ConstructionError
from bellman.stage import elaborate_text
from bellman.stage.binding_verbs import configure, methodize
from bellman.syntax.source import to_source

LAW = "t : {1, 2} → ℝ\ny : ℝ\ny(_index) ~ N(t[_index], 1)"


def test_unapplied_law_keeps_its_required_index_membership():
    stage = elaborate_text(f"@stage: probe\n{LAW}\n", "unapplied_table_law.bl")
    (law,) = (item for item in stage.definitions.values() if item.kind == "distribution")
    card = stage.definitions[law.identity].math
    assert "_index ↦ N(t[_index], 1)" in str(card)
    assert "UNRESOLVED[_index; argument set]" in str(card.denoted[0].mathematical_type)
    assert "_index ∈ {1, 2}" in str(card)
    (membership,) = (item for item in stage.obligations() if item.condition == "set-inclusion")
    assert membership.status == "required"
    assert membership.predicate.subject.symbol.name.owner == law.identity


def _applied_law_text(index_set):
    """`CONSUMPTION` whose block `dcsn_to_cntn` adds y(date[>]) to the savings,
    date[>] a constant of the set `index_set` supplied at the continuation."""
    return (
        CONSUMPTION.replace("@stage: consumption", f"@stage: consumption\n{LAW}")
        .replace("(m, c : ℝ₊ @ !ctrl)", "(m, c : ℝ₊ @ !ctrl, y, date[>])")
        .replace("a = m - c", "a = m - c + y(date[>])")
        .replace(
            "(W[>] : ℝ @ !vlu, c)",
            f"(W[>] : ℝ @ !vlu, date[>] : {index_set} @ !vlu @ !cnst, c)",
        )
        .replace("W = c + W[>]/2", "W = c + E_{y}(W[>])/2")
        .replace("cp + W[>]/2", "cp + E_{y}(W[>])/2")
    )


def test_applied_distribution_refuses_a_supplied_variable_outside_the_keys_of_the_table():
    text = _applied_law_text("{3, 4}")
    with pytest.raises(ConstructionError, match=r"supplied by 'date'.*not within") as refusal:
        elaborate_text(text, "applied_table_law.bl")
    assert refusal.value.rule == "family-selection"


def test_applied_distribution_reads_the_entry_of_the_table_at_the_supplied_variable():
    text = _applied_law_text("{1, 2}")
    stage = configure(
        methodize(elaborate_text(text, "applied_table_law.bl"), {}).bind({"t": [5, 6]}), {}
    )
    builder = stage.builder["dcsn", "cntn"]
    for date, mean in ((1, 5), (2, 6)):
        supplied = {stage.cntn["W"].func: lambda a: a, stage.cntn["date"].func: date}
        laws = builder.kernels(inputs=supplied).laws
        (declaration,) = laws["ShockDraw:y"].declarations
        assert to_source(declaration.term) == f"N({mean}, 1)"
