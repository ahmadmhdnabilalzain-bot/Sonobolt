"""Waveform regression for smooth donor ownership around native attacks."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np


path = Path(__file__).with_name('suppress.py')
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('suppress', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class SuppressionTests(unittest.TestCase):
    def window(self, frames, start, end, fade_frames):
        function = getattr(module, 'suppression_window', None)
        self.assertTrue(callable(function), 'Missing smooth donor suppression behavior')
        return function(frames, start, end, fade_frames)

    def test_gain_is_unity_outside_interval_and_silent_in_center(self):
        gain = self.window(2000, 500, 1500, 100)
        self.assertEqual(gain.shape, (2000,))
        self.assertTrue(np.issubdtype(gain.dtype, np.floating))
        np.testing.assert_array_equal(gain[:500], np.ones(500))
        np.testing.assert_array_equal(gain[1500:], np.ones(500))
        np.testing.assert_array_equal(gain[600:1400], np.zeros(800))
        self.assertTrue(np.isfinite(gain).all())
        self.assertGreaterEqual(float(np.min(gain)), 0)
        self.assertLessEqual(float(np.max(gain)), 1)

    def test_steady_waveform_has_no_hard_cut_at_native_ownership_edges(self):
        gain = self.window(2000, 500, 1500, 100)
        source = np.column_stack((np.full(2000, .75), np.full(2000, -.5)))
        output = source * gain[:, None]
        self.assertLess(float(np.max(np.abs(np.diff(output, axis=0)))), .013)
        self.assertAlmostEqual(float(output[500, 0]), .75, places=12)
        self.assertAlmostEqual(float(output[1499, 0]), .75, places=12)
        np.testing.assert_array_equal(output[600:1400], np.zeros((800, 2)))

    def test_tonal_donor_preserves_pcm_outside_and_ramps_without_click_jump(self):
        frames = np.arange(2000)
        source = np.column_stack((.8 * np.cos(frames * .0007), .5 * np.sin(frames * .0009)))
        gain = self.window(len(source), 500, 1500, 100)
        output = source * gain[:, None]
        np.testing.assert_array_equal(output[:500], source[:500])
        np.testing.assert_array_equal(output[1500:], source[1500:])
        self.assertLess(float(np.max(np.abs(np.diff(output, axis=0)))), .014)

    def test_overlapping_windows_compose_without_raising_suppressed_audio(self):
        first = self.window(2000, 400, 1000, 100)
        second = self.window(2000, 800, 1500, 100)
        combined = np.minimum(first, second)
        np.testing.assert_array_equal(combined[500:1400], np.zeros(900))
        np.testing.assert_array_equal(combined[:400], np.ones(400))
        np.testing.assert_array_equal(combined[1500:], np.ones(500))
        self.assertLess(float(np.max(np.abs(np.diff(combined)))), .017)

    def test_invalid_intervals_or_fades_fail_instead_of_silently_clipping(self):
        for values in [(0, 0, 0, 1), (100, -1, 80, 10), (100, 10, 101, 10),
                       (100, 60, 50, 10), (100, 50, 50, 10), (100, 10, 90, 0),
                       (100, 10, 90, -1), (100, 10, 90, 50)]:
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.window(*values)


if __name__ == '__main__':
    unittest.main()
