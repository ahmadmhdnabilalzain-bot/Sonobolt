"""``python -m djai.lean.cli mix SONG1 SONG2 SONG3 --work DIR --out DIR``

Analyzes each song (cached), prepares 8-bar intros, switches after each 2nd
chorus and renders WAV + MP3 with a JSON report.
"""
from __future__ import annotations

import argparse
import copy
import gc
import hashlib
import json
import logging
import os
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from .grid import played_bpm
from . import ModelError, SAMPLE_RATE, decode_check, djedit, ears, groove_deck, intro_label, levels, mastering, own_opening, owner_gate, revise_loop, setplan, standard_level, upgrade, written
from .analyze import align_stems, analyze, grid_of, load_stems  # noqa: F401 (align_stems: public here too)
from .audio_io import encode_mp3, load, save_wav, true_peak_dbtp, write_json
from .intro import prepare_track, source_bar_to_prepared
from .limiter import limit
from .loudness import rms_db
from .manifest import song_versions
from .mastering import MASTER_CEILING_DBTP
from .mix import Deck, add_outro, plan, render
from .mix.deck import FADE, FIXED_BLEND, REGULAR
from .transition_fx import _cue_fill


SECTIONS = "auto"                # set by --sections: structure.json (auto) / analysis-derived
NEEDS_ATTENTION = 2               # exit status of a mix that was made with a join that is not what was asked
STYLES = ("djedit", "chorus", "outro", "groove")   # groove: the one-tempo files of ``groove_build`` (in the app only with DJAI_MIX_STYLE=groove)
SCRATCH = ("vocal_tracks.npy", "deck_tracks.npy", "deck_spans.json", "decks", "deck_signals", "_deck_cache")


def edit_quality(deck: Deck, tl: dict, stems: dict, grid, rate: int) -> dict:
    """Objective checks on a prepared edit (advisory, not listening acceptance).

    * intro_join_db: level of intro bar 7 (before the final-bar fade) minus the
      first body bar, both without vocals where possible -> big negative = intro
      much quieter than the song it leads into.
    * outro_join_db: first outro bar minus the last body bar before the cut.
    * bed_vocal_bleed_db: vocal-stem level inside the donor bars relative to the
      song's loud vocal level (p95 of 50 ms windows); lower is cleaner.
    """
    bf = deck.bar_frames
    voc = stems["vocals"]
    win = int(0.05 * rate)
    m = voc.mean(axis=1).astype(np.float64)
    n = len(m) // win
    p95 = float(np.percentile(10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1)
                                            + 1e-12), 95))
    a, b = tl["donor"]["frames"][0], tl["donor"]["frames"][-1]
    q = {"grid_regular": bool(grid.regular), "bpm": float(grid.bpm),
         # what the listener hears: intro bars 5-7 vs the song's first 4 bars (full mix)
         "intro_join_db": rms_db(deck.mix[bf[4]:bf[7]]) - rms_db(deck.mix[bf[8]:bf[min(12, len(bf) - 1)]]),
         "bed_vocal_bleed_db": rms_db(voc[a:b]) - p95,
         "pickup_s": tl["pickup_frames"] / rate}
    q.update(beat_check(deck, rate))
    entry = deck.info.get("vocal_entry") or {}
    if "onset_s" in entry:          # an instrumental records only a note
        # where the first vocal sounds relative to the end of the intro (0 = right on it)
        q["vocal_after_intro_s"] = round(float(entry["onset_s"] - grid.bars[deck.info["cue_bar"]]), 2)
        q["vocal_pickup"] = bool(entry.get("pickup"))
    o = deck.info.get("outro")
    if o:
        c = o["cut_frame"]
        L = bf[o["cut_prepared_bar"]] - bf[o["cut_prepared_bar"] - 1]
        # outro bed bars 1-3 vs the last 2 song bars before the cut (full mix)
        q["outro_join_db"] = rms_db(deck.mix[c:c + 3 * L]) - rms_db(deck.mix[c - 2 * L:c])
    return q


_BEAT_MODEL = None


def beat_check(deck: Deck, rate: int) -> dict:
    """Fresh Beat This! pass over intro + first 8 song bars of the prepared edit:
    beats must stay regular through the loop and the cue, and a detected downbeat
    must sit on the cue (the intro's end)."""
    global _BEAT_MODEL
    from beat_this.inference import Audio2Beats      # deferred: beat_this (torch) is heavy, only this check needs it

    if _BEAT_MODEL is None:
        _BEAT_MODEL = Audio2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    bf = deck.bar_frames
    end = bf[min(16, len(bf) - 1)]
    beats, downs = _BEAT_MODEL(deck.mix[:end].mean(axis=1), rate)
    if len(beats) < 8:
        return {"beat_check": "too_few_beats"}
    ibi = np.diff(beats)
    med = float(np.median(ibi))
    irregular = int(np.sum(np.abs(ibi - med) > 0.08 * med))
    cue_s = bf[8] / rate
    dcue = float(np.min(np.abs(np.asarray(downs) - cue_s))) * 1000 if len(downs) else 1e9
    dintro = [float(np.min(np.abs(np.asarray(downs) - bf[k] / rate))) * 1000 if len(downs) else 1e9
              for k in range(8)]
    missed = int(sum(v > 60 for v in dintro))
    return {"irregular_beats": irregular, "downbeat_at_cue_ms": round(dcue, 1),
            "intro_downbeats_max_ms": round(max(dintro), 1), "intro_downbeats_missed": missed,
            # judged on the bar "ones": a downbeat on the cue, at most one intro bar
            # unseen by the tracker, and no large tempo break (syncopation is fine)
            "beat_ok": dcue <= 40 and missed <= 1 and irregular <= 0.15 * len(ibi)}


log = logging.getLogger("djai.lean.cli")     # not __name__: under python -m that is __main__


# per-deck override keys (revise loop): which ones need the deck rebuilt
# (cue_fill_avoid comes from render_songs, not the revise loop)
BUILD_KEYS = ("donor_exclude", "intro_gain_db", "intro_other_db", "loop_xfade_beats",
              "fill_db", "max_play_s", "cue_fill_avoid")
MIX_KEYS = ("trim_db", "nudge_ms", "ride_db", "bass_min_db", "riser_db", "key_rule",
            "clash_other_db", "clash_mid_db")


DECIDE = False   # --decide: groove builds let the ear choose between versions (decide.py)
REVIEW = False   # --review: groove builds have their intro heard by a second role (reviewer.py)
OWNER_HEARD = False   # --owner-heard: the owner has heard this build, so its audio may be sent (DJAI-476)
CAPS: dict = {}   # --song-cap-usd, --run-cap-usd: the money stop of groove builds; without both nothing is sent
HEAR_REBUILDS = False   # --hear-rebuilds: newly made versions may be sent too (owner_gate, DJAI-476)


def _ears() -> dict:
    """The switches of ``groove_build.build_song`` that send audio out."""
    switches = {"decide": DECIDE, "owner_heard": OWNER_HEARD, "hear_rebuilds": HEAR_REBUILDS}
    return {**{name: True for name, on in switches.items() if on}, **CAPS,
            **({"review": True} if REVIEW else {})}


class HeldSong(ValueError):
    """The build holds the song and wrote no deck: the song goes in with its own opening."""


class Undecodable(ValueError):
    """The file gives no audio: the one reason a song is left out of a mix (DJAI-658)."""


def _held_reason(build: dict) -> str | None:
    """Why this build may not go into a mix, or None. ``needs_words`` says so even in a record without ``deliver``."""
    if build.get("deliver") != "hold" and build.get("status") != "needs_words":
        return None
    return build.get("deliver_reason") or build.get("reason") or "its build says hold"


def _groove_deck(path: Path, work: Path, rec: dict) -> Deck:
    """The song's groove file as a deck: the one saved in ``work``/groove when it was made from this very recording, else
    built now from the stems of its analysis. Raises with the build's reason when the engine refuses the song."""
    from . import groove_build               # deferred: the groove stages pull scipy and soxr
    out, digest = work / "groove", (rec.get("source") or {}).get("sha256")
    folder = out / f"{path.stem}_deck"
    saved = groove_deck.load(folder)
    heard = "rebuilds" if HEAR_REBUILDS else "heard" if OWNER_HEARD else True
    decided = heard if DECIDE else False
    if (saved is not None and digest and saved.info.get("source_sha256") == digest           # built the other way:
            and saved.info.get("decided", False) == decided and bool(saved.info.get("reviewed")) == REVIEW):   # again
        build = saved.info.get("build") or {}
        report = out / f"{path.stem}_qa.json"
        if "deliver" not in build and report.is_file():       # a deck saved before the verdict was kept with it
            build = {**build, **json.loads(report.read_text(encoding="utf-8"))}
        if why := _held_reason(build):
            saved.info["held"] = why
        return saved
    stems = {Path(p).parent for p in rec["stems"]["paths"].values()}
    if len(stems) != 1:
        raise ValueError(f"{path.name}: its stems are not in one folder")
    rep = groove_build.build_song(path, stems.pop(), out, deck=True, **_ears())
    if not rep.get("deck"):
        if why := _held_reason(rep):
            raise HeldSong(why)
        raise ValueError(f"{path.name}: no groove deck: {rep.get('reason') or '; '.join(rep.get('warnings') or [])}")
    verdict = {k: rep[k] for k in ("status", "reason", "deliver", "deliver_reason") if k in rep}
    deck = groove_deck.annotate(folder, source_sha256=digest, build=verdict,
                                **({"decided": decided} if DECIDE else {}), **({"reviewed": True} if REVIEW else {}))
    if why := _held_reason(verdict):
        deck.info["held"] = why
    return deck


def _decodes(path: Path) -> str | None:
    """Why the file gives no audio, or None. FFmpeg judges it, over several tries (``decode_check``): a failure of
    ours raises ``DecodeFault`` and stops the run, it never counts against the song."""
    try:
        return None if decode_check.audio_seconds(path) > 0 else "it holds no audio"
    except decode_check.BadAudio as exc:
        return f"it cannot be decoded ({exc})"


def _groove_song(path: Path, work: Path, *, last: bool, allow_held: bool, rate: int,
                 own_reason: str | None) -> tuple[Deck, dict]:
    """``(deck, analysis)`` of one song of a groove mix. Its made intro when the build gives one it does not hold (or
    ``--allow-held``); else the song with its own opening, the reason in ``deck.info["held"]``. ``Undecodable`` only for
    a file without audio. A separator that fails (``ModelError``) or a full machine is not the song's fault: raised.
    ``own_reason``: the screen already found the song has no made intro to use, so no build is tried again."""
    try:
        rec = analyze(path, work)
    except (ModelError, MemoryError):
        raise
    except Exception as exc:          # noqa: BLE001 -- no analysis: the song still plays
        if why := _decodes(path):
            raise Undecodable(why) from exc
        why = f"the song could not be analysed ({type(exc).__name__})"
        deck = own_opening.deck(path, None, why, last=last, rate=rate, work=work)
        deck.info["held"] = why
        return deck, {"source": {"path": str(path)}}
    if own_reason:
        deck = own_opening.deck(path, rec, own_reason, last=last, rate=rate, work=work)
        deck.info["held"] = own_reason
        return deck, rec
    try:
        deck = _groove_deck(path, work, rec)
        why, made = deck.info.get("held"), True
    except (ModelError, MemoryError):
        raise
    except HeldSong as exc:
        why, made = str(exc), False
    except Exception as exc:          # noqa: BLE001 -- no deck, whatever the cause: the song still plays
        why, made = f"no made intro could be built ({type(exc).__name__}: {exc})", False
    if made and (not why or allow_held):
        return (groove_deck.as_last(deck) if last else deck), rec
    if missing := _decodes(path):
        raise Undecodable(missing)
    deck = own_opening.deck(path, rec, why, last=last, rate=rate, work=work)
    deck.info["held"] = why
    return deck, rec


def _screen_held(args) -> tuple[list[Path], list[dict]]:
    """``(songs of the mix, held)``. No song is left out of a groove mix because its made intro is held or cannot be
    built (DJAI-658): it goes in with its own opening, and ``held`` says so with the build's reason. Only a file without
    audio is left out; nothing measures a "horrible" quality yet, so nothing is left out for it."""
    if args.style != "groove":
        return args.songs, []
    songs, held = [], []
    for s in args.songs:
        try:
            deck = build_deck(s, args.work / s.stem, last=False, style="groove",
                              allow_held=getattr(args, "allow_held", False))[0]
        except Undecodable as exc:
            held.append({"song": s.stem, "reason": str(exc), "in_the_mix": False})
            continue
        songs.append(s)
        if why := deck.info.get("held"):
            held.append({"song": s.stem, "reason": why, "in_the_mix": True,
                         "intro": "own opening" if deck.info.get("own_opening") else "made"})
    if len(songs) < 2 and any(not h["in_the_mix"] for h in held):
        raise ValueError("no mix: fewer than two files can be decoded. " + " ".join(_held_line(h) for h in held))
    return songs, held


def _held_line(h: dict) -> str:
    if not h["in_the_mix"]:
        return f"{h['song']}: left out of the mix, the file gives no audio: {h['reason']}"
    if h.get("intro") == "made":
        return f"{h['song']}: its build holds it, put in with its made intro (--allow-held): {h['reason']}"
    return f"{h['song']}: in the mix with its own opening, no made intro: {h['reason']}"


def build_deck(path: Path, work: Path, *, last: bool, rate: int = SAMPLE_RATE,
               save_prepared: Path | None = None, outro: bool = True,
               style: str = "chorus", overrides: dict | None = None,
               allow_held: bool = False, own_reason: str | None = None,
               plain: str | None = None) -> tuple[Deck, dict]:
    """``overrides``: per-deck engine parameters from the revise loop
    (``BUILD_KEYS`` shape the edit/intro, ``MIX_KEYS`` are read by
    ``render_songs``/``mix.render`` from ``deck.info['overrides']``)."""
    # default stays "chorus" for library callers; the CLI and the web mix use "djedit"
    ov = dict(overrides or {})
    if plain:           # the caller already knows this song has no build of its own: it plays with its own opening
        deck, rec = _plain_deck(path, work, plain, last=last, rate=rate, rec=_saved_record(work))
        deck.info["overrides"] = ov
        if save_prepared is not None:
            save_wav(save_prepared, deck.mix, rate)
        return deck, rec
    if style == "groove":
        deck, rec = _groove_song(path, work, last=last, allow_held=allow_held, rate=rate, own_reason=own_reason)
        deck.info.update(quality={}, overrides=ov)  # quality: measures of the older loop; its checks are in the build report. The mixer's own; an edit's build parameters mean nothing here
        if save_prepared is not None:
            save_wav(save_prepared, deck.mix, rate)
        return deck, rec
    if style != "djedit":
        return _edit_deck(path, work, last=last, rate=rate, save_prepared=save_prepared, outro=outro, style=style, ov=ov)
    rec = None
    try:
        rec = analyze(path, work)
        return _edit_deck(path, work, last=last, rate=rate, save_prepared=save_prepared, outro=outro, style=style,
                          ov=ov, rec=rec)
    except (ModelError, MemoryError):
        raise
    except Exception as exc:          # noqa: BLE001 -- no song is left out of a mix (DJAI-658): it plays plainly
        if missing := _decodes(path):
            raise Undecodable(missing) from exc
        why = f"its edit could not be built ({type(exc).__name__})"
        log.warning("%s: %s", path.stem, why)
        deck, rec = _plain_deck(path, work, why, last=last, rate=rate, rec=rec)
        deck.info["overrides"] = ov
        if save_prepared is not None:
            save_wav(save_prepared, deck.mix, rate)
        return deck, rec


def _saved_record(work: Path) -> dict | None:
    try:
        return json.loads((work / "analysis.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _plain_deck(path: Path, work: Path, why: str, *, last: bool, rate: int, rec: dict | None) -> tuple[Deck, dict]:
    deck = own_opening.deck(path, rec, why, last=last, rate=rate, work=work)
    deck.info.update(held=why, quality={})
    return deck, rec or {"source": {"path": str(path)}}


def _edit_deck(path: Path, work: Path, *, last: bool, rate: int, save_prepared: Path | None, outro: bool,
               style: str, ov: dict, rec: dict | None = None) -> tuple[Deck, dict]:
    """The deck of the "djedit" or "chorus" style (``build_deck``)."""
    rec = rec or analyze(path, work)
    grid = grid_of(rec)
    mix = load(path)
    stems = load_stems({k: Path(v) for k, v in rec["stems"]["paths"].items()}, len(mix))
    stem_align = rec["stems"].get("alignment")      # done once, by analyze
    if style == "djedit":
        # DJ edit: intro -> the song in its own order up to chorus 2 (djedit.py)
        deck, tl = djedit.build_edit_deck(path.stem, rec, mix, stems, grid, work, last=last, rate=rate,
                                          outro=outro, sections=SECTIONS,
                                          overrides={k: ov[k] for k in BUILD_KEYS if k in ov})
        deck.info["quality"] = edit_quality(deck, tl, stems, grid, rate)
        deck.info["overrides"] = ov
        deck.info["stem_align"] = stem_align
        if save_prepared is not None:
            save_wav(save_prepared, deck.mix, rate)
        return deck, rec
    cue = rec["first_vocal_bar"]
    intro_ov = {k: ov[k] for k in ("donor_exclude", "intro_gain_db", "intro_other_db", "loop_xfade_beats")
                if k in ov}
    pcm, tl = prepare_track(mix, stems, grid, cue, rate, donor_phase_bar=cue,
                            **({"overrides": intro_ov} if intro_ov else {}))
    bars = list(tl["bar_frames"])
    bar_len = int(round(grid.bar_period * rate))
    if bars[-1] + bar_len <= len(pcm["mix"]):
        bars.append(bars[-1] + bar_len)
    if last and bars[-1] < len(pcm["mix"]):
        bars.append(len(pcm["mix"]))      # keep the song's real ending (partial bar)
    occ = rec["chorus"]["occurrences"]
    deck = Deck(name=path.stem, mix=pcm["mix"], vocals=pcm["vocals"], bar_frames=bars,
                bpm=played_bpm(bars, grid, rate), beats_per_bar=grid.beats_per_bar,
                intro_other=tl.get("bed_other_prefix"),
                info={"pickup_frames": tl["pickup_frames"], "cue_bar": cue,
                      "vocal_entry": rec.get("vocal_entry"),
                      "donor_bar": tl["donor"]["bar"], "donor_metrics": tl["donor"]["metrics"],
                      "choruses": occ, "first_vocal_s": float(grid.bars[cue])})
    if not last:
        if not occ:
            raise ValueError(f"{path.name}: no chorus detected; cannot choose an exit")
        which = 2 if len(occ) >= 2 else 1     # fallback: exit after the only chorus found
        # DJAI-054: exit exactly at the end of the 16/8-bar chorus; no sustain bar
        exit_src = occ[which - 1]["end_bar"]
        sus = {"policy": "chorus_end_exact"}
        deck.info["tempo_hold_bar"] = source_bar_to_prepared(
            tl, max(cue, occ[which - 1]["start_bar"]))   # midpoint reached at chorus start
        deck.info["exit"] = {"after_chorus": which, "source_bar": exit_src,
                             "source_s": float(grid.bars[exit_src]), "sustain": sus,
                             "style": style}
        if style == "outro":
            # DJ-edit style: chorus 2 -> 8-bar outro; the next intro plays under it
            add_outro(deck, tl, exit_src, rate)
        else:
            deck.exit_bar = source_bar_to_prepared(tl, exit_src)
    elif outro and occ:
        # DJAI-022/054: outro right after chorus 3 (exact chorus end); if that is not
        # usable (song ends there, or the cut falls before the cue), fall back to the
        # latest earlier chorus
        first = min(3, len(occ))
        for which in range(first, 0, -1):
            end_src = occ[which - 1]["end_bar"]
            prepared_bar = end_src - cue + 8
            if end_src <= cue or prepared_bar >= len(deck.bar_frames) - 1:
                continue
            try:
                add_outro(deck, tl, end_src, rate)
            except (ValueError, IndexError):
                continue
            deck.info["exit"] = {"after_chorus": which, "source_bar": end_src,
                                 "source_s": float(grid.bars[min(end_src, len(grid.bars) - 1)]),
                                 "policy": "chorus_end_exact", "fallback": which != 3}
            break
    deck.info["quality"] = edit_quality(deck, tl, stems, grid, rate)
    deck.info["overrides"] = ov
    deck.info["stem_align"] = stem_align
    if save_prepared is not None:
        save_wav(save_prepared, deck.mix, rate)
    return deck, rec


def djedit_summary(d: Deck) -> dict:
    """Segment plan (bars + seconds), joins and first-word checks of a DJ edit deck."""
    e = d.info.get("djedit")
    if not e:
        return {}
    pl = e["plan"]
    segs = [{k: s.get(k) for k in ("kind", "label", "src_start_bar", "src_end_bar", "src_start_s",
                                     "src_end_s", "out_start_bar", "out_end_bar", "out_start_s",
                                     "out_end_s", "pickup_s", "first_word_s", "tail_mute_until_s")}
            for s in pl["segments"]]
    joins = [{"kind": j["kind"], "out_s": j["out_s"], "src_bar": j["src_bar"],
              "src_grid_err_ms": j["src_grid_err_ms"], "pickup_s": round(j["pickup_frames"] / SAMPLE_RATE, 3),
              "fill": (j.get("fill") or {}).get("kind") or (j.get("fill") or {}).get("source"),
              **({"muted_tail_s": j["muted_tail_s"]} if "muted_tail_s" in j else {}),
              **({"vocal_tail_s": round(j["vocal_tail_frames"] / SAMPLE_RATE, 3)}
                 if j.get("vocal_tail_frames") else {})}
             for j in e["joins"]]
    bf = d.bar_frames
    win = pl["window_out_bars"]
    return {"segments": segs, "mix_chorus": pl["mix_chorus"],
            "exit_out_bar": pl["exit_out_bar"], "window_out_bars": win,
            "window_out_s": [round(bf[win[0]] / SAMPLE_RATE, 3), round(bf[win[1]] / SAMPLE_RATE, 3)]
            if win[1] < len(bf) else None,
            "joins": joins, "first_words": e["first_words"], "structure_source": e["structure_source"],
            "played_s": pl.get("played_s"), "warnings": e["warnings"]}


def _plan_line(r: dict) -> str:
    e = r.get("djedit") or {}
    parts = []
    for s in e.get("segments", []):
        if s["kind"] == "intro":
            parts.append(f"intro out {s['out_start_bar']}-{s['out_end_bar']} ({s['out_start_s']}-{s['out_end_s']} s)")
        else:
            pk = f", pickup {s['pickup_s']:.2f} s" if s.get("pickup_s") else ""
            parts.append(f"{s['kind']} src bars {s['src_start_bar']}-{s['src_end_bar']} "
                         f"({s['src_start_s']:.2f}-{s['src_end_s']:.2f} s) -> out {s['out_start_bar']}-"
                         f"{s['out_end_bar']} ({s['out_start_s']}-{s['out_end_s']} s){pk}")
    w = e.get("window_out_bars")
    parts.append(f"mix-out window out bars {w[0]}-{w[1]} ({e.get('window_out_s')} s)" if w else "")
    fw = "; ".join(f"{c['block']}: '{c.get('first_word')}' {c.get('offset_beats')} beats"
                   for c in e.get("first_words", []))
    return (f"* **{r['song']}** (sections: {e.get('structure_source')})\n  * " + "\n  * ".join(p for p in parts if p)
            + (f"\n  * first words: {fw}" if fw else "")
            + (f"\n  * warnings: {'; '.join(e['warnings'])}" if e.get("warnings") else ""))


def prepare_all(songs: list[Path], work: Path, out: Path, style: str = "djedit") -> list[dict]:
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in songs:
        row = {"song": s.name}
        try:
            d, rec = build_deck(s, work / s.stem, last=True, style=style)
            wav = out / f"{s.stem}_edit.wav"
            # one uniform gain to -3 dBTP per edit (no compression/limiting)
            save_wav(wav, d.mix, SAMPLE_RATE)
            g = -3.0 - true_peak_dbtp(wav)
            save_wav(wav, d.mix * np.float32(10 ** (g / 20)), SAMPLE_RATE)
            encode_mp3(wav, out / f"{s.stem}_edit.mp3")
            wav.unlink()
            row.update(status="ok",
                       first_vocal_s=round(d.info["first_vocal_s"], 2),
                       choruses=[(o["start_bar"], o["end_bar"]) for o in d.info["choruses"]],
                       outro_after_chorus=d.info.get("exit", {}).get("after_chorus"),
                       outro_fallback=d.info.get("exit", {}).get("fallback"),
                       master_gain_db=round(g, 2), style=style,
                       **{k: (round(v, 2) if isinstance(v, float) else v)
                          for k, v in d.info["quality"].items()})
            if style == "djedit":
                row["djedit"] = djedit_summary(d)
        except Exception as exc:          # every refusal stays in the denominator
            row.update(status="refused", reason=f"{type(exc).__name__}: {exc}")
        rows.append(row)
        log.info("%s", json.dumps(row, ensure_ascii=False))
    for row in rows:
        row["issues"] = edit_issues(row)
        row["warnings"] = edit_warnings(row) if row.get("status") == "ok" else []
        if row.get("djedit"):
            row["warnings"] += row["djedit"]["warnings"]
    write_json(out / "prepare_report.json", rows)
    lines = ["| song | status | BPM | choruses | outro after | beat ok | cue downbeat ms | vocal after intro s |"
             " intro join dB | outro join dB | loop voice dB | issues | warnings |", "|" + "---|" * 13]
    for r in rows:
        if r["status"] != "ok":
            lines.append(f"| {r['song']} | REFUSED | | | | | | | | | | {r.get('reason', '')} | |")
            continue
        lines.append("| {song} | ok | {bpm} | {n} | {oa} | {bo} | {dc} | {va} | {ij} | {oj} | {vb} | {iss} |".format(
            song=r["song"], bpm=r.get("bpm"), n=len(r.get("choruses", [])), oa=r.get("outro_after_chorus"),
            bo="yes" if r.get("beat_ok") else "NO", dc=r.get("downbeat_at_cue_ms"), va=r.get("vocal_after_intro_s"),
            ij=r.get("intro_join_db"), oj=r.get("outro_join_db"), vb=r.get("bed_vocal_bleed_db"),
            iss="; ".join(r["issues"]) or "-") + " " + ("; ".join(r["warnings"]) or "-") + " |")
    plans = [_plan_line(r) for r in rows if r.get("djedit")]
    if plans:
        lines += ["", "## DJ edit segment plans", ""] + plans
    (out / "prepare_report.md").write_text("\n".join(lines) + "\n")
    return rows


def edit_issues(r: dict) -> list[str]:
    """Automatic pass/fail rules for a prepared edit (engineering thresholds)."""
    if r.get("status") != "ok":
        return ["refused"]
    iss = []
    if not r.get("beat_ok"):
        iss.append("beat/downbeat off at intro or cue")
    if len(r.get("choruses", [])) == 0:
        iss.append("no chorus found")
    if r.get("outro_after_chorus") is None:
        iss.append("no outro")
    beat = 60.0 / r["bpm"] if r.get("bpm") else 0.5
    if r.get("vocal_after_intro_s") is not None and r["vocal_after_intro_s"] > 2 * beat + 0.05:
        iss.append("vocal starts >2 beats after intro")
    for k, lo, hi in (("intro_join_db", -4.0, 4.0), ("outro_join_db", -6.0, 3.0)):
        if r.get(k) is not None and not lo <= r[k] <= hi:
            iss.append(f"{k.split('_')[0]} level jump {r[k]:+.1f} dB")
    return iss


def edit_warnings(r: dict) -> list[str]:
    w = []
    if len(r.get("choruses", [])) == 1:
        w.append("only 1 chorus: mixes exit after it")
    if r.get("bed_vocal_bleed_db") is not None and r["bed_vocal_bleed_db"] > -8:
        w.append("loop bars carry loud singing (OTHER stem pulled down 9 dB)")
    elif r.get("bed_vocal_bleed_db") is not None and r["bed_vocal_bleed_db"] > -25:
        w.append("some singing in loop source bars")
    if r.get("grid_regular") is False:
        w.append("tempo drifts (raw beat grid)")
    return w


def played_minutes(rec: dict, ov: int = 8, *, style: str = "chorus",
                   work_dir: Path | None = None) -> float:
    """Approximate time a song occupies in a set: intro + cue..end of chorus 2
    (``style`` 'djedit' or 'groove' with ``work_dir``: intro + verse 1..chorus 2, in the song's own order)."""
    bars = rec["grid"]["bars"]
    if style in ("djedit", "groove") and work_dir is not None:
        try:
            w = djedit.load_words(work_dir, rec)
            ep = djedit.plan_edit(djedit.load_structure(work_dir, rec, w, mode=SECTIONS), rec, grid_of(rec), words=w)
            return (ep.exit_out_bar - ov) * (bars[1] - bars[0]) / 60.0
        except (ValueError, KeyError, FileNotFoundError):
            pass
    occ = rec["chorus"]["occurrences"]
    end = occ[1]["end_bar"] if len(occ) >= 2 else (occ[0]["end_bar"] if occ else len(bars) - 1)
    return (8 + end - rec["first_vocal_bar"] - ov) * (bars[1] - bars[0]) / 60.0


def edit_span_s(rec: dict, work_dir: Path) -> float | None:
    """Seconds the DJ edit plays of one song, from its intro entering under the previous song to the end of its mix
    chorus (``EditPlan.played_s``): the span the 120 s rule (``djedit.MAX_PLAY_S``) limits. None when no edit can be
    planned. The plan skips no section, so a song that is longer in its own order comes back longer than the limit,
    which is how the web pipeline finds it."""
    try:
        w = djedit.load_words(work_dir, rec)
        return float(djedit.plan_edit(djedit.load_structure(work_dir, rec, w, mode=SECTIONS), rec, grid_of(rec),
                                      words=w).played_s)
    except (ValueError, KeyError, FileNotFoundError):
        return None


def set_input_error(songs: list[Path], work: Path) -> str | None:
    """Why ``set`` cannot run on these inputs, said before the slow analysis: the planner (``setplan.song_profile``) finds
    a song at ``<root>/tracks/<two-digit number>``."""
    if work.name != "tracks":
        return f"--work must be a folder named tracks (got {work.name}): the set planner looks for WORK/../tracks/NN"
    wrong = [p.name for p in songs if not (p.stem.isascii() and p.stem.isdigit() and p.stem == f"{int(p.stem):02d}")]
    if wrong:
        return f"song files must be named by number, 01, 02, ... (got {', '.join(wrong)})"
    return None


def run_set(args) -> dict:
    """Client flow: analyse every song, plan the order, pick songs for the target
    duration, render with the standard transition and report."""
    args.out.mkdir(parents=True, exist_ok=True)
    songs, held = _screen_held(args)                 # before the order is planned: only a file without audio takes no place in it
    args = argparse.Namespace(**{**vars(args), "songs": songs})
    for end in ("start", "end"):
        if getattr(args, end, None) in {h["song"] for h in held if not h["in_the_mix"]}:
            log.warning("--%s names a file that gives no audio: the set is ordered without it", end)
            setattr(args, end, None)
    recs, profiles, unordered = {}, [], []
    for s in args.songs:
        try:
            recs[s.stem] = analyze(s, args.work / s.stem)
        except (ModelError, MemoryError):
            raise
        except Exception as exc:      # noqa: BLE001 -- a groove set plays it anyway; other styles cannot
            if args.style != "groove":
                raise
            log.warning("%s: no analysis (%s): it closes the set", s.stem, type(exc).__name__)
            unordered.append(s.stem)
            continue
        try:
            from .music import ensure_analysis      # deferred: music pulls librosa, only the chooser's facts need it
            ensure_analysis(args.work / s.stem)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:     # the chooser lists it as a missing fact
            log.warning("no music analysis for %s: %s", s.stem, type(exc).__name__)
        try:
            profiles.append(setplan.song_profile(s.stem, args.work.parent if args.work.name == "tracks" else args.work))
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            if args.style != "groove":
                raise
            log.warning("%s: no profile (%s): it closes the set", s.stem, type(exc).__name__)
            unordered.append(s.stem)
    kw = {}
    if getattr(args, "cooldown", None) is not None:
        kw["cooldown"] = args.cooldown
    if getattr(args, "max_running_drop", None) is not None:
        kw["max_running_drop"] = args.max_running_drop
    start, end = (None if x in unordered else x for x in (args.start, args.end))
    args = argparse.Namespace(**{**vars(args), "start": start, "end": end})
    plan_res = (setplan.plan_order(profiles, energy_shape=args.shape, start=args.start, end=args.end, **kw)
                if profiles else {"order": []})
    order = [p["id"] if isinstance(p, dict) else p for p in plan_res["order"]]
    account = None
    if getattr(args, "dj_order", False):
        order, plan_res, account = _dj_order(args, profiles, plan_res, recs, kw)
    played = {sid: played_minutes(recs[sid], style=args.style, work_dir=args.work / sid)
              for sid in order} if args.minutes else {}
    if args.minutes and sum(played.values()) > args.minutes:
        def replan(subset):
            return _replan(args, subset, account, kw)
        plan_res, order = setplan.shorten(profiles, played, plan_res, minutes=args.minutes, end=args.end,
                                          replan=replan)
    order = [*order, *unordered]
    by_stem = {s.stem: s for s in args.songs}
    songs = [by_stem[sid] for sid in order]
    write_json(args.out / "set_plan.json", {"order": order, "plan": plan_res,
                                            "requested": {"shape": args.shape, "start": args.start,
                                                          "end": args.end, "minutes": args.minutes,
                                                          **{k: v for k, v in kw.items()}},
                                            **({"dj_order": account} if account else {})})
    log.info("order: %s", " -> ".join(order))
    for note in plan_res.get("client_notes") or []:
        log.info("note: %s", note)
    margs = argparse.Namespace(songs=songs, work=args.work, out=args.out,
                               overlap=getattr(args, "overlap", 8), style=args.style,
                               ceiling=getattr(args, "ceiling", None),
                               revise=getattr(args, "revise", 0), held=held)
    if margs.revise:
        rep = revise_loop.revise_render(margs)
    else:
        rep = render_songs(margs)
    from .reason.explain import after_render      # deferred: the reason package pulls librosa via music
    after_render(args.out, args.work)
    return rep


def _dj_order(args, profiles: list[dict], plan_res: dict, recs: dict[str, dict],
              limits: dict) -> tuple[list[str], dict, dict]:
    """``(order, its plan, the account)`` of ``set --dj-order`` (``set_mind``): the DJ may choose another order among
    those inside the solver's limits."""
    from . import set_mind          # deferred: only --dj-order needs the knowledge pool and the request code
    def seconds(sid: str) -> float | None:
        try:
            return round(played_minutes(recs[sid], style=args.style, work_dir=args.work / sid) * 60.0, 1)
        except (ValueError, KeyError, IndexError, TypeError) as exc:     # a fact the DJ does without
            log.warning("no playing length for %s: %s", sid, type(exc).__name__)
            return None

    facts = {p["id"]: set_mind.facts(p, args.work / p["id"], play_s=seconds(p["id"])) for p in profiles}
    order, account = set_mind.think(profiles, facts, plan_res, shape=args.shape, start=args.start, end=args.end,
                                    limits=limits)
    log.info("dj order: %s", account["why"])
    if order != plan_res["order"]:
        plan_res = setplan.score_order(profiles, order, args.shape, start=args.start, end=args.end, **limits)
    return order, plan_res, account


def _replan(args, subset: list[dict], account: dict | None, limits: dict) -> dict:
    """The plan of a set shortened by ``--minutes``: the solver's, or the DJ's order of the songs that stay when he
    chose another one and it stays inside the limits of the solver's."""
    ids = {p["id"] for p in subset}
    start, end = (x if x in ids else None for x in (args.start, args.end))
    base = setplan.plan_order(subset, energy_shape=args.shape, start=start, end=end, **limits)
    if not account or account["choice"] == "solver":
        return base
    from . import set_mind          # deferred: as ``_dj_order``
    order = [i for i in account["order"] if i in ids]
    keep, why = set_mind.keeps_limits(subset, order, base["order"], args.shape, start, end, limits)
    account["shortened"] = {"kept_dj_order": keep is not None, "why": why}
    return keep or base


def _analysed_audio(track_dir: Path) -> Path | None:
    """The song file a work folder was analysed from, or None when it is not there any more."""
    record = track_dir / "analysis.json"
    if not record.exists():
        return None
    source = (json.loads(record.read_text(encoding="utf-8")).get("source") or {}).get("path")
    return Path(source) if source and Path(source).is_file() else None


def _write_record(track_dir: Path) -> Path:
    """The one analysis record of a song (``analysis_record.json``)."""
    from .analysis import record        # deferred: nothing else needs the package

    return record.write(track_dir, audio_path=_analysed_audio(track_dir))


def main(argv=None) -> None:
    try:
        _run(argv)
    except written.Stop as stop:       # a groove build inside a mix asks the DJ something
        log.error("%s", stop)
        raise SystemExit(stop.status) from None


def _run(argv) -> None:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:2] == ["intros", "pack"]:          # its own arguments: it takes finished files, not songs and stems
        from . import intro_pack                # deferred: only this command needs it

        raise SystemExit(intro_pack.main(argv[2:]))
    ap = argparse.ArgumentParser(prog="djai.lean")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("songs", nargs="+", type=Path)
    a.add_argument("--work", type=Path, required=True)
    a.add_argument("--v2", action="store_true",
                   help="also write analysis_v2.json + waveform_v2.json (tempo curve, voted beat 1, "
                        "phrases, hot cues, QA) and the song's one analysis_record.json; analysis.json is left unchanged")
    an = sub.add_parser("analysis", help="write analysis_record.json (schema analysis_record/1) for track work dirs")
    an.add_argument("tracks", nargs="+", type=Path, help="track work dirs (WORK/<song>)")
    pr = sub.add_parser("prepare", help="DJ edit per song: 8-bar intro + song + 8-bar outro")
    pr.add_argument("songs", nargs="+", type=Path)
    pr.add_argument("--work", type=Path, required=True)
    pr.add_argument("--out", type=Path, required=True)
    # a groove file is built and checked by ``intros build --engine groove``: this report reads the older edits only
    pr.add_argument("--style", choices=[s for s in STYLES if s != "groove"], default="djedit",
                    help="djedit (default): 8-bar intro -> verse 1 .. chorus 2 + outro; "
                         "chorus/outro: 8-bar intro + song + outro after chorus 3")
    st = sub.add_parser("set", help="plan the order (BPM/key/energy) and render the whole set")
    st.add_argument("songs", nargs="+", type=Path)
    st.add_argument("--work", type=Path, required=True)
    st.add_argument("--out", type=Path, required=True)
    st.add_argument("--shape", default="build", choices=setplan.SHAPES,
                    help="energy shape requested by the client (default: build up); start_high, "
                         "peak_end and low_end end with a cool-down of --cooldown songs")
    st.add_argument("--cooldown", type=int, default=None,
                    help="songs allowed to come down after the peak (peak_end/low_end; default 1/2)")
    st.add_argument("--max-running-drop", type=float, default=None,
                    help="energy a song may sit below the running peak of a rising stretch "
                         "(setplan.MAX_RUNNING_DROP when omitted)")
    st.add_argument("--revise", type=int, default=0, metavar="N",
                    help="self-review loop after planning (see `mix --revise`)")
    st.add_argument("--overlap", type=int, default=8, choices=range(4, 9))
    st.add_argument("--varied-joins", action="store_true",
                    help="with --style groove: the chooser picks each transition (not yet approved by ear), "
                         "instead of the regular one on every join")
    st.add_argument("--fixed-joins", action="store_true",
                    help="no transition chooser: the old fixed 8-bar blend and tempo cut on every join")
    st.add_argument("--ceiling", type=float, default=None,
                   help="true-peak ceiling of the delivered file, dBTP (default -6, the owner's hard rule; with --style groove -1, the published standard)")
    st.add_argument("--dj-order", action="store_true",
                    help="a model reads the knowledge pool and may choose another order among those inside the "
                         "solver's limits (set_mind.py; sends song facts without titles or names, costs requests; "
                         "no order has been heard)")
    st.add_argument("--start", default=None, help="song stem that must open the set")
    st.add_argument("--end", default=None, help="song stem that must close the set")
    st.add_argument("--minutes", type=float, default=None,
                    help="target total duration; songs are taken in planned order until it is reached")
    st.add_argument("--style", choices=STYLES, default="djedit",
                    help="transition/edit style (see `mix --style`)")
    ip = sub.add_parser("intros", help="intros v2 (docs/products/INTROS-V2.md); `intros plan` prints where each song "
                                       "enters, no audio written; `intros build` writes the edit WAV and its QA report; "
                                       "`intros listen --engine groove` hears a built one without building it again; "
                                       "`intros trap SONG_1 SONG_2 --engine groove` tries the listener on made faults "
                                       "(`intros trap --pairs`: as a choice between two clips of made songs); "
                                       "`intros pack` zips the approved files (intro_pack.py)")
    ip.add_argument("action", choices=("plan", "build", "listen", "trap"))
    ip.add_argument("songs", nargs="*", type=Path)
    ip.add_argument("--stems", type=Path, default=None,
                    help="DIR/<song stem>/ holds drums.* and vocals.* (build also bass.* and other.*)")
    ip.add_argument("--out", type=Path, default=None, help="build: directory for <stem>_edit.wav, _qa.json, _qa.png")
    ip.add_argument("--energy", choices=("clean", "club", "hype"), default="club",
                    help="build: Transition Energy to try first; a failing QA falls back hype -> club -> clean")
    ip.add_argument("--analysis", type=Path, default=None,
                    help="build: analysis.json of the song (chorus 1 position for the effect picker). Default: the cached "
                         "record in the stems or --out directory, else analyze.analyze runs and caches it in --out; "
                         "without sections the report says pick_degraded")
    ip.add_argument("--bass", choices=("auto", "on", "off"), default="auto",
                    help="build: bass layer under the loop (auto: house/techno/reggaeton with no vocal in the loop)")
    ip.add_argument("--tease", choices=("drums", "tease"), default="tease",
                    help="build: tease (default) adds a filtered stab of the song's melody stem to the last bars; drums "
                         "keeps the drums-only intro. Sits beside --energy; a tease that cannot be built or fails QA "
                         "falls back to drums with the reason in the report")
    ip.add_argument("--full-intro", action="store_true", help="keep the skit/pad/lead-in: no loop, no splice, no FX")
    ip.add_argument("--family", default=None, help="genre family for the intro length (genre_rules.json keys)")
    ip.add_argument("--margin", type=float, default=None, help="genre margin; under 0.15 the length is 8 bars")
    ip.add_argument("--engine", choices=("v2", "groove"), default="v2",
                    help="build: groove writes a tagged MP3 and <stem>_qa.json (docs/products/INTROS-V3.md; the other "
                         "build options belong to v2)")
    ip.add_argument("--measured", action="store_true",
                    help="trap: the same made faults, and half-strength ones, through the measured checks only; asks and "
                         "sends nothing, needs no caps, takes two songs or more")
    ip.add_argument("--pairs", action="store_true",
                    help="trap: the listener picks between two clips, asked both ways round, on two made songs "
                         "(intro_pairs.py); takes no songs, needs --out and --run-cap-usd of 1 at most")
    ip.add_argument("--explain", action="store_true",
                    help="trap --measured: for each alarm on an untouched file also its reading there, the song's own reading "
                         "at the same spot, and what the build did to that bar")
    ip.add_argument("--dj-approves", action="store_true",
                    help="listen, groove: the DJ agent decides in place of the owner (DJAI-655): its written answer "
                         "builds the next version from the stems, 3 versions at most; a decided song keeps nothing but "
                         "its report and MP3")
    ip.add_argument("--accept-overrun", action="store_true",
                    help="listen, trap: a reply cost more than was reserved and stopped the run; you checked, go on")
    ip.add_argument("--by-sheet", action="store_true",
                    help="listen, groove: nobody listens (DJAI-657): the DJ agent approves in writing from a measured "
                         "sheet, the verdict says NOT HEARD, nothing is sent; implies --dj-approves")
    ip.add_argument("--rebuild", action="store_true", help="build, groove: build a song again although it was decided")
    ip.add_argument("--no-mend", action="store_true",
                    help="build, groove: do not check every bar of the remade song against what is played and repair the "
                         "ones off (bar_mend, DJAI-538; on by default)")
    bt = sub.add_parser("booth", help="play a booth score to mix.wav, check it, write the receipt and the next question")
    bt.add_argument("score", type=Path, help="the score, JSON (booth/score.py)")
    bt.add_argument("--songs", type=Path, required=True, help="folder with one song folder per number (booth.deck)")
    bt.add_argument("--out", type=Path, required=True)
    dj = sub.add_parser("dj", help="the DJ writes a whole mix with the knowledge pool before him, plays it in the booth and revises it")
    dj.add_argument("task", type=Path, help="text file: what the mix is for")
    dj.add_argument("--songs", type=Path, required=True, help="folder with one song folder per number (booth.deck)")
    dj.add_argument("--out", type=Path, required=True)
    dj.add_argument("--model", default=os.environ.get("DJAI_DJ_MODEL"), help="the one model that may answer (or DJAI_DJ_MODEL)")
    dj.add_argument("--competition", action="store_true", help="a competition entry: limits written for customers' mixes do not bind him")
    m = sub.add_parser("mix")
    m.add_argument("songs", nargs="+", type=Path)
    m.add_argument("--work", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--overlap", type=int, default=8, choices=range(4, 9))
    m.add_argument("--varied-joins", action="store_true",
                    help="with --style groove: the chooser picks each transition (not yet approved by ear), "
                         "instead of the regular one on every join")
    m.add_argument("--dj", action="store_true",
                   help="with --style groove: the DJ step (dj_mind) reads the knowledge pool for every join and compares "
                        "the best versions by ear (not yet approved by ear)")
    m.add_argument("--all-techniques", action="store_true",
                   help="with --dj: let it play other techniques than the regular transition (the owner's rule for the "
                        "first mixes is the regular one only, DJAI-521)")
    m.add_argument("--allow", default="", metavar="LIST",
                   help="with --dj --all-techniques: extra techniques for the owner's trials, comma-separated: roll,word_loop,scratch")
    m.add_argument("--fixed-joins", action="store_true",
                   help="no transition chooser: the old fixed 8-bar blend and tempo cut on every join")
    m.add_argument("--style", choices=STYLES, default="djedit",
                   help="djedit (default): every song as a DJ edit (intro -> verse 1 "
                        ".. chorus 2), next intro under the last 8 bars of that chorus; "
                        "chorus: next intro rides under the last bars of chorus 2 (DJAI-003); "
                        "outro: chorus 2 -> 8-bar outro, next intro plays under the outro; "
                        "groove: the one-tempo files of `intros build --engine groove`, joined by the regular transition")
    m.add_argument("--ceiling", type=float, default=None,
                   help="true-peak ceiling of the delivered file, dBTP (default -6, the owner's hard rule; with --style groove -1, the published standard)")
    m.add_argument("--revise", type=int, default=0, metavar="N",
                   help="self-review loop: render, critique (djai.lean.ears), apply the revise plan "
                        "to per-deck engine parameters and re-render up to N times; the best-scoring "
                        "render is the output (revise_log.json). 2-3 is a good choice; 0 = off")
    for sp in (ip, m, st):
        sp.add_argument("--decide", action="store_true",
                        help="groove builds only: a listening model may choose another version of an intro (decide.py; "
                             "sends audio only with --owner-heard, costs requests; not yet accepted by ear)")
        sp.add_argument("--review", action="store_true",
                        help="groove builds only: a second role hears each intro and may ask for another version "
                             "(reviewer.py; with `mix --dj` the joins too; sends audio, costs requests; not measured)")
        owner_gate.add_flags(sp)
        sp.add_argument("--song-cap-usd", type=float, default=0.0,
                        help="groove builds only: the most one song may cost in listening; without both caps nothing is sent")
        sp.add_argument("--run-cap-usd", type=float, default=0.0,
                        help="groove builds only: the most the whole run (the --out folder) may cost in listening")
    for sp in (pr, m, st):
        sp.add_argument("--sections", choices=("auto", "structure", "analysis"), default="auto",
                        help="djedit section data: WORK/<song>/structure.json when present (auto), "
                             "required (structure), or derived from analysis.json (analysis)")
    for sp in (m, st):
        sp.add_argument("--allow-held", action="store_true",
                        help="groove mixes only: a song its build holds (deliver \"hold\") keeps its made intro "
                             "instead of entering with its own opening; the report says so")
        sp.add_argument("--keep-scratch", action="store_true",
                        help="keep decks/, deck_signals/ and the *.npy signals. Without them a later `ears` run "
                             "hears less than the critic that ran at the end of the render")
    args = ap.parse_args(argv)
    if args.cmd == "mix":
        args.allow = tuple(dict.fromkeys(x.strip() for x in args.allow.split(",") if x.strip()))
        if bad := [x for x in args.allow if x not in ("roll", "word_loop", "scratch")]:
            ap.error(f"--allow has no {', '.join(bad)}; only roll, word_loop, scratch")
        if args.dj and (args.style != "groove" or args.fixed_joins):
            ap.error("--dj needs --style groove and cannot be used with --fixed-joins")
        if args.all_techniques and not args.dj:
            ap.error("--all-techniques needs --dj")
        if args.allow and not args.all_techniques:
            ap.error("--allow needs --dj --all-techniques")
    global SECTIONS, DECIDE, REVIEW, HEAR_REBUILDS, OWNER_HEARD, CAPS
    CAPS = {name: value for name in ("song_cap_usd", "run_cap_usd") if (value := getattr(args, name, 0.0))}
    OWNER_HEARD, HEAR_REBUILDS = getattr(args, "owner_heard", False), getattr(args, "hear_rebuilds", False)
    if HEAR_REBUILDS and not args.owner_heard:
        ap.error("--hear-rebuilds needs --owner-heard (DJAI-476)")
    DECIDE, REVIEW = getattr(args, "decide", False), getattr(args, "review", False)
    by_sheet = getattr(args, "by_sheet", False)
    dj_approves = getattr(args, "dj_approves", False) or by_sheet
    if REVIEW and not (args.owner_heard or dj_approves):
        ap.error("--review sends new renders to a listening model: add --owner-heard once the owner has heard this build (DJAI-476)")
    if (DECIDE or REVIEW) and (args.engine if args.cmd == "intros" else args.style) != "groove":
        ap.error("--decide and --review are for the groove engine (intros --engine groove, mix/set --style groove)")
    SECTIONS = getattr(args, "sections", "auto")
    if args.cmd == "intros":
        from . import intro_anchor, intro_render       # deferred: pull the analysis modules
        if args.accept_overrun and args.out is not None:
            from . import intro_ear, song_budget       # deferred: as groove_build
            song_budget.allow_again(args.out / intro_ear.LEDGER)
        if dj_approves and args.action != "listen":
            ap.error("--dj-approves is for intros listen (DJAI-655)")
        if by_sheet and REVIEW:
            ap.error("--by-sheet asks no listener: --review does not go with it")
        if dj_approves and DECIDE:
            ap.error("--decide is not used with --dj-approves: another version is built only on the DJ's written word")
        if args.pairs:
            if args.action != "trap" or args.measured or args.songs or args.out is None:
                ap.error("--pairs is for intros trap, with --out and no songs and no --measured")
            from . import intro_pairs, intro_trap      # deferred: as groove_build
            try:
                found = intro_pairs.run(args.out, CAPS.get("run_cap_usd", 0.0))
            except intro_trap.Refused as exc:
                ap.error(str(exc))
            log.info("%s", intro_pairs.table(found))
            if not found["passed"]:
                raise SystemExit(NEEDS_ATTENTION)
            return
        if not args.songs:
            ap.error("name at least one song")
        if args.explain and not args.measured:
            ap.error("--explain is for intros trap --measured")
        if args.measured and args.action != "trap":
            ap.error("--measured is for intros trap")
        if args.action == "trap" and args.measured:
            if args.engine != "groove" or args.out is None:
                ap.error("intros trap --measured needs --engine groove and the --out folder of the build")
            from . import intro_measured, intro_trap  # deferred: as groove_build
            try:
                found = intro_measured.run(args.songs, args.out, args.stems)
            except intro_trap.Refused as exc:
                ap.error(str(exc))
            log.info("%s", intro_measured.table(found))
            if args.explain:
                log.info("%s", intro_measured.explain(found))
            if not found["passed"]:
                raise SystemExit(NEEDS_ATTENTION)
            return
        if args.action == "trap":
            if args.engine != "groove" or args.out is None or len(args.songs) != 2:
                ap.error("intros trap needs --engine groove, the --out folder of the build and two built songs")
            if len(CAPS) < 2:
                ap.error("intros trap sends nothing without --song-cap-usd and --run-cap-usd")
            from . import intro_trap                  # deferred: as groove_build
            try:
                found = intro_trap.run(*args.songs, args.out, **CAPS)
            except intro_trap.Refused as exc:
                ap.error(str(exc))
            log.info("%s", intro_trap.table(found))
            if not found["passed"]:
                raise SystemExit(NEEDS_ATTENTION)
            return
        if args.action != "listen" and args.stems is None:
            ap.error("intros plan and build need --stems")
        if args.action == "listen" and (args.engine != "groove" or args.out is None):
            ap.error("intros listen needs --engine groove and the --out folder of the build")
        if args.action == "build" and args.engine == "groove" and (DECIDE or REVIEW):
            ap.error("intros build asks no model: --decide and --review belong to intros listen")
        if args.action == "build" and (args.out is None or args.full_intro):
            ap.error("intros build needs --out and has no --full-intro (the full-intro file is not rendered yet)")
        if args.engine == "groove":
            unused = [flag for flag, given in (
                ("--energy", args.energy != "club"), ("--analysis", args.analysis is not None),
                ("--bass", args.bass != "auto"), ("--tease", args.tease != "tease"),
                ("--family", args.family is not None), ("--margin", args.margin is not None)) if given]
            if args.action == "plan":
                ap.error("--engine groove is for intros build and listen; intros plan shows the v2 anchor")
            if unused:
                ap.error(f"--engine groove has no {', '.join(unused)} (v2 options)")
        elif args.no_mend:
            ap.error("--no-mend is for --engine groove")
        names: set[str] = set()                        # groove files of this batch
        held = 0                                       # groove songs their build holds
        stopped = 0                                    # the exit status of songs waiting for the DJ's answers
        for s in args.songs:
            try:
                if args.action == "plan":
                    log.info("%s", intro_anchor.format_plan(intro_anchor.plan_song(
                        s, args.stems / s.stem, family=args.family, margin=args.margin, full_intro=args.full_intro)))
                elif args.engine == "groove":
                    from . import groove_build             # deferred: the groove stages pull scipy and soxr
                    if args.action == "listen":
                        built = groove_build.hear_song(s, args.out, **_ears(),
                                                       **({"dj_approves": True} if dj_approves else {}),
                                                       **({"by_sheet": True} if by_sheet else {}),
                                                       **({"stems_dir": args.stems / s.stem} if args.stems else {}))
                    else:                                  # building asks no model: ``intros listen`` does that
                        built = groove_build.build_song(s, args.stems / s.stem, args.out, number=_free_number(s, names),
                                                        listen=False, **({"mend": False} if args.no_mend else {}),
                                                        **({"rebuild": True} if args.rebuild else {}))
                    held += built.get("deliver") == "hold"
                    log.info("%s", groove_build.format_build(built))
                else:
                    log.info("%s", intro_render.format_build(intro_render.build_song(
                        s, args.stems / s.stem, args.out, level=args.energy, family=args.family, margin=args.margin,
                        bass_layer={"auto": None, "on": True, "off": False}[args.bass], analysis=args.analysis,
                        tease=args.tease)))
            except written.Stop as e:    # the other songs go on, so that all their questions can be answered at once
                stopped = max(stopped, e.status)
                log.info("%s: %s", intro_label.label(s), e)
            except Exception as e:       # one song never stops the batch
                if args.engine == "groove":                # the number only: no title, artist or file name
                    why = intro_label.scrub(str(e), (s.name, s.stem, *s.stem.split(" - ")))
                    log.info("%s: FAILED %s: %s", intro_label.label(s), type(e).__name__, why)
                else:
                    log.info("%s: FAILED %s: %s", s.name, type(e).__name__, e)
        if stopped:
            raise SystemExit(stopped)
        if args.action != "plan" and args.engine == "groove" and held:
            log.error("%d song(s) held: see HELD above and the _qa.json", held)
            raise SystemExit(NEEDS_ATTENTION)
        return
    if args.cmd == "booth":
        from .booth import run as booth_run          # deferred: the booth pulls the daw and scipy
        try:
            score = json.loads(args.score.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            ap.error(f"the score cannot be read: {exc}")
        status = booth_run.run(score, args.songs, args.out)
        if status:
            log.error("booth: see %s", args.out / "next_question.txt")
            raise SystemExit(status)
        return
    if args.cmd == "dj":
        if not args.model:
            ap.error("name the DJ's model: --model or DJAI_DJ_MODEL")
        from .booth import dj as booth_dj            # deferred: the booth pulls the daw and scipy
        made = booth_dj.make(args.task.read_text(encoding="utf-8"), args.songs, args.out, booth_dj.closed_book(args.model),
                             competition=args.competition)
        if not made["done"]:
            log.error("dj: not signed after %d turns, see %s", len(made["turns"]), args.out / "dj.json")
            raise SystemExit(1)
        return
    if args.cmd == "analysis":
        for t in args.tracks:
            log.info("wrote %s", _write_record(t))
        return
    if args.cmd == "analyze":
        for s in args.songs:
            r = analyze(s, args.work / s.stem)
            log.info("%s %s", s.name, json.dumps(r["chorus"]["occurrences"]))
            if args.v2:
                v2 = upgrade.upgrade_analysis(args.work / s.stem, mix_path=s, force=True)
                log.info("%s v2 beat-1 margin %s offset vs v1 %s qa %s", s.name, v2["grid_v2"]["phase_vote"]["margin"],
                         v2["bar_offset_vs_v1"].get("beats"), [f["code"] for f in v2["qa"]["flags"]])
                log.info("wrote %s", _write_record(args.work / s.stem))
        return
    before = _scratch_files(args.out)
    if args.cmd == "set":
        problem = set_input_error(args.songs, args.work)
        if problem:
            ap.error(problem)
        run_set(args)
        remove_scratch(args, before)
        _exit_on_attention(args.out)
        return
    if args.cmd == "prepare":
        prepare_all(args.songs, args.work, args.out, style=args.style)
        return
    if getattr(args, "revise", 0):
        revise_loop.revise_render(args)
    else:
        render_songs(args)
    remove_scratch(args, before)
    _exit_on_attention(args.out)


def _free_number(song: Path, names: set[str]) -> int | None:
    """None, or a track number for a song whose tags would give it the file name of an earlier song of the batch: the groove
    export names files by artist and title and overwrites. The name it will get is added to ``names``."""
    from . import groove_export             # deferred: as groove_build
    try:
        tags = groove_export.read_tags(song)
    except Exception:          # noqa: BLE001 - unreadable tags: build_song says what is wrong with the file
        tags = {}
    number, n = None, 0
    while (name := groove_export.file_name(tags, song.stem, number=number).lower()) in names:
        n += 1
        number = n
    names.add(name)
    return number


def _scratch_files(out: Path) -> dict[Path, int]:
    """Every file now under the scratch names in ``out``, with the time it was last written."""
    found = {}
    for p in map(out.joinpath, SCRATCH):
        for f in p.rglob("*") if p.is_dir() else [p]:
            if f.is_file():
                found[f] = f.stat().st_mtime_ns
    return found


def remove_scratch(args, before: dict[Path, int]) -> None:
    """After a successful render from the command line, drop what only the critic reads (about 2 GB per 10
    songs): ``ears`` opens decks/ (introcheck), and vocal_tracks.npy, deck_tracks.npy or deck_spans.json with
    deck_signals/ (``stream.open_deck_signals``), and judges less without them, so it runs first unless the
    revise loop already judged this render. Kept when it could not finish. ``--keep-scratch`` keeps them.
    ``before`` is ``_scratch_files`` at the start of the run: a file unchanged since then is not this run's, so
    it stays, and so does its folder. Web jobs don't come here: ``web.retention`` deletes theirs. The sound is
    already on disk."""
    if args.keep_scratch:
        return
    out, judged = Path(args.out), Path(args.out) / "critique.json"
    try:
        if judged.is_file() and judged.stat().st_mtime >= (out / "mix.mp3").stat().st_mtime:
            rep = json.loads(judged.read_text())
        else:
            rep = ears.critique(out, work_dirs=[str(args.work)])
    except Exception as exc:          # noqa: BLE001 - the mix is done; a critic failure must not lose it
        log.warning("scratch kept: the critic could not run (%s)", type(exc).__name__)
        return
    if rep.get("errors"):
        log.warning("scratch kept: the critic did not finish (%s)", ", ".join(sorted(rep["errors"])))
        return
    gc.collect()                      # Windows cannot delete a file that is still memory-mapped
    for f, stamp in _scratch_files(out).items():
        if before.get(f) != stamp:
            try:
                f.unlink()
            except OSError as exc:
                log.warning("scratch: could not delete %s (%s)", f.name, type(exc).__name__)
    for name in SCRATCH:
        try:
            (out / name).rmdir()      # only if empty; a plain file or a missing name raises too
        except OSError:
            pass


def _cached_deck(cache: dict | None, key, build):
    """build() -> (deck, rec), memoised in ``cache`` by ``key``; the cached deck is
    a pristine copy (render_songs pages its arrays to disk and trims them)."""
    if cache is None:
        return build()
    if key not in cache:
        d, r = build()
        cache[key] = (copy.copy(d), copy.deepcopy(d.info), list(d.bar_frames), d.exit_bar, r)
    d0, info, bars, exit_bar, r = cache[key]
    d = copy.copy(d0)
    d.info, d.bar_frames, d.exit_bar = copy.deepcopy(info), list(bars), exit_bar
    return d, r


def _choose_joins(args, decks: list[Deck], cache: dict | None) -> tuple:
    """The transition chooser's pick for this song order, once per order across revise rounds: a later round keeps the
    joins and plays its own decks, or its trims and overrides would be ignored. Library callers that ask for no chooser,
    and any set under two songs, keep ``plan``'s fixed shapes. Returns ((decks, shapes), account)."""
    style = getattr(args, "style", "")
    dj = style == "groove" and getattr(args, "dj", False)          # implies the chooser and its facts
    varied = style == "groove" and (dj or getattr(args, "varied_joins", False))
    if style == "groove" and not varied:             # the owner's regular transition on every join
        return (decks, [REGULAR] * (len(decks) - 1)), {"fixed": REGULAR.technique}
    if getattr(args, "fixed_joins", False) or len(decks) < 2 or not (varied or style == "djedit"):
        return None, None
    from .chooser import plan_transitions, replay      # deferred: chooser pulls librosa, music and reason; only joins need it
    key = ("chooser", tuple(d.name for d in decks))
    if cache is not None and key in cache:
        shapes, acct = cache[key]
        return (replay(decks, shapes), shapes), acct
    try:
        if dj:
            from .dj_mind import think      # deferred: as the chooser
            for d, song in zip(decks, getattr(args, "songs", ())):
                d.info.setdefault("genre", mastering.detect_family(args.work / song.stem))     # the pool's genre advice
            chosen, shapes, acct = think(decks, allowed=getattr(args, "allow", ()), overlap=getattr(args, "overlap", 8), tracks=None,
                                         regular_only=not getattr(args, "all_techniques", False),
                                         owner_heard=getattr(args, "owner_heard", False),
                                         hear_rebuilds=getattr(args, "hear_rebuilds", False))
            if getattr(args, "review", False):
                from .reviewer import review_joins      # deferred: as the chooser
                shapes, acct = review_joins(chosen, shapes, acct, overlap=getattr(args, "overlap", 8),
                                            owner_heard=getattr(args, "owner_heard", False),
                                            hear_rebuilds=getattr(args, "hear_rebuilds", False),
                                            regular_only=not getattr(args, "all_techniques", False))
        else:
            chosen, shapes, acct = plan_transitions(decks, tracks=None if varied else args.work)      # groove decks bring their own facts
    except Exception as exc:     # the songs still play, on the old fixed joins, and the manifest says so
        log.exception("transition chooser failed: fixed joins")
        chosen, shapes, acct = decks, [REGULAR] * (len(decks) - 1) if dj else None, {"failed": f"{type(exc).__name__}: {exc}"}
    if cache is not None:
        cache[key] = (shapes, acct)
    return (chosen, shapes), acct


def _keep_frames(d: Deck) -> int:
    """Frames of a deck that are played (+1 bar for the release)."""
    if d.exit_bar is None:
        return len(d.mix)
    return min(len(d.mix), d.bar_frames[min(len(d.bar_frames) - 1, d.exit_bar + 1)])


def _disk_cached_deck(cache: dict, key, build):
    """Like ``_cached_deck`` for long sets: the played span of the pristine deck is
    paged to ``cache['_dir']`` once and memory-mapped on every round (no deck is
    held in RAM between rounds, none is rebuilt unless its build overrides change)."""
    if key not in cache:
        d, r = build()
        keep = _keep_frames(d)
        root = Path(cache["_dir"])
        root.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha1(repr(key).encode()).hexdigest()[:12]
        paths = {}
        for attr in ("mix", "vocals"):
            paths[attr] = root / f"{h}_{attr}.npy"
            np.save(paths[attr], np.ascontiguousarray(getattr(d, attr)[:keep], np.float32))
        meta = copy.copy(d)
        meta.mix = meta.vocals = None
        cache[key] = (meta, copy.deepcopy(d.info), [b for b in d.bar_frames if b <= keep], d.exit_bar, r,
                      paths)
        del d
    meta, info, bars, exit_bar, r, paths = cache[key]
    d = copy.copy(meta)
    d.info, d.bar_frames, d.exit_bar = copy.deepcopy(info), list(bars), exit_bar
    for attr, f in paths.items():
        setattr(d, attr, np.load(f, mmap_mode="r"))
    d.info["_paged_from"] = {k: str(v) for k, v in paths.items()}
    return d, r


def ceiling_of(args) -> float:
    """The true-peak ceiling of the delivered file: the one asked for, else the style's own (groove files are made to
    the published standard, -14 LUFS under -1 dBTP; -14 LUFS doesn't fit under the older styles' -6)."""
    asked = getattr(args, "ceiling", None)
    if asked is not None:
        return float(asked)
    return standard_level.CEILING_DBTP if args.style == "groove" else MASTER_CEILING_DBTP


def _regular_only(args) -> bool:
    """Is every join of this groove mix meant to be the owner's regular transition (DJAI-521)?"""
    if getattr(args, "style", "") != "groove" or getattr(args, "fixed_joins", False):
        return False
    return not (getattr(args, "all_techniques", False) if getattr(args, "dj", False) else getattr(args, "varied_joins", False))


def _faded(shapes: list | None, decks: list[Deck], *, everywhere: bool = False) -> list | None:
    """``shapes`` with a plain fade on every join that touches a ``no_blend`` song (``everywhere``: on all joins)."""
    touched = [everywhere or bool(a.info.get("no_blend") or b.info.get("no_blend")) for a, b in zip(decks, decks[1:])]
    if not any(touched):
        return shapes
    return [FADE if t else s for s, t in zip(shapes or [FIXED_BLEND] * len(touched), touched)]


def _exit_on_attention(out: Path) -> None:
    """Exit status 2 when the mix was made but a join is not what was asked: the report names it."""
    try:
        lines = json.loads((Path(out) / "mix_report.json").read_text(encoding="utf-8")).get("needs_attention")
    except (OSError, ValueError):
        return
    if lines:
        log.error("the mix was made but needs attention (%d):\n%s", len(lines), "\n".join(lines))
        raise SystemExit(NEEDS_ATTENTION)


def render_songs(args, overrides: dict | None = None, cache: dict | None = None) -> dict:
    """Render the mix. ``overrides``: {song stem: {param: value}} from the revise
    loop (``BUILD_KEYS``/``MIX_KEYS``); ``cache``: dict reused across revise rounds
    so decks whose build parameters did not change are not rebuilt."""
    overrides = overrides or {}
    args.out.mkdir(parents=True, exist_ok=True)
    held = getattr(args, "held", None)          # set by ``run_set``, which screens before it orders
    if held is None and getattr(args, "plain", None):
        held = []                               # the caller decided which songs play plainly; the rest are built
    if held is None:
        songs, held = _screen_held(args)
        args = argparse.Namespace(**{**vars(args), "songs": songs})
    decks, recs = [], []
    deck_dir = args.out / "decks"
    deck_dir.mkdir(exist_ok=True)
    big = len(args.songs) > 4
    prev_cue = None      # DJAI-090: no song's cue fill repeats the previous song's
    for i, s in enumerate(args.songs):
        ov = dict(overrides.get(s.stem) or {})
        last = i == len(args.songs) - 1
        bov = {k: ov[k] for k in BUILD_KEYS if k in ov}
        if prev_cue:
            bov["cue_fill_avoid"] = prev_cue
        kw = {"overrides": bov} if bov else {}      # mix-only overrides never reach build_deck
        bkey = (s.stem, last, args.style, json.dumps(bov, sort_keys=True))
        def _build():
            held_ok = {"allow_held": True} if getattr(args, "allow_held", False) else {}
            held_ok.update({"own_reason": h["reason"] for h in held
                            if h["song"] == s.stem and h.get("intro") == "own opening"})
            if why := (getattr(args, "plain", None) or {}).get(s.stem):
                held_ok = {"plain": why}
            return build_deck(s, args.work / s.stem, last=last, save_prepared=None, style=args.style, **kw, **held_ok)
        if cache is not None and "_dir" in cache:
            d, r = _disk_cached_deck(cache, bkey, _build)
        else:
            d, r = _cached_deck(cache if not big else None, bkey, _build)
        prev_cue = _cue_fill(d)
        d.info["overrides"] = ov
        prof = args.work / s.stem / "profile.json"     # Camelot key for the mix's key rule
        if "camelot" not in d.info and prof.exists():
            try:
                d.info["camelot"] = json.loads(prof.read_text()).get("camelot")
            except (ValueError, OSError):
                pass
        if not big:
            save_wav(args.out / f"prepared_{i + 1}_{s.stem}.wav", d.mix, SAMPLE_RATE)
        # keep only the played span (+1 bar for the release) and page it from disk
        paged = d.info.pop("_paged_from", None)
        if paged:                    # long-set revise cache: link the paged files, no copy
            for attr, src in paged.items():
                f = deck_dir / f"{i + 1:02d}_{s.stem}_{attr}.npy"
                f.unlink(missing_ok=True)
                f.symlink_to(Path(src).resolve())
        else:
            keep = _keep_frames(d)
            for attr in ("mix", "vocals"):
                f = deck_dir / f"{i + 1:02d}_{s.stem}_{attr}.npy"
                np.save(f, np.ascontiguousarray(getattr(d, attr)[:keep], np.float32))
                setattr(d, attr, np.load(f, mmap_mode="r"))
            d.bar_frames = [b for b in d.bar_frames if b <= keep]
        decks.append(d)
        recs.append(r)
        log.info("prepared %d/%d %s", i + 1, len(args.songs), s.stem)
    # DJAI-068: peak matching. Every song is gained so its played part peaks at -3 dBTP (the pre-master working level);
    # mix.render then masters the finished mix to -6 dBTP and the genre family's PLR band (mastering.py, 3 Dec 2026).
    # Groove files are finished at one loudness already (DJAI-496): matching their peaks would only undo that.
    level = standard_level.TARGET_LUFS if args.style == "groove" else None
    rows = levels.song_peak_trims(decks, SAMPLE_RATE) if level is None else []
    for d, r in zip(decks, rows):
        dt = float((d.info.get("overrides") or {}).get("trim_db", 0.0))
        if dt:
            # revise loop: channel trim nudged by the ears (a lift goes through the
            # per-song limiter so the song's peaks stay at -3 dBTP)
            r["trim_db"] += dt
            r["lift_db"] = r.get("lift_db", 0.0) + max(0.0, dt)
            d.trim_db = r["trim_db"]
            d.info["trim_db"] = round(r["trim_db"], 2)
            d.info["trim_override_db"] = dt
    for i, (d, r) in enumerate(zip(decks, rows)):
        if r["lift_db"] <= 0:
            continue
        # lifted quiet song: peaks held at -3 dBTP (0.3 dB margin for inter-sample)
        lin = float(10 ** ((-3.3 - d.trim_db) / 20))
        m2, v2, linfo = limit(np.asarray(d.mix), np.asarray(d.vocals), lin, SAMPLE_RATE)
        for attr, arr in (("mix", m2), ("vocals", v2)):
            f = deck_dir / f"{i + 1:02d}_{d.name}_{attr}.npy"
            setattr(d, attr, None)           # Windows cannot delete a file that is still memory-mapped
            gc.collect()
            f.unlink(missing_ok=True)        # may be a link into the revise cache: never write through it
            np.save(f, arr)
            setattr(d, attr, np.load(f, mmap_mode="r"))
        d.info["peak_limiter"] = linfo
    for d in decks:
        d.info["loudness_target"] = f"songs and mix at {level:g} LUFS, no compressor" if level is not None else "songs peak-matched at -3 dBTP (DJAI-068); master -6 dBTP, PLR band by genre (mastering.py)"
    log.info("peak trims: %s", ", ".join(f"{r['name']} {r['trim_db']:+.1f}" for r in rows))
    mixov = overrides.get("_mix") or {}
    # DJAI-064: every client song plays; a join no tempo relation can blend is a tempo cut
    plain = [d for d in decks if d.info.get("own_opening")]
    held = [*(held or []), *({"song": d.name, "reason": d.info["held"], "in_the_mix": True, "intro": "own opening"}
                             for d in plain if d.name not in {h["song"] for h in held or []})]
    try:
        shapes, chooser = _choose_joins(args, decks, cache)
    except (ModelError, MemoryError):
        raise
    except Exception as exc:          # noqa: BLE001
        if not plain:
            raise
        log.warning("no chosen joins with a plain song in the mix: %s", type(exc).__name__)
        shapes, chooser = None, None
    if chooser:
        decks, shapes = shapes
        if shapes and "overlap" in mixov:      # a revise round's shorter overlap reaches the chosen blends too
            shapes = [replace(s, overlap=min(s.overlap, int(mixov["overlap"]))) if s.overlap else s for s in shapes]
    shapes = _faded(shapes, decks, everywhere=getattr(args, "fade_all", False))
    p = plan(decks, overlap=int(mixov.get("overlap", args.overlap)), allow_cuts=True, techniques=shapes)
    for d, s in zip(decks, args.songs):                 # the engine's genre result picks the PLR band (mastering.py)
        d.info.setdefault("genre", mastering.detect_family(args.work / s.stem))
    rep = render(decks, p, args.out, master_ceiling_dbtp=ceiling_of(args), level_lufs=level)
    rep["tracks"] = [{"name": d.name, "bpm": d.bpm, **d.info} for d in decks]
    if _regular_only(args) and p.get("cuts") and any(p["cuts"]):
        from .dj_mind import attention_lines, cut_joins          # deferred: as the chooser
        cut = cut_joins(decks, p, overlap=int(mixov.get("overlap", args.overlap)))
        rep["needs_attention"] = attention_lines(cut)
        rep["cut_joins"] = cut
    if held:
        rep["needs_attention"] = [*map(_held_line, held), *rep.get("needs_attention", [])]
        rep["held_songs"] = held
    manifest = rep.setdefault("manifest", {})
    manifest["songs"] = [{"name": d.name, **song_versions(r)} for d, r in zip(decks, recs)]
    manifest.setdefault("settings", {}).update(style=args.style, sections=SECTIONS, overrides=overrides)
    if chooser:
        manifest["transition_chooser"] = {k: v for k, v in chooser.items() if k != "dj_mind"}
        if "dj_mind" in chooser:
            manifest["dj_mind"] = chooser["dj_mind"]
    write_json(args.out / "mix_report.json", rep)
    from .reason.explain import write_reasons      # deferred: the reason package pulls librosa via music
    write_reasons(args.out)
    log.info("%s", json.dumps({k: rep[k] for k in ("duration_s", "master", "vocal_overlap")}, indent=1))
    for line in rep.get("needs_attention", []):          # last, so the summary ends on it
        log.error("%s", line)
    return rep


if __name__ == "__main__":
    main()
