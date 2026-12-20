from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.config import get_settings
from app.core.permissions import P_AI_CONFIGURE
from app.db.session import get_db
from app.services import ai_drafting
from app.services.auth import AuthContext

router = APIRouter(prefix="/admin/ai", tags=["ai-admin"])


@router.get("/usage")
def usage(ctx: AuthContext = Depends(require_permission(P_AI_CONFIGURE)), db: Session = Depends(get_db)):
    """This month's AI calls, tokens and estimated cost against the budget."""
    settings = get_settings()
    return {**ai_drafting.usage_summary(db, settings.ai_monthly_budget_usd),
            "provider": settings.llm_provider, "model": settings.llm_model}
