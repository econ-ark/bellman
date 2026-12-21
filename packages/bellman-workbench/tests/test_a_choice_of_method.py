"""A choice of a method in the Methods tab: the methods file that the source
of the occurrence names after the choice, the word written where the file
bound already holds the method, and the choices refused, on copies of the
applications buffer-stock and life-cycle, through the functions of the
recipe, the page's handler and the page itself."""

import pytest
from two_sets import one_row_by_default
from workbench_support import (
    ROOT,
    _rewritten,
    bound_occurrence,
    file_bytes,
    new_tab,
    repository_copy,
    reveal_in_tree,
    status_settled_on,
    wait_until,
)

from bellman_workbench import app, model, recipe, trellis

# The methods file of each method that no trellis file of buffer-stock names:
# its name, the line of its entry `policy.method`, and the operations of the
# policy builder bound with it.
METHODS_FILES = {
    "!argmax": (
        "methods.argmax.bl",
        3,
        ["Pullback", "optimality:Aggregation", "optimality:Argmax", "Evaluation"],
    ),
    "!euler_root": ("methods.euler_root.bl", 5, ["Pullback", "euler:Aggregation", "Evaluation"]),
}
# One row for each trellis file of buffer-stock and each of the two methods:
# the name that the trellis file shares with its calibration file, the key of
# its stage, and the word chosen at `policy`.
CHOICES = [
    ("artificial.restrained_consumer", "artificial", "!argmax"),
    ("artificial.restrained_consumer", "artificial", "!euler_root"),
    ("natural.baseline", "natural", "!argmax"),
    ("natural.baseline", "natural", "!euler_root"),
    ("natural.positive_unemployment_income", "natural", "!argmax"),
    ("natural.positive_unemployment_income", "natural", "!euler_root"),
    ("tractable.benchmark", "tractable", "!argmax"),
    ("tractable.benchmark", "tractable", "!euler_root"),
]

# the first trellis file of the stage natural, which names methods.egm.bl on
# its line 14, and the stage file
TRELLIS = "declaration/trellis.natural.baseline.yml"
NATURAL = recipe.Source("trellis", TRELLIS)
STAGE = "declaration/stages/natural/natural.bl"
EGM = "declaration/stages/natural/methods.egm.bl"
ARGMAX = "declaration/stages/natural/methods.argmax.bl"
EULER_ROOT = "declaration/stages/natural/methods.euler_root.bl"
# a second methods file beside natural.bl that writes !argmax at policy
SECOND_ARGMAX = "declaration/stages/natural/methods.max.bl"
# a methods file beside natural.bl that writes !valuemax at cntn_to_dcsn, and
# an entry that types a handler there and no method
VALUEMAX = "declaration/stages/natural/methods.vfi.bl"
HANDLER = 'cntn_to_dcsn.handler : "hark:X.solve"'
# the text `meaning` of the row of !explicit in the method table
EXPLICIT_MEANING = (
    "In the explicit solution of a policy or backward value builder, the lines of the method's "
    "block define every output by an authored expression of the states of the output perch, "
    "the parameters and earlier local names."
)

# One row for each refusal of a choice at the occurrence (0, natural): its
# id; the edits of the copy before the choice, each a file with a text
# replaced or, where the text replaced is None, a file written; the task, the
# word shown and the word chosen; whether the trellis file holds unsaved
# text; and the sentence.
REFUSALS = [
    (
        "the word chosen takes lines",
        (),
        ("policy", "!egm", "!explicit", False),
        "!explicit requires lines of its own, and no methods file beside natural.bl writes "
        f"!explicit at policy.method: {EXPLICIT_MEANING}",
    ),
    (
        "the word shown takes lines",
        (),
        ("policy", "!egm", "!valuemax", False),
        "no methods file beside natural.bl writes !valuemax at policy.method, "
        f"and {EGM} holds the lines of !egm",
    ),
    (
        "the files beside write more than one method",
        ((TRELLIS, "methods.egm.bl", "methods.argmax.bl"),),
        ("policy", "!argmax", "!valuemax", False),
        "no methods file beside natural.bl writes !valuemax at policy.method; "
        "the methods files beside it write !argmax, !egm, !euler_root",
    ),
    (
        "two files write the word chosen",
        ((SECOND_ARGMAX, None, "@methods: natural\n\npolicy.method : !argmax\n"),),
        ("policy", "!egm", "!argmax", False),
        f"{ARGMAX}, {SECOND_ARGMAX} each write !argmax at policy.method; "
        "name one of them in the methods list of natural",
    ),
    (
        "the trellis file holds unsaved text",
        (),
        ("policy", "!egm", "!argmax", True),
        f"{TRELLIS} holds unsaved text",
    ),
    (
        "the trellis file names the file bound within a list",
        (
            (
                TRELLIS,
                "methods: stages/natural/methods.egm.bl",
                "methods: [stages/natural/methods.egm.bl]",
            ),
        ),
        ("policy", "!egm", "!argmax", False),
        f"the methods list of natural names {EGM} in no entry of its own; name {ARGMAX} there",
    ),
    (
        "no file of the list writes the entry",
        # the row cntn_to_dcsn, which a handler alone types, shows no word
        (
            (EGM, "@methods: natural\n", f"@methods: natural\n{HANDLER}\n"),
            (VALUEMAX, None, "@methods: natural\n\ncntn_to_dcsn.method : !valuemax\n"),
        ),
        ("cntn_to_dcsn", "", "!valuemax", False),
        f"{VALUEMAX} writes !valuemax at cntn_to_dcsn.method, and no methods file of natural "
        f"writes an entry there; name {VALUEMAX} in the methods list of natural",
    ),
]

# the copy of applications/life-cycle, whose recipe names two methods lists of
# the stage consumption
LIFE_CYCLE = ROOT / "applications/life-cycle"


@pytest.mark.parametrize(
    "row",
    one_row_by_default(CHOICES, default=("natural.baseline", "natural", "!argmax")),
    ids=lambda row: f"{row[2]} under trellis.{row[0]}.yml",
)
def test_a_choice_of_a_method_that_another_file_writes_names_that_file_in_the_trellis_file_alone(
    buffer_stock_application, row
):
    name, key, word = row
    file, line, operations = METHODS_FILES[word]
    trellis_file = f"declaration/trellis.{name}.yml"
    stage_file = f"declaration/stages/{key}/{key}.bl"
    methods_file = f"declaration/stages/{key}/{file}"
    source = recipe.Source("trellis", trellis_file)
    folder = model.open_folder(buffer_stock_application)
    before = file_bytes(buffer_stock_application)
    record = bound_occurrence(folder, source, stage_file).record
    written = recipe.write_method(folder, record, key, "policy", "!egm", word, source, (0, key))
    assert (written.saved, written.file) == (True, trellis_file)
    after = file_bytes(buffer_stock_application)
    # the other trellis file of natural stays among the files unchanged
    assert {path for path in before if after[path] != before[path]} == {trellis_file}
    lines = before[trellis_file].decode("utf-8").split("\n")
    lines[13] = f"        methods: stages/{key}/{file}"
    assert after[trellis_file].decode("utf-8") == "\n".join(lines)
    again = bound_occurrence(folder, source, stage_file)
    assert again.stage.methods["policy"].word == word
    assert list(again.stage.builder.policy.list()) == operations
    tab = recipe.methods_tab(folder, again.stage, again.record, key)
    assert (tab.file, tab.rows[0].place) == (
        methods_file,
        recipe.Place(methods_file, "policy.method", line),
    )
    view = trellis.show_trellis(folder, source).shown
    details = dict(trellis.occurrence_rows(folder, view, "backward", (0, key)).rows)
    assert [trellis.line_text(printed) for printed in details["methods"]] == [f"{word} policy"]
    assert [trellis.line_text(printed) for printed in details["sources"]] == [
        f"declaration/calibration/{name}.yml",
        methods_file,
    ]


def test_a_return_to_the_method_of_the_application_leaves_every_file_as_it_was(
    buffer_stock_application,
):
    folder = model.open_folder(buffer_stock_application)
    before = file_bytes(buffer_stock_application)
    saved = []
    for shown, chosen in (("!egm", "!argmax"), ("!argmax", "!egm")):
        record = recipe.find_occurrence(folder, NATURAL, STAGE).record
        written = recipe.write_method(
            folder, record, "natural", "policy", shown, chosen, NATURAL, (0, "natural")
        )
        saved.append(written.saved)
    assert saved == [True, True]
    assert file_bytes(buffer_stock_application) == before


@pytest.mark.parametrize("row", REFUSALS, ids=lambda row: row[0])
def test_a_refused_choice_writes_nothing_and_says_which_case_refused_it(
    buffer_stock_application, row
):
    _, edits, (task, shown, chosen, unsaved), sentence = row
    for path, old, new in edits:
        if old is None:
            (buffer_stock_application / path).write_text(new, encoding="utf-8")
        else:
            _rewritten(buffer_stock_application / path, old, new)
    folder = model.open_folder(buffer_stock_application)
    before = file_bytes(buffer_stock_application)
    record = recipe.find_occurrence(folder, NATURAL, STAGE).record
    written = recipe.write_method(
        folder,
        record,
        "natural",
        task,
        shown,
        chosen,
        NATURAL,
        (0, "natural"),
        frozenset({TRELLIS} if unsaved else ()),
    )
    assert (written.saved, written.reason, written.file) == (False, sentence, None)
    assert file_bytes(buffer_stock_application) == before


def test_a_choice_in_a_recipe_names_the_file_in_the_one_list_entry_that_named_the_file_bound(
    tmp_path,
):
    copy = repository_copy(LIFE_CYCLE, tmp_path / "life-cycle")
    folder = model.open_folder(copy)
    source = recipe.Source("recipe", "declaration/spec.yml")
    found = recipe.find_occurrence(
        folder, source, "declaration/stages/consumption/consumption.bl", (3, "consumption")
    )
    before = file_bytes(copy)
    written = recipe.write_method(
        folder, found.record, "consumption", "policy", "!egm", "!explicit", source, found.position
    )
    assert (written.saved, written.file) == (True, "declaration/spec.yml")
    after = file_bytes(copy)
    assert {path for path in before if after[path] != before[path]} == {"declaration/spec.yml"}
    # line 10 of the recipe, the list of the periods 1 to 7 of consumption
    lines = before["declaration/spec.yml"].decode("utf-8").split("\n")
    lines[9] = '      "1-7": [stages/consumption/methods.consume-all.bl]'
    assert after["declaration/spec.yml"].decode("utf-8") == "\n".join(lines)


def test_a_choice_of_the_revised_name_of_the_word_shown_rewrites_the_word_in_its_methods_file(
    buffer_stock_application,
):
    application = (buffer_stock_application / EULER_ROOT).read_bytes()
    _rewritten(
        buffer_stock_application / EULER_ROOT,
        "policy.method : !euler_root",
        "policy.method : !time_iteration",
    )
    _rewritten(buffer_stock_application / TRELLIS, "methods.egm.bl", "methods.euler_root.bl")
    folder = model.open_folder(buffer_stock_application)
    with pytest.warns(FutureWarning, match="the method `!time_iteration` is a former name"):
        bound = bound_occurrence(folder, NATURAL, STAGE)
    (row,) = recipe.methods_tab(folder, bound.stage, bound.record, "natural").rows
    assert (row.tag, "!euler_root" in row.choices) == ("!time_iteration", True)
    before = file_bytes(buffer_stock_application)
    written = recipe.write_method(
        folder,
        bound.record,
        "natural",
        "policy",
        "!time_iteration",
        "!euler_root",
        NATURAL,
        (0, "natural"),
    )
    assert (written.saved, written.file) == (True, EULER_ROOT)
    after = file_bytes(buffer_stock_application)
    assert {path for path in before if after[path] != before[path]} == {EULER_ROOT}
    assert after[EULER_ROOT] == application


def test_the_page_names_the_chosen_file_in_the_trellis_buffer_and_refuses_while_it_is_unsaved(
    buffer_stock_application, open_in_app
):
    open_in_app(buffer_stock_application)
    app.source.value = NATURAL
    app.head.value = (0, "natural")
    app.open_file(TRELLIS)
    saved = app.buffers.value[TRELLIS]
    app.open_file(STAGE)
    # The unsaved trellis names a different methods file.
    app.on_change(
        {
            "path": TRELLIS,
            "text": saved["text"].replace("methods.egm.bl", "methods.argmax.bl"),
            "revision": saved["document_revision"],
        }
    )
    app.run_loop()
    assert (app.shown.value.path, app.shown.value.position) == (STAGE, (0, "natural"))
    before = file_bytes(buffer_stock_application)
    assert app.shown.value.stage.methods["policy"].word == "!argmax"
    app.on_method_choice({"name": "policy", "shown": "!argmax", "tag": "!euler_root"})
    assert app.value_note.value["sentence"] == f"{TRELLIS} holds unsaved text"
    assert file_bytes(buffer_stock_application) == before
    # Restore the saved trellis and bind the stage again.
    app.buffers.value = {**app.buffers.value, TRELLIS: saved}
    app.rebind.value = app.rebind.value + 1
    app.run_loop()
    assert app.shown.value.stage.methods["policy"].word == "!egm"
    app.on_method_choice({"name": "policy", "shown": "!egm", "tag": "!argmax"})
    written = (buffer_stock_application / TRELLIS).read_text(encoding="utf-8")
    assert "        methods: stages/natural/methods.argmax.bl\n" in written
    assert (app.value_note.value, app.buffers.value[TRELLIS]["text"]) == (None, written)
    # the stage bound again, as the watcher binds it once the file changed
    app.rebind.value = app.rebind.value + 1
    app.run_loop()
    assert app.shown.value.stage.methods["policy"].word == "!argmax"
    assert app.value_tab(app.shown.value, "Methods").file == ARGMAX


def test_in_the_page_the_row_policy_offers_the_admitted_words_and_a_choice_names_its_file(
    browser, server_on, buffer_stock_application
):
    select = '.bl-values-row[data-name="policy"] select.bl-values-method'
    context, tab = new_tab(browser)
    try:
        tab.goto(server_on(buffer_stock_application))
        for path in (TRELLIS, STAGE):
            reveal_in_tree(tab, path)
            tab.click(f'.bl-tree-file[data-path="{path}"]')
        wait_until(lambda: status_settled_on(tab, STAGE), 90.0, f"{STAGE} shown")
        tab.click('.bl-class-tab[data-tab="Methods"]')
        tab.wait_for_selector('.bl-values[data-tab="Methods"]', timeout=10_000)
        policy = tab.locator(select)
        policy.wait_for(timeout=30_000)
        assert policy.locator("option").all_text_contents() == [
            "!egm",
            "!valuemax",
            "!euler_root",
            "!explicit",
            "!deterministic",
            "!transition_matrix",
            "!identity",
            "!monte_carlo",
            "!argmax",
        ]
        assert tab.locator(".bl-values-file").text_content() == f"writes {EGM}"
        policy.select_option("!argmax")
        wait_until(
            lambda: tab.locator(".bl-values-file").text_content() == f"writes {ARGMAX}",
            60.0,
            f"the Methods tab naming {ARGMAX}",
        )
        wait_until(lambda: policy.input_value() == "!argmax", 30.0, "the row showing !argmax")
    finally:
        context.close()


def test_a_choice_of_an_interpolation_and_its_return_leave_every_file_of_cons_port_as_it_was(
    tmp_path,
):
    copy = repository_copy(ROOT / "applications/cons-port", tmp_path / "cons-port")
    folder = model.open_folder(copy)
    source = recipe.Source("recipe", "declaration/spec.cons-port.yml")
    stage = "declaration/stages/port/port.bl"
    before = file_bytes(copy)
    saved = []
    for shown, chosen in (("!Linear", "!pchip"), ("!pchip", "!Linear")):
        found = recipe.find_occurrence(folder, source, stage, (0, "port"))
        written = recipe.write_method(
            folder,
            found.record,
            "port",
            "cntn_to_dcsn.evaluate",
            shown,
            chosen,
            source,
            found.position,
        )
        saved.append((written.saved, written.file))
    assert saved == [(True, "declaration/stages/port/methods.bl")] * 2
    assert file_bytes(copy) == before
