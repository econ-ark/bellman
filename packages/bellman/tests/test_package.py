"""The public namespaces and their import rules, the names a stage lists,
the version of the package, numerical attachments, and pickling."""

import pickle
import re
import subprocess
import sys
import weakref
from copy import copy, deepcopy
from importlib import import_module, metadata

import numpy as np
import pytest
from application_files import (
    CORPUS,
    PERFECT_FORESIGHT_CALIBRATION,
    ROOT,
)
from stage_builders import methodized_by, stage_from_text
from stage_texts import JOINT_CHOICE, LINEAR_EVALUATION, TWO_STATE_GRID_STAGE, corpus_text

import bellman.period
import bellman.stage
import bellman.trellis
from bellman.factory import file_entries
from bellman.refusals import ConstructionError
from bellman.stage import PopulationSample, elaborate_stage, load_stage
from bellman.stage.binding_verbs import calibrate, configure, methodize
from bellman.stage.elaborated import BINDING_VERBS, QUERY_METHODS, STAGE_VERBS
from bellman.trellis import assemble_trellis

# the namespaces of the package that hold a table of exports
NAMESPACES = ("bellman.stage", "bellman.period", "bellman.trellis")


@pytest.fixture(scope="module")
def pieces_of_cons(cons):
    """The consumption stage and four pieces of it, by the words that name
    each in a test id."""
    return {
        "the-stage": cons,
        "the-backward-builders-graph": cons.builder.bwd,
        "the-builder-from-continuation-to-decision": cons.builder.bwd["cntn_to_dcsn"],
        "the-pullback-of-that-builder": cons.builder.bwd["cntn_to_dcsn", "Pullback"],
        "the-backward-initial-diagram": cons.initial.backward,
    }


@pytest.fixture
def no_distribution_metadata(monkeypatch):
    """The metadata of the installed distributions made to answer that the
    package is not installed, as for a checkout imported by its path."""

    def none_installed(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "version", none_installed)


@pytest.fixture(scope="module")
def fresh_version():
    """A version of the consumption stage that has answered no query."""
    return stage_from_text(corpus_text("cons"), "pickled.bl")


@pytest.fixture(scope="module")
def queried_version():
    """A version of the consumption stage that has listed the primitives of
    its backward builders and answered its obligations."""
    version = stage_from_text(corpus_text("cons"), "pickled.bl")
    version.builder.bwd.primitives.list()
    version.obligations()
    return version


@pytest.fixture(scope="module")
def queried_trellis(two_nodes_registry):
    """The trellis of the small registry's recipe `spec.yml`, one of whose
    stages has answered its obligations."""
    trellis = assemble_trellis(two_nodes_registry, "spec.yml")
    trellis["periods"][1]["stages"]["two_nodes"].obligations()
    return trellis


def test_dir_of_a_stage_lists_its_attributes_perch_handles_queries_and_verbs_as_public_names(
    cons,
):
    # `builder` and the three perch handles `arvl`, `dcsn` and `cntn` are
    # properties, as `par` and `settings` are, and not among the seven
    # attributes; the seventh, the stored record `_builders`, is private;
    # `check_inputs` checks the values supplied for the fields that the stage
    # takes in at its continuation perch
    assert [entry for entry in dir(cons) if not entry.startswith("_")] == sorted(
        {
            "name",
            "metadata",
            "definitions",
            "initial",
            "bindings",
            "provenance",
            "builder",
            "arvl",
            "dcsn",
            "cntn",
            "check_inputs",
            "discard",
            "result_record",
            "supply",
        }
        | set(QUERY_METHODS)
        | set(BINDING_VERBS)
        | set(STAGE_VERBS)
    )


def test_dir_of_a_stage_does_not_list_the_stored_record_of_its_builders(cons):
    assert "_builders" not in dir(cons)


def test_a_stage_has_no_attribute_of_a_function_that_takes_a_box_or_of_an_older_name(cons):
    # `build` is the name that `builder` replaced, with no alias
    assert not any(
        hasattr(cons, name)
        for name in (
            "build",
            "kernel",
            "compile_kernel",
            "builders_graph",
            "initial_diagram",
            "to_drawing",
            "graph_inputs_and_outputs",
            "builder_signature",
            "box_signature",
        )
    )


@pytest.mark.parametrize(
    "piece",
    [
        "the-stage",
        "the-backward-builders-graph",
        "the-builder-from-continuation-to-decision",
        "the-pullback-of-that-builder",
        "the-backward-initial-diagram",
    ],
)
def test_no_piece_of_a_stage_has_an_attribute_of_a_name_that_the_package_removed(
    pieces_of_cons, piece
):
    # ten names of former queries, and four former verbs that other verbs
    # and reads replaced
    removed = (
        "transition_map",
        "aggregator",
        "policy_relation",
        "selection",
        "expectations",
        "methods_of",
        "definitions_of",
        "symbols",
        "kind",
        "branches",
        "origins",
        "affine",
        "directions",
        "compile_kernel",
    )
    assert not any(hasattr(pieces_of_cons[piece], name) for name in removed)


def test_dir_of_a_stage_lists_the_protocol_names_of_python_that_a_stage_defines(cons):
    assert {"__eq__", "__hash__", "__repr__", "__str__"} <= set(dir(cons))


def test_the_encoding_and_the_provenance_state_one_package_version_where_none_is_installed(
    no_distribution_metadata,
):
    # the provenance once read the metadata of the installed distribution and
    # the encoding the pyproject.toml above the package, so that one document
    # of a checkout that is not installed stated two versions
    stage = stage_from_text(corpus_text("cons"), "cons.bl")
    document = stage.encoding()
    assert (
        document["package_version"]
        == document["provenance"]["versions"]["package"]
        != "unreleased"
    )


def test_a_stage_file_elaborates_where_the_package_is_not_installed(no_distribution_metadata):
    record = load_stage(ROOT / CORPUS["cons"])
    assert repr(elaborate_stage(record)) == "ElaboratedStage('cons', symbolic)"


@pytest.mark.parametrize(
    "written",
    [
        pytest.param("fresh_version", id="a-stage-version"),
        pytest.param("queried_version", id="a-stage-version-after-two-queries"),
        pytest.param("two_nodes_trellis", id="a-trellis"),
        pytest.param("queried_trellis", id="a-trellis-after-a-query-of-one-stage"),
    ],
)
def test_the_standard_pickle_reads_back_a_stage_version_or_a_trellis_equal_to_the_one_written(
    request, written
):
    # a trellis is a dictionary, so that its equality is the equality of the
    # stages at each of its positions
    value = request.getfixturevalue(written)
    assert pickle.loads(pickle.dumps(value)) == value


def test_a_stage_version_read_back_by_pickle_holds_none_of_the_answers_the_written_one_kept(
    queried_version,
):
    back = pickle.loads(pickle.dumps(queried_version))
    assert vars(queried_version)["_kept"]
    assert "_kept" not in vars(back)


def test_a_stage_version_read_back_by_pickle_answers_a_query_with_the_answer_of_the_written_one():
    version = stage_from_text(corpus_text("cons"), "pickled.bl")
    listing = str(version.builder.bwd.primitives.list())
    version.obligations()
    back = pickle.loads(pickle.dumps(version))
    assert str(back.builder.bwd.primitives.list()) == listing


@pytest.mark.parametrize("namespace", NAMESPACES)
def test_the_all_of_a_namespace_lists_the_names_of_its_table_of_exports(namespace):
    module = import_module(namespace)
    assert list(module.__all__) == list(module._EXPORTS)


@pytest.mark.parametrize("namespace", NAMESPACES)
def test_each_name_a_namespace_exports_is_the_object_of_the_module_that_its_table_names(
    namespace,
):
    module = import_module(namespace)
    for name in module.__all__:
        assert getattr(import_module(module._EXPORTS[name]), name) is getattr(module, name), name


@pytest.mark.parametrize("namespace", NAMESPACES)
def test_a_namespace_refuses_a_name_that_it_does_not_export(namespace):
    module = import_module(namespace)
    with pytest.raises(AttributeError):
        module.no_such_name


def test_a_submodule_of_the_stage_namespace_is_imported_as_itself_in_a_new_interpreter():
    import bellman.stage.grains  # noqa: F401  a submodule is still imported as one

    # in the new interpreter the namespace's own lookup of a name would answer
    # `grains` if the import system did not set the submodule as an attribute
    # of `bellman.stage` first; the interpreter starts in the folder of the
    # package, which stands first on its import path, so that it imports the
    # package of this checkout, whatever folder pytest runs from
    #
    # in the test's own process the submodule is already an attribute of
    # `bellman.stage`
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from bellman.stage import grains; import bellman.stage; import sys; "
            "assert bellman.stage.grains is grains; "
            "assert grains is sys.modules['bellman.stage.grains']",
        ],
        cwd=ROOT / "packages" / "bellman",
        check=True,
    )


def test_the_stage_namespace_exports_the_name_of_each_perch_as_its_text():
    assert (bellman.stage.arvl, bellman.stage.dcsn, bellman.stage.cntn) == (
        "arvl",
        "dcsn",
        "cntn",
    )


def test_the_stage_namespace_exports_no_name_of_a_recipe_or_a_period():
    assert {"load_recipe", "accrete"} <= set(bellman.trellis.__all__)
    assert "period_joins" in bellman.period.__all__
    assert not {"load_recipe", "accrete", "period_joins"} & set(bellman.stage.__all__)


def test_the_root_module_of_the_package_exports_no_name():
    assert bellman.__all__ == [] and not hasattr(bellman, "_EXPORTS")
    assert not hasattr(bellman, "MethodOption")
    with pytest.raises(ImportError):
        from bellman import load_stage  # noqa: F401
    with pytest.raises(AttributeError):
        bellman.load_stage


@pytest.mark.parametrize(
    "name",
    [
        "connector_entry",
        "ConnectorEntry",
        "period_entries",
        "insert_in_sequence",
        "split_entry",
        "remove_from_sequence",
        "remove_from_mapping",
    ],
)
def test_the_trellis_namespace_exports_seven_names_of_the_entries_of_a_trellis_file(
    name,
):
    assert getattr(bellman.trellis, name) is getattr(file_entries, name)
    assert name in bellman.trellis.__all__


@pytest.fixture
def specified_perfect_foresight(perfect_foresight_explicit):
    """A perfect-foresight stage of its own with its three layers bound, its
    methods by `EXPLICIT_POLICY`, which holds no supplied object."""
    return perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})


def test_a_supplied_function_is_held_by_its_stage_and_absent_on_copies(
    specified_perfect_foresight,
):
    def continuation(k):
        return -1 / (1 + k)

    stage = specified_perfect_foresight
    encoding = stage.encoding()
    future, arrival = stage.cntn["V"].func, stage.arvl["V"].func
    derivative = stage.cntn["V"].d["a"].func
    domains = future.math.sort.coordinates, arrival.math.sort.coordinates
    assert [[coordinate.field for coordinate in domain] for domain in domains] == [["a"], ["k"]]
    # supply attaches the objects to the stage it is called on and returns it
    assert stage.supply({future: continuation, arrival: continuation, derivative: abs}) is stage
    assert future(1.0) == arrival(1.0) == -0.5
    np.testing.assert_array_equal(future(np.array([0, 1])), [-1.0, -0.5])
    assert derivative(-3) == 3
    assert not hasattr(future, "num")
    assert not hasattr(derivative, "num")
    assert (future.math.sort.coordinates, arrival.math.sort.coordinates) == domains
    assert stage.result_record["continuation"]["V[>]"] is continuation
    assert stage.encoding() == encoding
    for reconstructed in (copy(stage), deepcopy(stage), pickle.loads(pickle.dumps(stage))):
        assert reconstructed == stage
        with pytest.raises(ConstructionError, match="supplied"):
            reconstructed.cntn["V"].func(1)


@pytest.mark.parametrize(
    ("bind", "missing"),
    [
        pytest.param(lambda stage: stage, ["parameters", "methods", "settings"], id="symbolic"),
        pytest.param(
            lambda stage: stage.bind(PERFECT_FORESIGHT_CALIBRATION),
            ["methods", "settings"],
            id="parameters-bound",
        ),
    ],
)
def test_supply_refuses_a_stage_that_lacks_a_layer_and_names_it(perfect_foresight, bind, missing):
    stage = bind(perfect_foresight)
    with pytest.raises(ConstructionError) as refused:
        stage.supply({stage.cntn["V"].func: abs})
    named = re.findall(r"its (\w+) \(stage = stage\.bind\((\w+)\)\)", refused.value.message)
    assert named == [(layer, layer) for layer in missing]


def test_supply_takes_one_mapping_keyed_by_readings_and_matches_a_key_read_on_an_earlier_version(
    perfect_foresight_explicit,
):
    earlier = perfect_foresight_explicit
    stage = earlier.bind(PERFECT_FORESIGHT_CALIBRATION).bind({})
    sample = PopulationSample(np.array([1.0]), ("history",), 0, (1.0,))
    stage.supply(
        {
            earlier.cntn["V"].func: abs,
            earlier.cntn["V"].d["a"].func: float,
            earlier.cntn["a"].var: sample,
        }
    )
    assert (stage.cntn["V"].func(-2), stage.cntn["V"].d["a"].func(-2)) == (2, -2.0)
    assert stage.cntn["a"].val.num is sample


@pytest.mark.parametrize(
    ("operator", "source"),
    [(calibrate, PERFECT_FORESIGHT_CALIBRATION), (methodize, []), (configure, {})],
    ids=["calibrate", "methodize", "configure"],
)
def test_binding_a_stage_that_holds_a_supplied_object_returns_a_new_stage_that_holds_none(
    specified_perfect_foresight, operator, source
):
    stage = specified_perfect_foresight
    stage.supply({stage.cntn["V"].func: abs})
    bound = operator(stage, source)
    assert stage.result_record["continuation"]["V[>]"] is abs
    assert bound.result_record is None


def test_supplied_policy_records_its_state_argument_and_declared_control_set():
    stage = methodized_by(stage_from_text(JOINT_CHOICE, "joint.bl"), LINEAR_EVALUATION)
    stage = stage.bind({}).bind({})
    control = stage.dcsn["u"]
    coordinate = stage.dcsn["x_d"].identity
    with pytest.raises(ConstructionError, match=r"on \(x_d\)"):
        stage.supply({control.func: (0, 0)})

    stage.supply({control.func: lambda x_d: (x_d, -x_d)})
    (condition,) = stage.result_record["value_conditions"]
    assert condition.entries == (control.identity, control.sort.domain, coordinate)
    assert control.func(2) == (2, -2)


def test_discard_releases_the_continuation_and_preserves_its_signature(
    specified_perfect_foresight,
):
    stage = specified_perfect_foresight
    function = stage.cntn["V"].func
    signature = function.math

    def solver_value(a):
        return -a

    reference = weakref.ref(solver_value)
    stage.supply({function: solver_value})
    del solver_value
    with pytest.raises(ConstructionError):
        stage.discard(function, stage.cntn["a"].var)
    assert function(2) == -2
    stage.discard(function)
    assert reference() is None
    assert function.math == signature
    assert "V[>]" not in stage.result_record["continuation"]
    with pytest.raises(ConstructionError, match="discarded"):
        function(2)


def test_a_refused_submission_leaves_the_existing_run_readable(specified_perfect_foresight):
    stage = specified_perfect_foresight
    sample = PopulationSample(np.array([-2.0]), ("history",), 0, (1.0,))
    stage.supply({stage.cntn["V"].var: sample}, record={"run": "example"})
    with pytest.raises(ConstructionError, match="function"):
        stage.supply({stage.cntn["V"].func: 42.0}, record={"run": "example"})
    assert stage.cntn["V"].val.num is sample
    with pytest.raises(ConstructionError, match="supplied"):
        stage.cntn["V"].func(1)


def test_samples_of_quantities_on_one_path_share_the_dates_and_histories(
    specified_perfect_foresight,
):
    stage = specified_perfect_foresight
    sample = PopulationSample(np.array([[-2.0, -1.0]]), ("first",), (0, 1), (1.0,))
    other = PopulationSample(np.array([[1.0, 2.0]]), ("second",), (0, 1), (1.0,))
    with pytest.raises(ConstructionError, match="share dates, history order and weights"):
        stage.supply({stage.cntn["V"].var: sample, stage.cntn["a"].var: other})
    assert stage.result_record is None


def test_value_samples_depend_on_the_pair_of_states_for_each_individual():
    stage = methodized_by(stage_from_text(TWO_STATE_GRID_STAGE, "grids.bl"), LINEAR_EVALUATION)
    stage = stage.bind({}).bind({})
    # 𝑣(z, a) = 10z + a, which no exchange of its two arguments leaves
    # unchanged; the two individuals have z = 1 and z = 2, and the expected
    # values are 10z + a at each pair
    for assets, expected in (([1, 2], [11, 22]), ([2, 1], [12, 21])):
        with_sample = copy(stage)
        value = with_sample.cntn["V"]
        samples = {
            with_sample.cntn[name].var: PopulationSample(
                np.array(values), ("first", "second"), 0, (0.5, 0.5)
            )
            for name, values in (("a", assets), ("z_n", [1, 2]), ("V", expected))
        }
        with_sample.supply({value.func: lambda a, z: 10 * z + a, **samples})
        observations = value.func(*(coordinate.val.num.values for coordinate in value.args))
        np.testing.assert_array_equal(observations, value.val.num.values)


def test_attachment_records_effective_settings_after_an_incremental_change(
    perfect_foresight_explicit,
):
    calibrated = perfect_foresight_explicit.bind(PERFECT_FORESIGHT_CALIBRATION)
    first, second = (
        configure(configure(calibrated, {"n_m": size}), {"n_a": 25}) for size in (100, 200)
    )
    for stage in (first, second):
        stage.supply({stage.cntn["V"].func: abs})
    assert first.provenance["sources"] == second.provenance["sources"]
    assert first.result_record["settings"] != second.result_record["settings"]
