import json
import os

import httpx
from dotenv import load_dotenv
from redis import Redis

load_dotenv()

QUEUE = "outfit_jobs"


def process(job: dict, report_progress) -> dict:
    """Procesa el job y devuelve el cuerpo WorkerResult (ver shared/contracts/job.schema.json)."""
    del job, report_progress
    return {"status": "failed", "error": {"code": "not_implemented", "detail": "Outfit generation is not implemented yet"}}


def main() -> None:
    # Redis solo se usa para consumir la cola; el estado del job se cambia únicamente vía la API interna.
    redis = Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"), decode_responses=True)
    backend_url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
    token = os.getenv("WORKER_TOKEN", "")
    headers = {"X-Worker-Token": token} if token else {}
    print("Outfit worker ready; Ollama/Llama integration is not installed.", flush=True)

    with httpx.Client(base_url=f"{backend_url}/api/internal/jobs", headers=headers, timeout=30) as api:
        while True:
            _, raw_job = redis.blpop(QUEUE)
            job = json.loads(raw_job)
            job_id = job["job_id"]

            def report_progress(stage: str, percent: int) -> None:
                api.post(f"/{job_id}/progress", json={"stage": stage, "percent": percent}).raise_for_status()

            try:
                report_progress("started", 0)
                payload = process(job, report_progress)
            except httpx.HTTPStatusError as exc:
                # 404/409: el job ya no existe o ya terminó; no se procesa.
                print(f"[{job_id}] skipped: {exc.response.status_code} {exc.response.text}", flush=True)
                continue
            except Exception as exc:  # noqa: BLE001 - un job roto no debe tumbar el worker
                payload = {"status": "failed", "error": {"code": "worker_error", "detail": str(exc)}}

            try:
                api.post(f"/{job_id}/result", json=payload).raise_for_status()
            except httpx.HTTPError as exc:
                print(f"[{job_id}] could not report result: {exc}", flush=True)


if __name__ == "__main__":
    main()
