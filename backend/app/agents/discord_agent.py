"""Discord Research Agent exposed via A2A 1.0 and scoped strictly to authorized servers."""

import logging
from typing import Any

from a2a.types import AgentCard, AgentSkill

from app.agents.base_a2a import BaseSynapseExecutor, build_agent_card
from app.config import get_settings
from app.mcp_tools.client_adapter import MCPToolAdapter
from app.mcp_tools.discord_mcp import mcp as discord_mcp
from app.schemas import DiscoveredResult, EvidenceItem, PlatformAgentPayload

logger = logging.getLogger(__name__)


class DiscordAgentExecutor(BaseSynapseExecutor):
    """Researches authorized Discord community channels and permitted discussions."""

    agent_name = "discord-research-agent"

    def __init__(self) -> None:
        self.mcp_adapter = MCPToolAdapter(discord_mcp)

    async def run_task(
        self, payload: dict[str, Any], task_id: str, context_id: str
    ) -> dict[str, Any]:
        settings = get_settings()
        if not settings.discord_configured:
            return PlatformAgentPayload(
                platform="discord",
                status="not_configured",
                a2a_task_id=task_id,
                a2a_context_id=context_id,
                results=[],
                error_message=(
                    "Discord bot integration is not configured "
                    "(set DISCORD_BOT_TOKEN and DISCORD_GUILD_ID to enable authorized server discovery)."
                ),
                provenance={"mcp_server": "synapse-discord-mcp", "configured": False},
            ).model_dump()

        interests = [str(i) for i in payload.get("interests", [])]
        max_results = int(payload.get("max_results", 6))
        tokens = [
            tok.lower()
            for interest in interests
            for tok in interest.split()
            if len(tok) >= 2
        ]

        tools_called: list[str] = []
        guild = await self.mcp_adapter.call_tool("get_guild_info", {})
        tools_called.append("get_guild_info")

        channels_res = await self.mcp_adapter.call_tool("list_accessible_channels", {})
        tools_called.append("list_accessible_channels")
        channels = channels_res.get("channels", [])

        results: list[DiscoveredResult] = []
        guild_evidence: list[EvidenceItem] = []

        # Prioritize channels whose name/topic matches interests, then scan up to 4 channels
        def _channel_score(ch: dict[str, Any]) -> int:
            hay = f"{ch.get('name', '')} {ch.get('topic', '')}".lower()
            return sum(1 for tok in tokens if tok in hay)

        sorted_channels = sorted(channels, key=_channel_score, reverse=True)[:4]
        for ch in sorted_channels:
            ch_id = str(ch.get("id"))
            msg_res = await self.mcp_adapter.call_tool(
                "get_channel_messages", {"channel_id": ch_id, "limit": 15}
            )
            tools_called.append("get_channel_messages")
            if not msg_res.get("accessible", False):
                continue

            relevant_msgs = []
            for msg in msg_res.get("messages", []):
                content_lower = str(msg.get("content", "")).lower()
                if not tokens or any(tok in content_lower for tok in tokens):
                    relevant_msgs.append(msg)

            if relevant_msgs or _channel_score(ch) > 0:
                ch_ev = [
                    EvidenceItem(
                        type="discord_message",
                        url=m.get("url") or ch.get("url", ""),
                        title=f"#{ch.get('name')} message by {m.get('author_username', 'member')}",
                        description=m.get("content", ""),
                        source_platform="discord",
                        raw_metadata=m,
                    )
                    for m in relevant_msgs[:3]
                ]
                if not ch_ev:
                    ch_ev.append(
                        EvidenceItem(
                            type="discord_channel",
                            url=ch.get("url", ""),
                            title=f"#{ch.get('name')}",
                            description=ch.get("topic") or "Accessible community channel",
                            source_platform="discord",
                            raw_metadata=ch,
                        )
                    )
                guild_evidence.extend(ch_ev[:2])
                results.append(
                    DiscoveredResult(
                        entity_type="community",
                        platform="discord",
                        external_id=ch_id,
                        name=f"{guild.get('name', 'Discord Server')} — #{ch.get('name')}",
                        profile_url=ch.get("url", guild.get("url", "")),
                        description=ch.get("topic")
                        or f"Authorized channel in {guild.get('name', 'Discord')}",
                        matched_interests=interests[:2],
                        evidence=ch_ev,
                        relevance_score=0.72,
                        metadata={"guild_id": guild.get("id"), "channel_id": ch_id},
                    )
                )

        # Always include the authorized server community card if accessible
        if guild.get("url"):
            results.insert(
                0,
                DiscoveredResult(
                    entity_type="community",
                    platform="discord",
                    external_id=str(guild.get("id")),
                    name=guild.get("name") or "Authorized Discord Community",
                    profile_url=guild["url"],
                    description=guild.get("description")
                    or f"Authorized Discord community ({guild.get('approximate_member_count', '?')} members)",
                    matched_interests=interests[:2],
                    evidence=guild_evidence[:4]
                    or [
                        EvidenceItem(
                            type="discord_server",
                            url=guild["url"],
                            title=guild.get("name"),
                            description="Authorized Discord server accessible to bot",
                            source_platform="discord",
                            raw_metadata=guild,
                        )
                    ],
                    relevance_score=0.75,
                    metadata={"member_count": guild.get("approximate_member_count")},
                ),
            )

        return PlatformAgentPayload(
            platform="discord",
            status="completed",
            a2a_task_id=task_id,
            a2a_context_id=context_id,
            results=results[:max_results],
            provenance={
                "mcp_server": "synapse-discord-mcp",
                "tools_called": tools_called,
                "guild_id": guild.get("id"),
            },
        ).model_dump()


def create_discord_agent_card(base_url: str) -> AgentCard:
    return build_agent_card(
        name="Discord Research Agent",
        description="Discovers communities and permitted channel discussions within an authorized Discord server.",
        agent_url=f"{base_url.rstrip('/')}/a2a/discord",
        skills=[
            AgentSkill(
                id="discord-research",
                name="Authorized Discord Community Discovery",
                description="Inspects authorized Discord server channels and permitted messages.",
                tags=["discord", "communities", "discussions"],
                examples=["Find active channels discussing Agentic AI in our Discord community"],
            )
        ],
    )
