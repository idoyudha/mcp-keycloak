"""Per-caller tool access: hides and refuses tools the caller's roles do not cover."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.types import CallToolResult, TextContent

logger = logging.getLogger(__name__)

Guard = Callable[[str, dict[str, Any]], Awaitable[None]]


class PermissionDenied(Exception):
    """The call is refused; the message is shown to the caller."""


def _refusal(message: str) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=message)], is_error=True
    )


class AccessMiddleware:
    """Server middleware enforcing the role each tool requires.

    ``roles_by_tool`` maps tool name to required role. ``guard`` runs after the
    role check and may raise PermissionDenied to block an authorized call.
    """

    def __init__(self, roles_by_tool: dict[str, str], guard: Guard | None = None):
        self.roles_by_tool = roles_by_tool
        self.guard = guard

    async def __call__(self, ctx, call_next):
        if ctx.method == "tools/list":
            return await self._list_tools(ctx, call_next)
        if ctx.method == "tools/call":
            return await self._call_tool(ctx, call_next)
        return await call_next(ctx)

    async def _list_tools(self, ctx, call_next):
        result = await call_next(ctx)
        granted = self._granted_roles()
        visible = [
            tool
            for tool in result.get("tools", [])
            if self.roles_by_tool.get(tool["name"]) in granted
        ]
        return {**result, "tools": visible}

    async def _call_tool(self, ctx, call_next):
        params = ctx.params or {}
        name = params.get("name")
        role = self.roles_by_tool.get(name) if isinstance(name, str) else None
        if role is None:
            # Not one of our tools: the server answers with its own error.
            return await call_next(ctx)

        if role not in self._granted_roles():
            self._log(name, role, "denied")
            return _refusal(f"Permission denied: tool '{name}' requires role '{role}'.")

        if self.guard is not None:
            try:
                await self.guard(name, params.get("arguments") or {})
            except PermissionDenied as denied:
                self._log(name, role, "blocked")
                return _refusal(str(denied))

        self._log(name, role, "allowed")
        return await call_next(ctx)

    @staticmethod
    def _granted_roles() -> frozenset[str]:
        token = get_access_token()
        return frozenset(token.scopes) if token else frozenset()

    @staticmethod
    def _log(tool: str, role: str, decision: str) -> None:
        token = get_access_token()
        user = "anonymous"
        if token:
            user = (token.claims or {}).get("preferred_username") or token.subject
        # Arguments are never logged: they can carry passwords and secrets.
        logger.info("user=%s tool=%s role=%s decision=%s", user, tool, role, decision)
