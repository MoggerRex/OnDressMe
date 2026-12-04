import json
from datetime import UTC, datetime
from uuid import uuid4

from redis import Redis

from app.core.config import settings
from app.schemas.jobs import JobError, JobInput, JobKind, JobProgress, JobResult, JobState, JobStatus


def _now() -> str:
    return datetime.now(UTC).isoformat()


class JobManager:
    def __init__(self) -> None:
        self.redis = Redis.from_url(settings.redis_url, decode_responses=True)

    def create(self, kind: JobKind, job_input: JobInput, job_id: str | None = None) -> JobState:
        job_id = job_id or str(uuid4())
        now = _now()
        input_json = job_input.model_dump_json()
        self.redis.hset(
            f"job:{job_id}",
            mapping={
                "kind": kind,
                "status": "queued",
                "input": input_json,
                "created_at": now,
                "updated_at": now,
            },
        )
        # Mensaje de cola: los workers reciben el mismo `input` que expone el contrato.
        self.redis.rpush(f"{kind}_jobs", json.dumps({"job_id": job_id, "kind": kind, "input": json.loads(input_json)}))
        return self.get(job_id)

    def get(self, job_id: str) -> JobState | None:
        values = self.redis.hgetall(f"job:{job_id}")
        if not values:
            return None

        def load(field: str):
            raw = values.get(field)
            return json.loads(raw) if raw else None

        created_at = values.get("created_at") or values.get("updated_at") or _now()
        return JobState(
            job_id=job_id,
            kind=values["kind"],
            status=values["status"],
            progress=load("progress"),
            input=load("input") or {},
            result=load("result"),
            error=load("error"),
            created_at=created_at,
            updated_at=values.get("updated_at") or created_at,
        )

    def update(
        self,
        job_id: str,
        status: JobStatus,
        result: JobResult | None = None,
        error: JobError | None = None,
        progress: JobProgress | None = None,
    ) -> None:
        mapping = {"status": status, "updated_at": _now()}
        if result is not None:
            mapping["result"] = result.model_dump_json()
        if error is not None:
            mapping["error"] = error.model_dump_json()
        if progress is not None:
            mapping["progress"] = progress.model_dump_json()
        elif status in ("completed", "failed"):
            self.redis.hdel(f"job:{job_id}", "progress")
        self.redis.hset(f"job:{job_id}", mapping=mapping)


# Una sola instancia para toda la API (las pruebas cambian su `redis` por uno en memoria).
jobs = JobManager()
