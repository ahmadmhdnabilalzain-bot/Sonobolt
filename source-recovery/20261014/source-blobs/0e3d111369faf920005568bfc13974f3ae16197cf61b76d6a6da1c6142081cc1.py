from __future__ import annotations

from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class JobType(StrEnum):
    INGEST_ASSET = "INGEST_ASSET"
    ANALYZE_TRACK = "ANALYZE_TRACK"
    PLAN_MIX = "PLAN_MIX"
    RENDER_PREVIEW = "RENDER_PREVIEW"
    RENDER_FINAL = "RENDER_FINAL"
    QUALITY_CHECK = "QUALITY_CHECK"
    PURGE_PROJECT = "PURGE_PROJECT"


class WorkerEnvelope(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    payload_version: int = Field(alias="payloadVersion", ge=1)
    job_id: UUID = Field(alias="jobId")
    project_id: UUID = Field(alias="projectId")
    job_type: JobType = Field(alias="jobType")
    dedupe_key: str = Field(alias="dedupeKey", min_length=1)
    attempt: int = Field(ge=1)
    payload: dict[str, Any]
