"""Expose the same read-only planner to MCP hosts over stdio."""

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .catalog import Catalog, Plan, Quote, load_catalog
from .workflow import build_tool


def create_server(catalog: Catalog) -> MCPServer:
    planner = build_tool(catalog)
    server = MCPServer("BundleMend", subscriptions=False)

    @server.tool(
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False), structured_output=True
    )
    def plan_bundle(quote: Quote) -> Plan:
        """Find a valid bundle and report changed lines or a conflicting set of rules and locks."""
        return planner.invoke(quote.model_dump())

    return server


def main() -> None:
    create_server(load_catalog()).run(transport="stdio")
