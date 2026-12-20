from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, ai_admin, auth, curriculum, curriculum_admin, health, learners, lessons_admin
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="ElimuAI API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(learners.router)
    app.include_router(admin.router)
    app.include_router(curriculum_admin.router)
    app.include_router(curriculum.router)
    app.include_router(lessons_admin.router)
    app.include_router(ai_admin.router)
    return app


app = create_app()
