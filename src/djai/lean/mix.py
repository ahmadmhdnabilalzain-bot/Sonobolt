"""Plan and render a multi-track DJ mix (DJAI-002..005, 022..026, 032).

Timeline rules
--------------
* Every track enters with its prepared 8-bar intro (``intro.prepare_track``).
* Track i exits at the end of its 2nd chorus; track i+1's intro covers the
  final ``overlap`` (4–8) bars of that chorus, so the chorus finishes and the
  incoming song's first vocal bar lands on the next downbeat (DJAI-003).
* Only the outgoing song sings during the overlap; the intro is instrumental.
  If the incoming vocal pickup collides with outgoing singing, the outgoing
  vocal is faded just before the pickup (DJAI-004).
* Tempo (DJAI-053): the outgoing song ramps slowly (16 bars) to the midpoint
  BPM, reaching it exactly at the start of its 2nd chorus, and holds it through
  the overlap; the incoming song plays the overlap at the midpoint and ramps
  slowly back to its own BPM afterwards. Pairs more than 10 BPM apart are refused.
* Bass exchange (DJAI-055): a 150 Hz zero-phase crossover acting as the mixer's
  bass knob. Bars 1–4: outgoing bass untouched, incoming intro at full fader with
  its bass at −12 dB. Bars 5–6: knobs cross (incoming up to 0 dB, outgoing down),
  so from bar 7 all bass is the incoming song's. The outgoing song keeps its vocals and
  mids at full through its last chorus line and fades out inside bar 8, gone
  exactly when the incoming intro ends.
* The last track ends with an 8-bar outro built from its intro bed after its
  3rd chorus when one is detected (DJAI-022/023), else plays to its end.
* Each deck gets one uniform channel trim so all songs play at the same
  integrated loudness (a DJ's gain knob); no per-section level changes.
* One uniform master gain then sets the true peak to ``ceiling_dbtp``; no compression or
  limiting (DJAI-026).
* Beat alignment (ears critique, 4 Nov 2026): before an incoming deck is summed,
  its 2-9 kHz onset envelope (hats/snares/claps: the drum part) in overlap bars
  1..N-1 is cross-correlated with the outgoing deck's as placed; the incoming deck
  is moved by that lag (``MAX_NUDGE_MS`` cap, 1 ms resolution) so the hits land
  together (a 10 ms flam was measured on 16 -> 19).
* Key rule (engineer, 4 Nov 2026): when the two decks' Camelot keys
  (``deck.info['camelot']``, from ``tracks/NN/profile.json``) are incompatible
  (``setplan.camelot_distance`` >= 2: not same, +-1 or relative major/minor), the
  incoming intro plays the overlap as drums + bass (bass still under the knob
  swap) with its harmonic OTHER stem pulled down ``KEY_CLASH_OTHER_DB``
  (``deck.intro_other``, the bed's OTHER component); the song's harmony comes in
  with the body at the handover downbeat. The outgoing song's instrument mids
  (300 Hz - 3 kHz) are also cut ``KEY_CLASH_OUT_MID_DB`` over the last 2 overlap
  bars. Overrides: ``key_rule`` auto|force|off, ``clash_other_db``, ``clash_mid_db``.
* Per-deck overrides from the revise loop (``deck.info['overrides']``):
  ``nudge_ms`` (added to the measured lag; + = later), ``ride_db`` (intro fader
  boost delta), ``bass_min_db`` (incoming bass knob floor), ``riser_db``
  (outgoing riser: + raises the audibility target, - lowers its cap).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import SAMPLE_RATE
from .audio_io import encode_mp3, save_wav, true_peak_dbtp, write_json
from .intro import source_bar_to_prepared
from .stretch import warp

CROSSOVER_HZ = 150.0
BASS_KNOB_MIN_DB = -12.0  # incoming bass knob at minimum during overlap bars 1-4 (DJAI-055)
ECHO_SEND = 0.6           # echo-out return level on the outgoing song's last bar (DJAI-057)
RISER_PEAK_REL = 1.0      # riser peak = RMS of the outgoing song's previous bar (about -10 dB re its peaks)
MAX_NUDGE_MS = 30.0       # incoming deck moved by at most this to line its hits up with the outgoing
NUDGE_MIN_MS = 2.0        # smaller lags are left alone
FX_TARGET_MARGIN_DB = 1.5 # risers/sweeps aimed this far over fills.AUDIBLE_TARGET_DB (limiter/ramps)
KEY_CLASH_DISTANCE = 2    # Camelot steps from which two keys rub (relative major/minor = 1)
KEY_CLASH_OTHER_DB = -20.0   # incoming intro OTHER during a clashing overlap (strongly reduced)
KEY_CLASH_OUT_MID_DB = -4.0  # outgoing instrument mids over the last 2 overlap bars


@dataclass
class Deck:
    name: str
    mix: np.ndarray            # prepared PCM (intro + body [+ outro])
    vocals: np.ndarray         # vocal-only PCM on the same timeline
    bar_frames: list[int]      # prepared bar starts
    bpm: float
    beats_per_bar: int
    exit_bar: int | None = None      # prepared bar where the deck hands over / ends
    trim_db: float = 0.0             # channel gain trim (loudness matching), uniform per deck
    info: dict = field(default_factory=dict)
    intro_other: np.ndarray | None = None   # OTHER (harmonic) part of the intro bed, frames from 0


def _rdb(x) -> float:
    x = np.asarray(x, dtype=np.float64)
    return float(10 * np.log10(np.mean(x * x) + 1e-12)) if x.size else -120.0


def _smooth(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def echo_out(x: np.ndarray, delay: int, rate: int, feedback: float = 0.5, repeats: int = 8,
             tail: int = 0) -> np.ndarray:
    """Feedback delay ("echo out"): repeats of ``x`` every ``delay`` frames, each
    ``feedback`` quieter, high-passed at 250 Hz so the repeats don't muddy the
    incoming bass. Output length = len(x) + tail."""
    from scipy.signal import butter, sosfilt

    hp = sosfilt(butter(2, 250, "high", fs=rate, output="sos"), x.astype(np.float64), axis=0)
    out = np.zeros((len(x) + tail, 2))
    for k in range(1, repeats + 1):
        a = k * delay
        if a >= len(out):
            break
        seg = hp[:len(out) - a]
        out[a:a + len(seg)] += (feedback ** k) * seg
    return out.astype(np.float32)


def noise_riser(frames: int, rate: int, seed: int = 0, f0: float = 400.0, f1: float = 9000.0
                ) -> np.ndarray:
    """Synthesized riser (copyright-free): stereo white noise through a band-pass
    whose centre sweeps exponentially f0 -> f1, with a rising level; unit peak."""
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((frames, 2))
    n_fft, hop = 2048, 512
    win = np.hanning(n_fft)
    out = np.zeros((frames + n_fft, 2))
    norm = np.zeros(frames + n_fft)
    freqs = np.fft.rfftfreq(n_fft, 1 / rate)
    for start in range(0, frames, hop):
        t = start / max(1, frames - 1)
        fc = f0 * (f1 / f0) ** t
        mask = np.exp(-0.5 * (np.log2(np.maximum(freqs, 1) / fc) / 0.6) ** 2)
        seg = noise[start:start + n_fft]
        if len(seg) < n_fft:
            seg = np.concatenate((seg, np.zeros((n_fft - len(seg), 2))))
        spec = np.fft.rfft(seg * win[:, None], axis=0) * mask[:, None]
        out[start:start + n_fft] += np.fft.irfft(spec, n=n_fft, axis=0) * win[:, None]
        norm[start:start + n_fft] += win ** 2
    out = out[:frames] / np.maximum(norm[:frames], 1e-3)[:, None]
    env = np.linspace(0, 1, frames) ** 2.5
    out *= env[:, None]
    return (out / (np.abs(out).max() + 1e-12)).astype(np.float32)


def _onset_env(x: np.ndarray, rate: int) -> np.ndarray:
    """2-9 kHz attack envelope at 1 ms resolution (the ears' beat critic uses the same band)."""
    from scipy.signal import resample_poly, sosfilt

    x = np.asarray(x, np.float64)
    x = x.mean(axis=1) if x.ndim == 2 else x
    sr = 22050
    y = resample_poly(x, 1, 2) if rate == 44100 else resample_poly(x, sr, rate)
    y = sosfilt(butter(4, [2000.0, 9000.0], "bandpass", fs=sr, output="sos"), y)
    hop = sr // 1000
    n = len(y) // hop
    p = np.mean((y[:n * hop] ** 2).reshape(n, hop), axis=1)
    k = np.ones(3) / 3
    e = np.log10(np.convolve(p, k, "same") + 1e-10)
    return np.maximum(np.diff(e, prepend=e[:1]), 0.0)


def onset_lag_ms(outgoing: np.ndarray, incoming: np.ndarray, rate: int,
                 max_ms: float = MAX_NUDGE_MS) -> tuple[float, float]:
    """(lag ms, + = incoming late; correlation gain over lag 0) of two
    output-aligned signals of the same span, by cross-correlating their 2-9 kHz
    onset envelopes within +-``max_ms``."""
    a, b = _onset_env(outgoing, rate), _onset_env(incoming, rate)
    n = min(len(a), len(b))
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    m = int(max_ms)
    if n <= 2 * m + 10:
        return 0.0, 0.0
    cs = np.array([float(np.dot(a[m:n - m], b[m + k:n - m + k])) for k in range(-m, m + 1)])
    k = int(np.argmax(cs))
    den = float(np.sqrt(np.dot(a, a) * np.dot(b, b))) + 1e-12
    return float(k - m), float((cs[k] - cs[m]) / den)


def key_rule(outgoing: "Deck", incoming: "Deck") -> dict:
    """Key-clash decision for one handover (see module doc)."""
    ov = incoming.info.get("overrides") or {}
    mode = str(ov.get("key_rule", "auto"))
    ka, kb = outgoing.info.get("camelot"), incoming.info.get("camelot")
    dist = None
    if ka and kb:
        from .setplan import camelot_distance
        try:
            dist = int(camelot_distance(ka, kb))
        except (ValueError, TypeError):
            dist = None
    apply = mode == "force" or (mode == "auto" and dist is not None and dist >= KEY_CLASH_DISTANCE)
    return {"keys": [ka, kb], "distance": dist, "mode": mode, "apply": bool(apply),
            "other_db": float(ov.get("clash_other_db", KEY_CLASH_OTHER_DB)),
            "outgoing_mid_db": float(ov.get("clash_mid_db", KEY_CLASH_OUT_MID_DB))}


def split_bands(pcm: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    sos = butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos")
    low = sosfiltfilt(sos, pcm.astype(np.float64), axis=0)
    return low.astype(np.float32), (pcm - low).astype(np.float32)


def add_outro(deck: Deck, timeline: dict, chorus3_end_source_bar: int, rate: int) -> None:
    """Cut after chorus 3 and append the intro bed as an 8-bar outro (DJAI-022..024)."""
    cut_bar = source_bar_to_prepared(timeline, chorus3_end_source_bar)
    cut = deck.bar_frames[cut_bar]
    bar_len = deck.bar_frames[cut_bar] - deck.bar_frames[cut_bar - 1]
    body = deck.mix[:cut].copy()
    vocals = deck.vocals[:cut].copy()
    # sweep in the second half of chorus 3's final bar, from the song's own drums
    # half-bar sweep from the FX bank ending exactly at the cut (DJAI-022/058)
    from .fills import AUDIBLE_TARGET_DB, JOIN_FULLBAND_MAX_DB, SWEEP_LEVEL_DB, place_fill
    from .fx import sweep_for
    lift, preset = sweep_for("outro_start", bar_len, rate, body[cut - bar_len:cut],
                             seed=len(deck.name), half_bar=True,
                             beats_per_bar=deck.beats_per_bar)
    # levelled like the fills: audible over what the groove led the ear to expect
    # (the same half bar 1-2 bars earlier), under the music overall
    n = len(lift)
    expect = [np.array(body[cut - k * bar_len - n:cut - k * bar_len]) for k in (1, 2)
              if cut - k * bar_len - n >= 0]
    sweep_info = place_fill(body, (lift, {"frames": n, "length_beats": deck.beats_per_bar / 2,
                                          "kind": "sweep"}), cut, SWEEP_LEVEL_DB, None, rate=rate,
                            hp_hz=0.0, expect=expect or None, target_db=AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB,
                            fullband_max_db=JOIN_FULLBAND_MAX_DB)
    bed = timeline["bed"].astype(np.float32).copy()
    effect = timeline["bed_effect"].astype(np.float32)
    # level-match the outro bed to the last two bars before the cut, without vocals
    def _rdb(x):
        return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-12))
    # match the outro to the song as heard (full mix of the last 2 bars) minus 3 dB:
    # the vocal leaves, the groove keeps its energy
    ref = deck.mix[cut - 2 * bar_len:cut]
    out_gain_db = float(np.clip(_rdb(ref) - 3.0 - _rdb(bed), -15.0, 9.0))
    song_peak = float(np.abs(deck.mix[:cut]).max())
    bed_peak = float(np.abs(bed + effect).max())
    if bed_peak > 0:   # the loop may not peak above the original song
        out_gain_db = min(out_gain_db, 20 * np.log10(song_peak / bed_peak) - 1.5)
    g = np.float32(10 ** (out_gain_db / 20))
    bed, effect = bed * g, effect * g
    outro = bed + effect
    # bed enters with a 10 ms fade; the last bar fades to silence inside bar 8
    n_in = int(0.01 * rate)
    outro[:n_in] *= np.linspace(0, 1, n_in)[:, None]
    final_bar = len(bed) - (timeline["bed_offsets"][-1] - timeline["bed_offsets"][-2])
    w = len(bed) - final_bar
    outro[final_bar:] *= np.cos(np.linspace(0, np.pi / 2, w))[:, None]
    # body instruments release over the last 1/8 beat before the cut so the bed's
    # first hit is not summed with the song's; the vocal tail fades over 60 ms
    beat = bar_len // deck.beats_per_bar
    r = beat // 8
    inst_tail = body[cut - r:cut] - vocals[cut - r:cut]
    body[cut - r:cut] = vocals[cut - r:cut] + inst_tail * (
        0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r)))[:, None]
    vt = deck.vocals[cut:cut + int(0.06 * rate)]
    vt = vt * np.linspace(1, 0, len(vt))[:, None]
    outro[:len(vt)] += vt
    bed_bars = [cut + o for o in timeline["bed_offsets"][:4]] + \
               [cut + timeline["bed_offsets"][-1] + o for o in timeline["bed_offsets"][:4]]
    deck.mix = np.concatenate((body, outro)).astype(np.float32)
    deck.vocals = np.concatenate((vocals, np.zeros_like(outro)))
    deck.vocals[cut:cut + len(vt)] = vt
    deck.bar_frames = deck.bar_frames[:cut_bar] + bed_bars + [cut + len(bed)]
    deck.vocals = deck.vocals[:len(deck.mix)]
    deck.exit_bar = cut_bar + 8
    deck.info["outro"] = {"cut_prepared_bar": cut_bar, "cut_frame": cut,
                          "bars": 8, "bed_gain_db": out_gain_db, "sweep": preset.name,
                          "sweep_gain_db": sweep_info.get("gain_db"), "sweep_limit": sweep_info.get("limit")}


def _span(i: int, d: Deck, overlap: int) -> tuple[int, int]:
    """Prepared bars [first, end) a deck renders. Incoming decks start so that
    the overlap is always the *last* ``overlap`` intro bars (cue = bar 8)."""
    first = 0 if i == 0 else 8 - overlap
    end = d.exit_bar if d.exit_bar is not None else len(d.bar_frames) - 1
    return first, end


def plan(decks: list[Deck], overlap: int = 8, ramp: int = 16,
         max_tempo_gap_bpm: float = 10.0) -> dict:
    """Assign every deck bar to a global output bar and a tempo (DJAI-053).

    The outgoing song ramps slowly (``ramp`` bars) to the midpoint BPM, arriving
    exactly at the start of its 2nd chorus (``info['tempo_hold_bar']``, prepared
    bar) and holding it through the overlap. The incoming song plays the overlap
    at the midpoint, then ramps slowly back to its own BPM after the transition.
    """
    if not 4 <= overlap <= 8:
        raise ValueError("overlap must be 4..8 bars")
    for a, b in zip(decks, decks[1:]):
        if abs(a.bpm - b.bpm) > max_tempo_gap_bpm:
            raise ValueError(f"{a.name}→{b.name}: {abs(a.bpm - b.bpm):.1f} BPM apart; "
                             f"blending allows at most {max_tempo_gap_bpm:g} BPM")
    for d in decks[:-1]:
        if d.exit_bar is None:
            raise ValueError(f"{d.name} has no exit bar")
    spans = [_span(i, d, overlap) for i, d in enumerate(decks)]
    counts = [e - f for f, e in spans]
    starts = [0]
    for n in counts[:-1]:
        starts.append(starts[-1] + n - overlap)
    total_bars = starts[-1] + counts[-1]
    tempo = np.zeros(total_bars)
    ramps = []
    for i, (d, n) in enumerate(zip(decks, counts)):
        first = spans[i][0]
        incoming, outgoing = i > 0, i < len(decks) - 1
        need = overlap * (int(incoming) + int(outgoing))
        if n < need:
            raise ValueError(f"{d.name}: only {n} bars between entry and exit; needs at least {need}")
        t = np.full(n, d.bpm)
        in_end = overlap if incoming else 0          # first bar after the incoming overlap
        info = {"in": 0, "out": 0, "hold_from": None}
        if incoming:
            meet = (decks[i - 1].bpm + d.bpm) / 2
            t[:overlap] = meet
        if outgoing:
            meet_out = (d.bpm + decks[i + 1].bpm) / 2
            hold = d.info.get("tempo_hold_bar")
            hold = n - overlap if hold is None else min(max(hold - first, in_end), n - overlap)
            t[hold:] = meet_out
            info["hold_from"] = int(hold)
        # incoming return ramp, then outgoing approach ramp; split the room if both
        room_end = info["hold_from"] if outgoing else n
        room = max(0, room_end - in_end)
        in_r = min(ramp, room // 2 if outgoing else room) if incoming else 0
        out_r = min(ramp, room - in_r) if outgoing else 0
        if incoming and in_r:
            t[in_end:in_end + in_r] = meet + (d.bpm - meet) * (np.arange(1, in_r + 1) / (in_r + 1))
        if outgoing and out_r:
            r0 = info["hold_from"] - out_r
            t[r0:info["hold_from"]] = d.bpm + (meet_out - d.bpm) * (np.arange(1, out_r + 1) / (out_r + 1))
        info.update(**{"in": int(in_r), "out": int(out_r)})
        ramps.append(info)
        g = starts[i]
        seg = tempo[g:g + n]
        # in overlaps both decks agree on the meet tempo by construction
        tempo[g:g + n] = np.where(seg > 0, seg, t[:len(seg)])
    return {"starts": starts, "spans": spans, "counts": counts, "tempo": tempo,
            "overlap": overlap, "ramp": ramp, "ramps": ramps, "total_bars": int(total_bars)}


def render(decks: list[Deck], p: dict, out_dir: str | Path, *, rate: int = SAMPLE_RATE,
           ceiling_dbtp: float = -3.0) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    overlap = p["overlap"]
    tempo = p["tempo"]
    x6 = round(6 * overlap / 8)   # bass fully exchanged at the start of overlap bar 7
    # global bar lengths: native bars are copied exactly, others follow the tempo
    lens = np.zeros(len(tempo), dtype=np.int64)
    owner_native = {}
    for i, d in enumerate(decks):
        first, _ = p["spans"][i]
        for j in range(p["counts"][i]):
            g = p["starts"][i] + j
            src_len = d.bar_frames[first + j + 1] - d.bar_frames[first + j]
            if abs(tempo[g] - d.bpm) < 1e-9:
                owner_native.setdefault(g, src_len)
            else:
                lens[g] = int(round(rate * 60.0 * d.beats_per_bar / tempo[g]))
    for g, L in owner_native.items():
        if lens[g] == 0:
            lens[g] = L
    bounds = np.concatenate(([0], np.cumsum(lens)))
    total = int(bounds[-1])
    out = np.zeros((total + int(rate * 4), 2), np.float32)
    vocal_tracks = []
    events = []
    env = []
    overlaps = []          # (start, end, reference start) per handover, output frames
    deck_tracks = []       # per-deck output-aligned mono (for the ears critics)
    risers = []            # (pcm, end frame) placed once every deck is in
    rules = [None] + [key_rule(a, b) for a, b in zip(decks, decks[1:])]
    for i, d in enumerate(decks):
        first, end = p["spans"][i]
        n = p["counts"][i]
        g0 = p["starts"][i]
        incoming, outgoing = i > 0, i < len(decks) - 1
        # render one extra bar (if present) for the outgoing release
        extra = 1 if (outgoing and end + 1 < len(d.bar_frames)) else 0
        src_b = d.bar_frames[first:end + 1 + extra]
        out_l = [int(lens[g0 + j]) if g0 + j < len(lens)
                 else int(src_b[j + 1] - src_b[j]) for j in range(n + extra)]
        m = warp(d.mix, src_b, out_l, rate)
        v = warp(d.vocals, src_b, out_l, rate)
        if i > 0:
            kr = dict(rules[i])
            kr["other_applied"] = False
            if kr["apply"] and d.intro_other is not None and first + overlap <= 8:
                # clashing keys: the intro under the outgoing song is drums + bass;
                # its OTHER (harmony) is pulled down until the body starts on the one
                io = np.asarray(d.intro_other, np.float32)
                need = int(src_b[overlap]) + 4096
                if len(io) < need:
                    io = np.concatenate((io, np.zeros((need - len(io), 2), np.float32)))
                ow = warp(io, [int(b) for b in src_b[:overlap + 1]], out_l[:overlap], rate)
                L = min(len(ow), len(m))
                m[:L] -= ow[:L] * np.float32(1.0 - 10 ** (kr["other_db"] / 20))
                kr["other_applied"] = True
            d.info["key_rule"] = kr
        o0 = int(bounds[g0])
        length = len(m)
        idx = np.arange(length)
        ride = np.ones(length, np.float32)      # incoming intro fader (instruments only)
        low_gain = np.ones(length, np.float32)
        rel = np.ones(length, np.float32)       # outgoing instrument release
        vrel = np.ones(length, np.float32)      # outgoing vocal release
        local = np.concatenate(([0], np.cumsum(out_l)))
        bar4, bar6 = local[round(4 * overlap / 8)], local[x6]
        if incoming:
            # DJAI-055: fader fully up from bar 1 (1-beat fade-in only to avoid a
            # click); bass knob at minimum (BASS_KNOB_MIN_DB) for bars 1-4, then turned
            # up to centre across bars 5-6, so from bar 7 all bass is this song's
            beat_in = max(1, local[1] // max(1, d.beats_per_bar))
            ride = np.ones(length, np.float32)
            # fader ride: lift the intro to ~2 dB under the outgoing song's
            # instrumental so it is clearly heard, easing back to unity across
            # bar 8 so the incoming song itself enters at its own level
            prev = decks[i - 1]
            pf, pe = p["spans"][i - 1][0], p["counts"][i - 1]
            pa = prev.bar_frames[pf + pe - overlap]
            pb = prev.bar_frames[pf + pe]
            a_inst = _rdb((prev.mix[pa:pb] - prev.vocals[pa:pb])) + prev.trim_db
            b_bed = _rdb(m[:local[overlap - 1]] - v[:local[overlap - 1]]) + d.trim_db
            dov = d.info.get("overrides") or {}
            boost_db = float(np.clip(a_inst - 2.0 - b_bed + float(dov.get("ride_db", 0.0)), 0.0, 9.0))
            boost = np.ones(length, np.float32) * np.float32(10 ** (boost_db / 20))
            r0, r1 = local[overlap - 1], local[overlap]
            boost[r0:r1] = np.linspace(boost[0], 1.0, r1 - r0)
            boost[r1:] = 1.0
            ride *= boost
            d.info["intro_fader_boost_db"] = boost_db
            ride[:beat_in] *= np.linspace(0.0, 1.0, beat_in).astype(np.float32)
            x = np.clip((idx - bar4) / max(1, bar6 - bar4), 0, 1)
            knob_db = float(dov.get("bass_min_db", BASS_KNOB_MIN_DB)) * (1 - _smooth(x))
            low_gain *= (10 ** (knob_db / 20)).astype(np.float32)
        if outgoing:
            # DJAI-055: outgoing bass untouched for bars 1-4, knob turned down across
            # bars 5-6 (gone from bar 7)
            s0 = n - overlap
            a, b = local[s0] + bar4, local[s0] + bar6
            low_gain *= np.cos(0.5 * np.pi * np.clip((idx - a) / max(1, b - a), 0, 1)).astype(np.float32)
            e = local[n]
            # outgoing plays at full through its last chorus line and fades only
            # inside the final overlap bar, gone exactly when the intro ends
            f0 = local[n - 1]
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
                scale = (local[n] - local[n - 1]) / (nxt.bar_frames[8] - nxt.bar_frames[7])
                ps = e - int(round(pickup * scale))
                if _active(v[max(0, ps):e], rate) > 0.2:
                    f0 = max(0, ps - vf)
                    vrel[f0:ps] = np.minimum(vrel[f0:ps], np.linspace(1, 0, ps - f0))
                    vrel[ps:] = 0
                    events.append({"deck": d.name, "event": "outgoing_vocal_faded_for_pickup",
                                   "output_s": (o0 + ps) / rate})
        else:          # last song: short fade at the very end of the file
            f = min(length, int(0.05 * rate))
            rel[length - f:] *= np.linspace(1, 0, f)
            vrel[length - f:] *= np.linspace(1, 0, f)
        inst = m - v
        low_i, high_i = split_bands(inst, rate)
        if outgoing and rules[i + 1]["apply"] and rules[i + 1]["outgoing_mid_db"] < 0:
            # clashing keys: thin the outgoing harmony (instrument mids) in the last 2
            # overlap bars, eased in over one beat, so the incoming song can take over
            from scipy.signal import sosfiltfilt as _sff
            a_m, e_m = int(local[max(0, n - 2)]), int(local[n])
            bt = max(1, (e_m - a_m) // (2 * d.beats_per_bar))
            pad = min(a_m, 2048)
            mid = _sff(butter(2, [300.0, 3000.0], "bandpass", fs=rate, output="sos"),
                       high_i[a_m - pad:e_m].astype(np.float64), axis=0)[pad:]
            gm = 10 ** (rules[i + 1]["outgoing_mid_db"] / 20)
            cut = np.full(e_m - a_m, 1.0 - gm)
            cut[:bt] *= np.linspace(0, 1, min(bt, len(cut)))
            high_i[a_m:e_m] -= (mid * cut[:, None]).astype(np.float32)
            d.info["key_rule_outgoing_mid_db"] = rules[i + 1]["outgoing_mid_db"]
        low_v, high_v = split_bands(v, rate)
        trim = np.float32(10 ** (d.trim_db / 20))
        y = (low_i * (low_gain * rel * ride)[:, None] + high_i * (rel * ride)[:, None]) \
            + (low_v * low_gain[:, None] + high_v) * vrel[:, None]
        y *= trim
        if incoming and deck_tracks:
            # beat alignment: line the incoming hits up with the outgoing ones as placed
            po, py = deck_tracks[-1]
            a_out = o0 + local[0] - po
            span = int(local[overlap - 1])          # bars 1..N-1 (bar N fades/echoes)
            lag, gain = 0.0, 0.0
            if a_out >= 0 and a_out + span <= len(py) and span > rate:
                lag, gain = onset_lag_ms(py[a_out:a_out + span], y[:span], rate)
            dov = d.info.get("overrides") or {}
            auto = -lag if (abs(lag) >= NUDGE_MIN_MS and gain > 0.02) else 0.0
            shift_ms = float(np.clip(auto + float(dov.get("nudge_ms", 0.0)), -MAX_NUDGE_MS, MAX_NUDGE_MS))
            sh = int(round(shift_ms * rate / 1000))
            if sh < 0 and o0 + sh < 0:
                sh = -o0
            o0 += sh
            d.info["beat_align"] = {"measured_lag_ms": lag, "corr_gain": round(gain, 4),
                                    "auto_shift_ms": auto, "override_ms": float(dov.get("nudge_ms", 0.0)),
                                    "applied_shift_ms": round(sh * 1000 / rate, 2)}
            events.append({"deck": d.name, "event": "beat_align", "shift_ms": round(sh * 1000 / rate, 2),
                           "measured_lag_ms": lag})
        out[o0:o0 + length] += y[:len(out) - o0]
        if outgoing:
            # DJAI-057: echo-out on the last bar + a small riser through it
            b8, e8 = local[n - 1], local[n]
            beat = (e8 - b8) // d.beats_per_bar
            dry = y[b8:e8]
            # DJAI-058: every effect ends exactly at the transition downbeat -- the
            # echo repeats decay inside the last bar and are silent at the cue
            wet = echo_out(dry, beat // 2, rate, feedback=0.5, tail=0)
            fade_t = np.cos(np.linspace(0, np.pi / 2, len(wet))).astype(np.float32) ** 0.5
            fade_t[-int(0.01 * rate):] = np.linspace(fade_t[-int(0.01 * rate)], 0, int(0.01 * rate))
            wet *= (ECHO_SEND * fade_t)[:, None]
            a0 = o0 + b8
            out[a0:a0 + len(wet)] += wet[:max(0, len(out) - a0)]
            # riser from the synthesized FX bank (fx.py), one bar long, ending exactly
            # on the handover downbeat (DJAI-057/058), leveled under the music
            from .fx import sweep_for
            rise, preset = sweep_for("mix_last_bar", e8 - b8, rate, y[b8 - (e8 - b8):b8], seed=i,
                                     beats_per_bar=d.beats_per_bar)
            # placed after all decks are summed so its level is set against the
            # real overlap (both songs), audible but under the music (fills.place_fill)
            risers.append((rise, o0 + e8, e8 - b8, d.beats_per_bar,
                           float((d.info.get("overrides") or {}).get("riser_db", 0.0))))
            events.append({"deck": d.name, "event": "echo_out_and_riser", "riser": preset.name,
                           "output_s": a0 / rate, "bar_s": (e8 - b8) / rate})
        # diagnostics: 50 ms RMS of this deck's low band and full band in output time
        w = int(0.05 * rate)
        lo = (low_i * (low_gain * rel * ride)[:, None] + low_v * (low_gain * vrel)[:, None]) * trim
        k = len(y) // w
        env.append({"start_s": o0 / rate,
                    "low_db": (10 * np.log10(np.mean(lo[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12)).astype(np.float32),
                    "full_db": (10 * np.log10(np.mean(y[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12)).astype(np.float32)})
        vv = (v * vrel[:, None]).mean(axis=1) * trim
        vocal_tracks.append((o0, vv[:max(0, len(out) - o0)].astype(np.float32)))
        deck_tracks.append((o0, y.mean(axis=1)[:max(0, len(out) - o0)].astype(np.float32)))
        events.append({"deck": d.name, "event": "enter", "output_s": o0 / rate,
                       "global_bar": g0, "first_prepared_bar": first})
        if outgoing:
            bar_len = int(local[n] - local[n - 1])
            overlaps.append((o0 + int(local[n - overlap]), o0 + int(local[n]) + bar_len,
                             max(0, o0 + int(local[n - overlap]) - 2 * bar_len)))
            events.append({"deck": d.name, "event": "exit_after_chorus2",
                           "output_s": (o0 + local[n]) / rate,
                           "overlap_start_s": (o0 + local[n - overlap]) / rate})
    nz = np.nonzero(np.abs(out).max(axis=1) > 1e-6)[0]
    out = out[:nz[-1] + 1] if len(nz) else out
    from .fills import AUDIBLE_TARGET_DB, FULLBAND_MAX_DB, place_fill
    riser_levels = []
    for rise, end, bar_n, bpb, rdb in risers:
        if end - len(rise) < 0 or end > len(out):
            continue
        # judged over its last beat against the same beat 1-2 bars earlier (what the
        # listener expects there), the way ears.fxcheck hears it
        n = len(rise)
        expect = [np.array(out[end - k * bar_n - n:end - k * bar_n]) for k in (1, 2)
                  if end - k * bar_n - n >= 0]
        r = place_fill(out, (rise, {"frames": n, "length_beats": float(bpb), "kind": "sweep"}), end,
                       -15.0 + rdb, None, rate=rate,
                       target_db=float(np.clip(AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB + rdb, 0, 12)),
                       fullband_max_db=FULLBAND_MAX_DB + min(0.0, rdb), expect=expect or None)
        riser_levels.append({"end_s": round(end / rate, 2), "gain_db": r.get("gain_db"),
                             "limit": r.get("limit"), "audible": r.get("audible"),
                             **({"override_db": rdb} if rdb else {})})
    rides = [overlap_ride(out, a, b, r, rate, ceiling_dbtp) for a, b, r in overlaps]
    # DJAI-068: songs arrive peak-normalised to -3 dBTP; the master is a true-peak
    # brickwall at the same ceiling (no make-up gain, no compression)
    from .levels import master_limit
    lim = master_limit(out, rate, ceiling_dbtp, verify=False)  # in place: long sets are large
    gain_db = 0.0
    master = out
    wav = out_dir / "mix.wav"
    save_wav(wav, master, rate)
    mp3 = out_dir / "mix.mp3"
    encode_mp3(wav, mp3)
    mp3_tp = true_peak_dbtp(mp3)
    worst = max(mp3_tp, true_peak_dbtp(wav))
    if worst > ceiling_dbtp:   # encoder/inter-sample overshoot: one small trim, re-encode
        extra = (worst - ceiling_dbtp) + 0.05
        gain_db -= extra
        out *= np.float32(10 ** (-extra / 20))
        master = out
        save_wav(wav, master, rate)
        encode_mp3(wav, mp3)
        mp3_tp = true_peak_dbtp(mp3)
    report = {
        "duration_s": len(master) / rate, "events": events,
        "master": {"uniform_gain_db": gain_db, "wav_true_peak_dbtp": true_peak_dbtp(wav),
                   "mp3_true_peak_dbtp": mp3_tp, "ceiling_dbtp": ceiling_dbtp,
                   "compression": False, "limiting": True, "limiter": lim,
                   "overlap_rides": rides, "risers": riser_levels},
        "tempo_per_global_bar": [round(float(t), 3) for t in tempo],
        "bar_bounds_s": [round(float(b) / rate, 5) for b in bounds],
        "ramps": p["ramps"],
        "vocal_overlap": vocal_overlap_spans(vocal_tracks, rate),
        "song_loudness_lufs": song_loudness(master, decks, p, bounds, rate),
    }
    write_json(out_dir / "mix_report.json", report)
    if len(master) < rate * 60 * 15:   # keep the diagnostic array only for short mixes
        full = np.zeros((len(vocal_tracks), len(master)), np.float32)
        for k, (o, vv) in enumerate(vocal_tracks):
            seg = vv[:max(0, len(master) - o)]
            full[k, o:o + len(seg)] = seg
        np.save(out_dir / "vocal_tracks.npy", full)
        full = np.zeros((len(deck_tracks), len(master)), np.float32)
        for k, (o, yy) in enumerate(deck_tracks):
            seg = yy[:max(0, len(master) - o)]
            full[k, o:o + len(seg)] = seg
        np.save(out_dir / "deck_tracks.npy", full)
        del full
    np.savez(out_dir / "deck_envelopes.npz",
             **{f"deck{i}_{k}": e[k] for i, e in enumerate(env) for k in ("low_db", "full_db")},
             starts=np.array([e["start_s"] for e in env]))
    return report


RIDE_ALLOW_DB = 1.0     # an overlap may sit at most this much above the solo song


RIDE_PEAK_HEADROOM_DB = 2.0   # leave at most this much for the brickwall in overlaps


def overlap_ride(out: np.ndarray, a: int, b: int, ref_a: int, rate: int,
                 ceiling_dbtp: float = -3.0) -> dict:
    """Constant-energy master fader ride over one handover (DJAI-068 "play smart").

    Two songs at -3 dBTP sum louder than either; a DJ rides the faders so the
    room level stays put. Short-term RMS (400 ms) of the summed overlap is held
    to the outgoing song's solo level (the 2 bars before the overlap) + 1 dB with a
    slow (1/4 s smoothed) gain, so the true-peak limiter only catches transients.
    Applied in place; returns what it did.
    """
    if b <= a or a - ref_a < rate // 2:
        return {"applied": False}
    ref = float(np.sqrt(np.mean(np.square(out[ref_a:a], dtype=np.float64)) + 1e-12))
    win, hop = int(0.4 * rate), int(0.1 * rate)
    seg = out[a:b]
    starts = np.arange(0, max(1, len(seg) - win + 1), hop)
    rms = np.array([np.sqrt(np.mean(np.square(seg[k:k + win], dtype=np.float64)) + 1e-12)
                    for k in starts])
    allow = ref * 10 ** (RIDE_ALLOW_DB / 20)
    g = np.minimum(1.0, allow / rms)
    # two beat-matched kicks sum: keep the overlap's peaks within a couple of dB
    # of the ceiling so the brickwall only shaves, never squashes
    pk = np.array([float(np.abs(seg[k:k + win]).max(initial=0.0)) for k in starts])
    pk_allow = 10 ** ((ceiling_dbtp + RIDE_PEAK_HEADROOM_DB) / 20)
    g = np.minimum(g, np.minimum(1.0, pk_allow / np.maximum(pk, 1e-9)))
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    g = minimum_filter1d(g, size=5, mode="nearest")
    g = uniform_filter1d(g, size=5, mode="nearest")
    g[0] = g[-1] = 1.0                            # start and end of the window at unity
    centres = starts + win // 2
    gf = np.interp(np.arange(len(seg)), np.concatenate(([0], centres, [len(seg) - 1])),
                   np.concatenate(([1.0], g, [1.0]))).astype(np.float32)
    seg *= gf[:, None]
    return {"applied": True, "start_s": round(a / rate, 2), "end_s": round(b / rate, 2),
            "max_cut_db": round(float(-20 * np.log10(gf.min())), 2)}


def song_loudness(master: np.ndarray, decks: list[Deck], p: dict, bounds: np.ndarray,
                  rate: int) -> dict:
    """Integrated loudness (BS.1770) of each song's solo part of the finished mix
    (between overlaps) -- the check that no song dominates another (DJAI-057)."""
    import pyloudnorm

    meter = pyloudnorm.Meter(rate)
    res = {}
    ov = p["overlap"]
    for i, d in enumerate(decks):
        g0 = p["starts"][i] + (ov if i > 0 else 0)
        g1 = p["starts"][i] + p["counts"][i] - (ov if i < len(decks) - 1 else 0)
        a, b = int(bounds[g0]), int(bounds[min(g1, len(bounds) - 1)])
        seg = master[a:b]
        res[d.name] = round(float(meter.integrated_loudness(seg)), 2) if len(seg) > rate * 3 else None
    vals = [v for v in res.values() if v is not None]
    res["spread_lu"] = round(max(vals) - min(vals), 2) if vals else None
    return res


def _active(v: np.ndarray, rate: int, floor_db: float = -40.0) -> float:
    if len(v) == 0:
        return 0.0
    win = int(0.05 * rate)
    m = v.mean(axis=1) if v.ndim == 2 else v
    n = len(m) // win
    if n == 0:
        return 0.0
    db = 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    return float(np.mean(db > floor_db))


def vocal_overlap_spans(spans: list[tuple[int, np.ndarray]], rate: int) -> dict:
    """Pairwise vocal overlap of adjacent decks, using only their shared span."""
    total, windows = 0.0, []
    for (oa, va), (ob, vb) in zip(spans, spans[1:]):
        a0, a1 = max(oa, ob), min(oa + len(va), ob + len(vb))
        if a1 <= a0:
            continue
        pad = int(2 * rate)                  # context so the activity reference is the deck's own
        ref_a = va[:]
        ref_b = vb[:]
        r = vocal_overlap([np.concatenate((np.zeros(0, np.float32), x)) for x in
                           (va[a0 - oa:a1 - oa], vb[a0 - ob:a1 - ob])], rate,
                          refs=[ref_a, ref_b])
        total += r["seconds"]
        windows += [round(a0 / rate + w, 2) for w in r["windows"]]
    return {"seconds": total, "windows": windows[:50],
            "method": "50 ms vocal-stem RMS > deck p95-15 dB and > -45 dBFS on two decks"}


def vocal_overlap(tracks: list[np.ndarray], rate: int, win_s: float = 0.05,
                  refs: list[np.ndarray] | None = None) -> dict:
    """Seconds where two or more decks' vocal stems are simultaneously active.

    Activity = 50 ms RMS above (track 95th percentile - 15 dB) and above -45 dBFS.
    Stem bleed and the threshold make this an estimate, not phonation truth.
    """
    win = int(win_s * rate)
    acts = []
    for k, t in enumerate(tracks):
        n = len(t) // win
        db = 10 * np.log10(np.mean(t[:n * win].reshape(n, win).astype(np.float64) ** 2, axis=1)
                           + 1e-12)
        src = refs[k] if refs is not None else t
        m = len(src) // win
        rdb = 10 * np.log10(np.mean(src[:m * win].reshape(m, win).astype(np.float64) ** 2, axis=1)
                            + 1e-12) if m else db
        ref = np.percentile(rdb[rdb > -90], 95) if np.any(rdb > -90) else -90
        acts.append((db > ref - 15) & (db > -45))
    n = min(len(a) for a in acts)
    both = np.sum(np.stack([a[:n] for a in acts]), axis=0) >= 2
    idx = np.nonzero(both)[0]
    return {"seconds": float(both.sum() * win_s),
            "windows": [round(float(i * win_s), 2) for i in idx[:50]],
            "method": "50 ms vocal-stem RMS > p95-15 dB and > -45 dBFS on two decks"}
