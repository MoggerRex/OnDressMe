"""Agente de respaldo: la puerta por la que otra computadora (con el mismo WORKER_TOKEN) lee o reescribe la base de esta.

Corre en la central y en el worker de respaldo (los dos tienen MySQL en Docker + almacenamiento/):

    .\\.venv\\Scripts\\python -m respaldo.servidor

    GET  /backup/health   -> quién es y si hay otra operación en curso
    GET  /backup/export   -> descarga la copia completa (.tar) de esta computadora
    POST /backup/import   -> recibe una copia (.tar) y REESCRIBE la base y almacenamiento/ de esta computadora
"""
import hmac
import tempfile
import threading
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from api.config import MYSQL_CONTAINER, STORAGE, WORKER_TOKEN
from respaldo.snapshot import SnapshotError, export_snapshot, import_snapshot

app = FastAPI(title="OnDressMe · agente de respaldo")
_busy = threading.Lock()


def _token(x_worker_token: str = Header(default="")) -> None:
    if not WORKER_TOKEN or not hmac.compare_digest(x_worker_token, WORKER_TOKEN):
        raise HTTPException(status_code=401, detail="Invalid or missing token.")


@app.get("/backup/health", dependencies=[Depends(_token)])
def health() -> dict:
    import socket
    return {"status": "ok", "host": socket.gethostname(), "mysql": MYSQL_CONTAINER, "storage": str(STORAGE),
            "busy": _busy.locked()}


@app.get("/backup/export", dependencies=[Depends(_token)])
async def export() -> FileResponse:
    if not _busy.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another backup operation is running.")
    handle = tempfile.NamedTemporaryFile(suffix=".tar", delete=False)
    handle.close()
    path = Path(handle.name)
    try:
        await run_in_threadpool(export_snapshot, path)
    except SnapshotError as error:
        path.unlink(missing_ok=True)
        _busy.release()
        raise HTTPException(status_code=500, detail=str(error)) from error

    def done() -> None:
        path.unlink(missing_ok=True)
        _busy.release()

    return FileResponse(path, media_type="application/x-tar", filename="ondressme.tar", background=BackgroundTask(done))


@app.post("/backup/import", dependencies=[Depends(_token)])
async def import_(request: Request) -> dict:
    if not _busy.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another backup operation is running.")
    handle = tempfile.NamedTemporaryFile(suffix=".tar", delete=False)
    path = Path(handle.name)
    try:
        with handle:
            async for chunk in request.stream():
                handle.write(chunk)
        return await run_in_threadpool(import_snapshot, path)
    except SnapshotError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    finally:
        path.unlink(missing_ok=True)
        _busy.release()
