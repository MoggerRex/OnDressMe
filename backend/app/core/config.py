import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    host: str = os.getenv("API_HOST", "0.0.0.0")
    port: int = int(os.getenv("API_PORT", "8000"))
    redis_url: str = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
    # The API signs in as ondressme_app; Alembic as ondressme_migrator (docs/base-datos.md).
    database_url: str = os.getenv("DATABASE_URL", "")
    migrations_database_url: str = os.getenv("MIGRATIONS_DATABASE_URL", "")
    # Sesiones: duración y si la cookie exige HTTPS (true detrás del túnel de Cloudflare).
    session_days: int = int(os.getenv("SESSION_DAYS", "30"))
    # Límite de intentos de inicio de sesión fallidos por correo.
    login_max_failures: int = int(os.getenv("LOGIN_MAX_FAILURES", "5"))
    login_window_minutes: int = int(os.getenv("LOGIN_WINDOW_MINUTES", "15"))
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    storage_path: Path = Path(os.getenv("STORAGE_PATH", "./storage"))
    # Archivos privados (capturas de outfits, recortes de prendas). NO se monta en /storage:
    # solo se sirven por endpoints que revisan la sesión y el dueño.
    private_storage_path: Path = Path(os.getenv("PRIVATE_STORAGE_PATH", str(BACKEND_DIR / "private")))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "10"))
    # Modelos 3D que suben los workers (GLB, NPZ): mucho más grandes que una foto.
    max_model_mb: int = int(os.getenv("MAX_MODEL_MB", "200"))
    # Correo (verificación, cambio de correo, recuperar contraseña). Sin SMTP_HOST, los correos
    # solo se escriben en el log de la API: sirve para desarrollo, no para usuarios reales.
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    mail_from: str = os.getenv("MAIL_FROM", "OnDressMe <no-reply@ondressme.local>")
    # Dirección del frontend: los enlaces de los correos apuntan ahí (p. ej. /reset-password?token=...).
    app_base_url: str = os.getenv("APP_BASE_URL", "http://localhost:5173").rstrip("/")
    face_detector_model: Path = Path(
        os.getenv("FACE_DETECTOR_MODEL", str(BACKEND_DIR / "models" / "blaze_face_short_range.tflite"))
    )
    internal_worker_token: str = os.getenv("INTERNAL_WORKER_TOKEN", "")
    avatar_worker_url: str = os.getenv("AVATAR_WORKER_URL", "http://localhost:8101")
    outfit_worker_url: str = os.getenv("OUTFIT_WORKER_URL", "http://localhost:8102")
    cors_origins: tuple[str, ...] = tuple(
        origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if origin.strip()
    )


settings = Settings()
