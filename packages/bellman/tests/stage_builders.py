"""Functions that make a stage from a text or an application file, take a
layering step on it, read the addresses of its tasks and the methods typed at
them, read the term of a name or of a declared set, and compare two stages."""

import functools

import pytest
from application_files import CORPUS, PERFECT_FORESIGHT_MODULE, ROOT
from stage_graphs import GRAPH_TRIPLES
from stage_texts import LAW_CASES, two_nodes_text_with_parameter_sets

from bellman.refusals import ConstructionError
from bellman.stage.binding_verbs import methodize
from bellman.syntax.lower import parse_with_spans
from bellman.syntax.source import to_source
from bellman.syntax.terms import Constant, Domain, Sym

# the condition that the value a calibration gives a parameter lies in the
# parameter's declared set
MEMBERSHIP_CONDITION = "calibration-domain-membership"


def undecided_memberships(stage):
    """The explanations of the membership conditions that a calibrated stage
    leaves undecided, those whose status is `required`."""
    return [
        item.explanation
        for item in stage.obligations()
        if item.condition == MEMBERSHIP_CONDITION and item.status == "required"
    ]


def declared_set_of(declaration):
    """The declared set that the parser keeps for the last declaration in the
    text `declaration`, read without building a stage."""
    term, _ = parse_with_spans(declaration + "\n", "t.bl")
    (domain,) = [
        classifier
        for classifier in term.items[-1].declaration.classifiers
        if isinstance(classifier, Domain)
    ]
    return domain.space


def name_term(name):
    """The term of the name `name`."""
    return Sym(Constant(name))


def calibration_refusal_sentence(stage, values):
    """The sentence with which `stage` refuses the calibration `values`; the
    test fails where the stage accepts it."""
    with pytest.raises(ValueError) as refused:
        stage.bind(values)
    return str(refused.value)


def construction_refusal(call):
    """The `ConstructionError` that `call()` raises; the test fails where the
    call raises none."""
    with pytest.raises(ConstructionError) as refused:
        call()
    return refused.value


def boxes_inside_bubble(graph, name):
    """The boxes, by name, inside the bubble `name` of `graph`, the handle of a
    graph or the DisCoPy diagram that the handle holds."""
    boxes = getattr(graph, "graph", graph).boxes
    return {box.name: box for box in next(box for box in boxes if box.name == name).arg.boxes}


def stage_addresses(stage):
    """The addresses that `stage.tasks()` lists, in its order."""
    return [row["address"] for row in stage.tasks()]


def method_argument(components, name):
    """The value, as the file writes it, of the keyword argument `name` of the
    method word in `components`, what `stage.methods[address]` gives."""
    return next(
        to_source(keyword.value) for keyword in components.method.arguments if keyword.key == name
    )


# the origin that `stage_from_text` gives a stage text by default
DEFAULT_ORIGIN = "t.bl"


def stage_from_text(text, origin=DEFAULT_ORIGIN):
    """The symbolic stage `elaborate_stage` makes of a stage text whose source
    is named `origin`."""
    from bellman.stage import elaborate_stage

    return elaborate_stage(
        {
            "stage": {"text": text, "origin": origin},
            "calibration": {},
            "settings": {},
            "methods": {},
        }
    )


def corpus_stage(name):
    """The symbolic stage of the corpus stage `name`, elaborated anew from its
    stage file."""
    return stage_from_file(CORPUS[name])


def origin_of(path):
    """The origin of the stage file at `path`, absolute or relative to the
    repository: its path relative to the repository, with forward slashes."""
    return (ROOT / path).resolve().relative_to(ROOT).as_posix()


def stage_from_file(path):
    """The symbolic stage of the stage file at `path`, elaborated anew at each
    call; `read_only_stage` gives one stage for each file."""
    return stage_from_text((ROOT / path).read_text(encoding="utf-8"), origin_of(path))


@functools.cache
def read_only_stage_of_origin(origin):
    """The symbolic stage of the stage file with the origin `origin`, made
    once in the process."""
    return stage_from_file(origin)


def read_only_stage(path):
    """The symbolic stage of the stage file at `path`, one for each file in the
    process, which a test reads or binds and never supplies."""
    return read_only_stage_of_origin(origin_of(path))


@functools.cache
def read_only_printed_text_of_origin(origin):
    """The printed text of `read_only_stage_of_origin(origin)`, made once in
    the process."""
    # snapshot/record.py imports this module
    from snapshot.record import stage_printed_text

    return stage_printed_text(read_only_stage_of_origin(origin))


def read_only_printed_text(path):
    """The printed text of the stage that `read_only_stage(path)` gives, one
    for each stage file in the process."""
    return read_only_printed_text_of_origin(origin_of(path))


def methodized_by(stage, *additions):
    """The stage `methodize` returns for `stage` and `additions`, in their
    order, a string being the text of an addition to the stage."""
    read = [
        {"text": f"@methods: {stage.name}\n{addition}", "origin": f"addition-{n}.bl"}
        if isinstance(addition, str)
        else addition
        for n, addition in enumerate(additions, start=1)
    ]
    return methodize(stage, read)


# The two-node stage is the stage `TWO_NODES` of `bellman.refusal_examples`,
# with the state k, the control c in [0, 1], the shocks y and z, each drawn
# from N(0, 1), and two nodes in its block `cntn_to_dcsn`, each an
# expectation over y and z.
def two_nodes_stage_with_declared_sets(declarations, addition=None):
    """The two-node stage with its declaration of β replaced by `declarations`,
    methodized by the methods text `addition` where one is given."""
    stage = stage_from_text(two_nodes_text_with_parameter_sets(declarations))
    return stage if addition is None else methodized_by(stage, addition)


def without_addresses(table):
    """The records of a definitions table, each with its address set to the
    empty string, so that two stages of one file agree whatever its name."""
    # the address of a top-level item's record is the position in the file at
    # which the item is written, and a term decoded from a saved AST has none
    import dataclasses

    return {
        identity: dataclasses.replace(definition.record, address="")
        for identity, definition in table.items()
    }


def differing_sections(encoding, other):
    """The name of each section whose content differs between the encodings
    `encoding` and `other`, in sorted order."""
    sections = sorted(encoding.keys() | other.keys())
    return [section for section in sections if encoding.get(section) != other.get(section)]


def same_graph(graph, other):
    """Whether two graphs are equal. Graphs whose parts agree in one order are
    equal, found without DisCoPy's search for an isomorphism of graphs."""
    if isinstance(graph, tuple) or isinstance(other, tuple):
        return graph == other

    def parts(hypergraph):
        return (
            hypergraph.dom,
            hypergraph.cod,
            hypergraph.boxes,
            hypergraph.wires,
            hypergraph.spider_types,
        )

    return parts(graph) == parts(other) or graph == other


def differing_graph_triples(stage, other):
    """The triples of `GRAPH_TRIPLES` at which the graphs of two stages differ,
    a refused graph equal to a refusal under the same rule and term address."""
    from bellman.refusals import NotConstructed
    from bellman.stage.grains import graph_of

    def outcome(version, selection):
        level, direction, grain = selection
        try:
            return graph_of(version, level, direction, grain)
        except NotConstructed as refusal:
            return (refusal.rule, refusal.address)

    return [
        selection
        for selection in GRAPH_TRIPLES
        if not same_graph(outcome(stage, selection), outcome(other, selection))
    ]


@functools.cache
def closed_form_check():
    """The numerical module of the perfect-foresight application, loaded once
    from its file, so that the tests call the functions the notebook calls."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("closed_form_check", PERFECT_FORESIGHT_MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def period(stages, connectors=()):
    """The entry of a trellis recipe for a period of the stage texts `stages`,
    by key, joined by the connector entries `connectors`."""
    return {
        "stages": {
            key: {
                "stage": {"text": text, "origin": f"{key}.bl"},
                "calibration": {},
                "methods": {},
                "settings": {},
            }
            for key, text in stages.items()
        },
        "connectors": list(connectors),
    }


def kernel_outputs(record, key, **values):
    """The outputs, by name, of the kernel `key` of the builder's record
    `record`, evaluated at its arguments, which `values` gives by name."""
    piece = record[key]
    result = piece.func(*(values[name] for name in piece.arguments))
    if len(piece.outputs) == 1:
        result = (result,)
    return dict(zip(piece.outputs, result, strict=True))


def detached(declarations, supplied, *, calibration=None):
    """The detached law of y of `LAW_CASES` with `declarations` added, whose
    table tab is `supplied`: the first declaration of its numerical law."""
    from bellman.fold.conditions import numerical_law
    from bellman.stage import elaborate_text

    text = LAW_CASES.replace("@stage: law_cases", "@stage: law_cases\n" + declarations)
    stage = elaborate_text(text, "law_cases.bl")
    if calibration is not None:
        stage = stage.bind({"calibration": calibration})
    inputs = {stage.cntn["W"].func: lambda a: a, stage.cntn["tab"].func: supplied}
    stage.check_inputs(inputs)
    law = numerical_law(
        stage, builder="dcsn_to_arvl", integrated=("y",), given=("z",), inputs=inputs
    )
    return law.declarations[0]
