import pytest

from src.common.permissions import ALL_ROLES, required_role, tool_roles
from src.main import mcp


@pytest.mark.parametrize(
    ("tool_name", "module", "role"),
    [
        ("list_users", "src.tools.user_tools", "users:read"),
        ("count_users", "src.tools.user_tools", "users:read"),
        ("reset_user_password", "src.tools.user_tools", "users:write"),
        ("get_group_members", "src.tools.group_tools", "groups:read"),
        ("create_realm_role", "src.tools.role_tools", "roles:write"),
        ("update_realm_settings", "src.tools.realm_tools", "realm:write"),
        (
            "get_flow_executions",
            "src.tools.authentication_management_tools",
            "auth-flows:read",
        ),
        # Returns a credential, so reading it needs write access.
        ("get_client_secret", "src.tools.client_tools", "clients:write"),
    ],
)
def test_required_role(tool_name, module, role):
    assert required_role(tool_name, module) == role


def test_unknown_module_is_rejected():
    with pytest.raises(KeyError):
        required_role("list_things", "src.tools.thing_tools")


def test_there_are_twelve_roles():
    assert len(ALL_ROLES) == 12
    assert "auth-flows:write" in ALL_ROLES


def test_every_registered_tool_is_classified():
    roles = tool_roles(mcp)

    assert len(roles) == 78
    assert set(roles.values()) <= ALL_ROLES
