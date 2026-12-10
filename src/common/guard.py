"""Stops the server from changing its own permission setup.

Who may use which tool is decided by roles on this server's Keycloak client,
handed out through groups. Those are managed in the Keycloak admin console; no
caller, whatever their roles, may change them through the server itself.
"""

import logging
from typing import Any

from .access_middleware import PermissionDenied

logger = logging.getLogger(__name__)

# Tool -> checks to run. Each check returns a reason when the call must be blocked.
RULES: dict[str, tuple[str, ...]] = {
    "update_client": ("_own_client_by_id",),
    "delete_client": ("_own_client_by_id",),
    "get_client_secret": ("_own_client_by_id",),
    "regenerate_client_secret": ("_own_client_by_id",),
    "create_client_role": ("_own_client_by_client_id",),
    "assign_client_role_to_user": ("_own_client_by_client_id", "_service_account"),
    "update_group": ("_protected_group",),
    "delete_group": ("_protected_group",),
    "add_user_to_group": ("_protected_group", "_service_account"),
    "remove_user_from_group": ("_protected_group", "_service_account"),
    "add_realm_default_group": ("_protected_group",),
    "remove_realm_default_group": ("_protected_group",),
    "assign_realm_role_to_user": ("_carrier_roles", "_service_account"),
    "remove_realm_role_from_user": ("_carrier_roles", "_service_account"),
    "update_realm_role": ("_carrier_role",),
    "delete_realm_role": ("_carrier_role",),
    "update_user": ("_service_account",),
    "delete_user": ("_service_account",),
    "reset_user_password": ("_service_account",),
    "logout_user": ("_service_account",),
}


class Guard:
    def __init__(self, kc, own_client_id: str, realm: str):
        self._kc = kc
        self._own_client_id = own_client_id
        self._realm = realm
        self._own_uuid: str | None = None
        self._service_account_id: str | None = None

    async def check(self, tool_name: str, arguments: dict[str, Any]) -> None:
        """Raise PermissionDenied when the call would touch the permission setup."""
        checks = RULES.get(tool_name)
        if not checks:
            return
        # Only the realm that holds this server's client is protected.
        if arguments.get("realm") not in (None, self._realm):
            return

        try:
            for name in checks:
                reason = await getattr(self, name)(arguments)
                if reason:
                    break
        except Exception as error:
            # Fail closed: whatever went wrong, an unverifiable call is a blocked one.
            logger.warning("Guard could not verify %s: %r", tool_name, error)
            raise PermissionDenied(
                f"Blocked: could not verify that {tool_name} leaves the MCP server's "
                f"own permission setup untouched ({type(error).__name__})."
            ) from error

        if reason:
            raise PermissionDenied(
                f"Blocked: {tool_name} would change the MCP server's own permission "
                f"setup ({reason}). Do this in the Keycloak admin console."
            )

    async def _get(self, endpoint: str, params: dict | None = None) -> Any:
        return await self._kc._make_request(
            "GET", endpoint, params=params, realm=self._realm
        )

    async def _own_client_uuid(self) -> str:
        if self._own_uuid is None:
            clients = await self._get("/clients", {"clientId": self._own_client_id})
            self._own_uuid = clients[0]["id"]
        return self._own_uuid

    async def _own_client_by_id(self, arguments) -> str | None:
        return await self._is_own_client(arguments["id"])

    async def _own_client_by_client_id(self, arguments) -> str | None:
        return await self._is_own_client(arguments["client_id"])

    async def _is_own_client(self, client_uuid: str) -> str | None:
        if client_uuid == await self._own_client_uuid():
            return "it targets the server's own client"
        return None

    async def _service_account(self, arguments) -> str | None:
        if self._service_account_id is None:
            uuid = await self._own_client_uuid()
            user = await self._get(f"/clients/{uuid}/service-account-user")
            self._service_account_id = user["id"]
        if arguments["user_id"] == self._service_account_id:
            return "it targets the server's own service account"
        return None

    async def _protected_group(self, arguments) -> str | None:
        uuid = await self._own_client_uuid()
        group_id = arguments["group_id"]
        seen = set()
        # Members inherit the roles of every parent group, so walk up the tree.
        while group_id and group_id not in seen:
            seen.add(group_id)
            roles = await self._get(
                f"/groups/{group_id}/role-mappings/clients/{uuid}/composite"
            )
            if roles:
                return "the group grants roles on the server's client"
            group_id = (await self._get(f"/groups/{group_id}")).get("parentId")
        return None

    async def _carrier_roles(self, arguments) -> str | None:
        for role_name in arguments["role_names"]:
            reason = await self._carries_own_roles(role_name)
            if reason:
                return reason
        return None

    async def _carrier_role(self, arguments) -> str | None:
        return await self._carries_own_roles(arguments["role_name"])

    async def _carries_own_roles(self, role_name: str) -> str | None:
        uuid = await self._own_client_uuid()
        if await self._get(f"/roles/{role_name}/composites/clients/{uuid}"):
            return f"realm role '{role_name}' includes roles on the server's client"
        return None
