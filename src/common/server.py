from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer

from .config import KEYCLOAK_CFG, ConfigError
from .const import DEFAULT_REALM
from .token_verifier import KeycloakTokenVerifier

SERVER_NAME = "Keycloak MCP Server"


def build_server(cfg: dict) -> MCPServer:
    """Create the server; with MCP_PUBLIC_URL set, HTTP callers must authenticate."""
    if not cfg["mcp_public_url"]:
        return MCPServer(SERVER_NAME, dependencies=["dotenv"])

    if not cfg["client_id"]:
        raise ConfigError("MCP_PUBLIC_URL requires CLIENT_ID and CLIENT_SECRET")

    realm_path = f"/auth/realms/{cfg['realm_name'] or DEFAULT_REALM}"
    # Tokens name the URL users reach Keycloak at; keys are fetched from the
    # URL this server reaches it at. They differ behind a proxy or in containers.
    public_base = cfg["keycloak_public_url"] or cfg["server_url"]
    issuer = public_base.rstrip("/") + realm_path
    jwks_url = (
        cfg["server_url"].rstrip("/") + realm_path + "/protocol/openid-connect/certs"
    )

    return MCPServer(
        SERVER_NAME,
        dependencies=["dotenv"],
        auth=AuthSettings(
            issuer_url=issuer,
            resource_server_url=cfg["mcp_public_url"],
            # The verifier checks the token audience itself.
            validate_token_resource=False,
        ),
        token_verifier=KeycloakTokenVerifier(
            issuer=issuer, audience=cfg["client_id"], jwks_url=jwks_url
        ),
    )


mcp = build_server(KEYCLOAK_CFG)
