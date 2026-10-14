from __future__ import annotations

import json
import sys
from typing import Any

import structlog
from pydantic import ValidationError

from .handlers import dispatch
from .models import WorkerEnvelope

log = structlog.get_logger()


def run(raw: str) -> tuple[int, dict[str, Any] | None]:
    try:
        payload = json.loads(raw)
        job = WorkerEnvelope.model_validate(payload)
        return 0, dispatch(job)
    except (json.JSONDecodeError, ValidationError) as exc:
        log.error("invalid_worker_payload", error_type=type(exc).__name__)
        return 2, None
    except Exception as exc:  # Boundary: production handlers must classify errors.
        log.error("worker_job_failed", error_type=type(exc).__name__)
        return 1, None


def main() -> int:
    exit_code, result = run(sys.stdin.read())
    if result is not None:
        print(json.dumps(result))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
