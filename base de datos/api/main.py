"""API de datos de OnDressMe: cuentas, maniquí 3D, clóset, outfits, conexiones (amigos) y closet compartido (jam) de cada usuario.
En modo central (ONDRESSME_MODE=central) también aloja al coordinador que reparte los trabajos 3D a los workers.

Arranque (desde la carpeta "base de datos"):
    .venv\\Scripts\\python -m uvicorn api.main:app --host 127.0.0.1 --port 8002

El frontend la llama como /data/... (proxy de Vite): misma dirección que la página, así la
cookie de sesión funciona igual en la PC, en la red local y por el túnel de Cloudflare.
"""
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from sqlalchemy import text

from api import auth, avatar, friends, garments, jam, marketplace, outfits, profile, workers
from api.config import LOCAL_3D_URL, MODE, STORAGE, WORKER_CHECK_SECONDS, JOB_TIMEOUT_SECONDS
from api.coordinator import Coordinator, Monitor, build_router
from api.db import engine
from api.dispatch import Registry

log = logging.getLogger("ondressme")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        with engine.begin() as connection:
            log.warning(auth.seed_admin(connection))
    except Exception:
        log.exception("No se pudo crear la cuenta admin. ¿Aplicaste mysql/init/04-workers-admin.sql a la base?")
    registry = Registry()
    if MODE == "central":
        registry.set_local(LOCAL_3D_URL)
    client = httpx.AsyncClient()
    coordinator = Coordinator(registry, client, job_timeout=JOB_TIMEOUT_SECONDS)
    app.state.checker = coordinator  # para la comprobación manual desde la ventana de admin
    monitor = None
    if MODE == "central":
        app.state.coordinator = coordinator
        monitor = Monitor(coordinator, workers.load_rows, workers.save_health, WORKER_CHECK_SECONDS)
        monitor.start()
        log.warning("Modo central: el coordinador reparte los trabajos 3D entre los workers.")
    try:
        yield
    finally:
        if monitor:
            await monitor.stop()
        await client.aclose()


app = FastAPI(title="OnDressMe · API de datos", version="1.1.0", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(avatar.router)
app.include_router(garments.router)
app.include_router(friends.router)
app.include_router(outfits.router)
app.include_router(jam.router)
app.include_router(marketplace.router)
app.include_router(profile.router)
app.include_router(workers.router)
if MODE == "central":
    # El coordinador se monta solo en modo central; en local /coordinator no existe.
    app.include_router(build_router())


@app.get("/health")
def health() -> dict:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "storage": str(STORAGE), "mode": MODE}
