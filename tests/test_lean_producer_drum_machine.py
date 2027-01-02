"""The layered drum generators (DJAI-683): what each promises, measured on the samples. Made-up recordings stand for the
packs, so nothing here needs a fetched file. None of this says a drum sounds good."""
import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from djai.lean.producer import drum_maker as M

RATE = 44100


def t(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def band(x, low=None, high=None):
    kind, hz = ("bandpass", [low, high]) if low and high else ("highpass", low) if low else ("lowpass", high)
    return sosfiltfilt(butter(4, hz, kind, fs=RATE, output="sos"), x, axis=0)


def energy(x):
    return float(np.sum(np.square(x)))


def note(x, start=0.08, seconds=0.3):
    seg = x[int(start * RATE): int((start + seconds) * RATE)]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 18))
    return np.argmax(spec) * RATE / (1 << 18)


def falls(x, db=-20):
    e = M.envelope(x, RATE)
    return np.flatnonzero(e >= e.max() * 10 ** (db / 20))[-1] / RATE


def thump(at=0.0, sign=1.0, seconds=0.4):
    """A made bass-drum recording: a 60 Hz ring and a short knock, ``at`` seconds into the file."""
    x = t(seconds)
    body = np.sin(2 * np.pi * 60 * x) * np.exp(-x / 0.08) + 0.6 * np.sin(2 * np.pi * 900 * x) * np.exp(-x / 0.004)
    return sign * 0.8 * np.concatenate((np.zeros(int(at * RATE)), body))


def claps(lead=0.03):
    """A made group clap: two soft early hands, then all of them ``lead`` seconds later."""
    rng = np.random.default_rng(5)
    out = np.zeros(int(0.3 * RATE))
    for at, level in ((0.0, 0.2), (lead / 2, 0.3), (lead, 1.0)):
        a = int(at * RATE)
        n = len(out) - a
        out[a:] += level * rng.standard_normal(n) * np.exp(-np.arange(n) / (0.012 * RATE))
    return np.stack((out, out), 1) * 0.3


def kick(**over):
    v = {"tune": 50.0, "length": 0.4, "punch": 0.6, "click": 0.4, "drive": 0.4, **over}
    return M.kick(v, RATE, np.random.default_rng(1), recorded=thump())


def test_a_kick_strikes_on_its_beat():
    assert M.strike(kick(), RATE) <= 0.010


@pytest.mark.parametrize("hz", [41.2, 55.0, 61.7])
def test_the_body_of_a_kick_is_the_note_asked_for(hz):
    assert note(kick(tune=hz, length=0.7, drive=0.2)) == pytest.approx(hz, abs=1.0)


def test_length_is_how_long_the_kick_takes_to_die():
    short, long_ = falls(kick(length=0.2)), falls(kick(length=0.8))
    assert short < 0.2 and long_ > 2.5 * short


def test_click_adds_top_and_punch_adds_the_middle_low():
    assert energy(band(kick(click=1.0), 3000)) > 2 * energy(band(kick(click=0.0), 3000))
    first = slice(0, int(0.06 * RATE))
    with_, without = kick(punch=1.0, drive=0)[first], kick(punch=0.0, drive=0)[first]
    share = lambda x: energy(band(x, 90, 250)) / energy(x)
    assert share(with_) > 1.15 * share(without)


def test_drive_makes_the_kick_denser_at_the_same_peak():
    def crest(x):
        seg = x[: int(0.15 * RATE)]
        return np.abs(seg).max() / np.sqrt(np.mean(seg ** 2))

    assert np.abs(kick(drive=0)).max() == pytest.approx(np.abs(kick(drive=1)).max(), rel=0.02)
    assert crest(kick(drive=1)) < 0.85 * crest(kick(drive=0))


def test_a_layer_late_and_upside_down_is_put_in_step():
    ref = thump()
    got = M.align(thump(at=0.003, sign=-1), ref, RATE)
    n = int(0.05 * RATE)
    assert np.dot(got[:n], ref[:n]) > 0.98 * np.linalg.norm(got[:n]) * np.linalg.norm(ref[:n])


def test_the_recording_never_takes_low_end_away():
    v = {"tune": 60.0, "length": 0.4, "punch": 0.5, "click": 0.3, "drive": 0.0}
    alone = M.kick(v, RATE, np.random.default_rng(1), recorded=None)
    for sign, late in ((1, 0.0), (-1, 0.0), (1, 0.008), (-1, 0.0035)):
        both = M.kick(v, RATE, np.random.default_rng(1), recorded=thump(late, sign))
        low = lambda x: energy(band(x[: int(0.06 * RATE)], 40, 200)) / np.abs(x).max() ** 2
        assert low(both) >= 0.8 * low(alone), (sign, late)


def test_a_clap_is_loudest_where_it_is_written():
    v = {"length": 1.0, "snap": 0.5, "width": 0.5, "room": 0.3, "drive": 0.3, "tune": 0.0}
    x = M.clap(v, RATE, np.random.default_rng(2), recorded=[claps()])
    assert M.strike(x, RATE) <= 0.008
    assert x.shape[1] == 2 and not np.array_equal(x[:, 0], x[:, 1])


def test_onto_beat_cuts_the_early_hands_and_keeps_the_ring():
    x = claps(0.04)
    got = M.onto_beat(x, RATE)
    assert M.strike(x, RATE) > 0.035 and M.strike(got, RATE) <= 0.004
    assert len(got) >= len(x) - int(0.04 * RATE) and got[0] == pytest.approx([0, 0], abs=1e-6)


def test_a_hat_is_never_the_same_twice_and_always_the_same_again():
    rec = claps(0.0)
    v = {"tune": 0.0, "decay": 1.0}
    one, two = (M.vary(rec, v, RATE, np.random.default_rng(n)) for n in (1, 2))
    again = M.vary(rec, v, RATE, np.random.default_rng(1))
    assert np.array_equal(one, again)
    n = min(len(one), len(two))
    assert np.abs(one[:n] - two[:n]).max() > 0.01 * np.abs(one).max()
    assert len(M.vary(rec, {"tune": 0.0, "decay": 0.3}, RATE, np.random.default_rng(1))) < 0.5 * len(one)


def test_body_turns_the_clap_into_a_snare():
    def mid_low(body):
        v = {"length": 1.0, "snap": 0.4, "width": 0.3, "room": 0.0, "drive": 0.0, "tune": 0.0, "body": body}
        x = M.clap(v, RATE, np.random.default_rng(3), recorded=[])[: int(0.08 * RATE), 0]
        return energy(band(x, 150, 260)) / energy(x)

    assert mid_low(1.0) > 4 * mid_low(0.0)


# ---- the kits ------------------------------------------------------------------------------------------------------------

@pytest.fixture
def made_packs(tmp_path, monkeypatch):
    """Every file the kits ask for, as a made recording in a folder of its own."""
    import soundfile as sf

    from djai.lean.producer import packs, sounds_kits

    monkeypatch.setenv(packs.ENV, str(tmp_path))
    for pack, file in sounds_kits.needed():
        path = packs.packs()[pack].path(file)
        path.parent.mkdir(parents=True, exist_ok=True)
        x = thump() if "kick" in file or "drum_bass" in file else claps(0.02)[:, 0]
        sf.write(path, x, RATE, format="FLAC" if path.suffix == ".flac" else "WAV", subtype="PCM_24")
        monkeypatch.setattr(packs.Pack, "here", lambda self, file, folder=None: self.path(file, folder).is_file())
    return sounds_kits


def test_every_style_has_a_kick_a_clap_and_hats_that_strike_on_the_beat(made_packs):
    from djai.lean.producer import sound_registry as R
    from djai.lean.producer.score import ROLES

    for style in ("club", "house", "afro", "amapiano", "reggaeton", "khaleeji"):
        for piece in ("kick", "clap", "hat", "openhat", "shaker", "ride", "perc"):
            s = R.sounds()[f"kit.{style}_{piece}"]
            assert s.kind == "drum" and s.role in ROLES and s.ready(), s.name
            x = s.make([R.Event(0.5, 0.1, 0, 1.0, 0)], RATE, s.values())
            assert x.dtype == np.float32 and x.shape[1] == 2, s.name
            assert 0.5 <= np.argmax(np.abs(x).max(1) > 1e-4) / RATE + 1e-3 and M.strike(x[int(0.5 * RATE):], RATE) <= 0.012, s.name


def test_softer_is_quieter_and_a_new_kick_ends_the_one_before(made_packs):
    from djai.lean.producer import sound_registry as R

    s = R.sounds()["kit.club_kick"]
    loud, soft = (np.abs(s.make([R.Event(0, 0.1, 0, v, 0)], RATE, s.values())).max() for v in (1.0, 0.5))
    assert soft == pytest.approx(loud * 0.5 ** 1.5, rel=0.1)
    long_ = s.values({"length": 1.5})
    alone = s.make([R.Event(0, 0.1, 0, 1.0, 0)], RATE, long_)
    two = s.make([R.Event(0, 0.1, 0, 1.0, 0), R.Event(0.2, 0.1, 0, 1.0, 1)], RATE, long_)
    after = two[int(0.35 * RATE):len(alone)]
    assert np.abs(after - alone[int(0.15 * RATE):][:len(after)]).max() < 0.05
    assert np.abs(two).max() < 1.15 * np.abs(alone).max()


def test_a_kit_without_its_recordings_is_not_ready(tmp_path, monkeypatch):
    from djai.lean.producer import packs, sound_registry

    monkeypatch.setenv(packs.ENV, str(tmp_path))
    assert not sound_registry.sounds()["kit.club_kick"].ready()


def test_a_kick_falls_fast_and_then_rings():
    """As the kick of a measured remix does (docs/research/producer/remix-parts.json): 10 dB down within some tens of
    milliseconds, 20 dB down only after about a fifth of a second."""
    x = kick(drive=0.55)
    assert falls(x, -10) < 0.08 and 0.15 < falls(x, -20) < 0.30


def test_a_kit_can_be_credited_and_owes_nobody():
    """The renderer refuses a sound whose recordings cannot be told; all the kits' are CC0."""
    from djai.lean.producer import credits, drum_kits

    for style in drum_kits.KICKS:
        for piece in ("kick", "clap", "hat", "openhat", "shaker", "ride", "perc"):
            found = credits.sources(f"kit.{style}_{piece}")
            assert found and all(file.license.startswith("CC0") for _, file in found), (style, piece)


def test_air_lifts_a_claps_top_and_takes_from_its_upper_middle():
    def tilt(air):
        v = {"length": 1.0, "snap": 0.4, "width": 0.5, "room": 0.0, "drive": 0.0, "tune": 0.0, "air": air}
        x = M.clap(v, RATE, np.random.default_rng(3), recorded=[])[: int(0.08 * RATE), 0]
        return energy(band(x, 8000)) / energy(band(x, 2000, 4000))

    assert tilt(1.0) > 4 * tilt(0.0)


def test_wide_tops_differ_between_the_sides_above_the_middle_only(made_packs):
    from djai.lean.producer import sound_registry as R

    s = R.sounds()["kit.club_shaker"]
    narrow, wide = (s.make([R.Event(0, 0.1, 0, 1.0, 0)], RATE, s.values({"width": w})) for w in (0.0, 1.0))
    assert np.array_equal(narrow[:, 0], narrow[:, 1])
    side, mid = wide[:, 0] - wide[:, 1], wide[:, 0] + wide[:, 1]
    assert energy(band(side, 7000)) > 0.3 * energy(band(mid, 7000))
    assert energy(band(side, None, 1500)) < 0.05 * energy(band(mid, None, 1500))


def test_a_score_with_kit_sounds_renders_to_the_end(made_packs):
    """A merge once lost what ``credits`` asks the kits for, and every score with a kit sound crashed at the end of its
    render. So: a whole render of each piece, through the real renderer and credits."""
    from test_lean_producer_promises import Song

    from djai.lean.producer import render, render_cache

    pieces = ("kick", "clap", "hat", "openhat", "shaker", "ride", "perc")
    tracks = [{"name": p, "sound": f"kit.club_{p}", "play": [{"pattern": "x...x...x...x...", "from": 1, "to": 3}]} for p in pieces]
    score = {"style": "club", "bpm": 128, "bars": 16, "key": "A minor",
             "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}], "tracks": tracks}
    got = render.render(score, Song(), bars=(1, 3), cache=render_cache.Cache(folder=None), workers=1)
    assert all(np.abs(got.tracks[p]).max() > 1e-3 for p in pieces) and np.abs(got.mix).max() > 0.05
    assert got.report["credits"] == []


def share(x, low, high):
    return 10 * np.log10(energy(band(x, low, high)) / energy(x))


def test_the_click_is_a_set_part_of_the_whole_whatever_the_body_does():
    for sustain in (0.0, 1.0):
        assert -28 < share(kick(click=0.6, sustain=sustain), 2000, 6000) < -21, sustain
    assert share(kick(click=0.0, drive=0.0), 2000, 6000) < -36


def test_sustain_holds_the_body():
    def level(x, at):
        return 20 * np.log10(np.abs(band(x, 30, 200))[int((at - 0.01) * RATE): int((at + 0.01) * RATE)].max())

    held, plain = kick(sustain=1.0, length=0.45), kick(sustain=0.0, length=0.45)
    assert level(held, 0.15) - level(held, 0.04) > -3 and level(plain, 0.15) - level(plain, 0.04) < -6


def test_a_kick_can_be_set_late_and_turned_over():
    plain, moved = kick(), kick(late_ms=5.0, flip=1.0)
    n = int(round(0.005 * RATE))
    assert np.allclose(moved[:n], 0) and np.allclose(moved[n: n + 4000], -plain[:4000])


def test_harmonics_give_the_kick_body_above_its_note():
    """The released kicks hold much more between 125 and 315 Hz than a sine and its click do."""
    plain, full = (kick(harmonics=h, punch=0.0, drive=0.0, sustain=0.7) for h in (0.0, 1.0))
    assert share(full, 100, 315) > share(plain, 100, 315) + 4 and note(full) == pytest.approx(note(plain), abs=1.0)


def test_club_has_air_now_and_the_one_before_is_kept_beside_it():
    """The listening test that once froze club was withdrawn (it could not tell the kits apart); by measurement club lacked
    air against released beats, so it is lifted as house and Afro house were, and the old beat can still be made."""
    from djai.lean.producer import drum_clips, drum_kits as K

    assert K.HAT_AIR["club"] > 0 and K.levels("club")["hat"] > K.LEVELS["hat"]

    class Song:
        key, chords = "A minor", []

    new, old = (drum_clips._score(name, "A minor", []) for name in ("club", "club_before"))
    hat = lambda score: next(t for t in score["tracks"] if t["name"] == "hat")
    assert hat(old)["level"] == K.LEVELS["hat"] and hat(old)["values"]["air"] == 0.0 and hat(new)["level"] > hat(old)["level"]
    assert [t["sound"] for t in old["tracks"]] == [t["sound"] for t in new["tracks"]]


def test_house_and_afro_have_more_hat_and_air(made_packs):
    from djai.lean.producer import drum_kits as K, sound_registry as R

    for style in ("house", "afro"):
        assert K.levels(style)["hat"] > K.LEVELS["hat"] and K.levels(style)["kick"] == 0
    hat = R.sounds()["kit.house_hat"]
    plain, airy = (hat.make([R.Event(0, 0.1, 0, 1.0, 0)], RATE, hat.values({"air": a, "width": 0}))[:, 0] for a in (0.0, 1.0))
    top = lambda x: energy(band(x, 6000)) / energy(band(x, 1000, 3000))
    assert top(airy) > 2 * top(plain) and hat.values()["air"] > 0


def test_a_recorded_beater_stays_out_of_the_upper_middle_where_the_kit_says_so(made_packs):
    """The made recording knocks at 900 Hz: house and Afro house keep it under their limit, club as it was."""
    from djai.lean.producer import sound_registry as R

    def knock(style):
        s = R.sounds()[f"kit.{style}_kick"]
        x = s.make([R.Event(0, 0.3, 0, 1.0, 0)], RATE, s.values({"click": 0.0, "drive": 0.0, "harmonics": 0.0}))[:, 0]
        return share(x[: int(0.05 * RATE)], 800, 1100)

    assert knock("afro") < knock("club") - 6 and knock("house") < knock("club") - 6


def test_the_afro_kick_is_not_the_same_hit_twice(made_packs):
    from djai.lean.producer import sound_registry as R

    def two(style):
        s = R.sounds()[f"kit.{style}_kick"]
        x = s.make([R.Event(i * 0.5, 0.3, 0, 1.0, i) for i in range(2)], RATE, s.values({"click": 0.0}))[:, 0].astype(float)
        a, b = x[: int(0.4 * RATE)], x[int(0.5 * RATE): int(0.9 * RATE)]
        return abs(falls(a) - falls(b)) / falls(a), abs(20 * np.log10(np.abs(a).max() / np.abs(b).max()))

    assert two("afro")[0] > 0.02 and two("afro")[1] > 0.2 and two("club")[1] < 0.05


def test_no_kit_kick_is_cut_in_the_low_middle_unless_it_is_asked():
    """One released kick is split out: no released range is known, so the cut is a switch that stands at 0."""
    from djai.lean.producer import sound_registry as R

    for style in ("club", "house", "afro", "amapiano", "reggaeton", "khaleeji"):
        assert R.sounds()[f"kit.{style}_kick"].params["dip_db"].default == 0, style


def test_a_dip_takes_the_kicks_low_middle_and_leaves_its_weight_and_click():
    def ratio(x, a, b, c, d):
        return 10 * np.log10(energy(band(x, a, b)) / energy(band(x, c, d)))

    plain, dipped = kick(harmonics=0.7, sustain=0.7, dip_db=0.0), kick(harmonics=0.7, sustain=0.7, dip_db=4.0)
    assert ratio(plain, 150, 500, 40, 100) - ratio(dipped, 150, 500, 40, 100) > 2.5
    assert abs(ratio(plain, 2000, 6000, 40, 100) - ratio(dipped, 2000, 6000, 40, 100)) < 1.2
