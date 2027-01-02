"""The singer as the remix's whole chain puts it out, line by line against the same line in the original (DJAI-716).

    python -m djai.lean.producer.voice_out SONG_FOLDER SCORE.json [--json OUT]        a remix of ours, from its score
    python -m djai.lean.producer.voice_out SONG_FOLDER SCORE.json --over A B          who covers the words in remix bars A to B
    python -m djai.lean.producer.voice_out --finished MIX --voice VOICE ...           a finished file, split into parts

The remix is played twice more as ``render_versions.stem`` gives it: the singer alone and everything else, both at the
finished mix's levels, so that what is read is what comes out of strips, sends, ducking, room and master. For every line
the singer sings in it:

``clear``     how well the words stand over the rest, 0 to 1, in the manner of the speech intelligibility index (ANSI
              S3.5): the voice over the rest in six octave bands from 250 Hz to 8 kHz, each band's -15 to +15 dB taken as
              0 to 1, weighted by how much that band tells of speech; the middle over the moments the voice sounds.
              Judged over a verse or chorus, not a line: its middle under 0.43 is a fault, under 0.50 a remark. A short
              place, or one where a chop plays, is no line of words. ``was``: the split voice over the split music in the song
``s_rise``    how much louder the s sounds are against the vowels than in the song, dB: over 5 a remark, over 7 a fault
``s_over``    the s sounds against the vowels as they are: over +1.5 dB a fault where the chain raised them (1 dB over the
             song's own or more); as sharp as the song itself is no fault
``echo``      the echo of earlier words under the line's first word, dB against that word
``breath``    a take that begins or ends inside a breath, and a breath of the song heard twice close together
``edge``      the voice starts or stops within 5 ms from or to silence: a cut word or breath
``phrase``    in a drop: does the take begin and end without cutting through singing

The limits of ``clear`` and of the s sounds are what five released remixes measured (their stretches' middle 0.43 to 0.63,
s sounds up to 7 dB over the song's and to +1.1 against the vowels), split by one splitter: limits, not laws.

``worst`` picks the three worst places and says whose hand mends each. A finished file with its split parts (a released
remix) has no score: ``clear``, ``s_rise`` and ``edge`` are read, echo, breaths and phrases are not. ``finished`` takes

    --finished MIX          the finished file
    --voice VOICE           its voice part, sample for sample with MIX
    --rest PART ...         its other parts (added up); left out: MIX less VOICE
    --original-voice V      the song's voice part ┐ for ``was`` and ``s_rise``: without them the lines are only set
    --original-rest P ...   the song's other parts┘ against nothing
    --places P.json         [[remix from s, to s, song from s, to s], ...]: which line of the song each line is; without
                            it every line is set against the middle line of the song
    --bpm B                 the file's tempo, for the 8 bars a line runs at most (left out: 125)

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
from .voice import hard_edges, sibilance, through_singing
from .voice_chain import S_OVER      # the chain that holds the s sounds: nothing that makes a track reads this file

RATE = voice.RATE
BANDS = (250, 500, 1000, 2000, 4000, 8000)
WEIGHT = (0.0617, 0.1671, 0.2373, 0.2648, 0.2142, 0.0549)          # ANSI S3.5, the octave-band method
SPAN_DB = 15.0                  # of voice over the rest, either way, from nothing heard to all heard
HOP = 441                       # 10 ms
UNCLEAR, DOUBTFUL = 0.43, 0.50  # the middle of a verse or chorus under these: a fault, a remark
S_RISE, S_RISE_NOTE = 7.0, 5.0  # dB the s sounds may rise over the song's
S_RAISED = 1.0                  # dB over the song's own from which a sharp s is the chain's and not the record's
PAUSE_S, MOST_BARS = 0.25, 8    # a line ends at such a pause, and at the latest after so many bars
SHORT_S = 1.0                   # shorter than this says nothing of the words
STRETCH_BARS = 16               # a file without a score: clarity is judged over this much singing at a time
ECHO_DB = -12.0                 # an echo nearer than this under a first word blurs it
FIRST_S = 0.25                  # a first word, for the echo
HAND = {"clear": "mix: the beat and music under the singer (duck, room, a thinner part)", "s_rise": "voice chain (de-esser, air)",
        "s_over": "voice chain (de-esser, air)",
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


def lines_of(singer: np.ndarray, bpm: float = 125.0) -> list[tuple[int, int]]:
    """The lines of a finished voice, as frames: parted at its pauses over ``PAUSE_S``, none longer than ``MOST_BARS``
    (a longer one is cut at its quietest moment in the last third of those bars)."""
    level = voice._blocks(singer.mean(axis=1), HOP)
    there = _sounding(singer)
    gap, most = int(PAUSE_S * RATE / HOP), int(MOST_BARS * 4 * 60.0 / bpm * RATE / HOP)
    runs: list[list[int]] = []
    for a, b in voice._runs(there):
        if runs and a - runs[-1][1] < gap:
            runs[-1][1] = b
        else:
            runs.append([a, b])
    out = []
    for a, b in runs:
        while b - a > most:
            low = a + most * 2 // 3
            cut = low + int(np.argmin(level[low:a + most]))
            out.append((a, cut))
            a = cut
        out.append((a, b))
    return [(a * HOP, min(b * HOP, len(singer))) for a, b in out if (b - a) * HOP > voice._s(0.15)]


def read(singer: np.ndarray, rest: np.ndarray, spans: list[tuple[int, int]]) -> list[dict]:
    """``{"from_s", "to_s", "clear", "s_over", "edge"}`` of every span of a voice over the rest of its mix."""
    level = voice._blocks(singer.mean(axis=1), HOP)
    loud = float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0
    edges = hard_edges(singer)
    out = []
    for a, b in spans:
        out.append({"from_s": round(a / RATE, 2), "to_s": round(b / RATE, 2), "clear": clarity(singer[a:b], rest[a:b], loud),
                    "s_over": None if (over := sibilance(singer[a:b], loud)) is None else round(over, 1),
                    "edge": sum(a - voice._s(0.05) <= e <= b + voice._s(0.05) for e in edges)})
    return out


def finished(mix: np.ndarray, singer: np.ndarray, rest: np.ndarray | None = None, old_voice: np.ndarray | None = None,
             old_rest: np.ndarray | None = None, places: list | None = None, bpm: float = 125.0) -> list[dict]:
    """The rows of a finished file that has no score (see the module's words). ``places``: seconds, as ``--places``."""
    n = min(len(mix), len(singer))
    singer = singer[:n]
    rest = mix[:n] - singer if rest is None else rest[:n]
    rows = read(singer, rest, lines_of(singer, bpm))
    old = []
    if old_voice is not None and old_rest is not None:
        old = read(old_voice[:len(old_rest)], old_rest[:len(old_voice)], lines_of(old_voice[:len(old_rest)], bpm))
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
    stretch, sung = 0, 0.0
    for row in rows:                                                    # a stretch of singing stands for a verse or chorus
        if sung > STRETCH_BARS * 4 * 60.0 / bpm:
            stretch, sung = stretch + 1, 0.0
        sung += row["to_s"] - row["from_s"]
        row |= {"section": f"stretch {stretch + 1}", "chopped": False, "seconds": row["to_s"] - row["from_s"]}
    return rows


# ------------------------------------------------------------------------------------------------ with a score
def _takes(score: dict) -> list[tuple[dict, dict]]:
    """``(track, play)`` of every take of the singer, in the order heard."""
    singer = render_versions.voices(score)
    found = [(t, p) for t in score["tracks"] if t["name"] in singer for p in t.get("play") or [] if "take" in p]
    return sorted(found, key=lambda pair: pair[1]["at"])


def _lines(song, takes: list, phrases: list) -> list[dict]:
    """The sung lines inside every take: remix bars, song bars and the take they are of."""
    x = voice._kept(song, "voice")[0]
    bar = 4 * 60.0 * RATE / song.bpm
    sung = [(int(round(song.at(a))), int(round(song.at(b)))) for a, b in phrases] if phrases else voice._kept(song, "voice")[1]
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


def measure(score: dict, material, full=None) -> list[dict]:
    """The rows of every sung line of the remix (see the module's words). ``full``: the whole mix of this very score as
    ``render`` gave it, where it is there already; the singer alone and the rest are still played from the score."""
    full = full or render(score, material)
    singer_mix = np.asarray(render_versions.stem(score, material, "voice", full).mix, np.float32)
    rest_mix = np.asarray(render_versions.stem(score, material, "instrumental", full).mix, np.float32)
    song, bpm = material.song, float(score["bpm"])
    rows = _lines(song, _takes(score), [tuple(p)[:2] for p in getattr(material, "phrases", None) or []])
    if not rows:
        return []
    echo = _echo(full, score, render_versions.voices(score), bpm)
    dry = np.sum([np.asarray(full.tracks[n], np.float32) for n in render_versions.voices(score) if n in full.tracks], axis=0)
    old = voice.read_part(song, "voice", 0, len(song.audio["mix"]))
    music = np.asarray(song.read("instrumental", 0, len(old)), np.float32)
    level = voice._blocks(singer_mix.mean(axis=1), HOP)
    loud = float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0
    edges = hard_edges(singer_mix)
    x, _, onsets = voice._kept(song, "voice")
    breaths, quiet = voice.breaths(x), voice.hush(x, voice.PAUSE_DB)
    sections = score.get("sections") or []
    drops = [(s["from"], s["to"]) for s in sections if s.get("kind") == "drop"]
    chops = [t for t in score["tracks"] if t["name"] in render_versions.voices(score) and str(t.get("sound", "")).startswith("chop.")]
    heard_breaths: list[tuple[int, float, float]] = []       # (which breath of the song, remix bar, its take's start)
    ends: dict = {}                      # of every take played: the start of its first line and the end of its last
    for row in rows:
        key = (row["track"], row["at"], tuple(row["take"]))
        first, last = ends.get(key, row["song"])
        ends[key] = [min(first, row["song"][0]), max(last, row["song"][1])]
    for row in rows:
        a, b = (full.at(v) for v in row["remix"])
        s, e = (int(round(song.at(v))) for v in row["song"])
        row["clear"] = clarity(singer_mix[a:b], rest_mix[a:b], loud)
        over = sibilance(singer_mix[a:b], loud)
        row["s_over"] = None if over is None else round(over, 1)
        row["seconds"] = round((b - a) / RATE, 2)
        row["section"] = next((s["name"] for s in sections if s["from"] <= row["remix"][0] < s["to"]), "?")
        row["chopped"] = any(p.get("from", 0) < row["remix"][1] and p.get("to", 0) > row["remix"][0] for t in chops for p in t.get("play") or [])
        row["was"] = clarity(old[s:e], music[s:e])
        now, then = over, sibilance(old[s:e])
        row["s_rise"] = None if now is None or then is None else round(now - then, 1)
        first = slice(a, min(a + voice._s(FIRST_S), b))
        words, back = (float(np.sqrt(np.mean(np.square(y[first])))) for y in (dry, echo)) if first.stop > first.start else (0.0, 0.0)
        row["echo"] = round(20 * float(np.log10(back / words + 1e-9)), 1) if words > 1e-4 else None
        row["edge"] = sum(a - voice._s(0.05) <= e_ <= b + voice._s(0.05) for e_ in edges)
        cut, twice = 0, 0
        lo, hi = (int(round(song.at(v))) for v in row["take"])
        first, last = ends[row["track"], row["at"], tuple(row["take"])]
        # a take has two ends: each is counted against the line that lies at it and no other
        mine = [edge for edge, here in ((lo, row["song"][0] == first), (hi, row["song"][1] == last)) if here]
        for k, (s0, s1) in enumerate(breaths):
            cut += sum(s0 + voice._s(0.02) < edge < s1 - voice._s(0.02) for edge in mine)
            if s - voice._s(0.6) <= s0 < e and lo <= s0 and s1 <= hi:
                at = row["remix"][0] + (s0 - s) / (4 * 60.0 * RATE / song.bpm)
                start = row["take"][0]           # a loop played again from the same place repeats its breath on purpose
                twice += any(k == other and start != theirs and 0.05 < abs(at - when) < 2 for other, when, theirs in heard_breaths)
                heard_breaths.append((k, at, start))
        row["breath"] = cut + twice
        in_drop = any(d0 <= row["remix"][0] < d1 for d0, d1 in drops)
        row["phrase"] = None
        if in_drop:
            # a start just before its own syllable is no cut through a word: the take comes in softly up to it
            soft = any(lo - voice._s(0.005) <= o <= lo + voice._s(voice.SOFT_S) for o in onsets)
            row["phrase"] = not any(through_singing(quiet, edge) for edge in mine if not (edge == lo and soft))
        for key in ("clear", "was"):
            row[key] = None if row[key] is None else round(row[key], 2)
    return mark_doubled(rows, bpm)


THIRDS = (250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000)


def _spectrum(x: np.ndarray, there: np.ndarray) -> np.ndarray:
    """Mean power of ``x`` in every third octave over the 10 ms marked ``there``."""
    size = 2048
    mono = np.pad(x.mean(axis=1), (size // 2, size))
    starts = [k * HOP for k in np.flatnonzero(there)]
    window = np.hanning(size)
    power = np.mean([np.abs(np.fft.rfft(mono[a:a + size] * window)) ** 2 for a in starts], axis=0) / size
    hz = np.fft.rfftfreq(size, 1 / RATE)
    return np.array([power[(hz >= f / 2 ** (1 / 6)) & (hz < f * 2 ** (1 / 6))].sum() for f in THIRDS])


def _index(voice_bands: np.ndarray, rest_bands: np.ndarray) -> tuple[float, np.ndarray]:
    """The index of one spectrum over another, and what each third octave loses of it."""
    octave = np.array([WEIGHT[int(np.argmin(np.abs(np.log2(np.array(BANDS) / f))))] for f in THIRDS])
    weight = octave / sum(octave)
    got = np.clip((10 * np.log10((voice_bands + 1e-12) / (rest_bands + 1e-12)) + SPAN_DB) / (2 * SPAN_DB), 0, 1)
    return float(got @ weight), (1 - got) * weight


def over_words(score: dict, material, a: float, b: float, full=None, n: int = 4) -> dict:
    """What lies over the words between remix bars ``a`` and ``b``: ``{"index", "band": (Hz of the third octave that loses
    most, voice dB over the rest there), "tracks": [(name, share of the rest's power in what is lost, index without it)]}``.
    Read on the tracks as the desk plays them (fader, duck, pan; not buses, returns or master), over the moments the
    singer sounds: it names who is in the way, its index is not the one of ``measure``."""
    full = full or render(score, material)
    singer = render_versions.voices(score)
    at = slice(full.at(a), full.at(b))
    parts = {name: np.asarray(x[at], np.float32) for name, x in full.tracks.items() if np.any(x[at])}
    voices = [x for name, x in parts.items() if name in singer]
    if not voices:
        return {"index": None, "band": None, "tracks": []}
    sung = np.sum(voices, axis=0)
    there = _sounding(sung)
    v = _spectrum(sung, there)
    rest = {name: _spectrum(x, there) for name, x in parts.items() if name not in singer}
    total = sum(rest.values(), np.zeros(len(THIRDS)))
    index, lost = _index(v, total)
    share = {name: float(lost @ (bands / (total + 1e-12))) / max(float(lost.sum()), 1e-12) for name, bands in rest.items()}
    worst_band = int(np.argmax(lost))
    top = sorted(share, key=share.get, reverse=True)[:n]
    return {"index": round(index, 2), "band": (THIRDS[worst_band], round(float(10 * np.log10((v[worst_band] + 1e-12) / (total[worst_band] + 1e-12))), 1)),
            "tracks": [(name, round(share[name], 2), round(_index(v, total - rest[name])[0], 2)) for name in top]}


TWICE_S, TWICE_HAND = 0.1, "who wrote the takes (two of him at once)"


def mark_doubled(rows: list[dict], bpm: float = 125.0) -> list[dict]:
    """``row["doubled"]``: another take of the singer sounds over this line for more than ``TWICE_S`` saying something else
    (other song bars). The same words laid together are a double, not this."""
    def at(row: dict, bar: float) -> float:             # the song bar heard at a remix bar of this line
        (a, b), (x, y) = row["remix"], row["song"]
        return x + (bar - a) * (y - x) / max(b - a, 1e-9)

    for row in rows:
        row["doubled"] = False
    for k, one in enumerate(rows):
        for two in rows[k + 1:]:
            lo, hi = max(one["remix"][0], two["remix"][0]), min(one["remix"][1], two["remix"][1])
            if (hi - lo) * 240.0 / bpm > TWICE_S and (one["track"], one["at"]) != (two["track"], two["at"]) \
                    and abs(at(one, (lo + hi) / 2) - at(two, (lo + hi) / 2)) > 1 / 16:
                one["doubled"] = two["doubled"] = True
    return rows


def faults_of(row: dict) -> list[tuple[float, str, str]]:
    """``(how bad, what, in words)`` of one line's row; 1 or more is a fault, under 1 a remark."""
    out = []
    rise, over = row.get("s_rise"), row.get("s_over")
    if rise is not None and rise > S_RISE_NOTE:
        out.append((1 + (rise - S_RISE) / 3 if rise > S_RISE else 0.5, "s_rise", f"s sounds up {rise:+.1f} dB against the song"))
    if over is not None and over > S_OVER and (rise is None or rise > S_RAISED):      # sharp in the song itself: no fault
        out.append((1 + (over - S_OVER) / 3, "s_over", f"s sounds {over:+.1f} dB over the vowels"))
    if row.get("echo") is not None and row["echo"] > ECHO_DB:
        out.append((1 + (row["echo"] - ECHO_DB) / 6, "echo", f"echo {row['echo']:+.0f} dB under the first word"))
    if row.get("breath"):
        out.append((1.5 * row["breath"], "breath", "a breath cut or heard twice"))
    if row.get("edge"):
        out.append((1.5, "edge", f"the voice starts or stops dead {row['edge']} time(s)"))
    if row.get("phrase") is False:
        out.append((1.5, "phrase", "the take in the drop is cut through singing"))
    if row.get("doubled"):              # one singer's s read against another's words: not the chain's doing
        out = [(bad, what, said + " (two takes of him play at once here)" if what in ("s_rise", "s_over") else said)
               for bad, what, said in out]
    return out


def unclear(rows: list[dict]) -> list[tuple[float, str, str, dict]]:
    """``(how bad, "clear", in words, the section's weakest line)`` of every section whose words sit too low."""
    out = []
    for name in dict.fromkeys(r.get("section") for r in rows):
        mine = [r for r in rows if r.get("section") == name and r.get("clear") is not None and not r.get("chopped")
                and r.get("seconds", SHORT_S) >= SHORT_S]
        if not mine:
            continue
        middle = float(np.median([r["clear"] for r in mine]))
        if middle < DOUBTFUL:
            bad = 1 + (UNCLEAR - middle) / 0.1 if middle < UNCLEAR else 0.5
            weakest = min(mine, key=lambda r: r["clear"])
            out.append((bad, "clear", f"words of {name} {middle:.2f} over the rest in the middle (weakest line {weakest['clear']:.2f})", weakest))
    return out


def _found(rows: list[dict]) -> list[tuple[float, str, str, dict]]:
    return sorted([(bad, what, said, row) for row in rows for bad, what, said in faults_of(row)] + unclear(rows), key=lambda f: -f[0])


def worst(rows: list[dict], n: int = 3) -> list[dict]:
    """The ``n`` worst places: ``{"remix", "song", "what", "said", "hand", "fault"}``, one place for one kind."""
    out, seen = [], set()
    for bad, what, said, row in _found(rows):
        if (what, round(row["remix"][0])) in seen:
            continue
        seen.add((what, round(row["remix"][0])))
        hand = TWICE_HAND if row.get("doubled") and what in ("s_rise", "s_over", "clear") else HAND[what]
        out.append({"remix": row["remix"], "song": row.get("song"), "what": what, "said": said, "hand": hand, "fault": bad >= 1})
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

    found = _found(rows)
    kinds = [what for what in HAND if not seconds or what in ("clear", "s_rise", "s_over", "edge")]
    count = ", ".join(f"{what} {sum(f[1] == what and f[0] >= 1 for f in found)}+{sum(f[1] == what and f[0] < 1 for f in found)}"
                      for what in kinds)
    out = [f"{len(rows)} lines. Words over the rest (0 to 1), middle: {middle('clear')} (the song {middle('was')}). s sounds against "
           f"the song, middle: {middle('s_rise')} dB.", f"Faults+remarks: {count}."
           + (" Echo, breaths and loops are not read without a score." if seconds else "")]
    for k, w in enumerate(worst(rows), 1):
        where = f"second {w['remix'][0]:g} to {w['remix'][1]:g}" if seconds else \
            f"remix bar {w['remix'][0]:g} to {w['remix'][1]:g} (song bar {w['song'][0]:g})"
        out.append(f"{k}. {'FAULT' if w['fault'] else 'remark'}, {where}: {w['said']}. Mends: {w['hand']}.")
    return "\n".join(out)


def _args(argv: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"": []}
    key = ""
    for word in argv:
        if word.startswith("--"):
            key = word[2:]
            out[key] = []
        else:
            out[key if key and (key in ("rest", "original-rest") or len(out[key]) < (2 if key == "over" else 1)) else ""].append(word)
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
                        json.loads(Path(given["places"][0]).read_text(encoding="utf-8")) if given.get("places") else None,
                        float((given.get("bpm") or [125])[0]))
        seconds = True
    elif len(given[""]) == 2:
        from . import material

        m = material.load(given[""][0])
        if given.get("over"):
            a, b = (float(v) for v in given["over"])
            print(json.dumps(over_words(json.loads(Path(given[""][1]).read_text(encoding="utf-8")), m, a, b)))
            return 0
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
