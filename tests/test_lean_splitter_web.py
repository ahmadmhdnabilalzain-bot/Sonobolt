"""The splitter service over HTTP with a fake network and tiny real audio files. Needs ffmpeg; no torch, no weights."""
from __future__ import annotations

import asyncio
import io
import re
import shutil
import threading
import time
import zipfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

pytest.importorskip("fastapi")
import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean import ModelError  # noqa: E402
from djai.lean.splitter_service import model as M  # noqa: E402
from djai.lean.splitter_service.config import Config  # noqa: E402
from djai.lean.splitter_service.jobs import Full, Jobs  # noqa: E402
from djai.lean.splitter_service.web import SendThenForget, create_app  # noqa: E402

pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")
RATE = 44100
KEY = "k" * 32
AUTH = {"Authorization": f"Bearer {KEY}"}


def fake_loader(name, settings, heads):
    def run(chunks):
        return np.stack([0.2 * chunks for _ in heads], 1).astype(np.float32)
    return run


def wav(seconds=3.0, level=0.1, rate=RATE):
    b = io.BytesIO()
    x = level * np.random.default_rng(0).standard_normal((int(seconds * rate), 2))
    sf.write(b, x.astype(np.float32), rate, format="WAV", subtype="FLOAT")
    return b.getvalue()


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def service(tmp_path, make=lambda: M.Separator(loader=fake_loader), clock=time.monotonic, **over):
    cfg = Config(key=KEY, work=tmp_path / "w", **over)
    jobs = Jobs(cfg, make, clock=clock, sweep_every=3600)
    return cfg, jobs, TestClient(create_app(cfg, jobs))


def wait(client, jid):
    for _ in range(600):
        got = client.get(f"/jobs/{jid}", headers=AUTH).json()
        if got["state"] in ("done", "failed"):
            return got
        time.sleep(0.02)
    raise AssertionError("job did not end")


def post(client, body, query=""):
    return client.post("/jobs" + query, content=body, headers=AUTH)


def files(folder):
    return [p for p in folder.rglob("*") if p.is_file()]


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": KEY}])
def test_every_route_needs_the_key(tmp_path, headers):
    _, _, client = service(tmp_path)
    with client:
        for method, url in (("get", "/health"), ("post", "/jobs"), ("get", "/jobs/a"), ("get", "/jobs/a/parts"),
                            ("delete", "/jobs/a")):
            assert client.request(method, url, headers=headers).status_code == 401


def test_key_must_be_long():
    with pytest.raises(ModelError):
        Config.from_env({"SPLITTER_KEY": "short"})


def test_whole_song_then_nothing_is_left(tmp_path):
    cfg, _, client = service(tmp_path)
    with client:
        jid = post(client, wav(rate=48000)).json()["id"]
        got = wait(client, jid)
        assert got["state"] == "done" and got["report"]["parts"][0]["sum_error_db"] < -80
        assert [p.name for p in files(cfg.work)] == ["parts.zip"]                 # the upload is already gone
        z = zipfile.ZipFile(io.BytesIO(client.get(f"/jobs/{jid}/parts", headers=AUTH).content))
        assert sorted(z.namelist()) == [f"whole/{k}.wav" for k in ("beat_bass", "instrumental")]
        info = sf.info(io.BytesIO(z.read("whole/instrumental.wav")))
        assert (info.samplerate, info.subtype, info.frames) == (RATE, "PCM_24", 3 * RATE)
        assert client.get(f"/jobs/{jid}/parts", headers=AUTH).status_code == 404      # deleted after download
        assert files(cfg.work) == []


def test_windows_are_sample_exact_with_one_gain(tmp_path):
    _, _, client = service(tmp_path)
    with client:
        jid = post(client, wav(8, level=0.9), "?windows=0.5-2,4-6.5").json()["id"]
        got = wait(client, jid)
        assert got["report"]["gain_db"] < 0 and all(p["sum_error_db"] < -80 for p in got["report"]["parts"])
        z = zipfile.ZipFile(io.BytesIO(client.get(f"/jobs/{jid}/parts", headers=AUTH).content))
        assert sf.info(io.BytesIO(z.read("window1/beat_bass.wav"))).frames == round(1.5 * RATE)
        assert sf.info(io.BytesIO(z.read("window2/beat_bass.wav"))).frames == round(2.5 * RATE)


@pytest.mark.parametrize("body", [b"not audio at all", b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n",
                                  b"ffconcat version 1.0\nfile /etc/passwd\n"])
def test_bad_upload_fails_plainly_and_is_deleted(tmp_path, body):
    cfg, _, client = service(tmp_path)
    with client:
        jid = post(client, body).json()["id"]
        got = wait(client, jid)
        assert got["state"] == "failed" and "audio" in got["error"] and "passwd" not in got["error"]
        assert files(cfg.work) == []


def test_limits(tmp_path):
    cfg, _, client = service(tmp_path, max_bytes=400_000, max_seconds=2.0)
    with client:
        assert post(client, wav(3)).status_code == 413
        assert post(client, iter([b"x" * 300_000, b"x" * 300_000])).status_code == 413      # no declared length
        assert post(client, b"").status_code == 422
        assert post(client, wav(1), "?windows=5-1").status_code == 422
        assert post(client, wav(1), "?windows=nan-inf").status_code == 422
        assert files(cfg.work) == []
    _, _, client = service(tmp_path, max_seconds=2.0)
    with client:
        assert "longer" in wait(client, post(client, wav(3)).json()["id"])["error"]
        assert "outside" in wait(client, post(client, wav(1), "?windows=5-9").json()["id"])["error"]


def test_bounded_queue_says_busy(tmp_path):
    gate = threading.Event()

    def make():
        gate.wait(20)
        return M.Separator(loader=fake_loader)
    _, _, client = service(tmp_path, make=make, max_waiting=2)
    with client:
        assert client.get("/health", headers=AUTH).json() == {"state": "loading"}
        first = [post(client, wav(1)) for _ in range(2)]
        full = post(client, wav(1))
        assert [r.status_code for r in first] == [202, 202] and full.status_code == 503 and "busy" in full.json()["error"]
        gate.set()
        assert all(wait(client, r.json()["id"])["state"] == "done" for r in first)


def test_uncollected_parts_expire(tmp_path):
    clock = Clock()
    cfg, jobs, client = service(tmp_path, clock=clock)
    with client:
        jid = post(client, wav(1)).json()["id"]
        wait(client, jid)
        clock.now = cfg.keep_seconds - 1
        jobs.expire()
        assert client.get(f"/jobs/{jid}", headers=AUTH).status_code == 200
        clock.now = cfg.keep_seconds
        jobs.expire()
        assert client.get(f"/jobs/{jid}", headers=AUTH).status_code == 404 and files(cfg.work) == []


def test_a_crash_in_the_model_deletes_the_upload_and_leaks_no_name(tmp_path, caplog):
    def broken(name, settings, heads):
        def run(chunks):
            raise RuntimeError("Secret Song Title")
        return run
    cfg, _, client = service(tmp_path, make=lambda: M.Separator(loader=broken))
    with client:
        got = wait(client, post(client, wav(1)).json()["id"])
        assert got["error"] == "the split failed" and files(cfg.work) == []
    assert "Secret" not in caplog.text


def test_model_that_does_not_load(tmp_path):
    def make():
        raise ModelError("no weights")
    _, jobs, client = service(tmp_path, make=make)
    with client:
        jobs.ready.wait(5)
        assert client.get("/health", headers=AUTH).json() == {"state": "broken"}
        assert post(client, wav(1)).status_code == 503


def test_dockerfile_is_pinned_and_holds_no_secret():
    text = (Path(__file__).parents[1] / "deploy" / "splitter" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^FROM python:\d+\.\d+\.\d+-slim-\w+@sha256:[0-9a-f]{64}$", text, re.M)
    assert re.search(r"torch==\d", text) and "constraints-lean.txt" in text and "USER splitter" in text
    assert not re.search(r"^ENV .*SPLITTER_KEY", text, re.M) and "L.fetch(" in text       # weights by hash


def test_a_slow_upload_times_out_and_leaves_nothing(tmp_path):
    cfg, _, client = service(tmp_path, upload_seconds=0.2)

    async def slow():
        yield b"x" * 10
        await asyncio.sleep(5)
        yield b"x"
    with client:
        async def go():
            transport = httpx.ASGITransport(app=client.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://s") as c:
                return await c.post("/jobs", content=slow(), headers=AUTH)
        got = asyncio.run(go())
        assert got.status_code == 408 and files(cfg.work) == []


def test_an_unfinished_upload_holds_no_queue_place(tmp_path):
    gate = threading.Event()

    def make():
        gate.wait(20)
        return M.Separator(loader=fake_loader)
    cfg, jobs, client = service(tmp_path, make=make, max_waiting=1, max_uploads=2)
    with client:
        hanging = jobs.receive(None)
        assert post(client, wav(1)).status_code == 202            # the only queue place was still free
        with pytest.raises(Full):
            jobs.submit(hanging)                                   # complete too late: refused
        assert post(client, wav(1)).status_code == 503
        jobs.drop(hanging.id)
        gate.set()


def test_a_range_is_refused_and_the_parts_stay(tmp_path):
    _, _, client = service(tmp_path)
    with client:
        jid = post(client, wav(1)).json()["id"]
        wait(client, jid)
        got = client.get(f"/jobs/{jid}/parts", headers=AUTH | {"Range": "bytes=0-10"})
        assert got.status_code == 416
        whole = client.get(f"/jobs/{jid}/parts", headers=AUTH)
        assert whole.status_code == 200 and int(whole.headers["content-length"]) == len(whole.content)


@pytest.mark.parametrize("cut_after, forgotten", [(1, False), (99, True)])
def test_parts_are_forgotten_only_after_a_full_send(tmp_path, cut_after, forgotten):
    path = tmp_path / "parts.zip"
    path.write_bytes(b"z" * (3 * SendThenForget.CHUNK))
    calls = []

    async def go():
        left = asyncio.Event()
        sent = []

        async def send(message):
            sent.append(message)
            if len(sent) > cut_after:
                left.set()
                await asyncio.sleep(0)

        async def receive():
            await left.wait()
            return {"type": "http.disconnect"}
        await SendThenForget(path, lambda: calls.append(1))({"type": "http"}, receive, send)
    asyncio.run(go())
    assert bool(calls) is forgotten


def test_delete_during_an_upload_is_refused(tmp_path):
    _, jobs, client = service(tmp_path)
    with client:
        job = jobs.receive(None)
        assert client.delete(f"/jobs/{job.id}", headers=AUTH).status_code == 409
        assert jobs.get(job.id) is not None
