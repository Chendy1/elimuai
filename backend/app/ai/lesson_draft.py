"""Prompt building and output validation for AI lesson drafts."""
import json
import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.ai.base import AIError
from app.schemas.lesson import SectionIn

SYSTEM_PROMPT = (
    "You write lesson drafts for Kenyan primary and junior school learners following the Competency "
    "Based Curriculum. Use only the curriculum information you are given. Write in simple, friendly "
    "language suited to the grade, with short paragraphs and everyday Kenyan examples (shillings, "
    "markets, matatus, farms, schools). Do not invent official curriculum requirements, do not claim "
    "the lesson is official KICD material, and do not include personal data. "
    "Reply with ONLY a JSON object of this shape: "
    '{"title": string, "sections": [{"kind": one of introduction|explanation|example|kenyan_example|'
    'activity|summary, "title": string, "body": string}]}. '
    "Use 4 to 6 sections in this order: introduction, explanation, example or kenyan_example, activity, "
    "summary. Separate paragraphs inside body with a blank line. No markdown and no HTML."
)


class AIDraft(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    sections: list[SectionIn] = Field(min_length=1, max_length=12)


def build_prompt(*, grade: int, area: str, strand: str, number: str, name: str,
                 outcomes: list[str], topics: list[str], questions: list[str]) -> str:
    lines = [f"Grade: {grade}", f"Learning area: {area}", f"Strand: {strand}", f"Topic: {number} {name}"]
    if outcomes:
        lines += ["Specific learning outcomes from the curriculum design:", *[f"- {o}" for o in outcomes]]
    if topics:
        lines += ["Subtopics covered:", *[f"- {t}" for t in topics]]
    if questions:
        lines += ["Key inquiry questions:", *[f"- {q}" for q in questions]]
    lines.append("Write one lesson for this topic.")
    return "\n".join(lines)


def parse_draft(text: str) -> AIDraft:
    """Accept the JSON object even if the model wrapped it in code fences or added a sentence."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise AIError("The AI provider returned a draft in an unexpected format.")
    try:
        data: Any = json.loads(cleaned[start: end + 1])
        return AIDraft.model_validate(data)
    except (ValueError, ValidationError) as exc:
        raise AIError("The AI provider returned a draft in an unexpected format.") from exc
