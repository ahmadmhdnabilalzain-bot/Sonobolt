"""The symbolic composer and its built-in renderer: events are on the grid, in key, varied, and deterministic. No network, no weights."""
from __future__ import annotations

import dataclasses
import json

import numpy as np
import pytest
from scipy.signal import resample_poly

from djai.lean import grid as engine_grid
from djai.lean.generative import gridlock
from djai.lean.generative.compose import STYLES, Arrangement, Conditioning, compose, generate, parse_key, render
from djai.lean.generative.compose.composer import energy_curve
from djai.lean.generative import compose as compose_pkg
from djai.lean.generative.leadsheet import LeadSheet, chord_pitch_classes, from_text_chords
from djai.lean.music import chords as ch

RATE = 44100


def bar_signature(arr: Arrangement, track: str, bar: int):
    return tuple(sorted((n.step % arr.steps_per_bar, n.voice, n.pitch) for n in arr.bar_notes(track, bar)))


# ---- the event list ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("style", STYLES)
def test_every_style_composes_a_checked_multitrack_arrangement(style):
    arr = compose(Conditioning(style=style, bars=16, seed=3))
    arr.check()
    assert arr.n_steps == 16 * 16 and arr.bars == 16
    assert {"drums", "bass", "chords"} <= set(arr.tracks())
    assert all(0 <= n.step < arr.n_steps for n in arr.notes)
    assert len(arr.energy) == 16 and arr.sections[0][0] == 0


@pytest.mark.parametrize("style", STYLES)
def test_sixteen_bars_are_not_one_bar_repeated(style):
    arr = compose(Conditioning(style=style, bars=16, seed=5))
    drums = {bar_signature(arr, "drums", b) for b in range(16)}
    bass = {bar_signature(arr, "bass", b) for b in range(16)}
    chords = {bar_signature(arr, "chords", b) for b in range(16)}
    assert len(drums) >= 4, "drums repeat too much"
    assert len(bass) >= 3 and len(chords) >= 3
    assert any(n.voice == "riser" for n in arr.track("fx")) or any(n.voice == "downlifter" for n in arr.track("fx"))
    assert len({round(e, 2) for e in arr.energy}) >= 6


def test_a_phrase_end_has_a_fill_and_a_build_has_a_riser_then_a_crash_and_impact():
    arr = compose(Conditioning(style="house", bars=16, seed=2))
    fx = arr.track("fx")
    risers = [n for n in fx if n.voice == "riser"]
    assert risers and all(r.step % arr.steps_per_bar == 0 for r in risers)
    drop = risers[0].step + risers[0].length
    assert any(n.voice == "impact" and n.step == drop for n in fx)
    assert any(n.voice == "crash" and n.step == drop for n in arr.track("drums"))
    busy = [len(arr.bar_notes("drums", b)) for b in range(16)]
    assert max(busy) > np.median(busy)


def test_same_seed_same_arrangement_other_seed_other_arrangement():
    a = compose(Conditioning(style="tech-house", bars=16, seed=11))
    b = compose(Conditioning(style="tech-house", bars=16, seed=11))
    c = compose(Conditioning(style="tech-house", bars=16, seed=12))
    assert a.dumps() == b.dumps() and a.dumps() != c.dumps()


def test_switching_a_layer_off_does_not_change_the_others():
    full = compose(Conditioning(style="house", bars=8, seed=4))
    no_lead = compose(Conditioning(style="house", bars=8, seed=4, tracks=("drums", "bass", "chords", "arp", "fx")))
    assert full.track("drums") == no_lead.track("drums") and full.track("bass") == no_lead.track("bass")


def test_arrangement_json_and_leadsheet_and_midi():
    arr = compose(Conditioning(style="pop", bars=8, progression="Am F C G", seed=1))
    assert Arrangement.from_dict(arr.to_dict()).dumps() == arr.dumps()
    sheet = arr.to_leadsheet()
    sheet.check()
    assert sheet.n_steps == arr.n_steps and sheet.chords == arr.chords and sheet.bpm == arr.bpm
    assert {k for _, k in sheet.drums} <= {"kick", "snare", "hat"} and sheet.drums
    back = LeadSheet.from_midi(arr.to_midi())
    assert {name for _, _, name in back.chords} <= {"Am", "F", "C", "G"} and back.chords


def test_a_given_progression_text_list_and_sheet_all_set_the_harmony_and_loop():
    want = ["Am", "F", "C", "G"] * 2
    for prog in ("Am F C G", ["Am", "F", "C", "G"], from_text_chords("Am F C G")):
        arr = compose(Conditioning(style="house", bars=8, progression=prog))
        got = [next(n for o, ln, n in arr.chords if o <= b * 16 < o + ln) for b in range(8)]
        assert got == want
        assert arr.key_pc == 9 and arr.mode == "minor"           # taken from the first chord


def test_a_given_lead_sheet_melody_becomes_the_lead_line():
    sheet = from_text_chords("C G Am F")
    sheet.melody = [(0, 72, 4), (8, 74, 4), (16, 76, 8)]
    arr = compose(Conditioning(style="pop", bars=8, progression=sheet, energy=[1.0]))
    lead = [(n.step, n.pitch) for n in arr.track("lead") if n.step < 64]
    assert lead == [(0, 72), (8, 74), (16, 76)]


def test_lead_stays_in_key_and_lands_on_chord_tones_on_the_downbeat_of_a_bar():
    arr = compose(Conditioning(style="house", bars=16, key="D minor", energy=[1.0], seed=9))
    scale = {(arr.key_pc + i) % 12 for i in (0, 3, 5, 7, 10)}

    def pcs(step):
        return set(chord_pitch_classes(next(n for o, ln, n in arr.chords if o <= step < o + ln)))
    lead = arr.track("lead")
    assert len(lead) > 20
    assert all(n.pitch % 12 in scale | pcs(n.step) for n in lead)
    assert all(n.pitch % 12 in pcs(n.step) for n in lead if n.step % 16 == 0)


def test_energy_curve_shapes():
    assert len(energy_curve(16, 4, None)) == 16
    flat = energy_curve(8, 4, [0.2, 0.9])
    assert flat[0] == pytest.approx(0.2) and flat[-1] == pytest.approx(0.9)
    assert energy_curve(4, 4, [0.5]) == [0.5] * 4


def test_low_energy_plays_fewer_layers_than_high_energy():
    low = compose(Conditioning(style="house", bars=8, energy=[0.2]))
    high = compose(Conditioning(style="house", bars=8, energy=[0.95]))
    assert set(low.tracks()) < set(high.tracks())
    assert len(low.notes) < len(high.notes)


def test_parse_key_and_errors():
    assert parse_key("F# minor", None) == (6, "minor")
    assert parse_key("Bbm", None) == (10, "minor")
    assert parse_key("C", None) == (0, None)
    assert parse_key("Eb major", None) == (3, "major")
    with pytest.raises(ValueError):
        parse_key("H", None)
    with pytest.raises(ValueError):
        compose(Conditioning(style="polka"))
    with pytest.raises(ValueError):
        compose(Conditioning(progression="Am Xyz"))
    with pytest.raises(ValueError):
        compose(Conditioning(bars=0))
    with pytest.raises(ValueError):
        compose(Conditioning(tracks=("drums", "banjo")))
    with pytest.raises(ValueError):
        compose(Conditioning(bpm=500))


# ---- the rhythms we wrote ------------------------------------------------------------------------------------------------

def steps(arr, track, voice, bar):
    return {n.step % 16 for n in arr.bar_notes(track, bar) if n.voice == voice}


def test_house_has_four_on_the_floor_and_a_backbeat_clap():
    arr = compose(Conditioning(style="house", bars=16, seed=1, energy=[0.8]))
    for bar in (0, 1, 2, 4, 5, 6):
        assert steps(arr, "drums", "kick", bar) == {0, 4, 8, 12}
        assert {4, 12} <= steps(arr, "drums", "clap", bar)


def test_boom_bap_snare_on_two_and_four_and_it_swings():
    arr = compose(Conditioning(style="hip-hop", bars=8, seed=1))
    assert {4, 12} <= steps(arr, "drums", "snare", 0)
    assert 0 in steps(arr, "drums", "kick", 0) and arr.bpm == 90.0 and arr.swing > 0.2


def test_arabic_pop_plays_maqsum_then_baladi():
    arr = compose(Conditioning(style="arabic", bars=8, seed=1, energy=[0.5]))
    assert steps(arr, "drums", "dum", 0) == {0, 8}
    assert {2, 6, 12} <= steps(arr, "drums", "tak", 0)
    bal = compose(Conditioning(style="arabic", bars=8, seed=1, energy=[0.5], rhythm="baladi"))
    assert steps(bal, "drums", "dum", 0) == {0, 2, 8}
    assert {6, 12} <= steps(bal, "drums", "tak", 0) and 2 not in steps(bal, "drums", "tak", 0)
    mixed = compose(Conditioning(style="arabic", bars=8, seed=1, energy=[0.5], rhythm="mixed"))
    assert steps(mixed, "drums", "dum", 0) == {0, 8} and steps(mixed, "drums", "dum", 4) == {0, 2, 8}
    assert arr.mode == "phrygian_dominant"


def test_amapiano_has_a_log_drum_bass_in_three_three_two():
    arr = compose(Conditioning(style="amapiano", bars=8, seed=1, energy=[0.7]))
    assert {n.voice for n in arr.track("bass")} == {"log"}
    assert {n.step % 16 for n in arr.bar_notes("bass", 0)} == {0, 3, 6, 8, 11, 14}


def test_bass_follows_the_chord_roots():
    arr = compose(Conditioning(style="house", bars=8, progression="Am F C G", seed=1, energy=[0.8]))
    firsts = [min(arr.bar_notes("bass", b), key=lambda n: n.step) for b in range(4)]
    assert [f.pitch % 12 for f in firsts] == [9, 5, 0, 7]
    assert all(28 <= n.pitch <= 47 for n in arr.track("bass"))


# ---- audio ---------------------------------------------------------------------------------------------------------------

def mono22(x: np.ndarray) -> np.ndarray:
    return resample_poly(x.mean(axis=1), 1, 2).astype(np.float64)


def decode(audio, arr, names_per_bar):
    beat_s = 60.0 / arr.bpm
    n_beats = arr.bars * 4
    y = mono22(audio.stems["chords"] + audio.stems["bass"])
    beats = np.arange(n_beats) * beat_s
    chroma = ch.beat_chroma(y, None, beats, n_beats * beat_s)
    dec = ch.decode_chords(chroma, np.arange(n_beats) % 4, 4)
    bars_of_beat = np.arange(n_beats) // 4
    return dec, chroma, bars_of_beat


def root_mode(name: str):
    if name == "N":
        return name, False
    root = name[:2] if name[1:2] in ("b", "#") else name[:1]
    rest = name[len(root):]
    return root, rest.startswith("m") and not rest.startswith("maj")


@pytest.mark.slow
@pytest.mark.parametrize("style,prog,key,tonic", [("house", "Am Dm E Am", "A minor", "A minor"),
                                                   ("pop", "C G Am F", "C major", "C major"),
                                                   ("hip-hop", "Dm Gm A Dm", "D minor", "D minor"),
                                                   ("arabic", "Am Dm E Am", "A minor", "A minor")])
def test_chords_and_key_are_recovered_by_the_engines_own_chord_reader(style, prog, key, tonic):
    names = prog.split() * 2
    arr = compose(Conditioning(style=style, bars=8, progression=prog, key=key, energy=[0.9], seed=2,
                               tracks=("chords", "bass")))
    audio = render(arr, RATE)
    dec, chroma, bars = decode(audio, arr, names)
    got = [ch.chord_name(int(s)) for s in dec["states"]]
    want = [names[b] for b in bars]
    acc = np.mean([root_mode(a) == root_mode(b) for a, b in zip(got, want)])
    assert acc >= 0.85, (acc, got[:16], want[:16])
    assert ch.decode_key(chroma, dec["states"], bars)["key"] == tonic


@pytest.mark.slow
def test_the_default_style_progressions_are_read_back_as_their_own_chords():
    arr = compose(Conditioning(style="house", bars=8, key="A minor", energy=[0.9], seed=2, tracks=("chords", "bass")))
    dec, chroma, bars = decode(render(arr, RATE), arr, None)
    got = [root_mode(ch.chord_name(int(s))) for s in dec["states"]]
    want = [root_mode(next(n for o, ln, n in arr.chords if o <= b * 16 < o + ln)) for b in bars]
    assert np.mean([a == b for a, b in zip(got, want)]) >= 0.8


KICKS = {"kick", "dum"}


def only(arr: Arrangement, voices) -> Arrangement:
    return dataclasses.replace(arr, notes=[n for n in arr.notes if n.voice in voices])


def onsets(drums: np.ndarray) -> np.ndarray:
    return engine_grid.drum_onsets(drums, RATE)[0]


def offsets_ms(on: np.ndarray, expected, window: float = 0.04) -> np.ndarray:
    """Time of the nearest detected onset minus the expected time, for every expected time that has one in the window."""
    out = []
    for t in expected:
        j = int(np.argmin(np.abs(on - t)))
        if abs(on[j] - t) <= window:
            out.append((on[j] - t) * 1000.0)
    return np.asarray(out)


def kick_times(arr: Arrangement, clock_bpm: float) -> list[float]:
    return [n.step * 60.0 / clock_bpm / 4 for n in arr.notes if n.voice in KICKS]


@pytest.mark.slow
def test_house_kicks_land_on_the_sixteenth_grid_and_tempo_is_recovered():
    arr = compose(Conditioning(style="house", bars=16, bpm=124.0, energy=[0.7], seed=1, tracks=("drums",)))
    kicks = only(arr, KICKS)
    on = onsets(render(kicks, RATE).stems["drums"])
    period, _ = engine_grid.comb_fit(on, 60.0 / 124.0)
    assert abs(60.0 / period - 124.0) < 0.5
    off = offsets_ms(on, kick_times(kicks, 124.0))
    assert len(off) >= 0.95 * len(kicks.notes)
    assert off.std() < 4.0 and abs(np.median(off)) < 15.0, (off.std(), np.median(off))   # the picker has its own small offset


@pytest.mark.slow
@pytest.mark.parametrize("style", STYLES)
def test_every_style_has_the_asked_tempo(style):
    bpm = {"boom_bap": 90.0, "arabic_pop": 100.0}.get(style, 118.0)
    arr = compose(Conditioning(style=style, bars=16, bpm=bpm, energy=[0.7], seed=2, tracks=("drums",)))
    on = onsets(render(only(arr, KICKS), RATE).stems["drums"])
    period, _ = engine_grid.comb_fit(on, 60.0 / bpm)
    assert abs(60.0 / period - bpm) / bpm < 0.005


@pytest.mark.slow
def test_a_drifting_target_grid_is_followed_downbeat_by_downbeat():
    bars = 8
    lengths = 2.0 * np.linspace(1.04, 0.96, bars)                      # about 116 down to 125 bpm
    grid = 1.0 + np.concatenate([[0.0], np.cumsum(lengths)])[:bars]
    cond = Conditioning(style="house", bars=bars, energy=[0.7], seed=1, tracks=("drums",), target_grid=grid)
    arr = compose(cond)
    assert abs(arr.bpm - 240.0 / np.median(np.diff(grid))) < 0.01
    audio = render(arr, RATE, target_grid=grid)
    assert audio.meta["grid"] == "target" and audio.meta["matched_share"] == 1.0
    assert np.abs(audio.mix[:int(0.95 * RATE)]).max() < 1e-4            # lead-in until the first downbeat
    kicks = only(arr, KICKS)
    on = onsets(render(kicks, RATE, target_grid=grid).stems["drums"])
    flat = onsets(render(kicks, RATE).stems["drums"])
    down = [b * 240.0 / arr.bpm for b in range(bars)]
    err = offsets_ms(on, grid)
    bias = offsets_ms(flat, down)
    assert len(err) == bars
    assert abs(np.median(err) - np.median(bias)) < 3.0 and np.abs(err - np.median(err)).max() < 6.0, (err, bias)
    summary = gridlock.alignment_error_ms(grid, on)
    assert summary["max_ms"] < 60.0


def test_a_grid_that_cannot_be_followed_is_refused_and_a_short_one_is_extended():
    arr = compose(Conditioning(style="house", bars=8, tracks=("drums",)))
    wild = np.cumsum([0.0, 2.0, 4.0, 1.0, 2.0, 5.0, 1.0, 2.0, 2.0])
    with pytest.raises(ValueError, match="cannot be followed"):
        render(arr, RATE, target_grid=wild)
    short = 2.0 * np.arange(4)
    meta = render(compose(Conditioning(style="house", bars=8, bpm=120.0, tracks=("drums",), target_grid=short)), RATE,
                  target_grid=short).meta
    assert meta["bars_extended"] >= 4


@pytest.fixture(scope="module")
def mixed():
    arr = compose(Conditioning(style="tech-house", bars=8, seed=21))
    return arr, render(arr, RATE)


@pytest.mark.slow
def test_stems_sum_to_the_mix_and_are_the_same_length(mixed):
    arr, audio = mixed
    assert set(audio.stems) == set(arr.tracks())
    lens = {len(s) for s in audio.stems.values()}
    assert lens == {len(audio.mix)}
    assert np.abs(sum(audio.stems.values()) - audio.mix).max() < 1e-5
    assert all(np.abs(s).max() > 0.001 for s in audio.stems.values())


@pytest.mark.slow
def test_loudness_target_and_no_clipping(mixed):
    from djai.lean.loudness import _lufs
    arr, audio = mixed
    assert abs(_lufs(audio.mix.astype(np.float64), RATE) - (-14.0)) < 0.3
    assert np.isfinite(audio.mix).all()
    assert np.abs(audio.mix).max() <= 10 ** (-1.0 / 20) + 1e-6
    for target in (-18.0, -10.0):
        a2 = render(arr, RATE, target_lufs=target)
        assert abs(_lufs(a2.mix.astype(np.float64), RATE) - target) < 0.5
        assert np.abs(a2.mix).max() <= 10 ** (-1.0 / 20) + 1e-6


@pytest.mark.slow
def test_render_is_deterministic_and_seed_changes_the_audio(mixed):
    arr, audio = mixed
    again = render(compose(Conditioning(style="tech-house", bars=8, seed=21)), RATE)
    assert np.array_equal(audio.mix, again.mix)
    other = render(compose(Conditioning(style="tech-house", bars=8, seed=22)), RATE)
    assert not np.array_equal(audio.mix, other.mix)


def test_the_kick_ducks_the_bass():
    arr = compose(Conditioning(style="house", bars=8, energy=[0.9], seed=1, bpm=120.0, tracks=("drums", "bass")))
    on = render(arr, RATE)
    saved = compose_pkg.PRESETS["house"]
    compose_pkg.PRESETS["house"] = dataclasses.replace(saved, sidechain=0.0)
    try:
        off = render(arr, RATE)
    finally:
        compose_pkg.PRESETS["house"] = saved
    # compare after undoing each render's own master gain (the sidechain changes the mix peak, so a peak ratio would hide the duck)
    a = on.stems["bass"] / 10 ** (on.meta["gain_db"] / 20)
    b = off.stems["bass"] / 10 ** (off.meta["gain_db"] / 20)
    assert np.sum(a ** 2) < 0.97 * np.sum(b ** 2)


@pytest.mark.slow
def test_generate_writes_stems_mix_json_and_midi(tmp_path):
    arr, audio = generate(Conditioning(style="afro", bars=4, seed=1), out_dir=tmp_path)
    assert (tmp_path / "mix.wav").is_file() and (tmp_path / "arrangement.mid").read_bytes()[:4] == b"MThd"
    assert Arrangement.from_dict(json.loads((tmp_path / "arrangement.json").read_text())).dumps() == arr.dumps()
    assert sorted(p.stem for p in (tmp_path / "stems").glob("*.wav")) == sorted(audio.stems)
    assert audio.meta["lufs"] is not None
