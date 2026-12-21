"""Stockage des fichiers sur le disque local. `storage_key` = chemin relatif à STORAGE_DIR.
Remplaçable plus tard par un stockage objet (S3, MinIO) sans changer l'API : les colonnes
documents.storage_provider / storage_bucket de l'ERD sont prévues pour cela."""

import re
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import BadRequest, NotFound

PROVIDER = "local"  # valeur de documents.storage_provider ; storage_bucket reste NULL en local

# Extension autorisée -> type MIME enregistré. Déduit côté serveur : on ne fait pas
# confiance au Content-Type envoyé par le client.
MIME_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".txt": "text/plain",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
ALLOWED_EXTENSIONS = set(MIME_TYPES)
CHUNK = 1024 * 1024


def _root() -> Path:
    root = Path(get_settings().storage_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def safe_file_name(name: str) -> str:
    base = Path(name or "document").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._") or "document"
    return cleaned[:150]


def check_extension(name: str) -> None:
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BadRequest(
            f"Type de fichier non autorisé ({ext or 'aucune extension'}). "
            f"Autorisés : {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            code="UNSUPPORTED_FILE_TYPE",
        )


def mime_type_for(name: str) -> str:
    return MIME_TYPES.get(Path(name).suffix.lower(), "application/octet-stream")


def build_key(candidate_id: uuid.UUID, document_id: uuid.UUID, file_name: str) -> str:
    return f"candidates/{candidate_id}/{document_id}_{safe_file_name(file_name)}"


def path_for(key: str) -> Path:
    root = _root()
    path = (root / key).resolve()
    if not path.is_relative_to(root):  # protection contre « ../ »
        raise NotFound("Fichier introuvable")
    return path


def save(key: str, fileobj) -> int:
    """Copie le flux sur le disque en refusant les fichiers trop gros. Renvoie la taille."""
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    path = path_for(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    size = 0
    try:
        with path.open("wb") as out:
            while chunk := fileobj.read(CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise BadRequest(f"Fichier trop volumineux (max {get_settings().max_upload_mb} Mo)",
                                     code="FILE_TOO_LARGE")
                out.write(chunk)
        if size == 0:
            raise BadRequest("Le fichier est vide", code="EMPTY_FILE")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return size


def delete(key: str) -> None:
    path_for(key).unlink(missing_ok=True)
