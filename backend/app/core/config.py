"""Central configuration. All values come from environment variables; no secrets in code."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    secret_key: str = Field(default="dev-only-change-me", min_length=8)
    database_url: str = "postgresql+psycopg://elimuai:change-me-local-only@localhost:5432/elimuai"
    cors_origins: str = "http://localhost:3000"
    frontend_url: str = "http://localhost:3000"
    session_ttl_hours: int = 336  # 14 days, absolute
    reset_token_ttl_minutes: int = 30
    # AI drafting (Phase 4.2b). "fake" works offline and costs nothing.
    llm_provider: str = "fake"
    llm_model: str = "claude-sonnet-5-5"
    llm_api_key: str | None = None
    llm_max_tokens: int = 2000
    ai_monthly_budget_usd: float = 5.0
    ai_price_input_per_mtok: float = 3.0  # estimates only; check your provider's price list
    ai_price_output_per_mtok: float = 15.0

    @property
    def cookie_secure(self) -> bool:
        """Secure cookies everywhere except local development and tests."""
        return self.app_env not in ("development", "test")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
