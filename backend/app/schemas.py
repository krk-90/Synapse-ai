"""Shared Pydantic v2 schemas for Synapse AI API, agents, and orchestrator."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

PlatformName = Literal["github", "devto", "discord"]
EntityType = Literal["person", "project", "article", "community"]
InvestigationStatus = Literal["pending", "running", "completed", "partial", "failed"]


class InvestigationRequest(BaseModel):
    """Input/Output layer request schema for starting a discovery investigation."""

    interests: list[str] = Field(..., min_length=1, max_length=15)
    objective: str = Field(..., min_length=3, max_length=600)
    platforms: list[PlatformName] = Field(
        default_factory=lambda: ["github", "devto", "discord"]
    )
    max_results_per_platform: int = Field(default=6, ge=1, le=15)

    @field_validator("interests")
    @classmethod
    def clean_interests(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in values:
            trimmed = " ".join(item.strip().split())
            if trimmed and trimmed.lower() not in seen:
                seen.add(trimmed.lower())
                cleaned.append(trimmed[:80])
        if not cleaned:
            raise ValueError("At least one non-empty interest is required.")
        return cleaned

    @field_validator("objective")
    @classmethod
    def clean_objective(cls, value: str) -> str:
        trimmed = " ".join(value.strip().split())
        if len(trimmed) < 3:
            raise ValueError("Objective must be at least 3 characters.")
        return trimmed


class EvidenceItem(BaseModel):
    """Verifiable factual evidence tied directly to a retrieved source."""

    type: str
    url: str
    title: str | None = None
    description: str
    source_platform: PlatformName | None = None
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class DiscoveredResult(BaseModel):
    """Normalized discovery entity combining factual evidence and recommendation explanation."""

    id: str | None = None
    entity_type: EntityType
    platform: PlatformName
    external_id: str | None = None
    name: str
    profile_url: str
    description: str = ""
    matched_interests: list[str] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    relevance_score: float = Field(default=0.5, ge=0.0, le=1.0)
    explanation: str = ""
    conversation_starter: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class InterestNode(BaseModel):
    """Structured node in the user's interest graph."""

    topic: str
    category: str
    origin: Literal["explicit", "inferred"]
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    related_topics: list[str] = Field(default_factory=list)


class InterestEdge(BaseModel):
    """Relationship between two interest topics."""

    source: str
    target: str
    relationship: str
    weight: float = Field(default=0.7, ge=0.0, le=1.0)


class InterestGraphOutput(BaseModel):
    """Structured output returned by the Interest Graph Agent."""

    nodes: list[InterestNode] = Field(default_factory=list)
    edges: list[InterestEdge] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    summary: str = ""


class AgentTaskRecord(BaseModel):
    """A2A task execution metadata recorded per agent."""

    agent_name: str
    a2a_task_id: str
    a2a_context_id: str
    status: str
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class PlatformAgentPayload(BaseModel):
    """Structured A2A response payload returned by a platform research agent."""

    platform: PlatformName
    status: Literal["completed", "failed", "not_configured", "timeout"]
    a2a_task_id: str
    a2a_context_id: str
    results: list[DiscoveredResult] = Field(default_factory=list)
    error_message: str | None = None
    provenance: dict[str, Any] = Field(default_factory=dict)


class InvestigationResponse(BaseModel):
    """Consolidated response returned to the frontend."""

    investigation_id: UUID
    status: InvestigationStatus
    objective: str
    user_interests: list[str]
    interest_graph: list[InterestNode] = Field(default_factory=list)
    interest_edges: list[InterestEdge] = Field(default_factory=list)
    results: list[DiscoveredResult] = Field(default_factory=list)
    platform_status: dict[str, str] = Field(default_factory=dict)
    agent_tasks: list[AgentTaskRecord] = Field(default_factory=list)
    memory_used: dict[str, Any] = Field(default_factory=dict)
    summary: str | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    completed_at: datetime | None = None


class InvestigationSummary(BaseModel):
    """Lightweight summary item for Dashboard recent investigations."""

    investigation_id: UUID
    objective: str
    user_interests: list[str]
    status: InvestigationStatus
    platform_status: dict[str, str] = Field(default_factory=dict)
    result_count: int = 0
    created_at: datetime | None = None
    completed_at: datetime | None = None


class MemoryContext(BaseModel):
    """Prior context retrieved from Supabase memory."""

    prior_interests: list[str] = Field(default_factory=list)
    recent_objectives: list[str] = Field(default_factory=list)
    known_entities: list[dict[str, Any]] = Field(default_factory=list)
    past_results_count: int = 0
