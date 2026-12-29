"""The Google adapter against a stand-in on this machine: nothing leaves it (the address is replaced in every test)."""
from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean import ear_audit, intro_ear, intro_pair_set, intro_pairs, listen_api  # noqa: E402
from djai.lean.listen_api import google, qwen  # noqa: E402

TONE = 0.1 * np.sin(np.linspace(0, 2000, 44100)).astype(np.float32)


def _reply(text='{"choice": "1"}', finish="stop", out=100, **changed) -> dict:
    return {"model": f"models/{google.MODEL}",
            "choices": [{"finish_reason": finish, "message": {"content": text}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 100 + out}, **changed}


@pytest.fixture
def service(monkeypatch):
    state = {"seen": [], "status": 200, "reply": _reply()}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["seen"].append((self.path, dict(self.headers), body))
            out = json.dumps(state["reply"]).encode()
            self.send_response(state["status"])
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(google, "URL", f"http://127.0.0.1:{server.server_port}/v1beta/openai/chat/completions")
    for name in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(listen_api.NAME_ENV, "google")
    monkeypatch.setenv("DJAI_EAR_AUDIT", "1")
    monkeypatch.setenv(ear_audit.KEY_ENV, "placeholder")
    yield state
    server.shutdown()


def _ask(budget=None):
    return listen_api.listen(google.Google(), TONE, 44100, "what?", budget or listen_api.Budget(1.0), tries=1,
                             accept=lambda text: json.loads(text))


def test_one_bounded_request_with_the_key_in_the_header_and_thinking_charged(service):
    heard = _ask()
    assert heard.text == '{"choice": "1"}' and (heard.input_tokens, heard.output_tokens) == (100, 100)
    assert heard.cost_usd == pytest.approx((100 * 4 + 100 * 20) / 1e6)
    (path, headers, body), = service["seen"]
    assert path == "/v1beta/openai/chat/completions"
    assert headers["Authorization"] == "Bearer placeholder"
    assert (body["model"], body["max_tokens"], body["reasoning_effort"]) == (google.MODEL, 2048, "low")
    words, audio = body["messages"][0]["content"]
    assert base64.b64decode(audio["input_audio"]["data"])[:4] == b"RIFF" and words == {"type": "text", "text": "what?"}
    assert google.Google().worst_cost_usd(1.0, "what?") == pytest.approx((37 * 4 + 2048 * 20) / 1e6)


def test_a_cut_off_reply_is_charged_what_it_cost_and_is_no_answer(service):
    service["reply"] = _reply('{"ch', finish="length")
    budget = listen_api.Budget(1.0)
    with pytest.raises(listen_api.ListenerFailed) as failed:
        _ask(budget)
    assert failed.value.cost_usd == pytest.approx((100 * 4 + 100 * 20) / 1e6) == budget.spent_usd


@pytest.mark.parametrize("status, reply", [(400, _reply()), (307, _reply()), (200, _reply(model="another")),
                                           (200, _reply(choices=[])), (200, [])])
def test_a_reply_that_cannot_be_trusted_is_charged_at_the_worst(service, status, reply):
    service["status"], service["reply"] = status, reply
    budget = listen_api.Budget(1.0)
    with pytest.raises(listen_api.ListenerFailed):
        _ask(budget)
    assert budget.spent_usd == pytest.approx(google.Google().worst_cost_usd(1.0, "what?")) and len(service["seen"]) == 1


def test_no_usage_is_charged_at_the_worst(service):
    service["reply"] = _reply(usage={})
    heard = _ask()
    assert heard.cost_usd == pytest.approx(google.Google().worst_cost_usd(1.0, "what?"))


@pytest.mark.parametrize("name, value", [(listen_api.NAME_ENV, "qwen"), ("DJAI_EAR_AUDIT", "0"), (ear_audit.KEY_ENV, None)])
def test_off_sends_nothing(service, monkeypatch, name, value):
    monkeypatch.delenv(name) if value is None else monkeypatch.setenv(name, value)
    with pytest.raises(listen_api.ListenerOff):
        _ask()
    assert not service["seen"]


def test_the_switch_picks_the_listener_and_the_mark_names_its_model(service, monkeypatch):
    assert intro_ear.model_name() == google.MODEL == intro_pairs.mark([])["model"]
    assert isinstance(intro_ear.Door("unused", "s", "l").listener, google.Google)
    monkeypatch.delenv(listen_api.NAME_ENV)
    assert intro_ear.model_name() == qwen.MODEL == intro_pairs.mark([])["model"]


def test_a_pair_is_asked_through_the_door(service, tmp_path):
    clip = ear_audit.wav_bytes(TONE, 44100, 0.0, 1.0)
    door = intro_ear.Door(tmp_path, "song", "pairs", 1.0, 1.0)
    choice, usage = intro_pairs._ask(door, "beat", clip, clip, "beat:ab")
    assert choice == "1" and usage["cost_usd"] == pytest.approx((100 * 4 + 100 * 20) / 1e6)


def _trial(monkeypatch, tmp_path, out_tokens):
    """The whole trial on made-up clips; ``out_tokens(n)``: the output the stand-in bills for request ``n``."""
    clip = ear_audit.wav_bytes(TONE, 44100, 0.0, 1.0)
    monkeypatch.setattr(intro_pair_set, "build",
                        lambda: [{g: dict.fromkeys(intro_pairs.KIND_OF, clip)
                                  for g in ("reference", "untouched", "faulted")} for _ in range(2)])
    sent = []

    def hear(self, mono, rate, prompt):
        sent.append(prompt)
        out = out_tokens(len(sent))
        return listen_api.Heard('{"choice": "neither"}', google.MODEL, 1, 100, out, google._cost(100, out))

    monkeypatch.setattr(google.Google, "hear", hear)
    return intro_pairs.run(tmp_path, 1.0), len(sent)


def test_two_requests_measure_the_price_and_a_dear_projection_ends_the_trial(service, tmp_path, monkeypatch):
    found, sent = _trial(monkeypatch, tmp_path, lambda n: 1200)              # US$0.0244 a request, 1.07 for 44
    assert sent == 2 and "projected" in found["stopped"] and not found["passed"]


def test_a_reply_over_its_reservation_does_not_end_the_trial_and_the_cap_holds(service, tmp_path, monkeypatch):
    found, sent = _trial(monkeypatch, tmp_path, lambda n: 3000 if n == 5 else 100)    # reserved for 2048 at most
    assert sent == 44 and not found["stopped"] and found["choices"] == {"1": 0, "2": 0, "neither": 44}
    spend = json.loads((tmp_path / "pairs" / intro_ear.LEDGER).read_text())
    assert len(spend["over_worst"]) == 1 and not spend.get("stopped") and spend["run_usd"] < 1.0
    assert "\"neither\" 44" in intro_pairs.table(found)


def test_the_cap_still_ends_it_when_replies_stay_dear(service, tmp_path, monkeypatch):
    found, sent = _trial(monkeypatch, tmp_path, lambda n: 100 if n < 5 else 4000)     # US$0.08 each from the fifth
    assert sent < 44 and "cap" in found["stopped"] and found["cost_usd"] <= 1.0


def test_one_long_first_answer_does_not_end_the_trial(service, tmp_path, monkeypatch):
    found, sent = _trial(monkeypatch, tmp_path, lambda n: 2000 if n == 1 else 100)    # US$0.04, then 0.0024
    assert sent == 44 and not found["stopped"] and found["cost_usd"] < 1.0


@pytest.mark.parametrize("status", [401, 403, 404])
def test_a_refused_request_ends_the_trial_at_once(service, tmp_path, monkeypatch, status):
    clip = ear_audit.wav_bytes(TONE, 44100, 0.0, 1.0)
    monkeypatch.setattr(intro_pair_set, "build",
                        lambda: [{g: dict.fromkeys(intro_pairs.KIND_OF, clip)
                                  for g in ("reference", "untouched", "faulted")} for _ in range(2)])
    service["status"] = status
    found = intro_pairs.run(tmp_path, 1.0)
    assert found["stopped"] == f"HTTP {status}" and len(service["seen"]) == 1


def test_too_many_requests_is_waited_out(service, monkeypatch):
    waits = []
    monkeypatch.setattr(google.time, "sleep", waits.append)
    service["status"] = 429
    with pytest.raises(listen_api.ListenerFailed, match="HTTP 429"):
        _ask()
    assert waits == list(google.RATE_WAITS_S) and len(service["seen"]) == len(google.RATE_WAITS_S) + 1
