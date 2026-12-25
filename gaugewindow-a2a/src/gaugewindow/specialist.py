"""Read-only A2A specialists with separate LangChain calendar tools."""

from uuid import uuid4

from a2a.server.agent_execution import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill, Message, Part, Role
from a2a.utils.errors import InvalidParamsError, UnsupportedOperationError
from langchain.tools import tool
from pydantic import ValidationError
from starlette.applications import Starlette

from .calendar import Calendar, Request, RoleName, available, load_calendar


class CalendarSpecialist(AgentExecutor):
    def __init__(self, calendar: Calendar):
        @tool(f"read_{calendar.role}_calendar")
        def lookup(request: Request) -> str:
            """Read compatible offers for a manufacturing inspection request."""
            return available(calendar, request).model_dump_json()

        self.lookup = lookup

    async def execute(self, context, event_queue) -> None:
        parts = context.message.parts
        if len(parts) != 1 or not parts[0].HasField("text"):
            raise InvalidParamsError("Expected one JSON request in a text part")
        try:
            request = Request.model_validate_json(parts[0].text)
        except ValidationError as exc:
            raise InvalidParamsError("Invalid calendar request") from exc
        result = await self.lookup.ainvoke({"request": request})
        await event_queue.enqueue_event(
            Message(
                role=Role.ROLE_AGENT,
                message_id=str(uuid4()),
                context_id=context.context_id,
                parts=[Part(text=result)],
            )
        )

    async def cancel(self, context, event_queue) -> None:
        raise UnsupportedOperationError("This calendar returns immediate offers")


def app_for(role: RoleName, origin: str) -> Starlette:
    description = f"Read the {role} calendar for the fictional December 25 shift."
    card = AgentCard(
        name=f"GaugeWindow {role} specialist",
        version="0.1.0",
        description=description,
        capabilities=AgentCapabilities(),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        supported_interfaces=[
            AgentInterface(url=origin + "/a2a", protocol_binding="JSONRPC", protocol_version="1.0")
        ],
        skills=[
            AgentSkill(
                id=f"read-{role}-calendar",
                name=f"Read {role} availability",
                description=description,
                tags=["manufacturing", "scheduling"],
            )
        ],
    )
    handler = DefaultRequestHandler(
        agent_executor=CalendarSpecialist(load_calendar(role)),
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    return Starlette(
        routes=[*create_agent_card_routes(agent_card=card), *create_jsonrpc_routes(handler, "/a2a")]
    )
