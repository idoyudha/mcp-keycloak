"""Maps every tool to the domain role a caller needs to use it."""

from mcp.server.mcpserver import MCPServer

DOMAIN_BY_MODULE = {
    "user_tools": "users",
    "group_tools": "groups",
    "role_tools": "roles",
    "client_tools": "clients",
    "realm_tools": "realm",
    "authentication_management_tools": "auth-flows",
}

READ_PREFIXES = ("list_", "get_", "count_")

# Read-named tools that return credentials and therefore need write access.
WRITE_OVERRIDES = frozenset({"get_client_secret"})

ALL_ROLES = frozenset(
    f"{domain}:{level}"
    for domain in DOMAIN_BY_MODULE.values()
    for level in ("read", "write")
)


def required_role(tool_name: str, module: str) -> str:
    """Role needed to call a tool defined in ``module``. Unknown modules raise KeyError."""
    domain = DOMAIN_BY_MODULE[module.rsplit(".", 1)[-1]]
    is_read = tool_name.startswith(READ_PREFIXES) and tool_name not in WRITE_OVERRIDES
    return f"{domain}:{'read' if is_read else 'write'}"


def tool_roles(mcp: MCPServer) -> dict[str, str]:
    """Required role for every tool registered on the server."""
    # shortcut: reads the SDK's private tool manager (no public API exposes the
    # tool's function); revisit when the SDK offers one.
    return {
        tool.name: required_role(tool.name, tool.fn.__module__)
        for tool in mcp._tool_manager.list_tools()
    }
