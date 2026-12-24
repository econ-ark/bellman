"""Methods: the catalogue of method words, the tasks of a stage that admit
each word, `methodize` and the sources and entries that it refuses, the
pieces, cards and signatures that hold a bound method, the settings that a
method reads, and the typing entries of a methods file."""

import warnings
from dataclasses import FrozenInstanceError

import pytest
from application_files import (
    BUFFER_STOCK_BASELINE_CALIBRATION,
    BUFFER_STOCK_SETTINGS,
    ROOT,
    WORKER_CONS_FILE,
)
from stage_builders import (
    method_argument,
    methodized_by,
    stage_addresses,
    stage_from_text,
)
from stage_texts import (
    CONDITIONAL_PLACE,
    addition_of_text,
    branching_text,
    bundles_text,
    methods_addition,
    two_nodes_text_with_changes,
)

from bellman.refusals import ConstructionError, TargetError
from bellman.stage import (
    admitted_methods,
    elaborate_stage,
    load_stage,
    method_types,
    typing_entries,
    write_typing_entry,
)
from bellman.stage.binding_verbs import configure, methodize
from bellman.stage.boxes import handlers_around

# the methods file of the consumption stage of the cons-port application,
# whose header types the policy builder's method, grid and handler
CONS_PORT_METHODS = ROOT / "applications/cons-port/declaration/stages/cons/methods.bl"


def test_a_line_marked_node_adds_no_variable_to_the_listing_of_its_perch(sa_savings):
    # the certainty equivalent CE of sa_savings.bl is written by a line marked
    # !node in the block cntn_to_dcsn, which writes V at the decision perch
    assert "CE" not in sa_savings.dcsn.list()


def test_a_bound_method_names_its_functions_on_their_own_perch(
    buffer_stock, buffer_stock_methodized
):
    assert "c" not in buffer_stock.cntn.list()
    with pytest.raises(KeyError):
        buffer_stock.cntn["c"]
    stage = buffer_stock_methodized
    candidate, resources = (stage.cntn[name] for name in ("c", "m"))
    policy = stage.dcsn["c"]
    assert str(resources.func.math).splitlines()[0] == "𝑚≻ : (a : Xa) → Xm"
    assert candidate.args[0].identity == resources.args[0].identity == stage.cntn["a"].identity
    assert candidate.func.math.sort.coordinates == (stage.cntn["a"].identity,)
    assert policy.args[0].identity == stage.dcsn["m"].identity


def test_method_function_attachments_are_specific_to_their_perch(buffer_stock_methodized):
    stage = buffer_stock_methodized.bind(BUFFER_STOCK_BASELINE_CALIBRATION)
    stage = stage.bind(ROOT / BUFFER_STOCK_SETTINGS)
    candidate, resources = (stage.cntn[name] for name in ("c", "m"))
    stage.supply({candidate.func: lambda a: a + 1, resources.func: lambda a: 2 * a + 1})
    assert (candidate.func(2), resources.func(2)) == (3, 5)
    assert stage.dcsn.list()["c"] == ("control", "never supplied")
    stage.discard(candidate.func)
    assert (stage.cntn.list()["c"][1], stage.cntn.list()["m"][1]) == ("discarded", "filled")


# The catalogue of method words


def test_the_catalogue_holds_linear_root_find_and_valuemax_and_no_other_spelling_of_them():
    tags = tuple(method_types)
    assert {"!Linear", "!root-find", "!valuemax"} <= set(tags)
    assert not {"!linear", "!rootfind", "!value-iteration"}.intersection(tags)


@pytest.mark.parametrize("tag", list(method_types))
def test_a_row_of_the_catalogue_is_a_mapping_of_what_it_admits_and_its_keywords(tag):
    row = method_types[tag]
    assert tag.startswith("!")
    assert tuple(row) == ("admits", "keywords")
    assert dict(row) == {"admits": row.admits, "keywords": row.keywords}
    assert row.admits


@pytest.mark.parametrize("tag", list(method_types))
def test_a_row_of_the_catalogue_is_a_frozen_value(tag):
    row = method_types[tag]
    assert isinstance(hash(row), int)
    with pytest.raises((AttributeError, FrozenInstanceError, TypeError)):
        row.admits = ()
    with pytest.raises(TypeError):
        row.keywords["other"] = object()


@pytest.mark.parametrize("tag", list(method_types))
def test_the_card_of_a_row_of_the_catalogue_is_at_most_78_characters_wide(tag):
    row = method_types[tag]
    assert all(len(line) <= 78 for line in str(row).splitlines())


@pytest.mark.parametrize("tag", [tag for tag in method_types if method_types[tag].keywords])
def test_each_keyword_of_a_row_prints_alike_by_repr_and_by_str(tag):
    row = method_types[tag]
    assert all(repr(keyword) == str(keyword) for keyword in row.keywords.values())


@pytest.mark.parametrize(
    "written, tag",
    [("!gauss_hermite", "!gauss-hermite"), ("!monte_carlo", "!monte-carlo")],
    ids=("gauss-hermite", "monte-carlo"),
)
def test_a_tag_written_with_an_underscore_reads_the_row_of_its_hyphenated_tag(written, tag):
    # a stage file writes a hyphenated tag with underscores
    assert method_types[written] is method_types[tag]


# `n_<shock>` is one keyword for each shock of the expectation at which the
# quadrature is typed, `n_Ψ` and `n_θ` at `E_Ψ_θ`
@pytest.mark.parametrize(
    "tag, keywords",
    [
        ("!gauss-hermite", [("n_<shock>", "positive integer", True)]),
        ("!monte-carlo", [("n_paths", "positive integer", False), ("seed", "seed", False)]),
        ("!valuemax", [("tol", "positive real", False), ("n_c", "positive integer", False)]),
    ],
    ids=("gauss-hermite", "monte-carlo", "valuemax"),
)
def test_a_row_lists_each_keyword_with_its_kind_and_whether_it_is_required(tag, keywords):
    listed = method_types[tag].keywords.items()
    assert [(name, keyword.kind, keyword.required) for name, keyword in listed] == keywords


# the condition that a method needs, such as the grid line that `!egm`
# needs, is checked where the method is typed, so a card holds no
# derivation, statement or citation of it, such as `Theorem 2`
@pytest.mark.parametrize(
    "tag, printed, not_printed",
    [
        (
            "!gauss-hermite",
            ("METHOD !gauss-hermite", "\nAdmits\n", "\nKeywords\n", "\nGrid\n"),
            ("requires", "claim"),
        ),
        ("!egm", ("\nAdmits\n", "argmax"), ("Derivation", "Theorem 2")),
    ],
    ids=("gauss-hermite", "egm"),
)
def test_the_card_of_a_row_prints_what_the_method_admits_and_no_derivation(
    tag, printed, not_printed
):
    card = str(method_types[tag])
    assert [phrase for phrase in printed if phrase not in card] == []
    assert [word for word in not_printed if word in card] == []


# The tasks of a stage and the words that each admits


def test_the_tasks_of_cons_are_its_builders_lines_operators_and_definitions_with_kinds(cons):
    addresses = stage_addresses(cons)
    assert addresses == [
        "arvl_to_dcsn",
        "dcsn_to_cntn",
        "cntn_to_dcsn",
        "cntn_to_dcsn.value",
        "cntn_to_dcsn.marginal",
        "cntn_to_dcsn.evaluate",
        "cntn_to_dcsn.evaluate[V]",
        "cntn_to_dcsn.evaluate[D_{m_d}V]",
        "dcsn_to_arvl",
        "dcsn_to_arvl.value",
        "dcsn_to_arvl.evaluate",
        "dcsn_to_arvl.evaluate[V[<]]",
        "policy",
        "policy.optimality",
        "policy.optimality.argmax",
        "policy.argmax",
        "policy.evaluate",
        "policy.evaluate[c]",
        "argmax",
        "𝑢",
        "𝑑𝑢",
        "Γ",
    ]
    kinds = {row["address"]: row["kind"] for row in cons.tasks()}
    assert (
        kinds["cntn_to_dcsn"],
        kinds["policy"],
        kinds["policy.optimality.argmax"],
        kinds["policy.evaluate[c]"],
        kinds["𝑢"],
    ) == ("builder", "builder", "operator argmax", "operator evaluate", "definition")


def test_a_task_that_a_stage_lists_is_a_frozen_mapping_of_its_address_and_kind(cons):
    rows = cons.tasks()
    assert rows and {"address", "kind"} == set(rows[0])
    with pytest.raises(TypeError):
        rows[0]["kind"] = "changed"


def test_the_listing_of_tasks_answers_under_its_former_name_with_one_warning(cons):
    with pytest.warns(FutureWarning) as caught:
        former = cons.places()
    assert [str(warning.message) for warning in caught] == [
        "stage.places() is a former name, which a later release removes; write stage.tasks()"
    ]
    assert [dict(row) for row in former] == [dict(row) for row in cons.tasks()]
    assert "tasks" in dir(cons) and "places" not in dir(cons)


# a builder of a stage, a method word that it admits, and words that it
# does not answer: two that admit only an operator and, in the last two
# rows, the former name of the word admitted
@pytest.mark.parametrize(
    "stage_name, address, admitted, not_admitted",
    [
        ("cons", "arvl_to_dcsn", ("!deterministic",), ("!Linear", "!gauss_hermite")),
        ("cons", "policy", ("!egm",), ("!Linear", "!gauss_hermite")),
        ("cons", "cntn_to_dcsn", ("!valuemax",), ("!Linear", "!gauss_hermite", "!vfi")),
        ("tenure", "policy", ("!argmax",), ("!Linear", "!gauss_hermite", "!max")),
    ],
    ids=("cons-arrival", "cons-policy", "cons-decision", "tenure-policy"),
)
def test_admitted_methods_answers_at_a_builder_the_words_whose_row_admits_a_builder(
    request, stage_name, address, admitted, not_admitted
):
    words = admitted_methods(request.getfixturevalue(stage_name), address)
    assert [word for word in admitted if word not in words] == []
    assert set(not_admitted).isdisjoint(words)


def test_admitted_methods_answers_the_representations_at_an_object_of_an_evaluation(cons):
    assert admitted_methods(cons, "cntn_to_dcsn.evaluate[V]") == (
        "!Linear",
        "!pchip",
        "!closed_form",
    )


def test_admitted_methods_answers_at_an_expectation_each_word_that_admits_its_operator(tenure):
    expectations = tuple(
        tag.replace("-", "_")
        for tag in method_types
        if ("operator", "E") in method_types[tag]["admits"]
    )
    assert admitted_methods(tenure, "E_ε") == expectations
    assert "!gauss_hermite" in admitted_methods(tenure, "E_ε")


# the branching stage, the text `BRANCHING` of `bellman.refusal_examples`, is
# the smallest stage whose decision chooses between two branches
@pytest.fixture(scope="module")
def branching_with_two_derivatives():
    """The branching stage whose decision value statement is followed by a
    derivative line that holds the derivative operator twice."""
    choice_value = "    V = (V_w[>], V_r[>])[d]                :: [id=choice_value]\n"
    marginal = "    D_{a_d}V = (D_{a_w}V_w[>], D_{a_r}V_r[>])[d]  :: [id=marginal]\n"
    return stage_from_text(branching_text((choice_value, choice_value + marginal)))


def test_a_line_that_holds_the_derivative_operator_twice_is_one_task_admitting_none(
    branching_with_two_derivatives,
):
    stage = branching_with_two_derivatives
    assert admitted_methods(stage, "cntn_to_dcsn.marginal.D") == ()
    assert stage_addresses(stage).count("cntn_to_dcsn.marginal.D") == 1


def test_admitted_methods_answers_at_a_line_of_a_branch_and_refuses_a_name_that_is_no_task(
    branching_with_two_derivatives,
):
    stage = branching_with_two_derivatives
    assert isinstance(admitted_methods(stage, "dcsn_to_cntn.work.working"), tuple)
    with pytest.raises(TargetError):
        admitted_methods(stage, "no_such_block")


# `methodize`: the condition `euler-eligibility`, a second call, refusals of
# additions, entries and method words, and keyword arguments of a method word


# an entry of a solution method on the consumption stage, and how often the
# stage then lists the condition of the methods that work from the Euler
# equation
@pytest.mark.parametrize(
    "entry, listed",
    [
        ("policy.method : !euler_root", 1),
        ("policy.method : !time_iteration", 1),
        ("policy.method : !argmax", 0),
        ("cntn_to_dcsn.method : !valuemax", 0),
    ],
    ids=("euler-root", "its-former-name", "argmax", "valuemax"),
)
def test_the_root_of_the_euler_equation_requires_euler_eligibility_and_a_maximization_does_not(
    cons, entry, listed
):
    with warnings.catch_warnings():
        # the case of the former name warns, which another test reads
        warnings.simplefilter("ignore", FutureWarning)
        stage = methodized_by(cons, entry)
    held = [item.status for item in stage.obligations() if item.condition == "euler-eligibility"]
    assert held == ["required"] * listed


def test_a_second_call_of_methodize_replaces_every_method_of_the_first(cons, cons_sources):
    stage = methodize(cons, cons_sources["methods"])
    assert list(stage.methods) == [
        "arvl_to_dcsn",
        "dcsn_to_cntn",
        "cntn_to_dcsn.evaluate",
        "policy",
    ]
    stage = methodize(stage, methods_addition("cons", "cntn_to_dcsn.method : !valuemax"))
    assert list(stage.methods) == ["cntn_to_dcsn"]
    assert str(stage.methods["cntn_to_dcsn"]) == "!valuemax"
    assert list(stage.builder.policy.list()) == list(cons.builder.policy.list())


def test_a_second_call_of_methodize_types_a_task_anew(cons):
    grid = (
        "n_m : ℕ",
        "m_min : ℝ₊",
        "m_max : ℝ₊",
        "cntn_to_dcsn.evaluate.grid : !Cartesian(m_d=(m_min, m_max, n_m))",
    )
    linear = methods_addition("cons", "cntn_to_dcsn.evaluate.method : !Linear", *grid)
    pchip = methods_addition("cons", "cntn_to_dcsn.evaluate.method : !pchip", *grid)
    methodized = methodize(methodize(cons, linear), pchip)
    assert (
        str(methodized.methods)
        == "cntn_to_dcsn.evaluate   !pchip   !Cartesian(m_d=(m_min, m_max, n_m))"
    )


def test_methodize_refuses_an_addition_that_names_another_stage(cons):
    with pytest.raises(ConstructionError) as refused:
        methodize(cons, {"text": "@methods: port\n", "origin": "port.methods.bl"})
    assert refused.value.rule == "metadata-mismatch"
    assert str(refused.value).startswith("port.methods.bl:1:1")
    phrases = (
        "the addition names the stage 'port', and the stage file names itself 'cons'",
        "an addition's first line is `@methods: <stage>`",
    )
    assert [phrase for phrase in phrases if phrase not in str(refused.value)] == []


@pytest.fixture(scope="module")
def cons_methods_text(cons_sources):
    """The text of the methods file of `cons`."""
    return cons_sources["methods"].read_text(encoding="utf-8")


# an entry of the methods file of `cons` as written, the entry or entries
# that replace it, and the rule and the words of the refusal
@pytest.mark.parametrize(
    "written, rewritten, rule, phrases",
    [
        pytest.param(
            "arvl_to_dcsn.method : !deterministic\n",
            "nowhere.method : !deterministic\n",
            "name-in-scope",
            (
                "'nowhere' is no block, no definition and no operator",
                "the blocks are arvl_to_dcsn, dcsn_to_cntn, cntn_to_dcsn, dcsn_to_arvl, policy",
            ),
            id="a-name-that-is-no-block-definition-or-operator",
        ),
        pytest.param(
            "cntn_to_dcsn.evaluate.method : !Linear\n",
            "cntn_to_dcsn.nowhere.method : !Linear\n",
            "name-in-scope",
            ("`cntn_to_dcsn.nowhere`, which is no task of the block 'cntn_to_dcsn'",),
            id="no-task-of-a-block",
        ),
        pytest.param(
            "arvl_to_dcsn.method : !deterministic\n",
            "arvl_to_dcsn.method : !deterministic\narvl_to_dcsn.method : !identity\n",
            "declared-twice",
            ("the component `method` of block 'arvl_to_dcsn' is written twice",),
            id="one-component-written-twice",
        ),
    ],
)
def test_methodize_refuses_an_entry_at_no_task_or_a_component_written_twice(
    cons, cons_methods_text, tmp_path, written, rewritten, rule, phrases
):
    assert cons_methods_text.count(written) == 1
    path = tmp_path / "methods.bl"
    path.write_text(cons_methods_text.replace(written, rewritten), encoding="utf-8")
    with pytest.raises(ConstructionError) as refused:
        methodize(cons, path)
    assert (refused.value.rule, refused.value.file) == (rule, str(path))
    assert [phrase for phrase in phrases if phrase not in str(refused.value)] == []


def test_methodize_refuses_a_mapping_that_holds_no_text_of_an_addition(cons):
    with pytest.raises(TypeError, match="an addition is the path of a `.bl` file"):
        methodize(cons, {"stage": "cons", "methods": [{"on": "policy", "method": "egm"}]})


@pytest.mark.parametrize(
    "name, text, phrase",
    [
        ("methods.yml", "methods: [{on: policy, method: egm}]\n", "is no `.bl` file"),
        ("absent.bl", None, "cannot be read"),
    ],
    ids=("a-yaml-file", "a-file-that-does-not-exist"),
)
def test_methodize_refuses_a_file_that_is_no_readable_addition(cons, tmp_path, name, text, phrase):
    path = tmp_path / name
    if text is not None:
        path.write_text(text, encoding="utf-8")
    with pytest.raises(ConstructionError, match=phrase) as refused:
        methodize(cons, path)
    assert refused.value.rule == "readable-form" and str(path) in str(refused.value)


# an entry that types a method word at a task of a kind that the word's row
# does not admit, and the words of the refusal: the address of the task, its
# kind and the kinds that the row admits
@pytest.mark.parametrize(
    "entry, words",
    [
        pytest.param(
            "policy.method : !gauss_hermite",
            ("`policy`", "kind builder", "admits operator E"),
            id="a-quadrature-at-a-builder",
        ),
        pytest.param(
            "cntn_to_dcsn.value.method : !egm",
            ("`cntn_to_dcsn.value`", "kind statement", "admits builder, operator argmax"),
            id="egm-at-a-line",
        ),
        pytest.param(
            "cntn_to_dcsn.evaluate.method : !valuemax",
            ("`cntn_to_dcsn.evaluate`", "kind operator evaluate", "admits builder"),
            id="valuemax-at-an-evaluation",
        ),
    ],
)
def test_a_method_word_at_a_task_of_a_kind_that_its_row_does_not_admit_is_refused(
    cons, entry, words
):
    with pytest.raises(ConstructionError) as refused:
        methodize(cons, methods_addition("cons", entry))
    assert (refused.value.rule, refused.value.stage) == ("method-admission", cons.name)
    assert [word for word in words if word not in str(refused.value)] == []


@pytest.mark.parametrize(
    "word",
    ["unknown_method", "linear", "rootfind", "value_iteration"],
    ids=(
        "a-word-of-no-row",
        "linear-in-lower-case",
        "root-find-without-its-hyphen",
        "vfi-spelled-out",
    ),
)
def test_a_method_word_that_no_row_of_the_catalogue_holds_is_refused(cons, word):
    with pytest.raises(ConstructionError) as refused:
        methodize(cons, methods_addition("cons", f"policy.method : !{word}"))
    assert refused.value.rule == "syntax"
    assert f"`!{word}`, which no row of the catalogue holds" in str(refused.value)


def test_policy_lines_added_without_a_solution_method_cannot_define_the_policy_again(corpus_path):
    again = {
        "text": "@methods: cons\n[id=policy] {\n    c = 𝑑𝑢(1)    :: [id=again]\n}\n",
        "origin": "again.bl",
    }
    # policy lines that an addition writes without a solution method stand
    # beside the declared maximization
    with pytest.raises(ConstructionError) as refused:
        elaborate_stage(load_stage(corpus_path("cons"), [again]))
    assert refused.value.rule == "defined-once"
    assert refused.value.address == "policy.again"
    assert "policy" in refused.value.message


# a line of an addition to the perfect-foresight stage that the parser cannot
# read, the words of the reason of its refusal, and whether the line writes
# the word `if`, at which the refusal gives the advice on where a conditional
# stands
UNREADABLE_LINES = {
    "a-conditional-inside-a-formula": (
        "κ := 1 + if Γ < R then 1 else 2\n",
        "the file writes `Γ` here",
        True,
    ),
    "a-conditional-without-else": (
        "κ := if Γ < R then 1\n",
        "the language admits `else` at this place",
        True,
    ),
    "a-formula-that-ends-early": ("κ := 1 +\n", "the line ends here", False),
}


@pytest.mark.parametrize(
    "line, reason, conditional", list(UNREADABLE_LINES.values()), ids=list(UNREADABLE_LINES)
)
def test_methodize_refuses_an_addition_that_the_parser_cannot_read_at_its_line(
    derived_parameter_stages, line, reason, conditional
):
    methods = {"text": f"@methods: perfect_foresight\n{line}", "origin": "m.bl"}
    with pytest.raises(ConstructionError) as refused:
        methodize(derived_parameter_stages.stage(), methods)
    error = refused.value
    assert (error.rule, error.file, error.line) == ("syntax", "m.bl", 2)
    assert reason in error.parts.why and line.rstrip("\n") in error.parts.what
    assert (error.write == CONDITIONAL_PLACE) == conditional


@pytest.mark.parametrize(
    "line", [line for line, _, _ in UNREADABLE_LINES.values()], ids=list(UNREADABLE_LINES)
)
def test_methodize_refuses_an_unreadable_addition_in_the_words_of_elaborate_stage(
    derived_parameter_stages, line
):
    methods = {"text": f"@methods: perfect_foresight\n{line}", "origin": "m.bl"}
    with pytest.raises(ConstructionError) as refused:
        methodize(derived_parameter_stages.stage(), methods)
    error = refused.value
    with pytest.raises(ConstructionError) as elaborated:
        elaborate_stage(
            {
                "stage": {
                    "text": derived_parameter_stages.text,
                    "origin": derived_parameter_stages.origin,
                },
                "calibration": {},
                "settings": {},
                "methods": [methods],
            }
        )
    assert str(elaborated.value) == str(error)


@pytest.fixture(scope="module")
def accepted_options(cons):
    """`cons` with the keyword `option` of `!Linear` written as the declared
    setting `choice`, and `cons` with it written as the string `"literal"`."""
    stage_with_the_setting = methodize(
        cons,
        {
            "text": (
                "@methods: cons\nchoice : ℕ\npolicy.evaluate.method : !Linear(option=choice)\n"
            ),
            "origin": "keywords.methods.bl",
        },
    )
    stage_with_the_string = methodize(
        cons,
        {
            "text": '@methods: cons\npolicy.evaluate.method : !Linear(option="literal")\n',
            "origin": "keywords.methods.bl",
        },
    )
    return stage_with_the_setting, stage_with_the_string


# the value of the keyword `option` of `!Linear` at `policy.evaluate`, and
# the rule and the words of its refusal
@pytest.mark.parametrize(
    "value, rule, phrase",
    [
        pytest.param("missing", "name-in-scope", "missing", id="an-undeclared-name"),
        pytest.param(
            '("a", !foo(inner=missing))',
            "name-in-scope",
            "missing",
            id="an-undeclared-name-inside-a-method-word",
        ),
        pytest.param("2", "method-setting-declared", "writes the number 2", id="a-number"),
        pytest.param(
            '("a", 2)', "method-setting-declared", "writes the number 2", id="a-number-in-a-tuple"
        ),
        pytest.param(
            "!foo(inner=2)",
            "method-setting-declared",
            "writes the number 2",
            id="a-number-inside-a-method-word",
        ),
    ],
)
def test_a_keyword_argument_reads_declared_names_and_quoted_strings_and_no_number(
    cons, accepted_options, value, rule, phrase
):
    stage_with_the_setting, stage_with_the_string = accepted_options
    addition = {
        "text": f"@methods: cons\npolicy.evaluate.method : !Linear(option={value})\n",
        "origin": "keywords.methods.bl",
    }
    with pytest.raises(ConstructionError) as refused:
        methodize(cons, addition)
    error = refused.value
    assert error.rule == rule
    assert error.file == "keywords.methods.bl" and error.line == 2
    assert error.address == "policy.evaluate"
    assert error.column is not None and error.write
    assert phrase in error.message
    assert method_argument(stage_with_the_setting.methods["policy.evaluate"], "option") == "choice"
    assert "policy.evaluate" in stage_with_the_string.methods
    assert (
        method_argument(stage_with_the_string.methods["policy.evaluate"], "option") == '"literal"'
    )


# The pieces, cards and signatures that hold a bound method


def test_a_method_typed_at_the_argmax_of_a_policy_line_is_held_by_the_box_of_that_argmax(
    ez_savings,
):
    # the box that realizes the argmax of a named line is the row `Argmax`
    # that the line forms, and the table of methods reads the box from that
    # row, so the entry's address and the box name one task
    methodized = methodize(
        ez_savings,
        methods_addition("ez_savings", "policy.objective.argmax.method : !golden_section"),
    )
    assert list(methodized.methods) == ["policy.objective.argmax"]
    argmax = methodized.builder.policy["objective:Argmax"]
    assert [str(held) for held in argmax.methods.values()] == ["!golden_section"]
    assert "!golden_section" in str(argmax)
    assert "policy.objective.argmax" in str(methodized.view())


# a piece of `cons` with its methods file, and the addresses of the methods
# typed within it, in their order
@pytest.mark.parametrize(
    "piece, addresses",
    [
        pytest.param(
            lambda stage: stage.builder.bwd,
            ["cntn_to_dcsn.evaluate", "policy"],
            id="the-backward-builders-graph",
        ),
        pytest.param(
            lambda stage: stage.builder.fwd,
            ["arvl_to_dcsn", "dcsn_to_cntn"],
            id="the-forward-builders-graph",
        ),
        pytest.param(
            lambda stage: stage.builder["cntn", "dcsn"],
            ["cntn_to_dcsn.evaluate"],
            id="the-decision-builder",
        ),
        pytest.param(
            lambda stage: stage.initial.backward["cntn_to_dcsn"],
            ["cntn_to_dcsn.evaluate"],
            id="the-block-of-the-decision-builder",
        ),
        pytest.param(
            lambda stage: stage.builder["cntn", "dcsn"].primitives["cntn_to_dcsn:Evaluation"],
            ["cntn_to_dcsn.evaluate"],
            id="the-evaluation-of-the-decision-builder",
        ),
        pytest.param(
            lambda stage: stage.builder.bwd["cntn_to_dcsn"]["Aggregation"],
            [],
            id="the-aggregation-of-the-decision-builder",
        ),
        pytest.param(
            lambda stage: stage.initial.backward["cntn_to_dcsn"]["cntn_to_dcsn.value"],
            [],
            id="the-value-line-of-the-block",
        ),
        pytest.param(
            lambda stage: stage.initial.backward["cntn_to_dcsn"]["cntn_to_dcsn.marginal"],
            [],
            id="the-derivative-line-of-the-block",
        ),
        pytest.param(
            lambda stage: stage.builder["dcsn", "arvl"], [], id="the-backward-arrival-builder"
        ),
        pytest.param(
            lambda stage: stage.arvl.builder.bwd["Aggregation"],
            [],
            id="the-aggregation-of-the-backward-arrival-builder",
        ),
    ],
)
def test_each_piece_of_a_stage_answers_the_methods_typed_within_it(
    cons_methodized, piece, addresses
):
    assert list(piece(cons_methodized).methods) == addresses


def test_the_policy_method_is_held_by_its_builder_and_the_initial_diagrams_and_by_no_row(
    cons_methodized,
):
    stage = cons_methodized
    assert str(stage.builder.policy.methods["policy"]) == (
        '!egm   !Cartesian(a=(a_min, a_max, n_a))   "cons-port:egm"'
    )
    assert stage.initial.methods["policy"].word == "!egm"
    assert all(stage.builder.policy[key].methods == {} for key in stage.builder.policy.list())


def test_the_signature_of_an_evaluation_prints_its_method_grid_and_handler(cons_methodized):
    stage = cons_methodized
    evaluation = stage.builder["cntn", "dcsn"].primitives["cntn_to_dcsn:Evaluation"]
    assert str(evaluation.signature()).splitlines()[2:] == [
        "method     !Linear",
        "grid       !Cartesian(m_d=(m_min, m_max, n_m))",
        'handler    "cons-port:_make_interp"',
    ]


def test_a_method_is_read_by_its_address_or_by_the_name_of_the_box_that_realizes_it(
    cons_methodized,
):
    stage = cons_methodized
    assert stage.methods["cntn_to_dcsn:Evaluation"] is stage.methods["cntn_to_dcsn.evaluate"]


def test_the_methods_file_of_cons_binds_a_handler_beside_the_method_where_one_is_written(
    cons_methodized,
):
    assert str(cons_methodized.methods["dcsn_to_cntn"]) == '"cons-port:transition_fwd"'
    assert str(cons_methodized.methods["policy"]) == (
        '!egm   !Cartesian(a=(a_min, a_max, n_a))   "cons-port:egm"'
    )


def test_a_keyword_argument_prints_the_value_of_the_setting_that_it_names(cons):
    settingized = configure(
        methodize(
            cons,
            methods_addition(
                "cons",
                "points : ℕ",
                "tolerance : ℝ₊₊",
                "policy.method : !valuemax(n_c=points, tol=tolerance)",
            ),
        ),
        {"n_c": 17, "points": 8000, "tol": 3, "tolerance": 1e-06},
    )
    card = str(settingized.builder.policy.math)
    assert "n_c = 8000" in card and "tol = 1e-06" in card
    assert "n_c = 17" not in card and "tol = 3" not in card


def test_a_setting_that_no_method_names_leaves_the_grid_on_the_card_as_written(cons_specified):
    specified = configure(cons_specified, {"orders": 17})
    card = str(specified.builder.bwd["cntn_to_dcsn"].math)
    assert "!Cartesian(m_d=(m_min, m_max, n_m))" in card and "orders = 17" not in card


# The stage `bundles` of the support module `stage_texts` is a small stage
# whose arrival builder takes the expectation over two shocks `y` and `z`.
# The two value statements below replace the lines of its arrival builder:
# both take the expectation over the pair of shocks, the second also as an
# iterated expectation, so that the tasks `E_y_z`, `E_y` and `E_z` reach one
# merged box. A derivative line forms no box, so the stage carries a second
# value `W`, with a value statement in the decision builder too.
TWO_VALUE_LINES = {
    "arrival": (
        "    V[<] = E_{y,z}(V)                     :: [id=value]\n"
        "    W[<] = E_{y,z}(R*W) + E_{y}(E_{z}(W)) :: [id=second]\n"
    ),
    "decision": (
        "    V = c + β*V[>]                  :: [id=value]\n"
        "    W = c + β*W[>]                  :: [id=second]\n"
    ),
}


# the header of the decision builder and of the arrival builder, each as the
# stage `bundles` writes it and as it reads the second value `W`
TWO_VALUE_HEADERS = (
    (
        "(V[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu) : !dcsn]",
        "(V[>] : ℝ @ !vlu, W[>] : ℝ @ !vlu, c) : !cntn -> (V : ℝ @ !vlu, W : ℝ @ !vlu) : !dcsn]",
    ),
    (
        "[id=dcsn_to_arvl, (V) : !dcsn -> (V[<] : ℝ @ !vlu) : !arvl]",
        "[id=dcsn_to_arvl, (V, W) : !dcsn -> (V[<] : ℝ @ !vlu, W[<] : ℝ @ !vlu) : !arvl]",
    ),
)


@pytest.fixture(scope="module")
def two_values():
    """The stage `bundles` with the lines of `TWO_VALUE_LINES` and the
    headers of `TWO_VALUE_HEADERS`."""
    text = bundles_text(**TWO_VALUE_LINES)
    for written, read in TWO_VALUE_HEADERS:
        text = text.replace(written, read)
    return stage_from_text(text, "bundles.bl")


# entries of an addition to the stage `bundles` that type methods at two
# addresses reaching one box, and the words of the refusal
@pytest.mark.parametrize(
    "entries, phrases",
    [
        pytest.param(
            (
                "dcsn_to_arvl.value.E_y_z.method : !quadrature",
                "dcsn_to_arvl.second.E_y_z.method : !exact",
            ),
            (
                "which both reach the operator `E` of block 'dcsn_to_arvl'",
                "dcsn_to_arvl.value.E_y_z.method : !quadrature",
                "dcsn_to_arvl.second.E_y_z.method : !exact",
            ),
            id="the-expectations-of-two-lines-merged-into-one-box",
        ),
        pytest.param(
            (
                "n_golden : ℕ",
                "policy.argmax.method : !argmax",
                "policy.objective.argmax.method : !golden_section(n_sections=n_golden)",
            ),
            ("which both reach the operator `argmax` of block 'policy';",),
            id="the-argmax-of-the-block-and-of-its-named-line",
        ),
        pytest.param(
            ("E_y_z.method : !quadrature", "E_y.method : !exact"),
            (
                "at `E_y_z` and at `E_y`, which both reach the operator `E` of block "
                "'dcsn_to_arvl';",
            ),
            id="two-addresses-of-the-stage-that-name-no-block",
        ),
    ],
)
def test_two_entries_whose_addresses_reach_one_box_are_refused(two_values, entries, phrases):
    bundles_text_with_two_value_lines = bundles_text(**TWO_VALUE_LINES)
    assert [
        written
        for written, _ in TWO_VALUE_HEADERS
        if bundles_text_with_two_value_lines.count(written) != 1
    ] == []
    with pytest.raises(ConstructionError) as refused:
        methodize(two_values, methods_addition("bundles", *entries))
    assert refused.value.rule == "component-typed-twice"
    assert [phrase for phrase in phrases if phrase not in str(refused.value)] == []


def test_an_entry_that_names_the_operator_of_a_block_types_the_one_merged_box_of_its_lines(
    two_values,
):
    bundles_text_with_two_value_lines = bundles_text(**TWO_VALUE_LINES)
    assert [
        written
        for written, _ in TWO_VALUE_HEADERS
        if bundles_text_with_two_value_lines.count(written) != 1
    ] == []
    methodized = methodize(
        two_values, methods_addition("bundles", "dcsn_to_arvl.E_y_z.method : !quadrature")
    )
    merged = methodized.builder.bwd.primitives["dcsn_to_arvl:Expectation"]
    assert {address: str(held) for address, held in merged.methods.items()} == {
        "dcsn_to_arvl.E_y_z": "!quadrature"
    }
    assert str(merged.signature()).splitlines()[-1] == "method     !quadrature"


def test_an_evaluation_and_one_of_its_objects_cannot_both_be_typed_while_its_objects_can(
    port,
):
    with pytest.raises(ConstructionError) as refused:
        methodize(
            port,
            methods_addition(
                "port",
                "cntn_to_dcsn.evaluate.method : !Linear",
                "cntn_to_dcsn.evaluate[V].method : !pchip",
            ),
        )
    assert refused.value.rule == "component-typed-twice"
    phrases = (
        "the method component is typed twice",
        "the object `V` stored at the operator `evaluate` of block 'cntn_to_dcsn'",
    )
    assert [phrase for phrase in phrases if phrase not in str(refused.value)] == []
    methodized = methodize(
        port,
        methods_addition(
            "port",
            "cntn_to_dcsn.evaluate[V].method : !Linear",
            "cntn_to_dcsn.evaluate[D_{k_d}V].method : !pchip",
        ),
    )
    assert {address: str(held) for address, held in methodized.methods.items()} == {
        "cntn_to_dcsn.evaluate[V]": "!Linear",
        "cntn_to_dcsn.evaluate[D_{k_d}V]": "!pchip",
    }


def test_builders_graphs_and_initial_diagrams_list_their_directional_handlers(port):
    stage = methodized_by(
        port,
        'dcsn_to_cntn.handler : "forward"\n'
        'cntn_to_dcsn.E_Ψ_θ.handler : "quadrature"\n'
        'policy.handler : "policy"',
    )
    backward = (
        {"task": "cntn_to_dcsn.E_Ψ_θ", "handler": "quadrature"},
        {"task": "policy", "handler": "policy"},
    )
    forward = ({"task": "dcsn_to_cntn", "handler": "forward"},)
    assert stage.builder.bwd.handlers() == backward
    assert stage.builder.fwd.handlers() == forward
    assert stage.builder["cntn_to_dcsn"].primitives["cntn_to_dcsn:Evaluation"].handlers() == ()
    assert stage.initial.backward.handlers() == backward
    assert stage.initial.forward.handlers() == forward


def test_the_workbench_reads_the_covering_handler_of_an_operation_box(port):
    stage = methodized_by(port, 'policy.handler : "choice"')
    box = stage.builder["policy"]["foc:Expectation:1"].box
    assert handlers_around(stage, box) == (("policy", "choice"),)


def test_an_initial_branch_lists_its_own_handlers_and_its_builders_handler():
    stage = stage_from_text(branching_text())
    parts = methodized_by(
        stage,
        'dcsn_to_cntn.work.working.handler : "first"\n'
        'dcsn_to_cntn.retire.retiring.handler : "second"',
    )
    assert parts.initial.forward["dcsn_to_cntn"]["dcsn_to_cntn.work"].handlers() == (
        {"task": "dcsn_to_cntn.work.working", "handler": "first"},
    )
    assert parts.initial.forward.sub_builders.handlers() == parts.initial.forward.handlers()
    whole = methodized_by(stage, 'dcsn_to_cntn.handler : "whole"')
    assert whole.initial.forward["dcsn_to_cntn"]["dcsn_to_cntn.work"].handlers() == (
        {"task": "dcsn_to_cntn", "handler": "whole"},
    )
    assert whole.initial.forward.sub_builders.handlers() == whole.initial.forward.handlers()


def test_unnamed_initial_lines_read_their_builders_handlers_at_each_grain(two_nodes_stage):
    stage = methodized_by(
        two_nodes_stage,
        'arvl_to_dcsn.handler : "arrival"\ndcsn_to_cntn.handler : "continuation"',
    )
    expected = (
        {"task": "arvl_to_dcsn", "handler": "arrival"},
        {"task": "dcsn_to_cntn", "handler": "continuation"},
    )
    assert stage.initial.forward.sub_builders.handlers() == expected
    assert stage.initial.forward.primitives.handlers() == expected


def test_a_shared_expectation_handler_is_listed_at_both_initial_lines(bound_port_cons_trellis):
    stage = bound_port_cons_trellis["periods"][0]["stages"]["port"]
    initial = stage.initial.backward
    expected = ({"task": "cntn_to_dcsn.E_Ψ_θ", "handler": "cons-port:gauss_hermite"},)
    builder = initial["cntn_to_dcsn"]
    assert builder["value"].handlers() == builder["envelope"].handlers() == expected
    assert initial.sub_builders.handlers() == initial.primitives.handlers() == initial.handlers()


def test_a_node_handler_covers_its_expectation_and_evaluation(two_nodes_stage):
    stage = methodized_by(
        two_nodes_stage,
        'cntn_to_dcsn.first.handler : "example:node"',
    )
    expected = ({"task": "cntn_to_dcsn.first", "handler": "example:node"},)
    assert stage.builder["cntn_to_dcsn"].primitives["first:Expectation:1"].handlers() == expected
    assert stage.builder["cntn_to_dcsn"].primitives["first:Evaluation"].handlers() == expected
    assert stage.builder["cntn_to_dcsn"].primitives["second:Evaluation"].handlers() == ()


def test_an_evaluation_lists_the_separate_handlers_of_its_stored_objects(port):
    stage = methodized_by(
        port,
        'cntn_to_dcsn.evaluate[V].handler : "value"\n'
        'cntn_to_dcsn.evaluate[D_{k_d}V].handler : "marginal"',
    )
    assert stage.builder["cntn_to_dcsn"].primitives["cntn_to_dcsn:Evaluation"].handlers() == (
        {"task": "cntn_to_dcsn.evaluate[V]", "handler": "value"},
        {"task": "cntn_to_dcsn.evaluate[D_{k_d}V]", "handler": "marginal"},
    )


def test_an_operations_own_handler_is_excluded_from_its_enclosing_handlers(port):
    stage = methodized_by(port, 'cntn_to_dcsn.E_Ψ_θ.handler : "quadrature"')
    box = stage.builder["cntn_to_dcsn"]["value:Expectation:1"].box
    assert handlers_around(stage, box) == ()


def test_an_operation_lists_the_handlers_of_each_line_it_realizes(worker_cons):
    stage = methodized_by(worker_cons, (ROOT / WORKER_CONS_FILE).with_name("methods.bl"))
    assert stage.builder["policy"].primitives["cand_value:Aggregation"].handlers() == (
        {"task": "policy.endoggrid", "handler": "asva:make_egm_1d"},
        {"task": "policy.cand_value", "handler": "asva:make_egm_1d"},
    )
    assert stage.builder["policy"].primitives["envelope:Pullback"].handlers() == (
        {"task": "policy.upper_env", "handler": "dcsmm:EGM_UE"},
    )


def test_each_expectation_in_one_line_lists_only_its_own_handler():
    stage = stage_from_text(
        two_nodes_text_with_changes(
            backward="    V = E_{y}(y) + E_{y,z}(β*V[>])\n",
            objective="E_{y}(y) + E_{y,z}(β*V[>])",
        )
    )
    stage = methodized_by(
        stage,
        'policy.objective.E_y.handler : "first"\npolicy.objective.E_y_z.handler : "second"',
    )
    assert stage.builder["policy"].primitives["objective:Expectation:1"].handlers() == (
        {"task": "policy.objective.E_y", "handler": "first"},
    )
    assert stage.builder["policy"].primitives["objective:Expectation:2"].handlers() == (
        {"task": "policy.objective.E_y_z", "handler": "second"},
    )


# `configure`: the settings that a method reads


@pytest.fixture(scope="module")
def cons_with_valuemax_settings(cons):
    """`cons` with `!valuemax` on its policy builder, its settings declared on
    wide sets, so that the keyword's own kind, not the set, refuses a value."""
    return methodize(
        cons,
        methods_addition(
            "cons",
            "points : ℝ",
            "tolerance : [-inf, inf]",
            "policy.method : !valuemax(n_c=points, tol=tolerance)",
        ),
    )


# the settings of the stage `cons_with_valuemax_settings`, and the rule, the
# words and the address of their refusal; a setting with no value is
# addressed by the line of the addition that declares it
@pytest.mark.parametrize(
    "settings, rule, phrase, address",
    [
        pytest.param(
            {"tolerance": 1e-6},
            "setting-unvalued",
            "points",
            "cons.methods.bl:2",
            id="a-count-without-a-value",
        ),
        pytest.param(
            {"points": -5, "tolerance": 1e-6},
            "method-option-value",
            "positive integer",
            "policy",
            id="a-negative-count",
        ),
        pytest.param(
            {"points": 8, "tolerance": float("inf")},
            "method-option-value",
            "positive real",
            "policy",
            id="an-infinite-tolerance",
        ),
        pytest.param(
            {"points": 8, "tolerance": -1.0},
            "method-option-value",
            "positive real",
            "policy",
            id="a-negative-tolerance",
        ),
    ],
)
def test_configure_takes_only_a_value_of_its_kind_for_each_keyword_argument_of_valuemax(
    cons_with_valuemax_settings, settings, rule, phrase, address
):
    methodized = cons_with_valuemax_settings
    with pytest.raises(ConstructionError, match=phrase) as refused:
        configure(methodized, {"settings": settings})
    assert (refused.value.rule, refused.value.stage, refused.value.address) == (
        rule,
        "cons",
        address,
    )
    settingized = configure(methodized, {"settings": {"points": 8, "tolerance": 1e-6}})
    assert settingized.bindings.settings["points"] == 8


@pytest.fixture(scope="module")
def cons_with_a_grid_of_resources(cons):
    """`cons` with a grid of resources at its decision builder, its settings
    declared on ℤ and ℝ so that the grid's checks refuse a count or a bound."""
    return methodize(
        cons,
        methods_addition(
            "cons",
            "n_m : ℤ",
            "m_min : ℝ",
            "m_max : ℝ",
            "cntn_to_dcsn.evaluate.method : !Linear",
            "cntn_to_dcsn.evaluate.grid : !Cartesian(m_d=(m_min, m_max, n_m))",
        ),
    )


# the settings of the stage `cons_with_a_grid_of_resources`, and the rule,
# the words and the address of their refusal; a bound that is no number of ℝ
# is refused at its declaration, on line 3 or 4 of the addition, before the
# grid is read
@pytest.mark.parametrize(
    "settings, rule, phrase, address",
    [
        pytest.param(
            {"n_m": -5, "m_min": 0.1, "m_max": 10.0},
            "grid-bounds",
            "count -5",
            "cntn_to_dcsn.evaluate",
            id="a-count-below-two",
        ),
        pytest.param(
            {"n_m": 8, "m_min": 10.0, "m_max": 1.0},
            "grid-bounds",
            "in order",
            "cntn_to_dcsn.evaluate",
            id="bounds-out-of-order",
        ),
        pytest.param(
            {"n_m": 8, "m_min": -1.0, "m_max": 10.0},
            "grid-bounds",
            "declared set",
            "cntn_to_dcsn.evaluate",
            id="a-bound-outside-the-declared-set-of-its-coordinate",
        ),
        pytest.param(
            {"n_m": 8, "m_min": float("nan"), "m_max": 10.0},
            "setting-outside-set",
            "nan",
            "cons.methods.bl:3",
            id="a-bound-that-is-no-number",
        ),
        pytest.param(
            {"n_m": 8, "m_min": 0.1, "m_max": float("inf")},
            "setting-outside-set",
            "inf",
            "cons.methods.bl:4",
            id="an-infinite-bound",
        ),
    ],
)
def test_configure_refuses_a_grid_count_below_two_or_a_bound_out_of_order_or_outside_its_set(
    cons_with_a_grid_of_resources, settings, rule, phrase, address
):
    methodized = cons_with_a_grid_of_resources
    with pytest.raises(ConstructionError, match=phrase) as refused:
        configure(methodized, {"settings": settings})
    assert (refused.value.rule, refused.value.stage, refused.value.address) == (
        rule,
        "cons",
        address,
    )


def test_methodize_refuses_a_grid_factor_on_a_coordinate_that_the_function_lacks(cons):
    with pytest.raises(ConstructionError, match="'m'.*no coordinate.*m_d") as refused:
        methodize(
            cons,
            methods_addition(
                "cons",
                "n_m : ℕ",
                "m_min : ℝ₊",
                "m_max : ℝ₊",
                "cntn_to_dcsn.evaluate.method : !Linear",
                "cntn_to_dcsn.evaluate.grid : !Cartesian(m=(m_min, m_max, n_m))",
            ),
        )
    assert refused.value.rule == "grid-coordinate"


@pytest.fixture(scope="module")
def port_with_two_node_counts(port):
    """The portfolio stage `port` with a quadrature at its expectation whose
    node counts name the settings `nodes_Ψ` and `nodes_θ`, declared on ℝ."""
    return methodize(
        port,
        methods_addition(
            "port",
            "nodes_Ψ : ℝ",
            "nodes_θ : ℝ",
            "E_Ψ_θ.method : !gauss_hermite(n_Ψ=nodes_Ψ, n_θ=nodes_θ)",
        ),
    )


# a value of the node count `nodes_Ψ` of the stage
# `port_with_two_node_counts`, and the rule and the words of its refusal; a
# list and a truth value are no numbers of ℝ and are refused at the
# declaration
@pytest.mark.parametrize(
    "value, rule, phrase",
    [
        pytest.param(0, "method-option-value", "n_Ψ.*positive integer", id="zero"),
        pytest.param([7], "setting-outside-set", "nodes_Ψ", id="a-list"),
        pytest.param(
            7.5,
            "method-option-value",
            "n_Ψ.*positive integer",
            id="a-number-that-is-not-an-integer",
        ),
        pytest.param(True, "setting-outside-set", "nodes_Ψ", id="a-truth-value"),
    ],
)
def test_configure_refuses_a_node_count_of_a_quadrature_that_is_no_positive_integer(
    port_with_two_node_counts, value, rule, phrase
):
    quadrature = port_with_two_node_counts
    with pytest.raises(ConstructionError, match=phrase) as refused:
        configure(quadrature, {"settings": {"nodes_Ψ": value, "nodes_θ": 7}})
    assert refused.value.rule == rule


def test_a_setting_that_both_node_counts_of_a_quadrature_name_is_read_as_a_node_count(
    port_with_one_node_count,
):
    quadrature = port_with_one_node_count
    with pytest.raises(ConstructionError, match="keyword 'n_Ψ': 0 is not a positive integer"):
        configure(quadrature, {"settings": {"nodes": 0}})
    settingized = configure(quadrature, {"settings": {"nodes": 7}})
    assert settingized.bindings.settings["nodes"] == 7
    assert str(settingized.settings["nodes"]) == "nodes = 7 : ℕ, read at E_Ψ_θ by !gauss_hermite"


@pytest.mark.parametrize(
    "entries, keyword",
    [
        pytest.param(
            ("nodes_Ψ : ℝ", "E_Ψ_θ.method : !gauss_hermite(n_Ψ=nodes_Ψ)"),
            "n_θ",
            id="the-node-count-of-one-shock-of-two",
        ),
    ],
)
def test_methodize_refuses_an_entry_that_omits_a_keyword_its_row_requires(port, entries, keyword):
    with pytest.raises(ConstructionError, match=f"without the keyword {keyword}") as refused:
        methodize(port, methods_addition("port", *entries))
    assert refused.value.rule == "method-admission"


def test_methodize_admits_monte_carlo_without_the_count_of_paths(port):
    stage = methodize(port, methods_addition("port", "dcsn_to_cntn.method : !monte_carlo"))
    assert str(stage.methods["dcsn_to_cntn"]) == "!monte_carlo"


def test_configure_refuses_an_infinite_minimum_probability_of_tauchen(port):
    port_with_tauchen = methodize(
        port,
        methods_addition(
            "port",
            "minimum_probability : [-inf, inf]",
            "E_Ψ_θ.method : !tauchen(min_prob=minimum_probability)",
        ),
    )
    with pytest.raises(ConstructionError, match="finite value"):
        configure(port_with_tauchen, {"settings": {"minimum_probability": float("inf")}})


@pytest.fixture(scope="module")
def monte_carlo_port(port):
    """`port` with `!monte_carlo` and a keyword that its row does not list on
    the forward decision builder, and a quadrature at its expectation."""
    return methodize(
        port,
        methods_addition(
            "port",
            "n_sim : ℕ",
            "n_Ψ_nodes : ℕ",
            "n_θ_nodes : ℕ",
            'dcsn_to_cntn.method : !monte_carlo(n_paths=n_sim, antithetic="yes")',
            "E_Ψ_θ.method : !gauss_hermite(n_Ψ=n_Ψ_nodes, n_θ=n_θ_nodes)",
        ),
    )


def test_the_settings_of_a_stage_are_listed_in_order_and_a_node_count_names_its_method(
    monte_carlo_port,
):
    settingized = configure(
        monte_carlo_port, {"settings": {"n_sim": 100, "n_Ψ_nodes": 7, "n_θ_nodes": 5}}
    )
    assert list(settingized.settings) == ["n_sim", "n_Ψ_nodes", "n_θ_nodes"]
    assert str(settingized.settings["n_Ψ_nodes"]).endswith("by !gauss_hermite")


# a value of a setting, the declarations of a later addition, the rule of the
# refusal of that addition, and the value that corrects the setting
@pytest.mark.parametrize(
    "values, declarations, rule, corrected",
    [
        ({"n_k": -1}, "n_k : ℕ\n", "setting-outside-set", {"n_k": 3}),
        ({}, "n_k : ℕ\n", "setting-unvalued", {"n_k": 3}),
        (
            {"k_min": 0.1, "k_max": 1, "n_k": 1},
            "k_min : ℝ\nk_max : ℝ\nn_k : ℕ\n"
            "dcsn_to_arvl.evaluate.method : !Linear\n"
            "dcsn_to_arvl.evaluate.grid : !Cartesian(k=(k_min, k_max, n_k))\n",
            "grid-bounds",
            {"n_k": 3},
        ),
        (
            {"tol": -1},
            "tol : ℝ\ndcsn_to_arvl.method : !valuemax(tol=tol)\n",
            "method-option-value",
            {"tol": 1e-6},
        ),
    ],
    ids=("outside-set", "unvalued", "grid-count", "method-option"),
)
def test_methodize_checks_the_settings_given_before_against_a_new_addition(
    buffer_stock, values, declarations, rule, corrected
):
    stage = configure(buffer_stock, values)
    source = addition_of_text("@methods: buffer_stock\n" + declarations)
    with pytest.raises(ConstructionError) as refused:
        methodize(stage, source)
    assert refused.value.rule == rule
    stage = methodize(configure(stage, corrected), source)
    assert dict(stage.bindings.settings) == {**values, **corrected}


@pytest.fixture(scope="module")
def arrival_signatures(buffer_stock):
    """The signatures of the arrival builder of buffer-stock before and after
    an addition types `!valuemax` on it, and after it is read again."""
    bare = buffer_stock.builder["dcsn", "arvl"].signature()
    source = addition_of_text("@methods: buffer_stock\ndcsn_to_arvl.method : !valuemax\n")
    stage = methodize(buffer_stock, source)
    typed = stage.builder["dcsn", "arvl"].signature()
    methodized_again = methodize(stage, source)
    equal = methodized_again.builder["dcsn", "arvl"].signature()
    return bare, typed, equal


def test_two_signatures_are_equal_when_their_inputs_outputs_and_typed_components_are(
    arrival_signatures,
):
    bare, typed, equal = arrival_signatures
    assert bare != typed
    assert not bare == typed
    assert (bare.inputs, bare.outputs) == (typed.inputs, typed.outputs)
    assert equal == typed
    assert len({bare, typed, equal}) == 2


def test_a_signature_unpacks_into_its_inputs_and_its_outputs(arrival_signatures):
    _, typed, _ = arrival_signatures
    inputs, outputs = typed
    assert (inputs, outputs) == (typed.inputs, typed.outputs)


def test_a_signature_refuses_an_assignment_to_its_components(arrival_signatures):
    _, typed, _ = arrival_signatures
    with pytest.raises(AttributeError):
        typed.components = ()


# The typing entries of a methods file


@pytest.fixture(scope="module")
def cons_port_methods_text():
    """The text of the methods file of the cons-port consumption stage."""
    return CONS_PORT_METHODS.read_text(encoding="utf-8")


def test_typing_entries_answers_each_entry_of_a_methods_file_by_the_address_it_types(
    cons_port_methods_text,
):
    entries = typing_entries(cons_port_methods_text, str(CONS_PORT_METHODS))
    assert list(entries) == [
        "policy.method",
        "policy.handler",
        "policy.grid",
        "cntn_to_dcsn.evaluate.method",
        "cntn_to_dcsn.evaluate.grid",
    ]
    # line 38 of the file is the entry `| evaluate.method : !Linear` in the
    # bracket of the block `cntn_to_dcsn`
    evaluation = entries["cntn_to_dcsn.evaluate.method"]
    assert (evaluation.subject, evaluation.value, evaluation.span.line) == (
        "evaluate.method",
        "!Linear",
        38,
    )


def test_write_typing_entry_replaces_the_value_of_one_entry_and_keeps_every_other_character(
    cons_port_methods_text,
):
    text = cons_port_methods_text
    written = write_typing_entry(
        text, str(CONS_PORT_METHODS), "cntn_to_dcsn.evaluate", "method", "!pchip"
    )
    assert written.count("evaluate.method : !pchip") == 1
    assert written.replace("evaluate.method : !pchip", "evaluate.method : !Linear", 1) == text


def test_write_typing_entry_appends_an_entry_at_file_level_where_the_text_writes_none(
    cons_port_methods_text,
):
    text = cons_port_methods_text
    appended = write_typing_entry(
        text, str(CONS_PORT_METHODS), "arvl_to_dcsn", "method", "!deterministic"
    )
    assert appended == text + "arvl_to_dcsn.method : !deterministic\n"
    assert typing_entries(appended)["arvl_to_dcsn.method"].value == "!deterministic"


def test_write_typing_entry_refuses_a_value_that_the_grammar_does_not_read(
    cons_port_methods_text,
):
    with pytest.raises(ConstructionError) as refused:
        write_typing_entry(
            cons_port_methods_text, str(CONS_PORT_METHODS), "policy", "method", "!egm("
        )
    assert refused.value.rule == "syntax"


def test_write_typing_entry_refuses_an_entry_whose_source_span_the_parser_does_not_record(
    cons_port_methods_text,
):
    text = cons_port_methods_text
    entries = typing_entries(text, str(CONS_PORT_METHODS))
    # the line `m[>] = a + c[>] :: [id=grid]` of the block `policy` carries
    # the address of the entry `grid` in the bracket of that block, so the
    # entry's source span is not recorded
    assert entries["policy.grid"].span is None
    with pytest.raises(ValueError, match="write the entry in the editor"):
        write_typing_entry(
            text, str(CONS_PORT_METHODS), "policy", "grid", "!Cartesian(a=(a_min, a_max, n_a))"
        )
