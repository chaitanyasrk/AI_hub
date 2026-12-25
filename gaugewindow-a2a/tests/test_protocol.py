import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from a2a.types import Message, Part
from a2a.utils.errors import InvalidParamsError, UnsupportedOperationError

from gaugewindow.calendar import Request, load_calendar
from gaugewindow.coordinator import ask, workflow
from gaugewindow.evaluation import cases
from gaugewindow.specialist import CalendarSpecialist, app_for

LINE = "http://127.0.0.1:7841"
GAUGE = "http://127.0.0.1:7842"
REQUEST = Request.model_validate(cases()[0]["request"])


def test_concurrent_requests_over_real_sdk_do_not_cross():
    envelopes = []

    async def capture(request):
        envelopes.append((request.method, request.url.port, request.url.path, request.content))

    async def run():
        mounts = {
            url: httpx.ASGITransport(app=app_for(role, url))
            for role, url in (("line", LINE), ("gauge", GAUGE))
        }
        async with httpx.AsyncClient(
            mounts=mounts, trust_env=False, event_hooks={"request": [capture]}
        ) as http:
            graph = workflow(http, LINE, GAUGE)
            return await asyncio.gather(
                graph.ainvoke({"request": REQUEST}),
                graph.ainvoke({"request": REQUEST.model_copy(update={"sku": "HUB"})}),
            )

    valve, hub = asyncio.run(run())
    assert valve["result"]["slot"] == cases()[0]["expected"]
    assert hub["result"]["reason"] == "different_bays"
    for port in (7841, 7842):
        assert (
            sum(
                1
                for method, p, path, _ in envelopes
                if (method, p, path) == ("GET", port, "/.well-known/agent-card.json")
            )
            == 2
        )
        posted = [
            json.loads(raw)
            for method, p, path, raw in envelopes
            if (method, p, path) == ("POST", port, "/a2a")
        ]
        assert len(posted) == 2
        assert {r["method"] for r in posted} == {"SendMessage"}
        requests = [json.loads(r["params"]["message"]["parts"][0]["text"]) for r in posted]
        assert {r["sku"] for r in requests} == {"HUB", "VALVE"}
        assert all(set(r) == set(REQUEST.model_dump()) for r in requests)


@pytest.mark.parametrize(
    "change,error",
    [
        ("skill", "agent card"),
        ("url", "agent card"),
        ("task", "immediate calendar"),
        ("role", "calendar message"),
        ("empty", "calendar message"),
        ("json", "Invalid JSON"),
    ],
)
def test_rejects_invalid_wire_contract(change, error):
    service = httpx.ASGITransport(app=app_for("line", LINE))

    async def intercept(request):
        original = await service.handle_async_request(request)
        body = json.loads(await original.aread())
        if request.method == "GET":
            if change == "skill":
                body["skills"][0]["id"] = "wrong-skill"
            if change == "url":
                body["supportedInterfaces"][0]["url"] = "http://example.invalid/a2a"
        else:
            msg = body["result"]["message"]
            if change == "task":
                body["result"] = {
                    "task": {"id": "t", "contextId": "c", "status": {"state": "TASK_STATE_WORKING"}}
                }
            if change == "role":
                msg["role"] = "ROLE_USER"
            if change == "empty":
                msg["parts"] = []
            if change == "json":
                msg["parts"][0]["text"] = "{"
        return httpx.Response(200, json=body)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(intercept)) as http:
            await ask(http, "line", LINE, REQUEST)

    with pytest.raises(ValueError, match=error):
        asyncio.run(run())


@pytest.mark.parametrize("parts", [[], [Part(text="{}")], [Part(text="{}"), Part(text="{}")]])
def test_invalid_rpc_input(parts):
    agent = CalendarSpecialist(load_calendar("gauge"))
    with pytest.raises(InvalidParamsError):
        asyncio.run(agent.execute(SimpleNamespace(message=Message(parts=parts)), AsyncMock()))


def test_immediate_reply_cancellation():
    with pytest.raises(UnsupportedOperationError):
        asyncio.run(CalendarSpecialist(load_calendar("gauge")).cancel(None, None))
