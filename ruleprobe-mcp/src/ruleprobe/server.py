"""Read-only Model Context Protocol service for a fixed sandbox menu."""

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .planner import Plan, Planner, Request
from .pricing import Menu, load_menu
from .workflow import build_tool


def create_server(menu: Menu) -> MCPServer:
    server = MCPServer("RuleProbe", subscriptions=False)
    step = build_tool(Planner(menu))
    read_only = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False)

    @server.tool(annotations=read_only, structured_output=True)
    def quote_menu() -> Menu:
        """List quote inputs, the nominal tier break, and the synthetic discount."""
        return menu

    @server.tool(annotations=read_only, structured_output=True)
    def next_quote(request: Request) -> Plan:
        """Return surviving rules, candidate amounts for the next quote, or a conflict."""
        return step.invoke({"request": request.model_dump()})

    return server


def main() -> None:
    create_server(load_menu()).run(transport="stdio")
