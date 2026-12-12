"""Route read-only quote questions and reconcile a specialist's reply."""

import re
from typing import TypedDict
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.types import Message, Part, Role, SendMessageRequest
from langgraph.graph import END, START, StateGraph

from .pricing import REPLY, Explanation, LineChange, reconcile
from .specialist import RPC_PATH, SKILL

# Labeled example phrases for a small nearest-example intent router.
EXAMPLES = {
    "explain": (
        "explain volume pricing",
        "compare quantity tiers",
        "why did the unit price change",
        "explain line total",
    ),
    "other": (
        "approve discount",
        "change quote quantity",
        "update the unit price",
        "submit quote for approval",
        "send invoice",
    ),
}


def route(question: str) -> str:
    words = set(re.findall(r"[a-z]+", question.lower()))
    scores = {}
    for intent, samples in EXAMPLES.items():
        scores[intent] = max(
            len(words & terms) / len(words | terms)
            for terms in (set(sample.split()) for sample in samples)
        )
    if scores["explain"] >= 0.28 and scores["explain"] > scores["other"]:
        return "delegate"
    return "decline"


async def handoff(http: httpx.AsyncClient, origin: str, line: LineChange):
    card = await A2ACardResolver(http, origin).get_agent_card()
    if SKILL not in {skill.id for skill in card.skills}:
        raise ValueError("Specialist does not advertise the pricing skill")
    if len(card.supported_interfaces) != 1:
        raise ValueError("Expected one local pricing interface")
    endpoint = card.supported_interfaces[0]
    if (endpoint.protocol_binding, endpoint.protocol_version, endpoint.url) != (
        "JSONRPC",
        "1.0",
        origin + RPC_PATH,
    ):
        raise ValueError("Unexpected pricing interface")
    config = ClientConfig(
        streaming=False, httpx_client=http, supported_protocol_bindings=["JSONRPC"]
    )
    request = SendMessageRequest(
        message=Message(
            role=Role.ROLE_USER, message_id=str(uuid4()), parts=[Part(text=line.model_dump_json())]
        )
    )
    async with await create_client(card, client_config=config) as client:
        events = [event async for event in client.send_message(request)]
    if len(events) != 1 or not events[0].HasField("message"):
        raise ValueError("Expected one immediate A2A message")
    message = events[0].message
    if (
        message.role != Role.ROLE_AGENT
        or len(message.parts) != 1
        or not message.parts[0].HasField("text")
    ):
        raise ValueError("Unexpected pricing response format")
    reply = REPLY.validate_json(message.parts[0].text)
    if (reply.sku, reply.before, reply.after) != (line.sku, line.before, line.after):
        raise ValueError("Specialist replied for a different line change")
    return reply


class State(TypedDict, total=False):
    question: str
    line: LineChange
    result: dict


def workflow(http: httpx.AsyncClient, origin: str):
    async def delegate(state: State):
        reply = await handoff(http, origin, state["line"])
        result = reply.model_dump()
        if isinstance(reply, Explanation):
            result["cents"] = reconcile(reply)
        return {"result": result}

    def decline(state: State):
        return {
            "result": {"status": "unsupported", "reason": "Ask for a volume-tier price comparison."}
        }

    graph = StateGraph(State)
    graph.add_node("delegate", delegate)
    graph.add_node("decline", decline)
    graph.add_conditional_edges(
        START, lambda state: route(state["question"]), ["delegate", "decline"]
    )
    graph.add_edge("delegate", END)
    graph.add_edge("decline", END)
    return graph.compile()
