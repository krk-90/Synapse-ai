"""LangGraph multi-agent discovery orchestrator communicating over A2A 1.0."""

import asyncio
import logging
from typing import Any, TypedDict
import uuid

import httpx
from langgraph.graph import END, START, StateGraph

from app.agents.base_a2a import call_a2a_agent
from app.config import get_settings
from app.db.memory import MemoryService
from app.db.supabase_client import SupabaseRepository
from app.schemas import (
    AgentTaskRecord,
    DiscoveredResult,
    InterestEdge,
    InterestNode,
    InvestigationResponse,
    PlatformName,
)

logger = logging.getLogger(__name__)

_AGENT_PATHS: dict[PlatformName, str] = {
    "github": "/a2a/github",
    "devto": "/a2a/devto",
    "discord": "/a2a/discord",
}


class OrchestratorState(TypedDict):
    investigation_id: str
    user_id: str
    objective: str
    interests: list[str]
    platforms: list[PlatformName]
    max_results_per_platform: int
    a2a_base_url: str
    memory_context: dict[str, Any]
    interest_nodes: list[dict[str, Any]]
    interest_edges: list[dict[str, Any]]
    search_queries: list[str]
    platform_payloads: dict[str, dict[str, Any]]
    platform_status: dict[str, str]
    agent_tasks: list[dict[str, Any]]
    normalized_results: list[dict[str, Any]]
    summary: str
    final_status: str


async def _call_a2a_with_retry(
    agent_url: str,
    *,
    context_id: str,
    payload: dict[str, Any],
    timeout_seconds: float,
    httpx_client: httpx.AsyncClient | None = None,
    retries: int = 1,
) -> tuple[str, str, dict[str, Any]]:
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            return await call_a2a_agent(
                agent_url,
                context_id=context_id,
                payload=payload,
                timeout_seconds=timeout_seconds,
                httpx_client=httpx_client,
            )
        except asyncio.TimeoutError as exc:
            last_exc = exc
            if attempt < retries:
                await asyncio.sleep(0.25)
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                await asyncio.sleep(0.25)
    assert last_exc is not None
    raise last_exc


class SynapseOrchestrator:
    """Coordinates A2A research and interest-graph agents via LangGraph."""

    def __init__(
        self,
        repo: SupabaseRepository,
        *,
        a2a_base_url: str,
        httpx_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.repo = repo
        self.memory = MemoryService(repo)
        self.a2a_base_url = a2a_base_url.rstrip("/")
        self.httpx_client = httpx_client
        self.settings = get_settings()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(OrchestratorState)
        builder.add_node("load_memory", self._node_load_memory)
        builder.add_node("analyze_interests", self._node_analyze_interests)
        builder.add_node("dispatch_research", self._node_dispatch_research)
        builder.add_node("consolidate_results", self._node_consolidate_results)
        builder.add_node("persist_investigation", self._node_persist_investigation)

        builder.add_edge(START, "load_memory")
        builder.add_edge("load_memory", "analyze_interests")
        builder.add_edge("analyze_interests", "dispatch_research")
        builder.add_edge("dispatch_research", "consolidate_results")
        builder.add_edge("consolidate_results", "persist_investigation")
        builder.add_edge("persist_investigation", END)
        return builder.compile()

    async def _node_load_memory(self, state: OrchestratorState) -> dict[str, Any]:
        ctx = self.memory.load_context(state["interests"])
        return {"memory_context": ctx.model_dump()}

    async def _node_analyze_interests(self, state: OrchestratorState) -> dict[str, Any]:
        inv_id = state["investigation_id"]
        agent_url = f"{self.a2a_base_url}/a2a/interest-graph"
        payload = {
            "mode": "analyze",
            "interests": state["interests"],
            "objective": state["objective"],
            "memory_interests": state["memory_context"].get("prior_interests", []),
        }
        try:
            task_id, _, data = await _call_a2a_with_retry(
                agent_url,
                context_id=inv_id,
                payload=payload,
                timeout_seconds=self.settings.agent_timeout_seconds,
                httpx_client=self.httpx_client,
                retries=1,
            )
            self.repo.upsert_agent_task(
                inv_id,
                agent_name="interest-graph-analyze",
                a2a_task_id=task_id,
                a2a_context_id=inv_id,
                status_value="completed",
                input_payload=payload,
                output_payload=data,
                completed=True,
            )
            task_rec = AgentTaskRecord(
                agent_name="interest-graph-analyze",
                a2a_task_id=task_id,
                a2a_context_id=inv_id,
                status="completed",
            ).model_dump()
            return {
                "interest_nodes": data.get("nodes", []),
                "interest_edges": data.get("edges", []),
                "search_queries": data.get("search_queries", state["interests"][:3]),
                "agent_tasks": [*state["agent_tasks"], task_rec],
                "summary": data.get("summary", ""),
            }
        except Exception as exc:
            logger.warning("Interest graph pre-analysis failed; continuing with raw interests: %s", exc)
            fallback_nodes = [
                InterestNode(topic=t, category="Technical Domain", origin="explicit").model_dump()
                for t in state["interests"]
            ]
            fallback_task_id = str(uuid.uuid4())
            self.repo.upsert_agent_task(
                inv_id,
                agent_name="interest-graph-analyze",
                a2a_task_id=fallback_task_id,
                a2a_context_id=inv_id,
                status_value="failed",
                input_payload=payload,
                error_message=str(exc),
                completed=True,
            )
            return {
                "interest_nodes": fallback_nodes,
                "interest_edges": [],
                "search_queries": state["interests"][:3],
                "agent_tasks": [
                    *state["agent_tasks"],
                    {
                        "agent_name": "interest-graph-analyze",
                        "a2a_task_id": fallback_task_id,
                        "a2a_context_id": inv_id,
                        "status": "failed",
                        "error_message": str(exc),
                    },
                ],
            }

    async def _node_dispatch_research(self, state: OrchestratorState) -> dict[str, Any]:
        inv_id = state["investigation_id"]
        platforms = state["platforms"]
        queries = state["search_queries"] or state["interests"][:3]

        async def _run_platform(platform: PlatformName) -> tuple[PlatformName, dict[str, Any]]:
            agent_name = f"{platform}-research"
            agent_url = f"{self.a2a_base_url}{_AGENT_PATHS[platform]}"
            req_payload = {
                "interests": state["interests"],
                "objective": state["objective"],
                "queries": queries,
                "max_results": state["max_results_per_platform"],
            }
            self.repo.upsert_agent_task(
                inv_id,
                agent_name=agent_name,
                a2a_task_id=f"pending-{platform}",
                a2a_context_id=inv_id,
                status_value="working",
                input_payload=req_payload,
            )
            try:
                task_id, _, data = await _call_a2a_with_retry(
                    agent_url,
                    context_id=inv_id,
                    payload=req_payload,
                    timeout_seconds=self.settings.agent_timeout_seconds,
                    httpx_client=self.httpx_client,
                    retries=1,
                )
                p_status = data.get("status", "completed")
                err_msg = data.get("error_message")
                self.repo.upsert_agent_task(
                    inv_id,
                    agent_name=agent_name,
                    a2a_task_id=task_id,
                    a2a_context_id=inv_id,
                    status_value=p_status,
                    input_payload=req_payload,
                    output_payload={
                        "result_count": len(data.get("results", [])),
                        "provenance": data.get("provenance", {}),
                    },
                    error_message=err_msg,
                    completed=True,
                )
                return platform, {
                    "status": p_status,
                    "a2a_task_id": task_id,
                    "a2a_context_id": inv_id,
                    "results": data.get("results", []),
                    "error_message": err_msg,
                    "provenance": data.get("provenance", {}),
                }
            except asyncio.TimeoutError:
                err = f"{platform} A2A agent timed out after {self.settings.agent_timeout_seconds}s"
                fallback_id = str(uuid.uuid4())
                self.repo.upsert_agent_task(
                    inv_id,
                    agent_name=agent_name,
                    a2a_task_id=fallback_id,
                    a2a_context_id=inv_id,
                    status_value="timeout",
                    input_payload=req_payload,
                    error_message=err,
                    completed=True,
                )
                return platform, {
                    "status": "timeout",
                    "a2a_task_id": fallback_id,
                    "a2a_context_id": inv_id,
                    "results": [],
                    "error_message": err,
                }
            except Exception as exc:
                err = str(exc)
                fallback_id = str(uuid.uuid4())
                self.repo.upsert_agent_task(
                    inv_id,
                    agent_name=agent_name,
                    a2a_task_id=fallback_id,
                    a2a_context_id=inv_id,
                    status_value="failed",
                    input_payload=req_payload,
                    error_message=err,
                    completed=True,
                )
                return platform, {
                    "status": "failed",
                    "a2a_task_id": fallback_id,
                    "a2a_context_id": inv_id,
                    "results": [],
                    "error_message": err,
                }

        pairs = await asyncio.gather(*[_run_platform(p) for p in platforms])
        platform_payloads: dict[str, dict[str, Any]] = {}
        platform_status: dict[str, str] = {}
        new_tasks = list(state["agent_tasks"])

        for platform, pdata in pairs:
            platform_payloads[platform] = pdata
            platform_status[platform] = pdata["status"]
            new_tasks.append(
                {
                    "agent_name": f"{platform}-research",
                    "a2a_task_id": pdata["a2a_task_id"],
                    "a2a_context_id": inv_id,
                    "status": pdata["status"],
                    "error_message": pdata.get("error_message"),
                }
            )

        return {
            "platform_payloads": platform_payloads,
            "platform_status": platform_status,
            "agent_tasks": new_tasks,
        }

    async def _node_consolidate_results(self, state: OrchestratorState) -> dict[str, Any]:
        inv_id = state["investigation_id"]
        merged: dict[tuple[str, str], DiscoveredResult] = {}

        for platform, pdata in state["platform_payloads"].items():
            for raw in pdata.get("results", []):
                try:
                    item = DiscoveredResult(**raw)
                except Exception as exc:
                    logger.warning("Skipping invalid result from %s: %s", platform, exc)
                    continue
                key = (item.platform, item.profile_url)
                if key in merged:
                    existing = merged[key]
                    existing.matched_interests = list(
                        dict.fromkeys([*existing.matched_interests, *item.matched_interests])
                    )
                    existing.evidence.extend(item.evidence)
                else:
                    merged[key] = item

        results_list = list(merged.values())
        summary = state.get("summary") or ""
        new_tasks = list(state["agent_tasks"])

        if results_list:
            agent_url = f"{self.a2a_base_url}/a2a/interest-graph"
            payload = {
                "mode": "consolidate",
                "interests": state["interests"],
                "objective": state["objective"],
                "results": [r.model_dump() for r in results_list],
            }
            try:
                task_id, _, data = await _call_a2a_with_retry(
                    agent_url,
                    context_id=inv_id,
                    payload=payload,
                    timeout_seconds=self.settings.agent_timeout_seconds,
                    httpx_client=self.httpx_client,
                    retries=1,
                )
                updates_by_url = {
                    u["profile_url"]: u
                    for u in data.get("updates", [])
                    if isinstance(u, dict) and u.get("profile_url")
                }
                for item in results_list:
                    u = updates_by_url.get(item.profile_url)
                    if u:
                        item.relevance_score = float(u.get("relevance_score", item.relevance_score))
                        item.explanation = u.get("explanation") or item.explanation
                        item.conversation_starter = u.get("conversation_starter")
                    elif not item.explanation:
                        item.explanation = (
                            f"Matched {', '.join(item.matched_interests or state['interests'][:1])} "
                            f"from {item.platform} evidence."
                        )
                summary = data.get("summary") or summary
                self.repo.upsert_agent_task(
                    inv_id,
                    agent_name="interest-graph-consolidate",
                    a2a_task_id=task_id,
                    a2a_context_id=inv_id,
                    status_value="completed",
                    input_payload={"result_count": len(results_list)},
                    output_payload={"summary": summary},
                    completed=True,
                )
                new_tasks.append(
                    {
                        "agent_name": "interest-graph-consolidate",
                        "a2a_task_id": task_id,
                        "a2a_context_id": inv_id,
                        "status": "completed",
                    }
                )
            except Exception as exc:
                logger.warning("Consolidation A2A call failed; using factual evidence scores: %s", exc)
                for item in results_list:
                    if not item.explanation:
                        item.explanation = (
                            f"Matched {', '.join(item.matched_interests or state['interests'][:1])} "
                            f"via {item.platform} signals."
                        )

        results_list.sort(key=lambda r: r.relevance_score, reverse=True)

        statuses = list(state["platform_status"].values())
        has_success = any(s == "completed" for s in statuses)
        has_failure = any(s in {"failed", "timeout"} for s in statuses)
        if has_success and not has_failure:
            final_status = "completed"
        elif has_success and has_failure:
            final_status = "partial"
        elif any(s == "not_configured" for s in statuses) and not has_failure:
            final_status = "completed"
        else:
            final_status = "failed"

        return {
            "normalized_results": [r.model_dump() for r in results_list],
            "agent_tasks": new_tasks,
            "summary": summary,
            "final_status": final_status,
        }

    async def _node_persist_investigation(self, state: OrchestratorState) -> dict[str, Any]:
        inv_id = state["investigation_id"]
        nodes = [InterestNode(**n) for n in state["interest_nodes"]]
        edges = [InterestEdge(**e) for e in state["interest_edges"]]
        results = [DiscoveredResult(**r) for r in state["normalized_results"]]

        self.repo.upsert_user_interests(nodes)
        self.repo.save_results(inv_id, results)
        self.repo.update_investigation(
            inv_id,
            status_value=state["final_status"],
            platform_status=state["platform_status"],
            interest_nodes=nodes,
            interest_edges=edges,
            summary=state["summary"],
        )
        self.memory.persist_investigation_memory(
            inv_id, state["objective"], nodes, results
        )
        return {}

    async def run(
        self,
        *,
        investigation_id: str,
        objective: str,
        interests: list[str],
        platforms: list[PlatformName],
        max_results_per_platform: int,
    ) -> InvestigationResponse:
        initial_state: OrchestratorState = {
            "investigation_id": investigation_id,
            "user_id": self.repo.user_id,
            "objective": objective,
            "interests": interests,
            "platforms": platforms,
            "max_results_per_platform": max_results_per_platform,
            "a2a_base_url": self.a2a_base_url,
            "memory_context": {},
            "interest_nodes": [],
            "interest_edges": [],
            "search_queries": [],
            "platform_payloads": {},
            "platform_status": {p: "pending" for p in platforms},
            "agent_tasks": [],
            "normalized_results": [],
            "summary": "",
            "final_status": "running",
        }
        final_state = await self.graph.ainvoke(initial_state)
        loaded = self.repo.get_investigation(
            investigation_id, memory_used=final_state.get("memory_context", {})
        )
        assert loaded is not None
        return loaded
