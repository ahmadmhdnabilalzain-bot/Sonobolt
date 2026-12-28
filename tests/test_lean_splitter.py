"""One place names the splitter for both paths; the Aiode adapter, with made-up answers only (nothing is ever sent)."""
from __future__ import annotations

import io
import json

import numpy as np
import pytest
import requests
import soundfile as sf

from djai.lean import ModelError, analyze, splitter, stems_aiode
from djai.lean.web import stems as web_stems

RATE = 44100


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in (splitter.ENV, splitter.AIODE_LEGAL_ENV, stems_aiode.KEY_ENV, "DJAI_PRODUCTION", "MVSEP_API_KEY"):
        monkeypatch.delenv(name, raising=False)

    def no_network(*a, **k):
        raise AssertionError("a test tried to reach the network")

    monkeypatch.setattr(requests.Session, "request", no_network)


# ---------------------------------------------------------------- one place

@pytest.mark.parametrize("name", [None, "local", "aiode", "htdemucs"])
def test_both_paths_ask_the_same_place(monkeypatch, tmp_path, name):
    asked = []

    def fake(which):
        def run(source, stems, **kw):
            asked.append(which)
            folder = stems / "htdemucs" / which
            folder.mkdir(parents=True, exist_ok=True)
            for s in splitter.STEMS:
                (folder / f"{s}.wav").write_bytes(b"x")
        return run

    for which in splitter.SPLITTERS:
        monkeypatch.setitem(splitter.SPLITTERS, which, fake(which))
        monkeypatch.setattr(splitter, which, fake(which))
    monkeypatch.setenv(splitter.AIODE_LEGAL_ENV, "1")
    if name:
        monkeypatch.setenv(splitter.ENV, name)
    analyze.separate(tmp_path / "s.wav", tmp_path / "cli")
    quiet = dict(log=lambda m: None, progress=lambda f: None)
    web_stems.backend()(tmp_path / "s.wav", tmp_path / "web", 8.0, **quiet)
    if name == "htdemucs":                      # the web's htdemucs goes through analyze.separate, the same place
        assert asked == ["htdemucs", "htdemucs"]
    else:
        assert asked == ([name, name] if name else ["htdemucs", "local"])       # each path's default, as before


def test_the_command_line_keeps_its_default_when_the_server_asks_mvsep(monkeypatch):
    monkeypatch.setenv(splitter.ENV, "mvsep")
    assert splitter.command_line_name() == "htdemucs"
    with pytest.raises(ValueError, match="not one of"):
        splitter.split("mvsep", "a.wav", "out")


def test_the_web_app_does_not_start_on_aiode_before_the_legal_texts_name_it(monkeypatch):
    monkeypatch.setenv(splitter.ENV, "aiode")
    with pytest.raises(ValueError, match="legal texts"):
        web_stems.backend()
    monkeypatch.setenv(splitter.AIODE_LEGAL_ENV, "1")
    assert web_stems.backend() is web_stems.aiode


# ---------------------------------------------------------------- the adapter, against a made-up Aiode

def _song(tmp_path, seconds=4.0):
    rng = np.random.default_rng(1)
    parts = {k: (0.1 * rng.standard_normal((int(seconds * RATE), 2))).astype(np.float32)
             for k in ("vocals", "drums", "bass", "residual")}
    path = tmp_path / "Secret Title - Artist.wav"
    sf.write(path, sum(parts.values()), RATE, subtype="FLOAT")
    return path, parts


class Reply:
    def __init__(self, status=200, body=None, content=b"", headers=None):
        self.status_code, self.body, self.content, self.headers = status, body, content, headers or {}

    def json(self):
        if self.body is None:
            raise ValueError("no body")
        return self.body


class Aiode:
    """Answers as the documentation describes. ``trouble``: replies (or exceptions) given first, by path ending."""

    def __init__(self, parts, trouble=None, status=("running", "succeeded"), cut=0, missing=()):
        self.parts, self.trouble, self.status, self.cut, self.missing = parts, trouble or {}, list(status), cut, missing
        self.calls = []

    def request(self, method, url, headers=None, timeout=None, allow_redirects=True, **kw):
        assert allow_redirects is False and url.startswith(stems_aiode.HOST + "/") and timeout
        data = kw.pop("data", None)
        self.calls.append({"method": method, "url": url, "headers": headers, "sent": data.read() if data else None, **kw})
        for end, queue in self.trouble.items():
            if url.endswith(end) and queue:
                got = queue.pop(0)
                if isinstance(got, Exception):
                    raise got
                return got
        if url.endswith("/v1/uploads"):
            return Reply(201, {"url": f"{stems_aiode.HOST}/v1/assets/up"})
        if url.endswith("/stem-separation/requests"):
            return Reply(202, {"request_id": "r1", "status": "queued"})
        if url.endswith("/music/requests/r1"):
            status = self.status.pop(0) if len(self.status) > 1 else self.status[0]
            ready = [p for p in ("vocals", "drums", "bass") if p not in self.missing]
            takes = [{"take_id": p, "generated_audio_url": f"{stems_aiode.HOST}/v1/assets/{p}"} for p in (*ready, "residual")]
            stems = [{"name": p, "prompt": p, "status": "ready" if p in ready else "not_found"}
                     for p in ("vocals", "drums", "bass")]
            return Reply(body={"status": status, "result": {"takes": takes, "stems": stems, "residual": {"status": "ready"}}})
        x = self.parts[url.rsplit("/", 1)[1]]
        buf = io.BytesIO()
        sf.write(buf, x[: len(x) - self.cut], RATE, format="WAV", subtype="FLOAT")
        return Reply(content=buf.getvalue())

    def posts(self, end):
        return [c for c in self.calls if c["method"] == "POST" and c["url"].endswith(end)]


def _run(path, out, fake, **kw):
    log = []
    got = stems_aiode.separate(path, out, session=fake, sleep=lambda s: None, log=log.append, **kw)
    return got, log


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv(stems_aiode.KEY_ENV, "sk-secret-123")


def test_the_five_files_come_out_and_add_up_and_nothing_names_the_song(tmp_path, key):
    path, parts = _song(tmp_path)
    fake = Aiode(parts)
    got, log = _run(path, tmp_path / "out", fake)
    read = {k: sf.read(got[k], dtype="float32", always_2d=True)[0] for k in stems_aiode.OUT}
    assert np.allclose(read["other"], parts["residual"], atol=1e-6)
    assert np.allclose(read["melody"], parts["residual"] + parts["bass"], atol=1e-6)
    assert np.allclose(sum(read[k] for k in splitter.STEMS), sf.read(path, dtype="float32")[0], atol=1e-5)
    upload, create = fake.posts("/v1/uploads")[0], fake.posts("/stem-separation/requests")[0]
    assert upload["params"] == {"filename": "audio.wav"} and upload["sent"][:4] == b"RIFF"
    assert create["json"] == {"audio_url": f"{stems_aiode.HOST}/v1/assets/up", "mode": "custom",
                              "prompts": ["vocals", "drums", "bass"]}
    assert create["headers"]["Idempotency-Key"] and "Idempotency-Key" not in upload["headers"]
    assert not any("Secret" in json.dumps({k: v for k, v in c.items() if k != "sent"}, default=str) for c in fake.calls)
    assert all("Authorization" not in c["headers"] for c in fake.calls if "/v1/assets/" in c["url"])
    assert "about 10 tokens" in log[0] and "sk-secret" not in " ".join(log)
    assert "request_id" in (tmp_path / "out" / stems_aiode.STATE).read_text()
    assert "sk-secret" not in (tmp_path / "out" / stems_aiode.STATE).read_text()


def test_the_cost_said_first_is_ten_tokens_a_stem_minute_with_a_least_of_ten():
    assert stems_aiode.expected_tokens(4) == 10.0 and stems_aiode.expected_tokens(180) == 90.0


def test_busy_answers_and_lost_replies_are_asked_again_under_the_same_key(tmp_path, key):
    path, parts = _song(tmp_path)
    fake = Aiode(parts, trouble={"/stem-separation/requests": [requests.Timeout(), Reply(429, {"error": "rate_limited"},
                                                                                     headers={"Retry-After": "7"}),
                                                                Reply(502, {"error": "upstream_timeout"})]})
    _run(path, tmp_path / "out", fake)
    keys = {c["headers"]["Idempotency-Key"] for c in fake.posts("/stem-separation/requests")}
    assert len(fake.posts("/stem-separation/requests")) == 4 and len(keys) == 1 and len(fake.posts("/v1/uploads")) == 1


def test_a_run_that_died_is_resumed_and_not_paid_again(tmp_path, key):
    path, parts = _song(tmp_path)
    first = Aiode(parts, trouble={"/v1/assets/drums": [Reply(404, {"error": "not_found"})]})
    with pytest.raises(stems_aiode.AiodeRefused, match="download was refused"):
        _run(path, tmp_path / "out", first)
    again = Aiode(parts)
    _run(path, tmp_path / "out", again)
    assert again.posts("/v1/uploads") == [] and again.posts("/stem-separation/requests") == []
    once = Aiode(parts)
    _run(path, tmp_path / "out", once)
    assert once.calls == []                                                     # the files are there


def test_a_request_never_answered_is_sent_again_with_the_same_key_and_upload(tmp_path, key):
    path, parts = _song(tmp_path)
    first = Aiode(parts, trouble={"/stem-separation/requests": [requests.ConnectionError()] * stems_aiode.TRIES})
    with pytest.raises(ModelError, match="failed 5 times"):
        _run(path, tmp_path / "out", first)
    again = Aiode(parts)
    _run(path, tmp_path / "out", again)
    assert again.posts("/v1/uploads") == []
    assert again.posts("/stem-separation/requests")[0]["headers"]["Idempotency-Key"] == \
        first.posts("/stem-separation/requests")[0]["headers"]["Idempotency-Key"]


@pytest.mark.parametrize("kw, words", [({"status": ("failed",)}, "could not separate"),
                                       ({"cut": RATE}, "for a song of")])
def test_a_failed_job_or_a_short_part_is_an_error_and_writes_no_stems(tmp_path, key, kw, words):
    path, parts = _song(tmp_path)
    with pytest.raises(ModelError, match=words):
        _run(path, tmp_path / "out", Aiode(parts, **kw))
    assert not list((tmp_path / "out").glob("*.wav"))


def test_parts_that_do_not_add_up_are_refused(tmp_path, key):
    path, parts = _song(tmp_path)
    with pytest.raises(ModelError, match="do not add up"):
        _run(path, tmp_path / "out", Aiode({**parts, "bass": parts["bass"] * 0}))


def test_a_part_not_found_is_silence(tmp_path, key):
    path, parts = _song(tmp_path)
    parts = {**parts, "bass": parts["bass"] * 0}
    sf.write(path, sum(parts.values()), RATE, subtype="FLOAT")
    got, _ = _run(path, tmp_path / "out", Aiode(parts, missing=("bass",)))
    assert not sf.read(got["bass"])[0].any()


def test_without_a_key_or_leave_or_within_the_limits_nothing_is_sent(tmp_path, monkeypatch):
    path, parts = _song(tmp_path)
    fake = Aiode(parts)
    with pytest.raises(stems_aiode.AiodeRefused, match="No Aiode key"):
        _run(path, tmp_path / "out", fake)
    monkeypatch.setenv(stems_aiode.KEY_ENV, "k")
    with pytest.raises(stems_aiode.AiodeRefused, match="legal texts"):
        _run(path, tmp_path / "out", fake, customer=True)
    monkeypatch.setenv("DJAI_PRODUCTION", "1")
    with pytest.raises(stems_aiode.AiodeRefused, match="legal texts"):
        _run(path, tmp_path / "out", fake)
    monkeypatch.delenv("DJAI_PRODUCTION")
    for seconds in (2.0, 601.0):
        long = tmp_path / "long.wav"
        sf.write(long, np.zeros((int(seconds * 8000), 2), np.float32), 8000)
        with pytest.raises(stems_aiode.AiodeRefused, match="3 seconds to 10 minutes"):
            _run(long, tmp_path / "out", fake)
    assert fake.calls == []


def test_a_refused_request_is_not_asked_twice(tmp_path, key):
    path, parts = _song(tmp_path)
    fake = Aiode(parts, trouble={"/stem-separation/requests": [Reply(402, {"error": "insufficient_tokens",
                                                                          "message": "Buy more."})]})
    with pytest.raises(stems_aiode.AiodeRefused, match="402 insufficient_tokens Buy more"):
        _run(path, tmp_path / "out", fake)
    assert len(fake.posts("/stem-separation/requests")) == 1
