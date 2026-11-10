"""The finished mix's shape for the Ready page (shape.py, GET /api/jobs/{id}/shape): coarse band levels of the real mix, made
once when the mix is rendered and stored in the job; the request only reads it. Only to the owner, no audio."""
from __future__ import annotations

import base64
import io
import json
import shutil
import subprocess
import wave

import numpy as np
import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import shape  # noqa: E402
from test_lean_web import THREE, FakeEngine, make_client, post, sign_in, wait_for  # noqa: E402


def tone_then_tone(seconds=120, rate=shape.RATE):
    """A low tone for the first half, a high one for the second."""
    t = np.arange(seconds * rate) / rate
    return np.where(t < seconds / 2, np.sin(2 * np.pi * 60 * t), np.sin(2 * np.pi * 3000 * t)).astype(np.float32) * .5


def test_levels_follow_where_the_energy_is_and_have_a_fixed_size():
    lv = shape.levels(tone_then_tone())
    assert lv.shape == (shape.COLUMNS, shape.BANDS) and lv.dtype == np.uint8
    first, second = lv[: shape.COLUMNS // 2 - 4], lv[shape.COLUMNS // 2 + 4:]
    assert first[:, 1].mean() > first[:, -1].mean() + 100          # lows lit, highs dark
    assert second[:, -1].mean() > second[:, 1].mean() + 100        # and the other way round
    assert len(json.dumps(shape.pack(lv, 120))) < 12_000           # bounded, whatever the mix's length


def test_the_accumulator_holds_a_fixed_amount_whatever_the_length():
    acc = shape.Accumulator(4 * 3600 * shape.RATE)          # a four-hour mix
    block = np.zeros(32768, np.float32)
    for _ in range(200):
        acc.feed(block)
    assert acc.buf.size < shape.FFT and acc.sum.shape == (shape.COLUMNS, shape.BANDS)


def test_too_short_is_refused():
    with pytest.raises(ValueError):
        shape.levels(np.zeros(100, np.float32))


class RealMixEngine(FakeEngine):
    """The fake engine, but its mix.mp3 is real audio (a WAV in that name: ffmpeg reads it by its content)."""

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(shape.RATE)
            w.writeframes((tone_then_tone() * 32767).astype(np.int16).tobytes())
        (out / "mix.mp3").write_bytes(buf.getvalue())
        rep["duration_s"] = 120.0
        (out / "mix_report.json").write_text(json.dumps(rep))
        return rep


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_the_shape_is_stored_at_finish_and_only_the_owner_reads_it(tmp_path, monkeypatch):
    client, app = make_client(tmp_path, RealMixEngine())
    with client:
        jid = post(client, THREE).json()["id"]
        stranger = TestClient(app)
        assert stranger.get(f"/api/jobs/{jid}/shape").status_code == 401
        sign_in(stranger, name="Someone Else", email="else@example.com", phone="+971501234568")
        job = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert job["status"] == "done", job.get("error")
        stored = job["result"]["mix_shape"]
        assert stored["bands"] == shape.BANDS and stored["columns"] == shape.COLUMNS
        assert len(base64.b64decode(stored["data"])) == shape.BANDS * shape.COLUMNS
        assert "mix_shape" not in client.get(f"/api/jobs/{jid}").text          # not in the job's public answer

        def no_decoding(*a, **k):
            raise AssertionError("a request decoded audio")
        monkeypatch.setattr(subprocess, "Popen", no_decoding)
        monkeypatch.setattr(subprocess, "run", no_decoding)
        r = client.get(f"/api/jobs/{jid}/shape")
        assert r.status_code == 200 and r.json() == stored and "no-store" in r.headers["cache-control"]
        assert stranger.get(f"/api/jobs/{jid}/shape").status_code == 404          # the same answer as no such mix
        assert client.get("/api/jobs/" + "0" * 32 + "/shape").status_code == 404


def test_a_mix_that_is_not_audio_still_goes_out_without_a_shape(tmp_path):
    client, _ = make_client(tmp_path, FakeEngine())          # its mix.mp3 is not audio
    with client:
        jid = post(client, THREE).json()["id"]
        job = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert job["status"] == "done" and job["result"]["mix_shape"] is None
        assert client.get(f"/api/jobs/{jid}/shape").status_code == 204          # nothing to draw; the page keeps its landscape
