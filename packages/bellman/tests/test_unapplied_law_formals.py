"""Shock law arguments have scope before a forward edge supplies them."""

from stage_texts import CONSUMPTION

from bellman.fold.conditions import numerical_law
from bellman.stage import elaborate_text
from bellman.syntax.source import to_source

LAW = "y : ℝ\ny(_mu) ~ N(_mu, 1)"


def _law_card(stage):
    """The card of the one shock law that `stage` declares."""
    (definition,) = (d for d in stage.definitions.values() if d.kind == "distribution")
    return stage.definitions[definition.identity].math


def test_unapplied_law_binds_its_formal_with_an_unresolved_domain():
    stage = elaborate_text(f"@stage: example\n{LAW}\n", "unapplied_law.bl")
    card = _law_card(stage)
    assert "_mu ↦ N(_mu, 1)" in str(card)
    assert "UNRESOLVED[_mu; argument set]" in str(card.denoted[0].mathematical_type)
    refusal = numerical_law(stage, builder="cntn_to_dcsn", integrated=("y",))
    assert refusal.diagnostic["rule"] == "law-requirement"
    assert "requires the arguments _mu" in refusal.reason


def test_applied_law_uses_the_supplied_constant_domain_and_value():
    text = (
        CONSUMPTION.replace("@stage: consumption", f"@stage: consumption\n{LAW}")
        .replace("(m, c : ℝ₊ @ !ctrl)", "(m, c : ℝ₊ @ !ctrl, y, location[>])")
        .replace("a = m - c", "a = m - c + y(location[>])")
        .replace(
            "(W[>] : ℝ @ !vlu, c)",
            "(W[>] : ℝ @ !vlu, location[>] : ℝ₊ @ !vlu @ !cnst, c)",
        )
        .replace("W = c + W[>]/2", "W = c + E_{y}(W[>])/2")
        .replace("cp + W[>]/2", "cp + E_{y}(W[>])/2")
    )
    stage = elaborate_text(text, "applied_law.bl")
    assert str(_law_card(stage).denoted[0].mathematical_type) == "ℝ₊ → probability measure on ℝ"
    builder = stage.builder["dcsn", "cntn"]
    missing = builder.kernels().laws["ShockDraw:y"]
    assert missing.diagnostic["rule"] == "law-requirement"
    assert "requires continuation inputs location[>]" in missing.reason
    for location in (1, 2):
        supplied = {stage.cntn["W"].func: lambda a: a, stage.cntn["location"].func: location}
        laws = builder.kernels(inputs=supplied).laws
        (declaration,) = laws["ShockDraw:y"].declarations
        assert to_source(declaration.term) == f"N({location}, 1)"
