"""GitHub Research Agent exposed via A2A 1.0 and backed by GitHub MCP tools."""

import logging
from typing import Any

from a2a.types import AgentCard, AgentSkill

from app.agents.base_a2a import BaseSynapseExecutor, build_agent_card
from app.mcp_tools.client_adapter import MCPToolAdapter
from app.mcp_tools.github_mcp import mcp as github_mcp
from app.schemas import DiscoveredResult, EvidenceItem, PlatformAgentPayload

logger = logging.getLogger(__name__)


def _match_interests(text: str, interests: list[str]) -> list[str]:
    lowered = text.lower()
    matched = []
    for interest in interests:
        tokens = [tok for tok in interest.lower().split() if len(tok) >= 2]
        if interest.lower() in lowered or (tokens and all(tok in lowered for tok in tokens)):
            matched.append(interest)
    return matched or interests[:1]


class GitHubAgentExecutor(BaseSynapseExecutor):
    """Researches GitHub repositories, owners, and developers matching user interests."""

    agent_name = "github-research-agent"

    def __init__(self) -> None:
        self.mcp_adapter = MCPToolAdapter(github_mcp)

    async def run_task(
        self, payload: dict[str, Any], task_id: str, context_id: str
    ) -> dict[str, Any]:
        interests = [str(i) for i in payload.get("interests", [])]
        queries = [str(q) for q in payload.get("queries", [])] or interests[:2]
        max_results = int(payload.get("max_results", 6))

        results: list[DiscoveredResult] = []
        seen_urls: set[str] = set()
        tools_called: list[str] = []
        primary_query = " ".join(queries[:2]) if queries else "ai agents"

        # 1. Search repositories via GitHub MCP
        repo_res = await self.mcp_adapter.call_tool(
            "search_repositories",
            {"query": primary_query, "max_results": max(3, min(max_results, 6))},
        )
        tools_called.append("search_repositories")
        repo_items = repo_res.get("items", [])

        for repo in repo_items:
            repo_url = repo.get("html_url")
            if not repo_url or repo_url in seen_urls:
                continue
            seen_urls.add(repo_url)

            topics = repo.get("topics") or []
            lang = repo.get("language") or ""
            searchable = f"{repo.get('full_name', '')} {repo.get('description', '')} {' '.join(topics)} {lang}"
            matched = _match_interests(searchable, interests)

            results.append(
                DiscoveredResult(
                    entity_type="project",
                    platform="github",
                    external_id=str(repo.get("id") or repo.get("full_name")),
                    name=repo.get("full_name") or repo.get("name") or "GitHub Repository",
                    profile_url=repo_url,
                    description=repo.get("description") or f"{lang} project on GitHub".strip(),
                    matched_interests=matched,
                    evidence=[
                        EvidenceItem(
                            type="repository",
                            url=repo_url,
                            title=repo.get("full_name"),
                            description=(
                                f"Stars: {repo.get('stargazers_count', 0)}, "
                                f"Language: {lang or 'N/A'}, "
                                f"Topics: {', '.join(topics[:5]) or 'none'}"
                            ),
                            source_platform="github",
                            raw_metadata={
                                "stars": repo.get("stargazers_count", 0),
                                "forks": repo.get("forks_count", 0),
                                "language": lang,
                                "topics": topics,
                            },
                        )
                    ],
                    relevance_score=0.75,
                    metadata={
                        "stars": repo.get("stargazers_count", 0),
                        "language": lang,
                        "topics": topics,
                    },
                )
            )

        # 2. Retrieve contributors from top matching repository to surface active builders
        if repo_items:
            top_full_name = str(repo_items[0].get("full_name") or "")
            if "/" in top_full_name:
                owner, repo_name = top_full_name.split("/", 1)
                try:
                    contrib_res = await self.mcp_adapter.call_tool(
                        "get_contributors",
                        {"owner": owner, "repo": repo_name, "max_results": 3},
                    )
                    tools_called.append("get_contributors")
                    for contributor in contrib_res.get("contributors", []):
                        c_url = contributor.get("html_url")
                        login = contributor.get("login")
                        if not c_url or not login or c_url in seen_urls:
                            continue
                        seen_urls.add(c_url)
                        results.append(
                            DiscoveredResult(
                                entity_type="person",
                                platform="github",
                                external_id=login,
                                name=login,
                                profile_url=c_url,
                                description=f"Active contributor to {top_full_name}",
                                matched_interests=interests[:2],
                                evidence=[
                                    EvidenceItem(
                                        type="contribution",
                                        url=str(repo_items[0].get("html_url") or c_url),
                                        title=f"Contributor to {top_full_name}",
                                        description=(
                                            f"{contributor.get('contributions', 0)} recorded "
                                            f"commits to {top_full_name}"
                                        ),
                                        source_platform="github",
                                        raw_metadata=contributor,
                                    )
                                ],
                                relevance_score=0.72,
                                metadata={"source": "repo_contributor", "repo": top_full_name},
                            )
                        )
                except Exception as exc:
                    logger.warning("GitHub contributor lookup skipped for %s: %s", top_full_name, exc)

        # 3. Search GitHub developer profiles matching primary interest
        user_query = queries[0] if queries else (interests[0] if interests else "ai")
        user_res = await self.mcp_adapter.call_tool(
            "search_users",
            {"query": user_query, "max_results": 3},
        )
        tools_called.append("search_users")
        for dev in user_res.get("items", []):
            dev_url = dev.get("html_url")
            login = dev.get("login")
            if not dev_url or not login or dev_url in seen_urls:
                continue
            seen_urls.add(dev_url)
            bio = dev.get("bio") or ""
            searchable = f"{login} {dev.get('name', '')} {bio} {dev.get('company', '')}"
            matched = _match_interests(searchable, interests)
            results.append(
                DiscoveredResult(
                    entity_type="person",
                    platform="github",
                    external_id=login,
                    name=dev.get("name") or login,
                    profile_url=dev_url,
                    description=bio or f"GitHub developer (@{login})",
                    matched_interests=matched,
                    evidence=[
                        EvidenceItem(
                            type="developer_profile",
                            url=dev_url,
                            title=f"@{login}",
                            description=(
                                f"Public repos: {dev.get('public_repos', 0)}, "
                                f"Followers: {dev.get('followers', 0)}"
                                + (f" — {bio}" if bio else "")
                            ),
                            source_platform="github",
                            raw_metadata=dev,
                        )
                    ],
                    relevance_score=0.7,
                    metadata={"login": login, "followers": dev.get("followers", 0)},
                )
            )

        out = PlatformAgentPayload(
            platform="github",
            status="completed",
            a2a_task_id=task_id,
            a2a_context_id=context_id,
            results=results[:max_results],
            provenance={
                "mcp_server": "synapse-github-mcp",
                "tools_called": tools_called,
                "queries": queries,
            },
        )
        return out.model_dump()


def create_github_agent_card(base_url: str) -> AgentCard:
    return build_agent_card(
        name="GitHub Research Agent",
        description="Discovers developers, repositories, and contributors on GitHub via MCP tools.",
        agent_url=f"{base_url.rstrip('/')}/a2a/github",
        skills=[
            AgentSkill(
                id="github-research",
                name="GitHub Developer & Repository Discovery",
                description="Searches GitHub repositories, users, and contributors for matching technical interests.",
                tags=["github", "repositories", "developers", "open-source"],
                examples=["Find repositories and contributors working on LangGraph and AI security"],
            )
        ],
    )
