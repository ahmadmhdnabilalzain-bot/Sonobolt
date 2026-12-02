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
from dataclasses import replace
from pathlib import Path

import numpy as np

from .grid import played_bpm
from . import SAMPLE_RATE, djedit, ears, levels, revise_loop, setplan, upgrade
from .analyze import align_stems, analyze, grid_of, load_stems  # noqa: F401 (align_stems: public here too)
from .audio_io import encode_mp3, load, save_wav, true_peak_dbtp, write_json
from .intro import prepare_track, source_bar_to_prepared
from .limiter import limit
from .loudness import rms_db
from .manifest import song_versions
from .mix import Deck, add_outro, plan, render
from .native_intro import (NativeIntroRefused, add_intro_riser, asr_word_spans, build_native_intro, effective_cue,
                           find_native_intro, kick_hits, kick_slots, native_seed)
from .transition_fx import _cue_fill


MVSEP_ROOT: Path | None = None   # set by --mvsep-root: DIR/<song stem>/{drums,bass,...}.mp3
SECTIONS = "auto"                # set by --sections: structure.json (auto) / analysis-derived
STYLES = ("djedit", "chorus", "outro")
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
    native = tl.get("intro_kind") == "native"     # a native intro has no donor bars / generated bed
    bleed = None
    if not native:
        a, b = tl["donor"]["frames"][0], tl["donor"]["frames"][-1]
        bleed = rms_db(voc[a:b]) - p95
    q = {"grid_regular": bool(grid.regular), "bpm": float(grid.bpm),
         # what the listener hears: intro bars 5-7 vs the song's first 4 bars (full mix)
         "intro_join_db": rms_db(deck.mix[bf[4]:bf[7]]) - rms_db(deck.mix[bf[8]:bf[min(12, len(bf) - 1)]]),
         "bed_vocal_bleed_db": bleed,
         "pickup_s": tl["pickup_frames"] / rate}
    if native:
        del q["bed_vocal_bleed_db"]
    q.update(beat_check(deck, rate))
    entry = deck.info.get("vocal_entry") or {}
    if entry:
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
              "fill_db", "carry_db", "carry_bars", "max_play_s", "cue_fill_avoid")
MIX_KEYS = ("trim_db", "nudge_ms", "ride_db", "bass_min_db", "riser_db", "key_rule",
            "clash_other_db", "clash_mid_db")


def build_deck(path: Path, work: Path, *, last: bool, rate: int = SAMPLE_RATE,
               save_prepared: Path | None = None, outro: bool = True,
               style: str = "chorus", overrides: dict | None = None,
               native_intro: bool = False, intro_riser: bool = False) -> tuple[Deck, dict]:
    """``overrides``: per-deck engine parameters from the revise loop
    (``BUILD_KEYS`` shape the edit/intro, ``MIX_KEYS`` are read by
    ``render_songs``/``mix.render`` from ``deck.info['overrides']``).

    ``native_intro`` (chorus style only; OPT-IN, default False: only the ``intros`` command and explicit
    callers use it, the mixer has not been verified with native decks): when the song's own opening has
    a usable instrumental passage leading straight into the first vocal, use it as the intro instead of
    the generated bed (``native_intro.find_native_intro``); else, or when False, the generated intro.
    Any error in the native attempt falls back to the generated intro. The djedit style never uses it.

    ``intro_riser`` (chorus style only; OFF by default since 1 Dec 2026, the owner wants a library of varied risers first): the last half bar of the 8-bar intro, native or
    generated, carries a riser (``native_intro.add_intro_riser``) ending on the cue;
    ``deck.info['intro_riser']`` records it. False reproduces the previous audio."""
    # default stays "chorus" for library callers (web full-songs preset relies on
    # last=True/outro=False = intro + whole song); the CLI defaults to "djedit"
    ov = dict(overrides or {})
    rec = analyze(path, work, mvsep_dir=(MVSEP_ROOT / path.stem) if MVSEP_ROOT else None)
    grid = grid_of(rec)
    mix = load(path)
    stems = load_stems({k: Path(v) for k, v in rec["stems"]["paths"].items()}, len(mix))
    stem_align = rec["stems"].get("alignment")      # done once, by analyze
    if style == "djedit":
        # DJ edit: intro -> chorus copy -> verse 1 .. mix chorus (djedit.py)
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
    native, why, eff_info = None, {}, None
    if native_intro and grid.regular:
        try:                                # any failure of the native attempt falls back to the generated intro
            src_bars = [int(round(t * rate)) for t in grid.bars]
            words = asr_word_spans(work)
            hits = kick_hits(kick_slots(stems["drums"], src_bars, rate, grid.beats_per_bar))
            # speech-first songs: the native path leads into the first SUNG entry after the groove starts
            eff_cue, eff_info = effective_cue(stems["vocals"], stems["drums"], src_bars, rate, words, cue,
                                              beats_per_bar=grid.beats_per_bar, hits=hits)
            native = find_native_intro(stems["vocals"], mix, stems["drums"], src_bars, rate,
                                       grid_regular=True, beats_per_bar=grid.beats_per_bar, why=why,
                                       word_spans=words, required_end_bar=eff_cue, hits=hits)
            if native is not None:
                try:
                    pcm, tl = build_native_intro(mix, stems["vocals"], stems["drums"], src_bars, native, rate,
                                                 grid.beats_per_bar, seed=native_seed(path.stem), riser=intro_riser)
                except NativeIntroRefused as exc:
                    native, why["reason"] = None, f"engine cue bar {eff_cue}: {exc}"
        except Exception as exc:            # a bug or bad input in the native path must not kill the song
            native, eff_info = None, None
            why["reason"] = f"native intro error: {type(exc).__name__}"
            log.warning("native intro failed for %s", path.name, exc_info=True)
    elif native_intro:
        why["reason"] = "irregular bar grid"
    if native is not None:
        cue = tl["cue_bar_source"]          # the cue the native passage leads into (the analysis cue unless speech-first)
    else:
        pcm, tl = prepare_track(mix, stems, grid, cue, rate, donor_phase_bar=cue,
                                **({"overrides": intro_ov} if intro_ov else {}))
        tl["riser"] = None
        if intro_riser:                     # owner's rule: every intro's last half bar carries a riser
            ib = tl["bar_frames"]
            tl["riser"] = add_intro_riser(pcm["mix"], ib[8], (ib[8] - ib[7]) // 2, rate, grid.beats_per_bar,
                                          float(np.abs(mix).max()), native_seed(path.stem))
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
                      "vocal_entry": rec.get("vocal_entry") if native is None else None,
                      "donor_bar": tl["donor"]["bar"], "donor_metrics": tl["donor"]["metrics"],
                      "choruses": occ, "first_vocal_s": float(grid.bars[cue])})
    if native is not None:
        deck.info["intro_kind"] = "native"
        deck.info["native_intro"] = {**native, "dropped_s": round(tl["dropped_frames"] / rate, 3),
                                     "kick": tl["kick"], "riser": tl["riser"], "seam": tl["seam"],
                                     "pickup": tl["pickup"], "cue": eff_info}
    else:
        deck.info["intro_kind"] = "generated"
        if native_intro:
            deck.info["native_intro_skipped"] = why.get("reason")
            if eff_info and eff_info["effective_cue"] != eff_info["analysis_cue"]:
                deck.info["native_intro_cue"] = eff_info
    if tl.get("riser"):
        deck.info["intro_riser"] = tl["riser"]
    gen_bed: dict = {}

    def outro_timeline() -> dict:
        """Timeline ``add_outro`` reads. A native intro has no generated bed, but the outro
        is still the looped bed of the song's own donor bars: build it once, on demand."""
        if native is None:
            return tl
        if not gen_bed:
            _, gen = prepare_track(mix, stems, grid, cue, rate, donor_phase_bar=cue,
                                   **({"overrides": intro_ov} if intro_ov else {}))
            gen_bed.update({k: gen[k] for k in ("bed", "bed_effect", "bed_offsets")})
            deck.info["outro_bed_donor_bar"] = gen["donor"]["bar"]
        return {**tl, **gen_bed}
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
            add_outro(deck, outro_timeline(), exit_src, rate)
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
                add_outro(deck, outro_timeline(), end_src, rate)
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
    return {"paste": pl["paste"], "segments": segs, "mix_chorus": pl["mix_chorus"],
            "copy_of": pl["copy_of"], "exit_out_bar": pl["exit_out_bar"], "window_out_bars": win,
            "window_out_s": [round(bf[win[0]] / SAMPLE_RATE, 3), round(bf[win[1]] / SAMPLE_RATE, 3)]
            if win[1] < len(bf) else None,
            "joins": joins, "first_words": e["first_words"], "structure_source": e["structure_source"],
            "edit_variant": pl.get("edit_variant"), "played_s": pl.get("played_s"),
            "full_played_s": pl.get("full_played_s"), "warnings": e["warnings"]}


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
    return (f"* **{r['song']}** ({'paste' if e.get('paste') else 'no paste'}; sections: "
            f"{e.get('structure_source')})\n  * " + "\n  * ".join(p for p in parts if p)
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
    (``style='djedit'`` with ``work_dir``: intro + chorus copy + verse 1..mix chorus)."""
    bars = rec["grid"]["bars"]
    if style == "djedit" and work_dir is not None:
        try:
            w = djedit.load_words(work_dir, rec)
            ep = djedit.plan_edit(djedit.load_structure(work_dir, rec, w, mode=SECTIONS), rec, grid_of(rec), words=w)
            return (ep.exit_out_bar - ov) * (bars[1] - bars[0]) / 60.0
        except (ValueError, KeyError, FileNotFoundError):
            pass
    occ = rec["chorus"]["occurrences"]
    end = occ[1]["end_bar"] if len(occ) >= 2 else (occ[0]["end_bar"] if occ else len(bars) - 1)
    return (8 + end - rec["first_vocal_bar"] - ov) * (bars[1] - bars[0]) / 60.0


def run_set(args) -> dict:
    """Client flow: analyse every song, plan the order, pick songs for the target
    duration, render with the standard transition and report."""
    args.out.mkdir(parents=True, exist_ok=True)
    recs, profiles = {}, []
    for s in args.songs:
        recs[s.stem] = analyze(s, args.work / s.stem,
                               mvsep_dir=(args.mvsep_root / s.stem) if args.mvsep_root else None)
        try:
            from .music import ensure_analysis      # deferred: music pulls librosa, only the chooser's facts need it
            ensure_analysis(args.work / s.stem)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:     # the chooser lists it as a missing fact
            log.warning("no music analysis for %s: %s", s.stem, type(exc).__name__)
        prof = setplan.song_profile(s.stem, args.work.parent if args.work.name == "tracks" else args.work)
        profiles.append(prof)
    kw = {}
    if getattr(args, "cooldown", None) is not None:
        kw["cooldown"] = args.cooldown
    if getattr(args, "max_running_drop", None) is not None:
        kw["max_running_drop"] = args.max_running_drop
    plan_res = setplan.plan_order(profiles, energy_shape=args.shape, start=args.start, end=args.end, **kw)
    order = [p["id"] if isinstance(p, dict) else p for p in plan_res["order"]]
    if args.minutes:
        chosen, total = [], 0.0
        for sid in order:
            chosen.append(sid)
            total += played_minutes(recs[sid], style=args.style, work_dir=args.work / sid)
            if total >= args.minutes:
                break
        order = chosen
    by_stem = {s.stem: s for s in args.songs}
    songs = [by_stem[sid] for sid in order]
    write_json(args.out / "set_plan.json", {"order": order, "plan": plan_res,
                                            "requested": {"shape": args.shape, "start": args.start,
                                                          "end": args.end, "minutes": args.minutes,
                                                          **{k: v for k, v in kw.items()}}})
    log.info("order: %s", " -> ".join(order))
    for note in plan_res.get("client_notes") or []:
        log.info("note: %s", note)
    margs = argparse.Namespace(songs=songs, work=args.work, out=args.out,
                               overlap=getattr(args, "overlap", 8), style=args.style,
                               ceiling=getattr(args, "ceiling", -3.0), mvsep_root=args.mvsep_root,
                               revise=getattr(args, "revise", 0))
    if margs.revise:
        rep = revise_loop.revise_render(margs)
    else:
        rep = render_songs(margs)
    from .reason.explain import after_render      # deferred: the reason package pulls librosa via music
    after_render(args.out, args.work)
    return rep


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="djai.lean")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("songs", nargs="+", type=Path)
    a.add_argument("--work", type=Path, required=True)
    a.add_argument("--v2", action="store_true",
                   help="also write analysis_v2.json + waveform_v2.json (tempo curve, voted beat 1, "
                        "phrases, hot cues, QA); analysis.json is left unchanged (djai.lean.upgrade)")
    pr = sub.add_parser("prepare", help="DJ edit per song: 8-bar intro + song + 8-bar outro")
    pr.add_argument("songs", nargs="+", type=Path)
    pr.add_argument("--work", type=Path, required=True)
    pr.add_argument("--out", type=Path, required=True)
    pr.add_argument("--style", choices=STYLES, default="djedit",
                    help="djedit (default): 8-bar intro -> chorus copy -> verse 1 .. chorus + outro; "
                         "chorus/outro: 8-bar intro + song + outro after chorus 3")
    it = sub.add_parser("intros", help="8-bar intro (native passage or generated) + the whole original song, per song")
    it.add_argument("songs", nargs="+", type=Path)
    it.add_argument("--work", type=Path, required=True)
    it.add_argument("--out", type=Path, required=True)
    it.add_argument("--no-native", action="store_true",
                    help="always use the generated intro (skip the song's own instrumental passage)")
    it.add_argument("--riser", action="store_true", help="add the last-half-bar riser (off by default)")
    it.add_argument("--keep-wav", action="store_true", help="keep the gained float WAV next to the MP3")
    it.add_argument("--resume", action="store_true",
                    help="skip songs whose MP3 and an ok report row already exist in --out (trusts the old row, "
                         "does not re-check the audio) and keep their rows in the new report")
    cr = sub.add_parser("confirm-requests", help="write the questions for the confirming agent (songs needing a "
                                                 "confirmed first vocal) as a JSON list")
    cr.add_argument("songs", nargs="+", type=Path)
    cr.add_argument("--work", type=Path, required=True)
    cr.add_argument("--out", type=Path, required=True, help="JSON file to write")
    cr.add_argument("--all", action="store_true", help="also list songs that already have a confirmed.json")
    ca = sub.add_parser("confirm-apply", help="write WORK/<stem>/confirmed.json from the agent's / owner's answers")
    ca.add_argument("answers", type=Path, help="JSON list of {stem, first_vocal_s, source, genius_url, genius_order, "
                                               "opens_with, note, checked_by}")
    ca.add_argument("--work", type=Path, required=True)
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
    st.add_argument("--fixed-joins", action="store_true",
                    help="no transition chooser: the old fixed 8-bar blend and tempo cut on every join")
    st.add_argument("--ceiling", type=float, default=-3.0)
    st.add_argument("--start", default=None, help="song stem that must open the set")
    st.add_argument("--end", default=None, help="song stem that must close the set")
    st.add_argument("--minutes", type=float, default=None,
                    help="target total duration; songs are taken in planned order until it is reached")
    st.add_argument("--style", choices=STYLES, default="djedit",
                    help="transition/edit style (see `mix --style`)")
    m = sub.add_parser("mix")
    m.add_argument("songs", nargs="+", type=Path)
    m.add_argument("--work", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--overlap", type=int, default=8, choices=range(4, 9))
    m.add_argument("--fixed-joins", action="store_true",
                   help="no transition chooser: the old fixed 8-bar blend and tempo cut on every join")
    m.add_argument("--style", choices=STYLES, default="djedit",
                   help="djedit (default): every song as a DJ edit (intro -> chorus copy -> verse 1 "
                        "-> chorus), next intro under the last 8 bars of that chorus; "
                        "chorus: next intro rides under the last bars of chorus 2 (DJAI-003); "
                        "outro: chorus 2 -> 8-bar outro, next intro plays under the outro")
    m.add_argument("--ceiling", type=float, default=-3.0)
    m.add_argument("--revise", type=int, default=0, metavar="N",
                   help="self-review loop: render, critique (djai.lean.ears), apply the revise plan "
                        "to per-deck engine parameters and re-render up to N times; the best-scoring "
                        "render is the output (revise_log.json). 2-3 is a good choice; 0 = off")
    for sp in (a, pr, m, st, it):
        sp.add_argument("--mvsep-root", type=Path, default=None,
                        help="use provider stems from DIR/<song stem>/ instead of local HTDemucs")
    for sp in (pr, m, st):
        sp.add_argument("--sections", choices=("auto", "structure", "analysis"), default="auto",
                        help="djedit section data: WORK/<song>/structure.json when present (auto), "
                             "required (structure), or derived from analysis.json (analysis)")
    for sp in (m, st):
        sp.add_argument("--keep-scratch", action="store_true",
                        help="keep decks/, deck_signals/ and the *.npy signals. Without them a later `ears` run "
                             "hears less than the critic that ran at the end of the render")
    args = ap.parse_args(argv)
    global MVSEP_ROOT, SECTIONS
    MVSEP_ROOT = getattr(args, "mvsep_root", None)
    SECTIONS = getattr(args, "sections", "auto")
    if args.cmd == "analyze":
        for s in args.songs:
            r = analyze(s, args.work / s.stem,
                        mvsep_dir=(args.mvsep_root / s.stem) if args.mvsep_root else None)
            log.info("%s %s", s.name, json.dumps(r["chorus"]["occurrences"]))
            if args.v2:
                v2 = upgrade.upgrade_analysis(args.work / s.stem, mix_path=s, force=True)
                log.info("%s v2 beat-1 margin %s offset vs v1 %s qa %s", s.name, v2["grid_v2"]["phase_vote"]["margin"],
                         v2["bar_offset_vs_v1"].get("beats"), [f["code"] for f in v2["qa"]["flags"]])
        return
    if args.cmd == "intros":
        from .intros import console_summary, run_intros, summarize      # deferred: intros imports build_deck at call time
        rows = run_intros(args.songs, args.work, args.out, native=not args.no_native, riser=args.riser,
                          keep_wav=args.keep_wav, resume=args.resume)
        print(console_summary(summarize(rows)))
        return
    if args.cmd == "confirm-requests":
        from .confirmed import confirm_requests
        reqs = confirm_requests(args.songs, args.work, include_all=args.all)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(reqs, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"confirm-requests: {len(reqs)} request(s) written to {args.out}; {len(args.songs) - len(reqs)} song(s) "
              "skipped (no analysis yet, or already confirmed; --all lists the confirmed ones)")
        return
    if args.cmd == "confirm-apply":
        from .confirmed import confirm_apply
        for r in confirm_apply(args.answers, args.work):
            print(f"{r['status']}: {r.get('stem')} " + (f"first_vocal_s={r['first_vocal_s']} -> {r['file']}"
                                                         if r["status"] == "written" else r["reason"]))
        return
    before = _scratch_files(args.out)
    if args.cmd == "set":
        run_set(args)
        remove_scratch(args, before)
        return
    if args.cmd == "prepare":
        prepare_all(args.songs, args.work, args.out, style=args.style)
        return
    if getattr(args, "revise", 0):
        revise_loop.revise_render(args)
    else:
        render_songs(args)
    remove_scratch(args, before)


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
    for f, written in _scratch_files(out).items():
        if before.get(f) != written:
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
    if getattr(args, "fixed_joins", False) or len(decks) < 2 or getattr(args, "style", "") != "djedit":
        return None, None
    from .chooser import plan_transitions, replay      # deferred: chooser pulls librosa, music and reason; only joins need it
    key = ("chooser", tuple(d.name for d in decks))
    if cache is not None and key in cache:
        shapes, acct = cache[key]
        return (replay(decks, shapes), shapes), acct
    try:
        chosen, shapes, acct = plan_transitions(decks, tracks=args.work)
    except Exception as exc:     # the songs still play, on the old fixed joins, and the manifest says so
        log.exception("transition chooser failed: fixed joins")
        chosen, shapes, acct = decks, None, {"failed": f"{type(exc).__name__}: {exc}"}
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


def render_songs(args, overrides: dict | None = None, cache: dict | None = None) -> dict:
    """Render the mix. ``overrides``: {song stem: {param: value}} from the revise
    loop (``BUILD_KEYS``/``MIX_KEYS``); ``cache``: dict reused across revise rounds
    so decks whose build parameters did not change are not rebuilt."""
    overrides = overrides or {}
    args.out.mkdir(parents=True, exist_ok=True)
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
            return build_deck(s, args.work / s.stem, last=last, save_prepared=None, style=args.style, **kw)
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
    # DJAI-068: peak matching. Every song is gained so its played part peaks at
    # -3 dBTP; the master is a -3 dBTP brickwall (mix.render). LUFS is reported only.
    rows = levels.song_peak_trims(decks, SAMPLE_RATE)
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
        d.info["loudness_target"] = "peak -3 dBTP (DJAI-068)"
    log.info("peak trims: %s", ", ".join(f"{r['name']} {r['trim_db']:+.1f}" for r in rows))
    mixov = overrides.get("_mix") or {}
    # DJAI-064: every client song plays; a join no tempo relation can blend is a tempo cut
    shapes, chooser = _choose_joins(args, decks, cache)
    if chooser:
        decks, shapes = shapes
        if shapes and "overlap" in mixov:      # a revise round's shorter overlap reaches the chosen blends too
            shapes = [replace(s, overlap=min(s.overlap, int(mixov["overlap"]))) if s.overlap else s for s in shapes]
    p = plan(decks, overlap=int(mixov.get("overlap", args.overlap)), allow_cuts=True, techniques=shapes)
    rep = render(decks, p, args.out)
    rep["tracks"] = [{"name": d.name, "bpm": d.bpm, **d.info} for d in decks]
    manifest = rep.setdefault("manifest", {})
    manifest["songs"] = [{"name": d.name, **song_versions(r)} for d, r in zip(decks, recs)]
    manifest.setdefault("settings", {}).update(style=args.style, sections=SECTIONS, overrides=overrides,
                                               mvsep_stems=MVSEP_ROOT is not None)
    if chooser:
        manifest["transition_chooser"] = chooser
    write_json(args.out / "mix_report.json", rep)
    from .reason.explain import write_reasons      # deferred: the reason package pulls librosa via music
    write_reasons(args.out)
    log.info("%s", json.dumps({k: rep[k] for k in ("duration_s", "master", "vocal_overlap")}, indent=1))
    return rep


if __name__ == "__main__":
    main()
