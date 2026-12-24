"""The reads of the package that the working group's repositories perform. The
comparison of buffer-stock solutions binds the buffer-stock application's
model files, which declare no setting, and reads a stage's bindings, digests,
settings, compiled pieces, methods, parameters, run record and forward record;
the ontology of probability distributions reads the parser's trees, the table
of families and the two-node stage `TWO_NODES`. Each test performs one group of
those reads through the modules that those repositories import, so that a
change breaking one fails here. The settings are those of a file of techniques
kept beside the tests. The refusal of a parameter outside a set bounded by
another parameter is checked in test_calibration_judgment_and_conditions.py."""

import hashlib
from pathlib import Path

import pytest
import yaml
from application_files import (
    BUFFER_STOCK_CALIBRATION_FILE,
    BUFFER_STOCK_FILE,
    BUFFER_STOCK_METHODS,
    BUFFER_STOCK_SETTINGS,
    BUFFER_STOCK_TECHNIQUES,
    ROOT,
)

import bellman.syntax.parse as bellman_parse
from bellman.distributions.families import FAMILY_ARGUMENTS
from bellman.native.identity import Identity
from bellman.period import forward_record
from bellman.refusal_examples import TWO_NODES
from bellman.stage import elaborate_stage, elaborate_text, load_stage
from bellman.stage.binding_verbs import calibrate
from bellman.typing.typed_expressions import obligation_entry

# the comparison binds a stage with the methods `calibrate`, `methodize` and
# `configure`, which are former names of `stage.bind` and bind with a warning;
# the tests call them as the comparison does, and fail where a release removes
# one
pytestmark = pytest.mark.filterwarnings(
    r"ignore:stage\.(calibrate|methodize|configure)\(source\) is a former name:FutureWarning"
)

STAGE = ROOT / BUFFER_STOCK_FILE
METHODS = ROOT / BUFFER_STOCK_METHODS
TECHNIQUES = ROOT / BUFFER_STOCK_TECHNIQUES
SETTINGS = ROOT / BUFFER_STOCK_SETTINGS
CALIBRATION = ROOT / BUFFER_STOCK_CALIBRATION_FILE

# the attributes of a compiled piece from which the comparison's adapter of
# the endogenous grid method builds its operator
PIECE_FIELDS = ("key", "kind", "arguments", "outputs", "integrated", "python", "parameter_values")

# the two declarations of the two-node stage that the ontology's test
# replaces, and the two parameters of the stage
DECLARED = "y ~ N(0,1)\nz : ℝ\nz ~ N(0,1)\n"
EXAMPLE_CALIBRATION = {"β": 0.96, "R": 1.03}

# the heads that the ontology of probability distributions writes, each with a
# number of arguments of one of its written forms
FAMILY_FORMS = [
    ("N", 2),
    ("LogNormal", 2),
    ("TruncatedNormal", 4),
    ("TruncatedLogNormal", 4),
    ("Uniform", 2),
    ("TypeIExtremeValue", 2),
    ("Categorical", 1),
    ("Bernoulli", 1),
    ("DiscreteMarkov", 2),
    ("DiscreteMarkov", 3),
    ("MarkovChain", 2),
    ("MarkovChain", 3),
]

# the first sample declaration of each of the ontology's 23 written forms, as
# its generator wrote them; a kernel form takes the state k_d of the two-node
# stage as its last argument
ONTOLOGY_DECLARATIONS = [
    pytest.param("N(-1.3, 0.05)", id="normal by mean and variance"),
    pytest.param("LogNormal(-1.3, 0.05)", id="lognormal by the moments of its logarithm"),
    pytest.param("LogNormal(-0.0012500000000000002, 0.05)", id="lognormal with mean one"),
    pytest.param("N(-1.3, 0)", id="normal of zero variance"),
    pytest.param("LogNormal(-1.3, 0)", id="lognormal of zero spread"),
    pytest.param("LogNormal(0, 0)", id="degenerate lognormal"),
    pytest.param("TruncatedNormal(-1.3, 0.05, -inf, -2)", id="truncated normal"),
    pytest.param("TruncatedLogNormal(-1.3, 0.05, 0, 0.6)", id="truncated lognormal"),
    pytest.param("Uniform(-1.3, 0)", id="uniform by its endpoints"),
    pytest.param("Uniform(0.95, 1.05)", id="uniform by its half width"),
    pytest.param("TypeIExtremeValue(-1.3, 0.05)", id="type one extreme value"),
    pytest.param("Mixture((0.25, N(0, 1)), (0.75, LogNormal(0, 0.5)))", id="mixture of families"),
    pytest.param("Mixture((0.5, -0.25), (0.5, 0.25))", id="mixture of two values"),
    pytest.param("Categorical((0.5, 0.5))", id="categorical"),
    pytest.param("Bernoulli(0)", id="bernoulli"),
    pytest.param(
        "DiscreteMarkov(((0.9, 0.1), (0.2, 0.8)), (-0.25, 0.25))", id="discrete markov chain"
    ),
    pytest.param("MarkovChain(((0.9, 0.1), (0.2, 0.8)), (-0.25, 0.25))", id="markov chain"),
    pytest.param(
        "DiscreteMarkov(((0.9, 0.1), (0.2, 0.8)), (-0.25, 0.25), k_d)", id="discrete markov kernel"
    ),
    pytest.param("MarkovChain(((0.9, 0.1), (0.2, 0.8)), (-0.25, 0.25), k_d)", id="markov kernel"),
    pytest.param(
        "Mixture((0.5, LogNormal(-0.25, 0.5)), (0.5, LogNormal(0.25, 1.5)))",
        id="mixture of lognormals",
    ),
    pytest.param(
        "Mixture((0.5, LogNormal(-1.133266097422807, 0.5)), "
        "(0.5, LogNormal(-0.6332660974228072, 1.5)))",
        id="mixture of lognormals with mean one",
    ),
    pytest.param(
        "Mixture((0.5, TruncatedLogNormal(-0.25, 0.5, 0, 2)), "
        "(0.5, TruncatedLogNormal(0.25, 1.5, 0.5, inf)))",
        id="mixture of truncated lognormals",
    ),
    pytest.param(
        "Mixture((0.5, TruncatedLogNormal(-1.1329725048117907, 0.5684236171692783, "
        "0.10333080490307398, 1.0038822459961785)), "
        "(0.5, TruncatedLogNormal(-0.6329725048117907, 1.5, 0, inf)))",
        id="mixture of truncated lognormals with mean one",
    ),
]

# a shock's distribution as written and the tree that the ontology records for
# it, worked out from the ontology's reader: a call, a tuple, a number, a
# negation, and a constant that names inf or a state
PARSED = [
    pytest.param(
        "N(-1, 0.5)",
        ("call", "N", ("neg", ("number", "1")), ("number", "0.5")),
        id="a negative argument",
    ),
    pytest.param(
        "TruncatedLogNormal(0, 0.5, 0, inf)",
        (
            "call",
            "TruncatedLogNormal",
            ("number", "0"),
            ("number", "0.5"),
            ("number", "0"),
            ("constant", "inf"),
        ),
        id="an infinite bound",
    ),
    pytest.param(
        "DiscreteMarkov(((0.9, 0.1), (0.2, 0.8)), (-0.25, 0.25), k_d)",
        (
            "call",
            "DiscreteMarkov",
            (
                "tuple",
                ("tuple", ("number", "0.9"), ("number", "0.1")),
                ("tuple", ("number", "0.2"), ("number", "0.8")),
            ),
            ("tuple", ("neg", ("number", "0.25")), ("number", "0.25")),
            ("constant", "k_d"),
        ),
        id="a matrix a vector and a state",
    ),
    pytest.param(
        "Mixture((0.25, N(0, 1)), (0.75, LogNormal(0, 0.5)))",
        (
            "call",
            "Mixture",
            ("tuple", ("number", "0.25"), ("call", "N", ("number", "0"), ("number", "1"))),
            (
                "tuple",
                ("number", "0.75"),
                ("call", "LogNormal", ("number", "0"), ("number", "0.5")),
            ),
        ),
        id="a mixture of two families",
    ),
]


def specified_stage():
    """The buffer-stock stage with a file of techniques and its settings, in
    the comparison's order: methods files, the calibration, the settings."""
    stage = elaborate_text(STAGE.read_text(encoding="utf-8"), str(STAGE))
    stage = stage.methodize([str(METHODS), str(TECHNIQUES)])
    return stage.calibrate(CALIBRATION).configure(SETTINGS)


def read_yaml(path):
    """The mapping that a YAML file holds."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def written_tree(node):
    """A parsed right side of a shock's line as nested tuples, each led by the
    label of its node."""
    if node.data == "call":
        arguments = (written_tree(child) for child in node.children[1:] if child is not None)
        return ("call", str(node.children[0].children[0]), *arguments)
    if node.data == "number":
        return ("number", str(node.children[0]))
    if node.data == "constant":
        return ("constant", str(node.children[0].children[0]))
    return (str(node.data), *(written_tree(child) for child in node.children))


@pytest.fixture(scope="module")
def specified():
    """The buffer-stock stage as `specified_stage` binds it."""
    return specified_stage()


@pytest.fixture(scope="module")
def methodized():
    """The buffer-stock stage bound as the comparison's adapter of the
    endogenous grid method binds it."""
    stage = elaborate_stage(load_stage(str(STAGE))).calibrate(read_yaml(CALIBRATION))
    return stage.methodize(str(METHODS))


def test_the_buffer_stock_stage_binds_the_same_values_from_files_and_from_their_mappings(
    specified,
):
    calibration, settings = read_yaml(CALIBRATION), read_yaml(SETTINGS)
    stage_from_mappings = elaborate_text(STAGE.read_text(encoding="utf-8"), str(STAGE))
    stage_from_mappings = stage_from_mappings.methodize([str(METHODS), str(TECHNIQUES)])
    stage_from_mappings = stage_from_mappings.calibrate(calibration).configure(settings)
    assert dict(specified.bindings.calibration) == calibration["calibration"]
    assert dict(specified.bindings.settings) == settings["settings"]
    assert dict(stage_from_mappings.bindings.calibration) == dict(specified.bindings.calibration)
    assert dict(stage_from_mappings.bindings.settings) == dict(specified.bindings.settings)


def test_a_bound_stage_names_its_stage_file_and_its_methods_files_by_the_digests_of_their_texts(
    specified,
):
    additions = specified.provenance["additions"]
    names = [Path(addition["path"]).name for addition in additions]
    assert specified.provenance["sha256"] == hashlib.sha256(STAGE.read_bytes()).hexdigest()
    assert names == ["methods.bl", "methods.techniques.bl"]
    assert [addition["sha256"] for addition in additions] == [
        hashlib.sha256(path.read_bytes()).hexdigest() for path in (METHODS, TECHNIQUES)
    ]


def test_every_setting_that_the_file_of_techniques_declares_has_its_declared_set(specified):
    assert [
        name for name in specified.bindings.settings if specified.settings[name].domain is None
    ] == []


def test_the_compiled_pieces_of_the_three_builders_carry_what_the_adapter_of_the_comparison_reads(
    methodized,
):
    arrival = methodized.arvl.builder.bwd.kernels().pieces
    policy = methodized.builder.policy.kernels().pieces
    pieces = (*arrival, *methodized.dcsn.builder.bwd.kernels().pieces, *policy)
    derivatives = [tuple(piece.integrated) for piece in arrival if piece.kind == "Derivative"]
    assert all(hasattr(piece, field) for piece in pieces for field in PIECE_FIELDS)
    # minimum human wealth leaves the arrival builder marked with its perch
    assert any("h_min≺" in tuple(piece.outputs or ()) for piece in arrival)
    assert derivatives == [("ψ", "ξ")]
    assert any("c≻" in tuple(piece.outputs or ()) for piece in policy)


def test_a_bound_stage_reads_its_methods_and_its_parameters_by_name(methodized):
    parameters = dict(methodized.par.items())
    declared = {name for name, parameter in parameters.items() if not parameter.derived}
    assert list(methodized.methods.keys()) == ["policy"]
    assert str(methodized.methods["policy"]).startswith("!egm")
    assert declared == set(read_yaml(CALIBRATION)["calibration"])
    assert [name for name, parameter in parameters.items() if parameter.derived] == ["μ_ξ"]
    # the value of β in the application's calibration file
    assert parameters["β"].value == 0.96


def test_a_supplied_stage_records_its_submission_and_the_conditions_that_its_encoding_lists():
    stage = specified_stage()
    assert stage.result_record is None
    stage.supply({stage.cntn["V"].func: abs}, record={"run": "r1"})
    (condition,) = stage.result_record["value_conditions"]
    entries = [obligation_entry(entry) for entry in condition.entries]
    listed = [(item["condition"], item["entries"]) for item in stage.encoding()["obligations"]]
    assert stage.result_record["submission"] == {"run": "r1"}
    assert isinstance(condition.entries[0], Identity)
    assert (condition.condition, entries) in listed


def test_a_period_of_the_buffer_stock_stage_joined_to_itself_has_a_forward_record(methodized):
    record = forward_record({"stages": {"bst": methodized}, "connectors": []}, {"a": "k"})
    assert type(record).__name__ == "ForwardRecord"
    assert record.steps


@pytest.mark.parametrize(
    ("head", "count"),
    [pytest.param(head, count, id=f"{head} with {count}") for head, count in FAMILY_FORMS],
)
def test_the_table_of_families_admits_each_number_of_arguments_that_the_ontology_writes(
    head, count
):
    shape = FAMILY_ARGUMENTS[head]
    assert shape.fewest <= count and (shape.most is None or count <= shape.most)


@pytest.mark.parametrize("declaration", ONTOLOGY_DECLARATIONS)
def test_the_two_node_stage_elaborates_and_parameterizes_each_form_that_the_ontology_writes(
    declaration,
):
    text = TWO_NODES.replace(DECLARED, f"y ~ {declaration}\nz : ℝ\nz ~ N(0,1)\n")
    record = {"stage": {"text": text, "origin": "ontology"}, "calibration": {}, "settings": {}}
    stage = elaborate_stage({**record, "methods": {}})
    calibrated = calibrate(stage, EXAMPLE_CALIBRATION)
    assert TWO_NODES.count(DECLARED) == 1
    assert "UNRESOLVED" not in str(stage.definitions["two_nodes:distribution:y"].math)
    assert dict(calibrated.bindings.calibration) == EXAMPLE_CALIBRATION


@pytest.mark.parametrize(("text", "tree"), PARSED)
def test_the_parser_reads_the_distribution_of_a_shock_as_the_tree_that_the_ontology_records(
    text, tree
):
    law = bellman_parse.build_parser().parse(f"y ~ {text}\n").children[0]
    assert (law.data, str(law.children[0].children[0])) == ("law", "y")
    assert written_tree(law.children[1]) == tree
