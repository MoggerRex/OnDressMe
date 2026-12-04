"""Qué pasa en la base cuando un worker termina un job (POST /api/internal/jobs/{id}/result).

Siempre se borran las fotos de entrada privadas (rostro/cuerpo/prenda), también si el job falló:
la LFPDPPP pide borrarlas cuando dejan de ser necesarias.
"""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Avatar, Garment
from app.database.models.avatar import SHAPE_SOURCES
from app.schemas.jobs import JobInput, JobResult
from app.services import private_files

FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")


def _file(output_dir: str, name: str) -> str | None:
    path = f"{output_dir}/{name}"
    return path if private_files.open_path(path) else None


def _extra(result: JobResult | None) -> dict:
    return (result.model_extra or {}) if result else {}


def _avatar(db: Session, data: dict, status: str, result: JobResult | None) -> None:
    avatar = db.scalar(select(Avatar).where(Avatar.uuid == data["avatar"]))
    if avatar is None:  # lo borraron mientras se procesaba
        private_files.remove_tree(data["output_dir"])
        return
    model = _file(data["output_dir"], "model.glb") if status == "completed" else None
    if model is None:
        avatar.status = "ready" if avatar.model_path else "failed"
        return
    extra = _extra(result)
    avatar.model_path = model
    avatar.base_path = _file(data["output_dir"], "base.npz")
    avatar.shape_source = extra.get("shape_source") if extra.get("shape_source") in SHAPE_SOURCES else "photo"
    if isinstance(extra.get("body_fingerprint"), str) and FINGERPRINT.match(extra["body_fingerprint"]):
        avatar.body_fingerprint = extra["body_fingerprint"]
    avatar.status = "ready"


def _garment(db: Session, job_id: str, data: dict, status: str, result: JobResult | None, error_code: str | None) -> None:
    garment = db.scalar(select(Garment).where(Garment.uuid == data["garment"]))
    if garment is None:
        private_files.remove_tree(data["output_dir"])
        return
    out = data["output_dir"]
    model = _file(out, "model.glb") if status == "completed" else None
    garment.front_crop_path = _file(out, "front_crop.webp") or garment.front_crop_path
    garment.back_crop_path = _file(out, "back_crop.webp") or garment.back_crop_path
    if model is None:
        garment.model_status = "failed"
        garment.pipeline_info = {"job_id": job_id, "error": error_code or "missing_model"}
        return
    garment.mesh_path = _file(out, "mesh.glb")
    garment.model_path = model
    garment.model_status = "ready"
    garment.pipeline_info = {"job_id": job_id, "metrics": result.metrics if result else {}}
    extra = _extra(result)
    if isinstance(extra.get("body_fingerprint"), str) and FINGERPRINT.match(extra["body_fingerprint"]):
        garment.body_fingerprint = extra["body_fingerprint"]


def finish(db: Session | None, job_id: str, kind: str, job_input: JobInput, status: str,
           result: JobResult | None, error_code: str | None) -> None:
    data = job_input.model_extra or {}
    if data.get("storage") != "private":
        return  # jobs sin archivos privados (p. ej. sugerencias de outfits)
    if kind == "avatar" and data.get("avatar"):
        _avatar(db, data, status, result)
    elif kind == "garment_3d" and data.get("garment"):
        _garment(db, job_id, data, status, result, error_code)
    for ref in job_input.asset_refs:
        private_files.remove(ref)
