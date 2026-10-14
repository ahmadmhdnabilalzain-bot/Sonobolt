"""Small stdlib clock controls; these cannot prove actual-song or waveform quality."""
from copy import deepcopy
import unittest

from demo_plan import RATE, build_plan, stable_windows


def fixture():
    tracks=[]
    for i,bpm in enumerate((128,132,128)):
        beats=[round(j*60*RATE/bpm)+1000 for j in range(401)]
        tracks.append({'track_id':'track'+str(i+1),'source_reference':{'path':'/fixture/'+str(i)+'.wav',
                       'frames':beats[-1]+RATE,'sample_rate_hz':RATE,'channels':2},
                       'beat_frames':beats,'bar_beat_indices':list(range(0,401,4)),
                       'native_bpm':bpm,'estimated_second_chorus_end_frame':beats[120]+10,
                       'cue_status':'ambiguous_model_ordinal'})
    windows=[stable_windows(t)[9] for t in tracks]
    for w in windows:w['window_sha256']='e'*64
    return tracks,windows


class PlanControls(unittest.TestCase):
    def test_independent_copy_and_source_zero_ingress(self):
        tracks,windows=fixture();original=deepcopy((tracks,windows))
        plan=build_plan(tracks,windows)
        self.assertEqual((tracks,windows),original)
        self.assertEqual(len(plan['prepared_events']),6)
        self.assertFalse(plan['production_activation']);self.assertFalse(plan['chorus_instruction_verified'])
        for i,edge in enumerate(plan['inter_song_transitions']):
            incoming=plan['prepared_events'][3+2*i]
            outgoing=plan['prepared_events'][1+2*i]
            intro=plan['prepared_events'][2+2*i]
            self.assertEqual(incoming['original_source_start_frame'],0)
            self.assertGreater(intro['original_source_start_frame'],0)
            self.assertGreaterEqual(incoming['output_start_frame'],outgoing['output_end_frame'])
            self.assertGreater(intro['output_end_frame'],incoming['output_start_frame'])
            self.assertEqual(len(edge['shared_planned_beat_frames']),33)
            self.assertEqual(edge['bars'],4)
            self.assertGreaterEqual(edge['actual_selected_source_transition_start_frame'],tracks[i]['estimated_second_chorus_end_frame'])
            self.assertEqual(edge['semantic_status'],'ambiguous_model_ordinal')
        self.assertEqual(plan['target_frames'],plan['prepared_events'][-1]['output_end_frame'])

    def test_far_tempos_refuse(self):
        tracks,windows=fixture();tracks[1]['native_bpm']=170
        with self.assertRaisesRegex(ValueError,'too far'):build_plan(tracks,windows)

    def test_no_room_after_protected_chorus_refuses(self):
        tracks,windows=fixture();tracks[0]['estimated_second_chorus_end_frame']=tracks[0]['beat_frames'][-1]-1
        with self.assertRaisesRegex(ValueError,'Protected second chorus'):build_plan(tracks,windows)

    def test_missing_complete_bar_refuses(self):
        tracks,_=fixture();tracks[0]['bar_beat_indices']=list(range(0,401,3))
        with self.assertRaisesRegex(ValueError,'eight complete'):stable_windows(tracks[0])

    def test_unknown_cue_refuses(self):
        tracks,windows=fixture();tracks[0]['estimated_second_chorus_end_frame']=None
        with self.assertRaisesRegex(ValueError,'unavailable'):build_plan(tracks,windows)

    def test_last_original_protects_chorus_and_ends_after_four_bars(self):
        tracks,windows=fixture();plan=build_plan(tracks,windows)
        self.assertLess(plan['prepared_events'][-1]['original_source_end_frame'],tracks[-1]['source_reference']['frames'])
        ending=plan['transitions'][-1]
        self.assertEqual(ending['bars'],4)
        self.assertGreaterEqual(ending['actual_selected_source_transition_start_frame'],tracks[-1]['estimated_second_chorus_end_frame'])
        self.assertEqual(plan['last_track_policy'],'protected_estimated_second_chorus_then_four_bar_fade_to_silence')

    def test_first_downbeat_join_preserves_pickup_after_old_deck_gone(self):
        tracks,windows=fixture();plan=build_plan(tracks,windows)
        for i,handoff in enumerate(plan['intro_body_handoffs']):
            self.assertEqual(handoff['first_original_predicted_downbeat_output_frame'],handoff['intro_output_end_frame'])
            self.assertEqual(handoff['first_original_predicted_downbeat_source_frame'],tracks[i]['beat_frames'][0])
            self.assertLess(handoff['body_output_start_frame'],handoff['intro_output_end_frame'])
            if i:self.assertGreaterEqual(handoff['body_output_start_frame'],plan['inter_song_transitions'][i-1]['output_end_frame'])

    def test_excessive_pickup_refuses_before_vocal_collision(self):
        tracks,windows=fixture()
        tracks[1]['beat_frames']=[p+20*RATE for p in tracks[1]['beat_frames']]
        tracks[1]['source_reference']['frames']+=20*RATE
        with self.assertRaisesRegex(ValueError,'pickup begins before outgoing'):build_plan(tracks,windows)

    def test_incompatible_global_regions_retained_and_local_windows_selected(self):
        tracks,_=fixture();tracks[0]['bar_beat_indices'][1]=5
        original=deepcopy(tracks[0]['bar_beat_indices'])
        windows=stable_windows(tracks[0])
        self.assertEqual(tracks[0]['bar_beat_indices'],original)
        self.assertTrue(windows)
        self.assertTrue(all(w['first_beat_index']>=8 for w in windows))

    def test_extra_local_downbeat_contradiction_excludes_window(self):
        tracks,_=fixture();tracks[0]['bar_beat_indices'].insert(3,10)
        windows=stable_windows(tracks[0])
        self.assertTrue(windows)
        self.assertTrue(all(w['first_beat_index']>10 for w in windows))

    def test_invalid_return_region_advances_without_discarding_pickup(self):
        tracks,windows=fixture();tracks[1]['bar_beat_indices'][1]=5
        plan=build_plan(tracks,windows)
        body=plan['prepared_events'][3]
        self.assertEqual(body['source_to_output_keyframes'][0]['source_frame'],0)
        self.assertEqual(body['source_to_output_keyframes'][1]['source_frame'],tracks[1]['beat_frames'][0])
        self.assertEqual(body['source_to_output_keyframes'][2]['source_frame'],tracks[1]['beat_frames'][8])


if __name__=='__main__':unittest.main()
