import httpx
import pytest

from src.common.access_middleware import PermissionDenied
from src.common.guard import Guard
from src.tools.keycloak_client import KeycloakError

OWN_UUID = "uuid-own"
SA_USER = "sa-user"


class FakeKeycloak:
    """Answers the admin API lookups the guard makes and records them."""

    def __init__(self, responses=None):
        self.requests = []
        self.responses = {
            "/clients": [{"id": OWN_UUID, "clientId": "mcp-keycloak"}],
            f"/clients/{OWN_UUID}/service-account-user": {"id": SA_USER},
            # "admins" carries one of this server's roles; "staff" is its child.
            f"/groups/admins/role-mappings/clients/{OWN_UUID}/composite": [
                {"name": "users:write"}
            ],
            f"/groups/staff/role-mappings/clients/{OWN_UUID}/composite": [],
            "/groups/staff": {"id": "staff", "parentId": "admins"},
            f"/groups/plain/role-mappings/clients/{OWN_UUID}/composite": [],
            "/groups/plain": {"id": "plain"},
            "/groups/plain/children": [],
            "/groups/staff/children": [],
            "/groups/admins/children": [{"id": "staff"}],
            # "org" is an ordinary group that contains the protected "admins".
            f"/groups/org/role-mappings/clients/{OWN_UUID}/composite": [],
            "/groups/org": {"id": "org"},
            "/groups/org/children": [{"id": "admins"}],
            # "manager" includes "mcp-admin", which includes this server's roles.
            f"/roles/manager/composites/clients/{OWN_UUID}": [],
            "/roles/manager/composites/realm": [{"name": "mcp-admin"}],
            "/roles/mcp-admin/composites/realm": [],
            "/roles/auditor/composites/realm": [{"name": "auditor"}],
            f"/roles/mcp-admin/composites/clients/{OWN_UUID}": [
                {"name": "users:write"}
            ],
            f"/roles/auditor/composites/clients/{OWN_UUID}": [],
        }
        self.responses.update(responses or {})

    async def _make_request(self, method, endpoint, params=None, realm=None, **_):
        self.requests.append((method, endpoint, realm))
        response = self.responses[endpoint]
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def keycloak():
    return FakeKeycloak()


@pytest.fixture
def guard(keycloak):
    return Guard(keycloak, own_client_id="mcp-keycloak", realm="demo")


BLOCKED = [
    ("update_client", {"id": OWN_UUID}),
    ("delete_client", {"id": OWN_UUID}),
    ("get_client_secret", {"id": OWN_UUID}),
    ("regenerate_client_secret", {"id": OWN_UUID}),
    ("create_client_role", {"client_id": OWN_UUID, "name": "x"}),
    ("assign_client_role_to_user", {"user_id": "u1", "client_id": OWN_UUID}),
    ("update_group", {"group_id": "admins"}),
    ("delete_group", {"group_id": "admins"}),
    ("add_user_to_group", {"user_id": "u1", "group_id": "admins"}),
    ("remove_user_from_group", {"user_id": "u1", "group_id": "admins"}),
    ("add_user_to_group", {"user_id": "u1", "group_id": "staff"}),  # inherited
    ("add_realm_default_group", {"group_id": "admins"}),
    ("remove_realm_default_group", {"group_id": "admins"}),
    ("assign_realm_role_to_user", {"user_id": "u1", "role_names": ["mcp-admin"]}),
    (
        "remove_realm_role_from_user",
        {"user_id": "u1", "role_names": ["auditor", "mcp-admin"]},
    ),
    ("update_realm_role", {"role_name": "mcp-admin"}),
    ("delete_realm_role", {"role_name": "mcp-admin"}),
    ("delete_group", {"group_id": "org"}),  # would delete "admins" with it
    ("assign_realm_role_to_user", {"user_id": "u1", "role_names": ["manager"]}),
    ("delete_realm_role", {"role_name": "manager"}),
    ("delete_client", {"id": OWN_UUID.upper()}),  # case-insensitive databases
    ("delete_client", {"id": OWN_UUID, "realm": "DEMO"}),
    ("update_user", {"user_id": SA_USER}),
    ("delete_user", {"user_id": SA_USER}),
    ("reset_user_password", {"user_id": SA_USER, "password": "x"}),
    ("logout_user", {"user_id": SA_USER}),
    ("assign_realm_role_to_user", {"user_id": SA_USER, "role_names": ["auditor"]}),
    ("assign_client_role_to_user", {"user_id": SA_USER, "client_id": "other"}),
    ("add_user_to_group", {"user_id": SA_USER, "group_id": "plain"}),
    ("remove_user_from_group", {"user_id": SA_USER, "group_id": "plain"}),
]

ALLOWED = [
    ("update_client", {"id": "uuid-other"}),
    ("delete_client", {"id": "uuid-other"}),
    ("get_client_secret", {"id": "uuid-other"}),
    ("regenerate_client_secret", {"id": "uuid-other"}),
    ("create_client_role", {"client_id": "uuid-other", "name": "x"}),
    ("assign_client_role_to_user", {"user_id": "u1", "client_id": "uuid-other"}),
    ("update_group", {"group_id": "plain"}),
    ("update_group", {"group_id": "org"}),  # renaming a parent changes no roles
    ("delete_group", {"group_id": "plain"}),
    ("add_user_to_group", {"user_id": "u1", "group_id": "plain"}),
    ("remove_user_from_group", {"user_id": "u1", "group_id": "plain"}),
    ("add_realm_default_group", {"group_id": "plain"}),
    ("remove_realm_default_group", {"group_id": "plain"}),
    ("assign_realm_role_to_user", {"user_id": "u1", "role_names": ["auditor"]}),
    ("remove_realm_role_from_user", {"user_id": "u1", "role_names": ["auditor"]}),
    ("update_realm_role", {"role_name": "auditor"}),
    ("delete_realm_role", {"role_name": "auditor"}),
    ("update_user", {"user_id": "u1"}),
    ("delete_user", {"user_id": "u1"}),
    ("reset_user_password", {"user_id": "u1", "password": "x"}),
    ("logout_user", {"user_id": "u1"}),
]


@pytest.mark.anyio
@pytest.mark.parametrize(("tool", "arguments"), BLOCKED)
async def test_blocks_changes_to_its_own_permission_setup(guard, tool, arguments):
    with pytest.raises(PermissionDenied) as denied:
        await guard.check(tool, arguments)

    message = str(denied.value)
    assert message.startswith(f"Blocked: {tool} would change the MCP server's own")
    assert message.endswith("Do this in the Keycloak admin console.")


@pytest.mark.anyio
@pytest.mark.parametrize(("tool", "arguments"), ALLOWED)
async def test_allows_the_same_tools_on_other_targets(guard, tool, arguments):
    await guard.check(tool, arguments)


@pytest.mark.anyio
async def test_unguarded_tools_cost_no_lookups(guard, keycloak):
    await guard.check("list_users", {})
    await guard.check("create_user", {"username": "bob"})

    assert keycloak.requests == []


@pytest.mark.anyio
async def test_other_realms_are_not_guarded(guard, keycloak):
    await guard.check("delete_client", {"id": OWN_UUID, "realm": "other"})

    assert keycloak.requests == []


@pytest.mark.anyio
async def test_the_configured_realm_named_explicitly_is_guarded(guard):
    with pytest.raises(PermissionDenied):
        await guard.check("delete_client", {"id": OWN_UUID, "realm": "demo"})


@pytest.mark.anyio
async def test_lookups_target_the_configured_realm(guard, keycloak):
    await guard.check("delete_group", {"group_id": "plain"})

    assert {realm for _, _, realm in keycloak.requests} == {"demo"}


@pytest.mark.anyio
async def test_a_failed_lookup_blocks_the_call():
    request = httpx.Request("GET", "http://kc.test")
    not_found = httpx.HTTPStatusError(
        "404", request=request, response=httpx.Response(404, request=request)
    )
    keycloak = FakeKeycloak(
        {f"/groups/ghost/role-mappings/clients/{OWN_UUID}/composite": not_found}
    )
    guard = Guard(keycloak, own_client_id="mcp-keycloak", realm="demo")

    with pytest.raises(PermissionDenied) as denied:
        await guard.check("delete_group", {"group_id": "ghost"})

    assert "could not verify" in str(denied.value)


@pytest.mark.anyio
async def test_a_missing_argument_blocks_the_call(guard):
    with pytest.raises(PermissionDenied) as denied:
        await guard.check("delete_group", {})

    assert "could not verify" in str(denied.value)


@pytest.mark.anyio
async def test_own_client_is_looked_up_once(guard, keycloak):
    await guard.check("delete_client", {"id": "uuid-other"})
    await guard.check("update_client", {"id": "uuid-other"})

    assert [endpoint for _, endpoint, _ in keycloak.requests] == ["/clients"]


@pytest.mark.anyio
async def test_an_unreachable_keycloak_blocks_the_call():
    keycloak = FakeKeycloak({"/clients": KeycloakError("connection refused")})
    guard = Guard(keycloak, own_client_id="mcp-keycloak", realm="demo")

    with pytest.raises(PermissionDenied) as denied:
        await guard.check("delete_client", {"id": "uuid-other"})

    assert "could not verify" in str(denied.value)
