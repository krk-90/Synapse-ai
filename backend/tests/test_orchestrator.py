"""Tests for LangGraph orchestration, input validation, and partial failure handling."""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import httpx
from pydantic import ValidationError
import pytest

from app.main import create_app
from app.orchestrator import workflow as wf_module
from app.orchestrator.workflow import SynapseOrchestrator
from app.schemas import (
    AgentTaskRecord,
    DiscoveredResult,
    InterestEdge,
    InterestNode,
    InvestigationRequest,
    InvestigationResponse,
)


class _FakeTableQuery:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def select(self, *_args: Any, **_kwargs: Any) -> "_FakeTableQuery":
        return self

    def eq(self, *_args: Any, **_kwargs: Any) -> "_FakeTableQuery":
        return self

    def order(self, *_args: Any, **_kwargs: Any) -> "_FakeTableQuery":
        return self

    def limit(self, *_args: Any, **_kwargs: Any) -> "_FakeTableQuery":
        return self

    def upsert(self, data: Any, **_kwargs: Any) -> "_FakeTableQuery":
        if isinstance(data, list):
            self._rows.extend(data)
        else:
            self._rows.append(data)
        return self

    def execute(self) -> Any:
        return type("Resp", (), {"data": self._rows})()


class _FakeSupabaseClient:
    def __init__(self) -> None:
        self.memory_rows: list[dict[str, Any]] = []

    def table(self, name: str) -> _FakeTableQuery:
        if name == "memory":
            return _FakeTableQuery(self.memory_rows)
        return _FakeTableQuery([])


class InMemoryRepository:
    """In-memory repository double for fast deterministic orchestration & partial-failure tests."""

    def __init__(self) -> None:
        self.user_id = str(uuid4())
        self.client = _FakeSupabaseClient()
        self.investigations: dict[str, dict[str, Any]] = {}
        self.agent_tasks: dict[str, dict[str, AgentTaskRecord]] = {}
        self.results: dict[str, list[DiscoveredResult]] = {}

    def create_investigation(self, objective: str, interests: list[str]) -> str:
        inv_id = str(uuid4())
        self.investigations[inv_id] = {
            "id": inv_id,
            "objective": objective,
            "user_interests": interests,
            "status": "running",
            "platform_status": {},
            "interest_graph": [],
            "interest_edges": [],
            "summary": None,
            "created_at": datetime.now(timezone.utc),
        }
        return inv_id

    def upsert_user_interests(self, nodes: list[InterestNode]) -> None:
        return None

    def upsert_agent_task(
        self,
        investigation_id: str,
        *,
        agent_name: str,
        a2a_task_id: str,
        a2a_context_id: str,
        status_value: str,
        **_kwargs: Any,
    ) -> None:
        self.agent_tasks.setdefault(investigation_id, {})[agent_name] = AgentTaskRecord(
            agent_name=agent_name,
            a2a_task_id=a2a_task_id,
            a2a_context_id=a2a_context_id,
            status=status_value,
            error_message=_kwargs.get("error_message"),
        )

    def save_results(self, investigation_id: str, results: list[DiscoveredResult]) -> None:
        self.results[investigation_id] = results

    def update_investigation(
        self,
        investigation_id: str,
        *,
        status_value: str,
        platform_status: dict[str, str],
        interest_nodes: list[InterestNode],
        interest_edges: list[InterestEdge],
        summary: str | None = None,
        error_message: str | None = None,
    ) -> None:
        inv = self.investigations[investigation_id]
        inv["status"] = status_value
        inv["platform_status"] = platform_status
        inv["interest_graph"] = interest_nodes
        inv["interest_edges"] = interest_edges
        inv["summary"] = summary
        inv["error_message"] = error_message
        inv["completed_at"] = datetime.now(timezone.utc)

    def get_investigation(
        self, investigation_id: str, memory_used: dict[str, Any] | None = None
    ) -> InvestigationResponse | None:
        inv = self.investigations.get(investigation_id)
        if not inv:
            return None
        return InvestigationResponse(
            investigation_id=UUID(inv["id"]),
            status=inv["status"],
            objective=inv["objective"],
            user_interests=inv["user_interests"],
            interest_graph=inv["interest_graph"],
            interest_edges=inv["interest_edges"],
            results=self.results.get(investigation_id, []),
            platform_status=inv["platform_status"],
            agent_tasks=list(self.agent_tasks.get(investigation_id, {}).values()),
            memory_used=memory_used or {},
            summary=inv.get("summary"),
            created_at=inv.get("created_at"),
            completed_at=inv.get("completed_at"),
        )


def test_input_validation_rejects_empty_inputs():
    with pytest.raises(ValidationError):
        InvestigationRequest(interests=["   "], objective="Find people")
    with pytest.raises(ValidationError):
        InvestigationRequest(interests=["AI"], objective="hi")


@pytest.mark.asyncio
async def test_langgraph_orchestration_end_to_end():
    app = create_app("http://testserver")
    repo = InMemoryRepository()
    inv_id = repo.create_investigation(
        "Find developers and articles on LangGraph and AI agents",
        ["LangGraph", "AI Agents"],
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        orchestrator = SynapseOrchestrator(
            repo, a2a_base_url="http://testserver", httpx_client=client
        )
        res = await orchestrator.run(
            investigation_id=inv_id,
            objective="Find developers and articles on LangGraph and AI agents",
            interests=["LangGraph", "AI Agents"],
            platforms=["github", "devto", "discord"],
            max_results_per_platform=3,
        )

    assert res.status == "completed"
    assert res.platform_status["github"] == "completed"
    assert res.platform_status["devto"] == "completed"
    assert res.platform_status["discord"] in {"not_configured", "completed"}
    assert len(res.results) >= 2
    assert all(r.evidence for r in res.results)
    assert all(r.profile_url.startswith("http") for r in res.results)
    assert len(repo.client.memory_rows) >= 2


@pytest.mark.asyncio
async def test_orchestrator_handles_partial_platform_failure(monkeypatch):
    app = create_app("http://testserver")
    repo = InMemoryRepository()
    inv_id = repo.create_investigation("Find AI contributors", ["AI"])

    original_call = wf_module.call_a2a_agent

    async def failing_devto(agent_url: str, **kwargs: Any):
        if agent_url.endswith("/a2a/devto"):
            raise RuntimeError("Simulated DEV.to network outage")
        return await original_call(agent_url, **kwargs)

    monkeypatch.setattr(wf_module, "call_a2a_agent", failing_devto)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        orchestrator = SynapseOrchestrator(
            repo, a2a_base_url="http://testserver", httpx_client=client
        )
        res = await orchestrator.run(
            investigation_id=inv_id,
            objective="Find AI contributors",
            interests=["AI"],
            platforms=["github", "devto"],
            max_results_per_platform=3,
        )

    assert res.status == "partial"
    assert res.platform_status["github"] == "completed"
    assert res.platform_status["devto"] == "failed"
    assert any(r.platform == "github" for r in res.results)
    failed_task = next(t for t in res.agent_tasks if t.agent_name == "devto-research")
    assert "Simulated DEV.to network outage" in (failed_task.error_message or "")
