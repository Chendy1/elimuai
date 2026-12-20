import json

import httpx
import pytest

from app.ai.anthropic import AnthropicProvider
from app.ai.base import AIConfigError, AIError
from app.ai.factory import build_provider
from app.ai.fake import FakeProvider
from app.ai.lesson_draft import SYSTEM_PROMPT, build_prompt, parse_draft
from app.core.config import Settings

GOOD = {"title": "Demo lesson", "sections": [{"kind": "introduction", "title": "Hi", "body": "Demo text."}]}


def prompt():
    return build_prompt(grade=6, area="Demo Mathematics", strand="1.0 Demo Strand", number="1.1", name="Demo Sub-strand",
                        outcomes=["Demo outcome one"], topics=["Demo topic"], questions=["What is a demo?"])


# ---------- factory ----------

def test_factory_builds_the_configured_provider():
    assert isinstance(build_provider(Settings(llm_provider="fake")), FakeProvider)
    real = build_provider(Settings(llm_provider="anthropic", llm_api_key="k", llm_model="m"))
    assert real.name == "anthropic" and real.model == "m"


def test_factory_refuses_missing_keys_and_unknown_providers():
    with pytest.raises(AIConfigError):
        build_provider(Settings(llm_provider="anthropic", llm_api_key=None))
    with pytest.raises(AIConfigError):
        build_provider(Settings(llm_provider="made-up"))


# ---------- prompt and parsing ----------

def test_prompt_contains_the_curriculum_context_and_the_system_prompt_forbids_official_claims():
    text = prompt()
    for expected in ("Grade: 6", "Topic: 1.1 Demo Sub-strand", "- Demo outcome one", "- Demo topic", "- What is a demo?"):
        assert expected in text
    assert "not claim" in SYSTEM_PROMPT and "personal data" in SYSTEM_PROMPT


@pytest.mark.parametrize("wrapper", [
    "{}", "```json\n{}\n```", "Here is the lesson:\n{}\nHope that helps!",
])
def test_parse_accepts_json_even_when_wrapped(wrapper):
    draft = parse_draft(wrapper.replace("{}", json.dumps(GOOD)))
    assert draft.title == "Demo lesson" and draft.sections[0].kind == "introduction"


@pytest.mark.parametrize("bad", [
    "not json at all", "", "{}", json.dumps({"title": "x", "sections": []}),
    json.dumps({"title": "x", "sections": [{"kind": "poem", "body": "b"}]}),
    json.dumps({"title": "x", "sections": [{"kind": "summary", "body": "   "}]}),
    json.dumps({"title": "", "sections": [{"kind": "summary", "body": "b"}]}),
])
def test_parse_rejects_unusable_output(bad):
    with pytest.raises(AIError):
        parse_draft(bad)


def test_fake_provider_output_is_valid_and_mentions_the_topic():
    result = FakeProvider().generate(system=SYSTEM_PROMPT, prompt=prompt(), max_tokens=100)
    draft = parse_draft(result.text)
    assert "1.1 Demo Sub-strand" in draft.title
    assert [s.kind for s in draft.sections] == ["introduction", "explanation", "kenyan_example", "activity", "summary"]
    assert result.prompt_tokens > 0 and result.completion_tokens > 0 and "FAKE AI DRAFT" in draft.sections[0].body


# ---------- Anthropic adapter (mocked transport; never calls the live API) ----------

def make(handler):
    return AnthropicProvider("secret-key", "model-x", client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_anthropic_request_shape_and_response_parsing():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(url=str(request.url), key=request.headers["x-api-key"],
                    version=request.headers["anthropic-version"], body=json.loads(request.content))
        return httpx.Response(200, json={"model": "model-x-1", "usage": {"input_tokens": 11, "output_tokens": 7},
                                         "content": [{"type": "text", "text": "hello "}, {"type": "text", "text": "world"}]})

    result = make(handler).generate(system="S", prompt="P", max_tokens=50)
    assert (result.text, result.prompt_tokens, result.completion_tokens, result.model) == ("hello world", 11, 7, "model-x-1")
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["key"] == "secret-key" and seen["version"] == "2023-06-01"
    assert seen["body"] == {"model": "model-x", "max_tokens": 50, "system": "S", "messages": [{"role": "user", "content": "P"}]}


def test_anthropic_errors_are_safe_and_never_leak_content_or_keys():
    def server_error(request):
        return httpx.Response(500, text="the response body mentions Demo curriculum text")

    with pytest.raises(AIError) as exc:
        make(server_error).generate(system="S", prompt="P", max_tokens=5)
    assert "HTTP 500" in str(exc.value) and "Demo curriculum" not in str(exc.value) and "secret-key" not in str(exc.value)

    def unreachable(request):
        raise httpx.ConnectError("down")

    with pytest.raises(AIError):
        make(unreachable).generate(system="S", prompt="P", max_tokens=5)
    with pytest.raises(AIError):
        make(lambda r: httpx.Response(200, text="<html>not json</html>")).generate(system="S", prompt="P", max_tokens=5)
    with pytest.raises(AIError):
        make(lambda r: httpx.Response(200, json={"content": []})).generate(system="S", prompt="P", max_tokens=5)
