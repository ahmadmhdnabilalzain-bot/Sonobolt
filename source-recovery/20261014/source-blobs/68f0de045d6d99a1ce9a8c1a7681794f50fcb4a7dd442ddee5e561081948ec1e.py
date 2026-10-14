from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .models import JobType, WorkerEnvelope


class UnsupportedJobError(RuntimeError):
    """Raised when a worker receives an unknown job type."""


def handle_ingest(job: WorkerEnvelope) -> dict[str, Any]:
    # TODO: validate magic bytes, ffprobe, checksum, and normalize to shared PCM.
    return {"status": "stub", "jobType": job.job_type.value}


def handle_analyze(job: WorkerEnvelope) -> dict[str, Any]:
    # TODO: invoke pinned analyzer adapters and persist confidence-rich results.
    return {"status": "stub", "jobType": job.job_type.value}


def handle_plan(job: WorkerEnvelope) -> dict[str, Any]:
    # TODO: generate cue candidates, compatibility graph, and immutable mix plan.
    return {"status": "stub", "jobType": job.job_type.value}


def handle_render(job: WorkerEnvelope) -> dict[str, Any]:
    # TODO: validate plan, render to attempt-specific object key, and checksum.
    return {"status": "stub", "jobType": job.job_type.value}


def handle_qc(job: WorkerEnvelope) -> dict[str, Any]:
    # TODO: apply technical and transition hard gates.
    return {"status": "stub", "jobType": job.job_type.value}


def handle_purge(job: WorkerEnvelope) -> dict[str, Any]:
    # TODO: delete asset manifest and object prefix, then verify absence.
    return {"status": "stub", "jobType": job.job_type.value}


HANDLERS: dict[JobType, Callable[[WorkerEnvelope], dict[str, Any]]] = {
    JobType.INGEST_ASSET: handle_ingest,
    JobType.ANALYZE_TRACK: handle_analyze,
    JobType.PLAN_MIX: handle_plan,
    JobType.RENDER_PREVIEW: handle_render,
    JobType.RENDER_FINAL: handle_render,
    JobType.QUALITY_CHECK: handle_qc,
    JobType.PURGE_PROJECT: handle_purge,
}


def dispatch(job: WorkerEnvelope) -> dict[str, Any]:
    handler = HANDLERS.get(job.job_type)
    if handler is None:
        raise UnsupportedJobError(job.job_type.value)
    return handler(job)
