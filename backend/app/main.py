"""FastAPI application entrypoint mounting REST API, A2A 1.0 agents, and optional SPA assets."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents.base_a2a import build_agent_subapp
from app.agents.devto_agent import DevtoAgentExecutor, create_devto_agent_card
from app.agents.discord_agent import DiscordAgentExecutor, create_discord_agent_card
from app.agents.github_agent import GitHubAgentExecutor, create_github_agent_card
from app.agents.interest_graph_agent import (
    InterestGraphExecutor,
    create_interest_graph_agent_card,
)
from app.api.routes import router as api_router
from app.config import REPO_ROOT, get_settings


def _resolve_frontend_dist() -> Path | None:
    for candidate in (
        REPO_ROOT / "frontend" / "dist",
        Path("/app/frontend/dist"),
    ):
        if candidate.is_dir() and (candidate / "index.html").is_file():
            return candidate
    return None


def create_app(a2a_base_url: str | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Synapse AI",
        description="Multi-Agent Discovery Prototype using LangGraph, A2A 1.0, MCP, and Supabase.",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    app.include_router(api_router)

    # Mount A2A 1.0 compliant sub-applications within the same FastAPI deployment
    base_url = (a2a_base_url or settings.a2a_base_url).rstrip("/")
    app.mount(
        "/a2a/github",
        build_agent_subapp(create_github_agent_card(base_url), GitHubAgentExecutor()),
    )
    app.mount(
        "/a2a/devto",
        build_agent_subapp(create_devto_agent_card(base_url), DevtoAgentExecutor()),
    )
    app.mount(
        "/a2a/discord",
        build_agent_subapp(create_discord_agent_card(base_url), DiscordAgentExecutor()),
    )
    app.mount(
        "/a2a/interest-graph",
        build_agent_subapp(
            create_interest_graph_agent_card(base_url), InterestGraphExecutor()
        ),
    )

    # Serve built Vite SPA in unified container deployments (e.g., Render)
    dist_dir = _resolve_frontend_dist()
    if dist_dir is not None:
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="spa-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path.startswith(("api/", "a2a/")):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(dist_dir.resolve()):
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
