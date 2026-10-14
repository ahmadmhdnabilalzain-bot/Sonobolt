"""Pre-roll must precede bar nine, never follow the completed intro."""
import importlib.util
from pathlib import Path
import unittest
import numpy as np

p = Path(__file__).with_name('cue_join.py')
module = None
if p.exists():
    spec = importlib.util.spec_from_file_location('cue_join', p)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class CueJoinTests(unittest.TestCase):
    def join(self, base, cue, original, source_entry, final_bar_start):
        fn = getattr(module, 'join_on_cue', None)
        self.assertTrue(callable(fn), 'Missing cue-aligned pre-roll assembly')
        return fn(base, cue, original, source_entry, final_bar_start)

    def test_original_entry_is_on_bar_nine_without_added_opening_delay(self):
        base = np.ones((800, 2), dtype='float32') * .1
        cue = np.zeros_like(base)
        original = np.zeros((1000, 2), dtype='float32')
        original[150] = [.8, -.7]
        result, metadata = self.join(base, cue, original, 150, 600)
        np.testing.assert_array_equal(result[800], np.array([.8, -.7], dtype='float32'))
        self.assertEqual(len(result), 1650)
        self.assertEqual(metadata['cue_output_frame'], 800)
        self.assertEqual(metadata['original_start_output_frame'], 650)
        np.testing.assert_array_equal(result[800:], original[150:])

    def test_first_seven_bars_and_final_bar_cue_are_preserved(self):
        base = np.ones((800, 2), dtype='float32') * .2
        cue = np.zeros_like(base); cue[600:800] = .03
        original = np.zeros((1000, 2), dtype='float32')
        result, metadata = self.join(base, cue, original, 150, 600)
        np.testing.assert_array_equal(result[:600], base[:600])
        self.assertAlmostEqual(float(result[799, 0]), .03, places=6)
        self.assertTrue(np.all(result[600:800] >= cue[600:800]))

    def test_opening_sweep_is_already_under_final_bar(self):
        base = np.zeros((800, 2), dtype='float32')
        cue = np.zeros_like(base)
        original = np.zeros((1000, 2), dtype='float32'); original[40] = .5
        result, metadata = self.join(base, cue, original, 150, 600)
        self.assertGreater(float(result[690, 0]), .45)
        self.assertEqual(float(result[840, 0]), 0)

    def test_long_opening_uses_only_required_preroll_and_retains_complete_tail(self):
        base = np.zeros((800, 2), dtype='float32')
        cue = np.zeros_like(base)
        original = np.ones((1200, 2), dtype='float32') * .5
        result, metadata = self.join(base, cue, original, 400, 600)
        self.assertEqual(metadata['source_preroll_start_frame'], 200)
        self.assertEqual(metadata['original_start_output_frame'], 600)
        np.testing.assert_array_equal(result[800:], original[400:])

    def test_invalid_entry_or_body_shape_is_refused(self):
        base = np.zeros((800, 2), dtype='float32')
        for entry in (-1, 1000):
            with self.assertRaises(ValueError):
                self.join(base, base, np.zeros((1000, 2), dtype='float32'), entry, 600)


if __name__ == '__main__':
    unittest.main()
