"""The draft of every style on the five test songs, as the studio's own rules read it (the lead, 2 January 2027): a draft its
studio refuses fails here. The songs are their numbers only (tests/fixtures/producer_sheets: tempo, bars, where the lines,
sections and tunes sit; no words, notes or audio); the chords are a loop in the key, the kick and builds are stand-ins."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from djai.lean.producer import doubling, draft, style_rules, styles
from djai.lean.producer.tunes import Tune
from test_lean_producer_draft import kick, proposer

SHEETS = sorted((Path(__file__).parent / "fixtures" / "producer_sheets").glob("*.json"), key=lambda p: int(p.stem))


def song(path: Path):
    d = json.loads(path.read_text(encoding="utf-8"))
    tunes = {k: Tune({**t, "notes": []}) for k, t in d["tunes"].items()}
    root, mode = d["key"].split()
    loop = (f"{root}m", f"{root}m", f"{root}m", f"{root}m") if mode == "minor" else (root, root, root, root)

    def kept(ranges):           # as ``voice_plan.share`` counts: sung length, a line that comes back once
        def heard(a, b):
            return sum(max(min(y, b) - max(x, a), 0) for x, y in ranges) / max(b - a, 1e-9)

        weights = [(places[0][1] - places[0][0], min(max(heard(a, b) for a, b in places), 1)) for places in d["lines"] if places]
        return {"lines": sum(w * h for w, h in weights) / max(sum(w for w, _ in weights), 1e-9)}

    parts = d["parts"]
    return SimpleNamespace(
        bpm=d["bpm"], bars=d["bars"], key=d["key"], cents=d["cents"], maqam=None, parts=parts, words=[], tunes=tunes,
        chords=[[b, loop[(b - 1) % 4]] for b in range(1, d["bars"] + 1)], sections=d["sections"], phrases=d["phrases"],
        lyrics={"lines": [{"places": p, "text": ""} for p in d["lines"]]}, loops=d["loops"], kept=kept, song=None,
        facts=lambda: {"bars": d["bars"], "parts": parts, "tunes": list(tunes), "key": d["key"]},
        figure=d["figure"], maqam_cents=None, clean_take=lambda part, a, b, highpass=None: (a, b))


@pytest.fixture(autouse=True)
def no_first_mix_render(monkeypatch):
    monkeypatch.setattr(draft, "MIX", lambda said, material, score: None, raising=False)


def drafted(style: str, sheet: Path) -> dict:
    """The draft as the studio makes it: the form the style's own tool picks for this song."""
    return draft.draft(song(sheet), style, kick=kick, offers=proposer([]), asked="the test")


# what the studio refuses today, each until its part is mended: (song, style) -> what is refused
KNOWN = {("99", "future_rave"): "the form's second mix-in repeats the first with nothing new (train 7)"}


@pytest.mark.parametrize("style", styles.names())
@pytest.mark.parametrize("sheet", SHEETS, ids=lambda p: p.stem)
def test_the_draft_of_a_test_song_keeps_its_style_s_rules(request, sheet, style):
    if why := KNOWN.get((sheet.stem, style)):
        request.applymarker(pytest.mark.xfail(reason=why, strict=False))
    got = drafted(style, sheet)
    # a build's growing parts are the build proposer's, which tries them on audio (here a stand-in of one roll): its own tests
    assert [x for x in got["broken"] if "things that grow" not in x] == []


@pytest.mark.xfail(any(d["kind"] == "saturation" for d in doubling.BAND_STRIP), strict=False,
                   reason="doubling.py's band carries saturation, which the rules refuse on a recording: the synth builder mends "
                          "it (the lead, 2 January)")
@pytest.mark.parametrize("style", styles.names())
def test_the_band_the_first_mix_may_lay_over_a_recorded_hook_keeps_the_rules(style):
    for sheet in SHEETS:
        score = drafted(style, sheet)["score"]
        lead = next((t for t in score["tracks"] if t.get("part") in ("music", "melody") and t.get("role") == "lead"), None)
        if lead:
            doubled = doubling.band(score, lead["name"])
            assert [x for x in style_rules.faults(doubled, song(sheet)) if "saturation" in x] == []
            return
    pytest.skip("no draft of these songs leads with a recording in this style")
