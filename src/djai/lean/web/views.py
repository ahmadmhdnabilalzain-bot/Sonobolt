"""What the customer sees of a job (``public_job``): state and overall percent, never how the mix is made."""
from __future__ import annotations

import re

# ---------------------------------------------------------------- what the customer sees
# Owner, 5 Nov 2026: the process stays private. State and overall percent only; the detail is for admins.
# Stage shares are the time a real job spends in each (5 Nov e2e, DJ mix and full songs averaged).
STAGE_SHARE = {"upload": 0.01, "stems": 0.20, "analysis": 0.57, "planning": 0.01, "rendering": 0.21}
VIDEO_SHARE = 0.25         # of a job that asked for a lyric video: the other stages shrink to make room
VIDEO_FILE = "lyric_video.mp4"
BASE_STAGES = ("upload", "stems", "analysis", "planning", "rendering")


def job_stages(job: dict) -> tuple:
    """A lyric video is one more stage, only on the jobs that asked for it."""
    return (*BASE_STAGES, "video") if (job.get("lyric_video") or {}).get("requested") else BASE_STAGES


MACHINERY = re.compile(r"stem|model|critic|render|analy[sz]|demucs|whisper|mvsep|separat|profil|plann|\w*(?:Error|"
                       r"Exception|Timeout)\b|traceback|\.py\b|\.mp3\b", re.I)
GENERIC_FAILURE = "Something went wrong on our side. Your invoice is void and you owe nothing."
HELD = ("Our automatic check flagged parts of this mix, so a member of our team is listening before it goes "
        "further. They hear it only to judge its quality.")


def customer_state(job: dict) -> str:
    status = job.get("status")
    if status in ("done", "failed", "review"):
        return {"done": "ready", "failed": "failed", "review": "held"}[status]
    return "uploading" if status == "queued" or job.get("stage") == "upload" else "composing"


def left_out_notes(songs: list[dict]) -> list[str]:
    """Songs a customer should know about, without how the engine came to leave them out."""
    def why(s):
        err = str(s.get("error") or "")
        if err.startswith(("longer than", "shorter than")):
            return err
        return "the file could not be read" if err.startswith("could not read") else "it could not be used"
    return [f"\"{s['title']}\" is not in the mix: {why(s)}." for s in songs if s.get("status") in ("refused", "unplaced")]


def public_tracks(job: dict) -> list[dict]:
    """One line per track, from analysis on: nulls until planning has the key and energy."""
    def energy(v):
        return None if v is None else round(min(1.0, max(0.0, float(v))), 2)
    return [{"title": s.get("title"), "bpm": s.get("bpm"), "camelot": s.get("key"), "key": s.get("key_name"),
             "energy": energy(s.get("energy"))}
            for s in job.get("songs") or [] if s.get("bpm") and s.get("status") not in ("refused", "unplaced")]


def public_job(job: dict) -> dict:
    """The customer's view of ``JobManager.get``: nothing about how the mix is made."""
    state = customer_state(job)
    expired = bool(job.get("expired"))
    out = {"id": job["id"], "state": state, "percent": 100 if state == "ready" else 0, "tracks": [], "notes": [],
           "message": None, "created_at": job.get("created_at"), "expires_at": job.get("expires_at"),
           "expired": expired, "retention_hours": job.get("retention_hours"), "invoice": job.get("invoice"),
           "emailed": (job.get("delivery") or {}).get("state") == "sent", "withdrawn": bool(job.get("withdrawn_at")),
           "mix": None}
    if expired:
        return out
    if state != "ready":
        stages = job.get("stages") or {}
        with_video = "video" in job_stages(job)
        shares = {k: share * (1 - VIDEO_SHARE) for k, share in STAGE_SHARE.items()} | {"video": VIDEO_SHARE} \
            if with_video else STAGE_SHARE
        out["percent"] = min(99, round(100 * sum(share * float((stages.get(k) or {}).get("progress") or 0)
                                                 for k, share in shares.items())))
    out["tracks"] = public_tracks(job)
    result = job.get("result") or {}
    notes = [result["length_note"]] if result.get("length_note") else []
    out["notes"] = notes + (result.get("transition_notes") or left_out_notes(job.get("songs") or []))
    if state == "failed":
        error = str(job.get("error") or "")
        out["message"] = GENERIC_FAILURE if not error or MACHINERY.search(error) else error
    elif state == "held":
        out["message"] = HELD
    elif state == "ready":
        out["mix"] = {"duration": result.get("duration"), "duration_s": result.get("duration_s"),
                      "url": result.get("download_url")}
        video = job.get("lyric_video") or {}
        if video.get("status") == "ready":
            out["video"] = {"url": f"/api/jobs/{job['id']}/{VIDEO_FILE}"}
        elif video.get("status") == "failed":
            out["notes"] = [*out["notes"], "The lyric video could not be made this time. Your mix is ready."]
    return out
