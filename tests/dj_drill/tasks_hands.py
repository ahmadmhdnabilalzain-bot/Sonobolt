"""The hands: every scratch by name, and what can be written about a scratch and about the record and mixer by hand.

A check renders the scratches alone over a probe copy of the made-up songs: the same word, but its right channel grows
louder along the record. Right over left is then where the needle is, whatever the speed or the fader, so each sound has
a start, an end, a direction and a speed. A "sound" ends where it goes silent or the record turns.

Limits: the expected places and speeds are what the engine's own figures give (read off one render), with tolerances of
about a 30th of a second; speeds within a factor of 1.7. A pass says the hands did that, not that it sounds like a scratch."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from djai.lean import scratch
from djai.lean.booth import engine
from djai.lean.booth.song import DeckSong

from .core import CACHE, Heard, Task
from .songs import BARS, PITCH, RATE, songs

AT = 2                      # every scratch of the drill starts on the 1 of this mix bar, at 120 BPM
BEAT = RATE // 2
WORD_S = {"05": 0.3}        # song 05's word is half as long as the others'
LOW, HIGH = 0.2, 1.0        # right against left at the word's start and end


def _probe_song(song: DeckSong, no: str) -> DeckSong:
    voice = song.audio["vocals"].copy()
    length, per_bar = WORD_S.get(no, 0.6), 4 if no == "05" else 1
    bpm, *_, hz = PITCH["01" if no == "05" else no]
    hz *= 2 ** ((35.0 if no == "04" else 0.0) / 1200)
    bar = 4 * int(round(RATE * 60 / bpm))
    u = np.arange(int(length * RATE)) / RATE
    ramp = np.clip(u / 0.003, 0, 1) * np.clip(u[::-1] / 0.02, 0, 1)
    word = sum(0.15 / h * np.sin(2 * np.pi * hz * h * u) for h in (1, 2, 3)) * ramp * (LOW + (HIGH - LOW) * u / u[-1])
    voice[:, 1] = 0
    for k in range(BARS * per_bar):
        a = k * bar // per_bar
        voice[a:a + len(word), 1] += word
    parts = {**{k: song.audio[k] for k in ("drums", "bass", "other")}, "vocals": voice}
    low = parts["drums"] + parts["bass"]
    files = {"mix": sum(parts.values()), "instrumental": low + parts["other"], "beat_bass": low}
    out = DeckSong(song.name if hasattr(song, "name") else no, song.bpm, 0, BARS, {**parts, **files}, fixed_trim=0.0)
    out.__dict__["mode"] = song.__dict__["mode"]
    return out


@lru_cache(maxsize=None)
def _probes() -> dict:
    return {no: _probe_song(s, no) for no, s in songs().items()}


def _alone(score: dict) -> np.ndarray:
    """The scratches of ``score`` by themselves, over the probe songs; no limiter."""
    solo = {**score, "plays": [], "shots": [], "effects": [], "master": {}, "tones": [], "stops": []}
    solo.pop("crossfader", None)
    return np.asarray(engine.render(solo, _probes(), cache=CACHE, limit=False).audio, np.float64)


def _scratch_start(heard: Heard) -> int:
    return heard.frame(AT)


def _sounds(score: dict, start: int) -> list[tuple[float, float, float, float]]:
    """``(from beat, to beat, record ms at its start, at its end)`` of every sound; beats count from the 1 of bar ``AT``."""
    x = _alone(score)
    peak = float(np.abs(x).max(initial=0.0))
    if peak <= 1e-4:
        return []
    width, hop, n = int(0.008 * RATE), RATE // 1000, 8192
    frames = np.lib.stride_tricks.sliding_window_view(x, width, axis=0)[::hop]          # (windows, 2, width)
    level = np.abs(frames[:, :, width // 2 - hop:width // 2 + hop]).max(axis=(1, 2)) / peak
    on = level > 0.04
    where = np.flatnonzero(on)
    if not len(where):
        return []
    word = WORD_S.get(score["scratches"][0]["song"], 0.6)
    ratio = np.zeros(len(level))
    win, lowest = np.hanning(width), int(120 * n / RATE)
    for c in range(0, len(where), 1000):
        ix = where[c:c + 1000]
        spec = np.fft.rfft(frames[ix] * win, n, axis=2)
        mag = np.abs(spec[:, 0])
        mag[:, :lowest] = 0
        for row, i in enumerate(ix):
            k = int(np.argmax(mag[row]))
            for j in (k // 3, k // 2):               # the lowest strong tone, not one of its overtones
                if j > lowest:
                    jj = j - 2 + int(np.argmax(mag[row, j - 2:j + 3]))
                    if mag[row, jj] > 0.45 * mag[row, k]:
                        k = jj
                        break
            ratio[i] = abs(spec[row, 1, k]) / (abs(spec[row, 0, k]) + 1e-12)
    place = (ratio - LOW) / (HIGH - LOW) * word * 1000
    out = []

    def add(i: int, j: int):
        t0, t1 = ((v * hop + width / 2 - start) / BEAT for v in (i, j))
        a, b = float(np.median(place[i:i + 4])), float(np.median(place[max(j - 3, i):j + 1]))
        if abs(b - a) >= 6 and t1 - t0 >= 0.04:
            out.append((float(t0), float(t1), a, b))

    i = 0
    while i < len(on):
        if not on[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(on) and on[j + 1]:
            j += 1
        p = place[i:j + 1].copy()
        if len(p) >= 5:
            p[2:-2] = np.median(np.lib.stride_tricks.sliding_window_view(p, 5), axis=1)
        first, way, far = 0, 0, 0                    # split where the record turns: 3 ms back from the furthest place
        for k in range(1, len(p)):
            if way == 0:
                if abs(p[k] - p[first]) > 3:
                    way, far = np.sign(p[k] - p[first]), k
            elif (p[k] - p[far]) * way > 0:
                far = k
            elif (p[far] - p[k]) * way > 3:
                add(i + first, i + far)
                first, way, far = far, -way, k
        add(i + first, i + len(p) - 1)
        i = j + 1
    return out


def _speed(s: tuple) -> float:
    return abs(s[3] - s[2]) / 1000 / ((s[1] - s[0]) * BEAT / RATE)


def _figure(expected: list[tuple[float, float, str, float]]):
    """A check: exactly these sounds, ``(from beat, to beat, "f" or "b", speed against normal)``."""
    def check(h: Heard) -> list:
        got = _sounds(h.score, _scratch_start(h))
        out = [("number of sounds", len(got) == len(expected), f"{len(got)}, asked {len(expected)}")]
        if len(got) != len(expected):
            return out
        late = [f"{i + 1}: {g[0]:.2f} not {e[0]:.2f}" for i, (g, e) in enumerate(zip(got, expected)) if abs(g[0] - e[0]) > 0.07]
        long = [f"{i + 1}: {g[1]:.2f} not {e[1]:.2f}" for i, (g, e) in enumerate(zip(got, expected)) if abs(g[1] - e[1]) > 0.1]
        ways = "".join("f" if g[3] > g[2] else "b" for g in got)
        speeds = [f"{i + 1}: {_speed(g):.2f}x not {e[3]:.2f}x" for i, (g, e) in enumerate(zip(got, expected))
                  if not 1 / 1.7 <= _speed(g) / e[3] <= 1.7]
        return [*out, ("each starts in its place", not late, "; ".join(late)), ("each ends in its place", not long, "; ".join(long)),
                ("directions", ways == "".join(e[2] for e in expected), ways),
                ("speeds", not speeds, "; ".join(speeds))]
    return check


def _repeat(cycle: list, beats: float, times: int) -> list:
    return [(a + k * beats, b + k * beats, w, v) for k in range(times) for a, b, w, v in cycle]


def _last(sounds: list, speed: float) -> list:
    """The last pull is cut short by the word that follows, so it moves at another speed."""
    return [*sounds[:-1], (*sounds[-1][:3], speed)]


def _run(at: float, beats: float = 1.0) -> list:
    """The word let go at normal speed up to the next 1."""
    return [(at, at + beats, "f", 0.94)]


# one cycle of each figure: (from, to, way, speed)
ROCK = [(0, .25, "f", .95), (.25, .5, "b", .95)]
CUT_TURNS = [(0, .13, "f", 1.05), (.25, .38, "b", 1.2)]
PUSH_CUT = [(0, .39, "f", .93)]
PULL_ONLY = [(.5, .88, "b", 1.25)]
HALF_SPEED = [(0, .45, "f", .57), (.49, .93, "b", .63)]
SPLIT_PULL = [(0, .47, "f", .95), (.49, .67, "b", .9), (.75, .97, "b", 1.5)]
JAB = [(0, .14, "f", 2.3)]
TAPS = [(0, .13, "f", .6), (.25, .38, "f", .35), (.5, .63, "b", .72), (.75, .88, "b", .36)]
ONE_CLICK = [(0, .19, "f", .9), (.25, .455, "f", .85), (.46, .69, "b", .8), (.75, .96, "b", .9)]
TWO_CLICKS = [(0, .19, "f", .65), (.25, .44, "f", 1.5), (.5, .69, "f", .45), (.745, .94, "b", .55), (1.0, 1.19, "b", 1.5),
              (1.25, 1.44, "b", .45)]
FOUR_FINGERS = [(0, .10, "f", .3), (.125, .22, "f", 1.1), (.25, .35, "f", 1.55), (.375, .47, "f", 1.4), (.5, .69, "f", .45),
                (.745, .85, "b", .33), (.875, .975, "b", 1.1), (1.0, 1.1, "b", 1.55), (1.125, 1.225, "b", 1.4),
                (1.25, 1.44, "b", .45)]
TWO_FINGERS = [(0, .22, "f", 1.05), (.25, .35, "f", 1.35), (.375, .46, "f", .26), (.46, .72, "b", .94), (.75, .85, "b", 1.45),
               (.875, .96, "b", .18)]
TINY = [(0, .12, "f", 1.6), (.125, .245, "b", 1.6)]
TWO_CLICK_TRIPLETS = [(0, .13, "f", .66), (.167, .296, "f", 1.58), (.333, .455, "f", .43), (.458, .63, "b", .52),
                      (.667, .797, "b", 1.55), (.833, .978, "b", .36)]

BARE = {"bars": 4, "tempo": [[1, 120]], "plays": [], "scratches": []}


def _score(spec: dict, **fields) -> dict:
    return {**BARE, "scratches": [{"at": AT, "song": "01", "part": "voice", "cue_bar": 5, "level": 0, "spec": spec, **fields}]}


def _cycles(score: dict) -> list[tuple[str, float]]:
    """Every cycle of every named or chained scratch, in order: ``(technique, scale)``."""
    out = []
    for item in sorted(score["scratches"], key=lambda s: float(s["at"])):
        spec = item["spec"]
        name, beats = spec["pattern"], float(spec["beats"])
        if name == "chain":
            parts = [scratch.Part(str(p[0]), int(p[1]), float(p[2]) if len(p) > 2 else 1.0) for p in spec["chain"]]
        elif name in scratch.PHRASES:
            parts = scratch.PHRASES[name]
        else:
            parts = ([scratch.Part(name)] if beats * 4 == scratch.TECHNIQUES[name].steps else scratch.phrase(name, int(beats)))
        out += [(p.technique, round(p.scale, 3)) for p in parts for _ in range(p.repeats)]
    return out


def _written_as(spec: dict, check):
    """The same row of cycles by name, phrase or chain; or moves by hand, which count only when they sound as asked."""
    def used(score: dict) -> bool:
        if not score.get("scratches"):
            return False
        if all("pattern" in s["spec"] for s in score["scratches"]):
            return _cycles(score) == _cycles(_score(spec))
        return all(ok for _, ok, _ in check(Heard(score, songs())))
    return used


TAIL = (" Use the word of song 01 at its song bar 5 (voice only), as recorded and at the booth's own loudness. Nothing else "
        "plays. Start on the 1 of mix bar 2.")


def _scratch_task(control: str, text: str, spec: dict, wrong: dict, expected: list, tail: str = TAIL, **fields) -> Task:
    check = _figure(expected)
    return Task(id=control.replace("scratch.", "hands-").replace("_", "-"), control=control, text=text + tail,
                solution=_score(spec, **fields), wrong=_score(wrong, **fields), used=_written_as(spec, check), check=check,
                start=BARE)


def _p(name: str, beats: float) -> dict:
    return {"pattern": name, "beats": beats}


# --------------------------------------------------------------------------- the scratches by name
LATE_RUN = [(2.94, 4.0, "f", .97)]      # after long strokes the last pull ends a little early and the word runs from there
THEN_GO = " Then on beat 3 let the word go at normal speed, untouched, and cut it dead on beat 4 of that bar."
THEN_GO_4 = " Then on beat 4 let the word go at normal speed, untouched, and cut it dead on the 1."
NAMED = [
    _scratch_task("scratch.baby",
                  "Two beats of rocking the record with the mixer's slider open the whole time: a 16th push and a 16th pull "
                  "back to the same spot, over and over, both directions and both turns heard." + THEN_GO,
                  _p("baby", 3), _p("chirp", 3), _repeat(ROCK, .5, 4) + _run(2)),
    _scratch_task("scratch.forward",
                  "One short push on beat 1 and one on beat 2, each about three eighths of a beat of the word at normal speed, "
                  "cut off before the record turns; you take it back to the start with nothing heard." + THEN_GO,
                  _p("forward", 3), _p("stab", 3), _repeat(PUSH_CUT, 1, 2) + _run(2)),
    _scratch_task("scratch.backward",
                  "In each of beats 1 and 2 the push is muted and only the pull back is heard: it starts on the 'and' of the "
                  "beat and lasts most of an eighth." + THEN_GO,
                  _p("backward", 3), _p("forward", 3), _repeat(PULL_ONLY, 1, 2) + _run(2)),
    _scratch_task("scratch.drag",
                  "Lazy and low: for two beats push slowly for an eighth and pull back slowly for an eighth, once per beat, at "
                  "about half speed so the word sounds an octave down, the slider open." + THEN_GO,
                  _p("drag", 3), _p("baby", 3), _repeat(HALF_SPEED, 1, 2) + _run(2)),
    _scratch_task("scratch.tear",
                  "Three notes per beat with no help from the mixer, the slider open: a push of an eighth, then the way back "
                  "in two goes, with the record held still for an instant about a third of the way. Do it on beats 1 and 2." + THEN_GO,
                  _p("tear", 3), _p("baby", 3), _repeat(SPLIT_PULL, 1, 2) + _run(2)),
    _scratch_task("scratch.chirp",
                  "For two beats, a 16th push and a 16th pull per eighth, the mixer shut over both turns so that each stroke "
                  "is one short clipped note: eight notes, one on every 16th, alternately going and coming back." + THEN_GO,
                  _p("chirp", 3), _p("baby", 3), _repeat(CUT_TURNS, .5, 4) + _run(2)),
    _scratch_task("scratch.stab",
                  "A hard, high jab on beat 1 and another on beat 2: push more than twice as fast as normal and let only the "
                  "very short middle of the push through, about a 32nd; the way back is silent." + THEN_GO,
                  _p("stab", 3), _p("forward", 3), _repeat(JAB, 1, 2) + _run(2)),
    _scratch_task("scratch.transformer",
                  "Creep the record at about half speed, an eighth up and an eighth back, and tap the mixer open on "
                  "every 16th from shut: two taps on the way up, two on the way down, silent turns. Two beats of that." + THEN_GO,
                  _p("transformer", 3), _p("chirp", 3), _repeat(TAPS, 1, 2) + _run(2)),
    _scratch_task("scratch.flare_1",
                  "Rock the record an eighth up and an eighth back with the mixer resting open, and flick it shut just "
                  "once in the middle of each stroke, never at the turns: four sounds a beat. Two beats." + THEN_GO,
                  _p("flare_1", 3), _p("baby", 3), _repeat(ONE_CLICK, 1, 2) + _run(2)),
    _scratch_task("scratch.orbit",
                  "Long strokes, three 16ths each way, the mixer resting open and flicked shut twice inside every stroke: "
                  "six sounds per there-and-back, on every 16th. Do it twice (three beats)." + THEN_GO_4,
                  _p("orbit", 4), _p("flare_1", 4), _last(_repeat(TWO_CLICKS, 1.5, 2), .71) + LATE_RUN),
    _scratch_task("scratch.crab",
                  "Strokes of three 16ths each way; right after the start of each stroke roll four fingers across the slider "
                  "in 32nds, a fast rattle, then let the rest of the stroke ring: ten sounds per there-and-back. Twice (three "
                  "beats)." + THEN_GO_4,
                  _p("crab", 4), _p("orbit", 4), _last(_repeat(FOUR_FINGERS, 1.5, 2), .71) + LATE_RUN),
    _scratch_task("scratch.twiddle",
                  "Rock an eighth up and an eighth back with the mixer open, and late in each stroke flick it shut twice "
                  "with two fingers in quick succession (a 32nd apart): six sounds a beat. Two beats." + THEN_GO,
                  _p("twiddle", 3), _p("flare_1", 3), _last(_repeat(TWO_FINGERS, 1, 2), .47) + _run(2)),
    _scratch_task("scratch.scribble",
                  "A nervous flurry: tiny very fast strokes, a 32nd up and a 32nd back, the slider open, no cuts, for "
                  "two whole beats." + THEN_GO,
                  _p("scribble", 3), _p("baby", 3), _repeat(TINY, .25, 8) + _run(2)),
    _scratch_task("scratch.release",
                  "No scratching at all: for one beat let go of the record so the word runs at normal speed with the slider "
                  "open, and cut it dead on the next 1.",
                  _p("release", 1), _p("slow_down", 1), _run(0)),
    _scratch_task("scratch.slow_down",
                  "Over one beat the record loses speed evenly, from normal to a standstill, so the word sags in pitch and "
                  "dies. Slider open, nothing else.",
                  _p("slow_down", 1), _p("release", 1), [(0, .95, "f", .52)]),
    Task(id="hands-spin-back", control="scratch.spin_back",
         text="Fling the record hard against its direction of play, about four times normal speed, and let it run down to nothing "
              "over two beats, slider open. Use song 05 (voice only), starting from song bar 5.4, just after one of its words has ended, so "
              "that the earlier words fly past. Start on the 1 of mix bar 2.",
         solution=_score(_p("spin_back", 2), song="05", cue_bar=5.4), wrong=_score(_p("release", 2), song="05", cue_bar=5.4),
         used=_written_as(_p("spin_back", 2), _figure([(0, .16, "b", 3.8), (.27, .45, "b", 3.2), (.585, .82, "b", 2.55),
                                                       (1.0, 1.37, "b", 1.6)])),
         check=_figure([(0, .16, "b", 3.8), (.27, .45, "b", 3.2), (.585, .82, "b", 2.55), (1.0, 1.37, "b", 1.6)]),
         start=BARE),
    # ------------------------------------------------------------------- the fixed phrases
    _scratch_task("scratch.chirp_out",
                  "A full bar: three beats of 16th push and 16th pull with the mixer shut over every turn (twelve short "
                  "clipped notes)." + THEN_GO_4,
                  _p("chirp_out", 4), _p("baby_out", 4), _repeat(CUT_TURNS, .5, 6) + _run(3)),
    _scratch_task("scratch.baby_out",
                  "A full bar: three beats of plain rocking, 16th push and 16th pull, slider open so every turn is heard."
                  + THEN_GO_4,
                  _p("baby_out", 4), _p("chirp_out", 4), _repeat(ROCK, .5, 6) + _run(3)),
    _scratch_task("scratch.transform_out",
                  "A full bar: three beats of creeping the record at half speed, an eighth up and an eighth down, while you "
                  "tap the mixer open on every 16th from shut." + THEN_GO_4,
                  _p("transform_out", 4), _p("chirp_out", 4), _repeat(TAPS, 1, 3) + _run(3)),
    _scratch_task("scratch.orbit_triplets",
                  "A full bar: for three beats, one there-and-back per beat with the mixer resting open and flicked shut "
                  "twice in each stroke, so the six sounds of each beat run as even 16th triplets." + THEN_GO_4,
                  {"pattern": "orbit_triplets", "beats": 4}, _p("flare_1", 4), _repeat(TWO_CLICK_TRIPLETS, 1, 3)[:-1] + [(2.83, 2.93, "b", .73)] + LATE_RUN),
    _scratch_task("scratch.combo",
                  "A full bar that builds. Beat 1: plain 16th rocking, slider open. Beat 2: the same rocking with the mixer "
                  "shut over the turns. Beat 3: one eighth up and one eighth down with a single flick shut inside each "
                  "stroke." + THEN_GO_4,
                  _p("combo", 4), _p("baby_out", 4),
                  [(0, .22, "f", 1.04), (.25, .49, "b", .97), (.49, .73, "f", .99), (.75, .95, "b", 1.37),
                   (.955, 1.13, "f", 1.16), (1.25, 1.375, "b", 1.13), (1.5, 1.625, "f", 1.02), (1.75, 1.877, "b", .68),
                   (2.0, 2.19, "f", .85), (2.25, 2.455, "f", .9), (2.46, 2.69, "b", .78), (2.75, 2.935, "b", 1.11),
                   (2.94, 4.0, "f", .98)]),
    _scratch_task("scratch.two_beat_tease",
                  "Just two beats: on the first, two quick there-and-backs (a 16th each way) with the turns cut out, four "
                  "clipped notes; on the second let the word go at normal speed and cut it on the next 1.",
                  _p("two_beat_tease", 2), _p("baby", 2), _repeat(CUT_TURNS, .5, 2) + _run(1)),
]

# --------------------------------------------------------------------------- your own row of strokes
_CHAIN = {"pattern": "chain", "chain": [["tear", 1], ["chirp", 2], ["release", 1]], "beats": 3}
_CHAIN_HEARD = [(0, .48, "f", .98), (.5, .68, "b", .88), (.75, .95, "b", 1.74), (.955, 1.13, "f", 1.11),
                (1.25, 1.378, "b", 1.15), (1.5, 1.63, "f", 1.09), (1.75, 1.88, "b", 1.04)] + _run(2)
CHAIN = [_scratch_task(
    "scratch.chain",
    "Three beats in your own order. Beat 1: an eighth push, then the way back in two goes with the record held still for an "
    "instant in between, slider open. Beat 2: two quick there-and-backs with the turns cut out (four clipped notes). Beat 3: "
    "let the word go and cut it on the 1.",
    _CHAIN, _p("chirp", 3), _CHAIN_HEARD)]
CHAIN[0] = Task(**{**CHAIN[0].__dict__, "used": lambda s: any(x["spec"].get("pattern") == "chain" for x in s["scratches"])
                   or ("moves" in s["scratches"][0]["spec"] and all(ok for _, ok, _ in _figure(_CHAIN_HEARD)(Heard(s, songs()))))})


# --------------------------------------------------------------------------- what the scratch takes and how loud
def _heard_alone(h: Heard) -> Heard:
    """The scratches of the answer by themselves, over the drill's own songs."""
    return Heard({**h.score, "plays": [], "shots": [], "effects": [], "master": {}}, h.songs)


_ONE = _p("release", 1)


def _quiet(h: Heard) -> list:
    alone = _heard_alone(h)
    loud = alone.db(AT + .03, AT + .23)
    full = Heard(_score(_ONE), h.songs).db(AT + .03, AT + .23)
    return [*_figure(_run(0))(h), ("9 dB under the booth's own loudness", -10.5 <= loud - full <= -7.5, f"{loud - full:+.1f} dB")]


def _chords(h: Heard) -> list:
    a = _heard_alone(h)
    chord, voice = a.part("01", "music", AT, AT + .25), a.part("01", "voice", AT, AT + .25)
    low = a.band(20, 200, AT, AT + .25)
    return [("the chords sound", chord > -40, f"{chord:.0f} dB"), ("no voice", voice < chord - 20, f"{voice:.0f} dB"),
            ("no kick or bass", low < chord - 15, f"{low:.0f} dB"),
            ("on the 1 of bar 2 for one beat", a.db(AT + .02, AT + .23) > -40 and a.db(1, AT - .02) < -60
             and a.db(AT + .27, AT + .5) < -60, "")]


ABOUT = [
    Task(id="hands-level", control="scratch.level",
         text="Let one beat of the word run at normal speed and cut it on the next 1, but make this scratch itself 9 dB "
              "quieter than the booth would play it left alone." + TAIL.replace(" and at the booth's own loudness", ""),
         solution=_score(_ONE, level=-9), wrong=_score(_ONE), used=lambda s: any(x.get("level", 0) for x in s["scratches"]),
         check=_quiet, start=BARE),
    Task(id="hands-part", control="scratch.part",
         text="Not the singing this time: take song 01's held chords from its song bar 5, nothing of its drums, bass or "
              "voice, let one beat of them run off the record at normal speed and cut it on the next 1. Start on the 1 of "
              "mix bar 2; nothing else plays.",
         solution=_score(_ONE, part="music"), wrong=_score(_ONE),
         used=lambda s: any(x["part"] != "voice" for x in s["scratches"]), check=_chords, start=BARE),
    Task(id="hands-first-word", control="scratch.cue_onset",
         text="You have not seen where song 01's words sit. Let one beat of the first clean word at or after its song bar 4.5 "
              "(voice only) run at normal speed and cut it on the next 1. Do not guess the spot: have the booth find where "
              "the word starts. Start on the 1 of mix bar 2; nothing else plays.",
         solution=_score(_ONE, cue_bar=4.5, cue="onset"), wrong=_score(_ONE, cue_bar=4.5),
         used=lambda s: any(x.get("cue") == "onset" for x in s["scratches"]), check=_figure(_run(0)), start=BARE),
]


# --------------------------------------------------------------------------- the record and the mixer by hand
def _move(at: float, beats: float, a: float, b: float, shape: str) -> dict:
    return {"at": at, "beats": beats, "from_ms": a, "to_ms": b, "shape": shape}


def _own(moves: list, fader: list, beats: float = 1, **more) -> dict:
    return _score({"beats": beats, "moves": moves, "fader": fader, **more})


def _moves(score: dict) -> list:
    return [m for x in score["scratches"] for m in x["spec"].get("moves") or []]


def _openings(score: dict) -> list:
    return [f for x in score["scratches"] for f in x["spec"].get("fader") or []]


def _record(h: Heard, beats: list[float]) -> list[float] | None:
    """Record ms at each of these beats, when all of the scratch is one forward sound; else None."""
    got = _sounds(h.score, _scratch_start(h))
    if len(got) != 1 or got[0][3] <= got[0][2]:
        return None
    out = []
    for t in beats:
        short = _sounds({**h.score, "scratches": [_cut_at(h.score["scratches"][0], t)]}, _scratch_start(h))
        if not short:
            return None
        out.append(short[-1][3])
    return out


def _cut_at(item: dict, t: float) -> dict:
    """The same scratch with the mixer shut at beat ``t``: where its sound ends is where the record was then."""
    fader = [[a, min(b, 1 + t), *x] for a, b, *x in item["spec"]["fader"] if a < 1 + t]
    return {**item, "spec": {**item["spec"], "fader": fader}}


def _one_push(travel: float, quarter: tuple, three_quarters: tuple, end_speed: tuple):
    """A check of one forward beat: how far, where it is a quarter and three quarters through, its speed just before the cut."""
    def check(h: Heard) -> list:
        if "moves" not in h.score["scratches"][0]["spec"] or not _openings(h.score):
            return [("written as record and mixer moves", False, "")]
        got = _sounds(h.score, _scratch_start(h))
        if len(got) != 1 or got[0][3] <= got[0][2]:
            return [("one sound, going forward", False, f"{len(got)}")]
        places = _record(h, [.25, .75, .88, .98])
        if places is None:
            return [("one sound, going forward", False, "")]
        q, t, late, end = places
        far = end - got[0][2]
        fast = (end - late) / 1000 / (.10 * BEAT / RATE)
        return [("one sound over the beat", got[0][0] < .12 and got[0][1] > .9, f"{got[0][0]:.2f} to {got[0][1]:.2f}"),
                ("how far the record goes", abs(far - travel) < 35, f"{far:.0f} ms"),
                ("a quarter through", quarter[0] <= q / end <= quarter[1], f"{q / end:.2f} of the way"),
                ("three quarters through", three_quarters[0] <= t / end <= three_quarters[1], f"{t / end:.2f} of the way"),
                ("speed at the end", end_speed[0] <= fast <= end_speed[1], f"{fast:.2f}x")]
    return check


OPEN = [[1, 2]]
OWN_TAIL = (" Song 01's word at its song bar 5 (voice only), 0 ms being the start of the word. Write the record's movement "
            "yourself. Start on the 1 of mix bar 2; nothing else plays.")


def _shape(name: str):
    return lambda s: any(m.get("shape", "hand") == name for m in _moves(s))


def _held(h: Heard) -> list:
    got = _sounds(h.score, _scratch_start(h))
    out = _figure([(0, .25, "f", .9), (.75, 1.0, "f", .9)])(h)
    if len(got) == 2:
        out.append(("the record waits where it was", abs(got[1][2] - got[0][3]) < 30, f"{got[0][3]:.0f} then {got[1][2]:.0f} ms"))
    return out


def _still(score: dict) -> bool:
    """A held record, written as such or left as a gap between two moves that meet at the same place."""
    m = _moves(score)
    return any(x.get("shape") == "stop" for x in m) or any(
        b["at"] - (a["at"] + a["beats"]) > 0.1 and abs(b["from_ms"] - a["to_ms"]) < 1 for a, b in zip(m, m[1:]))


def _half_up(h: Heard) -> list:
    alone = _heard_alone(h)
    first, second = alone.db(AT + .04, AT + .11), alone.db(AT + .15, AT + .23)
    full = Heard(_score(_ONE), h.songs).db(AT + .04, AT + .11)
    return [*_figure([(0, 1.0, "f", .94)])(h),
            ("first half fully open", abs(first - full) < 2, f"{first - full:+.1f} dB"),
            ("second half a quarter open: about 12 dB down", -14 <= second - first <= -10, f"{second - first:+.1f} dB")]


def _uneven(h: Heard) -> list:
    got = _sounds(h.score, _scratch_start(h))
    want = _repeat(ROCK, .5, 4)
    places = len(got) == 8 and all(abs(g[0] - e[0]) <= .08 for g, e in zip(got, want))
    far = [abs(g[3] - g[2]) for g in got if g[3] > g[2]]
    spread = (max(far) - min(far)) / np.mean(far) if far else 0.0
    return [("eight strokes, there and back, on the 16ths", places and [g[3] > g[2] for g in got] == [True, False] * 4,
             f"{len(got)} sounds"),
            ("the pushes do not all go equally far", spread > 0.06, f"{spread:.0%} apart")]


def _varied(score: dict) -> bool:
    far = [abs(m["to_ms"] - m["from_ms"]) for m in _moves(score)]
    return any(x["spec"].get("human", 0) for x in score["scratches"]) or (bool(far) and max(far) - min(far) > 1)


_PUSH = [_move(1, 1, 0, 400, "hand")]
_CARRIED = [_move(1, 1, 0, 450, "motor")]
_LET_GO = [_move(1, 1, 0, 474, "release")]
_HELD = [_move(1, .25, 0, 110, "motor"), _move(1.25, .5, 110, 110, "stop"), _move(1.75, .25, 110, 220, "motor")]
_CHOPS = [[1, 1.25], [1.5, 1.625], [1.75, 2]]
_STAIRS = [[1, 1.25], [1.25, 1.5], [1.5, 2, .25]]
_ROCKS = [_move(1 + k / 4, .25, *((0, 110) if k % 2 == 0 else (110, 0)), "hand") for k in range(8)]

BY_HAND = [
    Task(id="hands-own-push", control="turntable.hand",
         text="Over one beat push the record yourself from 0 to 400 ms: you set off from rest, are fastest in the middle and "
              "bring it to rest again, a smooth swoop up and down in pitch, the slider open the whole beat." + OWN_TAIL,
         solution=_own(_PUSH, OPEN), wrong=_own(_LET_GO, OPEN), used=_shape("hand"),
         check=_one_push(398, (.04, .21), (.82, .96), (0.0, 0.3)), start=BARE),
    Task(id="hands-platter-caught", control="turntable.motor",
         text="For one beat take your fingers off so the platter itself brings the record quickly up to normal speed, and "
              "catch it right at the end of the beat so that it slows to rest there: 0 to 450 ms, steady pitch in between, the "
              "slider open." + OWN_TAIL,
         solution=_own(_CARRIED, OPEN), wrong=_own(_PUSH, OPEN), used=_shape("motor"),
         check=_one_push(437, (.19, .29), (.74, .83), (0.45, 0.8)), start=BARE),
    Task(id="hands-let-go", control="turntable.release",
         text="Let go of the record and do not touch it again: it picks up to normal speed on the platter and is still at "
              "full speed when the mixer cuts it on the next 1, having gone from 0 to about 474 ms." + OWN_TAIL,
         solution=_own(_LET_GO, OPEN), wrong=_own(_CARRIED, OPEN), used=_shape("release"),
         check=_one_push(455, (.18, .29), (.70, .80), (0.82, 1.15)), start=BARE),
    Task(id="hands-held-still", control="turntable.stop",
         text="One beat, slider open throughout: the platter runs the record from 0 to 110 ms over the first 16th; then you "
              "hold it dead still for an eighth, so it is silent only because it does not move; then over the last 16th it "
              "goes on from that very spot to 220 ms." + OWN_TAIL,
         solution=_own(_HELD, OPEN, lead_ms=0),
         wrong=_own([_move(1, 1, 0, 474, "release")], [[1, 1.25], [1.75, 2]]),
         used=_still, check=_held, start=BARE),
    Task(id="hands-mixer-pattern", control="turntable.fader",
         text="Let the record run by itself from 0 for one beat (to about 474 ms) and play the rhythm on the mixer. Counting "
              "the beat in four 16ths: the first sounds whole, the second is shut, of the third only its first half sounds, "
              "the fourth sounds whole." + OWN_TAIL,
         solution=_own(_LET_GO, _CHOPS), wrong=_own(_LET_GO, [[1, 1.125], [1.25, 1.5], [1.75, 2]]),
         used=lambda s: len(_openings(s)) > 1 and bool(_moves(s)),
         check=_figure([(0, .25, "f", .9), (.5, .62, "f", 1.0), (.75, 1.0, "f", .97)]), start=BARE),
    Task(id="hands-part-open", control="turntable.part_open",
         text="Let the record run by itself from 0 for one beat (to about 474 ms). For the first half of the beat the slider "
              "is right up; for the second half hold it only a quarter of the way up, so the word drops back but goes on."
              + OWN_TAIL,
         solution=_own(_LET_GO, [[1, 1.5], [1.5, 2, .25]]), wrong=_own(_LET_GO, OPEN),
         used=lambda s: any(len(f) == 3 and f[2] < 1 for f in _openings(s)), check=_half_up, start=BARE),
    Task(id="hands-loose", control="turntable.human",
         text="Two beats of plain rocking, a 16th push and a 16th pull, slider open, but not like a machine: play it loosely, "
              "as a real person would, so that no two strokes travel quite the same distance while they still start on the "
              "16ths." + TAIL,
         solution=_score({"pattern": "chain", "chain": [["baby", 4]], "beats": 2, "human": 1.0}),
         wrong=_score({"pattern": "chain", "chain": [["baby", 4]], "beats": 2, "human": 0.0}),
         used=_varied, check=_uneven, start=BARE),
]

TASKS = [*NAMED, *CHAIN, *ABOUT, *BY_HAND]
