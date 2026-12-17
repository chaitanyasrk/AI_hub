import json

import httpx2 as httpx
import pytest

from dockproof.cli import main
from dockproof.evaluation import examples
from dockproof.provider import live_extractor


def configure(monkeypatch):
    monkeypatch.setenv("FOUNDRY_BASE_URL", "https://demo.openai.azure.com/openai/v1/")
    monkeypatch.setenv("FOUNDRY_DEPLOYMENT", "receiving-test")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test-only")


def response(request, *, message, finish="stop"):
    result = {
        "id": "chatcmpl-test",
        "model": "test",
        "object": "chat.completion",
        "created": 1,
        "choices": [
            {"index": 0, "finish_reason": finish, "message": {"role": "assistant", **message}}
        ],
    }
    return httpx.Response(200, json=result, request=request)


@pytest.mark.parametrize("backend", ["foundry", "ollama"])
def test_real_sdk_request_and_response(monkeypatch, capsys, backend):
    configure(monkeypatch)

    def send(client, request, **kwargs):
        body = json.loads(request.content)
        is_cloud = backend == "foundry"
        assert request.url.host == ("demo.openai.azure.com" if is_cloud else "127.0.0.1")
        assert request.url.path == (
            "/openai/v1/chat/completions" if is_cloud else "/v1/chat/completions"
        )
        assert body["model"] == ("receiving-test" if is_cloud else "qwen2.5:0.5b")
        assert body["response_format"]["type"] == "json_schema"
        fmt = body["response_format"]["json_schema"]
        assert fmt["strict"] and fmt["schema"]["additionalProperties"] is False
        assert json.loads(body["messages"][1]["content"]) == [
            {"line": 1, "text": "NOTE: Vendor shipment 431"},
            {"line": 2, "text": "SHIPPED | BRG-8 | 2 CS"},
        ]
        return response(
            request,
            message={
                "content": json.dumps(
                    {"rows": [{"line": 2, "sku": "BRG-8", "quantity": 2, "unit": "CS"}]}
                )
            },
        )

    monkeypatch.setattr(httpx.Client, "send", send)
    assert main(["check", "--example", "two-cases", "--backend", backend]) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["items"][0]["received_each"] == 24


@pytest.mark.parametrize(
    ("message", "finish"),
    [
        ({"refusal": "declined", "content": None}, "stop"),
        ({"content": "{"}, "length"),
        ({"content": '{"rows":[{"line":"invalid"}]}'}, "stop"),
    ],
)
def test_unusable_model_reply(monkeypatch, message, finish):
    configure(monkeypatch)
    monkeypatch.setattr(
        httpx.Client,
        "send",
        lambda self, request, **kw: response(request, message=message, finish=finish),
    )
    assert live_extractor("foundry")(examples()["two-cases"].receipt.slip_lines) is None


def test_backend_configuration(monkeypatch):
    configure(monkeypatch)
    monkeypatch.delenv("AZURE_OPENAI_API_KEY")
    with pytest.raises(ValueError, match="Set FOUNDRY_DEPLOYMENT"):
        live_extractor("foundry")
    monkeypatch.setenv("FOUNDRY_BASE_URL", "http://localhost/openai/v1")
    with pytest.raises(ValueError, match="HTTPS"):
        live_extractor("foundry")
    with pytest.raises(ValueError, match="Choose"):
        live_extractor("other")


def test_service_error(monkeypatch, capsys):
    configure(monkeypatch)
    monkeypatch.setattr(
        httpx.Client,
        "send",
        lambda self, request, **kw: httpx.Response(
            401, json={"error": {"message": "unauthorized"}}, request=request
        ),
    )
    with pytest.raises(SystemExit) as exc:
        main(["check", "--backend", "foundry"])
    assert exc.value.code == 2
    assert "AuthenticationError" in capsys.readouterr().err
