"""Ciclo de vida de un job a través de la API (Redis simulado en memoria)."""

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import jobs as jobs_api
from app.core import config
from app.main import app

SCHEMA = json.loads(
    (Path(__file__).resolve().parents[3] / "shared" / "contracts" / "job.schema.json").read_text(encoding="utf-8")
)


class FakeRedis:
    def __init__(self) -> None:
        self.hashes: dict[str, dict[str, str]] = {}
        self.lists: dict[str, list[str]] = {}

    def hset(self, key, mapping):
        self.hashes.setdefault(key, {}).update(mapping)

    def hgetall(self, key):
        return dict(self.hashes.get(key, {}))

    def hdel(self, key, *fields):
        for field in fields:
            self.hashes.get(key, {}).pop(field, None)

    def rpush(self, key, value):
        self.lists.setdefault(key, []).append(value)


@pytest.fixture
def redis(monkeypatch, tmp_path):
    fake = FakeRedis()
    monkeypatch.setattr(jobs_api.jobs, "redis", fake)
    # `settings` es un dataclass congelado: se sobrescribe y restaura a mano.
    overrides = {"storage_path": tmp_path, "internal_worker_token": "secret"}
    original = {name: getattr(config.settings, name) for name in overrides}
    for name, value in overrides.items():
        object.__setattr__(config.settings, name, value)
    yield fake
    for name, value in original.items():
        object.__setattr__(config.settings, name, value)


client = TestClient(app)
WORKER = {"X-Worker-Token": "secret"}


def assert_matches_contract(body: dict) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.validate(body, SCHEMA)


def create_avatar_job() -> str:
    response = client.post(
        "/api/avatar/jobs?profile_id=p1",
        files={"image": ("body.jpg", io.BytesIO(b"fake-jpeg"), "image/jpeg")},
    )
    assert response.status_code == 202
    return response.json()["job_id"]


def test_avatar_job_lifecycle(redis):
    job_id = create_avatar_job()

    queued = client.get(f"/api/jobs/{job_id}").json()
    assert queued["status"] == "queued"
    assert queued["input"] == {"profile_id": "p1", "asset_refs": [f"uploads/{job_id}.jpg"]}
    assert_matches_contract(queued)

    message = json.loads(redis.lists["avatar_jobs"][0])
    assert message == {"job_id": job_id, "kind": "avatar", "input": queued["input"]}

    running = client.post(f"/api/internal/jobs/{job_id}/progress", json={"stage": "sculpt", "percent": 40}, headers=WORKER)
    assert running.status_code == 200
    assert running.json()["status"] == "running"
    assert running.json()["progress"] == {"stage": "sculpt", "percent": 40}
    assert_matches_contract(running.json())

    done = client.post(
        f"/api/internal/jobs/{job_id}/result",
        json={"status": "completed", "result": {"asset_refs": [f"avatars/{job_id}/avatar.glb"], "metrics": {"s": 12}}},
        headers=WORKER,
    ).json()
    assert done["status"] == "completed"
    assert done["progress"] is None
    assert done["result"]["asset_refs"] == [f"avatars/{job_id}/avatar.glb"]
    assert done["updated_at"] >= done["created_at"]
    assert_matches_contract(done)


def test_finished_job_cannot_be_reopened(redis):
    job_id = create_avatar_job()
    failed = {"status": "failed", "error": {"code": "not_implemented", "detail": "x"}}
    assert client.post(f"/api/internal/jobs/{job_id}/result", json=failed, headers=WORKER).status_code == 200

    late_progress = client.post(f"/api/internal/jobs/{job_id}/progress", json={"stage": "x", "percent": 1}, headers=WORKER)
    late_result = client.post(f"/api/internal/jobs/{job_id}/result", json={"status": "completed"}, headers=WORKER)
    assert late_progress.status_code == 409
    assert late_result.status_code == 409
    assert client.get(f"/api/jobs/{job_id}").json()["error"] == failed["error"]


def test_internal_endpoints_require_token(redis):
    job_id = create_avatar_job()
    body = {"stage": "x", "percent": 1}
    assert client.post(f"/api/internal/jobs/{job_id}/progress", json=body).status_code == 401
    assert client.post(f"/api/internal/jobs/{job_id}/progress", json=body, headers={"X-Worker-Token": "no"}).status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {"stage": "x", "percent": 101},
        {"stage": "", "percent": 5},
        {"stage": "x", "percent": 5, "extra": 1},
    ],
)
def test_invalid_progress_rejected(redis, body):
    job_id = create_avatar_job()
    assert client.post(f"/api/internal/jobs/{job_id}/progress", json=body, headers=WORKER).status_code == 422


def test_legacy_string_error_rejected(redis):
    job_id = create_avatar_job()
    response = client.post(f"/api/internal/jobs/{job_id}/result", json={"status": "failed", "error": "boom"}, headers=WORKER)
    assert response.status_code == 422


def test_unknown_job(redis):
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.post("/api/internal/jobs/nope/progress", json={"stage": "x", "percent": 1}, headers=WORKER).status_code == 404
