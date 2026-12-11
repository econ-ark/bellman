"""The Matsya window's message for a job that failed: with the record the
service keeps of the work done before the failure, and without one, as an
older service answers."""

import json
from types import SimpleNamespace

import ipyvue
import pytest
import solara

from bellman_workbench import matsya_client, matsya_window, matsya_work, model

# the failure code of the jobs below
CODE = "incomplete_model_response"


def _failed(files: dict | None) -> dict:
    """A failed job of a session as the service answers it, with the
    products view of its failed record under `result`; `files`, the latest
    written files, None where no writing produced files."""
    writing = None if files is None else {
        "cycle": 0, "files": files, "description": "A household saves out of income.",
    }
    return {
        "id": "job-7",
        "state": "failed",
        "error": CODE,
        "current": False,
        "label": {"number": 7, "state": "failed"},
        "result": {
            "schema": "matsya-model-iteration/7",
            "status": "failed",
            "reason": CODE,
            "description": "A household saves out of income.",
            "cycles_run": 1,
            "last_cycle": {
                "files": files or {}, "judging": None, "comparison": None,
                "citations_supported": None, "unresolved_note": None,
            },
            "last_completed_comparison": None,
            "available_writing": writing,
            "usage": {"charged": {}},
        },
    }


def _rendered(tmp_path, job: dict):
    """The job's message in the column, drawn with the page's text button."""
    from bellman_workbench import app

    matsya_window.register_job(job["id"], job)
    folder = model.open_folder(tmp_path)
    actions = SimpleNamespace(folder=lambda: folder)
    _, rendered = solara.render(
        matsya_window.JobItem(job["id"], app.TextButton, actions), handle_error=False
    )
    return rendered


def _texts_of(rendered, class_: str) -> list:
    found = rendered.find(ipyvue.Html, class_=class_)
    return ["".join(str(child) for child in widget.children) for widget in found.widgets]


def _buttons(rendered) -> list:
    """The classes of the rendered buttons, in order."""
    return [widget.class_ for widget in rendered.find(ipyvue.Html, tag="button").widgets]


def test_a_failed_job_with_files_shows_its_parts_its_failure_code_and_the_download(tmp_path):
    job = _failed({"declaration/stages/saving/saving.bl": "name: saving\n"})
    rendered = _rendered(tmp_path, job)
    try:
        parts = rendered.find(ipyvue.Html, class_="bl-matsya-part")
        assert [w.attributes["data-part"] for w in parts.widgets] == list(matsya_window.PART_NAMES)
        assert _texts_of(rendered, "bl-matsya-refusal") == [CODE]
        assert _texts_of(rendered, "bl-small")[-1] == "failed"
        assert "bl-text-button bl-matsya-download" in _buttons(rendered)
    finally:
        rendered.close()


def test_a_failed_job_without_files_says_so_and_still_offers_the_download(tmp_path):
    rendered = _rendered(tmp_path, _failed(None))
    try:
        assert "A report is available. The job returned no declaration files." in _texts_of(
            rendered, "bl-small"
        )
        assert _texts_of(rendered, "bl-matsya-refusal") == [CODE]
        assert "bl-text-button bl-matsya-download" in _buttons(rendered)
    finally:
        rendered.close()


def test_a_failed_job_without_a_record_shows_its_failure_code_and_no_download(tmp_path):
    job = {"id": "job-7", "state": "failed", "error": CODE, "label": {"number": 7}}
    rendered = _rendered(tmp_path, job)
    try:
        assert [part.value for part in matsya_window.parts(matsya_window.JobView(job=job))][
            :3
        ] == ["unavailable"] * 3
        assert _texts_of(rendered, "bl-matsya-refusal") == [CODE]
        assert "A report is available. The job returned no declaration files." not in (
            _texts_of(rendered, "bl-small")
        )
        assert _buttons(rendered) == ["bl-text-button bl-matsya-discuss-job"]
    finally:
        rendered.close()


@pytest.mark.parametrize("files", [{"saving.bl": "name: saving\n"}, None, "no record"])
def test_recovery_offers_no_retry_for_a_failed_job_with_or_without_a_record(
    tmp_path, monkeypatch, files
):
    job = _failed(None if files == "no record" else files)
    if files == "no record":
        del job["result"]
    folder = model.open_folder(tmp_path)
    session = matsya_work.Session("trial", matsya_client.service_identity())
    requests = folder.root / matsya_work.REQUESTS_FOLDER
    requests.mkdir(parents=True)
    record = {
        "kind": "job", "accepted": job["id"], "session": session.id,
        "service": session.service, "sent_at": "2026-12-08T00:00:00Z", "delivery": "d-1",
    }
    (requests / "d-1.json").write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(matsya_client, "run", lambda args: matsya_client.Run(0, job, ""))
    [recovered] = matsya_work.recover(folder, session)
    assert (recovered.state, recovered.retry) == ("failed", False)
