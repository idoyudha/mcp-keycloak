"""Caller-supplied IDs must stay a single URL path segment.

Without this, an ID such as "../clients/<uuid>/client-secret" lets a caller
reach any admin endpoint through a tool they are allowed to use.
"""

import re
from pathlib import Path

import httpx
import pytest

from src.tools import user_tools
from src.tools.keycloak_client import KeycloakClient, seg


def test_slashes_and_url_syntax_are_encoded():
    assert seg("../clients/abc") == "..%2Fclients%2Fabc"
    assert seg("abc?first=0#frag") == "abc%3Ffirst%3D0%23frag"
    assert seg("first broker login") == "first%20broker%20login"
    assert seg("users:read") == "users%3Aread"


@pytest.mark.parametrize("value", ["..", ".", "", None, 7])
def test_values_that_cannot_be_a_path_segment_are_refused(value):
    with pytest.raises(ValueError):
        seg(value)


@pytest.fixture
def requested(monkeypatch):
    calls = []

    async def fake_request(method, endpoint, **_):
        calls.append((method, endpoint))
        return {}

    monkeypatch.setattr(user_tools.client, "_make_request", fake_request)
    return calls


@pytest.mark.anyio
async def test_an_id_cannot_climb_to_another_endpoint(requested):
    await user_tools.get_user(user_id="../clients/abc/client-secret")

    assert requested == [("GET", "/users/..%2Fclients%2Fabc%2Fclient-secret")]


@pytest.mark.anyio
async def test_an_id_cannot_extend_into_a_sub_resource(requested):
    await user_tools.delete_user(user_id="u1/groups/g1")

    assert requested == [("DELETE", "/users/u1%2Fgroups%2Fg1")]


@pytest.mark.anyio
async def test_a_dot_segment_id_never_reaches_keycloak(requested):
    with pytest.raises(ValueError):
        await user_tools.delete_user(user_id="..")

    assert requested == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("realm", "path"),
    [
        ("x/../demo", "/auth/admin/realms/x%2F..%2Fdemo/users"),
        ("demo?x=1", "/auth/admin/realms/demo%3Fx%3D1/users"),
        ("demo", "/auth/admin/realms/demo/users"),
    ],
)
async def test_the_realm_argument_cannot_redirect_the_request(realm, path):
    seen = []

    def handler(request):
        seen.append(request.url.raw_path.decode())
        return httpx.Response(200, json=[])

    client = KeycloakClient()
    client.server_url = "http://kc.test"
    client.token = "tok"
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    await client._make_request("GET", "/users", realm=realm)

    assert seen == [path]


def test_every_tool_encodes_the_values_it_puts_in_a_path():
    raw = re.compile(r"\{(?!seg\()")
    offenders = [
        f"{source.name}:{number}"
        for source in Path("src/tools").glob("*_tools.py")
        for number, line in enumerate(source.read_text().splitlines(), 1)
        if 'f"/' in line and raw.search(line)
    ]

    assert offenders == []
