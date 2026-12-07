"""Coordinador (modo central): recibe lo que la página manda a /sam3d y lo reparte entre los workers.

La página sigue hablando con "el servidor 3D" como siempre; en modo central el proxy de Vite manda
/sam3d a /coordinator de esta API, y aquí se decide qué computadora hace el trabajo.

El cuerpo 3D (avatar_id) vive en memoria del worker que lo generó. Para que un trabajo de ropa pueda
caer en otro worker, la central guarda en cuanto se genera el "estado" del cuerpo (el NPZ de
/avatar/{id}/state) y, si el worker original cae, lo reconstruye en otro con /restore-avatar usando el
mismo avatar_id. Si no tiene el estado, responde 404 y la página restaura el maniquí por su cuenta.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Awaitable, Callable

import httpx
from fastapi import APIRouter, HTTPException, Request, Response

from api.dispatch import LOCAL, NoWorkerAvailable, Registry, Target, WorkerUnavailable

log = logging.getLogger("uvicorn.error")  # sale en la terminal de la API

TOKEN_HEADER = "X-Worker-Token"
# Los que crean un maniquí nuevo y devuelven X-Avatar-Id.
AVATAR_CREATORS = {"/generate-3d", "/restore-avatar", "/adjust-avatar"}
# Los que reciben avatar_id como campo del formulario.
AVATAR_FORM_ROUTES = {"/adjust-avatar", "/generate-garment", "/garment-patterns"}
_PATH_AVATAR = re.compile(r"^/(?:wardrobe|avatar)/([0-9a-f]{32})(?:/|$)")
# Cabeceras de la respuesta del worker que la página necesita.
_PASS_HEADERS = ("content-type", "content-disposition")


@dataclass
class Result:
    status: int
    headers: dict[str, str]
    content: bytes


class AvatarLost(Exception):
    """El cuerpo 3D no existe en ningún worker vivo y la central no tiene cómo reconstruirlo."""


def _result(response: httpx.Response) -> Result:
    headers = {k: v for k, v in response.headers.items()
               if k.lower() in _PASS_HEADERS or k.lower().startswith("x-")}
    return Result(response.status_code, headers, response.content)


class Coordinator:
    def __init__(self, registry: Registry, client: httpx.AsyncClient, *, job_timeout: float = 900.0):
        self.registry = registry
        self.client = client
        self.job_timeout = job_timeout
        self._background: set[asyncio.Task] = set()

    # ---------- comunicación con un worker ----------
    def _headers(self, target: Target, content_type: str | None = None) -> dict[str, str]:
        headers = {}
        if target.token:
            headers[TOKEN_HEADER] = target.token
        if content_type:
            headers["content-type"] = content_type
        return headers

    async def _call(self, target: Target, method: str, path: str, *, query: str = "",
                    content_type: str | None = None, body: bytes | None = None,
                    data: dict | None = None, files: dict | None = None, timeout: float | None = None) -> Result:
        url = f"{target.url}{path}" + (f"?{query}" if query else "")
        try:
            response = await self.client.request(
                method, url, headers=self._headers(target, content_type if body is not None else None),
                content=body, data=data, files=files,
                timeout=httpx.Timeout(timeout or self.job_timeout, connect=5.0),
            )
        except httpx.HTTPError as error:
            log.warning("central: %s %s a %s falló: %r", method, path, target.key, error)
            raise WorkerUnavailable(f"{type(error).__name__}: {error}"[:200]) from error
        if response.status_code in (401, 403) and target.kind == "worker":
            raise WorkerUnavailable("The worker rejected the shared token.")
        if response.status_code in (502, 503, 504):
            raise WorkerUnavailable(f"HTTP {response.status_code}", offline=False, response=_result(response))
        return _result(response)

    # ---------- maniquíes ----------
    async def _has_avatar(self, target: Target, avatar_id: str) -> bool:
        try:
            result = await self._call(target, "GET", f"/worker/has-avatar/{avatar_id}", timeout=10)
        except WorkerUnavailable:
            return False
        return result.status == 200 and json.loads(result.content or b"{}").get("found") is True

    async def _restore(self, target: Target, avatar_id: str) -> None:
        saved = self.registry.avatar_state(avatar_id)
        if saved is None:
            raise AvatarLost()
        state, shape = saved
        result = await self._call(target, "POST", "/restore-avatar", data={"shape": shape, "avatar_id": avatar_id},
                                  files={"state": ("cuerpo.npz", state, "application/octet-stream")})
        if result.status != 200 or result.headers.get("x-avatar-id") != avatar_id:
            raise AvatarLost()  # el worker no pudo (o es una versión sin avatar_id): que la página lo restaure
        self.registry.remember_avatar(avatar_id, target.key)

    async def _locate(self, avatar_id: str) -> None:
        """Tras reiniciar la central se pierde el mapa: pregunta a los targets vivos quién tiene el cuerpo."""
        for target in [*self.registry.alive_workers(), *([t] if (t := self.registry.targets.get(LOCAL)) else [])]:
            if target.online and await self._has_avatar(target, avatar_id):
                self.registry.remember_avatar(avatar_id, target.key)
                return

    async def _save_state(self, target: Target, avatar_id: str) -> None:
        try:
            result = await self._call(target, "GET", f"/avatar/{avatar_id}/state", timeout=30)
        except WorkerUnavailable:
            return
        if result.status == 200:
            self.registry.set_avatar_state(avatar_id, result.content)

    def _spawn(self, coroutine: Awaitable) -> None:
        task = asyncio.ensure_future(coroutine)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    # ---------- reparto ----------
    async def forward(self, method: str, path: str, query: str, content_type: str | None,
                      body: bytes, avatar_id: str | None) -> Result:
        registry = self.registry
        if avatar_id and registry.avatar_key(avatar_id) is None:
            await self._locate(avatar_id)

        started = time.monotonic()

        async def send(target: Target) -> Result:
            log.info("central: %s %s -> %s (%s)", method, path, target.key, target.url)
            holder = registry.avatar_key(avatar_id) if avatar_id else None
            if avatar_id and holder is not None and holder != target.key:
                await self._restore(target, avatar_id)  # el worker original cayó: se reconstruye aquí
            result = await self._call(target, method, path, query=query, content_type=content_type, body=body or None)
            if result.status == 404 and avatar_id and registry.avatar_state(avatar_id) is not None \
                    and not await self._has_avatar(target, avatar_id):
                await self._restore(target, avatar_id)  # el worker se reinició y olvidó el cuerpo
                result = await self._call(target, method, path, query=query, content_type=content_type,
                                          body=body or None)
            new_id = result.headers.get("x-avatar-id")
            if path in AVATAR_CREATORS and result.status == 200 and new_id:
                registry.remember_avatar(new_id, target.key, result.headers.get("x-body-shape"))
                self._spawn(self._save_state(target, new_id))  # para poder reconstruirlo si este worker cae
            return result

        try:
            result = await registry.run(send, prefer=registry.avatar_key(avatar_id) if avatar_id else None)
            log.info("central: %s %s listo: HTTP %s en %.1fs", method, path, result.status, time.monotonic() - started)
        except AvatarLost:
            log.warning("central: %s %s: el cuerpo se perdió (404 a la página)", method, path)
            raise HTTPException(status_code=404, detail="Generate the mannequin again: the computer that held "
                                "that body is no longer connected.") from None
        except NoWorkerAvailable as error:
            log.warning("central: %s %s sin a quién mandarlo tras %.1fs: %s", method, path, time.monotonic() - started, error)
            if error.last is not None and error.last.response is not None:
                return error.last.response  # todos contestaron con un error pasajero: se muestra el último
            raise HTTPException(
                status_code=503,
                detail="No worker is connected and this computer has no 3D server available.",
            ) from None

        return result

    # ---------- comprobación de estado ----------
    async def check(self, target: Target) -> dict:
        """Pregunta a un target cuánta carga lleva. Actualiza el registro y devuelve lo que contestó."""
        try:
            response = await self.client.get(f"{target.url}/worker/health", headers=self._headers(target),
                                             timeout=httpx.Timeout(4.0, connect=3.0))
        except httpx.HTTPError as error:
            info = {"online": False, "error": f"{type(error).__name__}"}
        else:
            if response.status_code in (401, 403):
                info = {"online": False, "error": "The worker rejected the shared token."}
            elif response.status_code == 200:
                try:
                    body = response.json()
                except ValueError:
                    body = {}
                info = {"online": True, "active": int(body.get("active", 0)), "max": int(body.get("max", 1)),
                        "gpu": str(body.get("gpu") or "")}
            elif target.kind == "local":
                info = {"online": True}  # servidor 3D de una versión sin /worker/health: contesta, así que está vivo
            else:
                info = {"online": False, "error": f"HTTP {response.status_code}"}
        self.registry.update_health(target.key, online=info["online"], active=info.get("active", 0),
                                    max_jobs=info.get("max", 1), error=info.get("error", ""), gpu=info.get("gpu", ""))
        return info

    async def check_all(self) -> dict[str, dict]:
        targets = list(self.registry.targets.values())
        results = await asyncio.gather(*(self.check(t) for t in targets))
        return {t.key: r for t, r in zip(targets, results)}


def build_router() -> APIRouter:
    router = APIRouter(prefix="/coordinator", tags=["coordinador"])

    @router.api_route("/{path:path}", methods=["GET", "POST", "DELETE"])
    async def forward(path: str, request: Request) -> Response:
        path = "/" + path
        if path.startswith("/worker/"):
            raise HTTPException(status_code=404, detail="Not found.")  # lo interno de los workers no sale por aquí
        body = await request.body()
        avatar_id = None
        match = _PATH_AVATAR.match(path)
        if match:
            avatar_id = match.group(1)
        elif path in AVATAR_FORM_ROUTES and "multipart/form-data" in request.headers.get("content-type", ""):
            avatar_id = (await request.form()).get("avatar_id") or None
        coordinator: Coordinator = request.app.state.coordinator
        result = await coordinator.forward(
            request.method, path, request.url.query, request.headers.get("content-type"), body,
            str(avatar_id) if avatar_id else None,
        )
        return Response(result.content, status_code=result.status, headers=result.headers)

    return router


class Monitor:
    """Cada WORKER_CHECK_SECONDS lee la lista de workers de la base, los comprueba y anota el resultado."""

    def __init__(self, coordinator: Coordinator, load_rows: Callable[[], list[dict]],
                 save_health: Callable[[int, dict], None], interval: float):
        self.coordinator, self.load_rows, self.save_health, self.interval = coordinator, load_rows, save_health, interval
        self._task: asyncio.Task | None = None

    async def refresh(self) -> dict[str, dict]:
        rows = await asyncio.to_thread(self.load_rows)
        self.coordinator.registry.sync_workers(rows)
        results = await self.coordinator.check_all()
        for row in rows:
            info = results.get(f"w{row['id']}")
            if info is not None:
                await asyncio.to_thread(self.save_health, row["id"], info)
        return results

    async def _loop(self) -> None:
        while True:
            try:
                await self.refresh()
            except Exception:  # la base puede estar reiniciándose: se reintenta en el siguiente ciclo
                log.exception("No se pudo comprobar a los workers.")
            await asyncio.sleep(self.interval)

    def start(self) -> None:
        self._task = asyncio.ensure_future(self._loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
