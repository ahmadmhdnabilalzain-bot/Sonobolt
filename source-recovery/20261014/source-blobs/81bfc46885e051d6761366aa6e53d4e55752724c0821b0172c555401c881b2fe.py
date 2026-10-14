from uuid import uuid4

import pytest
from pydantic import ValidationError

from djai_worker.models import WorkerEnvelope


def valid_payload() -> dict[str, object]:
    return {
        "payloadVersion": 1,
        "jobId": str(uuid4()),
        "projectId": str(uuid4()),
        "jobType": "ANALYZE_TRACK",
        "dedupeKey": "analysis:test",
        "attempt": 1,
        "payload": {},
    }


def test_worker_envelope_accepts_valid_payload() -> None:
    job = WorkerEnvelope.model_validate(valid_payload())
    assert job.attempt == 1


def test_worker_envelope_rejects_unknown_fields() -> None:
    payload = valid_payload()
    payload["unexpected"] = True
    with pytest.raises(ValidationError):
        WorkerEnvelope.model_validate(payload)
