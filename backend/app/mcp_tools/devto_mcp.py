"""DEV.to (Forem API v1) MCP server exposing article, author, and tag tools."""

import re
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer

from app.agents.security import sanitize_untrusted_text
from app.config import get_settings

FOREM_API_BASE = "https://dev.to/api"

mcp = MCPServer("synapse-devto-mcp")


def _devto_headers() -> dict[str, str]:
    settings = get_settings()
    headers = {
        "Accept": "application/vnd.forem.api-v1+json",
        "User-Agent": "Synapse-AI-Prototype/0.1",
    }
    if settings.devto_api_key:
        headers["api-key"] = settings.devto_api_key
    return headers


def _normalize_tag(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


@mcp.tool()
async def search_articles(query: str, max_results: int = 6) -> dict[str, Any]:
    """Search DEV.to articles by tag and keyword relevance."""
    capped = max(1, min(max_results, 15))
    tag_candidate = _normalize_tag(query)
    articles: list[dict[str, Any]] = []

    async with httpx.AsyncClient(timeout=12.0) as client:
        if tag_candidate:
            resp = await client.get(
                f"{FOREM_API_BASE}/articles",
                headers=_devto_headers(),
                params={"tag": tag_candidate, "per_page": capped},
            )
            resp.raise_for_status()
            articles = resp.json() or []

        # Fallback: search recent top articles by substring tokens if exact tag had sparse matches
        if len(articles) < capped:
            tokens = [t.lower() for t in re.split(r"\s+", query.strip()) if len(t) >= 2]
            top_resp = await client.get(
                f"{FOREM_API_BASE}/articles",
                headers=_devto_headers(),
                params={"per_page": 30, "top": 30},
            )
            if top_resp.status_code == 200:
                seen_ids = {a.get("id") for a in articles}
                for item in top_resp.json() or []:
                    if item.get("id") in seen_ids:
                        continue
                    haystack = " ".join(
                        [
                            str(item.get("title") or ""),
                            str(item.get("description") or ""),
                            " ".join(item.get("tag_list") or []),
                        ]
                    ).lower()
                    if any(tok in haystack for tok in tokens):
                        articles.append(item)
                        seen_ids.add(item.get("id"))
                    if len(articles) >= capped:
                        break

    normalized = []
    for art in articles[:capped]:
        user = art.get("user") or {}
        normalized.append(
            {
                "id": art.get("id"),
                "title": sanitize_untrusted_text(art.get("title"), 200),
                "description": sanitize_untrusted_text(art.get("description"), 350),
                "url": art.get("url"),
                "published_at": art.get("published_at"),
                "reading_time_minutes": art.get("reading_time_minutes"),
                "public_reactions_count": art.get("public_reactions_count", 0),
                "comments_count": art.get("comments_count", 0),
                "tags": art.get("tag_list") or [],
                "author": {
                    "name": sanitize_untrusted_text(user.get("name"), 120),
                    "username": user.get("username"),
                    "github_username": user.get("github_username"),
                    "website_url": user.get("website_url"),
                },
            }
        )
    return {"query": query, "items": normalized}


@mcp.tool()
async def get_article_details(article_id: int) -> dict[str, Any]:
    """Retrieve full details for a single DEV.to article by ID."""
    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.get(
            f"{FOREM_API_BASE}/articles/{article_id}",
            headers=_devto_headers(),
        )
        resp.raise_for_status()
        art = resp.json()
    user = art.get("user") or {}
    return {
        "id": art.get("id"),
        "title": sanitize_untrusted_text(art.get("title"), 200),
        "description": sanitize_untrusted_text(art.get("description"), 400),
        "url": art.get("url"),
        "tags": art.get("tags") or art.get("tag_list") or [],
        "published_at": art.get("published_at"),
        "public_reactions_count": art.get("public_reactions_count", 0),
        "author_username": user.get("username"),
        "author_name": sanitize_untrusted_text(user.get("name"), 120),
    }


@mcp.tool()
async def get_author_info(username: str) -> dict[str, Any]:
    """Retrieve a DEV.to author's public profile by username."""
    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.get(
            f"{FOREM_API_BASE}/users/by_username",
            headers=_devto_headers(),
            params={"url": username},
        )
        resp.raise_for_status()
        user = resp.json()
    return {
        "id": user.get("id"),
        "username": user.get("username"),
        "name": sanitize_untrusted_text(user.get("name"), 120),
        "summary": sanitize_untrusted_text(user.get("summary"), 350),
        "github_username": user.get("github_username"),
        "twitter_username": user.get("twitter_username"),
        "website_url": user.get("website_url"),
        "profile_url": f"https://dev.to/{user.get('username')}" if user.get("username") else "",
    }


@mcp.tool()
async def search_tags(query: str, max_results: int = 8) -> dict[str, Any]:
    """Search technical tags on DEV.to matching a topic keyword."""
    capped = max(1, min(max_results, 20))
    needle = _normalize_tag(query)
    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.get(
            f"{FOREM_API_BASE}/tags",
            headers=_devto_headers(),
            params={"per_page": 100},
        )
        resp.raise_for_status()
        tags = resp.json() or []

    matched = [
        {
            "id": t.get("id"),
            "name": t.get("name"),
            "bg_color_hex": t.get("bg_color_hex"),
        }
        for t in tags
        if not needle or needle in str(t.get("name") or "").lower()
    ][:capped]
    return {"query": query, "tags": matched}


if __name__ == "__main__":
    mcp.run()
