"""Real clone main at its first parse boundary; tiny actual-file growth only.

The original identity routine really hashes the file. Only after it returns do
we mutate physical bytes. A stream observer records unrestricted/bounded reads.
No copying, installation, models, large allocation or subprocess is performed.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


@pytest.fixture
def command(tmp_path, monkeypatch):
    path = Path(__file__).with_name('clone_spleeter_runtime_v2.py')
    spec = importlib.util.spec_from_file_location('_clone_manifest_boundary', path)
    subject = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(subject)
    root = tmp_path/'project'
    source = root/'.runtime/spleeter-runtime-v1'
    source.mkdir(parents=True)
    raw = json.dumps({'inventory_complete': True, 'files': {}, 'packages': {}},
                     sort_keys=True, separators=(',', ':')).encode()
    manifest = source/'runtime-manifest.json'
    manifest.write_bytes(raw)
    expected = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    monkeypatch.setattr(subject, 'ROOT', root)
    monkeypatch.setattr(subject, 'SOURCE', source)
    monkeypatch.setattr(subject, 'DESTINATION', root/'.runtime/spleeter-runtime-v2')
    monkeypatch.setattr(subject, 'OUTPUT', root/'.runtime/spleeter-setup-v2')
    monkeypatch.setattr(subject, 'MANIFEST', expected)
    monkeypatch.setattr(subject.sys, 'argv', ['clone_spleeter_runtime_v2.py', '--run'])
    monkeypatch.setattr(subject.sys, 'platform', 'linux')
    monkeypatch.setattr(subject.platform, 'machine', lambda: 'x86_64')
    original_identity = subject.identity
    original_open = Path.open
    reads = []
    state = {'initial_identity_checked': False, 'change': None}

    def checked_identity(path, original=None):
        actual = original_identity(path, original)
        if Path(path) == manifest and not state['initial_identity_checked']:
            state['initial_identity_checked'] = True
            if state['change'] is not None:
                state['change'](manifest)
        return actual

    class ObservedStream:
        def __init__(self, stream): self.stream = stream
        def __getattr__(self, name): return getattr(self.stream, name)
        def __enter__(self): self.stream.__enter__(); return self
        def __exit__(self, *args): return self.stream.__exit__(*args)
        def read(self, size=-1):
            # Initial hash reads are excluded; this observes parsing/rechecks
            # after the genuine initial SHA/size boundary returned.
            if state['initial_identity_checked']:
                reads.append(size)
            return self.stream.read(size)

    def observed_open(path, mode='r', *args, **kwargs):
        stream = original_open(path, mode, *args, **kwargs)
        return ObservedStream(stream) if Path(path) == manifest and mode == 'rb' else stream

    monkeypatch.setattr(subject, 'identity', checked_identity)
    monkeypatch.setattr(Path, 'open', observed_open)
    return subject, manifest, raw, expected, reads, state


def absent_destinations(subject):
    assert not subject.DESTINATION.exists()
    assert not subject.OUTPUT.exists()


def test_late_manifest_growth_never_causes_an_unrestricted_buffer_read(command):
    subject, manifest, raw, expected, reads, state = command
    state['change'] = lambda path: path.write_bytes(raw+b'x'*(128*1024))
    with pytest.raises(ValueError): subject.main()
    assert state['initial_identity_checked']
    assert manifest.stat().st_size == len(raw)+128*1024
    assert all(size >= 0 for size in reads), reads
    # A pre-read size/stat rejection is valid too; otherwise the buffer read
    # cannot allocate beyond the exact original expected bytes plus sentinel.
    if reads: assert reads[0] <= expected['bytes']+1, reads
    absent_destinations(subject)


def test_original_unchanged_buffer_reaches_next_inventory_gate_without_writes(command):
    subject, manifest, raw, _, _, state = command
    with pytest.raises(ValueError, match='Original full19147-file63-package'):
        subject.main()
    assert state['initial_identity_checked']
    assert manifest.read_bytes() == raw
    absent_destinations(subject)


def test_wrong_original_sha_fails_before_the_manifest_parse_boundary(command):
    subject, _, _, expected, reads, state = command
    expected['sha256'] = '0'*64
    with pytest.raises(ValueError, match='original authority'): subject.main()
    assert not state['initial_identity_checked']
    assert reads == []
    absent_destinations(subject)


def test_late_same_size_change_is_rejected_from_a_bounded_original_buffer(command):
    subject, manifest, raw, expected, reads, state = command
    state['change'] = lambda path: path.write_bytes(b'x'+raw[1:])
    with pytest.raises(ValueError): subject.main()
    assert state['initial_identity_checked'] and manifest.stat().st_size == len(raw)
    assert all(size >= 0 for size in reads), reads
    if reads: assert reads[0] <= expected['bytes']+1, reads
    absent_destinations(subject)
