"""Anthropic Messages API adapter. Selected with LLM_PROVIDER=anthropic and LLM_API_KEY.

Tested with a mocked transport only; it has not been run against the live service. Error messages
never include request or response bodies, because those contain curriculum text."""
import httpx

from app.ai.base import AIError, LLMResult

URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str, client: httpx.Client | None = None, timeout: float = 90.0) -> None:
        self._api_key = api_key
        self.model = model
        self._client = client or httpx.Client(timeout=timeout)

    def generate(self, *, system: str, prompt: str, max_tokens: int) -> LLMResult:
        try:
            response = self._client.post(
                URL,
                headers={"x-api-key": self._api_key, "anthropic-version": API_VERSION, "content-type": "application/json"},
                json={"model": self.model, "max_tokens": max_tokens, "system": system,
                      "messages": [{"role": "user", "content": prompt}]},
            )
        except httpx.HTTPError as exc:
            raise AIError("The AI provider could not be reached.") from exc
        if response.status_code != 200:
            raise AIError(f"The AI provider returned an error (HTTP {response.status_code}).")
        try:
            data = response.json()
        except ValueError as exc:
            raise AIError("The AI provider returned an unreadable response.") from exc
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        if not text.strip():
            raise AIError("The AI provider returned an empty response.")
        usage = data.get("usage", {})
        return LLMResult(text=text, prompt_tokens=int(usage.get("input_tokens", 0)),
                         completion_tokens=int(usage.get("output_tokens", 0)), model=str(data.get("model", self.model)))
