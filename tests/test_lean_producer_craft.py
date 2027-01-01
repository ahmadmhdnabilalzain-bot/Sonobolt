"""A take keeps the song's place in the bar: the score is refused before a render finds the singer late."""
from djai.lean.producer import score


def _score(at: float) -> dict:
    return {"style": "club", "bpm": 128, "bars": 40, "key": "G minor",
            "sections": [{"name": "verse", "kind": "verse", "from": 1, "to": 41, "energy": 0.5}],
            "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [26.1, 30], "at": at}]}]}


def _said(at: float) -> list[str]:
    return [w for w in score.check(_score(at)) if "sixteenths" in w]


def test_a_take_put_off_its_place_in_the_bar_is_refused_with_where_it_belongs():
    (wrong,) = _said(25)
    assert "+47 ms" in wrong and "(at 25.1)" in wrong


def test_a_take_that_keeps_its_fraction_passes():
    assert not _said(25.1) and not _said(25.1 + 0.0625) and not _said(25.1 + 3)
