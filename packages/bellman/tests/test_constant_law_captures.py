"""Constants read by a law of motion remain inputs of its pullbacks."""

from pathlib import Path
from unicodedata import normalize

import pytest
from stage_texts import CONSUMPTION
from two_sets import ASSEMBLED_DURABLES_GROUP

from bellman.graphs.initial_diagrams import GRAINS
from bellman.stage import elaborate_stage, elaborate_text, load_stage
from bellman.stage.grains import graph_of
from bellman.trellis import assemble_trellis

_APPLICATIONS = Path(__file__).resolve().parents[3] / "applications"


def _stage(application, period, key):
    """The stage `key` of the period `period` of the trellis that the recipe
    `spec.yml` of the application `application` assembles."""
    recipe = _APPLICATIONS / application / "declaration"
    return assemble_trellis(recipe, "spec.yml")["periods"][period]["stages"][key]


def _fields(signature):
    """The fields of the inputs of `signature`, in their order."""
    return tuple(wire.identity.field for wire in signature.inputs)


def _declared(application, key):
    """The stage `key` of the application `application` as its stage file
    alone declares it."""
    path = _APPLICATIONS / application / "declaration/stages" / key / f"{key}.bl"
    return elaborate_stage(load_stage(path))


def _zero(*coordinates):
    """A continuation value that is zero at every point."""
    return 0.0


def _kernel_values(piece, values):
    """The outputs, by name, of the kernel `piece` evaluated at its arguments,
    which `values` gives by name."""
    return dict(
        zip(piece.outputs, piece.func(*(values[name] for name in piece.arguments)), strict=True)
    )


@pytest.fixture(scope="module")
def durables_tenure(assembled_durables_trellis):
    """The stage tenure of the first period of the durables application, which
    the tests read and do not bind."""
    return assembled_durables_trellis["periods"][0]["stages"]["tenure"]


@pytest.fixture(scope="module")
def durables_tenure_declared():
    """The stage tenure of the durables application as its stage file alone
    declares it."""
    return _declared("durables", "tenure")


def _tenure_inputs(stage):
    """The continuation values and the incoming ages that the tenure stage
    `stage` reads, under their function readings."""
    values = {"V_kp": _zero, "V_adj": _zero, "age_kp": 61, "age_adj": 62}
    return {stage.cntn[name].func: value for name, value in values.items()}


@pytest.mark.xdist_group(ASSEMBLED_DURABLES_GROUP)
def test_durables_sections_and_policy_use_their_incoming_ages(
    durables_tenure, durables_tenure_declared
):
    for builders in (durables_tenure_declared.builder, durables_tenure.builder):
        policy = builders.policy
        assert _fields(policy.signature()) == ("V_kp", "V_adj", "age_kp", "age_adj")
        kernels = policy.kernels(inputs=_tenure_inputs(builders.version))
        assert tuple(normalize("NFKC", name) for name in kernels.inputs) == (
            "V_kp≻",
            "V_adj≻",
            "age_kp≻",
            "age_adj≻",
        )
        for grain in GRAINS:
            graph = graph_of(builders.version, "builders", "backward", grain)
            names = [wire.identity.field for wire in graph.dom.inside]
            assert names.count("age_kp") == names.count("age_adj") == 1
        for label, suffix in (("keep", "kp"), ("adjust", "adj")):
            pullback = policy.primitives[f"Pullback:{label}"]
            assert _fields(pullback.signature()) == (f"V_{suffix}", f"age_{suffix}")
            assert pullback.kernel.section.arguments == (
                "a_d",
                "h_d",
                "z_d",
                f"age_{suffix}≻",
            )


@pytest.mark.xdist_group(ASSEMBLED_DURABLES_GROUP)
def test_durables_cards_apply_each_section_to_its_own_incoming_age(
    durables_tenure, durables_tenure_declared
):
    for builders in (durables_tenure_declared.builder, durables_tenure.builder):
        policy = builders.policy
        for builder in (policy, builders["cntn", "dcsn"], builders["dcsn", "cntn"]):
            card = " ".join(str(builder.math).split())
            assert "UNRESOLVED" not in card
            # each section is defined under `Where` and applied in a rule
            # at the age of its own branch
            assert "𝑔_keep≻(a_d, h_d, z_d, age_kp≻) =" in card
            assert "𝑔_adjust≻(a_d, h_d, z_d, age_adj≻) =" in card
            assert card.count("𝑔_keep≻(a_d, h_d, z_d, age_kp≻)") >= 2
            assert card.count("𝑔_adjust≻(a_d, h_d, z_d, age_adj≻)") >= 2


@pytest.mark.xdist_group(ASSEMBLED_DURABLES_GROUP)
def test_durables_pullback_kernels_read_each_age_in_its_own_section(durables_tenure):
    inputs = _tenure_inputs(durables_tenure)
    kernels = durables_tenure.dcsn.builder.policy.kernels(inputs=inputs)
    values = {"a_d": 2, "h_d": 3, "z_d": 4, "age_kp≻": 61, "age_adj≻": 62, "d": "keep"}
    for label in ("keep", "adjust"):
        piece = next(p for p in kernels.pieces if p.key == f"Pullback:{label}")
        assert {"age_kp≻", "age_adj≻"} <= set(piece.arguments)
        base = _kernel_values(piece, values)
        keep = _kernel_values(piece, {**values, "age_kp≻": 62})
        adjust = _kernel_values(piece, {**values, "age_adj≻": 61})
        assert base["w_kp"] == pytest.approx(adjust["w_kp"])
        assert base["w_adj"] == pytest.approx(keep["w_adj"])
        assert base["w_kp"] != keep["w_kp"]
        assert base["w_adj"] != adjust["w_adj"]


def test_benhabib_applies_g_to_the_age_and_state():
    stage = _stage("benhabib-2019", 1, "benhabib_bellman")
    declared = _declared("benhabib-2019", "benhabib_bellman")
    assert "age" in _fields(declared.builder.policy.signature())
    for policy in (declared.builder.policy, stage.builder.policy):
        assert "𝑔≻(m, cp, age≻)" in " ".join(str(policy.math).split())
    for builder in (
        declared.builder.policy,
        stage.dcsn.builder.policy,
        stage.dcsn.builder.bwd,
        stage.dcsn.builder.fwd,
    ):
        assert "law-of-motion coordinate adaptation" not in str(builder.math)


def test_two_pullbacks_share_the_constant_without_sharing_the_guard():
    text = (
        CONSUMPTION.replace("Γ_c(x : ℝ) := [0, x]", "Γ_c(x : ℝ) := [0, 1]")
        .replace("(m, c : ℝ₊ @ !ctrl)", "(m, c : ℝ₊ @ !ctrl, age[>])")
        .replace("a = m - c", "a = m - c + age[>]")
        .replace(
            "(W[>] : ℝ @ !vlu, c)",
            "(W[>] : ℝ @ !vlu, B[>] : ℝ @ !vlu, age[>] : ℝ @ !vlu @ !cnst, c)",
        )
        .replace("(W : ℝ @ !vlu) : !dcsn", "(W : ℝ @ !vlu, B : ℝ @ !vlu) : !dcsn")
        .replace("W = c + W[>]/2", "W = if m > 0 then W[>] else 0\n    B = B[>] + c")
        .replace(
            "(W) : !dcsn -> (W[<] : ℝ @ !vlu)",
            "(W, B) : !dcsn -> (W[<] : ℝ @ !vlu, B[<] : ℝ @ !vlu)",
        )
        .replace("W[<] = W", "W[<] = W\n    B[<] = B")
        .replace("c = argmax_{cp : Γ_c(m)}(cp + W[>]/2)", "c = 0")
    )
    stage = elaborate_text(text, "guarded-law.bl")
    builder = stage.dcsn.builder.bwd
    piece = builder.primitives["Pullback"]
    assert _fields(piece.signature()) == ("W", "B", "age")
    assert tuple(output.identity.field for output in piece.signature().outputs) == ("W", "B")
    record = builder.kernels(
        inputs={
            stage.cntn["W"].func: _zero,
            stage.cntn["B"].func: _zero,
            stage.cntn["age"].func: 2,
        }
    )
    (guard,) = record.guards["Pullback"]
    assert guard.subject.field == "W"
    assert guard.arguments == ("m",)
    assert not guard.function(0)
    assert guard.function(1)
