"""Límite de inicios de sesión fallidos por correo: frena a quien intenta adivinar una contraseña.

Por correo y no por IP: detrás del proxy de Vite y del túnel de Cloudflare todas las peticiones
llegan desde la misma IP, y un límite por IP bloquearía a todos los usuarios a la vez.
Se cuenta el correo escrito, exista o no, para no revelar qué cuentas existen.

En memoria: se reinicia al reiniciar la API y supone un solo proceso (uvicorn sin --workers).
Con varios procesos habría que guardarlo en Redis.
"""

import time
from collections import deque
from threading import Lock

from app.core.config import settings


class LoginLimiter:
    def __init__(self, clock=time.monotonic) -> None:
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = Lock()

    def _window(self) -> float:
        return settings.login_window_minutes * 60

    def _recent(self, email: str) -> deque[float]:
        """Fallos dentro de la ventana; los más viejos se descartan."""
        failures = self._failures.get(email, deque())
        cutoff = self._clock() - self._window()
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            self._failures.pop(email, None)
        return failures

    def retry_after(self, email: str) -> int:
        """Segundos que faltan para poder intentar de nuevo; 0 si no está bloqueado."""
        with self._lock:
            failures = self._recent(email)
            if len(failures) < settings.login_max_failures:
                return 0
            return max(1, int(failures[0] + self._window() - self._clock()) + 1)

    def record_failure(self, email: str) -> None:
        with self._lock:
            self._recent(email)
            self._failures.setdefault(email, deque()).append(self._clock())

    def reset(self, email: str) -> None:
        with self._lock:
            self._failures.pop(email, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


limiter = LoginLimiter()
# Solicitudes de "olvidé mi contraseña": cada solicitud cuenta, para no llenar el buzón de alguien.
reset_limiter = LoginLimiter()
