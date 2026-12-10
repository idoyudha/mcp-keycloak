from typing import Any
from urllib.parse import quote

import httpx

from ..common.config import KEYCLOAK_CFG
from ..common.const import DEFAULT_REALM, DEFAULT_REQUEST_TIMEOUT


class KeycloakError(Exception):
    """Raised when a Keycloak API call fails."""


def seg(value: str) -> str:
    """Encode a caller-supplied value as exactly one URL path segment.

    IDs and names come from tool arguments. Left raw, "../clients/x" or
    "u1/groups/g1" would turn a call into a request for a different endpoint.
    """
    if not isinstance(value, str) or value in ("", ".", ".."):
        raise ValueError(f"Not a valid identifier: {value!r}")
    return quote(value, safe="")


class KeycloakClient:
    def __init__(self):
        self.server_url = KEYCLOAK_CFG["server_url"]
        self.username = KEYCLOAK_CFG["username"]
        self.password = KEYCLOAK_CFG["password"]
        self.realm_name = (
            KEYCLOAK_CFG["realm_name"] if KEYCLOAK_CFG["realm_name"] else DEFAULT_REALM
        )
        self.client_id = KEYCLOAK_CFG["client_id"]
        self.client_secret = KEYCLOAK_CFG["client_secret"]
        self.token = None
        self._client = None

    async def _ensure_client(self):
        """Ensure httpx async client exists"""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=DEFAULT_REQUEST_TIMEOUT)
        return self._client

    async def _get_token(self) -> str:
        """Get an access token: client credentials when configured, else admin password"""
        token_url = f"{self.server_url}/auth/realms/{self.realm_name}/protocol/openid-connect/token"

        use_client_credentials = bool(self.client_id and self.client_secret)
        if use_client_credentials:
            data = {
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            }
        else:
            data = {
                "grant_type": "password",
                "username": self.username,
                "password": self.password,
                "client_id": "admin-cli",  # Using admin-cli for admin operations
            }

        client = await self._ensure_client()
        response = await client.post(token_url, data=data)
        if use_client_credentials and response.status_code in (400, 401):
            raise KeycloakError(
                f"Keycloak rejected the client_credentials grant for client "
                f"'{self.client_id}' (HTTP {response.status_code}). Check the client "
                f"secret and that the client has its service account enabled."
            )
        response.raise_for_status()

        self.token = response.json()["access_token"]
        return self.token

    async def _get_headers(self) -> dict[str, str]:
        """Get headers with authorization token"""
        if not self.token:
            await self._get_token()

        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        data: dict | None = None,
        params: dict | None = None,
        skip_realm: bool = False,
        realm: str | None = None,
    ) -> Any:
        """Make authenticated request to Keycloak API"""
        if skip_realm:
            url = f"{self.server_url}/auth/admin{endpoint}"
        else:
            # Use provided realm or fall back to configured realm
            target_realm = realm if realm is not None else self.realm_name
            url = f"{self.server_url}/auth/admin/realms/{seg(target_realm)}{endpoint}"

        try:
            client = await self._ensure_client()
            headers = await self._get_headers()

            response = await client.request(
                method=method,
                url=url,
                headers=headers,
                json=data,
                params=params,
            )

            # If token expired, refresh and retry
            if response.status_code == 401:
                await self._get_token()
                headers = await self._get_headers()
                response = await client.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=data,
                    params=params,
                )

            response.raise_for_status()

            if response.content:
                return response.json()
            return None

        except httpx.RequestError as e:
            raise KeycloakError(f"Keycloak API request failed: {e!s}") from e

    async def close(self):
        """Close the httpx client"""
        if self._client:
            await self._client.aclose()
            self._client = None
