"""The lyric video as a job option: off by default, never costs the mix, gone with the mix, no lyric text on disk."""
from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image

from test_lean_web import ORDER, THREE, FakeEngine, make_client, post, wait_for


class VideoEngine(FakeEngine):
    def __init__(self, fail: bool = False, **kw):
        super().__init__(**kw)
        self.fail = fail
        self.video_calls = []

    def lyric_video(self, out, tracks, *, mode, image, titles, progress, should_stop):
        self.video_calls.append({"mode": mode, "image": image, "titles": titles})
        if self.fail:
            raise OSError("the words were: secret lyric")
        progress(0.5)
        (Path(out) / "lyric_video.mp4").write_bytes(b"\x00\x00\x00\x18ftypisom" + b"0" * 2000)
        return {"mode": mode, "words_on_screen": 12, "counts": {"hidden_low_confidence_words": 3}, "songs": []}


def _png(size=(64, 64)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", size, (20, 30, 40)).save(b, "PNG")
    return b.getvalue()


def _run(client, *, files=THREE, **extra):
    r = post(client, files, minutes="30", **extra)
    assert r.status_code == 201, r.text
    jid = r.json()["id"]
    return jid, wait_for(client, jid, lambda j: j["status"] in ("done", "failed", "review"))


def _public(client, jid):
    return client.get(f"/api/jobs/{jid}").json()


def test_off_by_default(tmp_path):
    eng = VideoEngine()
    client, _ = make_client(tmp_path, eng)
    with client:
        jid, job = _run(client)
        assert job["status"] == "done" and not eng.video_calls
        assert "video" not in job["stages"] and job["progress"] == 1.0
        assert "video" not in _public(client, jid)
        assert client.get(f"/api/jobs/{jid}/lyric_video.mp4").status_code == 409


def test_asked_for_it_gets_it_with_the_process_hidden(tmp_path):
    eng = VideoEngine()
    client, _ = make_client(tmp_path, eng)
    with client:
        jid, job = _run(client, lyric_video="1")
        assert job["status"] == "done" and eng.video_calls[0]["mode"] == "reference"
        assert job["stages"]["video"]["state"] == "done" and job["progress"] == 1.0
        pub = _public(client, jid)
        assert pub["video"]["url"].endswith("lyric_video.mp4")
        assert "stages" not in pub and "lyric_video" not in pub
        r = client.get(pub["video"]["url"])
        assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"


def test_listen_source_reaches_the_engine_and_a_bad_source_is_refused(tmp_path):
    eng = VideoEngine()
    client, _ = make_client(tmp_path, eng)
    with client:
        _run(client, lyric_video="1", lyric_source="listen")
        assert eng.video_calls[0]["mode"] == "listen"
        assert post(client, THREE, minutes="30", lyric_video="1", lyric_source="guess").status_code == 400


def test_a_failed_video_never_costs_the_mix_and_its_message_stays_out_of_the_record(tmp_path):
    eng = VideoEngine(fail=True)
    client, app = make_client(tmp_path, eng)
    with client:
        jid, job = _run(client, lyric_video="1")
        assert job["status"] == "done" and job["stages"]["video"]["state"] == "failed"
        pub = _public(client, jid)
        assert "video" not in pub and any("lyric video could not be made" in n for n in pub["notes"])
        assert client.get(pub["mix"]["url"]).status_code == 200
        record = app.state.manager.job_dir(jid).joinpath("job.json").read_text(encoding="utf-8")
        assert "secret lyric" not in record


def test_a_picture_is_checked_by_content_then_passed_on_then_deleted_with_the_songs(tmp_path):
    eng = VideoEngine()
    client, app = make_client(tmp_path, eng)
    with client:
        def send(picture: bytes):
            files = [("files", (n, d, "audio/mpeg")) for n, d in THREE]
            files.append(("lyric_image", ("me.png", picture, "image/png")))
            return client.post("/api/jobs", data={"minutes": "30", "request": "", **ORDER, "lyric_video": "1"}, files=files)

        r = send(_png())
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "done" and j.get("songs_deleted_at"))
        assert Path(eng.video_calls[0]["image"]).name == "lyric_image.png"
        jd = app.state.manager.job_dir(jid)
        assert (jd / "out" / "lyric_video.mp4").is_file() and (jd / "out" / "mix.mp3").is_file()
        assert not (jd / "lyric_image.png").exists()
        assert send(b"not a picture at all").status_code == 415


def test_the_job_record_holds_counts_not_lyrics(tmp_path):
    eng = VideoEngine()
    client, app = make_client(tmp_path, eng)
    with client:
        jid, _ = _run(client, lyric_video="1")
        rec = json.loads(app.state.manager.job_dir(jid).joinpath("job.json").read_text(encoding="utf-8"))
        assert rec["lyric_video"]["report"]["words_on_screen"] == 12


def test_real_engine_has_the_stage():
    from djai.lean.web.jobs import LeanEngine
    assert callable(LeanEngine().lyric_video)
