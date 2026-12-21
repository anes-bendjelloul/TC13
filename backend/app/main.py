"""Point d'entrée de l'API DOXA.  Lancer : uvicorn app.main:app --reload"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.db.session import engine

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "API du système de recrutement DOXA (Training Camp XIII).\n\n"
        "Authentification : `POST /api/v1/auth/login`, puis en-tête `Authorization: Bearer <jeton>`.\n\n"
        "Erreurs au format `{\"error\": {\"code\", \"message\", \"details\"}}`."
    ),
)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

register_error_handlers(app)
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["health"], summary="État de l'API et de la base de données")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db = "ok"
    except Exception:
        db = "unavailable"
    return {"status": "ok", "database": db}
