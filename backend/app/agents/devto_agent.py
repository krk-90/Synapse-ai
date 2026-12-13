"""DEV.to Research Agent exposed via A2A 1.0 and backed by Forem/DEV.to MCP tools."""

import logging
from typing import Any

from a2a.types import AgentCard, AgentSkill

from app.agents.base_a2a import BaseSynapseExecutor, build_agent_card
from app.mcp_tools.client_adapter import MCPToolAdapter
from app.mcp_tools.devto_mcp import mcp as devto_mcp
from app.schemas import DiscoveredResult, EvidenceItem, PlatformAgentPayload

logger = logging.getLogger(__name__)


def _match_interests(text: str, interests: list[str]) -> list[str]:
    lowered = text.lower()
    matched = [i for i in interests if any(tok in lowered for tok in i.lower().split() if len(tok) >= 2)]
    return matched or interests[:1]


class DevtoAgentExecutor(BaseSynapseExecutor):
    """Researches DEV.to articles, tags, and technical authors via Forem API v1 MCP."""

    agent_name = "devto-research-agent"

    def __init__(self) -> None:
        self.mcp_adapter = MCPToolAdapter(devto_mcp)

    async def run_task(
        self, payload: dict[str, Any], task_id: str, context_id: str
    ) -> dict[str, Any]:
        interests = [str(i) for i in payload.get("interests", [])]
        queries = [str(q) for q in payload.get("queries", [])] or interests[:2]
        max_results = int(payload.get("max_results", 6))

        results: list[DiscoveredResult] = []
        seen_urls: set[str] = set()
        seen_authors: set[str] = set()
        tools_called: list[str] = []
        matched_tags: list[str] = []

        # 1. Discover matching technical tags
        primary_topic = queries[0] if queries else (interests[0] if interests else "ai")
        try:
            tag_res = await self.mcp_adapter.call_tool(
                "search_tags", {"query": primary_topic, "max_results": 5}
            )
            tools_called.append("search_tags")
            matched_tags = [t["name"] for t in tag_res.get("tags", []) if t.get("name")]
        except Exception as exc:
            logger.warning("DEV.to tag search warning: %s", exc)

        # 2. Search articles across top queries
        collected_articles: list[dict[str, Any]] = []
        for q in queries[:2]:
            art_res = await self.mcp_adapter.call_tool(
                "search_articles", {"query": q, "max_results": 4}
            )
            tools_called.append("search_articles")
            collected_articles.extend(art_res.get("items", []))

        for art in collected_articles:
            art_url = art.get("url")
            if not art_url or art_url in seen_urls:
                continue
            seen_urls.add(art_url)

            tags = art.get("tags") or []
            author = art.get("author") or {}
            author_username = author.get("username")
            searchable = f"{art.get('title', '')} {art.get('description', '')} {' '.join(tags)}"
            matched = _match_interests(searchable, interests)

            results.append(
                DiscoveredResult(
                    entity_type="article",
                    platform="devto",
                    external_id=str(art.get("id")),
                    name=art.get("title") or "DEV.to Article",
                    profile_url=art_url,
                    description=art.get("description") or "",
                    matched_interests=matched,
                    evidence=[
                        EvidenceItem(
                            type="article",
                            url=art_url,
                            title=art.get("title"),
                            description=(
                                f"Published by @{author_username or 'unknown'} | "
                                f"Reactions: {art.get('public_reactions_count', 0)} | "
                                f"Tags: {', '.join(tags[:5]) or 'none'}"
                            ),
                            source_platform="devto",
                            raw_metadata={
                                "article_id": art.get("id"),
                                "tags": tags,
                                "reactions": art.get("public_reactions_count", 0),
                                "published_at": art.get("published_at"),
                            },
                        )
                    ],
                    relevance_score=0.72,
                    metadata={"tags": tags, "author_username": author_username},
                )
            )

            # Enrich top authors as discoverable people
            if author_username and author_username not in seen_authors and len(seen_authors) < 3:
                seen_authors.add(author_username)
                try:
                    author_info = await self.mcp_adapter.call_tool(
                        "get_author_info", {"username": author_username}
                    )
                    tools_called.append("get_author_info")
                    author_url = author_info.get("profile_url") or f"https://dev.to/{author_username}"
                    if author_url not in seen_urls:
                        seen_urls.add(author_url)
                        results.append(
                            DiscoveredResult(
                                entity_type="person",
                                platform="devto",
                                external_id=author_username,
                                name=author_info.get("name") or author_username,
                                profile_url=author_url,
                                description=author_info.get("summary")
                                or f"DEV.to author writing on {', '.join(tags[:3]) or 'software'}",
                                matched_interests=matched,
                                evidence=[
                                    EvidenceItem(
                                        type="authored_article",
                                        url=art_url,
                                        title=art.get("title"),
                                        description=f"Author of '{art.get('title')}' on DEV.to",
                                        source_platform="devto",
                                        raw_metadata=author_info,
                                    )
                                ],
                                relevance_score=0.74,
                                metadata={
                                    "username": author_username,
                                    "github_username": author_info.get("github_username"),
                                },
                            )
                        )
                except Exception as exc:
                    logger.warning("DEV.to author lookup failed for %s: %s", author_username, exc)

        out = PlatformAgentPayload(
            platform="devto",
            status="completed",
            a2a_task_id=task_id,
            a2a_context_id=context_id,
            results=results[:max_results],
            provenance={
                "mcp_server": "synapse-devto-mcp",
                "tools_called": tools_called,
                "matched_tags": matched_tags,
            },
        )
        return out.model_dump()


def create_devto_agent_card(base_url: str) -> AgentCard:
    return build_agent_card(
        name="DEV.to Research Agent",
        description="Discovers technical articles, tags, and authors via the official Forem/DEV.to API.",
        agent_url=f"{base_url.rstrip('/')}/a2a/devto",
        skills=[
            AgentSkill(
                id="devto-research",
                name="DEV.to Article & Author Discovery",
                description="Searches DEV.to articles, technical tags, and author profiles.",
                tags=["devto", "forem", "articles", "authors"],
                examples=["Find DEV.to articles and authors writing about multi-agent systems"],
            )
        ],
    )
