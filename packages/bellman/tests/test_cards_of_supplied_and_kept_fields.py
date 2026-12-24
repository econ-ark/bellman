"""Cards, kernels and signatures of variables that a stage takes in or keeps:
a variable declared on a product set, a variable that depends on some states
of its perch, a value kept on a kept state, a bare name beside the same name
written with a mark, a constant whose value is a function, and a block that
keeps every output."""

import pytest
from stage_texts import CONSUMPTION, FUNCTION_VALUE, SECOND_VARIABLE, VARIABLE_KNOWN_AT_ARRIVAL

from bellman.stage import elaborate_text

_PAIR = """\
@stage: pair
y : ℝ
y ~ N(0, 1)
[id=arvl_to_dcsn, (k : ℝ, y) : !arvl -> (m : ℝ) : !dcsn] {
    m = k + y
}
[id=dcsn_to_cntn, (m) : !dcsn -> (a : ℝ) : !cntn] {
    a = m
}
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu, L[>] : ℝ × ℝ @ !vlu) : !cntn
    -> (V : ℝ @ !vlu, L : ℝ × ℝ @ !vlu) : !dcsn] {
    V = V[>] + m
    L = L[>]
}
[id=dcsn_to_arvl, (V, L) : !dcsn -> (V[<] : ℝ @ !vlu, L[<] : ARRIVAL @ !vlu) : !arvl] {
    V[<] = E_{y}(V)
    L[<] = LINE
}
"""

_SHOCK = "@stage: consumption\ny : ℝ\ny ~ N(0, 1)"

# a value kept by the backward block on a state kept by the forward block
_KEPT_ON_A_KEPT_STATE = (
    CONSUMPTION.replace("@stage: consumption", _SHOCK)
    .replace("(k : ℝ) : !arvl -> (m : ℝ)", "(k : ℝ, z : ℝ, y) : !arvl -> (m : ℝ, z)")
    .replace("m = k + 1", "m = k + y")
    .replace("(m, c : ℝ₊ @ !ctrl)", "(m, z, c : ℝ₊ @ !ctrl)")
    .replace("(W : ℝ @ !vlu) : !dcsn", "(W : ℝ @ !vlu, B : ℝ @ !vlu) : !dcsn")
    .replace("W = c + W[>]/2", "W = c + W[>]/2\n    B = z*z")
    .replace("(W) : !dcsn -> (W[<] : ℝ @ !vlu)", "(W, B) : !dcsn -> (W[<] : ℝ @ !vlu, B)")
    .replace("W[<] = W", "W[<] = E_{y}(W)")
)

_EVERY_OUTPUT_KEPT = """\
@stage: pass
Z := {1, 2}
[id=arvl_to_dcsn, (z : Z, a : ℝ) : !arvl -> (z, a) : !dcsn] {}
[id=dcsn_to_cntn, (z, a) : !dcsn -> (z, a) : !cntn] {
}
[id=cntn_to_dcsn, (V[>] : ℝ @ !vlu) : !cntn -> (V : ℝ @ !vlu) : !dcsn] {
    V = V[>]
}
[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl] {
    V[<] = V
}
"""


def _pair(line, arrival):
    """The stage whose variable `L` is declared on ℝ × ℝ, with the arrival
    line `L[<] = line` and the arrival set `arrival` of L."""
    return elaborate_text(_PAIR.replace("LINE", line).replace("ARRIVAL", arrival), "pair.bl")


@pytest.mark.parametrize(
    ("line", "printed", "value"),
    (
        ("E_{y}(max(L))", "sup_{r ∈ {𝐿∼(𝑔≺(k, y))[1], 𝐿∼(𝑔≺(k, y))[2]}} [r]", 5.0),
        ("E_{y}(min(L))", "−sup_{r ∈ {−𝐿∼(𝑔≺(k, y))[1], −𝐿∼(𝑔≺(k, y))[2]}} [r]", 1.0),
    ),
    ids=("max", "min"),
)
def test_an_extremum_of_a_variable_on_a_product_set_reads_its_coordinates(line, printed, value):
    builder = _pair(line, "ℝ").builder["dcsn", "arvl"]
    assert printed in str(builder.math)
    piece = builder.kernels()["2:Aggregation:1"]
    assert piece.arguments == ("L∼", "k", "y")
    assert piece.func((1.0, 5.0), 0.0, 0.0) == value


@pytest.mark.parametrize(
    ("line", "arrival"),
    (
        ("E_{y}(L[1])", "ℝ"),
        ("E_{y}(L)", "ℝ × ℝ"),
        ("(E_{y}(L[1]), E_{y}(L[2]))", "ℝ × ℝ"),
    ),
    ids=("one coordinate", "the variable", "each coordinate"),
)
def test_kernels_answer_for_an_expectation_of_a_variable_on_a_product_set(line, arrival):
    record = _pair(line, arrival).builder["dcsn", "arvl"].kernels()
    sets = dict(record.sets)
    assert sets["k"] == sets["y"] == "ℝ"
    assert {piece.kind for piece in record.pieces} >= {"Pullback", "Expectation", "Aggregation"}


@pytest.mark.parametrize(
    "text", (VARIABLE_KNOWN_AT_ARRIVAL, _KEPT_ON_A_KEPT_STATE), ids=("sent back by a line", "kept")
)
def test_a_variable_on_one_state_of_two_is_written_at_that_state(text):
    card = str(elaborate_text(text, "consumption.bl").builder["dcsn", "arvl"].math)
    assert "UNRESOLVED" not in card
    assert "𝐵≺ = 𝐵∼(z)" in card


def test_a_card_reads_a_bare_name_as_the_variable_listed_bare():
    text = SECOND_VARIABLE.replace("W = c + W[>]/2", "W = c + W[>]/2\n    B = W + 1")
    builder = elaborate_text(text, "consumption.bl").builder["cntn", "dcsn"]
    assert "𝐵∼(m) = 𝑊∼(m) + 1" in str(builder.math)
    (piece,) = (piece for piece in builder.kernels().pieces if piece.kind == "Aggregation")
    values = {"W≻": 4, "m": 0, "c": 1}
    written = dict(zip(piece.outputs, piece.func(*(values[name] for name in piece.arguments))))
    assert written == {"W∼": 3, "B∼": 4}


def test_the_initial_diagram_classifies_a_constant_whose_value_is_a_function():
    stage = elaborate_text(FUNCTION_VALUE, "consumption.bl")
    carriers = {wire.name: wire.type for wire in stage.initial.backward.signature().inputs}
    # a set of functions and a set of numbers hold no common member
    assert (carriers["W≻"], carriers["f≻"]) == ("{W≻}", "{f≻}")


def test_a_block_that_keeps_every_output_has_an_empty_body():
    stage = elaborate_text(_EVERY_OUTPUT_KEPT, "pass.bl")
    # each state has one name at the two perches of a block, so each carries
    # the mark of its perch
    for key, written in ((("arvl", "dcsn"), ("z∼", "a∼")), (("dcsn", "cntn"), ("z≻", "a≻"))):
        record = stage.builder[key].kernels()
        (piece,) = (piece for piece in record.pieces if piece.kind == "Pushforward")
        assert piece.outputs == written
        assert tuple(piece.func(2, 3.5)) == (2, 3.5)
