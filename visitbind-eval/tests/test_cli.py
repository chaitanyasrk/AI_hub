import json

import httpx
import pytest

from visitbind import cli, local_model
from visitbind.benchmark import cases, sessions


@pytest.mark.parametrize("name,code", [("correct", 0), ("swapped-times", 1)])
def test_demo(capsys, name, code):
    assert cli.main(["case", name]) == code
    assert bool(json.loads(capsys.readouterr().out)["handoff"]) == (code == 0)


def test_bench(capsys):
    assert cli.main(["bench"]) == 0
    assert json.loads(capsys.readouterr().out)["correct_decisions"] == 19


def test_file_sources_and_errors(tmp_path, capsys):
    session = tmp_path / "session.json"
    draft = tmp_path / "candidate.json"
    session.write_text(sessions()["two-visits"].model_dump_json())
    draft.write_text(cases()["reordered"].draft.model_dump_json())
    assert cli.main(["audit", "--session-file", str(session), "--draft", str(draft)]) == 0
    draft.write_text("invalid-json")
    assert cli.main(["audit", "--example", "two-visits", "--draft", str(draft)]) == 1
    assert cli.main(["audit", "--example", "two-visits", "--draft", str(tmp_path / "absent")]) == 2
    assert "Could not evaluate" in capsys.readouterr().err


def test_live_entrypoint_uses_structured_schema(monkeypatch, capsys):
    raw = cases()["correct"].draft.model_dump_json()
    received = []
    base = httpx.Client

    def handle(request):
        received.append((request.url, json.loads(request.content)))
        return httpx.Response(200, json={"choices": [{"message": {"content": raw}}]})

    monkeypatch.setattr(
        local_model.httpx, "Client", lambda **kw: base(transport=httpx.MockTransport(handle), **kw)
    )
    assert (
        cli.main(["generate", "--example", "two-visits", "--port", "11901", "--model", "demo"]) == 0
    )
    assert json.loads(capsys.readouterr().out)["audit"]["decision"] == "pass"
    url, payload = received[0]
    assert str(url) == "http://127.0.0.1:11901/v1/chat/completions"
    assert payload["response_format"]["json_schema"]["schema"]["properties"]["facts"]
    assert payload["model"] == "demo" and "Confirmed offer O1" in payload["messages"][1]["content"]


@pytest.mark.parametrize(
    "status,body", [(200, {"choices": [{"message": {"content": None}}]}), (200, {}), (503, {})]
)
def test_unavailable_or_malformed_provider(monkeypatch, capsys, status, body):
    base = httpx.Client
    fake = httpx.MockTransport(lambda request: httpx.Response(status, json=body))
    monkeypatch.setattr(local_model.httpx, "Client", lambda **kw: base(transport=fake, **kw))
    assert cli.main(["generate", "--example", "two-visits"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "Could not evaluate" in captured.err
