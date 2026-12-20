import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.base import AIError, LLMProvider
from app.ai.lesson_draft import SYSTEM_PROMPT, build_prompt, parse_draft
from app.models import (
    AIUsageLog,
    Grade,
    KeyInquiryQuestion,
    LearningArea,
    LearningOutcome,
    Lesson,
    Strand,
    SubStrand,
    Topic,
    User,
)
from app.schemas.lesson import LessonCreate
from app.services import audit
from app.services import lessons as lessons_service
from app.services.auth import utcnow
from app.services.curriculum import NotFound

PURPOSE = "lesson_draft"


class BudgetExceeded(Exception):
    pass


@dataclass
class DraftResult:
    lesson: Lesson
    model: str
    prompt_tokens: int
    completion_tokens: int


def month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def month_spend(db: Session) -> float:
    total = db.scalar(
        select(func.coalesce(func.sum(AIUsageLog.estimated_cost_usd), 0))
        .where(AIUsageLog.created_at >= month_start(utcnow()))
    )
    return float(total)


def usage_summary(db: Session, budget_usd: float) -> dict[str, Any]:
    since = month_start(utcnow())
    base = select(func.count(), func.coalesce(func.sum(AIUsageLog.prompt_tokens), 0),
                  func.coalesce(func.sum(AIUsageLog.completion_tokens), 0),
                  func.coalesce(func.sum(AIUsageLog.estimated_cost_usd), 0)).where(AIUsageLog.created_at >= since)
    ok = db.execute(base.where(AIUsageLog.status == "ok")).one()
    failed = db.execute(base.where(AIUsageLog.status == "error")).one()
    spend = float(ok[3]) + float(failed[3])
    return {
        "month": since.strftime("%Y-%m"), "calls_ok": ok[0], "calls_failed": failed[0],
        "prompt_tokens": int(ok[1]) + int(failed[1]), "completion_tokens": int(ok[2]) + int(failed[2]),
        "estimated_cost_usd": round(spend, 6), "budget_usd": budget_usd,
        "remaining_usd": round(max(budget_usd - spend, 0.0), 6),
    }


def estimate_cost(config: Any, provider_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    if provider_name == "fake":
        return 0.0
    return (prompt_tokens * config.ai_price_input_per_mtok + completion_tokens * config.ai_price_output_per_mtok) / 1_000_000


def _prompt_for(db: Session, sub_strand_id: uuid.UUID) -> str:
    row = db.execute(
        select(SubStrand, Strand, LearningArea, Grade)
        .join(Strand, Strand.id == SubStrand.strand_id)
        .join(LearningArea, LearningArea.id == Strand.learning_area_id)
        .join(Grade, Grade.id == LearningArea.grade_id)
        .where(SubStrand.id == sub_strand_id)
    ).first()
    if row is None:
        raise NotFound
    sub, strand, area, grade = row
    outcomes = [o.text for o in db.scalars(select(LearningOutcome).where(LearningOutcome.sub_strand_id == sub.id).order_by(LearningOutcome.sort_order))]
    topics = [t.name for t in db.scalars(select(Topic).where(Topic.sub_strand_id == sub.id).order_by(Topic.sort_order))]
    questions = [q.text for q in db.scalars(select(KeyInquiryQuestion).where(KeyInquiryQuestion.sub_strand_id == sub.id).order_by(KeyInquiryQuestion.sort_order))]
    return build_prompt(grade=grade.level, area=area.name, strand=f"{strand.number} {strand.name}",
                        number=sub.number, name=sub.name, outcomes=outcomes, topics=topics, questions=questions)


def _log(db: Session, actor: User, provider: LLMProvider, model: str, status: str, prompt_tokens: int,
         completion_tokens: int, cost: float, sub_strand_id: uuid.UUID, error: str | None = None) -> None:
    db.add(AIUsageLog(
        actor_user_id=actor.id, provider=provider.name, model=model, purpose=PURPOSE, status=status,
        prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
        estimated_cost_usd=Decimal(str(round(cost, 6))), target_type="sub_strand",
        target_id=str(sub_strand_id), error=(error or None) and error[:300],
    ))
    db.commit()


def draft_lesson(db: Session, actor: User, sub_strand_id: uuid.UUID, provider: LLMProvider, config: Any) -> DraftResult:
    """Ask the provider for a lesson draft and store it as an AI-generated DRAFT lesson.

    Nothing the model writes reaches a learner until a reviewer approves it. Every call is logged
    (usage and cost only, never the text), and the monthly budget is checked first."""
    prompt = _prompt_for(db, sub_strand_id)
    if month_spend(db) >= config.ai_monthly_budget_usd:
        raise BudgetExceeded
    try:
        result = provider.generate(system=SYSTEM_PROMPT, prompt=prompt, max_tokens=config.llm_max_tokens)
    except AIError as exc:
        _log(db, actor, provider, getattr(provider, "model", "unknown"), "error", 0, 0, 0.0, sub_strand_id, str(exc))
        raise
    cost = estimate_cost(config, provider.name, result.prompt_tokens, result.completion_tokens)
    try:
        draft = parse_draft(result.text)
    except AIError as exc:
        _log(db, actor, provider, result.model, "error", result.prompt_tokens, result.completion_tokens, cost, sub_strand_id, str(exc))
        raise
    _log(db, actor, provider, result.model, "ok", result.prompt_tokens, result.completion_tokens, cost, sub_strand_id)

    lesson = lessons_service.create_lesson(db, actor, LessonCreate(
        sub_strand_id=sub_strand_id, title=draft.title, origin="ai_generated", sections=draft.sections))
    audit.record(db, actor_id=actor.id, action="lesson.ai_drafted", target_type="lesson", target_id=str(lesson.id),
                 details={"provider": provider.name, "model": result.model,
                          "prompt_tokens": result.prompt_tokens, "completion_tokens": result.completion_tokens})
    db.commit()
    return DraftResult(lesson=lesson, model=result.model, prompt_tokens=result.prompt_tokens,
                       completion_tokens=result.completion_tokens)
