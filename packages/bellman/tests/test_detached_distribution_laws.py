"""A partial distribution keeps the supplied data needed for later
evaluation."""

import numpy as np
import pytest
from stage_builders import detached
from stage_texts import LAW_CASES

from bellman.distributions.families import numeric_value, specialize_distribution
from bellman.fold.conditions import numerical_law
from bellman.refusals import ConstructionError
from bellman.stage import elaborate_text
from bellman.syntax.source import to_source


# `changed` is the key of the last entry of the table, or -1 for an array; the
# test changes that entry once the law is detached
@pytest.mark.parametrize(
    ("domain", "distribution", "values", "key", "changed", "first_key"),
    [
        (
            "{low, high}",
            "Categorical((0.5, 0.5))",
            {"low": 2.0, "high": 7.0},
            "high",
            "high",
            "low",
        ),
        ("{low, high}", "Categorical((0.5, 0.5))", np.array([2.0, 7.0]), "high", -1, "low"),
        ("{1, 3}", "Bernoulli(0.5)", {1: 2.0, 3: 7.0}, 3, 3, 1),
        ("{1, 3}", "Bernoulli(0.5)", np.array([2.0, 7.0]), 3, -1, 1),
    ],
    ids=("label-mapping", "label-array", "integer-mapping", "integer-array"),
)
def test_detached_law_keeps_a_snapshot_of_its_table(
    domain, distribution, values, key, changed, first_key
):
    owner = detached(
        f"Key := {domain}\nF := Key → ℝ\nz : Key\nz ~ {distribution}\n"
        "y : ℝ\ny(_tab) ~ N(_tab[z], 1)",
        values,
    )
    assert owner.bindings

    values[changed] = 42.0
    concrete = specialize_distribution(owner, {"z": key})
    assert numeric_value(concrete.term.args[0], {}) == 7.0
    assert concrete.bindings == ()
    assert numeric_value(specialize_distribution(owner, {"z": first_key}).term.args[0], {}) == 2.0
    assert to_source(owner.term) == "N(_tab[z], 1)"


@pytest.mark.parametrize("coordinate", ("z", "k"), ids=("the given shock z", "the state k"))
def test_detached_law_uses_callable_after_its_argument_is_supplied(coordinate):
    calls = []

    def variance(z):
        calls.append(z)
        return 2.0 + z

    owner = detached(
        f"F := ℝ → ℝ\nz : ℝ\nz ~ N(0, 1)\ny : ℝ\ny(_tab) ~ N(0, _tab({coordinate}))",
        variance,
    )
    assert owner.bindings

    assert calls == []
    assert owner.bindings[0][1] is variance
    assert numeric_value(specialize_distribution(owner, {coordinate: 3.0}).term.args[1], {}) == 5.0
    with pytest.raises(ConstructionError, match="negative") as refusal:
        specialize_distribution(owner, {coordinate: -3.0})
    assert refusal.value.rule == "distribution-domain"
    assert calls == [3.0, -3.0]


def test_detached_table_domain_keeps_calibrated_bounds():
    owner = detached(
        "J : ℕ\nKeys := {1, …, J}\nF := Keys → ℝ\nZ := {1, 3}\n"
        "z : Z\nz ~ Bernoulli(0.5)\ny : ℝ\ny(_tab) ~ N(_tab[z], 1)",
        [2.0, 5.0, 7.0],
        calibration={"J": 3},
    )
    concrete = specialize_distribution(owner, {"z": 3})
    assert numeric_value(concrete.term.args[0], {}) == 7.0


def test_detached_law_inlines_called_functions_and_their_calibration():
    owner = detached(
        "F := ℝ\nβ : ℝ\ng(x : ℝ) := 2*x + β\nf(x : ℝ) := g(x) + 1\nh := f\n"
        "z : ℝ\nz ~ N(0, 1)\ny : ℝ\ny(_tab) ~ N(h(z) + _tab, 1)",
        4.0,
        calibration={"β": 3.0},
    )
    assert owner.bindings == ()
    for z, expected in ((1.0, 10.0), (3.0, 14.0)):
        concrete = specialize_distribution(owner, {"z": z})
        assert numeric_value(concrete.term.args[0], {}) == expected


def test_detached_nested_table_keeps_a_supplied_label_key():
    laws = (
        "Region := {north, south}\nKeys := {1, 3}\nF := Region × Keys → ℝ\n"
        "z : Keys\nz ~ Bernoulli(0.5)\ny : ℝ\ny(_tab, _region) ~ N(_tab[_region][z], 1)"
    )
    text = (
        LAW_CASES.replace("@stage: law_cases", "@stage: law_cases\n" + laws)
        .replace("(k : ℝ, z, y, tab)", "(k : ℝ, z, y, tab, region)")
        .replace("y(tab)", "y(tab, region)")
        .replace(
            "tab : F @ !vlu @ !cnst, c",
            "tab : F @ !vlu @ !cnst, region : Region @ !vlu @ !cnst, c",
        )
    )
    stage = elaborate_text(text, "law_cases.bl")
    supplied = {
        stage.cntn["W"].func: lambda a: a,
        stage.cntn["tab"].func: [[2.0, 7.0], [11.0, 17.0]],
        stage.cntn["region"].func: "south",
    }
    stage.check_inputs(supplied)
    law = numerical_law(
        stage, builder="dcsn_to_arvl", integrated=("y",), given=("z",), inputs=supplied
    )
    owner = specialize_distribution(law.declarations[0], {"z": 3})
    assert numeric_value(owner.term.args[0], {}) == 17.0
