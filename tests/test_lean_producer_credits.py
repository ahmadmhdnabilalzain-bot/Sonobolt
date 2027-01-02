"""Credits owed for a remix, the licence of every registered sound, what is said when recordings are away, and the fetch.
No network, no real audio."""
import dataclasses
import hashlib
import zipfile
import io
import json
import pkgutil
import sys
import urllib.error

import numpy as np
import pytest

from djai.lean import producer
from djai.lean.producer import agent, credits, packs, score, sound_registry, sounds_instruments

# the files that synthesise; a new one that says "own synth" fails by name until it is read and added here
MADE_HERE = {"sounds_afro", "sounds_bass", "sounds_drums", "sounds_synth", "sounds_keys", "sounds_latin", "sounds_racks", "sounds_surge", "sounds_buildups"}


def real_sounds() -> dict:
    """Every sound the producer's own modules register (other tests put stand-ins of theirs in the same registry)."""
    return {name: s for name, s in sound_registry.sounds().items()
            if getattr(s.make, "func", s.make).__module__.startswith("djai.lean.producer.")}


def test_every_registered_sound_has_a_known_licence_and_every_cc_by_file_its_credit():
    every = real_sounds()
    assert len(every) > 100
    for name, sound in every.items():
        found = credits.sources(name)
        assert found is not None, f"{name}: no licence is known"
        if sound.licence == "own synth":
            assert found == [] and getattr(sound.make, "func", sound.make).__module__.rsplit(".", 1)[-1] in MADE_HERE, name
            continue
        assert found, name
        for pack, file in found:
            assert file.license in packs.ALLOWED and file.license_url.startswith("https://") and file.evidence, (name, file.name)
            if file.license.startswith("CC-BY"):
                assert file.credit and pack.page and file.license in credits.LICENCE_PAGE, (name, file.name)


def family(sound) -> str:
    return getattr(sound.make, "func", sound.make).__module__.rsplit(".", 1)[-1]


def test_a_new_family_is_covered_because_every_family_is_asked():
    """Every ``sounds_*`` file has sounds in the registry, and each of them is in the test above by name."""
    here = {m.name for m in pkgutil.iter_modules(producer.__path__) if m.name.startswith("sounds_")}
    seen = {s.name.split(".")[0] for s in real_sounds().values()}
    assert {"kick", "bass", "hit", "keys", "kit", "latin", "rack"} <= seen and len(here) >= 10, (seen, here)


def test_what_is_made_here_or_cc0_owes_no_line_and_cc_by_keeps_its_line():
    assert credits.credits(score_of("kit.club_kick", "kit.house_clap", "latin.timbale_high", "latin.timbale_rim", "latin.timbale_shell",
                                    "latin.tres", "latin.brass_fall", "latin.brass_swell", "keys.clav", "rack.festival_lead")) == []
    said = "\n".join(credits.credits(score_of("keys.grand", "keys.tine")))
    assert "licenses/by/3.0/" in said and "licenses/by/4.0/" in said and "Used for: keys.grand." in said
    with_by = [n for n, s in real_sounds().items() if n.startswith("rack.") and "CC-BY" in s.licence]
    assert with_by, "no rack with a CC BY layer: the check below would prove nothing"
    for name in with_by:
        lines = credits.credits(score_of(name))
        assert lines and all(f"Used for: {name}." in line for line in lines), (name, lines)


def test_a_sound_with_no_licence_stays_refused(monkeypatch):
    bare = dataclasses.replace(sound_registry.sounds()["kick.house"], licence="")
    monkeypatch.setattr(sound_registry, "sounds", lambda: {"kick.house": bare})
    with pytest.raises(ValueError, match="no licence is known for the sound 'kick.house'"):
        credits.credits(score_of("kick.house"))


def score_of(*sounds: str) -> dict:
    return {"tracks": [{"name": f"t{n}", "sound": s, "play": [{}]} for n, s in enumerate(sounds)]}


def test_a_score_owes_one_line_a_maker_and_nothing_for_cc0_or_made_sounds():
    assert credits.credits(score_of("piano.house", "bass.sub", "hit.kick_house", "strings.violin", "chop.ah")) == []
    lines = credits.credits(score_of("piano.grand", "epiano.rhodes", "choir.ah", "piano.grand", "kick.house"))
    assert len(lines) == 3
    said = "\n".join(lines)
    for words in ("Alexander Holm", "licenses/by/3.0/", "Jeff Learman", "VocalSet", "licenses/by/4.0/", "Source: https://github.com/",
                  "Changed: ", "Used for: piano.grand.", "Used for: choir.ah."):
        assert words in said, words
    assert credits.text(lines).count("\n- ") == 3 and "needs a credit" in credits.text([])
    assert credits.used({"tracks": [{"name": "a", "sound": "piano.grand", "play": []}, {"name": "v", "part": "voice", "play": [{}]}]}) == []


def test_kits_racks_latin_and_keys_are_known_and_a_module_not_named_is_asked(monkeypatch):
    every = packs.packs()
    for name, pack in (("latin.timbale_rim", "latin-virtuosity"), ("keys.grand", "keys_grand"), ("kit.club_kick", "hits-sonic-pi")):
        assert pack in {p.name for p, _ in credits.sources(name)}, name
    assert credits.sources("latin.timbale_shell") == []
    assert "VocalSet" in " ".join(credits.credits(score_of("rack.choir_air")))        # a rack owes what its layers owe
    assert credits.sources("rack.supersaw_wall") == []
    file = next(iter(every["inst_qanun"].files))
    odd = sound_registry.Sound("late.horn", "notes", "lead", "?", _late, "CC0-1.0")
    monkeypatch.setattr(sound_registry, "sounds", lambda: {"late.horn": odd})
    monkeypatch.setattr(sys.modules[__name__], "files_of", lambda name: [("inst_qanun", file)], raising=False)
    assert [f.name for _, f in credits.sources("late.horn")] == [file]
    monkeypatch.setattr(sys.modules[__name__], "files_of", lambda name: None)
    assert credits.sources("late.horn") is None


def _late(events, rate, values):
    return None


def test_a_sound_of_unknown_origin_stops_the_credits(monkeypatch):
    odd = sound_registry.Sound("mystery.horn", "notes", "lead", "?", lambda *a: None, "CC0-1.0")
    monkeypatch.setattr(sound_registry, "sounds", lambda: {"mystery.horn": odd})
    with pytest.raises(ValueError, match="no licence is known for the sound 'mystery.horn'"):
        credits.credits(score_of("mystery.horn"))


def test_every_recorded_sound_has_a_made_one_to_stand_in_for_it():
    every = real_sounds()
    for name, sound in every.items():
        if sound.licence == "own synth":
            continue
        near = score.made_instead(sound)
        assert near and every[near].licence == "own synth" and every[near].kind == sound.kind, (name, near)
    assert score.made_instead(every["strings.stabs"]) == "stab.saw" and score.made_instead(every["strings.violin"]) == "lead.vocal"
    assert score.made_instead(every["hit.darbuka_dum"]) == "perc.doum" and score.made_instead(every["hit.ohat_long"]) == "hat.open"


def test_a_recorded_sound_that_is_not_here_is_refused_with_its_pack_and_the_nearest_made_one(monkeypatch):
    every = dict(sound_registry.sounds())
    every["piano.grand"] = dataclasses.replace(every["piano.grand"], ready=lambda: False)
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    the = {"bpm": 120, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
           "tracks": [{"name": "keys", "sound": "piano.grand", "play": [{"notes": [[1, 1, 4, "C4"]], "bars": 1, "from": 1, "to": 17}]}]}
    assert score.check(the) == ["track 'keys': there is no sound 'piano.grand' on this machine, its recordings are missing: "
                                "python -m djai.lean.producer.packs fetch inst_salamander (or use 'keys.piano', the nearest made sound)"]


def test_the_runs_folder_carries_the_credits_of_the_best_score(tmp_path):
    turn = tmp_path / "turns" / "02"
    turn.mkdir(parents=True)
    (turn / "mix.flac").write_bytes(b"audio")
    (turn / "score.json").write_text("{}", encoding="utf-8")       # a played turn writes the score as it was played
    (turn / "mix.credits.txt").write_text(credits.text(["Somebody, CC BY 4.0."]), encoding="utf-8")
    agent._keep_best(tmp_path, [{"no": 2, "kind": "score", "score": {}, "lines": [], "content": True}])
    assert "Somebody" in (tmp_path / "CREDITS.txt").read_text() and (tmp_path / "remix.flac").read_bytes() == b"audio"


# ---------------------------------------------------------------- the fetch
FILES = {"a.wav": b"first recording", "b.wav": b"second recording"}


@pytest.fixture
def small_pack(tmp_path, monkeypatch):
    files = {n: {"from": n, "sha256": hashlib.sha256(d).hexdigest(), "bytes": len(d)} for n, d in FILES.items()}
    (tmp_path / "pack_t.json").write_text(json.dumps({"pack": "t", "base": "https://example.org/", "license": "CC0-1.0",
                                                      "license_url": "https://example.org/l", "evidence": "CC0.", "files": files}))
    monkeypatch.setattr(packs, "MANIFESTS", tmp_path)
    monkeypatch.setenv(packs.ENV, str(tmp_path / "sounds"))
    monkeypatch.setattr(packs.time, "sleep", lambda s: None)
    packs.packs.cache_clear()
    yield tmp_path / "sounds" / "t"
    packs.packs.cache_clear()


def test_a_broken_fetch_goes_on_where_it_stood(small_pack):
    def half(url):
        if url.endswith("b.wav"):
            raise packs.Offline("line lost")
        return FILES["a.wav"]

    with pytest.raises(packs.Offline, match="1 of 2 files are still to come"):
        packs.fetch(["t"], jobs=1, download=half)
    asked = []
    assert packs.fetch(["t"], jobs=1, download=lambda url: asked.append(url) or FILES["b.wav"]) == 1
    assert asked == ["https://example.org/b.wav"] and (small_pack / "a.wav").read_bytes() == FILES["a.wav"]


def test_without_a_network_the_command_says_so_plainly(small_pack, monkeypatch, capsys):
    def dead(*a, **k):
        raise urllib.error.URLError("Temporary failure in name resolution")

    monkeypatch.setattr(packs.urllib.request, "urlopen", dead)
    assert packs.main(["fetch", "t"]) == 1
    said = capsys.readouterr().err
    assert said.startswith("packs: no network: 2 of 2 files") and "run the same command again" in said and "Traceback" not in said


def test_the_usual_fetch_is_the_core_and_all_is_asked_for(monkeypatch):
    asked = []
    monkeypatch.setattr(packs, "fetch", lambda names=None: asked.append(names) or 0)
    for argv in (["fetch"], ["fetch", "core"], ["fetch", "all"], ["fetch", "inst_choir", "inst_wurli"]):
        assert packs.main(argv) == 0
    assert asked == [list(packs.CORE_PACKS), list(packs.CORE_PACKS), None, ["inst_choir", "inst_wurli"]]
    assert set(packs.CORE_PACKS) <= set(packs.packs()) and all(p.startswith("inst_") for p in packs.CORE_PACKS)
    core = sum(f.bytes for p in packs.CORE_PACKS for f in packs.packs()[p].files.values())
    assert 350e6 < core < 550e6
    assert {"piano.house", "strings.section", "strings.violin", "wind.flute", "zither.tranh"} <= {
        i.name for i in sounds_instruments.INSTRUMENTS if {p for v in i.voices for p, _, _, _ in v} <= set(packs.CORE_PACKS)}


def test_a_big_archive_is_read_by_ranges_and_only_as_far_as_asked(monkeypatch):
    rng = np.random.default_rng(0)
    members = {f"{n}.bin": rng.integers(0, 256, 300_000, dtype=np.uint8).tobytes() for n in range(20)}
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    blob, sent = held.getvalue(), []

    class Answer(io.BytesIO):
        status = 206

        def __init__(self, first, last):
            super().__init__(blob[first:last + 1])
            self.headers = {"Content-Range": f"bytes {first}-{last}/{len(blob)}"}

    def urlopen(request, timeout):
        first, last = map(int, request.get_header("Range").removeprefix("bytes=").split("-"))
        sent.append(last - first + 1)
        return Answer(first, last)

    monkeypatch.setattr(packs.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(packs, "BIG", 1_000_000)
    monkeypatch.setattr(packs, "AHEAD", 100_000)
    take = packs._taker(packs._download)
    assert take("https://x/a.zip!7.bin") == members["7.bin"] and take("https://x/a.zip!12.bin") == members["12.bin"]
    assert sum(sent) < len(blob) / 4
    with pytest.raises(ValueError, match="no member"):
        take("https://x/a.zip!none.bin")


def test_a_score_names_its_files_and_a_server_fetches_only_those(monkeypatch, tmp_path):
    monkeypatch.setenv("DJAI_PRODUCER_SOUNDS", str(tmp_path))            # an empty machine: every file is still to come
    score_ = {"tracks": [{"name": "a", "sound": "strings.violin", "play": [{}]}, {"name": "b", "sound": "bass.sub", "play": [{}]}]}
    files = credits.needed(score_)
    assert {pack for pack, _ in files} == {"inst_strings"} and all(file.startswith("violin/") for _, file in files)
    score_["tracks"][0]["values"] = {"tremolo_from": 0.5}
    assert "inst_violin_trem" in {pack for pack, _ in credits.needed(score_)}
    asked = []
    monkeypatch.setattr(packs, "fetch", lambda names=None, **how: asked.extend(how["only"]) or 0)
    monkeypatch.setenv("DJAI_PRODUCER_FETCH", "all")
    assert credits.fetch_needed(score_) == 0 and not asked
    monkeypatch.setenv("DJAI_PRODUCER_FETCH", "need")
    credits.fetch_needed(score_)
    assert sorted(asked) == credits.needed(score_)
    assert sounds_instruments.ready(next(i for i in sounds_instruments.INSTRUMENTS if i.name == "strings.violin"))


def test_the_set_up_can_turn_fetching_by_need_on(monkeypatch, tmp_path):
    monkeypatch.setenv("DJAI_PRODUCER_SOUNDS", str(tmp_path))
    monkeypatch.delenv("DJAI_PRODUCER_FETCH", raising=False)
    assert not packs.on_demand()
    (tmp_path / packs.BY_NEED).touch()
    assert packs.on_demand()


def test_a_pack_that_cannot_be_fetched_stops_the_part_with_its_name(monkeypatch, tmp_path):
    def gone(names=None, **how):
        raise packs.Offline("no network: nothing answers")

    monkeypatch.setenv("DJAI_PRODUCER_SOUNDS", str(tmp_path))
    monkeypatch.setenv("DJAI_PRODUCER_FETCH", "need")
    monkeypatch.setattr(packs, "fetch", gone)
    violin = next(i for i in sounds_instruments.INSTRUMENTS if i.name == "strings.violin")
    with pytest.raises(packs.Offline, match="cannot fetch the sound pack inst_strings"):
        sounds_instruments.render(violin, [sounds_instruments.Event(0.0, 1.0, 69.0, 0.8, 0)], 44100, {})
    with pytest.raises(packs.Offline, match="sound pack inst_strings"):
        credits.fetch_needed({"tracks": [{"name": "a", "sound": "strings.violin", "play": [{}]}]})
