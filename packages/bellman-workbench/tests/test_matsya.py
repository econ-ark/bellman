"""The Matsya window of Bellman Workbench without a browser (model
interface specification 0.3, unit M): `matsya_client.ask`, the one
function by which the page reaches Matsya's service, run against the
stand-in of the client, `tests/matsya_stub.py`, which the fixture
`matsya_stub` names for every test of this folder; and the window's state
and component, rendered by Solara's test renderer. No test reaches the
service or reads the client's configuration.

The tests named `test_m_item_<n>_*` close the claims of the unit's
acceptance items (`spec_0.3-matsya-window.md` §5) that need no browser;
the page's tests in `test_page.py` close the rest. The tests named
`test_r_*` close unit R's two claims on Matsya that need no browser (spec
0.4 §6; review 10): the setting `off` names no client and is read once, and
the conversation is named by a digest of the folder's path. The other
tests cover a question that begins with a dash, the Bellman client command,
a malformed answer, a blank or malformed command variable, and a question
the operating system cannot pass to the client. They also check that
Workbench reuses the service's session identifier for a folder.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import shlex
import stat
import sys

import ipyvue
import solara
from workbench_support import MATSYA_STUB, STUB_PASSAGES, wait_until

from bellman_workbench import app, command, matsya_client, matsya_window

# a question, and the stand-in's answer to it in the conversation
# `portfolio-choice` with no model named
QUESTION = "What does a stage file denote?"
ANSWER = (
    "Υ reads the stage file into the operators 𝑉 ∘ g.\n"
    f"question: {QUESTION}\n"
    "session: portfolio-choice\n"
    "model: the client's default"
)


# --- the client function ---


def test_m_item_1_ask_answers_with_the_passages_the_service_names(monkeypatch):
    # with Latin-1 asked of the environment, the answer arrives whole only
    # because `ask` asks the client for UTF-8
    monkeypatch.setenv("PYTHONIOENCODING", "latin-1")
    answer, passages = matsya_client.ask(QUESTION, "portfolio-choice")
    assert answer == ANSWER
    assert passages == STUB_PASSAGES


def test_m_item_2_a_silent_service_is_one_sentence_without_the_clients_words():
    # the stand-in answers a question holding `silent` with status 1 and its
    # own sentence on standard error, which names the Bellman service
    found = matsya_client.ask("Is the service silent?", "portfolio-choice")
    assert found == (matsya_client.NO_ANSWER, ())
    assert "Bellman service" not in found.answer


def test_m_item_2_an_absent_client_is_one_sentence(monkeypatch, tmp_path):
    monkeypatch.delenv(matsya_client.COMMAND_VARIABLE)
    monkeypatch.setenv("PATH", str(tmp_path))
    _no_client_beside_the_interpreter(monkeypatch, tmp_path)
    assert matsya_client.command() is None
    assert matsya_client.ask(QUESTION, "portfolio-choice") == (
        matsya_client.NO_CLIENT.format(name="bellman-matsya"),
        (),
    )
    missing = shlex.quote(str(tmp_path / "no-such-client"))
    in_variable = (matsya_client.NO_CLIENT.format(name="in BELLMAN_WORKBENCH_MATSYA"), ())
    monkeypatch.setenv(matsya_client.COMMAND_VARIABLE, missing)
    assert matsya_client.ask(QUESTION, "portfolio-choice") == in_variable
    monkeypatch.setenv(matsya_client.COMMAND_VARIABLE, f"TOKEN=msy-secret {missing}")
    found = matsya_client.ask(QUESTION, "portfolio-choice")
    assert found == in_variable
    assert "msy-secret" not in found.answer


def _no_client_beside_the_interpreter(monkeypatch, tmp_path):
    """Points `sys.executable` into an empty folder of `tmp_path`, so that
    the client installed beside the interpreter running the tests, which
    `command()` looks for first, is not found."""
    interpreter = tmp_path / "interpreter"
    interpreter.mkdir(exist_ok=True)
    monkeypatch.setattr(sys, "executable", str(interpreter / "python"))


def test_command_prefers_the_client_beside_the_interpreter(monkeypatch, tmp_path):
    monkeypatch.delenv(matsya_client.COMMAND_VARIABLE)
    on_path = tmp_path / "path"
    beside = tmp_path / "venv" / "bin"
    for folder in (on_path, beside):
        folder.mkdir(parents=True)
        client = folder / "bellman-matsya"
        client.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        client.chmod(client.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", str(on_path))
    monkeypatch.setattr(sys, "executable", str(beside / "python"))
    # the client beside the interpreter comes first, so that a desktop launch,
    # whose search path lacks that environment, and a search path holding an
    # older client both run the client installed with the Workbench
    assert matsya_client.command() == [str(beside / "bellman-matsya")]
    (beside / "bellman-matsya").unlink()
    assert matsya_client.command() == [str(on_path / "bellman-matsya")]
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert matsya_client.command() is None


def test_command_uses_only_the_bellman_client_on_the_path(monkeypatch, tmp_path):
    monkeypatch.setenv(matsya_client.COMMAND_VARIABLE, "'a client/run' --group DP")
    assert matsya_client.command() == ["a client/run", "--group", "DP"]
    monkeypatch.delenv(matsya_client.COMMAND_VARIABLE)
    monkeypatch.setenv("PATH", str(tmp_path))
    _no_client_beside_the_interpreter(monkeypatch, tmp_path)
    # matsya and econ-ark-matsya are the commands of the earlier HARK client
    for name in ("matsya", "econ-ark-matsya"):
        client = tmp_path / name
        client.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        client.chmod(client.stat().st_mode | stat.S_IXUSR)
    assert matsya_client.command() is None
    client = tmp_path / "bellman-matsya"
    client.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    client.chmod(client.stat().st_mode | stat.S_IXUSR)
    assert matsya_client.command() == [str(client)]


def test_ask_sends_a_question_that_begins_with_a_dash_as_the_question():
    answer, passages = matsya_client.ask("--help, or -1 times 𝑉?", "portfolio-choice")
    assert "question: --help, or -1 times 𝑉?" in answer
    assert passages == STUB_PASSAGES
    # the client reads the first question, which holds a space, as the
    # question even without `--`; the one-word question `--help` needs `--`
    answer, passages = matsya_client.ask("--help", "portfolio-choice")
    assert "question: --help" in answer.splitlines()
    assert passages == STUB_PASSAGES


def test_ask_answers_one_sentence_for_a_text_not_in_the_clients_form():
    found = matsya_client.ask("A garbled answer, please", "portfolio-choice")
    assert found == (matsya_client.UNREAD, ())


def test_ask_raises_nothing_for_a_malformed_command_line_or_question(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    _no_client_beside_the_interpreter(monkeypatch, tmp_path)
    # the operating system cannot pass a NUL character as an argument
    found = matsya_client.ask("a\x00question", "portfolio-choice")
    assert found == (matsya_client.NO_ANSWER, ())
    unclosed = " 'a client/run --group DP "
    monkeypatch.setenv(matsya_client.COMMAND_VARIABLE, unclosed)
    found = matsya_client.ask(QUESTION, "portfolio-choice")
    assert found == (matsya_client.NO_CLIENT.format(name="in BELLMAN_WORKBENCH_MATSYA"), ())
    assert unclosed.strip() not in found.answer
    monkeypatch.setenv(matsya_client.COMMAND_VARIABLE, "   ")
    assert matsya_client.command() is None
    assert matsya_client.ask(QUESTION, "portfolio-choice") == (
        matsya_client.NO_CLIENT.format(name="bellman-matsya"),
        (),
    )


def test_a_folder_reuses_its_bellman_session_after_restart(monkeypatch, tmp_path):
    calls = tmp_path / "client-calls.jsonl"
    monkeypatch.setenv("BELLMAN_WORKBENCH_MATSYA_STUB_LOG", str(calls))
    first = matsya_client.ask("First question?", "folder-digest")
    importlib.reload(matsya_client)
    second = matsya_client.ask("Second question?", "folder-digest")
    assert "session: folder-digest" in first.answer
    assert "session: folder-digest" in second.answer
    arguments = [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines()]
    assert arguments == [
        ["session", "new", "folder-digest", "--json"],
        ["ask", "id-folder-digest", "--json", "--", "First question?"],
        ["ask", "id-folder-digest", "--json", "--", "Second question?"],
    ]
    saved = matsya_client._state_file("folder-digest")
    assert saved.is_file()
    assert stat.S_IMODE(saved.stat().st_mode) == 0o600


def test_changed_bellman_service_settings_create_a_new_session(monkeypatch, tmp_path):
    calls = tmp_path / "client-calls.jsonl"
    monkeypatch.setenv("BELLMAN_WORKBENCH_MATSYA_STUB_LOG", str(calls))
    monkeypatch.setenv("BELLMAN_MATSYA_SERVER", "http://127.0.0.1:8710")
    matsya_client.ask(QUESTION, "portfolio-choice")
    monkeypatch.setenv("BELLMAN_MATSYA_SERVER", "http://127.0.0.1:18710")
    matsya_client.ask(QUESTION, "portfolio-choice")
    arguments = [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines()]
    assert [call for call in arguments if call[:2] == ["session", "new"]] == [
        ["session", "new", "portfolio-choice", "--json"],
        ["session", "new", "portfolio-choice", "--json"],
    ]


# --- the window ---


def test_the_window_renders_its_head_and_sends_a_question_by_enter_or_ask():
    _, rendered = solara.render(
        matsya_window.MatsyaWindow("portfolio-choice", app.Field, app.ToolbarButton),
        handle_error=False,
    )
    try:
        head = rendered.find(ipyvue.Html, class_="bl-head bl-matsya-head")
        head.assert_single()
        head.find(ipyvue.Html, tag="h2", children=["Matsya"]).assert_single()
        head.find(ipyvue.Html, class_="bl-matsya-upsilon", children=["Υ"]).assert_single()
        fold = head.find(ipyvue.Html, tag="vscode-toolbar-button").widget
        assert fold.class_ == "bl-fold"
        names = ("data-fold", "icon", "label", "title")
        assert {name: fold.attributes[name] for name in names} == {
            "data-fold": "matsya",
            "icon": "close",
            "label": "Fold Matsya",
            "title": "Fold Matsya",
        }
        assert not rendered.find(ipyvue.Html, tag="img")
        exchanges = rendered.find(ipyvue.Html, class_="bl-matsya-exchanges").widget
        assert exchanges.attributes["tabindex"] == "0"
        body = rendered.find(ipyvue.Html, class_="bl-matsya-body").widget
        assert [child.class_ for child in body.children] == [
            "bl-matsya-exchanges",
            "bl-matsya-row",
        ]
        field = rendered.find(ipyvue.VueTemplate, classes="bl-matsya-field").widget
        assert (field.kind, field.submits, field.grows, field.placeholder, field.named) == (
            "area",
            True,
            True,
            "Matsya query?",
            "Matsya query",
        )
        assert matsya_window.COMPOSER_PLACEHOLDER == "Matsya query?"
        field.vue_submitted("   ")
        assert matsya_window.exchanges.value == ()
        field.vue_entered("What is a perch?")
        field.vue_submitted("What is a perch?")
        assert matsya_window.exchanges.value[0].question == "What is a perch?"
        assert matsya_window.draft.value == ""
        wait_until(lambda: not matsya_window.answering(), 10.0, "the first answer")
        (first,) = matsya_window.exchanges.value
        assert "question: What is a perch?" in first.answer
        assert first.passages == STUB_PASSAGES
        speaker = rendered.find(ipyvue.Html, class_="bl-matsya-speaker").wait_for(timeout=5)
        assert speaker.widget.children == ["Matsya"]
        field.vue_entered("And a stage?")
        ask = rendered.find(ipyvue.Html, tag="vscode-toolbar-button", class_="bl-matsya-ask")
        assert ask.widget.attributes["icon"] == "send"
        ask.widget.fire_event("click", {})
        questions = [exchange.question for exchange in matsya_window.exchanges.value]
        assert questions == ["What is a perch?", "And a stage?"]
        wait_until(lambda: not matsya_window.answering(), 10.0, "the second answer")
    finally:
        rendered.close()


def test_a_question_while_matsya_answers_sends_nothing_and_keeps_the_text():
    matsya_window.send("What is a perch?")
    matsya_window.set_draft("And a stage?")
    matsya_window.send(matsya_window.draft.value)
    assert matsya_window.exchanges.value == (matsya_window.Exchange("What is a perch?"),)
    assert matsya_window.draft.value == "And a stage?"
    assert matsya_window.asked.value == 1


# --- the task and the tests' own client ---


def test_answer_last_writes_the_answer_into_its_question():
    matsya_window.send(QUESTION)
    assert matsya_window.answering()
    matsya_window.answer_last("portfolio-choice")
    answered = matsya_window.Exchange(QUESTION, ANSWER, STUB_PASSAGES)
    assert matsya_window.exchanges.value == (answered,)
    assert not matsya_window.answering()
    matsya_window.answer_last("portfolio-choice")
    assert matsya_window.exchanges.value == (answered,)


def test_m_item_4_the_tests_run_the_stand_in_and_need_no_token(
    monkeypatch, tmp_path, model_folder
):
    # an empty home folder holds no configuration of the client
    monkeypatch.setenv("HOME", str(tmp_path))
    assert matsya_client.ask(QUESTION, "portfolio-choice") == (ANSWER, STUB_PASSAGES)
    environment = command.server_environment(model_folder, None, MATSYA_STUB)
    assert environment[matsya_client.COMMAND_VARIABLE] == MATSYA_STUB


# --- unit R: the setting `off` and the conversation's name ---


def test_r_off_names_no_client_and_is_read_once(monkeypatch):
    runs = []
    monkeypatch.setattr(matsya_client.subprocess, "run", lambda *args, **_: runs.append(args))
    matsya_client.switched_off.cache_clear()
    try:
        assert matsya_client.switched_off() is False
        monkeypatch.setenv(matsya_client.COMMAND_VARIABLE, " off ")
        assert matsya_client.switched_off() is False
        assert matsya_client.command() is None
        assert matsya_client.ask(QUESTION, "portfolio-choice").passages == ()
        assert runs == []
        matsya_client.switched_off.cache_clear()
        assert matsya_client.switched_off() is True
        monkeypatch.setenv(matsya_client.COMMAND_VARIABLE, MATSYA_STUB)
        assert matsya_client.switched_off() is True
        assert matsya_client.command() == shlex.split(MATSYA_STUB)
    finally:
        matsya_client.switched_off.cache_clear()


def test_r_the_session_is_a_digest_of_the_folders_path(open_in_app, model_folder):
    app = open_in_app(model_folder)
    session = app._session()
    path = str(model_folder.resolve())
    assert session == hashlib.sha256(path.encode("utf-8")).hexdigest()[:12]
    assert model_folder.name not in session
    matsya_window.send(QUESTION)
    matsya_window.answer_last(session)
    (exchange,) = matsya_window.exchanges.value
    assert f"session: {session}" in exchange.answer
    assert model_folder.name not in exchange.answer
