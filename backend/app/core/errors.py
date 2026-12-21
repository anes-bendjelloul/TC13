"""Format d'erreur unique pour toute l'API :

    {"error": {"code": "NOT_FOUND", "message": "...", "details": ...}}
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "BAD_REQUEST"

    def __init__(self, message: str, details: Any = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        self.details = details
        if code:
            self.code = code


class BadRequest(AppError):
    pass


class Unauthorized(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "UNAUTHORIZED"


class Forbidden(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "FORBIDDEN"


class NotFound(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"


class Conflict(AppError):
    """Doublon ou conflit de données."""

    status_code = status.HTTP_409_CONFLICT
    code = "CONFLICT"


class InvalidTransition(AppError):
    """Action impossible dans l'état actuel du workflow."""

    status_code = status.HTTP_409_CONFLICT
    code = "INVALID_STATE"


class BusinessRuleViolation(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "BUSINESS_RULE_VIOLATION"


def _body(code: str, message: str, details: Any = None) -> dict:
    body: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return {"error": body}


# Schéma OpenAPI des erreurs (pour la documentation des routes)
ERROR_SCHEMA = {
    "content": {
        "application/json": {
            "example": {"error": {"code": "NOT_FOUND", "message": "Ressource introuvable"}}
        }
    }
}


def error_responses(*codes: int) -> dict[int | str, dict[str, Any]]:
    descriptions = {
        400: "Requête invalide",
        401: "Non authentifié (jeton absent, invalide ou expiré)",
        403: "Rôle ou périmètre insuffisant",
        404: "Ressource introuvable",
        409: "Conflit : doublon ou transition de workflow impossible",
        422: "Données invalides ou règle métier non respectée",
    }
    return {c: {"description": descriptions[c], **ERROR_SCHEMA} for c in codes}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        code = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(
            exc.status_code, "HTTP_ERROR"
        )
        return JSONResponse(status_code=exc.status_code, content=_body(code, str(exc.detail)), headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        details = jsonable_encoder(
            [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
        )
        return JSONResponse(status_code=422, content=_body("VALIDATION_ERROR", "Données invalides", details))

    @app.exception_handler(IntegrityError)
    async def _integrity_error(_: Request, exc: IntegrityError):
        # Filet de sécurité : la contrainte BD a bloqué l'opération.
        diag = getattr(getattr(exc, "orig", None), "diag", None)
        constraint = getattr(diag, "constraint_name", None)
        return JSONResponse(
            status_code=409,
            content=_body(
                "CONSTRAINT_VIOLATION",
                "Opération refusée par une contrainte de la base de données",
                {"constraint": constraint} if constraint else None,
            ),
        )
