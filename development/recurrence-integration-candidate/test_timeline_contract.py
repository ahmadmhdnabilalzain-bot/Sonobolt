"""Producer timestamp contract integration; no decoder, model or source edits.

Native/header and decoded measurement clocks can differ slightly for one source
identity. These fixtures preserve original worker intervals and genuine bound
publications. They never move acoustic pairs outside the measured map timeline.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

from djai import automatic_analysis as automatic
from djai.contracts import validate_report


def preserved_workers():
    path = Path(__file__).with_name('test_recurrence_integration.py')
    spec = importlib.util.spec_from_file_location('recurrence_timeline_preserved_workers', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def case(tmp_path, *, include_lyrics=True, overbound=None):
    preserved = preserved_workers()
    source = tmp_path/'immutable-source.dat'
    source.write_bytes(b'One immutable synthetic source identity; no real audio decoding')
    clock = preserved.Clock()
    measured_duration = 8. if overbound else 7.999999

    class NativeTimelineWorkers(preserved.SavedWorkers):
        def baseline(self, path, cache_root):
            report = super().baseline(path, cache_root)
            report['source']['duration_seconds'] = measured_duration
            # Pairs 0..2 and 4..6 stay strictly inside the measured timeline.
            validate_report(report)
            self.baseline_report = deepcopy(report)
            return report

        def discover(self, branch):
            if branch.name == 'dedicated_voice' or (branch.name == 'lyrics' and not include_lyrics):
                return None
            return super().discover(branch)

        def execute(self, branch, *args, **kwargs):
            artifact = super().execute(branch, *args, **kwargs)
            if branch.name == overbound:
                if overbound == 'lyrics':
                    artifact['windows'][0]['end_seconds'] = measured_duration+.100001
                else:
                    artifact['analysis']['intervals'][0]['end_seconds'] = measured_duration+.001001
                files = self.files[branch.name]
                raw = deepcopy(artifact)
                raw.pop('supervised_worker_artifact')
                raw['result_path'] = str(files['original'])
                automatic.write_json(files['original'], raw)
                journal = json.loads(files['journal'].read_text(encoding='utf-8'))
                journal['result_sha256'] = automatic.file_digest(files['original'])
                automatic.write_json(files['journal'], journal)
                linked = artifact['supervised_worker_artifact']
                linked['sha256'] = automatic.file_digest(files['original'])
                linked['status_sha256'] = automatic.file_digest(files['journal'])
                automatic.write_json(files['derived'], artifact)
            return artifact

    workers = NativeTimelineWorkers(clock, duration=8.)
    budget = automatic.SharedJobBudget(deadline_monotonic=600., supervisor_guard=lambda: None, clock=clock)
    return source, workers, budget


@pytest.mark.parametrize('include_lyrics', [True, False])
def test_valid_native_clock_difference_keeps_original_intervals_and_explicit_unknown_tail(tmp_path, include_lyrics):
    source, workers, budget = case(tmp_path, include_lyrics=include_lyrics)
    report = automatic.analyze_automatic(source, output_root=tmp_path/'out', budget=budget,
                                        remaining_tracks=0, adapters=workers)
    validate_report(report)
    assert report['source']['sha256'] == automatic.file_digest(source)
    assert report['source']['duration_seconds'] == 7.999999
    observation = report['analysis']['lyric_recurrence']
    assert observation['duration_seconds'] == 7.999999
    assert observation['instruction_eligible'] is False
    assert observation['pairs'][0]['acoustic']['second_start_seconds']+2 < 7.999999
    assert report['analysis']['sound_evidence']['intervals'][0]['end_seconds'] == 8.
    expected = {'sound_evidence'} | ({'lyrics'} if include_lyrics else set())
    if include_lyrics:
        assert report['analysis']['lyrics']['windows'][0]['end_seconds'] == 8.
        assert observation['pairs'][0]['status'] == 'corroborated_repetition_candidate'
    else:
        assert observation['pairs'][0]['lyrics']['status'] == 'unknown'
        assert observation['pairs'][0]['status'] == 'acoustic_recurrence_observation'
    discrepancies = observation['upstream_provenance']['timeline_discrepancies']
    assert set(discrepancies) == expected
    for branch in expected:
        row = discrepancies[branch]
        assert row['report_duration_seconds'] == 7.999999
        assert row['supplied_duration_seconds'] == 8.
        assert row['tail_status'] == 'unknown_outside_report_timeline'
    for name, files in workers.files.items():
        raw = json.loads(files['original'].read_text(encoding='utf-8'))
        assert raw['duration_seconds'] == 8.
        if name == 'sound_candidates':
            assert raw['analysis']['intervals'][0]['end_seconds'] == 8.
        else:
            assert raw['windows'][0]['end_seconds'] == 8.
    closure = automatic.capture_dependency_closure(report, source_path=source, owned_root=tmp_path/'out')
    automatic.verify_dependency_closure(closure)


@pytest.mark.parametrize('branch', ['lyrics', 'sound_candidates'])
def test_intervals_exceeding_existing_producer_contract_cannot_supply_recurrence(tmp_path, branch):
    source, workers, budget = case(tmp_path, overbound=branch)
    report = automatic.analyze_automatic(source, output_root=tmp_path/'out', budget=budget,
                                        remaining_tracks=0, adapters=workers)
    validate_report(report)
    row = next(row for row in report['processing']['automatic_branches'] if row['name'] == branch)
    assert row['status'] == 'failed'
    attached = 'lyrics' if branch == 'lyrics' else 'sound_evidence'
    assert attached not in report['analysis']
    pair = report['analysis']['lyric_recurrence']['pairs'][0]
    assert pair['status'] == 'acoustic_recurrence_observation'
    assert pair['section_role'] == 'unknown'
    assert report['source']['sha256'] == automatic.file_digest(source)
