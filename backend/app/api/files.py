"""Respuestas para archivos privados. Quién puede ver cada archivo lo decide el endpoint que llama."""

from fastapi import UploadFile
from fastapi.responses import FileResponse

from app.core.config import settings
from app.services import private_files
from app.services.errors import ApiError

PRIVATE = "private, max-age=300"  # solo el navegador del usuario; ningún caché compartido
PUBLIC = "public, max-age=300"


def send(relative_path: str | None, cache: str = PRIVATE, missing: str = "File not found") -> FileResponse:
    path = private_files.open_path(relative_path)
    if path is None:
        raise ApiError(404, missing)
    return FileResponse(path, media_type=private_files.media_type(path), headers={"Cache-Control": cache})


async def read_upload(upload: UploadFile, max_mb: int | None = None) -> bytes:
    """Lee el archivo subido sin pasar del límite: corta en cuanto lo supera."""
    limit = (max_mb or settings.max_upload_mb) * 1024 * 1024
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise ApiError(413, f"File larger than {max_mb or settings.max_upload_mb} MB")
    return data
