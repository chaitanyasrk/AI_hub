from uuid import uuid4

from a2a.server.agent_execution import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill, Message, Part, Role
from a2a.utils.errors import InvalidParamsError, UnsupportedOperationError
from pydantic import ValidationError
from starlette.applications import Starlette

from .pricing import LineChange, explain_tiers

SKILL = "explain-volume-tiers"
RPC_PATH = "/a2a"


class PricingSpecialist(AgentExecutor):
    async def execute(self, context, event_queue) -> None:
        parts = context.message.parts
        if len(parts) != 1 or not parts[0].HasField("text"):
            raise InvalidParamsError("Expected one text part containing a line change")
        try:
            line = LineChange.model_validate_json(parts[0].text)
        except ValidationError as error:
            raise InvalidParamsError("Invalid SKU or quantity fields") from error
        result = await explain_tiers.ainvoke(line.model_dump())
        await event_queue.enqueue_event(
            Message(
                role=Role.ROLE_AGENT,
                message_id=str(uuid4()),
                context_id=context.context_id,
                parts=[Part(text=result)],
            )
        )

    async def cancel(self, context, event_queue) -> None:
        raise UnsupportedOperationError("This specialist returns immediate messages")


def app_for(base_url: str) -> Starlette:
    card = AgentCard(
        name="TierRelay Pricing Specialist",
        version="0.1.0",
        description="Looks up two all-units prices from a fictional USD schedule.",
        capabilities=AgentCapabilities(),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        supported_interfaces=[
            AgentInterface(
                url=base_url + RPC_PATH, protocol_binding="JSONRPC", protocol_version="1.0"
            )
        ],
        skills=[
            AgentSkill(
                id=SKILL,
                name="Explain volume tiers",
                description="Finds the tiers for two line quantities.",
                tags=["pricing", "cpq"],
            )
        ],
    )
    handler = DefaultRequestHandler(
        agent_executor=PricingSpecialist(), task_store=InMemoryTaskStore(), agent_card=card
    )
    return Starlette(
        routes=[
            *create_agent_card_routes(agent_card=card),
            *create_jsonrpc_routes(handler, RPC_PATH),
        ]
    )
