"""The layering call of a stage, `bind`, which the class body of
`ElaboratedStage` binds as the stage's method, and the three operators it
applies, in the order a stage is bound: `calibrate` for the parameters,
`methodize` for the methods and `configure` for the settings.

`bind` and each operator return a new stage and leave the stage they are
called on unchanged; the new stage holds no supplied object. The stage
`calibrate` or `configure` returns holds the frozen records of the stage it
is called on, with the bindings and the provenance replaced; `methodize`
elaborates the stage file and the additions anew. `configure` has an inner
form, `configured_version`, which also takes the settings files.
`elaborate_stage` binds the sources a record supplies by the operators and
that inner form. `former_method` makes the method of a stage under the former
name of a step, which applies the operator of that name and warns.
"""

from __future__ import annotations

import functools
import warnings
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from traceback import clear_frames
from typing import Union

from lark.exceptions import LarkError

from bellman.distributions.families import law_support
from bellman.fold.block_lines import parameter_sets, setting_sets
from bellman.fold.conditions import check_calibrated_distributions
from bellman.fold.derived_parameters import derived_values
from bellman.fold.stage_fold import stage_blocks_of
from bellman.fold.stage_names import StageNames
from bellman.fold.wire_terms import term_nodes
from bellman.native.frozen import freeze
from bellman.native.identity import Identity
from bellman.native.predicates import Predicate
from bellman.native.provenance import binding_provenance, source_description
from bellman.native.records import Provenance
from bellman.native.versions import StageVersion, replace_stage, stored
from bellman.refusals import ConstructionError, Location
from bellman.stage.calibration_requirements import (
    UNVALUED,
    UNVALUED_BOUND,
    calibration_requirements,
    collection_values,
    declared_set_terms,
    functions_defined,
    judged,
    predicate_value,
)
from bellman.stage.components import check_bound_values, check_components
from bellman.stage.grains import construction_table
from bellman.stage.levels import (
    addition_records,
    construct,
    layers_held,
    load_additions,
    loaded_methods_source,
    methods_location,
    names_additions,
    source_texts,
)
from bellman.stage.places import (
    constants_typed_as_values,
    typings,
    warn_of_constants_typed_as_values,
    warn_of_former_names,
    warn_of_nested_handlers,
)
from bellman.stage.sources import (
    LAYERS,
    TRELLIS_FUNCTIONS,
    layers_shown,
    load_calibration,
    load_settings,
    names_no_layer,
    settings_key_positions,
)
from bellman.syntax import terms as T
from bellman.syntax.lower import parse_with_spans
from bellman.syntax.parse import syntax_refusal
from bellman.syntax.source import to_source
from bellman.syntax.union import union
from bellman.typing.sets import _interval_in_interval, endpoints
from bellman.typing.typed_expressions import predicate_text

# --- the layering call ---


def refuse_trellis_step(stage):
    """Name the trellis function for the next layer of a stored occurrence.
    A level that takes no layer by `bind` (`_takes_no_layer`) is left to the
    sentence with which `bind` refuses it."""
    position = stage.provenance.get("position")
    if position is None:
        return
    held = layers_held(stage)
    if _takes_no_layer(stage, held):
        return
    due = next(layer for layer in LAYERS if layer not in held)
    h, key = position["h"], position["key"]
    raise ValueError(
        f"stage {stage.name!r} stands at periods[{h}].stages[{key!r}] "
        f"of a trellis, where bind takes no step; write {TRELLIS_FUNCTIONS[due]}(trellis, "
        f"syntactic) to bind the {due} of an occurrence made from a record, or "
        "copy.copy(stage) for a stage outside the trellis"
    )


def bind(stage, source, *, files=None):
    """A new stage: `stage` with one more layer bound, and no supplied
    object. `stage` is left unchanged.

    The three layers are bound in the order parameters, methods, settings,
    each once, and the call binds the first that `stage` does not hold
    (`levels.layers_held`). The settings are bound last, so that a stage
    holding its settings takes no further layer. The source must show the
    layer bound. A list of methods files, the path of a `.bl` file and a
    mapping `{text, origin}` show the methods. Any other mapping, and the
    path of a YAML file, show the parameters, the settings or both by their
    sections (`sources.layers_shown`); a flat mapping names no layer and is
    read as the layer that comes next. The layer is bound by its operator,
    `calibrate`, `methodize` or `configure`, which refuses its source as it
    does when called alone. A stage with nothing to bind at a step takes the
    empty source: `{}` for the parameters and the settings, `[]` for the
    methods.

    Refused where the stage holds its settings, where the source shows a
    later layer or a layer the stage holds, and where a flat mapping read as
    the settings holds the name of a parameter of the stage. `files` names
    the settings files whose keys supplied a merged settings mapping
    (`configured_version`), and is given with the settings alone.

    See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §1."""
    if not isinstance(stage, StageVersion):
        raise TypeError(
            "bind requires an ElaboratedStage, the "
            "stage elaborate_stage and make_sem_ontology return"
        )
    if stage.provenance._single_in_trellis:
        refuse_trellis_step(stage)
    held = layers_held(stage)
    closed = _takes_no_layer(stage, held)
    if closed:
        raise ValueError(closed)
    due = next(layer for layer in LAYERS if layer not in held)
    shown, data = _source_layers(source)
    if due not in shown:
        raise ValueError(_misplaced(stage, due, shown, held))
    if files is not None and due != "settings":
        raise TypeError(
            f"stage {stage.name!r}: files= names the settings files of a settings source, and "
            f"the {due} come next; write stage.bind(source) without files="
        )
    if due == "parameters":
        return calibrate(stage, source)
    if due == "methods":
        return methodize(stage, source)
    if names_no_layer(data):
        # the order alone reads a flat mapping as the settings
        parameters = {*parameter_sets(stage), *_derived_parameters(stage)}
        named = [name for name in data if name in parameters]
        if named:
            raise ValueError(
                f"stage {stage.name!r}: the settings come next, and the flat mapping holds the "
                f"parameter{'s' if len(named) > 1 else ''} {', '.join(map(repr, named))}; write "
                "the settings under a section `settings:`, or Stage(record) to bind other "
                "parameter values"
            )
    return configured_version(stage, source, files=files)


def _source_layers(source):
    """The layers the source of `bind` shows, by its form, with the mapping
    it holds where it is a calibration or settings source: the methods for a
    source of the form `levels.names_additions` tests, and otherwise the
    answer of `sources.layers_shown`. A source of no such form is refused."""
    if names_additions(source):
        return ("methods",), None
    if not isinstance(source, (Mapping, str, Path)):
        raise TypeError(
            "a source of bind is a mapping or the path of a YAML file, for the parameters "
            "and the settings, and the path of a `.bl` file, a mapping {text, origin} or a "
            f"list of them, for the methods; got {type(source).__name__}"
        )
    return layers_shown(source)


def _takes_no_layer(stage, held):
    """The sentence refusing every source on `stage`, which holds the layers
    `held`: one where it holds all three, and one where it holds its settings
    and lacks a layer bound before them. None where `stage` binds a layer
    next."""
    missing = [layer for layer in LAYERS if layer not in held]
    if not missing:
        return (
            f"stage {stage.name!r} holds its parameters, its methods and its settings, and "
            "each layer is bound once; write Stage(record) to bind another source"
        )
    if "settings" in held:
        return (
            f"stage {stage.name!r} holds its settings and lacks its {' and its '.join(missing)}; "
            "no layer is bound after the settings; write Stage(record), which binds the "
            "sources of a record in order"
        )
    return None


def refusal_of_layer(stage, layer):
    """The sentence with which `bind` refuses on `stage` a source that shows
    `layer` alone, and None where `layer` is the layer `stage` binds next."""
    held = layers_held(stage)
    closed = _takes_no_layer(stage, held)
    if closed:
        return closed
    due = next(name for name in LAYERS if name not in held)
    return None if due == layer else _misplaced(stage, due, (layer,), held)


def _misplaced(stage, due, shown, held):
    """The sentence refusing a source that shows no layer `stage` binds
    next, `due`. A layer of the source that the stage holds, one of `held`,
    is named as held. Any other layer of the source comes after `due`, and
    the sentence names the call to write first."""
    kept = [layer for layer in shown if layer in held]
    later = [layer for layer in shown if layer not in held]
    if not later:
        return (
            f"stage {stage.name!r} holds its {kept[-1]}, and each layer is bound once; the "
            f"{due} come next; write Stage(record) to bind another source"
        )
    if due == "methods":
        first = "stage.bind(methods) first, or stage.bind([]) where the stage has no methods file"
    elif parameter_sets(stage):
        first = "stage.bind(parameters) first"
    else:
        first = "stage.bind({}) first, since the stage declares no parameter"
    holds = f" holds its {kept[-1]}, and" if kept else ":"
    return f"stage {stage.name!r}{holds} the {due} are bound before the {later[0]}; write {first}"


# --- the three operators ---


def calibrate(stage, calibration_source: Union[str, Path, dict]):
    """A new stage: `stage` with values for all declared parameters, and no
    supplied object. `stage` is left unchanged.

    The source must supply each parameter in its declared set, and at those
    values each derived parameter must lie in the set its definition
    declares. Extra names are not bound. Retained parameter-only conditions
    are decided at those values: false conditions refuse; true conditions are
    established with the values as evidence; undecided conditions remain
    required. The source is recorded in provenance; a calibration bound
    before is replaced in the new stage.

    See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §2."""
    if not isinstance(stage, StageVersion):
        raise TypeError(
            "calibrate requires an ElaboratedStage, the "
            "stage elaborate_stage and make_sem_ontology return"
        )
    values = load_calibration(calibration_source)
    # refuses a missing value, a value outside its declared set, a value for
    # a derived parameter, a derived parameter's definition without a value
    # and a derived value outside the set its definition declares
    calibration_requirements(stage, values)
    # a collection given as a mapping is bound as the sequence of its entries
    # in the order of the members of its index set at the values, so that a
    # version binds one representation, every check reads it and a compiled
    # kernel reads an array
    bound = collection_values(stage, values)
    _check_at_calibration(stage, bound)
    # Parameters remain named in the retained equations; the bound values are
    # the calibration mapping of the new version, inspectable beside the
    # declarations. A derived parameter's value is computed from them where it
    # is read and is not bound.
    calibration = freeze({name: bound[name] for name in parameter_sets(stage)})
    provenance = binding_provenance(stage, "calibrate", calibration_source, values)
    return replace_stage(
        stage,
        bindings=replace(stage.bindings, calibration=calibration),
        provenance=_provenance_record(provenance),
    )


def methodize(stage, additions):
    """A new stage: the stage file's tree of `stage` with each addition
    attached, in the order given, elaborated anew, so that the components of
    its signatures and the lines of its blocks are those the union of the
    files gives, and each line of the stage file that a solution method's
    lines replace stays in its block marked `!doc`. `stage` is left
    unchanged, and the new stage holds no supplied object. `additions` is one
    addition or a list of them, each the path of a `.bl` file or a mapping
    `{text, origin}` holding its text. A call is
    the whole selection of the occurrence: the additions it names replace
    those read before. The calibration of `stage` is bound on the new stage;
    its settings are bound and are checked against the new declarations and
    components. Refused as the elaboration of the union refuses, and where
    an addition names another stage.

    See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §3."""
    if not isinstance(stage, StageVersion):
        raise TypeError(
            "methodize requires an ElaboratedStage, the "
            "stage elaborate_stage and make_sem_ontology return"
        )
    read = load_additions(additions)
    text, origin, _ = source_texts(stage)
    if not text:
        raise ValueError(
            f"stage {stage.name!r}: its provenance holds no stage text, and an addition is "
            "read with the stage file's tree; elaborate the stage from "
            "its file with elaborate_stage(load_stage(path))"
        )
    unioned = union(
        _parsed_file(text, origin),
        [_parsed_file(held, where) for held, where in read],
    )
    fresh = type(stage)(**construct(type(stage), unioned.term, unioned.spans))
    resolved = typings(fresh, unioned.spans)
    warn_of_nested_handlers(fresh, resolved, unioned.spans)
    warn_of_former_names(fresh, resolved, unioned.spans)
    # the construction of `stage` warned of its own constants
    warn_of_constants_typed_as_values(
        fresh, unioned.term, unioned.spans, warned=constants_typed_as_values(stage)
    )
    check_components(fresh)
    return methodized_on(stage, fresh, read)


def methodized_on(stage, fresh, read):
    """The methods of the construction `fresh` with the bindings of `stage`."""
    if not isinstance(stage, StageVersion):
        raise TypeError(
            "methodize requires an ElaboratedStage, the "
            "stage elaborate_stage and make_sem_ontology return"
        )
    bound = replace_stage(
        fresh,
        bindings=replace(
            stored(fresh, "bindings"),
            calibration=stage.bindings.calibration,
            settings=stage.bindings.settings,
        ),
    )
    if bound.bindings.calibration is not None:
        # the additions may define derived parameters and distributions, so
        # the checks the calibration's values decide are made again on the
        # stage they make
        _check_at_calibration(bound, bound.bindings.calibration)
    if bound.bindings.settings is not None:
        _check_declared_settings(bound, bound.bindings.settings, ())
        check_bound_values(bound, bound.bindings.settings)
    return replace_stage(bound, provenance=methods_provenance(stage, read))


def methods_provenance(stage, read):
    """The provenance of the methods read together with the stage file."""
    # the source is described as every binding source is, by its path or
    # origin and the digest of the loaded mapping, and the additions are
    # held with their texts, from which the tree is made again
    description = source_description(loaded_methods_source(read), methods_location(read))
    provenance = freeze(
        {
            **stage.provenance,
            "operation": "methodize",
            "parent": stage.provenance,
            "source": description,
            "sources": {**dict(stage.provenance.get("sources", {})), "methods": description},
            "additions": addition_records(read),
        }
    )
    return _provenance_record(provenance)


def configure(stage, settings_source: Union[str, Path, dict]):
    """A new stage: `stage` with settings bound, and no supplied object.
    `stage` is left unchanged. Every setting the methods file declares has a
    value in the source or in the settings bound before, and that value lies
    in the declared set; every name a bound method's keyword arguments or
    grid write has a value; a keyword's value lies in the domain the
    method's row names and a grid's bounds, counts and nodes are in order. A
    value the source supplies for a name no declaration and no bound method
    names is bound and listed, so that nothing is dropped. A later value of
    a setting replaces the earlier one in the new stage.

    See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §3."""
    return configured_version(stage, settings_source)


# --- the former methods of a stage ---

# The names under which a stage bound its layers before the call `bind`, each
# the name of the operator it applies.
FORMER_METHODS = ("calibrate", "methodize", "configure")


def former_name(written, call):
    """The sentence warning that `written`, a call or a level as code of an
    earlier release writes it, is a former name, with `call`, the text to
    write in its place."""
    return f"{written} is a former name, which a later release removes; write {call}"


def bind_in_place_of(operator):
    """The sentence warning that the method of a stage with the name of
    `operator` is a former name, and that `bind` is the call to write."""
    return former_name(
        f"stage.{operator.__name__}(source)",
        "stage.bind(source), which binds the parameters, the methods and the settings in "
        "that order, each once",
    )


def former_method(operator, module, owner):
    """The method of a stage under the former name of a layering step. It
    applies `operator`, one of `calibrate`, `methodize` and `configure`, to
    the stage it is called on, in any order and with the arguments of the
    operator, as the method of that name did, and warns at the line of the
    call that `bind` is the call to write. `module` and `owner` name the
    module and the class whose body binds the method, so that the method is
    found by its qualified name, as the operator in its place was."""

    @functools.wraps(operator)
    def method(stage, *arguments, **named):
        if stage.provenance._single_in_trellis:
            refuse_trellis_step(stage)
        warnings.warn(bind_in_place_of(operator), FutureWarning, stacklevel=2)
        return operator(stage, *arguments, **named)

    method.__doc__ = (
        f"The former name of a layering step: the operator `{operator.__name__}` applied to "
        "this stage, with a warning that `bind` is the call to write.\n\n"
        "See `docs/Bellman-Sym/API/stage/09-binding-verbs.md` §1.5."
    )
    method.__module__, method.__qualname__ = module, f"{owner}.{operator.__name__}"
    return method


# --- the inner form of `configure` and the helpers of the operators ---


def _parsed_file(text, origin):
    """The parsed file of the stage text or of an addition, with its span
    table; an unreadable text is refused as `elaborate_stage` refuses it."""
    try:
        return parse_with_spans(text, filename=origin)
    except (LarkError, ConstructionError) as error:
        refusal = syntax_refusal(error, text, origin)
        clear_frames(error.__traceback__)
    raise refusal from None


def _check_at_calibration(stage, bound):
    """The checks that the calibration values `bound` decide on `stage`, each
    at those values joined by the derived parameters' values."""
    known = {**bound, **derived_values(stage, bound)}
    check_calibrated_distributions(stage, known)
    calibrated_supports(stage, calibrated_obligations(stage, stage.obligations(), known), known)


def _derived_parameters(stage):
    """The names of the derived parameters of `stage`, in the order of its
    definitions table."""
    return [
        definition.identity.field
        for definition in stored(stage, "definitions").values()
        if definition.kind == "derived_parameter"
    ]


def _provenance_record(provenance):
    """The provenance record of a binding from its freshly frozen mapping."""
    return Provenance(provenance)


def configured_version(stage, settings_source, *, files=None):
    """The new stage `configure` returns: `stage` with the settings bound
    before and those of the source, each a later value of the source
    replacing its earlier one. Refuses as `configure` refuses. `files` names
    the settings files whose keys supplied the values, in the order they
    were merged, so that a refused setting carries its key's position in its
    file as a related location; where it is None, the source itself where it
    is a path, and no file otherwise."""
    if not isinstance(stage, StageVersion):
        raise TypeError(
            "configure requires an ElaboratedStage, the "
            "stage elaborate_stage and make_sem_ontology return"
        )
    values = load_settings(settings_source)
    if files is None:
        files = (settings_source,) if isinstance(settings_source, (str, Path)) else ()
    merged = {**(stage.bindings.settings or {}), **values}
    _check_declared_settings(stage, merged, tuple(str(path) for path in files))
    check_bound_values(stage, merged)
    provenance = binding_provenance(stage, "configure", settings_source, values)
    return replace_stage(
        stage,
        bindings=replace(stage.bindings, settings=freeze(merged)),
        provenance=_provenance_record(provenance),
    )


# --- configuration: the declared settings at the values ---


def _check_declared_settings(stage, values, files):
    """The check of every setting the methods file declares at the settings
    `values`: each has a value, and the value lies in its declared set."""
    definitions = dict(stored(stage, "definitions"))
    declared = setting_sets(stage)
    settled = stage.bindings.calibration
    if settled is not None:
        settled = {**settled, **derived_values(stage, settled)}
    memberships = judged(stage, definitions, declared, values, settled=settled)
    for name, status, reason in memberships:
        # a membership the set algebra does not decide is admitted
        if status is not UNVALUED and status is not False and status is not UNVALUED_BOUND:
            continue
        definition = definitions[Identity("setting", stage=stage.name, field=name)]
        file, _, line = definition.address.rpartition(":")
        position = dict(
            stage=stage.name,
            file=file or stage.provenance.get("origin"),
            line=int(line) if line.isdigit() else None,
            column=1 if line.isdigit() else None,
            address=definition.address,
        )
        if status is UNVALUED:
            raise ConstructionError(
                f"stage {stage.name!r}, setting {name!r}: the settings source supplies no "
                f"value for it; every setting the methods file declares is valued when "
                f"settings are bound; write `{name}: <value>` in the settings source",
                rule="setting-unvalued",
                related=tuple(Location("settings source", file=path) for path in files),
                **position,
            )
        # a declared set with a bound that has no value at the values, as
        # `tol : (0, 1/(n - 2))` at n = 2, is no set, so the value lies in none
        if status is UNVALUED_BOUND:
            keys = settings_key_positions(files)
            raise ConstructionError(
                f"stage {stage.name!r}, setting {name!r}: {reason}",
                rule="setting-outside-set",
                related=tuple(
                    Location("rejected setting", *keys[read], address=read)
                    for read in reason.read
                    if read in keys
                ),
                **position,
            )
        written = to_source(declared[name])
        reason = reason or f"the value {values[name]!r} lies outside the declared set {written}"
        key = settings_key_positions(files).get(name)
        raise ConstructionError(
            f"stage {stage.name!r}, setting {name!r}: {reason}; a setting's value lies in "
            f"the set its declaration names; write a value in {written}",
            rule="setting-outside-set",
            related=() if key is None else (Location("rejected setting", *key, address=name),),
            **position,
        )


# --- calibration: the conditions decided at the values ---


def calibrated_obligations(stage, obligations, values):
    """The obligations of a stage decided at parameter values: an obligation
    made of numeric predicates and owner identities is established where its
    predicates hold at the values, refused where one is false and left
    required where one is not decided; any other obligation stays as it is.

    Only declared parameters and derived parameters are available, a derived
    parameter where `values` holds its value (`derived_values`). Formal
    coordinates and operator binders are excluded even when a parameter has
    the same spelling. No analytic condition or unsupported predicate is
    claimed established.
    """

    derived = _derived_parameters(stage)
    parameters = {
        name: values[name] for name in (*parameter_sets(stage), *derived) if name in values
    }
    set_terms = declared_set_terms(stage)
    own_functions = functions_defined(stored(stage, "definitions"))
    scopes = {}
    for recorded in construction_table(stage).obligations:
        if len(recorded) > 3:
            # the recorded entries are the place, the condition and the node
            # the condition is about; the held item keeps the first two
            scopes.setdefault((recorded[0], tuple(recorded[1][:2])), set()).add(recorded[3])
    result = []
    for item in obligations:
        predicates = tuple(entry for entry in item.entries if isinstance(entry, Predicate))
        # a term among the entries, the power or the division a definedness
        # condition is about, is not evaluated; the two set terms of an
        # inclusion and the place of the selection that owes it are its record
        inert = (Identity, Predicate, T.expr) + (
            (T.setexpr, str) if item.condition == "set-inclusion" else ()
        )
        if not predicates or any(not isinstance(entry, inert) for entry in item.entries):
            result.append(item)
            continue
        formal = {
            name
            for entry in item.entries
            if isinstance(entry, Identity)
            for definition in (stored(stage, "definitions").get(entry),)
            if definition is not None
            for name, _ in definition.coordinates
        }
        local_scopes = scopes.get((item.condition, tuple(item.entries[:2])), (formal,))
        answers = tuple(
            (
                predicate,
                predicate_value(
                    predicate,
                    {name: value for name, value in parameters.items() if name not in local},
                    set_terms,
                    own_functions,
                ),
            )
            for local in local_scopes
            for predicate in predicates
        )
        read = frozenset().union(*(answer.read for _, answer in answers))
        decided = tuple((predicate, answer.value) for predicate, answer in answers)
        evidence = "calibration " + (
            ", ".join(f"{name} = {parameters[name]!r}" for name in parameters if name in read)
            or "(no parameters)"
        )
        if any(value is False for _, value in decided):
            condition = "; ".join(
                dict.fromkeys(
                    predicate_text(predicate) for predicate, value in decided if value is False
                )
            )
            owners = ", ".join(str(entry) for entry in item.entries if isinstance(entry, Identity))
            raise ValueError(
                f"stage {stage.name!r}, {owners}: {evidence} makes {condition} false; "
                f"parameterization requires every parameter-only obligation to hold; "
                f"write parameter values satisfying {condition} in the calibration source"
            )
        if any(value is None for _, value in decided):
            result.append(item)
            continue
        result.append(replace(item, status="established", evidence=(evidence,)))
    return tuple(result)


# --- calibration: the supports decided at the values ---


def calibrated_supports(stage, obligations, values):
    """The `law-support` conditions of a stage decided at parameter values:
    where the package knows a declared law's support at the
    values, `families.law_support`, and reads the bounds of each subject's
    declared set, the condition is established when the support lies within
    every one of those sets, with the values and the support as evidence, and
    refused when it does not; a support the package does not know, or a
    declared set whose bounds it does not read, leaves the condition
    required. Every other obligation stays as it is. The evidence and the
    refusal name the declared parameters and the derived parameters the law
    reads, the names among the symbols of its term, with their values, a
    derived parameter where `values` holds its value, as
    `calibrated_obligations` names them."""
    ctx = StageNames(stage)
    owners = {tuple(owner.subjects): owner for owner in stage_blocks_of(stage).owners}
    derived = _derived_parameters(stage)
    result = []
    for item in obligations:
        if item.condition != "law-support" or item.status != "required":
            result.append(item)
            continue
        subjects = tuple(entry.field for entry in item.entries if isinstance(entry, Identity))
        owner = owners.get(subjects)
        support = law_support(owner, values) if owner is not None else None
        declared = [ctx.sets.get(ctx.resolve(name, None)) for name in subjects]
        bounds = [endpoints(setexpr) if setexpr is not None else None for setexpr in declared]
        if support is None or any(found is None for found in bounds):
            result.append(item)
            continue
        symbols = {
            node.symbol.name
            for node in term_nodes(owner.term)
            if isinstance(node, T.Sym) and isinstance(node.symbol, T.Constant)
        }
        read = ", ".join(
            f"{name} = {values[name]!r}"
            for name in (*parameter_sets(stage), *derived)
            if name in values and name in symbols
        )
        printed = (
            f"{'[' if support.lower_closed else '('}{support.lower:.6g}, "
            f"{support.upper:.6g}{']' if support.upper_closed else ')'}"
        )
        within = all(_interval_in_interval(support, found) for found in bounds)
        sets = ", ".join(to_source(setexpr) for setexpr in declared)
        if not within:
            raise ValueError(
                f"stage {stage.name!r}, {owner.identity}: calibration {read or '(no parameters)'} "
                f"gives the distribution of {', '.join(subjects)} the support {printed}, which "
                f"lies outside the declared set {sets}; parameterization requires every "
                f"parameter-only obligation to hold; write a declared set that contains the "
                f"support, or arguments whose support the set contains"
            )
        result.append(
            replace(
                item,
                status="established",
                evidence=(
                    f"calibration {read or '(no parameters)'}; the support {printed} lies "
                    f"within {sets}",
                ),
            )
        )
    return tuple(result)
