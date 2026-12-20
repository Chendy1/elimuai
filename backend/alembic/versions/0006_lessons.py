"""lessons and lesson sections

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lessons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sub_strand_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("origin", sa.String(30), nullable=False),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column("review_status", sa.String(20), server_default="draft", nullable=False),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_lessons"),
        sa.ForeignKeyConstraint(["sub_strand_id"], ["sub_strands.id"], name="fk_lessons_sub_strand_id_sub_strands", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], name="fk_lessons_reviewed_by_id_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], name="fk_lessons_created_by_id_users", ondelete="SET NULL"),
        sa.CheckConstraint("review_status IN ('draft','in_review','approved','rejected')", name="ck_lessons_review_status_valid"),
        sa.CheckConstraint("origin IN ('elimuai_authored','ai_generated')", name="ck_lessons_origin_valid"),
    )
    op.create_index("ix_lessons_sub_strand_id", "lessons", ["sub_strand_id"])

    op.create_table(
        "lesson_sections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("title", sa.String(200), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_lesson_sections"),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], name="fk_lesson_sections_lesson_id_lessons", ondelete="CASCADE"),
        sa.CheckConstraint(
            "kind IN ('introduction','explanation','example','kenyan_example','activity','summary')",
            name="ck_lesson_sections_kind_valid",
        ),
    )
    op.create_index("ix_lesson_sections_lesson_id", "lesson_sections", ["lesson_id"])


def downgrade() -> None:
    op.drop_table("lesson_sections")
    op.drop_table("lessons")
