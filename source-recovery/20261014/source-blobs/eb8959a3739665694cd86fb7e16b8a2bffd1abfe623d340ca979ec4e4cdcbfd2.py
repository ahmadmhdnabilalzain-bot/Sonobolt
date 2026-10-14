"""Generic waveform/selection controls for neutral intros and persistent kicks."""
import importlib.util
from pathlib import Path
import unittest
import numpy as np

path = Path(__file__).with_name('intro_rules.py')
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('intro_rules', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class IntroRulesTests(unittest.TestCase):
    def function(self, name):
        result = getattr(module, name, None)
        self.assertTrue(callable(result), 'Missing reusable behavior: ' + name)
        return result

    def test_quiet_selector_rejects_empty_rhythm_and_prefers_restrained_melody(self):
        rows = [{'drums_rms': 1, 'bass_rms': .5, 'melody_rms': 1},
                {'drums_rms': .8, 'bass_rms': .4, 'melody_rms': .05},
                {'drums_rms': .001, 'bass_rms': .001, 'melody_rms': 0}]
        index, scores = self.function('choose_quiet')(rows)
        self.assertEqual(index, 1)

    def test_quiet_selection_is_not_fixed_to_second_half(self):
        rows = [{'drums_rms': 1, 'bass_rms': .5, 'melody_rms': .02},
                {'drums_rms': 1, 'bass_rms': .5, 'melody_rms': 1}]
        self.assertEqual(self.function('choose_quiet')(rows)[0], 0)

    def test_four_bar_template_is_repeated_sample_exactly(self):
        phrase = np.column_stack([np.arange(1600), -np.arange(1600)]) * .0001
        output = self.function('repeat_phrase')(phrase)
        self.assertEqual(len(output), 3200)
        np.testing.assert_array_equal(output[:1600], output[1600:])

    def test_final_bar_cue_does_not_change_the_first_seven_bars(self):
        cue = self.function('final_bar_cue')(8000, 7000, 1000)
        np.testing.assert_array_equal(cue[:7000], np.zeros((7000, 2)))
        self.assertGreater(float(np.max(np.abs(cue[7000:]))), .01)
        self.assertLess(float(np.max(np.abs(cue))), .3)

    def test_kick_has_body_and_audible_attack_band(self):
        kick = self.function('synth_kick')(24000)
        self.assertGreater(np.max(np.abs(kick[:1200])), .4)
        spectrum = np.fft.rfft(kick[:, 0])
        freq = np.fft.rfftfreq(len(kick), 1 / 24000)
        attack = np.fft.irfft(spectrum * ((freq >= 2000) & (freq <= 5000)), n=len(kick))
        self.assertGreater(np.max(np.abs(attack)), .04)
        self.assertGreater(np.sqrt(np.mean(kick ** 2)), .1)

    def test_missing_pulse_and_tail_are_explicit_and_observed_anchors_retained(self):
        events = self.function('pulse_schedule')([500, 1000, 2000], 3000, 500)
        observed = [e['frame'] for e in events if e['basis'] == 'observed']
        self.assertEqual(observed, [500, 1000, 2000])
        self.assertIn({'frame': 1500, 'basis': 'inferred_gap'}, events)
        self.assertIn({'frame': 2500, 'basis': 'extrapolated_tail'}, events)

    def test_kick_floor_does_not_disappear_in_any_scheduled_bar(self):
        kick = self.function('synth_kick')(24000)
        events = [{'frame': i * 12000, 'basis': 'observed'} for i in range(8)]
        layer = self.function('pulse_train')(kick, events, 96000)
        report = self.function('audit_kicks')(layer, events, kick, .8)
        self.assertEqual(report['missing_pulses'], [])
        self.assertGreater(report['minimum_post_master_peak'], .3)

    def test_kick_audit_catches_a_removed_pulse(self):
        kick = self.function('synth_kick')(24000)
        events = [{'frame': 0, 'basis': 'observed'}, {'frame': 12000, 'basis': 'observed'}]
        layer = self.function('pulse_train')(kick, events, 24000)
        layer[12000:12000 + len(kick)] = 0
        report = self.function('audit_kicks')(layer, events, kick, .8)
        self.assertEqual(report['missing_pulses'], [1])


if __name__ == '__main__':
    unittest.main()
