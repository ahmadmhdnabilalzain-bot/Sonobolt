"""The finished mix's shape for the Ready page (shape.py, GET /api/jobs/{id}/shape): coarse band levels of the real mix,
only to the account that placed the order, no audio."""
from __future__ import annotations

import base64
import io
import shutil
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


def test_levels_follow_where_the_energy_is():
    lv = shape.levels(tone_then_tone())
    assert lv.shape == (shape.COLUMNS, shape.BANDS) and lv.dtype == np.uint8
    first, second = lv[: shape.COLUMNS // 2 - 8], lv[shape.COLUMNS // 2 + 8:]
    assert first[:, 1].mean() > first[:, -2].mean() + 100          # lows lit, highs dark
    assert second[:, -2].mean() > second[:, 1].mean() + 100        # and the other way round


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
        return rep


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_only_the_owner_gets_the_shape_of_a_ready_mix(tmp_path):
    client, app = make_client(tmp_path, RealMixEngine())
    with client:
        jid = post(client, THREE).json()["id"]
        stranger = TestClient(app)
        assert stranger.get(f"/api/jobs/{jid}/shape").status_code == 401
        sign_in(stranger, name="Someone Else", email="else@example.com", phone="+971501234568")
        job = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert job["status"] == "done", job.get("error")
        r = client.get(f"/api/jobs/{jid}/shape")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["bands"] == 24 and body["columns"] == 1024 and abs(body["duration_s"] - 120) < 1
        assert len(base64.b64decode(body["data"])) == 24 * 1024 and "no-store" in r.headers["cache-control"]
        assert stranger.get(f"/api/jobs/{jid}/shape").status_code == 404          # the same answer as no such mix
        assert client.get("/api/jobs/" + "0" * 32 + "/shape").status_code == 404


def test_a_mix_that_is_not_audio_has_no_shape(tmp_path):
    client, _ = make_client(tmp_path, FakeEngine())          # its mix.mp3 is not audio
    with client:
        jid = post(client, THREE).json()["id"]
        assert wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))["status"] == "done"
        assert client.get(f"/api/jobs/{jid}/shape").status_code == 409
