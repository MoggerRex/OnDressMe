"""Reparto de trabajos entre workers: elegir a quién mandar, reintentar y recordar dónde vive cada maniquí.

Es lógica pura (sin red ni base de datos) para poder probarla: `coordinator.py` le pasa la función que
de verdad habla con el worker.

Reglas:
  * Se elige entre los workers vivos y activos el de menor carga (trabajos en curso / trabajos que acepta).
    Si empatan, el que menos trabajos lleva y, después, el que lleva más tiempo sin recibir uno.
  * Si ninguno está vivo, trabaja esta misma computadora (el servidor 3D local) si está configurado.
  * Si un worker falla (no contesta, se corta, 502/503/504), se marca caído y el trabajo se reintenta en otro.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

LOCAL = "local"


class WorkerUnavailable(Exception):
    """El worker no pudo hacer el trabajo por causas ajenas a la petición: se reintenta en otro."""

    def __init__(self, reason: str, *, offline: bool = True, response: Any = None):
        super().__init__(reason)
        self.reason = reason
        self.offline = offline  # True: no contesta (se marca caído). False: contestó con un error pasajero.
        self.response = response


class NoWorkerAvailable(Exception):
    """Ya no queda a quién mandarle el trabajo."""

    def __init__(self, last: WorkerUnavailable | None = None):
        super().__init__(last.reason if last else "no hay workers disponibles")
        self.last = last


@dataclass
class Target:
    key: str  # "w<id>" para un worker, "local" para el servidor 3D de la central
    url: str
    token: str | None = None
    label: str = ""
    online: bool = False
    reported_active: int = 0  # trabajos en curso que el propio worker reporta
    max_jobs: int = 1
    inflight: int = 0  # trabajos que la central le tiene mandados ahora mismo
    last_used: int = 0
    error: str = ""
    gpu: str = ""

    @property
    def kind(self) -> str:
        return "local" if self.key == LOCAL else "worker"

    @property
    def load(self) -> float:
        return max(self.inflight, self.reported_active) / max(self.max_jobs, 1)


@dataclass
class _AvatarInfo:
    key: str  # en qué target vive el cuerpo
    state: bytes | None = None  # NPZ del cuerpo (/avatar/{id}/state), para reconstruirlo en otro worker
    shape: str | None = None  # medidas (JSON) con que se esculpió


class Registry:
    MAX_AVATARS = 24

    def __init__(self) -> None:
        self.targets: dict[str, Target] = {}
        self._avatars: OrderedDict[str, _AvatarInfo] = OrderedDict()
        self._clock = 0

    # ---- targets ----
    def set_local(self, url: str | None) -> None:
        if not url:
            self.targets.pop(LOCAL, None)
        elif LOCAL not in self.targets:
            # Optimista hasta la primera comprobación: la central intenta con su servidor 3D.
            self.targets[LOCAL] = Target(LOCAL, url, None, "This computer", online=True)
        else:
            self.targets[LOCAL].url = url

    def sync_workers(self, rows: list[dict]) -> None:
        """Deja los workers del registro igual a los de la base (activos), conservando su estado."""
        wanted = {f"w{row['id']}": row for row in rows if row.get("active", True)}
        for key in [k for k, t in self.targets.items() if t.kind == "worker" and k not in wanted]:
            del self.targets[key]
        for key, row in wanted.items():
            url = f"http://{row['host']}:{row['port']}"
            target = self.targets.get(key)
            if target is None:
                self.targets[key] = Target(key, url, row.get("token"), row.get("label") or row["host"])
            else:
                target.url, target.token = url, row.get("token")
                target.label = row.get("label") or row["host"]

    def update_health(self, key: str, *, online: bool, active: int = 0, max_jobs: int = 1,
                      error: str = "", gpu: str = "") -> None:
        target = self.targets.get(key)
        if target is None:
            return
        target.online = online
        target.error = "" if online else error
        if online:
            target.reported_active, target.max_jobs, target.gpu = active, max(max_jobs, 1), gpu
        else:
            target.reported_active = 0

    def alive_workers(self) -> list[Target]:
        return [t for t in self.targets.values() if t.kind == "worker" and t.online]

    # ---- elección ----
    def choose(self, exclude: set[str] | frozenset[str] = frozenset(), prefer: str | None = None) -> Target | None:
        if prefer and prefer not in exclude:
            target = self.targets.get(prefer)
            if target is not None and target.online:
                return target
        workers = [t for t in self.alive_workers() if t.key not in exclude]
        if workers:
            return min(workers, key=lambda t: (t.load, t.inflight, t.last_used, t.key))
        local = self.targets.get(LOCAL)
        if local is not None and local.online and LOCAL not in exclude:
            return local
        return None

    async def run(self, send: Callable[[Target], Awaitable[Any]], *, prefer: str | None = None,
                  attempts: int = 3) -> Any:
        """Manda el trabajo a un target; si falla por el worker, lo reintenta en otro distinto."""
        tried: set[str] = set()
        last: WorkerUnavailable | None = None
        for _ in range(attempts):
            target = self.choose(tried, prefer if not tried else None)
            if target is None:
                break
            tried.add(target.key)
            self._clock += 1
            target.last_used = self._clock
            target.inflight += 1
            try:
                return await send(target)
            except WorkerUnavailable as failure:
                last = failure
                if failure.offline:
                    self.update_health(target.key, online=False, error=failure.reason)
            finally:
                target.inflight -= 1
        raise NoWorkerAvailable(last)

    # ---- dónde vive cada maniquí ----
    def remember_avatar(self, avatar_id: str, key: str, shape: str | None = None) -> None:
        info = self._avatars.pop(avatar_id, None)
        if info is None:
            info = _AvatarInfo(key)
        info.key = key
        if shape is not None:
            info.shape = shape
        self._avatars[avatar_id] = info
        while len(self._avatars) > self.MAX_AVATARS:
            self._avatars.popitem(last=False)

    def set_avatar_state(self, avatar_id: str, state: bytes) -> None:
        if avatar_id in self._avatars:
            self._avatars[avatar_id].state = state

    def avatar_key(self, avatar_id: str | None) -> str | None:
        info = self._avatars.get(avatar_id or "")
        return info.key if info else None

    def avatar_state(self, avatar_id: str) -> tuple[bytes, str] | None:
        info = self._avatars.get(avatar_id)
        if info is None or info.state is None or info.shape is None:
            return None
        return info.state, info.shape

    # ---- para mostrar en la ventana de admin ----
    def snapshot(self) -> dict[str, dict]:
        return {
            key: {"inflight": t.inflight, "active": max(t.inflight, t.reported_active), "max": t.max_jobs}
            for key, t in self.targets.items()
        }
