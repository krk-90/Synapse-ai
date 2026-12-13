"""Tests for A2A 1.0 AgentCards and JSON-RPC task execution across all 4 agents."""

import httpx
import pytest

from app.agents.base_a2a import call_a2a_agent
from app.main import create_app


@pytest.mark.asyncio
async def test_all_a2a_agent_cards_exposed():
    app = create_app("http://testserver")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        expected = {
            "/a2a/github": "github-research",
            "/a2a/devto": "devto-research",
            "/a2a/discord": "discord-research",
            "/a2a/interest-graph": "interest-graph-analysis",
        }
        for path, skill_id in expected.items():
            resp = await client.get(f"{path}/.well-known/agent-card.json")
            assert resp.status_code == 200
            card = resp.json()
            assert skill_id in [s["id"] for s in card["skills"]]
            assert card["supportedInterfaces"][0]["protocolBinding"] == "JSONRPC"


@pytest.mark.asyncio
async def test_a2a_github_devto_discord_and_interest_graph_tasks():
    app = create_app("http://testserver")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        # 1. Interest Graph Agent (analyze)
        ig_task_id, ig_state, ig_data = await call_a2a_agent(
            "http://testserver/a2a/interest-graph",
            context_id="ctx-test-1",
            payload={
                "mode": "analyze",
                "interests": ["Agentic AI", "AI Security"],
                "objective": "Find collaborators building secure AI agents",
                "memory_interests": [],
            },
            httpx_client=client,
        )
        assert ig_task_id
        assert ig_state == "TASK_STATE_COMPLETED"
        assert any(n["origin"] == "explicit" for n in ig_data.get("nodes", []))

        # 2. GitHub Research Agent
        gh_task_id, gh_state, gh_data = await call_a2a_agent(
            "http://testserver/a2a/github",
            context_id="ctx-test-1",
            payload={
                "interests": ["Agentic AI", "LangGraph"],
                "queries": ["langgraph"],
                "max_results": 3,
            },
            httpx_client=client,
        )
        assert gh_task_id
        assert gh_state == "TASK_STATE_COMPLETED"
        assert gh_data["status"] == "completed"
        assert gh_data["provenance"]["mcp_server"] == "synapse-github-mcp"
        assert len(gh_data["results"]) >= 1
        assert all(r["evidence"] for r in gh_data["results"])

        # 3. DEV.to Research Agent
        dt_task_id, dt_state, dt_data = await call_a2a_agent(
            "http://testserver/a2a/devto",
            context_id="ctx-test-1",
            payload={
                "interests": ["AI"],
                "queries": ["ai"],
                "max_results": 3,
            },
            httpx_client=client,
        )
        assert dt_task_id
        assert dt_state == "TASK_STATE_COMPLETED"
        assert dt_data["status"] == "completed"
        assert dt_data["provenance"]["mcp_server"] == "synapse-devto-mcp"
        assert len(dt_data["results"]) >= 1

        # 4. Discord Research Agent (not_configured when bot token/guild unset)
        dc_task_id, dc_state, dc_data = await call_a2a_agent(
            "http://testserver/a2a/discord",
            context_id="ctx-test-1",
            payload={"interests": ["AI"], "max_results": 3},
            httpx_client=client,
        )
        assert dc_task_id
        assert dc_state == "TASK_STATE_COMPLETED"
        assert dc_data["status"] in {"not_configured", "completed"}
