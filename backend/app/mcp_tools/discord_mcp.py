"""Discord Bot API MCP server scoped strictly to an authorized guild."""

import re
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer

from app.agents.security import sanitize_untrusted_text
from app.config import get_settings

DISCORD_API_BASE = "https://discord.com/api/v10"
_SNOWFLAKE_RE = re.compile(r"^\d{5,30}$")

mcp = MCPServer("synapse-discord-mcp")


def _validate_snowflake(value: str, label: str) -> str:
    clean = value.strip()
    if not _SNOWFLAKE_RE.match(clean):
        raise ValueError(f"Invalid Discord {label}: {value!r}")
    return clean


def _discord_headers() -> dict[str, str]:
    settings = get_settings()
    if not settings.discord_bot_token:
        raise RuntimeError("DISCORD_BOT_TOKEN is not configured.")
    return {
        "Authorization": f"Bot {settings.discord_bot_token}",
        "User-Agent": "SynapseAI-Bot (https://github.com/krk-90/Synapse-ai, 0.1)",
    }


def _authorized_guild_id() -> str:
    settings = get_settings()
    if not settings.discord_guild_id:
        raise RuntimeError("DISCORD_GUILD_ID is not configured.")
    return _validate_snowflake(settings.discord_guild_id, "guild_id")


@mcp.tool()
async def get_guild_info() -> dict[str, Any]:
    """Retrieve metadata for the authorized Discord server."""
    guild_id = _authorized_guild_id()
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{DISCORD_API_BASE}/guilds/{guild_id}",
            headers=_discord_headers(),
            params={"with_counts": "true"},
        )
        resp.raise_for_status()
        guild = resp.json()
    return {
        "id": guild.get("id"),
        "name": sanitize_untrusted_text(guild.get("name"), 140),
        "description": sanitize_untrusted_text(guild.get("description"), 350),
        "approximate_member_count": guild.get("approximate_member_count"),
        "approximate_presence_count": guild.get("approximate_presence_count"),
        "url": f"https://discord.com/channels/{guild_id}",
    }


@mcp.tool()
async def list_accessible_channels() -> dict[str, Any]:
    """List text, announcement, and forum channels in the authorized Discord server."""
    guild_id = _authorized_guild_id()
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{DISCORD_API_BASE}/guilds/{guild_id}/channels",
            headers=_discord_headers(),
        )
        resp.raise_for_status()
        channels = resp.json() or []

    # Channel types: 0=GUILD_TEXT, 5=GUILD_ANNOUNCEMENT, 15=GUILD_FORUM
    accessible = [
        {
            "id": ch.get("id"),
            "name": sanitize_untrusted_text(ch.get("name"), 100),
            "topic": sanitize_untrusted_text(ch.get("topic"), 240),
            "type": ch.get("type"),
            "url": f"https://discord.com/channels/{guild_id}/{ch.get('id')}",
        }
        for ch in channels
        if ch.get("type") in {0, 5, 15}
    ]
    return {"guild_id": guild_id, "channels": accessible}


@mcp.tool()
async def get_channel_messages(channel_id: str, limit: int = 15) -> dict[str, Any]:
    """Retrieve recent permitted messages from an authorized Discord channel."""
    guild_id = _authorized_guild_id()
    safe_channel_id = _validate_snowflake(channel_id, "channel_id")
    capped = max(1, min(limit, 30))
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{DISCORD_API_BASE}/channels/{safe_channel_id}/messages",
            headers=_discord_headers(),
            params={"limit": capped},
        )
        if resp.status_code == 403:
            return {
                "channel_id": channel_id,
                "accessible": False,
                "messages": [],
                "reason": "Missing channel read permissions",
            }
        resp.raise_for_status()
        messages = resp.json() or []

    cleaned = []
    for msg in messages:
        author = msg.get("author") or {}
        if author.get("bot"):
            continue
        content = sanitize_untrusted_text(msg.get("content"), 350)
        if not content:
            continue
        cleaned.append(
            {
                "id": msg.get("id"),
                "content": content,
                "timestamp": msg.get("timestamp"),
                "author_username": sanitize_untrusted_text(author.get("username"), 80),
                "url": f"https://discord.com/channels/{guild_id}/{channel_id}/{msg.get('id')}",
            }
        )
    return {"channel_id": channel_id, "accessible": True, "messages": cleaned}


if __name__ == "__main__":
    mcp.run()
