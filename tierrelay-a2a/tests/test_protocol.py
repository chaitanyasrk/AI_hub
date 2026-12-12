import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from a2a.types import Message, Part
from a2a.utils.errors import InvalidParamsError, UnsupportedOperationError

from tierrelay.coordinator import handoff, workflow
from tierrelay.pricing import LineChange
from tierrelay.specialist import PricingSpecialist, app_for

ORIGIN = "http://127.0.0.1:7831"
LINE = LineChange(sku="SENSOR-KIT", before=8, after=12)


def test_real_sdk_roundtrip_only_sends_pricing_fields():
    requests = []

    async def record(request):
        requests.append((request.method, request.url.path, request.content))

    async def call():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app_for(ORIGIN)), event_hooks={"request": [record]}
        ) as http:
            return (
                await workflow(http, ORIGIN).ainvoke(
                    {"question": "Explain volume pricing", "line": LINE}
                )
            )["result"]

    result = asyncio.run(call())
    assert [(method, path) for method, path, _ in requests] == [
        ("GET", "/.well-known/agent-card.json"),
        ("POST", "/a2a"),
    ]
    envelope = json.loads(requests[1][2])
    assert envelope["method"] == "SendMessage"
    assert json.loads(envelope["params"]["message"]["parts"][0]["text"]) == LINE.model_dump()
    assert result["cents"] == {
        "old_total": 80000,
        "new_total": 108000,
        "quantity_effect": 40000,
        "tier_effect": -12000,
        "total_change": 28000,
    }


def test_declined_question_never_contacts_specialist():
    def unexpected(request):
        pytest.fail(f"Unexpected {request.method}")

    async def call():
        async with httpx.AsyncClient(transport=httpx.MockTransport(unexpected)) as http:
            return (
                await workflow(http, ORIGIN).ainvoke({"question": "send invoice", "line": LINE})
            )["result"]

    assert asyncio.run(call())["status"] == "unsupported"


@pytest.mark.parametrize(
    "broken,expected",
    [
        ("skill", "pricing skill"),
        ("many", "one local"),
        ("url", "Unexpected pricing interface"),
        ("task", "immediate A2A message"),
        ("role", "response format"),
        ("parts", "response format"),
        ("mismatch", "different line change"),
        ("json", "Invalid JSON"),
    ],
)
def test_reject_incompatible_card_or_response(broken, expected):
    # Keep the SDK serializers, discovery and HTTP transport active on both sides.
    upstream = httpx.ASGITransport(app=app_for(ORIGIN))

    async def intercept(request):
        answer = await upstream.handle_async_request(request)
        body = json.loads(await answer.aread())
        if request.method == "GET":
            if broken == "skill":
                body["skills"][0]["id"] = "unrelated"
            if broken == "many":
                body["supportedInterfaces"] *= 2
            if broken == "url":
                body["supportedInterfaces"][0]["url"] = "http://another.invalid/a2a"
        else:
            msg = body["result"]["message"]
            if broken == "task":
                body["result"] = {
                    "task": {"id": "t", "contextId": "c", "status": {"state": "TASK_STATE_WORKING"}}
                }
            if broken == "role":
                msg["role"] = "ROLE_USER"
            if broken == "parts":
                msg["parts"] = []
            if broken == "mismatch":
                data = json.loads(msg["parts"][0]["text"])
                data["before"] += 1
                msg["parts"][0]["text"] = json.dumps(data)
            if broken == "json":
                msg["parts"][0]["text"] = "bad"
        return httpx.Response(200, json=body)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(intercept)) as http:
            return await handoff(http, ORIGIN, LINE)

    with pytest.raises(ValueError, match=expected):
        asyncio.run(run())


@pytest.mark.parametrize("parts", [[], [Part(text="bad")], [Part(text="{}"), Part(text="{}")]])
def test_executor_rejects_invalid_payload(parts):
    with pytest.raises(InvalidParamsError):
        asyncio.run(
            PricingSpecialist().execute(SimpleNamespace(message=Message(parts=parts)), AsyncMock())
        )


def test_immediate_agent_has_no_cancelable_task():
    with pytest.raises(UnsupportedOperationError):
        asyncio.run(PricingSpecialist().cancel(None, None))


def test_concurrent_line_changes_do_not_cross():
    async def call():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app_for(ORIGIN))) as http:
            graph = workflow(http, ORIGIN)
            seat = LineChange(sku="SERVICE-SEAT", before=49, after=50)
            return await asyncio.gather(
                graph.ainvoke({"question": "explain volume pricing", "line": LINE}),
                graph.ainvoke({"question": "explain volume pricing", "line": seat}),
            )

    kit, seat = (state["result"] for state in asyncio.run(call()))
    assert (kit["sku"], kit["after"], kit["cents"]["total_change"]) == ("SENSOR-KIT", 12, 28000)
    assert (seat["sku"], seat["after"], seat["cents"]["total_change"]) == (
        "SERVICE-SEAT",
        50,
        -21500,
    )
