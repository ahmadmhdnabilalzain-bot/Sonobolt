"""One mix, no options; every track audible for at most 120 s (owner, 3 Dec 2026: "we wont keep options for the mixes.
the mix should not exceed 2 minutes per track").

Audio is synthetic and short (``test_lean_djedit`` helpers) or mocked (``FakeEngine``); these tests establish the
rule in the plan, the render report and the order API, not musical quality.
"""
from __future__ import annotations

import inspect
import json
import math
import re
from decimal import ROUND_HALF_UP, Decimal
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean import djedit  # noqa: E402
from djai.lean.web import planning, pricing  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_djedit import RATE, _audio, _grid, _sec, _structure  # noqa: E402
from test_lean_web import THREE, FakeEngine, song, wait_for  # noqa: E402
from test_lean_web_business import Clock, LengthEngine, make, order  # noqa: E402


# ---------------------------------------------------------------- the limit is one number

def test_the_limit_is_120_seconds_everywhere():
    assert pricing.MAX_TRACK_SECONDS == planning.MAX_TRACK_S == djedit.MAX_PLAY_S == 120.0


@pytest.mark.parametrize("minutes,tracks", [(1, 1), (2, 1), (3, 2), (60, 30), (61, 31), (120, 60), (240, 120), (480, 240)])
def test_a_mix_needs_at_least_ceil_minutes_over_two_tracks(minutes, tracks):
    assert pricing.min_tracks(minutes) == tracks == math.ceil(minutes / 2)


def test_the_upload_limits_allow_the_tracks_of_the_longest_mix(monkeypatch):
    s = Settings()
    assert s.max_files >= pricing.min_tracks(s.max_minutes) == 120          # a 4 h mix: at least 120 tracks (about 170 by the estimate)
    assert s.max_files >= math.ceil(s.max_minutes * 60 / pricing.DJ_SECONDS_PER_SONG)          # and what the estimate needs
    assert s.max_total_mb >= s.max_files * 30                          # 30 MB a track on average fits the total


# ---------------------------------------------------------------- no track is audible for over 120 s: the plan

def _slow_song(bpm, nb=80):
    """Verse 1 of 28 bars, a lead-in, an 8-bar mix chorus: a full edit of 150 s at 96 BPM."""
    g = _grid(nb=nb, bpm=bpm)
    st = _structure(g, verse=(5, 33), choruses=((41, 49), (49, 57)))
    st["sections"] = sorted(st["sections"] + [_sec("intro", 0, 0, 5, g), _sec("inst", 0, 33, 41, g)],
                            key=lambda s: s["start_bar"])
    return g, st


@pytest.mark.parametrize("bpm", [84.0, 96.0, 110.0, 124.0, 140.0])
def test_the_edit_plan_never_plays_a_song_over_120_seconds(bpm):
    g, st = _slow_song(bpm)
    full = djedit.plan_edit(st, None, g, max_play_s=None)
    plan = djedit.plan_edit(st, None, g)          # the default budget is the 120 s rule
    assert plan.budget_s == 120.0
    assert plan.played_s <= 120.0 + djedit.PLAY_TOL_S
    assert full.played_s >= plan.played_s          # long songs are shortened, short ones kept whole


# ---------------------------------------------------------------- ... and the render

def test_the_rendered_edit_of_a_slow_song_is_no_longer_than_120_seconds(tmp_path):
    g, st = _slow_song(96.0)
    mix, stems = _audio(g)
    plan = djedit.plan_edit(st, None, g)
    pcm, tl = djedit.render_edit(mix, stems, g, plan, RATE, fills=False)
    heard_s = tl["bar_frames"][plan.exit_out_bar] / RATE          # intro entering ... end of its mix chorus
    assert heard_s <= 120.0 + djedit.PLAY_TOL_S
    assert tl["edit"]["played_s"] <= 120.0 + djedit.PLAY_TOL_S


def _tracklist(spans):
    t, rows = 0.0, []
    for i, span in enumerate(spans):
        rows.append({"id": f"{i:02d}", "title": f"T{i}", "start_s": t, "end_s": t + span})
        t += span - 16
    return rows


def test_track_spans_measure_enter_to_gone_and_flag_the_long_ones():
    rows = _tracklist([118.0, 120.0, 121.5, 124.5, 90.0])
    assert [s["span_s"] for s in planning.track_spans(rows)] == [118.0, 120.0, 121.5, 124.5, 90.0]
    over = planning.tracks_over_limit(rows)
    assert [o["id"] for o in over] == ["03"]          # 124.5 s is past 120 s + the render's 2 s allowance
    assert planning.tracks_over_limit(rows, tol=0.0)[0]["id"] == "02"


class SpanEngine(FakeEngine):
    """FakeEngine whose render hands each track over after ``span`` seconds (the report the real render writes)."""

    def __init__(self, span, **kw):
        super().__init__(**kw)
        self.span = span

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        t, events = 0.0, []
        names = [p.stem for p in songs]
        for i, n in enumerate(names):
            events.append({"deck": n, "event": "enter", "output_s": t})
            if i < len(names) - 1:
                events.append({"deck": n, "event": "exit_after_chorus2", "output_s": t + self.span,
                               "overlap_start_s": t + self.span - 16})
                t += self.span - 16
        rep.update(events=events, duration_s=t + 100.0)
        (out / "mix_report.json").write_text(json.dumps(rep))
        return rep


def test_a_render_within_120_seconds_a_track_is_delivered(tmp_path):
    client, _ = make(tmp_path, SpanEngine(119.0))
    with client:
        r = order(client)
        assert r.status_code == 201, r.text
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed", "review"))
        assert j["status"] == "done", j.get("error")
        assert j["result"]["track_limit"]["over"] == [] and j["result"]["track_limit"]["max_s"] == 120.0
        assert all(t["end_s"] - t["start_s"] <= 122.0 for t in j["result"]["tracklist"][:-1])


def test_a_render_that_plays_a_track_over_120_seconds_is_held_not_delivered(tmp_path):
    client, app = make(tmp_path, SpanEngine(150.0))
    with client:
        r = order(client)
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed", "review"))
        assert j["status"] == "review"          # held for a person: not delivered
        job = json.loads((tmp_path / "data" / "jobs" / r.json()["id"] / "job.json").read_text())          # internal record
        assert job["result"]["track_limit"]["over"] and job["review"]["held"] is True
        assert "longer than 120" in job["review"]["hold_reason"]


class UnfittableEngine(FakeEngine):
    """The edit planner cannot bring song 02 under 120 s."""

    def edit_span_s(self, record, work_dir=None):
        return 200.0 if Path(work_dir).name == "02" else 100.0


def test_a_song_that_cannot_be_shortened_to_two_minutes_is_left_out_before_the_render(tmp_path):
    client, _ = make(tmp_path, UnfittableEngine())
    with client:
        r = order(client, files=THREE + [("Delta.mp3", song(124, energy=0.7, tag="d"))])
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j.get("error")
        skipped = {s["title"]: s["reason"] for s in j["result"]["skipped"]}
        assert len(skipped) == 1 and "2 minutes" in next(iter(skipped.values()))
        assert len(j["result"]["tracklist"]) == 3


# ---------------------------------------------------------------- the length follows from the songs; the price is a rate

def test_the_price_is_the_estimated_minutes_at_99_an_hour_and_the_hold_is_that_price():
    r = pricing.order_quote([200.0] * 10)
    assert r["estimate"]["minutes"] == 15 and r["estimate"]["price"]["total_amount"] == "24.75"          # 15 min x 99/60
    assert r["quote"]["minutes"] == 15 and r["quote"]["total_amount"] == "24.75"          # no margin on the hold
    for n in (2, 7, 30, 61, 150):
        e = pricing.order_quote([180.0] * n)
        assert e["quote"]["total_amount"] == e["estimate"]["price"]["total_amount"]
        assert Decimal(e["quote"]["total_amount"]) == (Decimal(e["estimate"]["minutes"]) * 99 / 60).quantize(Decimal("0.01"), ROUND_HALF_UP)


def test_terms_worked_example_1h40_held_1h37_charged():
    q = pricing.quote(100 / 60)          # an estimate of 1 h 40 min
    assert q["minutes"] == 100 and q["total_amount"] == "165.00"
    done = pricing.bill_delivered(q, 97 * 60)
    assert done["billed_minutes"] == 97 and done["total_amount"] == "160.05" and done["quoted_total"] == "165.00"
    over = pricing.bill_delivered(q, 110 * 60)          # a longer render: still the price shown, never more
    assert over["total_amount"] == "165.00" and over["capped"] is True


def test_the_estimate_never_asks_for_more_than_120_seconds_a_track():
    for n in range(2, 251):
        e = pricing.estimate_length([400.0] * n)
        assert e["minutes"] * 60 <= pricing.MAX_TRACK_SECONDS * n + 30          # plus the minute rounding
        assert e["minutes"] >= pricing.min_tracks(e["minutes"]) // 2          # sane both ways
    short = pricing.estimate_length([40.0] * 5)          # a short song plays at its own length
    assert short["minutes"] * 60 <= pricing.DJ_FIXED_SECONDS + 5 * 40 + 30


def test_the_guide_says_roughly_30_songs_an_hour_and_is_not_a_limit(tmp_path):
    assert pricing.TRACKS_PER_HOUR == 30 == 3600 // pricing.MAX_TRACK_SECONDS
    client, _ = make(tmp_path)
    with client:
        c = client.get("/api/config").json()
        assert c["tracks_per_hour"] == 30 and c["min_tracks_for_max"] == 120 == math.ceil(c["max_minutes"] / 2)
        few = client.post("/api/quote", json={"song_seconds": [200.0] * 5})          # far under 30 an hour: still quoted
        assert few.status_code == 200 and few.json()["estimate"]["minutes"] < 15


def test_fewer_than_two_tracks_is_refused_and_nothing_is_stored(tmp_path):
    client, _ = make(tmp_path)
    with client:
        r = client.post("/api/quote", json={"song_seconds": [200.0]})
        assert r.status_code == 400 and "at least 2 songs" in r.json()["detail"]
        r = order(client, files=THREE[:1])
        assert r.status_code == 400
        assert list((tmp_path / "data" / "jobs").iterdir()) == []


def test_a_job_is_planned_to_the_estimate_and_billed_at_most_the_price_shown(tmp_path):
    client, app = make(tmp_path, LengthEngine(60 * 60))          # the render runs an hour: far over the estimate
    with client:
        r = order(client)
        assert r.status_code == 201, r.text
        shown = r.json()["quote"]
        jid = r.json()["id"]
        job = app.state.manager.get(jid)
        assert job["minutes_requested"] == shown["minutes"] == job["order"]["estimate"]["minutes"]          # the planner's target
        wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert Decimal(inv["total_amount"]) <= Decimal(shown["total_amount"]) and inv["quoted_total"] == shown["total_amount"]
        assert inv["total_amount"] == shown["total_amount"]          # delivered 60 min > shown minutes: capped at the price


# ---------------------------------------------------------------- no option in the order API

def test_no_style_or_mode_in_the_order_api_or_the_page_config(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", openapi=True)
    client = TestClient(create_app(settings, FakeEngine(), clock=Clock()))
    spec = client.get("/openapi.json").json()
    jobs = spec["paths"]["/api/jobs"]["post"]
    schema = spec["components"]["schemas"][jobs["requestBody"]["content"]["multipart/form-data"]["schema"]["$ref"].rsplit("/", 1)[1]]
    fields = set(schema["properties"])
    assert not fields & {"preset", "style", "mode", "mix_mode", "type", "kind", "format"}, fields
    quote_fields = set(spec["components"]["schemas"]["QuoteIn"]["properties"])
    assert not quote_fields & {"preset", "style", "mode"} and "song_seconds" in quote_fields
    cfg = client.get("/api/config").json()
    assert not {"presets", "preset", "styles", "modes", "statements", "statements_sha256"} & set(cfg)
    assert list(pricing.PRESETS) == ["dj"] and pricing.SERVICE["id"] == "dj"
    from djai.lean.web import pipeline
    assert "full" not in inspect.getsource(pipeline).split("class JobRun")[1].split("def run")[0]
    from djai.lean.web.engine import LeanEngine
    assert not hasattr(LeanEngine, "render_full_songs")


def test_an_old_page_that_still_posts_a_style_gets_the_one_mix(tmp_path):
    client, app = make(tmp_path)
    with client:
        r = order(client, preset="full", style="full")          # ignored: there is no such field any more
        assert r.status_code == 201, r.text
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done" and j["result"]["preset"] == "dj" and j["preset_label"] == "DJ mix"


def test_the_ordering_page_names_no_style_and_shows_the_guide(tmp_path):
    client, _ = make(tmp_path)
    with client:
        page = client.get("/create/").text
        assert 'name="style"' not in page and "Full songs" not in page
        assert "tracks_per_hour" in page and "name=\"len\"" not in page and "minutes" not in page.split("/api/quote")[1][:120]
        ar = client.get("/ar/create/").text
        assert 'name="style"' not in ar and "tracks_per_hour" in ar


# ---------------------------------------------------------------- the one choice: clean or explicit (owner, 3 Dec 2026)

class VersionEngine(FakeEngine):
    """Takes the customer's version the way ``LeanEngine.render`` does."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.versions = []

    def render(self, songs, work, out, version=None):
        self.versions.append(version)
        return super().render(songs, work, out)


def test_the_version_is_required_with_no_silent_default(tmp_path):
    client, _ = make(tmp_path)
    with client:
        for missing in (None, "", "both", "Radio"):
            r = order(client, version=missing)
            assert r.status_code == 400 and "clean or an explicit" in r.json()["detail"], missing
        assert list((tmp_path / "data" / "jobs").iterdir()) == []


@pytest.mark.parametrize("version", ["clean", "explicit", "  Clean "])
def test_the_version_is_stored_in_job_json_shown_and_passed_to_the_engine(tmp_path, version):
    eng = VersionEngine()
    client, _ = make(tmp_path, eng)
    want = version.strip().lower()
    with client:
        r = order(client, version=version)
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed", "review"))
        assert j["status"] == ("review" if want == "clean" else "done"), j["error"]          # clean is held: no clean renderer yet
        stored = json.loads((tmp_path / "data" / "jobs" / jid / "job.json").read_text())
        assert stored["version"] == want and j["result"]["version"] == want
        assert eng.versions == [want]


def test_an_engine_that_does_not_take_a_version_still_renders(tmp_path):
    client, _ = make(tmp_path)          # FakeEngine.render has no version parameter
    with client:
        r = order(client, version="explicit")
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]


def test_the_order_page_asks_for_the_version_and_shows_it_in_the_summary(tmp_path):
    client, _ = make(tmp_path)
    with client:
        for path in ("/create/", "/ar/create/"):
            page = client.get(path).text
            assert 'name="version"' in page and re.search(r'append\("version",\w+\.version\)', page)
            assert re.search(r"!\w+\.version\|\|", page)          # nothing is pre-selected and the order cannot continue without it


class CleanEngine(VersionEngine):
    """A renderer that reports the clean render's status: ``claim`` is written into the mix report's ``clean.status``."""

    def __init__(self, claim, failed_spans=None, **kw):
        super().__init__(**kw)
        self.claim, self.failed = claim, failed_spans

    def render(self, songs, work, out, version=None):
        rep = super().render(songs, work, out, version)
        if self.claim:
            rep["clean"] = {"status": self.claim, **({"failed_spans": self.failed} if self.failed else {})}
        (out / "mix_report.json").write_text(json.dumps(rep))
        return rep


def _held(tmp_path, eng, version):
    client, _ = make(tmp_path, eng)
    with client:
        r = order(client, version=version)
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed", "review"))
        job = json.loads((tmp_path / "data" / "jobs" / r.json()["id"] / "job.json").read_text())
        return j["status"], job


def test_a_clean_order_with_an_explicit_only_render_is_never_delivered(tmp_path):
    status, job = _held(tmp_path, VersionEngine(), "clean")          # the renderer ignores the version and says nothing
    assert status == "review" and job["review"]["held"] is True and "not confirmed clean" in job["review"]["hold_reason"]
    status, job = _held(tmp_path / "b", CleanEngine("failed"), "clean")          # or reports a failed clean render
    assert status == "review"


def test_a_clean_order_is_held_when_the_clean_status_is_not_ok(tmp_path):
    for i, claim in enumerate(("failed", "partial", "")):
        status, _ = _held(tmp_path / str(i), CleanEngine(claim), "clean")
        assert status == "review", claim


def test_a_clean_order_is_delivered_once_the_clean_status_is_ok(tmp_path):
    status, job = _held(tmp_path, CleanEngine("ok"), "clean")
    assert status == "done" and job["result"]["clean_status"] == "ok"


def test_an_explicit_order_is_delivered_without_a_clean_render(tmp_path):
    status, _ = _held(tmp_path, VersionEngine(), "explicit")
    assert status == "done"
