"""The exam harness, on made-up questions and a made-up model: no real question or key is in the repository."""
import argparse
import json

import pytest

from djai.lean import knowledge
from tools.dj_exam import arms, bank, phone, run, score


def item(n, form="A", answer=1, source="https://example.org/a"):
    return {"id": f"{form}{n}", "form": form, "kind": "sourced", "question": f"Made-up question {form}{n}?",
            "choices": ["w", "xx", "y", "z"], "answer": answer, "source": source, "quote": "made up"}


def write(tmp_path, items):
    path = tmp_path / "bank.json"
    path.write_text(json.dumps({"items": items}))
    return path


@pytest.fixture(autouse=True)
def real_pool_after():
    folder = knowledge.FOLDER
    yield
    knowledge.FOLDER = folder
    knowledge.pool.cache_clear()


def test_bank_refuses_faults(tmp_path):
    bad = item(1) | {"choices": ["a", "a", "b", "c"], "source": ""}
    with pytest.raises(ValueError, match="four different choices.*no support"):
        bank.load(write(tmp_path, [bad]))


def test_plain_arm_never_sees_the_pool_and_reads_a_bad_reply_as_no_answer():
    seen = []
    got = arms.plain_arm(item(1), lambda p: seen.append(p) or ("no idea", "m"))
    assert got["choice"] is None and got["requests"] == 1
    assert "[mixing" not in seen[0] and "knowledge entries for this question" not in seen[0]


def test_pool_arm_opens_only_real_entries():
    known = knowledge.pool()[0].id
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        if len(prompts) == 1:
            return json.dumps({"ids": [known, "made.up"]}), "m"
        return json.dumps({"choice": "b", "cites": [known]}), "m"

    got = arms.pool_arm(item(1), ask)
    assert (got["choice"], got["opened"], got["requests"]) == (1, [known], 2)
    assert f"[{known}]" in prompts[1] and "made.up" not in prompts[1]
    assert score.support([got], {"A1": True})["right_from_pool"] == 1


def stream(model="pinned-1", tools=(), used=("pinned-1",), web=0):
    return "\n".join(json.dumps(e) for e in (
        {"type": "system", "subtype": "init", "tools": list(tools), "mcp_servers": []},
        {"type": "assistant", "message": {"model": model, "content": [{"type": "text", "text": "hi"}]}},
        {"type": "result", "modelUsage": {m: {"webSearchRequests": web} for m in used}}))


def test_only_the_pinned_model_without_tools_counts():
    assert arms.read_stream(stream(), "pinned-1") == ("hi", "pinned-1")
    for out in (stream("other"), stream(tools=["WebSearch"]), stream(used=("pinned-1", "other")), stream(web=1)):
        with pytest.raises(arms.WrongModel):
            arms.read_stream(out, "pinned-1")


def test_a_web_request_a_tool_call_or_a_missing_result_does_not_count():
    good = [json.loads(line) for line in stream().splitlines()]
    fetched = good[:2] + [good[2] | {"usage": {"server_tool_use": {"web_fetch_requests": 1}}}]
    called = [good[0], {"type": "assistant", "message": {"model": "pinned-1", "content": [{"type": "tool_use"}]}}, good[2]]
    for events in (fetched, called, good[:2]):
        with pytest.raises(arms.WrongModel):
            arms.read_stream("\n".join(map(json.dumps, events)), "pinned-1")


def test_items_from_a_page_the_pool_cites_are_dropped():
    kept, dropped = score.independent([item(1), item(2, source="https://example.org/b")], {"http://www.example.org/a/"})
    assert [i["id"] for i in kept] == ["A2"] and dropped == ["A1"]


def test_sign_test():
    assert score.sign_test(10, 1) == pytest.approx(0.0117, abs=1e-4)
    assert score.sign_test(0, 0) == 1.0


def test_sit_then_score_against_the_phone_line(tmp_path):
    path = write(tmp_path, [item(n) for n in range(8)] + [item(9, form="B")])
    out = tmp_path / "plain.json"
    args = argparse.Namespace(out=str(out), bank=path, form="A", arm="plain", model="m", pool_rev="HEAD")
    run.sit(args, ask=lambda p: ('{"choice":"B"}', "m"))
    assert json.loads(out.read_text())["closed_book"] == "closed book: 8 answers, 0 tools, 0 web requests"
    with pytest.raises(SystemExit):
        run.sit(args, ask=lambda p: ('{"choice":"A"}', "m"))
    owner = tmp_path / "owner.json"
    owner.write_text(json.dumps({"form": "A", "answers": {f"A{n}": 0 for n in range(8)}}))
    got = run.report(argparse.Namespace(bank=path, form="A", sheets=[str(out), str(owner)]))
    assert got["takers"]["plain.json"]["right"] == 8 and got["takers"]["owner.json"]["right"] == 0
    assert got["pairs"]["plain.json vs owner.json"]["p"] < 0.01
    path.write_text(path.read_text().replace('"answer": 1', '"answer": 0', 1))
    with pytest.raises(SystemExit):     # a key changed after a sitting
        run.report(argparse.Namespace(bank=path, form="A", sheets=[str(out)]))


def test_phone_page_has_the_form_only_and_no_key():
    page = phone.page([item(1), item(2, form="B")], "A")
    assert "Made-up question A1?" in page and "B2" not in page
    assert "answer\":" not in page and "example.org" not in page
