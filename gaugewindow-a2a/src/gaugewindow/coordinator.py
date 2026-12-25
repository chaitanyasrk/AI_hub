"""Discover both A2A specialists, gather their offers in parallel, then join."""

from typing import TypedDict
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.types import Message, Part, Role, SendMessageRequest
from langgraph.graph import END, START, StateGraph

from .calendar import Packet, Request, RoleName
from .planner import reconcile


async def ask(http: httpx.AsyncClient, role: RoleName, origin: str, request: Request) -> Packet:
    card = await A2ACardResolver(http, origin).get_agent_card()
    interfaces = [
        (i.url, i.protocol_binding, i.protocol_version) for i in card.supported_interfaces
    ]
    if f"read-{role}-calendar" not in {s.id for s in card.skills} or interfaces != [
        (origin + "/a2a", "JSONRPC", "1.0")
    ]:
        raise ValueError(f"Unexpected agent card for {role}")
    config = ClientConfig(
        httpx_client=http, streaming=False, supported_protocol_bindings=["JSONRPC"]
    )
    envelope = SendMessageRequest(
        message=Message(
            role=Role.ROLE_USER,
            message_id=str(uuid4()),
            parts=[Part(text=request.model_dump_json())],
        )
    )
    async with await create_client(card, client_config=config) as client:
        events = [event async for event in client.send_message(envelope)]
    if len(events) != 1 or not events[0].HasField("message"):
        raise ValueError("Expected one immediate calendar reply")
    message = events[0].message
    if (
        message.role != Role.ROLE_AGENT
        or len(message.parts) != 1
        or not message.parts[0].HasField("text")
    ):
        raise ValueError("Unexpected calendar message")
    return Packet.model_validate_json(message.parts[0].text)


class State(TypedDict, total=False):
    request: Request
    line: Packet
    gauge: Packet
    result: dict


def workflow(http: httpx.AsyncClient, line_origin: str, gauge_origin: str):
    async def read_line(state: State):
        return {"line": await ask(http, "line", line_origin, state["request"])}

    async def read_gauge(state: State):
        return {"gauge": await ask(http, "gauge", gauge_origin, state["request"])}

    def join(state: State):
        return {"result": reconcile(state["request"], state["line"], state["gauge"])}

    graph = StateGraph(State)
    graph.add_node("read_line", read_line)
    graph.add_node("read_gauge", read_gauge)
    graph.add_node("join", join)
    graph.add_edge(START, "read_line")
    graph.add_edge(START, "read_gauge")
    graph.add_edge(["read_line", "read_gauge"], "join")
    graph.add_edge("join", END)
    return graph.compile()
