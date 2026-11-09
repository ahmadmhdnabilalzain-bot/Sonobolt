"""Web app: DJ-edit format, client energy shapes and the ears quality gate.

The audio engine is mocked (``FakeEngine`` from ``test_lean_web``); planning uses
the real ``setplan.plan_order``. ``LeanEngine`` adapter tests monkeypatch
``djai.lean.cli`` so no render runs."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.engine import LeanEngine  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from djai.lean.web.planning import opener_hook, plan_set, plan_shape  # noqa: E402
from djai.lean.web.quality import quality_summary  # noqa: E402
from djai.lean.web.request_parse import parse_request  # noqa: E402
from test_lean_web import CREATE_JS, THREE, FakeEngine, sign_in, critic_report, post, song, detail, wait_for  # noqa: E402

TITLES = {"01": "Akon - Say It Right", "02": "3 Daqat", "03": "Sapés comme jamais", "04": "Blinding Lights"}
JARGON = ("flam", "severity", "reject", "verdict", "critic", "revise", "double_bass", "ramp_step", "seam_step", "finding")


def make(tmp_path, engine=None, **kw):
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, **kw)
    client = TestClient(create_app(settings, engine or FakeEngine()))
    sign_in(client)
    return client, settings


def finished(client, jid):
    return wait_for(client, jid, lambda j: j["status"] in ("done", "failed", "review"))


# ---------------------------------------------------------------- request -> shape

@pytest.mark.parametrize("text,shape,open_high,start,end", [
    ("build up", "build", False, None, None),
    ("warm it up slowly", "build", False, None, None),
    ("start calm, end high", "build", False, None, None),
    ("start high", "start_high", False, None, None),
    ("start with a banger", "start_high", False, None, None),
    ("start high and end with a peak", "start_high", False, None, None),
    ("end with a peak", "peak_end", False, None, None),
    ("peak at the end", "peak_end", False, None, None),
    ("end calm", "low_end", False, None, None),
    ("build up and end calm", "low_end", False, None, None),
    ("start high energy, end calm", "low_end", True, None, None),
    ("start high, end calm, end with blinding lights", "low_end", True, None, "04"),
    ("start with say it right and end calm", "low_end", False, "01", None),
    ("warm up then peak then cool down", "peak_middle", False, None, None),
    ("warm up, peak, cool down", "peak_middle", False, None, None),
    ("start calm and end calm", "peak_middle", False, None, None),
    ("high energy to calm", "descend", False, None, None),
    ("descending energy please", "descend", False, None, None),
    ("start with 3 daqat, end with blinding lights", "build", False, "02", "04"),
    ("shape: peak_end", "peak_end", False, None, None),
    ("keep my order, end calm", "as_given", False, None, None),
])
def test_parse_new_shapes(text, shape, open_high, start, end):
    r = parse_request(text, TITLES)
    assert (r["shape"], r["open_high"], r["start"], r["end"]) == (shape, open_high, start, end), r
    assert r["understood"][0].startswith("Energy: ")


def test_parse_shape_text_is_plain_words():
    r = parse_request("start high energy, end calm", TITLES)
    assert "calm ending" in r["shape_text"] and "_" not in r["shape_text"]
    assert parse_request("", TITLES)["open_high"] is False


# ---------------------------------------------------------------- planning

def _profiles(*spec):
    return [{"id": f"{i + 1:02d}", "title": f"s{i + 1}", "bpm": b, "energy": e, "camelot": "8A", "key_conf": 0.2}
            for i, (b, e) in enumerate(spec)]


SIX = _profiles((118, 0.2), (119, 0.35), (120, 0.5), (121, 0.65), (122, 0.8), (123, 0.95))


def test_open_high_puts_the_hook_first_and_ends_calm():
    assert opener_hook(SIX) == "05"                       # second most energetic song
    r = plan_set(SIX, {p["id"]: 3.0 for p in SIX}, shape="low_end", start=None, end=None, minutes=None,
                 open_high=True)
    o = r["order"]
    assert o[0] == "05" and sorted(o) == [p["id"] for p in SIX]
    e = {p["id"]: p["energy"] for p in SIX}
    peak = o.index("06")
    assert peak < len(o) - 1 and e[o[-1]] < e["06"]       # calm ending after the peak
    assert r["plan"]["opener"]["id"] == "05" and not r["plan"]["opener"]["requested"]


def test_open_high_uses_requested_opener():
    r = plan_shape(SIX, shape="low_end", start="04", end=None, open_high=True)
    assert r["order"][0] == "04" and r["opener"]["requested"]


def test_plan_set_passes_client_shape_to_planner():
    calls = []

    def fake(profiles, *, energy_shape, start, end):
        calls.append((energy_shape, start, end))
        return {"order": [p["id"] for p in profiles], "unplaced": []}
    for shape in ("start_high", "peak_end", "low_end", "peak_middle", "descend", "build"):
        plan_set(SIX, {p["id"]: 3.0 for p in SIX}, shape=shape, start=None, end="02", minutes=None,
                 plan_order=fake)
        assert calls[-1] == (shape, None, "02")


def test_short_set_keeps_the_whole_energy_curve():
    played = {p["id"]: 3.0 for p in SIX}
    r = plan_set(SIX, played, shape="build", start=None, end=None, minutes=8)
    assert len(r["order"]) == 3 and r["order"][0] == "01" and r["order"][-1] == "06"   # still builds to the top
    low = plan_set(SIX, played, shape="low_end", start=None, end=None, minutes=11)
    e = {p["id"]: p["energy"] for p in SIX}
    assert "06" in low["order"] and e[low["order"][-1]] < e["06"]                      # calm ending kept
    kept = plan_set(SIX, played, shape="as_given", start=None, end=None, minutes=8)
    assert kept["order"] == ["01", "02", "03"]                                        # upload order: a prefix


# ---------------------------------------------------------------- LeanEngine adapter (no real render)

def test_lean_engine_dj_preset_renders_djedit(monkeypatch, tmp_path):
    from djai.lean import cli
    seen = {}

    def fake_render(args, *a, **kw):
        seen["style"] = args.style
        return {"duration_s": 1.0}
    monkeypatch.setattr(cli, "render_songs", fake_render)
    LeanEngine(0).render([tmp_path / "01.mp3"], tmp_path, tmp_path / "out")
    assert seen["style"] == "djedit"
    monkeypatch.setattr(cli, "build_deck", lambda *a, **kw: None)
    LeanEngine().render_full_songs([tmp_path / "01.mp3"], tmp_path, tmp_path / "out", revise=0)
    assert seen["style"] == "outro"                       # full-songs preset unchanged


def test_lean_engine_played_minutes_uses_djedit_lengths(monkeypatch, tmp_path):
    from djai.lean import cli
    calls = []

    def fake(rec, ov=8, *, style="chorus", work_dir=None):
        calls.append((style, work_dir))
        if style == "djedit":
            raise RuntimeError("edit cannot be planned")
        return 2.5
    monkeypatch.setattr(cli, "played_minutes", fake)
    assert LeanEngine().played_minutes({}, work_dir=tmp_path) == 2.5        # falls back, never fails
    assert calls == [("djedit", tmp_path), ("chorus", None)]


def test_lean_engine_critique_calls_ears(monkeypatch, tmp_path):
    import djai.lean.ears as ears
    seen = {}
    monkeypatch.setattr(ears, "critique", lambda out, work_dirs: seen.update(out=out, w=work_dirs) or {"score": 9})
    assert LeanEngine().critique(tmp_path, [tmp_path / "tracks"])["score"] == 9
    assert seen == {"out": tmp_path, "w": [str(tmp_path / "tracks")]}


# ---------------------------------------------------------------- pipeline

def test_pipeline_uses_djedit_lengths_and_client_shape(tmp_path, monkeypatch):
    from djai.lean import setplan
    shapes = []
    real = setplan.plan_order

    def spy(profiles, **kw):
        shapes.append(kw.get("energy_shape"))
        return real(profiles, **kw)
    monkeypatch.setattr(setplan, "plan_order", spy)
    eng = FakeEngine()
    client, _ = make(tmp_path, eng)
    with client:
        jid = post(client, THREE, minutes="30", request="end with a peak").json()["id"]
        j = finished(client, jid)
        assert j["status"] == "done", j.get("error")
        assert shapes and set(shapes) == {"peak_end"}
        assert j["result"]["shape"] == "peak_end" and "peak" in j["result"]["shape_text"]
        jd = tmp_path / "data" / "jobs" / jid
        assert sorted(Path(w).name for w in eng.played_dirs) == ["01", "02", "03"]
        assert all(Path(w).parent == jd / "work" / "tracks" for w in eng.played_dirs)
        out, work_dirs = eng.critiqued[0]
        assert out == jd / "out" and work_dirs == [jd / "work" / "tracks"]
        plan = json.loads((jd / "out" / "set_plan.json").read_text())
        assert plan["requested"]["shape"] == "peak_end" and plan["requested"]["open_high"] is False


def test_pipeline_start_high_end_calm_opens_with_hook(tmp_path):
    files = [(f"Song {k}.mp3", song(118 + k, energy=e, tag=str(k))) for k, e in enumerate((0.2, 0.4, 0.6, 0.8, 0.95))]
    client, _ = make(tmp_path)
    with client:
        jid = post(client, files, minutes="60", request="start high energy, end calm").json()["id"]
        j = finished(client, jid)
        assert j["status"] == "done", j.get("error")
        assert j["request"]["shape"] == "low_end" and j["request"]["open_high"] is True
        order = j["result"]["order"]
        assert order[0] == "04" and order[-1] != "05"           # 2nd most energetic opens; calm ending


def test_passing_mix_is_delivered_with_friendly_quality(tmp_path):
    client, _ = make(tmp_path)
    with client:
        jid = post(client, THREE).json()["id"]
        j = finished(client, jid)
        assert j["status"] == "done"
        q = j["quality"]
        assert q["status"] == "checked" and q["rating"] == 9.6 and q["out_of"] == 10 and q["notes"] == []
        assert "no noticeable problems" in q["summary"] and "estimate" in q["method"]
        assert "review" not in j


def test_revise_verdict_is_delivered_with_plain_notes(tmp_path):
    rep = critic_report(6.8, "revise", [("beats", "flam", 134.2, 0.62), ("beats", "ramp_step", 140.0, 0.4),
                                        ("clash", "double_bass", 300.0, 0.3)])
    client, _ = make(tmp_path, FakeEngine(critique=rep))
    with client:
        jid = post(client, THREE).json()["id"]
        j = finished(client, jid)
        assert j["status"] == "done"
        q = j["quality"]
        assert q["headline"] == "Good" and q["rating"] == 6.8
        assert q["notes"] == ["Around 2:14: the beats of two songs drift slightly apart during a blend.",
                              "Around 5:00: two songs' vocals or basslines overlap for a moment."]
        text = json.dumps(q).lower()
        assert not any(w in text for w in JARGON)
        stored = json.loads((tmp_path / "data" / "jobs" / jid / "job.json").read_text())["review"]
        assert stored["verdict"] == "revise" and stored["top_findings"][0]["code"] == "flam"
        assert not stored["held"]


@pytest.mark.parametrize("score", [4.2, 6.8])
def test_a_blocking_finding_holds_the_mix_even_when_the_verdict_is_only_revise(tmp_path, score):
    """ENGINE-PLAN: a blocking finding holds the mix, whatever the score: the engine renders once, it does not re-render."""
    rep = {**critic_report(score, "revise", [("levels", "seam_level_step", 181.0, 0.6)]), "blocking": 1}
    client, _ = make(tmp_path, FakeEngine(critique=rep), admin_token="s3cret")
    with client:
        jid = post(client, THREE).json()["id"]
        j = finished(client, jid)
        assert j["status"] == "review" and j["quality"]["status"] == "in_review"
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 409
        assert not any(w in json.dumps(j["quality"]).lower() for w in JARGON)
        assert "blocking" not in json.dumps(j["quality"]).lower()
        stored = json.loads((tmp_path / "data" / "jobs" / jid / "job.json").read_text())["review"]
        assert stored["held"] and stored["blocking"] == 1 and stored["hold_reason"] == "critic blocking finding"


def test_a_revise_with_nothing_blocking_is_still_delivered_and_a_blocker_delivers_when_hold_is_off(tmp_path):
    client, _ = make(tmp_path, FakeEngine(critique={**critic_report(4.2, "revise", [("levels", "seam_level_step", 181.0, 0.4)]), "blocking": 0}))
    with client:
        assert finished(client, post(client, THREE).json()["id"])["status"] == "done"
    rep = {**critic_report(4.2, "revise", [("levels", "seam_level_step", 181.0, 0.6)]), "blocking": 2}
    client, _ = make(tmp_path / "b", FakeEngine(critique=rep), hold_rejected=False)
    with client:
        assert finished(client, post(client, THREE).json()["id"])["status"] == "done"


def test_rejected_mix_is_held_for_review_then_approved(tmp_path):
    rep = critic_report(3.1, "reject", [("beats", "flam", 60.0, 0.95)])
    client, _ = make(tmp_path, FakeEngine(critique=rep), admin_token="s3cret")
    with client:
        jid = post(client, THREE).json()["id"]
        j = finished(client, jid)
        assert j["status"] == "review" and j["expires_at"] is None
        assert j["quality"]["status"] == "in_review" and "team" in j["quality"]["summary"]
        assert not any(w in json.dumps(j["quality"]).lower() for w in JARGON)
        assert "review" not in j
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 409          # not delivered
        assert j["invoice"]["billing"] == "quoted"                               # not finalized
        assert any("quality review" in line for line in j["log"])
        # internal endpoints
        assert client.get("/api/admin/reviews").status_code == 403
        assert client.get("/api/admin/reviews", headers={"X-Admin-Token": "nope"}).status_code == 403
        rv = client.get("/api/admin/reviews", headers={"X-Admin-Token": "s3cret"}).json()["reviews"]
        assert [r["id"] for r in rv] == [jid] and rv[0]["review"]["verdict"] == "reject"
        assert rv[0]["review"]["top_findings"][0]["code"] == "flam"
        r = client.post(f"/api/admin/jobs/{jid}/review", json={"approve": True, "note": "fine on monitors"},
                        headers={"X-Admin-Token": "s3cret"})
        assert r.status_code == 200, r.text
        j = detail(client, jid)
        assert j["status"] == "done" and j["quality"]["status"] == "approved"
        assert j["invoice"]["billing"] == "final" and j["expires_at"]
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 200
        again = client.post(f"/api/admin/jobs/{jid}/review", json={"approve": True},
                            headers={"X-Admin-Token": "s3cret"})
        assert again.status_code == 409


def test_rejected_mix_declined_in_review_fails_and_voids_invoice(tmp_path):
    client, settings = make(tmp_path, FakeEngine(critique=critic_report(2.0, "reject")), admin_token="t")
    with client:
        jid = post(client, THREE).json()["id"]
        assert finished(client, jid)["status"] == "review"
        r = client.post(f"/api/jobs/{jid}/review", json={"approve": False})
        assert r.status_code in (404, 405)                                       # not a public route
        r = client.post(f"/api/admin/jobs/{jid}/review", json={"approve": False}, headers={"X-Admin-Token": "t"})
        assert r.status_code == 200
        j = detail(client, jid)
        assert j["status"] == "failed" and "not be charged" in j["error"]
        assert j["invoice"]["status"] == "void"
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 409


def test_admin_routes_hidden_without_token(tmp_path):
    client, _ = make(tmp_path)
    with client:
        assert client.get("/api/admin/reviews", headers={"X-Admin-Token": ""}).status_code == 404


def test_reject_delivered_when_hold_disabled(tmp_path):
    rep = critic_report(3.5, "reject", [("levels", "seam_step", 200.0, 0.9)])
    client, _ = make(tmp_path, FakeEngine(critique=rep), hold_rejected=False)
    with client:
        j = finished(client, post(client, THREE).json()["id"])
        assert j["status"] == "done"
        assert j["quality"]["headline"] == "Below our usual standard"
        assert j["quality"]["notes"] == ["Around 3:20: the volume changes noticeably between songs."]


def test_critic_failure_holds_by_default_and_can_deliver(tmp_path):
    client, _ = make(tmp_path, FakeEngine(critique=RuntimeError("no mix.wav")))
    with client:
        j = finished(client, post(client, THREE).json()["id"])
        assert j["status"] == "review" and j["quality"]["status"] == "in_review"
        assert any("quality check could not run" in line for line in j["log"])
    client, _ = make(tmp_path / "b", FakeEngine(critique=RuntimeError("boom")), hold_unchecked=False)
    with client:
        j = finished(client, post(client, THREE).json()["id"])
        assert j["status"] == "done" and j["quality"]["status"] == "not_checked"


def test_quality_check_can_be_turned_off(tmp_path):
    eng = FakeEngine()
    client, _ = make(tmp_path, eng, quality_check=False)
    with client:
        j = finished(client, post(client, THREE).json()["id"])
        assert j["status"] == "done" and j["quality"]["status"] == "not_checked"
        assert eng.critiqued == []


def test_review_status_survives_restart(tmp_path):
    client, _ = make(tmp_path, FakeEngine(critique=critic_report(1.0, "reject")))
    with client:
        jid = post(client, THREE).json()["id"]
        assert finished(client, jid)["status"] == "review"
    client2, _ = make(tmp_path)
    with client2:
        j = detail(client2, jid)
        assert j["status"] == "review" and j["quality"]["status"] == "in_review"
        assert client2.get(f"/api/jobs/{jid}/mix.mp3").status_code == 409


def test_quality_summary_without_review():
    assert quality_summary(None)["status"] == "not_checked"


def test_index_shows_state_and_no_percent_and_no_stages(tmp_path):          # owner, 9 Nov 2026: no progress percent
    client, _ = make(tmp_path)
    with client:
        html = CREATE_JS.read_text(encoding="utf-8")          # the order page's script (site-v3/src/app)
        assert "case 'held'" in html and "job.percent" not in html          # the state in words only
        for gone in ("job.quality", "job.stages", "job.log", 'data-stages'):
            assert gone not in html
