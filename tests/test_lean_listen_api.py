"""The maker-neutral listener and its Qwen adapter, against a fake service on this machine. No test reaches a real one."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

from djai.lean import listen_api
from djai.lean.listen_api import qwen

TONE = (0.2 * np.sin(np.arange(44100) / 30)).astype(np.float32)


@pytest.fixture
def service(monkeypatch):
    """A fake chat endpoint; ``seen`` holds what arrived, ``reply`` can be changed by the test."""
    state = {"seen": [], "status": 200, "model": qwen.MODEL, "done": True}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["seen"].append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(state["status"])
            self.send_header("Location", "http://elsewhere.invalid/")
            self.end_headers()
            events = [{"model": state["model"], "choices": [{"delta": {"content": '{"fault":"clean",'}}]},
                      {"model": state["model"], "choices": [{"delta": {"content": '"bar":0}'}}]},
                      {"model": state["model"], "choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 10}}]
            lines = [f"data: {json.dumps(e)}\n\n" for e in events] + (["data: [DONE]\n\n"] if state["done"] else [])
            self.wfile.write("".join(lines).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv(listen_api.NAME_ENV, "qwen")
    monkeypatch.setenv("DJAI_EAR_AUDIT", "1")
    monkeypatch.setenv(qwen.KEY_ENV, "fake-key")
    monkeypatch.setenv(qwen.ENDPOINT_ENV, f"http://127.0.0.1:{server.server_port}/compatible-mode/v1")
    yield state
    server.shutdown()


def ask(cap=1.0, budget=None):
    return listen_api.listen(qwen.Qwen(), TONE, 44100, "what?", budget or listen_api.Budget(cap))


def test_the_whole_file_goes_at_16_khz_and_the_answer_is_charged(service):
    budget = listen_api.Budget(1.0)
    heard = ask(budget=budget)
    assert heard.text == '{"fault":"clean","bar":0}' and heard.requests == 1
    assert budget.spent_usd == pytest.approx((100 * qwen.PRICE_IN + 10 * qwen.PRICE_OUT) / 1e6)
    body = service["seen"][0]
    audio = body["messages"][0]["content"][0]["input_audio"]["data"]
    assert body["model"] == qwen.MODEL and body["stream"] and audio.startswith("data:audio/wav;base64,")
    assert len(audio) == pytest.approx(16000 * 2 * 4 / 3, rel=0.01)


@pytest.mark.parametrize("name, value", [(listen_api.NAME_ENV, None), ("DJAI_EAR_AUDIT", "0"), (qwen.KEY_ENV, None),
                                         (qwen.ENDPOINT_ENV, None), (qwen.ENDPOINT_ENV, "https://example.com/v1"),
                                         (qwen.ENDPOINT_ENV, "http://dashscope-intl.aliyuncs.com/v1")])
def test_nothing_is_sent_when_anything_is_missing(service, monkeypatch, name, value):
    monkeypatch.delenv(name) if value is None else monkeypatch.setenv(name, value)
    with pytest.raises(listen_api.ListenerOff):
        ask()
    assert not service["seen"]


def test_the_cap_is_zero_unless_given(service):
    with pytest.raises(listen_api.ListenerOff, match="cap"):
        listen_api.listen(qwen.Qwen(), TONE, 44100, "what?", listen_api.Budget())
    assert not service["seen"]


@pytest.mark.parametrize("change", [{"status": 307}, {"status": 500}, {"model": "another"}, {"done": False}])
def test_a_bad_answer_stops_at_two_requests_and_is_charged(service, change):
    service.update(change)
    budget = listen_api.Budget(1.0)
    with pytest.raises(listen_api.ListenerFailed) as failed:
        ask(budget=budget)
    assert failed.value.requests == len(service["seen"]) == 2 and budget.spent_usd > 0
    assert "fake-key" not in str(failed.value)
