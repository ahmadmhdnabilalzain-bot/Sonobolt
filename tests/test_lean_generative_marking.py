"""The output mark carries the invoice number (DJAI-301): the mapping, the wiring behind a default-off setting, the reader.

Synthetic audio from ``test_lean_generative_watermark.music``; no network. Not heard by anyone: strength is the owner's call by ear.
"""
from __future__ import annotations

import shutil

import numpy as np
import pytest
import soundfile as sf
from test_lean_generative_watermark import music

from djai.lean import SAMPLE_RATE
from djai.lean.audio_io import encode_mp3, load, true_peak_dbtp
from djai.lean.generative import marking, watermark as wm

KEY = b"test-key-not-a-secret"
INVOICE = "DJAI-2026-000123"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


# ---------------------------------------------------------------- mapping
@pytest.mark.parametrize("number", ["DJAI-2026-000001", "DJAI-2026-000123", "DJAI-2026-999999", "DJAI-2035-123456",
                                    "DJAI-2041-1048575"])
def test_invoice_mapping_round_trips(number):
    p = wm.payload_for_invoice(number)
    assert 0 <= p < 1 << 24
    assert wm.invoice_from_payload(p) == number


def test_every_six_digit_sequence_fits_in_all_sixteen_years():
    for seq in (1, 2, 500_000, 999_999):
        for year in (2026, 2041):
            n = f"DJAI-{year}-{seq:06d}"
            assert wm.invoice_from_payload(wm.payload_for_invoice(n)) == n


@pytest.mark.parametrize("bad", ["DJAI-2025-000001", "DJAI-2042-000001", "DJAI-2026-000000", "DJAI-2026-1048576",
                                 "DJAI-2026-12345", "XJAI-2026-000001", "", "DJAI-2026-0000001", "abcd1234"])
def test_invoice_mapping_refuses_what_does_not_fit(bad):
    with pytest.raises(ValueError):
        wm.payload_for_invoice(bad)


def test_payload_round_trips_through_the_mark_bits():
    for number in ("DJAI-2026-000001", "DJAI-2041-1048575"):
        job = wm.payload_for_invoice(number)
        back, ok = wm._bits_to_job(wm.payload_bits(job))
        assert ok and wm.invoice_from_payload(back) == number


# ---------------------------------------------------------------- the file marker
def _wav(tmp_path, seconds=30.0, level=None):
    x = music(seconds)
    if level is not None:
        x = (x / np.abs(x).max() * level).astype(np.float32)
    p = tmp_path / "mix.wav"
    sf.write(str(p), x, SAMPLE_RATE, subtype="FLOAT")
    return p, x


def test_off_by_default_and_without_a_request_nothing_changes(tmp_path, monkeypatch):
    for k in ("DJAI_WATERMARK", "DJAI_WATERMARK_STRENGTH"):
        monkeypatch.delenv(k, raising=False)
    from djai.lean.web.settings import Settings
    s = Settings(data_dir=tmp_path / "d")
    assert s.watermark is False
    assert marking.request_for(s, INVOICE) is None
    p, _ = _wav(tmp_path, 5.0)
    before = p.read_bytes()
    assert marking.mark_master(p, SAMPLE_RATE, -3.0) is None
    assert p.read_bytes() == before


def test_switch_on_without_a_key_marks_nothing_and_says_so(tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_WATERMARK_KEY", raising=False)
    monkeypatch.delenv("DJAI_WATERMARK_KEY_FILE", raising=False)
    from djai.lean.web.settings import Settings
    said = []
    assert marking.request_for(Settings(data_dir=tmp_path / "d", watermark=True), INVOICE, said.append) is None
    assert said and "no key" in said[0]


def test_strength_out_of_range_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_WATERMARK_KEY", "k")
    from djai.lean.web.settings import Settings
    said = []
    s = Settings(data_dir=tmp_path / "d", watermark=True, watermark_strength=5.0)
    assert marking.request_for(s, INVOICE, said.append) is None
    assert said


@needs_ffmpeg
def test_on_gives_a_readable_invoice_number_in_the_encoded_mp3(tmp_path):
    p, _ = _wav(tmp_path, 30.0, level=0.5)
    with marking.active(marking.MarkRequest(INVOICE, 0.05, KEY)):
        rep = marking.mark_master(p, SAMPLE_RATE, -3.0)
    assert rep["marked"] is True
    mp3 = tmp_path / "mix.mp3"
    encode_mp3(p, mp3)
    d = wm.detect(load(mp3), SAMPLE_RATE, KEY)
    assert d.present and wm.invoice_from_payload(d.job) == INVOICE
    assert not wm.detect(load(mp3), SAMPLE_RATE, b"another-key").present


def test_blocks_give_the_same_result_as_one_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(marking, "BLOCK_FRAMES", 300 * wm.HOP)          # about 7 s: several blocks in 30 s
    p, x = _wav(tmp_path, 30.0, level=0.5)
    with marking.active(marking.MarkRequest(INVOICE, 0.05, KEY)):
        marking.mark_master(p, SAMPLE_RATE, -3.0)
    y = sf.read(str(p), dtype="float32", always_2d=True)[0]
    ref, _ = wm.embed(x, SAMPLE_RATE, KEY, wm.payload_for_invoice(INVOICE))
    assert np.max(np.abs(y - ref)) < 1e-3                               # block edges match a whole-file pass
    assert wm.detect(y, SAMPLE_RATE, KEY).job == wm.payload_for_invoice(INVOICE)


@needs_ffmpeg
def test_true_peak_stays_under_the_ceiling_after_marking(tmp_path):
    p, _ = _wav(tmp_path, 30.0, level=10 ** (-3.2 / 20))                # right under the -3 dBTP ceiling
    with marking.active(marking.MarkRequest(INVOICE, 0.08, KEY)):
        rep = marking.mark_master(p, SAMPLE_RATE, -3.0)
    assert rep["marked"]
    assert true_peak_dbtp(p) <= -2.9                                    # FFmpeg's meter rounds to 0.1 dB


def test_a_failure_to_mark_is_logged_and_never_raises(tmp_path, monkeypatch):
    p, _ = _wav(tmp_path, 5.0)
    before = p.read_bytes()

    def boom(*a, **k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(marking, "mark_file", boom)
    with marking.active(marking.MarkRequest(INVOICE, 0.05, KEY)):
        rep = marking.mark_master(p, SAMPLE_RATE, -3.0)
    assert rep == {"marked": False, "error": "RuntimeError"}
    assert p.read_bytes() == before
    monkeypatch.undo()
    with marking.active(marking.MarkRequest(INVOICE, 0.05, KEY)):                  # a missing file too
        assert marking.mark_master(tmp_path / "nope.wav", SAMPLE_RATE, -3.0)["marked"] is False


@needs_ffmpeg
def test_render_master_still_delivers_an_mp3_when_marking_fails(tmp_path, monkeypatch):
    """The renderer's own step: the MP3 comes out and the limiter row says the mark failed."""
    import importlib
    r = importlib.import_module("djai.lean.mix.render")
    p, _ = _wav(tmp_path, 5.0, level=0.5)
    calls = []
    buf = type("B", (), {"finalize": lambda self, n: calls.append(n)})()
    st = type("St", (), {})()
    st.wav, st.rate, st.ceiling_dbtp, st.out_dir, st.out, st.buf = p, SAMPLE_RATE, -3.0, tmp_path, np.zeros((1, 2), np.float32), buf
    st.master_ceiling_dbtp = -3.0
    monkeypatch.setattr(r, "_ride_and_clamp", lambda s: {})

    def boom(*a, **k):
        raise OSError("x")
    monkeypatch.setattr(marking, "mark_file", boom)
    with marking.active(marking.MarkRequest(INVOICE, 0.05, KEY)):
        lim, _wav_tp, _mp3_tp, n = r._master_files(st)
    assert lim["watermark"]["marked"] is False
    assert (tmp_path / "mix.mp3").is_file() and n == 1


# ---------------------------------------------------------------- reader
@needs_ffmpeg
def test_reader_prints_the_invoice_number_or_no_mark(tmp_path, monkeypatch, capsys):
    p, _ = _wav(tmp_path, 30.0, level=0.5)
    keyfile = tmp_path / "key.txt"
    keyfile.write_text("test-key-not-a-secret\n")
    monkeypatch.setenv("DJAI_WATERMARK_KEY_FILE", str(keyfile))
    assert wm.main(["read", str(p)]) == 0
    assert capsys.readouterr().out.startswith("no mark")
    with marking.active(marking.MarkRequest(INVOICE, 0.05, KEY)):
        marking.mark_master(p, SAMPLE_RATE, -3.0)
    assert wm.main(["read", str(p)]) == 0
    capsys.readouterr()
    assert wm.main(["read", str(p)]) == 0
    out = capsys.readouterr().out.strip().splitlines()[-1]
    assert out.startswith(INVOICE) and "score" in out
    keyfile.write_text("wrong")
    wm.main(["read", str(p)])
    assert capsys.readouterr().out.startswith("no mark")


def test_reader_needs_a_key(monkeypatch, capsys):
    monkeypatch.delenv("DJAI_WATERMARK_KEY", raising=False)
    monkeypatch.delenv("DJAI_WATERMARK_KEY_FILE", raising=False)
    assert wm.main(["read", "x.wav"]) == 2
    assert "no key" in capsys.readouterr().err
    assert wm.main([]) == 2
