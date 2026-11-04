"""Render a planned set: every deck warped, mixed and summed on one disk-backed buffer, then mastered."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .. import SAMPLE_RATE
from ..audio_io import encode_mp3, true_peak_dbtp, write_json
from ..stretch import warp
from .align import PHASE_BARS, align_incoming
from .buffer import SIGNALS_F32_MAX_MIN, WAV_KEEP_MAX_S, WavBuffer, open_wav_frames, scale_wav, stream_master_limit
from .deck import CUT_INTRO_BARS, CUT_SWEEP_BARS, INTRO_BARS, Deck, bar_beats, bar_scale, cue_bar
from .effects import CUT_SWEEP_HZ, ECHO_SEND, echo_out, hp_sweep, place_join_effects
from .keyclash import key_rule, tame_melody
from .overlap import deck_curves, mix_deck_chunks
from .plan import chorus_end_native, _join_units
from .report import build_report, _handover_row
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


def render(decks: list[Deck], p: dict, out_dir: str | Path, *, rate: int = SAMPLE_RATE,
           ceiling_dbtp: float = -3.0) -> dict:
    st = open_render(decks, p, out_dir, rate, ceiling_dbtp)
    decks, overlap, cuts, bridges, tempo = st.decks, st.overlap, st.cuts, st.bridges, st.tempo
    p, out_dir, wav, buf, out, sig_dir, sig_dtype = st.p, st.out_dir, st.wav, st.buf, st.out, st.sig_dir, st.sig_dtype
    lens, gbeats, gratio, pitch_decks, beat_warnings, bounds = st.grid
    rules, units, spans, events, env, overlaps = st.rules, st.units, st.spans, st.events, st.env, st.overlaps
    risers, cut_rows, bridge_rows, handovers = st.risers, st.cut_rows, st.bridge_rows, st.handovers
    lift_windows, cue_windows, seam_rows, melody_rows = st.lift_windows, st.cue_windows, st.seam_rows, st.melody_rows
    for i, d in enumerate(decks):
        dk = warp_deck(st, i)
        first, n, g0, cut_in, cut_out = dk.first, dk.n, dk.g0, dk.cut_in, dk.cut_out
        bridge_bars, incoming, outgoing, src_b, out_l = dk.bridge_bars, dk.incoming, dk.outgoing, dk.src_b, dk.out_l
        kr, io, m, v, o0, length, local, u_in, u_out = dk.kr, dk.io, dk.m, dk.v, dk.o0, dk.length, dk.local, dk.u_in, dk.u_out
        deck_curves(st, dk)
        ride, ride_lo, low_gain, rel, vrel = dk.ride, dk.ride_lo, dk.low_gain, dk.rel, dk.vrel
        pickup_gate, intro_limit, knob_out, trim, mid_cut = dk.pickup_gate, dk.intro_limit, dk.knob_out, dk.trim, dk.mid_cut
        tame_melody(st, dk)
        mix_deck_chunks(dk, st.rate)
        m, y, env_low, env_full, vv_full = dk.m, dk.y, dk.env_low, dk.env_full, dk.vv_full
        align_incoming(st, dk)
        o0 = dk.o0
        apply_rides(st, dk)
        if incoming and st.ho_prev is not None:
            handovers.append(_handover_row(st.ho_prev, d, first, local, o0, overlap, rate))
            st.ho_prev = None
        if cut_out:
            # tempo cut: the high-pass filter knob turned up over the last native bars
            # (the bass leaves first), the echo-out on the last bar carries it out
            s_f = int(local[max(0, n - CUT_SWEEP_BARS * u_out["out"])])
            y[s_f:local[n]] = hp_sweep(y[s_f:local[n]], rate)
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
        out[o0:o0 + length] += y[:len(out) - o0]
        if outgoing or cut_out:
            # measured: the frame from which this deck is silent (its release reached 0)
            nz = np.flatnonzero(np.any(y != 0, axis=1))
            gone_local = int(nz[-1] + 1) if len(nz) else 0
            del nz
            # DJAI-057: echo-out on the last bar + a small riser through it -- the
            # outgoing song's last NATIVE bar (DJAI-076: a slow song's is 2 fast bars),
            # counted in its own beats
            uo = u_out["out"]
            b8, e8 = local[n - uo], local[n]
            bpb8 = max(1, int(round(sum(bar_beats(d, first + n - k, rate) for k in range(1, uo + 1)) / uo)))
            beat = (e8 - b8) // bpb8
            dry = y[b8:e8]
            # DJAI-058: every effect ends exactly at the transition downbeat -- the
            # echo repeats decay inside the last bar and are silent at the cue
            wet = echo_out(dry, beat // 2, rate, feedback=0.5, tail=0)
            fade_t = np.cos(np.linspace(0, np.pi / 2, len(wet))).astype(np.float32) ** 0.5
            fade_t[-int(0.01 * rate):] = np.linspace(fade_t[-int(0.01 * rate)], 0, int(0.01 * rate))
            wet *= (ECHO_SEND * fade_t)[:, None]
            if pickup_gate is not None and pickup_gate - b8 < len(wet):
                # incoming vocal pickup: the echoes are gone (60 ms fade) when it starts
                q1 = max(0, pickup_gate - b8)
                q0 = max(0, q1 - int(0.06 * rate))
                wet[q0:q1] *= np.linspace(1, 0, q1 - q0, dtype=np.float32)[:, None]
                wet[q1:] = 0
            a0 = o0 + b8
            out[a0:a0 + len(wet)] += wet[:max(0, len(out) - a0)]
            # riser from the synthesized FX bank (fx.py), one bar long, ending exactly
            # on the handover downbeat (DJAI-057/058), leveled under the music
            from ..transition_fx import effect_for      # DJAI-090: varied across the set
            rise, preset, fx_keys = effect_for(decks, cuts, i, e8 - b8, rate, y[b8 - (e8 - b8):b8], bpb8)
            # placed after all decks are summed so its level is set against the
            # real overlap (both songs), audible but under the music (fills.place_fill)
            risers.append({"pcm": rise, "end": o0 + e8, "bpb": bpb8,
                           "rdb": float((d.info.get("overrides") or {}).get("riser_db", 0.0)),
                           "preset": preset.name, "seed": i, "ref": np.array(y[b8 - (e8 - b8):b8]),
                           "join": i, "bar_n": e8 - b8, "grid_bar": int(local[n] - local[n - 1]),
                           "grid_beats": bar_beats(d, first + n - 1, rate), **fx_keys})
            events.append({"deck": d.name, "event": "echo_out_and_riser", "riser": preset.name,
                           "output_s": a0 / rate, "bar_s": (e8 - b8) / rate})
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
        del vv, vv_full, m, v, y, low_gain, rel, ride, vrel, ride_lo
        buf.drop()
        events.append({"deck": d.name, "event": "enter", "output_s": o0 / rate,
                       "global_bar": g0, "first_prepared_bar": first})
        if cut_out:
            nxt = decks[i + 1]
            cut_t = (o0 + local[n]) / rate
            br = bridges[i]
            # with a bridge the next song takes over on its own bar line, the bridge's end
            hand_t = float(bounds[p["starts"][i + 1]]) / rate if br else cut_t
            row = {"from": d.name, "to": nxt.name, "rule": "bridge" if br else "tempo_cut",
                   "transition": "bridge" if br else "cut",
                   "cut_s": round(cut_t, 5), "handover_s": round(hand_t, 5),
                   "outgoing_gone_measured_s": round((o0 + gone_local) / rate, 5),
                   "gone_minus_cut_ms": round(1000.0 * (o0 + gone_local - (o0 + local[n])) / rate, 3),
                   "sweep_s": [round((o0 + local[max(0, n - CUT_SWEEP_BARS * u_out["out"])]) / rate, 5),
                               round(cut_t, 5)], "sweep_hz": list(CUT_SWEEP_HZ),
                   "echo_out_s": [round((o0 + b8) / rate, 5), round(cut_t, 5)],
                   "riser": preset.name, "overlap_bars": 0,
                   # the songs' own tempo: ``tempo`` is in each bar's frame (a doubled 72 reads 144)
                   "exit_bpm": round(float(tempo[g0 + n - 1]) / bar_scale(d, first + n - 1), 2),
                   "entry_bpm": round(float(tempo[min(p["starts"][i + 1], len(tempo) - 1)]) / bar_scale(nxt, p["spans"][i + 1][0]), 2),
                   "incoming_from_native_intro_bar": INTRO_BARS - CUT_INTRO_BARS, "ok": True}
            row["note"] = (f"\"{d.name}\" and \"{nxt.name}\" are too far apart in tempo to blend "
                           f"({row['exit_bpm']:.0f} -> {row['entry_bpm']:.0f} BPM), so " + (
                               "a short instrumental bridge made for this join carries the set from one "
                               "tempo to the other and the next song comes in on the beat." if br else
                               "the first song echoes out and the next one drops in cleanly on the beat."))
            if br:
                row.update(bridge=br.info, tempo=br.tempo, bars=len(br.bar_lens))
                bridge_rows.append(row)
            else:
                if p["joins"][i].get("bridge_fallback"):
                    row["bridge_fallback"] = p["joins"][i]["bridge_fallback"]
                cut_rows.append(row)
            handovers.append(row)
            events.append({"deck": d.name, "event": "bridge" if br else "tempo_cut", "output_s": cut_t, "to": nxt.name})
            # the critic's seam: zero-bar overlap at a cut; a bridge spans the transition
            events.append({"deck": d.name, "event": "exit_after_chorus2", "output_s": hand_t,
                           "overlap_start_s": cut_t, "transition": row["transition"]})
        if outgoing:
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
    del out
    rides, riser_levels, lift_rows = place_join_effects(st)
    return finish_master(st, rides, riser_levels, lift_rows)
