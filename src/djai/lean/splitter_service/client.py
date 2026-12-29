"""The one way our own code splits a song: ``split_song``. On our server (``DJAI_SPLITTER_URL`` and
``DJAI_SPLITTER_KEY``, the server's ``SPLITTER_KEY``) or, with no URL, in this process with the weights of
``DJAI_STEM_WEIGHTS``."""
from __future__ import annotations

import io
import json
import os
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import soundfile as sf

from .. import SAMPLE_RATE, ModelError
from ..audio_io import load, save_wav

FILES = ("instrumental", "beat_bass", "drums", "bass", "other", "vocals")
URL_ENV, KEY_ENV = "DJAI_SPLITTER_URL", "DJAI_SPLITTER_KEY"
WAIT_S, POLL_S, BUSY_TRIES = 1800.0, 2.0, 20
LOOPBACK = ("127.0.0.1", "localhost", "::1")


def split_song(source: Path, out: Path, *, log=lambda m: None, progress=lambda f: None) -> dict:
    """``source`` into ``out/<name>.wav`` for each of ``FILES`` (float32, 44.1 kHz stereo, the song's own length and
    level); returns {name: path}. ``instrumental`` and ``beat_bass`` are what is delivered (with the song itself).
    ``drums`` + ``bass`` + ``other`` (the melody) + ``vocals`` = the song; drums + bass = beat_bass.

    ModelError: the server or weights are missing or failed. A file that cannot be decoded raises ``audio_io.load``'s
    own error. Nothing is done when all the files are already there."""
    source, out = Path(source), Path(out)
    paths = {k: out / f"{k}.wav" for k in FILES}
    if all(p.exists() for p in paths.values()):
        return paths
    url = os.environ.get(URL_ENV, "").strip().rstrip("/")
    mix = load(source)
    try:
        log("Stem separation on our splitter server" if url else "Stem separation")
        got = _remote(url, source, len(mix), progress) if url else _local(mix, progress)
        out.mkdir(parents=True, exist_ok=True)
        files = {"instrumental": got["melody"] + got["beat_bass"], "beat_bass": got["beat_bass"],
                 "drums": got["beat_bass"] - got["bass_head"], "bass": got["bass_head"], "other": got["melody"],
                 "vocals": got["vocals"]}
        for k, path in paths.items():
            tmp = out / f".{k}.tmp.wav"
            save_wav(tmp, files[k].astype(np.float32))
            os.replace(tmp, path)
    except ModelError:
        raise
    except Exception as exc:      # past the decode, a failure is ours; the type only, never a name
        raise ModelError(f"the split failed ({type(exc).__name__})") from exc
    progress(1.0)
    return paths


def _local(mix: np.ndarray, progress) -> dict:
    """In this process, under the same hard limit as ``stems_local`` (``inference_limit_s``), checked between batches
    and pieces; loading the model counts. Progress goes up to 0.9; writing the files is the rest."""
    from .. import stems_local
    from . import model, pipeline      # deferred: torch and the weights

    started, audio_s = time.monotonic(), len(mix) / SAMPLE_RATE
    limit = stems_local.inference_limit_s(audio_s)

    def tick(f: float) -> None:
        if time.monotonic() - started > limit:
            raise ModelError(f"the split passed its limit of {limit:.0f} s for {audio_s:.0f} s of audio")
        progress(0.9 * f)
    try:
        sep = model.Separator()
    except Exception as exc:     # nothing of the song is involved yet: the message may say what failed
        raise ModelError(f"the stem splitter's weights are missing or cannot be loaded: {type(exc).__name__}: {exc}") from exc
    got = pipeline.split_span(sep, mix, measuring=True, tick=tick)
    return got | {"bass_head": got["measuring/bass"]}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):      # a redirect would carry the key to another address
        return None


def _call(url: str, data: bytes | None = None) -> bytes:
    key = os.environ.get(KEY_ENV, "")
    if not key:
        raise ModelError(f"{KEY_ENV} is not set")
    request = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {key}"})
    direct = [urllib.request.ProxyHandler({})] if urlsplit(url).hostname in LOOPBACK else []      # no proxy to ourselves
    with urllib.request.build_opener(_NoRedirect, *direct).open(request, timeout=300) as r:
        return r.read()


def _remote(url: str, source: Path, frames: int, progress) -> dict:
    at = urlsplit(url)
    if at.scheme != "https" and at.hostname not in LOOPBACK:
        raise ModelError(f"{URL_ENV} must be an https address (the key travels with every request)")
    body = source.read_bytes()
    try:
        for attempt in range(BUSY_TRIES):
            try:
                jid = json.loads(_call(f"{url}/jobs?stems=1", body))["id"]
                break
            except urllib.error.HTTPError as e:
                if e.code != 503 or attempt == BUSY_TRIES - 1:
                    raise
                time.sleep(POLL_S * 10)
        end = time.monotonic() + WAIT_S
        while (job := json.loads(_call(f"{url}/jobs/{jid}")))["state"] not in ("done", "failed"):
            if time.monotonic() > end:
                raise ModelError("the splitter server did not finish in time")
            progress(0.5)
            time.sleep(POLL_S)
        if job["state"] == "failed":
            raise ModelError(f"the splitter server: {job['error']}")
        packed = zipfile.ZipFile(io.BytesIO(_call(f"{url}/jobs/{jid}/parts")))
    except urllib.error.HTTPError as e:
        raise ModelError(f"the splitter server answered {e.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ModelError(f"the splitter server cannot be reached ({type(e).__name__})") from None
    gain = 10 ** (job["report"]["gain_db"] / 20)

    def read(name: str) -> np.ndarray:
        x, rate = sf.read(io.BytesIO(packed.read(f"whole/{name}.wav")), dtype="float32", always_2d=True)
        if rate != SAMPLE_RATE or len(x) != frames:
            raise ModelError("the splitter server's file does not match the song")
        return x / gain
    return {"beat_bass": read("beat_bass"), "melody": read("measuring/melody"), "vocals": read("measuring/vocals"),
            "bass_head": read("measuring/bass")}
