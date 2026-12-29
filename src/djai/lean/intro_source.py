"""The song's own audio at every place of an intro, so a finding can be read there too (DJAI-655, 657).

A finished intro plays bars of its song: the loop's bars and, at its end, the song's own beats from before the entry.
``taken`` cuts those bars out of the untouched song, each with ``MARGIN_S`` of what surrounds it there. No join, added
beat, shift or repair of the build is in them. ``own`` then tells what the song does itself from what the build did: a
finding is the song's own only when the same reading at the same spot of the song explains it, that is when what the
edit adds to it stays inside the check's own limit.

Limits: bars of a remade song (one tempo) are the remade ones; an intro bar made of a beat alone has no source, and
nothing found there is the song's own; a stretch with a borrowed beat is compared without that beat.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.signal import butter, sosfilt

from . import ear_audit, file_check
from .groove_types import BEATS, PLAN_AFTER_BARS, Edit, Groove, Song

MARGIN_S = 0.5              # context for the click readings: they compare a spot with the 10 ms to 0.5 s around it
AFTER_BARS = PLAN_AFTER_BARS    # song from the entry kept behind the intro's bars
SPOT_S = 0.005              # how far from the finding's own instant the same thing is looked for in the song
SAME_SHARE = file_check.SOURCE_SHARE        # a stop is the same stop when the song's lasts at least this share of it


@dataclass
class Taken:
    """``rows``: ``(first intro beat, beats, song frame or None)`` in order, the last one the song from the entry.
    ``audio``: their excerpts one after another, mono, each with the margin on both sides."""

    audio: np.ndarray
    rows: list
    bpm: float
    rate: int

    @property
    def beat(self) -> float:
        return 60.0 / self.bpm * self.rate

    @property
    def margin(self) -> int:
        return int(MARGIN_S * self.rate)

    def edges(self, row: int) -> tuple[int, int]:
        """The row's first and last frame in the intro, counted from its beat 1."""
        first, beats, _ = self.rows[row]
        return int(round(first * self.beat)), int(round((first + beats) * self.beat))

    def excerpt(self, row: int) -> np.ndarray:
        """The row's audio with its margins."""
        start = sum(b - a + 2 * self.margin for a, b in map(self.edges, range(row)))
        a, b = self.edges(row)
        return self.audio[start:start + b - a + 2 * self.margin]

    def row_at(self, frame: int) -> int:
        found = [k for k in range(len(self.rows)) if self.edges(k)[0] <= frame]
        return found[-1] if found else 0

    def around(self, frame: int, before: int, after: int) -> np.ndarray:
        """The song around the place that plays at intro frame ``frame``; at most the margin each side of its row."""
        row = self.row_at(frame)
        at = frame - self.edges(row)[0] + self.margin
        return self.excerpt(row)[max(at - before, 0):at + after]

    def track(self) -> np.ndarray:
        """The rows without their margins: as long as the intro and the song behind it. The joins are cuts."""
        return np.concatenate([self.excerpt(k)[self.margin:self.margin + b - a]
                               for k, (a, b) in ((k, self.edges(k)) for k in range(len(self.rows)))])

    def song_place(self, frame: int) -> int | None:
        """The song's frame that plays at intro frame ``frame``."""
        row = self.row_at(frame)
        start = self.rows[row][2]
        return None if start is None else start + frame - self.edges(row)[0]


def _rows(song: Song, groove: Groove, lead_beats: int) -> list:
    line, beats = song.at(groove.entry_bar), groove.n_bars * BEATS
    rows = []
    for w, length, source in groove.report.get("segments") or []:
        first = line - int(round(length * song.bar)) if source == "lead" else song.at(w)
        for i in range(int(length)):
            rows.append((sum(r[1] for r in rows), BEATS, first + int(round(i * song.bar))))
    if sum(r[1] for r in rows) != beats:                    # a beat of its own, or a plan that says less than the intro
        rows = [(k * BEATS, BEATS, None) for k in range(groove.n_bars)]
    if lead_beats:                                          # finishing laid the song's own last beats over the loop
        keep = beats - lead_beats
        rows = [(a, min(n, keep - a), s) for a, n, s in rows if a < keep]
        rows.append((keep, lead_beats, line - int(round(lead_beats * song.bar / BEATS))))
    return [*rows, (beats, AFTER_BARS * BEATS, line)]


def taken(song: Song, groove: Groove, lead_beats: int = 0, laid: np.ndarray | None = None) -> Taken:
    """``song``: untouched, on the clock ``groove`` was made on. ``laid``: the intro before finishing; of the song with
    and without its voice, the one it is nearer to is taken."""
    found = Taken(np.zeros(0, np.float32), _rows(song, groove, int(lead_beats)), song.bpm, song.rate)

    def cut(whole: np.ndarray, rows) -> np.ndarray:
        out = []
        for k in rows:
            a, b = found.edges(k)
            size, start = b - a + 2 * found.margin, found.rows[k][2]
            piece = np.zeros(size, np.float32)
            if start is not None:
                at = start - found.margin
                part = whole[max(at, 0):max(at + size, 0)].mean(axis=1)
                piece[max(-at, 0):max(-at, 0) + len(part)] = part
            out.append(piece)
        return np.concatenate(out)

    mix = song.mix
    made = {"mix": replace(found, audio=cut(mix, range(len(found.rows))))}
    plan = laid if laid is not None else groove.audio
    if groove.source != "mix" and plan is not None:
        made["parts"] = replace(found, audio=np.concatenate([
            cut(song.instrumental, range(len(found.rows) - 1)), cut(mix, [len(found.rows) - 1])]))
        mono = plan.mean(axis=1) if plan.ndim == 2 else plan

        def near(one: Taken) -> float:
            x = one.track()[:len(mono)]
            return float(x @ mono[:len(x)] / (np.linalg.norm(x) * np.linalg.norm(mono) + 1e-9))

        return max(made.values(), key=near)
    return made["mix"]


def of_plan(want: np.ndarray, bpm: float, rate: int, intro_bars: int) -> Taken:
    """The plan in place of the song, for a build whose song was not kept: then the plan's own faults go unseen."""
    margin = int(MARGIN_S * rate)
    rows = [(k * BEATS, BEATS, 0) for k in range(intro_bars)]
    behind = int((len(want) / rate * bpm / 60 + 0.01) - intro_bars * BEATS)
    rows += [(intro_bars * BEATS, behind, 0)] if behind > 0 else []
    found = Taken(np.zeros(0, np.float32), rows, bpm, rate)
    padded = np.pad(want, (margin, 2 * margin))
    return replace(found, audio=np.concatenate(
        [padded[a:b + 2 * margin] for a, b in map(found.edges, range(len(rows)))]).astype(np.float32))


# --------------------------------------------------------------------------- the same reading in the song
def bar_levels(mono: np.ndarray, rate: int, beat: float, bars: int) -> np.ndarray:
    """dB of the first ``bars`` bars against their median, as ``file_check``'s steadiness reads them (over 30 Hz)."""
    body = sosfilt(butter(2, 30, "highpass", fs=rate, output="sos"), mono)
    levels = np.array([10 * np.log10(np.mean(np.square(body[int(k * BEATS * beat):int((k + 1) * BEATS * beat)])) + 1e-12)
                       for k in range(bars)])
    return levels - np.median(levels)


def _hole(track: np.ndarray, geo: ear_audit.Geometry, rate: int, a_s: float, b_s: float) -> dict | None:
    hole = ear_audit._gap(track, rate, geo, (a_s - 0.01, b_s + 0.01))
    return hole if hole and hole["hit"] else None


def late_beat(finding: dict, bpm: float) -> int:
    """The intro beat (from 0) an ``off_beat`` finding is about: its place is the late attack's, not the beat's."""
    return max(int((finding["at_s"] - finding.get("value", 0) / 1000 + ear_audit.PRE_MS / 1000) * bpm / 60), 0)


def _attack_there(got: np.ndarray, track: np.ndarray, rate: int, geo: ear_audit.Geometry, beat: int, at_s: float,
                  plan: np.ndarray | None = None) -> bool:
    """Does the song itself have the attack that is heard late or early, at that very instant and as sharp as in the file. A
    song's own stroke between two beats is then not a beat of ours that came late, whatever plays on the beat. The same
    holds for a beat the build laid (``plan`` less the song), but only while that beat keeps its own place there: where
    the song's note is missing in one bar, the laid hit on the line is no early beat; a laid hit that moved is ours."""
    size = min(len(got), len(track))
    x, y = got[:size].astype(np.float64), track[:size].astype(np.float64)
    gain = float(x @ y) / (float(y @ y) + 1e-12)                # of the song in the file; a laid beat hardly moves it
    file, song = (ear_audit._rises(part, rate, geo) for part in (x, max(gain, 0.0) * y))
    if beat >= min(len(file), len(song)):
        return False
    at, near = int((at_s - beat * geo.beat_s) * 1000) + ear_audit.PRE_MS, int(2 * SPOT_S * 1000)
    span = slice(max(at - near, 0), at + near)
    heard = file[beat][span].max(initial=0.0)
    if heard <= 0:
        return False
    if song[beat][span].max(initial=0.0) >= SAME_SHARE * heard:
        return True
    if plan is None or len(plan) < size:
        return False
    laid = ear_audit._rises(max(gain, 0.0) * (plan[:size].astype(np.float64) - track[:size]), rate, geo)
    if beat >= len(laid) or laid[beat][span].max(initial=0.0) < SAME_SHARE * heard:
        return False
    # its own place: at that instant of the same beat the laid beat hits in at least half of the other bars too
    hit = span.start + int(laid[beat][span].argmax())
    close = slice(max(hit - int(1000 * SPOT_S), 0), hit + int(1000 * SPOT_S) + 1)
    others = [row[close].max() for k, row in enumerate(laid) if k % BEATS == beat % BEATS and k != beat]
    # half as strong will do: a laid beat plays some hits softer than others on purpose, its places stay
    return bool(others) and np.mean(np.array(others) >= 0.5 * laid[beat][hit]) >= 0.5


def _spike(x: np.ndarray, rate: int, at: int) -> float:
    near = int(SPOT_S * rate)
    scores = file_check.spike_scores(x.astype(np.float64), rate)
    return float(scores[max(at - near, 0):at + near].max(initial=0.0))


def _line_break(own: Taken, line: int) -> float:
    """The sharpest break the song itself has at that bar line: where the bar after it begins, or the one before ends."""
    row, reads = own.row_at(line), []
    for k in {row, max(row - 1, 0)}:
        at = line - own.edges(k)[0] + own.margin
        reads.append(file_check.bar_line_spike(own.excerpt(k).astype(np.float64), own.rate, at) or 0.0)
    return max(reads)


def read(finding: dict, got: np.ndarray, own: Taken, intro_bars: int, plan: np.ndarray | None = None) -> dict | None:
    """``{"file", "song", "unit", "own"}``: the finding's reading in the finished file, the same reading at the same
    spot of the song, and whether the song explains it. ``got``: the file from its beat 1, mono; ``finding``: with
    ``at_s`` (from beat 1) and what its check measured; ``plan``: ``Edit.plan``. None: this kind cannot be read in the song."""
    kind, at_s, rate = finding["check"], finding.get("at_s"), own.rate
    geo = ear_audit.Geometry(own.bpm, intro_bars, 0.0)
    end = int(round(intro_bars * BEATS * own.beat))
    if at_s is None:
        return None
    frame = int(round(at_s * rate))
    source = own.rows[own.row_at(frame)][2]
    track = own.track()

    def told(file: float, song: float | None, unit: str, same: bool) -> dict:
        return {"file": round(float(file), 1), "song": None if song is None else round(float(song), 1), "unit": unit,
                "own": bool(same and source is not None)}

    if kind == "intro_steady":
        bars, limit = min(6, max(1, intro_bars - 1)), file_check.STEADY_LIMIT_DB
        mine, theirs = (bar_levels(x, rate, own.beat, bars) for x in (got, track))
        added = np.where(np.abs(mine) > limit, (mine - theirs) * np.sign(mine), -np.inf)     # a bar brought nearer is no fault
        k = int(added.argmax()) if np.isfinite(added.max()) else min(int(at_s * own.bpm / 60 / BEATS + 0.02), bars - 1)
        source = own.rows[own.row_at(int(round(k * BEATS * own.beat)))][2]
        return {**told(mine[k], theirs[k], "dB against the usual bar", added.max() <= limit), "bar": k + 1}
    if finding.get("end_s") is not None:                        # a hole
        mine, theirs = finding["end_s"] - at_s, _hole(track, geo, rate, at_s, finding["end_s"])
        length = 0.0 if theirs is None else theirs["end_s"] - theirs["at_s"]
        return told(1000 * mine, 1000 * length, "ms of silence", length >= SAME_SHARE * mine)
    if kind == "off_beat":
        beat_s, k = 60.0 / own.bpm, late_beat(finding, own.bpm)
        near = (k * beat_s - 0.001, k * beat_s + 0.001)
        mine, theirs = (ear_audit._timing(x[:end], rate, geo, near) for x in (got, track))
        if mine is None:
            return told(finding.get("value", 0), None, "ms off the other bars", False)
        same = theirs is not None and abs(mine["value"] - theirs["value"]) <= ear_audit.OFFBEAT_MS
        return told(mine["value"], None if theirs is None else theirs["value"], "ms off the other bars",
                    same or _attack_there(got[:end], track[:end], rate, geo, k, at_s, plan))
    if kind == "beat_one":                                      # the file's first sound comes late: is the song as soft there
        n = int((finding.get("value") or 0.0) / 1000 * rate)
        if n < rate // 100 or "near silence" not in finding["what"]:
            return None

        def soft(x: np.ndarray) -> float:
            whole = float(np.mean(np.square(x[:end], dtype=np.float64)))
            return float(10 * np.log10((np.mean(np.square(x[:n], dtype=np.float64)) + 1e-12) / (whole + 1e-12)))

        mine, theirs = soft(got), soft(track)
        # its own while the edit took under half the power (3 dB) off that start
        return told(mine, theirs, "dB, the first moment against the whole intro", theirs - mine <= 3.0)
    if kind == "intro_gaps":
        beat = int(at_s * own.bpm / 60 + 0.02)
        a, b = int(round(beat * own.beat)), int(round((beat + 1) * own.beat))

        def under(x: np.ndarray) -> float:
            same = [10 * np.log10(np.mean(np.square(x[int(round(k * own.beat)):int(round((k + 1) * own.beat))])) + 1e-12)
                    for k in range(beat % BEATS, (intro_bars - 1) * BEATS, BEATS)]
            return float(10 * np.log10(np.mean(np.square(x[a:b])) + 1e-12) - np.median(same))

        mine, theirs = under(got), under(track)
        # its own only where the edit took under half the beat's power (3 dB) more away than the song itself does
        return told(mine, theirs, "dB, this beat against the same beat of other bars",
                    theirs <= -3.0 and theirs - mine <= 3.0)
    if kind in ("click", "clicks", "loop_seam"):
        if finding.get("seam"):
            mine = file_check.bar_line_spike(got.astype(np.float64), rate, frame) or 0.0
            theirs = _line_break(own, frame)
        else:
            m = own.margin
            a = max(frame - m, 0)
            mine = _spike(got[a:frame + m], rate, frame - a)
            piece = own.around(frame, m, m)
            row = own.row_at(frame)
            theirs = _spike(piece, rate, min(m, frame - own.edges(row)[0] + m))
        return told(mine, theirs, "times as sharp as its surroundings", mine > 0 and theirs >= SAME_SHARE * mine)
    return None


# --------------------------------------------------------------------------- what the intro is made of, for others
def parts(groove: Groove, laid: Groove, rate: int) -> list[list[str]]:
    """The parts that sound in each intro bar: ``mix`` (the song's own sound) or its ``drums``, ``bass`` and ``melody``,
    and ``beat`` where one was laid under it."""
    bar, out = len(laid.audio) / laid.n_bars, []
    names = {"drums": "drums", "bass": "bass", "other": "melody", "beat": "beat", "kick": "beat"}
    if groove.source == "mix" or "rest" in groove.layers:
        names = {"beat": "beat", "kick": "beat"}
    for k in range(laid.n_bars):
        piece = slice(int(round(k * bar)), int(round((k + 1) * bar)))
        sounds = [part for name, part in names.items() if name in laid.layers
                  and np.sqrt(np.mean(np.square(laid.layers[name][piece], dtype=np.float64))) > 1e-3]      # -60 dB
        own = [] if "drums" in names or groove.source == "beat" else ["mix"]
        out.append(list(dict.fromkeys([*own, *sounds])))
    return out


def intro_bars(state: dict) -> list[tuple[int, int | None, tuple[str, ...]]]:
    """``(intro bar, song bar it is taken from, parts)`` for every intro bar of a kept build (``intro_state.load``).
    Both bars count from 1; the song bar is None where the intro bar is a made beat only. ``parts`` as in ``parts``.
    Where finishing laid the song's last beats over the last bar, its song bar is the one before the entry when that is
    the whole bar, else still the loop's. Raises ``KeyError`` for a build kept without it."""
    return [(k + 1, None if bar is None else int(bar) + 1, tuple(what)) for k, (bar, what) in enumerate(state["intro_bars"])]


def bars_of(song: Song, found: Taken, what: list[list[str]]) -> list:
    """``[[song bar from 0 or None, parts], ...]`` as ``kept.json`` holds it."""
    out = []
    for k, names in enumerate(what):
        start = found.rows[found.row_at(int(round(k * BEATS * found.beat)))][2]
        out.append([None if start is None else int(round((start - song.beat0) / song.bar)), names])
    return out


def steps(edit: Edit, laid: Groove, found: Taken, bars: list) -> dict:
    """What the build did, by intro bar (from 1) and for the whole intro (``"all"``), as short lines for ``--explain``.
    ``bars``: of ``bars_of``."""
    rep, out = edit.report, {}

    def add(bar, line: str) -> None:
        out.setdefault(str(bar), []).append(line)

    first = [r[2] for r in found.rows]
    for k in range(1, len(first) - 1):
        a, b = found.edges(k - 1)
        if None not in (first[k], first[k - 1]) and abs(first[k] - first[k - 1] - (b - a)) > 1:
            add(found.rows[k][0] // BEATS + 1, "a join at the start of this bar" if found.rows[k][0] % BEATS == 0 else
                f"the song's own last beats start at beat {found.rows[k][0] % BEATS + 1}")
    for bar, db in (rep.get("bars_raised_db") or {}).items():
        add(bar.split()[1], f"level turned by {db:+.1f} dB")
    for bar, seconds in rep.get("holes_filled") or []:
        add(bar, f"a hole of {seconds} s filled")
    if rep.get("first_beat_from"):
        add(1, f"beat 1 borrowed from bar {rep['first_beat_from'][0]}")
    needs = laid.report.get("needs_beat_bars") or []
    for run in (laid.report.get("beat_under") or {}).get("runs", []):
        a, b = run["bars"]
        for k in needs:
            bar = bars[k][0]
            if bar is not None and a <= bar <= b:
                add(k + 1, f"a beat laid under it ({'the song' + chr(39) + 's own drums' if run.get('source') == 'own' else 'made'}"
                           f"), moved {run.get('shift_ms') or 0:+.0f} ms")
    added = rep.get("added") or {}
    if added:
        add(edit.intro_bars, "last bar: " + str(rep.get("ending")))
    level = rep.get("level") or {}
    add("all", f"level {level.get('intro_gain_db', 0.0) + rep.get('level_nudge_db', 0.0):+.1f} dB, "
               f"bass shelf {level.get('bass_shelf_db', 0.0):+.1f} dB")
    for name, text in (("intro_hits_tamed_db", "hits held down by {} dB"), ("repairs_dropped", "repairs not kept: {}"),
                       ("intro_level_repair", "level raised after publishing: {}"),
                       ("intro_bass_repair", "bass repair: {}")):
        if rep.get(name):
            add("all", text.format(rep[name]))
    return out
