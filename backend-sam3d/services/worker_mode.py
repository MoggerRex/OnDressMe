"""Modo worker del servidor 3D (ver docs/modo-central-workers.md).

ONDRESSME_MODE=local   (por defecto) el servidor se comporta exactamente como siempre.
ONDRESSME_MODE=worker  el servidor solo obedece a la central: toda petición debe traer el token
                       compartido (cabecera X-Worker-Token = WORKER_TOKEN) y debe escuchar solo en la IP de
                       Tailscale (o localhost) configurada: arranca con `python run_server.py`.

En ambos modos expone, para la central:
    GET /worker/health            -> {"status","mode","active","max","gpu","host"}  (carga actual)
    GET /worker/has-avatar/{id}   -> {"found": bool}  (¿este servidor aún tiene ese cuerpo en memoria?)

Solo usa la librería estándar y Starlette: se puede importar sin cargar el modelo.
"""
from __future__ import annotations

import hmac
import json
import os
import logging
import socket
import time
from pathlib import Path
from typing import Callable

HEALTH_PATH = "/worker/health"
log = logging.getLogger("uvicorn.error")  # sale en la terminal del servidor, con el formato de uvicorn


def load_env_file(path: Path | None = None) -> None:
    """Lee backend-sam3d/.env (KEY=valor) sin pisar variables que ya existan."""
    path = path or Path(__file__).resolve().parents[1] / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


class Settings:
    def __init__(self) -> None:
        self.mode = os.getenv("ONDRESSME_MODE", "local").strip().lower()
        if self.mode not in ("local", "worker"):
            raise RuntimeError("En el servidor 3D, ONDRESSME_MODE debe ser 'local' o 'worker'.")
        self.token = os.getenv("WORKER_TOKEN", "")
        self.max_jobs = max(int(os.getenv("WORKER_MAX_JOBS", "1")), 1)
        self.bind_ip = os.getenv("WORKER_BIND_IP", "127.0.0.1").strip()
        self.port = int(os.getenv("WORKER_PORT", "8000"))
        if self.mode == "worker":
            if not self.token:
                raise RuntimeError("Modo worker: falta WORKER_TOKEN en backend-sam3d/.env.")
            if self.bind_ip in ("0.0.0.0", "::", ""):
                raise RuntimeError("Modo worker: WORKER_BIND_IP debe ser la IP de Tailscale (o 127.0.0.1), no todas las interfaces.")


class WorkerGuard:
    """Middleware ASGI: valida el token (modo worker) y cuenta los trabajos en curso."""

    def __init__(self, app, settings: Settings, gpu_name: str, has_avatar: Callable[[str], bool]):
        self.app, self.settings, self.gpu_name, self.has_avatar = app, settings, gpu_name, has_avatar
        self.active = 0

    async def _json(self, send, status: int, body: dict) -> None:
        payload = json.dumps(body).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(payload)).encode())]})
        await send({"type": "http.response.body", "body": payload})

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if self.settings.mode == "worker":
            supplied = dict(scope["headers"]).get(b"x-worker-token", b"").decode("latin-1")
            if not hmac.compare_digest(supplied, self.settings.token):
                return await self._json(send, 401, {"detail": "Invalid or missing worker token."})
        path = scope["path"]
        if path == HEALTH_PATH:
            return await self._json(send, 200, {
                "status": "ok", "mode": self.settings.mode, "active": self.active,
                "max": self.settings.max_jobs, "gpu": self.gpu_name, "host": socket.gethostname(),
            })
        if path.startswith("/worker/has-avatar/"):
            return await self._json(send, 200, {"found": bool(self.has_avatar(path.rsplit("/", 1)[-1]))})
        self.active += 1
        started, status = time.monotonic(), "sin respuesta"
        label = f"{scope['method']} {path}"
        log.info("worker: llega %s (en curso: %d)", label, self.active)

        async def watch(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watch)
        except BaseException as error:
            log.error("worker: %s falló: %r", label, error)
            raise
        finally:
            self.active -= 1
            log.info("worker: termina %s -> %s en %.1fs (en curso: %d)", label, status, time.monotonic() - started, self.active)


def install(app, *, gpu_name: str, has_avatar: Callable[[str], bool]) -> Settings:
    load_env_file()
    settings = Settings()
    app.add_middleware(WorkerGuard, settings=settings, gpu_name=gpu_name, has_avatar=has_avatar)
    return settings
