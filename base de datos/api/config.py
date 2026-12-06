"""Configuración de la API de datos: sale de base de datos/.env."""
import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

FOLDER = Path(__file__).resolve().parents[1]  # la carpeta "base de datos"
load_dotenv(FOLDER / ".env")


def _folder(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (FOLDER / path).resolve()


def _required(name: str) -> str:
    value = os.getenv(name, "")
    if not value:
        raise RuntimeError(f"Falta {name} en base de datos/.env (mira .env.example).")
    return value


DATABASE_URL = (
    f"mysql+pymysql://ondressme_app:{quote_plus(_required('MYSQL_APP_PASSWORD'))}"
    f"@{os.getenv('MYSQL_HOST', '127.0.0.1')}:{os.getenv('MYSQL_PORT', '3307')}/ondressme?charset=utf8mb4"
)
# Archivos de cada usuario: almacenamiento/personas/<uuid de la persona>/...
STORAGE = _folder(os.getenv("STORAGE_PATH", "../almacenamiento"))
SESSION_DAYS = int(os.getenv("SESSION_DAYS", "30"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
MAX_MODEL_MB = 200  # GLB y NPZ del maniquí y las prendas
MAX_IMAGE_MB = 10  # miniatura de la prenda
