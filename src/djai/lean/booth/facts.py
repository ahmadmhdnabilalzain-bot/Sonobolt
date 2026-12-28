"""Plain facts of the instrument that the DJ is told and that are read from the engine itself, so that the manual cannot
say one thing while the booth does another: what each scratch is made of, what each effect setting means, what each
numbered rhythm and each transition-sound variant is, and the booth's small rules.

``tests/test_lean_booth_facts.py`` holds the hand-written sentences here against the engine's behaviour."""
from __future__ import annotations

from .. import fx as transition_sounds
from .. import scratch as S
from . import fx_delay, fx_slice, turntable

# setting -> what the number is; "kind.setting" where one effect means something else by it
SETTINGS = {
    "amount": "how much of the effect, 0 none to 1 full",
    "mix": "0 dry to 1 the effect only",
    "colour.width.amount": "width: 0 mono, 0.5 as it is, 1 twice as wide",
    "every": "beats of one step or sweep",
    "colour.flanger.every": "beats of one sweep", "colour.phaser.every": "beats of one sweep",
    "colour.autopan.every": "beats of one sweep", "mod.flanger.every": "beats of one sweep",
    "mod.chorus.every": "beats of one sweep", "mod.barber.every": "beats of one sweep",
    "slice.chop.every": "beats of one of the 16 steps of the pattern",
    "time": "beats from a sound to its repeat",
    "to_time": "beats between repeats at the end of the span",
    "feedback": "share of each repeat fed round again, 0 one repeat to 0.95 a long tail",
    "mod.flanger.feedback": "share of the delayed sound fed round again, negative turned over; sharpens the sweep",
    "level": "dB of the repeats", "filter.noise.level": "dB of the noise added",
    "macro.build.level": "dB of the riser", "macro.merge.level": "dB of the riser",
    "low_hz": "Hz; what is below it is cut from the effect", "high_hz": "Hz; what is above it is cut from the effect",
    "delay.rising.low_hz": "Hz where the climbing low cut starts",
    "drive": "how hard it is driven, 0 to 1", "semitones": "semitones up (+) or down (-)",
    "delay.pitch.semitones": "semitones each repeat moves from the one before",
    "pattern": "number of the written rhythm, listed below", "fall": "dB each echo is softer than the one before",
    "pitch.rollout.fall": "dB each bounce is softer than the one before",
    "tap1": "beats after the sound, 0 none (pattern 0 only)", "tap2": "beats after the sound, 0 none (pattern 0 only)",
    "tap3": "beats after the sound, 0 none (pattern 0 only)", "tap4": "beats after the sound, 0 none (pattern 0 only)",
    "band": "0 all of the sound, 1 lows (under 250 Hz), 2 middle, 3 highs (over 2500 Hz); the rest goes by clean",
    "rate_hz": "sample rate in Hz, lower is rougher", "bits": "bits per sample, fewer is rougher",
    "wow": "slow pitch waver once a bar, 0 to 1", "flutter": "fast waver, 9 times a second, 0 to 1",
    "hiss": "dB of added hiss, -60 none to speak of", "tape": "share of soft tape saturation, 0 to 1",
    "hz": "Hz where it sits", "mod.ring.hz": "Hz of the tone the sound is multiplied by",
    "q": "narrowness, 0.5 wide to 12 a whistle", "vowel": "0 'ah' to 1 'oo'", "gain": "dB of the bump",
    "to_hz": "Hz the low cut has climbed to at the drop", "drop": "beats of silence at the end of the span",
    "impact": "dB of the hit at the end", "tail": "beats the hit rings",
    "step": "beats between jumps of the sweep, 0 smooth", "freeze": "0.5 or more holds the sweep still",
    "up": "1 the sweep rises, 0 it falls",
    "over": "share of the span the record takes to stand still",
    "curve": "shape of the slowing: 1 even, higher loses speed sooner",
    "size": "beats of the slice", "reverb.size": "scale of the room, 1 as decay says",
    "pitch.rollout.size": "beats of the slice that bounces away",
    "grow": "beats each gap grows longer than the one before", "to_size": "beats of the slice at the end of the span",
    "open": "share of each step the sound is on", "soft": "milliseconds of each edge",
    "grain": "beats of one grain", "repeats": "times each grain is played",
    "decay": "seconds until the room is 60 dB down", "predelay": "milliseconds before the room answers",
    "reverb.level": "dB of the room next to the sound",
}


def meaning(kind: str, name: str) -> str:
    """What the number of one setting of one effect is."""
    return SETTINGS.get(f"{kind}.{name}") or SETTINGS.get(f"{kind.split('.')[0]}.{name}") or SETTINGS[name]


def _rows(pairs) -> str:
    return "\n".join(f"- {a}: {b}" for a, b in pairs)


def effect_settings(effects: dict) -> str:
    """Each setting once where it means the same everywhere, else with the kinds it means that for."""
    said: dict[tuple[str, str], list[str]] = {}
    for kind, e in sorted(effects.items()):
        for name in e.params:
            if not (SETTINGS.keys() & {name, f"{kind}.{name}", f"{kind.split('.')[0]}.{name}"}):
                continue                  # an effect with no meaning yet is still listed by name; the facts' test fails it
            said.setdefault((name, meaning(kind, name)), []).append(kind)
    named = [name for name, _ in said]
    rows = [(name if named.count(name) == 1 else f"{name} ({', '.join(kinds)})", what)
            for (name, what), kinds in sorted(said.items())]
    return "WHAT THE SETTINGS ARE\n" + _rows(rows)


def rhythms() -> str:
    chops = [(n + 1, p) for n, p in enumerate(fx_slice.PATTERNS)]
    taps = [(n + 1, ", ".join(f"{b:.3g}" for b in t)) for n, t in enumerate(fx_delay.TAPS)]
    return ("slice.chop patterns, 16 steps each, x sounds and . is silent:\n" + _rows(chops)
            + "\ndelay.taps patterns, the beats after the sound at which its echoes come:\n" + _rows(taps))


WAVES = {"tri": "triangle"}


def _character(p) -> str:
    bright = "dark" if p.bright < 0.35 else "bright" if p.bright >= 0.65 else "middle"
    made = p.params
    if p.family == "roll":
        what = "hits"
    elif "noise" in made:
        what = f"noise and a {WAVES.get(made['tone']['wave'], made['tone']['wave'])} note"
    elif made.get("tone") or "wave" in made:
        what = f"a {WAVES.get(made['wave'], made['wave'])} note"
    elif "ratios" in made or p.family == "reverse_swell" and "root" in made:
        what = "a chord of octaves and fifths with noise"
    else:
        what = "noise"
    return f"{bright}, {what}" + (", swinging from side to side" if made.get("pan_cycles") else "")


def variants(kinds: tuple[str, ...]) -> str:
    rows = []
    for kind in kinds:
        family = [p for p in transition_sounds.PRESETS if p.family == kind]
        rows.append((kind, "; ".join(f"{i} {_character(p)}" for i, p in enumerate(family))))
    return ('The "effects" take "variant", a whole number, 0 when left out (past the last it starts again):\n' + _rows(rows))


def rules(meant: tuple[str, ...]) -> str:
    return f"""SMALL RULES OF THE BOOTH
- An "fx" or "colour" item on a play lies inside that play's own mix bars. To bend or catch what rings after a play has
  ended, put the effect on "master" or on a shot.
- A tail (echo, reverb) is heard only up to the mix's "bars".
- "stops" makes no silence: it declares one that your plays make.
- "meant" may be: {", ".join(meant)}. Its "to" bar is not included.
- "time": 2 or 0.5 changes the record's speed with it, so it stays inside the speed limit (0.84 to 1.16) or needs "wide".
- A reverb send ("moves": "reverb") comes back 6 dB down, so it is quieter than the send says.
- "master" also takes "fx". Its order: colour, fx, compressor, low/mid/high, hp/lp, echo, reverb, level.
- "eq_hz", when left out, is [150, 2500].
- A scratch's "level" is dB on the record as its song plays: 0 as it is."""


def scratch_figure(name: str) -> str:
    """One cycle of a technique in words read from its strokes and fader: beats from the cycle's start."""
    t = S.TECHNIQUES[name]
    moves = []
    for s in t.strokes:
        beats = f"{s.steps / 4:.3g}"
        if s.speed is None:
            moves.append(f"back to where it started {beats}")
        elif not s.speed:
            moves.append(f"held still {beats}")
        else:
            way = "forward" if s.speed > 0 else "back"
            how = {"hand": "by hand", "motor": "let go and caught", "release": "let go and not caught",
                   "fall": "slowing to a stop"}[s.shape]
            moves.append(f"{way} {beats} at {abs(s.speed):.2g}x {how}")
    if t.open == ((0, t.steps),):
        fader = "fader open all the way"
    else:
        fader = "fader open " + ", ".join(f"{a / 4:.3g}-{b / 4:.3g}" for a, b in t.open)
    if t.silent_turns:
        fader += ", shut at every turn"
    return f"record {', '.join(moves)}; {fader}; {t.sounds} sound{'s' * (t.sounds > 1)} a cycle of {t.steps / 4:g} beats"


def pattern_beats(name: str, most: int = 16) -> list[float]:
    """The values of "beats" the booth plays a technique's name with."""
    own = S.TECHNIQUES[name].steps / 4
    out = {own}
    for beats in range(2, most + 1):      # 1 is the release alone, told apart
        try:
            S.phrase(name, beats)
        except ValueError:
            continue
        out.add(float(beats))
    return sorted(out)


def _parts(parts) -> str:
    said = []
    for p in parts:
        cycle = S.TECHNIQUES[p.technique].steps * p.scale / 4
        said.append(f"{p.technique} x{p.repeats}" + (f" in triplets (cycle {cycle:.3g} beats)" if p.scale != 1 else ""))
    return " then ".join(said)


def scratches() -> str:
    """Every scratch the turntable plays by name: the names are in his hands, so he is told what each one does."""
    rows = []
    for name in S.TECHNIQUES:
        beats = ", ".join(f"{b:g}" for b in pattern_beats(name)[:5])
        own = f"{S.TECHNIQUES[name].steps / 4:g}"
        rows.append((f"{name} ({own})", f'{scratch_figure(name)}. "beats": {beats}'))
    length = lambda parts: sum(S.TECHNIQUES[p.technique].steps * p.scale * p.repeats for p in parts) / 4  # noqa: E731
    phrases = [(f"{name} ({length(p):g})", f"{_parts(p)}; fixed length") for name, p in S.PHRASES.items()]
    return ('SCRATCHES BY NAME, written as "spec": {"pattern": name, "beats": n}\n'
            "With \"beats\" equal to its own cycle a technique plays once. With more, it fills all but the last beat and the "
            "last beat is a release: \"beats\": 4 is 3 beats of the technique, then release. \"beats\": 1 on a longer or "
            "shorter cycle is the release alone.\n"
            f"\"human\" 0 to 1 varies a hand: a written move ends up to {turntable.HUMAN_MS:g} ms early and goes up to "
            f"{turntable.HUMAN_LENGTH:.0%} further or shorter; left out it is 0, but {turntable.CHAIN_HUMAN:g} for a chain.\n"
            "\"lead_ms\" (hand-written moves): a push that begins as the fader opens starts that much early, so its "
            "attack is heard on time, and its written places move with it; 0 plays them as written.\n"
            "Techniques (in brackets the beats of one cycle, counted inside it below; 1x is the record's own speed):\n" + _rows(rows)
            + "\nPhrases (in brackets their beats):\n" + _rows(phrases)
            + "\nThe same figure under other names in the pool: \"transform\" is transformer, a one-click flare is flare_1, "
            "a forward let go to run is release.")


def manual(effects: dict, kinds: tuple[str, ...], meant: tuple[str, ...]) -> str:
    """What is added to the score's manual; the score gives its own lists."""
    return "\n\n".join((effect_settings(effects), rhythms(), variants(kinds), rules(meant)))
