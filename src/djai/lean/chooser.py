"""The transition chooser: measures what is known about each join, asks the rulebook, and builds the shape it names.

``plan_transitions`` is the entry. ``reason.rules.decide`` makes every decision and says why: when each technique is refused,
what the set wants, and which rule chose. What is left here is measuring (``join_facts``), what the song's saved analysis says
about those readings (``_read_songs``: ``reason.song``, ``reason.harmony``, ``reason.words``), the dry run (``reason.predict``), and
the ``Shape`` of each technique. A plan the dry run says breaks an owner rule falls to the rule's next choice, with the reason
kept. Nothing is rendered to choose: the mix is rendered once, and every fact, rule and refusal goes in the run manifest.

Limits: facts come from the prepared decks' audio. The set is chosen join by join in order, not solved as a whole, and a
pitched deck carries into its next join. Stem bleed and stretch damage are checked by measure. Nothing here has been heard.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, replace
from pathlib import Path

import librosa      # no deferral: the reason and music imports below already load librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import SAMPLE_RATE, stretch
from .loudness import rms_db
from .mix.deck import CUT_INTRO_BARS, INTRO_BARS, TEMPO_CUT, Deck, Shape, cue_bar, vbar
from .mix.tempo import entry_exit_bpm, join_relation
from .music.clash import clash, from_deck, resample
from .music.track import SR, music_path
from .reason.harmony import HarmonyPassage, clash_view, reading
from .reason.rules import (BASS_IN_BARS, BASS_RUN_MAX, BED_OUT_CLASH, BY_ID, GRID_TRUST, HOLD_LEAVE_DB, HOLD_LIFT_MAX_DB, HOOK_TRUST, TECHNIQUES, Decision,
                           JoinFacts, SetState, bed_out, decide, has_line)
from .reason.song import trust, understand
from .reason.words import link_at, word_links

log = logging.getLogger(__name__)

EXIT_WORD_DB = -18.0       # outgoing vocal in the last eighth of a bar, against its own line: still singing
LINE_DB = -30.0            # incoming vocal in its first bar under this, against the deck: no first line
HOLD_DB = 10.0             # a vocal or melody this far under the outgoing mix cannot carry a big gap
ATTACK_MAX_LOSS_DB = 3.0   # pitch shift quality: attacks within this of the original (bridge notes: 3-4 dB on real stems)
ONSET_MIN_CORR = 0.85      # ... onset envelope still follows the original
PEAK_MAX_RISE_DB = 2.0     # ... and peaks don't jump (the stretch module's known risk on dense masters)


# --------------------------------------------------------------------------- techniques: the shape only, the rulebook decides
def big_gap(f: JoinFacts) -> Shape:
    """Drums and bass out over the last 4 bars to 2 before the end, voice or melody held, the last bar's echo gone on the one
    (and at B's pickup, voice included), B lands on its line. Nothing to hold: the breath stays one bar."""
    out, low = ((4, 2), 2) if f.hold else ((3, 1), 1)
    return Shape(technique="big_gap", family="big_gap", overlap=0, intro_bars=0, sweep_bars=0, echo=True, effect=False,
                 fade_beats=0.25, low_out_bars=low, stems_out_bars=out, hold=f.hold,
                 hold_lift_db=round(float(np.clip(f.hold_gap_db - HOLD_LEAVE_DB, 0.0, HOLD_LIFT_MAX_DB)), 1))


def quick_cut(f: JoinFacts) -> Shape:
    """Phrase end to line start on the one: the low end out for the last bar when it has one, level from ``seam_ride``."""
    return Shape(technique="quick_cut", family="quick_cut", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False,
                 fade_beats=0.125, low_out_bars=1 if f.a_has_kick else 0)


def filter_fade(f: JoinFacts) -> Shape:
    """The high-pass knob over the last 2 bars, into the next song's line or the end of its intro."""
    return Shape(technique="filter_fade", family="filter_fade", overlap=0, intro_bars=0 if has_line(f) else CUT_INTRO_BARS,
                 sweep_bars=2, echo=False, effect=False, fade_beats=1.0)


def drop_swap(f: JoinFacts) -> Shape:
    """A 2-bar kick gap on the outgoing song, the next song's hook landing near its peak."""
    return Shape(technique="drop_swap", family="drop_swap", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False,
                 fade_beats=0.25, low_out_bars=2)


def long_blend(f: JoinFacts) -> Shape:
    """8 bars with the exit shape: A's low end gone 2 bars before it leaves, its voice and melody up, and DJAI-055's knobs:
    by bar 7 all the bass is B's."""
    return Shape(technique="long_blend", family="long_blend", overlap=8, echo=False, effect=True, fade_beats=1.0, low_out_bars=2,
                 bed_harmony_out=bed_out(f))


def short_blend(f: JoinFacts) -> Shape:
    """The same exit shape in 4 bars, too short to cross: B's bass on the one."""
    return Shape(technique="short_blend", family="short_blend", overlap=4, echo=False, effect=True, fade_beats=1.0, low_out_bars=2,
                 bass_late=True, bed_harmony_out=bed_out(f))


FACT_CLASSES = ("hook", "chord_key", "stem_check", "sections", "grid", "words", "dry_run")
SHAPES = {tech.__name__: tech for tech in (big_gap, drop_swap, quick_cut, filter_fade, short_blend, long_blend)}


# --------------------------------------------------------------------------- facts
def _low(x: np.ndarray, rate: int) -> np.ndarray:
    return sosfiltfilt(butter(4, 150.0, "low", fs=rate, output="sos"), np.asarray(x, np.float64), axis=0)


def _stems_drop_db(d: Deck, rate: int) -> float | None:
    """Percussive level of the outgoing instruments with and without their drums and bass, vocal left out on both sides
    (its consonants read as percussion): did the stems really take the drums out? Leftover hits are what the ear catches.
    Measured on the first 6 songs of new10: 3.6-20.8 dB. A guitar's attacks count too, so it can refuse a clean stem."""
    st = d.exit_stems
    if not st:
        return None
    a, n = st["start"], len(st["drums"])
    mix = np.array(d.mix[a:a + n], np.float32)
    n = len(mix)
    if n < rate:
        return None
    inst = mix - np.asarray(d.vocals[a:a + n], np.float32)

    def perc(x):
        return librosa.effects.percussive(resample(x.mean(axis=1), rate, SR).astype(np.float32), margin=2.0)
    return round(rms_db(perc(inst)) - rms_db(perc(inst - st["drums"][:n] - st["bass"][:n])), 1)


def _hold_of(d: Deck, end: int, bar: int, rate: int) -> str | None:
    """What can carry the big gap: a vocal still singing in the last bar, else a melody, else nothing."""
    a = max(0, end - 2 * bar)
    v, m = np.asarray(d.vocals[a:end]), np.asarray(d.mix[a:end])
    if rms_db(np.asarray(d.vocals[end - bar:end])) > rms_db(m) - HOLD_DB:
        return "vocal"
    st = d.exit_stems
    if st and a >= st["start"]:
        i = a - st["start"]
        rest = m - st["drums"][i:i + len(m)] - st["bass"][i:i + len(m)] - v
        if rms_db(rest) > rms_db(m) - HOLD_DB:
            return "melody"
    return None


def _kick_db(b: Deck, cue: int, rate: int) -> float | None:
    """Low end of the incoming song's first bars with its bass stem out, against the low end of the 8 bars after them
    with it in. Far under: no kick, so holding the bass back would leave a hole. Reads a whole low band, not the kick alone."""
    if b.entry_bass is None:
        return None
    f0, f1 = int(b.bar_frames[cue]), int(b.bar_frames[vbar(b, INTRO_BARS + BASS_IN_BARS)])
    f2 = int(b.bar_frames[min(vbar(b, INTRO_BARS + BASS_IN_BARS + 8), len(b.bar_frames) - 1)])
    if f1 <= f0 or f2 <= f1 or f0 != b.entry_bass["start"]:
        return None
    return round(rms_db(_low(np.asarray(b.mix[f0:f1]) - b.entry_bass["bass"][:f1 - f0], rate)) - rms_db(_low(b.mix[f1:f2], rate)), 1)


def _hold_gap_db(d: Deck, end: int, bar: int, hold: str | None) -> float:
    """How far what would be held sits under the mix over the last 4 bars: the level a big gap loses when the rest leaves."""
    st, a = d.exit_stems, max(0, end - 4 * bar)
    if hold is None or (hold == "melody" and not (st and a >= st["start"])):
        return 0.0
    m, v = np.asarray(d.mix[a:end]), np.asarray(d.vocals[a:end])
    if hold == "vocal":
        return round(rms_db(m) - rms_db(v), 1)
    i = a - st["start"]
    return round(rms_db(m) - rms_db(m - st["drums"][i:i + len(m)] - st["bass"][i:i + len(m)] - v), 1)


def join_facts(a: Deck, b: Deck, bpms: tuple[tuple[float, float], tuple[float, float]], rate: int = SAMPLE_RATE) -> JoinFacts:
    """Everything a technique needs to know, measured on the two prepared decks."""
    ao, bi = bpms[0][1], bpms[1][0]
    gap, mode = join_relation(ao, bi, 10.0)
    pct = 100.0 * gap / max(ao * (2 if mode == "double" else 1), bi * (2 if mode == "half" else 1), 1e-6)
    exit_bar = a.exit_bar if a.exit_bar is not None else len(a.bar_frames) - 1
    ea, bar_a = int(a.bar_frames[exit_bar]), int(a.bar_frames[exit_bar] - a.bar_frames[exit_bar - 1])
    cue = cue_bar(b)
    cb = int(b.bar_frames[cue])
    bar_b = int(b.bar_frames[cue + 1] - cb)
    v_line = rms_db(np.asarray(a.vocals[max(0, ea - 2 * bar_a):ea]))
    v_end = rms_db(np.asarray(a.vocals[ea - bar_a // 8:ea]))
    head = np.asarray(b.mix[cb:cb + 4 * bar_b])
    tail = np.asarray(a.mix[max(0, ea - 8 * bar_a):ea])
    nxt = [rms_db(np.asarray(b.mix[cb + k * bar_b:cb + (k + 1) * bar_b])) for k in range(1, 17) if cb + (k + 1) * bar_b <= len(b.mix)]
    low_last, low_before = rms_db(_low(a.mix[ea - bar_a:ea], rate)), rms_db(_low(a.mix[max(0, ea - 4 * bar_a):ea], rate))
    segs = ((b.info.get("djedit") or {}).get("plan") or {}).get("segments") or []
    first = next((s for s in segs if s.get("kind") != "intro"), {})
    hold = _hold_of(a, ea, bar_a, rate)
    return JoinFacts(a=a.name, b=b.name, gap_pct=round(pct, 2), gap_bpm=round(abs(ao - bi) if mode == "direct" else gap, 2),
                     relation=mode, same_meter=a.beats_per_bar == b.beats_per_bar,
                     exit_line_clean=v_end < max(v_line + EXIT_WORD_DB, rms_db(np.asarray(a.mix[ea - bar_a // 8:ea])) - 30.0),
                     b_has_line=rms_db(np.asarray(b.vocals[cb:cb + bar_b])) > rms_db(np.asarray(b.mix[cb:cb + bar_b])) + LINE_DB,
                     pickup_s=round(float(b.info.get("pickup_frames", 0) or 0) / rate, 3), entry_db=round(rms_db(head) - rms_db(tail), 2),
                     entry_peak_db=round(rms_db(head) - max(nxt, default=rms_db(head)), 2),
                     hook_at_entry=first.get("kind") == "chorus_copy" or "chorus" in str(first.get("label", "")).split("->")[0],
                     a_has_kick=low_last > low_before - 6.0 and low_last > -50.0, hold=hold,
                     stems_drop_db=_stems_drop_db(a, rate), a_bars=exit_bar - cue_bar(a), b_bars=len(b.bar_frames) - 1 - cue,
                     bed_coupling=(b.info.get("donor_metrics") or {}).get("drum_vocal_coupling"),
                     b_kick_db=_kick_db(b, cue, rate), hold_gap_db=_hold_gap_db(a, ea, bar_a, hold),
                     a_bpm=round(float(ao), 3), b_bpm=round(float(bi), 3))


def _passage(d: Deck, b0: int, b1: int):
    """``music.clash`` passage of prepared bars [b0, b1), from the deck's own audio."""
    fa, fb = int(d.bar_frames[b0]), int(d.bar_frames[b1])
    return from_deck(d.mix[fa:fb], d.vocals[fa:fb], SAMPLE_RATE, 60.0 / max(float(d.bpm), 1.0), d.beats_per_bar)


def _reading(tracks: Path | None, d: Deck, start: int, end: int):
    """How far the song's saved chords can be believed over source bars [start, end). None: nothing saved to say."""
    if tracks is None:
        return None
    try:
        grid = json.loads((tracks / d.name / "analysis.json").read_text(encoding="utf-8"))["grid"]["bars"]
        song = json.loads(music_path(tracks / d.name).read_text(encoding="utf-8"))
        return reading(song, np.asarray(grid, float), start, end)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        log.info("no chord reading for %s: %s", d.name, type(exc).__name__)
        return None


def _source_bar(d: Deck, prepared: int) -> int | None:
    from .reason.predict import _source_bar as read      # deferred: reason.predict imports this module (cycle)
    return read(d.info, prepared) if (d.info.get("djedit") or {}).get("plan") else None


def measure_clash(a: Deck, b: Deck, tracks: Path | None = None) -> tuple[float, tuple[int, float], bool, str] | None:
    """``rub`` of the outgoing song's last 8 bars with the intro bars under them, the same with the intro up or down a semitone,
    and from ``harmony.clash_view`` whether that may drive a decision, and why. Audio as it plays; trust from the saved analysis."""
    try:
        e = int(a.exit_bar)
        pa, pb = _passage(a, max(0, e - 8), e), _passage(b, max(0, cue_bar(b) - 8), cue_bar(b))
        scores = {s: float(clash(pa, pb, s)["rub"]) for s in (0, -1, 1)}
    except (ValueError, IndexError) as exc:    # a passage too short or silent: no clash number, never a failed mix
        log.warning("no clash for %s -> %s: %s", a.name, b.name, exc)
        return None
    best = min((-1, 1), key=lambda s: scores[s])
    src = [x for x in (_source_bar(a, p) for p in range(max(0, e - 8), e)) if x is not None]
    donor = b.info.get("donor_bar")
    ra = _reading(tracks, a, src[0], src[-1] + 1) if src else None
    rb = _reading(tracks, b, int(donor), int(donor) + 4) if donor is not None else None      # the bed loops 4 donor bars
    if ra is None or rb is None:
        return scores[0], (best, scores[best]), False, "no saved chord analysis to say how far this can be believed"
    view = clash_view(HarmonyPassage(pa, ra), HarmonyPassage(pb, rb))
    return scores[0], (best, scores[best]), view.trusted, view.why


def _hook_agrees(song, start: int, bars: int) -> bool:
    """The hook reading and the lyric chorus this edit opens on point at the same bars: two readings that don't lean on each other."""
    if song.hook.value is None or not trust(song.hook, HOOK_TRUST):
        return False
    h = song.hook.value
    return any(min(e, start + bars) - max(s, start) >= bars / 2 for s, e in ((h.start_bar, h.end_bar), *h.similar_passages))


def _on_chorus(song, bar: int | None) -> bool | None:
    sec = next((s for s in song.sections.value or () if bar is not None and s.start_bar <= bar < s.end_bar), None)
    return None if sec is None or sec.label.value is None else sec.label.value == "chorus"


def _doubted(fact) -> bool:
    """Stems doubted on stemcheck's own reject, or when this stem is nearly empty. Any finding is too low a line: a finding means
    over its warn level, and all 10 songs of new10 have one (sum residual alone on 8), which took every big gap off the table in
    integrated_new10. Whether the stems really pull the drums is measured on the join (``big_gap_stems_bleed``). Absent says
    nothing: it goes in ``unknown``."""
    return fact.value is not None and (fact.value.verdict == "reject" or "stem_silent" in fact.value.findings)


def _grid_sure(song, start: int | None, end: int | None) -> bool | None:
    """Every bar these two songs lock on is one the grid stands behind. None: no scores saved, or no bars to read."""
    scores = song.bar_scores.value
    if not scores or start is None or end is None:
        return None
    here = scores[max(0, start):end]
    return min(here) >= GRID_TRUST if here else None


def _read_songs(f: JoinFacts, a: Deck, b: Deck, then: Deck | None, tracks: Path, songs: dict, read: dict) -> list[str]:
    """What the saved analysis says about this join's readings, written onto ``f``. Returns what it could not say: a missing
    fact stays out in the open, and leaves the reading as the deck measured it. ``read``: which classes of fact this join had."""
    sa = songs.setdefault(a.name, understand(tracks / a.name))
    sb = songs.setdefault(b.name, understand(tracks / b.name))
    plan = ((b.info.get("djedit") or {}).get("plan") or {}).get("segments") or []
    first = next((s for s in plan if s.get("kind") != "intro" and s.get("src_start_bar") is not None), None)
    exit_src = _source_bar(a, int(a.exit_bar) - 1)
    entry_src = int(first["src_start_bar"]) if first else None
    if first:
        f.hook_trusted = _hook_agrees(sb, entry_src, int(first["out_end_bar"]) - int(first["out_start_bar"]))
    f.exit_on_chorus = _on_chorus(sa, exit_src)
    grid = [_grid_sure(sa, None if exit_src is None else exit_src - 7, None if exit_src is None else exit_src + 1),
            _grid_sure(sb, entry_src, None if entry_src is None else entry_src + 8)]
    f.tempo_trusted = all(g is True for g in grid)       # no score saved is no vouching: not trusted, and it goes in ``unknown``
    f.stems_trusted = not _doubted(sa.clean_drums)
    f.exit_line_trusted = not _doubted(sa.clean_vocals)
    f.b_line_trusted = not _doubted(sb.clean_vocals)
    unknown = [f"{s.track} {name}: {getattr(s, name).method}" for s, names in ((sa, ("clean_drums", "clean_vocals", "sections")), (sb, ("clean_vocals", "hook", "sections")))
               for name in names if getattr(s, name).value is None]
    if None in grid:
        unknown.append(f"{a.name} -> {b.name} grid scores")
    read["hook"] = sb.hook.value is not None
    read["chord_key"] = sa.key.value is not None and sb.key.value is not None and sa.chords.value is not None and sb.chords.value is not None
    read["stem_check"] = sa.clean_drums.value is not None and sb.clean_vocals.value is not None
    read["sections"] = sa.sections.value is not None
    read["grid"] = None not in grid
    if exit_src is not None and entry_src is not None:
        try:
            link = link_at(word_links(tracks / a.name, tracks / b.name, tracks / then.name if then else None), exit_src + 1, entry_src)
            f.word_link = link.kind if link else None
            read["words"] = True
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:      # no words saved: no link, never a failed mix
            unknown.append(f"word links {a.name} -> {b.name}: {type(exc).__name__}")
    return unknown


def _dry_run(shape: Shape, f: JoinFacts, a: Deck, b: Deck, tracks: Path, saved: dict):
    """``reason.predict`` on this plan. None: the saved numbers it needs aren't there, and it says so in the log."""
    from .reason.predict import plan_of, predict, read_song      # deferred: reason.predict imports this module (cycle)
    try:
        sa = saved.setdefault(a.name, read_song(tracks / a.name))
        sb = saved.setdefault(b.name, read_song(tracks / b.name))
        n = bool(shape.overlap)
        plan = plan_of(shape, a.info, b.info, 2 if n and f.relation == "double" else 1, 2 if n and f.relation == "half" else 1, a.trim_db, b.trim_db)
        return predict(plan, sa, sb)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        log.warning("no dry run for %s -> %s: %s: %s", a.name, b.name, type(exc).__name__, exc)
        return None




# --------------------------------------------------------------------------- a pitch shift, when it earns it
def pitch_quality(orig: np.ndarray, shifted: np.ndarray, rate: int) -> dict:
    """Measured damage of a pitch shift on a passage: attacks, onset pattern, peaks. Passing says no gross damage."""
    a, b = np.asarray(orig, np.float32).mean(axis=1), np.asarray(shifted, np.float32).mean(axis=1)
    n = min(len(a), len(b))
    ea = librosa.onset.onset_strength(y=a[:n], sr=rate, hop_length=512)
    eb = librosa.onset.onset_strength(y=b[:n], sr=rate, hop_length=512)
    q = {"attack_db": round(float(20 * np.log10((np.percentile(eb, 95) + 1e-9) / (np.percentile(ea, 95) + 1e-9))), 2),
         "onset_corr": round(float(np.corrcoef(ea, eb)[0, 1]), 3),
         "peak_rise_db": round(float(20 * np.log10((np.abs(b[:n]).max() + 1e-9) / (np.abs(a[:n]).max() + 1e-9))), 2)}
    q["ok"] = bool(q["attack_db"] >= -ATTACK_MAX_LOSS_DB and q["onset_corr"] >= ONSET_MIN_CORR and q["peak_rise_db"] <= PEAK_MAX_RISE_DB)
    return q


def pitched(d: Deck, semitones: int, rate: int = SAMPLE_RATE) -> Deck:
    """The deck played ``semitones`` off through Rubber Band, every bar line where it was."""
    ratio = 2.0 ** (semitones / 12.0)

    def shift(x):
        if x is None:
            return None
        y = stretch.rubberband(np.asarray(x, np.float32), 1.0, rate, pitch=ratio)
        return np.pad(y, ((0, max(0, len(x) - len(y))), (0, 0)))[:len(x)].astype(np.float32)
    stems = d.exit_stems and {"start": d.exit_stems["start"], "drums": shift(d.exit_stems["drums"]), "bass": shift(d.exit_stems["bass"])}
    entry = d.entry_bass and {"start": d.entry_bass["start"], "bass": shift(d.entry_bass["bass"])}
    return replace(d, mix=shift(d.mix), vocals=shift(d.vocals), intro_other=shift(d.intro_other), exit_stems=stems, entry_bass=entry,
                   info={**d.info, "pitch_semitones": int(semitones)})


def replay(decks: list[Deck], shapes: list[Shape] | None, rate: int = SAMPLE_RATE) -> list[Deck]:
    """A revise round's own decks under the first round's picks: each pitch shift played again on the deck as it stands
    now, with that round's trim and overrides. A shift that fails here leaves that one deck unpitched."""
    out = list(decks)
    for k, s in enumerate(shapes or []):
        if s.semitones:
            try:
                out[k + 1] = pitched(out[k + 1], s.semitones, rate)
            except Exception:
                log.exception("pitch replay failed on %s", out[k + 1].name)
    return out


# --------------------------------------------------------------------------- the set
def targets(group: str = "club_long_play") -> dict[str, float]:
    """Target shares per family from the study's reference group (long play by default). Filter share is not evidence
    (study section 9), and big gaps and drop swaps come from their own measured rates."""
    ref = Path(__file__).parent / "ears" / "reference_transitions.json"
    tech = json.loads(ref.read_text(encoding="utf-8"))["groups"][group]["techniques"]
    return {"long_blend": tech["long_blend"]["share"], "short_blend": tech["short_blend"]["share"],
            "quick_cut": tech["quick_cut"]["share"], "drop_swap": tech["drop_swap"]["share"], "filter_fade": 0.1, "big_gap": 0.1}


def _try_pitch(b: Deck, best: Shape, f: JoinFacts, d: Decision, rate: int) -> tuple[Deck, Shape, dict] | None:
    """The semitone the rulebook earned on the incoming deck, when the stretch checks pass."""
    if not d.semitones:
        return None
    s, after = f.clash_shift
    row = {"semitones": s, "clash_before": round(f.clash, 1), "clash_after": round(after, 1)}
    cue = int(b.bar_frames[cue_bar(b)])
    n = int(b.bar_frames[min(cue_bar(b) + 8, len(b.bar_frames) - 1)])
    pb = pitched(b, s, rate)
    row["quality"] = pitch_quality(np.asarray(b.mix[cue:n]), np.asarray(pb.mix[cue:n]), rate)
    if not row["quality"]["ok"]:
        row["refused"] = "the shifted deck fails the stretch checks"
        return b, best, row
    return pb, replace(best, semitones=s, bed_harmony_out=after >= BED_OUT_CLASH), row


def missing_everywhere(rows: list[dict]) -> list[str]:
    """The classes of fact no join of a set had. Words are left out: having none in a set is ordinary, for instrumentals."""
    joined = [r["read"] for r in rows if "read" in r]
    return [c for c in FACT_CLASSES if c != "words" and joined and not any(r.get(c) for r in joined)]


def plan_transitions(decks: list[Deck], *, rate: int = SAMPLE_RATE, use_bridges: bool = False, group: str = "club_long_play",
                     tracks: str | Path | None = None, use_bridge_beat: bool = False) -> tuple[list[Deck], list[Shape], dict]:
    """The chooser: (decks, one ``Shape`` per join, the manifest's account of it with a reason per join). ``decks`` can differ
    from the input when a pitch shift earned its place. Set order is given; every song plays. One join's failure costs
    that join its pick only: the old cut plays it. ``tracks``: the analysis folder, ``tracks/<deck name>``; without it the
    readings stay as the decks measured them, hook and clash untrusted, and nothing is dry-run."""
    t0 = time.time()
    n = len(decks) - 1
    want = targets(group)
    decks = list(decks)
    used: dict[str, int] = {}
    previous: list[str] = []
    shapes, rows = [], []
    tracks = Path(tracks) if tracks is not None else None
    songs: dict = {}
    saved: dict = {}
    bass_run = 0

    def one(k: int, a: Deck, b: Deck) -> tuple[Shape, dict, Deck]:
        bpms = [entry_exit_bpm(d, 8, rate) for d in (a, b)]
        f = join_facts(a, b, (bpms[0], bpms[1]), rate)
        c = measure_clash(a, b, tracks)
        clash_why = "no clash measured"
        if c:
            f.clash, f.clash_shift, f.clash_trusted, clash_why = round(c[0], 1), (c[1][0], round(c[1][1], 1)), c[2], c[3]
        read = dict.fromkeys(FACT_CLASSES, False)
        unknown = _read_songs(f, a, b, decks[k + 2] if k + 2 < len(decks) else None, tracks, songs, read) if tracks is not None else ["no analysis folder given"]
        rejected: dict[str, list[str]] = {}
        while True:     # the dry run: a plan that breaks an owner rule falls to what the rules choose next
            d = decide(f, SetState(previous=tuple(previous), total_joins=n, want=want, use_bridges=use_bridges,
                                   use_bridge_beat=use_bridge_beat, rejected=tuple(rejected)))
            old_cut = d.technique in ("bridge", "bridge_beat", TEMPO_CUT.technique)
            shape = TEMPO_CUT if old_cut else SHAPES[d.technique](f)
            waits = "incoming_bass_waits" in d.constraints and bass_run < BASS_RUN_MAX and (d.technique != "filter_fade" or has_line(f))
            if waits:
                shape = replace(shape, bass_in_bars=BASS_IN_BARS)
            seen = _dry_run(replace(shape, semitones=d.semitones if d.semitones else 0), f, a, b, tracks, saved) if tracks is not None and d.technique not in ("bridge", "bridge_beat") else None
            read["dry_run"] = seen is not None
            if seen is None:
                break
            from .reason.predict import reject, summary      # deferred: reason.predict imports this module (cycle)
            why = reject(seen)
            if not why or old_cut:      # nothing is left to fall to: it plays, and the manifest says what it breaks
                break
            rejected[d.technique] = why
        row = {"join": k, "from": a.name, "to": b.name, "facts": asdict(f), "rule": d.rule, "reason": d.reason, "fired": d.fired,
               "constraints": d.constraints, "refused": [{"technique": t, "rule": r, "reason": BY_ID[r].because} for t, r in d.refused.items()],
               "ranked": [{"technique": t, **d.ranked[t]} for t in TECHNIQUES if t not in d.refused],
               "clash_why": clash_why, "unknown": unknown, "rejected_by_dry_run": rejected, "bass_in_bars": shape.bass_in_bars, "read": read}
        if seen is not None:
            row["prediction"] = summary(seen)
            if why:
                row["plays_despite_dry_run"] = why
        if d.technique == "bridge_beat":
            # DJAI-297: chosen behind its flag; the mix renderer does not play it yet, so the join renders as the tempo cut
            # and the manifest says so (the demo renderer is ``bridge_demo``)
            from .bridge_beat import choose_method
            row["bridge_beat"] = {**choose_method(f.a_bpm, f.b_bpm), "renders_as": TEMPO_CUT.technique,
                                  "why": "bridge_beat.render_bridge is not wired into mix.render yet"}
        if old_cut:      # the old path: a bridge on request, or nothing else can play
            return TEMPO_CUT, {**row, "chosen": d.technique}, b
        pitch = None
        try:
            pitch = _try_pitch(b, shape, f, d, rate)
        except Exception as exc:     # the pick stands, unpitched, and the set keeps every other pick
            log.exception("pitch shift failed on join %d", k)
            row["pitch"] = {"failed": f"{type(exc).__name__}: {exc}"}
        if pitch:
            b, shape, row["pitch"] = pitch
        return shape, {**row, "chosen": shape.technique, "family": shape.family, "semitones": shape.semitones}, b

    for k in range(n):
        a, b = decks[k], decks[k + 1]
        try:
            shape, row, decks[k + 1] = one(k, a, b)
        except Exception as exc:     # one join never costs the others their picks
            log.exception("join %d failed: the old cut plays it", k)
            shape, row = TEMPO_CUT, {"join": k, "from": a.name, "to": b.name, "chosen": TEMPO_CUT.technique,
                                     "failed": f"{type(exc).__name__}: {exc}", "reason": "this join failed"}
        log.info("join %d %s -> %s: %s", k, a.name, b.name, row["reason"])
        rows.append(row)
        shapes.append(shape)
        previous.append(row["chosen"])
        bass_run = bass_run + 1 if shape.bass_in_bars else 0
        if row["chosen"] not in ("bridge", "bridge_beat"):
            used[shape.family] = used.get(shape.family, 0) + 1
    missing = missing_everywhere(rows)
    if missing:         # the silent downgrade: a whole class of fact gone means rules that can never fire, and it must not pass unseen
        log.error("no join of this set had these facts: %s", ", ".join(missing))
    return decks, shapes, {"group": group, "targets": want, "joins": rows, "facts_missing_everywhere": missing, "bass_held_joins": f"{sum(s.bass_in_bars > 0 for s in shapes)} of {len(shapes)}",
                           "family_counts": used, "runtime_s": round(time.time() - t0, 1),
                           "note": "Rules with sources and first-guess weights; scores are heuristics, not probabilities. Nobody has listened."}
