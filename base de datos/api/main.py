"""API de datos de OnDressMe: cuentas, maniquí 3D, clóset, outfits y conexiones (amigos) de cada usuario.

Arranque (desde la carpeta "base de datos"):
    .venv\\Scripts\\python -m uvicorn api.main:app --host 127.0.0.1 --port 8002

El frontend la llama como /data/... (proxy de Vite): misma dirección que la página, así la
cookie de sesión funciona igual en la PC, en la red local y por el túnel de Cloudflare.
"""
from fastapi import FastAPI
from sqlalchemy import text

from api import auth, avatar, friends, garments, outfits
from api.config import STORAGE
from api.db import engine

app = FastAPI(title="OnDressMe · API de datos", version="1.0.0")
app.include_router(auth.router)
app.include_router(avatar.router)
app.include_router(garments.router)
app.include_router(friends.router)
app.include_router(outfits.router)


@app.get("/health")
def health() -> dict:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "storage": str(STORAGE)}
