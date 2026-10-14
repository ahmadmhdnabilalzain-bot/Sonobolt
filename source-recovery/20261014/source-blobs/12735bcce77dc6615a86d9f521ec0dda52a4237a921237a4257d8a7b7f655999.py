"""Original physical authority survives persisted natural component manifests.

These controls establish identity bookkeeping only. They do not establish
musical calibration, customer acceptance, or production activation.
"""
from copy import deepcopy
import hashlib
import json
import os

import pytest


def original(tmp_path):
    from djai.prepared_set import intro_contract as C
    path = tmp_path / 'original.bin'
    body = b'unchanged original component dependency'
    path.write_bytes(body)
    reference = {'path': str(path.resolve()), 'bytes': len(body),
                 'sha256': hashlib.sha256(body).hexdigest()}
    return C, path, body, C._proof(reference)


def test_persisted_original_proof_roundtrip_keeps_every_owner_value(tmp_path):
    from djai.prepared_set.decision_authority import unique_original_proofs
    C, path, body, proof = original(tmp_path)
    manifest = tmp_path / 'component-manifest.json'
    manifest.write_bytes(C._buffer({'retained_dependencies': [proof]}))
    wire = json.loads(manifest.read_bytes())['retained_dependencies']
    before = C._buffer(wire)
    assert type(wire[0]['physical']) is list
    with pytest.raises(ValueError, match='Original intro dependency changed'):
        C._verify(wire)
    restored = unique_original_proofs(wire)
    assert restored == [proof]
    assert C._buffer(restored) == before == C._buffer(wire)
    assert type(wire[0]['physical']) is list
    assert type(restored[0]['physical']) is tuple
    assert type(restored[0]['physical'][-1]) is tuple
    C._verify(restored)
    assert path.read_bytes() == body


def test_normalized_saved_proof_rejects_same_byte_owner_replacement(tmp_path):
    from djai.prepared_set.decision_authority import unique_original_proofs
    C, path, body, proof = original(tmp_path)
    wire = json.loads(C._buffer([proof]))
    retained_owner = tmp_path / 'retained-original-owner.bin'
    path.rename(retained_owner)
    replacement = tmp_path / 'new-owner.bin'
    replacement.write_bytes(body)
    os.replace(replacement, path)
    assert path.read_bytes() == retained_owner.read_bytes() == body
    assert C._file_hash(path) == proof['sha256']
    assert C._stamp(path) != proof['physical']
    before = C._buffer(wire)
    restored = unique_original_proofs(wire)
    assert restored == [proof]
    assert C._buffer(wire) == before == C._buffer(restored)
    with pytest.raises(ValueError, match='Original intro dependency changed'):
        C._verify(restored)


@pytest.mark.parametrize('field', (
    'device', 'inode', 'size', 'mtime', 'ctime', 'links',
    'ancestor_path', 'ancestor_device', 'ancestor_inode',
))
def test_wire_normalization_does_not_replace_any_original_owner_field(tmp_path, field):
    from djai.prepared_set.decision_authority import unique_original_proofs
    C, path, body, proof = original(tmp_path)
    wire = json.loads(C._buffer([proof]))
    positions = {'device': 0, 'inode': 1, 'size': 2,
                 'mtime': 3, 'ctime': 4, 'links': 5}
    if field in positions:
        wire[0]['physical'][positions[field]] += 1
    elif field == 'ancestor_path':
        wire[0]['physical'][6][0][0] += '-different-original'
    elif field == 'ancestor_device':
        wire[0]['physical'][6][0][1] += 1
    else:
        wire[0]['physical'][6][0][2] += 1
    before = C._buffer(wire)
    restored = unique_original_proofs(wire)
    assert C._buffer(restored) == before == C._buffer(wire)
    with pytest.raises(ValueError, match='Original intro dependency changed'):
        C._verify(restored)
    assert path.read_bytes() == body


def test_mixed_wire_and_tuple_duplicates_keep_original_and_reject_contradiction(tmp_path):
    from djai.prepared_set.decision_authority import unique_original_proofs
    C, path, body, proof = original(tmp_path)
    wire = json.loads(C._buffer(proof))
    rows = [wire, deepcopy(proof)]
    before = C._buffer(rows)
    assert unique_original_proofs(rows) == [proof]
    assert C._buffer(rows) == before
    changed = deepcopy(wire)
    changed['physical'][1] += 1
    with pytest.raises(ValueError, match='contradicts its original authority'):
        unique_original_proofs([wire, changed])
    with pytest.raises(ValueError, match='contradicts its original authority'):
        unique_original_proofs([changed, wire])
    C._verify([proof])
