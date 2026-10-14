"""Signal controls: catch double bass, wrong harmonic choice, EQ and lost body."""
import importlib.util
from pathlib import Path
import unittest
import numpy as np

path = Path(__file__).parent / 'full_track/energy_remake.py'
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('energy_remake', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class EnergyRemakeTests(unittest.TestCase):
    def function(self, name):
        function = getattr(module, name, None)
        self.assertTrue(callable(function), 'Missing real signal behavior: ' + name)
        return function

    def test_strong_original_bass_excludes_donor_and_weak_bass_gets_support(self):
        own, incoming = self.function('ownership')(np.array([0.0, 0.1, 1.0]), 0.5)
        self.assertEqual(own[0], 0.0)
        self.assertEqual(incoming[0], 1.0)
        self.assertEqual(own[2], 1.0)
        self.assertEqual(incoming[2], 0.0)
        np.testing.assert_allclose(own + incoming, 1.0, atol=1e-12)

    def test_support_returns_when_native_bass_becomes_weak_again(self):
        _, incoming = self.function('ownership')(np.array([0.0, 1.0, 0.0]), 0.5)
        np.testing.assert_array_equal(incoming, [1.0, 0.0, 1.0])

    def test_intro_eq_preserves_lows_while_reducing_mid_and_high(self):
        rate = 24000
        t = np.arange(rate) / rate
        low = np.sin(2 * np.pi * 60 * t)
        mid = np.sin(2 * np.pi * 1000 * t)
        high = np.sin(2 * np.pi * 8000 * t)
        output = self.function('intro_eq')(np.column_stack([low + mid + high] * 2), rate)
        amplitudes = [2 * float(np.mean(output[:, 0] * signal)) for signal in (low, mid, high)]
        self.assertAlmostEqual(amplitudes[0], 1.0, places=5)
        self.assertAlmostEqual(amplitudes[1], 10 ** (-6 / 20), places=5)
        self.assertAlmostEqual(amplitudes[2], 10 ** (-3 / 20), places=5)

    def test_harmonic_match_chooses_compatible_bass_over_louder_wrong_note(self):
        target = np.zeros((4, 12)); target[:, 0] = 1
        good = np.zeros((4, 12)); good[:, 0] = 1
        wrong = np.zeros((4, 12)); wrong[:, 2] = 1
        choice, score = self.function('choose_harmonic')([wrong, good], target)
        self.assertEqual(choice, 1)
        self.assertAlmostEqual(score, 1.0)

    def test_gain_interpolation_has_no_step_and_reaches_its_endpoints(self):
        gain = self.function('smooth_gain')([0, 100, 200], [0, 1, 0], 201)
        self.assertEqual(gain[0], 0)
        self.assertEqual(gain[100], 1)
        self.assertEqual(gain[200], 0)
        self.assertLess(np.max(np.abs(np.diff(gain))), 0.02)

    def test_original_voice_and_post_support_body_are_preserved(self):
        count = 2000
        voice = np.full((count, 2), 0.2)
        bass = np.full((1000, 2), 0.1)
        low = np.zeros((1000, 2))
        other = np.zeros((1000, 2))
        original = voice.copy(); original[:1000] += bass
        kick = np.zeros((1000, 2))
        donor_bass = np.full((1000, 2), 0.3)
        donor_other = np.zeros((1000, 2))
        own = np.zeros(1000)
        intro = np.full((500, 2), 0.1)
        rendered = self.function('combine')(original, intro, 500, low, bass, other,
                                            kick, donor_bass, donor_other, own, own,
                                            np.zeros(1000), 100, 500, 900)
        # Native bass is replaced; the original voice remains at full amplitude.
        np.testing.assert_allclose(rendered[1100:1200], 0.5, atol=1e-12)
        # After the bounded support region, source frames are identity views.
        np.testing.assert_array_equal(rendered[1500:], original[1000:])
        self.assertEqual(len(rendered), 2500)

    def test_matched_quiet_bass_is_balanced_to_real_energy_target(self):
        audio = np.full((1000, 2), 0.02)
        result, gain = self.function('balance_bass')(audio, 0.05)
        self.assertAlmostEqual(float(np.sqrt(np.mean(result ** 2))), 0.05)
        self.assertAlmostEqual(gain, 2.5)

    def test_bass_balancing_caps_gain_and_rejects_empty_signal(self):
        function = self.function('balance_bass')
        result, gain = function(np.full((1000, 2), 0.001), 0.05)
        self.assertEqual(gain, 2.5)
        with self.assertRaises(ValueError):
            function(np.zeros((1000, 2)), 0.05)


if __name__ == '__main__':
    unittest.main()
