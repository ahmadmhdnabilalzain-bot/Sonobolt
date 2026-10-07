"""Actual saved PANN inner-state contract through the real fusion/orchestrator.

Reuse preserved synthetic workers; no model or audio executes. The worker is
complete while its inner sound analysis remains estimated, as sound_tags emits.
Both raw worker and derived publications retain matching real byte identities.
"""
import importlib.util
import json
from pathlib import Path

import pytest

from djai import automatic_analysis as automatic


def preserved_workers():
    path = Path(__file__).with_name('test_recurrence_integration.py')
    spec = importlib.util.spec_from_file_location('recurrence_status_preserved_workers', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def case(tmp_path, status):
    preserved = preserved_workers()
    source = tmp_path/'immutable-source.dat'
    source.write_bytes(b'Owned synthetic source identity; no actual audio or inference')
    clock = preserved.Clock()

    class SoundStateWorkers(preserved.SavedWorkers):
        def execute(self, branch, *args, **kwargs):
            artifact = super().execute(branch, *args, **kwargs)
            if branch.name == 'sound_candidates':
                assert artifact['status'] == 'complete'
                artifact['analysis']['status'] = status
                files = self.files[branch.name]
                raw = json.loads(files['original'].read_text(encoding='utf-8'))
                raw['analysis']['status'] = status
                automatic.write_json(files['original'], raw)
                journal = json.loads(files['journal'].read_text(encoding='utf-8'))
                journal['result_sha256'] = automatic.file_digest(files['original'])
                automatic.write_json(files['journal'], journal)
                linked = artifact['supervised_worker_artifact']
                linked['sha256'] = automatic.file_digest(files['original'])
                linked['status_sha256'] = automatic.file_digest(files['journal'])
                automatic.write_json(files['derived'], artifact)
            return artifact

    workers = SoundStateWorkers(clock)
    budget = automatic.SharedJobBudget(deadline_monotonic=600., supervisor_guard=lambda: None, clock=clock)
    return source, workers, budget


def test_complete_worker_with_actual_estimated_sound_analysis_can_supply_recurrence(tmp_path):
    source, workers, budget = case(tmp_path, 'estimated')
    report = automatic.analyze_automatic(source, output_root=tmp_path/'out', budget=budget,
                                        remaining_tracks=0, adapters=workers)
    assert report['analysis']['sound_evidence']['status'] == 'estimated'
    row = next(row for row in report['processing']['automatic_branches'] if row['name'] == 'sound_candidates')
    assert row['status'] == 'complete'
    assert report['analysis']['lyric_recurrence']['pairs'][0]['status'] == 'corroborated_repetition_candidate'
    assert report['analysis']['lyric_recurrence']['instruction_eligible'] is False
    closure = automatic.capture_dependency_closure(report, source_path=source, owned_root=tmp_path/'out')
    automatic.verify_dependency_closure(closure)


@pytest.mark.parametrize('status', ['failed', None, {'status': 'estimated'}])
def test_failed_or_malformed_supplied_sound_state_cannot_corroborate_recurrence(tmp_path, status):
    source, workers, budget = case(tmp_path, status)
    with pytest.raises(ValueError, match='Sound evidence'):
        automatic.analyze_automatic(source, output_root=tmp_path/'out', budget=budget,
                                    remaining_tracks=0, adapters=workers)
    manifests = list((tmp_path/'out').glob('automatic-map-*/result.json'))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text(encoding='utf-8'))['status'] == 'failed'
