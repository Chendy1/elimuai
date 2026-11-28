import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.permissions import P_CONTENT_REVIEW, P_CURRICULUM_MANAGE
from app.db.session import get_db
from app.schemas.lesson import LessonCreate, LessonReview, LessonUpdate
from app.services import lessons as svc
from app.services.auth import AuthContext
from app.services.curriculum import NotFound

router = APIRouter(prefix="/admin/lessons", tags=["lessons-admin"])

READ = Depends(require_permission(P_CONTENT_REVIEW))
MANAGE = Depends(require_permission(P_CURRICULUM_MANAGE, csrf=True))
REVIEW = Depends(require_permission(P_CONTENT_REVIEW, csrf=True))


def call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except NotFound:
        raise HTTPException(status_code=404, detail="Not found.")


@router.get("")
def list_lessons(sub_strand_id: uuid.UUID, ctx: AuthContext = READ, db: Session = Depends(get_db)):
    return call(svc.list_lessons, db, sub_strand_id)


@router.get("/{lesson_id}")
def get_lesson(lesson_id: uuid.UUID, ctx: AuthContext = READ, db: Session = Depends(get_db)):
    return call(svc.lesson_detail, db, lesson_id)


@router.post("", status_code=201)
def create_lesson(body: LessonCreate, ctx: AuthContext = MANAGE, db: Session = Depends(get_db)):
    lesson = call(svc.create_lesson, db, ctx.user, body)
    return {"id": lesson.id, "review_status": lesson.review_status}


@router.patch("/{lesson_id}")
def edit_lesson(lesson_id: uuid.UUID, body: LessonUpdate, ctx: AuthContext = MANAGE, db: Session = Depends(get_db)):
    lesson = call(svc.update_lesson, db, ctx.user, lesson_id, body)
    return {"id": lesson.id, "revision": lesson.revision, "review_status": lesson.review_status}


@router.post("/{lesson_id}/review", status_code=204)
def review_lesson(lesson_id: uuid.UUID, body: LessonReview, ctx: AuthContext = REVIEW,
                  db: Session = Depends(get_db)) -> None:
    call(svc.set_review, db, ctx.user, lesson_id, body.status, body.comment)
