"""What a remix owes for the sounds in it (DJAI-683): the credit lines of the CC-BY recordings a score really plays.

A made sound ("own synth") and a CC0 or public-domain recording owe nothing. A CC-BY recording owes its maker, its source, its
licence and a word on what was changed, all taken from the pack's own manifest. The song's own parts and chops are the
customer's matter and are not listed here.

A sound whose files cannot be told is not passed over: ``credits`` raises, so that no remix goes out with a name left off.
"""
from __future__ import annotations

import sys

from . import packs, sound_registry, sounds_hits, sounds_instruments, sounds_keys, sounds_kits, sounds_latin, sounds_racks

LICENCE_PAGE = {"CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/", "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/"}
CHANGED = "chosen from the set, tuned and pitch-shifted, trimmed, levelled, looped, filtered and mixed"
FEEL = ("Drum timing, accents and lines: the Groove MIDI Dataset by Google Magenta. Source: https://magenta.tensorflow.org/datasets/groove. "
        f"Licence: {LICENCE_PAGE['CC-BY-4.0']}. Changed: cut into bars, reduced to numbers, laid onto new patterns.")


def sources(name: str) -> list[tuple[packs.Pack, packs.File]] | None:
    """The recordings behind a sound: [] for a made one or a chop of the song, None when nothing is known of it."""
    if name.startswith("chop."):
        return []
    sound = sound_registry.sounds().get(name)
    if sound is None:
        return None
    if sound.licence == "own synth":
        return []
    if name.startswith("rack."):                        # what its layers are made of
        layers = [sources(layer.sound) for layer in sounds_racks.RACKS[name.removeprefix("rack.")].layers]
        return None if None in layers else list({(pack.name, file.name): (pack, file) for found in layers for pack, file in found}.values())
    wanted = _files(name, sound)
    if wanted is None:
        return None
    every = packs.packs()
    return [(every[pack], every[pack].files[file]) for pack, file in wanted]


def _files(name: str, sound) -> list[tuple[str, str]] | None:
    """``[(pack, file)]`` of a sound that has recordings. A sound module that is not named here is asked itself: its
    ``files_of(name)`` gives the same list, or None."""
    every = packs.packs()
    folder = lambda pack, part: [(pack, file) for file in every[pack].files if file.startswith(part + "/")]
    if instrument := next((i for i in sounds_instruments.INSTRUMENTS if i.name == name), None):
        return [f for voice in instrument.voices for pack, part, _, _ in voice for f in folder(pack, part)]
    if entry := sounds_hits.table().get(name):
        return sounds_hits.files_of(entry)
    if name.startswith("kit."):
        style, piece = name.removeprefix("kit.").rsplit("_", 1)
        return [f for spec in sounds_kits._recordings(style)[piece] for f in sounds_kits._files(spec)]
    if name == "latin.tres":                            # made from the recorded steel guitar
        return _files("guitar.steel", sound_registry.sounds()["guitar.steel"])
    brass = {"latin.brass_fall": ("fall", "trumpet_sus", "trombone_sus"), "latin.brass_swell": ("trumpet_sus", "trombone_sus")}
    if name in brass:
        return [(sounds_latin.BRASS_PACK, file) for part in brass[name] for layers in sounds_latin._notes_of(part).values()
                for files in layers.values() for file in files]
    if name.startswith("latin."):
        recorded = "latin.timbale_high" if name == "latin.timbale_rim" else name
        if recorded not in sounds_latin.RECORDED:
            return None
        return folder(*sounds_latin.RECORDED[recorded][:2])
    make = getattr(sound.make, "func", sound.make)
    asked = getattr(sys.modules.get(make.__module__), "files_of", None)
    if asked and (found := asked(name)) is not None:
        return found
    if keys := next((k for k in sounds_keys.KEYS if k.name == name), None):
        return [(keys.pack, file) for file in every[keys.pack].files]
    return None


def needed(score: dict) -> list[tuple[str, str]]:
    """``[(pack, file)]`` a score plays: every recording of the sounds it names, and the tremolo of those it asks for one."""
    out = {(pack.name, file.name) for name in used(score) for pack, file in sources(name) or []}
    asked = {t.get("sound") for t in score.get("tracks") or [] if t.get("play") and (t.get("values") or {}).get("tremolo_from")}
    for inst in sounds_instruments.INSTRUMENTS:
        if inst.tremolo and inst.name in asked:
            pack, part = inst.tremolo
            out |= {(pack, file) for file in packs.packs()[pack].files if file.startswith(part + "/")}
    return sorted(out)


def fetch_needed(score: dict) -> int:
    """Where recordings are fetched as they are needed (``packs.on_demand``), those of this score; else nothing."""
    return packs.fetch(only=needed(score)) if packs.on_demand() else 0


def used(score: dict) -> list[str]:
    """The sounds that play somewhere in the score."""
    return sorted({t["sound"] for t in score.get("tracks") or [] if t.get("sound") and t.get("play")})


def _played_feel(score: dict) -> bool:
    """Whether a track carries the groove maker's mark: its lines or its timing come from the Groove MIDI Dataset."""
    return any("Groove MIDI Dataset" in str([t.get("why"), *(p.get("why") for p in t.get("play") or [])])
               for t in score.get("tracks") or [])


def credits(score: dict) -> list[str]:
    """One line for each maker the score owes; [] when it owes nobody."""
    owed: dict[tuple[str, str, str], set[str]] = {}
    for name in used(score):
        found = sources(name)
        if found is None:
            raise ValueError(f"no licence is known for the sound {name!r}: the remix cannot be credited")
        for pack, file in found:
            if file.license in LICENCE_PAGE:
                owed.setdefault((file.credit, file.license, pack.page), set()).add(name)
    lines = [f"{credit}. Source: {page}. Licence: {LICENCE_PAGE[licence]}. Changed: {CHANGED}. Used for: {', '.join(sorted(names))}."
             for (credit, licence, page), names in sorted(owed.items())]
    return lines + ([FEEL] if _played_feel(score) else [])


def text(lines: list[str]) -> str:
    """The lines as the file that goes out with a remix."""
    if not lines:
        return "No sound in this remix needs a credit (made here, CC0 or public domain).\n"
    return "Publish these credits with the remix:\n" + "".join(f"- {line}\n" for line in lines)
