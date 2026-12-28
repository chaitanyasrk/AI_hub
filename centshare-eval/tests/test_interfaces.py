import json

import httpx
import pytest

from centshare.cli import main
from centshare.generate import generate
from centshare.pricing import scenarios


def transport(monkeypatch, fn):
    client = httpx.Client
    monkeypatch.setattr(
        "centshare.generate.httpx.Client",
        lambda **kwargs: client(transport=httpx.MockTransport(fn), **kwargs),
    )


@pytest.mark.parametrize("mode", ["direct", "delegate"])
def test_model_protocol_and_no_reference_in_prompt(monkeypatch, mode):
    s = scenarios()["floor"]

    def respond(request):
        assert request.url.host == "127.0.0.1" and request.url.port == 18428
        body = json.loads(request.content)
        assert body["model"] == "demo" and body["temperature"] == 0
        assert body["response_format"]["json_schema"]["strict"]
        user = body["messages"][1]["content"]
        assert "confirmed" not in user and s.quote.model_dump_json() in user and s.request in user
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    transport(monkeypatch, respond)
    assert generate(s, mode, "demo", 18428) == "{}"


@pytest.mark.parametrize(
    "body,error",
    [
        ({}, ValueError),
        ({"choices": []}, ValueError),
        ({"choices": [{"message": {"content": None}}]}, TypeError),
    ],
)
def test_model_error_responses(monkeypatch, body, error):
    transport(monkeypatch, lambda request: httpx.Response(200, json=body))
    with pytest.raises(error):
        generate(scenarios()["short"], "direct", "x", 18428)


def test_quote_audit_and_custom_scenario(tmp_path, capsys):
    s = scenarios()["penny"]
    path = tmp_path / "case.json"
    path.write_text(s.model_dump_json())
    assert main(["quote", "--scenario-file", str(path)]) == 0
    reference = json.loads(capsys.readouterr().out)
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps(reference["plan"]))
    assert main(["audit", "--example", "penny", "--draft", str(draft)]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "verified"
    draft.write_text("n/a")
    assert main(["audit", "--example", "penny", "--draft", str(draft)]) == 1
    assert json.loads(capsys.readouterr().out)["verified_plan"] is None


def test_live_command_and_errors(monkeypatch, capsys, tmp_path):
    s = scenarios()["floor"]
    transport(
        monkeypatch,
        lambda request: httpx.Response(
            200, json={"choices": [{"message": {"content": s.confirmed.model_dump_json()}}]}
        ),
    )
    assert main(["generate", "--mode", "delegate", "--model", "local"]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "verified"
    for args in (
        ["generate", "--model", "x", "--port", "0"],
        ["quote", "--scenario-file", str(tmp_path / "absent")],
    ):
        assert main(args) == 2
        assert "CentShare:" in capsys.readouterr().err


def test_cli_benchmark(capsys):
    assert main(["bench"]) == 0
    assert json.loads(capsys.readouterr().out)["labeled_proposals"] == 31
