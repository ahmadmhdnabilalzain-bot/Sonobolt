"""Line ends with the held word, and the verse and chorus bars, on a made-up record and voice (DJAI-569)."""
import json

import numpy as np

from djai.lean.structure import sung

RATE = 44100


def tone(seconds, spans):
    x = np.zeros(int(seconds * RATE), np.float32)
    for a, b in spans:
        x[int(a * RATE):int(b * RATE)] = 0.3
    return x


def test_a_held_word_is_followed_to_where_the_voice_stops():
    heard = sung.voiced(tone(10, [(1.0, 3.6)]), RATE)
    assert abs(sung.held_end(heard, 2.0, float("inf")) - 3.6) < 0.05


def test_it_stops_at_the_next_line_and_never_moves_back():
    heard = sung.voiced(tone(10, [(1.0, 9.0)]), RATE)
    assert sung.held_end(heard, 2.0, 2.5) == 2.5
    assert sung.held_end(heard, 3.0, 2.5) == 3.0                     # two singers: the next line starts first
    assert abs(sung.held_end(heard, 2.0, float("inf")) - (2.0 + sung.HELD_S)) < 0.05
    assert sung.held_end(sung.voiced(tone(10, [(5.0, 6.0)]), RATE), 2.0, 9.0) == 2.0


def test_a_folder_gives_its_lines_and_its_verse_and_chorus_bars(tmp_path):
    def part(label, a, rows):
        return {"label": label, "number": 1, "start_bar": a, "end_bar": a + 2, "start_s": a * 2.0,
                "end_s": a * 2.0 + 4, "certainty": "likely", "lines": rows}

    def line(start, end, text):
        return {"start_s": start, "end_s": end, "certainty": "sure", "text": text}

    record = {"sections": [part("intro", 0, []), part("verse", 2, [line(4.0, 4.5, "abc")]),
                           part("chorus", 4, [line(8.0, 9.0, "def")])]}
    (tmp_path / "structure.json").write_text(json.dumps(record))
    assert sung.lines_and_bars(tmp_path) is None                     # no voice part
    np.save(tmp_path / "vocals.npy", np.stack([tone(12, [(4.0, 6.0), (8.0, 11.0)])] * 2, axis=1))
    got = sung.lines_and_bars(tmp_path)
    assert [(x["text"], x["start_s"], x["end_s"]) for x in got["lines"]] == [("abc", 4.0, 6.0), ("def", 8.0, 11.0)]
    assert [(x["start_bar"], x["end_bar"]) for x in got["verses"]] == [(2, 4)]
    assert [(x["start_bar"], x["end_bar"]) for x in got["choruses"]] == [(4, 6)]
