"""The producer's ears against stand-ins: no test reaches a real listener. The stand-in "honest" listener reads the
synthetic audio it is sent, so what it says of a clip comes from what is in it."""
import io
import json
import threading
import wave
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import listen_api
from djai.lean.listen_api import Heard, qwen
from djai.lean.producer import hearing

RATE, BPM = 8000, 120                     # a bar is 2 s, a beat 0.5 s; a low rate keeps the tests quick
BAR = int(240 / BPM * RATE)
VOICE_HZ, MELODY_HZ, OTHER_HZ, KICK_HZ = 1000.0, 330.0, 392.0, 60.0
SECTIONS = [{"name": "intro", "kind": "intro", "from": 1, "to": 5}, {"name": "verse", "kind": "verse", "from": 5, "to": 13},
            {"name": "chorus", "kind": "chorus", "from": 13, "to": 21}, {"name": "out", "kind": "outro", "from": 21, "to": 33}]


def tone(hz, a, b, amp):
    t = np.arange(a, b) / RATE
    return (amp * np.sin(2 * np.pi * hz * t)).astype(np.float32)


def stereo(x):
    return np.stack([x, x], axis=1).astype(np.float32)


def kicks(frames, amp=0.5):
    out, n = np.zeros(frames, np.float32), int(0.08 * RATE)
    hit = tone(KICK_HZ, 0, n, amp)
    for at in range(0, frames - n, RATE // 2):
        out[at:at + n] = hit
    return out


class Material:
    rate, bpm, bars = RATE, BPM, 32
    parts = ("voice", "drums", "bass", "melody")
    sections = SECTIONS
    tunes = {"hook": {"from": 13, "bars": 4}}

    def __init__(self, melody_hz=MELODY_HZ):
        self.melody_hz = melody_hz

    def take(self, part, a, b, bpm, stretch=1, pitch=0):
        i, j = int(round((a - 1) * BAR)), int(round((b - 1) * BAR))
        if part == "voice":
            x = tone(VOICE_HZ * 2 ** (pitch / 12), i, j, 0.3)
            bar = 1 + np.arange(i, j) / BAR
            x[(bar < 5) | (bar >= 21)] = 0.0
            chorus = (bar >= 13) & (bar < 21)
            x[chorus] *= 1.4
        elif part == "drums":
            x = kicks(j - i)
        elif part == "bass":
            x = tone(110.0, i, j, 0.1)
        else:
            x = tone(self.melody_hz, i, j, 0.12)
        return stereo(x)


def score(style="afro_house"):
    return {"style": style, "bpm": BPM, "bars": 32,
            "sections": [{"name": "in", "kind": "intro", "from": 1, "to": 9, "energy": 0.3},
                         {"name": "build", "kind": "build", "from": 9, "to": 17, "energy": 0.6},
                         {"name": "drop", "kind": "drop", "from": 17, "to": 25, "energy": 1.0},
                         {"name": "break", "kind": "break", "from": 25, "to": 33, "energy": 0.4}],
            "tracks": [{"name": "kick", "sound": "kick.x", "play": [{"pattern": "X...x...x...x...", "from": 1, "to": 33}]},
                       {"name": "hook", "sound": "lead.x", "play": [{"tune": "hook", "from": 17, "to": 25}]},
                       {"name": "voice", "part": "voice", "play": [{"take": [5, 21], "at": 9}]}]}


def render(voice_amp=0.3, voice_hz=VOICE_HZ, drop_gain=1.6, gap_at=None):
    """The remix as the renderer would give it: voice from bar 9 to 25, a louder drop at 17 to 25."""
    n = 32 * BAR
    voice = tone(voice_hz, 0, n, voice_amp)
    voice[:8 * BAR] = 0
    voice[24 * BAR:] = 0
    back = kicks(n) + tone(110.0, 0, n, 0.08) + tone(MELODY_HZ, 0, n, 0.1)
    back[16 * BAR:24 * BAR] *= drop_gain
    mix = back + voice
    if gap_at is not None:
        mix[int(gap_at * BAR):int(gap_at * BAR) + RATE // 2] = 0
    return SimpleNamespace(rate=RATE, mix=stereo(mix), tracks={"voice": stereo(voice), "kick": stereo(back)}, at=lambda bar: int(round((bar - 1) * BAR)), report={})


# ------------------------------------------------------------------ the stand-in listener
@lru_cache(maxsize=64)
def turning(n, hz, rate):
    return np.exp(-2j * np.pi * hz * np.arange(n) / rate).astype(np.complex64)


def level(x, hz, rate):
    return 2 * abs(np.mean(x * turning(len(x), hz, rate))) if len(x) else 0.0


def tune_of(x, rate):
    found = max((min(level(x[i:i + rate], hz, rate) for i in (0, rate)), hz) for hz in (MELODY_HZ, OTHER_HZ))
    return found[1] if found[0] > 0.03 else None


def halves(x, rate):
    """The two recordings of a joined file: around the longest run of exact silence."""
    quiet = np.flatnonzero(np.abs(x) < 1e-7)
    runs = np.split(quiet, np.flatnonzero(np.diff(quiet) > 1) + 1)
    gap = max(runs, key=len)
    return x[:gap[0]], x[gap[-1] + 1:]


def sung(x, rate):
    """Is the singer's tone in any second of the clip."""
    return max(level(x[i:i + rate], VOICE_HZ, rate) for i in range(0, len(x) - rate + 1, rate)) > 0.02


class Stand:
    """A ``Listener``. ``mood``: "honest", "agrees" (yes to everything), "grumbles" (bad to everything),
    "second" (always the second recording)."""
    name = "qwen"

    def __init__(self, mood="honest", bpm=BPM, style="afro house"):
        self.mood, self.bpm, self.style, self.asked = mood, bpm, style, []

    def worst_cost_usd(self, seconds, prompt):
        return 0.02

    def hear(self, mono, rate, prompt):
        self.asked.append((len(mono) / rate, prompt))
        return Heard(json.dumps(self.answer(np.asarray(mono, float), rate, prompt)), qwen.MODEL, 1, 500, 900, 0.004)

    def answer(self, x, rate, prompt):
        if '"better"' in prompt or '"choice"' in prompt:
            key = "better" if '"better"' in prompt else "choice"
            if self.mood in ("second", "agrees", "grumbles"):
                return {key: "2", "why": "because"}
            a, b = halves(x, rate)
            ratio = 20 * np.log10(np.sqrt(np.mean(b ** 2)) / np.sqrt(np.mean(a ** 2)))
            return {key: "neither" if abs(ratio) < 0.5 else "2" if ratio > 0 else "1", "why": "louder"}
        return {"style": self.style, "mood": "bright", "singalong": "the high tune", "carriers": ["voice", "melody"],
                "lift_at_s": 4.0, "singer": "clear and high", "must_keep": "the tune", "bpm": self.bpm,
                "singing": "yes" if sung(x, rate) else "no"}


def ears(stand=None, cap=5.0, kept=None):
    return hearing.Ears(stand or Stand(), cap_usd=cap, kept=kept)


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setenv(listen_api.NAME_ENV, "qwen")
    monkeypatch.setenv("DJAI_EAR_AUDIT", "1")


def two_kits(door, question="which is better?", **kw):
    return hearing.compare(render().mix[8 * BAR:16 * BAR], render(0.05).mix[8 * BAR:16 * BAR], question, door, rate=RATE, element="drum kit", **kw)


def test_off_unless_switched_on_and_says_why(monkeypatch):
    monkeypatch.delenv(listen_api.NAME_ENV, raising=False)
    stand = Stand()
    got = two_kits(ears(stand))
    assert got.better is None and "off" in got.text and not stand.asked
    assert "NOT HEARD" in hearing.meet(Material(), ears(stand)) and not stand.asked


def test_no_ears_at_all_is_not_heard():
    assert "NOT HEARD" in hearing.meet(Material(), None) and "no ears" in two_kits(None).text


def test_without_a_cap_nothing_is_sent(switched_on):
    stand = Stand()
    got = two_kits(ears(stand, cap=0.0))
    assert not stand.asked and "cap" in got.text


def test_the_cap_stops_further_calls_and_says_so(switched_on, tmp_path):
    stand = Stand()
    door = ears(stand, cap=0.04, kept=tmp_path)            # each request reserves 0.03 and costs 0.004
    text = hearing.meet(Material(), door)
    spent = json.loads((tmp_path / hearing.LEDGER).read_text())["run_usd"]
    assert spent <= 0.04 and 0 < len(stand.asked) < 5 and door.usd == pytest.approx(0.004 * len(stand.asked))
    assert "cap" in door.off and text


def test_nothing_is_paid_twice(switched_on, tmp_path):
    first, second = Stand(), Stand()
    one = hearing.meet(Material(), ears(first, kept=tmp_path))
    two = hearing.meet(Material(), ears(second, kept=tmp_path))
    assert first.asked and not second.asked and one == two


def test_the_cost_is_counted_as_estimated_and_as_real(switched_on):
    door = ears()
    two_kits(door)
    assert door.requests == 2 and door.usd == pytest.approx(0.008) and door.estimated_usd == pytest.approx(0.04)
    assert "2 requests" in door.account()


# ------------------------------------------------------------------ a whole remix is not the listener's to judge
def test_a_remix_gets_no_line_from_the_ears_and_nothing_is_asked(switched_on):
    stand = Stand("grumbles")
    assert hearing.hear(render(voice_amp=0.02), score(), Material(), ears(stand)) == [] and not stand.asked


def test_which_of_two_whole_mixes_is_better_is_not_asked(switched_on):
    stand = Stand()
    got = hearing.compare(render().mix, render(0.05).mix, "which is the better record?", ears(stand), rate=RATE)
    assert got.better is None and "element" in got.text and not stand.asked


def test_a_question_that_got_no_answer_is_not_read_as_no(switched_on):
    class TimesOut(Stand):
        def hear(self, mono, rate, prompt):
            raise listen_api.ListenerFailed("timed out", 1)

    assert two_kits(ears(TimesOut())).better is None and hearing._yes(None) is None


def test_compare_names_a_winner_only_when_both_orders_agree(switched_on):
    loud, quiet = render().mix[:8 * BAR], render().mix[:8 * BAR] * 0.5
    stand = Stand("second")
    assert hearing.compare(loud, quiet, "which hits harder?", ears(stand), rate=RATE, match=False, element="drum kit").better is None and len(stand.asked) == 2
    louder = hearing.compare(render().mix[:8 * BAR], render().mix[16 * BAR:24 * BAR], "which is louder?", ears(), rate=RATE, match=False, element="drum kit")
    assert louder.better == "b"


def test_compare_plays_both_at_one_loudness_and_asks_nothing_of_equals(switched_on):
    mix = render().mix[:8 * BAR]
    assert hearing.compare(mix, mix * 0.5, "which is better?", ears(), rate=RATE, element="drum kit").better is None      # matched: no difference
    stand = Stand()
    assert hearing.compare(mix, mix, "which is better?", ears(stand), rate=RATE, element="drum kit").better is None and not stand.asked


def test_meet_tells_what_it_heard_and_which_checks_came_out_right(switched_on):
    stand = Stand()
    text = hearing.meet(Material(), ears(stand))
    assert "the high tune" in text and "13 to 21" in text and "tempo right" in text and "chorus right" in text
    assert len(stand.asked) == 5 and all("120" not in p for _, p in stand.asked)          # it is not told the tempo


def test_meet_marks_wrong_answers(switched_on):
    text = hearing.meet(Material(), ears(Stand(bpm=93)))
    assert "tempo WRONG" in text and "DO NOT RELY" not in text
    assert "DO NOT RELY" in hearing.meet(Material(), ears(Stand("grumbles", bpm=93)))


def test_through_the_real_adapter_against_a_stand_in_service(monkeypatch, switched_on):
    seen = []
    stand = Stand()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            import base64
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            audio, words = body["messages"][0]["content"]
            with wave.open(io.BytesIO(base64.b64decode(audio["input_audio"]["data"].split(",")[1]))) as w:
                rate, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            seen.append((rate, len(x) / rate))
            reply = json.dumps(stand.answer(np.where(np.abs(x) < 4e-5, 0.0, x), rate, words["text"]))
            events = [{"model": qwen.MODEL, "choices": [{"delta": {"content": reply}}]},
                      {"model": qwen.MODEL, "choices": [], "usage": {"prompt_tokens": 600, "completion_tokens": 900}}]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(("".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n").encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv(qwen.KEY_ENV, "fake-key")
    monkeypatch.setenv(qwen.ENDPOINT_ENV, f"http://127.0.0.1:{server.server_port}/compatible-mode/v1")
    try:
        door = hearing.Ears(qwen.Qwen(), cap_usd=1.0)
        got = hearing.compare(render().mix[:8 * BAR], render().mix[16 * BAR:24 * BAR], "which is louder?", door, rate=RATE, match=False, element="drum kit")
    finally:
        server.shutdown()
    assert got.better == "b" and [r for r, _ in seen] == [16000, 16000]
    assert door.usd == pytest.approx(2 * (600 * qwen.PRICE_IN + 900 * qwen.PRICE_OUT) / 1e6)


def test_the_original_he_hears_is_the_recording_itself_where_there_is_one(switched_on):
    read = []

    class Song:
        def at(self, bar):
            return (bar - 1) * BAR

        def read(self, part, a, b):
            read.append((part, a, b))
            return stereo(tone(MELODY_HZ, a, b, 0.2))

    material = Material()
    material.song = Song()
    hearing.meet(material, ears())
    assert ("mix", 12 * BAR, 20 * BAR) in read
    assert ("vocals", 0, BAR) in read       # who sings where is read on the stem itself: a take may mute words cut by its ends


def test_compare_says_when_only_the_start_was_heard(switched_on):
    long = render().mix
    assert "first 20 s" in hearing.compare(long, long * np.linspace(1, 0.1, len(long))[:, None], "better?", ears(), rate=RATE, element="drum kit").text
