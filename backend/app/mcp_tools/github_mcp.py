"""GitHub MCP server exposing narrowly scoped repository, user, and contributor tools."""

import re
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer

from app.agents.security import sanitize_untrusted_text
from app.config import get_settings

GITHUB_API_BASE = "https://api.github.com"
_GITHUB_IDENT_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?$")

mcp = MCPServer("synapse-github-mcp")


def _validate_github_ident(value: str, label: str) -> str:
    clean = value.strip()
    if not _GITHUB_IDENT_RE.match(clean) or ".." in clean:
        raise ValueError(f"Invalid GitHub {label}: {value!r}")
    return clean


def _github_headers() -> dict[str, str]:
    settings = get_settings()
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Synapse-AI-Prototype/0.1",
    }
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    return headers


@mcp.tool()
async def search_repositories(query: str, max_results: int = 6) -> dict[str, Any]:
    """Search public GitHub repositories matching a technical query."""
    capped = max(1, min(max_results, 15))
    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.get(
            f"{GITHUB_API_BASE}/search/repositories",
            headers=_github_headers(),
            params={"q": query, "sort": "stars", "order": "desc", "per_page": capped},
        )
        resp.raise_for_status()
        payload = resp.json()

    items = []
    for repo in payload.get("items", []):
        owner = repo.get("owner") or {}
        items.append(
            {
                "id": repo.get("id"),
                "full_name": repo.get("full_name"),
                "name": repo.get("name"),
                "html_url": repo.get("html_url"),
                "description": sanitize_untrusted_text(repo.get("description"), 300),
                "language": repo.get("language"),
                "topics": (repo.get("topics") or [])[:10],
                "stargazers_count": repo.get("stargazers_count", 0),
                "forks_count": repo.get("forks_count", 0),
                "updated_at": repo.get("updated_at"),
                "owner_login": owner.get("login"),
                "owner_url": owner.get("html_url"),
                "owner_type": owner.get("type"),
            }
        )
    return {"total_count": payload.get("total_count", len(items)), "items": items}


@mcp.tool()
async def search_users(query: str, max_results: int = 6) -> dict[str, Any]:
    """Search public GitHub developers matching interests or skills."""
    capped = max(1, min(max_results, 15))
    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.get(
            f"{GITHUB_API_BASE}/search/users",
            headers=_github_headers(),
            params={"q": query, "per_page": capped},
        )
        resp.raise_for_status()
        payload = resp.json()

        users = []
        for entry in payload.get("items", []):
            login = entry.get("login")
            profile: dict[str, Any] = {
                "login": login,
                "html_url": entry.get("html_url"),
                "avatar_url": entry.get("avatar_url"),
                "type": entry.get("type"),
            }
            if login:
                user_resp = await client.get(
                    f"{GITHUB_API_BASE}/users/{login}",
                    headers=_github_headers(),
                )
                if user_resp.status_code == 200:
                    detail = user_resp.json()
                    profile.update(
                        {
                            "name": sanitize_untrusted_text(detail.get("name") or login, 120),
                            "bio": sanitize_untrusted_text(detail.get("bio"), 300),
                            "company": sanitize_untrusted_text(detail.get("company"), 120),
                            "location": sanitize_untrusted_text(detail.get("location"), 120),
                            "public_repos": detail.get("public_repos", 0),
                            "followers": detail.get("followers", 0),
                            "blog": detail.get("blog") or "",
                        }
                    )
            users.append(profile)
    return {"total_count": payload.get("total_count", len(users)), "items": users}


@mcp.tool()
async def get_repository(owner: str, repo: str) -> dict[str, Any]:
    """Retrieve metadata and topics for a specific GitHub repository."""
    safe_owner = _validate_github_ident(owner, "owner")
    safe_repo = _validate_github_ident(repo, "repo")
    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.get(
            f"{GITHUB_API_BASE}/repos/{safe_owner}/{safe_repo}",
            headers=_github_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
    return {
        "full_name": data.get("full_name"),
        "html_url": data.get("html_url"),
        "description": sanitize_untrusted_text(data.get("description"), 400),
        "language": data.get("language"),
        "topics": (data.get("topics") or [])[:12],
        "stargazers_count": data.get("stargazers_count", 0),
        "open_issues_count": data.get("open_issues_count", 0),
        "pushed_at": data.get("pushed_at"),
    }


@mcp.tool()
async def get_contributors(owner: str, repo: str, max_results: int = 5) -> dict[str, Any]:
    """Retrieve top contributors for a GitHub repository."""
    safe_owner = _validate_github_ident(owner, "owner")
    safe_repo = _validate_github_ident(repo, "repo")
    capped = max(1, min(max_results, 10))
    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.get(
            f"{GITHUB_API_BASE}/repos/{safe_owner}/{safe_repo}/contributors",
            headers=_github_headers(),
            params={"per_page": capped},
        )
        resp.raise_for_status()
        data = resp.json()
    contributors = [
        {
            "login": c.get("login"),
            "html_url": c.get("html_url"),
            "contributions": c.get("contributions", 0),
            "type": c.get("type"),
        }
        for c in (data if isinstance(data, list) else [])
        if c.get("type") == "User"
    ]
    return {"repository": f"{owner}/{repo}", "contributors": contributors}


if __name__ == "__main__":
    mcp.run()
