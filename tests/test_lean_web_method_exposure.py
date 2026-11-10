"""DJAI-272: how the mixes are made shows nowhere public. The API's description, error bodies, the customer's job view,
the public quote and config, the delivered file's tags, the published legal texts, robots.txt and the image context.
Engine mocked; the MP3 test needs FFmpeg."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import views  # noqa: E402
from djai.lean.web.app import INVALID_REQUEST, create_app, openapi_url  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from djai.lean.web.planning import tempo_cut_notes  # noqa: E402
from test_lean_web import FakeEngine  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# Names of the engine's models, libraries, providers and datasets: none may reach a customer.
METHOD = re.compile(r"roformer|demucs|mdx|cnn14|panns|whisper|beat.?this|madmom|librosa|essentia|mvsep|runpod|musdb|"
                    r"audioset|rubberband|pyloudnorm|audiobox|clamav|\bgpu\b|critic|traceback|\.py\b", re.I)
LEGAL = [d / f"{name}{lang}.md" for d in (ROOT / "docs" / "legal", ROOT / "site-v3" / "src" / "legal")
         for name in ("TERMS", "PRIVACY", "COPYRIGHT") for lang in ("", ".ar")]


def client(tmp_path, **kw) -> TestClient:
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, **kw)
    return TestClient(create_app(settings, FakeEngine()), raise_server_exceptions=False)


# ---------------------------------------------------------------- the API's surface

def test_no_api_description_is_published(tmp_path):
    with client(tmp_path) as c:
        for path in ("/openapi.json", "/docs", "/redoc", "/docs/oauth2-redirect"):
            assert c.get(path).status_code == 404, path


def test_api_description_only_on_request_and_never_in_production(tmp_path):
    with client(tmp_path / "dev", openapi=True) as c:
        assert c.get("/openapi.json").status_code == 200
    assert openapi_url(Settings(data_dir=tmp_path / "a", production=True, openapi=True)) is None
    assert openapi_url(Settings(data_dir=tmp_path / "b")) is None


def test_a_malformed_request_is_told_only_that(tmp_path):
    with client(tmp_path) as c:
        for path, body in (("/api/quote", {"preset": "dj", "song_seconds": "abc"}), ("/api/parse", {"text": "x" * 10_001})):
            r = c.post(path, json=body)
            assert r.status_code == 422 and r.json() == {"detail": INVALID_REQUEST}, path
            assert "pydantic" not in r.text and "loc" not in r.json()


def test_an_unexpected_error_shows_no_trace_path_or_name(tmp_path):
    with client(tmp_path) as c:
        def boom():
            raise RuntimeError("/app/src/djai/lean/stems_local.py: BS-Roformer out of GPU memory")
        c.app.add_api_route("/api/boom", boom)
        r = c.get("/api/boom")
        assert r.status_code == 500
        assert not METHOD.search(r.text) and "/app/src" not in r.text


def test_public_quote_and_config_carry_no_method(tmp_path):
    with client(tmp_path) as c:
        quote = c.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0, 210.0, 190.0]})
        assert quote.status_code == 200
        assert "method" not in quote.json()["estimate"]
        config = c.get("/api/config").json()
        assert "length_estimate" not in config
        for body in (quote.text, json.dumps(config)):
            assert not METHOD.search(body)


def test_server_header_is_off_in_both_places_that_answer():
    assert "--no-server-header" in (ROOT / "deploy" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^\s*-Server\s*$", (ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8"), re.M)


# ---------------------------------------------------------------- the customer's job view

def test_transition_notes_say_what_is_heard_not_how():
    by_id = {"a": {"title": "Alpha"}, "b": {"title": "Beta"}, "c": {"title": "Gamma"}}
    report = {"tempo_cuts": [
        {"from": "a", "to": "b", "cut_s": 150.0, "exit_bpm": 124.0, "entry_bpm": 96.0},
        {"from": "b", "to": "c", "cut_s": 320.0, "technique": "filter_fade"},
        {"from": "c", "to": "a", "cut_s": 500.0, "technique": "some_new_technique"}]}
    notes = tempo_cut_notes(report, by_id)
    assert len(notes) == 3 and "Alpha" in notes[0] and "124 -> 96 BPM" in notes[0]
    for note in notes:
        assert not re.search(r"echo|filter|kick|drum|bass|hook|sweep|eq\b|technique|_", note, re.I), note


def test_a_failure_that_names_the_machinery_reads_as_the_generic_one():
    job = {"id": "x" * 32, "status": "failed", "stages": {}}
    for err in ("CUDA out of memory in BS-Roformer", "File /app/src/djai/lean/mix/render.py, line 3",
                "Beat This! found no downbeat", "tempos more than 10 BPM apart or no chorus found"):
        assert views.public_job({**job, "error": err})["message"] == views.GENERIC_FAILURE, err
    plain = "Fewer than two of these songs can be joined into a mix. Add songs that are closer in tempo."
    assert views.public_job({**job, "error": plain})["message"] == plain


def test_the_job_view_has_only_what_the_page_shows():
    job = {"id": "x" * 32, "status": "done", "stages": {"stems": {"progress": 1}}, "critic": {"score": 9.4},
           "review": {"score": 9.4, "findings": ["rubbing"]}, "log": ["stems: roformer"],
           "songs": [{"title": "A", "bpm": 120.0, "key": "8A", "key_name": "A minor", "energy": 0.5, "status": "in_mix",
                      "profile": {"phrases": [0, 16]}}],
           "result": {"duration": "1 min", "duration_s": 60.0, "download_url": "/api/jobs/x/mix.mp3",
                      "transitions_summary": [{"type": "filter_fade"}], "master": {"lufs": -9}, "revise": {"scores": [4.2]}}}
    out = views.public_job(job)
    assert set(out) == {"id", "state", "percent", "tracks", "notes", "message", "created_at", "expires_at", "expired",
                        "retention_hours", "invoice", "emailed", "withdrawn", "mix"}
    assert set(out["tracks"][0]) == {"title", "bpm", "camelot", "key", "energy"}
    assert set(out["mix"]) == {"duration", "duration_s", "url"}
    assert not METHOD.search(json.dumps(out))


# ---------------------------------------------------------------- the delivered file

@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs FFmpeg")
def test_the_mix_file_names_no_tool_or_version(tmp_path):
    from djai.lean.audio_io import encode_mp3, save_wav
    wav, mp3 = tmp_path / "mix.wav", tmp_path / "mix.mp3"
    t = np.arange(44100 * 2) / 44100
    save_wav(wav, np.stack([np.sin(2 * np.pi * 440 * t)] * 2, axis=1).astype(np.float32) * 0.2)
    encode_mp3(wav, mp3)
    data = mp3.read_bytes()
    assert b"TSSE" not in data and not re.search(rb"Lav[fc]\d", data)
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json",
                                       str(mp3)], capture_output=True, text=True, check=True).stdout)
    assert not (probe.get("format") or {}).get("tags")
    # what remains is the version-free vendor mark of the LAME header, which carries the encoder delay (audio_io.MP3_CLEAN)
    assert all(set((s.get("tags") or {}).items()) <= {("encoder", "Lavf lame")} for s in probe.get("streams") or [])


# ---------------------------------------------------------------- what is published

@pytest.mark.parametrize("path", LEGAL, ids=lambda p: f"{p.parent.parent.name}/{p.name}")
def test_legal_texts_name_no_model_or_machine(path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"roformer|demucs|whisper|beat this|clamav|\bgpu\b|cnn14|mvsep|runpod", text, re.I)
    assert "find where songs can be cut and joined" not in text


def test_terms_forbid_copying_the_method():
    terms = (ROOT / "docs" / "legal" / "TERMS.md").read_text(encoding="utf-8")
    clause = terms.split("## 11. What you may not do", 1)[1].split("## 12.", 1)[0]
    for words in ("decompile", "reverse engineer", "work out how the Service makes a mix", "automated means",
                  "competes with the Service", "train machine-learning models", "trade secrets"):
        assert words in clause, words
    terms_ar = (ROOT / "docs" / "legal" / "TERMS.ar.md").read_text(encoding="utf-8")
    assert "هندسة عكسية" in terms_ar and "أسرار تجارية" in terms_ar and "ينافس الخدمة" in terms_ar


def test_site_legal_copies_match_the_documents():
    for name in ("TERMS", "PRIVACY", "COPYRIGHT"):
        for lang in ("", ".ar"):
            doc = (ROOT / "docs" / "legal" / f"{name}{lang}.md").read_text(encoding="utf-8")
            shown = "".join(line for line in doc.splitlines(True) if not re.fullmatch(r"\s*<!--.*-->\s*", line))
            assert (ROOT / "site-v3" / "src" / "legal" / f"{name}{lang}.md").read_text(encoding="utf-8") == shown


def test_robots_keeps_search_and_refuses_training_crawlers():
    groups, current = {}, []
    lines = (ROOT / "site-v3" / "src" / "robots.txt").read_text(encoding="utf-8").splitlines()
    for line in [x.split("#", 1)[0].strip() for x in lines] + [""]:
        if line.lower().startswith("user-agent:"):
            if current and current[-1][0] == "rules":
                current = []
            current.append(("agent", line.split(":", 1)[1].strip()))
            groups.setdefault(current[-1][1], [])
        elif line.lower().startswith("disallow:"):
            for kind, agent in current:
                if kind == "agent":
                    groups[agent].append(line.split(":", 1)[1].strip())
            current.append(("rules", ""))
    assert "/" not in groups["*"]
    for bot in ("GPTBot", "CCBot", "Google-Extended", "ClaudeBot", "Applebot-Extended", "Bytespider"):
        assert groups.get(bot) == ["/"], bot
    for search in ("Googlebot", "Bingbot", "Applebot", "OAI-SearchBot"):
        assert search not in groups


def test_image_context_takes_only_the_customer_documents():
    rules = [x.strip() for x in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
             if x.strip() and not x.startswith("#")]
    assert rules[0] == "*" and "!docs/legal" not in rules
    assert sorted(r for r in rules if r.startswith("!docs/")) == sorted(
        f"!docs/legal/{n}{lang}.md" for n in ("TERMS", "PRIVACY", "COPYRIGHT") for lang in ("", ".ar"))


def test_ip_deposit_holds_no_engine(tmp_path):
    """DJAI-274: the registration deposit proves authorship without the mixing engine (tools/legal/ip_deposit.py)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("ip_deposit", ROOT / "tools" / "legal" / "ip_deposit.py")
    dep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dep)
    assert all(not p.startswith("src/djai/lean/") or p.startswith("src/djai/lean/web/") for p in dep.FRONT + dep.WEB)
    engine_web = {"pipeline.py", "planning.py", "engine.py", "stems.py", "quality.py", "fullsongs.py", "mvsep.py", "jobs.py"}
    assert not {Path(p).name for p in dep.WEB} & engine_web
    doc, facts = dep.build_html(ROOT, 2)
    assert facts["withheld_files"] > 0 and facts["deposited_files"] == len(dep.FRONT + dep.WEB)
    assert not dep.METHOD.search(re.sub(r"<style>.*?</style>", "", doc, flags=re.S))
    for name in ("stems_local", "chooser", "setplan", "bs_roformer", "ears/", "mix/render", "djai/lean/web/pipeline"):
        assert name not in doc, name
    with pytest.raises(SystemExit):
        dep.main(["--out", str(ROOT / "out-inside-repo")])
