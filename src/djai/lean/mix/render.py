"""Render a planned set: every deck warped, mixed and summed on one disk-backed buffer, then mastered."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .. import SAMPLE_RATE
from ..audio_io import encode_mp3, true_peak_dbtp, write_json
from ..stretch import warp
from .align import (NUDGE_MIN_MS, PHASE_BARS, PHASE_NUDGE_MAX_MS, deck_grid_phase, onset_lag_ms)
from .buffer import (SIGNALS_F32_MAX_MIN, WAV_KEEP_MAX_S, WavBuffer, _last_sounding, open_wav_frames, scale_wav,
                     stream_master_limit)
from .deck import CUT_SWEEP_BARS, INTRO_BARS, CUT_INTRO_BARS, Deck, bar_beats, bar_bpm, bar_scale, cue_bar
from .effects import CUT_SWEEP_HZ, ECHO_SEND, _lift_guard, echo_out, hp_sweep
from .keyclash import key_rule, melody_dips
from .overlap import (BASS_KNOB_MIN_DB, CROSSOVER_HZ, CUT_FADE_IN_S, INTRO_BOOST_MAX_DB, INTRO_TARGET_DB,
                      RIDE_PEAK_HEADROOM_DB, _active, _deck_mix, _smooth, overlap_ride)
from .plan import _join_units, chorus_end_native
from .report import _handover_row, song_loudness, vocal_overlap_spans
from .seams import INTRO_LIMIT_MAX_DB, SEAM_OUT_S, cut_intro_ride, seam_ride


def render(decks: list[Deck], p: dict, out_dir: str | Path, *, rate: int = SAMPLE_RATE,
           ceiling_dbtp: float = -3.0) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if p.get("decks") is not None and len(p["decks"]) == len(decks):
        decks = p["decks"]          # half/double-time decks re-barred by plan (tempo_frames)
    overlap = p["overlap"]
    cuts = list(p.get("cuts") or [False] * (len(decks) - 1))
    bridges = list(p.get("bridges") or [None] * len(cuts))
    tempo = p["tempo"]
    # global bar lengths: native bars are copied exactly, others follow the tempo
    lens = np.zeros(len(tempo), dtype=np.int64)
    owner_native = {}
    gbeats = np.zeros(len(tempo), dtype=np.int64)    # beats of every global bar
    gratio = np.zeros(len(tempo))
    beat_warnings = []
    for i, d in enumerate(decks):
        first, _ = p["spans"][i]
        for j in range(p["counts"][i]):
            g = p["starts"][i] + j
            src_len = d.bar_frames[first + j + 1] - d.bar_frames[first + j]
            nbt = bar_beats(d, first + j, rate)
            if gbeats[g] and gbeats[g] != nbt:
                beat_warnings.append({"global_bar": int(g), "deck": d.name, "beats": nbt,
                                      "other_beats": int(gbeats[g])})
            else:
                gbeats[g] = nbt
            rr = p["ratio"][i][j] if "ratio" in p else np.nan
            if np.isfinite(rr):
                # solo bar: its own recorded length / the plan ratio (1 = native copy)
                lens[g] = src_len if rr == 1.0 else int(round(src_len / rr))
            elif abs(tempo[g] - (p["native_tempo"][i][j] if "native_tempo" in p else bar_bpm(d, first + j))) < 1e-9:
                owner_native.setdefault(g, src_len)
            elif not lens[g]:
                # overlap bar at the meet tempo; a 3/5/6-beat bar (re-barred song) is
                # warped as that many beats
                lens[g] = int(round(rate * 60.0 * nbt / tempo[g]))
    for g, L in owner_native.items():
        if lens[g] == 0:
            lens[g] = L
    for k, br in enumerate(bridges):
        if br:
            g = p["starts"][k + 1] - len(br.bar_lens)
            lens[g:g + len(br.bar_lens)] = br.bar_lens
            gbeats[g:g + len(br.bar_lens)] = br.beats
    # DJ pitch per global bar, chained across handovers: each deck's pitch (1 = native,
    # constant in overlaps) scaled so the curve is continuous where the next deck takes
    # over (the tempo is: both decks hold the meet tempo). Steps = the DJ's pitch moves.
    pitch_decks = []
    if "pitch" in p:
        K = 1.0
        for i in range(len(decks)):
            pi = np.asarray(p["pitch"][i], float)
            cut_in = i > 0 and cuts[i - 1]
            if i > 0:
                prev_pi = np.asarray(p["pitch"][i - 1], float)
                K *= prev_pi[-1] / pi[0 if cut_in else overlap - 1]
            g0, n = p["starts"][i], p["counts"][i]
            j0 = overlap if (i > 0 and not cut_in) else 0   # the overlap belongs to the outgoing deck
            gratio[g0 + j0:g0 + n] = K * pi[j0:n]
            pitch_decks.append({"name": decks[i].name, "global_bar": int(g0),
                                "pitch": [round(float(x), 5) for x in pi]})
        for k, br in enumerate(bridges):
            if br:     # no song's pitch moves in a bridge: the DJ ratio holds, the tempo is the bridge's
                g = p["starts"][k + 1] - len(br.bar_lens)
                gratio[g:g + len(br.bar_lens)] = gratio[g - 1]
    bounds = np.concatenate(([0], np.cumsum(lens)))
    total = int(bounds[-1])
    # the render buffer is mix.wav itself (float32 WAV/RF64 on disk, memory-mapped):
    # RAM holds one deck's span at a time, whatever the set length (DJAI-064 3-4 h sets)
    wav = out_dir / "mix.wav"
    buf = WavBuffer(wav, total + int(rate * 4), rate)
    out = buf.data
    sig_dir = out_dir / "deck_signals"
    sig_dir.mkdir(exist_ok=True)
    spans = []             # per-deck output-aligned mono span files (ears, vocal overlap)
    # long sets: half-precision diagnostics (a 4 h set's two mono tracks: 1.3 GB, not 2.5)
    sig_dtype = np.float32 if total < rate * 60 * SIGNALS_F32_MAX_MIN else np.float16
    prev_track = None      # previous deck's (offset, mono) for the beat alignment
    prev_tail = None       # previous deck's (offset, stereo tail) for the intro ride
    events = []
    env = []
    overlaps = []          # (start, end, reference start) per handover, output frames
    risers = []            # (pcm, end frame) placed once every deck is in
    rules = [None] + [key_rule(a, b) for a, b in zip(decks, decks[1:])]
    for k, c in enumerate(cuts):
        if c:     # nothing overlaps at a tempo cut: no key-clash cuts
            rules[k + 1] = dict(rules[k + 1], apply=False, hard=False, reason="tempo cut: no overlap")
    cut_rows = []          # per tempo cut: what each side did (report "tempo_cuts")
    bridge_rows = []       # per bridge: the same plus style, bars, tempo, level (report "bridges")
    # per join: the outgoing song's native bar and the knob points, in global bars (DJAI-076)
    units = [_join_units(decks[k], p["spans"][k], decks[k + 1], p["spans"][k + 1], overlap)
             for k in range(len(decks) - 1)]
    handovers = []         # per join: handover / chorus end / body start (DJAI-076)
    lift_windows = {}      # join k -> (abs start, incoming deck pcm before its cue, cue frame)
    cue_windows = []       # tempo-cut decks: (cue frame, bar, beats, window, deck index)
    ho_prev = None         # outgoing side of the pending join
    seam_rows = []         # post-handover fader rides (seam_ride)
    melody_rows = []       # per blend join: the melody's band dips (melody_dips)
    for i, d in enumerate(decks):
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
        idx = np.arange(length)
        ride = np.ones(length, np.float32)      # incoming intro fader (instruments only)
        ride_lo = None                          # its bass: no boost (the knob decides)
        low_gain = np.ones(length, np.float32)
        rel = np.ones(length, np.float32)       # outgoing instrument release
        vrel = np.ones(length, np.float32)      # outgoing vocal release
        pickup_gate = None                      # output-local frame where an incoming pickup starts
        intro_limit = None                      # (end frame, ceiling): boosted intro peaks limited
        local = np.concatenate(([0], np.cumsum(out_l)))
        u_in = units[i - 1] if incoming else None       # join with the previous deck
        u_out = units[i] if (outgoing or cut_out) else None   # join with the next deck
        if incoming:
            bar4, bar6 = local[u_in["k4"]], local[u_in["k6"]]
        if incoming:
            # DJAI-055: fader fully up from bar 1 (1-beat fade-in only to avoid a
            # click); bass knob at minimum (BASS_KNOB_MIN_DB) for bars 1-4, then turned
            # up to centre across bars 5-6, so from bar 7 all bass is this song's
            beat_in = max(1, local[1] // max(1, bar_beats(d, first, rate)))
            ride = np.ones(length, np.float32)
            # fader ride, judged on the intro as it actually plays in bars 1-4 (after
            # the key-rule cut, bass knob at its minimum, channel trim) against the
            # outgoing song as placed: the incoming highs are lifted to
            # ``INTRO_TARGET_DB`` under it (the bass stays on its knob), capped at
            # ``INTRO_BOOST_MAX_DB`` and at the outgoing song's peaks there (+2 dB); eased back
            # to unity across bar 8 so the song itself enters at its own level
            dov = d.info.get("overrides") or {}
            kmin = 10 ** (float(dov.get("bass_min_db", BASS_KNOB_MIN_DB)) / 20)
            trim_in = 10 ** (d.trim_db / 20)
            # stereo power, as the critic hears it (deck_envelopes): a mono fold-down
            # under-reads a wide outgoing chorus against a centred drums+bass intro bed
            # (key rule) by up to 3 dB -- the intros came out 8-9 dB under, not 5
            seg = np.asarray(m[:bar4], np.float64) * trim_in
            lo_s = sosfiltfilt(butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos"), seg, axis=0) \
                if len(seg) > 64 else np.zeros_like(seg)
            hi_s = seg - lo_s
            ref = None
            if prev_tail is not None:
                pt0, pty = prev_tail
                a_o = o0 - pt0
                if a_o >= 0 and a_o + bar4 <= len(pty):
                    ref = np.asarray(pty[a_o:a_o + bar4], np.float64)
            boost_db, cap_db, diff0, ref_peak = 0.0, INTRO_BOOST_MAX_DB, None, None
            if ref is not None and len(hi_s) and np.mean(hi_s ** 2) > 1e-12:
                p_out = float(np.mean(ref ** 2))
                p_hi, p_lo = float(np.mean(hi_s ** 2)), float(np.mean((lo_s * kmin) ** 2))
                diff0 = 10 * np.log10((p_hi + p_lo + 1e-12) / (p_out + 1e-12))
                p_t = p_out * 10 ** ((INTRO_TARGET_DB + float(dov.get("ride_db", 0.0))) / 10)
                g2 = (p_t - p_lo) / p_hi
                boost_db = 10 * np.log10(g2) if g2 > 1.0 else 0.0
                pk_hi = float(np.abs(hi_s).max())
                if pk_hi > 0:
                    # peaks may reach the outgoing song's + the brickwall headroom the
                    # overlap ride leaves (RIDE_PEAK_HEADROOM_DB)
                    cap_db = min(cap_db, 20 * np.log10(max(float(np.abs(ref).max()), 1e-9) / pk_hi)
                                 + RIDE_PEAK_HEADROOM_DB)
                # past the peak cap the intro's transients go through the per-song
                # limiter (at most INTRO_LIMIT_MAX_DB of reduction) instead of the level
                # stopping short of the target
                boost_db = float(np.clip(boost_db, 0.0, max(0.0, cap_db + INTRO_LIMIT_MAX_DB)))
                ref_peak = float(np.abs(ref).max())
            boost = np.ones(length, np.float32) * np.float32(10 ** (boost_db / 20))
            # eased back across the outgoing song's last native bar (2 fast bars if slow)
            r0, r1 = local[overlap - u_in["out"]], local[overlap]
            boost[r0:r1] = np.linspace(boost[0], 1.0, r1 - r0)
            boost[r1:] = 1.0
            ride_lo = ride.copy()
            ride *= boost
            d.info["intro_fader_boost_db"] = round(boost_db, 2)
            d.info["intro_ride"] = {"as_played_vs_outgoing_db": None if diff0 is None else round(float(diff0), 2),
                                    "target_db": INTRO_TARGET_DB, "boost_db": round(boost_db, 2),
                                    "cap_db": round(float(cap_db), 2), "applies_to": "highs (> 150 Hz)",
                                    "measure": "stereo power, bars 1-4"}
            intro_limit = None
            if ref_peak is not None and boost_db > cap_db + 0.05:
                intro_limit = (int(r1), ref_peak * 10 ** (RIDE_PEAK_HEADROOM_DB / 20))
            ride[:beat_in] *= np.linspace(0.0, 1.0, beat_in).astype(np.float32)
            ride_lo[:beat_in] *= np.linspace(0.0, 1.0, beat_in).astype(np.float32)
            x = np.clip((idx - bar4) / max(1, bar6 - bar4), 0, 1)
            knob_db = float(dov.get("bass_min_db", BASS_KNOB_MIN_DB)) * (1 - _smooth(x))
            low_gain *= (10 ** (knob_db / 20)).astype(np.float32)
        if outgoing:
            # DJAI-055: outgoing bass untouched for bars 1-4, knob turned down across
            # bars 5-6 (gone from bar 7)
            # bars 5-6 (snapped to the slower song's downbeats, ``_join_units``), on this
            # deck's own overlap bars
            s0 = n - overlap
            a, b = local[s0 + u_out["k4"]], local[s0 + u_out["k6"]]
            knob_out = (a, b)
            low_gain *= np.cos(0.5 * np.pi * np.clip((idx - a) / max(1, b - a), 0, 1)).astype(np.float32)
            e = local[n]
            # outgoing plays at full through its last chorus line and fades only
            # inside its final NATIVE bar (one slow bar = 2 fast bars), gone exactly
            # when the intro ends
            f0 = local[n - u_out["out"]]
            fade = np.ones(length, np.float32)
            fade[f0:e] = (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, e - f0))).astype(np.float32)
            fade[e:] = 0
            rel *= fade
            vrel *= fade
            vf = int(0.06 * rate)
            # incoming pickup collision: fade outgoing vocal just before the pickup
            nxt = decks[i + 1]
            pickup = nxt.info.get("pickup_frames", 0)
            if pickup:
                nc = cue_bar(nxt)
                scale = (local[n] - local[n - 1]) / (nxt.bar_frames[nc] - nxt.bar_frames[nc - 1])
                ps = e - int(round(pickup * scale))
                # any outgoing singing over the incoming pickup is faded out before it
                if _active(v[max(0, ps - vf):e], rate) > 0.02:
                    f0 = max(0, ps - vf)
                    vrel[f0:ps] = np.minimum(vrel[f0:ps], np.linspace(1, 0, ps - f0))
                    vrel[ps:] = 0
                    pickup_gate = ps          # the echo-out must not repeat over the pickup
                    events.append({"deck": d.name, "event": "outgoing_vocal_faded_for_pickup",
                                   "output_s": (o0 + ps) / rate})
        elif cut_out:
            # tempo cut: no bass swap (nothing overlaps); the song plays to its last native
            # bar, which fades out under the echo-out, silent exactly at the cut
            e = local[n]
            f0 = local[n - u_out["out"]]
            fade = np.ones(length, np.float32)
            fade[f0:e] = (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, e - f0))).astype(np.float32)
            fade[e:] = 0
            rel *= fade
            vrel *= fade
        else:          # last song: short fade at the very end of the file
            f = min(length, int(0.05 * rate))
            rel[length - f:] *= np.linspace(1, 0, f)
            vrel[length - f:] *= np.linspace(1, 0, f)
        if cut_in:
            # tempo cut: the song drops in on the one at full level (3 ms de-click only)
            f = max(1, int(CUT_FADE_IN_S * rate))
            rel[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)
            vrel[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)
        trim = np.float32(10 ** (d.trim_db / 20))
        mid_cut = None
        if outgoing and rules[i + 1]["apply"] and rules[i + 1]["outgoing_mid_db"] < 0:
            # clashing keys: thin the outgoing harmony (instrument mids) in the last 2
            # overlap bars, eased in over one beat, so the incoming song can take over
            a_m, e_m = int(local[max(0, n - 2)]), int(local[n])
            bt = max(1, (e_m - a_m) // (2 * bar_beats(d, first + n - 1, rate)))
            gm = 10 ** (rules[i + 1]["outgoing_mid_db"] / 20)
            cut = np.full(e_m - a_m, 1.0 - gm)
            cut[:bt] *= np.linspace(0, 1, min(bt, len(cut)))
            mid_cut = (a_m, e_m, cut)
            d.info["key_rule_outgoing_mid_db"] = rules[i + 1]["outgoing_mid_db"]
        if incoming:
            mel_row = {"from": decks[i - 1].name, "to": d.name, "key_distance": rules[i]["distance"],
                       "applied": False}
            melody_rows.append(mel_row)
            if io is None:
                mel_row["reason"] = "key rule: drums + bass intro" if kr["other_applied"] else "no melody stem"
            elif not np.any(io):
                mel_row["reason"] = "no melody in this intro bed"
            elif str((d.info.get("overrides") or {}).get("melody_eq", "auto")) == "off":
                mel_row["reason"] = "melody_eq off"
            elif prev_tail is not None and 0 <= o0 - prev_tail[0] <= len(prev_tail[1]):
                # as played: the intro fader and trim are on the melody; the outgoing deck's
                # fades, knobs and mid cut are in its tail. The dip goes in on the native
                # frames and the deck is warped again (a stretched stem would not cancel)
                bl = np.asarray(local[:overlap + 1], np.int64)
                ref = np.zeros((int(bl[-1]), 2), np.float32)
                tail = prev_tail[1][o0 - prev_tail[0]:o0 - prev_tail[0] + len(ref)]
                ref[:len(tail)] = tail
                played_db = [20 * np.log10(max(float(np.mean(ride[a:b])), 1e-6) * float(trim))
                             for a, b in zip(bl, bl[1:])]
                nb = np.asarray(src_b[:overlap + 1], np.int64)
                cut_m, row = melody_dips(io, nb, ref, bl, rules[i]["distance"], rate, np.asarray(played_db),
                                         int(nb[overlap - u_in["out"]]))
                mel_row.update(row, applied=bool(row["max_dip_db"] > 0))
                d.info["melody_eq"] = mel_row
                if mel_row["applied"]:
                    src_mix = np.array(d.mix[:int(src_b[-1]) + int(rate)], np.float32)
                    src_mix[:len(cut_m)] -= cut_m
                    m = warp(src_mix, src_b, out_l, rate)
                del cut_m, ref
        # bass knobs, fader rides and releases applied chunk by chunk (one deck span,
        # never the whole set, in RAM; zero-phase band split with 0.5 s context)
        y, env_low, env_full, vv_full = _deck_mix(m, v, low_gain, rel, ride, vrel, trim, rate, mid_cut, ride_lo)
        del idx
        if intro_limit is not None:
            from ..limiter import gain_curve
            r_end, ceil = intro_limit
            gl = gain_curve(y[:r_end], float(ceil), rate)
            y[:r_end] *= gl[:, None]
            vv_full[:r_end] *= gl
            w = int(0.05 * rate)
            k = min(len(env_full), r_end // w)
            if k:
                gdb = 10 * np.log10(np.mean(gl[:k * w].reshape(k, w).astype(np.float64) ** 2, axis=1) + 1e-12)
                env_full[:k] += gdb.astype(np.float32)
                env_low[:k] += gdb[:len(env_low[:k])].astype(np.float32)
            d.info["intro_ride"]["peak_limit_db"] = round(float(-20 * np.log10(max(float(gl.min()), 1e-9))), 2)
            del gl
        if (incoming or cut_in) and prev_track is not None and not bridge_bars:
            # beat alignment: line the incoming hits up with the outgoing ones as placed.
            # Primary: each deck's 2-9 kHz grid phase (its solo bars next to the join plus,
            # for a blend, the overlap), the measure the critic uses; the incoming deck is
            # moved by phase_out - phase_in. Fallback (a phase not prominent): the
            # cross-correlation of the two onset envelopes in the overlap. At a tempo cut
            # nothing overlaps; the incoming downbeat is still put on the outgoing's one.
            po, py = prev_track
            ov_in = 0 if cut_in else overlap
            u_last = units[i - 1]["out"]
            # the windows are 4-bar multiples ending at the outgoing's last full bar / starting
            # at the incoming's first, like the critic's
            ph_out, pr_out, nw_out = deck_grid_phase(py, po, bounds, gbeats,
                                                     g0 + ov_in - u_last - 4 * ((PHASE_BARS + ov_in) // 4),
                                                     g0 + ov_in - u_last, rate)
            yin = y.mean(axis=1)
            ph_in, pr_in, nw_in = deck_grid_phase(yin, o0, bounds, gbeats, g0, g0 + ov_in + PHASE_BARS, rate)
            del yin
            lag, gain = 0.0, 0.0
            if incoming:
                a_out = o0 + local[0] - po
                # bars before the outgoing song's last native bar (that one fades/echoes)
                span = int(local[overlap - u_in["out"]])
                if a_out >= 0 and a_out + span <= len(py) and span > rate:
                    lag, gain = onset_lag_ms(py[a_out:a_out + span], y[:span], rate)
            dov = d.info.get("overrides") or {}
            method = "none"
            auto = 0.0
            if ph_out is not None and ph_in is not None:
                auto = float(np.clip(ph_out - ph_in, -PHASE_NUDGE_MAX_MS, PHASE_NUDGE_MAX_MS))
                method = "grid_phase"
                if abs(auto) < NUDGE_MIN_MS:
                    auto = 0.0
            elif abs(lag) >= NUDGE_MIN_MS and gain > 0.02:
                auto, method = -lag, "xcorr"
            shift_ms = float(np.clip(auto + float(dov.get("nudge_ms", 0.0)),
                                     -PHASE_NUDGE_MAX_MS, PHASE_NUDGE_MAX_MS))
            sh = int(round(shift_ms * rate / 1000))
            if cut_in:
                # the outgoing deck ends where its own alignment put it, off the plan grid:
                # starting later than that would leave digital silence at the cut
                sh = min(sh, prev_end - o0)
            if sh < 0 and o0 + sh < 0:
                sh = -o0
            o0 += sh
            d.info["beat_align"] = {"method": method, "phase_out_ms": ph_out, "phase_in_ms": ph_in,
                                    "phase_prominence": [round(pr_out, 2), round(pr_in, 2)],
                                    "phase_windows": [nw_out, nw_in],
                                    "measured_lag_ms": lag, "corr_gain": round(gain, 4),
                                    "auto_shift_ms": auto, "override_ms": float(dov.get("nudge_ms", 0.0)),
                                    "applied_shift_ms": round(sh * 1000 / rate, 2)}
            events.append({"deck": d.name, "event": "beat_align", "shift_ms": round(sh * 1000 / rate, 2),
                           "measured_lag_ms": lag, "method": method})
        if incoming or cut_in:
            # post-handover fader ride (loudness step at the seam), gain only. Tempo cut:
            # judged on the 4 outgoing bars before its sweep, against the incoming song's
            # first 4 body bars and, separately, the intro phrase it drops into
            if cut_in:
                sw = CUT_SWEEP_BARS * units[i - 1]["out"] + bridge_bars
                gb, ga = int(bounds[max(0, g0 - sw)]), int(bounds[max(0, g0 - sw - 4)])
                j_cue = cue_bar(d) - first
            else:
                gb = int(bounds[g0])                     # overlap start (unshifted grid)
                ga = max(0, gb - int(SEAM_OUT_S * rate))
                j_cue = overlap
            gcurve, srow = seam_ride(out[ga:gb], y, local, j_cue, d, rate)
            if cut_in and not srow.get("disabled"):
                gcurve = cut_intro_ride(out[ga:gb], y, gcurve, int(local[j_cue]),
                                        int(local[j_cue] - local[j_cue - 1]) // bar_beats(d, first + j_cue - 1, rate),
                                        srow, rate)
            srow.update({"from": decks[i - 1].name, "to": d.name})
            seam_rows.append(srow)
            d.info["seam_ride"] = srow
            if gcurve is not None:
                y *= gcurve[:, None]
                vv_full *= gcurve
                w = int(0.05 * rate)
                gdb = (20 * np.log10(gcurve[:len(env_full) * w:w] + 1e-12)).astype(np.float32)
                env_full[:len(gdb)] += gdb
                env_low[:len(gdb)] += gdb[:len(env_low)]
                del gcurve
            if bridge_bars:
                # the bridge sits in the bars before this drop, leveled to what it hands over
                # from (the outgoing song's last full bars) and to (this intro)
                from ..bridge import level_bridge
                pcm, lvl = level_bridge(bridges[i - 1].pcm, out[ga:gb], y[:local[cue_bar(d) - first]], rate, bridges[i - 1])
                a0 = int(bounds[g0 - bridge_bars])
                out[a0:a0 + len(pcm)] += pcm
                bridge_rows[-1]["level"] = lvl
        if incoming and ho_prev is not None:
            handovers.append(_handover_row(ho_prev, d, first, local, o0, overlap, rate))
            ho_prev = None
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
        prev_track = (o0, yy)
        prev_end = o0 + int(local[n])
        if outgoing:
            # stereo tail (8 bars before the overlap + the overlap) for the next intro ride
            t0l = int(local[max(0, n - overlap - PHASE_BARS)])
            prev_tail = (o0 + t0l, np.array(y[t0l:], np.float32))
        else:
            prev_tail = None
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
            ho_prev = {"name": d.name, "deck": d, "o0": int(o0), "local": local, "n": n, "first": first,
                       "gone": int(o0 + gone_local), "ce_nat": ce_nat, "rule": rule,
                       "hold_nat": d.info.get("tempo_hold_bar"), "units": u_out,
                       "knob": (int(knob_out[0]), int(knob_out[1])), "fx": (int(b8), int(e8))}
            bar_len = int(local[n] - local[n - u_out["out"]])
            overlaps.append((o0 + int(local[n - overlap]), o0 + int(local[n]) + bar_len,
                             max(0, o0 + int(local[n - overlap]) - 2 * bar_len)))
            events.append({"deck": d.name, "event": "exit_after_chorus2",
                           "output_s": (o0 + local[n]) / rate,
                           "overlap_start_s": (o0 + local[n - overlap]) / rate, "transition": "blend"})
    prev_track = None
    out = out[:_last_sounding(out, buf) + 1]
    rides = []
    for a, b, r in overlaps:
        rides.append(overlap_ride(out, a, b, r, rate, ceiling_dbtp))
        buf.drop()
    riser_levels = []
    lift_rows = []
    for rz in risers:
        end = rz["end"]
        if end - len(rz["pcm"]) < 0 or end > len(out):
            continue
        from ..transition_fx import place_join_effect
        row = place_join_effect(out, rz, rate)
        riser_levels.append(row)
        if row.get("preset") != rz["preset"]:
            for ev in events:
                if ev.get("event") == "echo_out_and_riser" and ev["deck"] == decks[rz["join"]].name:
                    ev["riser"], ev["riser_first_choice"] = row["preset"], rz["preset"]
            for cr in cut_rows + bridge_rows:
                if cr["from"] == decks[rz["join"]].name:
                    cr["riser"] = row["preset"]
        lift_rows.append(_lift_guard(out, rz["join"], end, rz["grid_bar"], rz["grid_beats"], rate, row.get("added"),
                                     lift_windows.get(rz["join"])))
        row.pop("added", None)
    for end, bar_n, bpb, win, k in cue_windows:
        if end <= len(out):
            lift_rows.append({**_lift_guard(out, k - 1, end, bar_n, bpb, rate, None, win),
                              "at": "cue after tempo cut" if k else "first cue"})
    buf.drop()
    # DJAI-068: songs arrive peak-normalised to -3 dBTP; the master is a true-peak
    # brickwall at the same ceiling (no make-up gain, no compression)
    lim = stream_master_limit(out, rate, ceiling_dbtp, buf)
    gain_db = 0.0
    master = out
    n_frames = len(out)
    del out, master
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
    master = open_wav_frames(wav)
    report = {
        "duration_s": n_frames / rate, "events": events,
        "transition_fx": [r["effect"] for r in riser_levels],
        "master": {"uniform_gain_db": gain_db, "wav_true_peak_dbtp": wav_tp,
                   "mp3_true_peak_dbtp": mp3_tp, "ceiling_dbtp": ceiling_dbtp,
                   "compression": False, "limiting": True, "limiter": lim,
                   "overlap_rides": rides, "risers": riser_levels, "join_lift_guard": lift_rows},
        # each bar's planned tempo: the song's recorded tempo (5-bar median) x the DJ's
        # pitch ratio, so a song's own tempo changes show here; the DJ's moves alone
        # (1 = native copy; ramps/holds/overlaps) are tempo_ratio_per_global_bar
        "tempo_per_global_bar": [round(float(t), 3) for t in tempo],
        "tempo_ratio_per_global_bar": [round(float(x), 5) for x in gratio],
        "tempo_ratio_note": "chained DJ pitch (relative steps only); per deck, 1 = native: tempo_ratio_per_deck",
        "tempo_ratio_per_deck": pitch_decks,
        "seam_ride": seam_rows,
        "melody_dips": melody_rows,
        # 4 except at re-barred phase shifts (3/5/6-beat bars): bar length = beats x 60/tempo
        "beats_per_global_bar": [int(b) for b in gbeats],
        **({"bar_beat_warnings": beat_warnings[:50]} if beat_warnings else {}),
        "bar_bounds_s": [round(float(b) / rate, 5) for b in bounds],
        "ramps": p["ramps"],
        # per join: direct, or half/double time (slow song's half bars = fast bars)
        "tempo_frames": p.get("joins", []),
        # per join (DJAI-076): handover = outgoing chorus end = incoming body start
        "handovers": handovers,
        # per join: 'blend' (beat-matched overlap) or 'cut' (tempo cut, DJAI-064)
        "transitions": [{"from": a.name, "to": b.name, "transition": "bridge" if br else "cut" if c else "blend"}
                        for a, b, c, br in zip(decks, decks[1:], cuts, bridges)],
        "tempo_cuts": cut_rows,
        "bridges": bridge_rows,
        "client_notes": [r["note"] for r in bridge_rows + cut_rows],
        "vocal_overlap": vocal_overlap_spans(
            [(sp["offset_frames"], (lambda f=out_dir / sp["vocal"]: np.load(f))) for sp in spans], rate),
        "song_loudness_lufs": song_loudness(master, decks, p, bounds, rate),
        "deck_signals": {"format": f"per-deck span files: mono {np.dtype(sig_dtype).name} .npy, "
                                   "output-aligned from offset_frames (deck_spans.json)",
                         "index": "deck_spans.json"},
    }
    del master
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
    return report
