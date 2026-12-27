"""The hard cases DJs meet, as generated songs with labels exact by construction (docs/analysis/SYNTH-TESTSET.md).

    python -m tools.analysis.synth_hard --data /path/outside/git [--seed N] [--limit N]

Writes ``cases/synth_hard/<id>.json`` (contract: tools/analysis/cases.py) and ``audio/synth_hard/<id>.wav`` under --data.
Instruments, mixing and speech are those of synth_testset; here are only the arrangements and their labels.

Each song goes through three steps: ``plan_song`` (every beat, note and spoken line with its time), ``truth`` (the case
labels, read from the plan) and ``render`` (audio, from the plan).
"""
from __future__ import annotations

import argparse
import math
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from tools.analysis import cases
from tools.analysis import synth_testset as S

DATASET = "synth_hard"
DEFAULT_SEED = 20261222
TAIL_S = 2.0
PAD_INTRO_MIN_S = 30.0
VOICE_GAIN = 2.0                         # speech about 4 dB under the music, so a recogniser can hear it
DEFAULT = "default"                      # in a form: play the song's own groove
BUSES = ("kick", "snare", "hats", "bass", "pad", "lead", "vocal", "fx")


# ---------------------------------------------------------------------------------------------- grooves
# Positions are in beats from the bar line. kick / snare / hat: (position, velocity); bass: (position, length).
def _hits(*positions, vel=1.0):
    return [(float(p), vel) for p in positions]


def _four(n, bass_at=0.0, bass_len=0.9):
    return {"kick": _hits(*range(n)), "snare": _hits(*(b for b in range(n) if b % 2 == 1)),
            "hat": _hits(*(b + 0.5 for b in range(n)), vel=0.9), "bass": [(b + bass_at, bass_len) for b in range(n)]}


def _fixed(kick, snare, hat, bass):
    return lambda n: {"kick": kick, "snare": snare, "hat": hat, "bass": bass}


EIGHTHS = [i / 2 for i in range(8)]
SWUNG = [b + f for b in range(4) for f in (0.0, 2 / 3)]
GROOVES = {
    "four": _four,
    "offbeat_bass": lambda n: _four(n, bass_at=0.5, bass_len=0.45),
    "backbeat": _fixed(_hits(0, 2) + _hits(2.5, vel=0.55), _hits(1, 3), _hits(*EIGHTHS, vel=0.6),
                       [(0.0, 1.8), (2.0, 0.45), (2.5, 1.4)]),
    "halftime": _fixed(_hits(0) + _hits(3.5, vel=0.55), _hits(2), _hits(*EIGHTHS, vel=0.6), [(0.0, 3.4)]),
    "swing": _fixed(_hits(0, 2) + _hits(2 + 2 / 3, vel=0.55), _hits(1, 3), _hits(*SWUNG, vel=0.6),
                    [(0.0, 1.6), (2.0, 1.6)]),
    "maqsum": _fixed(_hits(0, 2), _hits(0.5, 1.5, 3), _hits(0.5, 1.5, 2.5, 3.5, vel=0.5), [(0.0, 1.8), (2.0, 1.8)]),
    "dembow": _fixed(_hits(0, 1, 2, 3), _hits(0.75, 1.5, 2.75, 3.5), _hits(*EIGHTHS, vel=0.5),
                     [(0.0, 0.7), (1.5, 0.45), (2.0, 0.7), (3.5, 0.45)]),
    "waltz": _fixed(_hits(0), _hits(1, 2, vel=0.6), _hits(*EIGHTHS[:6], vel=0.5), [(0.0, 2.6)]),
    # 6/8: a beat is a dotted quarter, so the eighths sit at thirds of a beat.
    "six_eight": _fixed(_hits(0), _hits(1), _hits(*(i / 3 for i in range(6)), vel=0.6), [(0.0, 0.9), (1.0, 0.9)]),
}


# ---------------------------------------------------------------------------------------------- forms
# A form is [(section label, bars, groove or None = no drums)]. ``u`` is the number of bars in one unit (default 4).
def song_form(u):
    return [("intro", u, DEFAULT), ("verse", 2 * u, DEFAULT), ("chorus", 2 * u, DEFAULT), ("verse", 2 * u, DEFAULT),
            ("chorus", 2 * u, DEFAULT), ("outro", u, DEFAULT)]


def club_form(u):
    return [("intro", u, DEFAULT), ("build", u, DEFAULT), ("drop", 2 * u, DEFAULT), ("breakdown", u, None),
            ("drop", 2 * u, DEFAULT), ("outro", u, DEFAULT)]


def dropout_form(u, gap_bars):
    return [("intro", u, DEFAULT), ("verse", 2 * u, DEFAULT), ("chorus", 2 * u, DEFAULT), ("breakdown", gap_bars, None),
            ("chorus", 2 * u, DEFAULT), ("outro", u, DEFAULT)]


def halftime_form(u):
    return [("intro", u, DEFAULT), ("verse", 2 * u, DEFAULT), ("chorus", 2 * u, DEFAULT), ("bridge", 2 * u, "halftime"),
            ("chorus", 2 * u, DEFAULT), ("outro", u, DEFAULT)]


def pad_intro_form(u, pad_bars):
    return [("intro", pad_bars, None)] + song_form(u)[1:]


# ---------------------------------------------------------------------------------------------- the songs
@dataclass(frozen=True)
class Spec:
    id: str
    case: str
    bpm: float                  # beats per minute (6/8: dotted quarters); with drift, the tempo of the first beat
    tonic: int                  # 0 = C
    mode: str                   # "major" / "minor"
    groove: str
    style: str = "pop"          # key of synth_testset.STYLES
    meter: int = 4              # beats per bar
    form: str = "song"          # "song" / "club" / "dropout" / "halftime" / "pad_intro"
    unit: int = 4               # bars per form unit
    gap_bars: int = 0           # dropout: bars without drums
    drift: float = 0.0          # total relative tempo change, linear over the song
    extra_beat: bool = False    # one bar in the middle has one beat more
    talk_lines: int = 0         # spoken lines before the music
    voice_lines: int = 0        # spoken lines over the music

    @property
    def needs_tts(self) -> bool:
        return bool(self.talk_lines or self.voice_lines)

    @property
    def split(self) -> str:
        return "tune" if int(self.id[-2:]) % 2 else "heldout"


def _specs(case, *variants, **common):
    """``<case>_01``, ``_02`` ... from (bpm, tonic, mode, per-song overrides)."""
    return [Spec(id=f"{case}_{i:02d}", case=case, bpm=float(v[0]), tonic=v[1], mode=v[2], **{**common, **(v[3] if len(v) > 3 else {})})
            for i, v in enumerate(variants, 1)]


SPECS: list[Spec] = [
    *_specs("beatless_intro", (124, 9, "minor", {"groove": "four", "style": "club"}),
            (96, 5, "major", {"groove": "backbeat", "unit": 3}), form="pad_intro"),
    *_specs("drum_dropout", (126, 2, "minor", {"groove": "four", "style": "club", "gap_bars": 8}),
            (104, 7, "major", {"groove": "backbeat", "gap_bars": 12}), form="dropout"),
    *_specs("offbeat_bass", (122, 0, "minor"), (128, 4, "minor"), groove="offbeat_bass", style="club", form="club"),
    *_specs("halftime_section", (100, 2, "major", {"groove": "backbeat"}),
            (132, 7, "minor", {"groove": "four", "style": "club"}), form="halftime"),
    *_specs("extra_beat", (118, 4, "major", {"groove": "four", "style": "club"}), (92, 11, "minor", {"groove": "backbeat"}),
            extra_beat=True),
    *_specs("tempo_drift", (110, 0, "major", {"drift": 0.045}), (128, 8, "minor", {"drift": -0.04}), groove="backbeat", style="band"),
    *_specs("six_eight", (72, 7, "major"), (88, 4, "minor", {"unit": 5}), groove="six_eight", meter=2),
    *_specs("three_four", (96, 5, "minor"), (138, 2, "major", {"unit": 5}), groove="waltz", meter=3),
    *_specs("swing", (92, 3, "major"), (118, 9, "minor"), groove="swing"),
    *_specs("maqsum", (96, 2, "minor"), (112, 4, "minor"), groove="maqsum", style="latin"),
    *_specs("dembow", (92, 11, "minor"), (100, 5, "minor"), groove="dembow", style="latin"),
    *_specs("talk_intro", (120, 0, "major"), (98, 7, "minor"), groove="backbeat", talk_lines=4),
    *_specs("voice", (102, 9, "major"), (125, 2, "minor", {"groove": "four", "style": "club"}), (90, 4, "major"),
            (116, 0, "minor"), groove="backbeat", voice_lines=6),
    *_specs("control", (128, 5, "minor", {"groove": "four", "style": "club"}), (100, 2, "major"),
            (118, 7, "major", {"groove": "four", "style": "club"}), (86, 9, "minor"), groove="backbeat"),
]

LINES = ["good evening everybody and welcome to the floor", "this next one goes out to the people at the back",
         "we are going to take it a little higher now", "let me see your hands up in the air tonight",
         "I remember the summer when we walked along the river", "the morning light is coming through the window",
         "nobody is leaving before the sun comes up", "stay with me until the very last song",
         "somewhere across the ocean there is a silver city", "turn it up and let the music carry you home"]


# ---------------------------------------------------------------------------------------------- plan
@dataclass(frozen=True)
class Bar:
    section: int                # index of the section in the form
    label: str
    index_in_section: int
    first_beat: int             # beat number from the start of the song
    beats: int
    groove: str | None


@dataclass(frozen=True)
class Line:
    text: str
    start_s: float
    end_s: float
    speed: int
    pitch: int


@dataclass
class Song:
    spec: Spec
    seed: int
    index: int
    bars: list[Bar]
    beat_times: np.ndarray                              # one more than there are beats: the last is the end of the song
    lines: list[Line] = field(default_factory=list)

    def time(self, beat: float) -> float:
        return float(np.interp(beat, np.arange(len(self.beat_times)), self.beat_times))

    @property
    def duration_s(self) -> float:
        return round((int((float(self.beat_times[-1]) + TAIL_S) * S.SR)) / S.SR, 4)


def form_of(spec: Spec) -> list[tuple]:
    if spec.form == "pad_intro":
        pad_bars = math.ceil(PAD_INTRO_MIN_S * spec.bpm / (60.0 * spec.meter) - 1e-9)
        return pad_intro_form(spec.unit, pad_bars)
    if spec.form == "dropout":
        return dropout_form(spec.unit, spec.gap_bars)
    return {"song": song_form, "club": club_form, "halftime": halftime_form}[spec.form](spec.unit)


def arrange(spec: Spec) -> list[Bar]:
    flat = [(si, label, i, spec.groove if groove == DEFAULT else groove)
            for si, (label, n, groove) in enumerate(form_of(spec)) for i in range(n)]
    middle = len(flat) // 2
    bars, beat = [], 0
    for k, (si, label, i, groove) in enumerate(flat):
        beats = spec.meter + (1 if spec.extra_beat and k == middle else 0)
        bars.append(Bar(si, label, i, beat, beats, groove))
        beat += beats
    return bars


def beat_grid(spec: Spec, n_beats: int, offset_s: float) -> np.ndarray:
    """Times of beats 0..n_beats. Each beat lasts 60 / its own tempo, so the labels are exact with or without drift."""
    bpm = spec.bpm * (1.0 + spec.drift * np.arange(n_beats) / max(1, n_beats - 1))
    return offset_s + np.concatenate([[0.0], np.cumsum(60.0 / bpm)])


def speak(text: str, speed: int, pitch: int, start_s: float) -> Line:
    return Line(text, start_s, start_s + len(S.tts_word(text, speed, pitch)) / S.SR, speed, pitch)


def _line_voice(rng) -> tuple[int, int]:
    return int(rng.integers(140, 165)), int(rng.integers(35, 60))


def plan_talk(spec: Spec, rng) -> list[Line]:
    lines, t = [], 0.5
    for i in rng.choice(len(LINES), size=spec.talk_lines, replace=False):
        lines.append(speak(LINES[int(i)], *_line_voice(rng), t))
        t = lines[-1].end_s + 0.4
    return lines


def plan_voice(song: Song, rng) -> list[Line]:
    """Lines starting on bar lines of verses and choruses, never overlapping."""
    starts = [song.time(b.first_beat) for b in song.bars if b.label in ("verse", "chorus") and b.index_in_section % 4 == 0]
    order = rng.permutation(len(LINES))
    lines: list[Line] = []
    for start in starts:
        if len(lines) == song.spec.voice_lines:
            break
        if lines and start < lines[-1].end_s + 1.0:
            continue
        line = speak(LINES[int(order[len(lines)])], *_line_voice(rng), start)
        if line.end_s <= song.time(song.bars[-1].first_beat):
            lines.append(line)
    return lines


def plan_song(spec: Spec, seed: int = DEFAULT_SEED) -> Song:
    index = [s.id for s in SPECS].index(spec.id)
    rng = np.random.default_rng([seed, index, 1])
    bars = arrange(spec)
    talk = plan_talk(spec, rng) if spec.talk_lines else []
    offset = talk[-1].end_s + 0.8 if talk else round(float(rng.uniform(0.05, 0.45)), 3)
    n_beats = bars[-1].first_beat + bars[-1].beats
    song = Song(spec, seed, index, bars, beat_grid(spec, n_beats, offset), talk)
    if spec.voice_lines:
        song.lines = plan_voice(song, rng)
    return song


# ---------------------------------------------------------------------------------------------- labels
def section_starts(song: Song) -> list[list]:
    """[[start_s, label]]. Spoken words before the music are an "intro" section of their own, from 0 s."""
    starts = [[round(song.time(b.first_beat), 5), b.label] for b in song.bars if b.index_in_section == 0]
    if song.spec.talk_lines:
        starts.insert(0, [0.0, "intro"])
    return starts


def truth(song: Song) -> dict:
    spec = song.spec
    beats = [round(float(t), 5) for t in song.beat_times[:-1]]
    return {
        "id": spec.id, "dataset": DATASET, "split": spec.split, "audio": f"audio/{DATASET}/{spec.id}.wav",
        "duration_s": song.duration_s,
        "bpm": None if spec.drift else spec.bpm,
        "beats": beats,
        "downbeats": [beats[b.first_beat] for b in song.bars],
        "key": S.key_name(spec.tonic, spec.mode),
        "sections": section_starts(song),
        "section_labels": "engine",
        "vocal_spans": [[round(x.start_s, 4), round(x.end_s, 4)] for x in song.lines],
        "tags": [spec.case] + (["voice"] if spec.needs_tts and spec.case != "voice" else []),
    }


# ---------------------------------------------------------------------------------------------- render
class Band:
    """The one-shot sounds of one song and the buses they are put on."""

    def __init__(self, song: Song):
        self.song, self.spec = song, song.spec
        self.style = S.STYLES[song.spec.style]
        self.rng = np.random.default_rng([song.seed, song.index, 2])
        self.lead_rng = np.random.default_rng([song.seed, song.index, 3])
        self.buses = {k: S.Bus(int(song.duration_s * S.SR)) for k in BUSES}
        tonic = song.spec.tonic
        self.kick = S.make_kick(self.style["kf0"], float(S.midi_hz(28 + (tonic - 28) % 12)), self.style["kdec"])
        self.snare = S.make_snare(self.rng, self.style["snare"])
        self.hat = S.make_hat(self.rng, False, self.style["hat"])
        self.crash = S.make_crash(self.rng)
        self.lead_midi = 72
        self.pads: dict = {}                            # a bar's pad sound, made once per (notes, length)

    def put(self, bus, beat, sound, gain=1.0, pan=0.0):
        self.buses[bus].put(self.song.time(beat), sound, gain, pan)


def chord_of(spec: Spec, bar: Bar) -> tuple[int, str]:
    """(semitones above the tonic, quality): one chord per bar, a new one on every bar line."""
    progs = S.MAJOR_PROGS if spec.mode == "major" else S.MINOR_PROGS
    name = "A" if bar.label in ("intro", "verse", "bridge", "outro") else "B"
    return progs[name][bar.index_in_section % 4]


def levels_of(bar: Bar) -> dict:
    """synth_testset's per-section layer levels; a section with its own drum pattern plays all of it."""
    lv = dict(S.LEVELS[bar.label])
    if bar.groove == "halftime":
        lv.update(kick=1, snare=1, hat=0.8)
    return lv


def play_drums(band: Band, bar: Bar, lv: dict):
    g = GROOVES[bar.groove](bar.beats)
    for part, bus, sound, gain, pan in (("kick", "kick", band.kick, 0.9, 0.0), ("snare", "snare", band.snare, 0.8, 0.05),
                                        ("hat", "hats", band.hat, 0.7, 0.2)):
        level = min(1.0, lv[part])
        for pos, vel in g[part] if level else []:
            band.put(bus, bar.first_beat + pos, sound, gain * vel * level, pan)


def play_bass(band: Band, bar: Bar, lv: dict, root: int):
    midi = 28 + (band.spec.tonic + root - 28) % 12
    for pos, length in GROOVES[bar.groove](bar.beats)["bass"]:
        start = bar.first_beat + pos
        dur = band.song.time(start + length) - band.song.time(start)
        band.put("bass", start, S.bass_note(float(S.midi_hz(midi)), dur, band.style["bass"]), 0.8 * lv["bass"])


def play_harmony(band: Band, bar: Bar, lv: dict, root: int, quality: str, dur: float):
    """The pad chord of the bar over a quiet tonic pedal (keeps the key audible whatever the chord)."""
    tonic = band.spec.tonic
    band.put("bass", bar.first_beat, S.bass_note(float(S.midi_hz(36 + (tonic - 36) % 12)), dur, "sine"), 0.45)
    low = 55 + (tonic + root - 55) % 12
    midis = tuple(low + iv for iv in S.TRIAD[quality]) + (48 + (tonic - 60) % 12,)
    key = (midis, round(dur, 3))
    if key not in band.pads:
        band.pads[key] = S.pad_chord(midis, dur, np.random.default_rng([band.song.seed, band.song.index, len(band.pads)]))
    band.put("pad", bar.first_beat, band.pads[key], 0.5 * lv["pad"])


def play_lead(band: Band, bar: Bar, lv: dict, root: int, quality: str):
    """One note per beat from the chord (first note) and the scale."""
    spec = band.spec
    scale = [(spec.tonic + d) % 12 for d in S.SCALES[spec.mode]]
    chord = [(spec.tonic + root + iv) % 12 for iv in S.TRIAD[quality]]
    for k in range(bar.beats):
        allowed = chord if k == 0 else scale
        cands = [m for m in range(66, 85) if m % 12 in allowed]
        band.lead_midi = min(cands, key=lambda m: abs(m - band.lead_midi) + band.lead_rng.random() * 3)
        start = bar.first_beat + k
        dur = (band.song.time(start + 1) - band.song.time(start)) * 0.9
        note = S.lead_note(float(S.midi_hz(band.lead_midi)), dur, band.style["lead"], band.lead_rng)
        band.put("lead", start, note, 0.6 * lv["lead"], 0.2 if k % 2 else -0.2)


def play_fx(band: Band, bar: Bar, dur: float):
    if bar.index_in_section:
        return
    if bar.label in ("chorus", "drop"):
        band.put("fx", bar.first_beat, band.crash, 0.5)
    if bar.label == "build":
        n_bars = sum(b.section == bar.section for b in band.song.bars)
        band.put("fx", bar.first_beat, S.make_riser(band.rng, dur * n_bars), 0.6)


def play_bar(band: Band, bar: Bar):
    lv = levels_of(bar)
    root, quality = chord_of(band.spec, bar)
    dur = band.song.time(bar.first_beat + bar.beats) - band.song.time(bar.first_beat)
    if lv["pad"]:
        play_harmony(band, bar, lv, root, quality, dur)
    if bar.groove:
        play_drums(band, bar, lv)
        if lv["bass"]:
            play_bass(band, bar, lv, root)
    if lv["lead"] and bar.groove:
        play_lead(band, bar, lv, root, quality)
    play_fx(band, bar, dur)


def render(song: Song) -> tuple[np.ndarray, dict]:
    """(audio float32 (2, n), buses by name)."""
    band = Band(song)
    for bar in song.bars:
        play_bar(band, bar)
    for line in song.lines:
        band.buses["vocal"].put(line.start_s, S.tts_word(line.text, line.speed, line.pitch), VOICE_GAIN)
    stems = {k: b.arr() for k, b in band.buses.items()}
    return S.mix_down(stems, band.style["sidechain"], band.rng), stems


# ---------------------------------------------------------------------------------------------- the set
def splits(specs: list[Spec] = SPECS) -> dict:
    return {name: [s.id for s in specs if s.split == name] for name in cases.SPLITS}


def inside_git(path: Path) -> bool:
    path = path.resolve()
    return any((p / ".git").exists() for p in (path, *path.parents))


def write_song(data_dir: Path, spec: Spec, seed: int) -> dict:
    song = plan_song(spec, seed)
    case = truth(song)
    audio, _ = render(song)
    wav = data_dir / case["audio"]
    wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(wav), audio.T, S.SR, subtype="PCM_16")
    cases.write_case(data_dir, case)
    return case


def generate(data_dir, seed: int = DEFAULT_SEED, limit: int | None = None, specs: list[Spec] = SPECS, log=print) -> list[dict]:
    data_dir = Path(data_dir)
    if inside_git(data_dir):
        raise SystemExit("--data must be outside any git repository (audio is never committed)")
    chosen = specs[:limit]
    if not shutil.which("espeak-ng"):
        skipped = [s.id for s in chosen if s.needs_tts]
        chosen = [s for s in chosen if not s.needs_tts]
        if skipped:
            log(f"skipped, espeak-ng is not installed (apt-get install espeak-ng): {', '.join(skipped)}")
    out = []
    for spec in chosen:
        out.append(write_song(data_dir, spec, seed))
        log(f"{spec.id}: {out[-1]['duration_s']:.0f} s")
    log(f"wrote {len(out)} cases to {data_dir}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", required=True, help="data directory, outside git")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--limit", type=int, default=None, help="only the first N songs")
    a = ap.parse_args(argv)
    generate(a.data, a.seed, a.limit)


if __name__ == "__main__":
    main()
