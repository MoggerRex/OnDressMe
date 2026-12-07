"""Worker simulado: habla el mismo contrato que el servidor 3D en modo worker, sin GPU ni modelo.

Sirve para las pruebas y para probar la ventana de admin con "computadoras" locales en otros puertos:

    $env:FAKE_NAME="w1"; $env:WORKER_TOKEN="x"; .venv\\Scripts\\python -m uvicorn tests.fake_worker:app --port 18101

Usa el middleware REAL de backend-sam3d/services/worker_mode.py (token + carga).
Variables: FAKE_NAME, FAKE_DELAY (segundos que tarda cada trabajo), WORKER_TOKEN, WORKER_MAX_JOBS.
"""
import asyncio
import importlib.util
import json
import os
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

_spec = importlib.util.spec_from_file_location(
    "worker_mode", Path(__file__).resolve().parents[2] / "backend-sam3d" / "services" / "worker_mode.py")
worker_mode = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(worker_mode)

GLB = b"glTF" + b"\0" * 28


def make_app(name: str, delay: float = 0.0) -> FastAPI:
    app = FastAPI()
    avatars: dict[str, dict] = {}
    app.state.avatars = avatars
    app.state.name = name
    app.state.jobs = []
    app.state.fail = 0  # HTTP a devolver en los trabajos (503 = "Blender falló"); 0 = normal

    def glb(avatar_id: str, shape: str) -> Response:
        return Response(GLB, media_type="model/gltf-binary", headers={
            "X-Avatar-Id": avatar_id, "X-Body-Shape": shape, "X-Fake-Worker": name})

    async def work(label: str) -> None:
        app.state.jobs.append(label)
        if app.state.fail:
            raise HTTPException(status_code=app.state.fail, detail="simulated failure")
        await asyncio.sleep(delay)

    @app.post("/generate-3d")
    async def generate(image: UploadFile = File(...)):
        await work("generate-3d")
        avatar_id = uuid.uuid4().hex
        avatars[avatar_id] = {"shape": '{"chest": 1.0}'}
        return glb(avatar_id, avatars[avatar_id]["shape"])

    @app.get("/avatar/{avatar_id}/state")
    async def state(avatar_id: str):
        if avatar_id not in avatars:
            raise HTTPException(status_code=404, detail="gone")
        return Response(b"NPZ-" + avatar_id.encode(), media_type="application/octet-stream")

    @app.post("/restore-avatar")
    async def restore(state: UploadFile = File(...), shape: str = Form(...), avatar_id: str = Form(default="")):
        data = await state.read()
        avatar_id = avatar_id or uuid.uuid4().hex
        avatars[avatar_id] = {"shape": shape, "from": data.decode()}
        app.state.jobs.append("restore-avatar")
        return glb(avatar_id, shape)

    @app.post("/adjust-avatar")
    async def adjust(avatar_id: str = Form(...), shape: str = Form(...)):
        if avatar_id not in avatars:
            raise HTTPException(status_code=404, detail="Genera de nuevo el maniquí")
        await work("adjust-avatar")
        new_id = uuid.uuid4().hex
        avatars[new_id] = {"shape": shape}
        return glb(new_id, shape)

    @app.post("/wardrobe/{avatar_id}/create-from-photos")
    async def garment(avatar_id: str, front: UploadFile = File(...), back: UploadFile = File(...),
                      garment_type: str = Form(...)):
        if avatar_id not in avatars:
            raise HTTPException(status_code=404, detail="Genera el maniquí de nuevo.")
        await work("create-from-photos")
        return Response(json.dumps({"worker": name, "type": garment_type}), media_type="application/json")

    @app.get("/test/jobs")
    async def jobs():
        return {"name": name, "jobs": app.state.jobs}

    # El guardián real del servidor 3D: token + carga (se agrega al final para quedar por fuera).
    settings = worker_mode.Settings()
    app.add_middleware(worker_mode.WorkerGuard, settings=settings, gpu_name=f"Fake GPU {name}",
                       has_avatar=lambda avatar_id: avatar_id in avatars)
    app.state.settings = settings
    return app


app = make_app(os.getenv("FAKE_NAME", "fake"), float(os.getenv("FAKE_DELAY", "0")))
