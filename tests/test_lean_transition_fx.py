"""Set-level transition effects (djai.lean.transition_fx) and the critic's monotony check.

These establish software behaviour on synthetic signals (rules, variety, every effect
ending exactly on the downbeat at any tempo frame), not how the effects sound. No
sample library is needed: voices are synthesized when ``$DJAI_SOUND_LIB`` is unset.
"""
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import transition_fx as T
from djai.lean.ears import fxcheck
from djai.lean.mix import Deck, plan, render

RATE = 16000     # covers fills.BARK_EDGES; the rules do not depend on the rate
ALL_TYPES = sorted(T.FAMILY)


@pytest.fixture(autouse=True)
def no_library(monkeypatch):
    monkeypatch.delenv("DJAI_SOUND_LIB", raising=False)


def _deck(name, bpm=124.0, lufs=-12.0, key="8A", **info):
    return SimpleNamespace(name=name, bpm=bpm, bpm_out=None,
                           info={"lufs_after_trim": lufs, "camelot": key, **info})


def _set(n, seed=0, **kw):
    rng = np.random.default_rng(seed)
    return [_deck(f"s{seed}_{k}", float(rng.uniform(90, 140)), float(rng.uniform(-16, -9)),
                  f"{rng.integers(1, 13)}{'AB'[rng.integers(2)]}", **kw) for k in range(n)]


def _music(frames, seed=0):
    x = np.random.default_rng(seed).standard_normal((frames, 2)).astype(np.float32) * 0.1
    x[:: RATE // 2] += 0.5
    return x


# --- the choice ------------------------------------------------------------ #

@pytest.mark.parametrize("seed", range(40))
def test_no_back_to_back_repeats(seed):
    types = [r["type"] for r in T.plan_transitions(_set(16, seed))]
    assert all(a != b for a, b in zip(types, types[1:]))


def test_deterministic_for_a_set():
    a = T.plan_transitions(_set(12, 3))
    assert a == T.plan_transitions(_set(12, 3))
    assert [r["type"] for r in a] != [r["type"] for r in T.plan_transitions(_set(12, 4))]


@pytest.mark.parametrize("seed", range(10))
def test_a_set_has_variety_and_no_type_dominates(seed):
    types = [r["type"] for r in T.plan_transitions(_set(12, seed))]
    assert len(set(types)) >= 5
    assert max(types.count(t) for t in types) <= 4


@pytest.mark.parametrize("seed", range(10))
def test_scratches_stay_rare(seed):
    types = [r["type"] for r in T.plan_transitions(_set(18, seed))]
    assert types.count("scratch") <= 18 // T.SCRATCH_EVERY


@pytest.mark.parametrize("step,rule", [(4.0, "rise"), (-4.0, "drop"), (0.5, "level")])
def test_energy_step_picks_from_its_rule_row(step, rule):
    for s in range(20):
        ds = [_deck(f"a{s}", lufs=-14.0), _deck(f"b{s}", lufs=-14.0 + step)]
        r = T.plan_transitions(ds)[0]
        assert r["rule"] == rule and r["type"] in T.RULES[rule] and r["energy_step_lu"] == step


def test_a_drop_never_builds_with_a_roll():
    assert not {t for t in T.RULES["drop"] if T.FAMILY[t] == "roll"}


def test_tempo_cut_uses_the_cut_row():
    ds = [_deck("a", lufs=-14.0), _deck("b", lufs=-8.0)]
    r = T.plan_transitions(ds, [True])[0]
    assert r["rule"] == "cut" and r["type"] in T.RULES["cut"]


@pytest.mark.parametrize("keys", [("8A", "2B"), (None, "8A")], ids=["clash", "unknown"])
def test_no_pitched_riser_on_a_key_clash(keys):
    for s in range(60):
        ds = [_deck(f"a{s}", key=keys[0]), _deck(f"b{s}", key=keys[1])]
        assert T.plan_transitions(ds)[0]["type"] != "tonal_riser"


def test_never_doubles_the_incoming_cue_fill():
    fill = {"djedit": {"joins": [{"kind": "intro->chorus_copy", "fill": {"kind": "clap_roll+sweep"}}]}}
    for s in range(60):
        ds = [_deck(f"a{s}", lufs=-14.0), _deck(f"b{s}", lufs=-9.0, **fill)]
        r = T.plan_transitions(ds)[0]
        assert r["incoming_cue_fill"] == "clap_roll+sweep"
        assert r["type"] not in ("clap_roll", "roll+sweep") and "clap_roll" in r["avoid"]


@pytest.mark.parametrize("name,etype", [("snare_roll", "snare_roll"), ("scratch:tear", "scratch"),
                                        ("reverse:rev__x", "reverse"), ("whoosh_air", "whoosh"),
                                        ("combo_dark", "tonal_riser"), ("rev_cymbal", "reverse")])
def test_effect_type_of_a_reported_name(name, etype):
    assert T.effect_type(name) == etype


# --- rendered and placed: DJAI-058 at any tempo frame ------------------------ #

FRAMES = [  # (id, bar frames, beats per bar): the outgoing song's own last bar
    ("95bpm", int(4 * 60 / 95 * RATE), 4),
    ("half_time_72_in_144", int(4 * 60 / 72 * RATE), 4),   # 2 fast bars, 4 of its own beats
    ("double_time_144", int(4 * 60 / 144 * RATE), 4),
    ("three_four", int(3 * 60 / 120 * RATE), 3),
]


def _rz(etype, name, bar_n, bpb, end, music):
    row = {"join": 0, "type": etype, "name": name, "avoid": [], "seed": 5}
    ref = music[end - 2 * bar_n:end - bar_n]
    pcm, name, meta = T.render_effect(etype, name, bar_n, bpb, RATE, 5, ref)
    return {"pcm": pcm, "end": end, "bar_n": bar_n, "grid_bar": bar_n, "grid_beats": bpb, "bpb": bpb, "rdb": 0.0, "preset": name, "seed": 0,
            "ref": ref, "join": 0, "fx": {**row, "name": name}, "fx_meta": meta}


@pytest.mark.parametrize("etype", ALL_TYPES)
@pytest.mark.parametrize("fid,bar_n,bpb", FRAMES, ids=[f[0] for f in FRAMES])
def test_every_effect_ends_on_the_downbeat_with_nothing_after(etype, fid, bar_n, bpb):
    name = T.SWEEPS[etype][0] if etype in T.SWEEPS else etype
    end = 5 * bar_n
    music = _music(end + 2 * bar_n)
    rz = _rz(etype, name, bar_n, bpb, end, music)
    pcm = rz["pcm"]
    assert 0 < len(pcm) <= bar_n and np.abs(pcm[-1]).max() == 0.0
    out = music.copy()
    row = T.place_join_effect(out, rz, RATE)
    assert row["effect"]["type"] in T.FAMILY and row["effect"]["end_s"] == round(end / RATE, 2)
    assert np.array_equal(out[end:], music[end:])                 # no energy at or after the one
    a0, added = row["added"]
    assert a0 + len(added) == end and np.abs(added[-1]).max() == 0.0
    assert np.abs(added).max() > 0.0                              # it did place something
    start = end - np.flatnonzero(np.abs(added[::-1]).max(axis=1) > 0)[-1] - 1
    assert start >= end - bar_n                                   # at most its last native bar


def test_roll_length_follows_the_clock_not_the_bar_count():
    _, _, fast = T.render_effect("snare_roll", "snare_roll", int(4 * 60 / 140 * RATE), 4, RATE, 1, None)
    _, _, slow = T.render_effect("snare_roll", "snare_roll", int(4 * 60 / 72 * RATE), 4, RATE, 1, None)
    assert fast["length_beats"] == 4.0 and slow["length_beats"] == 2.0


def test_scratch_is_tempo_locked_to_the_song():
    for bpm in (80, 140):
        bar_n = int(4 * 60 / bpm * RATE)
        pcm, name, meta = T.render_effect("scratch", "scratch", bar_n, 4, RATE, 2, None)
        assert name.split(":")[1] in T.SCRATCH_STYLES and meta["length_beats"] == 2.0
        assert abs(len(pcm) - bar_n / 2) <= 1


def test_library_sounds_must_be_cc0():
    e = lambda lic: SimpleNamespace(license=lic, uncertain=False, duration_s=1.0, centroid_hz=3000.0,   # noqa: E731
                                    tags=("reversed_cymbal",), source="x", name=lic)
    lib = SimpleNamespace(entries_for=lambda c: [e("CC-BY-4.0"), e("CC0-1.0"), e("CC-BY-NC-4.0")])
    assert [x.license for x in T._cc0(lib, "snare")] == ["CC0-1.0"]


def test_fallback_keeps_the_neighbours_types():
    bar_n, end = int(4 * 60 / 95 * RATE), 5 * int(4 * 60 / 95 * RATE)
    music = _music(end + bar_n)
    rz = _rz("tom_roll", "tom_roll", bar_n, 4, end, music)
    rz["fx"]["avoid"] = ["snare_roll", "reverse", "sucker", "uplifter"]     # nothing left but the choice
    assert T.place_join_effect(music.copy(), rz, RATE)["effect"]["type"] == "tom_roll"


def _render_deck(name, bpm, nbars, exit_bar=None, lufs=-12.0):
    bar = int(round(8000 * 240 / bpm))
    frames = [k * bar for k in range(nbars + 1)]
    pcm = (np.random.default_rng(nbars).standard_normal((frames[-1], 2)) * 0.1).astype(np.float32)
    return Deck(name=name, mix=pcm, vocals=np.zeros_like(pcm), bar_frames=frames, bpm=bpm, beats_per_bar=4,
                exit_bar=exit_bar, info={"choruses": [], "lufs_after_trim": lufs})


@pytest.mark.parametrize("bpms", [(124, 126, 128), (72, 140, 144)], ids=["direct", "half_double"])
def test_render_reports_one_effect_per_join_and_keeps_the_echo_out(tmp_path, bpms):
    ds = [_render_deck("a", bpms[0], 50, 40), _render_deck("b", bpms[1], 50, 40, -9.0), _render_deck("c", bpms[2], 40)]
    p = plan(ds, overlap=8, rate=8000)
    rep = render(ds, p, tmp_path, rate=8000)
    ev = [e for e in rep["events"] if e["event"] == "echo_out_and_riser"]
    fx = rep["transition_fx"]
    assert len(ev) == 2 == len(fx)
    assert [f["sound"] for f in fx] == [e["riser"] for e in ev]
    assert fx[0]["type"] != fx[1]["type"] or fx[0]["chosen"] != fx[0]["type"]
    for f, e in zip(fx, ev):      # ends where the outgoing song's last native bar ends
        assert f["end_s"] == pytest.approx(e["output_s"] + e["bar_s"], abs=0.01)


# --- the critic ------------------------------------------------------------ #

def _ctx(names):
    ev = [{"event": "echo_out_and_riser", "riser": n, "output_s": 60.0 * (k + 1), "bar_s": 2.0, "deck": str(k)}
          for k, n in enumerate(names)]
    return SimpleNamespace(report={"events": ev}, notes=[])


def test_critic_is_quiet_on_a_varied_set_and_records_the_variety():
    ctx = _ctx(["uplifter", "snare_roll", "whoosh_air", "reverse:x", "scratch:baby", "clap_roll"])
    assert fxcheck._monotony(ctx) == []
    assert "6 joins, 6 effect types" in ctx.notes[0]


def test_critic_flags_back_to_back_lightly():
    f = fxcheck._monotony(_ctx(["whoosh_air", "whoosh_pass_by", "snare_roll", "reverse:x"]))
    assert [x.code for x in f] == ["fx_monotony"]
    assert f[0].evidence["joins_in_a_row"] == 2 and f[0].severity == pytest.approx(0.2)
    assert f[0].time_s == 120.0 and not f[0].fix.get("action")     # nothing a re-render could change


def test_critic_counts_presets_as_their_family():
    f = fxcheck._monotony(_ctx(["up_white_bp_tight", "up_dark_bp", "up_white_hp_open"]))
    assert {x.evidence["type"] for x in f} == {"uplifter"}
    assert all(x.severity <= 0.4 for x in f)                       # 3 joins: a note, not a block


def test_critic_blocks_only_when_a_long_set_never_changes():
    f = fxcheck._monotony(_ctx(["whoosh_air"] * 8))
    assert max(x.severity for x in f) >= 0.5                       # report.BLOCK, confidence 1
    assert all(x.confidence == 1.0 for x in f)
    mixed = fxcheck._monotony(_ctx(["whoosh_air", "snare_roll"] * 4))
    assert mixed == []                                             # 50 % is not "too many"


def test_critic_needs_two_joins():
    assert fxcheck._monotony(_ctx(["whoosh_air"])) == []


def test_reversed_crash_stops_on_the_one_through_a_fade(monkeypatch):
    """The file's lead-in, reversed, is silence after the crash's attack: the swell must not stop
    23 ms before the bar line, and its hard stop must not click."""
    rate, bar_n = 44100, 88200
    n = 60000
    swell = np.random.default_rng(0).standard_normal((n, 2)) * (np.arange(n) / n)[:, None] ** 2
    x = np.vstack((swell, np.zeros((1000, 2))))
    lib = SimpleNamespace(load=lambda e, r: x)
    monkeypatch.setattr(T, "_cc0", lambda *a, **k: [SimpleNamespace(name="crash")])
    pcm, name = T._reverse(bar_n, 4, rate, 0, lib)
    assert name == "reverse:crash" and len(pcm) == bar_n
    level = lambda a, b: float(np.sqrt(np.mean(np.square(pcm[a:b]))))
    assert level(bar_n - 1500, bar_n - 500) > 0.1 * float(np.abs(pcm).max())    # still swelling at the one
    assert np.abs(pcm[-5:]).max() < 0.02 * float(np.abs(pcm).max())             # and gone on it
    assert level(bar_n - 50, bar_n) < 0.1 * level(bar_n - 491, bar_n - 441)         # a fade, not a stop
