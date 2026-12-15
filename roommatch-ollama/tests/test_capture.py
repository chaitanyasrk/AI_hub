import json
import runpy
from pathlib import Path

import httpx
import pytest

from roommatch.embeddings import MODEL

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "capture_fixture.py"


def test_capture_uses_the_local_batch_api(monkeypatch, capsys):
    calls = []

    def send(client, request, **kwargs):
        route = request.url.path
        assert request.url.host == "127.0.0.1"
        calls.append(route)
        if route == "/api/tags":
            data = {"models": [{"name": MODEL, "digest": "test-digest"}]}
        elif route == "/api/version":
            data = {"version": "test-version"}
        else:
            assert (request.method, route) == ("POST", "/api/embed")
            body = json.loads(request.content)
            assert body["model"] == MODEL
            assert len(body["input"]) == len(set(body["input"])) == 17
            data = {"model": MODEL, "embeddings": [[1.0, 0.0] for _ in body["input"]]}
        return httpx.Response(200, json=data, request=request)

    monkeypatch.setattr(httpx.Client, "send", send)
    runpy.run_path(str(SCRIPT), run_name="__main__")
    capture = json.loads(capsys.readouterr().out)
    assert (capture["ollama_version"], capture["digest"]) == ("test-version", "test-digest")
    assert len(capture["vectors"]) == 17
    assert calls == ["/api/tags", "/api/version", "/api/embed"]


def test_missing_model(monkeypatch):
    monkeypatch.setattr(
        httpx.Client,
        "send",
        lambda self, request, **kw: httpx.Response(200, json={"models": []}, request=request),
    )
    with pytest.raises(SystemExit, match="ollama pull"):
        runpy.run_path(str(SCRIPT))["main"]()
