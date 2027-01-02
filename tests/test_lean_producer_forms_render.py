"""The five faults the first tool-only remix showed in the form and style tools, each tried on a render (DJAI-683, 712): sounds
that do not exist, takes cut inside singing, a section that plays the song with no take, no bass in verse and break, a hole
at a break. A made song with known singing; everything is measured on numbers, nothing is heard."""
import json
import tomllib

import numpy as np
import pytest

from djai.lean.producer import bass_line, forms, material, render_loud, sound_registry, style_rules, styles, voice_plan
from djai.lean.producer.render import render

RATE, BPM, BARS, BEAT0 = 44100, 120.0, 64, 2205
BEAT = RATE * 60 // 120
FORM, LENGTH, REMIX_BPM = "built drops", "radio", 120     # the song's own tempo: nothing is stretched, the tests stay short


def tone(midi: float, beats: float, level: float = 0.3) -> np.ndarray:
    t = np.arange(int(beats * BEAT)) / RATE
    hz = 440.0 * 2 ** ((midi - 69) / 12)
    x = sum(a * np.sin(2 * np.pi * hz * k * t) for k, a in ((1, 1.0), (2, 0.5), (3, 0.25)))
    return (level * x * np.minimum(1.0, np.minimum(t, t[::-1]) / 0.01)).astype(np.float32)


def track(notes) -> np.ndarray:
    """``notes``: (beat from bar 1, beats, midi[, level])."""
    out = np.zeros(BEAT0 + BARS * 4 * BEAT + RATE // 2, np.float32)
    for at, beats, midi, *level in notes:
        x = tone(midi, beats, *level)
        a = BEAT0 + int(round(at * BEAT))
        out[a:a + len(x)] += x[:len(out) - a]
    return out


def sung() -> list[tuple[float, float, int]]:
    """``(beat, beats, midi)``: lines that start on the third beat and last two bars less a beat; one long stretch with no
    breath (bars 33 to 45); choruses."""
    lines = [b * 4 + 2 for b in (8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 48, 50, 52, 54, 56, 58, 60, 62)]
    notes = [(at + k, 0.9, m) for at in lines for k, m in enumerate((67, 69, 72, 71, 69, 67, 64))]
    notes += [(32 * 4 + 2 + k, 0.96, (67, 69, 71, 72)[k % 4]) for k in range(46)]
    return notes


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    folder = tmp_path_factory.mktemp("store") / "5"
    folder.mkdir()
    chords = [(48, 52, 55), (45, 48, 52)]
    melody = [(bar * 4, 7.9, n + 12, 0.08) for bar in range(0, BARS, 2) for n in chords[(bar // 2) % 2]]
    bass = [(bar * 4 + k, 0.9, chords[(bar // 2) % 2][0] - 12, 0.25) for bar in range(BARS) for k in range(4)]
    clicks = np.zeros(BEAT0 + BARS * 4 * BEAT + RATE // 2, np.float32)
    hit = (np.random.default_rng(1).standard_normal(600) * np.exp(-np.arange(600) / 100) * 0.2).astype(np.float32)
    for k in range(BARS * 4):
        clicks[BEAT0 + k * BEAT:BEAT0 + k * BEAT + 600] += hit
    stereo = {k: np.stack([v, v], 1) for k, v in (("vocals", track(sung())), ("other", track(melody)), ("bass", track(bass)),
                                                  ("drums", clicks))}
    parts = {**stereo, "beat_bass": stereo["drums"] + stereo["bass"]}
    parts["instrumental"] = parts["beat_bass"] + stereo["other"]
    parts["mix"] = parts["instrumental"] + stereo["vocals"]
    for name, x in parts.items():
        np.save(folder / f"{name}.npy", np.clip(np.rint(x / (1.5 / 32767)), -32767, 32767).astype(np.int16))
    labels = (("intro", 0, 8), ("verse", 8, 24), ("chorus", 24, 32), ("verse", 32, 48), ("chorus", 48, 56), ("outro", 56, 64))
    (folder / "song.json").write_text(json.dumps({"no": "5", "bpm": BPM, "beat0": BEAT0, "bars": BARS, "scale": 1.5 / 32767,
                                                  "sections": [{"label": k, "start_bar": a, "end_bar": b} for k, a, b in labels]}))
    (folder / "words.json").write_text(json.dumps([{"start": (BEAT0 + at * BEAT) / RATE + 0.01,
                                                    "end": (BEAT0 + (at + n) * BEAT) / RATE - 0.01, "word": f"w{int(at)}"}
                                                   for at, n, _ in sung()]))
    return material.load(folder)


@pytest.fixture(scope="module")
def plan(song):
    return forms.plan(FORM, song, LENGTH, bpm=REMIX_BPM)


def named(table) -> set[str]:
    """Every sound a style's table names."""
    if isinstance(table, dict):
        own = {n for k, v in table.items() if k in ("sound", "sounds") for n in (v if isinstance(v, list) else [v])}
        return own.union(*(named(v) for v in table.values()))
    return set().union(*(named(v) for v in table)) if isinstance(table, list) else set()


def club_sounds() -> set[str]:
    return named(tomllib.loads((styles.FOLDER / "club.toml").read_text(encoding="utf-8")))


@pytest.fixture(scope="module")
def heard(song, plan):
    """The plan rendered once, whole: the takes as the tool gives them, a kick where the form has one, the bass line, and in
    bar 1 one stroke or note of every synth sound the style names. ``(the render, the names of the bass line's tracks)``."""
    have = sound_registry.sounds()
    score = {"style": "club", "bpm": plan["bpm"], "bars": plan["bars"], "key": "A minor", "bass_line": True,
             "sections": [{k: s[k] for k in ("name", "kind", "from", "to", "energy")} for s in plan["sections"]],
             "tracks": [takes(plan, "voice", lambda p: p == "voice"), takes(plan, "song", lambda p: p != "voice"),
                        {"name": "kick", "sound": "kick.punch",                                # the bass line follows the beat
                         "play": [{"pattern": "X...X...X...X...", "from": s["from"], "to": s["to"]} for s in plan["sections"] if "kick" in s["plays"]]}]}
    written = bass_line.written_out(score, song)
    bass = [t["name"] for t in written["tracks"] if t["name"] not in ("voice", "song", "kick")]
    written["tracks"] += [{"name": n, "sound": n, "play": [{"pattern": "x...x...x...x...", "from": 1, "to": 2} if have[n].kind == "drum" else
                          {"notes": [[1, 1, 8, "A2" if n.startswith("bass.") else "A3"]], "bars": 1, "from": 1, "to": 2}]}
                          for n in sorted(club_sounds()) if have[n].licence == "own synth"]
    with pytest.MonkeyPatch.context() as patch:                   # every claim here is read from the tracks, which the master
        patch.setattr(render_loud, "master", lambda mix, clock, rows, lufs, run, *rest: (mix, {}, [], mix))      # never touches:
        return render(written, song), bass                                                                       # it takes minutes


def takes(plan, name: str, of) -> dict:
    return {"name": name, "part": "voice" if name == "voice" else "melody",
            "play": [bare(t) for s in plan["sections"] for t in s["takes"] if of(t["part"])]}


def bare(take: dict) -> dict:
    """A take of the tool's answer as a score's play: the part belongs to the track."""
    return {k: v for k, v in take.items() if k not in ("part", "highpass")}


def level(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))


def span(out, name: str, s: dict) -> np.ndarray:
    return out.tracks[name][out.at(s["from"]):out.at(s["to"])]


# ---- a sound the style names can be played ----
def test_every_sound_the_club_style_names_exists_and_the_synth_ones_play(heard):
    out, _ = heard
    have = sound_registry.sounds()
    assert club_sounds() and not [n for n in club_sounds() if n not in have]
    assert not [n for n in club_sounds() if have[n].licence == "own synth" and level(out.tracks[n][:out.at(2)]) < -70]


# ---- no take begins or ends inside singing ----
def test_a_sung_stretch_of_the_form_begins_and_ends_where_nobody_sings(plan, heard):
    """The made song's choruses and verse lines have rests between them; bars 33 to 45 are sung without a breath: a take may
    be cut there only when the plan says so."""
    sung_takes = [t["take"] for s in plan["sections"] if s["voice"] in ("verses", "more", "hook-lines") for t in s["takes"]
                  if t["part"] == "voice"]
    assert sung_takes
    said = " ".join(n for n in plan["notes"] if "the singing runs through" in n)
    warned = [w for w in heard[0].report["warnings"] if "the take starts" in w or "the take ends" in w]
    cut = [(a, b) for a, b in sung_takes if any(f"take [{a:g}, {b:g}]" in w for w in warned)]
    assert all(f"song bars {a:g} to {b:g}" in said for a, b in cut), warned
    assert all(32 < a < 46 or 32 < b < 46 for a, b in cut), warned          # only in the stretch without a breath


# ---- a section that plays the song has the song in it ----
def test_every_section_that_plays_the_song_sounds_the_song(plan, heard):
    playing = [s for s in plan["sections"] if "song" in s["plays"]]
    quiet = [s["name"] for s in playing if level(span(heard[0], "song", s)) < -45]
    assert playing and not quiet, quiet


# ---- bass in verse and break ----
def test_the_bass_line_is_heard_in_every_section_that_wants_it(plan, heard):
    out, names = heard
    with_bass = [s for s in plan["sections"] if "bass" in s["plays"]]
    quiet = [s["name"] for s in with_bass if level(sum(span(out, n, s) for n in names)) < -45]
    assert names and {"verse", "break"} <= {s["job"] for s in with_bass} and not quiet, quiet


# ---- no hole where the singer waits ----
def test_a_sung_section_has_no_hole_where_the_singer_waits(plan, heard):
    sung_sections = [s for s in plan["sections"] if "song" in s["plays"] and s["voice"] in ("verses", "more")]
    assert any(min(t["at"] for t in s["takes"] if t["part"] == "voice") > s["from"] for s in sung_sections)      # the case is made
    hop = RATE // 50
    for s in sung_sections:
        x = (span(heard[0], "song", s) + span(heard[0], "voice", s)).mean(axis=1)
        quiet = [float(np.sqrt(np.mean(x[i:i + hop] ** 2))) < 10 ** (-55 / 20) for i in range(0, len(x) - hop, hop)]
        longest = max((len(run) for run in "".join("q" if q else "." for q in quiet).split(".")), default=0)
        assert longest < 20, (s["name"], longest / 50)          # the check "gaps": 0.4 s or more under -55 dBFS


# ---- one count of the kept lyrics ----
def test_the_form_s_count_is_the_voice_plan_s_and_the_check_reads_the_same(song, plan):
    takes_ = [t["take"] for s in plan["sections"] for t in s["takes"] if t["part"] == "voice"]
    assert plan["kept"] == pytest.approx(voice_plan.share(song.song, takes_))
    few = takes_[:1]
    score = {"style": "club", "bpm": plan["bpm"], "bars": plan["bars"], "sections": [], "why": "asked for",
             "tracks": [{"name": "voice", "part": "voice", "play": [{"take": t, "at": 1} for t in few]}]}
    assert f"keeps {voice_plan.share(song.song, few):.0%} of the song's singing" in " ".join(style_rules.faults(score, song))
