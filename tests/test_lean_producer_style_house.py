"""The house style file (DJAI-686): its patterns put through the repository's two drum renderers land where they are written.

Reads the TOML directly, so it runs without the loader; the loader's own checks run when ``producer.styles`` is there.
"""
import tomllib
from pathlib import Path

import numpy as np
import pytest

from djai.lean.booth import drummachine
from djai.lean.generative.compose.events import Arrangement, Note
from djai.lean.generative.compose.render import render
from djai.lean.producer import score

RATE = 44100
HOUSE = tomllib.loads((Path(score.__file__).parent / "styles" / "house.toml").read_text(encoding="utf-8"))
VARIANTS = {"piano": (124, 0.14), "tech": (126, 0.12), "slap": (124, 0.0), "deep": (122, 0.16)}    # bpm, swing
VOICE = {"kick": "kick", "clap": "clap", "snare": "snare", "hat": "hat", "open": "ohat", "perc": "shaker"}
MACHINE = {"kick": "kick", "clap": "clap", "snare": "snare", "hat": "hat", "open": "open", "perc": "hat"}


def family(sound: str) -> str:
    """The kind of hit a named sound makes, for the two drum renderers the patterns are timed with."""
    if sound in ("kit.house_openhat", "hat.open"):
        return "open"
    for kind in ("kick", "clap", "snare", "hat"):
        if sound.startswith((f"kit.house_{kind}", f"{kind}.")) and sound != "snare.rim":
            return kind
    return "perc"


# the composer's render takes about a second a pattern: a few here, among them every sound and swing
FEW = {"piano: pickup", "piano: sixteenths", "piano: tambourine", "tech: shuffle", "tech: conga", "tech: half open",
       "slap: double", "deep: between", "deep: soft open", "slap: breath"}


def expected(pattern: str, bpm: float, swing: float) -> np.ndarray:
    """Seconds of each written hit: 16 steps a bar, the even sixteenths (2nd, 4th, ...) ``swing`` sixteenths late."""
    step = 60.0 / bpm / 4
    return np.array([(16 * bar + s + swing * (s % 2)) * step for bar, s, _ in score.hits(pattern)])


def onset_errors(mono: np.ndarray, times: np.ndarray) -> np.ndarray:
    """Seconds between each written time and the first sample near it that stands out: a fifth of the hit's peak, and above
    whatever the hit before is still sounding."""
    out = []
    for t in times:
        a = max(int((t - 0.012) * RATE), 0)
        seg = np.abs(mono[a:int((t + 0.030) * RATE)])
        peak = seg[int(t * RATE) - a:].max()
        assert peak > 0.01, f"nothing at {t:.3f} s"
        ringing = seg[:int(0.006 * RATE)].max() if a else 0.0
        out.append((a + int(np.argmax(seg > max(0.2 * peak, 1.3 * ringing)))) / RATE - t)
    return np.array(out)


def taken(drum: dict) -> tuple[int, float]:
    return VARIANTS.get(drum["name"].split(":")[0], (124, 0.12))


@pytest.mark.parametrize("drum", [d for d in HOUSE["drums"] if d["name"] in FEW], ids=lambda d: f"{d['role']}-{d['name']}")
def test_the_composer_plays_every_hit_where_it_is_written(drum):
    bpm, swing = taken(drum)
    pattern = drum["pattern"]
    bars = pattern.count("|") + 1
    notes = [Note("drums", 16 * b + s, 1, 36, v, VOICE[family(drum["sound"])]) for b, s, v in score.hits(pattern)]
    mix = render(Arrangement(16 * bars, bpm, style="house", swing=swing, notes=notes, energy=[0.8] * bars)).mix
    # ghosts lie under the tail and the room of the louder hits and cannot be picked out here; the drum machine has them all
    clear = np.array([v > score.HITS["g"] for _, _, v in score.hits(pattern)])
    late = onset_errors(mix.mean(axis=1), expected(pattern, bpm, swing)[clear])
    assert np.abs(late).max() < 0.005, late    # the composer loosens drums but the kick by up to 1.5 ms


@pytest.mark.parametrize("drum", HOUSE["drums"], ids=lambda d: f"{d['role']}-{d['name']}")
def test_the_drum_machine_agrees(drum):
    bpm, swing = taken(drum)
    for bar, row in enumerate(drum["pattern"].split("|")):
        plain = "".join("." if c == "." else "x" for c in row)
        audio = drummachine.render({MACHINE[family(drum["sound"])]: plain}, bpm, 1, 0.5 + swing / 2)
        late = onset_errors(audio.mean(axis=1), expected(plain, bpm, swing))
        assert np.abs(late).max() < 0.003, (bar, late)


def test_four_of_each_kind_and_something_of_its_own_for_each_variant():
    by_sound = {}
    for d in HOUSE["drums"]:
        if not d.get("fill"):
            kind = {"clap": "snare"}.get(family(d["sound"]), family(d["sound"]))
            by_sound.setdefault(kind, set()).add(d["pattern"])
    assert all(len(by_sound[k]) >= 4 for k in ("kick", "snare", "hat", "open", "perc")), by_sound
    assert sum(bool(d.get("fill")) for d in HOUSE["drums"]) >= 4
    for variant in VARIANTS:
        for what in (HOUSE["drums"], HOUSE["bass"]["patterns"], HOUSE["arrangements"]):
            assert any(x["name"].startswith(variant + ":") for x in what), variant


def test_each_variant_has_its_table_and_it_says_what_the_patterns_are_tried_at():
    assert set(HOUSE["variants"]) == set(VARIANTS)
    for name, (bpm, swing) in VARIANTS.items():
        table = HOUSE["variants"][name]
        assert (table["tempo"]["usual"], table["swing"]["usual"]) == (bpm, swing), name
        assert table["tempo"]["low"] <= bpm <= table["tempo"]["high"]


def test_the_moving_bass_stays_out_of_the_kicks_way():
    for clip in HOUSE["bass"]["patterns"]:
        if "held" in clip["name"]:
            continue
        for bar, step, length, degree, _ in clip["notes"]:
            assert (step - 1) % 4, (clip["name"], bar, step, "starts on a kick")
            assert step + length <= (step - 1) // 4 * 4 + 5, (clip["name"], bar, step, "rings into the next kick")


def test_the_loader_takes_it():
    styles = pytest.importorskip("djai.lean.producer.styles")
    if not hasattr(styles, "problems"):
        pytest.skip("styles.py, the club builder's loader, is not here yet: only the folder of style files")
    assert styles.problems("house") == []
    house = styles.style("house")
    assert "piano: push" in styles.manual("house")
    for x in (*house.drums, *house.bass["patterns"], *house.chords["patterns"], *house.arrangements):
        assert x.variant == next((v for v in VARIANTS if x.name.startswith(v + ":")), ""), x.name
    for a in house.arrangements:    # each variant stands on its own patterns and the shared ones
        for section in a.sections:
            for role in set(section.roles) & {"kick", "snare", "hats", "percussion", "bass", "chords"}:
                assert house.patterns(role, section.energy, a.variant), (a.name, section.kind, role)


def test_the_forms_stand_in_the_order_of_the_rule():
    """Every form that builds before each drop, the nearest to example set 1 first; equals keep the forms file's order."""
    forms = pytest.importorskip("djai.lean.producer.forms")
    if not hasattr(forms, "NEAREST"):
        pytest.skip("the forms here have no distance to example set 1 yet")
    bpm = HOUSE["tempo"]["usual"]
    far = {}
    for name in forms.names():
        parts = forms.adapt(forms.form(name))
        runs = [k for k, s in enumerate(parts) if forms.JOBS[s.job] == "drop" and (not k or forms.JOBS[parts[k - 1].job] != "drop")]
        if all(k and parts[k - 1].job == "build" and parts[k - 1].bars >= forms.BUILD_LEAST for k in runs):
            intro, after, _ = forms.drop_time(parts, bpm)
            far[name] = abs(intro - forms.NEAREST[0]) + abs(after - forms.NEAREST[1])
    assert HOUSE["forms"] == sorted(far, key=far.get)
