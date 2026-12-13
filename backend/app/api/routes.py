"""REST API routes acting as the Input/Output layer between Frontend and Orchestrator."""

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, status

from app.config import get_settings
from app.db.memory import MemoryService
from app.db.supabase_client import (
    SupabaseRepository,
    create_user_client,
    verify_user_token,
)
from app.orchestrator.workflow import SynapseOrchestrator
from app.schemas import (
    InvestigationRequest,
    InvestigationResponse,
    InvestigationSummary,
    MemoryContext,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["synapse"])


def _extract_bearer_token(authorization: Annotated[str | None, Header()] = None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header with Bearer token is required.",
        )
    return authorization.split(" ", 1)[1].strip()


def get_repository(
    token: Annotated[str, Depends(_extract_bearer_token)],
) -> SupabaseRepository:
    user = verify_user_token(token)
    client = create_user_client(token)
    return SupabaseRepository(client, user_id=user["id"], user_email=user["email"])


@router.get("/health")
async def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "platforms": {
            "github": "configured" if settings.github_token else "unauthenticated_public",
            "devto": "configured" if settings.devto_api_key else "public_api",
            "discord": "configured" if settings.discord_configured else "not_configured",
        },
        "llm": "groq" if settings.groq_api_key else "deterministic_fallback",
    }


@router.get("/memory", response_model=MemoryContext)
async def get_memory_context(
    repo: Annotated[SupabaseRepository, Depends(get_repository)],
) -> MemoryContext:
    return MemoryService(repo).load_context([])


@router.get("/investigations", response_model=list[InvestigationSummary])
async def list_investigations(
    repo: Annotated[SupabaseRepository, Depends(get_repository)],
    limit: int = Query(default=20, ge=1, le=50),
) -> list[InvestigationSummary]:
    return repo.list_investigations(limit=limit)


@router.get("/investigations/{investigation_id}", response_model=InvestigationResponse)
async def get_investigation(
    investigation_id: str,
    repo: Annotated[SupabaseRepository, Depends(get_repository)],
) -> InvestigationResponse:
    memory_ctx = MemoryService(repo).load_context([])
    inv = repo.get_investigation(investigation_id, memory_used=memory_ctx.model_dump())
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Investigation not found.")
    return inv


async def _run_orchestrator_background(
    repo: SupabaseRepository,
    *,
    investigation_id: str,
    payload: InvestigationRequest,
    a2a_base_url: str,
) -> None:
    try:
        orchestrator = SynapseOrchestrator(repo, a2a_base_url=a2a_base_url)
        await orchestrator.run(
            investigation_id=investigation_id,
            objective=payload.objective,
            interests=payload.interests,
            platforms=payload.platforms,
            max_results_per_platform=payload.max_results_per_platform,
        )
    except Exception as exc:
        logger.exception("Background investigation %s failed", investigation_id)
        try:
            repo.update_investigation(
                investigation_id,
                status_value="failed",
                platform_status={p: "failed" for p in payload.platforms},
                interest_nodes=[],
                interest_edges=[],
                error_message=str(exc),
            )
        except Exception:
            logger.exception("Failed to record failure state for %s", investigation_id)


@router.post("/investigations", response_model=InvestigationResponse)
async def start_investigation(
    payload: InvestigationRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    repo: Annotated[SupabaseRepository, Depends(get_repository)],
    wait: bool = Query(default=False, description="Wait for orchestration completion before returning."),
) -> InvestigationResponse:
    investigation_id = repo.create_investigation(payload.objective, payload.interests)

    # Seed initial agent task rows so the Investigation view immediately reflects submitted A2A work
    for platform in payload.platforms:
        repo.upsert_agent_task(
            investigation_id,
            agent_name=f"{platform}-research",
            a2a_task_id=f"queued-{platform}",
            a2a_context_id=investigation_id,
            status_value="submitted",
            input_payload={"interests": payload.interests},
        )

    a2a_test_client = getattr(request.app.state, "a2a_http_client", None)
    a2a_base_url = (
        str(request.base_url).rstrip("/")
        if a2a_test_client is not None
        else get_settings().a2a_base_url.rstrip("/")
    )

    if wait:
        orchestrator = SynapseOrchestrator(
            repo,
            a2a_base_url=a2a_base_url,
            httpx_client=a2a_test_client,
        )
        return await orchestrator.run(
            investigation_id=investigation_id,
            objective=payload.objective,
            interests=payload.interests,
            platforms=payload.platforms,
            max_results_per_platform=payload.max_results_per_platform,
        )

    background_tasks.add_task(
        _run_orchestrator_background,
        repo,
        investigation_id=investigation_id,
        payload=payload,
        a2a_base_url=a2a_base_url,
    )
    created = repo.get_investigation(investigation_id)
    assert created is not None
    return created
