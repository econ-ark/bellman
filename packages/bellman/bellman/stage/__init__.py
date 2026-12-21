"""The elaborated stage: the object a construction returns, what it answers
about itself, how it is printed, and how it is bound.

Its modules form four groups: the stage object; the queries, which answer
what a stage and its pieces are asked; the printed forms, which the stage
composes from its queries and `bellman.display` sets; and the binding. The
class body of `ElaboratedStage` binds the verbs of the stage, and the handles
of `pieces` call the rest. The base class of a stage version, `StageVersion`,
stands in `bellman.native`, since the fold and the construction read it.
"""

import warnings
from importlib import import_module

# Each public name of a stage and the module that defines it, in the order a
# modeler meets them (packages/bellman/README.md §1). The functions of the
# view in Model Explorer that take a stage or a trellis, or read a view of
# either, and six of the view's constants, `BOUNDARY_IDS`,
# `LAYER_ID_ENDING` and the colors the legend of Bellman Workbench reads,
# `LAYER_COLORS`, `NODE_STYLE`, `OUTPUT_STYLE` and `PERCH_COLORS`, stand in
# `bellman.trellis` too, naming the same module there: one object in two
# tables; `box_attributes` and `INITIAL_IDS` stand in this table alone.
_EXPORTS = {
    "load_stage": "bellman.factory.loading",
    "elaborate_stage": "bellman.factory.elaboration",
    "elaborate_text": "bellman.factory.elaboration",
    "make_sem_ontology": "bellman.stage.elaborated",
    "source_spans": "bellman.factory.elaboration",
    # One stage through its four levels, each an `ElaboratedStage`: the
    # object a modeler keeps under one name while the stage is bound.
    "Stage": "bellman.factory.elaboration",
    "ElaboratedStage": "bellman.stage.elaborated",
    "PopulationSample": "bellman.stage.results",
    "TransitionMatrix": "bellman.stage.results",
    "arvl": "bellman.syntax.vocabulary",
    "dcsn": "bellman.syntax.vocabulary",
    "cntn": "bellman.syntax.vocabulary",
    "method_types": "bellman.stage.method_table",
    # The tags of the catalogue a place admits, which the Methods tab of
    # Bellman Workbench offers there.
    "admitted_methods": "bellman.stage.places",
    # The typing entries of a `.bl` text located and written as text, which
    # the Methods tab of Bellman Workbench reads and writes back.
    "typing_entries": "bellman.syntax.typing_entries",
    "write_typing_entry": "bellman.syntax.typing_entries",
    "graph_refusal": "bellman.stage.grains",
    "header_line": "bellman.display.cards",
    "source_lines": "bellman.display.cards",
    # The sections of a card, which Details of Bellman Workbench prints a
    # builder's `Declared`, `Conditions` and `Method` from.
    "card_sections": "bellman.display.cards",
    "to_model_explorer": "bellman.factory.model_explorer",
    "perch_overlays": "bellman.factory.model_explorer",
    "box_attributes": "bellman.factory.model_explorer",
    "layers_to_open": "bellman.factory.model_explorer",
    "node_place": "bellman.factory.model_explorer",
    "wire_counts": "bellman.factory.model_explorer",
    "BOUNDARY_IDS": "bellman.factory.model_explorer",
    "INITIAL_IDS": "bellman.factory.model_explorer",
    "LAYER_ID_ENDING": "bellman.factory.model_explorer",
    "LAYER_COLORS": "bellman.factory.model_explorer",
    "NODE_STYLE": "bellman.factory.model_explorer",
    "OUTPUT_STYLE": "bellman.factory.model_explorer",
    "PERCH_COLORS": "bellman.factory.model_explorer",
    "explore": "bellman.factory.model_explorer",
    "write_model_explorer": "bellman.factory.model_explorer",
    # The names the classification table of Bellman Workbench reads, so that
    # its backend imports from this namespace alone: the sides a block's
    # header declares, the fields of each branch, the printer of a declared
    # set, and the words of the roles and of the primitive sets.
    "header_of": "bellman.fold.block_lines",
    # The field each listing of a block header names, read from a text
    # without the construction of the stage, which the classification table
    # reads while the construction of a text is refused.
    "header_fields": "bellman.factory.elaboration",
    "branches": "bellman.stage.stage_answers",
    "to_source": "bellman.syntax.source",
    "ROLE_WORD": "bellman.syntax.vocabulary",
    "PRIMITIVE_SETS": "bellman.syntax.vocabulary",
    # The name the reference view of Bellman Workbench reads: the mark a
    # printed name carries after its letters for each perch, by which a
    # kernel's `a≻` is the field `a`.
    "PERCH_MARK": "bellman.syntax.vocabulary",
}

_FORMER_NAMES = {"MakeStage": "Stage"}

__all__ = list(_EXPORTS)


def __getattr__(name):
    """The public name `name`, read from the module that defines it, which is
    imported on this first use; every other name is refused with an
    AttributeError, so that a submodule is still imported as one."""
    if name in _FORMER_NAMES:
        from bellman.stage.binding_verbs import former_name

        present = _FORMER_NAMES[name]
        warnings.warn(former_name(name, present), FutureWarning, stacklevel=2)
        name = present
    try:
        module_name = _EXPORTS[name]
    except KeyError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
    return getattr(import_module(module_name), name)


def __dir__():
    return sorted(set(globals()) | set(__all__))
