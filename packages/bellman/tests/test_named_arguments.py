"""Arguments that a call gives by name: the lowering writes such a call by
position (`syntax/named_arguments.py`) and refuses a name that does not fit
the callee, with the text to write."""

import pytest
from lark.exceptions import UnexpectedInput

from bellman.refusal_examples import TWO_NODES
from bellman.refusals import ConstructionError
from bellman.stage import elaborate_stage
from bellman.stage.binding_verbs import calibrate
from bellman.syntax.lower import parse_with_spans, to_json

# the head of the stage file whose last line is a case's: `P` and `Y` stand for
# a chain's matrix and points, and `f` is a function the file defines
HEAD = "@stage: t\n\nP : ℝ\nY : ℝ\nf(x : ℝ, w : ℝ) := x + 2*w\n"


def lowered(line):
    """The canonical encoding of the term of `HEAD` followed by `line`."""
    return to_json(parse_with_spans(f"{HEAD}{line}\n").term)


@pytest.mark.parametrize(
    ("by_name", "by_position"),
    [
        ("y ~ LogNormal(μ=0, σ=0.1)", "y ~ LogNormal(0, 0.1)"),
        ("y ~ LogNormal(σ=0.1, μ=0)", "y ~ LogNormal(0, 0.1)"),
        ("y ~ TruncatedNormal(0, 1, l=-3, u=3)", "y ~ TruncatedNormal(0, 1, -3, 3)"),
        ("y ~ MarkovChain(Π=P, points=Y)", "y ~ MarkovChain(P, Y)"),
        ("q := f(w=1, x=2)", "q := f(2, 1)"),
        (
            "y ~ Mixture((0.5, LogNormal(σ=0.1, μ=0)), (0.5, 1))",
            "y ~ Mixture((0.5, LogNormal(0, 0.1)), (0.5, 1))",
        ),
    ],
)
def test_a_call_that_gives_arguments_by_name_lowers_to_the_call_by_position(by_name, by_position):
    assert lowered(by_name) == lowered(by_position)


@pytest.mark.parametrize(
    ("line", "said"),
    [
        ("y ~ LogNormal(μ=0, s=0.1)", "names `s`, which is no argument of `LogNormal`"),
        ("y ~ LogNormal(0, μ=0)", "gives `μ` twice"),
        ("y ~ TruncatedNormal(μ=0, σ=1, l=-3)", "leaves out `u`"),
        ("y ~ MarkovChain(Π=P, z_pre=Y)", "leaves out `points`"),
        ("y ~ Mixture(a=(0.5, 0), b=(0.5, 1))", "`Mixture` takes its arguments by position only"),
        ("q := exp(x=1)", "`exp` takes its arguments by position only"),
    ],
)
def test_a_named_argument_that_does_not_fit_the_callee_is_refused_under_syntax(line, said):
    with pytest.raises(ConstructionError) as refusal:
        lowered(line)
    assert refusal.value.rule == "syntax" and said in str(refusal.value)


def test_an_argument_by_position_after_one_by_name_is_refused_by_the_parser():
    with pytest.raises(UnexpectedInput):
        lowered("y ~ LogNormal(μ=0, 0.1)")


def test_a_stage_whose_shock_is_written_by_name_is_elaborated_and_parameterized():
    text = TWO_NODES.replace("y ~ N(0,1)\n", "y ~ LogNormal(σ=0.1, μ=0)\n", 1)
    assert text != TWO_NODES
    supplied = {"calibration": {}, "settings": {}, "methods": {}}
    stage = elaborate_stage({"stage": {"text": text, "origin": "named"}, **supplied})
    assert calibrate(stage, {"β": 0.96, "R": 1.03}) is not None
