"""Evita que shared/contracts/job.schema.json y app/schemas/jobs.py se desalineen."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

import pytest

from app.schemas.jobs import (
    JobCreated,
    JobError,
    JobInput,
    JobKind,
    JobProgress,
    JobResult,
    JobState,
    JobStatus,
    WorkerProgress,
    WorkerResult,
)

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "shared" / "contracts" / "job.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
DEFS = SCHEMA["$defs"]


def test_enums_match():
    assert set(DEFS["JobKind"]["enum"]) == set(get_args(JobKind))
    assert set(DEFS["JobStatus"]["enum"]) == set(get_args(JobStatus))


@pytest.mark.parametrize(
    ("schema", "model"),
    [
        (SCHEMA, JobState),
        (DEFS["JobProgress"], JobProgress),
        (DEFS["JobInput"], JobInput),
        (DEFS["JobResult"], JobResult),
        (DEFS["JobError"], JobError),
        (DEFS["JobCreated"], JobCreated),
        (DEFS["WorkerResult"], WorkerResult),
    ],
)
def test_fields_match(schema, model):
    assert set(schema["properties"]) == set(model.model_fields)
    required_in_model = {name for name, f in model.model_fields.items() if f.is_required()}
    assert required_in_model <= set(schema.get("required", []))
    extra = model.model_config.get("extra")
    if extra in ("allow", "forbid"):
        assert schema.get("additionalProperties", True) == (extra == "allow")


def test_worker_progress_is_job_progress():
    assert DEFS["WorkerProgress"]["$ref"] == "#/$defs/JobProgress"
    assert issubclass(WorkerProgress, JobProgress)
    assert WorkerProgress.model_fields.keys() == JobProgress.model_fields.keys()


def test_jobstate_dump_validates_against_schema():
    jsonschema = pytest.importorskip("jsonschema")
    now = datetime.now(UTC)
    state = JobState(
        job_id="7f0c3c1e-5d0b-4a4e-9a51-1d2f0e9b8a11",
        kind="garment_fit",
        status="failed",
        progress=None,
        input=JobInput(profile_id="p1", asset_refs=["uploads/x.jpg"], garment_id="g1"),
        result=None,
        error=JobError(code="blender_timeout", detail="Blender exceeded 600s"),
        created_at=now,
        updated_at=now,
    )
    jsonschema.validate(json.loads(state.model_dump_json()), SCHEMA)
