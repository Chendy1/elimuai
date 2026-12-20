from typing import Any

from app.ai.base import AIConfigError, LLMProvider
from app.ai.fake import FakeProvider
from app.core.config import get_settings


def build_provider(settings: Any) -> LLMProvider:
    name = (settings.llm_provider or "").lower()
    if name == "fake":
        return FakeProvider()
    if name == "anthropic":
        if not settings.llm_api_key:
            raise AIConfigError("LLM_API_KEY is not set.")
        from app.ai.anthropic import AnthropicProvider  # imported lazily so 'fake' needs no HTTP client

        return AnthropicProvider(settings.llm_api_key, settings.llm_model)
    raise AIConfigError(f"Unknown LLM provider: {settings.llm_provider}")


def get_provider() -> LLMProvider:
    return build_provider(get_settings())
