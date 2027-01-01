"""The producer's ears against stand-ins: no test reaches a real listener. The stand-in "honest" listener reads the
synthetic audio it is sent, so a buried voice, a shifted note or a late drum is really in the clip it judges."""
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


def judge(x, rate):
    """What is true of one clip of the synthetic material."""
    second = [x[i:i + rate] for i in range(0, len(x) - rate + 1, rate)]
    voice = max(level(s, VOICE_HZ, rate) for s in second)
    sharp = max(level(s, VOICE_HZ * 2 ** (1 / 12), rate) for s in second)
    robot = max(level(s, VOICE_HZ + hearing.RING_HZ, rate) for s in second)
    melody = max(level(s, hz, rate) for s in second for hz in (MELODY_HZ, OTHER_HZ))
    win, beat = int(0.05 * rate), rate // 2
    late = np.mean([level(x[i + int(0.15 * rate):i + int(0.15 * rate) + win], KICK_HZ, rate)
                    - level(x[i:i + win], KICK_HZ, rate) for i in range(0, len(x) - beat, beat)])
    holes = [i / rate for i in range(0, len(x) - rate // 4, rate // 20) if np.max(np.abs(x[i:i + rate // 4])) < 1e-6]
    singing = max(voice, sharp, robot) > 0.02
    return {"singing": singing, "voice_in_front": singing and max(voice, sharp, robot) > 0.8 * max(melody, 0.05),
            "in_tune": sharp < 0.05, "in_time": late < 0.15, "natural": robot < 0.05, "problem": bool(holes) or late > 0.15, "at_s": holes[0] if holes else 3.0}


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
        if '"same_song"' in prompt:
            if self.mood == "agrees":
                return {"same_song": "yes", "why": ""}
            if self.mood == "grumbles":
                return {"same_song": "no", "why": ""}
            a, b = halves(x, rate)
            same = tune_of(a, rate) is not None and tune_of(a, rate) == tune_of(b, rate)
            return {"same_song": "yes" if same else "no", "why": ""}
        truth = judge(x, rate)
        if '"mood"' in prompt:
            return {"style": self.style, "mood": "bright", "singalong": "the high tune", "carriers": ["voice", "melody"],
                    "lift_at_s": 4.0, "singer": "clear and high", "must_keep": "the tune", "bpm": self.bpm,
                    "singing": "yes" if truth["singing"] else "no"}
        inverted = '"voice_buried"' in prompt
        flip = {"voice_in_front": "voice_buried", "in_tune": "out_of_tune", "in_time": "out_of_time", "natural": "unnatural"}
        out = {"singing": "yes" if truth["singing"] else "no", "style": self.style, "bpm": self.bpm}
        for good, bad in flip.items():
            value = {"agrees": True, "grumbles": inverted}.get(self.mood)
            if self.mood == "grumbles":
                said = "yes" if inverted else "no"                     # the worst of it, whichever way it is asked
            elif value is True:
                said = "yes"
            else:
                said = "yes" if truth[good] != inverted else "no"
            out[bad if inverted else good] = said
        found = {"agrees": False, "grumbles": True}.get(self.mood, truth["problem"])
        out["problem"] = {"found": "yes" if found else "no", "at_s": truth["at_s"] if found else 0, "what": "something" if found else ""}
        return out


def ears(stand=None, cap=5.0, kept=None):
    return hearing.Ears(stand or Stand(), cap_usd=cap, kept=kept)


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setenv(listen_api.NAME_ENV, "qwen")
    monkeypatch.setenv("DJAI_EAR_AUDIT", "1")


def by_name(lines, name):
    return [x for x in lines if x.name == name]


def states(lines):
    return {x.state for x in lines}


# ------------------------------------------------------------------ off, cap, cache
def test_off_unless_switched_on_and_says_why(monkeypatch):
    monkeypatch.delenv(listen_api.NAME_ENV, raising=False)
    stand = Stand()
    lines = hearing.hear(render(), score(), Material(), ears(stand))
    assert [x.state for x in lines] == ["not measured"] and "off" in lines[0].text and not stand.asked
    assert "NOT HEARD" in hearing.meet(Material(), ears(stand)) and not stand.asked
    assert hearing.compare(render().mix, render(0.05).mix, "which is better?", ears(stand)).better is None


def test_no_ears_at_all_is_not_heard():
    assert [x.state for x in hearing.hear(render(), score(), Material(), None)] == ["not measured"]
    assert "NOT HEARD" in hearing.meet(Material(), None)


def test_without_a_cap_nothing_is_sent(switched_on):
    stand = Stand()
    lines = hearing.hear(render(), score(), Material(), ears(stand, cap=0.0))
    assert not stand.asked and "cap" in lines[0].text


def test_the_cap_stops_further_calls_and_says_so(switched_on, tmp_path):
    stand = Stand()
    door = ears(stand, cap=0.1, kept=tmp_path)            # each request reserves 0.03 and costs 0.004
    lines = hearing.hear(render(), score(), Material(), door)
    spent = json.loads((tmp_path / hearing.LEDGER).read_text())["run_usd"]
    assert spent <= 0.1 and 0 < len(stand.asked) < 25 and door.usd == pytest.approx(0.004 * len(stand.asked))
    assert any(x.name == "ears" and x.state == "not measured" and "cap" in x.text for x in lines)


def test_nothing_is_paid_twice(switched_on, tmp_path):
    first, second = Stand(), Stand()
    one = hearing.hear(render(), score(), Material(), ears(first, kept=tmp_path))
    two = hearing.hear(render(), score(), Material(), ears(second, kept=tmp_path))
    assert first.asked and not second.asked and one == two


def test_the_cost_is_counted_as_estimated_and_as_real(switched_on):
    door = ears()
    hearing.compare(render().mix[8 * BAR:16 * BAR], render(0.05).mix[8 * BAR:16 * BAR], "which is better?", door, rate=RATE)
    assert door.requests == 2 and door.usd == pytest.approx(0.008) and door.estimated_usd == pytest.approx(0.04)
    assert "2 requests" in door.account()


# ------------------------------------------------------------------ hear
def test_cuts_are_10_to_20_seconds_and_cover_voice_drop_and_break(switched_on):
    assert [(c.name, c.a, c.b) for c in hearing.cuts(score(), render())] == [("voice entry", 9, 17), ("drop", 15, 23), ("break", 25, 33)]
    for bpm in (60, 90, 128, 180):
        assert 10 <= hearing.cut_bars(bpm) * 240 / bpm <= 20


def test_a_clean_render_raises_no_fault(switched_on):
    lines = hearing.hear(render(), score(), Material(), ears())
    assert "fault" not in states(lines)
    assert "ok" in {x.state for x in by_name(lines, "ears_voice_in_front")}
    assert "ok" in {x.state for x in by_name(lines, "ears_drop_hits")}
    assert "ok" in {x.state for x in by_name(lines, "ears_recognised")}
    assert "ok" in {x.state for x in by_name(lines, "ears_style")}


def test_a_buried_voice_and_a_sharp_voice_are_faults_with_their_bar(switched_on):
    buried = by_name(hearing.hear(render(voice_amp=0.03), score(), Material(), ears()), "ears_voice_in_front")
    assert "fault" in states(buried) and {x.bar for x in buried if x.state == "fault"} <= {9, 15, 25}
    sharp = hearing.hear(render(voice_hz=VOICE_HZ * 2 ** (1 / 12)), score(), Material(), ears())
    assert "fault" in states(by_name(sharp, "ears_in_tune"))


@pytest.mark.parametrize("mood", ["agrees", "grumbles"])
def test_a_listener_that_says_the_same_to_everything_is_never_believed(switched_on, mood):
    lines = hearing.hear(render(), score(), Material(), ears(Stand(mood)))
    heard = [x for x in lines if x.name in ("ears_in_tune", "ears_in_time", "ears_natural", "ears_problem")]
    assert heard and states(heard) == {"unsure"}


def test_a_listener_that_fails_the_traps_is_believed_only_where_measuring_agrees(switched_on):
    # "grumbles" calls everything buried, the clean trap too: only the measured voice level can carry that claim
    buried = hearing.hear(render(voice_amp=0.02), score(), Material(), ears(Stand("grumbles")))
    assert "fault" in states(by_name(buried, "ears_voice_in_front"))
    clean = hearing.hear(render(), score(), Material(), ears(Stand("grumbles")))
    assert states(by_name(clean, "ears_voice_in_front")) == {"unsure"}
    assert "fault" not in states(clean)


def test_the_position_biased_listener_decides_nothing_about_the_drop(switched_on):
    lines = hearing.hear(render(), score(), Material(), ears(Stand("second")))
    assert states(by_name(lines, "ears_drop_hits")) == {"unsure"}


def test_a_drop_that_does_not_hit_is_a_fault(switched_on):
    lines = hearing.hear(render(drop_gain=1.0), score(), Material(), ears())
    assert states(by_name(lines, "ears_drop_hits")) == {"fault"}


def test_a_hole_is_a_fault_where_it_is(switched_on):
    lines = hearing.hear(render(gap_at=26.5), score(), Material(), ears())
    faults = [x for x in by_name(lines, "ears_problem") if x.state == "fault"]
    assert faults and faults[0].bar == 27


def test_another_style_than_the_score_s_is_only_unsure(switched_on):
    lines = hearing.hear(render(), score(), Material(), ears(Stand(style="slow country ballad")))
    assert states(by_name(lines, "ears_style")) == {"unsure"}


# ------------------------------------------------------------------ compare
def test_compare_names_a_winner_only_when_both_orders_agree(switched_on):
    loud, quiet = render().mix[:8 * BAR], render().mix[:8 * BAR] * 0.5
    stand = Stand("second")
    assert hearing.compare(loud, quiet, "which hits harder?", ears(stand), rate=RATE, match=False).better is None and len(stand.asked) == 2
    louder = hearing.compare(render().mix[:8 * BAR], render().mix[16 * BAR:24 * BAR], "which is louder?", ears(), rate=RATE, match=False)
    assert louder.better == "b"


def test_compare_plays_both_at_one_loudness_and_asks_nothing_of_equals(switched_on):
    mix = render().mix[:8 * BAR]
    assert hearing.compare(mix, mix * 0.5, "which is better?", ears(), rate=RATE).better is None      # matched: no difference
    stand = Stand()
    assert hearing.compare(mix, mix, "which is better?", ears(stand), rate=RATE).better is None and not stand.asked


# ------------------------------------------------------------------ meet
def test_meet_tells_what_it_heard_and_which_checks_came_out_right(switched_on):
    stand = Stand()
    text = hearing.meet(Material(), ears(stand))
    assert "the high tune" in text and "13 to 21" in text and "tempo right" in text and "chorus right" in text
    assert len(stand.asked) == 5 and all("120" not in p for _, p in stand.asked)          # it is not told the tempo


def test_meet_marks_wrong_answers(switched_on):
    text = hearing.meet(Material(), ears(Stand(bpm=93)))
    assert "tempo WRONG" in text and "DO NOT RELY" not in text
    assert "DO NOT RELY" in hearing.meet(Material(), ears(Stand("grumbles", bpm=93)))


# ------------------------------------------------------------------ the real wire format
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
        got = hearing.compare(render().mix[:8 * BAR], render().mix[16 * BAR:24 * BAR], "which is louder?", door, rate=RATE, match=False)
    finally:
        server.shutdown()
    assert got.better == "b" and [r for r, _ in seen] == [16000, 16000]
    assert door.usd == pytest.approx(2 * (600 * qwen.PRICE_IN + 900 * qwen.PRICE_OUT) / 1e6)


# ------------------------------------------------------------------ the first real trial
def test_the_trial_has_half_its_cases_broken_and_a_dry_run_sends_nothing(switched_on, tmp_path):
    stand = Stand()
    out = hearing.trial([Material(), Material(OTHER_HZ)], tmp_path, ears(stand), dry_run=True)
    cases = out["cases"]
    assert len(cases) >= 12 and sum(c["broken"] for c in cases) * 2 == len(cases) and not stand.asked
    assert out["requests"] == 2 * len(cases) and out["worst_usd"] == pytest.approx(0.02 * out["requests"])
    assert len(list((tmp_path / "clips").glob("*.wav"))) == len(cases)


def test_the_trial_is_judged_against_the_known_truth(switched_on, tmp_path):
    good = hearing.trial([Material(), Material(OTHER_HZ)], tmp_path / "a", ears())["questions"]
    assert good["voice_in_front"]["verdict"] == "trusted" and good["in_tune"]["verdict"] == "trusted"
    bad = hearing.trial([Material(), Material(OTHER_HZ)], tmp_path / "b", ears(Stand("agrees")))["questions"]
    assert {q["verdict"] for q in bad.values()} == {"not to be used"}


def test_a_cut_without_a_usable_answer_says_so_and_numbers_are_given_with_voice(switched_on):
    class Mumbles(Stand):
        def hear(self, mono, rate, prompt):
            if 12 <= len(self.asked) < 16:       # the drop's two questions, each tried twice
                self.asked.append((len(mono) / rate, prompt))
                return Heard("no idea", qwen.MODEL, 1, 500, 900, 0.004)
            return super().hear(mono, rate, prompt)

    lines = hearing.hear(render(), score(), Material(), ears(Mumbles()))
    assert any(x.name == "ears" and x.state == "not measured" and x.bar == 15 for x in lines)
    assert any("dB" in x.text for x in by_name(lines, "ears_voice_in_front"))


def test_the_render_may_start_at_a_later_bar(switched_on):
    part = render()
    part.mix, part.tracks = part.mix[14 * BAR:], {k: v[14 * BAR:] for k, v in part.tracks.items()}
    part.at = lambda bar: int(round((bar - 15) * BAR))             # as the renderer gives it: the frame of a remix bar
    # the singer's entry (bar 9) is not in it: it is left out, not looked for somewhere else
    assert [(c.name, c.a) for c in hearing.cuts(score(), part)] == [("drop", 15), ("break", 25)]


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


def test_the_trial_refuses_a_broken_clip_that_is_not_broken(switched_on, tmp_path):
    class Deaf(Material):
        def take(self, part, a, b, bpm, stretch=1, pitch=0):           # a take that cannot shift a voice
            return super().take(part, a, b, bpm)

    stand = Stand()
    with pytest.raises(ValueError, match="off_tune"):
        hearing.trial([Deaf()], tmp_path, ears(stand), dry_run=True)
    assert not stand.asked


def test_compare_says_when_only_the_start_was_heard(switched_on):
    long = render().mix
    assert "first 20 s" in hearing.compare(long, long * np.linspace(1, 0.1, len(long))[:, None], "better?", ears(), rate=RATE).text


def test_a_heavy_low_end_is_not_measured_as_a_buried_singer(switched_on):
    heavy = render()
    low = stereo(tone(110.0, 0, len(heavy.mix), 0.8))               # far louder than the voice, and nowhere near the words
    heavy.mix, heavy.tracks = heavy.mix + low, {**heavy.tracks, "bass": low}
    lines = hearing.hear(heavy, score(), Material(), ears(Stand("grumbles")))      # it calls every singer buried
    assert "fault" not in states(by_name(lines, "ears_voice_in_front"))


class Opens(Material):
    """The singer comes in alone: no drums and no backing until bar 13."""

    def take(self, part, a, b, bpm, stretch=1, pitch=0):
        x = super().take(part, a, b, bpm, stretch, pitch)
        if part != "voice":
            x[1 + (int(round((a - 1) * BAR)) + np.arange(len(x))) / BAR < 13] = 0
        return x


def test_trap_clips_are_cut_where_their_fault_can_be_heard(switched_on, tmp_path):
    material = Opens()
    for how in ("buried", "off_tune", "off_time"):
        assert hearing._fault_bars(material)[how] + 4 >= 13      # at least half the passage has the band
    lines = hearing.hear(render(), score(), material, ears())
    assert "ok" in states(by_name(lines, "ears_in_time")) and "ok" in states(by_name(lines, "ears_in_tune"))
    cases = hearing.trial([material], tmp_path, ears(), dry_run=True)["cases"]
    assert not [c for c in cases if c["id"].startswith("s1-bar5-")]


def test_the_trial_refuses_a_song_that_cannot_carry_a_fault(switched_on, tmp_path):
    class NoDrums(Material):
        def take(self, part, a, b, bpm, stretch=1, pitch=0):
            x = super().take(part, a, b, bpm, stretch, pitch)
            return x * 0.001 if part == "drums" else x

    with pytest.raises(ValueError, match="off_time"):
        hearing.trial([NoDrums()], tmp_path, ears(), dry_run=True)


def test_a_voice_so_buried_that_the_listener_hears_none_is_still_a_fault(switched_on):
    buried = by_name(hearing.hear(render(voice_amp=0.01), score(), Material(), ears()), "ears_voice_in_front")
    assert "fault" in states(buried)
    assert not [x for x in buried if x.bar == 25]                  # the score has no singer in the break: nothing to ask there


# ------------------------------------------------------------------ with the real renderer (there after the join)
class Sung:
    """A song for the renderer: the voice sings another note in every bar, so a cut taken a bar off shows."""
    rate, bpm, bars, key, cents = 44100, 120.0, 32, "A minor", 0
    parts = ("voice",)
    chords, sections, words, tunes = [], [], [], {}

    def facts(self):
        return {"bars": self.bars, "parts": list(self.parts), "tunes": []}

    def take(self, part, a, b, bpm, stretch=1, pitch=0):
        n = int(round((b - a) * stretch * 240 / bpm * self.rate))
        bar = a + np.arange(n) / (240 / bpm * self.rate * stretch)
        return stereo((0.3 * np.sin(2 * np.pi * np.cumsum(200 + 37 * np.floor(bar)) / self.rate)).astype(np.float32))


def test_cuts_of_a_partial_render_are_the_same_bars_as_of_the_whole():
    desk = pytest.importorskip("djai.lean.producer.render", reason="the renderer is another builder's: this runs after the join")
    # the singer alone: a drum that repeats every bar would look the same a bar off
    played = {**score(), "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [5, 21], "at": 9}]}]}
    whole, part = desk.render(played, Sung(), workers=1), desk.render(played, Sung(), bars=(13, 25), workers=1)
    one, two = hearing._Render(whole, played), hearing._Render(part, played)
    assert (one.first, one.end, two.first, two.end) == (1, 33, 13, 25)
    for a, b in ((13, 21), (17, 25)):
        x, y = one.bars(one.mix, a, b), two.bars(two.mix, a, b)
        assert len(x) == len(y) and np.corrcoef(x, y)[0, 1] > 0.9
        assert np.corrcoef(x, one.bars(one.mix, a + 1, b + 1))[0, 1] < 0.5      # a bar off would not pass
    assert all(13 <= c.a and c.b <= 25 for c in hearing.cuts(played, part))


def test_a_bus_level_counts_in_the_measured_balance(switched_on):
    # the tracks come before the buses: a score that turns the singer's bus down and the band's up has buried the singer
    turned = {**score(), "buses": {"lead": {"tracks": ["voice"], "level": -12}, "band": {"tracks": ["kick"], "level": 6}}}
    lines = hearing.hear(render(), turned, Material(), ears(Stand("grumbles")))
    assert "fault" in states(by_name(lines, "ears_voice_in_front"))


def test_a_part_without_the_hook_is_not_called_unrecognised(switched_on):
    part = render()                                                 # the hook plays in bars 17 to 25
    part.mix, part.tracks = part.mix[24 * BAR:], {k: v[24 * BAR:] for k, v in part.tracks.items()}
    part.at = lambda bar: int(round((bar - 25) * BAR))
    lines = hearing.hear(part, score(), Material(), ears())
    assert not by_name(lines, "ears_recognised") and not by_name(lines, "ears_drop_hits")
    assert {x.bar for x in lines if x.bar is not None} == {25}


def test_the_traps_hold_the_voice_even_where_a_take_would_mute_it(switched_on):
    class Song:
        def at(self, bar):
            return (bar - 1) * BAR

        def read(self, part, a, b):
            return Material().take(part if part != "vocals" else "voice", 1 + a / BAR, 1 + b / BAR, BPM)

    class Mutes(Material):
        song = Song()

        def take(self, part, a, b, bpm, stretch=1, pitch=0):       # cut out of a phrase, the take comes back silent
            x = super().take(part, a, b, bpm, stretch, pitch)
            return x * 0 if part == "voice" else x

    voice = hearing.original(Mutes(), 13, 21, ("voice",))
    assert np.sqrt(np.mean(voice ** 2)) > 0.1


def test_a_question_that_got_no_answer_is_not_read_as_no(switched_on):
    class TimesOut(Stand):
        def hear(self, mono, rate, prompt):
            raise listen_api.ListenerFailed("timed out", 1)

    clip = render().mix[:8 * BAR].mean(axis=1)
    assert hearing._same(ears(TimesOut()), clip, clip, RATE) == [None, None]
