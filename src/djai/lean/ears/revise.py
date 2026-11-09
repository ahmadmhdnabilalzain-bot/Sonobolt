"""Revise hook: turn findings into engine parameter changes for an automatic retry.

Contract for the coordinator's loop (render -> critique -> revise -> render):

1. ``critique(out_dir)`` -> report (``critique.json``); stop when
   ``report["verdict"] == "pass"`` (no finding >= 0.5 and score >= 8).
2. ``plan(report)`` -> ordered list of *actions*, at most one per (target,
   param), highest severity first. Each action names the engine parameter
   (``REVISE_MAP``), the target (deck / seam / join) and a numeric change.
3. Apply, re-render, re-critique. Keep the new render only if the score rose;
   otherwise revert that action and mark it tried. Give up after
   ``MAX_ROUNDS`` rounds and ship the best render with its critique.

Actions are ranked by effective severity (severity x confidence) and taken
only from findings at least ``APPLY_MIN_CONFIDENCE`` reliable (a noisy measure
-- kick-band accent, subtraction-estimated fill SNR on non-repeating music,
the learned ear -- is reported, not acted on); at most
``MAX_ACTIONS_PER_ROUND`` per round so the effect of each change stays
attributable.
"""
from __future__ import annotations

MAX_ROUNDS = 3
MAX_ACTIONS_PER_ROUND = 3
APPLY_MIN_SEVERITY = 0.3          # on severity x confidence
APPLY_MIN_CONFIDENCE = 0.5

# finding code -> (engine parameter, how to change it, where it lives)
REVISE_MAP: dict[str, dict] = {
    "flam": {"param": "incoming deck offset (ms) / grid phase", "change": "shift incoming by -lag ms; "
             "if > 1/8 beat re-run grid snap (grid.py)", "where": "mix.render warp start / grid.py"},
    "tempo_step": {"param": "mix.plan(ramp)", "change": "longer ramp (16 -> 24 bars)", "where": "mix.plan"},
    "song_tempo_change": {"param": "(info)", "change": "none: the song's own recorded tempo", "where": "-"},
    "tempo_change_in_overlap": {"param": "deck.info['tempo_hold_bar']", "change": "hold meet tempo from chorus start",
                                "where": "cli.build_deck / mix.plan"},
    "beat_slip": {"param": "song grid", "change": "re-grid (alt beats / upgrade.py), or avoid that span",
                  "where": "grid.py / upgrade.py"},
    "entry_off_the_one": {"param": "djedit join source frame / cue bar", "change": "move cut by -offset ms; "
                          "if ~1 beat, shift cue one beat", "where": "djedit.build_edit_deck"},
    "beat_jump_at_cut": {"param": "djedit join source frame", "change": "re-snap both block edges to downbeats",
                         "where": "djedit.build_edit_deck"},
    "downbeat_displaced": {"param": "bar phase (grid.downbeat) / cue bar", "change": "shift bar phase by the "
                           "displaced beats", "where": "downbeat.py / grid.py"},
    "first_word_late": {"param": "djedit block start bar", "change": "+1 bar (start block one bar later)",
                        "where": "djedit / structure.json section start"},
    "pickup_cut": {"param": "djedit pickup carry", "change": "carry pickup (<= 1 bar) or cut a bar earlier",
                   "where": "djedit"},
    "chopped_word": {"param": "djedit join / vocal tail", "change": "move cut to the word gap, or carry tail <= 1/2 beat",
                     "where": "djedit"},
    "outgoing_word_cut_for_pickup": {"param": "exit bar / pickup fade", "change": "fade outgoing vocal a beat earlier "
                                     "at a word gap, or exit after the line", "where": "mix.render pickup collision"},
    "click_at_join": {"param": "djedit.XFADE_S", "change": "8 -> 15 ms crossfade at that join", "where": "djedit"},
    "click": {"param": "crossfade at nearest edit/fade/fx edge", "change": "add 5-10 ms fade", "where": "mix/fx/djedit"},
    "double_bass": {"param": "mix.BASS_KNOB_MIN_DB / swap bars", "change": "-12 -> -15 dB, cross over bars 5-6 "
                    "only, outgoing low gone by bar 7", "where": "mix.render"},
    "double_vocal": {"param": "outgoing vocal release (vrel)", "change": "fade outgoing vocal before incoming "
                     "pickup; or cue incoming a bar later", "where": "mix.render"},
    "key_clash": {"param": "mix.plan(overlap) / incoming OTHER level / order", "change": "overlap 8 -> 4 bars, "
                  "drums-only intro bed, or reorder (setplan)", "where": "mix.plan / intro_audio / setplan"},
    "lowmid_mud": {"param": "outgoing low-mid cut", "change": "bell 300 Hz -4 dB on outgoing during overlap "
                   "(daw.engineer R6)", "where": "mix.render / daw.engineer.lowmid_cut"},
    "seam_level_step": {"param": "incoming deck.trim_db", "change": "trim += -step (+-6 dB); if verse is the "
                        "cause, enter on the chorus copy", "where": "cli.render_songs trims / djedit"},
    "overlap_bulge": {"param": "intro fader boost", "change": "lower boost_db by the excess", "where": "mix.render"},
    "overlap_dip": {"param": "intro fader boost", "change": "raise boost_db", "where": "mix.render"},
    "incoming_buried": {"param": "intro fader boost (<= 9 dB)", "change": "raise to ~ -6 dB under outgoing",
                        "where": "mix.render"},
    "join_energy_drop": {"param": "djedit section choice", "change": "different block order / louder section",
                         "where": "djedit / structure"},
    "song_loudness": {"param": "deck.trim_db", "change": "trim += -deviation", "where": "cli.render_songs / levels"},
    "true_peak_over": {"param": "gainride.SAFETY_DB", "change": "widen the margin by the "
                       "overshoot (the ride, not a whole-file trim, brings a peak down)", "where": "gainride.stream_gain_ride"},
    "true_peak_over_mp3": {"param": "master gain", "change": "lower by the overshoot", "where": "mix.render"},
    "limiter_squash": {"param": "pre-limiter level (all trims / loudness target)", "change": "lower by GR - 1.5 dB",
                       "where": "cli.render_songs / levels.song_peak_trims"},
    "low_plr": {"param": "pre-limiter level", "change": "lower trims", "where": "cli.render_songs"},
    "dead_air": {"param": "deck spans / overlap", "change": "close the gap", "where": "mix.plan"},
    "level_hole": {"param": "block / fade at that time", "change": "inspect the edit", "where": "djedit"},
    "energy_drop": {"param": "set order", "change": "move calmer song later / swap neighbours",
                    "where": "setplan (energy-jump rule)"},
    "bridge_tempo_off": {"param": "bridge beat frames", "change": "(info) the kit left the plan's grid: a render bug",
                         "where": "bridge._beat_frames / mix bridge placement"},
    "bridge_balance": {"param": "bridge.RIFF_DB", "change": "(info) move the riff toward the plan", "where": "bridge.py"},
    "bridge_drop_level": {"param": "bridge.TOWARD_INCOMING", "change": "(info) level the bridge nearer the next song",
                          "where": "bridge.level_bridge"},
    "fx_inaudible": {"param": "fill / riser level_db", "change": "+(5 - SNR) dB, max +12", "where": "fills.place_fill / fx.sweep_for"},
    "fx_barely_audible": {"param": "fill / riser level_db", "change": "+(5 - SNR) dB", "where": "fills / fx"},
    "fx_dominant": {"param": "fill / riser level_db", "change": "-(excess) dB", "where": "fills / fx"},
    "fx_tail_spill": {"param": "fx end / tail fade", "change": "fade tail to zero before the downbeat",
                      "where": "fx / mix echo_out"},
    "intro_vocal_bleed": {"param": "intro donor bar / OTHER level", "change": "next-best donor (lower vocal_rel_db)",
                          "where": "intro_audio.make_intro"},
    "intro_loop_click": {"param": "loop seam crossfade", "change": "5 ms crossfade at the loop point",
                         "where": "intro_audio"},
    "intro_loop_seam": {"param": "intro donor bar", "change": "pick a more repetitive donor", "where": "intro_audio"},
    "intro_level_mismatch": {"param": "intro bed gain", "change": "move toward +2 dB below the song",
                             "where": "intro_audio / djedit"},
    "enters_mid_section": {"param": "cue bar / djedit block src_start_bar", "change": "start the block at "
                           "the section's first line (fix.src_bar), carrying its pickup", "where": "cli cue / djedit"},
    "chorus_copy_incomplete": {"param": "djedit chorus copy src bars", "change": "copy the chorus from its "
                               "first line to its last line's end (fix.src_bars)", "where": "djedit"},
    "incoming_vocal_in_overlap": {"param": "mix.plan(overlap) / incoming cue", "change": "overlap <= incoming "
                                  "intro length", "where": "mix.plan"},
    "outgoing_into_next_section": {"param": "exit bar", "change": "exit at the section end", "where": "mix exit"},
    "overlap_over_chorus": {"param": "mix.plan(overlap) / exit bar", "change": "start the overlap after the "
                            "outgoing chorus, or halve it", "where": "mix.plan"},
    "learned_ce_drop": {"param": "(advisory)", "change": "use the other findings of that seam", "where": "-"},
    "learned_pq_drop": {"param": "(advisory)", "change": "use the other findings of that seam", "where": "-"},
}


def _target(f: dict) -> str:
    w = f.get("where") or {}
    fx = f.get("fix") or {}
    for k in ("seam", "join_index"):
        if k in w:
            return f"{w.get('deck', '')}:{k}={w[k]}"
    return str(w.get("deck") or fx.get("deck") or "mix")


def _conf(f: dict) -> float:
    c = f.get("confidence")
    return 1.0 if c is None else float(c)


def plan(report: dict, min_severity: float = APPLY_MIN_SEVERITY,
         max_actions: int = MAX_ACTIONS_PER_ROUND, tried: set | None = None,
         min_confidence: float = APPLY_MIN_CONFIDENCE) -> list[dict]:
    """Ordered, de-duplicated parameter changes for the next render (by severity x
    confidence; findings below ``min_confidence`` are not acted on)."""
    tried = tried or set()
    seen, acts = set(), []
    for f in sorted(report.get("findings", []), key=lambda f: -f["severity"] * _conf(f)):
        if (f["severity"] * _conf(f) < min_severity or _conf(f) < min_confidence
                or f["code"].startswith("learned_") or not (f.get("fix") or {}).get("action")):
            continue
        fix = f.get("fix") or {}
        key = (fix.get("action"), fix.get("deck") or _target(f))
        if key in seen or key in tried:
            continue
        seen.add(key)
        m = REVISE_MAP.get(f["code"], {})
        acts.append({"code": f["code"], "severity": f["severity"], "confidence": _conf(f),
                     "effective_severity": round(f["severity"] * _conf(f), 3), "time_s": f.get("time_s"),
                     "target": _target(f), "action": fix.get("action"), "fix": fix,
                     "engine_param": m.get("param"), "change": m.get("change"), "module": m.get("where")})
        if len(acts) >= max_actions:
            break
    return acts
