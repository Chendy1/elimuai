"""Offline stand-in provider: deterministic placeholder text, no network, no cost."""
import json

from app.ai.base import LLMResult


class FakeProvider:
    name = "fake"
    model = "fake-1"

    def generate(self, *, system: str, prompt: str, max_tokens: int) -> LLMResult:
        topic = "this topic"
        for line in prompt.splitlines():
            if line.startswith("Topic:"):
                topic = line.split(":", 1)[1].strip() or topic
                break
        tag = "[FAKE AI DRAFT] Placeholder text, replace it with a real lesson."
        data = {
            "title": f"Draft lesson: {topic}",
            "sections": [
                {"kind": "introduction", "title": "Introduction", "body": f"{tag}\n\nWelcome to the topic {topic}."},
                {"kind": "explanation", "title": "Explanation", "body": f"{tag}\n\nHere the ideas of {topic} are explained step by step."},
                {"kind": "kenyan_example", "title": "A Kenyan example", "body": f"{tag}\n\nAn everyday Kenyan example for {topic} goes here."},
                {"kind": "activity", "title": "Try it", "body": f"{tag}\n\nA short activity for {topic} goes here."},
                {"kind": "summary", "title": "Summary", "body": f"{tag}\n\nA short summary of {topic} goes here."},
            ],
        }
        text = json.dumps(data)
        return LLMResult(text=text, prompt_tokens=max(1, len(prompt) // 4),
                         completion_tokens=max(1, len(text) // 4), model=self.model)
