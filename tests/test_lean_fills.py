"""Synthetic checks of end-of-phrase fills (djai.lean.fills).

These establish software behaviour (the fill ends exactly on the downbeat,
hits on the beat grid, seeded determinism, level rule, synthesized fallback),
not how the fills sound. No sample library is needed: voices are synthesized
when ``library`` is None, and one test builds a tiny library in a temp dir.
"""
import numpy as np
import pytest
import soundfile as sf

from djai.lean import fills

RATE = 44100
BEAT = 60.0 / 124.0


def _music(seed=0, seconds=4.0, amp=0.1):
    rng = np.random.default_rng(seed)
    x = rng.standard_normal((int(seconds * RATE), 2)) * amp
    x[:: int(BEAT * RATE)] += 0.8                    # kick-like spikes on the beat
    return x.astype(np.float32)


@pytest.mark.parametrize("kind", fills.FILL_KINDS)
@pytest.mark.parametrize("length", fills.LENGTHS)
def test_fill_exact_length_and_clean_end(kind, length):
    y, meta = fills.make_fill(kind, BEAT, RATE, length_beats=length, seed=2)
    assert y.shape == (int(round(length * BEAT * RATE)), 2) and y.dtype == np.float32
    assert np.isfinite(y).all() and 0.99 < np.abs(y).max() <= 1.0 + 1e-6
    assert np.abs(y[-1]).max() == 0.0                 # last frame is exactly zero
    tail = np.abs(y[-int(0.002 * RATE):]).max()       # last 2 ms already faded down
    assert tail < 0.2
    assert meta["kind"] == kind and meta["length_beats"] == length


@pytest.mark.parametrize("kind", ["clap_roll", "snare_roll", "tom_fill", "sweep", "clap_roll+sweep"])
def test_nothing_after_end_frame(kind):
    music = _music()
    target = music.copy()
    end = int(2.5 * RATE) + 17
    fill = fills.make_fill(kind, BEAT, RATE, length_beats=2, seed=1)
    info = fills.place_fill(target, fill, end, rate=RATE)
    diff = target.astype(np.float64) - music
    assert np.sum(diff[end:] ** 2) == 0.0             # tail energy after end_frame: exactly zero
    assert np.array_equal(target[end:], music[end:])
    assert np.array_equal(target[:info["start_frame"]], music[:info["start_frame"]])
    assert info["start_frame"] == end - len(fill[0]) and info["end_frame"] == end
    assert np.abs(diff[end - int(0.03 * RATE):end]).max() > 0   # it does reach the boundary
    assert diff[end - 1].max() == 0.0


def test_place_fill_near_start_and_bad_end():
    music = _music(seconds=1.0)
    fill = fills.make_fill("snare_roll", BEAT, RATE, length_beats=4, seed=0)   # ~1.94 s > 1 s
    t = music.copy()
    end = int(0.5 * RATE)
    fills.place_fill(t, fill, end, rate=RATE)
    assert np.array_equal(t[end:], music[end:])
    with pytest.raises(ValueError):
        fills.place_fill(t, fill, len(t) + 1, rate=RATE)


@pytest.mark.parametrize("kind", ["clap_roll", "snare_roll", "tom_fill", "perc_fill"])
@pytest.mark.parametrize("length", fills.LENGTHS)
def test_roll_hits_on_grid(kind, length):
    y, meta = fills.make_fill(kind, BEAT, RATE, length_beats=length, seed=4, humanize_ms=0.0)
    grid = np.asarray(meta["grid_beats"])
    assert np.allclose(grid * 8, np.round(grid * 8))  # on the 1/32-note grid (1 beat = 8 x 1/32)
    steps = np.diff(grid)
    assert np.all(steps > 0) and np.all(np.diff(steps) <= 1e-9) or kind == "perc_fill"
    if kind != "perc_fill":
        assert set(np.round(steps, 6)) <= {0.5, 0.25, 0.125}   # 1/8 only in a 4-beat build
        if length < 4:
            assert set(np.round(steps, 6)) <= {0.25, 0.125}
    expect = np.round(grid * BEAT * RATE).astype(int)
    assert np.array_equal(meta["onsets"], expect)
    last_gap = length - grid[-1]
    assert last_gap in (0.125, 0.25)                 # last hit one 1/32 (toms: 1/16) before the one
    vel = np.asarray(meta["velocities"])
    if kind in ("clap_roll", "snare_roll"):
        assert np.all(np.diff(vel) >= 0) and vel[-1] == pytest.approx(1.0)   # crescendo


def test_onsets_follow_beat_times_and_humanize_bounded():
    # beats that slow down: 0.48 s, 0.50 s, 0.52 s, 0.54 s
    bt = np.cumsum([0.0, 0.48, 0.50, 0.52, 0.54]) + 3.0
    y, meta = fills.make_fill("clap_roll", 0.5, RATE, length_beats=2, beat_times=bt, seed=3, humanize_ms=0.0)
    assert len(y) == int(round((bt[-1] - bt[-3]) * RATE))
    grid = np.asarray(meta["grid_beats"])
    idx = np.arange(-4, 1, dtype=float)
    exp = np.round((np.interp(grid - 2, idx, bt) - bt[-3]) * RATE).astype(int)
    assert np.array_equal(meta["onsets"], exp)
    y2, m2 = fills.make_fill("clap_roll", 0.5, RATE, length_beats=2, beat_times=bt, seed=3)
    d = np.asarray(m2["onsets"]) - np.asarray(m2["nominal_onsets"])
    assert np.abs(d).max() <= round(fills.HUMANIZE_MS * 1e-3 * RATE) and d[-1] <= 0
    with pytest.raises(ValueError):
        fills.make_fill("clap_roll", 0.5, RATE, length_beats=4, beat_times=bt[:3])


def test_deterministic_with_seed():
    for kind in fills.KINDS:
        a, ma = fills.make_fill(kind, BEAT, RATE, length_beats=1, seed=7)
        b, mb = fills.make_fill(kind, BEAT, RATE, length_beats=1, seed=7)
        assert np.array_equal(a, b) and ma == mb
    c, _ = fills.make_fill("clap_roll", BEAT, RATE, length_beats=1, seed=8)
    a, _ = fills.make_fill("clap_roll", BEAT, RATE, length_beats=1, seed=7)
    assert not np.array_equal(a, c)


def test_level_relative_to_music_reference():
    music = _music(amp=0.05)
    for level in (-12.0, -18.0):
        t = music.copy()
        end = int(3.0 * RATE)
        fill = fills.make_fill("snare_roll", BEAT, RATE, length_beats=1, seed=0)
        ref = music[end - len(fill[0]) - int(fills.REF_PAD_S * RATE):end]
        info = fills.place_fill(t, fill, end, level, rate=RATE, target_db=None)   # floor only
        added = t.astype(np.float64) - music
        ref_rms = np.sqrt(np.mean(ref.astype(np.float64) ** 2))
        got = fills._fx.loudest_window_rms(added, RATE, fills.FILL_WINDOW_S)
        assert not info["capped"]
        assert 20 * np.log10(got / ref_rms) == pytest.approx(level, abs=0.05)
        assert info["ref_rms_db"] == pytest.approx(20 * np.log10(ref_rms), abs=0.01)
    # louder music -> proportionally louder fill (explicit reference segment)
    t1, t2 = np.zeros_like(music), np.zeros_like(music)
    fill = fills.make_fill("clap_roll", BEAT, RATE, length_beats=1, seed=0)
    fills.place_fill(t1, fill, RATE, -12, music_ref_segment=music, rate=RATE, target_db=None)
    fills.place_fill(t2, fill, RATE, -12, music_ref_segment=music * 2, rate=RATE, target_db=None)
    assert np.allclose(t2, 2 * t1, atol=1e-6)


def test_summed_peak_cap_and_highpass():
    music = _song_like(2)
    t = music.copy()
    end = int(2.5 * RATE)
    fill = fills.make_fill("clap_roll", BEAT, RATE, length_beats=1, seed=0)
    info = fills.place_fill(t, fill, end, 3.0, rate=RATE, target_db=None)   # far too loud on purpose
    ref_peak = np.abs(music[end - len(fill[0]) - int(fills.REF_PAD_S * RATE):end]).max()
    assert np.abs(t).max() <= ref_peak * 10 ** (fills.SUM_PEAK_DB / 20) * 1.001
    assert info["max_duck_db"] < -1.0
    # high-pass: placed fill has almost no energy below 100 Hz
    t = np.zeros((RATE * 2, 2), np.float32)
    fills.place_fill(t, fills.make_fill("tom_fill", BEAT, RATE, length_beats=2, seed=0), RATE * 2, rate=RATE)
    spec = np.abs(np.fft.rfft(t.mean(axis=1))) ** 2
    f = np.fft.rfftfreq(len(t), 1 / RATE)
    assert spec[f < 80].sum() / spec.sum() < 0.05


def _band(rng, n, lo, hi):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(4, [lo, hi], "bandpass", fs=RATE, output="sos"), rng.standard_normal((n, 2)), axis=0)


def test_audibility_measure():
    rng = np.random.default_rng(0)
    n = int(0.5 * RATE)
    music = _band(rng, n, 100, 1000) + 0.3 * _band(rng, n, 1000, 10000)
    fill = _band(rng, n, 3000, 4000)
    pm = fills._band_power(music, RATE)
    pf = fills._band_power(fill, RATE)
    e = np.asarray(fills.BARK_EDGES)
    sel = (e[:-1] >= 2700) & (e[1:] <= 4400)          # the region holding 3-4 kHz
    scale = np.sqrt(pm[sel].sum() / pf[sel].sum()) * 10 ** (6 / 20)
    a = fills.audibility(fill * scale, music, RATE)
    assert a["region_hz"][0] <= 3000 and a["region_hz"][1] >= 4000
    assert a["region_snr_db"] == pytest.approx(6.0, abs=1.5)
    assert a["phone_region_snr_db"] == pytest.approx(a["region_snr_db"], abs=1.0)
    assert a["fullband_db"] < -2 and a["audible"]
    quiet = fills.audibility(fill * scale * 0.2, music, RATE)          # -14 dB: masked
    assert not quiet["audible"] and quiet["region_snr_db"] < 0
    bass = _band(rng, n, 40, 120)                                        # phone removes bass
    assert np.sqrt(np.mean(fills.phone_speaker(bass, RATE) ** 2)) < 0.1 * np.sqrt(np.mean(bass ** 2))


def _song_like(seed=0, seconds=3.0):
    """Pink-ish noise music with bass, mids and kick spikes (crest ~ a mastered mix)."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    x = 0.12 * _band(rng, n, 40, 200) + 0.06 * _band(rng, n, 200, 2000) + 0.02 * _band(rng, n, 2000, 12000)
    k = int(BEAT * RATE)
    t = np.arange(int(0.08 * RATE)) / RATE
    kick = 0.6 * np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.03)
    for s in range(0, n - len(t), k):
        x[s:s + len(t)] += kick[:, None]
    return x.astype(np.float32)


@pytest.mark.parametrize("kind", fills.FILL_KINDS)
def test_place_fill_auto_raises_to_audible(kind):
    music = _song_like()
    t = music.copy()
    end = int(2.5 * RATE)
    L = 4 if kind == "sweep" else 1
    fill = fills.make_fill(kind, BEAT, RATE, length_beats=L, seed=0)
    floor_only = music.copy()
    i0 = fills.place_fill(floor_only, fill, end, rate=RATE, target_db=None)
    info = fills.place_fill(t, fill, end, rate=RATE)
    a = info["audibility"]
    assert info["audible"] and a["region_snr_db"] >= fills.AUDIBLE_MIN_DB
    assert a["fullband_db"] <= fills.FULLBAND_MAX_DB + 0.1           # not louder than the music
    assert info["gain_db"] >= i0["gain_db"] - 1e-6                     # only ever raises
    assert info["gain_db"] <= i0["gain_db"] + fills.MAX_BOOST_DB + 1e-6
    ref_peak = np.abs(music[end - len(fill[0]) - int(fills.REF_PAD_S * RATE):end]).max()
    assert np.abs(t).max() <= ref_peak * 10 ** (fills.SUM_PEAK_DB / 20) * 1.001
    assert np.array_equal(t[end:], music[end:])                        # still nothing past the one


def test_roll_crescendo_survives_placement():
    music = _song_like(1)
    t = music.copy()
    end = int(2.5 * RATE)
    fill = fills.make_fill("snare_roll", BEAT, RATE, length_beats=2, seed=0)
    info = fills.place_fill(t, fill, end, rate=RATE)
    added = t.astype(np.float64) - music
    b = int(BEAT * RATE)
    first = np.sqrt(np.mean(added[info["start_frame"]:info["start_frame"] + b] ** 2))
    last = np.sqrt(np.mean(added[end - b:end] ** 2))
    assert 20 * np.log10(last / first) > 3.0


def test_silent_reference_uses_default_level():
    t = np.zeros((RATE, 2), np.float32)
    info = fills.place_fill(t, fills.make_fill("sweep", BEAT, RATE, length_beats=1), RATE, rate=RATE)
    assert info["ref_rms_db"] == pytest.approx(-20.0, abs=0.01)
    assert info["fill_rms_db"] == pytest.approx(-20.0 + fills.SWEEP_LEVEL_DB, abs=0.05)


def test_works_without_library(tmp_path):
    for lib in (None, tmp_path / "missing"):
        y, meta = fills.make_fill("perc_fill", BEAT, RATE, length_beats=1, library=lib, seed=0)
        assert meta["source"] == "synth" and np.abs(y).max() > 0.99


def _tiny_library(root):
    from djai.lean.sounds import SoundEntry, write_manifest
    rng = np.random.default_rng(0)
    entries = []
    (root / "clap").mkdir(parents=True)
    for i in range(1, 4):
        n = int(0.2 * RATE)
        y = rng.standard_normal(n) * np.exp(-np.arange(n) / (0.03 * RATE)) * 0.5
        rel = f"clap/vcsl__claps_clap_rr{i}.wav"
        sf.write(str(root / rel), y.astype(np.float32), RATE, subtype="PCM_24")
        entries.append(SoundEntry(path=rel, category="clap", name=f"vcsl__claps_clap_rr{i}",
                                  source="vcsl", license="CC0-1.0", duration_s=0.2))
    write_manifest(root / "manifest.json", entries)


def test_uses_library_round_robins(tmp_path):
    _tiny_library(tmp_path)
    y, meta = fills.make_fill("clap_roll", BEAT, RATE, length_beats=1, library=tmp_path, seed=0, style="pop")
    assert meta["source"] == "library"
    assert len(set(meta["samples"])) == 3             # cycles the round robins
    assert np.abs(y[-1]).max() == 0.0
    # a kind the tiny library has no samples for falls back to synthesis
    _, m2 = fills.make_fill("tom_fill", BEAT, RATE, length_beats=1, library=tmp_path, seed=0)
    assert m2["source"] == "synth"


def test_choose_fill_contexts_and_style():
    for ctx in fills.CONTEXTS:
        for s in range(8):
            c = fills.choose_fill(ctx, 124, 0.7, s)
            assert c.kind in fills.FILL_KINDS and c.length_beats in fills.LENGTHS
            assert -20 <= c.level_db <= -10
            assert c == fills.choose_fill(ctx, 124, 0.7, s)
    pop = {fills.choose_fill("intro_end", 100, 0.5, s, style="pop").kind for s in range(20)}
    house = {fills.choose_fill("intro_end", 124, 0.5, s, style="afro_house").kind for s in range(20)}
    assert "snare_roll" in pop and "clap_roll" not in pop
    assert "clap_roll" in house and "perc_fill" in house and "snare_roll" not in house
    c2v = [fills.choose_fill("chorus_to_verse", 124, 0.3, s) for s in range(10)]
    assert all(c.length_beats == 0.5 and c.level_db <= -14 for c in c2v)
    assert {fills.choose_fill("outro", 124, 0.5, s).kind for s in range(20)} >= {"sweep"}
    with pytest.raises(ValueError):
        fills.choose_fill("drop", 124, 0.5, 0)
    with pytest.raises(ValueError):
        fills.make_fill("clap_roll", BEAT, RATE, length_beats=3)


def _groove_with_offbeat_hit(seed=0):
    """Two bars of quiet music with a bright off-beat hit exactly where the last half
    beat's window starts, then the bar the fill goes on, which has no such hit."""
    rng = np.random.default_rng(seed)
    bar = int(4 * BEAT * RATE)
    x = 0.01 * _band(rng, 3 * bar, 200, 8000)
    t = np.arange(int(0.05 * RATE)) / RATE
    hit = (0.5 * _band(rng, len(t), 1000, 8000).T * np.exp(-t / 0.012)).T
    for k in (1, 2):
        s = k * bar - int(BEAT * RATE / 2)
        x[s:s + len(t)] += hit
    return x.astype(np.float32), bar


def test_band_power_same_time_resolution_at_any_rate():
    # the placement runs at the render rate, the critic at 22.05 kHz: a hit at the very
    # start of a window has to weigh the same in both or they disagree by 10 dB
    from scipy.signal import resample_poly
    music, bar = _groove_with_offbeat_hit()
    w = int(BEAT * RATE / 2)
    hit, plain = music[bar - w:bar], music[3 * bar - w:3 * bar]

    def contrast(x, y, rate):
        return 10 * np.log10(fills._band_power(x, rate).sum() / fills._band_power(y, rate).sum())
    half = [resample_poly(x, 1, 2, axis=0) for x in (hit, plain)]
    assert contrast(hit, plain, RATE) == pytest.approx(contrast(*half, RATE // 2), abs=1.0)


def test_join_fill_cap_holds_at_the_critics_rate_and_against_each_reference():
    from scipy.signal import resample_poly
    music, bar = _groove_with_offbeat_hit()
    t = music.copy()
    end = 3 * bar
    fill = fills.make_fill("clap_roll+sweep", BEAT, RATE, length_beats=2, seed=0)
    n = len(fill[0])
    expect = [music[end - k * bar - n:end - k * bar] for k in (1, 2)]
    info = fills.place_fill(t, fill, end, rate=RATE, expect=expect,
                            fullband_max_db=fills.JOIN_FULLBAND_MAX_DB)
    w = int(BEAT * RATE / 2)
    def power(x):
        return fills._band_power(resample_poly(x, 1, 2, axis=0), RATE // 2)
    win = power(t[end - w:end])
    for k in (1, 2):                                     # the critic may keep only one reference
        ref = power(music[end - k * bar - w:end - k * bar])
        added = 10 * np.log10(np.maximum(win - ref, 0).sum() / ref.sum())
        assert added <= fills.JOIN_FULLBAND_MAX_DB + 0.5
    assert info["audibility"]["novelty"]["region_snr_db"] >= fills.AUDIBLE_MIN_DB  # still pokes through
    assert np.array_equal(t[end:], music[end:])


def test_lowering_is_measured_again_when_novelty_is_not_linear_in_gain():
    # the music under the fill is hotter than the groove: novelty does not fall dB for dB
    # with the fill's gain, so one lowering step leaves it over the cap
    rng = np.random.default_rng(3)
    n = int(1.5 * RATE)
    groove = 0.02 * _band(rng, n, 200, 8000)
    under = 0.025 * _band(rng, n, 200, 8000)
    t = under.astype(np.float32).copy()
    fill = fills.make_fill("snare_roll", BEAT, RATE, length_beats=1, seed=0)
    info = fills.place_fill(t, fill, n, 3.0, rate=RATE, expect=[groove, groove],
                            fullband_max_db=-1.0)
    assert info["audibility"]["novelty"]["fullband_db"] <= -1.0 + 0.1


@pytest.mark.parametrize("groove_amp", [(0.01, 0.01), (0.03, 0.002)], ids=["music_rises", "refs_disagree"])
def test_music_own_change_does_not_mute_the_fill(groove_amp):
    # the critic's novelty includes what the music itself does in the window: that part is
    # not the fill's to answer for, and no gain can remove it
    rng = np.random.default_rng(4)
    n = int(1.5 * RATE)
    under = 0.03 * _band(rng, n, 200, 8000)
    t = under.astype(np.float32).copy()
    expect = [a * _band(rng, n, 200, 8000) for a in groove_amp]
    fill = fills.make_fill("snare_roll", BEAT, RATE, length_beats=1, seed=0)
    info = fills.place_fill(t, fill, n, rate=RATE, expect=expect, fullband_max_db=-1.0)
    added = t.astype(np.float64) - under
    w = fills.audit_window(fill[1], len(fill[0]), RATE)
    assert fills._power_db(np.mean(added[-w:] ** 2) / np.mean(under[-w:] ** 2)) > -20.0
    assert info["gain_db"] > info["floor_gain_db"] - 12.0
    assert info["limit"] == "fullband"


# BPMs of a real 10-song set: DJAI-090, every intro carried the same cue fill because
# djedit's seed is len(name), the same for every two-character song name
SET_BPMS = (94.9953, 96.0, 98.5, 108.0, 112.4, 89.9985, 104.2, 128.0, 70.0005, 124.0)


def test_cue_fill_varies_between_songs_with_the_same_seed():
    kinds = [fills.choose_fill("intro_end", b, 0.6, 2).kind for b in SET_BPMS]
    assert len(set(kinds)) >= 3
    assert kinds == [fills.choose_fill("intro_end", b, 0.6, 2).kind for b in SET_BPMS]


def test_cue_fill_menu_has_sweep_only_and_each_kind_renders_with_its_length():
    pop = {fills.choose_fill("intro_end", b, 0.6, s, style="pop") for b in SET_BPMS for s in range(20)}
    assert {c.kind for c in pop} >= {"snare_roll", "tom_fill", "sweep", "clap_roll+sweep"}
    for c in pop:
        y, _ = fills.make_fill(c.kind, BEAT, RATE, length_beats=c.length_beats, seed=0, style=c.style)
        assert np.abs(y[-1]).max() == 0.0


def test_avoid_gives_a_set_no_back_to_back_repeat():
    def walk():
        out, prev = [], None
        for b in SET_BPMS:
            prev = fills.choose_fill("intro_end", b, 0.6, 2, avoid=prev).kind
            out.append(prev)
        return out
    kinds = walk()
    assert all(a != b for a, b in zip(kinds, kinds[1:]))
    assert kinds == walk()


def test_a_lone_thin_groove_bar_does_not_bury_the_fill():
    # one groove bar a little under the music leaves the fill almost no room against that bar
    # alone, while the listener's groove has plenty: "inaudible" is the worse failure (DJAI-085)
    rng = np.random.default_rng(5)
    n = int(1.5 * RATE)
    under = 0.03 * _band(rng, n, 200, 8000)
    t = under.astype(np.float32).copy()
    expect = [0.04 * _band(rng, n, 200, 8000), 0.0245 * _band(rng, n, 200, 8000)]
    fill = fills.make_fill("snare_roll", BEAT, RATE, length_beats=1, seed=0)
    info = fills.place_fill(t, fill, n, rate=RATE, expect=expect, fullband_max_db=-1.0)
    nov = info["audibility"]["novelty"]
    assert min(nov["region_snr_db"], nov["phone_region_snr_db"]) >= 0.0          # the old rule: -6.6 dB
    assert max(nov["fullband_db"], nov["phone_fullband_db"]) <= -1.0 + 0.1
