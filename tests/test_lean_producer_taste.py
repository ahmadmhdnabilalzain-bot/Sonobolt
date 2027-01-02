"""What is left of the taste work: hearing the original before the plan, and the scores to try for a drop's lead. No test reaches a
real listener."""
import json
from types import SimpleNamespace

from djai.lean import listen_api
from djai.lean.producer import taste

from test_lean_producer_ears import RATE, Material, level, score


class Hears:
    """Answers by what is in the clip: the singer's tone or not."""
    off = ""

    def __init__(self):
        self.prompts = []

    def __call__(self, mono, rate, prompt, accept=None):
        self.prompts.append(prompt)
        sung = level(mono[:2 * RATE], 1000.0, RATE) > 0.03
        text = json.dumps({"family": "Arabic pop", "region": "Gulf", "carrier": "the singer" if sung else "a reed", "own_hook": "no" if sung else "yes"})
        if accept:
            accept(text)
        return text


class Silent(Hears):
    def __call__(self, mono, rate, prompt, accept=None):
        raise listen_api.ListenerFailed("timed out", 1)


def test_the_song_is_heard_passage_by_passage_before_the_plan():
    known = taste.know(Material(), Hears())
    assert [p["from"] for p in known["passages"]] == [1, 9, 17, 25]
    assert known["family"] == "Arabic pop" and known["region"] == "Gulf" and known["own_hook_bars"] == [1, 25]
    assert "family: Arabic pop (4 of 4 passages)" in known["text"] and "a lead from a listening model" in known["text"] and "sing back" not in known["text"]


def test_an_answer_is_kept_only_where_a_measurement_or_another_passage_repeats_it():
    class Liar(Hears):
        """A reed everywhere, a figure in one passage only, and a new family each time."""

        def __call__(self, mono, rate, prompt, accept=None):
            self.prompts.append(prompt)
            n = len(self.prompts)
            return json.dumps({"family": f"family {n}", "region": "Gulf", "carrier": "a reed", "own_hook": "yes" if n == 2 else "no"})

    known = taste.know(Material(), Liar())
    assert known["family"] is None and known["region"] == "Gulf" and known["own_hook_bars"] == []
    assert [p["from"] for p in known["passages"] if p["carrier"]] == [25]        # the one passage where nobody sings
    assert "family: not agreed" in known["text"]


def test_without_ears_the_song_is_said_not_to_have_been_heard():
    assert taste.know(Material(), None)["text"].startswith("NOT HEARD")
    assert taste.know(Material(), Silent())["text"].startswith("NOT HEARD")


def test_the_gate_that_was_passes_and_refuses_nothing_and_asks_nothing(tmp_path):
    ask = Hears()
    got = taste.gate(tmp_path, tmp_path, ask, originals=("oud",))
    assert got["verdict"] == "not listened" and not got["ok"] and got["text"] == "" and not ask.prompts


# ------------------------------------------------------------------ the candidates
def fits(monkeypatch, *sounds):
    """Stands in the instruments builder's choice: these sounds, under song bars 3 to 5."""
    offered = [{"sound": s, "values": {"ornament": 0.0}, "play": {"under": "melody", "song": [3, 5], "octave": 0}} for s in sounds]
    asked = []
    monkeypatch.setattr(taste, "instrument_fit", SimpleNamespace(best=lambda material, originals=(): asked.append(list(originals)) or offered))
    return asked


def with_figure():
    m = Material()
    m.figure = {"part": "melody", "take": [3, 5], "bars": 2}
    return m


def lead_tracks(the_score, **has):
    return [t for t in the_score["tracks"] if all(t.get(k) == v for k, v in has.items())]


def test_the_candidates_are_the_song_s_own_hook_first_then_instruments_that_fit_then_what_was_written(monkeypatch):
    asked = fits(monkeypatch, "zither.qanun", "strings.violin")
    got = taste.candidates(score(), with_figure(), ("oud",))
    assert [n for n, _ in got] == ["the song's own hook", "the song's own hook with zither.qanun under it",
                                   "the song's own hook with strings.violin under it", "as written"]
    assert asked == [["oud"]]
    under = lead_tracks(got[1][1], sound="zither.qanun")[0]
    assert under["play"] == [{"under": "melody", "song": [3, 5], "octave": 0, "from": 17, "to": 25}] and under["values"] == {"ornament": 0.0}


def test_where_no_instrument_fits_the_recorded_hook_stands_alone(monkeypatch):
    fits(monkeypatch)
    assert [n for n, _ in taste.candidates(score(), with_figure())] == ["the song's own hook", "as written"]


def test_the_song_s_own_hook_takes_the_drop_and_the_written_lead_leaves_it(monkeypatch):
    fits(monkeypatch)
    own = dict(taste.candidates(score(), Material()))["the song's own hook"]
    written = [p for t in lead_tracks(own, name="hook") for p in t["play"]]
    assert all(p["to"] <= 17 or p["from"] >= 25 for p in written), written
    assert [(p["take"], p["at"]) for p in lead_tracks(own, part="melody")[0]["play"]] == [([13, 17], 17), ([13, 17], 21)]


def test_the_recorded_hook_is_taken_from_the_bars_of_the_song_s_figure(monkeypatch):
    fits(monkeypatch)
    own = dict(taste.candidates(score(), with_figure()))["the song's own hook"]
    takes = lead_tracks(own, part="melody")[0]["play"]
    assert [p["take"] for p in takes] == [[3, 5]] * 4 and [p["at"] for p in takes] == [17, 19, 21, 23]
