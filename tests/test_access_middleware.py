import logging
from types import SimpleNamespace

import pytest
from mcp.server.auth.provider import AccessToken

from src.common import access_middleware
from src.common.access_middleware import AccessMiddleware, PermissionDenied

ROLES_BY_TOOL = {
    "list_users": "users:read",
    "create_user": "users:write",
    "list_groups": "groups:read",
}


def request(method, **params):
    return SimpleNamespace(method=method, params=params or None)


class Downstream:
    """Stands in for the rest of the server and records whether it ran."""

    def __init__(self, result=None):
        self.calls = 0
        self.result = result if result is not None else {"content": []}

    async def __call__(self, ctx):
        self.calls += 1
        return self.result


@pytest.fixture
def as_user(monkeypatch):
    def login(*scopes, username="alice"):
        token = AccessToken(
            token="t",
            client_id="c",
            scopes=list(scopes),
            subject="user-123",
            claims={"preferred_username": username},
        )
        monkeypatch.setattr(access_middleware, "get_access_token", lambda: token)

    return login


def text_of(result):
    return result.content[0].text


@pytest.mark.anyio
async def test_tool_list_only_shows_tools_the_caller_may_use(as_user):
    as_user("users:read")
    downstream = Downstream({"tools": [{"name": name} for name in ROLES_BY_TOOL]})

    result = await AccessMiddleware(ROLES_BY_TOOL)(request("tools/list"), downstream)

    assert [tool["name"] for tool in result["tools"]] == ["list_users"]


@pytest.mark.anyio
async def test_call_without_the_role_is_denied_and_never_runs(as_user):
    as_user("users:read")
    downstream = Downstream()

    result = await AccessMiddleware(ROLES_BY_TOOL)(
        request("tools/call", name="create_user", arguments={"username": "bob"}),
        downstream,
    )

    assert downstream.calls == 0
    assert result.is_error is True
    assert text_of(result) == (
        "Permission denied: tool 'create_user' requires role 'users:write'."
    )


@pytest.mark.anyio
async def test_write_role_does_not_grant_read(as_user):
    as_user("users:write")
    downstream = Downstream()

    result = await AccessMiddleware(ROLES_BY_TOOL)(
        request("tools/call", name="list_users"), downstream
    )

    assert downstream.calls == 0
    assert result.is_error is True


@pytest.mark.anyio
async def test_call_with_the_role_runs_the_tool(as_user):
    as_user("users:write")
    downstream = Downstream({"content": [{"type": "text", "text": "created"}]})

    result = await AccessMiddleware(ROLES_BY_TOOL)(
        request("tools/call", name="create_user", arguments={"username": "bob"}),
        downstream,
    )

    assert downstream.calls == 1
    assert result == {"content": [{"type": "text", "text": "created"}]}


@pytest.mark.anyio
async def test_caller_without_a_token_gets_nothing(monkeypatch):
    monkeypatch.setattr(access_middleware, "get_access_token", lambda: None)
    downstream = Downstream({"tools": [{"name": "list_users"}]})
    middleware = AccessMiddleware(ROLES_BY_TOOL)

    listed = await middleware(request("tools/list"), downstream)
    called = await middleware(request("tools/call", name="list_users"), downstream)

    assert listed["tools"] == []
    assert called.is_error is True
    assert downstream.calls == 1  # only the list reached the server


@pytest.mark.anyio
async def test_unknown_tool_is_left_to_the_server(as_user):
    as_user("users:read")
    downstream = Downstream()

    await AccessMiddleware(ROLES_BY_TOOL)(
        request("tools/call", name="no_such_tool"), downstream
    )

    assert downstream.calls == 1


@pytest.mark.anyio
async def test_call_without_a_name_is_left_to_the_server(as_user):
    as_user("users:read")
    downstream = Downstream()

    await AccessMiddleware(ROLES_BY_TOOL)(request("tools/call"), downstream)

    assert downstream.calls == 1


@pytest.mark.anyio
async def test_guard_can_block_an_authorized_call(as_user):
    as_user("users:write")
    downstream = Downstream()
    seen = {}

    async def guard(tool_name, arguments):
        seen.update(tool=tool_name, arguments=arguments)
        raise PermissionDenied("Blocked: not this one.")

    result = await AccessMiddleware(ROLES_BY_TOOL, guard)(
        request("tools/call", name="create_user", arguments={"username": "bob"}),
        downstream,
    )

    assert seen == {"tool": "create_user", "arguments": {"username": "bob"}}
    assert downstream.calls == 0
    assert result.is_error is True
    assert text_of(result) == "Blocked: not this one."


@pytest.mark.anyio
async def test_guard_is_not_consulted_for_denied_calls(as_user):
    as_user("users:read")

    async def guard(tool_name, arguments):
        raise AssertionError("guard must not run for a denied call")

    result = await AccessMiddleware(ROLES_BY_TOOL, guard)(
        request("tools/call", name="create_user", arguments={}), Downstream()
    )

    assert text_of(result).startswith("Permission denied")


@pytest.mark.anyio
async def test_other_methods_pass_through(as_user):
    as_user()
    downstream = Downstream({"ok": True})

    result = await AccessMiddleware(ROLES_BY_TOOL)(request("initialize"), downstream)

    assert result == {"ok": True}


@pytest.mark.anyio
async def test_calls_are_logged_without_their_arguments(as_user, caplog):
    as_user("users:read", username="alice")
    caplog.set_level(logging.INFO, logger="src.common.access_middleware")
    middleware = AccessMiddleware(ROLES_BY_TOOL)

    await middleware(
        request("tools/call", name="create_user", arguments={"password": "s3cret"}),
        Downstream(),
    )
    await middleware(request("tools/call", name="list_users"), Downstream())

    assert "user=alice tool=create_user role=users:write decision=denied" in caplog.text
    assert "user=alice tool=list_users role=users:read decision=allowed" in caplog.text
    assert "s3cret" not in caplog.text
