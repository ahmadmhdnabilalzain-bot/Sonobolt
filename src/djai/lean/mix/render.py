"""Render a planned set: every deck warped, mixed and summed on one disk-backed buffer, then mastered."""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .. import SAMPLE_RATE
from ..audio_io import decode_to_wav, encode_mp3, true_peak_dbtp, write_json
from ..gainride import apply_envelope, plan_encoder_correction, ride_row
from ..manifest import run_manifest
from ..mastering import MASTER_CEILING_DBTP, family_of_decks, hop_energy, integrated_lufs, master_buffer
from ..stretch import warp
from .align import PHASE_BARS, align_incoming
from .buffer import (SIGNALS_F32_MAX_MIN, WAV_KEEP_MAX_S, WavBuffer, open_wav_frames, ride_wav,
                     stream_master_limit)
from .deck import INTRO_BARS, Deck, bar_beats, cue_bar, vbar
from .effects import echo_and_riser, hp_sweep, loop_gain, loop_roll, lp_sweep, place_join_effects, word_loop
from .keyclash import key_rule, tame_melody
from .overlap import deck_curves, mix_deck_chunks
from .plan import chorus_end_native, _join_units
from .report import build_report, _handover_row, report_cut
from .seams import apply_rides
from ..generative.marking import mark_master
from .state import DeckPass, RenderState
from .vocalguard import guard_render
from .tempo import build_bar_map


log = logging.getLogger(__name__)

ENCODER_PASSES = 3        # local corrections of the MP3's overshoot (each re-encodes and re-measures)
FINAL_PASS_EXTRA_DB = 0.3  # the last correction rides this much deeper than the others
LEVEL_MAX_UP_DB = 1.0     # ``_to_level``: songs at one loudness make a mix within a fraction of a dB of it
LEVEL_MARGIN_DB = 0.3     # ... whose working ceiling is this far under the delivered file's, for the MP3's overshoot
LEVEL_CHUNK_S = 60
BASS_HELD_DB = -24.0      # incoming bass stem while it waits (study: -7 to -34 dB in its first 2 bars)


def open_render(decks: list[Deck], p: dict, out_dir: str | Path, rate: int, ceiling_dbtp: float) -> RenderState:
    """Everything the deck passes share: the bar map, the render buffer, the join rules."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if p.get("decks") is not None and len(p["decks"]) == len(decks):
        decks = p["decks"]          # half/double-time decks re-barred by plan (tempo_frames)
    overlap = p["overlap"]
    cuts = list(p.get("cuts") or [False] * (len(decks) - 1))
    tempo = p["tempo"]
    grid = build_bar_map(decks, p, cuts, overlap, rate)
    total = int(grid.bounds[-1])
    # the render buffer is mix.wav itself (float32 WAV/RF64 on disk, memory-mapped):
    # RAM holds one deck's span at a time, whatever the set length (DJAI-064 3-4 h sets)
    wav = out_dir / "mix.wav"
    buf = WavBuffer(wav, total + int(rate * 4), rate)
    out = buf.data
    sig_dir = out_dir / "deck_signals"
    sig_dir.mkdir(exist_ok=True)
    # long sets: half-precision diagnostics (a 4 h set's two mono tracks: 1.3 GB, not 2.5)
    sig_dtype = np.float32 if total < rate * 60 * SIGNALS_F32_MAX_MIN else np.float16
    rules = [None] + [key_rule(a, b) for a, b in zip(decks, decks[1:])]
    for k, c in enumerate(cuts):
        if c:     # nothing overlaps at a tempo cut: no key-clash cuts
            rules[k + 1] = dict(rules[k + 1], apply=False, hard=False, reason="tempo cut: no overlap")
        elif p["shapes"][k].bed_harmony_out:     # the outgoing voice and melody stay up: the intro gives way
            rules[k + 1] = dict(rules[k + 1], apply=True, hard=True, outgoing_mid_db=0.0, reason="measured clash")
    # per join: the outgoing song's native bar and the knob points, in global bars (DJAI-076)
    units = [_join_units(decks[k], p["spans"][k], decks[k + 1], p["spans"][k + 1], int(p["join_overlap"][k]) or overlap)
             for k in range(len(decks) - 1)]
    return RenderState(decks=decks, p=p, out_dir=out_dir, rate=rate, ceiling_dbtp=ceiling_dbtp, overlap=overlap,
                       cuts=cuts, tempo=tempo, grid=grid, wav=wav, buf=buf, out=out, sig_dir=sig_dir,
                       sig_dtype=sig_dtype, rules=rules, units=units)


def _ride_and_clamp(st: RenderState) -> dict:
    """The master on the render buffer: the gain ride planned in ``place_join_effects`` (owner rule 9 Nov 2026: ease
    the gain down over ~10 s before a loud peak and back up after it; no compression, no brickwall), then the
    true-peak clamp as last resort (both at the working ceiling, -3 dBTP, DJAI-068), then ``mastering.master_buffer``:
    the delivered file's -6 dBTP ceiling and PLR band (owner decision 3 Dec 2026). Returns the limiter row."""
    env, ride = st.ride
    apply_envelope(st.out, env, st.buf)
    st.buf.drop()
    level = _to_level(st) if st.level_lufs is not None else None
    clamp = stream_master_limit(st.out, st.rate, st.ceiling_dbtp, st.buf)
    mastered = (master_buffer(st.out, st.rate, st.genre_family, st.master_ceiling_dbtp, st.buf)   # 3 Dec 2026: -6 dBTP, PLR band
                if st.master else None)
    return {"mode": "gain_ride", "ceiling_dbtp": st.master_ceiling_dbtp, "working_ceiling_dbtp": st.ceiling_dbtp,
            "mastering": mastered, "level": level, "input_true_peak_dbtp": ride["input_true_peak_dbtp"],
            "output_true_peak_dbtp_estimate": clamp["output_true_peak_dbtp_estimate"],
            # the critic reads these two: the largest gain taken off anywhere, and the share of time a true limiter works
            "max_gain_reduction_db": max(ride["max_gain_reduction_db"], clamp["max_gain_reduction_db"]),
            "max_reduction_at_s": ride["max_reduction_at_s"], "fraction_limited": clamp["fraction_limited"],
            "ride": ride, "clamp": clamp}


def _to_level(st: RenderState) -> dict:
    """One gain on the whole mix to ``st.level_lufs`` (DJAI-496, 499), for songs that were finished at that level: their own
    dynamics stay as they are. A mix that far off it is not turned up further than ``LEVEL_MAX_UP_DB``: the row says so."""
    before = integrated_lufs(hop_energy(st.out, st.rate))
    if before is None:
        return {"target_lufs": st.level_lufs, "input_lufs": None, "gain_db": 0.0, "met": False}
    gain_db = min(st.level_lufs - before, LEVEL_MAX_UP_DB)
    for a in range(0, len(st.out), LEVEL_CHUNK_S * st.rate):
        st.out[a:a + LEVEL_CHUNK_S * st.rate] *= np.float32(10 ** (gain_db / 20))
        st.buf.drop()
    return {"target_lufs": st.level_lufs, "input_lufs": round(before, 2), "gain_db": round(gain_db, 2),
            "met": bool(before + gain_db > st.level_lufs - 0.5)}


def encode_within_ceiling(wav: Path, mp3: Path, rate: int, ceiling_dbtp: float) -> dict:
    """Encode ``mp3`` from ``wav`` and bring the decoded MP3's true peak under the ceiling by riding down the spots
    where the encoder overshoots (``gainride.plan_encoder_correction``), re-encoding and re-measuring after every
    correction. There are at most ``ENCODER_PASSES`` corrections and the last one rides deeper
    (``FINAL_PASS_EXTRA_DB``). The file is never scaled as a whole: if the MP3 is still over after that, the row says
    ``ceiling_exceeded`` and the critic fails the mix.

    Decisions and the check use one meter, ``gainride.measure`` (4x oversampled, on the decoded file); the WAV needs
    no check of its own because the clamp already holds it under the ceiling with that meter. FFmpeg's true peaks
    (rounded to 0.1 dB, its own oversampler) are reported by the caller, never decided on."""
    encode_mp3(wav, mp3)
    applied = []
    for attempt in range(ENCODER_PASSES + 1):
        decoded = mp3.with_suffix(".decoded.wav")
        decode_to_wav(mp3, decoded)
        frames = open_wav_frames(decoded)
        deeper = FINAL_PASS_EXTRA_DB if attempt == ENCODER_PASSES - 1 else 0.0
        env, mp3_peak = plan_encoder_correction(frames, rate, ceiling_dbtp, deeper)
        del frames
        decoded.unlink()
        if attempt == 0:
            peak_before = mp3_peak
        if mp3_peak <= ceiling_dbtp or attempt == ENCODER_PASSES:
            break
        ride_wav(wav, env)
        encode_mp3(wav, mp3)
        applied.append(env)
    exceeded = bool(mp3_peak > ceiling_dbtp)
    if exceeded:
        log.error("master: the MP3 true peak is %.2f dBTP, over the %.1f ceiling, after %d local corrections",
                  mp3_peak, ceiling_dbtp, len(applied))
    return {"mp3_true_peak_before_dbtp": round(peak_before, 2), "mp3_true_peak_dbtp": round(mp3_peak, 2),
            "corrections": len(applied), "ceiling_exceeded": exceeded,
            **(ride_row(applied[0], rate) if applied else {"max_gain_reduction_db": 0.0, "n_rides": 0})}


def _master_files(st: RenderState) -> tuple:
    """Ride and clamp the buffer, then write mix.wav and mix.mp3 under the ceiling (``encode_within_ceiling``).
    Returns (limiter row, WAV and MP3 true peaks as FFmpeg measures them, frames)."""
    lim = _ride_and_clamp(st)
    n_frames = len(st.out)
    st.out = None                     # release the mapping before the buffer is finalised
    st.buf.finalize(n_frames)         # mix.wav is complete on disk (header + trimmed length)
    mp3 = st.out_dir / "mix.mp3"
    marked = mark_master(st.wav, st.rate, st.master_ceiling_dbtp)      # off unless the job asked (DJAI-301); never raises
    if marked is not None:
        lim["watermark"] = marked
    lim["encoder_correction"] = encode_within_ceiling(st.wav, mp3, st.rate, st.master_ceiling_dbtp)
    lim["ceiling_exceeded"] = lim["encoder_correction"]["ceiling_exceeded"]
    return lim, true_peak_dbtp(st.wav), true_peak_dbtp(mp3), n_frames


def _write_diagnostics(st: RenderState, n_frames: int, report: dict) -> None:
    """deck_spans.json, the full-length matrices of short mixes, envelopes, and the report itself."""
    out_dir, rate, spans, sig_dtype, env, wav = st.out_dir, st.rate, st.spans, st.sig_dtype, st.env, st.wav
    write_json(out_dir / "deck_spans.json", {"rate": rate, "frames": n_frames,
                                             "dtype": np.dtype(sig_dtype).name, "decks": spans})
    if n_frames < rate * 60 * 15:   # the old full-length matrices too, for short mixes
        for kind, fname in (("vocal", "vocal_tracks.npy"), ("track", "deck_tracks.npy")):
            full = np.lib.format.open_memmap(out_dir / fname, mode="w+", dtype=np.float32,
                                             shape=(len(spans), n_frames))
            for k, sp in enumerate(spans):
                seg = np.load(out_dir / sp[kind], mmap_mode="r")
                o = sp["offset_frames"]
                seg = seg[:max(0, n_frames - o)]
                full[k, o:o + len(seg)] = seg.astype(np.float32)
            full.flush()
            del full
    np.savez(out_dir / "deck_envelopes.npz",
             **{f"deck{i}_{k}": e[k] for i, e in enumerate(env) for k in ("low_db", "full_db")},
             starts=np.array([e["start_s"] for e in env]))
    if n_frames > rate * WAV_KEEP_MAX_S:
        # long sets deliver the MP3 only (a 4 h float WAV is 5 GB of disk)
        wav.unlink(missing_ok=True)
        report["master"]["wav_kept"] = False
    report["manifest"] = run_manifest({"rate": rate, "ceiling_dbtp": st.ceiling_dbtp, "overlap": st.overlap})
    write_json(out_dir / "mix_report.json", report)


def finish_master(st: RenderState, rides: list, riser_levels: list, lift_rows: list) -> dict:
    """Master the finished buffer, write every file of the render, return the report."""
    lim, wav_tp, mp3_tp, n_frames = _master_files(st)
    master = open_wav_frames(st.wav)
    # no uniform gain any more (the master is the ride); the report key stays for the critics and the golden
    report = build_report(st, master, lim, 0.0, wav_tp, mp3_tp, n_frames, rides, riser_levels, lift_rows)
    del master
    _write_diagnostics(st, n_frames, report)
    return report


def warp_deck(st: RenderState, i: int) -> DeckPass:
    """Deck ``i`` warped onto its global bars, with its intro's clashing harmony out (key rule) first."""
    d, p, decks, cuts, rate, rules, units = st.decks[i], st.p, st.decks, st.cuts, st.rate, st.rules, st.units
    lens, bounds = st.grid.lens, st.grid.bounds
    first, end = p["spans"][i]
    n = p["counts"][i]
    g0 = p["starts"][i]
    cut_in = i > 0 and cuts[i - 1]                    # enters on a tempo cut
    cut_out = i < len(decks) - 1 and cuts[i]          # leaves on a tempo cut
    # incoming/outgoing = blend joins (beat-matched overlap)
    incoming, outgoing = i > 0 and not cut_in, i < len(decks) - 1 and not cut_out
    ov_in, ov_out = int(p["join_overlap"][i - 1]) if i > 0 else 0, int(p["join_overlap"][i]) if i < len(decks) - 1 else 0
    shape_in, shape_out = p["shapes"][i - 1] if i > 0 else None, p["shapes"][i] if i < len(decks) - 1 else None
    if cut_in and first == cue_bar(d):        # no intro played, so its cue fill wasn't either: the critics shouldn't look for it
        for jn in (d.info.get("djedit") or {}).get("joins") or []:
            if str(jn.get("kind", "")).startswith("intro->"):
                jn["fill"] = None
    # render one extra bar (if present) for the outgoing release
    extra = 1 if (outgoing and end + 1 < len(d.bar_frames)) else 0
    src_b = d.bar_frames[first:end + 1 + extra]
    out_l = [int(lens[g0 + j]) if g0 + j < len(lens)
             else int(src_b[j + 1] - src_b[j]) for j in range(n + extra)]
    kr, io = None, None
    if i > 0:
        kr = dict(rules[i])
        kr["other_applied"] = False
        if not cuts[i - 1] and d.intro_other is not None and first + ov_in <= cue_bar(d):
            io = np.asarray(d.intro_other[:src_b[ov_in]], np.float32)   # the melody, native frames
    src_mix = d.mix
    # a groove deck's melody is never pulled out whole: it keeps ``tame_melody``'s band-by-band dip (DJAI-505, 113)
    if kr is not None and kr["hard"] and io is not None and d.info.get("style") != "groove":
        # clashing keys: the intro under the outgoing song is drums + bass; its OTHER
        # (harmony) is pulled down until the body starts on the one. On the native
        # frames, before the warp: Rubber Band is not linear, a stretched stem does
        # not cancel inside the stretched mix (it would add a decorrelated copy)
        taken = io * np.float32(1.0 - 10 ** (kr["other_db"] / 20))
        if kr["other_hp_db"] > -60:
            # keep the OTHER's top (hats/shakers/percussion, little pitch) so the
            # incoming song is heard arriving without its clashing harmony
            sos_hp = butter(4, kr["other_hp_hz"], "high", fs=rate, output="sos")
            taken -= (sosfiltfilt(sos_hp, np.asarray(io, np.float64), axis=0)
                      * 10 ** (kr["other_hp_db"] / 20)).astype(np.float32)
        src_mix = np.array(d.mix[:int(src_b[-1]) + int(rate)], np.float32)
        src_mix[:len(taken)] -= taken
        kr["other_applied"] = True
        io = None
    if shape_out is not None and shape_out.stems_out_bars and d.exit_stems is not None:
        src_mix = _stems_out(src_mix, d, shape_out, src_b, n, units[i]["out"])
    if shape_in is not None and shape_in.bass_in_bars and d.entry_bass is not None:
        src_mix = _bass_held(src_mix, d, shape_in.bass_in_bars, rate)
    src_voc = d.vocals
    if shape_out is not None and shape_out.roll and d.beats_per_bar == 4:
        # before the warp and the knobs, the voice with it: the fades, the pickup and the guard against two voices see the roll
        a, b = int(src_b[max(0, n - 2 * units[i]["out"])]), int(src_b[n])
        src_mix, src_voc = (np.array(z[:int(src_b[-1]) + int(rate)], np.float32) for z in (src_mix, src_voc))
        for z in (src_mix, src_voc):
            z[a:b] = loop_roll(z[a:b], rate)
    held = (d.info.get("words") or {}).get("leave") if shape_out is not None and shape_out.word else None
    if held is not None:
        # native frames, the voice with it, as for the roll: from the word to the handover
        a, b, beat = int(held["at"]), int(src_b[n]), rate * 60.0 / d.bpm
        gain = loop_gain(src_mix, a, beat)
        src_mix, src_voc = (np.array(z[:int(src_b[-1]) + int(rate)], np.float32) for z in (src_mix, src_voc))
        for z in (src_mix, src_voc):
            z[a - int(rate):b] = word_loop(z[a - int(rate):b], int(rate), beat, rate, gain)
    keep_pitch = bool(p.get("keep_pitch"))
    m = warp(src_mix, src_b, out_l, rate, keep_pitch)
    v = warp(src_voc, src_b, out_l, rate, keep_pitch)
    if kr is not None:
        d.info["key_rule"] = kr
    o0 = int(bounds[g0])
    length = len(m)
    local = np.concatenate(([0], np.cumsum(out_l)))
    u_in = units[i - 1] if incoming else None       # join with the previous deck
    u_out = units[i] if (outgoing or cut_out) else None   # join with the next deck
    return DeckPass(i=i, d=d, first=first, n=n, g0=g0, cut_in=cut_in, cut_out=cut_out,
                    incoming=incoming, outgoing=outgoing, ov_in=ov_in, ov_out=ov_out, shape_out=shape_out, shape_in=shape_in, src_b=src_b, out_l=out_l, kr=kr, io=io, m=m, v=v, o0=o0,
                    length=length, local=local, u_in=u_in, u_out=u_out, src=src_mix)


def _stems_out(mix: np.ndarray, d: Deck, shape, src_b: list[int], n: int, u: int) -> np.ndarray:
    """The mix without the outgoing song's drums and bass from ``shape.stems_out_bars`` on: a fall between the two
    bars, then gone. On native frames, before the warp (a stretched stem does not cancel in a stretched mix)."""
    s0, drums, bass = d.exit_stems["start"], d.exit_stems["drums"], d.exit_stems["bass"]
    a, b = (int(src_b[max(0, n - k * u)]) for k in shape.stems_out_bars)
    a = max(a, s0)
    out = np.array(mix, np.float32)
    end = min(s0 + len(drums), len(out))
    g = np.zeros(end - a, np.float32)
    ramp = min(max(1, b - a), end - a)
    g[:ramp] = 1.0 - np.linspace(0.0, 1.0, ramp, dtype=np.float32) ** 2       # falling, slowly first
    out[a:end] -= (drums[a - s0:end - s0] + bass[a - s0:end - s0]) * (1.0 - g)[:, None]
    return out


def _bass_held(mix: np.ndarray, d: Deck, bars_in: int, rate: int) -> np.ndarray:
    """The mix with the incoming bass stem held down until ``bars_in`` native bars past the cue, back over the half beat
    before that bar line. The kick stays. On native frames, before the warp, like ``_stems_out``."""
    end = int(d.bar_frames[vbar(d, INTRO_BARS + bars_in)])
    half_beat = int(0.5 * rate * 60.0 / max(d.bpm, 1.0))
    s0 = d.entry_bass["start"]
    held = np.full(end - s0, 1.0 - 10 ** (BASS_HELD_DB / 20), np.float32)
    held[-half_beat:] *= np.cos(np.linspace(0.0, 0.5 * np.pi, half_beat, dtype=np.float32))
    out = np.array(mix, np.float32)
    out[s0:end] -= d.entry_bass["bass"][:end - s0] * held[:, None]
    d.info["bass_held"] = {"bars_past_cue": int(bars_in), "db": BASS_HELD_DB}
    return out


def _join_windows(st: RenderState, dk: DeckPass) -> None:
    """Copies of the deck before its cue, for the lift guard once every deck is in."""
    i, d, first, local, o0, y, incoming, cut_in = dk.i, dk.d, dk.first, dk.local, dk.o0, dk.y, dk.incoming, dk.cut_in
    overlap, rate, cue_windows, lift_windows = dk.ov_in, st.rate, st.cue_windows, st.lift_windows
    if (cut_in or i == 0) and cue_bar(d) > first:
        # after a tempo cut, or opening the set, the intro plays alone: its cue fill is judged against it
        jc = cue_bar(d) - first
        hl = int(local[jc])
        bl = int(local[jc] - local[jc - 1])
        wl = int(bl // max(1, bar_beats(d, first + jc - 1, rate)) + 0.1 * rate)
        cue_windows.append((o0 + hl, bl, bar_beats(d, first + jc - 1, rate),
                            (o0 + hl - wl, np.array(y[max(0, hl - wl):hl], np.float32), o0 + hl), i))
    if incoming:
        # the incoming deck's last beat (+ margin) before its cue: the lift guard may
        # ride it down when fill + riser + the intro's own lift dominate the join
        hl = int(local[overlap])
        wl = int(max(1, (local[overlap] - local[overlap - 1]) // max(1, bar_beats(d, first + overlap - 1, rate)))
                 + 0.1 * rate)
        lift_windows[i - 1] = (o0 + hl - wl, np.array(y[max(0, hl - wl):hl], np.float32), o0 + hl)


def _save_signals(st: RenderState, dk: DeckPass) -> None:
    """The deck's diagnostics on disk, and what the next deck needs from it (``prev_*``)."""
    i, d, o0, y, vv_full, env_low, env_full, local, n, outgoing = (dk.i, dk.d, dk.o0, dk.y, dk.vv_full, dk.env_low, dk.env_full,
                                                                    dk.local, dk.n, dk.outgoing)
    out, rate, env, sig_dir, sig_dtype, spans, overlap = st.out, st.rate, st.env, st.sig_dir, st.sig_dtype, st.spans, dk.ov_out
    # diagnostics: 50 ms RMS of this deck's low band and full band in output time
    env.append({"start_s": o0 / rate, "low_db": env_low, "full_db": env_full})
    vv = vv_full[:max(0, len(out) - o0)]
    yy = y.mean(axis=1)[:max(0, len(out) - o0)].astype(np.float32)
    stem = f"{i + 1:02d}_{d.name}"
    np.save(sig_dir / f"{stem}_track.npy", yy.astype(sig_dtype))
    np.save(sig_dir / f"{stem}_vocal.npy", vv.astype(sig_dtype))
    spans.append({"index": i, "name": d.name, "offset_frames": int(o0), "frames": int(len(yy)),
                  "track": f"deck_signals/{stem}_track.npy", "vocal": f"deck_signals/{stem}_vocal.npy"})
    st.prev_track = (o0, yy)
    st.prev_end = o0 + int(local[n])
    if outgoing:
        # stereo tail (8 bars before the overlap + the overlap) for the next intro ride
        t0l = int(local[max(0, n - overlap - PHASE_BARS)])
        st.prev_tail = (o0 + t0l, np.array(y[t0l:], np.float32))
    else:
        st.prev_tail = None


def _pending_handover(st: RenderState, dk: DeckPass, gone_local: int, b8: int, e8: int) -> None:
    """The outgoing side of a blend, until the incoming deck can write its handover row; the overlap's frames."""
    d, o0, local, n, first, u_out, knob_out = dk.d, dk.o0, dk.local, dk.n, dk.first, dk.u_out, dk.knob_out
    overlap, rate, overlaps, events = dk.ov_out, st.rate, st.overlaps, st.events
    ce_nat, rule = chorus_end_native(d)
    st.ho_prev = {"name": d.name, "deck": d, "o0": int(o0), "local": local, "n": n, "first": first,
                  "gone": int(o0 + gone_local), "ce_nat": ce_nat, "rule": rule,
                  "hold_nat": d.info.get("tempo_hold_bar"), "units": u_out,
                  "knob": (int(knob_out[0]), int(knob_out[1])), "fx": (int(b8), int(e8))}
    bar_len = int(local[n] - local[n - u_out["out"]])
    overlaps.append((o0 + int(local[n - overlap]), o0 + int(local[n]) + bar_len,
                     max(0, o0 + int(local[n - overlap]) - 2 * bar_len)))
    events.append({"deck": d.name, "event": "exit_after_chorus2",
                   "output_s": (o0 + local[n]) / rate,
                   "overlap_start_s": (o0 + local[n - overlap]) / rate, "transition": "blend"})


def _carry_pickup(st: RenderState, dk: DeckPass) -> None:
    """A deck landing on its line with no intro played: the words sung before the one still come in ahead of it."""
    d, o0 = dk.d, dk.o0
    pickup = int(d.info.get("pickup_frames", 0) or 0)
    if not dk.cut_in or dk.first != cue_bar(d) or not pickup or o0 < pickup:
        return
    cue = int(d.bar_frames[dk.first])
    pk = np.array(d.vocals[cue - pickup:cue], np.float32) * dk.trim
    q = min(len(pk), int(0.005 * st.rate))
    pk[:q] *= np.linspace(0.0, 1.0, q, dtype=np.float32)[:, None]
    st.out[o0 - pickup:o0] += pk


def commit_deck(st: RenderState, dk: DeckPass) -> None:
    """Put the mixed deck on the buffer with its echo-out; write its signals and rows; free its arrays."""
    d, first, n, local, o0, length, y, u_out = dk.d, dk.first, dk.n, dk.local, dk.o0, dk.length, dk.y, dk.u_out
    incoming, outgoing, cut_out = dk.incoming, dk.outgoing, dk.cut_out
    out, buf, rate = st.out, st.buf, st.rate
    if incoming and st.ho_prev is not None:
        st.handovers.append(_handover_row(st.ho_prev, d, first, local, o0, dk.ov_in, rate))
        st.ho_prev = None
    if cut_out and dk.shape_out.sweep_bars:
        # tempo cut: the high-pass filter knob turned up over the last native bars
        # (the bass leaves first), the echo-out on the last bar carries it out
        s_f = int(local[max(0, n - dk.shape_out.sweep_bars * u_out["out"])])
        y[s_f:local[n]] = hp_sweep(y[s_f:local[n]], rate)
    elif outgoing and dk.shape_out.low_pass_bars:
        s_f = int(local[max(0, n - dk.shape_out.low_pass_bars * u_out["out"])])
        y[s_f:local[n]] = lp_sweep(y[s_f:local[n]], rate)
    _join_windows(st, dk)
    out[o0:o0 + length] += y[:len(out) - o0]
    _carry_pickup(st, dk)
    gone_local, b8, e8, preset = echo_and_riser(st, dk) if outgoing or cut_out else (0, 0, 0, None)
    _save_signals(st, dk)
    dk.src = dk.m = dk.v = dk.y = dk.low_gain = dk.rel = dk.ride = dk.vrel = dk.ride_lo = dk.vv_full = None
    del y
    buf.drop()
    st.events.append({"deck": d.name, "event": "enter", "output_s": o0 / rate,
                      "global_bar": dk.g0, "first_prepared_bar": first})
    if cut_out:
        report_cut(st, dk, gone_local, b8, preset)
    if outgoing:
        _pending_handover(st, dk, gone_local, b8, e8)


def render(decks: list[Deck], p: dict, out_dir: str | Path, *, rate: int = SAMPLE_RATE,
           ceiling_dbtp: float = -3.0, master_ceiling_dbtp: float = MASTER_CEILING_DBTP,
           genre_family: str | None = None, master: bool = True, level_lufs: float | None = None) -> dict:
    """Render a ``plan`` to ``out_dir`` (mix.wav, mix.mp3, mix_report.json, the critics' signals); returns the report.
    ``level_lufs``: for songs already finished at one loudness; the mix keeps it, and no compressor touches it."""
    if level_lufs is not None:
        master, ceiling_dbtp = False, master_ceiling_dbtp - LEVEL_MARGIN_DB
    st = open_render(decks, p, out_dir, rate, ceiling_dbtp)
    st.level_lufs = level_lufs
    st.master = master                  # False: tests of the engine's own levels; every delivered render masters
    st.master_ceiling_dbtp = master_ceiling_dbtp if master or level_lufs is not None else ceiling_dbtp
    st.genre_family = genre_family or family_of_decks(decks)
    for i in range(len(st.decks)):
        dk = warp_deck(st, i)
        deck_curves(st, dk)
        tame_melody(st, dk)
        mix_deck_chunks(dk, rate)
        align_incoming(st, dk)
        apply_rides(st, dk)
        guard_render(st, dk)        # at most one deck sings in an overlap (vocalguard)
        commit_deck(st, dk)
        del dk                     # RAM holds one deck's span at a time, also while the next one warps
    rides, riser_levels, lift_rows = place_join_effects(st)
    return finish_master(st, rides, riser_levels, lift_rows)
