import pytest

from src import main as main_module
from src.common.access_middleware import AccessMiddleware
from src.common.config import ConfigError, validate_startup
from src.common.server import build_server


def config(**overrides):
    base = {
        "server_url": "http://keycloak:8080",
        "username": None,
        "password": None,
        "realm_name": "demo",
        "client_id": "mcp-keycloak",
        "client_secret": "s3cret",
        "host": "127.0.0.1",
        "mcp_public_url": None,
        "keycloak_public_url": None,
    }
    base.update(overrides)
    return base


PUBLIC = "https://mcp.example.com/mcp"


def test_public_url_requires_client_credentials():
    with pytest.raises(ConfigError) as error:
        validate_startup(config(mcp_public_url=PUBLIC, client_secret=None), "http")

    assert str(error.value) == "MCP_PUBLIC_URL requires CLIENT_ID and CLIENT_SECRET"


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "::"])
def test_refuses_network_address_without_authentication(host):
    with pytest.raises(ConfigError) as error:
        validate_startup(config(host=host), "http")

    assert str(error.value) == (
        f"Refusing to listen on {host} without authentication; set MCP_PUBLIC_URL"
    )


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_loopback_without_authentication_is_allowed(host):
    validate_startup(config(host=host), "http")


def test_network_address_with_authentication_is_allowed():
    validate_startup(config(host="0.0.0.0", mcp_public_url=PUBLIC), "http")


def test_stdio_is_never_restricted():
    validate_startup(config(host="0.0.0.0", client_secret=None), "stdio")


def test_server_has_no_auth_without_public_url():
    assert build_server(config()).settings.auth is None


def test_server_auth_points_at_the_keycloak_realm():
    auth = build_server(config(mcp_public_url=PUBLIC)).settings.auth

    assert str(auth.issuer_url) == "http://keycloak:8080/auth/realms/demo"
    assert str(auth.resource_server_url) == PUBLIC
    assert auth.validate_token_resource is False


def test_issuer_uses_the_public_keycloak_url_but_keys_come_from_the_internal_one():
    server = build_server(
        config(mcp_public_url=PUBLIC, keycloak_public_url="https://sso.example.com/")
    )

    assert str(server.settings.auth.issuer_url) == (
        "https://sso.example.com/auth/realms/demo"
    )
    assert server._token_verifier.issuer == "https://sso.example.com/auth/realms/demo"
    assert server._token_verifier.audience == "mcp-keycloak"
    assert server._token_verifier._jwks.uri == (
        "http://keycloak:8080/auth/realms/demo/protocol/openid-connect/certs"
    )


def test_server_with_public_url_needs_a_client_id():
    with pytest.raises(ConfigError):
        build_server(config(mcp_public_url=PUBLIC, client_id=None))


def test_access_control_is_attached_only_with_authentication():
    open_server = build_server(config())
    main_module.attach_access_control(open_server, config())
    protected = build_server(config(mcp_public_url=PUBLIC))
    main_module.attach_access_control(protected, config(mcp_public_url=PUBLIC))

    def access_middleware(server):
        return [m for m in server.middleware if isinstance(m, AccessMiddleware)]

    assert access_middleware(open_server) == []
    assert len(access_middleware(protected)) == 1
    assert access_middleware(protected)[0].guard is not None
