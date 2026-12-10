from urllib.parse import parse_qs

import httpx
import pytest

from src.tools.keycloak_client import KeycloakClient, KeycloakError


def make_client(handler, **overrides):
    client = KeycloakClient()
    client.server_url = "http://kc.test"
    client.realm_name = "demo"
    client.username = "admin"
    client.password = "admin-pass"
    client.client_id = None
    client.client_secret = None
    for name, value in overrides.items():
        setattr(client, name, value)
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return client


@pytest.mark.anyio
async def test_uses_client_credentials_when_client_and_secret_are_set():
    seen = {}

    def handler(request):
        seen.update(parse_qs(request.content.decode()))
        return httpx.Response(200, json={"access_token": "tok"})

    client = make_client(handler, client_id="mcp-keycloak", client_secret="s3cret")

    assert await client._get_token() == "tok"
    assert seen["grant_type"] == ["client_credentials"]
    assert seen["client_id"] == ["mcp-keycloak"]
    assert seen["client_secret"] == ["s3cret"]
    assert "username" not in seen


@pytest.mark.anyio
async def test_falls_back_to_password_grant_without_client_secret():
    seen = {}

    def handler(request):
        seen.update(parse_qs(request.content.decode()))
        return httpx.Response(200, json={"access_token": "tok"})

    client = make_client(handler, client_id="mcp-keycloak")

    assert await client._get_token() == "tok"
    assert seen["grant_type"] == ["password"]
    assert seen["client_id"] == ["admin-cli"]
    assert seen["username"] == ["admin"]


@pytest.mark.anyio
async def test_rejected_client_credentials_explain_the_likely_cause():
    def handler(request):
        return httpx.Response(401, json={"error": "unauthorized_client"})

    client = make_client(handler, client_id="mcp-keycloak", client_secret="s3cret")

    with pytest.raises(KeycloakError) as error:
        await client._get_token()

    assert "client_credentials" in str(error.value)
    assert "service account" in str(error.value)
    assert "s3cret" not in str(error.value)
