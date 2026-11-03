"""Customer web app for the lean DJ-mix engine.

Run: ``uvicorn djai.lean.web.app:app --host 0.0.0.0 --port 8000``

Endpoints
* ``GET  /``                      the single-page UI (static/index.html)
* ``GET  /api/config``            upload limits, allowed extensions, MVSEP on/off
* ``POST /api/parse``             preview what a request text means ({text, titles})
* ``POST /api/jobs``              multipart ``files`` (repeat), ``minutes``, ``request`` -> job id
* ``GET  /api/jobs/{id}``         status, stage, per-stage progress, log, result
* ``GET  /api/jobs/{id}/mix.mp3`` the finished mix (supports Range for seeking)
* ``GET  /api/health``
"""
from __future__ import annotations

import hashlib
import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import mvsep
from .jobs import ALLOWED_EXTENSIONS, STAGE_LABELS, STAGES, JobManager, Settings, sanitize_filename, \
    display_title, sniff_audio
from .request_parse import parse_request

STATIC = Path(__file__).with_name("static")
CHUNK = 1 << 20


class ParseIn(BaseModel):
    text: str = ""
    titles: list[str] = []


def create_app(settings: Settings | None = None, engine=None) -> FastAPI:
    settings = settings or Settings()
    manager = JobManager(settings, engine)

    @asynccontextmanager
    async def lifespan(_app):
        manager.start()
        try:
            yield
        finally:
            manager.stop()

    app = FastAPI(title="DJAI mix", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.manager = manager
    app.state.settings = settings

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        if request.method == "POST" and request.url.path == "/api/jobs":
            cl = request.headers.get("content-length")
            if cl and cl.isdigit() and int(cl) > settings.max_total_bytes + 1024 * 1024:
                return JSONResponse({"detail": f"Upload too large (max {settings.max_total_mb:g} MB in total)."},
                                    status_code=413)
        return await call_next(request)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html", media_type="text/html",
                            headers={"Cache-Control": "no-cache"})

    @app.get("/api/health")
    def health():
        return {"ok": True, "running": manager.current is not None}

    @app.get("/api/config")
    def config():
        return {"allowed_extensions": list(ALLOWED_EXTENSIONS), "max_file_mb": settings.max_file_mb,
                "max_total_mb": settings.max_total_mb, "max_files": settings.max_files,
                "min_files": settings.min_files, "min_minutes": settings.min_minutes,
                "max_minutes": settings.max_minutes, "max_song_minutes": settings.max_song_minutes,
                "stages": [{"name": s, "label": STAGE_LABELS[s]} for s in STAGES],
                "mvsep_enabled": bool(mvsep.api_key())}

    @app.post("/api/parse")
    def parse(body: ParseIn):
        titles = {f"{i + 1:02d}": display_title(t) for i, t in enumerate(body.titles[:200])}
        return parse_request(body.text[:2000], titles)

    @app.post("/api/jobs", status_code=201)
    async def create_job(files: list[UploadFile] | None = File(None), minutes: str | None = Form(None),
                         request: str | None = Form(None)):
        files = [f for f in (files or []) if f is not None and (f.filename or "").strip()]
        if not files:
            raise HTTPException(400, "Add at least two songs (mp3, wav, m4a or flac).")
        if len(files) < settings.min_files:
            raise HTTPException(400, f"Add at least {settings.min_files} songs; a mix blends songs together.")
        if len(files) > settings.max_files:
            raise HTTPException(400, f"Too many files (max {settings.max_files}).")
        mins = None
        if minutes not in (None, ""):
            try:
                mins = float(str(minutes).replace(",", "."))
            except ValueError:
                raise HTTPException(400, "Duration must be a number of minutes.") from None
            if not settings.min_minutes <= mins <= settings.max_minutes:
                raise HTTPException(400, f"Duration must be between {settings.min_minutes:g} and "
                                         f"{settings.max_minutes:g} minutes.")
        text = (request or "").strip()
        if len(text) > 1000:
            raise HTTPException(400, "Request text is too long (max 1000 characters).")
        for f in files:
            ext = os.path.splitext(f.filename or "")[1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise HTTPException(415, f"“{sanitize_filename(f.filename)}” is not an allowed type "
                                         f"({', '.join(ALLOWED_EXTENSIONS)}).")
        if manager.queue_full():
            raise HTTPException(503, "The mixer is busy with other mixes. Please try again later.")

        job_id = manager.new_job_id()
        jd = manager.job_dir(job_id)
        up = jd / "uploads"
        up.mkdir(parents=True, exist_ok=True)
        stored, total, used = [], 0, set()
        try:
            for f in files:
                safe = sanitize_filename(f.filename)
                stem, ext = os.path.splitext(safe)
                ext = ext.lower()
                name, k = f"{stem}{ext}", 2
                while name.lower() in used:
                    name, k = f"{stem} ({k}){ext}", k + 1
                used.add(name.lower())
                dest = up / name
                if dest.resolve().parent != up.resolve():          # defence in depth
                    raise HTTPException(400, "Invalid file name.")
                h, size, head = hashlib.sha256(), 0, b""
                with open(dest, "wb") as out:
                    while chunk := await f.read(CHUNK):
                        if len(head) < 64:
                            head += chunk[:64 - len(head)]
                        size += len(chunk)
                        total += len(chunk)
                        if size > settings.max_file_bytes:
                            raise HTTPException(413, f"“{name}” is larger than {settings.max_file_mb:g} MB.")
                        if total > settings.max_total_bytes:
                            raise HTTPException(413, f"Upload too large (max {settings.max_total_mb:g} MB in total).")
                        h.update(chunk)
                        out.write(chunk)
                if size == 0:
                    raise HTTPException(400, f"“{name}” is empty.")
                if not sniff_audio(head, ext):
                    raise HTTPException(415, f"“{name}” does not look like a {ext[1:]} audio file.")
                stored.append({"filename": f.filename, "stored": name, "sha256": h.hexdigest(), "bytes": size})
        except BaseException:
            shutil.rmtree(jd, ignore_errors=True)
            raise
        finally:
            for f in files:
                await f.close()
        if len({s["sha256"] for s in stored}) < settings.min_files:
            shutil.rmtree(jd, ignore_errors=True)
            raise HTTPException(400, "These files are the same song; add at least two different songs.")
        job = manager.submit(job_id, stored, minutes=mins, request_text=text)
        return {"id": job_id, "status_url": f"/api/jobs/{job_id}", "job": job}

    def _job_or_404(job_id: str) -> dict:
        try:
            manager.job_dir(job_id)
        except KeyError:
            raise HTTPException(404, "No such mix.") from None
        job = manager.get(job_id)
        if job is None:
            raise HTTPException(404, "No such mix.")
        return job

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        job = _job_or_404(job_id)
        blank = {"state": "pending", "progress": 0.0, "detail": ""}
        stages = {s: {**blank, **((job.get("stages") or {}).get(s) or {})} for s in STAGES}
        job["stages"] = stages
        job["stage_list"] = [{"name": s, "label": STAGE_LABELS[s], **stages[s]} for s in STAGES]
        done = sum(float(stages[s]["progress"] or 0) for s in STAGES)
        job["progress"] = round(done / len(STAGES), 4)
        return job

    @app.get("/api/jobs/{job_id}/mix.mp3")
    def job_mix(job_id: str, download: int = 0):
        _job_or_404(job_id)
        p = manager.mix_path(job_id)
        if p is None:
            raise HTTPException(409, "The mix is not ready yet.")
        return FileResponse(p, media_type="audio/mpeg", filename=f"djai-mix-{job_id[:8]}.mp3",
                            content_disposition_type="attachment" if download else "inline")

    return app


app = create_app()
