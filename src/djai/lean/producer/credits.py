"""What a remix owes for the sounds in it (DJAI-683): the credit lines of the CC-BY recordings a score really plays.

Every sound has a licence recorded. A made sound ("own synth") and a CC0 or public-domain recording owe nothing. A CC-BY recording owes its maker, its source, its
licence and a word on what was changed, all taken from the pack's own manifest. The song's own parts and chops are the
customer's matter and are not listed here.

A sound whose files cannot be told is not passed over: ``credits`` raises, so that no remix goes out with a name left off.
"""
from __future__ import annotations

from . import packs, sound_registry, sounds_afro, sounds_hits, sounds_instruments, sounds_keys, sounds_kits, sounds_latin, sounds_racks

LICENCE_PAGE = {"CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/", "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/"}
CHANGED = "chosen from the set, tuned and pitch-shifted, trimmed, levelled, looped, filtered and mixed"


def sources(name: str) -> list[tuple[packs.Pack, packs.File]] | None:
    """The recordings behind a sound: [] for a made one or a chop of the song, None when nothing is known of it."""
    if name.startswith("chop."):
        return []
    sound = sound_registry.sounds().get(name)
    if sound is None or not sound.licence:
        return None
    if sound.licence == "own synth":
        return []
    wanted = _files(name)
    if wanted is None:
        return None
    every = packs.packs()
    return [(every[pack], every[pack].files[file]) for pack, file in wanted]


def _files(name: str) -> list[tuple[str, str]] | None:
    """``(pack, file)`` of a recorded sound, asked of the family that made it; None when no family knows the name."""
    if instrument := next((i for i in sounds_instruments.INSTRUMENTS if i.name == name), None):
        every = packs.packs()
        return [(pack, file) for voice in instrument.voices for pack, part, _, _ in voice
                for file in every[pack].files if file.startswith(part + "/")]
    if entry := sounds_hits.table().get(name):
        return sounds_hits.files_of(entry)
    family, _, rest = name.partition(".")
    if family == "keys":
        return sounds_keys.files_of(name)
    if family == "kit":
        style, _, piece = rest.rpartition("_")
        return [f for spec in sounds_kits._recordings(style)[piece] for f in sounds_kits._files(spec)]
    if family == "djembe":
        return sounds_afro.files_of(name)
    if family == "latin":
        return _latin(name)
    if family == "rack" and rest in sounds_racks.RACKS:
        layers = [sources(layer.sound) for layer in sounds_racks.RACKS[rest].layers]
        return None if None in layers else sorted({(pack.name, file.name) for found in layers for pack, file in found})
    return None


def _latin(name: str) -> list[tuple[str, str]] | None:
    if name == "latin.tres":                        # made from the recorded steel guitar
        return _files("guitar.steel")
    brass = {"latin.brass_fall": ("fall", "trumpet_sus", "trombone_sus"), "latin.brass_swell": ("trumpet_sus", "trombone_sus")}
    if name in brass:
        return [(sounds_latin.BRASS_PACK, file) for part in brass[name] for layers in sounds_latin._notes_of(part).values()
                for files in layers.values() for file in files]
    name = "latin.timbale_high" if name == "latin.timbale_rim" else name        # the rim shot is that drum and a made stroke
    if name not in sounds_latin.RECORDED:
        return None
    return [(sounds_latin.RECORDED[name][0], file) for files in sounds_latin.files_of(name).values() for file in files]


def used(score: dict) -> list[str]:
    """The sounds that play somewhere in the score."""
    return sorted({t["sound"] for t in score.get("tracks") or [] if t.get("sound") and t.get("play")})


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
    return [f"{credit}. Source: {page}. Licence: {LICENCE_PAGE[licence]}. Changed: {CHANGED}. Used for: {', '.join(sorted(names))}."
            for (credit, licence, page), names in sorted(owed.items())]


def text(lines: list[str]) -> str:
    """The lines as the file that goes out with a remix."""
    if not lines:
        return "No sound in this remix needs a credit (made here, CC0 or public domain).\n"
    return "Publish these credits with the remix:\n" + "".join(f"- {line}\n" for line in lines)
