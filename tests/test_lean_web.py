"""Web app tests (FastAPI TestClient). The heavy pipeline (ffprobe, stems,
analysis, key/energy profiles, rendering) is replaced by ``FakeEngine``; job
queue, persistence, request parsing, set planning (real ``setplan.plan_order``),
tracklist building and the HTTP layer are real."""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.decode_check import DecodeFault  # noqa: E402
from djai.lean.web.app import READS_PER_HOUR, create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from djai.lean.web.planning import build_tracklist, plan_set  # noqa: E402
from djai.lean.web.util import display_title, json_safe, sanitize_filename, sniff_audio  # noqa: E402
from djai.lean.web.request_parse import parse_request  # noqa: E402

MP3 = b"ID3\x03\x00\x00\x00\x00\x00\x00"
CREATE_JS = Path(__file__).resolve().parents[1] / "site-v3" / "src" / "app" / "create.js"          # the order page's script (site-v3; built into static/site/)


def song(bpm=120, dur=200, energy=0.5, tag="", chorus=2) -> bytes:
    return MP3 + f"BPM={bpm};DUR={dur};EN={energy};CH={chorus};{tag}".encode() + b"\x00" * 256


def corrupt(tag="") -> bytes:
    """An upload with valid magic bytes that has no audio in it: accepted, then refused by the probe."""
    return MP3 + f"not audio;{tag}".encode() + b"\x00" * 256


def _field(data: bytes, key: str, cast=float):
    m = re.search(rf"{key}=([0-9.]+)".encode(), data)
    return cast(m.group(1)) if m else None


def critic_report(score, verdict, findings=()):
    """Shape of ``djai.lean.ears.critique`` output (the fields the web app reads)."""
    fd = [{"critic": c, "code": code, "time_s": t, "timestamp": f"{int(t // 60)}:{t % 60:05.2f}",
           "severity": sev, "title": f"{code} title", "note": f"{code} producer note", "evidence": {"x": 1}}
          for c, code, t, sev in findings]
    return {"score": score, "verdict": verdict, "worst_severity": max((f["severity"] for f in fd), default=0.0),
            "counts": {}, "findings": fd, "errors": {}, "elapsed_s": 0.1}


class FakeEngine:
    """Stands in for LeanEngine."""

    def __init__(self, gate: threading.Event | None = None, critique=None):
        self.gate = gate
        self.separated, self.analyzed, self.rendered = [], [], []
        self.played_dirs, self.critiqued = [], []
        # report of the fake ears critic (dict), an exception to raise, or a callable(out)
        self.critique_result = critique if critique is not None else critic_report(9.6, "pass")

    def probe(self, path):
        dur = _field(Path(path).read_bytes(), "DUR")
        if dur is None:                       # same failure as LeanEngine.probe (ffprobe finds no duration)
            raise ValueError("not a readable audio file")
        return dur

    def separate(self, source, track_dir, duration_s, *, log, progress):
        self.separated.append(Path(track_dir).name)
        log("fake separation")
        progress(0.5)
        return {"stems": "mega"}

    def analyze(self, source, track_dir):
        p = Path(track_dir) / "analysis.json"
        data = Path(source).read_bytes()
        n = _field(data, "CH", int)
        rec = {"source": {"path": str(source), "sha256": Path(track_dir).name},
               "grid": {"bpm": _field(data, "BPM"), "bars": [i * 2.0 for i in range(100)]},
               "chorus": {"occurrences": [{"start_bar": 16 * k, "end_bar": 16 * k + 16} for k in range(1, n + 1)]},
               "first_vocal_bar": 8, "energy": _field(data, "EN")}
        p.write_text(json.dumps(rec))
        self.analyzed.append(Path(track_dir).name)
        return rec

    def profile(self, song_id, work_root):
        rec = json.loads((Path(work_root) / "tracks" / song_id / "analysis.json").read_text())
        # deliberately wrong id/title: the job's own titles must win
        return {"id": "99", "title": "stale", "bpm": rec["grid"]["bpm"], "energy": rec["energy"],
                "camelot": "8A", "key": "A minor", "key_conf": 0.2}

    def played_minutes(self, record, work_dir=None):
        self.played_dirs.append(work_dir)
        return 1.7          # a real song plays 1.7 min on average before the overlaps (docs/length-calibration.json)

    def critique(self, out, work_dirs):
        # the critic runs before the intermediates are deleted
        assert (Path(out) / "mix.wav").exists() and (Path(out) / "decks").is_dir()
        self.critiqued.append((Path(out), [Path(w) for w in work_dirs]))
        r = self.critique_result
        if isinstance(r, Exception):
            raise r
        return r(out) if callable(r) else r

    def render(self, songs, work, out):
        out.mkdir(parents=True, exist_ok=True)
        names = [p.stem for p in songs]
        for i, n in enumerate(names):
            print(f"prepared {i + 1}/{len(names)} {n}", flush=True)
            if self.gate is not None and i == 0:
                assert self.gate.wait(60)
        events, t = [], 0.0
        for i, n in enumerate(names):
            events.append({"deck": n, "event": "enter", "output_s": t, "global_bar": 0, "first_prepared_bar": 0})
            if i < len(names) - 1:
                ex = t + 118.0          # every track is audible for at most 120 s (owner, 3 Dec 2026)
                events.append({"deck": n, "event": "echo_out_and_riser", "riser": "x", "output_s": ex - 2, "bar_s": 2})
                events.append({"deck": n, "event": "exit_after_chorus2", "output_s": ex, "overlap_start_s": ex - 16})
                t = ex + 16
        rep = {"duration_s": t + 118.0, "events": events, "master": {"uniform_gain_db": -6.0},
               "tracks": [{"name": n, "bpm": 120.0} for n in names]}
        (out / "mix_report.json").write_text(json.dumps(rep))
        (out / "mix.mp3").write_bytes(MP3 + b"\xff\xfb" * 5000)
        (out / "mix.wav").write_bytes(b"RIFF....WAVE")
        (out / "decks").mkdir(exist_ok=True)
        self.rendered.append(names)
        return rep


def make_client(tmp_path, engine=None, **kw):
    settings = Settings(data_dir=tmp_path / "data", **kw)
    app = create_app(settings, engine or FakeEngine())
    client = TestClient(app)
    sign_in(client)
    return client, app


def sign_in(client, name="Test Client", email="client@example.com", phone="+971501234567"):
    """Orders need a signed-in account (accounts.py, A1): an account with these details, its session cookie and
    the CSRF token every signed-in POST sends (security.py). The real flow is in test_lean_web_accounts.py."""
    accounts, email = client.app.state.accounts, email.casefold()
    account = accounts.by_email(email) or accounts.finish(
        "signup", {"name": name, "phone": phone, "email": email, "privacy_version": "2026-11-09",
                   "accepted_at": accounts.clock()}, email)
    from djai.lean.web.security import CSRF_COOKIE, SESSION_COOKIE
    client.cookies.delete(SESSION_COOKIE)
    client.cookies.set(SESSION_COOKIE, accounts.open_session(account["id"]))
    try:
        token = client.cookies.get(CSRF_COOKIE)          # one the page already gave this client
    except Exception:          # noqa: BLE001 - httpx: more than one
        token = None
    if not token:
        token = "test-csrf"
        client.cookies.set(CSRF_COOKIE, token)
    client.headers["X-CSRF-Token"] = token
    return account


def detail(client, job_id):
    """The whole job, as ``GET /api/admin/jobs/{id}`` shows it (customers see ``views.public_job``)."""
    return client.app.state.manager.get(job_id)


def keep_songs(manager, job):
    """A stand-in for ``retention.delete_songs`` that leaves every file on disk but lets the job be ready."""
    if job["status"] == "delivering":
        manager._publish(job)
    return False


def wait_for(client, job_id, pred, timeout=30.0):          # a ceiling, not a wait: a loaded runner is slow
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = detail(client, job_id)
        sending = (j.get("delivery") or {}).get("state") == "pending" and not j["delivery"]["attempts"]
        if pred(j) and not sending:          # "done" comes just before the first email attempt
            return j
        time.sleep(0.02)
    raise AssertionError(f"timeout; last state {j['status']} {j['stage']} {j.get('error')}")


from djai.lean.web.statements import sha256 as _sha, shown as _shown  # noqa: E402
SHOWN = _sha(_shown(24))
ORDER = {"version": "explicit", "rights": "1", "age": "1", "terms": "1", "residence": "1", "statements_sha256": SHOWN, "name": "Test Client", "email": "client@example.com"}


def post(client, files, request="", **extra):
    """Order with the required fields (rights, name, email; see test_lean_web_business.py)."""
    return client.post("/api/jobs", data={"request": request, **ORDER, **extra},
                       files=[("files", (name, data, "audio/mpeg")) for name, data in files])


THREE = [("01. Alpha_-_Song (Official Video).mp3", song(118, energy=0.3, tag="a")),
         ("Beta Track.mp3", song(120, energy=0.6, tag="b")),
         ("Gamma.mp3", song(122, energy=0.9, tag="c"))]


# ---------------------------------------------------------------- HTTP flow

def test_index_and_config(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        r = client.get("/", follow_redirects=False)          # the front door is the site's Create page (Stripe returns to /#job=…)
        assert r.status_code == 307 and r.headers["location"] == "/create/"
        r = client.get("/create/")
        assert r.status_code == 200 and "Start a mix" in r.text and "text/html" in r.headers["content-type"]
        c = client.get("/api/config").json()
        assert c["allowed_extensions"] == [".mp3", ".wav", ".m4a", ".flac"]
        assert c["zip_accepted"] is True and "stages" not in c and "mvsep_enabled" not in c


def test_job_runs_to_done_with_tracklist_and_download(tmp_path):
    eng = FakeEngine()
    client, app = make_client(tmp_path, eng)
    with client:
        r = post(client, THREE, request="start with beta track, end calm")
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        assert re.fullmatch(r"[0-9a-f]{32}", jid)
        job = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert job["status"] == "done", job.get("error")
        assert all(s["state"] == "done" and s["progress"] == 1.0 for s in job["stage_list"])
        assert job["progress"] == 1.0
        assert job["request"]["shape"] == "descend" and job["request"]["start"] == "02"
        assert job["quality"]["status"] == "checked" and job["quality"]["headline"] == "Excellent"
        assert "review" not in job                              # internal critic record not served
        assert json.loads((tmp_path / "data" / "jobs" / jid / "job.json").read_text())["review"]["score"] == 9.6
        res = job["result"]
        assert res["order"][0] == "02"                         # requested opener
        assert [t["title"] for t in res["tracklist"]][0] == "Beta Track"
        titles = {t["title"] for t in res["tracklist"]}
        assert titles == {"Alpha - Song", "Beta Track", "Gamma"}  # display titles from filenames
        assert [t["start_s"] for t in res["tracklist"]] == [0.0, 134.0, 268.0]
        assert res["transitions"][0]["start"] == "1:42" and res["transitions"][0]["end"] == "1:58"
        assert res["duration"] == "6:26"
        assert res["download_url"] == f"/api/jobs/{jid}/mix.mp3"
        m = client.get(res["download_url"])
        assert m.status_code == 200 and m.headers["content-type"] == "audio/mpeg"
        assert m.content.startswith(b"ID3")
        part = client.get(res["download_url"], headers={"Range": "bytes=0-99"})
        assert part.status_code == 206 and len(part.content) == 100
        assert "attachment" in client.get(res["download_url"] + "?download=1").headers["content-disposition"]
        jd = tmp_path / "data" / "jobs" / jid
        # DJAI-157: originals and intermediates removed; plan written
        assert not (jd / "uploads").exists()
        assert not (jd / "out" / "mix.wav").exists() and not (jd / "out" / "decks").exists()
        assert json.loads((jd / "out" / "set_plan.json").read_text())["order"] == res["order"]
        assert any("prepared 3/3" in line for line in job["log"])     # engine stdout captured
        assert json.loads((jd / "job.json").read_text())["status"] == "done"


def test_status_progression_and_render_progress(tmp_path):
    gate = threading.Event()
    client, _ = make_client(tmp_path, FakeEngine(gate))
    with client:
        jid = post(client, THREE).json()["id"]
        j = wait_for(client, jid, lambda j: j["stage"] == "rendering" and "prepared 1" in
                     (j["stages"]["rendering"]["detail"] or ""))
        assert j["status"] == "running"
        assert [j["stages"][s]["state"] for s in ("upload", "stems", "analysis", "planning")] == ["done"] * 4
        assert j["stages"]["rendering"]["state"] == "running"
        assert 0 < j["stages"]["rendering"]["progress"] < 1
        assert 0.6 < j["progress"] < 1.0
        assert j["result"] is None
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 409
        gate.set()
        assert wait_for(client, jid, lambda j: j["status"] != "running")["status"] == "done"


def test_duplicate_uploads_collapse_and_same_song_twice_is_rejected(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        r = post(client, [("a.mp3", THREE[0][1]), ("b.mp3", THREE[0][1])])
        assert r.status_code == 400 and "same song" in r.json()["detail"]
        r = post(client, [THREE[0], ("copy.mp3", THREE[0][1]), THREE[1]])
        assert r.status_code == 201 and len(r.json()["job"]["tracks"]) == 0 and len(detail(client, r.json()["id"])["songs"]) == 2


# ---------------------------------------------------------------- validation

def test_validation_errors(tmp_path):
    client, _ = make_client(tmp_path, max_file_mb=0.001)          # ~1 KB per file
    with client:
        assert client.post("/api/jobs", data={}).status_code == 400            # no files
        assert post(client, THREE[:1]).status_code == 400                                       # one song
        r = post(client, [("a.mp3", song()), ("evil.exe", b"MZ" + b"\x00" * 50)])
        assert r.status_code == 415 and "evil.exe" in r.json()["detail"]
        r = post(client, [("a.mp3", song()), ("b.txt.mp3", b"just text, not audio")])
        assert r.status_code == 415 and "does not look like" in r.json()["detail"]
        r = post(client, [("a.mp3", song()), ("big.mp3", MP3 + b"\x00" * 5000)])
        assert r.status_code == 413
        assert post(client, THREE[:2], request="x" * 1001).status_code == 400
        assert post(client, [("a.mp3", song()), ("empty.wav", b"")]).status_code == 400
        # failed uploads leave nothing behind
        assert list((tmp_path / "data" / "jobs").iterdir()) == []


def test_total_size_limit_by_content_length(tmp_path):
    client, _ = make_client(tmp_path, max_total_mb=0.5)
    with client:
        big = MP3 + b"\x00" * (2 * 1024 * 1024)
        r = post(client, [("a.mp3", big), ("b.mp3", big + b"1")])
        assert r.status_code == 413


def test_unknown_and_malformed_job_ids(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        assert client.get("/api/jobs/" + "0" * 32).status_code == 404
        assert client.get("/api/jobs/..%2F..%2Fetc").status_code == 404
        assert client.get("/api/jobs/not-a-job/mix.mp3").status_code == 404


class TempoCutEngine(FakeEngine):
    """FakeEngine that reports ``tempo_cuts`` like mix.render does for a join over 10 BPM."""

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        bpm = [_field(Path(p).read_bytes(), "BPM") for p in songs]
        rep["tempo_cuts"] = [{"from": a.stem, "to": b.stem, "cut_s": 150.0, "exit_bpm": x, "entry_bpm": y}
                             for a, b, x, y in zip(songs, songs[1:], bpm, bpm[1:]) if abs(x - y) > 10]
        (out / "mix_report.json").write_text(json.dumps(rep))
        return rep


def test_songs_refused_in_pipeline_are_reported(tmp_path):
    """DJAI-064: only a song that cannot be used is left out. A song far off in tempo
    still plays, joined by a tempo cut the client is told about."""
    client, _ = make_client(tmp_path, TempoCutEngine(), max_song_minutes=10)
    files = THREE + [("Too Long.mp3", song(dur=1200, tag="long")),
                     ("No Chorus.mp3", song(chorus=0, tag="nc")),
                     ("Corrupt.mp3", corrupt("bad")),
                     ("Too Fast.mp3", song(bpm=175, tag="fast"))]
    with client:
        jid = post(client, files).json()["id"]
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        res = j["result"]
        reasons = {s["title"]: s["reason"] for s in res["skipped"]}
        assert set(reasons) == {"Too Long", "Corrupt"}              # DJAI-658: over the stated limit, or not audio
        assert "longer than 10 minutes" in reasons["Too Long"]
        assert "could not read the audio" in reasons["Corrupt"]
        assert {t["title"] for t in res["tracklist"]} == {"Alpha - Song", "Beta Track", "Gamma", "Too Fast", "No Chorus"}
        assert [(p["title"], p["reason"]) for p in res["played_plain"]] == [("No Chorus", "no chorus found")]
        # the real planner placed it with one tempo cut; the render's cut reaches the client in words
        plan = json.loads((tmp_path / "data" / "jobs" / jid / "out" / "set_plan.json").read_text())["plan"]
        assert plan["unplaced"] == [] and len(plan["tempo_cuts"]) == 1
        (cut_note,) = [n for n in res["transition_notes"] if "too far apart in tempo" in n]
        assert "Too Fast" in cut_note and "175" in cut_note
        for title in reasons:
            assert any(n.startswith(f'"{title}" is not in the mix') for n in res["transition_notes"])
        assert cut_note in res["note"]


def test_order_is_refused_when_no_song_can_be_read(tmp_path):
    """The length is estimated from the songs, so an order with nothing readable cannot be priced: refused before
    any payment, and nothing is kept."""
    eng = FakeEngine()
    client, _ = make_client(tmp_path, eng)
    with client:
        r = post(client, [("a.mp3", corrupt("x")), ("b.mp3", corrupt("y"))])
        assert r.status_code == 400 and "Fewer than 2" in r.json()["detail"]
        assert not eng.separated and not eng.rendered
        assert list((tmp_path / "data" / "jobs").iterdir()) == []


# ---------------------------------------------------------------- persistence

def test_restart_reports_status_and_marks_interrupted(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "done")
    # a job that was running when the server died
    ghost = "f" * 32
    gd = tmp_path / "data" / "jobs" / ghost
    gd.mkdir(parents=True)
    (gd / "job.json").write_text(json.dumps({"id": ghost, "status": "running", "stage": "analysis", "attempts": 2,
                                             "created_at": time.time(), "stages": {}, "log": [], "songs": []}))
    client2, _ = make_client(tmp_path)
    with client2:
        j = detail(client2, jid)
        assert j["status"] == "done" and j["result"]["tracklist"]
        assert client2.get(f"/api/jobs/{jid}/mix.mp3").status_code == 200
        g = detail(client2, ghost)
        assert g["status"] == "failed" and "restarted" in g["error"]
        assert client2.get(f"/api/jobs/{ghost}").json()["message"] == g["error"]


# ---------------------------------------------------------------- filenames

@pytest.mark.parametrize("raw,expected", [
    ("../../etc/passwd.mp3", "passwd.mp3"),
    ("..\\..\\windows\\evil.wav", "evil.wav"),
    ("/abs/path/song.flac", "song.flac"),
    ("...hidden.mp3", "hidden.mp3"),
    ("a\x00b\x1f.mp3", "ab.mp3"),
    ("ثلاث دقات.mp3", "ثلاث دقات.mp3"),
    ("Sapés comme jamais.m4a", "Sapés comme jamais.m4a"),
    ("we<ird>|na:me?.mp3", "we_ird__na_me_.mp3"),
    ("..", "song"),
    ("....mp3", "song.mp3"),
])
def test_sanitize_filename(raw, expected):
    out = sanitize_filename(raw)
    assert out == expected
    assert "/" not in out and "\\" not in out and not out.startswith(".")


def test_traversal_filename_upload_stays_inside_job(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        r = post(client, [("../../../escape.mp3", song(tag="e")), ("..\\x\\two.mp3", song(tag="f"))])
        assert r.status_code == 201
        jid = r.json()["id"]
        up = tmp_path / "data" / "jobs" / jid / "uploads"
        assert sorted(p.name for p in up.iterdir()) == ["escape.mp3", "two.mp3"]
        assert not (tmp_path / "escape.mp3").exists() and not (tmp_path / "data" / "escape.mp3").exists()
        wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))


def test_display_title_and_sniff():
    assert display_title("03 - Artist_-_Title (Official Music Video).mp3") == "Artist - Title"
    assert display_title("ثلاث دقات.mp3") == "ثلاث دقات"
    assert sniff_audio(b"RIFF\x00\x00\x00\x00WAVEfmt ", ".wav")
    assert sniff_audio(b"fLaC\x00", ".flac")
    assert sniff_audio(b"\x00\x00\x00\x20ftypM4A ", ".m4a")
    assert sniff_audio(b"\xff\xfb\x90\x00", ".mp3")
    assert not sniff_audio(b"<html>", ".mp3")


# ---------------------------------------------------------------- tracklist / planning

def test_build_tracklist_from_mix_report():
    rep = {"duration_s": 429.467, "tracks": [{"name": "16", "bpm": 116.98}, {"name": "19", "bpm": 118.0},
                                             {"name": "14", "bpm": 120.0}],
           "events": [
               {"deck": "16", "event": "echo_out_and_riser", "output_s": 145.46},
               {"deck": "16", "event": "enter", "output_s": 0.0},
               {"deck": "16", "event": "exit_after_chorus2", "output_s": 147.507, "overlap_start_s": 131.165},
               {"deck": "19", "event": "enter", "output_s": 131.165},
               {"deck": "19", "event": "exit_after_chorus2", "output_s": 277.333, "overlap_start_s": 261.199},
               {"deck": "14", "event": "enter", "output_s": 261.199}]}
    songs = {"16": {"title": "Say It Right"}, "19": {"title": "3 Daqat"}, "14": {"title": "Sapés comme jamais"}}
    r = build_tracklist(rep, ["16", "19", "14"], songs, {"19": {"camelot": "8A"}})
    assert [t["title"] for t in r["tracklist"]] == ["Say It Right", "3 Daqat", "Sapés comme jamais"]
    assert [t["start"] for t in r["tracklist"]] == ["0:00", "2:11", "4:21"]
    assert r["tracklist"][1]["key"] == "8A" and r["tracklist"][0]["bpm"] == 117.0
    assert r["tracklist"][2]["end_s"] == pytest.approx(429.467)
    assert [(t["start"], t["end"]) for t in r["transitions"]] == [("2:11", "2:28"), ("4:21", "4:37")]
    assert r["duration"] == "7:09"


def _profiles(*spec):
    return [{"id": f"{i + 1:02d}", "bpm": b, "energy": e, "camelot": "8A", "key_conf": 0.2}
            for i, (b, e) in enumerate(spec)]


def test_plan_set_minutes_keeps_requested_end_song():
    profs = _profiles((118, 0.2), (119, 0.4), (120, 0.6), (121, 0.8), (122, 0.9))
    played = {p["id"]: 3.0 for p in profs}
    r = plan_set(profs, played, shape="build", start=None, end="01", minutes=7)
    assert r["order"][-1] == "01" and 2 <= len(r["order"]) <= 3
    assert all(d["id"] not in r["order"] for d in r["dropped"])
    full = plan_set(profs, played, shape="build", start=None, end=None, minutes=None)
    assert full["order"] == ["01", "02", "03", "04", "05"]           # energy builds up
    desc = plan_set(profs, played, shape="descend", start=None, end=None, minutes=None)
    assert desc["order"][0] == "05" and desc["order"][-1] == "01"


def test_json_safe_replaces_infinities():
    out = json_safe({"a": float("-inf"), "b": [1.0, float("nan")], "c": Path("/x")})
    assert out == {"a": None, "b": [1.0, None], "c": str(Path("/x"))}
    json.dumps(out, allow_nan=False)


# ---------------------------------------------------------------- request parsing

TITLES = {"01": "Akon - Say It Right", "02": "3 Daqat", "03": "Sapés comme jamais", "04": "Blinding Lights"}


@pytest.mark.parametrize("text,shape,start,end", [
    ("", "build", None, None),
    ("make it build up", "build", None, None),
    ("low to high", "build", None, None),
    ("high to low", "descend", None, None),
    ("start high energy, end calm", "descend", None, None),
    ("calm ending please", "descend", None, None),
    ("Start with high energy and end with something calm", "descend", None, None),
    ("peak in the middle", "build", None, None),
    ("keep my order", "build", None, None),
    ("start with say it right", "build", "01", None),
    ("end with sapes comme jamais", "build", None, "03"),
    ('start with "3 Daqat" and end with blinding lights', "build", "02", "04"),
    ("play blinding lights last", "build", None, "04"),
    ("song 2 first, wind down at the end", "descend", "02", None),
    ("start with blinding lite, end with a peak", "build", "04", None),
    ("start calm, end high", "build", None, None),
])
def test_parse_request(text, shape, start, end):
    r = parse_request(text, TITLES)
    assert (r["shape"], r["start"], r["end"]) == (shape, start, end)
    assert r["understood"]


def test_parse_request_reports_unmatched_song_and_minutes():
    r = parse_request("start with some unknown tune, 45 minutes", TITLES)
    assert r["start"] is None and any("unknown tune" in w for w in r["warnings"])
    assert r["minutes"] == 45
    assert parse_request("a 1 hour mix", TITLES)["minutes"] == 60


def test_parse_endpoint_and_a_length_in_the_text_does_not_set_the_length(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        r = client.post("/api/parse", json={"text": "end with gamma", "titles": [n for n, _ in THREE]}).json()
        assert r["end"] == "03" and r["end_title"] == "Gamma"
        tempo = client.post("/api/parse", json={"text": "make it fast", "titles": []}).json()
        assert tempo["tempo_ours"] is True and any("sets the tempo" in w for w in tempo["warnings"])
        r = post(client, THREE[:2], request="about 20 minutes")          # the length comes from the songs, not the text
        assert r.status_code == 201 and r.json()["quote"]["minutes"] != 20


@pytest.mark.parametrize("path,body", [
    ("/api/parse", {"text": "low to high", "titles": []}),
    ("/api/quote", {"song_seconds": [200, 210, 220]}),
])
def test_quote_and_parse_answer_429_past_the_hourly_limit(tmp_path, path, body):
    client, _ = make_client(tmp_path)
    with client:
        answers = [client.post(path, json=body).status_code for _ in range(READS_PER_HOUR + 1)]
        assert answers[:READS_PER_HOUR] == [200] * READS_PER_HOUR and answers[-1] == 429


def test_a_429_on_the_preview_does_not_block_the_order(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        quote = {"song_seconds": [200, 210, 220]}
        assert [client.post("/api/quote", json=quote).status_code for _ in range(READS_PER_HOUR + 1)][-1] == 429
        r = post(client, THREE)                  # no quote_total sent: the server prices the order itself
        assert r.status_code == 201 and r.json()["quote"]["minutes"]


class Balky(FakeEngine):
    """A renderer that cannot play song 02's edit; told to play it plainly, it can (or never, with ``always``)."""

    def __init__(self, always=False, **kw):
        super().__init__(**kw)
        self.always, self.asked = always, []

    def render(self, songs, work, out, version=None, plain=None, fade_all=False):
        self.asked.append((sorted(plain or {}), fade_all))
        if self.always or "02" not in (plain or {}):
            raise ValueError("02: only 3 bars between entry and exit")
        return super().render(songs, work, out)


def test_a_song_the_renderer_refuses_plays_plainly_instead_of_being_dropped(tmp_path):
    eng = Balky()
    client, _ = make_client(tmp_path, eng)
    with client:
        j = wait_for(client, post(client, THREE).json()["id"], lambda j: j["status"] in ("done", "failed"))
    assert j["status"] == "done", j["error"]
    assert len(j["result"]["tracklist"]) == 3 and j["result"]["skipped"] == []
    assert eng.asked == [([], False), (["02"], False)] and [p["id"] for p in j["result"]["played_plain"]] == ["02"]


def test_a_renderer_that_refuses_everything_fails_after_the_all_plain_try(tmp_path):
    eng = Balky(always=True)
    client, _ = make_client(tmp_path, eng)
    with client:
        j = wait_for(client, post(client, THREE).json()["id"], lambda j: j["status"] in ("done", "failed"))
    assert j["status"] == "failed" and "Rendering failed" in j["error"]
    assert eng.asked[-1] == (["01", "02", "03"], True) and len(eng.asked) <= 4


def test_one_song_whose_parts_cannot_be_separated_stays_in_the_mix(tmp_path):
    tried = []

    class OneBad(FakeEngine):
        def separate(self, source, track_dir, duration_s, **kw):
            if Path(track_dir).name == "02":
                tried.append(1)
                raise RuntimeError("bad file")
            return super().separate(source, track_dir, duration_s, **kw)

    eng = OneBad()
    client, _ = make_client(tmp_path, eng)
    with client:
        j = wait_for(client, post(client, THREE).json()["id"], lambda j: j["status"] in ("done", "failed"))
    assert j["status"] == "done", j["error"]
    assert len(j["result"]["tracklist"]) == 3 and "02" not in eng.analyzed
    assert len(tried) == 2                                  # once more on its own before it plays plainly
    assert [p["id"] for p in j["result"]["played_plain"]] == ["02"]


@pytest.mark.parametrize("step", ["probe", "decoded_seconds"])
def test_our_own_decode_failure_fails_the_job_without_blaming_a_song(tmp_path, step):
    class Loaded(FakeEngine):
        priced = False

        def probe(self, path):
            if step == "probe" and self.priced:                # the order's own reading of the lengths went well
                raise DecodeFault("the decoder did not finish (exit -9)")
            return super().probe(path)

        def decoded_seconds(self, path):
            if step == "decoded_seconds":
                raise DecodeFault("the decoder did not finish (exit -9)")
            return FakeEngine.probe(self, path)

        def separate(self, *a, **kw):
            raise AssertionError("no work on a job whose songs could not be read")

    eng = Loaded()
    client, app = make_client(tmp_path, eng)
    submit = app.state.manager.submit

    def priced_then(*a, **kw):
        eng.priced = True
        return submit(*a, **kw)

    app.state.manager.submit = priced_then
    with client:
        j = wait_for(client, post(client, THREE).json()["id"], lambda j: j["status"] in ("done", "failed"))
    assert j["status"] == "failed" and "no fault of theirs" in j["error"]
    assert all(s["status"] != "refused" for s in j["songs"])


def test_an_order_is_asked_to_come_back_when_a_song_cannot_be_read_just_now(tmp_path):
    class Loaded(FakeEngine):
        def probe(self, path):
            raise DecodeFault("the decoder did not finish (TimeoutExpired)")

    client, _ = make_client(tmp_path, Loaded())
    with client:
        r = post(client, THREE)
    assert r.status_code == 503 and "Retry-After" in r.headers
