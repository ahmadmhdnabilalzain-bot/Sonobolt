"""Build-ups (DJAI-683): the bars before a drop, nine kinds, each 4, 8 or 16 bars, as parts of a score.

The shape is the one measured on released remixes: the beat keeps running while its lows leave step by step, something
doubles or opens or swells on top of it, then a hole of half a bar (a 4 bar build) or a bar, where the beat stops and only
the tails, a reverse hit or a thrown word carry into the drop.

The beat is the score's own where it is given (``beat``: its drum tracks), else the style's kit; a build writes no bass.

A build is a body (its kind) and a few effects off a shelf. ``need_different`` says when two builds of one remix are too
alike, ``builds_in`` reads the builds of a finished score back from the ``why`` marks. Nobody has heard any of them.
"""
from __future__ import annotations

import math
import re

from . import pattern_tools as pt, sound_registry
from .drum_kits import levels
from .score import midi

LENGTHS = (8, 12, 16)                       # never under 8 (the owner): a shorter lift is a fill or a transition, not a build
GENTLE = ("afro_house", "amapiano")          # no snare roll and no impact unless asked
KINDS = {
    "snare": "a snare or clap roll that doubles, quarters to thirty-seconds",
    "hand_drums": "a darbuka or frame drum roll that doubles",
    "toms": "a tom roll that doubles, the low tom marking the bars",
    "chord_pulse": "the chord pulsing faster and faster while its filter opens",
    "swell": "strings or a pad held, swelling and opening",
    "riff": "the song's own riff or hook coming through an opening filter",
    "loop": "the singer's line looped every 2 bars, then 1, a half, a quarter",
    "held_word": "the end of the sung line, shorter and shorter, into a room that grows",
    "tease": "short drum calls and answers that crowd up, with the start of the sung line if one is given",
    "widen_then_alone": "no beat: the music opens wide under a rising noise, then for the last bar closes narrow, loses its lows "
                        "and leaves the sung line alone in front",
    "climb_shaker": "16 bars: a drum roll that doubles, a shaker in sixteenths climbing out of the beat, a snare roll for the "
                    "last six and one silent beat",
    "climb_hats": "16 bars: open hats off the beat then in eighths, claps that double and congas in sixteenths climbing while "
                  "the kick steps back, and one silent beat",
}
LONG = ("climb_shaker", "climb_hats")        # made for 16 bars (the amapiano builder's two shapes)
NO_BASS = "no bass: released remixes take it out before the drop"      # what a build section's "why" says
QUIET = ("widen_then_alone",)                # no running beat: one of a remix's two builds, beside one that drives
NEEDS = {"riff": "tune", "loop": "voice", "held_word": "voice", "widen_then_alone": "voice", "chord_pulse": "chords", "swell": "chords"}
LOOP_SPANS = {12: (4, 4, 2, 2), 8: (2, 2, 1.5, 1.5), 16: (6, 4, 3, 2)}      # bars looped every 2, 1, 1/2, 1/4 bar
EFFECTS = {                                  # each body takes the first that it can of its own list
    "snare": ("noise_riser", "roll_climb", "crash", "reverse_hit", "impact", "sub_drop", "falling_sweep"),
    "hand_drums": ("roll_climb", "reverse_hit", "pitched_riser", "echo_throw", "crash", "falling_sweep"),
    "toms": ("roll_climb", "noise_riser", "sub_drop", "growing_room", "crash", "impact"),
    "chord_pulse": ("pitched_riser", "growing_room", "falling_sweep", "reverse_hit", "crash", "noise_riser"),
    "swell": ("growing_room", "reverse_hit", "sub_drop", "falling_sweep", "crash", "pitched_riser"),
    "riff": ("noise_riser", "echo_throw", "reverse_hit", "impact", "crash", "pitched_riser"),
    "loop": ("echo_throw", "noise_riser", "reverse_voice", "pitched_riser", "falling_sweep", "crash"),
    "held_word": ("reverse_voice", "growing_room", "sub_drop", "reverse_hit", "crash", "falling_sweep"),
    "tease": ("echo_throw", "sub_drop", "impact", "reverse_hit", "noise_riser", "crash"),
    "widen_then_alone": ("crash", "reverse_hit"),
    "climb_shaker": ("echo_throw", "sub_drop", "crash", "falling_sweep"),
    "climb_hats": ("echo_throw", "crash", "falling_sweep", "impact"),
}
LOWS = (120, 130, 140, 160, 180)             # the beat's high-pass in the "early" shape: out from the first bar, and a little further
# how the low end goes. Seven released remixes read bar by bar, 18 drops: the bass is out before every one, 2 to 30 bars
# (median 8). "early": for all of the build. "late": the last two bars, for a short or a second build. "stays": only when
# asked, with a reason.
SHAPES = ("early", "late", "stays")
DOWN = {"kick": 9, "clap": 0, "hat": 6}       # dB the beat sits under its kit's usual level, so the drop comes in louder
BED, BODY = 6, -1                            # dB of the bed and of every body track, set by measuring on one song
_EVEN = {"kind": "compressor", "threshold_db": -22, "ratio": 8, "attack_ms": 15, "release_ms": 120}      # the song's own music
_HOW = {"voice": " (voice_line [from, to] of the loops tool, or voice_bar, in song bars)", "tune": " (\"hook\" or \"riff\")",
        "chords": " (the song's own chords under the build, [[remix bar, name]]: a build takes no new harmony)"}
_MARK = re.compile(r"^build@([\d.]+) (\w+) \| ([\w ]+):")
_MADE = {"club": ("kick.punch", "clap.club", "hat.closed"), "afro_house": ("kick.afro", "snare.rim", "shaker.soft"),
         "amapiano": ("kick.afro", "snare.rim", "shaker.soft")}
_BEAT = {"kick": "X...X...X...X...", "clap": "....X.......X...", "hat": "x.o.x.o.x.o.x.o."}
_SOFT_BEAT = {**_BEAT, "hat": "xgogxgogxgogxgog"}
_PIECE = {"kick": "kick", "snare": "clap", "hats": "hat", "percussion": "perc"}     # a drum's role -> its place in the beat
_NAMED = {"kick": "kick", "clap": "clap", "snare": "clap", "hat": "hat", "openhat": "hat", "ride": "hat", "shaker": "hat", "perc": "perc"}
_CARRIED = ("role", "values", "swing", "pan", "strip", "choke", "nudge_ms", "groove", "sends")      # of a drum track of the score's
_ROLL = {1: "x...x...x...x...", 2: "x.x.x.x.x.x.x.x.", 4: "x" * 16, 8: "x" * 32}


def _first(*names: str) -> str:
    """The first of these sounds that this machine can play (the last is a made one)."""
    known = sound_registry.sounds()
    return next((n for n in names[:-1] if n in known and known[n].ready()), names[-1])


def _tonic(key: str) -> tuple[int, str]:
    name, _, mode = key.strip().partition(" ")
    return int(midi(f"{name}3")) % 12, mode.strip() or "major"


def chords_under(song_chords: list, music_bar: float, from_bar: float, bars: int) -> list | None:
    """The song's own chords (``[[song bar, name]]``) that sound in ``bars`` bars from ``music_bar``, moved to the remix bars
    from ``from_bar``; None where none was read there."""
    rows = sorted(song_chords or [], key=lambda c: c[0])
    before = [c for c in rows if c[0] <= music_bar][-1:]
    here = before + [c for c in rows if music_bar < c[0] < music_bar + bars]
    if not any(name != "N" for _, name in here):
        return None
    return [[round(from_bar + max(at - music_bar, 0), 3), name] for at, name in here]


def _stages(a: float, b: float) -> list[tuple[float, float]]:
    """Four stretches from a to b, each shorter than the one before, cut on beats."""
    cuts = [a] + [a + round((b - a) * share * 4) / 4 for share in (0.4, 0.7, 0.85)] + [b]
    return list(zip(cuts, cuts[1:]))


def _newest(name: str) -> str:
    """The sound that takes this one's place on this machine, where the registry says so."""
    return getattr(sound_registry, "current", lambda same: same)(name)


def _short(x: float) -> float | int:
    return int(x) if x == int(x) else round(x, 2)


def _clip_bars(a: float, b: float) -> int:
    return max(math.ceil(b - a - 1e-9), 1)


def _piece_of(track: dict) -> str | None:
    """The place a track of the score has in its beat (kick, clap, hat, perc); None where it is no drum."""
    if "part" in track or _MARK.match(str(track.get("why", ""))):            # the song itself, or an earlier build's own
        return None
    sound = str(track.get("sound", ""))
    known = sound_registry.sounds().get(sound)
    role = track.get("role") or (known.role if known else None)
    if role:
        return _PIECE.get(role)
    return _NAMED.get(sound.split(".")[0].removeprefix("kit").strip() or sound.rsplit("_", 1)[-1])


def _groove_of(track: dict, before: float) -> dict | None:
    """The clip a drum track plays going into the build: of those that start before it, the last that is not a short fill."""
    if "pattern" in track:
        return {"pattern": track["pattern"]}
    clips = [p for p in track.get("play") or [] if "pattern" in p or "hits" in p]
    earlier = sorted((p for p in clips if p.get("from", 1) < before), key=lambda p: p.get("to", before))
    lasting = [p for p in earlier if p.get("to", before) - p.get("from", 1) >= 2]
    found = (lasting or earlier or clips or [None])[-1]
    return {k: v for k, v in found.items() if k not in ("from", "to")} if found else None


def _own_beat(beat: list, before: float) -> list[tuple[str, dict, dict]]:
    """``(place, what the track carries over, its clip)`` for every drum track of ``beat``."""
    out = []
    for track in beat:
        piece, clip = _piece_of(track), _groove_of(track, before)
        if piece and clip:
            out.append((piece, {k: track[k] for k in ("sound", "level", *_CARRIED) if k in track}, clip))
    if not out:
        raise ValueError("beat is the drum tracks of your score (kick, clap or snare, hats, percussion), each with its "
                         "sound and its pattern or play: none of these is one")
    return out


def grooves(beat: list, before: float) -> list[dict]:
    """``beat`` cut to what each drum plays going into remix bar ``before``, so that it can be laid anywhere."""
    return [{**one, "play": [{**clip, "from": 1, "to": 9999}]} for _, one, clip in _own_beat(beat, before)]


def _line(voice_line, voice_bar) -> tuple[float, float] | None:
    """``(song bar it starts on, song bar it ends on)`` of the sung line given, or None."""
    if voice_line is None:
        return (voice_bar, voice_bar + 2) if voice_bar else None
    try:
        a, b = (voice_line.get("start", voice_line["from"]), voice_line["to"]) if isinstance(voice_line, dict) else voice_line
    except (KeyError, TypeError, ValueError):
        a, b = 1, 0
    if not b > a >= 1:
        raise ValueError("voice_line is [from, to] in song bars, or a line of the loops tool")
    return a, b


class _Build:
    def __init__(self, kind, start, bars, style, key, effects, line, tune, chords, music_bar, shape, beat, later=False):
        self.later = later                                          # a remix's third build or a further one
        self.own = _own_beat(beat, start) if beat else None
        if self.own and sum(piece == "clap" for piece, _, _ in self.own) > 1:
            most = levels(style)["clap"]            # claps layered for a drop held a build up to it: here at the kit's own level
            self.own = [(piece, {**one, "level": min(one.get("level", 0), most)} if piece == "clap" else one, clip)
                        for piece, one, clip in self.own]
        self.kind, self.start, self.style, self.key, self.music_bar, self.shape = kind, start, style, key, music_bar, shape
        self.drop = start + bars
        from . import styles                                          # a style that has build rules asks a silent end
        self.silent = style in styles.names() and bool(styles.style(style).rules.get("build_bars"))
        self.silent = self.silent or kind in LONG
        self.end = self.drop - (0.25 if kind in LONG else 1)              # the hole, or the bar of the voice alone
        self.bars, self.effects, self.line, self.tune, self.chords = bars, effects, line, tune, chords
        self.voice_bar = line[0] if line else None
        self.tracks, self.fx, self.chops, self.bodies = [], [], {}, []

    def mark(self, ingredients: str, words: str) -> str:
        return f"build@{self.start:g} {self.kind} | {ingredients}{' later' if self.later else ''}: {words}"

    def track(self, name, sound, ingredients, words, *plays, **more):
        self.tracks.append({"name": f"b{self.start:g} {name}", "sound": sound, "why": self.mark(ingredients, words), **more,
                            "play": list(plays)})
        return self.tracks[-1]

    def effect(self, kind, ingredient, words, **where):
        self.fx.append({"kind": kind, **where, "why": self.mark(ingredient, words)})

    def own_music(self, name: str, ingredient: str, words: str, **more):
        """The song's own "music" part from ``music_bar``, as long as the build: no new chords are written."""
        long = self.drop - self.start
        self.tracks.append({"name": f"b{self.start:g} {name}", "part": "music", "why": self.mark(ingredient, words), **more,
                            "play": [{"take": [self.music_bar, self.music_bar + long], "at": self.start}]})

    def chop(self, tag: str, bar: float, beats: float, ingredient: str) -> str:
        name = f"b{self.start:g}{tag}"
        self.chops[name] = {"part": "voice", "from": bar, "beats": beats, "root": "A3", "why": self.mark(ingredient, "the singer")}
        return f"chop.{name}"

    def body(self, name, sound, words, *plays, **more):
        """A track of the body: it takes the room and the climb that the effects ask of it."""
        tags = " ".join([self.kind] + [e for e in ("growing_room", "roll_climb") if e in self.effects])
        more["level"] = more.get("level", 0) + BODY
        track = self.track(name, sound, tags, words, *plays, **more)
        most = -6 if "growing_room" in self.effects else -12        # never dry: every build's room opens
        track.setdefault("moves", {})["hall"] = [[self.start, -30], [self.end, most, "slow"]]
        self.bodies.append(track)
        return track

    def cut_body(self):
        """The body stops dead at the hole: a hit made just before it would else ring through."""
        for track in self.bodies:
            points = track.setdefault("moves", {}).get("level") or [[self.start, 0]]
            points = [[self.end - 0.01, *p[1:]] if p[0] >= self.end else p for p in points]
            track["moves"]["level"] = points + [[self.end, -60, "hold"]]

    def lows(self) -> list | None:
        """The high-pass that takes the low end away, as the shape has it; None where the bass stays."""
        b, e = self.start, self.end
        if self.shape == "stays":
            return None
        if self.shape == "late":                                     # the last bar before the hole and the hole
            return [[b, 30], [round(max(e - 1, b), 3), 150, "hold"], [round(e - 0.4, 3), 300, "hold"]]
        step = (e - b) / len(LOWS)                                   # early: out from the start
        return [[round(b + i * step, 3), hz] + (["hold"] if i else []) for i, hz in enumerate(LOWS)]

    def thinned(self) -> dict:
        """The moves of something whose low end leaves with the kick's."""
        return {"highpass": self.lows()} if self.lows() else {}

    def spans(self, a: float, b: float) -> list[tuple[float, float, str]]:
        """``(from, to, chord)`` of the song's chords between two remix bars; [] where none were given."""
        rows = sorted(self.chords or [], key=lambda c: c[0])
        ends = [r[0] for r in rows[1:]] + [b]
        out = [(a if k == 0 else max(at, a), min(end, b), name) for k, ((at, name), end) in enumerate(zip(rows, ends))]
        return [(x, y, name) for x, y, name in out if y > x and name != "N"]

    def held(self, style: str, **voicing) -> list[dict]:
        """One long chord a stretch of the song's chords, from the build's start to its drop."""
        return [{"notes": [[1, 1, _short((y - x) * 16), p] for p in pt.voice_chord(name, style, **voicing)],
                 "bars": _clip_bars(x, y), "from": x, "to": y} for x, y, name in self.spans(self.start, self.drop)]

    # ---- the running beat and the bed under it ---------------------------------------------------------------------------------------------

    def pieces(self) -> list[tuple[str, dict, dict]]:
        """The drums of the running beat: the score's own, or the style's kit with a plain pattern."""
        if self.own:
            return self.own
        kit = {"afro_house": "afro"}.get(self.style, self.style)
        patterns = _SOFT_BEAT if self.style in GENTLE else _BEAT
        return [(piece, {"sound": _first(f"kit.{kit}_{piece}", fallback), "level": levels(kit)[piece]}, {"pattern": patterns[piece]})
                for piece, fallback in zip(("kick", "clap", "hat"), _MADE.get(self.style, _MADE["club"]))]

    def backbeat(self, otherwise: str) -> dict:
        """The score's own clap or snare (its sound, values and level), for the rolls and the thrown hit; else ``otherwise``."""
        found = next((one for piece, one, _ in self.own or [] if piece == "clap"), {"sound": otherwise})
        return {"level": 0, **{k: found[k] for k in ("sound", "values", "level") if k in found}}

    def beat(self):
        run = self.drop if self.shape == "stays" else self.end       # a low end that stays runs into the drop
        seen: dict[str, int] = {}
        main = next((one["sound"] for piece, one, _ in self.pieces() if piece == "hat"
                     and not any(w in one["sound"] for w in ("open", "ride"))), None)
        for piece, one, clip in self.pieces():
            seen[piece] = seen.get(piece, 0) + 1
            moves = self.thinned() if piece == "kick" else {}
            plays = [{**clip, "from": self.start, "to": run}]
            if piece == "hat":
                moves = {"level": [[self.start, -12], [self.end, 4 if not self.music_bar else -4]]}
                if one["sound"] == main and seen[piece] == 1:             # the hats double over the last quarter
                    turn = _stages(self.start, self.end)[2][0]
                    plays = [{**plays[0], "to": turn}, {"pattern": "x" * 16, "from": turn, "to": run}]
            more = {k: v for k, v in one.items() if k not in ("sound", "level")}
            self.track(f"beat {piece}{seen[piece] if seen[piece] > 1 else ''}", one["sound"],
                       f"beat lows_{self.shape}" if piece == "kick" else "beat", "the running beat", *plays,
                       level=one.get("level", 0) - DOWN["hat" if piece == "perc" else piece], **more,
                       **({"moves": moves} if moves else {}))
        fall = [] if self.shape == "stays" else [[self.end, -6, "hold"]]
        moves = {"lowpass": [[self.start, 600], [self.drop, 14000, "slow"]], "level": [[self.start, 0], *fall]}
        words = "the music runs on"
        if self.music_bar:                                           # its own low end leaves with the kick's
            fall = [] if self.shape == "stays" else [[self.end, -4, "hold"]]
            self.own_music("bed", "beat", words, level=BED, strip=[_EVEN],
                           moves={"level": [[self.start, -1], [self.end, 0], *fall],
                                  "lowpass": [[self.start, 700], [self.drop, 5500, "slow"]], **self.thinned()})
        elif self.spans(self.start, self.drop):                      # the song's chords on a pad of ours; none read, none
            self.track("bed", "pad.warm", "beat", words, *self.held("close", low="C3"), moves=moves, level=BED)
        if "noise_riser" not in self.effects:      # something always rises (a roll is not in every kind)
            self.effect("riser", "beat", "a quiet climb of noise", **{"from": self.start + (self.end - self.start) / 2,
                                                                      "to": self.end}, level=-4)

    # ---- bodies -------------------------------------------------------------------------------------------------------

    def _roll(self, name, sound, words, ramp=(-1, -6), highpass=False, **more):
        """Quarters, eighths, sixteenths, thirty-seconds; the last two climb in pitch when the shelf says so."""
        plays = []
        for i, ((a, b), per) in enumerate(zip(_stages(self.start, self.end), (1, 2, 4, 8))):
            if i < 2 or "roll_climb" not in self.effects:
                plays.append({"pattern": _ROLL[per], "from": a, "to": b})
                continue
            count = int(round((b - a) * 4 * per))
            rows = []
            for k in range(count):
                at, done = k * 4 / per, (i - 2 + k / count) / 2          # sixteenths into the stretch; share of the climb
                rows.append([int(at // 16) + 1, _short(at % 16 + 1), round(0.6 + 0.4 * done, 2), round(7 * done)])
            plays.append({"hits": rows, "bars": _clip_bars(a, b), "from": a, "to": b})
        moves = {"level": [[self.start, ramp[0]], [self.end, ramp[1]]]}
        self.body(name, sound, words, *plays, moves={**moves, **self.thinned()} if highpass else moves, **more)

    def snare(self):
        one = self.backbeat("snare.rim" if self.style in GENTLE else "snare.tight")
        self._roll("roll", words=KINDS["snare"], role="percussion", **one)

    def hand_drums(self):
        self._roll("roll", _first("hit.darbuka_tek", "perc.frame_tek"), KINDS["hand_drums"])
        self.body("dum", _first("hit.darbuka_dum", "perc.frame_doum"), "marks each bar",
                  {"pattern": "X.......x.......", "from": self.start, "to": self.end}, level=-2,
                  moves=self.thinned())

    def toms(self):
        self._roll("roll", "perc.tom_mid", KINDS["toms"], ramp=(-1, -6), highpass=True)
        self.body("low tom", "perc.tom_low", "marks each bar", {"pattern": "X.........x.....", "from": self.start, "to": self.end},
                  level=-3, moves=self.thinned())

    def tease(self):
        figures = ("..............x.", "......x.......xx", "..x...x...xx..xx", "x.xxx.xxx.xxxxxx")
        for name, sound, shift in (("call", "perc.conga_low", 0), ("answer", "perc.conga_high", 3)):
            plays = [{"pattern": f[-shift:] + f[:-shift] if shift else f, "from": a, "to": b}
                     for f, (a, b) in zip(figures, _stages(self.start, self.end))]
            self.body(name, sound, KINDS["tease"], *plays, moves={"level": [[self.start, -4], [self.end, -4]], **self.thinned()})
        if self.line:
            self.sung("line", self.line[0], min(2, self.line_beats()), echo=-6, hall=-10)["level"] -= 3

    def chord_pulse(self):
        plays = []
        first, second, third, last = _stages(self.start, self.end)
        for (a, b), every in ((first, 4), ((second[0], third[1]), 2), (last, 1)):
            for x, y, name in self.spans(a, b):
                notes = [[1, s + 1, _short(every * 0.7), p] for s in range(0, 16, every) for p in pt.voice_chord(name, "open")]
                plays.append({"notes": notes, "bars": 1, "from": x, "to": y})
        sound = _newest("chords.supersaw")
        tone = "brightness" if "brightness" in sound_registry.sounds()[sound].params else "bright"
        # to +7, most of it early: this holds the level when a sung line ends mid-build and when the kick's lows leave
        climb = [[self.start, -10], [self.end, 7, "fast"]]
        self.body("pulse", sound, KINDS["chord_pulse"], *plays,
                  moves={f"values.{tone}": [[self.start, 0.05], [self.end, 0.9, "slow"]], "level": climb})

    def swell(self):
        plays = [{**p, "to": min(p["to"], self.end)} for p in self.held("open") if p["from"] < self.end]
        self.body("swell", _first("strings.section", "pad.warm"), KINDS["swell"], *plays,             # width: 2.2 dB lost in mono at 1
                  moves={"lowpass": [[self.start, 400], [self.end, 14000, "slow"]], "level": [[self.start, -10], [self.end, 1]],
                         "width": [[self.start, 0.5]]})

    def riff(self):
        self.body("riff", _newest("lead.pluck"), KINDS["riff"], {"tune": self.tune, "from": self.start, "to": self.end},
                  moves={"lowpass": [[self.start, 350], [self.end, 14000, "slow"]], "level": [[self.start, -6], [self.end, 1]]})

    # ---- the two 16 bar climbs: the top starts far under the beat and ends on it ----------------------------------------

    def kit_sound(self, piece: str, otherwise: str) -> str:
        return _first(f"kit.{ {'afro_house': 'afro'}.get(self.style, self.style) }_{piece}", otherwise)

    def climb_shaker(self):
        self.hand_drums()
        b, d = self.start, self.drop
        layer = self.track("shaker", self.kit_sound("shaker", "shaker.soft"), self.kind, "climbs out of the beat",
                   {"pattern": "x" * 16, "from": b, "to": d}, role="hats", level=11,
                   moves={"level": [[b, -18], [b + 4, -5, "fast"], [self.end, 0]]})
        self.bodies.append(layer)                                      # it stops at the silent beat with the rest
        self.effect("snare_roll", self.kind, "the last six bars", **{"from": d - 6, "to": self.end}, level=6)
        self.effect("riser", self.kind, "noise climbing the whole way", **{"from": b, "to": self.end}, level=15)

    def climb_hats(self):
        if self.spans(self.start, self.drop):
            self.chord_pulse()
        b, d, e = self.start, self.drop, self.end
        self.track("open hat", self.kit_sound("openhat", "hat.open"), self.kind, "off the beat, then eighths",
                   {"pattern": "..x...x...x...x.", "from": b, "to": b + 4}, {"pattern": "x.x.x.x.x.x.x.x.", "from": b + 4, "to": d},
                   role="hats", level=12, moves={"level": [[b, -16], [d - 4, -6, "fast"], [e, 3]]})
        clap = self.backbeat(self.kit_sound("clap", "clap.tight"))
        clap.pop("level")
        self.track("claps", clap.pop("sound"), self.kind, "doubling",
                   {"pattern": "....x.......x...", "from": b, "to": b + 4}, {"pattern": "x...x...x...x...", "from": b + 4, "to": d - 2},
                   {"pattern": "x.x.x.x.x.x.x.x.", "from": d - 2, "to": d}, role="snare", level=3,
                   moves={"level": [[b, -12], [e, -2, "fast"]]}, **clap)
        self.track("congas", self.kit_sound("perc", "perc.conga_high"), self.kind, "in sixteenths",
                   {"pattern": "x.xxx.xxx.xxx.xx", "from": b, "to": d}, role="percussion", level=10,
                   moves={"level": [[b, -16], [d - 4, -5, "fast"], [e, 3]]})
        self.bodies += self.tracks[-3:]                               # the three layers stop at the silent beat
        for track in self.tracks:
            if track["name"].endswith("beat kick"):
                track["level"] -= 9
        self.effect("riser", self.kind, "noise climbing the whole way", **{"from": b, "to": e}, level=14)
        self.effect("reverse", self.kind, "swells into the silent beat", at=e, level=0)

    def line_beats(self) -> float:
        return float(min(max(round((self.line[1] - self.line[0]) * 4), 1), 8))

    def sung(self, name: str, bar: float, beats: float, echo: float, hall: float):
        """The sung cut, again every 2 bars, 1, a half, a quarter; opening, and wetter toward the hole."""
        sound = self.chop(name[0], round(bar, 3), beats, self.kind)
        plays, at = [], self.start
        for span, every in zip(LOOP_SPANS[self.bars], (32, 16, 8, 4)):
            plays.append({"hits": [[1, s + 1, 0.9] for s in range(0, 16, every)], "bars": max(every // 16, 1),
                          "from": at, "to": at + span})
            at += span
        track = self.body(name, sound, "the sung line, shorter and shorter", *plays, choke=f"b{self.start:g} voice",
                          role="voice", level=-6)
        opening = {"lowpass": (900, 16000), "echo": (-30, echo), "hall": (-30, hall)}
        track.setdefault("moves", {}).update({what: [[self.start, low], [self.end, high, "slow"]]
                                              for what, (low, high) in opening.items()})
        return track

    def loop(self):
        self.sung("loop", self.line[0], self.line_beats(), echo=-8, hall=-12)

    def held_word(self):
        beats = min(4.0, self.line_beats())
        track = self.sung("word", self.line[1] - beats / 4, beats, echo=-8, hall=-4)
        track["fx"] = [{"kind": "reverb.drop", "at": max(self.end - 2, self.start), "beats": 4 * min(2, self.end - self.start),
                        "level": -6}]

    # ---- the quiet form ------------------------------------------------------------------------------------------------

    def widen_then_alone(self):
        """Measured on one released remix: the music holds its level, widens and brightens under a soft noise; in the last full
        bar it closes narrow and loses its lows, and a sung line stands in front; the drop is wide again and much louder."""
        b, last, d = self.start, self.end, self.drop
        def widening(most: float) -> list:
            return [[b, 1.0], [last, most, "slow"], [last, 0.7, "hold"]]

        cut = {"stays": [], "late": [[b, 30], [last, 65], [last, 95, "hold"]], "early": [[b, 120]]}[self.shape]
        thin = {"highpass": cut} if cut else {}
        words = f"lows_{self.shape}: opens wide, then closes"
        wide = {"kind": "widen", "side_db": -2, "above_hz": 300}      # a narrow part has no side for a width move to open
        room = {"hall": [[b, -30], [last, -10, "slow"]]}
        if self.music_bar:
            self.own_music("music", f"{self.kind} lows_{self.shape}", words, strip=[_EVEN, wide], level=BED - 6,
                           moves={"width": widening(1.45), **thin, **room, "level": [[b, 0], [last, -2.5, "hold"]]})
        else:
            clean = {"kind": "eq", "highpass": 150}
            self.track("pad", "pad.warm", self.kind, words, *self.held("spread"), level=-0.5, sends={"hall": -12},
                       strip=[clean, wide], moves={"width": widening(1.45), **thin, **room, "level": [[b, 0], [last, -7, "hold"]]})
            self.track("wide", _newest("chords.supersaw"), self.kind, words, *self.held("open", low="C3"), level=-1.5,
                       sends={"hall": -8}, strip=[clean, wide],
                       moves={"width": widening(1.45), **thin, **room, "lowpass": [[b, 11000], [last, 18000]],
                              "level": [[b, -4], [last, 0], [last, -8, "hold"]]})
        self.effect("riser", f"{self.kind} lows_{self.shape}", "a soft noise rising from nothing", **{"from": b, "to": last}, level=-23)
        sound = self.chop("s", round(self.line[0], 3), min(4.0, self.line_beats()), self.kind)
        self.track("alone", sound, self.kind, "the sung line, alone in front",
                   {"hits": [[1, 1, 1.0]], "bars": 1, "from": last, "to": d}, role="voice", level=-14)

    def throw(self, ingredient: str):
        """The last word (a hit where there is none), left behind as an echo into the hole."""
        hit = {"sound": self.chop("t", self.voice_bar, 1, ingredient)} if self.voice_bar else self.backbeat("clap.big")
        self.track("throw", hit.pop("sound"), ingredient, "the last word, left behind as an echo",
                   {"pattern": "x...............", "from": self.end - 0.25, "to": self.drop}, level=-6 + hit.pop("level", 0),
                   fx=[{"kind": "delay.dub", "at": self.end - 0.25, "beats": 8, "level": -12}], **({"role": "voice"} if self.voice_bar else hit))

    # ---- the shelf ----------------------------------------------------------------------------------------------------

    def shelf(self):
        b, e, d = self.start, self.end, self.drop
        for name in self.effects:
            if name == "noise_riser":
                self.effect("riser", name, "noise and tone climbing in key, stops at the hole", **{"from": b, "to": e},
                            level=-5 if self.style in GENTLE else -1)
            elif name == "pitched_riser":
                pc, mode = _tonic(self.key)
                steps = [c / 100 for c in pt.SCALES.get(mode, pt.SCALES["minor"])]
                each = 16 if e - b > 8 else 8                           # a long build climbs a step a bar
                notes = [[k * each // 16 + 1, k * each % 16 + 1, each, int(48 + pc + 12 * (k // len(steps)) + steps[k % len(steps)]), 0.7]
                         for k in range(int((e - b) * 16 // each))]
                notes = [[*n[:3], min(n[3], 88), n[4]] for n in notes]
                self.track("riser tone", _newest("lead.pluck"), name, "up the scale, a step each half bar",
                           {"notes": notes, "bars": _clip_bars(b, e), "from": b, "to": e},
                           moves={"level": [[b, -14], [e, -4]], "width": [[b, 0.65]]})    # 1.2 dB lost in mono at its own
            elif name == "reverse_hit":
                self.effect("reverse", name, "swells through the hole into the drop", at=d - 0.25 * self.silent, level=-4)
            elif name == "reverse_voice":
                sound = self.chop("r", self.voice_bar, 1, name)
                self.track("reverse voice", sound, name, "a word sucked backwards through the hole",
                           {"pattern": "x...............", "from": e, "to": d}, role="voice", level=-3,
                           fx=[{"kind": "delay.reverse", "at": e, "beats": 4 * (d - e), "time": 0.5, "level": -5}])
            elif name == "echo_throw":
                self.throw(name)
            elif name == "falling_sweep":
                self.effect("downlifter", name, "falls away after the drop begins", **{"from": d, "to": d + 2}, level=-8)
            elif name == "sub_drop":
                note = 33 + (_tonic(self.key)[0] - 33) % 12
                self.track("sub drop", "bass.808", name, "one long falling sub on the drop's first beat",
                           {"notes": [[1, 1, 14, note, 1.0]], "bars": 1, "from": d, "to": d + 1}, role="fx")   # no bass line
            elif name == "crash":
                self.effect("crash", name, "lands the drop", at=d, level=-4)
            elif name == "impact":
                self.effect("impact", name, "the landing's weight", at=d, level=-4)


def _effects(kind: str, style: str, line, not_like: set, seed: int) -> list[str]:
    able = [e for e in EFFECTS[kind] if not (e == "reverse_voice" and not line) and not (e == "impact" and style in GENTLE)]
    turn = seed % len(able)
    able = able[turn:] + able[:turn]
    return sorted(able, key=lambda e: e in not_like)[:3 if style in GENTLE else 4]


def _layers(tracks: list, effects: list, most: int) -> tuple[list, list]:
    """``tracks`` with at most ``most`` tonal layers of ours (chords, a pad, the riff: pitched notes of our own; the song's
    takes are not counted), and ``effects`` without the pitched riser where its tone had to go. The kind's own pitched body
    stays first, then the bed, then the riser's tone."""
    known = sound_registry.sounds()
    tonal = [t for t in tracks if "sound" in t and t.get("role", getattr(known.get(t["sound"]), "role", None))
             in ("chords", "texture", "lead") and any("notes" in p or "tune" in p for p in t["play"])]
    rank = lambda t: next((i for i, end in enumerate((" pulse", " swell", " riff", " wide")) if t["name"].endswith(end)),
                          9 if t["name"].endswith(" riser tone") else 5)
    out = sorted(tonal, key=rank)[most:]
    left = [t for t in tracks if t not in out]
    if any(t["name"].endswith(" riser tone") for t in out):
        effects = [e for e in effects if e != "pitched_riser"]
    return left, effects


def build(kind: str | None, from_bar: float, bars: int = 8, style: str = "club", key: str = "A minor", seed: int = 0,
          voice_bar: float | None = None, tune: str | None = None, chords: list | None = None,
          not_like: list | None = None, voice_line: list | dict | None = None, music_bar: float | None = None,
          lows: str | None = None, beat: list | None = None, song_bars: int | None = None, later: bool = False) -> dict:
    """One build from ``from_bar`` to its drop ``bars`` later: ``{"kind", "from", "to", "drop_at", "tracks", "fx", "chops",
    "ingredients", "section_why"}``. ``kind`` None: chosen, among those the material allows and unlike ``not_like`` (an
    earlier build's ingredients). ``beat``: the score's drum tracks, which the build carries on. It writes no bass.
    ``song_bars``: how many bars the song has: ``music_bar`` and the sung line are then held inside it. ``later``: a remix's
    third build or a further one, which may take the low end as an earlier one did."""
    if bars not in LENGTHS:
        raise ValueError(f"a build is 8, 12 or 16 bars, not {bars}: a shorter lift is a fill or a transition (section_turns)")
    if kind in LONG and bars != 16:
        raise ValueError(f"the {kind} build is made for 16 bars")
    line = _line(voice_line, voice_bar)
    if song_bars:
        music_bar = max(1, min(music_bar, song_bars + 1 - bars)) if music_bar else music_bar
        if line:
            start = min(line[0], song_bars)
            line = (start, min(max(line[1], start + 1), song_bars + 1))
    have, seen = {"tune": tune, "voice": line, "chords": chords}, set(not_like or [])
    if kind is None and seen and not seen & set(QUIET) and line and (music_bar or chords):
        kind = QUIET[0]                                          # the second build of a remix: unlike a driving one
    if kind is None:
        able = [k for k in KINDS if (k not in NEEDS or have[NEEDS[k]]) and not (k == "snare" and style in GENTLE) and k not in seen
                and k not in QUIET and (bars == 16 or k not in LONG)]
        able = able or [k for k in KINDS if k not in NEEDS and k not in QUIET and k not in LONG]
        turn = seed % len(able)
        able = able[turn:] + able[:turn]
        kind = min(able, key=lambda k: len(seen & set(_effects(k, style, line, seen, seed))))
    if kind not in KINDS:
        raise ValueError(f"no build kind {kind!r}: {', '.join(KINDS)}")
    if kind in NEEDS and not have[NEEDS[kind]]:
        raise ValueError(f"the {kind} build needs {NEEDS[kind]}" + _HOW[NEEDS[kind]])
    if kind in QUIET and not (music_bar or chords):
        raise ValueError(f"the {kind} build needs music_bar (the song's own music) or chords{_HOW['chords']}")
    if lows is not None and lows not in SHAPES:
        raise ValueError(f"lows is how the low end goes, one of {', '.join(sorted(SHAPES))}, not {lows!r}")
    usual = ("late", "early") if kind in QUIET else ("early", "late")      # the quiet form's own example is late
    shape = lows or next((x for x in usual if f"lows_{x}" not in seen), usual[0])
    effects = _effects(kind, style, line, seen, seed)
    made = _Build(kind, from_bar, bars, style, key, effects, line, tune, chords, music_bar, shape, beat, later)
    if kind not in QUIET:
        made.beat()
    getattr(made, kind)()
    made.cut_body()
    made.shelf()
    if kind not in QUIET and made.line and "echo_throw" not in effects:       # the throw on the last word: never left out
        made.throw("beat")
    if made.silent:
        made.effect("silence", "beat", "the last beat silent, as the style asks", **{"from": made.drop - 0.25, "to": made.drop})
    from . import styles
    if style in styles.names() and (most := styles.style(style).rules.get("build_tonal_layers")):
        made.tracks, effects = _layers(made.tracks, effects, most)
    return {"kind": kind, "from": from_bar, "to": made.drop, "drop_at": made.drop, "tracks": made.tracks, "fx": made.fx,
            "chops": made.chops, "ingredients": [kind, *effects, f"lows_{shape}", *(["later"] if later else [])],
            "section_why": NO_BASS}


def builds_in(score: dict) -> list[dict]:
    """The builds of a score, read back from their marks: ``{"kind", "from", "ingredients"}``, first first."""
    found: dict[tuple[float, str], set[str]] = {}
    items = [*(score.get("tracks") or []), *(score.get("fx") or []), *(score.get("chops") or {}).values()]
    for item in items:
        if mark := _MARK.match(str(item.get("why", ""))):
            found.setdefault((float(mark[1]), mark[2]), set()).update(mark[3].split())
    return [{"kind": kind, "from": at, "ingredients": sorted(words - {"beat"} | {kind})} for (at, kind), words in sorted(found.items())]


def need_different(a: dict, b: dict) -> str | None:
    """None when two builds of one remix are different enough; else the fault in words."""
    one, two = set(a["ingredients"]), set(b["ingredients"])
    if "later" in one | two:      # a third build: only two shapes of the low end are usual, so it may share one
        one, two = ({w for w in s if w != "later" and not w.startswith("lows_")} for s in (one, two))
    both = sorted(one & two)
    where = f"the builds at bar {a['from']:g} and bar {b['from']:g}"
    if a["kind"] == b["kind"]:
        return f"{where} are both the {a['kind']} kind: make the second another kind"
    if shapes := [w for w in both if w.startswith("lows_")]:
        return f"{where} take the low end the same way ({shapes[0][5:]}): give the second another shape"
    if len(both) > min(len(one), len(two)) / 2:
        return f"{where} share {', '.join(both)}: more than half of their ingredients; change the effects of one"
    return None
