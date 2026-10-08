"""Tiny physical-byte authorities only; no recording/annotation/model fixture.

Fixed publisher IDs/revision/URLs/order/rights remain original. Only private
module pins and byte/size anchors are replaced for invented non-audio files.
These tests cannot qualify the actual MP3s or publisher gold.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import uuid

HERE = Path(__file__).resolve().parent


def identity(path):
    raw = Path(path).read_bytes()
    return {'path': str(Path(path).resolve()), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return identity(path)


def case(tmp_path, monkeypatch):
    private = tmp_path / 'private-code'
    private.mkdir()
    for name in ('launcher_candidate.py', 'FIXED-PROTOCOL.json', 'CODE-PINS.json'):
        save(private / name, (HERE / name).read_bytes())
    spec = importlib.util.spec_from_file_location('_jam_launcher_' + uuid.uuid4().hex,
                                                private / 'launcher_candidate.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    project = tmp_path / 'project'
    project.mkdir()
    protocol = json.loads((private / 'FIXED-PROTOCOL.json').read_bytes())
    sources = []
    for i, row in enumerate(protocol['source_rows']):
        item = save(project / row['path_relative_to_project'],
                    ('invented original physical bytes ' + str(i)).encode())
        row['bytes'], row['sha256'] = item['bytes'], item['sha256']
        row['license']['source_sha256'] = item['sha256']
        sources.append(Path(item['path']))
    metadata = {}
    for i, (relative, pin) in enumerate(protocol['retained_metadata'].items()):
        # This is opaque byte geometry, not authentic or usable annotation text.
        item = save(project / relative, ('invented metadata authority ' + str(i)).encode())
        pin['bytes'], pin['sha256'] = item['bytes'], item['sha256']
        metadata[relative] = Path(item['path'])
    pp = private / 'FIXED-PROTOCOL.json'
    save(pp, json.dumps(protocol, sort_keys=True, ensure_ascii=False).encode())
    pin = identity(pp)
    monkeypatch.setattr(module, 'PROTOCOL_PIN', (pin['bytes'], pin['sha256']))
    code_path = project / module.DRIVER_RELATIVE
    row = save(code_path, b'# invented code authority; never executed\n')
    code = {'status': 'tiny controlled code anchor', 'files': {
        module.DRIVER_RELATIVE: {'bytes': row['bytes'], 'sha256': row['sha256']}}}
    cp = private / 'CODE-PINS.json'
    save(cp, json.dumps(code, sort_keys=True).encode())
    pin = identity(cp)
    monkeypatch.setattr(module, 'CODE_PINS_PIN', (pin['bytes'], pin['sha256']))
    return module, project, protocol, sources, metadata, code_path


def raw_path(module, metadata):
    return metadata[module.RAW_METADATA_RELATIVE]
