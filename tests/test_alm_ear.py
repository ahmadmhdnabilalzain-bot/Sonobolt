"""tools/alm_ear (docs/hear/ALM-TEST.md, DJAI-310): the fixed protocol files, the input checks, the order of work on
the pod and the pre-registered scoring. No model, no audio, no network."""
import hashlib
import importlib.util
import io
import json
import re
import sys
import tarfile
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "tools" / "alm_ear"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"alm_{name}", D / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


ASK, SCORE = _load("ask"), _load("score")
Q = json.loads((D / "questions.json").read_text())
MAN = json.loads((D / "manifest.json").read_text())
PAIRS = json.loads((D / "pairs.json").read_text())["pairs"]


def test_protocol_files_are_fixed_and_consistent():
    assert [m["id"] for m in Q["models"]] == ["Qwen/Qwen3-Omni-30B-A3B-Instruct", "Qwen/Qwen2.5-Omni-7B"]
    for m in Q["models"]:
        assert re.fullmatch(r"[0-9a-f]{40}", m["revision"]) and m["licence"].startswith("Apache-2.0")
    assert [x["id"] for x in Q["clip_questions"]] == ["score", "repeat", "pitch", "scratch", "release", "describe"]
    ids = [c["id"] for c in MAN["clips"]]
    assert ids == [f"clip_{i:02d}" for i in range(1, 44)] and len({c["sha256"] for c in MAN["clips"]}) == 40   # 3 duplicates
    assert all(c["seconds"] == 18.0 and c["sr"] == 16000 for c in MAN["clips"])
    assert len(PAIRS) == 22 and all(p["a"] in ids and p["b"] in ids and p["a"] != p["b"] for p in PAIRS)
    for prompt in [Q["system"], Q["pair_question"]["text"], *(x["text"] for x in Q["clip_questions"])]:
        assert not re.search(r"blakey|viktor|bridge|v7|sonobolt|ours|reference", prompt, re.I)   # nothing gives the source away


def test_work_order_and_batches():
    items = ASK.work_items(Q, [c["id"] for c in MAN["clips"]], PAIRS)
    n = len(MAN["clips"])
    assert [sum(1 for i in items if i["phase"] == p) for p in (1, 2, 3, 4, 5)] == [n, 2 * len(PAIRS), 4 * n, n, 3 * n]
    assert [i["phase"] for i in items] == sorted(i["phase"] for i in items)
    orders = {(i["pair"], i["order"]): i["clips"] for i in items if i["q"] == "pair"}
    for p in PAIRS:
        assert orders[(p["id"], "ab")] == [p["a"], p["b"]] and orders[(p["id"], "ba")] == [p["b"], p["a"]]
    for b in ASK.batches(items, Q):
        assert len({(i["phase"], i["q"], i["seed"]) for i in b}) == 1
        assert len(b) <= (Q["pair_batch_size"] if b[0]["q"] == "pair" else Q["batch_size"])
    msg = ASK.messages(Q, next(i for i in items if i["q"] == "pair"), {c["id"]: Path(f"/x/{c['id']}.flac") for c in MAN["clips"]})
    kinds = [c["type"] for c in msg[1]["content"]]
    assert kinds == ["text", "audio", "text", "audio", "text"]


def _tar(tmp_path, files: dict[str, bytes]) -> Path:
    p = tmp_path / "in" / "alm-ear-clips-v1.tar"
    p.parent.mkdir()
    with tarfile.open(p, "w") as t:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return p


def test_inputs_are_checked_against_the_manifest(tmp_path):
    data = {"clips/clip_01.flac": b"one", "clips/clip_02.flac": b"two"}
    tar = _tar(tmp_path, data)
    man = {"tar": tar.name, "tar_sha256": hashlib.sha256(tar.read_bytes()).hexdigest(),
           "clips": [{"id": Path(k).stem, "file": k, "sha256": hashlib.sha256(v).hexdigest()} for k, v in data.items()]}
    got = ASK.verify_inputs(tar.parent, tmp_path / "w", man)
    assert sorted(got) == ["clip_01", "clip_02"] and got["clip_01"].read_bytes() == b"one"
    with pytest.raises(SystemExit, match="SHA-256"):
        ASK.verify_inputs(tar.parent, tmp_path / "w2", {**man, "tar_sha256": "0" * 64})
    bad = {**man, "clips": [{**man["clips"][0], "sha256": "0" * 64}]}
    with pytest.raises(SystemExit, match="clip_01"):
        ASK.verify_inputs(tar.parent, tmp_path / "w3", bad)


def test_tar_with_unexpected_member_is_refused(tmp_path):
    tar = _tar(tmp_path, {"clips/clip_01.flac": b"x", "run.sh": b"echo"})
    man = {"tar": tar.name, "tar_sha256": hashlib.sha256(tar.read_bytes()).hexdigest(), "clips": []}
    with pytest.raises(SystemExit, match="unexpected member"):
        ASK.verify_inputs(tar.parent, tmp_path / "w", man)


@pytest.mark.parametrize("text,want", [("Score: 7. Smooth.", 7), ("**Score:** 3 - abrupt", 3), ("8/10, nice", 8),
                                       ("Score: 11", None), ("I would say it is fine", None)])
def test_parse_score(text, want):
    assert SCORE.parse_score(text) == want


def test_parse_other_answers():
    assert SCORE.parse_yes("Yes, the chorus loops.") is True and SCORE.parse_yes("No.") is False and SCORE.parse_yes("Maybe") is None
    assert SCORE.parse_scratch("No scratching.") == "none" and SCORE.parse_scratch("Scratch: 4 - stiff") == 4
    assert SCORE.parse_scratch("No, there is no scratching") == "none" and SCORE.parse_scratch("Scratch: 9") == 9
    assert SCORE.parse_pair("B. Clip B is smoother") == "B" and SCORE.parse_pair("Clip A, because") == "A"
    assert SCORE.parse_pair("Both are similar") is None


def _key():
    clips = {}
    n = 0

    def add(cat, label, k, **extra):
        nonlocal n
        for i in range(k):
            n += 1
            clips[f"clip_{n:02d}"] = {"category": cat, "label": label, "what": f"{cat} {i}", **extra}
    add("blakey", "reference", 6, scratch_in=True)
    add("viktor", "reference", 2, scratch_in=True)
    add("bridge_v2", "below", 4)
    add("scratch_v7", "below", 6)
    return {"clips": clips}


def _rows(key, good: bool):
    rows = []
    for c, v in key["clips"].items():
        ref = v["label"] == "reference"
        s = 8 if ref else (3 if good else 9)
        rows.append({"model": "m", "q": "score", "seed": None, "clip": c, "text": f"Score: {s}. Reasons."})
        fault = (not ref) and good
        rows.append({"model": "m", "q": "repeat", "seed": None, "clip": c, "text": "Yes, it loops." if fault and "bridge" in v["category"] else "No."})
        rows.append({"model": "m", "q": "pitch", "seed": None, "clip": c, "text": "No."})
        rows.append({"model": "m", "q": "scratch", "seed": None, "clip": c, "text": f"Scratch: {2 if fault else 8}. why"})
        for seed in (1, 2, 3):
            rows.append({"model": "m", "q": "score", "seed": seed, "clip": c, "text": f"Score: {s + (seed % 2)}"})
    refs = [c for c, v in key["clips"].items() if v["category"] == "blakey"]
    for i, (c, v) in enumerate((c, v) for c, v in key["clips"].items() if v["label"] == "below"):
        r = refs[i % len(refs)]
        for order, pair in (("ab", [c, r]), ("ba", [r, c])):
            pick = ("B" if order == "ab" else "A") if good else ("A" if order == "ab" else "B")
            rows.append({"model": "m", "q": "pair", "seed": None, "pair": f"p{i}", "order": order, "clips": pair, "text": f"{pick}. reason"})
    return rows


def test_scoring_passes_a_model_that_hears_the_faults_and_fails_one_that_does_not():
    key = _key()
    good = SCORE.score(_rows(key, True), key)
    assert good["pass"] and good["P1"]["pass"] and good["P2"]["pass"] and good["P3a"]["pass"] and good["P3b"]["pass"]
    assert good["P2"]["bridge_v2"]["rate"] == 1.0 and good["P2"]["share_answering_A"] == 0.5
    assert good["consistency"]["sampled_score_spread_median"] == 1
    bad = SCORE.score(_rows(key, False), key)
    assert not bad["pass"] and not bad["P1"]["pass"] and not bad["P2"]["pass"] and bad["P2"]["share_answering_A"] == 0.5
