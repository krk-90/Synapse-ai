"""User-scoped Supabase client and persistence repository enforcing RLS."""

from datetime import datetime, timezone
import logging
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from supabase import Client, ClientOptions, create_client

from app.config import get_settings
from app.schemas import (
    AgentTaskRecord,
    DiscoveredResult,
    EvidenceItem,
    InterestEdge,
    InterestNode,
    InvestigationResponse,
    InvestigationSummary,
)

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_anon_client() -> Client:
    """Create a Supabase client using the project publishable/anon key."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be configured.")
    return create_client(settings.supabase_url, settings.supabase_publishable_key)


def create_user_client(access_token: str) -> Client:
    """Create a Supabase client authenticated as the requesting user so RLS applies."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be configured.")
    options = ClientOptions(headers={"Authorization": f"Bearer {access_token}"})
    client = create_client(
        settings.supabase_url,
        settings.supabase_publishable_key,
        options=options,
    )
    client.postgrest.auth(access_token)
    return client


def verify_user_token(access_token: str) -> dict[str, str]:
    """Validate a Supabase Auth JWT and return user id & email."""
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer access token.",
        )
    try:
        client = create_anon_client()
        response = client.auth.get_user(access_token)
        user = getattr(response, "user", None)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase session.",
            )
        return {"id": str(user.id), "email": getattr(user, "email", "") or ""}
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Supabase JWT verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate Supabase session.",
        ) from exc


class SupabaseRepository:
    """Persistence operations executed under the authenticated user's RLS context."""

    def __init__(self, client: Client, user_id: str, user_email: str = "") -> None:
        self.client = client
        self.user_id = user_id
        self.user_email = user_email

    def ensure_profile(self) -> None:
        self.client.table("profiles").upsert(
            {
                "id": self.user_id,
                "email": self.user_email or None,
            },
            on_conflict="id",
        ).execute()

    def upsert_user_interests(self, nodes: list[InterestNode]) -> None:
        if not nodes:
            return
        rows = [
            {
                "user_id": self.user_id,
                "topic": node.topic,
                "category": node.category,
                "is_explicit": node.origin == "explicit",
                "weight": round(float(node.confidence), 3),
            }
            for node in nodes
        ]
        self.client.table("user_interests").upsert(
            rows, on_conflict="user_id,topic"
        ).execute()

    def create_investigation(self, objective: str, interests: list[str]) -> str:
        self.ensure_profile()
        resp = (
            self.client.table("investigations")
            .insert(
                {
                    "user_id": self.user_id,
                    "objective": objective,
                    "user_interests": interests,
                    "status": "running",
                    "platform_status": {},
                    "interest_graph": [],
                }
            )
            .execute()
        )
        return str(resp.data[0]["id"])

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
        graph_payload = {
            "nodes": [n.model_dump() for n in interest_nodes],
            "edges": [e.model_dump() for e in interest_edges],
        }
        payload: dict[str, Any] = {
            "status": status_value,
            "platform_status": platform_status,
            "interest_graph": graph_payload,
            "summary": summary,
            "error_message": error_message,
        }
        if status_value in {"completed", "partial", "failed"}:
            payload["completed_at"] = _utc_now_iso()

        (
            self.client.table("investigations")
            .update(payload)
            .eq("id", investigation_id)
            .eq("user_id", self.user_id)
            .execute()
        )

    def upsert_agent_task(
        self,
        investigation_id: str,
        *,
        agent_name: str,
        a2a_task_id: str,
        a2a_context_id: str,
        status_value: str,
        input_payload: dict[str, Any] | None = None,
        output_payload: dict[str, Any] | None = None,
        error_message: str | None = None,
        completed: bool = False,
    ) -> None:
        row: dict[str, Any] = {
            "user_id": self.user_id,
            "investigation_id": investigation_id,
            "agent_name": agent_name,
            "a2a_task_id": a2a_task_id,
            "a2a_context_id": a2a_context_id,
            "status": status_value,
            "input_payload": input_payload or {},
            "output_payload": output_payload or {},
            "error_message": error_message,
        }
        if completed:
            row["completed_at"] = _utc_now_iso()
        self.client.table("agent_tasks").upsert(
            row, on_conflict="investigation_id,agent_name"
        ).execute()

    def save_results(self, investigation_id: str, results: list[DiscoveredResult]) -> None:
        """Persist discovered entities, separate factual evidence, and recommendations."""
        if not results:
            return

        for item in results:
            entity_row = {
                "user_id": self.user_id,
                "investigation_id": investigation_id,
                "entity_type": item.entity_type,
                "platform": item.platform,
                "external_id": item.external_id,
                "name": item.name,
                "profile_url": item.profile_url,
                "description": item.description,
                "matched_interests": item.matched_interests,
                "metadata": item.metadata,
            }
            entity_resp = (
                self.client.table("discovered_entities")
                .upsert(entity_row, on_conflict="investigation_id,platform,profile_url")
                .execute()
            )
            entity_id = str(entity_resp.data[0]["id"])
            item.id = entity_id

            # Replace evidence rows for this entity within this investigation cleanly
            (
                self.client.table("evidence")
                .delete()
                .eq("entity_id", entity_id)
                .eq("user_id", self.user_id)
                .execute()
            )
            if item.evidence:
                evidence_rows = [
                    {
                        "user_id": self.user_id,
                        "investigation_id": investigation_id,
                        "entity_id": entity_id,
                        "evidence_type": ev.type,
                        "url": ev.url,
                        "title": ev.title,
                        "description": ev.description,
                        "source_platform": ev.source_platform or item.platform,
                        "raw_metadata": ev.raw_metadata,
                    }
                    for ev in item.evidence
                ]
                self.client.table("evidence").insert(evidence_rows).execute()

            rec_row = {
                "user_id": self.user_id,
                "investigation_id": investigation_id,
                "entity_id": entity_id,
                "relevance_score": round(float(item.relevance_score), 3),
                "explanation": item.explanation or "Matched user interests via platform activity.",
                "conversation_starter": item.conversation_starter,
                "matched_interests": item.matched_interests,
            }
            self.client.table("recommendations").upsert(
                rec_row, on_conflict="investigation_id,entity_id"
            ).execute()

    def get_investigation(
        self, investigation_id: str, memory_used: dict[str, Any] | None = None
    ) -> InvestigationResponse | None:
        inv_resp = (
            self.client.table("investigations")
            .select("*")
            .eq("id", investigation_id)
            .eq("user_id", self.user_id)
            .execute()
        )
        if not inv_resp.data:
            return None
        inv = inv_resp.data[0]

        tasks_resp = (
            self.client.table("agent_tasks")
            .select("*")
            .eq("investigation_id", investigation_id)
            .eq("user_id", self.user_id)
            .execute()
        )
        entities_resp = (
            self.client.table("discovered_entities")
            .select("*")
            .eq("investigation_id", investigation_id)
            .eq("user_id", self.user_id)
            .execute()
        )
        evidence_resp = (
            self.client.table("evidence")
            .select("*")
            .eq("investigation_id", investigation_id)
            .eq("user_id", self.user_id)
            .execute()
        )
        recs_resp = (
            self.client.table("recommendations")
            .select("*")
            .eq("investigation_id", investigation_id)
            .eq("user_id", self.user_id)
            .execute()
        )

        ev_by_entity: dict[str, list[EvidenceItem]] = {}
        for ev in evidence_resp.data or []:
            eid = str(ev["entity_id"])
            ev_by_entity.setdefault(eid, []).append(
                EvidenceItem(
                    type=ev["evidence_type"],
                    url=ev["url"],
                    title=ev.get("title"),
                    description=ev.get("description") or "",
                    source_platform=ev.get("source_platform"),
                    raw_metadata=ev.get("raw_metadata") or {},
                )
            )

        rec_by_entity: dict[str, dict[str, Any]] = {
            str(rec["entity_id"]): rec for rec in (recs_resp.data or [])
        }

        results: list[DiscoveredResult] = []
        for ent in entities_resp.data or []:
            eid = str(ent["id"])
            rec = rec_by_entity.get(eid, {})
            results.append(
                DiscoveredResult(
                    id=eid,
                    entity_type=ent["entity_type"],
                    platform=ent["platform"],
                    external_id=ent.get("external_id"),
                    name=ent["name"],
                    profile_url=ent["profile_url"],
                    description=ent.get("description") or "",
                    matched_interests=ent.get("matched_interests") or [],
                    evidence=ev_by_entity.get(eid, []),
                    relevance_score=float(rec.get("relevance_score", 0.5)),
                    explanation=rec.get("explanation") or "",
                    conversation_starter=rec.get("conversation_starter"),
                    metadata=ent.get("metadata") or {},
                )
            )
        results.sort(key=lambda r: r.relevance_score, reverse=True)

        raw_graph = inv.get("interest_graph") or {}
        if isinstance(raw_graph, list):
            nodes = [InterestNode(**n) for n in raw_graph]
            edges: list[InterestEdge] = []
        else:
            nodes = [InterestNode(**n) for n in raw_graph.get("nodes", [])]
            edges = [InterestEdge(**e) for e in raw_graph.get("edges", [])]

        agent_tasks = [
            AgentTaskRecord(
                agent_name=t["agent_name"],
                a2a_task_id=t["a2a_task_id"],
                a2a_context_id=t["a2a_context_id"],
                status=t["status"],
                error_message=t.get("error_message"),
                started_at=t.get("started_at"),
                completed_at=t.get("completed_at"),
            )
            for t in (tasks_resp.data or [])
        ]

        return InvestigationResponse(
            investigation_id=UUID(str(inv["id"])),
            status=inv["status"],
            objective=inv["objective"],
            user_interests=inv.get("user_interests") or [],
            interest_graph=nodes,
            interest_edges=edges,
            results=results,
            platform_status=inv.get("platform_status") or {},
            agent_tasks=agent_tasks,
            memory_used=memory_used or {},
            summary=inv.get("summary"),
            error_message=inv.get("error_message"),
            created_at=inv.get("created_at"),
            completed_at=inv.get("completed_at"),
        )

    def list_investigations(self, limit: int = 20) -> list[InvestigationSummary]:
        resp = (
            self.client.table("investigations")
            .select("id,objective,user_interests,status,platform_status,created_at,completed_at")
            .eq("user_id", self.user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = resp.data or []
        if not rows:
            return []

        inv_ids = [str(r["id"]) for r in rows]
        ent_resp = (
            self.client.table("discovered_entities")
            .select("investigation_id")
            .eq("user_id", self.user_id)
            .in_("investigation_id", inv_ids)
            .execute()
        )
        counts: dict[str, int] = {}
        for row in ent_resp.data or []:
            iid = str(row["investigation_id"])
            counts[iid] = counts.get(iid, 0) + 1

        return [
            InvestigationSummary(
                investigation_id=UUID(str(r["id"])),
                objective=r["objective"],
                user_interests=r.get("user_interests") or [],
                status=r["status"],
                platform_status=r.get("platform_status") or {},
                result_count=counts.get(str(r["id"]), 0),
                created_at=r.get("created_at"),
                completed_at=r.get("completed_at"),
            )
            for r in rows
        ]
