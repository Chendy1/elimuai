from dataclasses import dataclass
from typing import Protocol


class AIError(Exception):
    """The provider failed or returned something unusable. Messages must never contain content."""


class AIConfigError(AIError):
    pass


@dataclass(frozen=True)
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    model: str


class LLMProvider(Protocol):
    name: str
    model: str

    def generate(self, *, system: str, prompt: str, max_tokens: int) -> LLMResult: ...
