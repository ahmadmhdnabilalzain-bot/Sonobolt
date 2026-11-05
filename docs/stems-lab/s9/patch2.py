"""One-off edits to the stemsl worktree; run from its root."""
def edit(p, pairs):
    s = open(p, encoding='utf8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'
    for a, b in pairs:
        a, b = a.replace('\n', nl), b.replace('\n', nl)
        assert a in s, (p, a[:70])
        s = s.replace(a, b, 1)
    open(p, 'w', encoding='utf8', newline='').write(s)


edit('tests/test_lean_web_isolation.py', [
('from djai.lean import analyze  # noqa: E402\nfrom djai.lean.web import mvsep, retention  # noqa: E402\n',
 'from djai.lean.web import mvsep, retention, stems  # noqa: E402\n'),
('''    def local(source, work):
        used.append("local")
''', '''    def local(source, track_dir, duration_s, *, log, progress):
        used.append("local")
        return {"stems": "local", "mvsep_dir": None}
'''),
('    monkeypatch.setattr(analyze, "separate", local)\n', '    monkeypatch.setattr(stems, "local", local)\n'),
])
edit('docs/legal/PRIVACY.md', [('Beat This!, Whisper and HTDemucs are analysis models', 'Beat This!, Whisper and BS-Roformer are analysis models')])
edit('docs/legal/CHECKLIST.md', [('| Beat This!, Whisper, HTDemucs run locally | `grid.py`, `lyrics.py`, `analyze.py` |', '| Beat This!, Whisper, BS-Roformer run locally | `grid.py`, `lyrics.py`, `stems_local.py` |')])
print('ok')
