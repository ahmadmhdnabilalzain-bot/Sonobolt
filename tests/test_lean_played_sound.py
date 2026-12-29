"""What is heard of an intro made without the voice comes from the splitter's played cuts where they are given (DJAI-626).
The four stems measure and choose. Synthetic: a warm sound that is in the song and in no stem."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("librosa")

import intro_songs  # noqa: E402

from djai.lean import groove_build, groove_finish, groove_loop  # noqa: E402
from djai.lean.groove_types import Song  # noqa: E402

RATE = intro_songs.RATE
STYLE = replace(intro_songs.JUDGING[2], bpm=100)
BAR = 4 * int(round(60 * RATE / STYLE.bpm))
ENTRY, BARS = 12, 40


def _song(cuts: bool = True, sung_from: int = 0) -> Song:
    """A song sung from ``sung_from`` on, whose warm 200 Hz drum note no stem holds."""
    p = intro_songs.parts(STYLE, BARS)
    t = np.arange(BARS * BAR) / RATE
    beat = np.exp(-((t * STYLE.bpm / 60) % 1.0) * 6)
    warm = 0.25 * beat * np.sin(2 * np.pi * 200 * t)
    bass = 0.08 * np.sin(2 * np.pi * 65.4 * t)
    voice = np.where(np.arange(len(t)) >= sung_from * BAR, 2.0 * p["voice"], 0.0)
    two = lambda x: np.repeat(x[:, None], 2, axis=1).astype(np.float32)  # noqa: E731
    stems = {"drums": two(p["drums"]), "bass": two(bass), "other": two(p["music"]), "vocals": two(voice)}
    beat_bass = two(p["drums"] + bass + warm)
    bare = beat_bass + stems["other"]
    return Song(bare + stems["vocals"], stems, float(STYLE.bpm), 0, BARS, RATE,
                played={"instrumental": bare, "beat_bass": beat_bass} if cuts else {})


def _warm(x: np.ndarray) -> float:
    """dB between 120 and 300 Hz."""
    mono = x.mean(axis=1)
    power = np.abs(np.fft.rfft(mono)) ** 2 / len(mono) ** 2
    freq = np.fft.rfftfreq(len(mono), 1 / RATE)
    return float(10 * np.log10(power[(freq >= 120) & (freq < 300)].sum()))


WINDOW = {"tier": "d", "segments": [[20, 4, "stems"], [20, 4, "stems"]], "window_bar": 20, "window_bars": 4, "source": "stems"}


def _loop(song: Song, **window):
    return groove_loop.build(song, n_bars=8, entry_bar=ENTRY, window={**WINDOW, **window})


def test_a_loop_without_the_voice_is_as_warm_as_its_song():
    song = _song()
    source = song.played["instrumental"][20 * BAR:24 * BAR]
    now, then = _loop(song), _loop(_song(cuts=False))
    assert abs(_warm(now.audio[4 * BAR:]) - _warm(source)) < 0.3
    assert _warm(then.audio[4 * BAR:]) < _warm(source) - 3                     # the stems alone: thin there
    assert np.allclose(sum(now.layers.values()), now.audio, atol=1e-4)
    assert now.report["segments"] == then.report["segments"] and now.report["chord_shifts"] == then.report["chord_shifts"]
    assert groove_build._cleaned(song, now, []) is now                         # nothing puts the stems' sum back


def test_beat_and_bass_alone_are_heard_from_their_own_cut():
    song = _song()
    made = _loop(song, melody=False)
    source = song.played["beat_bass"][20 * BAR:24 * BAR]
    assert np.allclose(made.audio[:3 * BAR], source[:3 * BAR], atol=1e-4)
    assert np.allclose(sum(made.layers.values()), made.audio, atol=1e-4)


def test_the_choice_is_made_on_the_stems_alone():
    with_cuts, without = (groove_loop.build(_song(cuts, sung_from=ENTRY), n_bars=8) for cuts in (True, False))
    for key in ("tier", "segments", "candidates", "entry"):
        assert with_cuts.report[key] == without.report[key]


def test_the_last_beats_before_the_entry_lose_the_voice_and_nothing_else():
    song = _song()
    groove = replace(_loop(song), entry_bar=ENTRY)
    f = {"pickup_beats": 1.0}
    lead, said = groove_finish.lead_audio(song, groove, f, 4, 0)
    line, beat = ENTRY * BAR, BAR // 4
    assert said == "instrumental and pickup"
    assert np.allclose(lead[:3 * beat], song.played["instrumental"][line - 4 * beat:line - beat], atol=1e-6)
    assert np.allclose(lead[-beat + 500:], song.mix[line - beat + 500:line], atol=1e-6)


def test_without_the_cuts_every_sample_is_as_before():
    song = _song(cuts=False)
    made = _loop(song)
    held = [20, 21, 22, 23]
    gain = made.report["stem_gain"]
    want = np.concatenate([song.instrumental[b * BAR:(b + 1) * BAR] for b in held]) * gain
    assert np.allclose(made.audio[:3 * BAR], want[:3 * BAR], atol=1e-3) and not song.played
    assert song.voiceless is not song.mix and np.array_equal(song.melody, song.stems["other"])


def test_a_raised_bar_does_not_become_the_loudest_hit_of_the_intro():
    """A bar that lost its voice is raised. Its one high hit would then hold the whole intro down in the limiter."""
    song = _song()
    rng = np.random.default_rng(3)
    audio = np.repeat(rng.uniform(-0.3, 0.3, (8 * BAR, 1)), 2, axis=1).astype(np.float32)
    audio[: BAR] *= 0.4
    audio[BAR // 2: BAR // 2 + 60] = 0.29
    groove = replace(_loop(song), audio=audio, layers={"drums": 0.5 * audio, "other": 0.5 * audio})
    groove.report["voice_replaced_bars"] = [0]
    made, did = groove_finish.even_bars(groove, song)
    assert did["bar 1"] > 3
    assert np.abs(made.audio).max() <= groove_finish.peak_envelope(audio).max() + 1e-4
    db = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)))  # noqa: E731
    assert db(made.audio[:BAR]) - db(audio[:BAR]) > did["bar 1"] - 0.7               # the bar itself is still raised
    assert np.allclose(made.audio[BAR + RATE // 2:], audio[BAR + RATE // 2:], atol=1e-3)  # the others are left alone
    assert np.allclose(sum(made.layers.values()), made.audio, atol=1e-4)


def test_a_build_says_what_it_was_given_and_what_was_missing(tmp_path):
    folder = tmp_path / "stems" / "measuring"
    folder.mkdir(parents=True)
    files = {name: folder / f"{name}.flac" for name in ("drums", "bass", "vocals", "other")}
    song = tmp_path / "song.wav"
    for i, path in enumerate([song, *files.values()]):
        path.write_bytes(bytes([i]) * 10)
    said = []
    given = groove_build._inputs(song, files, folder, said)
    assert set(given) == {"song", *files} and len({x["sha256"] for x in given.values()}) == 5
    assert len(said) == 1 and "PLAYED FILES MISSING" in said[0] and "instrumental" in said[0] and "beat_bass" in said[0]
    for name in ("instrumental", "beat_bass"):
        (folder.parent / f"{name}.flac").write_bytes(name.encode())
    said = []
    given = groove_build._inputs(song, files, folder, said)
    assert not said and {"instrumental", "beat_bass"} < set(given) and given["drums"]["bytes"] == 10
    assert str(tmp_path) not in str(given)                                           # no names, no paths


def test_a_voice_the_splitter_left_in_the_cut_is_taken_out_and_the_warmth_stays():
    """Half a sung line, faint in the cut: the sum over a bar hides it, a short stretch does not."""
    song = _song()
    leak = 0.35 * song.stems["vocals"]
    song.played = {name: x + (leak if name == "instrumental" else 0) for name, x in song.played.items()}
    made = _loop(song)
    voice = groove_loop.render_like(song.stems["vocals"], song, made)
    before = groove_loop.voice_left(made.audio, voice, RATE)
    assert before > groove_loop.VOICE_LEFT_DB
    clean = groove_build._cleaned(song, made, [])
    assert groove_loop.voice_left(clean.audio, voice, RATE) < before - 6
    assert groove_loop.voice_left(clean.audio, voice, RATE) <= groove_loop.VOICE_LEFT_DB
    assert abs(_warm(clean.audio) - _warm(made.audio)) < 0.5
    assert np.allclose(sum(clean.layers.values()), clean.audio, atol=1e-4)


def test_the_end_of_a_sung_line_in_half_a_bar_is_seen_and_offered_for_cleaning():
    """The line stops on beat 2: over the whole bar its voice is under the line, in the beats it is sung in it is not."""
    song = _song(cuts=False)
    voice = 0.17 * song.stems["vocals"]
    voice[3 * BAR + 5 * BAR // 16:] = 0.0
    voice[: 3 * BAR] = 0.0
    song.stems["vocals"] = voice
    song.mix = song.instrumental + voice
    report = {"continuous": True, "tier": "o", "segments": [[0, 8, "lead"]]}
    groove = groove_loop.Groove(song.mix[: 8 * BAR], 8, 8, "mix", 0, 8, {"rest": song.mix[: 8 * BAR]}, report)
    bar = slice(3 * BAR, 4 * BAR)
    assert groove_loop.stem_clean.residue_db(song.mix[bar], voice[bar], RATE) < groove_build.VOCAL_LIMIT_DB
    left = groove_build._vocal_residues(song, groove)
    assert left[3] > groove_build.VOCAL_LIMIT_DB and max(left[:3] + left[4:]) < groove_build.VOCAL_LIMIT_DB
    check = groove_build.vocal_check(song, groove)
    assert check.judged and not check.passed and check.bar == 4
    assert "unvoiced" in [rung[0] for rung in groove_build.ladder(song, groove, groove, [], 0)]


@pytest.mark.parametrize("starts_early, pause", [(0.4, False), (0.4, True), (0.0, False)])
def test_a_pickup_counted_a_little_short_is_no_leftover_voice(starts_early, pause):
    """The first note before the counted beat belongs to the line that runs into the verse; a call with a pause does not."""
    song = _song(cuts=False)
    beat, line = BAR // 4, 8 * BAR
    voice = np.zeros_like(song.mix)
    rng = np.random.default_rng(1)
    first = line - int((1.125 + starts_early) * beat)                    # counted: one beat, and an eighth before it
    voice[first:line + BAR] = 0.1 * rng.standard_normal((line + BAR - first, 1))
    if pause:
        voice[line - int(1.3 * beat):line - int(1.1 * beat)] = 0.0
    song.stems["vocals"] = voice
    groove = groove_loop.Groove(song.mix[:line], 8, 8, "mix", 0, 8, {}, {"continuous": True, "pickup_in_audio_beats": 1.0})
    edit = groove_finish.Edit(song.mix, song.bpm, 0, line, 8, RATE, {})
    kept = groove_build._kept_voice_frames(song, groove, edit)
    counted = groove_build._pickup_frames(song, groove)
    want = 0 if pause else int(starts_early * beat)
    assert abs(kept - counted - want) <= 0.03 * RATE
