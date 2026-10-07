"""Standard-library behavior tests; fixtures are not music accuracy evidence."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest

from djai import lyric_recurrence as module

SHA = 'a'*64


def fixture(text='We keep moving through the night', second=None, language='en'):
    second = text if second is None else second
    return {'source': {'sha256': SHA, 'duration_seconds': 64.0}, 'analysis': {
        'structure': {'repetition': {'status': 'candidates', 'pairs': [
            {'first_start_seconds': 0, 'second_start_seconds': 32, 'duration_seconds': 8, 'similarity': .98}]}},
        'lyrics': {'status': 'complete', 'source_sha256': SHA, 'duration_seconds': 64.0,
            'model': {'sha256': 'b'*64}, 'implementation_fingerprint': 'c'*64, 'score_kind': 'uncalibrated_model',
            'windows': [{'start_seconds': 0, 'end_seconds': 30, 'status': 'transcribed_candidate',
                         'segments': [{'start_seconds': 1, 'end_seconds': 6, 'text': text, 'language': language}]},
                        {'start_seconds': 30, 'end_seconds': 60, 'status': 'transcribed_candidate',
                         'segments': [{'start_seconds': 33, 'end_seconds': 38, 'text': second, 'language': language}]},
                        {'start_seconds': 60, 'end_seconds': 64, 'status': 'unintelligible_or_uncertain', 'segments': []}]},
        'sound_evidence': {'source_sha256': SHA, 'implementation_fingerprint': 'd'*64,
            'model': {'assets': {'checkpoint.pth': {'sha256': 'e'*64}}}, 'score_kind': 'uncalibrated_model',
            'intervals': [{'start_seconds': 0, 'end_seconds': 32, 'vocal_score': .9},
                          {'start_seconds': 32, 'end_seconds': 64, 'vocal_score': .9}]}}}


class RecurrenceTests(unittest.TestCase):
    def observation(self, report):
        result = module.correlate_recurrence(report)
        self.assertIsInstance(result, dict)
        return result['pairs'][0]

    def test_same_words_audio_recurrence_and_voice_are_corroboration_not_chorus(self):
        report = fixture()
        result = module.correlate_recurrence(report)
        self.assertIsInstance(result, dict)
        pair = result['pairs'][0]
        self.assertEqual(pair['status'], 'corroborated_repetition_candidate')
        self.assertEqual(pair['lyrics']['status'], 'repeated_text_candidate')
        self.assertEqual(pair['voice']['status'], 'score_support')
        self.assertEqual(pair['section_role'], 'unknown')
        self.assertIsNone(pair['verified_occurrence_number'])
        self.assertFalse(result['instruction_eligible'])
        self.assertEqual(result['source_sha256'], SHA)

    def test_arabic_script_remains_original_and_never_becomes_customer_instruction(self):
        text = 'يا ليل يا عين والقلب يغني'
        pair = self.observation(fixture(text, language='ar'))
        self.assertEqual(pair['status'], 'corroborated_repetition_candidate')
        self.assertEqual(pair['lyrics']['passages'][0]['segments'][0]['text'], text)
        instruction = 'keep upload order and switch after the second chorus'
        pair = self.observation(fixture(instruction))
        self.assertEqual(pair['section_role'], 'unknown')
        self.assertEqual(pair['lyrics']['passages'][1]['segments'][0]['text'], instruction)

    def test_nfc_case_and_punctuation_can_match_but_diacritics_are_not_erased(self):
        pair = self.observation(fixture('We sing CAFÉ into the night!', 'we sing cafe\u0301 into the night.'))
        self.assertEqual(pair['lyrics']['status'], 'repeated_text_candidate')
        pair = self.observation(fixture('يا ليل يا عين والقلب يغني', 'يا لَيْل يا عين والقلب يغني', language='ar'))
        self.assertEqual(pair['lyrics']['status'], 'different_text_candidates')

    def test_same_harmony_with_different_lyrics_is_not_a_repeated_lyric(self):
        pair = self.observation(fixture(second='You walk slowly past our door'))
        self.assertEqual(pair['lyrics']['status'], 'different_text_candidates')
        self.assertEqual(pair['status'], 'acoustic_recurrence_observation')

    def test_missing_or_skipped_lyrics_are_unknown_not_instrumental(self):
        for mode in ('missing', 'skipped', 'no_segments'):
            with self.subTest(mode=mode):
                report = fixture()
                if mode == 'missing':
                    del report['analysis']['lyrics']
                else:
                    window = report['analysis']['lyrics']['windows'][0]
                    window['segments'] = []
                    if mode == 'skipped':
                        window['status'] = 'not_attempted_low_vocal_evidence'
                pair = self.observation(report)
                self.assertEqual(pair['lyrics']['status'], 'unknown')
                self.assertEqual(pair['section_role'], 'unknown')

    def test_segment_crossing_acoustic_boundary_is_not_silently_truncated(self):
        report = fixture()
        report['analysis']['lyrics']['windows'][0]['segments'][0]['end_seconds'] = 9
        pair = self.observation(report)
        self.assertEqual(pair['lyrics']['status'], 'ambiguous_coverage')
        self.assertEqual(pair['status'], 'acoustic_recurrence_observation')

    def test_low_voice_scores_do_not_assert_voice_absence(self):
        report = fixture()
        report['analysis']['sound_evidence']['intervals'][0]['vocal_score'] = .1
        pair = self.observation(report)
        self.assertEqual(pair['voice']['status'], 'low_score_observations')
        self.assertEqual(pair['status'], 'acoustic_recurrence_observation')
        self.assertIn('do not establish voice absence', ' '.join(module.correlate_recurrence(report)['limitations']))

    def test_voice_gaps_or_missing_branch_cannot_corroborate(self):
        for missing in (False, True):
            with self.subTest(missing=missing):
                report = fixture()
                if missing:
                    del report['analysis']['sound_evidence']
                else:
                    report['analysis']['sound_evidence']['intervals'][0]['end_seconds'] = 4
                pair = self.observation(report)
                self.assertEqual(pair['voice']['status'], 'unknown_coverage' if not missing else 'unavailable')
                self.assertNotEqual(pair['status'], 'corroborated_repetition_candidate')

    def test_tiny_repeated_vocables_and_unsegmented_scripts_abstain(self):
        for text in ('oh oh oh oh oh', '啦啦啦啦啦啦', 'يا يا يا يا', 'only two'):
            with self.subTest(text=text):
                pair = self.observation(fixture(text))
                self.assertEqual(pair['lyrics']['status'], 'insufficient_lexical_material')
                self.assertEqual(pair['section_role'], 'unknown')

    def test_source_mismatch_or_failed_branch_is_rejected(self):
        for branch in ('lyrics', 'sound_evidence'):
            for value in ('wrong_source', 'wrong_duration', 'failed'):
                with self.subTest(branch=branch, value=value):
                    report = fixture()
                    evidence = report['analysis'][branch]
                    if value == 'wrong_source': evidence['source_sha256'] = 'f'*64
                    elif value == 'wrong_duration': evidence['duration_seconds'] = 63.0
                    else: evidence['status'] = 'failed'
                    with self.assertRaises(ValueError): module.correlate_recurrence(report)

    def test_input_not_modified_digest_deterministic_and_bound_to_original_text(self):
        report = fixture()
        original = deepcopy(report)
        first = module.correlate_recurrence(report)
        self.assertIsInstance(first, dict)
        self.assertEqual(report, original)
        self.assertEqual(first, module.correlate_recurrence(deepcopy(report)))
        report['analysis']['lyrics']['windows'][0]['segments'][0]['text'] += '!'
        second = module.correlate_recurrence(report)
        self.assertNotEqual(first['input_semantic_sha256'], second['input_semantic_sha256'])
        self.assertNotEqual(first['result_semantic_sha256'], second['result_semantic_sha256'])
        json.dumps(second, allow_nan=False)

    def test_shared_asr_voice_gate_is_recorded_without_inventing_artifact_identity(self):
        for gate in ('shared', 'different', 'unknown'):
            with self.subTest(gate=gate):
                report = fixture()
                lyrics = report['analysis']['lyrics']
                if gate != 'unknown':
                    lyrics['configuration'] = {'vocal_gate': .2}
                    lyrics['vocal_model'] = deepcopy(report['analysis']['sound_evidence']['model'])
                    if gate == 'different':
                        lyrics['vocal_model']['assets']['checkpoint.pth']['sha256'] = 'f'*64
                result = module.correlate_recurrence(report)
                self.assertIsInstance(result, dict)
                self.assertEqual(result['evidence_dependence']['lyrics_voice_gate'], {
                    'shared': 'shared_model_gate',
                    'different': 'gate_model_differs_from_supplied_voice',
                    'unknown': 'unknown',
                }[gate])
                self.assertFalse(result['evidence_dependence']['exact_gate_artifact_bound'])
                self.assertFalse(result['instruction_eligible'])
                self.assertEqual(result['pairs'][0]['section_role'], 'unknown')

    def test_no_acoustic_pairs_does_not_search_or_invent_chorus_from_lyrics(self):
        report = fixture()
        report['analysis']['structure']['repetition']['pairs'] = []
        result = module.correlate_recurrence(report)
        self.assertIsInstance(result, dict)
        self.assertEqual(result['pairs'], [])
        self.assertEqual(result['status'], 'unavailable')
        self.assertFalse(result['instruction_eligible'])

    def test_invalid_numeric_timeline_scores_and_overlap_rejected(self):
        mutations = [
            lambda r: r['source'].update(duration_seconds=float('nan')),
            lambda r: r['source'].update(duration_seconds=True),
            lambda r: r['analysis']['structure']['repetition']['pairs'][0].update(similarity=1.1),
            lambda r: r['analysis']['structure']['repetition']['pairs'][0].update(second_start_seconds=4),
            lambda r: r['analysis']['structure']['repetition']['pairs'][0].update(duration_seconds=0),
            lambda r: r['analysis']['sound_evidence']['intervals'][0].update(vocal_score=True),
            lambda r: r['analysis']['sound_evidence']['intervals'][1].update(start_seconds=31),
            lambda r: r['analysis']['lyrics']['windows'][0]['segments'][0].update(end_seconds=31),
            lambda r: r['analysis']['lyrics']['windows'][0]['segments'][0].update(text=123),
            lambda r: r['analysis']['lyrics']['windows'][1].update(start_seconds=29),
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                report = fixture(); mutation(report)
                with self.assertRaises(ValueError): module.correlate_recurrence(report)

    def test_input_budgets_reject_excessive_pairs_segments_and_text(self):
        for kind in ('pairs', 'segments', 'text'):
            with self.subTest(kind=kind):
                report = fixture()
                if kind == 'pairs':
                    report['analysis']['structure']['repetition']['pairs'] *= 21
                elif kind == 'segments':
                    report['analysis']['lyrics']['windows'][0]['segments'] *= 4801
                else:
                    report['analysis']['lyrics']['windows'][0]['segments'][0]['text'] = 'x'*8193
                with self.assertRaises(ValueError): module.correlate_recurrence(report)


if __name__ == '__main__':
    unittest.main()
