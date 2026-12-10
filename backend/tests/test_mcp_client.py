"""Tests MCP tool discovery, structured invocation, and explicit approval validation."""

import asyncio

import pytest

from app.mcp.client import CareerPilotMCPClient
from app.mcp.tools import save_job_application


class FakeTool:
    name = "analyze_resume"

    def model_dump(self, **kwargs):
        return {"name": self.name, "inputSchema": {"type": "object"}}


class FakeResult:
    is_error = False
    structured_content = {"skills": ["Python"]}
    content = []


class FakeClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def list_tools(self):
        return type("ToolList", (), {"tools": [FakeTool()]})()

    async def call_tool(self, name, arguments):
        assert name == "analyze_resume"
        assert arguments == {"resume_id": 3}
        return FakeResult()


def test_client_discovers_and_invokes_a_structured_tool() -> None:
    client = CareerPilotMCPClient(client_factory=FakeClient)
    tools = asyncio.run(client.discover_tools())
    result = asyncio.run(client.call_tool("analyze_resume", {"resume_id": 3}))
    assert tools[0]["name"] == "analyze_resume"
    assert result == {"skills": ["Python"]}


def test_client_rejects_undiscovered_tool() -> None:
    client = CareerPilotMCPClient(client_factory=FakeClient)
    with pytest.raises(ValueError, match="does not expose"):
        asyncio.run(client.call_tool("delete_everything", {}))


def test_application_tracker_requires_explicit_approval() -> None:
    with pytest.raises(ValueError, match="Explicit user approval"):
        asyncio.run(save_job_application(4, approval_confirmed=False))
