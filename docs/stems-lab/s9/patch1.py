"""One-off edits to the stemsl worktree; run from its root."""
def edit(p, pairs, append=None):
    s = open(p, encoding='utf8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'
    for a, b in pairs:
        a, b = a.replace('\n', nl), b.replace('\n', nl)
        assert a in s, (p, a[:70])
        s = s.replace(a, b, 1)
    if append: s = s.rstrip('\r\n') + nl + append.replace('\n', nl)
    open(p, 'w', encoding='utf8', newline='').write(s)


edit('src/djai/lean/stems_local.py', [
('''    "weights_dir": None,        # default DJAI_STEM_WEIGHTS, or ~/.cache/djai/stem_weights
    "threads": 8,
''', '''    "weights_dir": None,        # default DJAI_STEM_WEIGHTS, or ~/.cache/djai/stem_weights
    "threads": None,            # None: torch's own default, which follows OMP_NUM_THREADS
'''),
('''    torch.set_num_threads(settings["threads"])
''', '''    if settings["threads"]:
        torch.set_num_threads(settings["threads"])
'''),
('''    return Path(d) if d else Path.home() / ".cache" / "djai" / "stem_weights"
''', '''    return Path(d) if d else Path.home() / ".cache" / "djai" / "stem_weights"


def fetch_all(settings: dict | None = None) -> list[Path]:
    """Every pinned file, about 1.9 GB on the first call. ``python -m djai.lean.stems_local --fetch`` at setup;
    otherwise the first job pays for it."""
    root = _weights_dir({**SETTINGS, **(settings or {})})
    return [fetch(*spec[k], root / spec[k][0].rsplit("/", 1)[1]) for spec in MODELS.values() for k in ("ckpt", "yaml")]
'''),
('''    ckpt, cfg = (fetch(spec[k][0], spec[k][1], root / spec[k][0].rsplit("/", 1)[1]) for k in ("ckpt", "yaml"))
''', '''    ckpt, cfg = (fetch(*spec[k], root / spec[k][0].rsplit("/", 1)[1]) for k in ("ckpt", "yaml"))
'''),
('''def overlap_add(model: Model, x: np.ndarray, chunk: int, overlap: float, heads: int) -> np.ndarray:
    """Chunked inference on (2, frames): reflect-padded ends, linear cross-fades (as ZFTurbo's ``demix``)."""
''', '''def overlap_add(model: Model, x: np.ndarray, chunk: int, overlap: float, heads: int, tick=lambda f: None) -> np.ndarray:
    """Chunked inference on (2, frames): reflect-padded ends, linear cross-fades (as ZFTurbo's ``demix``).
    ``tick(fraction)`` after each chunk: a song takes long enough on a CPU that a silent run looks stalled."""
'''),
('''        weight[i:i + m] += w[:m]
    out /= weight
''', '''        weight[i:i + m] += w[:m]
        tick(min(1.0, (i + step) / total))
    out /= weight
'''),
('''def augmented(model: Model, x: np.ndarray, chunk: int, overlap: float, heads: int, runs) -> np.ndarray:
''', '''def augmented(model: Model, x: np.ndarray, chunk: int, overlap: float, heads: int, runs, tick=lambda f: None) -> np.ndarray:
'''),
('''    for shift, flip, swap in runs:
''', '''    for r, (shift, flip, swap) in enumerate(runs):
'''),
('''        s = overlap_add(model, y, chunk, overlap, heads)[..., shift:]
''', '''        s = overlap_add(model, y, chunk, overlap, heads, lambda f, r=r: tick((r + f) / len(runs)))[..., shift:]
'''),
('''        y = augmented(model, x, spec["chunk"], cfg["overlap"], len(spec["heads"]), cfg["tta"])
''', '''        y = augmented(model, x, spec["chunk"], cfg["overlap"], len(spec["heads"]), cfg["tta"],
                      lambda f, d=done: progress(0.9 * (d + f) / len(MODELS)))
'''),
('''    "tta": ((0, False, False),),   # (grid shift in samples, polarity flip, stereo swap); the runs are averaged
''', '''    "tta": ((0, False, False),),   # (grid shift in samples, polarity flip, stereo swap), averaged. One run: a
    # second doubled the time for +0.1-0.2 dB SDR and no judge gain on the tuning songs
'''),
('''Measured with ``tools/qa/stembench`` and ``ears.stemcheck``; see docs/PROGRESS.md. Nobody has listened. The
weights' licence risk (MUSDB18-HQ training data, undisclosed Mega53 data) is the owner's decision: see
third_party/bs-roformer/NOTICE.md. Bass is weak on songs with little bass.
''', '''Measured with ``tools/qa/stembench`` and ``ears.stemcheck``; see docs/PROGRESS.md. Nobody has listened. The
weights' licence risk (MUSDB18-HQ training data, undisclosed Mega53 data) is the owner's: see
third_party/bs-roformer/NOTICE.md. Bass is weak on songs with little bass. CPU only for now, about 13 minutes
per audio minute on 7 threads of a Core Ultra 7 155H shared with other work; the GPU test is deferred.
'''),
], append='''

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(prog="python -m djai.lean.stems_local", description=__doc__.split("\\n")[0])
    ap.add_argument("mix", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--fetch", action="store_true", help="download and verify the pinned weights, then exit")
    a = ap.parse_args()
    if a.fetch:
        for f in fetch_all():
            print(f)
    elif a.mix and a.out:
        print(separate(a.mix, a.out, log=print))
    else:
        ap.error("give MIX OUT, or --fetch")
''')

edit('src/djai/lean/web/stems.py', [
('or ("mvsep" if mvsep.api_key() else "htdemucs")', 'or ("mvsep" if mvsep.api_key() else "local")'),
('log(f"MVSEP not used ({exc}); separating locally with HTDemucs")', 'log(f"MVSEP not used ({exc}); separating locally")'),
('    return htdemucs(source, track_dir, duration_s, log=log, progress=progress)', '    return local(source, track_dir, duration_s, log=log, progress=progress)'),
('"""Opt-in only (``DJAI_STEMS_BACKEND=local``): the weights\' licence risk is the owner\'s decision."""',
 '"""The default: stems_local. The weights\' licence risk is the owner\'s (third_party/bs-roformer/NOTICE.md).\n    ``DJAI_STEMS_BACKEND=htdemucs`` goes back to Demucs."""'),
])

edit('third_party/bs-roformer/NOTICE.md', [
("A code licence is not a grant over training data. These are risks for the owner to accept or reject, and this is not legal advice. The `local` backend stays off unless `DJAI_STEMS_BACKEND=local` is set.",
 "A code licence is not a grant over training data. **The owner decided on 5 November 2026 that the service runs on these local stems; this risk is his.** This is not legal advice. `local` is the default backend; `DJAI_STEMS_BACKEND=htdemucs` switches back."),
("Weights: downloaded at first use from the pinned release URLs and SHA-256 values in `MODELS`, never committed.",
 "Weights: `python -m djai.lean.stems_local --fetch` at setup, or else the first job, downloads them from the pinned release URLs and SHA-256 values in `MODELS` to `DJAI_STEM_WEIGHTS`. Never committed."),
])

edit('tests/test_lean_web_e2e.py', [
('assert stems.backend() is stems.htdemucs', 'assert stems.backend() is stems.local'),
('monkeypatch.setitem(stems.__dict__, "htdemucs", lambda *a, **k: {"stems": "htdemucs", "mvsep_dir": None})', 'monkeypatch.setitem(stems.__dict__, "local", lambda *a, **k: {"stems": "local", "mvsep_dir": None})'),
('log=print, progress=print)["stems"] == "htdemucs"', 'log=print, progress=print)["stems"] == "local"'),
])

edit('tests/test_lean_stems_local.py', [
('import hashlib\nfrom pathlib import Path\n', 'import hashlib\nimport json\nfrom pathlib import Path\n'),
('''def test_web_backend_is_opt_in_and_leaves_the_demucs_layout(mix_path, tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_STEMS_BACKEND", raising=False)
    monkeypatch.delenv("MVSEP_API_KEY", raising=False)
    assert web_stems.backend() is web_stems.htdemucs         # the default does not change
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "local")
    assert web_stems.backend() is web_stems.local
''', '''def test_web_backend_is_the_default_and_leaves_the_stem_layout(mix_path, tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_STEMS_BACKEND", raising=False)
    monkeypatch.delenv("MVSEP_API_KEY", raising=False)
    assert web_stems.backend() is web_stems.local
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "htdemucs")
    assert web_stems.backend() is web_stems.htdemucs         # the setting goes back
'''),
], append='''

def test_progress_ticks_on_every_chunk_so_a_long_song_never_looks_stalled(mix_path, tmp_path):
    seen = []
    L.separate(mix_path, tmp_path / "o", model_loader=fake_loader, progress=seen.append)
    assert len(seen) > 6 and seen == sorted(seen) and seen[-1] == 1.0


def test_old_analysis_record_gets_its_stem_check_once(mix_path, tmp_path, monkeypatch):
    from djai.lean import analyze as A
    work = tmp_path / "t"
    r = L.separate(mix_path, work / "s", {"bass": False}, model_loader=fake_loader)
    paths = {k: str(r[k]) for k in ("drums", "vocals", "melody")}
    (work / "asr.json").write_text('{"words": []}', encoding="utf-8")
    record = {"stems": {"model": "x", "paths": paths}}
    (work / "analysis.json").write_text(json.dumps(record), encoding="utf-8")
    out = A.ensure_stem_check(record, mix_path, work)
    assert out["stems"]["check"]["verdict"] in ("pass", "revise", "reject")
    assert json.loads((work / "analysis.json").read_text(encoding="utf-8"))["stems"]["check"] == out["stems"]["check"]
    monkeypatch.setattr(A, "stem_check_record", lambda *a, **k: pytest.fail("checked twice"))
    assert A.ensure_stem_check(out, mix_path, work) is out


def test_record_with_missing_stem_files_is_left_alone(mix_path, tmp_path):
    from djai.lean import analyze as A
    record = {"stems": {"paths": {"drums": str(tmp_path / "gone.wav")}}}
    assert "check" not in A.ensure_stem_check(record, mix_path, tmp_path)["stems"]


def test_analysis_names_the_local_separator():
    from djai.lean import analyze as A
    assert "BS-Roformer" in A.stem_model_name({"drums": Path("t/stems/htdemucs/local/drums.wav")})
    assert A.stem_model_name({"drums": Path("t/stems/htdemucs/mix/drums.wav")}) == "htdemucs"
''')

edit('src/djai/lean/analyze.py', [
('def analyze(path: str | Path,', '''def stem_model_name(paths: dict[str, Path]) -> str:
    """What made the stems ``separate`` found: ``web.stems.local`` leaves them in the HTDemucs layout."""
    if Path(paths["drums"]).parent.name == "local":
        return "local: BS-Roformer 4-stem drums, Mega53 vocals and bass"
    return "htdemucs"


def ensure_stem_check(record: dict, path: Path, work: Path) -> dict:
    """``stems.check`` on a record cached from before the judge existed, saved once. Stem files gone: unchanged."""
    s = record.get("stems") or {}
    if "check" in s or not s.get("paths") or not all(Path(p).exists() for p in s["paths"].values()):
        return record
    mix = load(path)
    stems = load_stems({k: Path(p) for k, p in s["paths"].items()}, len(mix))
    asr = next((work / n for n in ("asr_mvsep.json", "asr.json") if (work / n).exists()), None)
    words = json.loads(asr.read_text(encoding="utf-8")).get("words") if asr else None
    out = {**record, "stems": {**s, "check": stem_check_record(mix, stems, SAMPLE_RATE, words)}}
    from .upgrade import _write_json_atomic
    _write_json_atomic(work / "analysis.json", out)
    return out


def analyze(path: str | Path,'''),
('    if refresh and stems_aligned(old):\n        return old', '    if refresh and stems_aligned(old):\n        return ensure_stem_check(old, path, work)'),
('        stem_paths, stem_info["alignment"] = align_to_mix(mix, separate(path, work), work)',
 '        found = separate(path, work)\n        stem_info["model"] = stem_model_name(found)\n        stem_paths, stem_info["alignment"] = align_to_mix(mix, found, work)'),
])

edit('deploy/README.md', [
('| `DJAI_STEMS_BACKEND` | `htdemucs` | An entry of `stems.BACKENDS`. An unknown name stops the server at start. |',
 '| `DJAI_STEMS_BACKEND` | `local` | An entry of `stems.BACKENDS` (`local`, `htdemucs`, `mvsep`). An unknown name stops the server at start. Licence risk of `local`: `third_party/bs-roformer/NOTICE.md`. |\n| `DJAI_STEM_WEIGHTS` | `~/.cache/djai/stem_weights` | Where `local` keeps its 1.9 GB of pinned weights. Download them at setup with `python -m djai.lean.stems_local --fetch`; otherwise the first job does. |'),
('The first mix also downloads ~2.5 GB of model weights into the volume.',
 'Then `docker exec djai python -m djai.lean.stems_local --fetch` downloads the 1.9 GB of stem weights into the volume. The first mix also downloads ~2.5 GB of other model weights there.'),
])

edit('deploy/Dockerfile', [
('"einops==0.8.2" "rotary-embedding-torch==0.9.1" \\', '"einops==0.8.2" "rotary-embedding-torch==0.9.1" "pyyaml==6.0.3" \\'),
('    HF_HOME=/data/models/huggingface \\', '    HF_HOME=/data/models/huggingface \\\n    DJAI_STEM_WEIGHTS=/data/models/stems \\'),
('# /data volume (TORCH_HOME, HF_HOME) and is reused afterwards.', '# /data volume (TORCH_HOME, HF_HOME) and is reused afterwards. The local stem weights\n# (1.9 GB, DJAI_STEM_WEIGHTS): `docker exec djai python -m djai.lean.stems_local --fetch` at setup.'),
])
print('patched')
