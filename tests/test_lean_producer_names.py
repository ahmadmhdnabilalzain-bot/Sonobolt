"""A synthesized sound never carries the name of an instrument: the owner was told that no stand-in would."""
from __future__ import annotations

import re

from djai.lean.producer import score, sound_registry

# instruments we have no recording of, and two we have (qanun, sitar) whose names belong to the recordings alone
CLAIMS = {"oud", "ney", "nay", "kawala", "buzuq", "buzuk", "bouzouki", "saz", "mizmar", "zurna", "arghul", "riq", "daff", "bendir",
          "mirwas", "rababa", "rebab", "duduk", "santur", "santoor", "koto", "shamisen", "guzheng", "shehnai", "qanun", "kanun", "sitar"}


def made() -> dict:
    return {n: s for n, s in sound_registry.sounds().items() if "own synth" in s.licence}


def test_no_made_sound_has_the_id_of_an_instrument():
    assert len(made()) > 100
    wrong = [n for n in made() if CLAIMS & set(re.split(r"[._\d]+", n))]
    assert not wrong, wrong


def test_a_description_names_an_instrument_only_as_a_direction_or_as_the_recording():
    for name, sound in made().items():
        words = re.sub(r"in the direction of an? (?:japanese )?\w+|\b[a-z]+\.[a-z_]*(?:%s)\w*" % "|".join(CLAIMS), "",
                       sound.words.lower())
        assert not CLAIMS & set(re.findall(r"[a-z]+", words)), (name, sound.words)


def test_an_old_name_is_refused_with_the_new_one_and_no_alias():
    every = sound_registry.sounds()
    for old, (instrument, recorded, new) in score.RENAMED.items():
        assert old not in every and new in every and (recorded is None or recorded in every), old
        kind = every[new].kind
        play = {"notes": [[1, 1, 4, "A3"]], "bars": 1} if kind == "notes" else {"pattern": "x...x...x...x..."}
        plan = {"bpm": 120, "bars": 16, "key": "A minor", "sections": [{"name": "d", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
                "tracks": [{"name": "t", "sound": old, "play": [play | {"from": 1, "to": 5}]}]}
        said = [line for line in score.check(plan) if old in line]
        missing = f"there is no recording of {instrument}"
        assert said and new in said[0] and (recorded in said[0] if recorded else missing in said[0]), (old, said)
