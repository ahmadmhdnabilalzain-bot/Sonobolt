"""Which drums a song gets (DJAI-683): two customers must not get the same ones.

    python -m djai.lean.producer.drum_sets BOOTH_FOLDER [--style house] [--seed N]

``choose(style, card(material), seed=0)`` gives a set: the kit (clap, hat, open hat), the percussion sound, how busy and how
unlike the usual the groove is, the numbers the groove and the fills are drawn with, and the swing of the hats. What the song
gives decides where it can: a bright mix takes the warm kit and a dull one the crisp kit, a dense drum part a sparser groove,
a swung drummer swung hats. Where it does not, a number made from the song itself does (tempo, length, key, tuning, chords),
so that the same song always gets the same drums and two songs rarely do. The kick is ``kick_choice``'s, tuned to the song's
key. **Nobody has heard whether a set suits its song.**

The sets of each style are below, ``kits(style)``; the style's own builder may change them. Every sound in them strikes on
time, holds in mono and, a clap, has a clap's loudness (the drum machine's tests). Limits: brightness and density are read
from the song's parts by two coarse measures, and the thresholds were set on six songs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from . import styles

BRIGHT, DULL = 3.0, 1.0             # % of the energy of the song's parts summed that lies over 4 kHz: from there up, down
DENSE, SPARSE = 2.5, 1.6            # onsets of the drum part a beat: from there up, from there down
SWUNG_MS = 5.0                              # the song's second and fourth sixteenth this late or more is swing

# style -> its kits: the style's own, a crisp one, a warm one (amapiano a soft rim besides, asked by its builder); clap,
# hat, open hat, and the percussion that came with it. A style whose shaker is its signature has one to a kit (_SHAKERS).
_KITS = {
    "house": (("909", "kit.house_clap", "kit.house_hat", "kit.house_openhat", "kit.house_perc"),
              ("crisp", "clap.snap", "hat.tight", "hat.open", "perc.clave"),
              ("warm", "clap.house", "hat.soft", "kit.house_openhat", "perc.conga_high")),
    "afro_house": (("wood", "clap.tight", "kit.afro_hat", "hat.open", "kit.afro_perc"),
                   ("rim", "snare.rim", "hat.closed", "hat.open", "perc.woodblock"),
                   ("hands", "clap.afro", "hat.soft", "kit.afro_openhat", "perc.conga_low")),
    "amapiano": (("piano", "kit.amapiano_clap", "kit.amapiano_hat", "kit.amapiano_openhat", "kit.amapiano_perc"),
                 ("snap", "clap.snap", "hat.tight", "hat.open", "perc.woodblock"),
                 ("rim", "snare.rim", "hat.soft", "kit.amapiano_openhat", "perc.bongo"),
                 ("soft", "snare.soft", "hat.soft", "hat.open", "perc.bongo")),
    "club": (("club", "kit.club_clap", "kit.club_hat", "kit.club_openhat", "kit.club_perc"),
             ("tight", "clap.tight", "hat.closed", "hat.open", "perc.jingles"),
             ("deep", "clap.club", "hat.soft", "kit.club_openhat", "perc.frame_doum")),
    "future_rave": (("big", "clap.big", "hat.closed", "hat.open", "perc.tom_high"),
                    ("tight", "clap.tight", "hat.tight", "hat.open", "perc.woodblock"),
                    ("club", "kit.club_clap", "kit.club_hat", "kit.club_openhat", "perc.tom_mid")),
    "reggaeton": (("dembow", "kit.reggaeton_clap", "kit.reggaeton_hat", "kit.reggaeton_openhat", "kit.reggaeton_perc"),
                  ("classic", "clap.tight", "hat.tight", "hat.open", "perc.bongo"),
                  ("warm", "clap.snap", "hat.soft", "kit.reggaeton_openhat", "perc.conga_slap")),
}


_SHAKERS = {"amapiano": ("kit.amapiano_shaker", "shaker.bright", "shaker.soft", "shaker.soft")}     # kit for kit


# a style whose backbeat is a clap and a snare together, and no hats in the draft: the released future rave drops' drums
# stand at about -22 dB from 500 Hz to 4 kHz against the whole, which the two reach alone, each at LAYER_DB
_LAYERS = {"future_rave": ("snare.tight", "snare.big", "snare.tight")}                                           # kit for kit
LAYER_DB = -2.5


@dataclass(frozen=True)
class Card:
    """What of a song steers its drums."""
    bpm: float
    bars: int
    key: str
    cents: int
    chords: tuple[str, ...]
    swing_ms: float = 0.0               # how late its own drums (or bass) play the second and fourth sixteenth
    top: float | None = None            # % of the mix's energy over 4 kHz; None: not read
    density: float | None = None


def kits(style: str) -> list[dict]:
    """``[{"name", "sounds": {"clap", "hat", "openhat", "perc"[, "shaker"]}}]``: the style's own first, then a crisp and a
    warm one."""
    shakers, layers = _SHAKERS.get(style), _LAYERS.get(style)
    return [{"name": name, "sounds": {"clap": clap, "hat": hat, "openhat": openhat, "perc": perc,
                                      **({"shaker": shakers[i]} if shakers else {}), **({"layer": layers[i]} if layers else {})}}
            for i, (name, clap, hat, openhat, perc) in enumerate(_KITS[style])]


def swing_most(style: str) -> float:
    return float(styles.style(style).swing["most"])


def number(card: Card) -> int:
    """A number made from the song itself: the same song, the same number, whatever is asked of it."""
    told = [round(card.bpm, 1), card.bars, card.key, card.cents, list(card.chords)]
    return int.from_bytes(hashlib.sha256(json.dumps(told).encode()).digest()[:6], "big")


def pick(options: list, card: Card, what: str, seed: int = 0):
    """One of ``options`` for ``what`` (any name of the thing picked), by the song's number: a style's own draft picks its
    pattern rows with this, so that they too are the same for the same song."""
    told = f"{number(card)}:{what}:{seed}".encode()
    return options[int.from_bytes(hashlib.sha256(told).digest()[:6], "big") % len(options)]


def choose(style: str, card: Card, seed: int = 0, without: Sequence[str] = ()) -> dict:
    """``{"kit", "sounds", "busy", "different", "groove_seed", "fill_seed", "swing", "why"}``; another ``seed``, another set.
    ``without``: claps that may not be taken (one whose tips the mix cannot hold): the next kit's stands in, the rest stays."""
    mine, options, why = int.from_bytes(hashlib.sha256(f"{number(card)}:{seed}".encode()).digest()[:6], "big"), kits(style), []
    if card.top is not None and card.top >= BRIGHT:
        kit = options[2]
        why.append("a bright mix: the warm kit")
    elif card.top is not None and card.top <= DULL:
        kit = options[1]
        why.append("a dull mix: the crisp kit")
    else:
        kit = options[mine % len(options)]
        why.append("kit by the song's number")
    busy = 0.5
    if card.density is not None and card.density >= DENSE:
        busy = 0.35
        why.append("a dense drum part: a sparser groove")
    elif card.density is not None and card.density <= SPARSE:
        busy = 0.65
        why.append("a sparse drum part: a busier groove")
    percussion = [k["sounds"]["perc"] for k in options]
    swing = 0.0
    if card.swing_ms >= SWUNG_MS:
        swing = round(min(card.swing_ms / (60000.0 / card.bpm / 4), swing_most(style)), 2)
        why.append(f"its drums swing {card.swing_ms:.0f} ms: so do the hats and percussion")
    claps = [k["sounds"]["clap"] for k in options]
    clap = next((c for c in claps[options.index(kit):] + claps[: options.index(kit)] if c not in without), None)
    if clap is None:
        raise ValueError(f"every clap of {style} is ruled out: {', '.join(claps)}")
    return {"kit": kit["name"], "sounds": {**kit["sounds"], "clap": clap, "perc": percussion[(mine >> 8) % len(percussion)]}, "busy": busy,
            "different": (0.2, 0.3, 0.45)[(mine >> 4) % 3], "groove_seed": mine % 9973, "fill_seed": (mine >> 12) % 9973,
            "swing": swing, "why": "; ".join(why)}


def _listen(material) -> tuple[float | None, float | None]:
    """``(% of the parts' summed energy over 4 kHz, onsets of the drum part a beat)``; None where there is no audio."""
    try:
        bars = material.bars + 1
        parts = {p: np.asarray(material.take(p, 1, bars, material.bpm), np.float64).mean(axis=1) for p in material.parts}
        mix = sum(x[: min(map(len, parts.values()))] for x in parts.values())
    except Exception:  # noqa: BLE001 - a stand-in, or parts that cannot be read: the number decides instead
        return None, None
    size = 4096
    frames = mix[: len(mix) // size * size].reshape(-1, size) * np.hanning(size)
    power = (np.abs(np.fft.rfft(frames, axis=1)) ** 2).sum(axis=0)
    top = float(100 * power[np.fft.rfftfreq(size, 1 / material.rate) >= 4000].sum() / power.sum()) if power.sum() > 0 else None
    drums = parts.get("drums")
    if drums is None or not np.any(drums):
        return top, None
    hop = material.rate // 100
    level = 10 * np.log10(np.square(drums[: len(drums) // hop * hop]).reshape(-1, hop).mean(axis=1) + 1e-10)
    rise = np.maximum(np.diff(level), 0.0)
    loud = level[1:] > level.max() - 35
    onsets = (rise > 6.0) & loud & (rise >= np.concatenate(([0.0], rise[:-1]))) & (rise > np.concatenate((rise[1:], [0.0])))
    return top, float(onsets.sum() / (material.bars * 4))


def card(material) -> Card:
    swing = (getattr(material, "beat_line", None) or {}).get("swing") or {}
    late = [swing[name] for name in ("e", "a") if name in swing]
    top, density = _listen(material)
    return Card(float(material.bpm), int(material.bars), str(material.key), int(getattr(material, "cents", 0)),
                tuple(name for _, name in material.chords), float(np.mean(late)) if late else 0.0, top, density)


def main(argv: list[str]) -> int:
    from . import material      # deferred: slow

    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.drum_sets", description=__doc__.splitlines()[0])
    ap.add_argument("folder")
    ap.add_argument("--style", choices=styles.names())
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--without", default="", help="claps not to take, comma between")
    args = ap.parse_args(argv)
    got = card(material.load(args.folder))
    sys.stdout.write(f"{got.bpm:g} BPM, {got.key}, swing {got.swing_ms:+.0f} ms, over 4 kHz {got.top or 0:.1f} %, "
                     f"{got.density or 0:.1f} onsets a beat\n")
    for style in [args.style] if args.style else styles.names():
        s = choose(style, got, args.seed, [x for x in args.without.split(",") if x])
        sys.stdout.write(f"{style:12} {s['kit']:7} clap {s['sounds']['clap']:20} hat {s['sounds']['hat']:18} percussion "
                         f"{s['sounds']['perc']:18} groove {s['groove_seed']:5} busy {s['busy']:g} fills {s['fill_seed']:5}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
