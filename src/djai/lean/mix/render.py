"""Render a planned set: every deck warped, mixed and summed on one disk-backed buffer, then mastered."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .. import SAMPLE_RATE
from ..audio_io import encode_mp3, true_peak_dbtp, write_json
from ..manifest import run_manifest
from ..stretch import warp
from .align import PHASE_BARS, align_incoming
from .buffer import SIGNALS_F32_MAX_MIN, WAV_KEEP_MAX_S, WavBuffer, open_wav_frames, scale_wav, stream_master_limit
from .deck import CUT_SWEEP_BARS, Deck, bar_beats, cue_bar
from .effects import echo_and_riser, hp_sweep, place_join_effects
from .keyclash import key_rule, tame_melody
from .overlap import deck_curves, mix_deck_chunks
from .plan import chorus_end_native, _join_units
from .report import build_report, _handover_row, report_cut
from .seams import apply_rides
from .state import DeckPass, RenderState
from .tempo import build_bar_map


def open_render(decks: list[Deck], p: dict, out_dir: str | Path, rate: int, ceiling_dbtp: float) -> RenderState:
    """Everything the deck passes share: the bar map, the render buffer, the join rules."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if p.get("decks") is not None and len(p["decks"]) == len(decks):
        decks = p["decks"]          # half/double-time decks re-barred by plan (tempo_frames)
    overlap = p["overlap"]
    cuts = list(p.get("cuts") or [False] * (len(decks) - 1))
    bridges = list(p.get("bridges") or [None] * len(cuts))
    tempo = p["tempo"]
    grid = build_bar_map(decks, p, cuts, bridges, overlap, rate)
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
    # per join: the outgoing song's native bar and the knob points, in global bars (DJAI-076)
    units = [_join_units(decks[k], p["spans"][k], decks[k + 1], p["spans"][k + 1], overlap)
             for k in range(len(decks) - 1)]
    return RenderState(decks=decks, p=p, out_dir=out_dir, rate=rate, ceiling_dbtp=ceiling_dbtp, overlap=overlap,
                       cuts=cuts, bridges=bridges, tempo=tempo, grid=grid, wav=wav, buf=buf, out=out, sig_dir=sig_dir,
                       sig_dtype=sig_dtype, rules=rules, units=units)


def _master_files(st: RenderState) -> tuple:
    """True-peak brickwall on the buffer, then mix.wav and mix.mp3 on disk with one small trim if an encoder
    overshoots. Returns (limiter row, uniform gain dB, WAV and MP3 true peaks, frames)."""
    out, rate, ceiling_dbtp, buf, wav, out_dir = st.out, st.rate, st.ceiling_dbtp, st.buf, st.wav, st.out_dir
    # DJAI-068: songs arrive peak-normalised to -3 dBTP; the master is a true-peak
    # brickwall at the same ceiling (no make-up gain, no compression)
    lim = stream_master_limit(out, rate, ceiling_dbtp, buf)
    gain_db = 0.0
    n_frames = len(out)
    st.out = out = None
    buf.finalize(n_frames)            # mix.wav is complete on disk (header + trimmed length)
    mp3 = out_dir / "mix.mp3"
    encode_mp3(wav, mp3)
    mp3_tp = true_peak_dbtp(mp3)
    wav_tp = true_peak_dbtp(wav)
    worst = max(mp3_tp, wav_tp)
    if worst > ceiling_dbtp:   # encoder/inter-sample overshoot: one small trim, re-encode
        extra = (worst - ceiling_dbtp) + 0.05
        gain_db -= extra
        scale_wav(wav, float(10 ** (-extra / 20)))
        encode_mp3(wav, mp3)
        mp3_tp = true_peak_dbtp(mp3)
        wav_tp = true_peak_dbtp(wav)
    return lim, gain_db, wav_tp, mp3_tp, n_frames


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
    lim, gain_db, wav_tp, mp3_tp, n_frames = _master_files(st)
    master = open_wav_frames(st.wav)
    report = build_report(st, master, lim, gain_db, wav_tp, mp3_tp, n_frames, rides, riser_levels, lift_rows)
    del master
    _write_diagnostics(st, n_frames, report)
    return report


def warp_deck(st: RenderState, i: int) -> DeckPass:
    """Deck ``i`` warped onto its global bars, with its intro's clashing harmony out (key rule) first."""
    d, p, decks, cuts, overlap, rate, rules, units, bridges = (st.decks[i], st.p, st.decks, st.cuts, st.overlap, st.rate,
                                                               st.rules, st.units, st.bridges)
    lens, bounds = st.grid.lens, st.grid.bounds
    first, end = p["spans"][i]
    n = p["counts"][i]
    g0 = p["starts"][i]
    cut_in = i > 0 and cuts[i - 1]                    # enters on a tempo cut
    cut_out = i < len(decks) - 1 and cuts[i]          # leaves on a tempo cut
    bridge_bars = len(bridges[i - 1].bar_lens) if cut_in and bridges[i - 1] else 0
    # incoming/outgoing = blend joins (beat-matched overlap)
    incoming, outgoing = i > 0 and not cut_in, i < len(decks) - 1 and not cut_out
    # render one extra bar (if present) for the outgoing release
    extra = 1 if (outgoing and end + 1 < len(d.bar_frames)) else 0
    src_b = d.bar_frames[first:end + 1 + extra]
    out_l = [int(lens[g0 + j]) if g0 + j < len(lens)
             else int(src_b[j + 1] - src_b[j]) for j in range(n + extra)]
    kr, io = None, None
    if i > 0:
        kr = dict(rules[i])
        kr["other_applied"] = False
        if not cuts[i - 1] and d.intro_other is not None and first + overlap <= cue_bar(d):
            io = np.asarray(d.intro_other[:src_b[overlap]], np.float32)   # the melody, native frames
    src_mix = d.mix
    if kr is not None and kr["hard"] and io is not None:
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
    m = warp(src_mix, src_b, out_l, rate)
    v = warp(d.vocals, src_b, out_l, rate)
    if kr is not None:
        d.info["key_rule"] = kr
    o0 = int(bounds[g0])
    length = len(m)
    local = np.concatenate(([0], np.cumsum(out_l)))
    u_in = units[i - 1] if incoming else None       # join with the previous deck
    u_out = units[i] if (outgoing or cut_out) else None   # join with the next deck
    return DeckPass(i=i, d=d, first=first, n=n, g0=g0, cut_in=cut_in, cut_out=cut_out, bridge_bars=bridge_bars,
                    incoming=incoming, outgoing=outgoing, src_b=src_b, out_l=out_l, kr=kr, io=io, m=m, v=v, o0=o0,
                    length=length, local=local, u_in=u_in, u_out=u_out)


def _join_windows(st: RenderState, dk: DeckPass) -> None:
    """Copies of the deck before its cue, for the lift guard once every deck is in."""
    i, d, first, local, o0, y, incoming, cut_in = dk.i, dk.d, dk.first, dk.local, dk.o0, dk.y, dk.incoming, dk.cut_in
    overlap, rate, cue_windows, lift_windows = st.overlap, st.rate, st.cue_windows, st.lift_windows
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
    out, rate, env, sig_dir, sig_dtype, spans, overlap = st.out, st.rate, st.env, st.sig_dir, st.sig_dtype, st.spans, st.overlap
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
    overlap, rate, overlaps, events = st.overlap, st.rate, st.overlaps, st.events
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


def commit_deck(st: RenderState, dk: DeckPass) -> None:
    """Put the mixed deck on the buffer with its echo-out; write its signals and rows; free its arrays."""
    d, first, n, local, o0, length, y, u_out = dk.d, dk.first, dk.n, dk.local, dk.o0, dk.length, dk.y, dk.u_out
    incoming, outgoing, cut_out = dk.incoming, dk.outgoing, dk.cut_out
    out, buf, overlap, rate = st.out, st.buf, st.overlap, st.rate
    if incoming and st.ho_prev is not None:
        st.handovers.append(_handover_row(st.ho_prev, d, first, local, o0, overlap, rate))
        st.ho_prev = None
    if cut_out:
        # tempo cut: the high-pass filter knob turned up over the last native bars
        # (the bass leaves first), the echo-out on the last bar carries it out
        s_f = int(local[max(0, n - CUT_SWEEP_BARS * u_out["out"])])
        y[s_f:local[n]] = hp_sweep(y[s_f:local[n]], rate)
    _join_windows(st, dk)
    out[o0:o0 + length] += y[:len(out) - o0]
    gone_local, b8, e8, preset = echo_and_riser(st, dk) if outgoing or cut_out else (0, 0, 0, None)
    _save_signals(st, dk)
    dk.m = dk.v = dk.y = dk.low_gain = dk.rel = dk.ride = dk.vrel = dk.ride_lo = dk.vv_full = None
    y = None
    buf.drop()
    st.events.append({"deck": d.name, "event": "enter", "output_s": o0 / rate,
                      "global_bar": dk.g0, "first_prepared_bar": first})
    if cut_out:
        report_cut(st, dk, gone_local, b8, preset)
    if outgoing:
        _pending_handover(st, dk, gone_local, b8, e8)


def render(decks: list[Deck], p: dict, out_dir: str | Path, *, rate: int = SAMPLE_RATE,
           ceiling_dbtp: float = -3.0) -> dict:
    """Render a ``plan`` to ``out_dir`` (mix.wav, mix.mp3, mix_report.json, the critics' signals); returns the report."""
    st = open_render(decks, p, out_dir, rate, ceiling_dbtp)
    for i in range(len(st.decks)):
        dk = warp_deck(st, i)
        deck_curves(st, dk)
        tame_melody(st, dk)
        mix_deck_chunks(dk, rate)
        align_incoming(st, dk)
        apply_rides(st, dk)
        commit_deck(st, dk)
        del dk                     # RAM holds one deck's span at a time, also while the next one warps
    rides, riser_levels, lift_rows = place_join_effects(st)
    return finish_master(st, rides, riser_levels, lift_rows)
