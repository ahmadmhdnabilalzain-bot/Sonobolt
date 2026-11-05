def edit(p, pairs):
    s = open(p, encoding='utf8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'
    for a, b in pairs:
        a, b = a.replace('\n', nl), b.replace('\n', nl)
        assert a in s, (p, a[:70])
        s = s.replace(a, b, 1)
    open(p, 'w', encoding='utf8', newline='').write(s)


edit('src/djai/lean/analyze.py', [("""    s = record.get("stems") or {}
    if "check" in s or not s.get("paths") or not all(Path(p).exists() for p in s["paths"].values()):
        return record
    mix = load(path)
    stems = load_stems({k: Path(p) for k, p in s["paths"].items()}, len(mix))
""", """    s = record.get("stems") or {}

    def here(p) -> Path:            # records hold paths relative to the folder they were analysed from
        q = Path(p)
        return work.joinpath(*q.parts[q.parts.index("stems"):]) if not q.exists() and "stems" in q.parts else q

    paths = {k: here(p) for k, p in (s.get("paths") or {}).items()}
    if "check" in s or not paths or not all(p.exists() for p in paths.values()):
        return record
    mix = load(path)
    stems = load_stems(paths, len(mix))
""")])
edit('tests/test_lean_stems_local.py', [("""def test_record_with_missing_stem_files_is_left_alone(mix_path, tmp_path):
""", """def test_stem_paths_relative_to_another_folder_still_resolve(mix_path, tmp_path):
    from djai.lean import analyze as A
    work = tmp_path / "t"
    r = L.separate(mix_path, work / "stems" / "x", {"bass": False}, model_loader=fake_loader)
    (work / "analysis.json").write_text("{}", encoding="utf-8")
    record = {"stems": {"paths": {k: f"tracks/01/stems/x/{k}.wav" for k in ("drums", "vocals", "melody")}}}
    assert r["drums"].exists() and "check" in A.ensure_stem_check(record, mix_path, work)["stems"]


def test_record_with_missing_stem_files_is_left_alone(mix_path, tmp_path):
""")])
