"""
Keycloak MCP Server

A Python MCP server for managing Keycloak identity and access management.
Supports both stdio and HTTP transports.
"""

import logging
import os
import sys
from urllib.parse import urlsplit

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import Response

# Import all tool modules to register them with the MCP server
from . import tools  # noqa: F401
from .common.access_middleware import AccessMiddleware
from .common.config import KEYCLOAK_CFG, validate_startup
from .common.const import DEFAULT_REALM
from .common.guard import Guard
from .common.permissions import tool_roles
from .common.server import mcp
from .tools import (
    authentication_management_tools,  # noqa: F401
    client_tools,  # noqa: F401
    group_tools,  # noqa: F401
    realm_tools,  # noqa: F401
    role_tools,  # noqa: F401
    user_tools,  # noqa: F401
)
from .tools.keycloak_client import KeycloakClient

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger(__name__)


class OriginValidationMiddleware(BaseHTTPMiddleware):
    """Middleware to validate Origin header to prevent DNS rebinding attacks"""

    def __init__(self, app, allowed_origins=None):
        super().__init__(app)
        # Default to localhost origins for security
        self.allowed_origins = allowed_origins or {
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "null",  # For file:// origins in development
        }

    async def dispatch(self, request, call_next):
        # Skip validation for preflight OPTIONS requests
        if request.method == "OPTIONS":
            return await call_next(request)

        origin = request.headers.get("origin")

        # If no Origin header, allow (some clients don't send it)
        if not origin:
            return await call_next(request)

        # Validate origin against allowed list
        if origin not in self.allowed_origins:
            logger.warning(f"Blocked request from unauthorized origin: {origin}")
            return Response(
                content="Forbidden: Invalid origin",
                status_code=403,
                headers={"Content-Type": "text/plain"},
            )

        return await call_next(request)


def attach_access_control(server: MCPServer, cfg: dict) -> None:
    """Enforce per-caller tool permissions when authentication is configured.

    Call after every tool module is imported: the role map is built from the
    tools registered at that moment.
    """
    if not cfg["mcp_public_url"]:
        return

    guard = Guard(
        KeycloakClient(),
        own_client_id=cfg["client_id"],
        realm=cfg["realm_name"] or DEFAULT_REALM,
    )
    server.middleware.append(AccessMiddleware(tool_roles(server), guard.check))


def main():
    transport_mode = os.getenv("TRANSPORT", "stdio")
    cfg = KEYCLOAK_CFG
    validate_startup(cfg, transport_mode)

    if transport_mode == "http":
        logger.info("Keycloak MCP Server starting in HTTP mode...")
        attach_access_control(mcp, cfg)

        # Get configuration from environment
        host = cfg["host"]
        port = int(os.environ.get("PORT", "8000"))

        local_origins = [f"http://localhost:{port}", f"http://127.0.0.1:{port}"]
        public_origins = []
        transport_security = None  # SDK default: localhost-only Host/Origin checks
        if cfg["mcp_public_url"]:
            public = urlsplit(cfg["mcp_public_url"])
            public_origins = [f"{public.scheme}://{public.netloc}"]
            transport_security = TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=[
                    public.netloc,
                    f"{public.hostname}:*",
                    "127.0.0.1:*",
                    "localhost:*",
                ],
                allowed_origins=[*public_origins, *local_origins],
            )

        # Create Starlette app with streamable HTTP
        app = mcp.streamable_http_app(host=host, transport_security=transport_security)

        # Add security middleware (ORDER MATTERS)
        # 1. Origin validation middleware (REQUIRED by MCP spec)
        app.add_middleware(
            OriginValidationMiddleware,
            allowed_origins={*local_origins, *public_origins, "null"},
        )

        # 2. CORS middleware for browser-based clients
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[*local_origins, *public_origins],
            allow_credentials=True,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["*"],
            expose_headers=["mcp-session-id", "mcp-protocol-version"],
            max_age=86400,
        )

        logger.info(f"Listening on http://{host}:{port}/mcp")
        if cfg["mcp_public_url"]:
            logger.info(f"Authentication required; public URL {cfg['mcp_public_url']}")

        # Run with uvicorn
        uvicorn.run(app, host=host, port=port, log_level="info")

    else:
        # stdio mode (default)
        logger.info("Keycloak MCP Server starting in stdio mode...")

        # Run with stdio transport
        mcp.run()


if __name__ == "__main__":
    main()
