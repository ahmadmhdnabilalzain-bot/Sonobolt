"""Saved-contract tests, not model execution or musical-accuracy evidence.

Checkpoint identities/lengths below come from the installed manifest shapes;
no asset or recording is required, opened, downloaded or verified by these tests.
"""
from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    'recurrence_original_fixture', Path(__file__).with_name('test_production_lyric_recurrence.py'))
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)
from djai import lyric_recurrence as module

TURBO_SHA = '7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418'
SMALL_SHA = '3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671'
ARABIC = 'يا ليل يا عين والقلب يغني'
ENGLISH = 'We keep moving through the night'


def ct2_model(backend):
    """Representative real manifest fields; language lists are fixture subsets."""
    if backend == 'turbo-int8':
        repository = 'Kernicterus/whisper-large-v3-turbo-ct2-int8'
        revision = '13adbbd86e0ad62c910282db9cfbc49c1378239d'
        rows = {
            'README.md': (3462, '5d743a4fcd7549d8aa46896d4ed928004d99b4b9767a72628b72aac9f2c86ced'),
            'config.json': (2263, 'b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e'),
            'preprocessor_config.json': (340, '7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711'),
            'tokenizer.json': (2710337, '297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd'),
            'vocabulary.json': (1068114, 'c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1'),
            'model.bin': (814054531, TURBO_SHA),
        }
        result = {'repository': repository, 'revision': revision, 'license': 'MIT',
                  'semantics': {'language_codes': ['ar', 'en', 'ja'], 'language_token_count': 3},
                  'checkpoint_format': 'Publisher INT8 CTranslate2 conversion; load local CPU INT8 only.'}
    else:
        repository = 'Systran/faster-whisper-small'
        revision = '536b0662742c02347bc0e980a01041f333bce120'
        rows = {
            'config.json': (2370, 'b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828'),
            'model.bin': (483546902, SMALL_SHA),
            'tokenizer.json': (2203239, 'fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab'),
            'vocabulary.txt': (459861, '34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913'),
        }
        result = {'name': 'Whisper small via CTranslate2 INT8 CPU', 'revision': revision,
                  'sha256': SMALL_SHA, 'compute_type': 'int8', 'license': 'MIT per model card',
                  'language_vocabulary': {'ar': 'arabic', 'en': 'english', 'ja': 'japanese'}}
    result['assets'] = {name: {'bytes': size, 'sha256': sha,
        'url': f'https://huggingface.co/{repository}/resolve/{revision}/{name}'}
        for name, (size, sha) in rows.items()}
    if backend == 'turbo-int8':
        result['assets']['model.bin'].update(publisher_identity=TURBO_SHA, publisher_identity_kind='lfs')
    return result


def worker_shaped(backend='turbo-int8'):
    report = baseline.fixture()
    lyrics = report['analysis']['lyrics']
    sound = report['analysis']['sound_evidence']
    lyrics['model'] = ct2_model(backend)
    lyrics['configuration'] = {'window_seconds': 30, 'task': 'transcribe', 'language': None,
        'backend': backend, 'vocal_gate': .2, 'requested_compute_type': 'int8',
        'runtime_reported_compute_type': 'int8_float32', 'device': 'cpu', 'cpu_threads': 2}
    lyrics['vocal_model'] = deepcopy(sound['model'])
    # Fused sound evidence has inner intervals and injected identity, without
    # the worker's outer complete/duration fields.
    sound['window_seconds'] = 2
    sound['intervals'] = [{'start_seconds': start, 'end_seconds': start+2,
        'vocal_score': .9, 'instrument_score': .4, 'status': 'candidate_observations'}
        for start in range(0, 64, 2)]
    for index, offset in enumerate((0, 32)):
        window = lyrics['windows'][index]
        window['language_hypotheses'] = [{'code': 'ar', 'score': .65}, {'code': 'en', 'score': .3}]
        window['vocal_evidence'] = [.9]*15
        window['segments'] = [{'start_seconds': offset+1, 'end_seconds': offset+3,
            'text': ARABIC, 'language': 'ar', 'status': 'estimated',
            'avg_logprob': -.2, 'no_speech_score': .1, 'words': []},
            {'start_seconds': offset+4, 'end_seconds': offset+6,
             'text': ENGLISH, 'language': 'ar', 'status': 'estimated',
             'avg_logprob': -.3, 'no_speech_score': .1, 'words': []}]
    return report


class CT2RecurrenceContractTests(unittest.TestCase):
    def result(self, report):
        return module.correlate_recurrence(report)

    def test_real_turbo_asset_identity_admitted_without_top_level_hash(self):
        report = worker_shaped()
        original = deepcopy(report)
        self.assertNotIn('sha256', report['analysis']['lyrics']['model'])
        result = self.result(report)
        self.assertEqual(result['upstream_provenance']['lyric_model_sha256'], TURBO_SHA)
        self.assertEqual(result['pairs'][0]['status'], 'corroborated_repetition_candidate')
        self.assertEqual(report, original)
        self.assertFalse(result['upstream_provenance']['persisted_artifact_bytes_verified_here'])

    def test_real_faster_whisper_small_matching_dual_identity_is_retained(self):
        result = self.result(worker_shaped('small-int8'))
        self.assertEqual(result['upstream_provenance']['lyric_model_sha256'], SMALL_SHA)
        self.assertEqual(result['evidence_dependence']['lyrics_voice_gate'], 'shared_model_gate')
        self.assertFalse(result['evidence_dependence']['exact_gate_artifact_bound'])

    def test_conflicting_top_level_and_physical_checkpoint_identity_rejected(self):
        for backend in ('small-int8', 'turbo-int8'):
            with self.subTest(backend=backend):
                report = worker_shaped(backend)
                report['analysis']['lyrics']['model']['sha256'] = 'f'*64
                with self.assertRaises(ValueError): self.result(report)

    def test_unsafe_manifest_asset_names_rejected_even_with_valid_top_hash(self):
        for name in ('../model.bin', '/model.bin', 'folder/model.bin', 'folder\\model.bin',
                     'C:\\model.bin', '..', '', 'model.bin:alternate'):
            with self.subTest(name=name):
                report = worker_shaped('small-int8')
                report['analysis']['lyrics']['model']['assets'][name] = {'sha256': 'f'*64, 'bytes': 1}
                with self.assertRaises(ValueError): self.result(report)

    def test_missing_or_invalid_checkpoint_identity_is_not_filled_from_other_assets(self):
        for identity in (None, '', 'A'*64, 'unknown', True):
            with self.subTest(identity=identity):
                report = worker_shaped()
                model = report['analysis']['lyrics']['model']
                if identity is None: del model['assets']['model.bin']
                else: model['assets']['model.bin']['sha256'] = identity
                with self.assertRaises(ValueError): self.result(report)

    def test_bilingual_original_script_and_worker_language_uncertainty_survive(self):
        report = worker_shaped()
        # Language remains a per-window estimate: English words may retain ar.
        report['analysis']['lyrics']['windows'][1]['segments'][1]['language'] = None
        result = self.result(report)
        pair = result['pairs'][0]
        for passage in pair['lyrics']['passages']:
            self.assertEqual([row['text'] for row in passage['segments']], [ARABIC, ENGLISH])
        self.assertIsNone(pair['lyrics']['passages'][1]['segments'][1]['language'])
        self.assertEqual(pair['lyrics']['status'], 'repeated_text_candidate')
        self.assertEqual(pair['section_role'], 'unknown')
        self.assertIsNone(pair['verified_occurrence_number'])
        self.assertFalse(result['instruction_eligible'])

    def test_code_switched_lexical_change_is_not_equal_even_when_arabic_matches(self):
        report = worker_shaped()
        report['analysis']['lyrics']['windows'][1]['segments'][1]['text'] = 'You walk slowly past our door'
        pair = self.result(report)['pairs'][0]
        self.assertEqual(pair['lyrics']['status'], 'different_text_candidates')
        self.assertEqual(pair['status'], 'acoustic_recurrence_observation')

    def test_partial_sound_intervals_are_clipped_for_observation_without_filling_gaps(self):
        report = worker_shaped()
        report['analysis']['structure']['repetition']['pairs'][0].update(
            first_start_seconds=1, second_start_seconds=33, duration_seconds=7)
        report['analysis']['sound_evidence']['intervals'][1]['end_seconds'] = 3
        pair = self.result(report)['pairs'][0]
        passage = pair['voice']['passages'][0]
        self.assertEqual(passage['observations'][0]['overlap_start_seconds'], 1)
        self.assertEqual(passage['observations'][0]['interval']['start_seconds'], 0)
        self.assertEqual(passage['coverage_status'], 'unknown_coverage')
        self.assertEqual(pair['voice']['status'], 'unknown_coverage')
        self.assertEqual(pair['status'], 'acoustic_recurrence_observation')

    def test_crossing_code_switched_segment_is_preserved_whole_as_ambiguous(self):
        report = worker_shaped()
        report['analysis']['lyrics']['windows'][0]['segments'][1]['end_seconds'] = 9
        pair = self.result(report)['pairs'][0]
        self.assertEqual(pair['lyrics']['status'], 'ambiguous_coverage')
        crossing = pair['lyrics']['passages'][0]['crossing_segments'][0]
        self.assertEqual(crossing['text'], ENGLISH)
        self.assertEqual(crossing['end_seconds'], 9)
        self.assertEqual(pair['status'], 'acoustic_recurrence_observation')

    def test_exact_source_end_across_last_partial_window_can_be_observed(self):
        report = worker_shaped()
        lyrics = report['analysis']['lyrics']
        report['analysis']['structure']['repetition']['pairs'][0].update(
            first_start_seconds=20, second_start_seconds=56, duration_seconds=8)
        lyrics['windows'][0]['segments'] = [{'start_seconds': 21, 'end_seconds': 26,
            'text': ARABIC+' '+ENGLISH, 'language': 'ar'}]
        lyrics['windows'][1]['segments'] = [{'start_seconds': 57, 'end_seconds': 59,
            'text': ARABIC, 'language': 'ar'}]
        lyrics['windows'][2].update(status='transcribed_candidate', segments=[{
            'start_seconds': 61, 'end_seconds': 63, 'text': ENGLISH, 'language': 'en'}])
        pair = self.result(report)['pairs'][0]
        self.assertEqual(pair['status'], 'corroborated_repetition_candidate')
        self.assertEqual(pair['lyrics']['passages'][1]['end_seconds'], 64)
        self.assertEqual(len(pair['lyrics']['passages'][1]['window_references']), 2)
        self.assertEqual(pair['voice']['passages'][1]['observations'][-1]['overlap_end_seconds'], 64)

    def test_source_end_overrun_in_partial_window_is_rejected(self):
        report = worker_shaped()
        report['analysis']['lyrics']['windows'][-1]['end_seconds'] = 64.01
        with self.assertRaises(ValueError): self.result(report)

    def test_unknown_processing_and_low_voice_never_become_absence_or_chorus(self):
        for state in ('uncertain', 'silence', 'unintelligible_or_uncertain', 'not_attempted_low_vocal_evidence'):
            with self.subTest(state=state):
                report = worker_shaped()
                report['analysis']['lyrics']['windows'][0].update(status=state, segments=[])
                report['analysis']['sound_evidence']['intervals'][0]['vocal_score'] = .05
                pair = self.result(report)['pairs'][0]
                self.assertEqual(pair['lyrics']['status'], 'unknown')
                self.assertEqual(pair['voice']['status'], 'low_score_observations')
                self.assertEqual(pair['section_role'], 'unknown')
                self.assertEqual(pair['status'], 'acoustic_recurrence_observation')

    def test_asset_admission_uses_saved_identity_without_opening_model_files(self):
        report = worker_shaped()
        with patch('builtins.open', side_effect=AssertionError('No asset I/O is authorized here')):
            with patch.object(Path, 'read_bytes', side_effect=AssertionError('No physical verification here')):
                result = self.result(report)
        self.assertEqual(result['upstream_provenance']['lyric_model_sha256'], TURBO_SHA)
        self.assertFalse(result['upstream_provenance']['persisted_artifact_bytes_verified_here'])


if __name__ == '__main__':
    unittest.main()
