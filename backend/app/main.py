from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.account import router as account_router
from app.api.auth import router as auth_router
from app.api.avatar import router as avatar_router
from app.api.closet import router as closet_router
from app.api.jobs import router as jobs_router
from app.api.marketplace import router as marketplace_router
from app.api.outfits import router as outfits_router
from app.api.platform import router as platform_router
from app.api.profile import router as profile_router
from app.api.social import router as social_router
from app.core.config import settings
from app.services.errors import ApiError

app = FastAPI(
    title="On Dress Me Central API",
    version="0.3.0",
    description="API central de OnDressMe. Guía de uso con ejemplos: docs/api.md en el repositorio.",
)



@app.exception_handler(ApiError)
async def api_error(request: Request, error: ApiError) -> JSONResponse:
    del request
    return JSONResponse({"detail": error.message}, status_code=error.status, headers=error.headers)


app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montar la carpeta de almacenamiento persistente para servir assets 3D, previas y uploads
app.mount("/storage", StaticFiles(directory=str(settings.storage_path)), name="storage")

app.include_router(auth_router)
app.include_router(account_router)
app.include_router(profile_router)
app.include_router(social_router)
app.include_router(marketplace_router)
app.include_router(avatar_router)
app.include_router(closet_router)
app.include_router(outfits_router)
app.include_router(jobs_router)
app.include_router(platform_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "backend"}
