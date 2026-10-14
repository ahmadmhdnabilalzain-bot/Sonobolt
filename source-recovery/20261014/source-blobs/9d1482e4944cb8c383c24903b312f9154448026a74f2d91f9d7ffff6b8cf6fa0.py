"""Source PCM and syncopated event mapping regression checks, without mocks."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np


path = Path(__file__).with_name('source_kick.py')
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('source_kick', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class SourceGrooveTests(unittest.TestCase):
    def function(self, name):
        result = getattr(module, name, None)
        self.assertTrue(callable(result), 'Missing source groove behavior: ' + name)
        return result

    def test_copied_groove_preserves_real_waveform_and_syncopated_rests(self):
        source = np.zeros((1000, 2), dtype=np.float32)
        # Uneven observed attacks, including a short double hit and long rest.
        hit = np.array([0, .7, -.3, .15, -.05, 0], dtype=np.float32)
        for position, velocity in [(12, 1), (183, .6), (290, .9), (701, .8)]:
            source[position:position + len(hit), 0] = hit * velocity
            source[position:position + len(hit), 1] = hit * velocity * .8
        output = self.function('copy_groove')(source, 100, 900)
        np.testing.assert_array_equal(output, source[100:900])
        self.assertEqual(output.dtype, source.dtype)
        np.testing.assert_array_equal(output[250:550], np.zeros((300, 2)))

    def test_identity_copy_includes_full_source_attack_and_tail(self):
        frames = np.arange(1024, dtype=np.float64)
        source = np.column_stack((np.sin(frames * .113), np.cos(frames * .093)))
        output = self.function('copy_groove')(source, 0, len(source))
        np.testing.assert_array_equal(output, source)

    def test_copy_rejects_empty_reversed_or_out_of_source_intervals(self):
        copy = self.function('copy_groove')
        source = np.ones((30, 2), dtype=np.float32)
        for first, last in [(-1, 20), (10, 31), (10, 10), (20, 10)]:
            with self.subTest(first=first, last=last):
                with self.assertRaises(ValueError):
                    copy(source, first, last)

    def test_identity_event_map_retains_offbeats_double_hit_and_rest(self):
        events = [0, 183, 290, 701, 999]
        output = self.function('map_events')(events, [0, 500, 1000], [0, 500, 1000])
        np.testing.assert_array_equal(output, events)
        self.assertEqual(len(output), len(events))
        self.assertNotIn(500, output)

    def test_irregular_tempo_map_uses_literal_piecewise_frame_positions(self):
        # Different lengths per interval, rather than an invented constant grid.
        events = [10, 60, 90, 130, 210]
        output = self.function('map_events')(events, [0, 100, 200, 300], [1000, 1200, 1350, 1650])
        np.testing.assert_array_equal(output, [1020, 1120, 1180, 1245, 1380])
        self.assertEqual(len(output), 5)
        self.assertTrue(all(isinstance(frame, (int, np.integer)) for frame in output))

    def test_map_rejects_nonmonotonic_incomplete_and_nonfinite_knots(self):
        mapping = self.function('map_events')
        invalid = [([0], [10]), ([0, 100], [10]), ([0, 0], [10, 20]),
                   ([100, 0], [10, 20]), ([0, 100], [20, 10]),
                   ([0, 100], [10, 10]), ([0, np.nan], [10, 20]),
                   ([0, 100], [10, np.inf])]
        for source, target in invalid:
            with self.subTest(source=source, target=target):
                with self.assertRaises(ValueError):
                    mapping([25], source, target)

    def test_map_rejects_events_outside_source_clock(self):
        mapping = self.function('map_events')
        for events in [[-1, 20], [20, 101]]:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    mapping(events, [0, 100], [1000, 1100])


if __name__ == '__main__':
    unittest.main()
