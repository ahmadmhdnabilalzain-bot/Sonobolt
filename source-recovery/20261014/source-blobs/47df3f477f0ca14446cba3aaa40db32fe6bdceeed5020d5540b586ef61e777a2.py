"""Regression controls: source attacks, offbeat rests and no fabricated hits."""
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


class KickExtractionTests(unittest.TestCase):
    def extract(self, audio, rate):
        fn = getattr(module, 'extract_kick', None)
        self.assertTrue(callable(fn), 'Missing source-derived kick extraction')
        return fn(audio, rate)

    def test_source_syncopated_hits_survive_without_quarter_note_fill(self):
        rate = 16000
        t = np.arange(2400) / rate
        hit = np.sin(2 * np.pi * 67 * t) * np.exp(-t / .035)
        hit[:32] *= np.linspace(0, 1, 32)
        audio = np.zeros((32000, 2))
        for first in (1700, 5700, 8900, 22500):
            audio[first:first + len(hit)] += hit[:, None]
        layer, report = self.extract(audio, rate)
        self.assertEqual(len(layer), len(audio))
        self.assertEqual(len(report['events']), 4)
        for event, first in zip(report['events'], (1700, 5700, 8900, 22500)):
            self.assertLess(abs(event['frame'] - first), 160)
            self.assertGreater(np.max(np.abs(layer[first:first + 1000])), .2)
        self.assertLess(np.max(np.abs(layer[15000:19000])), .001)

    def test_silent_source_cannot_create_a_new_kick(self):
        audio = np.zeros((16000, 2))
        layer, report = self.extract(audio, 16000)
        self.assertFalse(report['events'])
        self.assertEqual(np.count_nonzero(layer), 0)

    def test_high_frequency_percussion_alone_is_not_a_kick(self):
        t = np.arange(16000) / 16000
        audio = np.column_stack((np.sin(2 * np.pi * 2800 * t),) * 2) * .2
        layer, report = self.extract(audio, 16000)
        self.assertFalse(report['events'])
        self.assertLess(float(np.max(np.abs(layer))), .001)


if __name__ == '__main__':
    unittest.main()
