"""Real orchestrator/fusion/closure; synthetic saved workers, no ML/audio run."""
from copy import deepcopy
import json
import math
from pathlib import Path

import pytest

from djai import automatic_analysis as automatic
from djai import fusion
from djai.contracts import validate_report
from djai.jobs import WorkerIntegrityError
from djai.set_planner import plan_mix
from djai.voice_activity_query import CHECKPOINT, CHECKPOINT_SHA


class Clock:
    now = 0.
    def __call__(self): return self.now


class SavedWorkers(automatic.LocalAdapters):
    """Substitute expensive producers, retaining genuine fusion and validators."""
    def __init__(self, clock, text='يا ليل يا عين والقلب يغني', duration=8.):
        self.clock, self.text, self.duration = clock, text, duration
        self.lyric_state = 'transcribed_candidate'
        self.voice_gap = False
        self.malformed_lyric_source = False
        self.omit_dedicated = False
        self.files = {}
        self.baseline_report = None
        self.sound_model = {'name': 'Synthetic PANN contract fixture',
            'assets': {'checkpoint.pth': {'sha256': 'c'*64}}}
        self.lyric_model = {'assets': {'model.bin': {'sha256': 'b'*64, 'bytes': 1}}}
        self.dedicated_model = {'revision': '0983900f136173015f3c5d0b116be014edd33905',
            'assets': {CHECKPOINT: {'sha256': CHECKPOINT_SHA}}}

    def baseline(self, path, cache_root):
        second = self.duration-2 if self.duration > 8 else 4
        report = {'schema_version': '0.2.0',
            'source': {'sha256': automatic.file_digest(path), 'duration_seconds': self.duration},
            'analysis': {'rhythm': {'status': 'estimated', 'bpm': 120.,
                'beats_seconds': [index/2 for index in range(16)], 'downbeats_seconds': []},
                'structure': {'boundary_candidates': [], 'repetition': {'status': 'candidates',
                    'pairs': [{'first_start_seconds': 0., 'second_start_seconds': second,
                              'duration_seconds': 2., 'similarity': .98}]}},
                'timbre': {'frames': []}}, 'processing': {},
            'warnings': [], 'capabilities': [], 'evidence': []}
        validate_report(report)
        self.baseline_report = deepcopy(report)
        return report

    def resources(self): return {'available_mib': 4096., 'process_tree_mib': 64.}

    def discover(self, branch):
        if branch.name == 'dedicated_voice' and not self.omit_dedicated:
            return {'selection': branch.name, 'model': deepcopy(self.dedicated_model)}
        if branch.name == 'sound_candidates':
            return {'selection': branch.name, 'model': deepcopy(self.sound_model)}
        if branch.name == 'lyrics':
            return {'selection': 'turbo-int8', 'model': deepcopy(self.lyric_model)}
        return None

    def execute(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        assert 1 <= timeout <= 600 and memory_mib == 3072
        self.clock.now += .1
        source = automatic.file_digest(path)
        artifact = {'status': 'complete', 'source_sha256': source,
            'duration_seconds': self.duration, 'implementation_fingerprint': 'd'*64}
        if branch.name == 'sound_candidates':
            artifact['analysis'] = {'method': 'Synthetic saved score fixture',
                'model': deepcopy(self.sound_model), 'window_seconds': 2,
                'decision_policy': {'vocal_gate': .2}, 'score_kind': 'uncalibrated_model',
                'intervals': [{'start_seconds': 0., 'end_seconds': 1. if self.voice_gap else self.duration,
                    'vocal_score': .9, 'instrument_score': .4}]}
        elif branch.name == 'lyrics':
            assert dependencies['sound_candidates']['result_path']
            second = self.duration-2 if self.duration > 8 else 4
            artifact.update(model=deepcopy(self.lyric_model), vocal_model=deepcopy(self.sound_model),
                configuration={'backend': 'turbo-int8', 'vocal_gate': .2},
                windows=[{'start_seconds': 0., 'end_seconds': self.duration,
                    'status': self.lyric_state, 'segments': [
                        {'start_seconds': start+.2, 'end_seconds': start+1.8,
                         'text': self.text, 'language': None, 'words': []}
                        for start in (0., second)] if self.lyric_state=='transcribed_candidate' else []}])
            if self.malformed_lyric_source: artifact['source_sha256'] = 'f'*64
        else:
            frames = 22050*8
            count = 1+frames//315
            score = .8
            artifact.update(evidence_kind='dedicated_voice_activity',
                source_duration_seconds=self.duration,
                canonical={'frames': frames, 'duration_seconds': 8., 'sample_rate_hz': 22050,
                           'channels': 1, 'sha256': 'e'*64},
                configuration={'output_chunk_frames': 16, 'sample_rate_hz': 22050,
                    'hop_samples': 315, 'context_frames': 115, 'spectrogram_border_frames': 57,
                    'smoothing': '56-frame upper median; replicate 28 left/27 right; rank 29',
                    'diagnostic_threshold': .51, 'comparison': 'strictly_greater', 'silence_shortcut': False},
                model=deepcopy(self.dedicated_model), frame_count=count,
                frame_centers_seconds=[index/70 for index in range(count)],
                raw_logits=[math.log(score/(1-score))]*count, raw_scores=[score]*count,
                author_smoothed_scores=[score]*count, raw_max=score, smoothed_max=score,
                author_threshold_pass_frames=count)
        # Publish real byte-bound original/result/journal references. The model
        # identity is a contract fixture, with no actual model file or execution.
        owned = folder/branch.name
        owned.mkdir()
        original_path, journal_path, derived_path = owned/'worker.json', owned/'job-status.json', owned/'pipeline.json'
        artifact.update(result_path=str(original_path), supervision={'cleanup_complete': True})
        automatic.write_json(original_path, artifact)
        automatic.write_json(journal_path, {'status': 'complete', 'cleanup_complete': True,
            'source_sha256': source, 'result_sha256': automatic.file_digest(original_path)})
        artifact['result_path'] = str(derived_path)
        artifact['supervised_worker_artifact'] = {'path': str(original_path),
            'sha256': automatic.file_digest(original_path), 'status_path': str(journal_path),
            'status_sha256': automatic.file_digest(journal_path)}
        automatic.write_json(derived_path, artifact)
        self.files[branch.name] = {'original': original_path, 'journal': journal_path, 'derived': derived_path}
        return artifact


@pytest.fixture
def setup(tmp_path):
    source = tmp_path/'أغنية.dat'
    source.write_bytes(b'Immutable source identity fixture; not audio')
    clock = Clock()
    workers = SavedWorkers(clock)
    budget = automatic.SharedJobBudget(deadline_monotonic=600., supervisor_guard=lambda: None, clock=clock)
    return source, clock, workers, budget


def run(setup, tmp_path):
    source, clock, workers, budget = setup
    return automatic.analyze_automatic(source, output_root=tmp_path/'out', budget=budget,
                                       remaining_tracks=0, adapters=workers)


def recurrence(report):
    assert 'lyric_recurrence' in report['analysis'], 'Automatic saved map omits bounded lyric recurrence'
    return report['analysis']['lyric_recurrence']


def test_real_automatic_map_persists_bound_recurrence_and_keeps_all_worker_bytes(setup, tmp_path):
    report = run(setup, tmp_path)
    observation = recurrence(report)
    assert observation['source_sha256'] == automatic.file_digest(setup[0])
    pair = observation['pairs'][0]
    assert pair['status'] == 'corroborated_repetition_candidate'
    assert pair['lyrics']['status'] == 'repeated_text_candidate'
    assert pair['dedicated_voice']['status'] == 'passage_score_observations'
    assert len(pair['dedicated_voice']['passages']) == 2
    assert observation['instruction_eligible'] is False
    assert pair['section_role'] == 'unknown' and pair['verified_occurrence_number'] is None
    manifest = json.loads(Path(report['processing']['automatic_manifest_path']).read_text(encoding='utf-8'))
    assert json.loads(Path(manifest['map_path']).read_text(encoding='utf-8')) == report
    assert manifest['map_semantic_sha256'] == automatic.digest(report)
    assert setup[2].baseline_report['analysis'].get('lyric_recurrence') is None
    for branch, files in setup[2].files.items():
        saved = json.loads(files['derived'].read_text(encoding='utf-8'))
        assert saved['supervised_worker_artifact']['sha256'] == automatic.file_digest(files['original'])
        assert saved['supervised_worker_artifact']['status_sha256'] == automatic.file_digest(files['journal'])


@pytest.mark.parametrize('text', ['يا ليل يا عين والقلب يغني', 'We sing الآن يا ليل together', '啦啦啦啦啦啦'])
def test_original_scripts_survive_without_claiming_universal_text_comparison(setup, tmp_path, text):
    setup[2].text = text
    report = run(setup, tmp_path)
    pair = recurrence(report)['pairs'][0]
    assert pair['lyrics']['passages'][0]['segments'][0]['text'] == text
    assert pair['lyrics']['status'] == ('insufficient_lexical_material' if text=='啦啦啦啦啦啦' else 'repeated_text_candidate')
    assert pair['section_role'] == 'unknown'


@pytest.mark.parametrize('state', ['uncertain', 'silence', 'not_attempted_low_vocal_evidence', 'unintelligible_or_uncertain'])
def test_unaccepted_lyric_coverage_abstains_even_with_high_dedicated_voice(setup, tmp_path, state):
    setup[2].lyric_state = state
    pair = recurrence(run(setup, tmp_path))['pairs'][0]
    assert pair['lyrics']['status'] == 'unknown'
    assert pair['status'] == 'acoustic_recurrence_observation'
    assert pair['dedicated_voice']['passages'][0]['observations']['raw']['max_on_intersected_display_bins'] == pytest.approx(.8)
    assert pair['section_role'] == 'unknown'


def test_dedicated_voice_does_not_fill_pann_coverage_or_change_asr_gate(setup, tmp_path):
    setup[2].voice_gap = True
    report = run(setup, tmp_path)
    pair = recurrence(report)['pairs'][0]
    assert pair['voice']['status'] == 'unknown_coverage'
    assert pair['status'] == 'acoustic_recurrence_observation'
    assert pair['dedicated_voice']['status'] == 'passage_score_observations'
    assert report['analysis']['lyrics']['configuration']['vocal_gate'] == .2


def test_dedicated_header_tail_remains_unknown_in_its_separate_observation(setup, tmp_path):
    setup[2].duration = 8.01
    pair = recurrence(run(setup, tmp_path))['pairs'][0]
    query = pair['dedicated_voice']['passages'][1]
    assert query['end_seconds'] == 8.01
    assert query['unknown_requested_seconds'] == pytest.approx(.01)
    assert query['covered_display_bin_seconds'] == pytest.approx(1.99)
    assert pair['section_role'] == 'unknown'


def test_missing_dedicated_branch_is_explicit_without_erasing_other_observations(setup, tmp_path):
    setup[2].omit_dedicated = True
    pair = recurrence(run(setup, tmp_path))['pairs'][0]
    assert pair['dedicated_voice']['status'] == 'unavailable'
    assert pair['dedicated_voice']['passages'] == []
    assert pair['lyrics']['status'] == 'repeated_text_candidate'


def test_wrong_source_worker_cannot_supply_recurrence_text(setup, tmp_path):
    setup[2].malformed_lyric_source = True
    report = run(setup, tmp_path)
    assert 'lyrics' not in report['analysis']
    pair = recurrence(report)['pairs'][0]
    assert pair['lyrics']['status'] == 'unknown'
    assert pair['status'] == 'acoustic_recurrence_observation'


def test_fusion_rejects_wrong_source_inputs_and_preserves_original(setup, tmp_path):
    report = run(setup, tmp_path)
    attach = getattr(fusion, 'attach_recurrence', None)
    assert callable(attach), 'Source-bound recurrence fusion step is missing'
    original = deepcopy(report)
    report['analysis']['lyrics']['source_sha256'] = 'f'*64
    with pytest.raises(ValueError): attach(report)
    assert original['analysis']['lyrics']['source_sha256'] == automatic.file_digest(setup[0])


def test_closure_binds_recurrence_implementation_and_original_lyric_journal(setup, tmp_path):
    report = run(setup, tmp_path)
    recurrence(report)
    closure = automatic.capture_dependency_closure(report, source_path=setup[0], owned_root=tmp_path/'out')
    roles = {row['role'] for row in closure['dependencies']}
    assert 'recurrence_implementation' in roles, 'Executable recurrence policy is outside dependency closure'
    assert {'original_worker_lyrics', 'worker_journal_lyrics', 'branch_lyrics'} <= roles
    setup[2].files['lyrics']['journal'].write_bytes(b'changed linked authority')
    with pytest.raises(WorkerIntegrityError): automatic.verify_dependency_closure(closure)


def test_fusion_computation_cannot_consume_the_shared_render_reserve(setup, tmp_path, monkeypatch):
    attach = getattr(fusion, 'attach_recurrence', None)
    assert callable(attach), 'Deadline-covered recurrence fusion step is missing'
    def late(report):
        result = attach(report)
        setup[1].now = 510.
        return result
    monkeypatch.setattr(fusion, 'attach_recurrence', late)
    with pytest.raises(automatic.BudgetExceeded): run(setup, tmp_path)
    record = json.loads(next((tmp_path/'out').glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert record['status'] == 'failed'


def test_recurrence_never_resolves_second_chorus_instruction(setup, tmp_path):
    report = run(setup, tmp_path)
    assert recurrence(report)['instruction_eligible'] is False
    request = {'request_schema_version': '1.0', 'sample_rate_hz': 44100,
        'target_frames': 44100*8, 'all_uploaded_tracks_required': True,
        'instructions': {'text': 'switch after the second chorus'}, 'tracks': [
            {'track_id': 'track-'+str(index), 'upload_index': index, 'source_path': str(setup[0]),
             'source_sha256': report['source']['sha256'], 'source_header': {'duration_seconds': 8.}}
            for index in range(2)]}
    request['request_sha256'] = automatic.digest(request)
    result = plan_mix(request, [deepcopy(report), deepcopy(report)])
    assert result['status'] == 'unsupported' and 'Verified chorus' in result['reason']
