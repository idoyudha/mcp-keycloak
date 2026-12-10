"""Access control exercised through the SDK's real HTTP transport."""

import json

import httpx
import pytest
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer

from src.common.access_middleware import AccessMiddleware

HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


class FakeVerifier:
    """Token text is the comma-separated role list; one user throughout."""

    async def verify_token(self, token):
        if token == "invalid":
            return None
        roles = [role for role in token.split(",") if role != "none"]
        return AccessToken(token=token, client_id="cli", scopes=roles, subject="u1")


@pytest.fixture
async def http():
    server = MCPServer(
        "test",
        auth=AuthSettings(
            issuer_url="http://kc.test/auth/realms/demo",
            resource_server_url="http://127.0.0.1:8000/mcp",
            validate_token_resource=False,
        ),
        token_verifier=FakeVerifier(),
    )

    @server.tool()
    async def list_users() -> str:
        return "users"

    @server.tool()
    async def create_user() -> str:
        return "created"

    server.middleware.append(
        AccessMiddleware({"list_users": "users:read", "create_user": "users:write"})
    )
    app = server.streamable_http_app()
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000", headers=HEADERS
        ) as client,
    ):
        yield client


def message(response, request_id):
    if "text/event-stream" not in response.headers.get("content-type", ""):
        return response.json()
    for line in response.text.splitlines():
        if line.startswith("data:"):
            payload = json.loads(line[5:])
            if payload.get("id") == request_id:
                return payload
    raise AssertionError(f"no reply in {response.text!r}")


class Session:
    def __init__(self, client):
        self.client = client
        self.headers = {}
        self.next_id = 0

    async def rpc(self, token, method, params=None):
        self.next_id += 1
        body = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            body["params"] = params
        response = await self.client.post(
            "/mcp",
            json=body,
            headers={**self.headers, "Authorization": f"Bearer {token}"},
        )
        if response.status_code != 200:
            return response.status_code
        if "mcp-session-id" in response.headers:
            self.headers["mcp-session-id"] = response.headers["mcp-session-id"]
        return message(response, self.next_id)

    async def start(self, token):
        reply = await self.rpc(
            token,
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "t", "version": "0"},
            },
        )
        if isinstance(reply, int):
            return reply
        self.headers["mcp-protocol-version"] = reply["result"]["protocolVersion"]
        await self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            headers={**self.headers, "Authorization": f"Bearer {token}"},
        )
        return 200

    async def tools(self, token):
        reply = await self.rpc(token, "tools/list", {})
        return sorted(tool["name"] for tool in reply["result"]["tools"])

    async def call(self, token, name):
        reply = await self.rpc(token, "tools/call", {"name": name, "arguments": {}})
        result = reply["result"]
        return result.get("isError", False), result["content"][0]["text"]


@pytest.mark.anyio
async def test_requests_without_a_valid_token_are_refused(http):
    assert (await http.post("/mcp", json={})).status_code == 401
    assert await Session(http).start("invalid") == 401


@pytest.mark.anyio
async def test_roles_decide_what_is_listed_and_callable(http):
    session = Session(http)
    assert await session.start("users:read") == 200

    assert await session.tools("users:read") == ["list_users"]
    assert await session.call("users:read", "list_users") == (False, "users")
    assert await session.call("users:read", "create_user") == (
        True,
        "Permission denied: tool 'create_user' requires role 'users:write'.",
    )


@pytest.mark.anyio
async def test_roles_are_read_from_each_request_not_from_the_session(http):
    session = Session(http)
    assert await session.start("users:read,users:write") == 200
    assert await session.tools("users:read,users:write") == [
        "create_user",
        "list_users",
    ]

    # Same user, same session, but the new token no longer carries the roles.
    assert await session.tools("none") == []
    is_error, _ = await session.call("none", "create_user")
    assert is_error is True
