import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin

LESSON_ORIGINS = ("elimuai_authored", "ai_generated")
SECTION_KINDS = ("introduction", "explanation", "example", "kenyan_example", "activity", "summary")


class Lesson(TimestampMixin, Base):
    """ElimuAI-created learning material for one sub-strand. Never official curriculum content.
    Learners see it only when it is approved by a reviewer."""

    __tablename__ = "lessons"
    __table_args__ = (
        CheckConstraint("review_status IN ('draft','in_review','approved','rejected')", name="review_status_valid"),
        CheckConstraint("origin IN ('elimuai_authored','ai_generated')", name="origin_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sub_strand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sub_strands.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    origin: Mapped[str] = mapped_column(String(30))
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    review_status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    review_comment: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class LessonSection(Base):
    __tablename__ = "lesson_sections"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('introduction','explanation','example','kenyan_example','activity','summary')",
            name="kind_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str | None] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
