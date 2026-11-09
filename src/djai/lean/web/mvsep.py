"""Optional MVSEP stem client for the web app: off unless ``MVSEP_ENABLED=1`` *and*
``MVSEP_API_KEY`` are set; a key alone does nothing. Opting in breaks the 24-hour promise:
by MVSEP's own terms it keeps uploads 1 day and outputs up to 3 days plus 24 hours (and
see docs/legal/LEGAL-BRIEF.md section 4 on EU/UK data). The CLI's ``--mvsep-root`` only
reads stems from a folder and does not use this module.

Endpoints and parameters are the ones the repository's serial acquisition
client already uses (``development/playlist24-batch/provider.py`` at tag ``archive/codex-era-20261105``):

* ``GET  /api/app/user?api_token=``           -> credit balance (``premium_minutes``)
* ``POST /api/separation/create``             -> ``sep_type=63`` (BS-RoFormer SW,
  6 stems), ``output_format=0`` (MP3 320 kbps), ``is_demo=0`` -> job ``hash``
* ``GET  /api/separation/get?hash=&mirror=0`` -> status; when ``done`` the
  ``files`` list holds one URL per stem.

Stems are saved as ``<dest>/{drums,bass,guitar,piano,other,vocals}.mp3`` -- the
layout ``analyze.import_mvsep`` reads (it sums every ``*.mp3`` in the folder, so
the ``instrum`` file is never saved there).

Cost guard: MVSEP charges ``max(1, floor(seconds / 60))`` credits for this model
(coefficient 1); at the conservative $10 / 600-credit pack rate that is
$0.0167 per credit. A song is refused **before upload** when it is longer than
10 minutes or its estimated cost exceeds ``MVSEP_MAX_USD_PER_SONG`` (default
$0.10, i.e. at most 6 credits = songs under 7 minutes). Refused songs fall back
to local HTDemucs. The created job hash is saved in ``<dest>/mvsep_job.json``
before polling, so a restart resumes polling instead of paying twice.

The API key is read from the environment only and never logged, saved, or put
in an exception message (request errors are re-raised as static text).
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Callable

from . import deletion_log

ORIGIN = os.environ.get("MVSEP_ORIGIN", "https://de2.mvsep.com")
SEP_TYPE = 63                      # BS Roformer SW (vocals, bass, drums, guitar, piano, other)
OUTPUT_FORMAT = 0                  # mp3 320 kbps
ROLES = ("drums", "bass", "guitar", "piano", "other", "vocals")
USD_PER_CREDIT = 10.0 / 600.0      # conservative credit-pack rate used by the repo's client
MAX_SECONDS = 600.0                # never send songs longer than 10 minutes
MAX_UPLOAD_BYTES = 20 * 1024 ** 2  # larger sources are sent as a 320 kbps MP3 copy
MAX_STEM_BYTES = 100 * 1024 ** 2
_HASH_RE = re.compile(r"[A-Za-z0-9_.-]{1,512}")


class MvsepRefused(Exception):
    """Static, key-free reason why MVSEP was not used for a song."""


def api_key() -> str | None:
    """The key, only when the web path has opted in; every web use of MVSEP starts here."""
    if os.environ.get("MVSEP_ENABLED") != "1":
        return None
    k = os.environ.get("MVSEP_API_KEY", "").strip()
    return k or None


def max_usd_per_song() -> float:
    try:
        return float(os.environ.get("MVSEP_MAX_USD_PER_SONG", "0.10"))
    except ValueError:
        return 0.10


def cost_plan(duration_s: float, *, max_usd: float | None = None) -> dict:
    """Credits and estimated USD for one song; raises ``MvsepRefused`` over budget."""
    max_usd = max_usd_per_song() if max_usd is None else max_usd
    if not isinstance(duration_s, (int, float)) or not math.isfinite(duration_s) or duration_s <= 0:
        raise MvsepRefused("unknown song duration")
    if duration_s > MAX_SECONDS:
        raise MvsepRefused(f"song longer than {MAX_SECONDS / 60:g} minutes")
    credits = max(1, math.floor(duration_s / 60))
    usd = credits * USD_PER_CREDIT
    if usd > max_usd + 1e-9:
        raise MvsepRefused(f"estimated MVSEP cost ${usd:.3f} exceeds ${max_usd:.2f} per song")
    return {"credits": credits, "usd": round(usd, 4), "formula": "max(1, floor(seconds/60))"}


def stems_present(dest: Path) -> bool:
    return all((Path(dest) / f"{r}.mp3").is_file() and (Path(dest) / f"{r}.mp3").stat().st_size > 0
               for r in ROLES)


class MvsepClient:
    def __init__(self, token: str, *, origin: str = ORIGIN, session=None,
                 sleep: Callable[[float], None] = time.sleep):
        if not isinstance(token, str) or not token.strip() or any(ord(c) <= 32 for c in token.strip()):
            raise MvsepRefused("MVSEP API key missing or malformed")
        self._token = token.strip()
        self.origin = origin.rstrip("/")
        self._host = urllib.parse.urlsplit(self.origin).hostname or ""
        self.sleep = sleep
        if session is None:
            import requests      # deferred: requests is heavy and a caller-supplied session never needs it
            session = requests.Session()
        self.session = session

    def __repr__(self) -> str:            # never show the key
        return f"MvsepClient(origin={self.origin!r})"

    # -------------------------------------------------------------- HTTP
    def _json(self, method: str, endpoint: str, **kw) -> dict:
        try:
            r = self.session.request(method, self.origin + endpoint, allow_redirects=False,
                                     timeout=(10, 180 if method == "POST" else 30), **kw)
            status = r.status_code
            body = r.json() if status == 200 else None
        except Exception:
            raise MvsepRefused(f"MVSEP {endpoint} request failed") from None
        if status != 200 or not isinstance(body, dict):
            raise MvsepRefused(f"MVSEP {endpoint} returned HTTP {status}")
        return body

    def balance(self) -> float:
        body = self._json("GET", "/api/app/user", params={"api_token": self._token})
        data = body.get("data") if body.get("success") is True else None
        try:
            return float(data["premium_minutes"])
        except (TypeError, KeyError, ValueError):
            raise MvsepRefused("MVSEP account response not understood") from None

    def create(self, audio: Path) -> str:
        with open(audio, "rb") as f:
            body = self._json("POST", "/api/separation/create",
                              data={"api_token": self._token, "sep_type": str(SEP_TYPE),
                                    "output_format": str(OUTPUT_FORMAT), "is_demo": "0"},
                              files={"audiofile": (f"song{audio.suffix.lower()}", f,
                                                   "application/octet-stream")})
        h = (body.get("data") or {}).get("hash") if body.get("success") is True else None
        if not isinstance(h, str) or not _HASH_RE.fullmatch(h):
            raise MvsepRefused("MVSEP did not accept the upload")
        return h

    def status(self, job_hash: str) -> dict:
        if not _HASH_RE.fullmatch(job_hash or ""):
            raise MvsepRefused("invalid MVSEP job handle")
        return self._json("GET", "/api/separation/get", params={"hash": job_hash, "mirror": "0"})

    def _allowed_url(self, url) -> bool:
        if not isinstance(url, str) or len(url) > 4096:
            return False
        p = urllib.parse.urlsplit(url)
        host = p.hostname or ""
        return p.scheme == "https" and (host == "mvsep.com" or host.endswith(".mvsep.com")
                                        or host == self._host)

    def download(self, url: str, path: Path) -> int:
        if not self._allowed_url(url):
            raise MvsepRefused("MVSEP returned an unexpected download location")
        tmp = path.with_suffix(path.suffix + ".part")
        n = 0
        try:
            with self.session.get(url, stream=True, timeout=(10, 120), allow_redirects=False) as r:
                if r.status_code != 200:
                    raise MvsepRefused(f"MVSEP stem download returned HTTP {r.status_code}")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        n += len(chunk)
                        if n > MAX_STEM_BYTES:
                            raise MvsepRefused("MVSEP stem larger than allowed")
                        f.write(chunk)
        except MvsepRefused:
            deletion_log.log_deletion(tmp, "temp_discarded", kind="stem")          # a partial stem is audio too
            raise
        except Exception:
            deletion_log.log_deletion(tmp, "temp_discarded", kind="stem")
            raise MvsepRefused("MVSEP stem download failed") from None
        os.replace(tmp, path)
        return n

    # -------------------------------------------------------------- flow
    def fetch_stems(self, source: Path, dest: Path, duration_s: float, *,
                    log: Callable[[str], None] = lambda m: None,
                    progress: Callable[[float], None] = lambda f: None,
                    poll_s: float = 5.0, timeout_s: float = 1800.0) -> Path:
        """Separate ``source`` into ``dest/<role>.mp3`` (cached; resumes a saved job)."""
        dest = Path(dest)
        if stems_present(dest):
            log("MVSEP stems already cached")
            return dest
        dest.mkdir(parents=True, exist_ok=True)
        rec_path = dest / "mvsep_job.json"
        rec = json.loads(rec_path.read_text()) if rec_path.exists() else None
        if rec and rec.get("status") == "failed":
            raise MvsepRefused("an earlier MVSEP job for this song failed")
        if not rec or not rec.get("hash"):
            plan = cost_plan(duration_s)
            bal = self.balance()
            if bal < plan["credits"]:
                raise MvsepRefused("not enough MVSEP credits")
            log(f"MVSEP: uploading (≈{plan['credits']} credits, ≈${plan['usd']:.3f})")
            upload, tmpdir = Path(source), None
            if upload.stat().st_size > MAX_UPLOAD_BYTES:
                tmpdir = Path(tempfile.mkdtemp(prefix="mvsep_"))      # a kill leaves it: retention sweeps it
                upload = tmpdir / "upload.mp3"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-codec:a", "libmp3lame",
                                "-b:a", "320k", str(upload)], check=True)
            # the intent is written first: an unknown POST outcome is never replayed blindly
            rec_path.write_text(json.dumps({"status": "posting", "cost": plan, "time": time.time()}))
            try:
                h = self.create(upload)
            finally:
                if tmpdir is not None:
                    deletion_log.log_deletion(tmpdir, "temp_discarded", kind="temp")          # the 320 kbps copy
            rec = {"status": "created", "hash": h, "cost": plan, "time": time.time()}
            rec_path.write_text(json.dumps(rec))
        elif rec.get("status") == "posting":
            raise MvsepRefused("an earlier MVSEP upload has an unknown outcome; not paying twice")
        job_hash = rec["hash"]
        t0 = time.monotonic()
        last = None
        while True:
            body = self.status(job_hash)
            st = body.get("status")
            if st != last:
                log(f"MVSEP: {st}")
                last = st
            if st == "done":
                break
            if st in ("failed", "not_found") or body.get("success") is False:
                rec["status"] = "failed"
                rec_path.write_text(json.dumps(rec))
                raise MvsepRefused(f"MVSEP job {st or 'failed'}")
            if time.monotonic() - t0 > timeout_s:
                raise MvsepRefused("MVSEP did not finish in time")
            progress(min(0.6, 0.05 + (time.monotonic() - t0) / max(timeout_s, 1) * 4))
            self.sleep(poll_s)
        files = (body.get("data") or {}).get("files")
        urls = {}
        for row in files if isinstance(files, list) else []:
            role = str((row or {}).get("type", "")).lower()
            if role in ROLES and role not in urls:
                urls[role] = row.get("url")
        missing = [r for r in ROLES if r not in urls]
        if missing:
            raise MvsepRefused("MVSEP result is missing stems: " + ", ".join(missing))
        for k, role in enumerate(ROLES):
            self.download(urls[role], dest / f"{role}.mp3")
            progress(0.6 + 0.4 * (k + 1) / len(ROLES))
        rec["status"] = "downloaded"
        rec_path.write_text(json.dumps(rec))
        log("MVSEP: stems downloaded")
        return dest
