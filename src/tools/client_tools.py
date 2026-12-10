from typing import Any

from ..common.config import KEYCLOAK_CFG
from ..common.server import mcp
from .keycloak_client import KeycloakClient, KeycloakError, seg

client = KeycloakClient()


def _without_secret(representation: dict[str, Any]) -> dict[str, Any]:
    """Hide the client secret from authenticated callers of read tools.

    With authentication on, secrets are only available through
    get_client_secret, which requires write access.
    """
    if not KEYCLOAK_CFG["mcp_public_url"]:
        return representation
    return {key: value for key, value in representation.items() if key != "secret"}


@mcp.tool()
async def list_clients(
    client_id: str | None = None,
    viewable_only: bool = False,
    first: int | None = None,
    max: int | None = None,
    realm: str | None = None,
) -> list[dict[str, Any]]:
    """
    List clients in the realm.

    Args:
        client_id: Filter by client ID (partial match)
        viewable_only: Only return viewable clients
        first: Pagination offset
        max: Maximum results size
        realm: Target realm (uses default if not specified)

    Returns:
        List of client objects
    """
    params = {}
    if client_id:
        params["clientId"] = client_id
    if viewable_only:
        params["viewableOnly"] = "true"
    if first is not None:
        params["first"] = first
    if max is not None:
        params["max"] = max

    clients = await client._make_request("GET", "/clients", params=params, realm=realm)
    return [_without_secret(c) for c in clients]


@mcp.tool()
async def get_client(id: str, realm: str | None = None) -> dict[str, Any]:
    """
    Get a specific client by database ID.

    Args:
        id: The client's database ID (not client_id)
        realm: Target realm (uses default if not specified)

    Returns:
        Client object
    """
    return _without_secret(
        await client._make_request("GET", f"/clients/{seg(id)}", realm=realm)
    )


@mcp.tool()
async def get_client_by_clientid(
    client_id: str, realm: str | None = None
) -> dict[str, Any]:
    """
    Get a specific client by client ID.

    Args:
        client_id: The client's client_id
        realm: Target realm (uses default if not specified)

    Returns:
        Client object
    """
    clients = await client._make_request(
        "GET", "/clients", params={"clientId": client_id}, realm=realm
    )
    if clients and len(clients) > 0:
        # Find exact match
        for c in clients:
            if c.get("clientId") == client_id:
                return _without_secret(c)
    raise KeycloakError(f"Client with client_id '{client_id}' not found")


@mcp.tool()
async def create_client(
    client_id: str,
    name: str | None = None,
    description: str | None = None,
    enabled: bool = True,
    always_display_in_console: bool = False,
    root_url: str | None = None,
    redirect_uris: list[str] | None = None,
    web_origins: list[str] | None = None,
    protocol: str = "openid-connect",
    public_client: bool = False,
    bearer_only: bool = False,
    service_accounts_enabled: bool = False,
    authorization_services_enabled: bool = False,
    direct_access_grants_enabled: bool = False,
    implicit_flow_enabled: bool = False,
    standard_flow_enabled: bool = True,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Create a new client.

    Args:
        client_id: Client ID (unique identifier)
        name: Display name
        description: Client description
        enabled: Whether the client is enabled
        always_display_in_console: Always display in account console
        root_url: Root URL for relative URLs
        redirect_uris: Valid redirect URIs
        web_origins: Allowed CORS origins
        protocol: Protocol (openid-connect or saml)
        public_client: Public client (no secret)
        bearer_only: Bearer-only client
        service_accounts_enabled: Enable service accounts
        authorization_services_enabled: Enable authorization services
        direct_access_grants_enabled: Enable direct access grants (password flow)
        implicit_flow_enabled: Enable implicit flow
        standard_flow_enabled: Enable standard flow (authorization code)
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    client_data = {
        "clientId": client_id,
        "enabled": enabled,
        "alwaysDisplayInConsole": always_display_in_console,
        "protocol": protocol,
        "publicClient": public_client,
        "bearerOnly": bearer_only,
        "serviceAccountsEnabled": service_accounts_enabled,
        "authorizationServicesEnabled": authorization_services_enabled,
        "directAccessGrantsEnabled": direct_access_grants_enabled,
        "implicitFlowEnabled": implicit_flow_enabled,
        "standardFlowEnabled": standard_flow_enabled,
    }

    if name:
        client_data["name"] = name
    if description:
        client_data["description"] = description
    if root_url:
        client_data["rootUrl"] = root_url
    if redirect_uris:
        client_data["redirectUris"] = redirect_uris
    if web_origins:
        client_data["webOrigins"] = web_origins

    await client._make_request("POST", "/clients", data=client_data, realm=realm)
    return {"status": "created", "message": f"Client {client_id} created successfully"}


@mcp.tool()
async def update_client(
    id: str,
    client_id: str | None = None,
    name: str | None = None,
    description: str | None = None,
    enabled: bool | None = None,
    redirect_uris: list[str] | None = None,
    web_origins: list[str] | None = None,
    public_client: bool | None = None,
    service_accounts_enabled: bool | None = None,
    direct_access_grants_enabled: bool | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Update an existing client.

    Args:
        id: The client's database ID
        client_id: New client ID
        name: New display name
        description: New description
        enabled: Whether the client is enabled
        redirect_uris: New redirect URIs
        web_origins: New CORS origins
        public_client: Whether client is public
        service_accounts_enabled: Enable service accounts
        direct_access_grants_enabled: Enable direct access grants
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    # Get current client data
    current_client = await client._make_request(
        "GET", f"/clients/{seg(id)}", realm=realm
    )

    # Update only provided fields
    if client_id is not None:
        current_client["clientId"] = client_id
    if name is not None:
        current_client["name"] = name
    if description is not None:
        current_client["description"] = description
    if enabled is not None:
        current_client["enabled"] = enabled
    if redirect_uris is not None:
        current_client["redirectUris"] = redirect_uris
    if web_origins is not None:
        current_client["webOrigins"] = web_origins
    if public_client is not None:
        current_client["publicClient"] = public_client
    if service_accounts_enabled is not None:
        current_client["serviceAccountsEnabled"] = service_accounts_enabled
    if direct_access_grants_enabled is not None:
        current_client["directAccessGrantsEnabled"] = direct_access_grants_enabled

    await client._make_request(
        "PUT", f"/clients/{seg(id)}", data=current_client, realm=realm
    )
    return {"status": "updated", "message": f"Client {id} updated successfully"}


@mcp.tool()
async def delete_client(id: str, realm: str | None = None) -> dict[str, str]:
    """
    Delete a client.

    Args:
        id: The client's database ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request("DELETE", f"/clients/{seg(id)}", realm=realm)
    return {"status": "deleted", "message": f"Client {id} deleted successfully"}


@mcp.tool()
async def get_client_secret(id: str, realm: str | None = None) -> dict[str, str]:
    """
    Get the client secret.

    Args:
        id: The client's database ID
        realm: Target realm (uses default if not specified)

    Returns:
        Client secret object
    """
    return await client._make_request(
        "GET", f"/clients/{seg(id)}/client-secret", realm=realm
    )


@mcp.tool()
async def regenerate_client_secret(id: str, realm: str | None = None) -> dict[str, str]:
    """
    Regenerate the client secret.

    Args:
        id: The client's database ID
        realm: Target realm (uses default if not specified)

    Returns:
        New client secret object
    """
    return await client._make_request(
        "POST", f"/clients/{seg(id)}/client-secret", realm=realm
    )


@mcp.tool()
async def get_client_service_account(
    id: str, realm: str | None = None
) -> dict[str, Any]:
    """
    Get service account user for a client.

    Args:
        id: The client's database ID
        realm: Target realm (uses default if not specified)

    Returns:
        Service account user object
    """
    return await client._make_request(
        "GET", f"/clients/{seg(id)}/service-account-user", realm=realm
    )
