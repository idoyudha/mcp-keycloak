import os

from dotenv import load_dotenv

load_dotenv()

KEYCLOAK_CFG = {
    "server_url": os.getenv("SERVER_URL"),
    "username": os.getenv("USERNAME"),
    "password": os.getenv("PASSWORD"),
    "realm_name": os.getenv("REALM_NAME"),
    "client_id": os.getenv("CLIENT_ID"),
    "client_secret": os.getenv("CLIENT_SECRET"),
    # HTTP mode only
    "host": os.getenv("HOST", "127.0.0.1"),
    "mcp_public_url": os.getenv("MCP_PUBLIC_URL"),
    "keycloak_public_url": os.getenv("KEYCLOAK_PUBLIC_URL"),
}

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


class ConfigError(Exception):
    """The configuration does not allow the server to start safely."""


def validate_startup(cfg: dict, transport: str) -> None:
    """Refuse HTTP configurations that would expose the server unprotected."""
    if transport != "http":
        return

    if cfg["mcp_public_url"]:
        if not (cfg["client_id"] and cfg["client_secret"]):
            raise ConfigError("MCP_PUBLIC_URL requires CLIENT_ID and CLIENT_SECRET")
    elif cfg["host"] not in LOOPBACK_HOSTS:
        raise ConfigError(
            f"Refusing to listen on {cfg['host']} without authentication; "
            "set MCP_PUBLIC_URL"
        )
