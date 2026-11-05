"""What a DJ knows about one song, in one frozen object, each fact saying how sure we are.

``understand(track_dir)`` reads what the pipeline already saved in ``work/tracks/NN`` and ``work/out``. It detects
nothing and reads no audio: a number that was never saved stays ``Fact(None, None, "why")``.

``confidence`` is a measured accuracy from a validation, always global (the method says on what). ``None`` means nothing
validated it. The modules' own per-song numbers (key and chord margins, section and phrase scores, hook score, genre
score) are heuristic and uncalibrated, so they refine nothing: they sit in ``value`` or ``method`` for a rule to read.
Accuracy on outside data is not accuracy on this song. Nothing here says a mix will sound good.

Lyrics: ``Line`` holds words in memory only, hidden from ``repr``. Never write them to a report or a log.
"""
from __future__ import annotations

import json
from bisect import bisect_right
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import NamedTuple

import numpy as np

from ..music.track import music_path
from ..structure.asr_lines import LINE_MAX_TOKENS, _line_spans, _timed_lines, asr_tokens

# Validated figures. Sources: music/chords.py, music/hook.py, structure/asr_lines.py, docs/PROGRESS.md (genre) and
# docs/USER-REQUIREMENTS-LEDGER.md DJAI-077 (chorus).
CHORD_ROOT = 0.71           # GuitarSet players 03-05, solo guitar, not used for tuning
KEY = 0.72                  # same data
KEY_SONGWIDE = 0.47         # same data, the song-wide Krumhansl key in analysis.json
HOOK = 15 / 20              # top section inside the labelled chorus, songs 01-30
GENRE = 13 / 40             # strict, first pass; the tuned 21 of 40 is in-sample and 31-40 read 3 of 10
LINE_START = 0.63           # line-start F1 on 40 songs, in-sample: the DP was fitted on them
CHORUS_REFERENCE = 0.91     # chorus start exact, 16 songs with published labels
CHORUS_ASR = 19 / 28        # chorus start and end right, ASR only, CC corpus

PRESENT_DB = -35.0          # the level genre.QUIET_BAR_DB calls absent, here against the mix's loudest bars

# Findings of ears.stemcheck by the stem they accuse, besides the "x_in_<stem>" codes.
_STEM_CODES = {"drums": {"drums_sung_vs_unsung", "drums_sustained_partials", "chopped_hits", "pre_echo"},
               "melody": {"melody_hit"}, "vocals": {"vocal_floor", "musical_noise"}}
_WHOLE_SET_CODES = {"sum_residual", "drift"}
_NAMED_IN_TITLE_CODES = {"gating", "misaligned", "stem_silent"}


@dataclass(frozen=True)
class Fact:
    """A value and what we know about the value."""
    value: object
    confidence: float | None    # 0-1 where a validation exists; None means unmeasured, never a guess
    method: str                 # what produced it and its known limit


def trust(fact: Fact, floor: float) -> bool:
    """Whether a decision may lean on this fact. Unmeasured is not trusted."""
    return fact.confidence is not None and fact.confidence >= floor


class Section(NamedTuple):
    start_bar: int
    end_bar: int                # exclusive
    label: Fact                 # value None where the label has no evidence behind it


@dataclass(frozen=True)
class Line:
    """One sung line. ``end_bar`` is the bar holding its last word."""
    start_bar: int
    end_bar: int
    start_s: float
    end_s: float
    first_word: str = field(repr=False)
    last_word: str = field(repr=False)


class Hook(NamedTuple):
    start_bar: int
    end_bar: int                # exclusive
    score: float                # 0-100, heuristic
    similar_passages: tuple     # (start_bar, end_bar), the same melody elsewhere


class Key(NamedTuple):
    name: str
    camelot: str | None
    margin: float | None        # heuristic: small means tonally ambiguous
    relative_margin: float | None
    key_changes: int | None


class Genre(NamedTuple):
    family: str
    family_score: float         # ranking number, not a probability
    margin: float
    alternatives: tuple
    rhythm: str                 # step pattern
    rhythm_score: float         # Pearson correlation, not a probability
    tags_used: bool


class StemHealth(NamedTuple):
    clean: bool                 # no finding against this stem
    worst_severity: float       # heuristic 0-1
    findings: tuple             # stemcheck codes
    verdict: str | None = None  # stemcheck's for the whole set of stems: pass, revise or reject


@dataclass(frozen=True)
class Song:
    """Every field but ``track`` is a ``Fact``. Per-bar values have one entry per downbeat, None where nothing was saved."""
    track: str
    tempo: Fact
    meter: Fact
    bars: Fact                  # downbeat seconds
    bar_scores: Fact            # the grid's score per bar, heuristic
    sections: Fact              # tuple of Section
    phrase_starts: Fact         # tuple of bars
    lines: Fact                 # tuple of Line
    hook: Fact                  # Hook
    key: Fact                   # Key
    chords: Fact                # chord name per bar; "N" = none
    energy: Fact                # mix level per bar, dB
    drums: Fact                 # present per bar
    bass: Fact
    melody: Fact
    vocal: Fact
    clean_drums: Fact           # StemHealth
    clean_bass: Fact
    clean_melody: Fact
    clean_vocals: Fact
    genre: Fact                 # Genre

    def missing(self) -> tuple[str, ...]:
        """Names of the facts we do not have."""
        return tuple(f.name for f in fields(self) if f.name != "track" and getattr(self, f.name).value is None)


def _read(path: Path) -> tuple[dict | None, str]:
    """(saved JSON, "") or (None, why not)."""
    try:
        return json.loads(path.read_text(encoding="utf-8")), ""
    except FileNotFoundError:
        return None, f"{path.name} was never saved"
    except (OSError, ValueError) as e:
        return None, f"{path.name} is unreadable: {type(e).__name__}"


def _guarded(build, saved: dict | None, why: str, *args) -> Fact:
    """``build(saved, *args)``, or the reason it can't be: a damaged file is a missing fact, not a crash."""
    if saved is None:
        return Fact(None, None, why)
    try:
        return build(saved, *args)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as e:
        return Fact(None, None, f"{build.__name__.strip('_')}: saved data unusable ({type(e).__name__}: {e})")


def _per_bar(values, n: int) -> tuple:
    """One entry per downbeat. Saved series stop one short, the last bar being partial; more off means another grid."""
    if not values or abs(len(values) - n) > 1:
        raise ValueError(f"{len(values or ())} values for {n} bars: built on another grid")
    return tuple(values[:n]) + (None,) * (n - len(values))


def _tempo(a: dict) -> Fact:
    g = a["grid"]
    v2 = a.get("grid_v2") or {}
    return Fact(float(g["bpm"]), None, f"beat tracker grid ({g.get('method')}); regular={g.get('regular')}, drift "
                f"{g.get('drift_s')} s, tempo p5-p95 {v2.get('tempo_p5_p95')}; no validation on this grid; half or double "
                "time is possible")


def _meter(a: dict) -> Fact:
    return Fact(int(a["grid"]["beats_per_bar"]), None, "beats per bar from the grid; one meter for the whole song; no "
                "validation")


def _bars(a: dict) -> Fact:
    g = a["grid"]
    scores = g.get("bar_confidence") or []
    flags = sorted({f["code"] for f in (a.get("qa") or {}).get("flags", []) if f.get("severity") == "warn"})
    mean = round(float(np.mean(scores)), 3) if scores else None
    return Fact(tuple(float(t) for t in g["bars"]), None, f"downbeats from the grid; bar score mean {mean} (heuristic, not "
                f"a probability); warnings {flags}; a phase error moves every bar number after it")


def _label(sec: dict, source: str) -> Fact:
    name, score = sec["label"], sec.get("confidence")
    qa = sec.get("qa") or {}
    tail = (f"structure source {source}, section score {score} (heuristic), first word {qa.get('first_word')}, "
            f"repeat consistent {qa.get('repeat_consistent')}")
    if source not in ("lrclib+asr", "asr_only"):
        return Fact(None, None, f"no lyrics behind this: the analysis heuristic read {name!r}, not asserted; {tail}")
    if name != "chorus":
        return Fact(name, None, f"from sung lines and vocal gaps; no validation of this label; {tail}")
    if sec.get("first_word_s") is None:
        return Fact(None, None, f"called chorus with no sung word in it, not asserted; {tail}")
    if source == "lrclib+asr":
        return Fact(name, CHORUS_REFERENCE, f"reference lyrics repeat here; global: start exact on 16 songs with published "
                    f"labels (DJAI-077); {tail}")
    return Fact(name, CHORUS_ASR, f"sung lines repeat here; global: start and end right on 19 of 28 CC songs, ASR only "
                f"(DJAI-077); {tail}")


def _bar_scores(a: dict) -> Fact:
    return Fact(tuple(float(x) for x in a["grid"]["bar_confidence"]), None, "the grid's own score per bar: heuristic, not a probability")


def _sections(st: dict, version) -> Fact:
    if st.get("bars_version") != version:
        raise ValueError(f"structure built on grid version {st.get('bars_version')}, analysis is {version}")
    source = st.get("source", "unknown")
    qa = st.get("qa") or {}
    secs = tuple(Section(int(s["start_bar"]), int(s["end_bar"]), _label(s, source)) for s in st["sections"])
    return Fact(secs, None, f"boundaries from structure.json ({st.get('method')}, source {source}), QA {qa.get('status')}, "
                f"score {qa.get('confidence')} (heuristic); no validation of the boundaries as a whole; each label has its "
                "own confidence")


def _phrases(st: dict, a: dict | None) -> Fact:
    lattice = ((st.get("qa") or {}).get("phrase") or {}).get("lattice") or {}
    if lattice.get("bars"):
        return Fact(tuple(int(b) for b in lattice["bars"]), None, f"phrase lattice in structure.json, unit "
                    f"{lattice.get('unit')} bars, {len(lattice.get('shifts', []))} phase shifts; multiples of the unit "
                    "between entries also fit; no validation")
    return Fact(tuple(int(p["start_bar"]) for p in a["phrases"]), None, "starts of the analysis.json phrases, their "
                "heuristic labels dropped: change points, not a phrase grid; no validation")


def _word(token: str) -> str:
    return token.strip(".,;:!?\"'()[]") or token


def _lines(a: dict, track: Path, starts: list) -> Fact:
    """The words come from the ASR file the analysis prefers, as ``structure.run`` reads it."""
    names = ["asr_mvsep.json", "asr.json"] if a.get("stems", {}).get("provider") == "MVSEP" else ["asr.json", "asr_mvsep.json"]
    path = next((track / n for n in names if (track / n).exists()), track / "asr.json")
    asr, why = _read(path)
    if asr is None:
        return Fact(None, None, why)
    if not starts:
        raise ValueError("no bar grid to place the lines on")

    def bar_of(t: float) -> int:
        return max(bisect_right(starts, t) - 1, 0)

    # ponytail: no repeat alignment, which costs up to 0.7 s a song. Save line spans at analysis time if a rule needs
    # every occurrence of a repeated passage cut alike.
    toks, _ = asr_tokens(asr.get("words", []))
    lines = []
    for ln in _timed_lines(toks, _line_spans(toks, [], LINE_MAX_TOKENS), None) if toks else ():
        words = ln["text"].split()
        lines.append(Line(bar_of(ln["onset"]), bar_of(ln["end"]), round(ln["onset"], 3), round(ln["end"], 3),
                          _word(words[0]), _word(words[-1])))
    if not lines:
        return Fact((), None, f"{path.name} has no words that survive the ASR filters: instrumental, or the ASR failed")
    language = (a.get("lyrics") or {}).get("language")
    return Fact(tuple(lines), LINE_START, f"Whisper words cut into lines (structure.asr_lines DP, no repeat vote, onsets not "
                f"refined against the vocal stem); global: line-start F1 on 40 songs, in-sample, of the path with the vote, "
                f"whose starts this shares on 469 of 506 (10 songs of notes_new10); words can be misheard; language {language}, "
                "Arabic not checked on its own")


def _hook(m: dict) -> Fact:
    best = m["hook"]["best"]
    if not best:
        return Fact(None, None, "music analysis scored no hook: no sections to score")
    parts = {k: best.get(k) for k in ("melody_repeat", "lyric_repeat", "vocal_prominence", "energy_lift", "position")}
    return Fact(Hook(int(best["start_bar"]), int(best["end_bar"]), float(best["hook_score"]),
                     tuple(tuple(p) for p in best.get("similar_passages", []))), HOOK,
                f"music.hook top section; global: inside the labelled chorus on 15 of 20 songs, 7 of 10 held out, no better "
                f"than plain loudness; mix_chorus finds the chorus better; parts {parts}")


def _key(a: dict | None, m: dict | None, m_why: str) -> Fact:
    if m is not None:
        k = m["key"]
        return Fact(Key(k["key"], k.get("camelot"), k.get("margin"), k.get("relative_margin"), k.get("key_changes")), KEY,
                    "music.chords key track; global: GuitarSet held-out players, solo guitar; 30 % on songs changing key "
                    "every few bars; margins are uncalibrated and do not change the figure")
    k = a["key"]
    return Fact(Key(k["key"], k.get("camelot"), None, None, None), KEY_SONGWIDE, f"song-wide Krumhansl key in analysis.json "
                f"because {m_why}; global: GuitarSet held-out players, solo guitar; no key changes")


def _chords(m: dict, n: int) -> Fact:
    margins = [s["confidence"] for s in m["chords"].get("segments", [])]
    median = round(float(np.median(margins)), 3) if margins else None
    return Fact(_per_bar(m["chords"]["per_bar"], n), CHORD_ROOT, f"music.chords per bar; global: root right 71 %, major or "
                f"minor 69 %, GuitarSet held-out players, solo guitar; trust the root and mode only, sevenths are weak; median "
                f"margin {median} (heuristic)")


def _energy(a: dict, n: int) -> Fact:
    return Fact(_per_bar(a["bars"]["mix_db"], n), None, "mix level per bar, dB: loudness, not felt energy; no validation")


def _present(feats: dict, stem: str, n: int, limit: str) -> Fact:
    db = feats["db"]
    top = float(np.percentile(db["mix"], 95))
    return Fact(_per_bar([bool(x > top + PRESENT_DB) for x in db[stem]], n), None, f"{stem} stem level per bar within "
                f"{-PRESENT_DB:.0f} dB of the mix's loudest bars; {limit}; no validation")


def _vocal(a: dict, n: int) -> Fact:
    return Fact(_per_bar([bool(x) for x in a["bars"]["vocal_active"]], n), None, "vocal stem active per bar, from the "
                "analysis; bleed can read as singing; no validation")


def _stem_health(a: dict, stem: str) -> Fact:
    check = (a.get("stems") or {}).get("check")
    if not check:
        return Fact(None, None, "no stem check saved in analysis.json: this analysis predates it")
    if check.get("verdict") == "error":
        return Fact(None, None, f"stem check failed: {check.get('error')}")

    def accuses(f: dict) -> bool:
        code = f["code"]
        return code.endswith(f"_in_{stem}") or code in _STEM_CODES[stem] or code in _WHOLE_SET_CODES \
            or (code in _NAMED_IN_TITLE_CODES and str(f.get("title", "")).startswith(stem))

    hits = [f for f in check.get("findings", []) if accuses(f)]
    return Fact(StemHealth(not hits, max((float(f.get("severity") or 0) for f in hits), default=0.0),
                           tuple(f["code"] for f in hits), check.get("verdict")), None,
                f"ears.stemcheck, verdict {check.get('verdict')}, score {check.get('score')}; severity is a heuristic scale")


def _genre(cache: dict, name: str) -> Fact:
    entry = cache.get(name)
    if not entry:
        return Fact(None, None, f"no saved genre features for track {name}")
    from ..genre import classify     # here, not at the top: it pulls in the ears and scipy, seconds on a cold start
    r = classify(entry["features"], entry.get("tags"))
    rhythm = r["rhythm"]
    return Fact(Genre(r["family"], r["family_score"], r["margin"], tuple(r["alternatives"]), rhythm["pattern"],
                      rhythm["score"], r["tags_used"]), GENRE,
                "genre.classify on saved features; global: strict 13 of 40 first pass, 21 of 40 tuned in-sample, lower end "
                "used; weak truth; no house or techno proof, maqsoum unproven")


def understand(track_dir: str | Path) -> Song:
    """Gather one song's saved analysis. Never raises on missing or damaged files and reads no audio."""
    track = Path(track_dir)
    out = track.parent.parent / "out"
    a, a_why = _read(track / "analysis.json")
    st, st_why = _read(track / "structure.json")
    feats, feats_why = _read(track / "structure_features.json")
    m, m_why = _read(music_path(track))
    cache, cache_why = _read(out / "gen_ear" / "genre_cache.json")

    bars = _guarded(_bars, a, a_why)
    starts = list(bars.value or ())
    n = len(starts)

    def present(stem: str, limit: str) -> Fact:
        return _guarded(_present, feats, feats_why, stem, n, limit)

    def health(stem: str) -> Fact:
        return _guarded(_stem_health, a, a_why, stem)

    return Song(
        track=track.name,
        tempo=_guarded(_tempo, a, a_why),
        meter=_guarded(_meter, a, a_why),
        bars=bars,
        bar_scores=_guarded(_bar_scores, a, a_why),
        sections=_guarded(_sections, st, st_why, (a or {}).get("version")),
        phrase_starts=_guarded(_phrases, st or ({} if a else None), f"{st_why}; {a_why}", a),
        lines=_guarded(_lines, a, a_why, track, starts),
        hook=_guarded(_hook, m, m_why),
        key=_guarded(_key, a if m is None else {}, f"{m_why}; {a_why}", m, m_why),
        chords=_guarded(_chords, m, m_why, n),
        energy=_guarded(_energy, a, a_why, n),
        drums=present("drums", "bleed from other stems can read as drums"),
        bass=present("bass", "bleed from other stems can read as bass"),
        melody=present("other", "the other stem holds every pitched instrument: a pad reads as melody"),
        vocal=_guarded(_vocal, a, a_why, n),
        clean_drums=health("drums"),
        clean_bass=Fact(None, None, "ears.stemcheck judges bass and other together as melody: bass has no reading of its own"),
        clean_melody=health("melody"),
        clean_vocals=health("vocals"),
        genre=_guarded(_genre, cache, cache_why, track.name),
    )
