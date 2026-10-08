"""A bound same-model selection must describe the artifact's actual runtime."""
from copy import deepcopy
import hashlib
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_linked_runtime_association_fixture', HERE / 'harness.py')
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


@pytest.fixture
def association(tmp_path, monkeypatch):
    item = f.fixture(tmp_path / 'owned')
    original = {key: Path(item[key]['path']).read_bytes()
                for key in ('artifact_ref', 'selection_ref')}
    source_bytes = item['source'].read_bytes()
    foreign = deepcopy(item['selection'])
    replacement = f.leaf(item['root'] / 'other-runtime' / 'leaf.bin', 'different-runtime-file')
    foreign['local_assets'][0] = replacement
    foreign['runtime']['files']['0'] = {key: replacement[key] for key in ('bytes', 'sha256')}
    foreign_ref = f.write(item['root'] / 'other-selection.json', foreign)
    assert foreign['model'] == item['record']['model']
    assert foreign['runtime'] != item['record']['runtime']
    assert foreign['runtime']['files']['0'] == {
        key: foreign['local_assets'][0][key] for key in ('bytes', 'sha256')}
    assert f.reference(Path(item['artifact_ref']['path'])) == item['artifact_ref']
    assert f.reference(Path(item['selection_ref']['path'])) == item['selection_ref']
    assert f.reference(Path(foreign_ref['path'])) == foreign_ref
    assert hashlib.sha256(source_bytes).hexdigest() == item['source_sha256']

    # Observe the genuine same-buffer reference reader. A premature admission
    # failure cannot count as a reached runtime-association rejection.
    reads = []
    real_read = f.subject._raw_json

    def observe(*args, **kwargs):
        value, reference = real_read(*args, **kwargs)
        reads.append(deepcopy(reference))
        return value, reference

    monkeypatch.setattr(f.subject, '_raw_json', observe)
    yield item, foreign_ref, reads
    assert Path(item['artifact_ref']['path']).read_bytes() == original['artifact_ref']
    assert Path(item['selection_ref']['path']).read_bytes() == original['selection_ref']
    assert item['source'].read_bytes() == source_bytes
    assert f.reference(Path(foreign_ref['path'])) == foreign_ref


def test_projection_rejects_bound_same_model_foreign_runtime(association):
    item, foreign_ref, reads = association
    with pytest.raises(ValueError, match='[Rr]untime'):
        f.subject.project_source_view(item['artifact_ref']['path'],
            selection_reference=foreign_ref, owned_root=item['root'])
    assert item['artifact_ref'] in reads and foreign_ref in reads


def test_verification_rejects_bound_same_model_foreign_runtime(association):
    item, foreign_ref, reads = association
    view = f.subject.project_source_view(item['artifact_ref']['path'],
        selection_reference=item['selection_ref'], owned_root=item['root'])
    f.subject.verify_source_view(view, owned_root=item['root'],
        expected_source_sha256=item['source_sha256'])
    view['selection_reference'] = foreign_ref
    reads.clear()
    with pytest.raises(ValueError, match='[Rr]untime'):
        f.subject.verify_source_view(view, owned_root=item['root'],
            expected_source_sha256=item['source_sha256'])
    assert item['artifact_ref'] in reads and foreign_ref in reads


def test_matching_bound_original_runtime_remains_accepted(association):
    item, _, reads = association
    view = f.subject.project_source_view(item['artifact_ref']['path'],
        selection_reference=item['selection_ref'], owned_root=item['root'])
    f.subject.verify_source_view(view, owned_root=item['root'],
        expected_source_sha256=item['source_sha256'])
    assert view['artifact_reference'] == item['artifact_ref']
    assert view['selection_reference'] == item['selection_ref']
    assert view['source_sha256'] == item['source_sha256']
    assert view['outside_model_band'] == 'unknown'
    assert view['separation_accuracy_verified'] is False
    assert reads.count(item['artifact_ref']) == 2
    assert reads.count(item['selection_ref']) == 2
