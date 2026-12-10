import pytest
from mcp.server.auth.provider import AccessToken

from src.tools import client_tools

CLIENT = {"id": "uuid-1", "clientId": "app", "secret": "s3cret"}


@pytest.fixture
def keycloak(monkeypatch):
    async def fake_request(method, endpoint, **_):
        return dict(CLIENT) if endpoint == "/clients/uuid-1" else [dict(CLIENT)]

    monkeypatch.setattr(client_tools.client, "_make_request", fake_request)


@pytest.fixture
def authenticated(monkeypatch):
    token = AccessToken(token="t", client_id="c", scopes=["clients:read"])
    monkeypatch.setattr(client_tools, "get_access_token", lambda: token)


@pytest.mark.anyio
async def test_authenticated_callers_never_see_client_secrets(keycloak, authenticated):
    assert "secret" not in await client_tools.get_client("uuid-1")
    assert "secret" not in (await client_tools.list_clients())[0]
    assert "secret" not in await client_tools.get_client_by_clientid("app")


@pytest.mark.anyio
async def test_other_fields_are_kept(keycloak, authenticated):
    assert await client_tools.get_client("uuid-1") == {
        "id": "uuid-1",
        "clientId": "app",
    }


@pytest.mark.anyio
async def test_local_use_without_authentication_is_unchanged(keycloak):
    assert (await client_tools.get_client("uuid-1"))["secret"] == "s3cret"
