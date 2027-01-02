"""The delivery, on a made song of 10 bars read by the real material reader and played by the real renderer. The tempo reader
is stood in for (the beat tracker takes half a minute a file; it was tried on such files by hand), and the cases that must be
refused cut their spans from one whole render instead of rendering each."""
import copy
import json
import shutil
import struct
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

pytest.importorskip("djai.lean.producer.render", reason="the delivery stands on the material reader and the renderer")

from djai.lean.producer import delivery, render, render_versions, sound_registry, voice_plan
from djai.lean.producer import score as score_of_remix

RATE, BPM, BARS, BEAT0 = 44100, 100.0, 10, 13230


def made_song(folder, figure=True):
    """A booth folder: a sung two-bar phrase three times over from bar 3, a kick on every beat, an A minor bass and pad;
    with ``figure``, a short instrument figure that returns every two bars (without it the other stem only holds its chord)."""
    folder.mkdir(parents=True)
    frames, beat = BEAT0 + int((BARS * 240 / BPM + 0.5) * RATE), 60 / BPM * RATE

    def at(bar, step=1):
        return BEAT0 + int(round(((bar - 1) * 4 + (step - 1) / 4) * beat))

    def tone(x, a, b, midi, amp, harmonics=(1.0,)):
        t, ramp = np.arange(b - a) / RATE, int(0.01 * RATE)
        envelope = np.minimum(1, np.minimum(np.arange(b - a), np.arange(b - a)[::-1]) / ramp)
        wave = sum(h * np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * (k + 1) * t) for k, h in enumerate(harmonics))
        x[a:b] += (amp * envelope * wave).astype(np.float32)

    voice, drums, bass, other = (np.zeros(frames, np.float32) for _ in range(4))
    t = np.arange(int(0.18 * RATE)) / RATE
    kick = (0.7 * np.exp(-22 * t) * np.sin(2 * np.pi * (45 * t + 1.6 * (1 - np.exp(-40 * t))))).astype(np.float32)
    for k in range(BARS * 4):
        a = BEAT0 + int(round(k * beat))
        drums[a:a + len(kick)] += kick
    for first in range(3, 9, 2):
        for bar, step, length, midi in ((0, 1, 4, 69), (0, 5, 4, 72), (0, 9, 8, 76), (1, 1, 8, 74), (1, 9, 8, 72)):
            tone(voice, at(first + bar, step), at(first + bar, step + length) - 2000, midi, 0.25, (1.0, 0.4, 0.2))
    for bar in range(1, BARS + 1):
        tone(bass, at(bar), at(bar, 16), 45, 0.15)
        for midi in (57, 60, 64):
            tone(other, at(bar), at(bar, 16), midi, 0.05, (1.0, 0.3))
    for first in range(1, BARS, 2) if figure else ():
        for bar, step, midi in ((0, 1, 81), (0, 5, 84), (0, 9, 88), (0, 13, 84), (1, 1, 86), (1, 7, 84), (1, 11, 81)):
            tone(other, at(first + bar, step), at(first + bar, step + 2), midi, 0.2, (1.0, 0.4))
    mix = drums + bass + voice + other
    for name, x in {"drums": drums, "bass": bass, "vocals": voice, "other": other, "mix": mix, "instrumental": mix - voice, "beat_bass": drums + bass}.items():
        np.save(folder / f"{name}.npy", np.rint(np.clip(np.stack([x, x], 1), -1, 1) * 32767).astype(np.int16))
    (folder / "song.json").write_text(json.dumps({"no": "7", "bpm": BPM, "beat0": BEAT0, "bars": BARS, "scale": 1 / 32767}))


# Synthesised sounds, named: what is "first by name" changes with the recorded packs installed, and a recorded brass stab's
# overtones read as another key.
KICK, LEAD, BASS, PAD = "kick.afro", "bell.fm", "bass.808", "chords.supersaw"


def score(**changes):
    held = lambda *pitches: [[1, 1, 15, p, 0.7] for p in pitches]        # noqa: E731 - one bar of held notes
    out = {"bpm": 120, "bars": 16, "key": "A minor",
           "sections": [{"name": "i", "kind": "intro", "from": 1, "to": 3, "energy": 0.3}, {"name": "c", "kind": "chorus", "from": 3, "to": 9, "energy": 0.9},
                        {"name": "o", "kind": "outro", "from": 9, "to": 17, "energy": 0.3}],
           "tracks": [{"name": "kick", "sound": KICK, "play": [{"pattern": "X...x...x...x...", "from": 1, "to": 17}]},
                      {"name": "lead", "sound": LEAD, "play": [{"tune": NAME["sung"], "from": 3, "to": 9}]},      # the line the singer sings
                      {"name": "bass", "sound": BASS,
                       "play": [{"notes": [[1, 1, 7, "A2", 0.9], [1, 9, 7, "E2", 0.9]], "bars": 1, "from": 1, "to": 17}]},
                      {"name": "pad", "sound": PAD, "play": [{"notes": held("A3", "C4", "E4"), "bars": 1, "from": 1, "to": 17}]},
                      {"name": "voice", "part": "voice", "play": [{"take": [3, 9], "at": 3}]}]}
    return {**copy.deepcopy(out), **changes}


def tempo_by_length(x, rate):
    return 120.0 if len(x) / rate > 28 else 100.0                  # the remix is 32 s long, the song 24


WHOLE: dict = {}                        # score -> its whole render, made once
READ: dict = {}                         # song folder -> what the material reader read
NAME = {"sung": "sung"}                 # what the material reader calls the line the singer sings: "sung", or "hook" in the older reader


def whole(the_score, material):
    key = json.dumps(the_score, sort_keys=True)
    if key not in WHOLE:
        with pytest.MonkeyPatch.context() as patch:          # ``score.check`` refuses a wrong key before any render: these
            patch.setattr(score_of_remix, "singer_key", lambda *a: ([], None))      # tests look at the delivery's own refusal
            WHOLE[key] = render.render(the_score, material)
    return WHOLE[key]


def cut_of(the_score, material, bars=None, **_):
    """What the renderer gives for ``bars``, cut from the whole render."""
    full = whole(the_score, material)
    a, b = bars or (1, the_score["bars"] + 1)
    lo, hi = full.at(a), full.at(b)
    return SimpleNamespace(rate=full.rate, mix=full.mix[lo:hi], tracks={n: full.tracks[n][lo:hi] for n in full.tracks},
                           at=lambda bar: full.at(bar) - lo, report=full.report)


def stood_longer(the_score, material):
    """The extended mix of the one whole render: its length as the real one's."""
    full = whole(the_score, material)
    bars = the_score["bars"]
    return np.concatenate([full.mix, full.mix[:full.at(33) - full.at(1)] if bars >= 32 else np.tile(full.mix, (3, 1))[:full.at(bars + 1) * 2]])


def stood_versions(the_score, material, **handed):
    """Versions made from the one whole render: lengths as the real ones, without rendering each."""
    full = whole(the_score, material)
    bars = the_score["bars"]
    return {"full": full, "radio": (1.0, bars + 1.0),
            "instrumental": SimpleNamespace(rate=full.rate, mix=full.mix), "a_cappella": SimpleNamespace(rate=full.rate, mix=full.tracks["voice"])}


class Stood(delivery.Studio):
    """The real neighbours, each song read once, with the tempo reader stood in for and what a test breaks."""

    def __init__(self, material=lambda m: m, played=lambda r, s: r, render_spans=cut_of, versions=None):
        super().__init__()
        self.versions = versions or stood_versions
        self.longer = stood_longer
        load = self.load
        self.load = lambda folder: material(READ.setdefault(str(folder), load(folder)))
        self.render = lambda s, m, bars=None, **more: played(render_spans(s, m, bars=bars, **more), s)
        self.tempo = tempo_by_length


@pytest.fixture(scope="module", autouse=True)
def with_or_without_surge():
    """These tests are about the delivery, not about which synthesizer a machine has; one of them is about that."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DJAI_WITHOUT_SURGE", "1")
        yield


def test_without_surge_the_delivery_refuses_loudly_and_says_so_when_let_through(tmp_path, song, monkeypatch):
    lacking = sound_registry.Sound("lead.club", "notes", "lead", "a stand-in", lambda e, r, v: None, "own synth",
                                   ready=lambda: False, needs="surge")

    class Lacking(Stood):
        def __init__(self, **more):
            super().__init__(**more)
            every = self.sounds
            self.sounds = lambda: every() | {"lead.club": lacking}

    monkeypatch.delenv("DJAI_WITHOUT_SURGE")
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    got = delivery.make(a_run(tmp_path / "a", song), studio=Lacking())
    assert not got["ok"] and any("SURGE XT IS NOT INSTALLED" in w for w in got["why"]), got["why"]
    monkeypatch.setenv("DJAI_WITHOUT_SURGE", "1")
    got = delivery.make(a_run(tmp_path / "b", song), studio=Lacking())
    assert got["ok"], got["why"]
    assert "WARNING: SURGE XT IS NOT INSTALLED" in (got["folder"] / "5_key_and_tempo.txt").read_text()


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    folder = tmp_path_factory.mktemp("delivery") / "7"
    made_song(folder)
    NAME["sung"] = "sung" if "sung" in Stood().load(folder).tunes else "hook"
    return folder


def a_run(tmp_path, song, the_score=None, record=None, material=lambda m: m):
    run = tmp_path / "run"
    run.mkdir()
    the_score = the_score or score()
    (run / "best_score.json").write_text(json.dumps(the_score))
    (run / "run.json").write_text(json.dumps(record or {"song": "7", "folder": str(song)}))
    played = whole(the_score, Stood(material=material).load(song))
    sf.write(run / "remix.flac", played.mix, played.rate)
    return run


@pytest.fixture(scope="module")
def delivered(tmp_path_factory, song):
    run = a_run(tmp_path_factory.mktemp("good"), song)
    studio = Stood(render_spans=render.render)
    studio.versions, studio.longer = delivery.Studio().versions, delivery.Studio().longer     # the real versions, rendered
    return run, delivery.make(run, studio=studio)                                   # the run says where its song folder is


def read_midi(data):
    """``(tempo BPM, (sharps, minor), [(channel, pitch) of every note on])``."""
    assert data[:4] == b"MThd"
    bpm = 60e6 / int.from_bytes(data[data.index(b"\xff\x51\x03") + 3:][:3], "big")
    at = data.index(b"\xff\x59\x02") + 3
    notes, k = [], 14
    while k < len(data):
        end = k + 8 + struct.unpack(">I", data[k + 4:k + 8])[0]
        k += 8
        while k < end:
            while data[k] & 0x80:
                k += 1
            k += 1
            status = data[k]
            if status == 0xFF:
                size = data[k + 2]
                k += 3 + size
            else:
                if status & 0xF0 == 0x90:
                    notes.append((status & 0x0F, data[k + 1]))
                k += 3
    return bpm, struct.unpack(">bB", data[at:at + 2]), notes


def test_the_delivery_holds_all_the_owner_asked_for(delivered):
    run, got = delivered
    assert got["ok"], got["why"]
    assert {c["name"] for c in got["checks"]} - {"synthesizer"} == {"beat", "notes", "key of the original", "tempo of the original", "key of the remix",
                                                  "tempo of the remix", "clicks", "singer moved", "singer's key", "notes in key", "tuning", "midi", "versions"} and all(c["ok"] for c in got["checks"])
    names = {p.name for p in got["folder"].iterdir()}
    assert names >= {"1_remix.mp3", "2_singer_over_new_beat.mp3", "3_melody_before.mp3", "3_melody_after.mp3", "4_melody.mid", "4_new_parts.mid",
                     "5_key_and_tempo.txt", "page.html", "page_instrumental.html", "delivery.json", "4_melody_remix.mid", *[f"6_{p}_{w}.mp3" for p in delivery.PARTS for w in ("before", "after")]}
    said = (got["folder"] / "5_key_and_tempo.txt").read_text()
    assert "The song before: key A minor" in said and "tempo 100.0 BPM" in said and "The remix: key A minor" in said and "tempo 120.0 BPM" in said
    assert not (run / "delivery.new").exists() and not (run / "delivery_refused.json").exists()


def test_the_midi_files_carry_key_tempo_and_the_notes(delivered):
    folder = delivered[1]["folder"]
    bpm, key, notes = read_midi((folder / "4_melody.mid").read_bytes())
    assert bpm == pytest.approx(100) and key == (0, 1) and [p for _, p in notes] == [69, 72, 76, 74, 72]
    bpm, key, notes = read_midi((folder / "4_new_parts.mid").read_bytes())
    drums = [p for channel, p in notes if channel == 9]
    assert bpm == pytest.approx(120) and key == (0, 1) and drums == [36] * 64 and len({c for c, _ in notes if c != 9}) == 3


def test_the_extended_mix_made_apart_is_the_same_mix_and_says_when_it_fails(song):
    the_score = score()
    material = Stood().load(song)
    got = delivery.longer_mix(the_score, material)
    assert np.array_equal(got, render.render(render_versions.extended(the_score), material).mix)
    broken = score()
    broken["tracks"][2]["sound"] = "no.such_sound"
    with pytest.raises(RuntimeError, match="no.such_sound"):
        delivery.longer_mix(broken, material)


def state_of(folder):
    return json.loads((folder / "delivery.json").read_text())["extended"]


def test_a_page_the_app_serves_is_handed_over_before_the_extended_mix_and_turns_to_ready(tmp_path, song):
    order, studio = [], Stood()

    def ready(folder):
        order.append("page")
        page = (folder / "page.html").read_text(encoding="utf-8")
        assert "Extended mix: being made</button>" in page and "disabled" in page and state_of(folder) == "being made"
        assert (folder / "page_instrumental.html").is_file() and (folder / "1_remix.mp3").is_file()
        assert not (folder / "7_extended.mp3").exists()

    studio.longer = lambda s, m: (order.append("extended"), stood_longer(s, m))[1]
    got = delivery.make(a_run(tmp_path, song), studio=studio, ready=ready, served=True, number=21)
    folder = got["folder"]
    assert got["ok"] and order == ["page", "extended"] and got["extended"] == "ready" == state_of(folder), got
    page = (folder / "page.html").read_text(encoding="utf-8")
    assert 'href="song21-long-version.html"' in page and "being made" not in page
    assert (folder / "7_extended.mp3").is_file() and "the extended mix" in (folder / "song21-long-version.html").read_text(encoding="utf-8")
    assert "7_extended.mp3" in (folder / "5_key_and_tempo.txt").read_text()


def test_a_page_that_is_a_file_is_never_rewritten_and_the_long_version_comes_after(tmp_path, song):
    seen = []
    got = delivery.make(a_run(tmp_path, song), studio=Stood(), ready=lambda f: seen.append((f / "page.html").read_bytes()), number=21)
    folder = got["folder"]
    assert got["ok"] and got["extended"] == "ready" and (folder / "page.html").read_bytes() == seen[0]
    page = seen[0].decode()
    assert "a few minutes after this one" in page and "song21-long-version.html" in page and "being made" not in page
    assert (folder / "song21-long-version.html").is_file()


@pytest.mark.parametrize("longer, why", [("raises", "no memory"), ("silent", "silent"), ("short", "long")])
def test_an_extended_mix_that_fails_leaves_the_delivery_standing(tmp_path, song, longer, why):
    def made(s, m):
        if longer == "raises":
            raise RuntimeError("no memory")
        return stood_longer(s, m) * 0 if longer == "silent" else stood_longer(s, m)[:RATE]

    studio = Stood()
    studio.longer = made
    got = delivery.make(a_run(tmp_path, song), studio=studio, served=True)
    folder = got["folder"]
    assert got["ok"] and got["extended"].startswith("failed") and why in got["extended"] == state_of(folder), got["extended"]
    assert "The extended mix could not be made." in (folder / "page.html").read_text(encoding="utf-8")
    assert (folder / "1_remix.mp3").is_file() and not (folder / "7_extended.mp3").exists() and not (folder / "long-version.html").exists()


def test_a_refused_delivery_makes_no_extended_mix(tmp_path, song):
    asked, studio = [], Stood()
    studio.longer = lambda s, m: asked.append(True)
    got = delivery.make(a_run(tmp_path, song, score(cents=45)), studio=studio)
    assert not got["ok"] and not asked


def test_the_page_is_the_one_the_owner_opens(delivered):
    page = (delivered[1]["folder"] / "page.html").read_text(encoding="utf-8")
    assert page.count("<audio controls") == 4 and "The whole remix" in page and "second file with this one" in page
    second = (delivered[1]["folder"] / "page_instrumental.html").read_text(encoding="utf-8")
    assert second.count("<audio controls") == 1 and "without the singer" in second
    assert page.count("<svg") == 2 and 'class="note"' in page and "<polyline" not in page
    assert "the line the singer sings" in page and " he " not in page and " she " not in page
    assert (delivered[1]["folder"] / "page.html").stat().st_size < 16_000_000


def test_the_page_says_how_many_of_the_singer_s_words_are_kept(delivered, song):
    page = (delivered[1]["folder"] / "page.html").read_text(encoding="utf-8")
    kept = voice_plan.share(Stood().load(song).song, [(3.0, 9.0)])            # the voice's one count, of the score's one take
    assert 0 < kept <= 1 and f'words kept</th><td colspan="2">{round(100 * kept)} %</td>' in page


def test_the_melody_before_and_after_are_the_same_bars_and_equally_loud(delivered):
    folder = delivered[1]["folder"]
    before, after = (sf.read(folder / f"3_melody_{side}.mp3")[0] for side in ("before", "after"))
    assert len(before) / len(after) == pytest.approx(120 / 100, rel=0.02)          # the same bars: slower in the song than in the remix
    assert 10 < len(after) / 44100 <= 16.1
    level = [20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9) for x in (before, after)]
    assert abs(level[0] - level[1]) < 0.7, level


def test_the_page_can_be_tapped_to_its_places_and_says_what_each_piece_plays(delivered):
    page = (delivered[1]["folder"] / "page.html").read_text(encoding="utf-8")
    assert "Mix-out 0:16" in page and "First" not in page                      # the test score has no build or drop: none is made up
    assert "as in the original." in page and "playing the sung line." in page


def test_a_finished_remix_handed_on_gives_the_same_versions_byte_for_byte(tmp_path, song):
    the_score = score()
    run = a_run(tmp_path, song, the_score)
    turn = run / "turns" / "01"
    turn.mkdir(parents=True)
    played = render.render(the_score, Stood().load(song))
    sf.write(turn / "mix.flac", played.mix, played.rate, format="FLAC", subtype="PCM_24")          # as a run keeps a turn
    (turn / "mix.report.json").write_text(json.dumps(played.report, default=str))
    (turn / "score.json").write_text(json.dumps(the_score))
    (run / "remix.flac").write_bytes((turn / "mix.flac").read_bytes())
    studio = Stood(render_spans=render.render)
    studio.versions, studio.longer = delivery.Studio().versions, delivery.Studio().longer
    got = delivery.make(run, studio=studio)
    assert got["ok"] and json.loads((got["folder"] / "delivery.json").read_text())["render_handed_on"], got["why"]
    names = sorted(p.stem for p in got["folder"].glob("*.mp3"))          # the versions and every excerpt
    assert {"2_singer_over_new_beat", "3_melody_after", "6_drums_after", "7_extended"} <= set(names)
    handed = {name: (got["folder"] / f"{name}.mp3").read_bytes() for name in names}
    shutil.rmtree(run / "turns")                                        # the same run with nothing kept: rendered again
    got = delivery.make(run, studio=studio)
    assert got["ok"] and not json.loads((got["folder"] / "delivery.json").read_text())["render_handed_on"], got["why"]
    for name in names:
        assert (got["folder"] / f"{name}.mp3").read_bytes() == handed[name], name


def test_every_stretch_shown_is_cut_from_one_render_of_the_remix(tmp_path, song):
    asked = []

    def counted(s, m, bars=None, **more):
        asked.append((bars, "stem" in more))
        return cut_of(s, m, bars=bars)

    got = delivery.make(a_run(tmp_path, song), studio=Stood(render_spans=counted))
    assert got["ok"] and asked == [(None, False)], (got["why"], asked)   # one whole render, not one per excerpt


def test_the_remix_in_the_folder_is_at_a_high_rate(delivered):
    path = delivered[1]["folder"] / "1_remix.mp3"
    assert path.stat().st_size * 8 / sf.info(path).duration > 300_000


def test_the_owner_s_own_number_heads_the_page(tmp_path, song):
    got = delivery.make(a_run(tmp_path, song), studio=Stood(), number=21)
    assert got["ok"], got["why"]
    assert "<h1>Song 21: your remix</h1>" in (got["folder"] / "page.html").read_text(encoding="utf-8")


def test_a_late_beat_line_is_found_and_nothing_is_delivered(tmp_path, song):
    class Late:
        def __init__(self, material):
            self.material = material

        def __getattr__(self, name):
            return getattr(self.material, name)

        def take(self, part, a, b, bpm, **how):
            x = self.material.take(part, a, b, bpm, **how)
            return np.roll(x, int(0.041 * RATE), axis=0) if part == "drums" else x

    got = delivery.make(a_run(tmp_path, song), studio=Stood(material=Late))
    assert not got["ok"] and any(w.startswith("beat") and "+4" in w for w in got["why"]), got["why"]
    assert 38 < float(next(w for w in got["why"] if w.startswith("beat")).split("lie ")[1].split(" ms")[0]) < 44
    assert not (tmp_path / "run" / "delivery").exists() and json.loads((tmp_path / "run" / "delivery_refused.json").read_text())["why"] == got["why"]


def test_an_instrument_that_does_not_play_the_written_notes(tmp_path, song):
    def sharp(played, s):
        tracks = dict(played.tracks)
        x = tracks["lead"]
        ratio = 2 ** (1 / 12)
        tracks["lead"] = np.stack([np.interp(np.arange(len(x)) * ratio, np.arange(len(x)), x[:, c], right=0) for c in range(2)], 1).astype(np.float32)
        played.tracks = tracks
        return played

    got = delivery.make(a_run(tmp_path, song), studio=Stood(played=sharp))
    assert not got["ok"] and any(w.startswith("notes") for w in got["why"]), got["why"]


def test_a_key_that_is_not_the_one_claimed(tmp_path, song):
    got = delivery.make(a_run(tmp_path, song, score(key="C# major")), studio=Stood())
    assert not got["ok"] and any(w.startswith("key of the remix") for w in got["why"]), got["why"]


def test_how_far_the_singer_was_moved_is_written(delivered):
    said = (delivered[1]["folder"] / "5_key_and_tempo.txt").read_text()
    assert "The singer was not moved." in said, said


def test_new_instruments_in_another_key_than_the_singer_are_refused(tmp_path, song):
    got = delivery.make(a_run(tmp_path, song, score(key="D minor")), studio=Stood())
    assert not got["ok"] and any(w.startswith("singer's key") and "5 semitones" in w for w in got["why"]), got["why"]


def test_a_singer_moved_far_is_refused_unless_the_score_says_why(tmp_path, song):
    moved = score()
    moved["tracks"][-1]["play"][0]["pitch"] = -4
    got = delivery.make(a_run(tmp_path, song, moved), studio=Stood())
    assert not got["ok"] and any(w.startswith("singer moved") and "-4 semitones" in w for w in got["why"]), got["why"]
    moved["tracks"][-1]["play"][0]["why"] = "the customer's singer asked for the lower key"
    (tmp_path / "b").mkdir()
    got = delivery.make(a_run(tmp_path / "b", song, moved), studio=Stood())
    assert not any(w.startswith("singer moved") for w in got["why"]), got["why"]


def seconds(path):
    return sf.info(path).duration


def test_every_version_is_written_at_its_length_and_listed_with_key_and_tempo(delivered):
    folder = delivered[1]["folder"]
    whole_s = seconds(folder / "1_remix.mp3")
    assert seconds(folder / "7_extended.mp3") == pytest.approx(whole_s + 32 * 2.0, abs=0.2)       # 16 bars of beat each side
    assert seconds(folder / "7_instrumental.mp3") == pytest.approx(whole_s, abs=0.2)
    assert seconds(folder / "7_a_cappella.mp3") == pytest.approx(whole_s, abs=0.2)
    assert 0 < seconds(folder / "7_radio.mp3") <= whole_s + 0.2
    listed = (folder / "5_key_and_tempo.txt").read_text()
    for name, key, bpm in (("7_radio.mp3", "A minor", "120 BPM"), ("7_extended.mp3", "A minor", "120 BPM"),
                           ("3_melody_before.mp3", "A minor", "100 BPM"), ("4_melody.mid", "A minor", "100 BPM"), ("4_new_parts.mid", "A minor", "120 BPM")):
        line = next(x for x in listed.splitlines() if x.startswith(name))
        assert key in line and bpm in line, line


def test_a_silent_version_is_refused(tmp_path, song):
    def hushed(the_score, material, **handed):
        out = stood_versions(the_score, material, **handed)
        out["instrumental"] = SimpleNamespace(rate=out["full"].rate, mix=out["full"].mix * 0)
        return out

    got = delivery.make(a_run(tmp_path, song), studio=Stood(versions=hushed))
    assert not got["ok"] and any(w.startswith("versions") and "instrumental" in w for w in got["why"]), got["why"]


def test_midi_that_does_not_read_back_as_written_is_refused(tmp_path, song, monkeypatch):
    real = delivery.midi_file
    monkeypatch.setattr(delivery, "midi_file", lambda tracks, bpm, key, signature: real(tracks, bpm * 2, key, signature))
    got = delivery.make(a_run(tmp_path, song), studio=Stood())
    assert not got["ok"] and any(w.startswith("midi") for w in got["why"]), got["why"]


def reader_says(monkeypatch, first, second, sure=0.6):
    """The key reader hears the remix (32 s) as ``first`` with ``second`` behind it, and is ``sure`` of itself."""
    real = delivery.estimate_key
    monkeypatch.setattr(delivery, "estimate_key", lambda x, rate: {"key": first, "runner_up": {"key": second}, "confidence": sure}
                        if len(x) / rate > 28 else real(x, rate))


def test_a_fifth_heard_by_the_reader_alone_is_said_to_be_unsure_and_delivered(tmp_path, song, monkeypatch):
    reader_says(monkeypatch, "E minor", "A minor")                       # strong overtones: the notes are still in A minor
    got = delivery.make(a_run(tmp_path, song), studio=Stood())
    assert got["ok"], got["why"]
    assert next(c["text"] for c in got["checks"] if c["name"] == "key of the remix").startswith("unsure")
    said = (got["folder"] / "5_key_and_tempo.txt").read_text()
    assert "unsure" in said.splitlines()[1], said


@pytest.mark.parametrize("first, sure, doubted", [("E minor", 0.1, True),      # passes on the reader's second choice
                                                  ("E minor", 0.6, True),      # passes as a fifth the reader alone hears
                                                  ("C major", 0.6, False)])    # the relative key: the same notes
def test_the_page_says_so_when_the_reader_s_first_choice_is_another_key(tmp_path, song, monkeypatch, first, sure, doubted):
    reader_says(monkeypatch, first, "A minor", sure)
    got = delivery.make(a_run(tmp_path, song), studio=Stood())
    assert got["ok"], got["why"]
    page = (got["folder"] / "page.html").read_text(encoding="utf-8")
    said = (got["folder"] / "5_key_and_tempo.txt").read_text()
    sentence = f"Our key reading is not sure: {first} or A minor."
    assert (sentence in page) is doubted and (sentence in said) is doubted and ("reading is not sure" in page) is doubted
    assert ("the key and tempo are the ones shown below" in page) is not doubted          # never claimed as measured then


@pytest.mark.parametrize("first, second", [("E minor", "D minor"), ("C# major", "A minor")])
def test_another_key_without_that_excuse_is_still_refused(tmp_path, song, monkeypatch, first, second):
    reader_says(monkeypatch, first, second)
    got = delivery.make(a_run(tmp_path, song), studio=Stood())
    assert not got["ok"] and any(w.startswith("key of the remix") for w in got["why"]), got["why"]


def test_notes_that_leave_the_song_s_key_are_refused_whatever_the_reader_hears(tmp_path, song, monkeypatch):
    reader_says(monkeypatch, "E minor", "A minor")
    wrong = score()
    wrong["tracks"][3]["play"] = [{"notes": [[1, 1, 15, p, 0.7] for p in ("C#4", "D#4", "F#4")], "bars": 1, "from": 1, "to": 17}]
    got = delivery.make(a_run(tmp_path, song, wrong), studio=Stood())
    assert not got["ok"] and any(w.startswith("notes in key") for w in got["why"]), got["why"]


def dropped(**changes):
    """The test score with its bars 3 to 11 as a drop, the lead going through it."""
    out = score(sections=[{"name": "a", "kind": "verse", "from": 1, "to": 3, "energy": 0.3},
                           {"name": "d", "kind": "drop", "from": 3, "to": 11, "energy": 0.9},
                           {"name": "b", "kind": "outro", "from": 11, "to": 17, "energy": 0.3}], **changes)
    out["tracks"][1]["play"][0]["to"] = 11
    return out


def test_a_remix_whose_drops_have_no_tune_is_refused_by_name(tmp_path, song):
    bare = dropped()
    bare["tracks"][1]["play"][0].update({"from": 11, "to": 17})                   # the lead comes in after the drop
    bare["tracks"][4]["play"] = [{"take": [9, 10], "at": 3}]                       # and he sings other words, not the hook
    got = delivery.make(a_run(tmp_path, song, bare), studio=Stood())
    assert not got["ok"] and any(w.startswith("tune in the drops") and "No melody in drop 1" in w for w in got["why"]), got["why"]


def test_the_page_compares_the_hook_with_what_leads_the_strongest_drop(tmp_path, song):
    got = delivery.make(a_run(tmp_path, song, dropped()), studio=Stood())
    assert got["ok"], got["why"]
    folder, page = got["folder"], (got["folder"] / "page.html").read_text(encoding="utf-8")
    assert "Drop 1: a new instrument plays the tune." in page and "In drop 1" in page
    assert seconds(folder / "3_melody_before.mp3") > 6 and seconds(folder / "3_melody_after.mp3") > 6        # never a snippet
    assert page.count('class="note"') > 4 and read_midi((folder / "4_melody_remix.mid").read_bytes())[1]
    assert "4_melody_remix.mid  A minor  120 BPM" in (folder / "5_key_and_tempo.txt").read_text()    # every file is listed


def test_the_singer_s_own_hook_alone_is_delivered_and_said_so(tmp_path, song):
    sung = dropped()
    sung["tracks"] = [t for t in sung["tracks"] if t["name"] not in ("lead", "voice")] + [
        {"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": at} for at in (3, 7)]}]
    got = delivery.make(a_run(tmp_path, song, sung), studio=Stood())
    assert got["ok"], got["why"]
    page = (got["folder"] / "page.html").read_text(encoding="utf-8")
    assert "Drop 1: the singer&#x27;s own hook carries the tune. No instrument plays the tune anywhere." in page
    assert seconds(got["folder"] / "3_melody_after.mp3") > 6


def test_one_bar_out_of_key_is_refused_by_its_bars_though_most_of_the_remix_is_in(tmp_path, song, monkeypatch):
    reader_says(monkeypatch, "E minor", "A minor")
    wrong = score()
    held = lambda *pitches: [[1, 1, 15, p, 0.7] for p in pitches]        # noqa: E731
    wrong["tracks"][3]["play"] = [{"notes": held("A3", "C4", "E4"), "bars": 1, "from": 1, "to": 7},
                                  {"notes": held("Eb4", "F#4", "Bb4"), "bars": 1, "from": 7, "to": 8},
                                  {"notes": held("A3", "C4", "E4"), "bars": 1, "from": 8, "to": 17}]
    got = delivery.make(a_run(tmp_path, song, wrong), studio=Stood())
    why = next((w for w in got["why"] if w.startswith("notes in key")), "")
    assert not got["ok"] and "bars 7-7 (pad" in why, got["why"]


def test_new_notes_tuned_away_from_the_singer_are_refused(tmp_path, song):
    got = delivery.make(a_run(tmp_path, song, score(cents=45)), studio=Stood())
    assert not got["ok"] and any(w.startswith("tuning") and "cents from where the song is" in w for w in got["why"]), got["why"]


def test_a_drop_led_by_the_song_s_own_recording_is_delivered_and_said_so(tmp_path, song):
    own = score()
    own["tracks"][1] = {"name": "own hook", "part": "melody", "role": "lead", "play": [{"take": [3, 5], "at": at} for at in (3, 5, 7)]}
    got = delivery.make(a_run(tmp_path, song, own), studio=Stood())
    assert got["ok"], got["why"]
    said = (got["folder"] / "5_key_and_tempo.txt").read_text()
    assert "Melody shown: the song's own recording" in said and "No new instrument plays the song's hook" not in said, said
    assert (got["folder"] / "3_melody_after.mp3").stat().st_size > 10_000 and (got["folder"] / "4_melody.mid").is_file()
    assert "own recording" in next(c["text"] for c in got["checks"] if c["name"] == "notes")
    page = (got["folder"] / "page.html").read_text(encoding="utf-8")           # one recording: the same notes above and below
    above, below = page.split("<figcaption>Original</figcaption>")[1].split("<figcaption>Remix</figcaption>")
    assert above.split("</svg>")[0].count('class="note"') == below.split("</svg>")[0].count('class="note"') > 0


def test_the_singer_is_shown_over_the_beat_where_the_remix_has_one(tmp_path, song):
    later = score()
    later["tracks"][0]["play"] = [{"pattern": "X...x...x...x...", "from": 9, "to": 17}]          # no drums under the first take
    later["tracks"][-1]["play"] = [{"take": [3, 9], "at": 3}, {"take": [3, 9], "at": 11}]
    got = delivery.make(a_run(tmp_path, song, later), studio=Stood())
    assert got["ok"], got["why"]
    assert json.loads((got["folder"] / "delivery.json").read_text())["chorus"]["from"] >= 9
    assert (got["folder"] / "6_drums_after.mp3").is_file()


def test_a_remix_whose_singer_is_never_over_its_beat_is_refused(tmp_path, song):
    apart = score()
    apart["tracks"][0]["play"] = [{"pattern": "X...x...x...x...", "from": 11, "to": 17}]         # the take ends at bar 9
    got = delivery.make(a_run(tmp_path, song, apart), studio=Stood())
    assert not got["ok"] and any(w.startswith("singer over the beat") for w in got["why"]), got["why"]


def test_a_click_in_any_file(tmp_path, song):
    def spiked(played, s):
        tracks = dict(played.tracks)
        x = np.array(tracks["voice"])
        for at in range(RATE // 2, len(x) - 1, RATE):                  # one a second: whatever stretch is cut holds some
            x[at:at + 2] = [[0.9, 0.9], [-0.9, -0.9]]
        tracks["voice"] = x
        played.tracks = tracks
        return played

    got = delivery.make(a_run(tmp_path, song), studio=Stood(played=spiked))
    assert not got["ok"] and any(w.startswith("clicks") and "singer_over_new_beat" in w for w in got["why"]), got["why"]


def test_without_a_new_instrument_on_the_melody_it_says_so(tmp_path, song):
    bare = score()
    bare["tracks"] = [t for t in bare["tracks"] if t["name"] != "lead"]
    got = delivery.make(a_run(tmp_path, song, bare), studio=Stood())
    assert not got["ok"] and "melody after would be missing" in got["why"][0]


def test_the_wrong_song_folder_is_refused(tmp_path, song):
    got = delivery.make(a_run(tmp_path, song, record={"song": "8"}), song, studio=Stood())
    assert not got["ok"] and "'8'" in got["why"][0]


def test_clicks_are_found_and_drum_hits_are_not():
    t = np.arange(RATE) / RATE
    smooth = 0.5 * np.sin(2 * np.pi * 220 * t).astype(np.float32)
    assert delivery.clicks(smooth, RATE) is None
    broken = smooth.copy()
    broken[RATE // 2] += 0.8
    assert delivery.clicks(broken, RATE) == pytest.approx(0.5, abs=0.001)


def test_a_take_that_mutes_cut_words_does_not_mute_what_was_before(tmp_path, song):
    class Mutes:                          # as ``voice.take`` does: a span cut out of a long phrase comes back nearly silent
        def __init__(self, material):
            self.material = material

        def __getattr__(self, name):
            return getattr(self.material, name)

        def take(self, part, a, b, bpm, **how):
            x = self.material.take(part, a, b, bpm, **how)
            return x * 1e-4 if part == "voice" and b - a < 10 else x

    short = score()
    short["tracks"][-1]["play"] = [{"take": [1, 11], "at": 3}]          # longer than the 8 bars that are shown
    got = delivery.make(a_run(tmp_path, song, short), studio=Stood(material=Mutes))
    assert got["ok"], got["why"]
    before, rate = sf.read(got["folder"] / "6_voice_before.mp3")
    assert np.sqrt(np.mean(before ** 2)) > 0.05


def test_when_only_the_instrument_s_figure_is_played_it_says_so_and_still_gives_the_singer_s_line(tmp_path, song):
    riffed = score()
    riffed["tracks"][1]["play"] = [{"tune": "riff", "from": 3, "to": 9}]
    got = delivery.make(a_run(tmp_path, song, riffed), studio=Stood())
    said = (got["folder"] / "5_key_and_tempo.txt").read_text() if got["ok"] else str(got["why"])
    assert "Melody shown: the instrument's own figure" in said and "no new instrument plays it" in said, said
    assert "hook in this remix" not in said, "the riff's notes are the hook's: it was played under its other name"
    assert [p for _, p in read_midi((got["folder"] / "4_singer_line.mid").read_bytes())[2]] == [69, 72, 76, 74, 72]


def test_a_figure_that_is_the_song_s_hook_and_that_nobody_plays_is_said(delivered):
    said = (delivered[1]["folder"] / "5_key_and_tempo.txt").read_text()
    assert "No new instrument plays the song's hook in this remix." in said and "No instrument figure" not in said, said


def test_a_song_with_only_a_held_chord_is_delivered_and_says_it_has_no_figure(tmp_path):
    folder = tmp_path / "7"
    made_song(folder, figure=False)
    got = delivery.make(a_run(tmp_path, folder), studio=Stood())
    said = (got["folder"] / "5_key_and_tempo.txt").read_text() if got["ok"] else str(got["why"])
    assert got["ok"] and "No instrument figure that returns was read in this song." in said, said
    assert "No new instrument plays" not in said, "the lead plays the sung line, whatever other name it also has"


def test_a_sharp_spot_in_the_song_s_own_sound_is_said_and_does_not_hold_the_delivery(tmp_path, song):
    class Spiked:
        def __init__(self, material):
            self.material, real = material, material.song

            class Song:
                def __getattr__(self, name):                 # all else as the real song has it
                    return getattr(real, name)

                def read(self, part, a, b):
                    x = np.array(real.read(part, a, b), np.float32)
                    if part == "bass" and len(x) > RATE:
                        x[len(x) // 2:len(x) // 2 + 2] = [[0.9, 0.9], [-0.9, -0.9]]
                    return x

            self.song = Song()

        def __getattr__(self, name):
            return getattr(self.material, name)

    got = delivery.make(a_run(tmp_path, song), studio=Stood(material=Spiked))
    assert got["ok"], got["why"]
    assert "the song's own sound has one in 6_bass_before" in next(c["text"] for c in got["checks"] if c["name"] == "clicks")


def test_a_sharp_attack_that_is_no_click_at_its_level_in_the_remix(tmp_path, song):
    def quiet_and_sharp(played, s):
        tracks = dict(played.tracks)
        x = tracks["lead"] * 0.05
        x[len(x) // 2:len(x) // 2 + 2] = [[0.08, 0.08], [-0.08, -0.08]]        # far under a quarter of full scale
        tracks["lead"] = x
        played.tracks = tracks
        return played

    got = delivery.make(a_run(tmp_path, song), studio=Stood(played=quiet_and_sharp))
    assert next(c["ok"] for c in got["checks"] if c["name"] == "clicks"), got["why"]
