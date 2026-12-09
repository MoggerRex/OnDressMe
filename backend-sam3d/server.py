import base64
import io
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import threading
import uuid
from collections import OrderedDict
import torch
import trimesh
import numpy as np
import cv2
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from PIL import Image
from starlette.concurrency import run_in_threadpool
from starlette.background import BackgroundTask

# Agregar el repositorio clonado al PATH de Python
repo_path = os.path.join(os.path.dirname(__file__), "sam-3d-body")
sys.path.append(repo_path)

from sam_3d_body import SAM3DBodyEstimator, load_sam_3d_body_hf
from sam_3d_body.metadata.mhr70 import mhr_names
from services.blender_simulator import GarmentSimulationError
from services.body_shape import (
    NEUTRAL,
    measure_factors,
    person_mask,
    sculpt,
)
from services.body_skeleton import BODY_LANDMARK_NAMES
from services.bust import shape_bust
from services.garment_pipeline import (
    GarmentPipelineError,
    MAX_GARMENT_MESH_BYTES,
    SUPPORTED_GARMENT_TYPES,
)
from services.patterns.editor import parse_edits
from services.patterns.segmenter import SegmentationError
from services.patterns.service import inspect_shirt
from services.garment_library import (
    GarmentLibraryError,
    body_fingerprint,
    delete_garment,
    get_garment,
    list_garments,
    process_or_reuse_garment,
    texture_garment,
)
from services import shoe_from_photo
from services.photo_texture import PhotoError
from services import worker_mode
from services.green_backdrop import on_green, white_thumbnail
from services.garment_from_photos import create_garment

app = FastAPI(title="OnDressMe 3D Generation Server")
logger = logging.getLogger(__name__)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://[::1]:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "X-Avatar-Id",
        "X-Body-Shape",
        "X-Body-Shape-Source",
        "X-Pipeline-Info",
        "X-Garment-Id",
        "X-Garment-Cached",
    ],
)

_MAX_CACHED_AVATARS = 3
_avatar_cache: OrderedDict[
    str, tuple[trimesh.Trimesh, dict[str, np.ndarray]]
] = OrderedDict()
_avatar_cache_lock = threading.Lock()
# Predicted (unsculpted) body of recent avatars, to re-shape them on request:
# id -> (vertices, faces, landmarks, skin colour)
_avatar_bases: OrderedDict[str, tuple] = OrderedDict()
_MAX_AVATAR_BASES = 12


def _remember_avatar(
    vertices: np.ndarray,
    faces: np.ndarray,
    landmarks: dict[str, np.ndarray],
    avatar_id: str | None = None,
) -> str:
    avatar_id = avatar_id or uuid.uuid4().hex
    body_mesh = trimesh.Trimesh(
        vertices=vertices.copy(),
        faces=faces.copy(),
        process=False,
    )
    body_landmarks = {
        name: np.asarray(point, dtype=np.float64).copy()
        for name, point in landmarks.items()
    }
    with _avatar_cache_lock:
        _avatar_cache[avatar_id] = (body_mesh, body_landmarks)
        while len(_avatar_cache) > _MAX_CACHED_AVATARS:
            _avatar_cache.popitem(last=False)
    return avatar_id


def _cached_avatar(avatar_id: str):
    with _avatar_cache_lock:
        cached_avatar = _avatar_cache.get(avatar_id)
        if cached_avatar is None:
            return None, None
        body_mesh = cached_avatar[0].copy()
        body_landmarks = {
            name: point.copy()
            for name, point in cached_avatar[1].items()
        }
    return body_mesh, body_landmarks


if not torch.cuda.is_available():
    raise RuntimeError("SAM 3D Body requiere una GPU CUDA disponible.")

print("Cargando el modelo SAM 3D Body desde Hugging Face...")
try:
    network, model_cfg = load_sam_3d_body_hf(
        "facebook/sam-3d-body-vith",
        device="cuda",
    )
    estimator = SAM3DBodyEstimator(
        sam_3d_body_model=network,
        model_cfg=model_cfg,
    )
    print("¡Modelo SAM 3D Body cargado exitosamente en VRAM!")
except Exception as e:
    logger.exception("Error al cargar el modelo SAM 3D Body.")
    raise RuntimeError("No se pudo inicializar SAM 3D Body.") from e


def estimate_skin_color(image: np.ndarray) -> np.ndarray:
    height, width, _ = image.shape
    face_region = image[
        int(height * 0.18):int(height * 0.30),
        int(width * 0.40):int(width * 0.60),
    ]

    hsv = cv2.cvtColor(face_region, cv2.COLOR_RGB2HSV)
    ycrcb = cv2.cvtColor(face_region, cv2.COLOR_RGB2YCrCb)
    hue, saturation, value = cv2.split(hsv)
    _, cr, cb = cv2.split(ycrcb)
    skin_mask = (
        ((hue <= 25) | (hue >= 170))
        & (saturation >= 30)
        & (value >= 40)
        & (cr >= 133)
        & (cr <= 173)
        & (cb >= 77)
        & (cb <= 127)
    )
    skin_pixels = face_region[skin_mask]

    if len(skin_pixels) == 0:
        logger.warning("No se pudo estimar el tono de piel; se usará un tono neutro.")
        return np.array([180, 130, 110], dtype=np.uint8)

    return np.median(skin_pixels, axis=0).astype(np.uint8)


def orient_body_vertices(vertices: np.ndarray) -> np.ndarray:
    oriented_vertices = np.asarray(vertices, dtype=np.float64).copy()
    if (
        oriented_vertices.ndim != 2
        or oriented_vertices.shape[1] != 3
        or len(oriented_vertices) == 0
        or not np.isfinite(oriented_vertices).all()
    ):
        raise ValueError("SAM 3D Body devolvió vértices inválidos.")

    oriented_vertices[:, 1:] *= -1
    bounds = np.vstack(
        (oriented_vertices.min(axis=0), oriented_vertices.max(axis=0))
    )
    center = bounds.mean(axis=0)
    oriented_vertices[:, 0] -= center[0]
    oriented_vertices[:, 1] -= bounds[0, 1]
    oriented_vertices[:, 2] -= center[2]
    return oriented_vertices


def orient_body_keypoints(
    keypoints: np.ndarray,
    raw_body_vertices: np.ndarray,
) -> np.ndarray:
    oriented_keypoints = np.asarray(keypoints, dtype=np.float64).copy()
    raw_vertices = np.asarray(raw_body_vertices, dtype=np.float64)
    if (
        oriented_keypoints.ndim != 2
        or oriented_keypoints.shape[1] != 3
        or not np.isfinite(oriented_keypoints).all()
    ):
        raise ValueError("SAM 3D Body devolvió puntos articulares inválidos.")

    raw_vertices = raw_vertices.copy()
    raw_vertices[:, 1:] *= -1
    bounds = np.vstack((raw_vertices.min(axis=0), raw_vertices.max(axis=0)))
    center = bounds.mean(axis=0)
    oriented_keypoints[:, 1:] *= -1
    oriented_keypoints[:, 0] -= center[0]
    oriented_keypoints[:, 1] -= bounds[0, 1]
    oriented_keypoints[:, 2] -= center[2]
    return oriented_keypoints


def _estimate_body_shape(output, faces, image_rgb):
    """Factors that make the predicted body follow the photo, and where they came from."""
    try:
        mask = person_mask(image_rgb)
        if mask is None:
            return dict(NEUTRAL), "sin-segmentacion"
        translation = np.asarray(output["pred_cam_t"], dtype=np.float64)
        keypoints = np.asarray(output["pred_keypoints_3d"], dtype=np.float64) + translation
        factors = measure_factors(
            np.asarray(output["pred_vertices"], dtype=np.float64) + translation,
            np.asarray(faces),
            {name: keypoints[mhr_names.index(name)] for name in BODY_LANDMARK_NAMES},
            float(output["focal_length"]),
            mask,
            image_rgb,
        )
        return factors, "foto"
    except Exception:
        # A body with the predicted shape is better than no body.
        logger.exception("No se pudo medir la complexión en la foto.")
        return dict(NEUTRAL), "error"


def _avatar_response(base, factors, source: str, avatar_id: str | None = None) -> FileResponse:
    """Sculpt a predicted body, register it as a new avatar and return its GLB."""
    base_vertices, faces, base_landmarks, skin_color = base
    vertices = sculpt(base_vertices, np.asarray(faces), base_landmarks, factors)
    # The bust has its own logic and refines the chest, so faces change too.
    vertices, faces = shape_bust(
        vertices, np.asarray(faces), base_landmarks, factors.get("bust", 0.0) / 100.0
    )
    floor = np.array([0.0, vertices[:, 1].min(), 0.0])
    vertices = vertices - floor
    landmarks = {name: point - floor for name, point in base_landmarks.items()}

    vertex_colors = np.empty((len(vertices), 4), dtype=np.uint8)
    vertex_colors[:, :3] = skin_color
    vertex_colors[:, 3] = 255
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    mesh.visual.vertex_colors = vertex_colors
    avatar_id = _remember_avatar(vertices, faces, landmarks, avatar_id)
    with _avatar_cache_lock:
        _avatar_bases[avatar_id] = base
        while len(_avatar_bases) > _MAX_AVATAR_BASES:
            _avatar_bases.popitem(last=False)

    output_dir = tempfile.mkdtemp(prefix="sam3d-body-")
    output_path = os.path.join(output_dir, "avatar_output.glb")
    mesh.export(output_path, include_normals=True)
    return FileResponse(
        output_path,
        media_type="model/gltf-binary",
        filename="avatar_output.glb",
        headers={
            "X-Avatar-Id": avatar_id,
            "X-Body-Shape": json.dumps(factors),
            "X-Body-Shape-Source": source,
        },
        background=BackgroundTask(shutil.rmtree, output_dir),
    )


_MAX_STATE_BYTES = 20 * 1024 * 1024


@app.get("/avatar/{avatar_id}/state")
async def avatar_state(avatar_id: str):
    """The predicted body behind an avatar (.npz), for the device to keep and restore later."""
    with _avatar_cache_lock:
        base = _avatar_bases.get(avatar_id)
    if base is None:
        raise HTTPException(status_code=404, detail="El backend ya no conserva ese cuerpo.")
    vertices, faces, landmarks, skin = base
    buffer = io.BytesIO()
    np.savez_compressed(
        buffer, vertices=np.asarray(vertices), faces=np.asarray(faces), skin=np.asarray(skin),
        landmark_names=np.array(list(landmarks)), landmarks=np.array([landmarks[n] for n in landmarks]),
    )
    return Response(buffer.getvalue(), media_type="application/octet-stream")


@app.post("/restore-avatar")
async def restore_avatar(
    state: UploadFile = File(...),
    shape: str = Form(...),
    avatar_id: str = Form(default=""),
):
    """Register again a body the device kept (after the backend restarted). Same body, same wardrobe.

    `avatar_id` (optional): the central computer rebuilds a body on another worker keeping its id.
    """
    if avatar_id and not re.fullmatch(r"[0-9a-f]{32}", avatar_id):
        raise HTTPException(status_code=422, detail="avatar_id no válido.")
    data = await state.read(_MAX_STATE_BYTES + 1)
    try:
        if len(data) > _MAX_STATE_BYTES:
            raise ValueError("El estado del maniquí es demasiado grande.")
        with np.load(io.BytesIO(data), allow_pickle=False) as saved:
            vertices, faces = saved["vertices"], saved["faces"]
            names, points = saved["landmark_names"], saved["landmarks"]
            skin = saved["skin"]
        if vertices.ndim != 2 or vertices.shape[1] != 3 or faces.ndim != 2 or faces.shape[1] != 3 \
                or len(names) != len(points) or faces.max() >= len(vertices):
            raise ValueError("El estado del maniquí no es válido.")
        requested = json.loads(shape)
        factors = {**NEUTRAL, **{name: float(requested[name]) for name in NEUTRAL if name in requested}}
    except (ValueError, KeyError, TypeError, OSError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    base = (vertices, faces, {str(n): p for n, p in zip(names, points)}, skin)
    return await run_in_threadpool(_avatar_response, base, factors, "restaurado", avatar_id or None)


@app.post("/adjust-avatar")
async def adjust_avatar(avatar_id: str = Form(...), shape: str = Form(...)):
    """Re-shape an avatar by hand: {"chest": 1.1, "bust": 1.3, ...}."""
    try:
        requested = json.loads(shape)
        if not isinstance(requested, dict) or any(
            name not in NEUTRAL or isinstance(value, bool) or not isinstance(value, (int, float))
            for name, value in requested.items()
        ):
            raise ValueError("Complexión no válida.")
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    with _avatar_cache_lock:
        base = _avatar_bases.get(avatar_id)
    if base is None:
        raise HTTPException(
            status_code=404,
            detail="Genera de nuevo el maniquí: el backend ya no conserva ese cuerpo.",
        )
    factors = {**NEUTRAL, **{name: float(value) for name, value in requested.items()}}
    return await run_in_threadpool(_avatar_response, base, factors, "manual")


@app.post("/generate-3d")
async def generate_3d(image: UploadFile = File(...)):
    try:
        img_bytes = await image.read()
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")

        with torch.inference_mode():
            outputs = estimator.process_one_image(np.asarray(img))

        if not outputs:
            raise HTTPException(
                status_code=422,
                detail="SAM 3D Body no encontró una persona en la imagen.",
            )

        vertices = orient_body_vertices(outputs[0]["pred_vertices"])
        faces = estimator.faces
        keypoints = orient_body_keypoints(
            outputs[0]["pred_keypoints_3d"],
            outputs[0]["pred_vertices"],
        )
        body_landmarks = {
            name: keypoints[mhr_names.index(name)]
            for name in BODY_LANDMARK_NAMES
        }

        img_array = np.array(img)
        base = (vertices, faces, body_landmarks, estimate_skin_color(img_array))
        factors, source = await run_in_threadpool(
            _estimate_body_shape, outputs[0], faces, img_array
        )
        return await run_in_threadpool(_avatar_response, base, factors, source)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error procesando la imagen.")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate-garment")
async def generate_garment(
    garment_mesh: UploadFile | None = File(default=None),
    avatar_id: str = Form(...),
    garment_type: str = Form(default="tshirt"),
    fit: str = Form(default="regular"),
    edits: str = Form(default=""),
    image: UploadFile | None = File(default=None),
):
    try:
        shoes_photo = None
        if image is not None and garment_type.strip().lower() == "shoes":
            shoes_photo = image  # la foto de un zapato se convierte en malla 3D con SF3D
        elif image is not None:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Una foto no proporciona la geometría necesaria para simular tela. "
                    "Sube una malla GLB/OBJ ya reconstruida; Garment3DGen requiere "
                    "una malla base y una malla objetivo, normalmente generada con InstantMesh."
                ),
            )
        if garment_mesh is None and shoes_photo is None:
            raise HTTPException(
                status_code=422,
                detail="Falta la malla 3D de la prenda (archivo GLB u OBJ).",
            )

        garment_type = garment_type.strip().lower()
        if garment_type not in SUPPORTED_GARMENT_TYPES:
            raise HTTPException(
                status_code=422,
                detail="Tipo de prenda no admitido. Usa 'tshirt', 'tank', 'longsleeve', 'pants', 'shorts' o 'shoes'.",
            )

        try:
            piece_edits = parse_edits(json.loads(edits)) if edits.strip() else {}
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

        body_mesh, body_landmarks = _cached_avatar(avatar_id)
        if body_mesh is None or body_landmarks is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    "No se encontró ese cuerpo SAM 3D. Genera el maniquí de nuevo "
                    "si reiniciaste el backend o creaste otro cuerpo."
                ),
            )

        upload = shoes_photo or garment_mesh
        mesh_bytes = await upload.read(MAX_GARMENT_MESH_BYTES + 1)
        if len(mesh_bytes) > MAX_GARMENT_MESH_BYTES:
            raise HTTPException(
                status_code=413,
                detail="La malla de prenda supera el límite de 64 MB.",
            )
        filename = upload.filename or ""
        if garment_type == "shoes" and shoe_from_photo.looks_like_photo(mesh_bytes):
            # Foto de un zapato -> Stable Fast 3D (proceso aparte, bajo demanda) -> GLB de un zapato.
            mesh_bytes = await run_in_threadpool(shoe_from_photo.shoe_glb_from_photo, mesh_bytes)
            filename = "zapato_desde_foto.glb"
        elif shoes_photo is not None:
            raise HTTPException(status_code=422, detail="La foto del zapato no es una imagen válida.")

        result = await run_in_threadpool(
            process_or_reuse_garment,
            body_mesh,
            body_landmarks,
            mesh_bytes,
            filename,
            garment_type,
            fit.strip().lower(),
            piece_edits or None,
        )

        return FileResponse(
            result.file_path,
            media_type="model/gltf-binary",
            filename=result.item["download_filename"],
            headers={
                "X-Pipeline-Info": result.pipeline_info,
                "X-Garment-Id": result.item["id"],
                "X-Garment-Cached": str(result.cached).lower(),
            },
        )
    except HTTPException:
        raise
    except GarmentPipelineError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except GarmentSimulationError as error:
        logger.exception("No se pudo completar la simulación de la prenda.")
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GarmentLibraryError as error:
        logger.exception("No se pudo guardar o reutilizar la prenda.")
        raise HTTPException(status_code=500, detail=str(error)) from error
    except Exception as error:
        logger.exception("Error procesando la prenda.")
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.post("/garment-patterns")
async def garment_patterns(
    garment_mesh: UploadFile = File(...),
    avatar_id: str = Form(default=""),
    garment_type: str = Form(default="tshirt"),
    fit: str = Form(default="regular"),
):
    """Segmentation, 2D patterns and body measurements of an uploaded shirt."""
    mesh_bytes = await garment_mesh.read(MAX_GARMENT_MESH_BYTES + 1)
    if len(mesh_bytes) > MAX_GARMENT_MESH_BYTES:
        raise HTTPException(status_code=413, detail="La malla de prenda supera el límite de 64 MB.")
    body_mesh, body_landmarks = _cached_avatar(avatar_id) if avatar_id else (None, None)
    try:
        return await run_in_threadpool(
            inspect_shirt,
            mesh_bytes,
            garment_mesh.filename or "",
            garment_type.strip().lower(),
            body_mesh,
            body_landmarks,
            fit.strip().lower(),
        )
    except GarmentPipelineError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("Error analizando la prenda.")
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.get("/wardrobe/{avatar_id}")
async def get_wardrobe(avatar_id: str):
    body_mesh, body_landmarks = _cached_avatar(avatar_id)
    if body_mesh is None or body_landmarks is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "No se encontró ese cuerpo SAM 3D. Genera el maniquí de nuevo "
                "si reiniciaste el backend o creaste otro cuerpo."
            ),
        )
    try:
        body_id = await run_in_threadpool(
            body_fingerprint,
            body_mesh,
            body_landmarks,
        )
        items = await run_in_threadpool(list_garments, body_id)
        return {"items": items}
    except GarmentLibraryError as error:
        logger.exception("No se pudo consultar la biblioteca local de prendas.")
        raise HTTPException(status_code=500, detail=str(error)) from error


_MAX_PHOTO_BYTES = 20 * 1024 * 1024


@app.post("/wardrobe/{avatar_id}/{item_id}/photos")
async def add_garment_photos(
    avatar_id: str,
    item_id: str,
    front: UploadFile = File(...),
    back: UploadFile = File(...),
):
    """Cut the front and back photos like the garment's pieces and texture it."""
    body_mesh, body_landmarks = _cached_avatar(avatar_id)
    if body_mesh is None or body_landmarks is None:
        raise HTTPException(status_code=404, detail="Genera el maniquí de nuevo.")
    photos = [await upload.read(_MAX_PHOTO_BYTES + 1) for upload in (front, back)]
    if any(len(photo) > _MAX_PHOTO_BYTES for photo in photos):
        raise HTTPException(status_code=413, detail="Cada foto debe pesar menos de 20 MB.")
    # The background is removed here (not on the phone): the garment on chroma green.
    photos = await run_in_threadpool(lambda: [on_green(photo) for photo in photos])
    try:
        body_id = await run_in_threadpool(body_fingerprint, body_mesh, body_landmarks)
        item, previews = await run_in_threadpool(texture_garment, body_id, item_id, *photos)
    except (PhotoError, SegmentationError, GarmentPipelineError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("No se pudieron aplicar las fotos a la prenda.")
        raise HTTPException(status_code=500, detail=str(error)) from error
    encoded = []
    for preview in previews:
        buffer = io.BytesIO()
        Image.fromarray(preview).save(buffer, "JPEG", quality=85)
        encoded.append(base64.b64encode(buffer.getvalue()).decode("ascii"))
    return {"item": item, "previews": encoded}


def _jpeg_base64(image) -> str:
    buffer = io.BytesIO()
    Image.fromarray(image).save(buffer, "JPEG", quality=85)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


@app.post("/wardrobe/{avatar_id}/create-from-photos")
async def create_from_photos(
    avatar_id: str,
    front: UploadFile = File(...),
    back: UploadFile = File(...),
    garment_type: str = Form(...),
    size: str = Form(default="M"),
    fit: str = Form(default="regular"),
    open_front: bool = Form(default=True),
    under_id: str = Form(default=""),
):
    """A new garment made from its front and back photos (no 3D model needed).

    `open_front` and `under_id` only matter for jackets: worn open or zipped,
    over the garment of the wardrobe with that id.
    """
    body_mesh, body_landmarks = _cached_avatar(avatar_id)
    if body_mesh is None or body_landmarks is None:
        raise HTTPException(status_code=404, detail="Genera el maniquí de nuevo.")
    photos = [await upload.read(_MAX_PHOTO_BYTES + 1) for upload in (front, back)]
    if any(len(photo) > _MAX_PHOTO_BYTES for photo in photos):
        raise HTTPException(status_code=413, detail="Cada foto debe pesar menos de 20 MB.")
    # The background is removed here (not on the phone): the garment on chroma green.
    photos = await run_in_threadpool(lambda: [on_green(photo) for photo in photos])
    try:
        body_id = await run_in_threadpool(body_fingerprint, body_mesh, body_landmarks)
        result = await run_in_threadpool(
            create_garment, body_mesh, body_landmarks, body_id, *photos,
            garment_type.strip().lower(), size.strip().upper(), fit.strip().lower(),
            open_front, under_id.strip() or None,
        )
    except (PhotoError, SegmentationError, GarmentPipelineError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except GarmentSimulationError as error:
        logger.exception("No se pudo simular la prenda creada.")
        raise HTTPException(status_code=503, detail=str(error)) from error
    except Exception as error:
        logger.exception("No se pudo crear la prenda desde las fotos.")
        raise HTTPException(status_code=500, detail=str(error)) from error
    result["previews"] = [_jpeg_base64(preview) for preview in result["previews"]]
    return result


@app.post("/garment-thumbnail")
async def garment_thumbnail(image: UploadFile = File(...), garment_type: str = Form(default="")):
    """Miniatura del clóset: la prenda recortada de su foto sobre fondo blanco (JPEG).

    Solo es diseño: nada de la creación 3D la usa. 204 si no se pudo recortar (el cliente
    deja entonces la foto tal cual).
    """
    contents = await image.read(_MAX_PHOTO_BYTES + 1)
    if len(contents) > _MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="La foto debe pesar menos de 20 MB.")
    shoes = garment_type.strip().lower() == "shoes"
    jpeg = await run_in_threadpool(white_thumbnail, contents, shoes)
    if jpeg is None:
        return Response(status_code=204)
    return Response(jpeg, media_type="image/jpeg")


@app.delete("/wardrobe/{avatar_id}/{item_id}")
async def delete_wardrobe_item(avatar_id: str, item_id: str):
    """Borra la prenda y lo que se usó para hacerla (su caché): al subirla otra vez se hace desde cero."""
    body_mesh, body_landmarks = _cached_avatar(avatar_id)
    if body_mesh is None or body_landmarks is None:
        raise HTTPException(status_code=404, detail="Genera el maniquí de nuevo.")
    try:
        body_id = await run_in_threadpool(body_fingerprint, body_mesh, body_landmarks)
        removed = await run_in_threadpool(delete_garment, body_id, item_id)
    except GarmentLibraryError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"deleted": removed}


@app.get("/wardrobe/{avatar_id}/{item_id}/model")
async def get_wardrobe_model(avatar_id: str, item_id: str):
    body_mesh, body_landmarks = _cached_avatar(avatar_id)
    if body_mesh is None or body_landmarks is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "No se encontró ese cuerpo SAM 3D. Genera el maniquí de nuevo "
                "si reiniciaste el backend o creaste otro cuerpo."
            ),
        )
    try:
        body_id = await run_in_threadpool(
            body_fingerprint,
            body_mesh,
            body_landmarks,
        )
        garment = await run_in_threadpool(get_garment, body_id, item_id)
        if garment is None:
            raise HTTPException(
                status_code=404,
                detail="La prenda no pertenece a la biblioteca de este maniquí.",
            )
        item, file_path = garment
        return FileResponse(
            file_path,
            media_type="model/gltf-binary",
            filename=item["download_filename"],
        )
    except HTTPException:
        raise
    except GarmentLibraryError as error:
        logger.exception("No se pudo cargar la prenda de la biblioteca.")
        raise HTTPException(status_code=500, detail=str(error)) from error


# Modo worker (ver docs/modo-central-workers.md): token de la central, carga y ¿tienes este cuerpo?
# En modo local (por defecto) no cambia nada salvo agregar /worker/health y /worker/has-avatar/{id}.
worker_mode.install(
    app,
    gpu_name=torch.cuda.get_device_name(0),
    has_avatar=lambda avatar_id: _cached_avatar(avatar_id)[0] is not None,
)
