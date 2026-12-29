"""A finished groove file (``groove_types.Edit``) as a deck of the mixer (``mix.Deck``).

The mixer was written for the older intro engine. This is the one place that says how the new files look to it:

* bar lines are arithmetic (one exact tempo), bar 0 is the intro's beat 1 and bar ``INTRO_BARS`` is verse 1;
* the voice, bass and drums are the song's own stems on the file's timeline, at the level the file plays the song at
  (``song_gain``). The intro holds no voice except the pickup before verse 1, so the mixer never reads one there;
* the song hands over at the end of its second chorus after the entry (``exit_bar``), on a phrase line.

Nothing is rendered and no audio of the file is changed.

Limits: the stems do not carry the file's limiter or its repairs, so what they say of the file is close, not exact
(``song_gain`` refuses a file whose song part is not the song). The chorus comes from ``song_map``: lyrics and
transcription are estimates, and the reason in ``info["exit"]`` says what the exit rests on.
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import edge_words, scratch, song_repair, tempo_grid
from .ears.stemcheck import hits_of, measure
from .groove_finish import voice_attack
from .groove_types import BEATS, Edit, Groove, Song
from .mix.deck import ENTRY_BASS_BARS, EXIT_STEM_BARS, INTRO_BARS, Deck

PHRASE_BARS = 4          # a song hands over a whole number of these after verse 1
SNAP_BARS = 1            # a chorus end this close to such a line is on it (the map may be one bar off)
CHORUS_GAP_BARS = 2      # a bar without words inside a chorus does not make it two
MIN_BODY_BARS = 16       # verse 1 and a chorus: a hand-over before this many bars of song is not taken
NO_CHORUS_BARS = 64      # no usable chorus: this many bars of song, or all full phrases of a shorter one
SAVED_FORMAT = 6         # raised when a saved deck of an older shape must be built again
SURE = ("high", "medium")    # ``song_map`` levels of a section name that may drive a transition
SCRATCH_WORD_BARS = 8    # the word to scratch is taken from the voice of this many bars after the entry: the song's first lines
SAME_SONG = 0.9          # least correlation of the file's song part with the song


def song_gain(edit: Edit, song: Song, entry_bar: int) -> float:
    """The gain the file plays the song at: least squares over its song part. Raises when that part is not the song."""
    ours = np.asarray(edit.audio[edit.entry:], np.float32).mean(axis=1).astype(np.float64)
    theirs = song.mix[song.at(entry_bar):].mean(axis=1).astype(np.float64)
    n = min(len(ours), len(theirs))
    ours, theirs = ours[:n], theirs[:n]
    cross, power = float(ours @ theirs), float(theirs @ theirs)
    likeness = cross / np.sqrt(power * float(ours @ ours) + 1e-20)
    if n < song.bar or likeness < SAME_SONG:
        raise ValueError(f"the file after its intro is not the song from bar {entry_bar} (likeness {likeness:.2f})")
    return cross / power


def exit_bar(song_map: dict | None, entry_bar: int, bars: int) -> tuple[int, str]:
    """``(song bar the song hands over at, why)``: the end of the second chorus heard after the entry, else of the last one,
    else ``NO_CHORUS_BARS``. A chorus the song enters in counts when at least half of it is heard. Choruses
    less than ``CHORUS_GAP_BARS`` apart are one. ``bars``: full bars of the song."""
    runs: list[list[int]] = []
    for part in (song_map or {}).get("sections") or []:
        start, end = int(part["start_bar"]), min(int(part["end_bar"]), bars)
        if part["label"] != "chorus" or end <= start or 2 * (end - entry_bar) < end - start:
            continue
        if runs and start - runs[-1][1] < CHORUS_GAP_BARS:
            runs[-1][1] = max(end, runs[-1][1])
        else:
            runs.append([start, end])
    usable = [(k, end) for k, (_, end) in enumerate(runs, 1) if end - entry_bar >= MIN_BODY_BARS]
    last_line = entry_bar + (bars - entry_bar) // PHRASE_BARS * PHRASE_BARS
    if not usable:
        return min(entry_bar + NO_CHORUS_BARS, last_line), "no chorus found: a fixed number of bars"
    number, end = next(((k, e) for k, e in usable if k >= 2), usable[-1])
    line = entry_bar + round((end - entry_bar) / PHRASE_BARS) * PHRASE_BARS
    why = f"end of chorus {number} after the entry"
    if line != end and abs(line - end) <= SNAP_BARS:
        return min(line, last_line), why + ", moved one bar to the phrase line"
    return end, why if line == end else why + ", off the phrase lines"


def before_change(grid: tempo_grid.TempoGrid, entry_bar: int, last: int) -> int:
    """The last phrase line a full bar before the song's tempo changes, for its way out: the next song meets one tempo. ``last`` where the change
    comes before the first phrase is over."""
    change = next((a.bar for a in grid.anchors[1:] if a.bar > entry_bar), None)
    if change is None or change > last:
        return last
    line = entry_bar + (change - 1 - entry_bar) // PHRASE_BARS * PHRASE_BARS
    return line if line > entry_bar else last


def grid_of(deck: Deck) -> tempo_grid.TempoGrid:
    """Where the bars of a deck lie, from its first sample; an older deck has one tempo."""
    said = deck.info.get("tempo_grid")
    return tempo_grid.from_dict(said) if said else tempo_grid.TempoGrid((tempo_grid.Anchor(0, 0.0, float(deck.bpm)),))


def scratch_word(song: Song, entry_bar: int) -> tuple[dict | None, str]:
    """``({"start", "voice"}, why)``: the clean word of the song's first lines for ``Deck.scratch_word``, at the song's own level
    (the mixer sets the scratch's), or None and why there is none. The stems of the same bars must pass the scratch's gates."""
    a, b = song.at(entry_bar), song.at(min(song.bars, entry_bar + SCRATCH_WORD_BARS))
    stem = {k: np.asarray(v[a:b], np.float32) for k, v in song.stems.items()}
    mono = {k: v.mean(axis=1) for k, v in stem.items()}
    numbers = measure(sum(mono.values()), mono["drums"], mono["vocals"], mono["bass"] + mono["other"], song.rate)
    choice = scratch.choose_sample(stem["vocals"], "word", numbers, song.rate, drum_hits_s=hits_of(mono["drums"], song.rate) / song.rate)
    if not choice.ok:
        return None, choice.reason
    return {"start": choice.sample.attack, "voice": np.asarray(choice.sample.audio, np.float32)}, choice.reason


def known(song: Song, entry_bar: int, out: int) -> dict:
    """What the build knows of the song that the transition chooser would otherwise have to measure: is every bar line exact,
    does the song leave on a chorus, does it open on one. None: the map does not say, or not surely enough (``SURE``)."""
    sections = (song.report.get("song_map") or {}).get("sections") or []

    def is_chorus(bar: int) -> bool | None:
        part = next((s for s in sections if s["start_bar"] <= bar < s["end_bar"] and s.get("level") in SURE), None)
        return None if part is None else part["label"] == "chorus"
    # ``exit_bar`` may have moved the hand-over past the chorus end by ``SNAP_BARS``: that still leaves on the chorus
    ends = [is_chorus(out - 1 - k) for k in range(SNAP_BARS + 1)]
    leaves = True if True in ends else ends[0]
    return {"grid_exact": song.report.get("exact") is True, "exit_on_chorus": leaves, "opens_on_chorus": is_chorus(entry_bar)}


def _span(stem: np.ndarray, start: int, frames: int) -> np.ndarray:
    """``frames`` of ``stem`` from ``start``, silent where the stem has nothing."""
    out = np.zeros((frames, 2), np.float32)
    a, b = max(start, 0), min(start + frames, len(stem))
    if b > a:
        out[a - start:b - start] = stem[a:b]
    return out


def intro_melody(edit: Edit, laid: Groove) -> np.ndarray | None:
    """The intro's melody as it sounds in the finished file, so that the mixer can lower it under a song of another key. The
    finish changed the level and may have replaced the last beats: every beat of the file is compared with the intro as it was
    laid, and where the two are not the same music the melody is silent (nothing may be taken out that is not in there)."""
    melody = laid.layers.get("other")
    if melody is None or not np.any(melody):
        return None
    intro = np.asarray(edit.audio[edit.beat0:edit.entry], np.float32)
    frames = min(len(intro), len(laid.audio), len(melody))
    edges = np.linspace(0, frames, edit.intro_bars * BEATS + 1).round().astype(int)
    gains = []
    for a, b in zip(edges, edges[1:]):
        x, y = intro[a:b].astype(np.float64), np.asarray(laid.audio[a:b], np.float64)
        both, own = float((x * y).sum()), float((y * y).sum())
        like = both / max(np.sqrt(float((x * x).sum()) * own), 1e-12)
        gains.append(both / own if like >= SAME_SONG else 0.0)
    if not any(gains):
        return None
    curve = np.interp(np.arange(frames), (edges[:-1] + edges[1:]) / 2, gains).astype(np.float32)
    for k, gain in enumerate(gains):
        if not gain:
            curve[edges[k]:edges[k + 1]] = 0.0
    out = np.zeros_like(intro)
    out[:frames] = np.asarray(melody[:frames], np.float32) * curve[:, None]
    return out


def deck_of(name: str, song: Song, edit: Edit, *, entry_bar: int, pickup_beats: float = 0.0, camelot: str | None = None,
            tuning_cents: float | None = None, laid: Groove | None = None) -> Deck:
    """``edit`` (made from ``song``, which it joins at ``entry_bar``) as a deck. ``pickup_beats``: how long before the
    entry the voice already sings (``Groove.report``). ``laid``: the intro before its finish, for its melody.
    ``tuning_cents``: how far the song is tuned from standard pitch (``setplan.estimate_key``).
    ``as_last`` for the song that closes a mix."""
    if edit.intro_bars != INTRO_BARS:
        raise ValueError(f"the mixer needs an intro of {INTRO_BARS} bars, this file has {edit.intro_bars}")
    if edit.rate != song.rate or edit.bpm != song.bpm:
        raise ValueError("the file and the song differ in tempo or sample rate")
    gain = np.float32(song_gain(edit, song, entry_bar))
    pcm = np.ascontiguousarray(edit.audio[edit.beat0:], np.float32)
    cue = edit.entry - edit.beat0
    grid = tempo_grid.of_file(song.grid, entry_bar, 0.0, INTRO_BARS)
    lines = ([int(round(k * song.bar)) for k in range(int(len(pcm) / song.bar) + 1)] if grid.one else
             [int(round(grid.time_of(k) * song.rate)) for k in range(grid.bars_until(len(pcm) / song.rate) + 1)])
    lines[INTRO_BARS] = cue                     # the same frame, or one beside it by rounding
    shift = song.at(entry_bar) - cue            # deck frame + shift = song frame
    # the voice also sounds where the finish takes over early for a word that starts just before the entry
    line = song.at(entry_bar)
    pickup = max(int(round(max(0.0, pickup_beats) * song.bar / BEATS)), line - voice_attack(song, line))

    def stem(which: str, a: int, b: int) -> np.ndarray:
        return _span(song.stems[which], a + shift, b - a) * gain

    vocals = np.zeros_like(pcm)
    vocals[cue - pickup:] = stem("vocals", cue - pickup, len(pcm))
    deck = Deck(name=name, mix=pcm, vocals=vocals, bar_frames=lines, bpm=float(song.bpm), beats_per_bar=BEATS,
                intro_other=intro_melody(edit, laid) if laid is not None else None,
                info={"style": "groove", "cue_bar": int(entry_bar), "pickup_frames": pickup,
                      "song_gain_db": round(float(20 * np.log10(gain)), 2)})
    if camelot:
        deck.info["camelot"] = camelot
    if tuning_cents is not None:
        deck.info["tuning_cents"] = float(tuning_cents)
    if INTRO_BARS + ENTRY_BASS_BARS < len(lines):
        deck.entry_bass = {"start": cue, "bass": stem("bass", cue, lines[INTRO_BARS + ENTRY_BASS_BARS])}
    last = min(song.bars, entry_bar + len(lines) - 1 - INTRO_BARS)
    deck.info["tempo_grid"] = grid.as_dict()
    held = last if grid.one else before_change(song.grid, entry_bar, last)
    out, why = exit_bar(song.report.get("song_map"), entry_bar, held)
    why += f"; before the song's tempo changes in its bar {song.grid.anchors[1].bar + 1}" if held < last else ""
    planned, where = out, (song.stems["vocals"], song.rate, song.grid, entry_bar)
    out, moved = song_repair.clear_line(*where, held, out)
    why += f"; {moved}" if moved else ""
    if steps := song.report.get("leave_steps"):          # the DJ asked for another way out (``song_repair``)
        ways = song_repair.ways_out(*where, last)
        for _ in range(abs(steps)):
            out = song_repair.leave(ways, out, steps) or out
        why = "asked for by the DJ: a phrase line no sung sound runs over"
    deck.exit_bar = INTRO_BARS + out - entry_bar
    deck.info["exit"] = {"source_bar": out, "prepared_bar": deck.exit_bar, "policy": why, "style": "groove",
                         "planned_source_bar": planned, "moved": moved}
    if song.report.get("leave_voice_off"):               # ... or this one, with the voice off
        off, why = song_repair.voice_off(deck.vocals, song.rate, grid, deck.exit_bar)
        deck.info["exit"].update(voice_off_s=off, voice_off_why=why)
        if off is not None:
            deck.mix, deck.vocals = song_repair.without_voice(deck.mix, deck.vocals, song.rate, off)
    deck.info["known"] = known(song, entry_bar, out)
    beat = song.bar / BEATS
    leave = edge_words.leaving(song.words, song.stems["vocals"], song.at(out), beat, song.rate)
    if deck.info["exit"].get("voice_off_s") is not None:
        leave = None                                     # no word of a voice that is off
    enter = edge_words.entering(song.words, song.at(entry_bar), beat, song.rate)
    deck.info["words"] = {side: {**w, "at": w["at"] - shift} if w else None for side, w in (("leave", leave), ("enter", enter))}
    try:
        deck.scratch_word, deck.info["scratch_word"] = scratch_word(song, entry_bar)
    except ValueError as exc:                   # too little voice to measure: the song plays without one
        deck.info["scratch_word"] = f"refused: {exc}"
    deck.info["played_s"] = round((lines[deck.exit_bar] - lines[0]) / song.rate, 2)   # intro included; DJAI-075 reads it
    a, b = lines[max(INTRO_BARS, deck.exit_bar - EXIT_STEM_BARS)], lines[min(deck.exit_bar + 1, len(lines) - 1)]
    deck.exit_stems = {"start": a, "drums": stem("drums", a, b), "bass": stem("bass", a, b)}
    return deck


def as_last(deck: Deck) -> Deck:
    """``deck`` with no hand-over: the song that closes a mix plays to its own end, past its last full bar."""
    lines, frames = list(deck.bar_frames), len(deck.mix)
    if lines[-1] < frames:
        lines.append(frames)
    info = {k: v for k, v in deck.info.items() if k != "exit"}
    return replace(deck, bar_frames=lines, exit_bar=None, exit_stems=None,
                   info={**info, "played_s": round(frames / (lines[1] - lines[0]) * BEATS * 60.0 / deck.bpm, 2)})


def save(deck: Deck, folder: str | Path) -> Path:
    """``deck`` as files in ``folder``: raw frames (``.npy``), so a mix can read a song from disk, and ``deck.json``, written
    last: a folder without it is not a deck."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "deck.json").unlink(missing_ok=True)
    np.save(folder / "mix.npy", deck.mix)
    np.save(folder / "vocals.npy", deck.vocals)
    if deck.intro_other is not None:
        np.save(folder / "intro_other.npy", deck.intro_other)
    windows = {}
    for name in ("exit_stems", "entry_bass", "scratch_word"):
        window = getattr(deck, name)
        if window is not None:
            windows[name] = {"start": int(window["start"]), "stems": [k for k in window if k != "start"]}
            for stem in windows[name]["stems"]:
                np.save(folder / f"{name}_{stem}.npy", window[stem])
    (folder / "deck.json").write_text(json.dumps({
        "format": SAVED_FORMAT, "name": deck.name, "bar_frames": deck.bar_frames, "bpm": deck.bpm,
        "beats_per_bar": deck.beats_per_bar, "exit_bar": deck.exit_bar, "info": deck.info, "windows": windows,
        "intro_other": deck.intro_other is not None}), encoding="utf-8")
    return folder


def annotate(folder: str | Path, **info) -> Deck:
    """The saved deck with ``info`` added to its record. Its audio files are not written again: they may be open."""
    path = Path(folder) / "deck.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["info"].update(info)
    path.write_text(json.dumps(saved), encoding="utf-8")
    return load(folder)


def load(folder: str | Path) -> Deck | None:
    """The deck ``save`` wrote, its audio read from disk as it is used; None when there is none of today's format."""
    folder = Path(folder)
    try:
        saved = json.loads((folder / "deck.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if saved.get("format") != SAVED_FORMAT:
        return None
    windows = {name: {"start": w["start"], **{k: np.load(folder / f"{name}_{k}.npy") for k in w["stems"]}}
               for name, w in saved["windows"].items()}
    return Deck(name=saved["name"], mix=np.load(folder / "mix.npy", mmap_mode="r"),
                vocals=np.load(folder / "vocals.npy", mmap_mode="r"), bar_frames=saved["bar_frames"], bpm=saved["bpm"],
                beats_per_bar=saved["beats_per_bar"], exit_bar=saved["exit_bar"], info=saved["info"],
                intro_other=np.load(folder / "intro_other.npy") if saved["intro_other"] else None, **windows)
