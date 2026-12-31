"""Read-only stdio MCP interface for the same planner used by the CLI."""

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .models import Comparison, Shift, load_shift
from .workflow import build_graph


def create_server() -> MCPServer:
    server = MCPServer("WelcomeRoster", subscriptions=False)
    annotations = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False)
    graph = build_graph()

    @server.tool(annotations=annotations, structured_output=True)
    def example_shift() -> Shift:
        """Return the five-request synthetic welcome shift for replay or modification."""
        return load_shift()

    @server.tool(annotations=annotations, structured_output=True)
    def plan_shift(shift: Shift, away: list[str] | None = None) -> Comparison:
        """Compare first-come and whole-shift assignments and explain unavoidable waits."""
        return graph.invoke({"shift": shift, "away": away or []})["report"]

    return server


def main() -> None:
    create_server().run(transport="stdio")
