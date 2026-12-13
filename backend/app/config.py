"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
import os

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _load_env_files() -> None:
    """Load .env (preferred) or .env.txt fallback without overwriting real env vars."""
    for candidate in (
        REPO_ROOT / ".env",
        BACKEND_ROOT / ".env",
        REPO_ROOT / ".env.txt",
    ):
        if candidate.exists():
            load_dotenv(dotenv_path=candidate, override=False)


_load_env_files()


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(extra="ignore")

    supabase_url: str = Field(default_factory=lambda: os.getenv("SUPABASE_URL", ""))
    supabase_publishable_key: str = Field(
        default_factory=lambda: (
            os.getenv("SUPABASE_PUBLISHABLE_KEY")
            or os.getenv("SUPABASE_ANON_KEY")
            or ""
        )
    )
    supabase_service_role_key: str = Field(
        default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    )

    groq_api_key: str = Field(default_factory=lambda: os.getenv("GROQ_API_KEY", ""))
    groq_model: str = Field(
        default_factory=lambda: os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    )
    llm_base_url: str = Field(
        default_factory=lambda: os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    )

    github_token: str = Field(
        default_factory=lambda: (
            os.getenv("GITHUB_TOKEN") or os.getenv("GITHUB_FINE_GRAINED") or ""
        )
    )
    devto_api_key: str = Field(
        default_factory=lambda: (
            os.getenv("DEVTO_API_KEY") or os.getenv("DEV_API_KEY") or ""
        )
    )
    discord_bot_token: str = Field(
        default_factory=lambda: os.getenv("DISCORD_BOT_TOKEN", "")
    )
    discord_guild_id: str = Field(
        default_factory=lambda: os.getenv("DISCORD_GUILD_ID", "")
    )

    backend_host: str = Field(default_factory=lambda: os.getenv("BACKEND_HOST", "0.0.0.0"))
    backend_port: int = Field(
        default_factory=lambda: int(os.getenv("PORT") or os.getenv("BACKEND_PORT") or "8000")
    )
    a2a_base_url: str = Field(
        default_factory=lambda: (
            os.getenv("A2A_BASE_URL")
            or f"http://127.0.0.1:{int(os.getenv('PORT') or os.getenv('BACKEND_PORT') or '8000')}"
        )
    )
    cors_origins_raw: str = Field(
        default_factory=lambda: os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
    )
    agent_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("AGENT_TIMEOUT_SECONDS", "25.0"))
    )

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    @property
    def discord_configured(self) -> bool:
        return bool(self.discord_bot_token.strip() and self.discord_guild_id.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
