"""The Afro house style file (DJAI-685): what the brief asks it to hold, and that its patterns put the hits where they say when
the repository's two drum renderers play them. The second half measures positions only; nobody has heard any of it."""
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.booth import drummachine
from djai.lean.generative.compose import synth
from djai.lean.generative.compose.events import Arrangement, Note
from djai.lean.generative.compose.render import render
from djai.lean.producer import examples, score, style_rules, styles

RATE = drummachine.SAMPLE_RATE
BPM, SWING = 122, 0.12
SWUNG = ("kit.afro_shaker", "kit.afro_hat", "snare.rim")     # these and the hand percussion come late on the second sixteenth; kick, clap, open hat stay straight
SWUNG_DRUMS = {"darbuka three three two", "darbuka answer", "drum reply at the turn"}     # hand drum patterns that swing with them
HAND = {"wood three three two", "wood three against four", "son clave", "tambourine on the kick", "sparse wood", "block answer"}


@pytest.fixture(scope="module")
def afro():
    return styles.style("afro_house")


def group(p) -> str:
    if p.role == "hats":
        return "shaker" if p.sound == "kit.afro_shaker" else "hats"
    if p.role == "percussion":
        return "hand" if p.name in HAND else "hand drums"
    return {"kick": "kick", "snare": "clap and rim"}[p.role]


def test_at_least_four_variants_of_each_kind_of_drum_and_fills(afro):
    plain = [p for p in afro.drums if not p.fill]
    for kind in ("kick", "clap and rim", "hats", "shaker", "hand drums", "hand"):
        assert len({p.pattern for p in plain if group(p) == kind}) >= 4, kind
    assert {p.role for p in afro.drums if p.fill} == set(styles.DRUMS)
    assert {a.name.split(":")[0] for a in afro.arrangements} == {"vocal", "melodic", "tribal", "arabic", "club"}
    assert all(a.variant == a.name.split(":")[0] for a in afro.arrangements)
    for kind in ("vocal", "melodic", "tribal", "arabic", "club"):     # each kind keeps a choice: its own patterns and the shared ones
        for role in styles.DRUMS:
            assert len(afro.patterns(role, 0.9 if kind != "melodic" else 0.5, kind)) >= 2, (kind, role)


def test_the_default_stands_and_the_arabic_kind_is_chosen_apart(afro):
    arabic, club = styles.style("afro_house", "arabic"), styles.style("afro_house", "club")
    assert afro.tempo.usual == 122 and arabic.tempo.usual == 118 < club.tempo.usual
    assert arabic.lufs < afro.lufs and arabic.balance["lead"] > afro.balance["lead"]


def test_the_arabic_drop_leaves_the_fourth_and_twelfth_sixteenth_empty(afro):
    drop = [p for p in afro.drums if p.variant == "arabic" and p.energy[0] >= 0.8]
    assert {p.role for p in drop} == {"hats", "percussion"} and len(drop) >= 3
    for p in drop:
        assert not {s for _, s, _ in score.hits(p.pattern)} & {3, 11}, p.name
    bass = next(c for c in styles.style("afro_house", "arabic").bass["patterns"] if c.name == "three and a rest")
    assert sorted(n[1] for n in bass.notes) == [1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15]


def test_the_afro_example_keeps_the_rules_of_its_style():
    """On a song whose riff is played on the melody part at song bars 41 and 57, as the club example's song."""
    the = examples.example("afro_house")
    figure = SimpleNamespace(part="melody", bars=4, where=[41, 57], from_=41)
    song = SimpleNamespace(bars=80, bpm=118.0, parts=examples.SONG["parts"], tunes={"riff": figure, "hook": figure},
                           kept=lambda ranges: {"lines": 0.9})
    assert style_rules.faults(the, song) == []


@pytest.mark.parametrize("facts, first", [
    ({"bpm": 108, "maqam": True, "sung_share": 0.6}, "arabic"),
    ({"bpm": 128, "maqam": True, "sung_share": 0.2}, "club"),              # fast and little sung: not the long sung form
    ({"bpm": 110, "maqam": False, "sung_share": 0.6}, "vocal"),
    ({"bpm": 112, "maqam": True, "sung_share": 0.2, "hand_drums": True}, "tribal"),
])
def test_the_kind_is_chosen_from_the_song(facts, first):
    found = styles.propose_variant("afro_house", styles.song_facts(facts))
    assert found[0][0] == first and found[0][1] and len(found) == 2, found


# what the studio read from store songs 66, 99 and 100 (1 January 2027): numbers only; none reads as a maqam
@pytest.mark.parametrize("facts, second", [
    ({"bpm": 125, "maqam": False, "sung_share": 0.76, "energy": 0.87}, "club"),     # store song 66
    ({"bpm": 124, "maqam": False, "sung_share": 0.81, "energy": 0.38}, "club"),     # store song 99
    ({"bpm": 118, "maqam": False, "sung_share": 0.77, "energy": 0.22}, "arabic"),   # store song 100: second on tempo and singing alone
])
def test_the_kind_of_the_three_reference_songs(facts, second):
    found = styles.propose_variant("afro_house", styles.song_facts(facts))
    assert [v for v, _ in found] == ["vocal", second], found


def test_the_arabic_kind_is_worth_choosing():
    """Recorded hand drums, a bass that runs under the singer 4 to 6 dB under the drop's, the song's own instruments forward."""
    arabic, usual = styles.style("afro_house", "arabic"), styles.style("afro_house")
    hands = [p for p in arabic.drums if p.variant == "arabic" and p.role == "percussion"]
    assert len(hands) >= 4 and all(p.sound.startswith(("hit.darbuka", "hit.frame")) for p in hands), [p.sound for p in hands]
    bass = {c.name: c for c in arabic.bass["patterns"]}
    running, drop = bass["running under"], bass["three and a rest"]
    assert running.energy[1] < 0.8 <= drop.energy[0]
    assert {n[1] for n in running.notes} >= {1, 3, 5, 7, 9, 11, 13, 15}
    under = 30 * np.log10(max(n[4] for n in running.notes) / max(n[4] for n in drop.notes))     # level goes with velocity ** 1.5
    assert -6 <= under <= -4, under
    assert arabic.balance["song"] > usual.balance["song"]


def test_the_layers_leave_each_other_room(afro):
    by = {p.name: p for p in afro.drums}

    def steps(name, bar=0):
        bars = by[name].pattern.split("|")
        return {s for s, c in enumerate(bars[bar % len(bars)]) if c != "."}

    for call, answer in (("conga low call", "conga high answer"), ("conga low call", "bongo reply"), ("conga low call", "darbuka answer")):
        for bar in (0, 1):
            assert not steps(call, bar) & steps(answer, bar), (call, answer)
    for name in ("conga low call", "conga high answer", "low tom second bar"):     # S2: low drums keep off the kick
        for bar in (0, 1):
            assert not steps(name, bar) & steps("four", bar), name


def test_the_cycle_of_three_comes_back_on_the_one(afro):
    at = [16 * b + s for b, s, _ in score.hits(next(p for p in afro.drums if p.name == "wood three against four").pattern)]
    assert at == list(range(0, 48, 3))


def expected(pattern: str, swing: float) -> list[float]:
    """Seconds of every hit at BPM."""
    step = 60 / BPM / 4
    return [(16 * bar + s + swing * (s % 2)) * step for bar, s, _ in score.hits(pattern)]


def found_in(audio: np.ndarray, hit: np.ndarray, most: int) -> list[float]:
    """Where copies of ``hit`` lie in ``audio``: the best match is taken out again until nothing is left."""
    left, out, size = audio.copy(), [], len(audio) + len(hit)
    for _ in range(most):
        match = np.fft.irfft(np.fft.rfft(left, size) * np.conj(np.fft.rfft(hit, size)), size)[:len(left)]
        at = int(np.argmax(match))
        n = min(len(hit), len(left) - at)
        gain = match[at] / np.dot(hit[:n], hit[:n])
        if gain * np.abs(hit).max() < 0.05:
            break
        left[at:at + n] -= gain * hit[:n]
        out.append(at / RATE)
    return sorted(out)


def test_the_drum_machine_puts_every_pattern_where_it_is_written(afro):
    lane = {"kick": "kick", "snare": "clap", "hats": "hat", "percussion": "tek"}
    worst = 0.0
    for p in afro.drums:
        swing = SWING if p.sound in SWUNG or p.sound.startswith("perc.") or p.name in SWUNG_DRUMS else 0.0
        name = lane[p.role]
        rows = ["".join("x" if c != "." else "." for c in bar) for bar in p.pattern.split("|")]     # it has no o and g
        audio = np.concatenate([drummachine.render({name: row}, BPM, 1, 0.5 + swing / 2) for row in rows])[:, 0]
        want = expected(p.pattern, swing)
        got = found_in(audio, drummachine.hit(name), len(want))
        # a hit swung past the end of a one-bar render is cut short, not moved
        assert len(got) == len(want), (p.name, got, want)
        worst = max(worst, max(abs(a - b) for a, b in zip(got, want)))
    assert worst < 0.001, worst


def onsets(x: np.ndarray, near: list[float]) -> np.ndarray:
    """The steepest rise of the level (2 ms windows) within 25 ms of each place."""
    power = np.convolve(x ** 2, np.ones(88) / 88)[:len(x)]
    rise = np.diff(np.sqrt(np.maximum(power, 0.0)), prepend=0.0)
    found = []
    for t in near:
        a = max(0, int((t - 0.025) * RATE))
        found.append((a + int(np.argmax(rise[a:int((t + 0.025) * RATE)]))) / RATE)
    return np.array(found)


def test_the_composer_plays_a_groove_of_the_style_in_time(afro):
    """The composer's renderer has its own voices, a room, and moves hits by up to 1.5 ms on purpose."""
    groove = {"kick": "four", "rim": "rim backbeat", "shaker": "shaker rolling", "perc_hi": "conga high answer", "perc_lo": "conga low call"}
    by, report = {p.name: p for p in afro.drums}, {}
    for voice, name in groove.items():
        swing = 0.0 if voice == "kick" else SWING
        pattern = "|".join([by[name].pattern] * 4)
        notes = [Note("drums", 16 * bar + s, 1, 36, v, voice) for bar, s, v in score.hits(pattern)]
        out = render(Arrangement(64, BPM, style="afro_house", swing=swing, notes=notes), mix_balance=False, seed=1)
        want = expected(pattern, swing)
        one = synth.drum_hit("afro_house", voice, 0, RATE)
        one = one if one.ndim == 1 else one.mean(axis=1)
        late = onsets(np.concatenate([np.zeros(RATE), one]), [1.0])[0] - 1.0        # the voice's own slow start
        error = onsets(out.mix.mean(axis=1).astype(float), [t + late for t in want]) - late - np.array(want)
        report[voice] = float(np.median(np.abs(error)) * 1000)
        assert np.percentile(np.abs(error), 90) < 0.006, (voice, np.round(error * 1000, 1))
    assert max(report.values()) < 4.0, report


def test_afro_house_offers_as_many_drop_ideas_as_the_other_dance_styles():
    """A form that opens on the hook and one whose first drop is sung and second played, beside the two it had."""
    names = styles.style("afro_house").forms
    assert {"opens on the hook", "sung drop, then played drop"} <= set(names)
    assert len({styles.forms.form(n).drop for n in names}) >= 3
    for name in names:
        sections = styles.forms.form(name).sections
        builds = [s for s in sections if s.job == "build"]
        assert builds and all(s.bars >= 8 for s in builds), name
        assert len({s.build_kind for s in builds}) >= 2, name
        drops = [k for k, s in enumerate(sections) if s.job.startswith("drop") and not sections[k - 1].job.startswith(("drop", "turn"))]
        assert all(sections[k - 1].job == "build" for k in drops), name
