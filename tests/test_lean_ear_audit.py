"""Ear audit on synthetic audio with a fake ear and a fake transport: heard-twice rule, code checks, every failure path."""
from __future__ import annotations

import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pytest
import requests
import soundfile as sf

from djai.lean import SAMPLE_RATE as SR
from djai.lean import ear_audit as ea

REAL_POST = requests.post          # only for a test that serves the answer itself on 127.0.0.1
BPM, BARS = 120, 8
GEO = ea.Geometry(BPM, BARS)


def loop(bars: int = 12, late_beat: int | None = None) -> np.ndarray:
    """Kick, hat and a bass note on every beat; beat 1 at 10 ms."""
    rng = np.random.default_rng(1)
    x = np.zeros(int((bars * 2 + 0.5) * SR), np.float32)

    def add(t, sound):
        i = int(round(t * SR))
        x[i:i + len(sound)] += sound[:len(x) - i]

    t = np.arange(int(0.2 * SR)) / SR
    kick = 0.5 * np.sin(2 * np.pi * (50 * t + 4 * (1 - np.exp(-30 * t)))) * np.exp(-18 * t)
    h = np.arange(int(0.04 * SR)) / SR
    hat = 0.04 * rng.standard_normal(len(h)) * np.exp(-90 * h)
    u = np.arange(int(0.24 * SR)) / SR
    bass = 0.15 * np.sin(2 * np.pi * 55 * u) * np.minimum(1, u / 0.01) * np.minimum(1, (0.24 - u) / 0.02)
    for k in range(bars * 4):
        at = 0.01 + 0.5 * k
        add(at + (0.045 if k == late_beat else 0), kick.astype(np.float32))
        add(at + 0.25, hat.astype(np.float32))
        add(at + 0.22, bass.astype(np.float32))
    return x


def finding(kind: str, bar: int = 3, beat: float = 1.0) -> dict:
    return {"type": kind, "bar": bar, "beat": beat, "what": "x", "sure": 0.9, "severity": 2, "cause": "c", "fix": "f"}


def test_clean_loop_has_no_code_findings():
    assert ea.screen(loop(), GEO) == []


def test_late_kick_is_measured_and_placed():
    out = ea.measure(finding("off_beat", bar=4), loop(late_beat=14), GEO)
    assert out["status"] == "confirmed"
    assert (out["bar"], round(out["beat"])) == (4, 3)
    assert 35 < out["value"] < 55


def test_hole_click_and_level_are_found_where_they_are():
    x = loop()
    a = int(GEO.at(5) * SR)
    x[a - int(0.1 * SR):a] = 0
    x[int(GEO.at(2, 2.5) * SR)] += 0.6
    x[:int(GEO.switch_s * SR)] *= 0.5
    found = {f["type"]: f for f in ea.screen(x, GEO)}
    assert found["dropout"]["at_s"] == pytest.approx(GEO.at(5) - 0.1, abs=0.03)
    assert found["click"]["at_s"] == pytest.approx(GEO.at(2, 2.5), abs=0.002)
    assert found["intro_quiet"]["value"] == pytest.approx(-6, abs=1)


def test_wrong_model_place_is_corrected_and_unmeasurable_is_marked():
    x = loop()
    x[int(GEO.at(7) * SR)] += 0.6
    out = ea.measure(finding("click", bar=2), x, GEO)
    assert (out["status"], out["bar"], out["ear_bar"]) == ("confirmed", 7, 2)
    assert ea.measure(finding("clash"), x, GEO)["status"] == "only audible"
    assert ea.measure(finding("click"), loop(), GEO)["status"] == "not confirmed"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Nothing here may reach a real service: a fake key, no waiting, and a transport that must be replaced."""
    monkeypatch.setenv(ea.KEY_ENV, "test-key-000")
    monkeypatch.delenv(ea.SWITCH_ENV, raising=False)
    monkeypatch.delenv(ea.PRODUCTION_ENV, raising=False)
    monkeypatch.setattr(ea.time, "sleep", lambda s: None)
    monkeypatch.setattr(ea.requests, "post", lambda *a, **k: pytest.fail("unexpected network call"))


def write(tmp_path, x, name="secret-title.wav"):
    path = tmp_path / name
    sf.write(path, np.stack([x, x], 1), SR, subtype="FLOAT")
    return path


class Reply:
    def __init__(self, code=200, content='{"heard":"beat","findings":[]}', headers=None):
        self.status_code, self.headers = code, headers or {}
        self.body = {"choices": [{"message": {"content": content}}],
                     "usage": {"prompt_tokens": 1000, "total_tokens": 3000}}

    def json(self):
        return self.body


def transport(monkeypatch, *replies):
    """Each POST takes the next reply (the last one repeats); an exception instance is raised."""
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs)
        reply = replies[min(len(sent), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(ea.requests, "post", post)
    return sent


def scripted(*answers):
    """A fake ear that gives these lists of claims in turn; ``prompts`` and clip ``lengths`` are recorded."""
    def ask(model, wav, prompt):
        ask.prompts.append(prompt)
        ask.lengths.append((len(wav) - 44) / 2 / ea.EAR_RATE)
        items = answers[len(ask.prompts) - 1]
        return {"findings": items}, {"total_tokens": 100}

    ask.prompts, ask.lengths = [], []
    return ask


def test_measured_claims_need_no_second_call_and_request_has_no_file_name(tmp_path):
    x = loop(20)
    x[int(GEO.at(3) * SR)] += 0.6
    ask = scripted([finding("click", 3), finding("dropout", 6), {"type": "click", "bar": "?"}])
    out = ea.listen(write(tmp_path, x), BPM, BARS, ask=ask)
    assert {(f["type"], f["status"], f["bar"]) for f in out["findings"]} == {("click", "confirmed", 3)}
    assert [f["type"] for f in out["rejected"]] == ["dropout"] and out["possible"] == []
    assert out["calls"] == len(ask.prompts) == 1 and out["tokens"] == 100
    assert "secret" not in ask.prompts[0]
    assert ask.lengths[0] == pytest.approx(GEO.switch_s + ea.TAIL_S, abs=0.1)


@pytest.mark.parametrize("second, kept, maybe", [
    ([finding("clash", 1)], ["clash"], ["watery"]),       # repeated: a fault; the other is outside the one confirm clip
    ([], [], ["clash", "watery"]),
    ([finding("leftover_vocal", 1)], [], ["clash", "watery"]),       # another kind of fault confirms nothing
])
def test_unmeasurable_claims_get_one_confirming_call(tmp_path, second, kept, maybe):
    ask = scripted([{**finding("clash", 3), "severity": 3}, finding("watery", 7)], second)
    out = ea.listen(write(tmp_path, loop(20)), BPM, BARS, ask=ask)
    assert [f["type"] for f in out["findings"]] == kept and [f["type"] for f in out["possible"]] == maybe
    assert all(f["status"] == "possible" and f["action"] == "none" for f in out["possible"])
    assert out["calls"] == len(ask.prompts) == ea.MAX_CALLS == 2 and ask.lengths[1] <= 4.01


def test_long_intro_sends_one_capped_clip():
    geo = ea.Geometry(100, 32)
    start, end = ea.clip_span(geo, 200.0)
    assert end == pytest.approx(geo.switch_s + ea.TAIL_S) and end - start == pytest.approx(ea.MAX_CLIP_S)


def test_verify_ok_then_faults_with_action_and_record(tmp_path, monkeypatch):
    sent = transport(monkeypatch, Reply())
    good = ea.verify(write(tmp_path, loop()), bpm=BPM, intro_bars=BARS, out_dir=tmp_path / "ok")
    assert (good["status"], good["findings"], good["calls"]) == ("heard_ok", [], 1)
    into, outof = ea.PRICES[ea.MODEL]
    assert good["cost_usd"] == pytest.approx((1000 * into + 2000 * outof) / 1e6)
    assert "secret" not in json.dumps(sent[0]["json"]) and sent[0]["timeout"] == ea.TIMEOUT_S

    x = loop()
    x[int(GEO.at(3) * SR)] += 0.6
    bad = ea.verify(write(tmp_path, x), bpm=BPM, intro_bars=BARS)
    assert bad["status"] == "heard_ok"                                 # noted: only the code found it
    assert [(f["type"], f["bar"], f["action"]) for f in bad["findings"]] == [("click", 3, "try_next_window")]
    record = tmp_path / f"ear-{bad['id']}"
    assert bad["record"] == str(record)
    for name in ("audit.json", "audit.md", "overview.png", "finding-1.png"):
        assert (record / name).stat().st_size > 0
    assert "secret" not in (record / "audit.json").read_text()


@pytest.mark.parametrize("reply, reason, posts", [
    (Reply(402), "no credit", 1),
    (Reply(401), "HTTP 401", 1),
    (Reply(429, headers={"Retry-After": "7"}), "rate limit", ea.MAX_CALLS),
    (Reply(503), "HTTP 503", ea.MAX_CALLS),
    (requests.Timeout(), "timed out", ea.MAX_CALLS),
    (requests.ConnectionError(), "connection failed", ea.MAX_CALLS),
    (Reply(content="no json here"), "not the JSON", ea.MAX_CALLS),
    (Reply(content='{"findings": "none"}'), "not the JSON", ea.MAX_CALLS),
    (Reply(content='{"heard": "x"}'), "not the JSON", ea.MAX_CALLS),
    (Reply(content='{"error": "I cannot process audio", "findings": []}'), "not the JSON", ea.MAX_CALLS),
    (Reply(content='{"heard": " ", "findings": []}'), "not the JSON", ea.MAX_CALLS),
    (RuntimeError("boom"), "audit itself failed", 1),
])
def test_every_failure_is_not_heard(tmp_path, monkeypatch, caplog, reply, reason, posts):
    monkeypatch.setattr(ea, "report", lambda *a, **k: None)           # pictures are tested above
    sent = transport(monkeypatch, reply)
    out = ea.verify(write(tmp_path, loop()), bpm=BPM, intro_bars=BARS, out_dir=tmp_path / "out")
    assert out["status"] == "not_heard" and reason in out["reason"]
    assert len(sent) == posts
    assert "not_heard" in caplog.text and "secret" not in caplog.text and "test-key" not in caplog.text


CLASH = '{"findings":[{"type":"clash","bar":3}]}'


def test_never_more_than_two_requests_and_the_cost_is_recorded(tmp_path, monkeypatch):
    path = write(tmp_path, loop())
    sent = transport(monkeypatch, Reply(content=CLASH))
    out = ea.verify(path, bpm=BPM, intro_bars=BARS, out_dir=tmp_path / "a")
    assert (out["status"], len(sent), out["calls"], out["tokens"]) == ("heard_faults", 2, 2, 6000)
    ear = json.loads((tmp_path / "a" / "audit.json").read_text())["ear"]
    assert ear["cost_usd"] == out["cost_usd"] > 0 and ear["calls"] == 2

    monkeypatch.setattr(ea, "report", lambda *a, **k: None)
    sent = transport(monkeypatch, Reply(500), Reply(content=CLASH))       # the retry used the confirming call
    out = ea.verify(path, bpm=BPM, intro_bars=BARS)
    assert (out["status"], len(sent), [f["type"] for f in out["possible"]]) == ("not_heard", 2, ["clash"])
    assert "confirming listen was not made" in out["reason"]

    sent = transport(monkeypatch, Reply(content="broken"), Reply(content="broken"))
    out = ea.verify(path, bpm=BPM, intro_bars=BARS)
    assert (out["status"], len(sent), out["tokens"]) == ("not_heard", 2, 6000) and out["cost_usd"] > 0

    sent = transport(monkeypatch, Reply(content=CLASH), Reply(402))       # a failed confirming listen is not a pass
    out = ea.verify(path, bpm=BPM, intro_bars=BARS)
    assert (out["status"], len(sent), len(out["possible"])) == ("not_heard", 2, 1)
    assert "confirming listen failed" in out["reason"]


def test_a_rejected_claim_does_not_hide_what_the_sweep_measured(tmp_path, monkeypatch):
    monkeypatch.setattr(ea, "report", lambda *a, **k: None)
    x = loop()
    x[: int(GEO.switch_s * SR)] *= 0.5
    out = ea.verify(write(tmp_path, x), bpm=BPM, intro_bars=BARS, ask=scripted([finding("intro_loud")]))
    assert [f["type"] for f in out["disputed"]] == ["intro_loud"]
    assert "intro_quiet" in [f["type"] for f in out["findings"]] and out["status"] == "heard_ok"


@pytest.mark.parametrize("env, reason", [
    ({"DJAI_EAR_AUDIT": "0"}, "switched off"),
    ({"DJAI_EAR_AUDIT": "0", "DJAI_PRODUCTION": "1"}, "switched off"),
    ({"DJAI_PRODUCTION": "1"}, "in production"),
    ({"DJAI_EAR_AUDIT": "yes"}, "neither 0 nor 1"),
    ({"DJAI_EAR_AUDIT": ""}, "neither 0 nor 1"),
    ({"DJAI_EAR_AUDIT": " "}, "neither 0 nor 1"),
    ({"DJAI_EAR_AUDIT": "true", "DJAI_PRODUCTION": "1"}, "neither 0 nor 1"),
])
def test_sending_off_opens_no_connection(tmp_path, monkeypatch, env, reason):
    """``no_network`` fails the test if the transport is touched; ``verify`` turns that failure into another reason."""
    monkeypatch.setattr(ea, "report", lambda *a, **k: None)
    touched = []
    monkeypatch.setattr(ea.requests, "post", lambda *a, **k: touched.append(1) or pytest.fail("sent"))
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert ea.sending_allowed()[0] is False
    out = ea.verify(write(tmp_path, loop()), bpm=BPM, intro_bars=BARS, out_dir=tmp_path / "out")
    assert out["status"] == "not_heard" and reason in out["reason"] and touched == []
    with pytest.raises(ea.EarUnavailable, match=reason):
        ea.ask_gemini("m", b"x", "p")
    assert touched == []


def test_production_switched_on_sends_and_no_access_is_not_heard(tmp_path, monkeypatch):
    monkeypatch.setattr(ea, "report", lambda *a, **k: None)
    monkeypatch.setenv("DJAI_PRODUCTION", "1")
    monkeypatch.setenv("DJAI_EAR_AUDIT", "1")
    path = write(tmp_path, loop())
    sent = transport(monkeypatch, Reply())
    assert ea.verify(path, bpm=BPM, intro_bars=BARS)["status"] == "heard_ok" and len(sent) == 1
    for name in (ea.KEY_ENV, "HTTPS_PROXY", "https_proxy"):
        monkeypatch.delenv(name, raising=False)
    out = ea.verify(path, bpm=BPM, intro_bars=BARS)
    assert out["status"] == "not_heard" and "no API key" in out["reason"] and len(sent) == 1


def test_bad_file_and_unwritable_record_do_not_raise(tmp_path, monkeypatch):
    assert ea.verify(tmp_path / "missing.wav", bpm=BPM, intro_bars=BARS)["status"] == "not_heard"
    transport(monkeypatch, Reply())
    (tmp_path / "file").write_text("x")
    out = ea.verify(write(tmp_path, loop()), bpm=BPM, intro_bars=BARS, out_dir=tmp_path / "file")
    assert (out["status"], out["record"]) == ("heard_ok", None)


def test_past_the_deadline_no_confirming_listen_starts(tmp_path):
    ask = scripted([finding("clash", 3)])
    out = ea.listen(write(tmp_path, loop()), BPM, BARS, ask=ask, deadline_s=-1)
    assert len(ask.prompts) == 1 and [f["type"] for f in out["possible"]] == ["clash"]
    assert "confirming listen was not made" in out["incomplete"]


def test_a_drum_like_transient_is_not_a_click_and_a_last_bar_stop_is_not_swept():
    x = loop()
    i = int(GEO.at(3, 2.5) * SR)
    x[i : i + 40] += 0.6 * np.where(np.arange(40) % 2, -1, 1).astype(np.float32)          # sharp but 40 samples wide
    end = int(GEO.switch_s * SR)
    x[end - int(0.3 * SR) : end] = 0                                                      # the beat stops to hand over
    assert [f["type"] for f in ea.screen(x, GEO)] == []
    assert ea.measure(finding("dropout", bar=8, beat=4), x, GEO)["status"] == "confirmed"


def test_a_redirect_does_not_carry_the_audio_to_another_host(monkeypatch):
    """Two real local servers and the real transport: a 307 repeats the POST with its body unless redirects are off."""
    got = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.server.name, len(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(307 if self.server.name == "first" else 500)
            if self.server.name == "first":
                self.send_header("Location", f"http://127.0.0.1:{other.server_port}/")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    first, other = (ThreadingHTTPServer(("127.0.0.1", 0), Handler) for _ in range(2))
    first.name, other.name = "first", "other"
    for server in (first, other):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(ea, "ENDPOINT", f"http://127.0.0.1:{first.server_port}/")
    monkeypatch.setattr(ea.requests, "post", REAL_POST)
    try:
        with pytest.raises(ea.EarUnavailable, match="HTTP 307"):
            ea.ask_gemini("m", b"audio", "p")
    finally:
        for server in (first, other):
            server.shutdown()
            server.server_close()
    assert [name for name, _ in got] == ["first"] and got[0][1] > 0


@pytest.mark.parametrize("spoil, reason", [
    (lambda x: x * 0, "silent"),
    (lambda x: np.where(np.arange(len(x)) == 5 * SR, np.nan, x), "not a number"),
    (lambda x: x[:6 * SR], "ends before"),
    (lambda x: x[:int(GEO.switch_s * SR)], "ends before"),
])
def test_a_file_that_cannot_be_judged_is_not_a_pass_and_is_not_sent(tmp_path, monkeypatch, spoil, reason):
    monkeypatch.setattr(ea, "report", lambda *a, **k: None)
    sent = transport(monkeypatch, Reply())
    out = ea.verify(write(tmp_path, spoil(loop())), bpm=BPM, intro_bars=BARS)
    assert out["status"] == "not_heard" and reason in out["reason"] and sent == []


def test_stereo_that_cancels_in_mono_is_not_a_pass(tmp_path, monkeypatch):
    """The ear gets the mono sum, so it would be sent silence."""
    monkeypatch.setattr(ea, "report", lambda *a, **k: None)
    sent = transport(monkeypatch, Reply())
    x = loop()
    sf.write(tmp_path / "a.wav", np.stack([x, -x], 1), SR, subtype="FLOAT")
    out = ea.verify(tmp_path / "a.wav", bpm=BPM, intro_bars=BARS)
    assert out["status"] == "not_heard" and "silent" in out["reason"] and sent == []


@pytest.mark.parametrize("odd", [{"bar": "3-4"}, {"bar": None}, {"bar": float("nan")}, {"bar": 10 ** 400}, {"beat": "and"},
                                 {"beat": float("nan")}, {"sure": "high"}, {"sure": float("nan")}, {"severity": "bad"}])
def test_a_claim_with_an_unreadable_number_is_kept_with_safe_numbers(tmp_path, odd):
    ask = scripted([{**finding("clash", 3), **odd}], [])
    out = ea.listen(write(tmp_path, loop()), BPM, BARS, ask=ask)
    assert [f["type"] for f in out["possible"]] == ["clash"]
    json.dumps(out, allow_nan=False)


def test_a_claim_with_an_unreadable_type_is_kept_as_another_fault():
    assert [f["type"] for f in ea.parse_findings({"findings": [{"type": ["click"], "bar": 2}]}, GEO)] == ["other"]


def test_a_failed_confirming_listen_does_not_hide_a_measured_fault(tmp_path, monkeypatch):
    monkeypatch.setattr(ea, "report", lambda *a, **k: None)
    x = loop()
    x[int(GEO.at(3) * SR)] += 0.6
    both = '{"findings":[{"type":"clash","bar":3},{"type":"click","bar":3}]}'
    transport(monkeypatch, Reply(content=both), Reply(402))
    out = ea.verify(write(tmp_path, x), bpm=BPM, intro_bars=BARS)
    assert out["status"] == "heard_faults" and [f["type"] for f in out["findings"]] == ["click"]
    assert "confirming listen failed" in out["reason"]


def test_a_last_bar_stop_does_not_hide_an_earlier_hole():
    x = loop()
    a, end = int(GEO.at(5) * SR), int(GEO.switch_s * SR)
    x[a - int(0.1 * SR) : a] = 0
    x[end - int(0.3 * SR) : end] = 0
    assert [(f["type"], f["bar"]) for f in ea.screen(x, GEO)] == [("dropout", 4)]


def test_a_silent_vocal_stem_is_not_a_leftover_vocal_where_the_beat_stops():
    x = loop()
    end = int(GEO.switch_s * SR)
    x[end - int(0.3 * SR) : end] = 0
    silent = np.zeros((len(x), 2), np.float32)
    assert ea.screen(x, GEO, vocals=silent) == []
    sung = silent.copy()
    a, b = int(GEO.at(3) * SR), int(GEO.at(4) * SR)
    sung[a:b] = (np.random.default_rng(5).standard_normal((b - a, 1)) * 0.2).astype(np.float32)      # changes, as a voice does
    assert ea.screen(x, GEO, vocals=sung) == []                  # the stem is loud, the voice is not in the audio
    heard = x + sung[:, 0] if x.ndim == 1 else x + sung
    assert ("leftover_vocal", 3) in [(f["type"], f["bar"]) for f in ea.screen(heard, GEO, vocals=sung)]


@pytest.mark.parametrize("bar", [5, 10, 11, 12, 16])
def test_the_songs_own_singing_never_confirms_a_leftover_vocal(bar):
    x = loop(20)
    vocals = np.zeros((len(x), 2), np.float32)
    vocals[int(GEO.switch_s * SR) + 200 :] = 0.1
    assert ea.measure(finding("leftover_vocal", bar), x, GEO, vocals=vocals)["status"] == "not confirmed"
    assert ea.measure(finding("off_beat", bar), x, GEO)["status"] == "not confirmed"


def test_odd_characters_in_the_answer_do_not_lose_the_record(tmp_path, monkeypatch):
    """Dollar signs are math to matplotlib, and a Windows locale cannot encode every letter."""
    real = Path.write_text
    monkeypatch.setattr(Path, "write_text", lambda self, text, encoding=None: real(self, text, encoding or "cp1252"))
    x = loop()
    x[int(GEO.at(3) * SR)] += 0.6
    odd = {**finding("click"), "what": "a $\\frac$ tick \u2192 \u0646\u0642\u0631\u0629", "fix": "cut $x^$"}
    out = ea.verify(write(tmp_path, x), bpm=BPM, intro_bars=BARS, out_dir=tmp_path / "out", ask=scripted([odd]))
    assert out["record"] and "\u2192" in (tmp_path / "out" / "audit.md").read_text(encoding="utf-8")
    assert (tmp_path / "out" / "finding-1.png").stat().st_size > 0


def test_the_record_keeps_the_cost_of_a_failed_listen(tmp_path, monkeypatch):
    transport(monkeypatch, Reply(content="broken"))
    out = ea.verify(write(tmp_path, loop()), bpm=BPM, intro_bars=BARS, out_dir=tmp_path / "out")
    ear = json.loads((tmp_path / "out" / "audit.json").read_text())["ear"]
    assert out["status"] == "not_heard" and ear["cost_usd"] == out["cost_usd"] > 0


def _noise(level: float) -> np.ndarray:
    return level * np.random.default_rng(3).standard_normal(len(loop(20))).astype(np.float32)


def _changed(kind: str) -> np.ndarray:
    """A 20-bar loop with a little top end and one fault of ``kind``, just past its limit."""
    x, hiss, switch = loop(20), _noise(0.01), int(GEO.switch_s * SR)
    if kind == "intro_quiet":
        x[:switch] *= 10 ** (-4.2 / 20)
    elif kind == "intro_loud":
        x[:switch] *= 10 ** (1.7 / 20)
    elif kind == "abrupt_switch":
        x[switch:] *= 10 ** (7 / 20)
    elif kind == "weak_bass":
        x[:switch] = 0.3 * ea._band(x, SR, high=ea.BASS_HZ)[:switch]
    elif kind == "muffled":
        hiss[:switch] *= 0.2
    elif kind == "riser_unresolved":
        hiss[int(GEO.at(7) * SR) : int(GEO.at(8) * SR)] *= 10
    return x + hiss


@pytest.mark.parametrize("kind", ["intro_quiet", "intro_loud", "abrupt_switch", "weak_bass", "muffled", "riser_unresolved"])
def test_level_tone_and_riser_checks_can_fail_and_pass(kind):
    assert ea.measure(finding(kind), _changed(kind), GEO)["status"] == "confirmed"
    assert ea.measure(finding(kind), _changed("none"), GEO)["status"] == "not confirmed"


def test_the_clip_and_its_bar_times_match_the_grid():
    """24 kHz mono, and bar times counted from the start of the clip that is sent, not of the file."""
    geo = ea.Geometry(BPM, 20)
    wav = ea.wav_bytes(np.concatenate((loop(26), np.zeros(SR, np.float32))), SR, 12.01, 52.01)
    data, rate = sf.read(io.BytesIO(wav))
    assert rate == ea.EAR_RATE and data.ndim == 1 and len(data) / rate == pytest.approx(40, abs=0.01)
    text = ea.prompt_for(geo, 12.01, 52.01)
    assert "bar 7 at 0.00 s; bar 8 at 2.00 s" in text and "bar 6 at" not in text
    assert "original song starts at bar 21" in text


@pytest.mark.parametrize("kind,status,fails", [
    ("click", "confirmed", True), ("clash", "only audible", True), ("click", "not confirmed", False),
    ("off_beat", "measured only", False), ("leftover_vocal", "measured only", True)])
def test_what_only_the_sweep_measured_is_noted_and_does_not_fail_a_file(kind, status, fails):
    assert ea.is_fault({"type": kind, "status": status}) is fails
