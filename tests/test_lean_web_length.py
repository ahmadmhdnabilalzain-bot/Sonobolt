"""The mix length is estimated from the uploaded songs, the card hold is the top of the estimate's band, and the bill is
the exact delivered length (never above the hold). Estimator constants are re-fitted from the real renders in
docs/length-calibration.json (method and error: docs/LENGTH-ESTIMATE.md). Audio is mocked (``FakeEngine``)."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

sys.path.insert(0, str(Path(__file__).parent))
from test_lean_web import FakeEngine, song, wait_for  # noqa: E402
from test_lean_web_business import LengthEngine, make, order  # noqa: E402
from test_lean_web_payments import order as pay_order, pay_for, payment, shop  # noqa: E402

from djai.lean.web import payments as pay  # noqa: E402
from djai.lean.web import pricing  # noqa: E402

DATA = json.loads((Path(__file__).parents[1] / "docs" / "length-calibration.json").read_text(encoding="utf-8"))["dj"]


def wait_until(condition, timeout=30.0):          # a ceiling, not a wait: a loaded runner is slow
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timeout waiting for the condition"
        time.sleep(0.02)


def ten(n=10, dur=200):
    return [(f"s{i}.mp3", song(100 + i, dur=dur, tag=f"t{i}")) for i in range(n)]


# ---------------------------------------------------------------- the calibration

def fit(rows):
    """Least squares of mix seconds on (1, songs): (fixed, per_song)."""
    n, sx = len(rows), sum(r["songs"] for r in rows)
    sy, sxx = sum(r["mix_seconds"] for r in rows), sum(r["songs"] ** 2 for r in rows)
    sxy = sum(r["songs"] * r["mix_seconds"] for r in rows)
    b = (n * sxy - sx * sy) / (n * sxx - sx ** 2)
    return (sy - b * sx) / n, b


def test_the_constants_are_the_fit_of_the_recorded_renders():
    a, b = fit(DATA)
    assert a == pytest.approx(pricing.DJ_FIXED_SECONDS, abs=0.1) and b == pytest.approx(pricing.DJ_SECONDS_PER_SONG, abs=0.1)
    res = []
    for g in {r["group"] for r in DATA}:
        a_, b_ = fit([r for r in DATA if r["group"] != g])
        res += [(r["songs"], r["mix_seconds"] - (a_ + b_ * r["songs"])) for r in DATA if r["group"] == g]
    sigma = math.sqrt(sum(e * e for _, e in res) / sum(n for n, _ in res))
    assert sigma == pytest.approx(pricing.DJ_SIGMA_SECONDS, abs=0.1)
    assert math.sqrt(slope_variance(DATA)) == pytest.approx(pricing.DJ_SLOPE_SE_SECONDS, abs=0.05)


def slope_variance(rows):
    a, b = fit(rows)
    n = len(rows)
    s2 = sum((r["mix_seconds"] - a - b * r["songs"]) ** 2 for r in rows) / (n - 2)
    mean = sum(r["songs"] for r in rows) / n
    return s2 / sum((r["songs"] - mean) ** 2 for r in rows)


def test_the_band_holds_8_of_9_held_out_renders_with_everything_refitted():
    """Nested: the fit, the scatter and the slope error all come from the sets that are left in."""
    inside = 0
    for g in {r["group"] for r in DATA}:
        train = [r for r in DATA if r["group"] != g]
        a, b = fit(train)
        sig = math.sqrt(sum((r["mix_seconds"] - a - b * r["songs"]) ** 2 for r in train) / sum(r["songs"] for r in train))
        se = math.sqrt(slope_variance(train))
        for r in (r for r in DATA if r["group"] == g):
            half = pricing.BAND_K * (sig * math.sqrt(r["songs"]) + se * r["songs"])
            inside += abs(r["mix_seconds"] - a - b * r["songs"]) <= half
    assert inside == 8


def test_a_songs_own_length_does_not_set_how_long_it_plays():
    """The data: correlation of a song's duration with its play time is ~0, because a song plays at most 120 s."""
    pairs = [(d, p) for r in DATA if r["songs"] >= 10 for d, p in zip(r["song_seconds"], r["played_seconds"])]
    mx, my = sum(d for d, _ in pairs) / len(pairs), sum(p for _, p in pairs) / len(pairs)
    cov = sum((d - mx) * (p - my) for d, p in pairs)
    corr = cov / math.sqrt(sum((d - mx) ** 2 for d, _ in pairs) * sum((p - my) ** 2 for _, p in pairs))
    assert len(pairs) == 38 and abs(corr) < 0.1 and max(p for _, p in pairs) <= 120.5


def test_the_full_songs_render_on_record_is_inside_its_band():
    (row,) = [r for r in json.loads((Path(__file__).parents[1] / "docs" / "length-calibration.json").read_text(
        encoding="utf-8"))["full"]]
    e = pricing.estimate_length("full", row["song_seconds"])
    assert e["low_minutes"] * 60 <= row["mix_seconds"] <= e["high_minutes"] * 60


# ---------------------------------------------------------------- the estimator

def test_dj_estimate_follows_the_number_of_songs_not_their_length():
    short, long_ = pricing.estimate_length("dj", [150.0] * 20), pricing.estimate_length("dj", [330.0] * 20)
    assert short["minutes"] == long_["minutes"] == 29          # 46 s + 20 × 85.6 s
    assert pricing.estimate_length("dj", [200.0] * 28)["minutes"] == 41          # set28_v1 was 2444 s = 40.7 min
    assert pricing.estimate_length("dj", [200.0] * 10)["minutes"] == 15          # new10 was 897 s = 15.0 min


def test_a_song_shorter_than_its_share_adds_only_its_own_length():
    assert pricing.estimate_length("dj", [30.0, 30.0])["minutes"] == 2          # 46 + 60 s
    assert pricing.estimate_length("dj", [200.0, 200.0])["minutes"] == 4         # 46 + 171.2 s


def test_full_songs_estimate_is_the_sum_with_a_symmetric_band():
    e = pricing.estimate_length("full", [240.0] * 10)
    assert e["minutes"] == 40 and e["low_minutes"] == 37 and e["high_minutes"] == 43


def test_band_brackets_the_estimate_and_widens_with_more_songs():
    for preset in ("dj", "full"):
        for n in (2, 3, 10, 50):
            e = pricing.estimate_length(preset, [200.0] * n)
            assert 1 <= e["low_minutes"] <= e["minutes"] <= e["high_minutes"]
    small, big = pricing.estimate_length("dj", [200.0] * 4), pricing.estimate_length("dj", [200.0] * 100)
    assert big["high_minutes"] - big["minutes"] > small["high_minutes"] - small["minutes"]
    assert pricing.estimate_length("dj", [200.0] * 170)["high_minutes"] - pricing.estimate_length("dj", [200.0] * 170)["minutes"] >= 13


def test_unusable_durations_are_ignored_and_a_bad_preset_is_refused():
    assert pricing.estimate_length("dj", [200.0, 0, -5, float("nan"), float("inf")])["songs"] == 1
    with pytest.raises(pricing.PricingError):
        pricing.estimate_length("radio", [200.0])


def test_price_is_the_estimated_minutes_at_99_an_hour_and_the_hold_is_the_estimate_plus_10_percent():
    r = pricing.order_quote("dj", [200.0] * 10)
    assert r["estimate"]["minutes"] == 15 and r["estimate"]["price"]["total_amount"] == "24.75"
    assert r["quote"]["minutes"] == 17 and r["quote"]["total_amount"] == "28.05"          # ceil(15 x 1.1) = 17 min
    for songs in range(2, 60):          # whole-minute rounding up, exact (no float: 10 x 1.1 must stay 11)
        e = pricing.estimate_length("dj", [200.0] * songs)
        assert pricing.order_quote("dj", [200.0] * songs)["quote"]["minutes"] == -(-e["minutes"] * 11 // 10)
    assert pricing.order_quote("full", [600.0] * 1)["quote"]["minutes"] == 11          # 10 min -> 11, not 12
    full = pricing.order_quote("full", [240.0] * 25)          # 100 min of songs
    assert full["estimate"]["minutes"] == 100 and full["quote"]["minutes"] == 110 and full["quote"]["total_amount"] == "181.50"
    assert full["estimate"]["price"]["total_amount"] == "165.00"
    assert full["estimate"]["high_minutes"] == 107 and full["quote"]["minutes"] != full["estimate"]["high_minutes"]          # the band is information
    assert r["quote"]["lines"][0]["unit_price"] == "99.00"


def test_hold_is_capped_at_the_longest_mix_and_a_longer_estimate_is_refused_in_words():
    r = pricing.order_quote("dj", [200.0] * 100, max_minutes=144)          # estimate 143, plus 10% would be 158
    assert r["estimate"]["minutes"] == 143 and r["quote"]["minutes"] == 144
    with pytest.raises(pricing.PricingError, match="mix of about 2 h 25 min; the longest we make is 2 h 24 min"):
        pricing.order_quote("dj", [200.0] * 101, max_minutes=144)


# ---------------------------------------------------------------- POST /api/quote

def test_quote_endpoint_returns_estimate_band_price_and_hold(tmp_path):
    client, _ = make(tmp_path)
    with client:
        r = client.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0] * 50})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["estimate"]["songs"] == 50 and body["estimate"]["length"] == "1 h 12 min"
        assert body["estimate"]["low_length"] == "1 h 6 min" and body["estimate"]["high_length"] == "1 h 18 min"
        assert body["estimate"]["price"]["total"] == "AED 118.80" and body["quote"]["total"] == "AED 132.00"
        assert body["quote"]["length"] == "1 h 20 min" and "hours" not in body          # 72 min + 10%, rounded up
        full = client.post("/api/quote", json={"preset": "full", "song_seconds": [240.0] * 30}).json()
        assert full["estimate"]["length"] == "2 h" and full["quote"]["minutes"] == 132


def test_quote_endpoint_refuses_what_cannot_be_priced(tmp_path):
    client, _ = make(tmp_path)          # longest mix 4 h
    with client:
        too_many = client.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0] * 180})
        assert too_many.status_code == 400
        assert "mix of about 4 h 18 min; the longest we make is 4 h" in too_many.json()["detail"]
        assert "remove some songs" in too_many.json()["detail"].lower()
        assert client.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0]}).status_code == 400
        assert client.post("/api/quote", json={"preset": "dj", "song_seconds": []}).status_code == 400
        assert client.post("/api/quote", json={"preset": "radio", "song_seconds": [200.0] * 3}).status_code == 400
        assert client.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0, -1]}).status_code == 422
        assert client.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0] * 3,
                                               "clean": True}).status_code == 400          # clean is hidden


def test_config_publishes_neither_the_estimate_constants_nor_hours(tmp_path):
    """DJAI-272: the estimate's constants stay on the server; /api/quote answers for the customer's own songs."""
    client, _ = make(tmp_path)
    with client:
        c = client.get("/api/config").json()
        assert "length_estimate" not in c and "song_estimate" not in c


# ---------------------------------------------------------------- POST /api/jobs

def test_order_is_priced_from_the_songs_the_server_reads_and_stores_the_estimate(tmp_path):
    client, app = make(tmp_path)
    with client:
        r = order(client, files=ten(10), hours="40", minutes="999", song_seconds="[1]")          # client numbers are ignored
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["estimate"]["length"] == "15 min" and body["estimate"]["songs"] == 10
        assert body["quote"]["total_amount"] == "28.05" == body["invoice"]["total_amount"]          # the most to pay: band top
        job = app.state.manager.get(body["id"])
        assert job["order"]["estimate"]["high_minutes"] == 17 and job["minutes_requested"] == 17.0
        j = wait_for(client, body["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        assert len(j["result"]["tracklist"]) == 10          # every song is used: the hold does not cut the set short


def test_a_song_the_pipeline_would_refuse_is_not_priced(tmp_path):
    client, _ = make(tmp_path, max_song_minutes=10)
    with client:
        files = ten(4) + [("long.mp3", song(dur=1200, tag="long")), ("tiny.mp3", song(dur=20, tag="tiny"))]
        r = order(client, files=files)
        assert r.status_code == 201 and r.json()["estimate"]["songs"] == 4


def test_the_price_shown_must_still_be_the_price(tmp_path):
    client, _ = make(tmp_path)
    with client:
        stale = order(client, files=ten(10), quote_total="1.00")
        assert stale.status_code == 409 and "most you can pay is AED 28.05" in stale.json()["detail"]
        assert stale.json()["quote"]["total_amount"] == "28.05" and stale.json()["estimate"]["length"] == "15 min"          # the new quote
        assert list((tmp_path / "data" / "jobs").iterdir()) == []          # nothing kept
        assert order(client, files=ten(10), quote_total="28.05").status_code == 201


def test_order_for_a_mix_over_the_longest_is_refused_with_the_two_lengths(tmp_path):
    client, _ = make(tmp_path, max_minutes=10)
    with client:
        r = order(client, files=ten(10))          # about 15 min
        assert r.status_code == 400
        assert r.json()["detail"] == ("These songs make a mix of about 15 min; the longest we make is 10 min. "
                                      "Please remove some songs.")
        assert list((tmp_path / "data" / "jobs").iterdir()) == []


# ---------------------------------------------------------------- the bill: delivered length, capped at the hold

@pytest.mark.parametrize("delivered_min, billed_min", [(4, 4), (5, 5), (6, 6), (9, 6)])
def test_capture_is_the_delivered_length_and_never_above_the_hold(tmp_path, delivered_min, billed_min):
    """Three 200 s songs: estimate 5 min, hold 6 min (AED 9.90). A mix 4 min long is billed 4, 5 min 5, and a mix
    that runs to 9 min is billed the hold, not 9."""
    client, app, gw = shop(tmp_path, LengthEngine(delivered_min * 60))
    with client:
        body = pay_order(client)
        assert body["estimate"]["minutes"] == 5 and body["quote"]["minutes"] == 6
        jid = body["id"]
        assert pay.fils(app.state.manager._jobs[jid]["order"]["quote"]["total_amount"]) == 990          # what the card holds
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        (_, intent, amount, _), = gw.names("capture")
        assert amount == pay.fils(f"{billed_min * 99 / 60:.2f}") and amount <= 990
        assert payment(app, jid)["status"] == "captured"


# ---------------------------------------------------------------- the set stays inside what was priced and held

def test_played_minutes_per_mix_minute_is_the_pooled_ratio_of_the_recorded_renders():
    pooled = sum(sum(r["played_seconds"]) for r in DATA) / sum(r["mix_seconds"] for r in DATA)
    assert pricing.PLAYED_PER_MIX == pytest.approx(pooled, abs=0.01)
    assert max(sum(r["played_seconds"]) / r["mix_seconds"] for r in DATA) / 0.90 < 1.35          # the worst render, per the doc


class Greedy(FakeEngine):
    """Every song claims to play 10 minutes: far more than the estimate priced."""

    def played_minutes(self, record, work_dir=None):
        return 10.0


def test_the_planner_never_builds_a_set_longer_than_the_hold(tmp_path):
    client, _ = make(tmp_path, Greedy())
    with client:
        r = order(client, files=ten(10))          # priced for about 15 min, held up to 17
        assert r.status_code == 201
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        used = j["result"]["tracklist"]
        assert 2 <= len(used) < 10 and len(used) * 10 <= 17 * pricing.PLAYED_PER_MIX + 10          # held to the 17 min hold
        assert any("not needed for the requested" in (s["reason"] or "") for s in j["result"]["skipped"])


class LyingHeader(FakeEngine):
    """The probe says 150 s for every file; the decoder finds 10 minutes in the ones named liar."""

    def decoded_seconds(self, path):
        return 600.0 if "liar" in Path(path).name or b"liar" in Path(path).read_bytes() else self.probe(path)


def test_a_song_whose_audio_is_longer_than_its_header_is_refused_before_any_work(tmp_path):
    eng = LyingHeader()
    client, _ = make(tmp_path, eng)
    with client:
        files = ten(3, dur=150) + [("liar.mp3", song(100, dur=150, tag="liar"))]
        r = order(client, files=files)
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        (skipped,) = j["result"]["skipped"]
        assert skipped["title"] == "liar" and "longer than its file says" in skipped["reason"]
        assert "liar" not in {t["title"] for t in j["result"]["tracklist"]}
        liar_id = next(s["id"] for s in j["songs"] if s["title"] == "liar")
        assert liar_id not in eng.separated          # refused before the expensive work


def test_an_order_of_only_lying_songs_fails_and_voids_the_invoice(tmp_path):
    client, app = make(tmp_path, LyingHeader())
    with client:
        r = order(client, files=[(f"liar{i}.mp3", song(100 + i, dur=150, tag=f"liar{i}")) for i in range(3)])
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "failed" and "usable songs" in j["error"]
        assert client.get(f"/api/jobs/{j['id']}/invoice").json()["status"] == "void"


def test_the_card_hold_is_released_when_every_song_is_refused(tmp_path):
    client, app, gw = shop(tmp_path, LyingHeader())
    with client:
        body = pay_order(client, files=[(f"liar{i}.mp3", song(100 + i, dur=150, tag=f"liar{i}")) for i in range(3)])
        jid = body["id"]
        pay_for(app, gw, jid)
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "failed" and "usable songs" in j["error"]
        assert gw.names("capture") == []          # nothing is taken
        # The job is marked failed first and the hold released just after, so wait for the record, not the job.
        wait_until(lambda: payment(app, jid)["status"] == "released")
        assert ("cancel", "pi_test_1", "cancel-pi_test_1") in gw.calls          # the hold is cancelled
        assert gw.intents["pi_test_1"]["status"] == "canceled"
        assert client.get(f"/api/jobs/{jid}/invoice").json()["status"] == "void"


def test_the_decoded_length_is_what_the_song_limit_applies_to(tmp_path):
    class Long(FakeEngine):
        def decoded_seconds(self, path):
            return 1000.0          # inside the 5% + 2 s tolerance of a probe of 960, but over a 16 min limit

    client, _ = make(tmp_path, Long(), max_song_minutes=16)
    with client:
        r = order(client, files=ten(3, dur=960))
        assert r.status_code == 201
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "failed" and "usable songs" in j["error"]


def test_lean_engine_reads_the_decoded_length_from_ffmpegs_progress(monkeypatch):
    from types import SimpleNamespace
    from djai.lean.web import engine as eng_mod
    out = SimpleNamespace(returncode=0, stdout="out_time_us=1000000\nout_time_us=600500000\nprogress=end\n")
    monkeypatch.setattr(eng_mod.subprocess, "run", lambda *a, **k: out)
    assert eng_mod.LeanEngine().decoded_seconds(Path("x.mp3")) == pytest.approx(600.5)
    monkeypatch.setattr(eng_mod.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stdout=""))
    with pytest.raises(ValueError):
        eng_mod.LeanEngine().decoded_seconds(Path("x.mp3"))
