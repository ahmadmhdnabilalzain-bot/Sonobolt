"""What a remix owes for the sounds in it (DJAI-683): the credit lines of the CC-BY recordings a score really plays.

A made sound ("own synth") and a CC0 or public-domain recording owe nothing. A CC-BY recording owes its maker, its source, its
licence and a word on what was changed, all taken from the pack's own manifest. The song's own parts and chops are the
customer's matter and are not listed here.

A sound whose files cannot be told is not passed over: ``credits`` raises, so that no remix goes out with a name left off.
"""
from __future__ import annotations

from . import packs, sound_registry, sounds_hits, sounds_instruments, sounds_kits

LICENCE_PAGE = {"CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/", "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/"}
CHANGED = "chosen from the set, tuned and pitch-shifted, trimmed, levelled, looped, filtered and mixed"


def sources(name: str) -> list[tuple[packs.Pack, packs.File]] | None:
    """The recordings behind a sound: [] for a made one or a chop of the song, None when nothing is known of it."""
    if name.startswith("chop."):
        return []
    sound = sound_registry.sounds().get(name)
    if sound is None:
        return None
    if sound.licence == "own synth":
        return []
    instrument = next((i for i in sounds_instruments.INSTRUMENTS if i.name == name), None)
    every = packs.packs()
    if instrument:
        wanted = [(pack, file) for voice in instrument.voices for pack, part, _, _ in voice
                  for file in every[pack].files if file.startswith(part + "/")]
    elif name.startswith("kit."):
        wanted = sounds_kits.files(name)
    elif entry := sounds_hits.table().get(name):
        wanted = sounds_hits.files_of(entry)
    else:
        return None
    return [(every[pack], every[pack].files[file]) for pack, file in wanted]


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
