"""HTTP. The audio is the request body itself (no form, so no file name ever arrives). Every request needs the key.

    POST   /jobs[?windows=12.5-37.5,60-85]   -> 202 {"id"}          (no windows: the whole song)
    GET    /jobs/{id}                        -> state, error, report
    GET    /jobs/{id}/parts                  -> zip of 24-bit 44.1 kHz WAVs; deleted once sent
    DELETE /jobs/{id}
    GET    /health"""
from __future__ import annotations

import asyncio
import hmac
import math
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask

from .config import Config
from .jobs import Full, Jobs


def parse_windows(text: str | None, limit: int) -> list | None:
    if not text:
        return None
    try:
        got = [tuple(float(x) for x in item.split("-")) for item in text.split(",")]
    except ValueError:
        got = []
    if not got or len(got) > limit or any(len(w) != 2 or not (math.isfinite(w[1]) and 0 <= w[0] < w[1]) for w in got):
        raise ValueError(f"windows are start-end pairs in seconds, like 0-25,60-85, at most {limit}")
    return got


def error(status: int, text: str) -> JSONResponse:
    return JSONResponse({"error": text}, status_code=status)


def create_app(cfg: Config, jobs: Jobs) -> FastAPI:
    @asynccontextmanager
    async def life(_):
        jobs.start()
        try:
            yield
        finally:
            jobs.close()

    app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def key(request: Request, call_next):
        sent = request.headers.get("authorization", "")
        if not hmac.compare_digest(sent.encode(), f"Bearer {cfg.key}".encode()):
            return error(401, "a valid key is required")
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"state": "broken" if jobs.broken else "ready" if jobs.ready.is_set() else "loading"}

    @app.post("/jobs", status_code=202)
    async def create(request: Request, windows: str | None = None):
        too_big = f"the upload is over the limit of {cfg.max_bytes // 2 ** 20} MB"
        declared = request.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > cfg.max_bytes:
            return error(413, too_big)
        try:
            job = jobs.receive(parse_windows(windows, cfg.max_windows))
        except ValueError as e:
            return error(422, str(e))
        except Full as e:
            return error(503, str(e))

        async def receive() -> int:
            size = 0
            with open(job.upload, "wb") as f:
                async for block in request.stream():
                    size += len(block)
                    if size > cfg.max_bytes:
                        break
                    f.write(block)
            return size
        accepted = False
        try:
            try:
                size = await asyncio.wait_for(receive(), cfg.upload_seconds)
            except asyncio.TimeoutError:
                return error(408, f"the upload was not complete within {cfg.upload_seconds:.0f} s")
            if size > cfg.max_bytes:
                return error(413, too_big)
            if not size:
                return error(422, "the request body is empty")
            try:
                jobs.submit(job)
            except Full as e:
                return error(503, str(e))
            accepted = True
            return {"id": job.id}
        finally:
            if not accepted:                       # refused, too slow, or the client went away
                jobs.drop(job.id)

    @app.get("/jobs/{jid}")
    def status(jid: str):
        job = jobs.get(jid)
        if job is None:
            return error(404, "no such job, or it has been deleted")
        return {"id": job.id, "state": job.state, "error": job.error, "report": job.report}

    @app.get("/jobs/{jid}/parts")
    def parts(jid: str):
        job = jobs.get(jid)
        if job is None:
            return error(404, "no such job, or it has been deleted")
        if job.state != "done":
            return error(409, "the parts are not ready")
        return FileResponse(job.result, media_type="application/zip", filename="parts.zip",
                            background=BackgroundTask(jobs.drop, job.id))       # runs after a complete send

    @app.delete("/jobs/{jid}")
    def delete(jid: str):
        return {"deleted": True} if jobs.drop(jid) else error(404, "no such job, or it is running")

    return app
