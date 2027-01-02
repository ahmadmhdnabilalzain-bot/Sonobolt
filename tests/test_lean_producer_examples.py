"""The example scores (DJAI-685): each can be played, and each keeps the rules of its own style."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.producer import examples, score, sound_registry, style_rules, styles

ROLE_OF = {"kick": "kick", "snare": "snare", "clap": "snare", "hat": "hats", "ride": "hats", "perc": "percussion", "shaker": "percussion",
           "bass": "bass", "pad": "chords", "stab": "chords", "chords": "chords", "keys": "chords", "lead": "lead", "pluck": "lead",
           "string": "lead", "mallet": "lead", "zither": "lead", "synth": "lead"}
PITCHED = {"bass", "chords", "lead"}
RULED = {*styles.DRUMS, "bass", "chords", "lead"}      # the roles a style's arrangements say something about
BASS_RANGES = {"bass.sub": (24, 55), "bass.house": (28, 60), "bass.log": (28, 60), "bass.festival": (28, 52), "bass.808": (24, 55), "bass.reese": (28, 55)}   # as registered


def family(sound: str) -> str:
    return sound.split(".")[0]


def role(track: dict) -> str:
    if "role" in track:
        return track["role"]
    if "part" in track:
        return "voice" if track["part"] == "voice" else "song"
    return ROLE_OF[family(track["sound"])]


@pytest.fixture(params=examples.names())
def made(request, monkeypatch):
    """An example, with a stand-in for every sound it names."""
    the = examples.example(request.param)
    stubs = {}
    for track in the["tracks"]:
        name = track.get("sound", "chop.")
        if not name.startswith("chop."):
            kind = "notes" if ROLE_OF[family(name)] in PITCHED else "drum"
            low, high = BASS_RANGES[name] if family(name) == "bass" else (0, 127)
            stubs[name] = sound_registry.Sound(name, kind, ROLE_OF[family(name)], "stand-in", lambda e, r, v: np.zeros((1, 2), np.float32), "own synth",
                                               low, high)
    monkeypatch.setattr(sound_registry, "sounds", lambda: stubs)
    return request.param, the


def spans(play: dict) -> tuple[float, float]:
    """Where a play sounds, in remix bars."""
    if "take" in play:
        a, b = play["take"]
        return play["at"], play["at"] + (b - a) * play.get("stretch", 1)
    return play["from"], play["to"]


def sounding(the: dict, section: dict) -> set[str]:
    """The roles that sound somewhere in a section."""
    out = set()
    for track in the["tracks"]:
        for play in track["play"]:
            a, b = spans(play)
            if a < section["to"] and b > section["from"] and _hits(play, max(a, section["from"]), min(b, section["to"])):
                out.add(role(track))
    return out


def _hits(play: dict, a: float, b: float) -> bool:
    if "pattern" in play:
        bars = play["pattern"].split("|")
        return any(set(bars[int(bar - play["from"]) % len(bars)]) - {"."} for bar in range(int(a), int(-(-b // 1))))
    return True


def chord_tones(name: str) -> set[int]:
    root = int(score.midi(name[0] + (name[1] if name[1:2] in ("#", "b") else "") + "0")) % 12
    rest = name[2 if name[1:2] in ("#", "b") else 1:]
    third = {"5": None, "sus4": 5, "sus2": 2}.get(rest, 3 if rest.startswith("m") and not rest.startswith("maj") else 4)
    tones = {0, 7} | ({third} if third is not None else set()) | ({11 if "maj" in rest else 10} if "7" in rest or "9" in rest else set())
    return {(root + t) % 12 for t in tones | ({2} if "9" in rest else set())}


def test_there_is_an_example():
    assert set(examples.names()) == {"club", "house", "afro_house", "amapiano", "reggaeton", "future_rave"}
    for name in examples.names():
        assert examples.example(name)["style"] == name and examples.text(name).endswith("}")
        assert len((examples.FOLDER / f"{name}.json").read_text().splitlines()) <= 260
    with pytest.raises(ValueError, match="no example"):
        examples.example("polka")


def test_it_can_be_played(made):
    _, the = made
    assert score.check(the, examples.SONG) == []


def test_it_keeps_its_style(made):
    name, the = made
    if name not in styles.names():
        pytest.skip(f"styles/{name}.toml is on its builder's branch, not joined yet")
    variant = the.get("variant")
    assert not variant or variant in styles.style(name).variants
    style = styles.style(name, variant)
    assert style.tempo.low <= the["bpm"] <= style.tempo.high
    assert abs(the["master"]["lufs"] - style.lufs) <= 1
    assert styles.SECONDS[0] <= the["bars"] * 240 / the["bpm"] <= styles.SECONDS[1]
    first, last = the["sections"][0], the["sections"][-1]
    for section, kind in ((first, "intro"), (last, "outro")):
        assert section["kind"] == kind and section["to"] - section["from"] >= 8 and sounding(the, section) & set(styles.DRUMS)
    for section in the["sections"]:
        theirs = {r for a in style.arrangements for s in a.sections if s.kind == section["kind"] for r in s.roles}
        assert sounding(the, section), section["name"]
        assert sounding(the, section) & RULED <= theirs, (section["name"], sounding(the, section) & RULED - theirs)
    assert all(t.get("swing", 0) <= style.swing["most"] for t in the["tracks"])


def test_the_bass_follows_the_chords(made):
    """Each bar begins on the chord's root or fifth, and passing notes stay the few (the whole step under the root, the
    pickup of the first example, is one the chord allows)."""
    _, the = made
    chords = sorted(the["chords"])
    wrong, firsts, inside, counted = [], [], 0, 0
    for track in the["tracks"]:
        if role(track) != "bass":
            continue
        for play in track["play"]:
            for start in np.arange(play["from"], play["to"], play["bars"]):
                begun = set()
                for bar, step, _, pitch, _ in sorted(play["notes"]):
                    at = start + bar - 1 + (step - 1) / 16
                    if at >= play["to"]:
                        continue
                    chord = [c for b, c in chords if b <= at + 1e-9][-1]
                    tone, root = int(score.midi(pitch)) % 12, int(score.midi(chord[:2 if chord[1:2] in ("#", "b") else 1] + "0")) % 12
                    counted += 1
                    fits = tone in chord_tones(chord) or (tone - root) % 12 == 10
                    inside += fits
                    if bar not in begun and (tone - root) % 12 not in (0, 7):
                        firsts.append((at, pitch, chord))
                    begun.add(bar)
                    if not fits:
                        wrong.append((at, pitch, chord))
    assert counted > 60 and not firsts, firsts[:5]
    assert inside >= 0.75 * counted, wrong[:5]


def test_it_is_a_finished_remix(made):
    """Patterns that change, a second drop that differs, and the craft a producer would use."""
    _, the = made
    tracks = the["tracks"]
    for track in tracks:
        if role(track) in ("kick", "snare", "hats"):
            played = {bar for p in track["play"] if "pattern" in p for bar in p["pattern"].split("|")}
            if role(track) == "kick":
                assert len(played) > 1, "the kick never changes: no fill, no gap"
    drops = [s for s in the["sections"] if s["kind"] == "drop"] or [s for s in the["sections"] if s["kind"] == "chorus"]
    assert len(drops) >= 2

    def heard(section):
        return {(t["name"], json.dumps({k: v for k, v in p.items() if k not in ("from", "to")}, sort_keys=True))
                for t in tracks for p in t["play"] if "take" not in p and spans(p)[0] < section["to"] and spans(p)[1] > section["from"]}

    assert heard(drops[0]) != heard(drops[-1]), "the last drop is the first again"
    assert the["chops"] and any(t.get("sound", "").startswith("chop.") for t in tracks)
    assert any(t.get("duck") for t in tracks) and any(t.get("moves") for t in tracks) and the["fx"]
    assert any(t.get("choke") for t in tracks) and any("hits" in p for t in tracks for p in t["play"]), "no choke group, no roll hit by hit"
    for track in tracks:
        takes = sorted(spans(p) for p in track["play"] if "take" in p)
        assert all(a[1] <= b[0] + 1e-9 for a, b in zip(takes, takes[1:])), f"{track['name']}: two takes sound at once"


def test_the_singer_stays_whole(made):
    """As the human remixers of the owner's examples did: long passes of the voice in the song's order and pitch, and at most
    one short line that returns."""
    _, the = made
    builds = [s for s in the["sections"] if s["kind"] == "build"]
    takes = [p for t in the["tracks"] if t.get("part") == "voice" for p in t["play"]]
    takes = [p for p in takes if not (p["take"][1] - p["take"][0] < 1 and any(s["from"] <= p["at"] < s["to"] for s in builds))]   # the build's cuts
    long, short = [p for p in takes if p["take"][1] - p["take"][0] >= 15], [p for p in takes if p["take"][1] - p["take"][0] < 15]
    assert len(long) == 2 and all(p["take"][1] - p["take"][0] <= 49 and not p.get("pitch") and p.get("stretch", 1) == 1 for p in long)
    assert sorted(long, key=lambda p: p["at"]) == sorted(long, key=lambda p: p["take"][0])
    assert len({tuple(p["take"]) for p in short}) <= 1 and all(p["take"][1] - p["take"][0] in (4, 8) for p in short)
    beats = [p for t in the["tracks"] if role(t) == "kick" for p in t["play"]]
    assert any(p["at"] < k["from"] < p["at"] + p["take"][1] - p["take"][0] for p in long for k in beats), "the beat never enters under the singer"


def test_the_club_example_keeps_the_rules_of_its_style():
    """On a song whose hook is played on the melody part at song bars 41 and 57."""
    the = examples.example("club")
    figure = SimpleNamespace(part="melody", bars=4, where=[41, 57], from_=41)
    song = SimpleNamespace(bars=80, bpm=124.0, parts=examples.SONG["parts"], tunes={"riff": figure, "hook": figure},
                           kept=lambda ranges: {"lines": 0.9})
    line = np.full(80 * 16, np.nan)
    bass = next(t for t in the["tracks"] if t["name"] == "bass")["play"][0]
    for bar, step, length, pitch, _ in bass["notes"]:
        at = (bar - 1) * 16 + step - 1
        line[at:at + length] = score.midi(pitch)
    assert style_rules.faults(the, song, line=line) == []


def test_the_club_example_has_a_build_of_its_own_before_every_drop():
    parts = examples.example("club")["sections"]
    assert [s for s in parts if s["kind"] == "drop"]
    for k, s in enumerate(parts):
        if s["kind"] == "drop" and parts[k - 1]["kind"] != "drop":
            assert parts[k - 1]["kind"] == "build" and parts[k - 1]["to"] - parts[k - 1]["from"] >= 8, (s["name"], parts[k - 1]["name"])
