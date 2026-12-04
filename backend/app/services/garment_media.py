"""Fotos y modelo 3D de las prendas.

- Tipo con 3D (`pipeline_code`): las fotos van a un worker (job `garment_3d`) que devuelve los recortes
  sin fondo y el modelo. Las fotos originales se borran al terminar el job.
- Tipo sin 3D (`unsupported`): las fotos se guardan directamente como recortes.
Archivos en garments/<uuid-prenda>/: front_crop.webp, back_crop.webp, mesh.glb, model.glb.
"""

from sqlalchemy.orm import Session

from app.database.models import Account, Garment
from app.schemas.jobs import JobInput
from app.services import private_files
from app.services.errors import ApiError


def folder(garment: Garment) -> str:
    return f"garments/{garment.uuid}"


def urls(garment: Garment) -> dict[str, str | None]:
    version = int(garment.updated_at.timestamp()) if garment.updated_at else 0
    base = f"/api/garments/{garment.uuid}"
    return {
        "front_url": f"{base}/front?v={version}" if garment.front_crop_path else None,
        "back_url": f"{base}/back?v={version}" if garment.back_crop_path else None,
        "model_url": f"{base}/model?v={version}" if garment.model_path else None,
    }


def prepare(db: Session, account: Account, garment: Garment, front: bytes, back: bytes | None) -> JobInput | None:
    """Guarda las fotos. Devuelve el input del job, o None si el tipo no tiene 3D (ya quedó listo)."""
    info = garment.pipeline_info or {}
    if garment.model_status == "processing" and info.get("job_id"):
        raise ApiError(409, "This garment is already being processed")
    base = folder(garment)
    if garment.garment_type.pipeline_code is None:
        garment.front_crop_path = private_files.store_image(f"{base}/front_crop", front, 1600)
        if back is not None:
            garment.back_crop_path = private_files.store_image(f"{base}/back_crop", back, 1600)
        db.flush()
        return None
    refs = [private_files.store_image(f"{base}/upload_front", front)]
    if back is not None:
        refs.append(private_files.store_image(f"{base}/upload_back", back))
    garment.model_status = "processing"
    garment.pipeline_info = {"job_id": None}
    db.flush()
    return JobInput(
        profile_id=str(account.person.uuid), asset_refs=refs, storage="private", account=str(account.uuid),
        garment=str(garment.uuid), output_dir=base, garment_type=garment.garment_type.pipeline_code, fit=garment.fit,
    )


def mark_failed(garment: Garment, refs: list[str]) -> None:
    for ref in refs:
        private_files.remove(ref)
    garment.model_status = "failed"
    garment.pipeline_info = {"job_id": None, "error": "queue_unavailable"}
