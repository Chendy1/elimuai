import uuid
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    CurriculumVersion,
    Grade,
    LearningArea,
    Lesson,
    LessonSection,
    Strand,
    SubStrand,
    User,
)
from app.services import audit
from app.services.auth import utcnow
from app.services.curriculum import NotFound


def _sub_strand(db: Session, sub_strand_id: uuid.UUID) -> SubStrand:
    sub = db.get(SubStrand, sub_strand_id)
    if sub is None:
        raise NotFound
    return sub


def _summary(lesson: Lesson) -> dict[str, Any]:
    return {
        "id": lesson.id, "sub_strand_id": lesson.sub_strand_id, "title": lesson.title,
        "position": lesson.position, "origin": lesson.origin, "revision": lesson.revision,
        "review_status": lesson.review_status, "review_comment": lesson.review_comment,
    }


def _sections(db: Session, lesson_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = db.scalars(select(LessonSection).where(LessonSection.lesson_id == lesson_id)
                      .order_by(LessonSection.sort_order))
    return [{"kind": r.kind, "title": r.title, "body": r.body} for r in rows]


def _write_sections(db: Session, lesson_id: uuid.UUID, sections: list[Any]) -> None:
    db.execute(delete(LessonSection).where(LessonSection.lesson_id == lesson_id))
    for i, s in enumerate(sections):
        db.add(LessonSection(lesson_id=lesson_id, kind=s.kind, title=s.title, body=s.body, sort_order=i))


def create_lesson(db: Session, actor: User, body: Any) -> Lesson:
    _sub_strand(db, body.sub_strand_id)
    position = body.position
    if position is None:
        top = db.scalar(select(func.max(Lesson.position)).where(Lesson.sub_strand_id == body.sub_strand_id))
        position = 0 if top is None else top + 1
    lesson = Lesson(sub_strand_id=body.sub_strand_id, title=body.title, position=position,
                    origin=body.origin, created_by_id=actor.id)
    db.add(lesson)
    db.flush()
    _write_sections(db, lesson.id, body.sections)
    audit.record(db, actor_id=actor.id, action="lesson.created", target_type="lesson",
                 target_id=str(lesson.id), details={"origin": body.origin, "sections": len(body.sections)})
    db.commit()
    return lesson


def update_lesson(db: Session, actor: User, lesson_id: uuid.UUID, body: Any) -> Lesson:
    """Any edit increments the revision and sends the lesson back to draft for a fresh review."""
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound
    fields = set(body.model_fields_set)
    changed: list[str] = []
    if "title" in fields and body.title is not None:
        lesson.title = body.title.strip()
        changed.append("title")
    if "position" in fields and body.position is not None:
        lesson.position = body.position
        changed.append("position")
    if "sections" in fields and body.sections is not None:
        _write_sections(db, lesson.id, body.sections)
        changed.append("sections")
    lesson.revision += 1
    lesson.review_status = "draft"
    lesson.reviewed_by_id = None
    lesson.reviewed_at = None
    audit.record(db, actor_id=actor.id, action="lesson.edited", target_type="lesson",
                 target_id=str(lesson.id), details={"changed": changed, "revision": lesson.revision})
    db.commit()
    return lesson


def set_review(db: Session, reviewer: User, lesson_id: uuid.UUID, status: str, comment: str | None) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound
    lesson.review_status = status
    if comment is not None:
        lesson.review_comment = comment
    lesson.reviewed_by_id = reviewer.id
    lesson.reviewed_at = utcnow()
    audit.record(db, actor_id=reviewer.id, action="lesson.review_set", target_type="lesson",
                 target_id=str(lesson.id), details={"status": status, "revision": lesson.revision})
    db.commit()
    return lesson


def list_lessons(db: Session, sub_strand_id: uuid.UUID) -> list[dict[str, Any]]:
    _sub_strand(db, sub_strand_id)
    rows = db.scalars(select(Lesson).where(Lesson.sub_strand_id == sub_strand_id)
                      .order_by(Lesson.position, Lesson.created_at))
    return [_summary(r) for r in rows]


def lesson_detail(db: Session, lesson_id: uuid.UUID) -> dict[str, Any]:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound
    sub = db.get(SubStrand, lesson.sub_strand_id)
    return {**_summary(lesson), "sections": _sections(db, lesson.id),
            "sub_strand": {"id": sub.id, "number": sub.number, "name": sub.name}}


# ---------- what learners (and staff previewing) may see ----------

def _visible(version: CurriculumVersion):
    """Lessons whose sub-strand sits in `version` under a non-archived learning area."""
    return (
        select(Lesson, SubStrand, LearningArea)
        .join(SubStrand, SubStrand.id == Lesson.sub_strand_id)
        .join(Strand, Strand.id == SubStrand.strand_id)
        .join(LearningArea, LearningArea.id == Strand.learning_area_id)
        .join(Grade, Grade.id == LearningArea.grade_id)
        .where(Grade.curriculum_version_id == version.id, LearningArea.archived_at.is_(None))
    )


def learner_lessons(db: Session, version: CurriculumVersion, sub_strand_id: uuid.UUID, preview: bool) -> list[dict[str, Any]]:
    query = _visible(version).where(Lesson.sub_strand_id == sub_strand_id).order_by(Lesson.position, Lesson.created_at)
    if not preview:
        query = query.where(Lesson.review_status == "approved")
    out = []
    for lesson, _sub, _area in db.execute(query):
        item = {"id": lesson.id, "title": lesson.title, "position": lesson.position, "origin": lesson.origin}
        if preview:
            item["review_status"] = lesson.review_status
        out.append(item)
    return out


def learner_lesson(db: Session, version: CurriculumVersion, lesson_id: uuid.UUID, preview: bool) -> dict[str, Any]:
    query = _visible(version).where(Lesson.id == lesson_id)
    if not preview:
        query = query.where(Lesson.review_status == "approved")
    row = db.execute(query).first()
    if row is None:
        raise NotFound
    lesson, sub, area = row
    out = {
        "id": lesson.id, "title": lesson.title, "origin": lesson.origin,
        "sections": _sections(db, lesson.id),
        "sub_strand": {"id": sub.id, "number": sub.number, "name": sub.name},
        "area_id": area.id, "area_name": area.name,
    }
    if preview:
        out["review_status"] = lesson.review_status
    return out
