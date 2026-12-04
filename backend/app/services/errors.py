"""Error de negocio que la API convierte en una respuesta HTTP (ver el manejador en app/main.py).

Los servicios lanzan ApiError(404, "Garment not found") sin saber nada de FastAPI; get_session()
deshace la transacción, y el manejador responde {"detail": mensaje} con ese código.
"""


class ApiError(Exception):
    def __init__(self, status: int, message: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.headers = headers
