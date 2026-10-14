import hashlib, json, pathlib, stat
root = pathlib.Path('/workspaces/djai-engine')
path = root / '.runtime/temp/pytest-of-vscode/pytest-291/test_actual_two_originals_shar0/outputs/ui-job-d5688f1f1036401090efae9003635084/worker/local-tempo-7058d3a87e214365a71473233f2ee30f/clock-inputs.json'
raw = path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (194616, 'd5d313bf0fab69a98a64847a384ac04d8ef4a1aeec5f41a4f78d084c63eb9c60')
rows = json.loads(raw)['original_contract_proofs']
observations = []
for row in rows:
    p = pathlib.Path(row['path']); before = p.lstat()
    chain = []
    for parent in p.parents:
        s = parent.lstat()
        assert stat.S_ISDIR(s.st_mode) and parent.resolve() == parent and not parent.is_symlink()
        chain.append([str(parent), s.st_dev, s.st_ino])
    current = [before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_nlink, chain]
    assert stat.S_ISREG(before.st_mode) and p.resolve() == p and not p.is_symlink() and before.st_nlink == 1
    h = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''): h.update(block)
    after = p.lstat()
    assert before == after
    observations.append({'path': str(p), 'bytes_match': before.st_size == row['bytes'], 'sha256_match': h.hexdigest() == row['sha256'], 'physical_match': current == row['physical'], 'original_physical': row['physical'], 'current_physical': current})
output = root / '.runtime/cloud-reports/coherent-grid-retained-identity-inspection.json'
with output.open('x', encoding='utf-8') as stream:
    json.dump({'scope': 'stdlib literal identity comparison only; no imports, fitting, labels, rebaseline or waveform decoding', 'input_sha256': hashlib.sha256(raw).hexdigest(), 'observations': observations}, stream, indent=2)
body = output.read_bytes()
print(json.dumps({'path': str(output), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'rows': len(rows), 'mismatches': [{k: r[k] for k in ('path', 'bytes_match', 'sha256_match', 'physical_match')} for r in observations if not r['physical_match'] or not r['bytes_match'] or not r['sha256_match']]}))
