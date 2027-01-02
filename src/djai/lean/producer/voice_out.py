"""The singer as the remix's whole chain puts it out, line by line against the same line in the original (DJAI-716).

    python -m djai.lean.producer.voice_out SONG_FOLDER SCORE.json [--json OUT]        a remix of ours, from its score
    python -m djai.lean.producer.voice_out --finished MIX --voice VOICE ...           a finished file, split into parts

The remix is played twice more as ``render_versions.stem`` gives it: the singer alone and everything else, both at the
finished mix's levels, so that what is read is what comes out of strips, sends, ducking, room and master. For every line
the singer sings in it:

``clear``     how well the words stand over the rest, 0 to 1, in the manner of the speech intelligibility index (ANSI
              S3.5): the voice over the rest in six octave bands from 250 Hz to 8 kHz, each band's -15 to +15 dB taken as
              0 to 1, weighted by how much that band tells of speech; the middle over the moments the voice sounds.
              ``was``: the same for the split voice over the split music in the song
``s_rise``    how much louder the s sounds are against the vowels than in the song, dB
``echo``      the echo of earlier words under the line's first word, dB against that word
``breath``    a take that begins or ends inside a breath, and a breath of the song heard twice close together
``edge``      the voice starts or stops within 5 ms from or to silence: a cut word or breath
``phrase``    in a drop: does the take begin and end where the singer pauses

``worst`` picks the three worst places and says whose hand mends each. A finished file with its split parts (a released
remix) has no score: ``clear``, ``s_rise`` and ``edge`` are read, echo, breaths and phrases are not. ``finished`` takes

    --finished MIX          the finished file
    --voice VOICE           its voice part, sample for sample with MIX
    --rest PART ...         its other parts (added up); left out: MIX less VOICE
    --original-voice V      the song's voice part ┐ for ``was`` and ``s_rise``: without them the lines are only set
    --original-rest P ...   the song's other parts┘ against nothing
    --places P.json         [[remix from s, to s, song from s, to s], ...]: which line of the song each line is; without
                            it every line is set against the middle line of the song

Limits: the index here has no masking spread and no hearing threshold, and a value says nothing by itself: read it
against ``was``. The split parts of a song bleed into each other, which makes ``was`` a little worse than the record. Taps,
double voices and clever effects can look like faults. Nothing of this says how it sounds.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr
from scipy.signal import butter, sosfiltfilt

from . import devices, render_versions, voice
from .render import render

RATE = voice.RATE
BANDS = (250, 500, 1000, 2000, 4000, 8000)
WEIGHT = (0.0617, 0.1671, 0.2373, 0.2648, 0.2142, 0.0549)          # ANSI S3.5, the octave-band method
SPAN_DB = 15.0                  # of voice over the rest, either way, from nothing heard to all heard
HOP = 441                       # 10 ms
UNCLEAR, WORSE = 0.45, 0.15     # under this, or this much under the song: the words are at risk
S_RISE = 3.0                    # dB
ECHO_DB = -12.0                 # an echo nearer than this under a first word blurs it
FIRST_S = 0.25                  # a first word, for the echo
HAND = {"clear": "mix: the beat and music under the singer (duck, room, a thinner part)", "s_rise": "voice chain (de-esser, air)",
        "echo": "the score's echo send (producer)", "breath": "the take's ends (voice part, or who wrote the take)",
        "edge": "the take's ends (voice part, or who wrote the take)", "phrase": "who picked the take in the drop (producer)"}


def _bands(x: np.ndarray) -> np.ndarray:
    """Power of every 10 ms of ``x`` in the six octaves: (frames, 6)."""
    mono = x.mean(axis=1) if x.ndim == 2 else x
    out = []
    for mid in BANDS:
        high = min(mid * 2 ** 0.5, RATE * 0.49)
        y = sosfiltfilt(butter(4, [mid / 2 ** 0.5, high], "bandpass", fs=RATE, output="sos"), mono) if len(mono) > 200 else mono
        out.append(voice._blocks(y, HOP) ** 2)
    return np.array(out).T


def _sounding(x: np.ndarray, loud: float | None = None) -> np.ndarray:
    """Which 10 ms of ``x`` hold voice: within 30 dB of its loud level (``loud``: that level, of a longer signal)."""
    level = voice._blocks(x.mean(axis=1), HOP)
    if loud is None:
        loud = float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0
    return level > loud * 10 ** (-30 / 20)


def clarity(singer: np.ndarray, rest: np.ndarray, loud: float | None = None) -> float | None:
    """The index, 0 to 1, of ``singer`` over ``rest``; None where nothing is sung."""
    there = _sounding(singer, loud)
    if there.sum() < 10:
        return None
    n = min(len(singer), len(rest))
    v, r = _bands(singer[:n]), _bands(rest[:n])
    there = there[:len(v)]
    over = 10 * np.log10((v[there] + 1e-12) / (r[there] + 1e-12))
    each = np.clip((over + SPAN_DB) / (2 * SPAN_DB), 0, 1)
    return float(np.median(each @ np.array(WEIGHT)))


def sibilance(singer: np.ndarray, loud: float | None = None) -> float | None:
    """dB of the s sounds (5 to 9 kHz, where that outweighs the voice's body) over the vowels (300 Hz to 3 kHz)."""
    there = _sounding(singer, loud)
    mono = singer.mean(axis=1)
    if there.sum() < 10:
        return None
    high, body = (voice._blocks(sosfiltfilt(butter(4, band, "bandpass", fs=RATE, output="sos"), mono), HOP)[:len(there)] ** 2
                  for band in ([5000, 9000], [300, 3000]))
    hiss, vowel = there & (high > body), there & (body > 4 * high)
    if hiss.sum() < 3 or vowel.sum() < 10:
        return None
    return float(10 * np.log10(np.percentile(high[hiss], 90) / (np.percentile(body[vowel], 50) + 1e-12) + 1e-12))


def hard_edges(singer: np.ndarray) -> list[int]:
    """Frames where the voice begins or ends from or to silence within 5 ms."""
    step = voice._s(0.005)
    level = voice._blocks(singer.mean(axis=1), step)
    if not (level > 1e-5).any():
        return []
    loud = float(np.percentile(level[level > 1e-5], 95))
    on, off = level > loud * 10 ** (-24 / 20), level < loud * 10 ** (-50 / 20)
    return [int(k * step) for k in range(1, len(level)) if (on[k] and off[k - 1]) or (off[k] and on[k - 1])]


def lines_of(singer: np.ndarray) -> list[tuple[int, int]]:
    """The lines of a finished voice: its phrases, as frames."""
    return voice.phrases(singer)


def read(singer: np.ndarray, rest: np.ndarray, spans: list[tuple[int, int]]) -> list[dict]:
    """``{"from_s", "to_s", "clear", "s_over", "edge"}`` of every span of a voice over the rest of its mix."""
    level = voice._blocks(singer.mean(axis=1), HOP)
    loud = float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0
    edges = hard_edges(singer)
    out = []
    for a, b in spans:
        out.append({"from_s": round(a / RATE, 2), "to_s": round(b / RATE, 2), "clear": clarity(singer[a:b], rest[a:b], loud),
                    "s_over": sibilance(singer[a:b], loud),
                    "edge": sum(a - voice._s(0.05) <= e <= b + voice._s(0.05) for e in edges)})
    return out


def finished(mix: np.ndarray, singer: np.ndarray, rest: np.ndarray | None = None, old_voice: np.ndarray | None = None,
             old_rest: np.ndarray | None = None, places: list | None = None) -> list[dict]:
    """The rows of a finished file that has no score (see the module's words). ``places``: seconds, as ``--places``."""
    n = min(len(mix), len(singer))
    singer = singer[:n]
    rest = mix[:n] - singer if rest is None else rest[:n]
    rows = read(singer, rest, lines_of(singer))
    old = []
    if old_voice is not None and old_rest is not None:
        old = read(old_voice[:len(old_rest)], old_rest[:len(old_voice)], lines_of(old_voice[:len(old_rest)]))
    middle = {key: float(np.median([r[key] for r in old if r[key] is not None])) if any(r[key] is not None for r in old) else None
              for key in ("clear", "s_over")}
    for row in rows:
        was, over = middle["clear"], middle["s_over"]
        for a, b, x, y in places or []:
            if old and min(b, row["to_s"]) - max(a, row["from_s"]) > 0.5 * (row["to_s"] - row["from_s"]):
                shift = x + (row["from_s"] - a)                          # the same words, at the same pace
                s, e = int(max(shift, x) * RATE), int(min(shift + row["to_s"] - row["from_s"], y) * RATE)
                if e - s > voice._s(0.3):
                    was, over = clarity(old_voice[s:e], old_rest[s:e]), sibilance(old_voice[s:e])
                break
        row |= {"clear": None if row["clear"] is None else round(row["clear"], 2), "was": None if was is None else round(was, 2),
                "s_rise": None if row["s_over"] is None or over is None else round(row["s_over"] - over, 1),
                "remix": [row["from_s"], row["to_s"]], "song": None, "echo": None, "breath": None, "phrase": None}
    return rows


# ------------------------------------------------------------------------------------------------ with a score
def _takes(score: dict) -> list[tuple[dict, dict]]:
    """``(track, play)`` of every take of the singer, in the order heard."""
    singer = render_versions.voices(score)
    found = [(t, p) for t in score["tracks"] if t["name"] in singer for p in t.get("play") or [] if "take" in p]
    return sorted(found, key=lambda pair: pair[1]["at"])


def _lines(song, takes: list) -> list[dict]:
    """The sung lines inside every take: remix bars, song bars and the take they are of."""
    x = voice._kept(song, "voice")[0]
    bar = 4 * 60.0 * RATE / song.bpm
    sung = voice._kept(song, "voice")[1]
    out = []
    for track, play in takes:
        a, b = (float(v) for v in play["take"])
        stretch = float(play.get("stretch", 1))
        lo, hi = int(round(song.at(a))), int(round(song.at(b)))
        inside = [(max(s, lo), min(e, hi)) for s, e in sung if min(e, hi) - max(s, lo) > voice._s(0.3)]
        for s, e in inside or ([(lo, hi)] if np.any(x[max(lo, 0):hi]) else []):
            start, end = a + (s - lo) / bar, a + (e - lo) / bar
            out.append({"track": track["name"], "take": [a, b], "at": float(play["at"]), "song": [round(start, 3), round(end, 3)],
                        "remix": [round(float(play["at"]) + (start - a) * stretch, 3), round(float(play["at"]) + (end - a) * stretch, 3)]})
    return sorted(out, key=lambda row: row["remix"][0])


def _echo(full, score: dict, singer: set, bpm: float) -> np.ndarray:
    """The echo the singer's tracks send out, as the desk makes it, before the master."""
    total = np.zeros((len(full.mix), 2), np.float32)
    for track in score["tracks"]:
        if track["name"] not in singer or track["name"] not in full.tracks:
            continue
        sends, moves = track.get("sends") or {}, (track.get("moves") or {}).get("echo")
        x = np.asarray(full.tracks[track["name"]], np.float32)[:len(total)]
        if moves:
            points = [(full.at(bar), value) for bar, value, *_ in moves]
            db = np.interp(np.arange(len(x)), [p for p, _ in points], [v for _, v in points])
            total[:len(x)] += x * (10 ** (db / 20)).astype(np.float32)[:, None]
        elif sends.get("echo", -60) > -60:
            total[:len(x)] += x * np.float32(10 ** (sends["echo"] / 20))
    return devices.run(devices.returns("echo", bpm), total)[:len(total)] if np.any(total) else total


def measure(score: dict, material) -> list[dict]:
    """The rows of every sung line of the remix (see the module's words)."""
    full = render(score, material)
    singer_mix = np.asarray(render_versions.stem(score, material, "voice", full).mix, np.float32)
    rest_mix = np.asarray(render_versions.stem(score, material, "instrumental", full).mix, np.float32)
    song, bpm = material.song, float(score["bpm"])
    rows = _lines(song, _takes(score))
    if not rows:
        return []
    echo = _echo(full, score, render_versions.voices(score), bpm)
    dry = np.sum([np.asarray(full.tracks[n], np.float32) for n in render_versions.voices(score) if n in full.tracks], axis=0)
    old = voice.read_part(song, "voice", 0, len(song.audio["mix"]))
    music = np.asarray(song.read("instrumental", 0, len(old)), np.float32)
    level = voice._blocks(singer_mix.mean(axis=1), HOP)
    loud = float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0
    edges = hard_edges(singer_mix)
    x = voice._kept(song, "voice")[0]
    breaths, quiet = voice.breaths(x), voice.hush(x, voice.PAUSE_DB)
    drops = [(s["from"], s["to"]) for s in score.get("sections") or [] if s.get("kind") == "drop"]
    heard_breaths: list[tuple[int, float]] = []                          # (which breath of the song, remix bar)
    for row in rows:
        a, b = (full.at(v) for v in row["remix"])
        s, e = (int(round(song.at(v))) for v in row["song"])
        row["clear"] = clarity(singer_mix[a:b], rest_mix[a:b], loud)
        row["was"] = clarity(old[s:e], music[s:e])
        now, then = sibilance(singer_mix[a:b], loud), sibilance(old[s:e])
        row["s_rise"] = None if now is None or then is None else round(now - then, 1)
        first = slice(a, min(a + voice._s(FIRST_S), b))
        words, back = (float(np.sqrt(np.mean(np.square(y[first])))) for y in (dry, echo)) if first.stop > first.start else (0.0, 0.0)
        row["echo"] = round(20 * float(np.log10(back / words + 1e-9)), 1) if words > 1e-4 else None
        row["edge"] = sum(a - voice._s(0.05) <= e_ <= b + voice._s(0.05) for e_ in edges)
        cut, twice = 0, 0
        lo, hi = (int(round(song.at(v))) for v in row["take"])
        for k, (s0, s1) in enumerate(breaths):
            cut += sum(s0 + voice._s(0.02) < edge < s1 - voice._s(0.02) for edge in (lo, hi) if abs(edge - s0) < s - lo + voice._s(1))
            if s - voice._s(0.6) <= s0 < e and lo <= s0 and s1 <= hi:
                at = row["remix"][0] + (s0 - s) / (4 * 60.0 * RATE / song.bpm)
                twice += any(k == other and 0.05 < abs(at - when) < 2 for other, when in heard_breaths)
                heard_breaths.append((k, at))
        row["breath"] = cut + twice
        in_drop = any(d0 <= row["remix"][0] < d1 for d0, d1 in drops)
        row["phrase"] = None
        if in_drop:
            row["phrase"] = all(quiet[max(edge - voice._s(0.03), 0) // HOP:(edge + voice._s(0.03)) // HOP + 1].all() for edge in (lo, hi))
        for key in ("clear", "was"):
            row[key] = None if row[key] is None else round(row[key], 2)
    return rows


def faults_of(row: dict) -> list[tuple[float, str, str]]:
    """``(how bad, what, in words)`` of one line's row; 1 is clearly a fault."""
    out = []
    clear, was = row.get("clear"), row.get("was")
    if clear is not None:
        lost = max(UNCLEAR - clear, (was - clear - WORSE) if was is not None else 0.0)
        if lost > 0:
            out.append((1 + lost / 0.1, "clear", f"words {clear:.2f} over the rest" + ("" if was is None else f", {was:.2f} in the song")))
    if row.get("s_rise") is not None and row["s_rise"] > S_RISE:
        out.append((row["s_rise"] / S_RISE, "s_rise", f"s sounds up {row['s_rise']:+.1f} dB against the song"))
    if row.get("echo") is not None and row["echo"] > ECHO_DB:
        out.append((1 + (row["echo"] - ECHO_DB) / 6, "echo", f"echo {row['echo']:+.0f} dB under the first word"))
    if row.get("breath"):
        out.append((1.5 * row["breath"], "breath", "a breath cut or heard twice"))
    if row.get("edge"):
        out.append((1.5, "edge", f"the voice starts or stops dead {row['edge']} time(s)"))
    if row.get("phrase") is False:
        out.append((1.5, "phrase", "the take in the drop does not begin and end in a pause"))
    return out


def worst(rows: list[dict], n: int = 3) -> list[dict]:
    """The ``n`` worst places: ``{"remix", "song", "what", "said", "hand"}``, one place for one kind of fault."""
    found = sorted(((bad, what, said, row) for row in rows for bad, what, said in faults_of(row)), key=lambda f: -f[0])
    out, seen = [], set()
    for _bad, what, said, row in found:
        if (what, round(row["remix"][0])) in seen:
            continue
        seen.add((what, round(row["remix"][0])))
        out.append({"remix": row["remix"], "song": row.get("song"), "what": what, "said": said, "hand": HAND[what]})
        if len(out) == n:
            break
    return out


def table(rows: list[dict], seconds: bool = False) -> str:
    """The summary of a remix's lines and its three worst places. Song bars count from 1; ``seconds``: a finished file,
    its places in seconds."""
    if not rows:
        return "The singer is in no take of this score."

    def middle(key: str) -> str:
        values = [r[key] for r in rows if r.get(key) is not None]
        return f"{float(np.median(values)):.2f}" if values else "-"

    count = {what: sum(any(f[1] == what for f in faults_of(r)) for r in rows) for what in HAND}
    if seconds:
        count = {what: count[what] for what in ("clear", "s_rise", "edge")}
    out = [f"{len(rows)} lines. Words over the rest (0 to 1), middle: {middle('clear')} (the song {middle('was')}). s sounds against "
           f"the song, middle: {middle('s_rise')} dB.", "Lines with a fault: " + ", ".join(f"{what} {n}" for what, n in count.items()) + "."
           + (" Echo, breaths and loops are not read without a score." if seconds else "")]
    for k, w in enumerate(worst(rows), 1):
        where = f"second {w['remix'][0]:g} to {w['remix'][1]:g}" if seconds else \
            f"remix bar {w['remix'][0]:g} to {w['remix'][1]:g} (song bar {w['song'][0]:g})"
        out.append(f"{k}. {where}: {w['said']}. Mends: {w['hand']}.")
    return "\n".join(out)


def _args(argv: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"": []}
    key = ""
    for word in argv:
        if word.startswith("--"):
            key = word[2:]
            out[key] = []
        else:
            out[key if key and (key in ("rest", "original-rest") or not out[key]) else ""].append(word)
    return out


def _audio(paths: list[str]) -> np.ndarray:
    """The files added up, stereo at 44.1 kHz."""
    total = np.zeros((0, 2), np.float32)
    for path in paths:
        x, rate = sf.read(path, dtype="float32", always_2d=True)
        x = np.repeat(x, 2, 1) if x.shape[1] == 1 else x[:, :2]
        x = x if rate == RATE else soxr.resample(x, rate, RATE).astype(np.float32)
        if len(x) > len(total):
            total = np.concatenate((total, np.zeros((len(x) - len(total), 2), np.float32)))
        total[:len(x)] += x
    return total


def main(argv: list[str]) -> int:
    given = _args(argv)
    keep = (given.get("json") or [None])[0]
    if given.get("finished") and given.get("voice"):
        old = given.get("original-voice")
        rows = finished(_audio(given["finished"]), _audio(given["voice"]), _audio(given["rest"]) if given.get("rest") else None,
                        _audio(old) if old else None, _audio(given["original-rest"]) if given.get("original-rest") else None,
                        json.loads(Path(given["places"][0]).read_text(encoding="utf-8")) if given.get("places") else None)
        seconds = True
    elif len(given[""]) == 2:
        from . import material

        m = material.load(given[""][0])
        rows, seconds = measure(json.loads(Path(given[""][1]).read_text(encoding="utf-8")), m), False
    else:
        print("python -m djai.lean.producer.voice_out SONG_FOLDER SCORE.json [--json OUT]\n"
              "python -m djai.lean.producer.voice_out --finished MIX --voice VOICE [--rest PART ...] [--original-voice V "
              "--original-rest PART ...] [--places P.json] [--json OUT]")
        return 2
    if keep:
        Path(keep).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(table(rows, seconds))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
