"""Metadata fixtures follow actual stems/structure/rhythm/lyrics worker schemas.

These tests do not load audio, models, target modules, or calibrate music.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import statistics
import unittest

spec = importlib.util.spec_from_file_location('resolver', Path(__file__).with_name('resolve_second_chorus.py'))
resolver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resolver)


class Fixture:
    def __init__(self, root, seconds=80):
        self.root, self.seconds = root, seconds
        self.original = self.blob('original.bin', b'encoded original')
        self.canonical = self.blob('canonical.bin', b'canonical derivative')
        self.stems = []
        for name in ('drums', 'bass', 'other', 'vocals'):
            ref = self.blob(name + '.bin', name.encode())
            self.stems.append(dict(name=name, path=ref['path'], sha256=ref['sha256'], frames=seconds*44100, channels=2, sample_rate_hz=44100, time_origin_seconds=0))
        self.sep = {'status': 'complete', 'source_sha256': self.original['sha256'], 'canonical_path': self.canonical['path'], 'canonical_sha256': self.canonical['sha256'], 'canonical_frames': seconds*44100, 'stems': self.stems}
        self.sep_path = self.stage('separation', self.sep)
        self.sem = {'status': 'complete', 'source_sha256': self.original['sha256'], 'duration_seconds': seconds, 'separation_path': self.sep_worker['path'], 'segments': self.segments(), 'model': {'name': 'synthetic_metadata_only'}, 'decision_policy': {'score_kind': 'uncalibrated_model'}}
        self.beat = {'status': 'complete', 'source_sha256': self.canonical['sha256'], 'rhythm': {'status': 'estimated', 'beats_seconds': [i*.5 for i in range(seconds*2)], 'downbeats_seconds': list(range(0, seconds, 2)), 'bpm': 120}}
        self.sem_path = self.stage('structure', self.sem)
        self.beat_path = self.stage('beat', self.beat, canonical_probe={'frames': seconds*44100, 'sample_rate_hz': 44100, 'channels': 2}, beat_input={'original_source_sha256': self.original['sha256'], 'canonical': self.canonical, 'frames': seconds*44100, 'sample_rate_hz': 44100, 'time_origin_seconds': 0})

    def blob(self, name, body):
        path = self.root/name
        path.write_bytes(body)
        return {'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}

    def stage(self, stage, report, **fields):
        worker = self.blob(stage+'-worker.json', json.dumps(report).encode())
        envelope = dict(status='complete', stage=stage, source=self.original, worker_report=worker, report=report, **fields)
        path = self.root/(stage+'-result.json')
        path.write_text(json.dumps(envelope))
        if stage == 'separation':
            self.sep_worker = worker
        return str(path)

    def segments(self):
        return [dict(start_seconds=a, end_seconds=b, raw_label=label, candidate_label=label, status='candidate', candidate_occurrence_number=99) for a,b,label in ((0,10,'intro'),(10,20,'chorus'),(20,30,'verse'),(30,36,'chorus'),(36,40,'chorus'),(40,self.seconds,'outro'))]

    def resolve(self, **kw):
        return resolver.resolve_from_stage_files(self.sep_path, self.sem_path, self.beat_path, **kw)


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.fx = Fixture(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_actual_schema_list_stems_and_contiguous_raw_runs(self):
        out = self.fx.resolve()
        self.assertEqual(len(out['chorus_runs']), 2)
        self.assertEqual(out['second_chorus_estimate']['source_segment_indices'], [3,4])
        self.assertEqual(out['transition']['start_frame'], 40*44100)
        self.assertEqual(out['transition']['end_frame'], 48*44100)
        self.assertEqual(out['transition']['bars'], 4)
        self.assertEqual(out['original_body_ingress_frame'], 0)
        self.assertFalse(out['chorus_instruction_verified'])
        self.assertNotEqual(out['original_source_reference']['sha256'], out['canonical_source_reference']['sha256'])

    def test_unknown_earlier_interval_keeps_ordinal_ambiguous(self):
        self.fx.sem['segments'][0]['status'] = 'uncertain'
        self.fx.sem['segments'][0]['candidate_label'] = None
        self.fx.sem_path = self.fx.stage('structure', self.fx.sem)
        self.assertEqual(self.fx.resolve()['cue_status'], 'ambiguous_model_ordinal')

    def test_lowmargin_contiguous_chorus_is_not_third_occurrence(self):
        self.fx.sem['segments'][3]['status'] = 'uncertain'
        self.fx.sem['segments'][3]['candidate_label'] = None
        self.fx.sem_path = self.fx.stage('structure', self.fx.sem)
        out = self.fx.resolve()
        self.assertEqual(len(out['chorus_runs']), 2)
        self.assertEqual(out['cue_status'], 'ambiguous_model_ordinal')

    def test_prechorus_and_postchorus_do_not_manufacture_second(self):
        for row in self.fx.sem['segments'][3:5]:
            row['raw_label'] = row['candidate_label'] = 'postchorus'
        self.fx.sem_path = self.fx.stage('structure', self.fx.sem)
        out = self.fx.resolve()
        self.assertIsNone(out['transition'])
        self.assertEqual(out['cue_status'], 'unsupported')

    def test_eight_bar_policy_never_silently_shortens(self):
        fx = Fixture(Path(self.temp.name), seconds=52)
        self.assertIsNotNone(fx.resolve(mix_bars=4)['transition'])
        self.assertIsNone(fx.resolve(mix_bars=8)['transition'])

    def test_worker_payload_tamper_rejected(self):
        path = Path(self.fx.sem_path)
        envelope = json.loads(path.read_text())
        envelope['report']['segments'][3]['end_seconds'] = 35
        path.write_text(json.dumps(envelope))
        with self.assertRaisesRegex(ValueError, 'disagree'):
            self.fx.resolve()

    def test_rhythm_source_is_canonical_and_conflict_refused(self):
        self.fx.beat['source_sha256'] = self.fx.original['sha256']
        old = json.loads(Path(self.fx.beat_path).read_text())
        self.fx.beat_path = self.fx.stage('beat', self.fx.beat, canonical_probe=old['canonical_probe'], beat_input=old['beat_input'])
        with self.assertRaisesRegex(ValueError, 'joins disagree'):
            self.fx.resolve()

    def test_samebytes_owner_replacement_refused(self):
        saved = resolver.SavedInputs()
        path = Path(self.fx.original['path'])
        saved.bind(str(path))
        replacement = path.with_name('replacement')
        replacement.write_bytes(path.read_bytes())
        replacement.replace(path)
        with self.assertRaisesRegex(ValueError, 'dependency changed'):
            saved.verify()

    def test_real_lyrics_windows_phrase_protects_end_without_chorus_invention(self):
        vocal = next(row for row in self.fx.stems if row['name'] == 'vocals')
        lyric = {'status': 'complete', 'source_sha256': vocal['sha256'], 'windows': [{'status': 'transcribed_candidate', 'segments': [{'start_seconds': 38, 'end_seconds': 41.1, 'text': 'the phrase keeps singing', 'status': 'estimated'}]}]}
        path = self.fx.stage('lyrics', lyric, lyric_input={'original_source_sha256': self.fx.original['sha256'], 'vocal_stem': vocal, 'time_origin_seconds': 0})
        out = self.fx.resolve(lyrics_path=path)
        self.assertEqual(out['second_chorus_estimate']['end_frame'], 40*44100)
        self.assertEqual(out['transition']['start_frame'], 42*44100)
        self.assertFalse(out['chorus_instruction_verified'])

    def test_non_four_beat_transition_refused(self):
        self.fx.beat['rhythm']['downbeats_seconds'].remove(42)
        old = json.loads(Path(self.fx.beat_path).read_text())
        self.fx.beat_path = self.fx.stage('beat', self.fx.beat, canonical_probe=old['canonical_probe'], beat_input=old['beat_input'])
        self.assertIn('requested_transition_not_predicted_four_beat_bars', self.fx.resolve()['reasons'])

    def test_real_persisted_pipeline_annotations_and_worker_leaf(self):
        raw = dict(self.fx.sem, resources={'elapsed_seconds': 1}, supervision={'cleanup_complete': True}, result_path=str(self.fx.root/'raw-structure.json'))
        raw_ref = self.fx.blob('raw-structure.json', json.dumps(raw).encode())
        journal = self.fx.blob('job-status.json', json.dumps({'status': 'complete', 'cleanup_complete': True, 'result_sha256': raw_ref['sha256']}).encode())
        annotated = dict(raw, result_path=str(self.fx.root/'structure-worker.json'), pipeline_elapsed_seconds=2, separation_resources=None, supervised_worker_artifact={'path': raw_ref['path'], 'sha256': raw_ref['sha256'], 'status_path': journal['path'], 'status_sha256': journal['sha256']})
        self.fx.sem_path = self.fx.stage('structure', annotated)
        out = self.fx.resolve()
        self.assertIsNotNone(out['transition'])
        self.assertEqual(out['separation_reference'], self.fx.sep_worker)
        annotated['duration_seconds'] += 1
        self.fx.sem_path = self.fx.stage('structure', annotated)
        with self.assertRaisesRegex(ValueError, 'original worker fields'):
            self.fx.resolve()

    def test_actual_lyrics_pipeline_whitelist_and_unknown_key_refusal(self):
        vocal = next(row for row in self.fx.stems if row['name'] == 'vocals')
        raw_path = str(self.fx.root/'raw-lyrics.json')
        raw = {'status': 'complete', 'source_sha256': vocal['sha256'], 'windows': [{'status': 'transcribed_candidate', 'segments': [{'start_seconds': 38, 'end_seconds': 41.1, 'text': 'the phrase keeps singing', 'status': 'estimated'}]}], 'result_path': raw_path, 'resources': {'elapsed_seconds': 1}, 'supervision': {'cleanup_complete': True}}
        raw_ref = self.fx.blob('raw-lyrics.json', json.dumps(raw).encode())
        journal = self.fx.blob('lyrics-status.json', json.dumps({'status': 'complete', 'cleanup_complete': True, 'result_sha256': raw_ref['sha256']}).encode())
        annotated = dict(raw, result_path=str(self.fx.root/'lyrics-worker.json'), vocal_stage_resources={'elapsed_seconds': 2}, vocal_stage_reused=False, supervised_worker_artifact={'path': raw_ref['path'], 'sha256': raw_ref['sha256'], 'status_path': journal['path'], 'status_sha256': journal['sha256']})
        joins = {'original_source_sha256': self.fx.original['sha256'], 'vocal_stem': vocal, 'time_origin_seconds': 0}
        path = self.fx.stage('lyrics', annotated, lyric_input=joins)
        self.assertEqual(self.fx.resolve(lyrics_path=path)['transition']['start_frame'], 42*44100)
        annotated['manual_cue_seconds'] = 20
        path = self.fx.stage('lyrics', annotated, lyric_input=joins)
        with self.assertRaisesRegex(ValueError, 'original worker fields'):
            self.fx.resolve(lyrics_path=path)

    def test_long_bar_span_tempo_reduces_quantized_single_interval_bias(self):
        # Analytic metadata clock quantized at hundredth seconds; no audio.
        times = [round(i*60/128,2) for i in range(160)]
        beats = [round(t*44100) for t in times]
        bars = list(range(0,160,4))
        reported = 60/statistics.median(b-a for a,b in zip(times,times[1:]))
        out = resolver._native_tempo(beats,bars,44100,reported)
        self.assertLess(abs(out['bpm']-128),abs(reported-128))
        self.assertEqual(out['selected_beats_per_span'],32)
        self.assertEqual(out['reported_model_bpm'],reported)

    def test_long_bar_span_tempo_preserves_irregular_anchor_gaps(self):
        beats = list(range(0,160*22050,22050))
        bars = [0,4,8,9,12,16,20,24,28,32,36,40,44,48,52]
        before = list(bars)
        out = resolver._native_tempo(beats,bars,44100,123)
        self.assertEqual(bars,before)
        self.assertEqual(out['bpm'],120)
        self.assertLess(out['span_observations'][0]['supported_span_count'],len(bars)-2)

    def test_decoder_segment_spanning_later_section_does_not_extend_to_later_words(self):
        phrases=[{'start_seconds':30,'end_seconds':45,'words':[{'start_seconds':30,'end_seconds':32},{'start_seconds':39,'end_seconds':39.8},{'start_seconds':41,'end_seconds':43}]}]
        end, proof=resolver._protected_endpoint(40,phrases)
        self.assertEqual(end,40)
        self.assertEqual(proof[0]['crossing_word_indices'],[])
        self.assertEqual(proof[0]['method'],'exported_estimated_words_straddling_semantic_endpoint')

    def test_straddling_word_protects_whole_word(self):
        phrases=[{'start_seconds':30,'end_seconds':45,'words':[{'start_seconds':30,'end_seconds':32},{'start_seconds':39.9,'end_seconds':40.3},{'start_seconds':41,'end_seconds':43}]}]
        end,proof=resolver._protected_endpoint(40,phrases)
        self.assertEqual(end,40.3)
        self.assertEqual(proof[0]['crossing_word_indices'],[1])

    def test_absent_or_malformed_words_retain_conservative_phrase_fallback(self):
        for words in (None,[],[{'start_seconds':39.9,'end_seconds':float('nan')}],[{'start_seconds':41,'end_seconds':40}]):
            with self.subTest(words=words):
                end,proof=resolver._protected_endpoint(40,[{'start_seconds':30,'end_seconds':45,'words':words}])
                self.assertEqual(end,45)
                self.assertEqual(proof[0]['method'],'conservative_phrase_fallback')
                self.assertIn('limitation',proof[0])

    def recurrence_phrase(self,start,text):
        words=[{'start_seconds':start+i*.4,'end_seconds':start+i*.4+.3,'text':token} for i,token in enumerate(text.split())]
        return {'start_seconds':start,'end_seconds':words[-1]['end_seconds'],'words':words,'text':text}

    def test_asr_functional_anchor_recovers_model_missed_middle_hook(self):
        text='we see the moon above the sea and find our way home'
        phrases=[self.recurrence_phrase(t,text) for t in (10,30,60)]
        raw=[{'start_seconds':10,'end_seconds':20,'source_segment_indices':[0],'uncertain':False},{'start_seconds':60,'end_seconds':70,'source_segment_indices':[2],'uncertain':False}]
        segments=[{'start_seconds':10,'end_seconds':20,'raw_label':'chorus','candidate_label':'chorus'},{'start_seconds':20,'end_seconds':60,'raw_label':'verse','candidate_label':'verse'},{'start_seconds':60,'end_seconds':70,'raw_label':'chorus','candidate_label':'chorus'}]
        runs,evidence=resolver._fuse_chorus_recurrence(raw,phrases,segments)
        self.assertEqual(len(runs),3)
        self.assertEqual(runs[1]['start_seconds'],30)
        self.assertTrue(runs[1]['uncertain'])
        self.assertEqual(runs[1]['model_disagreement'][0]['raw_label'],'verse')
        self.assertEqual(evidence['anchor'],raw[0])

    def test_whole_timeline_recovers_shorter_hook_before_first_recognized_anchor(self):
        short='we see the moon above the sea and find our way home'
        long=short+' the road is long but we can make it together'
        phrases=[self.recurrence_phrase(10,short),self.recurrence_phrase(40,long),self.recurrence_phrase(80,long)]
        raw=[{'start_seconds':40,'end_seconds':55,'source_segment_indices':[1],'uncertain':False},{'start_seconds':80,'end_seconds':95,'source_segment_indices':[2],'uncertain':False}]
        segments=[{'start_seconds':0,'end_seconds':40,'raw_label':'verse'},{'start_seconds':40,'end_seconds':55,'raw_label':'chorus'},{'start_seconds':55,'end_seconds':80,'raw_label':'verse'},{'start_seconds':80,'end_seconds':95,'raw_label':'chorus'}]
        runs,_=resolver._fuse_chorus_recurrence(raw,phrases,segments)
        self.assertEqual(len(runs),3)
        self.assertEqual(runs[0]['start_seconds'],10)
        self.assertEqual(runs[1]['end_seconds'],55)

    def test_arbitrary_repeated_verse_does_not_establish_chorus(self):
        template='we see the moon above the sea and find our way home'
        repeated_verse='the work is done and now we leave the house behind'
        phrases=[self.recurrence_phrase(10,template),self.recurrence_phrase(30,repeated_verse),self.recurrence_phrase(60,repeated_verse)]
        raw=[{'start_seconds':10,'end_seconds':20,'source_segment_indices':[0],'uncertain':False}]
        runs,_=resolver._fuse_chorus_recurrence(raw,phrases,[{'start_seconds':0,'end_seconds':80,'raw_label':'verse'}])
        self.assertEqual(len(runs),1)

    def test_expanded_unmatched_vocal_continuation_is_retained_as_unknown(self):
        template='we see the moon above the sea and find our way home'
        phrases=[self.recurrence_phrase(10,template),self.recurrence_phrase(40,template),self.recurrence_phrase(46,'new extra sung words follow this reprise')]
        raw=[{'start_seconds':10,'end_seconds':20,'source_segment_indices':[0],'uncertain':False}]
        runs,_=resolver._fuse_chorus_recurrence(raw,phrases,[{'start_seconds':0,'end_seconds':70,'raw_label':'verse'}])
        self.assertEqual(len(runs),2)
        self.assertGreater(runs[1]['end_seconds'],46)
        self.assertEqual(runs[1]['unmatched_continuation'][0]['status'],'unknown_functional_continuation')

    def test_malformed_word_clock_cannot_create_recurrence(self):
        text='we see the moon above the sea and find our way home'
        phrases=[self.recurrence_phrase(10,text),self.recurrence_phrase(40,text)]
        phrases[1]['words'][5]['start_seconds']=30
        raw=[{'start_seconds':10,'end_seconds':20,'source_segment_indices':[0],'uncertain':False}]
        runs,evidence=resolver._fuse_chorus_recurrence(raw,phrases,[{'start_seconds':0,'end_seconds':80,'raw_label':'verse'}])
        self.assertEqual(len(runs),1)
        self.assertEqual(evidence['skipped_missing_or_malformed_word_clock_phrase_indices'],[1])


if __name__ == '__main__':
    unittest.main()
