"""Tests for FastAPI I/O routes, auth enforcement, and Discord permission handling."""

import httpx
import pytest

from app.agents.base_a2a import call_a2a_agent
from app.api.routes import get_repository
from app.config import get_settings
from app.main import create_app
from app.mcp_tools.client_adapter import MCPToolAdapter
from app.mcp_tools.discord_mcp import mcp as discord_mcp
from tests.test_orchestrator import InMemoryRepository


@pytest.mark.asyncio
async def test_api_requires_bearer_token():
    app = create_app("http://testserver")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.get("/api/investigations")
        assert resp.status_code == 401

        health = await client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_api_start_and_get_investigation_end_to_end():
    app = create_app("http://testserver")
    repo = InMemoryRepository()
    app.dependency_overrides[get_repository] = lambda: repo

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        app.state.a2a_http_client = client
        resp = await client.post(
            "/api/investigations?wait=true",
            json={
                "interests": ["Agentic AI", "FastAPI"],
                "objective": "Find open-source repositories and authors",
                "platforms": ["github", "devto", "discord"],
                "max_results_per_platform": 2,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "completed"
        assert body["platform_status"]["github"] == "completed"
        assert body["platform_status"]["devto"] == "completed"
        assert len(body["results"]) >= 2

        fetched = await client.get(f"/api/investigations/{body['investigation_id']}")
        assert fetched.status_code == 200
        assert fetched.json()["investigation_id"] == body["investigation_id"]

        mem = await client.get("/api/memory")
        assert mem.status_code == 200


@pytest.mark.asyncio
async def test_discord_mcp_and_agent_respect_permissions(monkeypatch):
    guild_id = "999000111222333444"
    ch_public = "101000111222333101"
    ch_private = "102000111222333102"
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "fake-bot-token")
    monkeypatch.setenv("DISCORD_GUILD_ID", guild_id)
    get_settings.cache_clear()

    def _mock_discord_transport(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == f"/api/v10/guilds/{guild_id}":
            return httpx.Response(
                200,
                json={
                    "id": guild_id,
                    "name": "Synapse Builders Guild",
                    "description": "Authorized AI builders community",
                    "approximate_member_count": 420,
                },
            )
        if path == f"/api/v10/guilds/{guild_id}/channels":
            return httpx.Response(
                200,
                json=[
                    {"id": ch_public, "name": "agentic-ai", "topic": "Agentic AI workflows", "type": 0},
                    {"id": ch_private, "name": "private-mods", "topic": "Private", "type": 0},
                ],
            )
        if path == f"/api/v10/channels/{ch_public}/messages":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "5001000111222333",
                        "content": "Exploring Agentic AI and LangGraph orchestration patterns!",
                        "timestamp": "2026-12-12T10:00:00Z",
                        "author": {"username": "builder_alice", "bot": False},
                    }
                ],
            )
        if path == f"/api/v10/channels/{ch_private}/messages":
            return httpx.Response(403, json={"message": "Missing Access"})
        return httpx.Response(404)

    real_async_client = httpx.AsyncClient

    class MockDiscordAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(_mock_discord_transport)
            super().__init__(*args, **kwargs)

    # Patch httpx.AsyncClient inside discord_mcp only
    import app.mcp_tools.discord_mcp as dc_mod

    monkeypatch.setattr(dc_mod.httpx, "AsyncClient", MockDiscordAsyncClient)

    try:
        adapter = MCPToolAdapter(discord_mcp)
        forbidden = await adapter.call_tool("get_channel_messages", {"channel_id": ch_private})
        assert forbidden["accessible"] is False

        app = create_app("http://testserver")
        async with real_async_client(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            task_id, state, data = await call_a2a_agent(
                "http://testserver/a2a/discord",
                context_id="ctx-dc-1",
                payload={"interests": ["Agentic AI"], "max_results": 4},
                httpx_client=client,
            )
            assert task_id
            assert state == "TASK_STATE_COMPLETED"
            assert data["status"] == "completed"
            assert any("Synapse Builders Guild" in r["name"] for r in data["results"])
            assert any(
                ev["type"] == "discord_message"
                for r in data["results"]
                for ev in r.get("evidence", [])
            )
    finally:
        monkeypatch.delenv("DISCORD_BOT_TOKEN", raising=False)
        monkeypatch.delenv("DISCORD_GUILD_ID", raising=False)
        get_settings.cache_clear()
