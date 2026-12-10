"""Keycloak client tests. Integration tests need a reachable Keycloak (SERVER_URL)."""

import os

import pytest

from src.tools.keycloak_client import KeycloakClient

requires_keycloak = pytest.mark.skipif(
    not os.getenv("SERVER_URL"), reason="SERVER_URL not set; Keycloak not available"
)


@pytest.fixture
def keycloak_client():
    """Fixture to provide a Keycloak client instance"""
    return KeycloakClient()


def test_keycloak_client_initializes(keycloak_client):
    """The client builds without contacting Keycloak"""
    assert keycloak_client.token is None
    assert hasattr(keycloak_client, "_get_token")
    assert hasattr(keycloak_client, "_make_request")


@requires_keycloak
@pytest.mark.integration
@pytest.mark.anyio
async def test_keycloak_authentication(keycloak_client):
    """Test that we can authenticate with Keycloak"""
    token = await keycloak_client._get_token()

    assert isinstance(token, str)
    assert len(token) > 20


@requires_keycloak
@pytest.mark.integration
@pytest.mark.anyio
async def test_keycloak_realm_info(keycloak_client):
    """Test that we can get realm information"""
    realm_info = await keycloak_client._make_request("GET", "")

    assert isinstance(realm_info, dict)
    assert "realm" in realm_info or "id" in realm_info
