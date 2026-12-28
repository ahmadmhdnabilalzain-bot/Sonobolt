"""Words two songs share, only within one language, at their measured starts. Made-up songs and words."""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import wordfinder  # noqa: E402

RATE = 44100


def _folder(root, no, words, language, *, loud_rest=False):
    """A song whose words are 0.4 s tones; ``words``: (start_s, text, start_error_s)."""
    folder = root / no
    folder.mkdir()
    n = 24 * RATE
    voice, rest = np.zeros(n), np.zeros(n)
    said = []
    for at, word, wrong in words:
        t = np.arange(int(0.4 * RATE)) / RATE
        voice[int(at * RATE):int(at * RATE) + len(t)] = 0.3 * np.sin(2 * np.pi * 220 * t) * np.clip(t[::-1] / 0.01, 0, 1)
        said.append({"start": at + wrong, "end": at + 0.4 + wrong, "word": word, "p": 0.9})
    if loud_rest:
        rest = 0.4 * np.sin(2 * np.pi * 900 * np.arange(n) / RATE)
    for name, x in (("mix", voice + rest), ("vocals", voice), ("other", rest), ("drums", 0 * voice), ("bass", 0 * voice)):
        np.save(folder / f"{name}.npy", np.stack((x, x), 1).astype(np.float32))
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": 12, "sections": []}))
    (folder / "words.json").write_text(json.dumps(said))
    if language:
        (folder / "notes.json").write_text(json.dumps({"language": language}))


@pytest.fixture(scope="module")
def songs(tmp_path_factory):
    root = tmp_path_factory.mktemp("words")
    _folder(root, "01", [(4.0, "Sunrise!", 0.018), (8.0, "the", 0.0), (10.0, "harbour", 0.0)], "English")
    _folder(root, "02", [(6.0, "sunrise", -0.05), (8.0, "the", 0.0), (12.0, "lantern", 0.0)], "English", loud_rest=True)
    _folder(root, "03", [(6.0, "sunrise", 0.0), (10.0, "harbour", 0.0)], "Spanish")           # same letters, another language
    _folder(root, "04", [(5.0, "sunrise", 0.0)], None)                                        # language not known
    _folder(root, "05", [(4.0, "قَمَر", 0.0)], "Arabic")
    _folder(root, "06", [(6.0, "قمر", 0.01)], "Arabic")
    return root


def test_only_words_of_one_language_are_paired_at_their_measured_starts(songs):
    got = wordfinder.found(songs)
    links = {(x["language"], x["word"].lower().rstrip("!")): x for x in got["links"]}
    assert len(got["links"]) == 2 and got["not_known"] == ["04"], got
    sunrise = links["English", "sunrise"]["uses"]
    assert sorted(sunrise) == ["01", "02"]                       # not the Spanish song, not the one of unknown language
    assert sunrise["01"]["bar"] == pytest.approx(3.0, abs=0.004) and sunrise["02"]["bar"] == pytest.approx(4.0, abs=0.004)
    assert sunrise["01"]["clean"] and not sunrise["02"]["clean"]                              # song 02's music buries it
    arabic = next(x for x in got["links"] if x["language"] == "Arabic")
    assert sorted(arabic["uses"]) == ["05", "06"]                                             # vowel marks do not part them


def test_the_dj_reads_them_with_where_to_cue(songs, tmp_path):
    text = wordfinder.text(songs)
    assert abs(float(text.split("song 01 bar ")[1].split(",")[0]) - 3) < 0.004 and "same language only" in text and "not paired: song 04" in text
    assert '"the"' not in text and "harbour" not in text                       # a common word; a word in one song of a language
    assert wordfinder.text(tmp_path) == ""
