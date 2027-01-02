"""Everything the producer knows about the song he remixes, read from its booth song folder (DJAI-683).

``load(folder) -> Material``: ``rate``, ``bpm``, ``bars``, ``parts``, ``tunes``, ``chords``, ``key``, ``cents``, ``sections``,
``words``, ``take``, ``facts()`` (what ``score.check`` takes) and ``text()`` (what the producer reads). ``booth.deck`` made the
folder: one exact tempo, the parts, words and sections. Every bar here is a SONG bar counted from 1, and may be a fraction
(17.25 is beat 2 of bar 17); ``to`` is never included.

* ``tunes``: ``hook``, ``sung``, ``verse``, ``riff`` as ``Tune``s, each also ``_raw``. ``sung`` is the singer's hook,
  ``riff`` the instrument's figure; the ``hook`` is the figure when that is sure, else the sung one.
* ``figure``, ``loops``, ``lyrics``: what a remix keeps (``anchors``); ``kept(ranges)`` the share a plan keeps.
* ``chords``: ``[[bar, name], ...]``, each where it begins (``music.chords`` on the melody and bass parts).
* ``key``: "X major" or "X minor". For a song in a maqam with half-way notes (or hijaz) the tonic is ``booth.mode``'s,
  minor when a note stands a minor third over it; ``mode`` and ``maqam`` say what the song really stands in.
* ``song``: the booth's song with ``beat0`` moved onto the record's own kicks where they say so (``grid`` tells how far
  and on what evidence); ``song_of(folder)`` gives the same to a reader that needs no more. Every place is on that grid.
* ``cents``: where the song stands against A = 440. Tune pitches are written relative to it: an in-tune note reads "E4",
  and the ``cents`` of a score (everything new) brings it to the singer.
* ``sections``: ``{"name", "kind", "from", "to", "sure", "db"}``, by eight-bar levels where no words name any; ``words``: ``{"from", "to", "word"}``; ``phrases``:
  ``[from, to]`` where the voice part sounds, cut at breaths into at most four bars where there are any; ``pitched``: one
  mark a sixteenth, "x" where a sung pitch was read.

The heavy reading is done once and kept in the folder's ``producer.json``; words stay in the folder, on this machine.
Every number is a heuristic reading, not a probability; nothing here has been judged by ear.
"""
from __future__ import annotations

import difflib
import importlib.util
import json
import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from ..booth import mode as song_mode
from ..booth import sections as section_file
from ..booth import song as deck_song
from ..booth import wordtimes
from ..booth.song import BEATS
from ..energy import to_rate
from ..music import chords as ch
from . import anchors, reading, score, take_clean, tunes

VERSION = 19                      # raise it when a reading changes: kept ones are made again
NAME = "producer.json"
KINDS = {"intro": "intro", "verse": "verse", "prechorus": "pre", "chorus": "chorus", "bridge": "bridge",
         "instrumental": "break", "outro": "outro"}
STEMS = {"melody": "other", "drums": "drums", "bass": "bass", "lead": "lead", "backing": "backing", "music": "music"}
FRAME_S = 0.05                   # frame of the voice envelope
VOICE_UNDER_DB, VOICE_FLOOR_DB = 24.0, -55.0   # a frame sings when it is at most this far under the loud ones
PHRASE_MIN_S = 0.25              # a sound shorter than this is no phrase
PHRASE_BARS = 4                  # a longer run of singing is cut at its widest breath
BREATH_S = 0.1                   # a gap this long may be a breath
NO_PITCH = 0.2                   # under this share of pitched sixteenths a phrase is spoken or shouted
BARE_LEAST = 4                   # bars: the shortest passage where the song's instruments stand alone
BARE_VOICE_DB = 30.0             # ... the voice there at least this far under his middle sung level
BARE_PART_DB = 4.0               # ... and the melody or music part within this of its own loudest four bars
SOUND_OVER = 3                   # ... and this many times as often as the most sung line, it wins with its words read too
SOUND_TIMES = 4                  # a passage sung this often counts as a hook where its words were not read
ALONE_BARS = 2.0                 # a foreign chord read once, for under this long, is not trusted
QUIET_DB = 6.0                   # instruments this far under their usual bar: what is read there is next to nothing
LOOK_MS = 15                     # a grid correction over this, made or not, is for a person to check
SAME_LINE = 0.75                 # two lines this alike (difflib) are the same words coming back
LEFT_DB = -20.0                  # a leftover louder than this against its part is said
# degrees in cents over the tonic; the name is the nearest by the notes in use, and only as sure as the tonic
MAQAMS = {"ajam (major)": (0, 200, 400, 500, 700, 900, 1100), "nahawand (minor)": (0, 200, 300, 500, 700, 800, 1000),
          "nahawand, raised seventh": (0, 200, 300, 500, 700, 800, 1100), "kurd": (0, 100, 300, 500, 700, 800, 1000),
          "hijaz": (0, 100, 400, 500, 700, 800, 1000), "rast": (0, 200, 350, 500, 700, 900, 1050),
          "rast, low seventh": (0, 200, 350, 500, 700, 900, 1000), "bayati": (0, 150, 300, 500, 700, 800, 1000),
          "saba": (0, 150, 300, 400, 700, 800, 1000), "sikah": (0, 150, 350, 550, 700, 850, 1050),
          "huzam": (0, 150, 350, 450, 750, 850, 1050)}


@dataclass
class Material:
    folder: Path
    song: deck_song.DeckSong
    bpm: float
    bars: int
    parts: list[str]
    tunes: dict
    chords: list
    key: str
    cents: int
    sections: list[dict]
    words: list[dict]
    phrases: list
    mode: dict
    maqam: dict | None
    voice_range: list
    pitched: str = ""
    figure: dict | None = None
    loops: list = field(default_factory=list)
    lyrics: dict = field(default_factory=lambda: {"by": "sound", "lines": []})
    bar_groups: list = field(default_factory=list)
    beat_line: dict = field(default_factory=lambda: {"slips": [], "swing": {}, "offsets": {}})
    bass: dict = field(default_factory=lambda: {"steps": 16, "bars": []})
    peak: dict | None = None
    dips: list = field(default_factory=list)
    grid: dict = field(default_factory=dict)
    clean: list[str] = field(default_factory=list)
    _drums: dict = field(default_factory=dict, init=False, repr=False, compare=False)   # old drums already measured, per take
    rate: int = 44100
    doubtful: list[dict] = field(default_factory=list)     # chords read but not trusted (``sure_chords``): ``chords`` holds the guess
    returning: dict | None = None                          # the passage sung most often, by its pitches (``tunes.most_sung``)
    alone: list = field(default_factory=list)              # ``[from, to, part]``: where the song's instruments stand alone
    degrees: list = field(default_factory=list)            # the notes the singer's tunes stand on, cents over C of the song's tuning

    def facts(self) -> dict:
        """What ``score.check`` takes, and the song's own high and low places."""
        return {"bars": self.bars, "parts": list(self.parts), "tunes": list(self.tunes), "key": self.key, "peak": self.peak,
                "dips": list(self.dips), "grid": dict(self.grid)}

    @property
    def best_loop(self) -> dict | None:
        return reading.best_loop(self.loops)

    @property
    def choice(self) -> dict:
        """A first and a second thing to build the remix on, with why (``reading.hook_choice``)."""
        return reading.hook_choice(self.figure, self.tunes.get("sung"), self.loops)

    def take(self, part: str, a: float, b: float, bpm: float, stretch: float = 1, pitch: float = 0, *, fit: str = "auto") -> np.ndarray:
        """Song bars ``a`` to ``b`` of a part at the remix's tempo: exactly ``(b - a) * stretch * 4 * 60 / bpm`` seconds.

        ``voice.py`` does it when it is there. Without it a stand-in: the audio is resampled to the length, so the pitch
        follows the speed and ``pitch`` is ignored. Fit for timing only."""
        if part not in self.parts:
            raise ValueError(f"song {self.song.no} has no part {part!r}: {', '.join(self.parts)}")
        if importlib.util.find_spec(f"{__package__}.voice") is not None:
            from . import voice

            return voice.take(self.song, part, a, b, bpm, stretch=stretch, pitch=pitch, fit=fit)
        frames = int(round((b - a) * stretch * BEATS * 60.0 / bpm * self.rate))
        stem = ("voice" if "instrumental" in self.song.audio else "vocals") if part == "voice" else STEMS[part]
        x = self.song.read(stem, int(round(self.song.at(a))), int(round(self.song.at(b))))
        at = np.linspace(0, len(x) - 1, frames)
        return np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in range(2)], 1).astype(np.float32)

    def take_drums(self, part: str, a: float, b: float, highpass: float | None = None) -> dict:
        """The song's old drums left in this take (``take_clean.measure``): ``state`` "ok", "unsure", "fault" or "not read"."""
        key = (part, round(a, 3), round(b, 3), highpass)
        if key not in self._drums:
            self._drums[key] = take_clean.take_drums(self, part, a, b, highpass)
        return self._drums[key]

    def clean_take(self, part: str, a: float, b: float, highpass: float | None = None) -> tuple[float, float] | None:
        """The song bars to take instead of ``a`` to ``b`` so the check does not refuse them; None where no repeat is clean."""
        return take_clean.clean_take(self, part, a, b, highpass)

    def voice_take(self, a: float, b: float) -> dict:
        """The singer's take as it may be played (``take_clean.voice_take``): cleaned, moved to a return, or None."""
        return take_clean.voice_take(self, a, b)

    @property
    def hooks(self) -> dict:
        """The two things "the hook" can mean, and whether they are the same places: ``words``, the line sung most (twice or
        more); ``melody``, the sung passage ``tunes`` picks (what returns, in a chorus, sung strongly). The producer chooses."""
        words, melody = None, None
        lines = self.lyrics["lines"] if self.lyrics["by"] == "words" else []
        if lines:
            k = max(range(len(lines)), key=lambda i: len(lines[i]["places"]))
            if len(lines[k]["places"]) > 1:
                words = {"line": k + 1, "times": len(lines[k]["places"]), "places": lines[k]["places"]}
        if tune := self.tunes.get("sung"):
            melody = {"bars": tune["bars"], "where": tune.get("where") or [tune["from"]]}
        same = None
        if words and melody:                          # half of the line, somewhere, inside one telling of the melody
            same = any(min(b, w + melody["bars"]) - max(a, w) >= (b - a) / 2 for a, b in words["places"] for w in melody["where"])
        sound = None                                   # what is sung most, where the words there were not read
        if words and self.returning and len(self.returning["where"]) >= max(SOUND_TIMES, words["times"] + 1):
            size = self.returning["bars"]
            unread = [sum(w - 0.125 <= x["from"] < w + size for x in self.words) < max(self.pitched[(w - 1) * 16:(w - 1 + size) * 16]
                      .count("x") / 16, 0.25) for w in self.returning["where"]]
            over = len(self.returning["where"]) >= SOUND_OVER * words["times"]
            if (over or sum(unread) * 2 > len(unread)) and len(self.returning["heard"]) >= SOUND_TIMES:    # and sung, no leak
                sound = {"bars": size, "where": self.returning["where"]}
                why = "" if sum(unread) * 2 <= len(unread) else ", its words were not read"
        return {"words": words, "melody": melody, "same": same, "sound": sound, **({"why": why} if sound else {})}

    def hook_places(self, use: str) -> list[tuple]:
        """Where "the hook" is, in song bars, for what is to be done with it. This is the one list everything reads.

        ``"chop"`` (what is chopped or looped of the singer): the places of the most sung line, as people sing along to it;
        where no line repeats, the strongest melody's. ``"instrument"`` (what an instrument plays): the strongest melody's.
        Where a passage is sung more often than any read line and its words were not read (``hooks["sound"]``), that is
        what is chopped; an instrument plays it too where the strongest melody is sung only once.

        ``"record"`` (where a recording of the song's instruments can lead), as ``(from, to, part)``: the places of the
        instruments' own figure, and every stretch of four bars or more with no singing where the melody or music part is
        near its loudest (``alone_stretches``). A level reading, not a judgement that it is catchy."""
        if use == "record":
            figure = self.tunes.get("riff")
            out = [] if figure is None or figure.part not in ("melody", "music") else [
                (w, w + figure.bars, figure.part) for w in (figure.where or [figure.from_])]
            return sorted(out + [tuple(x) for x in self.alone])
        if use not in ("chop", "instrument"):
            raise ValueError(f'hook_places is for "chop", "instrument" or "record", not {use!r}')
        got = self.hooks
        sound, melody = got["sound"], got["melody"]
        if sound and (use == "chop" or not melody or len(melody["where"]) < 2):
            return [(w, w + sound["bars"]) for w in sound["where"]]
        if use == "chop" and got["words"]:
            return [(a, b) for a, b in got["words"]["places"]]
        return [(w, w + melody["bars"]) for w in melody["where"]] if melody else []

    def _alone_rows(self) -> list[str]:
        places = "; ".join(f"bars {a:g}-{b:g}, {part} part" for a, b, part in self.alone)
        return [f"  the song's instruments alone: {places}"] if places else []

    def _hook_rows(self) -> list[str]:
        got = self.hooks
        words, melody = got["words"], got["melody"]
        heard = [] if not got["sound"] else [f"  sung most{got['why']}: bars {', '.join(map(str, got['sound']['where']))} "
                                             f"({got['sound']['bars']} bars long); chop and loop the singer from there"]
        if not (words and melody):
            return heard
        places = ", ".join(f"{_bar(round(a, 2))}-{_bar(round(b, 2))}" for a, b in words["places"])
        return heard + [f"  two hooks, choose: by the words L{words['line']} (sung {words['times']} times) at bars {places}; by the melody "
                f"bars {', '.join(map(str, melody['where']))} ({melody['bars']} bars long): "
                + ("the same places" if got["same"] else "DIFFERENT places")
                + ". Unless you have a reason: chop and loop the singer from the words' line, play the melody's on an instrument"]

    def _drums_said(self, part: str, a: float, b: float) -> str:
        got = self.take_drums(part, a, b)
        if got["state"] in ("ok", "not read"):
            return ""
        share = max(got["share"] or 0.0, got["quiet_share"] or 0.0)
        said = f", OLD DRUMS {share:.0%} ({got['hits_per_bar']:g} hits a bar): "
        if self.take_drums(part, a, b, take_clean.LOW_CUT)["state"] == "ok":           # what is left is the old kick
            return said + f'clean with {{"kind": "eq", "highpass": {take_clean.LOW_CUT}}} on its track'
        return said + ("do not take" if got["state"] == "fault" else "listen first")

    def loop_notes(self, take) -> dict:
        """The notes of a looped piece of the singer (``tunes.loop_notes``) for an instrument to double: ``take`` is ``(from,
        to)`` in song bars, or a score's play with its "take". Bars and steps of the notes count from the take's start."""
        a, b = take["take"] if isinstance(take, dict) else take
        vocals = self.song.read("vocals", 0, len(self.song.audio["vocals"]))
        got = tunes.loop_notes(vocals, self.song.rate, self.song.at(a) / self.song.rate, self.song.at(b) / self.song.rate, 60.0 / self.bpm,
                               self.degrees, self.cents)
        return {"take": [a, b], **got}

    def kept(self, ranges: list) -> dict:
        """What a plan that uses these song bars ``[(from, to), ...]`` keeps of the lyrics: ``lines`` the share of the
        distinct lines (``by`` words or sound), ``bars`` the share of the distinct sung bars by sound, ``lost`` the lines."""
        share, lost = anchors.kept(self.lyrics, ranges)
        sung = {"lines": [{"places": [[a, a + 1] for a, g in self.bar_groups if g == group]}
                          for group in dict.fromkeys(g for _, g in self.bar_groups)]}
        return {"by": self.lyrics["by"], "lines": round(share, 3), "lost": lost, "bars": round(anchors.kept(sung, ranges)[0], 3)}

    @property
    def not_read(self) -> dict[str, str]:
        """What could not be read, and why: ``{"words": ..., "sung": ...}``. What is named here is unknown, never empty."""
        out = {}
        if not self.words:
            if section_file.words_of(self.folder) is None:
                out["words"] = "no transcription in the song's folder"
            elif self.phrases:
                out["words"] = "the transcription heard none, though the voice sounds"
        if self.phrases and "sung" not in self.tunes:
            out["sung"] = "no returning line of the singer could be read"
        return out

    def words_between(self, a: float, b: float) -> str:
        """The answer to "what is sung from bar ``a`` to bar ``b``": the words, or why there are none; never an empty list."""
        if why := self.not_read.get("words"):
            return f"words: not read ({why})"
        if not self.words:
            return "words: none, nobody sings in this song"
        found = [[w["from"], w["to"], w["word"]] for w in self.words if a <= w["from"] < b]
        return "words [from, to, word]: " + json.dumps(found, ensure_ascii=False) if found else "words: none sung in these bars"

    def text(self) -> str:
        """The song as the producer reads it."""
        out = [f"SONG {self.song.no} | {self.bpm:g} BPM | {self.bars} bars of {BEATS} beats | {self._key_words()}",
               f"tuning: {self.cents:+d} cents from A = 440 (give the score \"cents\": {self.cents} to sit with the singer)",
               "", *self._fact_rows(), "", *self._figure_rows(), "", "SECTIONS (song bars, \"to\" not included): " + (", ".join(
                   f"{s['name']}: {s['kind']} {_bar(s['from'])}-{_bar(s['to'])} ({s['sure']}, {s['db']:g} dB)"
                   for s in self.sections) or "not known"),
               "", "CHORDS by bar (read from bass and melody, an estimate)", *self._chord_rows(), *self._doubt_rows(),
               "", "THE VOICE, phrase by phrase (bar places: 17.25 is beat 2 of bar 17)", *self._unread_rows("words"),
               *self._voice_rows()]
        again = self._come_back()
        if again:
            out += ["", "WORDS THAT COME BACK", *again]
        out += ["", "TUNES read from the song (pitch@step/length in sixteenths; pitch with cents over the song's tuning)"]
        out += tunes.said(self.tunes) or ["  none was read"]
        out += self._unread_rows("sung")
        if self.voice_range:
            out.append(f"range of the voice: {self.voice_range[0]} to {self.voice_range[1]}")
        out += ["", *self._loop_rows(), "", *self._lyric_rows()]
        out += ["", "THE PARTS", *[f"  {line}" for line in self.clean]]
        return "\n".join(out)

    def _unread_rows(self, what: str) -> list[str]:
        why = self.not_read.get(what)
        return [f"  {what}: not read ({why})"] if why else []

    def _fact_rows(self) -> list[str]:
        line, choice = self.beat_line, self.choice
        slips = "; ".join(f"{x['part']} {'early' if x['ms'] < 0 else 'late'} by {abs(x['ms']):.0f} ms at bars {x['from']} to {x['to']}"
                          for x in line["slips"])
        swing = ", ".join(f'"{name}" {ms:+.0f} ms' for name, ms in line["swing"].items()) or "not read"
        swing += " (the bass counts in threes: this may be a triplet feel, not swung sixteenths)" if self.bass["steps"] == 12 else ""
        sure = sum(b["sure"] == "sure" for b in self.bass["bars"])
        g = self.grid
        moved = (f"moved {g['shift_ms']:+.0f} ms onto the record's {g['by']} ({g['hits']} hits, half within {g['spread_ms']:g} ms)"
                 if g.get("applied") else f"grid not corrected, as the booth made it: {g.get('why', 'not checked')}"
                 + (f" ({g['hits']} {g['by']}, middle {g['shift_ms']:+.0f} ms)" if g.get("hits") else ""))
        moved += f"; more than {LOOK_MS} ms: check it by hand" if abs(g.get("shift_ms") or 0) > LOOK_MS else ""
        out = ["FACTS OF THE SONG",
               *self._hook_rows(),
               *self._alone_rows(),
               f"  grid: {moved}",
               f"  beat line: {slips or 'no part slips 10 ms or more'}; off-beat sixteenths against the beat: {swing}",
               "  emotional peak: " + (f"bars {self.peak['from']} to {self.peak['to']} ({self.peak['why']})" if self.peak else "nothing is sung"),
               "  energy dips: " + (", ".join(f"bars {d['from']} to {d['to']} ({d['db']:g} dB)" for d in self.dips) or "none"),
               f"  bass line: read at {self.bass['steps']} steps a bar, {sure} of {len(self.bass['bars'])} bars sure (never guess the others)",
               f"  build on, in this order ({choice['why']}):"]
        played = (self.figure or {}).get("part")                   # whose take a figure's bars are; the rest are the singer's
        out += [f"    {k}. {x['what']}" + (f", song bars {_bar(x['bars'][0])} to {_bar(x['bars'][1])}" if "bars" in x else "") + f": {x['why']}"
                + (self._drums_said(part, *x["bars"]) if "bars" in x and (part := played if x["what"] in ("riff", "recording", "part")
                                                                          else "voice") in self.parts else "")
                for k, x in enumerate(choice["order"], 1)]
        if loop := self.best_loop:
            nudge = f", place it with nudge_ms {loop['nudge_ms']:+.0f}" if loop.get("nudge_ms") else ""
            nudge += f"; its start is {loop['beat']}" if loop.get("beat") else ""
            nudge += self._drums_said("voice", loop["bar"], loop["bar"] + loop["bars"]) if "voice" in self.parts else ""
            out.append(f"  best singer loop: bars {_bar(loop['bar'])} to {_bar(loop['bar'] + loop['bars'])}, {loop['state']} ({loop['why']}){nudge}")
        return out

    def _figure_rows(self) -> list[str]:
        f = self.figure
        head = "THE SONG'S HOOK (the instrument figure that returns where nobody sings or under the choruses)"
        if not f:
            return [head, "  none found: no instrument figure returns three times"]
        out = [head, f"  {f['state']}: {f['bars']} bars on the {f['part']} part at song bars {', '.join(map(str, f['where']))} "
               f"({f['under_voice']} of them under singing); passes {f['alike']:.0%} alike, {f['agree']:.0%} agree on the notes; "
               f"range {f['range'][0]} to {f['range'][1]}",
               f"  to take the recording itself: song bars {f['take'][0]} to {f['take'][1]} (voice there {f['take_voice']:.0%} of the time)"
               + (self._drums_said(f["part"], *f["take"]) if f["part"] in self.parts else ""),
               f"  rhythm in sixteenths: {f['rhythm']}"]
        for bar in range(1, f["bars"] + 1):
            out.append(f"    bar {bar}: " + (" ".join(f"{n[3]}@{n[1]}/{n[2]}" for n in f["notes"] if n[0] == bar) or "-"))
        return out

    def _loop_rows(self) -> list[str]:
        out = ["LOOPS OF THE SINGER (ranked; \"clean\" = starts and ends at a breath; chords = share sung on the hook's chord notes)"]
        for length in (1, 2, 4):
            out.append(f"  {length} bar:")
            for x in [x for x in self.loops if x["bars"] == length]:
                a, b = x["bar"], x["bar"] + length
                edges = "clean" if x["clean_start"] and x["clean_end"] else "cuts into sound at the " + (
                    "start and end" if not (x["clean_start"] or x["clean_end"]) else "start" if not x["clean_start"] else "end")
                fit = "" if x["chords_fit"] is None else f", chords {x['chords_fit']:.0%}"
                said = self._sung(a, b)
                comes = f"comes {len(x['where'])} times (bars {', '.join(map(str, x['where']))})" if len(x["where"]) > 1 else "sung once"
                strength = "faint (maybe a leftover of another part)" if x["strength"] < anchors.FAINT else f"strength {x['strength']:g}"
                out.append(f"    from {_bar(a)}: {comes}, {edges}, {strength}{fit}, {x['state']}{self._drums_said('voice', a, b)}"
                           + (f": {said}" if said else ""))
        return out

    def _lyric_rows(self) -> list[str]:
        lines = self.lyrics["lines"]
        bars = len(dict.fromkeys(g for _, g in self.bar_groups))
        out = [f"LYRIC MAP: {len(lines)} distinct lines (told apart by {self.lyrics['by']}), {bars} distinct sung bars by sound. "
               f"A remix keeps at least 70 %: {int(np.ceil(0.7 * len(lines)))} of the lines."]
        for k, line in enumerate(lines, 1):
            places = ", ".join(f"{_bar(round(a, 2))}-{_bar(round(b, 2))}" for a, b in line["places"])
            out.append(f"  L{k} at {places}" + (f": {line['text']}" if line["text"] else ""))
        return out

    def _key_words(self) -> str:
        if self.maqam:
            return (f"{self.maqam['kind']}, tonic {self.maqam['tonic']}{'' if self.maqam['tonic_sure'] else ' (not sure)'}, "
                    f"nearest maqam by the notes: {self.maqam['name']} ({self.maqam['sure']}; next {self.maqam['next']}); "
                    f"write new parts around {self.key}, and no third against the voice's half-way notes")
        note = "" if self.mode.get("kind") == song_mode.MAJOR_MINOR else f" (mode: {self.mode.get('kind')})"
        return f"key {self.key}{note}"

    def _doubt_rows(self) -> list[str]:
        said = "; ".join(f"bar {_bar(x['at'])} read as {x['read']}, taken as {x['taken']}" for x in self.doubtful)
        return [f"  unsure (foreign to the key, read only once): {said}"] if said else []

    def _chord_rows(self) -> list[str]:
        rows, cells, held = [], [], "-"
        for k in range(self.bars):
            here = [name for at, name in self.chords if 1 + k <= at < 2 + k]
            if not any(at == 1 + k for at, _ in self.chords):        # the bar begins in the chord before it
                here = [held, *here]
            held = here[-1]
            cells.append(" ".join(dict.fromkeys(here)))
        for a in range(0, self.bars, 8):
            rows.append(f"  {a + 1:>3}-{min(a + 8, self.bars):<3} | " + " | ".join(cells[a:a + 8]))
        return rows

    def _sung(self, a: float, b: float) -> str:
        """The words of the phrase ``[a, b)``; a word the level gate left between two phrases goes with the next one."""
        before = max((z for _, z in self.phrases if z <= a), default=0.0)
        return " ".join(w["word"] for w in self.words if max(before, 1.0) - 0.125 <= w["from"] < b - 0.125)

    def _voice_rows(self) -> list[str]:
        rows, at = [], 1.0
        for a, b in self.phrases:
            if a - at >= 1:
                rows.append(f"  rests bars {_bar(at)}-{_bar(a)}")
            said = self._sung(a, b)
            here = self.pitched[int((a - 1) * 16):int(np.ceil((b - 1) * 16))]
            flat = " (no pitch: spoken, shouted or noise)" if here and here.count("x") < NO_PITCH * len(here) else ""
            rows.append(f"  bars {a:.2f}-{b:.2f}{flat}" + (f": {said}" if said else ""))
            at = b
        if self.bars + 1 - at >= 1:
            rows.append(f"  rests bars {_bar(at)}-{self.bars + 1}")
        return rows

    def _come_back(self) -> list[str]:
        lines = [(a, self._sung(a, b)) for a, b in self.phrases]
        groups: list[tuple[str, list[float]]] = []
        for a, said in lines:
            if not said:
                continue
            same = next((g for g in groups if difflib.SequenceMatcher(None, _plain(g[0]), _plain(said)).ratio() >= SAME_LINE), None)
            if same:
                same[1].append(a)
            else:
                groups.append((said, [a]))
        return [f"  \"{said}\": at bars {', '.join(f'{a:.2f}' for a in at)}" for said, at in groups if len(at) > 1]


def _plain(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def _bar(x: float) -> str:
    return f"{x:g}" if abs(x - round(x)) > 1e-6 else str(int(round(x)))


def _place(song: deck_song.DeckSong, seconds: float) -> float:
    return round(1 + (seconds * song.rate - song.beat0) / (BEATS * 60.0 * song.rate / song.bpm), 3)


def _mono(song: deck_song.DeckSong, part: str, a: int, b: int) -> np.ndarray:
    return song.read(part, a, b).mean(axis=1)


# ------------------------------------------------------------------------------------------------- key, chords, maqam
def _harmony(song: deck_song.DeckSong) -> tuple[list, str]:
    """``(chords, key)`` on the song's own grid."""
    beat = 60.0 / song.bpm
    beats = song.beat0 / song.rate + np.arange(song.bars * BEATS) * beat
    end = beats[-1] + beat
    n = int(round(end * song.rate))
    bass = to_rate(_mono(song, "bass", 0, n), song.rate)
    harmonic = to_rate(_mono(song, "other", 0, n), song.rate) + bass
    if not np.any(np.abs(harmonic) > 1e-5):
        return [], "C major"
    chroma = ch.beat_chroma(harmonic, bass, beats, end)
    position = np.arange(len(beats))
    states = ch.decode_chords(chroma, position % BEATS, BEATS)["states"]
    key = ch.decode_key(chroma, states, position // BEATS)["key"]
    out: list = []
    for k, state in enumerate(states):
        name = ch.chord_name(int(state))
        if name != "N" and (not out or out[-1][1] != name):
            out.append([round(1 + k / BEATS, 2), name])
    return out, key


def sure_chords(chords: list, key: str, bars: int, quiet=lambda a, b: False) -> tuple[list, list[dict]]:
    """``(the chords to build on, what was not trusted)``. A chord that stands alone is unsure: read once in the song, with
    a note foreign to the key, and under ``ALONE_BARS`` long, or read where ``quiet(from, to)`` says the instruments have all
    but stopped. The chord before or after it, whichever shares more of its notes, is the better guess and takes its place;
    ``[{"at", "read", "taken"}]`` says so. A borrowed chord that is meant comes back, and one that comes back is never touched."""
    home, mode = key.split()
    degrees = (0, 2, 3, 5, 7, 8, 9, 10, 11) if mode == "minor" else (0, 2, 4, 5, 7, 9, 11)       # minor: 6 and 7 both ways
    scale = {(ch.ROOTS.index(home) + d) % 12 for d in degrees}

    def notes(name: str) -> set[int]:
        quality = next(q for q in sorted(ch.QUALITIES, key=len, reverse=True) if name.endswith(q) and name[:len(name) - len(q)] in ch.ROOTS)
        return {(ch.ROOTS.index(name[:len(name) - len(quality)]) + step) % 12 for step in ch.QUALITIES[quality]}

    names = [name for _, name in chords]
    ends = [at for at, _ in chords[1:]] + [bars + 1]
    alone = [names.count(name) == 1 and not notes(name) <= scale and (end - at < ALONE_BARS or quiet(at, end))
             for (at, name), end in zip(chords, ends)]
    out: list = []
    doubtful = []
    for k, (at, name) in enumerate(chords):
        taken = name
        if alone[k]:
            beside = [names[j] for j in (k - 1, k + 1) if 0 <= j < len(chords) and not alone[j]]
            if beside:
                taken = max(beside, key=lambda other: len(notes(other) & notes(name)))        # a tie: the one before
                doubtful.append({"at": at, "read": name, "taken": taken})
        if not out or out[-1][1] != taken:
            out.append([at, taken])
    return out, doubtful


def _hushed(song: deck_song.DeckSong):
    """``quiet(from, to)``: whether the instruments there are ``QUIET_DB`` or more under their usual bar."""
    def level(a: float, b: float) -> float:
        i, j = int(song.at(a)), int(song.at(min(b, song.bars + 1)))
        return float(10 * np.log10(np.mean((_mono(song, "other", i, j) + _mono(song, "bass", i, j)) ** 2) + 1e-12))

    usual = float(np.median([level(k, k + 1) for k in range(1, song.bars + 1)]))
    return lambda a, b: level(a, b) <= usual - QUIET_DB


def _maqam(found: dict) -> dict | None:
    """The nearest maqam for a song that is not in major or minor: by how much of its pitch lies on each one's notes."""
    if found.get("kind") not in (song_mode.QUARTER, song_mode.HIJAZ) or "circle" not in found:
        return None
    circle = np.asarray(found["circle"], float) / 1000.0                     # ten-cent bins of the octave
    places = np.arange(len(circle)) * 10 + 5
    home = found["tonic"]

    def fit(degrees) -> float:
        held = [circle[np.abs((places - home - d + 600) % 1200 - 600) <= 40].sum() for d in degrees]
        return float(sum(held) - sum(max(0.0, 0.03 - h) for h in held))

    (first, best), (second, other) = sorted(((name, fit(d)) for name, d in MAQAMS.items()), key=lambda x: -x[1])[:2]
    sure = "fairly sure" if found["tonic_sure"] and best - other > 0.04 else "not sure"
    return {"kind": found["kind"], "tonic": song_mode.note(home - found.get("tuning_cents", 0)),
            "tonic_sure": found["tonic_sure"], "name": first, "next": second, "sure": sure}


def _key_of_mode(found: dict, key: str) -> str:
    """For a maqam, the key a score may be written in: the maqam's tonic, major or minor by its third."""
    if found.get("kind") not in (song_mode.QUARTER, song_mode.HIJAZ) or "tonic" not in found:
        return key
    tonic = (found["tonic"] - found.get("tuning_cents", 0)) % 1200
    degrees = [(n - found.get("tuning_cents", 0) - tonic) % 1200 for n in found.get("notes", [])]
    low = any(abs(d - 300) <= 25 for d in degrees)       # saba holds a note at 400 too: that one is its fourth
    return f"{ch.ROOTS[int(round(tonic / 100)) % 12]} {'minor' if low else 'major'}"


# ------------------------------------------------------------------------------------------------- the voice and the parts
def _phrases(song: deck_song.DeckSong) -> list:
    """Where the voice part sounds, as song bar places; gaps under a beat are a breath, not a rest."""
    hop = int(FRAME_S * song.rate)
    voice = _mono(song, "vocals", 0, len(song.audio["vocals"]))
    if len(voice) < hop:
        return []
    db = 10 * np.log10((voice[:len(voice) // hop * hop].reshape(-1, hop) ** 2).mean(1) + 1e-12)
    on = db > max(np.percentile(db, 95) - VOICE_UNDER_DB, VOICE_FLOOR_DB)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(np.int8), [0]])))
    runs: list[list[list[float]]] = []                    # phrases, each a list of the sounds between its breaths
    for a, b in zip(edges[::2] * FRAME_S, edges[1::2] * FRAME_S):
        gap = a - runs[-1][-1][1] if runs else np.inf
        if gap >= 60.0 / song.bpm:
            runs.append([[a, b]])
        elif gap >= BREATH_S:
            runs[-1].append([a, b])
        else:
            runs[-1][-1][1] = b
    longest = PHRASE_BARS * BEATS * 60.0 / song.bpm

    def cut(run: list) -> list:
        if len(run) == 1 or run[-1][1] - run[0][0] <= longest:
            return [(run[0][0], run[-1][1])]
        middle = (run[0][0] + run[-1][1]) / 2
        k = max(range(1, len(run)), key=lambda i: (round(run[i][0] - run[i - 1][1], 1), -abs(run[i][0] - middle)))
        return cut(run[:k]) + cut(run[k:])

    end = float(song.bars + 1)
    out = [(max(1.0, _place(song, a)), min(end, _place(song, b))) for run in runs for a, b in cut(run) if b - a >= PHRASE_MIN_S]
    return [[round(a, 2), round(b, 2)] for a, b in out if b > a]


def _left(of: np.ndarray, inside: np.ndarray) -> float:
    """dB of ``of`` that lies inside ``inside`` (least squares): what a separator left behind that moves with it."""
    power = float(np.dot(of, of))
    return float(20 * np.log10(abs(float(np.dot(of, inside))) / power + 1e-10)) if power > 1e-9 else -200.0


def _clean(song: deck_song.DeckSong, phrases: list) -> list[str]:
    n = len(song.audio["mix"])
    voice, drums, melody, bass = (_mono(song, p, 0, n).astype(np.float64) for p in ("vocals", "drums", "other", "bass"))
    sung = np.zeros(n, bool)
    for a, b in phrases:
        sung[max(0, int(song.at(a))):int(song.at(b))] = True
    out = []
    if sung.any() and (~sung).any():
        rest = max(-60.0, 10 * np.log10(np.mean(voice[~sung] ** 2) / (np.mean(voice[sung] ** 2) + 1e-20) + 1e-20))
        out.append(f"voice: between the phrases it is {rest:.0f} dB against the singing"
                   + (" (carries leftovers there: cut it to the phrases)" if rest > LEFT_DB - 10 else " (clean there)"))
    for name, x, others in (("melody", melody, (("drums", drums), ("voice", voice), ("bass", bass))),
                            ("bass", bass, (("drums", drums),)), ("drums", drums, (("voice", voice),))):
        left = [f"{other} {db:.0f} dB" for other, y in others if (db := _left(y, x)) > LEFT_DB]
        out.append(f"{name}: " + (f"carries leftovers of {', '.join(left)}" if left else "no leftover that moves with another part"))
    return [*out, "(leftovers are read as what moves with another part; what the separator changed or lost is not seen)"]


# ------------------------------------------------------------------------------------------------- words and sections
def _words(folder: Path, song: deck_song.DeckSong) -> list[dict]:
    """Timed words: those of the matched lines where there are any, else what the transcription heard."""
    data = section_file.read(folder)
    found = [(w["w"], w["start_s"], w["end_s"]) for s in (data or {}).get("sections", []) for line in s["lines"]
             for w in line.get("words") or []]
    if not found:
        found = [(w.get("word", ""), w["start"], w["end"]) for w in wordtimes.measured(folder) or []]
    return sorted(({"from": _place(song, a), "to": _place(song, b), "word": str(word).strip()}
                   for word, a, b in found if str(word).strip()), key=lambda w: w["from"])


def _sections(folder: Path, song: deck_song.DeckSong) -> list[dict]:
    listed = section_file.listed(folder) or json.loads((folder / "song.json").read_text(encoding="utf-8")).get("sections") or []
    out, count = [], {}
    for s in listed:
        a, b = int(s["start_bar"]), min(int(s["end_bar"]), song.bars)
        if b <= a:
            continue
        label = s.get("label", "other")
        count[label] = count.get(label, 0) + 1
        x = _mono(song, "mix", int(song.at(a + 1)), int(song.at(b + 1)))
        out.append({"name": f"{label} {count[label]}", "kind": KINDS.get(label, "verse"), "from": a + 1, "to": b + 1,
                    "sure": s.get("certainty", "unsure"), "db": round(float(10 * np.log10(np.mean(x ** 2) + 1e-12)), 1)})
    return out


# ------------------------------------------------------------------------------------------------- load
def _stamp(folder: Path) -> list:
    names = ("mix.npy", "vocals.npy", "other.npy", "bass.npy", "drums.npy", "song.json", section_file.NAME, "words.json")
    return [VERSION, tunes.VERSION, *([n, p.stat().st_mtime_ns, p.stat().st_size] for n in names if (p := folder / n).is_file())]


def _spans(folder: Path, song: deck_song.DeckSong, phrases: list) -> list:
    """Where each sung line stands: the lines of ``structure.json``, else the phrases of the voice."""
    data = section_file.read(folder)
    lines = [[_place(song, line["start_s"]), _place(song, line["end_s"])] for s in (data or {}).get("sections", []) for line in s["lines"]]
    return sorted(lines) or phrases


def _with_figure(read: dict, figure: dict | None) -> dict:
    """The tunes as the producer names them. ``sung``: the singer's hook, whenever there is one. ``riff``: the instrument's
    figure; it is the ``hook`` too when it is sure, and until then the ``hook`` is the sung one."""
    out = dict(read)
    if "hook" in out:
        out["sung"], out["sung_raw"] = out["hook"], out["hook_raw"]
    if figure:
        basis = (f"the instrument's own figure: comes {len(figure['where'])} times, {figure['alike']:.0%} alike, "
                 f"{figure['agree']:.0%} of the passes agree on the notes")
        shape = {"bars": figure["bars"], "from": figure["take"][0], "where": figure["where"],
                 "sure": round(figure["alike"] * figure["agree"], 2), "basis": basis, "part": figure["part"]}
        names = ["riff"] + (["hook"] if figure["state"] == "sure" else [])
        for name in names:
            out[name] = tunes.Tune({**shape, "notes": figure["notes"]})
            out[f"{name}_raw"] = tunes.Tune({**shape, "notes": figure["raw"]})
    return out


def _read(folder: Path, song: deck_song.DeckSong, sections: list, words: list) -> dict:
    """The heavy readings, made once for this audio and kept."""
    path = folder / NAME
    stamp = _stamp(folder)
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        if kept["of"] == stamp:
            kept["tunes"] = {k: tunes.Tune(v) for k, v in kept["tunes"].items()}
            return kept
    except (OSError, ValueError, KeyError, TypeError):
        pass
    found = song_mode.kept(folder)
    harmony, key = _harmony(song)
    harmony, doubtful = sure_chords(harmony, _key_of_mode(found, key), song.bars, _hushed(song))
    phrases = _phrases(song)
    read = tunes.read(song, sections, words, found.get("tuning_cents", 0))
    figure = anchors.figure(song, sections, read["cents"], read["degrees"])
    sung = np.array([np.nan if v is None else v for v in read["sung"]], float)
    beat_line = reading.beat_line(song)
    loops = anchors.loops(song, sections, words, harmony, figure, sung, read["cents"])
    for loop in loops:                       # a take from a place where the recording slips gets its own start correction
        loop["off_ms"] = reading.off_ms(beat_line, loop["bar"], loop["bars"])
        loop["nudge_ms"] = -loop["off_ms"] if loop["off_ms"] else 0.0
        loop["beat"] = reading.off_note(beat_line, loop["bar"], loop["bars"])
    cover = np.array([c == "x" for c in read["pitched"]]).reshape(song.bars, -1).mean(axis=1)
    sung_bars = [[k + 1, k + 2] for k in range(song.bars) if cover[k] >= 0.25]
    out = {"of": _stamp(folder), "mode": found, "chords": harmony, "doubtful": doubtful, "degrees": read["degrees"], "returning": _returning(song, read["sung"]), "alone": _alone(song, phrases), "key": _key_of_mode(found, key), "phrases": phrases,
           "clean": _clean(song, phrases), "cents": read["cents"], "tunes": _with_figure(read["tunes"], figure), "range": read["range"],
           "pitched": read["pitched"], "figure": figure, "loops": loops, "beat_line": beat_line,
           "bass": reading.bass_line(song, read["cents"]), "peak": reading.peak(song, words, sections), "dips": reading.dips(song),
           "bar_groups": [[a, g] for (a, _), g in zip(sung_bars, anchors.sound_groups(song, sung_bars))],
           "line_groups": anchors.sound_groups(song, _spans(folder, song, phrases))}
    part = path.with_suffix(f".{os.getpid()}.part")
    try:
        part.write_text(json.dumps(out), encoding="utf-8")
        part.replace(path)
    except OSError:                              # a folder that cannot be written is read again next time
        pass
    return out


def song_of(folder: str | Path) -> tuple[deck_song.DeckSong, dict]:
    """``(the booth's song on the corrected grid, how it was corrected)``: what everything that counts bars of this song
    must use, never the folder's own ``beat0``."""
    song = deck_song.load(folder)
    grid = reading.grid_fit(song)
    if grid["applied"]:
        song = replace(song, beat0=max(0, song.beat0 + int(round(grid["shift_ms"] * song.rate / 1000))))
    return song, grid


def alone_stretches(sung: list[bool], voice_db: list[float], parts: dict[str, list[float]]) -> list[list]:
    """``[[from, to, part]]`` (bars from 1, ``to`` not in it): ``BARE_LEAST`` bars or more with no singing where a part is
    within ``BARE_PART_DB`` of its own loudest four bars. ``sung``: whether a phrase lies in each bar; ``voice_db`` and
    ``parts``: the level of each bar. The first and last four bars count only where there is nothing else. ``parts``
    in the order that wins where two of them hold the same bars."""
    sung, voice, bars = np.asarray(sung, bool), np.asarray(voice_db, float), len(sung)
    middle = float(np.median(voice[sung])) if sung.any() else np.inf
    quiet = ~sung & (voice <= middle - BARE_VOICE_DB)

    def runs(inner: bool) -> list[list]:
        out: list[list] = []
        for part, db in parts.items():
            power = 10 ** (np.asarray(db, float) / 10)
            loud = 10 * np.log10(max(power[i:i + 4].mean() for i in range(max(bars - 3, 1))) + 1e-30)
            ok = quiet & (np.asarray(db, float) >= loud - BARE_PART_DB)
            if inner:
                ok[:4] = ok[-4:] = False
            edges = np.flatnonzero(np.diff(np.concatenate([[0], ok.astype(np.int8), [0]])))
            for a, b in zip(edges[::2].tolist(), edges[1::2].tolist()):
                if b - a >= BARE_LEAST and sum(max(0, min(b + 1, y) - max(a + 1, x)) for x, y, _ in out) < (b - a) / 2:
                    out.append([a + 1, b + 1, part])
        return sorted(out)

    return runs(True) or runs(False)


def _alone(song: deck_song.DeckSong, phrases: list) -> list[list]:
    """``alone_stretches`` of a song: its voice stem, and its melody and music parts."""
    def levels(stem: str) -> list[float]:
        out = []
        for k in range(1, song.bars + 1):
            x = song.read(stem, int(round(song.at(k))), int(round(song.at(k + 1))))
            out.append(10 * np.log10(float(np.mean(np.square(x))) + 1e-12) if len(x) else -120.0)
        return out

    sung = [sum(max(0.0, min(b, k + 1) - max(a, k)) for a, b in phrases) >= 0.25 for k in range(1, song.bars + 1)]
    parts = {"melody": levels("other")}
    if "instrumental" in song.audio and "beat_bass" in song.audio:
        parts["music"] = levels("music")
    return alone_stretches(sung, levels("vocals"), parts)


def _returning(song: deck_song.DeckSong, sung: list) -> dict | None:
    """The passage sung most often (``tunes.most_sung``) with ``heard``: the returns the voice stem witnesses as sung."""
    got = tunes.most_sung(sung)
    if not got:
        return None
    voice = song.read("vocals", 0, len(song.audio["vocals"]))
    edge = [min(max(int(round(song.at(1 + k / tunes.STEPS))), 0), len(voice)) for k in range(len(sung) + 1)]
    level = [10 * np.log10(float(np.mean(np.square(voice[a:b]))) + 1e-12) if b > a else -120.0 for a, b in zip(edge, edge[1:])]
    return {**got, "heard": tunes.witnessed(got, sung, level)}


def load(folder: str | Path) -> Material:
    folder = Path(folder)
    song, grid = song_of(folder)
    for name in ("lead", "backing"):             # a voice split in two, where someone made one
        if (folder / f"{name}.npy").is_file():
            song.audio[name] = np.load(folder / f"{name}.npy", mmap_mode="r")
    has = {"voice": True, "music": "instrumental" in song.audio and "beat_bass" in song.audio, "melody": True, "drums": True,
           "bass": True, "lead": "lead" in song.audio, "backing": "backing" in song.audio}
    sections = _sections(folder, song) or anchors.block_sections(song)
    words = _words(folder, song)
    read = _read(folder, song, sections, words)
    return Material(folder, song, song.bpm, song.bars, [p for p in score.PARTS if has[p]], read["tunes"], read["chords"],
                    read["key"], int(read["cents"]), sections, words, read["phrases"], read["mode"], _maqam(read["mode"]),
                    read["range"], read["pitched"], read["figure"], read["loops"],
                    anchors.lyric_map(words, _spans(folder, song, read["phrases"]), read["line_groups"]), read["bar_groups"],
                    read["beat_line"], read["bass"], read["peak"], read["dips"], grid, read["clean"], song.rate,
                    doubtful=read["doubtful"], degrees=read["degrees"], returning=read["returning"], alone=read["alone"])
