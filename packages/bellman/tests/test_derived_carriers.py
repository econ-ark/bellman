"""The result set of the value aggregation at a policy: the set declared for
the value variable at the decision perch whose equation the objective of the
argmax matches."""

from pathlib import Path

from bellman.stage import elaborate_text
from bellman.syntax.source import to_source

APPLICATION = Path(__file__).resolve().parents[3] / "applications/life-cycle/declaration/stages"


def stage_text(name):
    """The text of the life-cycle stage file `name` and its path."""
    path = APPLICATION / name / f"{name}.bl"
    return path.read_text(encoding="utf-8"), str(path)


def test_policy_objective_takes_the_result_set_of_the_matched_value_variable():
    text, path = stage_text("consumption")
    text = (
        text.replace("V : ℝ @ !vlu, age :", "B : ℝ @ !vlu, V : (-inf, 0] @ !vlu, age :")
        .replace(
            "    V   = 𝑢(c) + β*V[>]",
            "    B = c\n    candidate = 𝑢(c) + β*V[>]\n    V   = candidate",
        )
        .replace("(V, age) : !dcsn", "(V, B, age) : !dcsn")
        .replace("V[<] = V ", "V[<] = V + B ")
        .replace("    c = argmax_{", "    continued = β*V[>]\n    c = argmax_{")
        .replace("𝑢(cp) + β*V[>]", "𝑢(cp) + continued")
    )
    stage = elaborate_text(text, path)
    (aggregate,) = stage.definitions["consumption:G:policy"].math.denoted
    assert to_source(aggregate.mathematical_type.carrier.codomain) == "(-inf, 0]"
