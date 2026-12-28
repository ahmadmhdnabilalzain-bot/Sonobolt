"""Intros v2, PR-2: render one intro edit and gate it with the QA validator (docs/products/INTROS-V2.md rules 7-9, section 9).

``render_edit`` takes the anchor plan (``intro_anchor.plan_anchor``), the mix and the four stems and returns the edit:
the N-bar drum loop (loudness 1.0 LU under the body, last beat muted, Transition Energy FX on top), spliced into
the song at ``B_groove``; the song after the splice is the source, sample for sample. ``intro_qa.validate`` decides:
a failing Hype edit falls back to Club, a failing Club edit to Clean, a failing Clean edit is refused with the failed
checks. ``build_song`` is the file-level path behind ``djai.lean intros build``: it reads the song and its stems, writes the
edit WAV plus the QA report into its own directory, and touches nothing it reads.

Starting values only; nothing here is measured on real songs and nothing has been listened to.
"""
from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, audio_io, fades, intro_anchor, intro_fx, intro_loop, intro_pick, intro_qa, intro_scratch, intro_tease
from .ears.common import to_mono

SOURCE_LEAD_S = 0.020                          # the QA gets this much of the source before the entry, to judge the entry window against it
LADDER = ("hype", "club", "clean")             # Transition Energy fallback order (plan section 9)
STEM_NAMES = ("drums", "vocals", "bass")       # plus "other" or "melody"
LOW_BANDWIDTH_HZ = 16000.0                     # [mine] a source with (almost) nothing above this is band-limited
LOW_BANDWIDTH_DB = -60.0                       # [mine] "almost nothing": energy above it this far under the total
PEAK_TRIM_MARGIN_DB = 0.05                     # [proposal] the trim lands this far under the limit
GRID_FIT_BARS = 8                              # bars from the anchor that give the target tempo (rule 7.1)
PICKUP_DUCK_DB = 6.0                           # [mine] DJAI-432: the intro (drums, bass, fill) sits this much lower under the song's vocal pickup
PICKUP_DUCK_RAMP_S = 0.015


def _plain(o):
    """JSON for the numpy values the report holds."""
    return o.tolist() if isinstance(o, np.ndarray) else o.item() if isinstance(o, np.generic) else str(o)


def bandwidth_warning(mix: np.ndarray, rate: int) -> str | None:
    """``low_bandwidth`` when the source holds under -60 dB of its energy above 16 kHz (a low-bitrate MP3 or an
    upsampled file). A warning, not a refusal: the QA checks compare the edit with the same source, so the edit is still
    built; a heuristic from the spectrum, not proof of the source's history."""
    from scipy.signal import welch
    f, p = welch(np.asarray(mix, np.float64).mean(axis=1), rate, nperseg=4096)
    hi = p[f >= LOW_BANDWIDTH_HZ].sum() / (p.sum() + 1e-30)
    return "low_bandwidth" if 10 * np.log10(hi + 1e-30) < LOW_BANDWIDTH_DB else None


def _stem_files(stems_dir: Path) -> dict[str, Path] | None:
    found = {n: sorted(stems_dir.glob(f"{n}.*")) for n in (*STEM_NAMES, "other", "melody")}
    other = found["other"] or found["melody"]
    if not all(found[n] for n in STEM_NAMES) or not other:
        return None
    return {**{n: found[n][0] for n in STEM_NAMES}, "other": other[0]}


def _load_stems(files: dict[str, Path], frames: int) -> dict[str, np.ndarray]:
    out = {}
    for n, p in files.items():
        x = audio_io.load(p)
        out[n] = x[:frames] if len(x) >= frames else np.concatenate((x, np.zeros((frames - len(x), 2), np.float32)))
    return out


def pickup_duck(n: int, rate: int, start: int, end: int, db: float = PICKUP_DUCK_DB) -> np.ndarray:
    """Gain curve (length ``n``): 1.0, lowered by ``db`` over ``[start, end)`` with ``PICKUP_DUCK_RAMP_S`` ramps in and out
    (DJAI-432: the intro's drums and bass go under the song's vocal pickup)."""
    gcurve = np.ones(n, np.float32)
    start, end = max(0, start), min(n, end)
    if end <= start:
        return gcurve
    lo = np.float32(10 ** (-db / 20))
    r = max(1, int(round(PICKUP_DUCK_RAMP_S * rate)))
    gcurve[start:end] = lo
    a = max(0, start - r)
    gcurve[a:start] = np.linspace(1.0, lo, start - a, endpoint=False, dtype=np.float32)
    b = min(n, end + r)
    gcurve[end:b] = np.linspace(lo, 1.0, b - end, endpoint=False, dtype=np.float32)
    return gcurve


def _assemble(y: np.ndarray, mix: np.ndarray, vocals: np.ndarray, rate: int, entry: int, g: int, plan: dict,
              snap: bool, bleed: np.ndarray | None = None) -> tuple[np.ndarray, float | None]:
    """The loop ``y`` (ends at ``entry``) spliced into the song, whose first groove attack is source sample ``g``; the
    vocal or mix pickup of the plan overlaid on the last bar, the loop ducked ``PICKUP_DUCK_DB`` under it; ``bleed`` (the
    riser's tail, ``intro_fx.last_bar_transition``) added from the entry on, over the bar line. Returns the audio and the
    pickup length (s)."""
    n = entry + len(mix) - g
    loop_buf = np.zeros((n, 2), np.float32)
    loop_buf[:entry] = y[:entry]
    pickup = plan.get("pickup_s")
    lead = fades.SPLICE_LEAD_MS
    if pickup:
        loop_buf *= pickup_duck(n, rate, entry - int(round((pickup[1] - pickup[0]) * rate)),
                                int(round(entry - lead * 1e-3 * rate)))[:, None]
    song = intro_loop.place(mix, n, g - entry)
    if snap:
        lead = intro_loop.snap_lead_ms(intro_loop.lowpass(song, rate), rate, entry / rate, lead)
    out = fades.splice_at(loop_buf, song, rate, entry / rate, lead_ms=lead)
    if bleed is not None and len(bleed):
        k = min(len(bleed), n - entry)
        out[entry:entry + k] += bleed[:k]
    if not pickup:
        return out, None
    p = pickup[1] - pickup[0]
    src = mix if plan["b_groove_bar"] == 0 else vocals          # the source mix, or only the vocal before B_groove
    cf = int(round(fades.SPLICE_MS * 1e-3 * rate))
    end = int(round(entry - lead * 1e-3 * rate))
    start = entry - int(round(p * rate))
    gi = fades.crossfade_gains(cf)[1].astype(np.float32)
    w = np.zeros(n, np.float32)
    w[start:end - cf] = 1.0
    w[start:start + cf] = gi                                    # fades in ...
    w[end - cf:end] = 1.0 - gi                                  # ... and hands over to the song's own fade-in
    return out + intro_loop.place(src, n, g - entry) * w[:, None], p


SONG_BEATS_FIT = 32                  # song beats whose kick attacks give the constant offset of the tracker's grid
SONG_SHIFT_MIN_N = 6                 # ... needs this many usable attacks
SONG_SHIFT_MAX_S = 0.060
SONG_SHIFT_TIGHT_S, SONG_SHIFT_SHARE = 0.015, 0.6      # [mine] this share of the offsets within 15 ms of their median


def song_beat_shift(mono: np.ndarray, rate: int, beats_src: np.ndarray) -> float | None:
    """Median of (kick attack - beat time) over the first ``SONG_BEATS_FIT`` of ``beats_src`` (source seconds) that have an
    attack within 60 ms (``intro_loop.attack_near``); None with fewer than ``SONG_SHIFT_MIN_N``. The tracker's beats sit a
    constant 10-40 ms off the kicks on some songs (14, 19: -31 .. -36 ms measured on the owner's renders); the median is
    the constant part, so one syncopated hit does not move it."""
    off = []
    for t in np.asarray(beats_src, float)[:SONG_BEATS_FIT]:
        a = intro_loop.attack_near(mono, rate, float(t))
        if a is not None and abs(a - t) <= SONG_SHIFT_MAX_S:
            off.append(a - t)
    if len(off) < SONG_SHIFT_MIN_N:
        return None
    med = float(np.median(off))
    if np.mean(np.abs(np.asarray(off) - med) <= SONG_SHIFT_TIGHT_S) < SONG_SHIFT_SHARE:
        return None                                  # the hits do not agree on one offset (syncopation): leave the grid alone
    return med


def _edit_beats(grid: np.ndarray, bg: int, att_g: float, entry: int, period: int, reps: int, rate: int,
                mix_mono: np.ndarray | None = None) -> np.ndarray:
    """The edit's beat lines: the intro's even beats from the loop start, then the song's beats. With ``mix_mono`` the song's
    beats are shifted by ``song_beat_shift`` so they sit on the song's kicks (the intro is already placed on attacks)."""
    intro = intro_loop.PREROLL_S + np.arange(reps * 16) * (period / 16 / rate)
    src = intro_loop.beats_from_downbeats(grid[bg:])
    shift = None if mix_mono is None else song_beat_shift(mix_mono, rate, src)
    song = entry / rate + (src - att_g) + (shift or 0.0)
    return np.concatenate([intro, song])


def _choose(mix, stems, rate, plan, sections, att_g, bar_s, base, first_attack, beat, stretched, family=None) -> dict:
    """The picker's decision with its four signals, the guardrails applied: no snare roll unless the loop's snare has a crest
    factor over 4.0 (else the HPF sweep), no bass drop-out on a stretched loop (the bass is not stretched). Also carries
    the ``hook`` (vocal span for the echo throw) and the ``snare`` slice, which the report leaves out."""
    sig = intro_pick.signals(mix, stems["vocals"], stems["bass"], stems["other"], rate, entry_s=att_g, bar_s=bar_s,
                             sections=sections, flags=[f for f in plan.get("flags", [])], family=family)
    p = intro_pick.pick(sig)
    p = {**p, "signals": sig, "effects": list(p["effects"]), "guardrails": []}
    snare = intro_fx.snare_slice(base, rate, beat, first_attack)
    if "snare_roll" in p["effects"] and (snare is None or snare[1] <= intro_fx.CREST_MIN):
        p["effects"] = [e for e in p["effects"] if e != "snare_roll"] + ["hp_sweep"]
        p["guardrails"].append(f"snare crest {None if snare is None else round(snare[1], 2)} <= {intro_fx.CREST_MIN:g}: "
                               "HPF sweep instead of the roll")
    if "bass_dropout" in p["effects"] and stretched:
        p["effects"].remove("bass_dropout")
        p["guardrails"].append("loop is stretched: no bass drop-out")
    sl = None
    if "scratch" in p["effects"]:
        src = stems["vocals"] if sig["scratch"]["source"] == "vocals" else stems["other"]
        sl = intro_scratch.cut_slice(src, rate, int(round(att_g * rate)), int(round(bar_s / 4 * rate)))
        if sl is None:
            p["effects"].remove("scratch")
            p["guardrails"].append("no transient to slice at B_first: no scratch")
    hook = None
    if sections and sections.get("chorus1_s") is not None:
        v0 = sections.get("verse_s") or 0.0
        h = intro_fx.find_hook(stems["vocals"], rate, int(round(bar_s / 4 * rate)),
                               (int(v0 * rate), int(sections["chorus1_s"] * rate)))
        hook = h
    return {**p, "hook": hook, "snare": None if snare is None else snare[0], "slice": sl}


def render_edit(mix: np.ndarray, stems: dict[str, np.ndarray], rate: int, plan: dict, **kw) -> dict:
    """``_render_edit`` below. A plan with ``bar_starts_s`` is first rendered on its measured bar starts; if that does not
    build (no loop window, a retime refusal, a QA failure at every level), the same plan is rendered on the evenly spaced
    grid it would have had without them, so the measured path never turns a song that builds that way into a refusal
    (DJAI-406). ``fallback`` names which grid the returned edit used."""
    out = _render_edit(mix, stems, rate, plan, **kw)
    if not plan.get("bar_starts_s"):
        return out
    if out["status"] == "ok":
        out["fallback"] = None
        return out
    even = {k: v for k, v in plan.items() if k not in ("bar_starts_s", "bar_starts_hit")}
    again = _render_edit(mix, stems, rate, even, **kw)
    if again["status"] == "ok":
        again["fallback"] = "even_grid"
        again["measured_reason"] = out.get("reason")
        return again
    out["fallback"] = "even_grid_also_refused"
    out["even_reason"] = again.get("reason")
    return out


def _render_edit(mix: np.ndarray, stems: dict[str, np.ndarray], rate: int, plan: dict, *, level: str = "club",
                family: str | None = None, bass_layer: bool | None = None, seed: int = 0,
                sections: dict | None = None, tease: str = "tease", key=None, keep_failed: bool = False) -> dict:
    """One edit for a ``plan_anchor`` result with ``status == "ok"`` and a loop. ``level``: the Transition Energy to try
    first; it falls back Hype -> Club -> Clean on a QA failure. ``bass_layer``: ``None`` = the family default.
    ``sections``: ``{"chorus1_s", "verse_s"}`` in source seconds (from the analysis record; None = unknown, the rules that
    need chorus 1 do not fire; the tease uses the same two numbers). ``tease``: ``tease`` (default) adds the melody tease of
    ``intro_tease`` and the bass layer to the last bars; ``drums`` keeps PR-2's intro. A tease that cannot be built
    (``out["tease"]["reason"]``) or that fails QA falls back to drums + the bass layer, then to PR-2's intro, before any
    refusal (``redrum_not_built``, a track that opens on its own riff, falls back to drums too). Where the picker chose the scratch, the tease yields its last-bar hit.
    ``key``: a ``setplan.estimate_key`` dict or a callable returning one (called only when the melody tease failed).
    ``keep_failed`` (DJAI-413: QA advises, it does not delete audio): when every attempt fails QA, return the attempt with the
    fewest failed checks as ``status == "ok_with_issues"`` (``qa.failed`` lists them) instead of ``refused``.
    ``status`` is ``ok`` (``audio``, ``edit``, ``qa``, ``layers`` set), ``ok_with_issues`` or ``refused`` with ``reason``."""
    if tease not in intro_tease.TEASES:
        raise ValueError(f"tease must be one of {intro_tease.TEASES}, not {tease!r}")
    out: dict = {"status": "refused", "reason": None, "flags": list(plan.get("flags", []))}
    drums, vocals, bass, other = (stems[k] for k in ("drums", "vocals", "bass", "other"))
    bg, n_bars = plan["b_groove_bar"], plan["n_bars"]
    measured = bool(plan.get("bar_starts_s"))             # drift / tempo change: the song's own measured bar starts
    if measured:
        grid, hit = intro_loop.grid_from_plan(plan)
    else:
        # the attacks that place the grid: the drum stem's, or the mix's kick region when the plan found the drum stem too sparse
        att_sig = intro_anchor.mix_low_band(mix, rate) if plan.get("attack_source") == "mix_low" else drums
        grid, hit = intro_loop.downbeat_grid(att_sig, rate, plan["b0_s"], plan["bar_s"], n_bars)
    target = float(np.polyfit(np.arange(GRID_FIT_BARS + 1), grid[bg:bg + GRID_FIT_BARS + 1], 1)[0])   # the entry's local bar
    # DJAI-443/444: whole-song drift and later tempo changes are notes only; they no longer widen the loop tie-break.
    # ``live`` follows the entry window only: its grid is not one straight line (``live_drift``) or a tempo change sits inside it.
    live = "live_drift" in out["flags"] or "tempo_change" in out["flags"]

    def _pick(d):
        return intro_loop.pick_loop(intro_loop.score_windows(d, vocals, other, rate, grid, hit, bg, n_bars, target, measured=measured),
                                    intro_loop.TIE_SHARE_LIVE if live else intro_loop.TIE_SHARE)

    pick = _pick(drums)
    out["attack_source"] = plan.get("attack_source", "drums")
    out["loop_source"] = "drums"
    if pick["status"] != "ok" and any(c["rejected"] == "dead_air" for c in pick["candidates"]):
        both = drums + bass                       # the drum stem alone is below the dead-air floor: drums + bass carry the loop
        again = _pick(both)
        if again["status"] == "ok":
            drums, pick, out["loop_source"] = both, again, "drums_bass"
    out["loop_candidates"] = pick["candidates"]
    if pick["status"] != "ok":
        out["reason"] = pick["reason"]
        return out
    win = pick["window"]
    out["loop_window"] = win.to_json()
    tease_on = tease == "tease"
    target = float(np.polyfit(np.arange(GRID_FIT_BARS + 1), grid[bg:bg + GRID_FIT_BARS + 1], 1)[0])
    ratio = (win.end_s - win.start_s) / intro_loop.BARS_PER_WINDOW / target
    vs_max = intro_loop.VARISPEED_DRUMS
    if tease_on and intro_loop.VARISPEED_BELOW <= abs(ratio - 1.0) < vs_max:
        # a resample of 1-3 % moves the pitch up to 51 cents: fine on drums, not under a melodic layer. The tease would not
        # follow it, so this edit is the drums intro (and says so)
        tease_on = False
        out["tease_off"] = f"loop tempo differs {abs(ratio - 1.0) * 100:.1f} % from the song: resampled, drums intro only"
    if tease_on and bass_layer is None and family in intro_tease.PLUCK_FAMILIES:
        bass_layer = True                                  # pop/reggaeton/afrobeats: bars 1-4 are drums + bass
    early = intro_loop.wants_bass(family, vocals, rate, win, bass_layer)
    snap = early and not tease_on                          # PR-2's whole-loop blend; with the tease the bass is its own layer
    out["bass_layer"] = early
    src = drums + intro_loop.BASS_BLEND * bass if snap else drums
    # the loop's own attacks, measured on the material the validator will hear at bar 1: the drums plus the bass that
    # plays with them there (the whole-loop blend of PR-2, or the tease's bass layer on bars 1-4 at 0.4, where the family
    # asked for bass), as the kick band sees both
    ref = drums + intro_loop.BASS_BLEND * bass if early else drums
    for edge in ("start_s", "end_s"):
        t = intro_loop.attack_near(to_mono(ref), rate, getattr(win, edge))
        setattr(win, edge, getattr(win, edge) if t is None else t)
    st = intro_loop.stretch_any(drums if snap else src, rate, win, target,
                                varispeed_below=vs_max if not tease_on else intro_loop.VARISPEED_BELOW,
                                bass=intro_loop.BASS_BLEND * bass if snap else None)
    out["stretch"] = {k: st[k] for k in ("tempo", "stretched", "engine")}
    if st["status"] != "ok":
        out["reason"] = st["reason"]
        return out
    reps = plan["intro"]["bars"] // intro_loop.BARS_PER_WINDOW
    rl = intro_loop.render_loop(st["src"], rate, st["start_s"], st["period_s"], reps, snap=snap)
    entry, period = rl["entry"], rl["period"]
    beat = period // 16
    att_g = intro_loop.attack_near(to_mono(mix), rate, float(grid[bg]))     # the song's first attack as the validator sees it
    att_g = float(grid[bg]) if att_g is None else att_g
    g = int(round(att_g * rate))
    body = mix[g:int(round(grid[min(bg + intro_loop.BODY_BARS, len(grid) - 1)] * rate))]
    bass_unit = None                                       # the bass stem looped like the drums, unit scale, no bar gains
    if tease_on:
        bst = intro_loop.stretch_any(bass, rate, win, target, varispeed_below=intro_loop.VARISPEED_BELOW,     # the drums' ratio
                                     part="bass")
        if bst["status"] != "ok":
            out["reason"] = bst["reason"]
            return out
        bass_unit = intro_loop.render_loop(bst["src"], rate, st["start_s"], st["period_s"], reps, snap=True)["loop"]
        gains = intro_tease.bass_gains(plan["intro"]["bars"], early)
        env = intro_tease.bass_envelope(entry, rl["preroll"], period, gains, rate)
        out["bass_blend"] = {"gains_per_bar": gains, "late_bars": intro_tease.BASS_LATE_BARS,
                             "note": "own layer in out['layers']['bass']; not pre-mixed into the drums"}
    both = rl["loop"] if bass_unit is None else rl["loop"] + bass_unit * env[:, None]
    lv = intro_loop.loop_level_gain(both[rl["preroll"]:], body, rate, float(np.abs(mix).max()))
    out["level"] = {k: v for k, v in lv.items() if k not in ("status", "reason")}
    if lv["status"] != "ok":
        out["reason"] = lv["reason"]
        return out
    gain = np.float32(10 ** (lv["gain_db"] / 20))
    base = rl["loop"] * gain
    if lv["limiter"]:                                      # the peak cap held the level under the target: a limiter takes the rest
        base, out["limiter_gr_db"] = intro_loop.limit_peak(base, float(np.abs(mix).max()), rate)
        out["limiter_gr_db"] = round(out["limiter_gr_db"], 2)
    if lv["limited"]:
        out["level_short_db"] = round(lv["wanted_db"] - lv["gain_db"], 2)          # the target is out of reach within the limiter's budget
    two_bars = mix[g:g + int(round(intro_qa.HANDOVER_BARS * plan["bar_s"] * rate))]
    base, out["handover_trim"] = intro_loop.match_entry_bands(base, rl["preroll"], two_bars, rate, lv["body_lufs"])
    loop_gap = max([b - a for a, b in intro_qa._silent_runs(base[rl["preroll"]:], rate)], default=0.0)
    pure = base                                            # PR-2's intro: the drums loop at its own loudness target
    bass_full = bass_early = bass_late = None
    if bass_unit is not None:
        lv0 = intro_loop.loop_level_gain(rl["loop"][rl["preroll"]:], body, rate, float(np.abs(mix).max()))
        pure = rl["loop"] * np.float32(10 ** (lv0["gain_db"] / 20)) if lv0["status"] == "ok" else base
        bass_full = bass_unit * gain                       # at the loop's own level: what ``bass_dropout`` takes
        split = rl["preroll"] + int(round((plan["intro"]["bars"] - intro_tease.BASS_LATE_BARS) * period / 4))
        part = np.arange(len(env)) < split                 # the two parts add up to the layer the gains describe
        bass_early = bass_full * np.where(part, env, 0.0)[:, None].astype(np.float32)
        bass_late = bass_full * np.where(part, 0.0, env)[:, None].astype(np.float32)
    bar_s = period / 4 / rate
    out["pick"] = chosen = _choose(mix, stems, rate, plan, sections, att_g, target, base, rl["preroll"], beat,
                                   st["stretched"], family)
    hook, snare, sl = chosen.pop("hook"), chosen.pop("snare"), chosen.pop("slice")
    out["attempts"] = []
    lead_src = int(SOURCE_LEAD_S * rate)
    peak_limit = max(intro_qa.true_peak(mix[g:], rate), intro_qa.PEAK_CEIL_DBTP)     # a hot source is not asked to be quieter
    tz = {"requested": tease, "status": "drums"}
    if tease_on:
        tz = intro_tease.plan_tease(stems, rate, grid, plan, {"pre": rl["preroll"], "period": period, "entry": entry,
                                                              "beat": beat}, family=family, sections=sections, key=key)
    best = None                                  # keep_failed: the attempt with the fewest failed checks
    tz_failed: list[str] = []                    # the gates the tease failed, for the drums-only fallback's reason
    # variants, in order: the tease with the bass layer; the bass layer alone; PR-2's intro (only after a tease request)
    variants = ([(tz, True)] if tz["status"] == "used" else []) + ([(None, True), (None, False)] if tease_on else
                                                                     [(None, False)])
    for use, with_bass in variants:
        drums_b = base if with_bass or not tease_on else pure
        for lvl in LADDER[LADDER.index(level):]:
            effects = intro_pick.effects_for(lvl, chosen, hook=hook is not None)
            tz_layer = None                      # the tease on this attempt: it yields its last-bar hit to the scratch
            if use is not None:
                tz_layer = use["layer"] + (0.0 if "scratch" in effects else use["last"])
            base_t = drums_b + (bass_early if with_bass and tease_on else 0.0) + (0.0 if tz_layer is None else tz_layer)
            dropout = "bass_dropout" in effects
            if with_bass and tease_on and not dropout:
                base_t = base_t + bass_late          # PR-3's own bass blend on the last bars
            bl = None
            if dropout:                              # #430's drop-out, driven by the bass layer
                bl = bass_full if tease_on else intro_loop.render_loop(bass, rate, st["start_s"], st["period_s"],
                                                                      reps)["loop"] * gain
            y, tail = intro_fx.last_bar_transition(          # DJAI-408/368: the one last-bar path (sweep, mute, layers, makeup)
                base_t, rate, entry, beat, effects, mix=mix, vocals=vocals, other=other, first=g, seed=seed,
                peak=float(np.abs(mix).max()), bass=bl, scratch_slice=sl, snare=snare, bpm=240.0 / bar_s,
                hook=None if hook is None else vocals[hook[0]:hook[1]],
                shape="drop" if plan.get("pickup_s") else "riser")     # DJAI-432: a vocal pickup gets the drum drop
            fl, makeup, bleed = tail["flags"], tail["makeup_db"], tail["bleed"]
            audio, p = _assemble(y, mix, vocals, rate, entry, g, plan, snap, bleed)
            tp = intro_qa.true_peak(audio[:entry], rate)
            if tp > peak_limit:                  # keep the intro's true peak at the source's (or -0.3 dBTP): one gain trim
                trim = np.float32(10 ** ((peak_limit - tp - PEAK_TRIM_MARGIN_DB) / 20))
                y, bleed = y * trim, bleed * trim
                audio, p = _assemble(y, mix, vocals, rate, entry, g, plan, snap, bleed)
                out["peak_trim_db"] = round(peak_limit - tp - PEAK_TRIM_MARGIN_DB, 2)
            # a pickup of the source mix is heard from its start, coherent with the song through the entry (the loop is
            # muted there), so the splice to judge is where it comes in; the hit after it carries the source's own edge
            hand = entry / rate - p if p and plan["b_groove_bar"] == 0 else entry / rate
            edit = intro_qa.Edit(audio, rate, 240.0 / bar_s, _edit_beats(grid, bg, att_g, entry, period, reps, rate, to_mono(mix)),
                                 entry / rate, rl["seams_s"] + [hand], mix[max(0, g - lead_src):], None,
                                 [] if p is None else [(entry / rate - p, entry / rate)],
                                 loop_gap_s=loop_gap, bed=base_t, source_lead_s=min(g, lead_src) / rate,
                                 tease=tz_layer, tease_vocal=None if use is None else use["vocal"],
                                 tease_low_exempt=False if use is None else use["low_exempt"],
                                 effects=[e for e in effects if not (e == "width_collapse" and "mono_loop" in fl)])
            qa = intro_qa.validate(edit)
            out["last_try"] = (audio, edit)                     # the review picture shows a refused edit too (DJAI-411)
            out["attempts"].append({"level": lvl, "effects": effects, "flags": fl, "passed": qa.passed, "shape": tail["shape"],
                                    "failed": qa.failed, "tease": use is not None, "bass_blend": with_bass and tease_on,
                                    "tease_yielded_to_scratch": use is not None and "scratch" in effects, "makeup_db": makeup})
            if keep_failed and (best is None or len(qa.failed) < len(best["qa"].failed)):
                best = {"audio": audio, "edit": edit, "qa": qa, "level_used": lvl,
                        "layers": {"drums": drums_b, "bass": (bass_early + bass_late) if with_bass and tease_on else None,
                                   "tease": tz_layer}}
            if qa.passed:
                out.update(status="ok", reason=None, audio=audio, edit=edit, qa=qa, level_used=lvl,
                           layers={"drums": drums_b, "bass": (bass_early + bass_late) if with_bass and tease_on else None,
                                   "tease": tz_layer})
                if "bass_blend" in out:
                    out["bass_blend"]["used"] = with_bass and tease_on
                out["tease"] = {k: v for k, v in (use or tz).items() if k not in ("layer", "last", "vocal")}
                if use is None and tz["status"] == "used":    # the tease was built but failed QA at every level
                    out["tease"] = {**out["tease"], "status": "drums_fallback",
                                    "reason": "tease_qa_failed: " + ", ".join(tz_failed)}
                elif use is None and tease_on:
                    out["tease"] = {**out["tease"], "status": "drums_fallback"}
                return out
        if use is not None:
            tz_failed = sorted({c for a in out["attempts"] if a["tease"] for c in a["failed"]})
    out["reason"] = "qa_failed: " + ", ".join(qa.failed)
    out["qa"] = qa
    if best is not None:
        out.update(status="ok_with_issues", reason="qa_failed: " + ", ".join(best["qa"].failed), **best)
        out["tease"] = {"requested": tease, "status": "drums_fallback", "reason": "qa_failed"}
    return out


render_edit.__wrapped__ = _render_edit            # inspect.signature(render_edit) reports the real parameters


def sections_from_record(rec: dict) -> dict | None:
    """``{"chorus1_s", "verse_s"}`` in seconds from an analysis record (``analyze.py``): the start of its first chorus
    occurrence and of the first vocal bar, through the record's bar times. None when the record has no chorus."""
    occ = (rec.get("chorus") or {}).get("occurrences") or []
    bars = rec.get("grid", {}).get("bars") or []
    if not occ or occ[0]["start_bar"] >= len(bars):
        return None
    cue = rec.get("first_vocal_bar")
    return {"chorus1_s": float(bars[occ[0]["start_bar"]]),
            "verse_s": float(bars[cue]) if cue is not None and cue < len(bars) else 0.0}


def _run_analysis(song: Path, work: Path, stems: dict[str, Path]) -> dict:
    """The existing analysis entry point (``analyze.analyze``: stems, ASR, chorus search; cached as ``work/analysis.json``)."""
    from .analyze import analyze         # deferred: it pulls the whole analysis stack
    return analyze(song, work, given_stems=stems)


def find_sections(song: Path, files: dict[str, Path], out_dir: Path, analysis: str | Path | None) -> tuple[dict | None, str | None]:
    """The chorus position for the picker: the ``--analysis`` file, else the song's cached record (``<stems dir>/analysis.json``
    or the one a former run cached in ``out_dir``), else a fresh ``analyze.analyze`` cached in ``out_dir``. Returns
    ``(sections, None)`` or ``(None, "no_sections: <why>")``: the report then says ``pick_degraded`` and the rules that need
    chorus 1 do not fire."""
    cached = out_dir / f"{song.stem}_analysis"
    for path in ([Path(analysis)] if analysis else [files["drums"].parent / "analysis.json", cached / "analysis.json"]):
        if path.exists():
            sec = sections_from_record(json.loads(path.read_text()))
            return (sec, None) if sec else (None, f"no_sections: {path.name} holds no chorus")
    if analysis:
        return None, f"no_sections: {analysis} not found"
    try:
        sec = sections_from_record(_run_analysis(song, cached, files))
    except Exception as exc:
        return None, f"no_sections: analysis failed ({type(exc).__name__}: {exc})"
    return (sec, None) if sec else (None, "no_sections: the analysis found no chorus")


def _key_of(stems: dict[str, np.ndarray], rate: int):
    """A callable for ``render_edit``: the existing key code (``setplan.estimate_key`` on the harmonic stems), run only
    when the melody tease failed; None when it cannot run (no librosa)."""
    def key():
        try:
            from .setplan import estimate_key
            return estimate_key({"other": stems["other"], "bass": stems["bass"]}, rate)
        except ImportError:
            return None
    return key


def build_song(song: str | Path, stems_dir: str | Path, out_dir: str | Path, *, level: str = "club",
               family: str | None = None, margin: float | None = None, bass_layer: bool | None = None,
               analysis: str | Path | None = None, tease: str = "tease") -> dict:
    """``song`` + its stems (``drums|vocals|bass|other.*`` in ``stems_dir``) -> ``<stem>_edit.wav`` and ``<stem>_qa.json``
    (plus ``<stem>_qa.png``) in ``out_dir``. Reads the song, writes only there. A refusal writes the JSON alone."""
    song, stems_dir, out_dir = Path(song), Path(stems_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rep: dict = {"song": song.name, "status": "refused", "reason": None,
                 "claims": "implemented; measured on this song by the QA validator only; listening accepted: none"}
    files = _stem_files(stems_dir)
    if files is None:
        rep["reason"] = "no_stems"
    else:
        try:
            _build(song, files, out_dir, rep, level, family, margin, bass_layer, analysis, tease)
        except Exception as exc:        # never a crash, never a silent edit: a refusal that says what failed
            rep.update(status="refused", reason=f"error: {type(exc).__name__}: {exc}")
    (out_dir / f"{song.stem}_qa.json").write_text(json.dumps(rep, indent=1, default=_plain))
    return rep


def _build(song: Path, files: dict[str, Path], out_dir: Path, rep: dict, level: str, family: str | None,
           margin: float | None, bass_layer: bool | None, analysis: str | Path | None, tease: str = "tease") -> None:
    from . import grid, intro_anchor, intro_fallback         # deferred: Beat This and the analysis modules are heavy
    mix = audio_io.load(song)
    warn = bandwidth_warning(mix, SAMPLE_RATE)
    rep["warnings"] = [warn] if warn else []
    stems = _load_stems(files, len(mix))
    try:
        beats, downbeats = grid.estimate_beats(str(song))
    except Exception as exc:          # no tracker output is not a reason for no intro: tier 4 needs no grid (DJAI-413)
        beats, downbeats = np.zeros(0), np.zeros(0)
        rep["warnings"].append(f"beat_tracker_failed: {type(exc).__name__}")
    seed = zlib.crc32(song.stem.encode())
    plan, sections, r = None, None, None
    try:
        plan = intro_anchor.plan_anchor(mix, stems["drums"], stems["vocals"], SAMPLE_RATE, downbeats, family=family,
                                        margin=margin, beats=beats)
        rep["plan"] = {k: v for k, v in plan.items() if k != "qualifying"}
        if plan["status"] == "ok":
            sections, why = find_sections(song, files, out_dir, analysis)
            if why:
                rep["pick_degraded"] = why
            r = render_edit(mix, stems, SAMPLE_RATE, plan, level=level, family=family, bass_layer=bass_layer, seed=seed,
                            sections=sections, tease=tease, key=_key_of(stems, SAMPLE_RATE), keep_failed=True)
            rep.update({k: v for k, v in r.items() if k not in ("audio", "edit", "qa", "layers", "last_try")})
    except Exception as exc:          # tier 1 failed hard: the fallback chain still builds an intro (DJAI-413)
        r = {"status": "refused", "reason": f"error: {type(exc).__name__}: {exc}"}
    if plan is not None and plan["status"] != "ok":
        r = {"status": "refused", "reason": plan["reason"]}
    tier1_try = r.get("last_try") if r is not None else None      # the review picture of a refused tier-1 attempt (DJAI-411)
    if r["status"] == "refused":
        tier1 = r["reason"]
        r = intro_fallback.build(mix, stems, SAMPLE_RATE, plan=plan, downbeats=downbeats, beats=beats, tier1=tier1,
                                 family=family, sections=sections, seed=seed, render=render_edit)
        rep.update({k: v for k, v in r.items() if k not in ("audio", "edit", "qa", "layers", "status", "reason", "last_try")})
    else:
        r.update(tier=1, tier_name=intro_fallback.TIER_NAMES[1], tier_reasons={})
        rep.update(tier=1, tier_name=intro_fallback.TIER_NAMES[1], tier_reasons={})
    if "qa" in r:
        rep["qa"] = r["qa"].to_json()
        rep["qa"]["tier"] = r.get("tier")
    if r["status"] == "refused":
        rep["reason"] = r["reason"]
        if tier1_try is not None:             # no tier built an edit, but the owner listens to the refused try too (DJAI-411)
            _write_review(song, out_dir, rep, tier1_try[1], tier1_try[0], status="refused", reason=r["reason"])
        return
    try:                                      # the PNG is a diagnostic, not a gate: its failure never refuses the edit
        rep["qa"]["png"] = intro_qa.diagnostic_png(r["edit"], r["qa"], out_dir, song.stem)
    except Exception as exc:
        rep["qa"]["png"] = None
        rep["warnings"].append(f"png_unavailable: {type(exc).__name__}")
    audio_io.save_wav(out_dir / f"{song.stem}_edit.wav", r["audio"], SAMPLE_RATE)      # last: nothing after it can refuse
    rep["status"] = r["status"]
    rep["reason"] = None if r["status"] == "ok" else r["reason"]
    _write_review(song, out_dir, rep, r["edit"], r["audio"], status=r["status"], reason=rep["reason"])


SWEEP_BARS = ("hp_sweep", "width_collapse")        # the effects ``intro_fx.shape_loop`` spreads over the last 2 bars


def fx_timeline(edit) -> list[dict]:
    """The last-bar effects of ``edit`` for the review picture's effect lane: ``[{name, start_s, end_s, approx}]``.
    APPROXIMATE: ``last_bar_transition`` does not return per-effect times, so they are derived from ``Edit.effects``, the
    switch and the bar length (sweeps: the last 2 bars; the muted last beat; every other effect: the last bar)."""
    if not edit.effects or not edit.bpm:
        return []
    bar, beat = 240.0 / edit.bpm, 60.0 / edit.bpm
    e = float(edit.entry_s)
    out = [{"name": str(n), "start_s": max(0.0, e - (2 * bar if n in SWEEP_BARS else bar)), "end_s": e, "approx": True}
           for n in edit.effects]
    out.append({"name": "last-beat mute", "start_s": max(0.0, e - beat), "end_s": e, "approx": True})
    return out


def _save_review_data(rv: dict, path: Path) -> None:
    """The review numbers beside the picture, so ``intro_verdict`` judges the real measurements and not a re-estimate."""
    import json

    def plain(v):
        if isinstance(v, dict):
            return {str(k): plain(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [plain(x) for x in v]
        if hasattr(v, "item") and getattr(v, "ndim", 1) == 0:
            return v.item()
        if hasattr(v, "tolist"):
            return v.tolist()
        return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)
    path.write_text(json.dumps(plain(rv), indent=1))


def _write_review(song: Path, out_dir: Path, rep: dict, edit, audio, *, status: str, reason: str | None) -> None:
    """The review picture and page of every edit that was built, whatever its status (DJAI-411, 419-422); never a gate.
    A refused try gets ``<stem>_refused_try.wav``, never ``<stem>_edit.wav``."""
    from . import intro_review, intro_review_page     # deferred: matplotlib is heavy
    try:
        title = f"{song.stem}: ok" if status == "ok" else f"{song.stem}: {status.upper().replace('_', ' ')} {reason or ''}".strip()
        rv = intro_review.render_edit_review(edit, {**rep, "fx_timeline": fx_timeline(edit)}, out_dir / f"{song.stem}_review.png", title=title)
        rep["review_png"] = rv["png"]
        _save_review_data(rv, out_dir / f"{song.stem}_review_data.json")   # the numbers the code verdict reads (DJAI-434)
        wav = out_dir / f"{song.stem}_edit.wav"
        if status == "refused":
            wav = out_dir / f"{song.stem}_refused_try.wav"
            audio_io.save_wav(wav, audio, SAMPLE_RATE)
        intro_review_page.write_review_page(rv, rv["png"], wav, out_dir / f"{song.stem}_review.html", title=song.stem,
                                            status=status, tier=rep.get("tier_name") or rep.get("level_used"))
    except Exception as exc:
        rep["review_png"] = None
        rep.setdefault("warnings", []).append(f"review_png_unavailable: {type(exc).__name__}")


def format_build(rep: dict) -> str:
    warn = f"  WARNING {', '.join(rep['warnings'])}" if rep.get("warnings") else ""
    if rep["status"] not in ("ok", "ok_with_issues"):
        return f"{rep['song']}: REFUSED {rep['reason']}" + warn
    tier = f"tier {rep.get('tier')} {rep.get('tier_name')}"
    w = rep.get("loop_window") or {}
    where = f", loop bars {w['bar']}-{w['bar'] + 4} (total {w['total']})" if rep.get("tier") in (1, 2) and w else ""
    tz = rep.get("tease") or {}
    tease = f", tease {tz.get('status')}" + (f" ({tz.get('mode')})" if tz.get("status") == "used" else
                                              f" ({tz.get('reason')})" if tz.get("reason") else "") if tz else ""
    qa = "QA passed" if rep["status"] == "ok" else f"QA ISSUES {', '.join(rep['qa']['failed'])}"
    return (f"{rep['song']}: edit written, {tier}, level {rep.get('level_used')}{where}{tease}, {qa}; "
            f"{rep['qa']['png'] or 'no PNG'}{warn}")
