"""Arranca el agente de respaldo en BACKUP_BIND_IP:BACKUP_PORT (de .env). Nunca en todas las interfaces."""
import uvicorn

from api.config import BACKUP_BIND_IP, BACKUP_PORT, WORKER_TOKEN

if __name__ == "__main__":
    if not WORKER_TOKEN:
        raise SystemExit("Falta WORKER_TOKEN en base de datos/.env.")
    if BACKUP_BIND_IP in ("0.0.0.0", "::", ""):
        raise SystemExit("BACKUP_BIND_IP debe ser la IP de Tailscale de esta computadora (o 127.0.0.1), no todas las interfaces.")
    uvicorn.run("respaldo.agente:app", host=BACKUP_BIND_IP, port=BACKUP_PORT)
