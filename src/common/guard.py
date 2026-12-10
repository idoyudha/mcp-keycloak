"""Stops the server from changing its own permission setup.

Who may use which tool is decided by roles on this server's Keycloak client,
handed out through groups. Those are managed in the Keycloak admin console; no
caller, whatever their roles, may change them through the server itself.
"""

import logging
from typing import Any

from ..tools.keycloak_client import seg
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
    "delete_group": ("_protected_group", "_protected_descendant"),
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


def _same(left: Any, right: str) -> bool:
    # Some Keycloak databases match names and IDs case-insensitively.
    return isinstance(left, str) and left.casefold() == right.casefold()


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
        realm = arguments.get("realm")
        if realm is not None and not _same(realm, self._realm):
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
        if _same(client_uuid, await self._own_client_uuid()):
            return "it targets the server's own client"
        return None

    async def _service_account(self, arguments) -> str | None:
        if self._service_account_id is None:
            uuid = await self._own_client_uuid()
            user = await self._get(f"/clients/{seg(uuid)}/service-account-user")
            self._service_account_id = user["id"]
        if _same(arguments["user_id"], self._service_account_id):
            return "it targets the server's own service account"
        return None

    async def _protected_group(self, arguments) -> str | None:
        group_id = arguments["group_id"]
        seen = set()
        # Members inherit the roles of every parent group, so walk up the tree.
        while group_id and group_id not in seen:
            seen.add(group_id)
            if await self._grants_own_roles(group_id):
                return "the group grants roles on the server's client"
            group_id = (await self._get(f"/groups/{seg(group_id)}")).get("parentId")
        return None

    async def _protected_descendant(self, arguments) -> str | None:
        # Deleting a group deletes its subgroups with it.
        pending = [arguments["group_id"]]
        seen = set()
        while pending:
            group_id = pending.pop()
            if group_id in seen:
                continue
            seen.add(group_id)
            for child in await self._children(group_id):
                if await self._grants_own_roles(child["id"]):
                    return "a subgroup grants roles on the server's client"
                pending.append(child["id"])
        return None

    async def _children(self, group_id: str) -> list[dict]:
        children, page = [], 100
        while True:
            batch = await self._get(
                f"/groups/{seg(group_id)}/children",
                {"first": len(children), "max": page},
            )
            children += batch
            if len(batch) < page:
                return children

    async def _grants_own_roles(self, group_id: str) -> bool:
        uuid = await self._own_client_uuid()
        return bool(
            await self._get(
                f"/groups/{seg(group_id)}/role-mappings/clients/{seg(uuid)}/composite"
            )
        )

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
        pending, seen = [role_name], set()
        # A realm role can include other realm roles, which include ours.
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            role = f"/roles/{seg(name)}/composites"
            if await self._get(f"{role}/clients/{seg(uuid)}"):
                return f"realm role '{role_name}' includes roles on the server's client"
            pending += [inner["name"] for inner in await self._get(f"{role}/realm")]
        return None
