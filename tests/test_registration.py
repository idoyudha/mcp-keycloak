"""Every tool module must be registered on the MCP server."""

import pytest

from src.main import mcp


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_all_tool_modules_registered():
    tools = await mcp.list_tools()
    names = {tool.name for tool in tools}

    assert len(tools) == 78
    assert "list_authentication_flows" in names
