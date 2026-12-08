"""Arranca el servidor 3D. Equivale a `uvicorn server:app --port 8000`, pero la IP y el puerto salen de .env.

Modo local (por defecto): escucha en 127.0.0.1:8000, como siempre.
Modo worker: escucha solo en WORKER_BIND_IP (la IP de Tailscale de esta computadora).

    conda activate sam3d
    python run_server.py
"""
import uvicorn

from services import worker_mode

worker_mode.load_env_file()
settings = worker_mode.Settings()

if __name__ == "__main__":
    uvicorn.run("server:app", host=settings.bind_ip, port=settings.port)
