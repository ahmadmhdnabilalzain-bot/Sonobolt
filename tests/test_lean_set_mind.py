"""The DJ's part in ordering a set (``set_mind``), on made-up songs with the model handed in as a function. These tests
show what the software asks, refuses and records. No order has been heard."""
import argparse
import json
import re

import pytest

from djai.lean import cli, dj_mind, ear_audit, knowledge, set_mind, setplan

TITLE, ARTIST = "Zzyzx Title", "Qqfoo Artist"


def S(i, bpm, energy, **kw):
    return {"id": i, "title": f"{TITLE} {i}", "bpm": bpm, "energy": energy, **kw}


# eight songs whose tempo and energy climb together, so that the solver's order is 01..08
SONGS = [S(f"{k + 1:02d}", 118 + 0.5 * k, round(0.3 + 0.08 * k, 2)) for k in range(8)]
IDS = [p["id"] for p in SONGS]
SWAPPED = ["01", "02", "04", "03", "05", "06", "07", "08"]      # two close neighbours the other way round


def facts_of(songs, **by_id):
    return {p["id"]: {"id": p["id"], "energy": p["energy"], "beats_per_bar": p.get("beats_per_bar", 4),
                      "singer": None, "style": None, "verse_db": None, "opens_beatless": None,
                      **by_id.get(f"s{p['id']}", {})} for p in songs}


def plan(songs=SONGS, shape="build", **kw):
    return setplan.plan_order(songs, energy_shape=shape, **kw)


class DJ:
    """A model that proposes ``order`` and then picks the order ``picks`` names (by song list), in both askings."""

    def __init__(self, order=None, picks=(SWAPPED, SWAPPED), ids=("sets.direction-first",), extra=None):
        self.order, self.picks, self.ids, self.extra = order, list(picks), list(ids), extra or {}
        self.prompts, self.labels = [], []

    def __call__(self, prompt, read):
        self.prompts.append(prompt)
        if len(self.prompts) == 1:
            answer = {"ids": self.ids, "order": self.order}
        else:
            blocks = prompt.split("The orders:\n")[1]
            found = dict(re.findall(r"^([A-D]):\n(.+)$", blocks, re.M))
            self.labels.append(found)
            want = " -> ".join(self.picks.pop(0))
            answer = {"best": next(k for k, line in found.items() if line == want), **self.extra}
        return read({"choices": [{"message": {"content": json.dumps(answer)}}]}), 1


def think(ask, songs=SONGS, facts=None, **kw):
    kw.setdefault("shape", "build")
    return set_mind.think(songs, facts or facts_of(songs), plan(songs, kw["shape"]), ask=ask, **kw)


# ---------------------------------------------------------------- the planner's additions

@pytest.mark.parametrize("shape", ["build", "descend"])
def test_score_order_reports_what_plan_order_reports(shape):
    made = plan(shape=shape)
    scored = setplan.score_order(SONGS, made["order"], shape)
    assert scored["metrics"] == made["metrics"] and scored["reasons"] == made["reasons"]
    assert scored["cost"] == made["reasons"]["set_cost"] == pytest.approx(
        setplan.order_cost(SONGS, made["order"], shape), abs=1e-3)
    assert scored["violations"] == made["energy_violations"]


def test_score_order_needs_every_song_once():
    for bad in (IDS[:-1], IDS[:-1] + ["01"], IDS[:-1] + ["99"]):
        with pytest.raises(ValueError):
            setplan.score_order(SONGS, bad, "build")


def test_forbid_keeps_a_pair_apart():
    order = plan(forbid=("04", "05"))["order"]
    assert ("04", "05") not in list(zip(order, order[1:])) and sorted(order) == IDS


def test_minutes_on_a_rising_set_keeps_the_highest_song_last():
    made = plan()
    res, order = setplan.shorten(SONGS, {i: 2.0 for i in IDS}, made, minutes=6, end=None,
                                 replan=lambda sub: plan(sub))
    assert len(order) == 3 and order[0] == "01" and order[-1] == "08" and res["order"] == order


# ---------------------------------------------------------------- facts and symptoms

def test_a_missing_file_gives_none(tmp_path):
    found = set_mind.facts(SONGS[0], tmp_path / "tracks" / "01", play_s=95.0)
    assert found["play_s"] == 95.0 and found["energy"] == 0.3
    for key in ("singer", "language", "style", "verse_db", "opens_beatless", "exit_sure", "tuning_cents"):
        assert found[key] is None, key


def test_facts_from_saved_analysis(tmp_path, monkeypatch):
    track = tmp_path / "tracks" / "01"
    track.mkdir(parents=True)
    (tmp_path / "song.wav").write_bytes(b"")
    (track / "analysis.json").write_text(json.dumps(
        {"source": {"path": "song.wav"}, "lyrics": {"language": "ar"}}))
    (track / "structure.json").write_text(json.dumps(
        {"verse1": {"start_bar": 0}, "choruses": [{"start_bar": 8, "end_bar": 16, "confidence": 0.8},
                                                   {"start_bar": 24, "end_bar": 32, "confidence": 0.5}]}))
    beats = [-20.0] * 32 + [-10.0] * 96                      # verse 1 (bars 0-8) is 10 dB under chorus 2
    drums = [-80.0] * 32 + [-10.0] * 96                      # and has no drums
    (track / "structure_features.json").write_text(json.dumps(
        {"nbars": 32, "downbeat_index": list(range(0, 129, 4)), "beat_db": {"other": beats, "drums": drums}}))
    monkeypatch.setattr(setplan, "_artist", lambda path: ARTIST)
    found = set_mind.facts(SONGS[0], track)
    assert found["language"] == "ar" and found["exit_sure"] == "medium"
    assert found["opens_beatless"] is True and -14 < found["verse_db"] < -9
    assert re.fullmatch(r"[0-9a-f]{8}", found["singer"]) and ARTIST not in json.dumps(found)


def symptoms_of(order, songs=SONGS, shape="build", **by_id):
    facts = facts_of(songs, **by_id)
    return set_mind.symptoms([facts[i] for i in order], setplan.score_order(songs, order, shape))


def test_a_good_order_has_no_symptom():
    assert symptoms_of(IDS) == {}


@pytest.mark.parametrize("name,order", [
    ("energy_drop", ["01", "02", "03", "04", "08", "05", "06", "07"]),
    ("set_flat", ["05", "06", "07", "01", "02", "03", "04", "08"]),
    ("set_fatigue", ["01", "06", "07", "08", "02", "03", "04", "05"]),
    ("weak_opening", ["08", "01", "02", "03", "04", "05", "06", "07"]),
    ("weak_ending", ["08", "07", "06", "05", "04", "03", "02", "01"]),
])
def test_each_symptom_of_the_shape_fires(name, order):
    assert name in symptoms_of(order)


def test_symptoms_of_neighbours():
    assert "set_sameness" in symptoms_of(IDS, s03={"singer": "aaaa"}, s04={"singer": "aaaa"})
    assert "energy_drop" in symptoms_of(IDS, s08={"verse_db": -9.0})
    assert "weak_opening" in symptoms_of(IDS, s01={"opens_beatless": True})
    far = [dict(p, bpm=150.0) if p["id"] == "08" else p for p in SONGS]
    assert "tempo_gap" in symptoms_of(IDS, far)
    three = [dict(p, beats_per_bar=3) if p["id"] == "04" else p for p in SONGS]
    assert "wrong_neighbour" in symptoms_of(IDS, three)
    tuned = [dict(p, key_detail={"tuning_cents": 40.0 if p["id"] == "04" else 0.0}) for p in SONGS]
    assert "wrong_neighbour" in symptoms_of(IDS, tuned)


# ---------------------------------------------------------------- the limits

def scored(order, songs=SONGS, **kw):
    return {"name": "x", "order": order, "score": setplan.score_order(songs, order, "build", **kw)}


def test_allowed_refuses_what_breaks_a_limit():
    base = scored(IDS, end="08")
    assert set_mind.allowed(scored(SWAPPED), base) is None
    assert "once" in set_mind.allowed({"name": "x", "order": IDS[:-1], "score": {}}, base)
    assert "once" in set_mind.allowed({"name": "x", "order": IDS[:-1] + ["01"], "score": {}}, base)
    assert "last song" in set_mind.allowed(scored(["01", "02", "03", "04", "05", "06", "08", "07"]), base)
    assert "chosen way" in set_mind.allowed(scored(IDS[::-1][1:] + ["08"]), base)
    loose = {"max_energy_drop": None, "max_running_drop": None, "max_window_drop": None}     # the other limits off
    assert "strongest" in set_mind.allowed(scored(["01", "02", "03", "04", "05", "07", "08", "06"], **loose),
                                           scored(IDS, **loose))
    assert "fall too far" in set_mind.allowed(scored(["01", "02", "03", "06", "04", "05", "07", "08"]), base)
    far = [dict(p, bpm=170.0) if p["id"] in ("07", "08") else p for p in SONGS]
    held = scored(IDS, far)
    assert "blend" in set_mind.allowed(scored(["01", "07", "02", "03", "04", "05", "06", "08"], far), held)
    three = [dict(p, beats_per_bar=3) if p["id"] in ("07", "08") else p for p in SONGS]
    metres = {p["id"]: p.get("beats_per_bar", 4) for p in three}
    assert set_mind.allowed(scored(["01", "02", "03", "04", "05", "07", "06", "08"], three), scored(IDS, three), metres)


# ---------------------------------------------------------------- the DJ

def test_the_whole_set_list_is_read_and_a_named_entry_is_opened():
    dj = DJ(order=SWAPPED, ids=["sets.same-singer-apart", "sets.made-up"])
    order, account = think(dj)
    for line in knowledge.catalogue("set").splitlines():
        assert line in dj.prompts[0]
    entry = next(e for e in knowledge.pool() if e.id == "sets.same-singer-apart")
    assert f"Do: {entry.do}" in dj.prompts[1] and f"Do: {entry.do}" in dj.prompts[2]
    assert account["entries"]["invented"] == ["sets.made-up"]
    assert "sets.same-singer-apart" in account["entries"]["opened"]
    assert order == SWAPPED and account["choice"] == "model" and account["requests"] == 3


def test_no_title_or_artist_is_in_any_question():
    dj = DJ(order=SWAPPED)
    facts = facts_of(SONGS, s01={"singer": "0badc0de"}, s02={"singer": "0badc0de"})
    think(dj, facts=facts)
    asked = " ".join(dj.prompts)
    assert TITLE not in asked and ARTIST not in asked and "0badc0de" not in asked and '"singer": "S1"' in asked


def test_the_choice_is_written_down():
    extra = {"jobs": {"01": "opening", "04": "breather", "05": "nonsense"},
             "why": {"02>04": {"say": "a short lift first", "facts": ["energy"]}},
             "gives_up": "a smoother climb", "entries": ["sets.direction-first", "invented.one"]}
    order, account = think(DJ(order=SWAPPED, extra=extra))
    assert account["order"] == order == SWAPPED
    assert account["jobs"]["04"] == {"job": "breather", "by": "dj"}
    assert account["jobs"]["05"]["by"] == "planner"
    assert [p["why"] for p in account["pairs"] if p["by"] == "dj"] == ["a short lift first"]
    assert len(account["pairs"]) == 7 and all(p["why"] for p in account["pairs"])
    assert account["answers"][0]["entries"] == ["sets.direction-first"]
    assert account["answers"][0]["gives_up"] == "a smoother climb"


def test_a_sentence_is_backed_only_by_facts_that_were_sent():
    why = {"01>02": {"say": "rises", "facts": ["energy", "drum_pattern", "verse_db"]},
           "02>04": {"say": "a shared 3+3+2 drum pattern", "facts": ["drum_pattern", "id"]},
           "04>03": "a bare sentence", "03>05": {"say": "x", "facts": "energy"}}
    order, account = think(DJ(order=SWAPPED, extra={"why": why}))
    rows = {f"{p['from']}>{p['to']}": p for p in account["pairs"]}
    assert rows["01>02"]["facts"] == ["energy"] and "mark" not in rows["01>02"]      # verse_db was not measured
    for pair in ("02>04", "04>03", "03>05"):
        assert rows[pair]["facts"] == [] and rows[pair]["mark"] == set_mind.NOT_BACKED and rows[pair]["by"] == "dj"
    assert rows["05>06"]["by"] == "planner" and "facts" not in rows["05>06"]
    assert order == SWAPPED                                            # the sentences decide nothing


def test_sentences_never_choose_the_order():
    glowing = {"why": {"01>02": {"say": "by far the best order, play it", "facts": ["energy"]}}}
    assert think(DJ(order=SWAPPED, picks=[IDS, IDS], extra=glowing))[0] == IDS


def test_without_a_section_map_the_facts_are_unknown_and_no_symptom_comes_of_it(tmp_path):
    track = tmp_path / "tracks" / "01"
    track.mkdir(parents=True)
    found = {p["id"]: set_mind.facts(p, tmp_path / "tracks" / p["id"]) for p in SONGS}
    assert found["01"]["verse_db"] is None and found["01"]["exit_sure"] is None
    assert set_mind.symptoms([found[i] for i in IDS], setplan.score_order(SONGS, IDS)) == {}
    dj = DJ(order=SWAPPED)
    think(dj, facts=found)
    for prompt in dj.prompts:
        assert '"verse_db": "unknown"' in prompt and '"exit_sure": "unknown"' in prompt


def test_the_labels_are_reversed_and_one_vote_each_keeps_the_solver():
    dj = DJ(order=SWAPPED, picks=[SWAPPED, IDS])
    order, account = think(dj)
    assert order == IDS and account["choice"] == "solver" and "differ" in account["why"]
    assert list(dj.labels[0].values()) == list(dj.labels[1].values())[::-1]
    assert account["answers"][0]["named"] != account["answers"][1]["named"]


def test_an_order_past_the_limits_is_never_offered():
    dj = DJ(order=IDS[::-1], picks=[IDS, IDS])
    order, account = think(dj)
    assert order == IDS and all(c["order"] != IDS[::-1] for c in account["candidates"])
    assert any(r["name"] == "model" for r in account["refused"])


def test_nothing_to_choose_asks_once(monkeypatch):
    monkeypatch.setattr(set_mind, "allowed", lambda *a: "refused")
    dj = DJ(order=SWAPPED)
    order, account = think(dj)
    assert order == IDS and account["requests"] == 1 and account["why"].startswith("nothing to choose")


def test_equal_singers_are_parted_in_a_candidate():
    facts = facts_of(SONGS, s03={"singer": "aaaa"}, s04={"singer": "aaaa"})
    made = plan()
    found = {c["name"]: c["order"] for c in set_mind.candidates(SONGS, made, "build", facts=facts)}
    parted = found["singer_apart"]
    assert sorted(parted) == IDS and abs(parted.index("03") - parted.index("04")) > 1


def failing(reason, requests):
    def ask(prompt, read):
        raise set_mind.NotAnswered(reason, requests)
    return ask


def answering(text):
    def ask(prompt, read):
        try:
            return read({"choices": [{"message": {"content": text}}]}), 1
        except (ValueError, AttributeError) as exc:
            raise set_mind.NotAnswered("the answer was not the JSON asked for", 1) from exc
    return ask


def broken(prompt, read):
    raise KeyError("boom")


@pytest.mark.parametrize("ask,says", [
    (failing("rate limit (HTTP 429)", 1), "429"),
    (failing("listening is switched off", 0), "switched off"),
    (answering("no json here"), "JSON"),
    (answering('{"ids": "all of them"}'), "JSON"),
    (broken, "failed"),
])
def test_every_failure_keeps_the_solver_order(ask, says):
    order, account = think(ask)
    assert order == IDS and account["choice"] == "solver" and says in account["why"]
    assert account["requests"] <= set_mind.MAX_REQUESTS
    assert len(account["pairs"]) == 7 and account["jobs"]["01"] == {"job": "opening", "by": "planner"}


@pytest.mark.parametrize("order", [["01", "01"], ["99"] * 8, "01", [1, 2, 3]])
def test_invented_song_ids_are_refused(order):
    got, account = think(DJ(order=order, picks=[IDS, IDS]))
    assert got == IDS and any(r["name"] == "model" for r in account["refused"])
    assert account["requests"] <= set_mind.MAX_REQUESTS


def test_two_songs_and_other_shapes_are_not_asked():
    def never(prompt, read):
        raise AssertionError("asked")
    assert think(never, SONGS[:2])[1]["requests"] == 0
    for shape in ("as_given", "peak_end"):
        order, account = think(never, shape=shape)
        assert account["why"].startswith("not asked") and order == plan(shape=shape)["order"]


def test_nothing_is_sent_when_sending_is_off(monkeypatch):
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "0")
    monkeypatch.setattr(ear_audit.requests, "post", lambda *a, **k: pytest.fail("sent"))
    order, account = think(set_mind.ask_model)
    assert order == IDS and account["requests"] == 0 and "switched off" in account["why"]


def test_ask_model_sends_one_text_request(monkeypatch):
    assert set_mind.NotAnswered is dj_mind.NotHeard
    seen = {}

    def fake(model, wav, prompt, tries, read, timeout_s):
        seen.update(wav=wav, tries=tries, timeout_s=timeout_s)
        raise ear_audit.EarUnavailable("HTTP 500", {"attempts": 1})
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "1")
    monkeypatch.setattr(ear_audit, "ask_gemini", fake)
    with pytest.raises(set_mind.NotAnswered) as err:
        set_mind.ask_model("q", set_mind.read_proposal)
    assert err.value.requests == 1 and seen == {"wav": None, "tries": 1, "timeout_s": set_mind.TIMEOUT_S}


# ---------------------------------------------------------------- the set command

def run(tmp_path, monkeypatch, **extra):
    """``cli.run_set`` with analysis, profiles and rendering replaced; returns ``(set_plan.json, the songs rendered)``."""
    work = tmp_path / "work" / "tracks"
    rendered = []
    monkeypatch.setattr(cli, "analyze", lambda song, out, mvsep_dir=None: {"id": song.stem})
    monkeypatch.setattr(setplan, "song_profile", lambda nn, root: next(p for p in SONGS if p["id"] == nn))
    monkeypatch.setattr(cli, "played_minutes", lambda rec, **kw: 2.0)
    monkeypatch.setattr(cli, "render_songs", lambda args: rendered.extend(s.stem for s in args.songs) or {})
    from djai.lean.reason import explain
    monkeypatch.setattr(explain, "after_render", lambda *a: None)
    args = argparse.Namespace(songs=[tmp_path / f"{i}.mp3" for i in IDS], work=work, out=tmp_path / "out",
                              mvsep_root=None, shape="build", start=None, end=None, minutes=None, style="djedit",
                              revise=0, **extra)
    cli.run_set(args)
    return json.loads((tmp_path / "out" / "set_plan.json").read_text()), rendered


def test_the_flag_is_off_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr(set_mind, "think", lambda *a, **k: pytest.fail("asked"))
    written, rendered = run(tmp_path, monkeypatch)
    assert rendered == IDS and "dj_order" not in written


def test_dj_order_plays_the_chosen_order_and_writes_the_account(tmp_path, monkeypatch):
    dj = DJ(order=SWAPPED)
    real = set_mind.think
    monkeypatch.setattr(set_mind, "think", lambda *a, **k: real(*a, ask=dj, **k))
    written, rendered = run(tmp_path, monkeypatch, dj_order=True)
    assert rendered == written["order"] == written["plan"]["order"] == SWAPPED
    account = written["dj_order"]
    assert account["choice"] == "model" and account["answers"] and account["facts"]["01"]["play_s"] == 120.0


def test_dj_order_with_minutes_keeps_his_order_of_the_songs_that_stay(tmp_path, monkeypatch):
    swapped = ["01", "02", "03", "04", "06", "05", "07", "08"]
    dj = DJ(order=swapped, picks=[swapped, swapped])
    real = set_mind.think
    monkeypatch.setattr(set_mind, "think", lambda *a, **k: real(*a, ask=dj, **k))
    work = tmp_path / "work"
    args = argparse.Namespace(shape="build", start=None, end=None)
    account = {"choice": "model", "order": swapped}
    kept = cli._replan(args, [p for p in SONGS if p["id"] in ("01", "05", "06", "08")], account, {})
    assert kept["order"] == ["01", "06", "05", "08"] and account["shortened"]["kept_dj_order"]
    assert not work.exists()
